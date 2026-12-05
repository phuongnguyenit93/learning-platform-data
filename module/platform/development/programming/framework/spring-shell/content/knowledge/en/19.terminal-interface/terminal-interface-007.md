# Command History, Key Bindings, and Line Editing with JLine

When working with an interactive CLI, users frequently re-run previous commands, edit a parameter, move the cursor within a line, or search for an earlier command. Having to delete the entire line and retype it every time makes the shell frustrating to use when commands are long or have many options.

Spring Shell integrates JLine to read and edit input in the terminal. JLine provides command history, history search, navigation shortcuts, kill/cut/yank operations, and multiple keymap modes. Spring Shell automatically configures `LineReader` and `History` for the shell; users can rely on the default operations and customize them further when the application has specific needs.

## 1. Where Does JLine Fit in Spring Shell?

When the shell displays the prompt, JLine reads individual keypresses, manages the current input buffer, and hands the completed line off to Spring Shell for processing. `LineReader` is the central component of JLine:

| Component | Role |
|---|---|
| `Terminal` | Interacts with the terminal, reads keys, and renders characters |
| `LineReader` | Reads lines, manages the cursor, and handles editing operations |
| `History` | Stores, navigates, and searches previously entered lines |
| `KeyMap` | Maps key sequences to actions |
| `Widget` | Editing actions such as deleting a word, moving the cursor, or inserting text |

In Spring Shell 4.x, `JLineShellAutoConfiguration` creates the `Terminal`, `LineReader`, `History`, parser, completer, and highlighter beans. `JLineInputProvider` uses `LineReader` to capture input lines and pass them into the shell. Thus, history and line-editing actions are part of the REPL experience.

JLine is designed to work across many terminals and provides GNU Readline–like keymaps. Some keys may behave differently depending on the terminal emulator, operating system, or keyboard layout.

## 2. Navigating History with Arrow Keys

After typing a command and pressing Enter, the command line can be added to history. At the prompt, users commonly use:

| Key | Action |
|---|---|
| Up arrow (`↑`) | Retrieve the previous command in history |
| Down arrow (`↓`) | Move to a newer command |
| `Ctrl+R` | Reverse search through history matching the typed string |
| `Ctrl+S` | Forward search through history if supported by the terminal |
| `Alt+<` | Jump to the first entry in history |
| `Alt+>` | Jump to the last entry in history |

For example, after running:

~~~text
user create linh --email=linh@example.com --role=reader
user list --status=active
report export monthly --output=reports/monthly.csv
~~~

Pressing `↑` once brings the `report export` line back into the input buffer. The user can change `monthly` to `quarterly`, update the output path, and press Enter. The older line in history remains preserved as a previous execution.

`Ctrl+R` is useful when history has many commands. Type part of a command name or option to find the most recent match, then continue searching or accept the result depending on JLine's key bindings.

## 3. Built-in History Command

In addition to keyboard navigation, Spring Shell provides the `history` command to display previously executed commands. In Spring Shell 4.x, this command is registered by default unless `spring.shell.command.history.enabled` is disabled.

Example:

~~~text
shell:> history
~~~

This command lets users review executed lines. Spring Shell's history API also supports writing history entries to a file for use with the `script` command.

There are two settings to distinguish:

| Property | Effect |
|---|---|
| `spring.shell.history.enabled` | Enables or disables saving JLine history |
| `spring.shell.command.history.enabled` | Enables or disables the `history` command in the command registry |

If you only disable `spring.shell.command.history.enabled`, the `history` command disappears from the help list, but that does not stop history from being saved. If you want to stop writing history to disk, configure `spring.shell.history.enabled=false`.

## 4. Configuring History Storage Location and Filename

Spring Shell can persist history to a file so users can keep browsing commands after restarting the shell in a new session. You can configure persistence, filename, and the user configuration location:

~~~yaml
spring:
  shell:
    history:
      enabled: true
      name: admin-shell-history.log
    command:
      history:
        enabled: true
    config:
      location: "{userconfig}"
~~~

`spring.shell.history.name` sets the history filename. `spring.shell.config.location` adjusts the user configuration directory; the `{userconfig}` placeholder represents the shared user configuration directory. If no customization is needed, you can keep Spring Shell's defaults.

To disable history persistence:

~~~yaml
spring:
  shell:
    history:
      enabled: false
~~~

To only hide the `history` command from the command list:

~~~yaml
spring:
  shell:
    command:
      history:
        enabled: false
~~~

