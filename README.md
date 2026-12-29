# herdr-sessionizer

Press **Ctrl+Space, then F** in Herdr, or run **Sessionizer: Open project or workspace…** in Herdr's action menu. Type to filter, use the arrows and Enter to choose, or Esc to cancel. Open workspaces come first. Selecting a folder creates a workspace with a shell there. Returning to it preserves the tabs, running programs and focused pane.

```sh
herdr-sessionizer                  # fzf picker
herdr-sessionizer .                # current directory
herdr-sessionizer ~/Projects/hearth
herdr-sessionizer --list           # folders only; no Herdr connection needed
```

The picker opens as a full-size Herdr popup. It targets the Herdr session that launched it, or the default session when run from a shell.

## Folders

The default search lists immediate, non-hidden directories under `~/Projects`, `~/code`, `~/Work`, `~/Work/ArtCraft`, `~/src`, `~/personal`, `~/checkouts` and `~/Documents`. To replace those defaults, create `roots` in the plugin config directory (`herdr plugin config-dir herdr-sessionizer`) with one directory per line. Blank lines and `#` comments are ignored. Paths can be absolute or relative to home. Changes apply the next time you open either picker.

```text
~/Projects
~/code
~/Work
```

Symlinks resolve to one project. If a workspace with the same name belongs to another folder, the next workspace's name includes its parent path. The plugin remembers the initial path by Herdr workspace ID under its state directory (`origins/`). If there is no record, it checks the workspace's pane working directories. Manually renamed workspaces remain selectable by their new name, and selecting their original folder still focuses them.

## Install and test

Tested on Linux with Herdr 0.9.5, Python 3 and fzf. From this directory:

```sh
herdr plugin link "$PWD"
ln -sf "$PWD/herdr-sessionizer" ~/.local/bin/herdr-sessionizer
python3 test.py
```

Bind the action in `~/.config/herdr/config.toml`:

```toml
[[keys.command]]
key = "prefix+f"
type = "plugin_action"
command = "herdr-sessionizer.pick"
description = "Sessionizer: open project or workspace"
```

and run `herdr server reload-config`. The action is `herdr-sessionizer.pick`. On this Omarchy desktop, Ctrl+F in the Herdr window is also routed to this action by `~/.config/hypr/bindings.lua`. Tests use a temporary home, a private headless Herdr server and real fzf. To remove, delete that keybinding row, run `herdr plugin unlink herdr-sessionizer`, and remove any config/state you no longer need.
