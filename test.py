"""Integration checks against a disposable real Herdr server (no desktop access)."""
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parent
CLI = ROOT / 'herdr-sessionizer'


class HerdrTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.home = h = Path(scratch.name)
        env = {k: v for k, v in os.environ.items() if not k.startswith('HERDR_')}
        env.update(
            HOME=str(h), PATH=os.environ['PATH'], SHELL='/bin/bash', TERM='xterm-256color',
            XDG_CONFIG_HOME=str(h / '.config'), XDG_STATE_HOME=str(h / 'state'),
            XDG_CACHE_HOME=str(h / '.cache'), XDG_RUNTIME_DIR=str(h), TMPDIR=str(h),
            HERDR_PLUGIN_CONFIG_DIR=str(h / '.config' / 'herdr-sessionizer'),
        )
        self.env = env
        self.project = h / 'Projects' / 'sample app'
        self.project.mkdir(parents=True)

    def call(self, *args, **extra):
        p = sp.run([str(CLI), *args], cwd=self.home, env=self.env | extra, timeout=10,
                   capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def herdr(self, *args):
        p = sp.run(['herdr', *args], cwd=self.home, env=self.env, timeout=10,
                   capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def server(self):
        name = 'test'
        log_path = self.home / 'server.log'
        log = open(log_path, 'w')
        proc = sp.Popen(['herdr', '--session', name, 'server'], env=self.env, cwd=self.home,
                        stdout=log, stderr=sp.STDOUT)

        def stop():
            sp.run(['herdr', '--session', name, 'server', 'stop'], env=self.env,
                   cwd=self.home, capture_output=True)
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=5)
            except sp.TimeoutExpired:
                proc.kill()
                proc.wait()
            log.close()

        self.addCleanup(stop)
        sock = self.home / '.config' / 'herdr' / 'sessions' / name / 'herdr.sock'
        for _ in range(200):
            if sock.is_socket():
                break
            if proc.poll() is not None:
                self.fail(f'Herdr server exited: {log_path.read_text()}')
            time.sleep(.02)
        else:
            self.fail(f'Isolated Herdr server did not start: {log_path.read_text()}')
        self.sock = str(sock)
        self.env['HERDR_SOCKET_PATH'] = self.sock

    def snapshot(self):
        return json.loads(self.herdr('api', 'snapshot'))['result']['snapshot']

    def workspaces(self):
        return self.snapshot()['workspaces']

    def focused(self):
        snap = self.snapshot()
        wid = snap['focused_workspace_id']
        return next(w for w in snap['workspaces'] if w['workspace_id'] == wid)

    def test_list(self):
        (self.home / 'code').mkdir()
        (self.home / 'code' / 'alias').symlink_to(self.project)
        (self.home / 'code' / '.hidden').mkdir()
        (self.project / 'node_modules').mkdir()
        doc = self.home / 'Documents' / 'notes'
        doc.mkdir(parents=True)
        self.assertEqual(self.call('--list').splitlines(), sorted([str(doc), str(self.project)]))

    def test_roots(self):
        custom = self.home / 'custom' / 'alpha'
        custom.mkdir(parents=True)
        roots = self.home / '.config' / 'herdr-sessionizer' / 'roots'
        roots.parent.mkdir(parents=True)
        roots.write_text('# custom\n~/custom\n')
        self.assertEqual(self.call('--list').splitlines(), [str(custom)])

    def test_picker(self):
        self.server()
        self.herdr('workspace', 'create', '--cwd', str(self.home), '--label', 'Default', '--focus')
        self.call(FZF_DEFAULT_OPTS='--filter=smplapp')
        shown = self.focused()
        self.assertEqual(shown['label'], 'sample app')
        first = shown['workspace_id']
        self.call(FZF_DEFAULT_OPTS='--filter=Default')
        self.assertEqual(self.focused()['label'], 'Default')
        self.call(FZF_DEFAULT_OPTS='--filter=does-not-exist')
        self.assertEqual(len(self.workspaces()), 2)
        self.call(FZF_DEFAULT_OPTS='--filter=smplapp')
        self.assertEqual(self.focused()['workspace_id'], first)
        self.assertEqual(len(self.workspaces()), 2)

    def test_changed_directory(self):
        self.server()
        self.call(self.project)
        wid = self.focused()['workspace_id']
        pane = next(p for p in self.snapshot()['panes'] if p['workspace_id'] == wid)
        self.herdr('pane', 'run', pane['pane_id'], 'cd ..')
        for _ in range(100):
            current = next(p for p in self.snapshot()['panes'] if p['pane_id'] == pane['pane_id'])
            if current['foreground_cwd'] == str(self.project.parent):
                break
            time.sleep(.05)
        else:
            self.fail('Shell failed to change directory')
        self.call(self.project)
        self.assertEqual(len(self.workspaces()), 1)
        self.assertEqual(self.focused()['workspace_id'], wid)

    def test_same_name(self):
        self.server()
        other = self.home / 'code' / self.project.name
        other.mkdir(parents=True)
        self.call(self.project)
        first = self.focused()
        self.assertEqual(first['label'], 'sample app')
        self.call(other)
        second = self.focused()
        self.assertEqual(second['label'], 'sample app · ~/code')
        self.call(self.project)
        self.assertEqual(self.focused()['workspace_id'], first['workspace_id'])
        self.assertEqual(len(self.workspaces()), 2)

    def test_direct(self):
        self.server()
        self.assertTrue(CLI.is_file(), 'herdr-sessionizer command missing')
        self.call(self.project)
        first = self.focused()
        self.assertEqual(first['label'], 'sample app')
        tab = json.loads(self.herdr('tab', 'create', '--workspace', first['workspace_id'],
                                    '--cwd', str(self.project), '--label', 'extra'))
        self.assertEqual(tab['result']['tab']['label'], 'extra')
        self.call(self.home / 'Projects')
        self.assertNotEqual(first['workspace_id'], self.focused()['workspace_id'])
        self.call('Projects/sample app')
        workspaces = self.workspaces()
        self.assertEqual(len(workspaces), 2)
        shown = self.focused()
        self.assertEqual(shown['workspace_id'], first['workspace_id'])
        self.assertEqual(shown['tab_count'], 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