Choose a filename and storage location appropriate for how the application is deployed. If multiple environments share the same working directory, consider configuring a separate location per application or per user to avoid mixing histories.

## 5. Filtering Lines That Should Not Enter History

History is convenient, yet it can also record data that should not appear in plain text files, such as tokens, passwords, or secret values passed through options.

JLine provides several filtering mechanisms:

- `HISTORY_IGNORE_DUPS`: skips duplicate lines according to history rules.
- `HISTORY_IGNORE_SPACE`: skips lines starting with a space.
- `HISTORY_IGNORE`: declares patterns to exclude from history.
- `HISTORY_REDUCE_BLANKS`: normalizes whitespace in stored lines.

Example with JLine `LineReader`:

~~~java
import org.jline.reader.LineReader;

reader.setOpt(LineReader.Option.HISTORY_IGNORE_DUPS);
reader.setOpt(LineReader.Option.HISTORY_IGNORE_SPACE);
reader.setVariable(LineReader.HISTORY_IGNORE, "*--token=*:*--password=*");
~~~

`HISTORY_IGNORE_SPACE` is only helpful when the user remembers to type a leading space; it is not a secret protection mechanism. Filter patterns also need to be tested against your JLine version and actual command syntax. Do not rely solely on history filters to protect credentials.

Command design should avoid accepting passwords or tokens directly on the command line. Use masked secret prompts or fetch credentials from the deployment environment's secret store.

Do not accept arbitrary `HISTORY_IGNORE` patterns from untrusted users or configuration files. JLine previously had a vulnerability causing excessive CPU consumption when evaluating certain nested patterns in history; use a patched JLine version and verify your application's actual dependencies. Spring Shell 4.0.4 updates JLine to 3.30.17.

## 6. Common Line-Editing Shortcuts

JLine supports many Emacs/Readline-style editing operations. In the default Emacs keymap, common shortcuts include:

| Key | Action |
|---|---|
| `Ctrl+A` | Move cursor to the beginning of the line |
| `Ctrl+E` | Move cursor to the end of the line |
| `Ctrl+B` | Move cursor backward one character |
| `Ctrl+F` | Move cursor forward one character |
| `Alt+B` | Move backward one word |
| `Alt+F` | Move forward one word |
| `Ctrl+K` | Delete from the cursor to the end of the line |
| `Ctrl+U` | Delete from the beginning of the line to the cursor |
| `Ctrl+W` | Delete the word before the cursor |
| `Ctrl+Y` | Paste (yank) the most recently cut text |
| `Ctrl+T` | Transpose the two characters at the cursor |
| `Ctrl+L` | Refresh or clear the screen display |

For example, if the user is typing:

~~~text
report export monthly --output=reports/monthly.csv
~~~

Place the cursor in the middle of the line and use `Ctrl+W` to delete the word before the cursor or `Alt+B` to step back by word. Users can edit part of a command without deleting the entire line.

Some Alt combinations are sent by terminals as an Escape character followed by the character. If `Alt+B` or `Alt+F` does not work, check terminal settings or try arrow keys.

## 7. Two Editing Modes: Emacs and Vi

JLine supports two common keymap styles:

| Style | Characteristics |
|---|---|
| Emacs | Direct editing with Ctrl/Alt combinations; familiar to GNU Readline users |
| Vi | Has insert mode and command mode; navigation and editing close to vi/vim |

Emacs is the default mode of `LineReader` in JLine. In Vi mode:

- Press `Esc` to switch to command mode.
- Press `i` to enter insert mode.
- Use `h`, `j`, `k`, `l` to navigate.
- Use `w` to jump to the next word and `b` to jump back to the previous word.
- Use `d` to delete, `y` to copy (yank), and `p` to paste (put).

When creating a standalone `LineReader` with JLine, you can choose the editing mode via the `LineReader.EDITING_MODE` variable:

~~~java
import org.jline.reader.LineReader;
import org.jline.reader.LineReaderBuilder;

LineReader reader = LineReaderBuilder.builder()
        .terminal(terminal)
        .variable(LineReader.EDITING_MODE, LineReader.VI)
        .build();
~~~

To explicitly select Emacs, use `LineReader.EMACS`. In Spring Shell, `LineReader` is created by auto-configuration; changing the editing mode in a Spring Shell application requires customizing the reader used by the shell while preserving the terminal, parser, completer, highlighter, and history configured by Spring Shell.

## 8. How Does JLine Use KeyMap and Widget?

JLine does not hardcode each key to a single action. `KeyMap` maps a key sequence to a `Binding`, typically a reference to a `Widget`. The widget performs the editing action.

Some built-in widgets:

- `BEGINNING_OF_LINE`: move the cursor to the start of the line.
- `END_OF_LINE`: move the cursor to the end of the line.
- `UP_HISTORY` and `DOWN_HISTORY`: browse history.
- `BACKWARD_KILL_WORD`: delete the word before the cursor.
- `KILL_WORD`: delete the word after the cursor.
- `CLEAR_SCREEN`: refresh the screen.

You can access the main keymap and bind a built-in widget to another key:

~~~java
import org.jline.keymap.Binding;
import org.jline.keymap.KeyMap;
import org.jline.reader.LineReader;
import org.jline.reader.Reference;

KeyMap<Binding> mainKeyMap =
        reader.getKeyMaps().get(LineReader.MAIN);

mainKeyMap.bind(
        new Reference(LineReader.BEGINNING_OF_LINE),
        KeyMap.ctrl('A')
);
~~~

The example above illustrates the JLine API. In practice, `Ctrl+A` is usually already bound to beginning-of-line in Emacs mode, so you only need to add a binding when changing or restoring a chosen behavior.

## 9. Creating Custom Shortcuts with Widgets

If the application needs a custom action, you can create a `Widget`, register it with `LineReader`, and bind it in `KeyMap`.

For example, inserting the current date at the cursor position:

~~~java
import java.time.LocalDate;
import org.jline.keymap.Binding;
import org.jline.keymap.KeyMap;
import org.jline.reader.LineReader;
import org.jline.reader.Widget;

Widget insertDate = () -> {
    reader.getBuffer().write(LocalDate.now().toString());
    return true;
};

reader.getWidgets().put("insert-date", insertDate);

KeyMap<Binding> mainKeyMap =
        reader.getKeyMaps().get(LineReader.MAIN);
mainKeyMap.bind(insertDate, KeyMap.alt('d'));
~~~

Once the binding is installed, pressing `Alt+D` inserts the current date into the line being edited. This example applies to a JLine `LineReader` that the application can configure.

When customizing key bindings, you should:

- Choose keys with minimal conflict with default bindings.
- Preserve common actions such as Enter, Ctrl+C, and navigation.
- Document new shortcuts in your application's docs or help output.
- Test in the terminal emulators your actual users run.

## 10. History Expansion and Command Search

JLine supports Bash-style history expansion. Some common expressions:

| Expression | Meaning |
|---|---|
| `!!` | Reference the most recent command |
| `!n` | Reference history entry number `n` |
| `!-n` | Reference the command `n` entries ago |
| `!string` | Find the most recent command starting with string |
| `^old^new^` | Replace `old` with `new` in the previous command using expansion syntax |

History expansion can be handy when re-running a long command with a minor change. However, the `!` character also commonly appears in expressions or input data. Windows paths containing backslashes can also be affected by escape processing.

JLine has the `DISABLE_EVENT_EXPANSION` option to turn off history expansion and escape interpretation:

~~~java
reader.setOpt(LineReader.Option.DISABLE_EVENT_EXPANSION);
~~~

To re-enable it, unset the option:

~~~java
reader.unsetOpt(LineReader.Option.DISABLE_EVENT_EXPANSION);
~~~

Verify actual behavior in your application's shell before instructing users to rely on `!!` or `!n`, as parser and expander settings can alter how input is processed.

## 11. Distinguishing History, Scripts, and the History Command

These three concepts are related but distinct:

| Component | Role |
|---|---|
| JLine `History` | Records lines typed by the user in an interactive session and supports browsing/searching |
| Spring Shell `history` command | Displays history and can write it to a file for reuse |
| Spring Shell script | Reads a file containing commands and executes them sequentially |

History records what was typed; a script is a prepared input source for executing a sequence of commands. When repeatable automation is needed, save stable steps into a script rather than relying on an individual user's interactive history.

Do not treat a history file as a safe script to replay blindly. History may contain experimental commands, outdated parameters, or sensitive data. Review the contents before turning them into a script.

## 12. Customizing LineReader in Spring Shell

Spring Shell 4.x automatically creates `LineReader` via `JLineShellAutoConfiguration`. This bean is configured with:

- `Terminal` to read and display data.
- `Parser` to parse input lines.
- `CommandCompleter` to complete commands and options.
- `CommandHighlighter` to highlight input lines.
- `History` to store and browse commands.

If your application needs to change the keymap or editing mode, customize the exact `LineReader` used by `JLineInputProvider`. When replacing the default bean, preserve Spring Shell's parser, completer, highlighter, terminal, and history components. If you create a standalone reader while the shell still uses the default reader, new shortcuts will not affect the prompt.

For simple needs, prefer JLine's built-in shortcuts and history configuration. Only replace or deeply customize `LineReader` when a custom keymap is truly necessary.

## 13. Common Errors and How to Handle Them

| Symptom | Cause | How to Fix |
|---|---|---|
| Pressing `↑` does not show old commands | History is disabled or terminal does not send arrow keys properly | Check `spring.shell.history.enabled` and the terminal emulator |
| History is lost after restart | History is only kept in memory or file cannot be written | Check history configuration, filename, and directory write permissions |
| `history` does not appear in `help` | Built-in command is disabled | Check `spring.shell.command.history.enabled` |
| Command with token appears in history | Secret was passed directly on the command line | Use masked prompts or a secret store; configure additional history filters |
| `Ctrl+R` does not work | Terminal or active keymap does not forward the key combination properly | Try another terminal or check the `SEARCH` keymap |
| `Alt+B`/`Alt+F` do not work | Terminal sends a different Escape sequence or OS intercepts Alt | Use arrow keys or configure the terminal |
| New shortcut has no effect in Spring Shell | Binding was attached to a different `LineReader` than the shell's | Customize the reader used by `JLineInputProvider` |
| New shortcut breaks existing actions | Overrode an important key binding | Pick another key combination and test all basic operations |
| Line editing fails inside an IDE | IDE console lacks full terminal mode support | Run the app in a real terminal or configure an external terminal |
| Tab, history, and key bindings all fail | Terminal is not in raw mode or failed to initialize a real terminal | Check the terminal provider and terminal mode |

## 14. Checklist for Testing the Command-Line Experience

Before releasing the shell, verify:

1. Enter several commands and use `↑` and `↓` to navigate back through them.
2. Use `Ctrl+R` to search for an older command by substring.
3. Move the cursor into the middle of a command and edit an argument or option.
4. Use word-kill, end-of-line kill, and yank operations on cut text.
5. Exit the application, restart it, and verify history is still preserved if persistence is enabled.
6. Confirm the `history` command toggles independently of history file persistence.
7. Verify lines containing tokens or passwords are not unintentionally saved.
8. Test shortcuts in Windows Terminal, Linux/macOS terminals, and IDE consoles if those environments are supported.
9. If custom key bindings exist, confirm they do not override Enter, Ctrl+C, Ctrl+D, or essential navigation keys.

## 15. Hands-On Exercise

Create an account management CLI with the following commands:

- `user list`: list accounts.
- `user show <username>`: display details for an account.
- `user disable <username>`: disable an account.

Perform the following steps:

1. Enable history persistence and set the filename to `account-cli-history.log`.
2. Run the three commands above in several different orders.
3. Use `↑` to recall `user disable`, edit the username, and execute it.
4. Use `Ctrl+R` to find the `user show` command.
5. Use `Ctrl+A`, `Ctrl+E`, `Alt+B`, and `Alt+F` to edit a long line.
6. Run the `history` command and review the entered lines.
7. Restart the application and verify whether the history is reloaded.
8. Create a custom JLine key binding to insert the current date into the input line.
9. Try disabling the `history` command while keeping history persistence, then try disabling history persistence.

After the exercise, you should be able to explain the roles of `LineReader`, `History`, `KeyMap`, and `Widget`, as well as distinguish browsing history from executing a script.

## References

- [Spring Shell 4.0.4 – Exit and JLine History](https://docs.spring.io/spring-shell/reference/commands/builtin/exit.html)
- [Spring Shell 4.0.3 API – JLineShellAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html)
- [Spring Shell 4.0.3 API – SpringShellProperties](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/SpringShellProperties.html)
- [Spring Shell 4.0.3 API – SpringShellProperties.History](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/SpringShellProperties.History.html)
- [Spring Shell 4.0.4 Release Notes – JLine 3.30.17](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4)
- [JLine 3 – History](https://jline.org/versions/3.x/docs/history/)
- [JLine 3 – Line Reading](https://jline.org/versions/3.x/docs/line-reader/)
- [JLine – Key Bindings and Widgets](https://jline.github.io/docs/advanced/key-bindings/)
- [JLine 3 – Troubleshooting](https://jline.org/versions/3.x/docs/troubleshooting/)
- [JLine CVE-2026-77420 – HISTORY_IGNORE pattern processing](https://bugzilla.redhat.com/show_bug.cgi?id=2539624)
