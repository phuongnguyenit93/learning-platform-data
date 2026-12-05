# Command History and Recalling or Searching by Terminal

When working with a CLI, many operations are repeated: checking status, inspecting configuration, looking up a record, or deploying an environment. Retyping the entire command is both time-consuming and error-prone. Spring Shell integrates with JLine to record entered command lines, letting users recall them via keyboard, search old entries, and export history to a file for reuse.

In Spring Shell 3.x, distinguish three ways of working with history:

- **Terminal recall:** using JLine navigation keys and search while in an interactive shell session.
- **Cross-session history persistence:** Spring Shell writes history to a file according to configuration; subsequent runs can reload it so users can continue looking up past commands.
- **Exporting history to a script:** the built-in `history` command can write executed commands into a file that the built-in `script` command reads and executes.

These three capabilities are related, but they are not the same operation. Arrow keys help edit and rerun a single line in an interactive session; the history file preserves history across restarts; a script file is a list of commands that can be re-executed.

After this lesson, you can:

- Use arrow keys and reverse search to recall commands in the terminal.
- View history using the built-in `history` command.
- Understand the default history file and configure its name and storage location.
- Distinguish history file persistence configuration from enabling/disabling the `history` command.
- Export history to a file and rerun it with `script`.
- Recognize the boundary between interactive sessions and non-interactive mode.
- Protect sensitive information recorded in command history.

> Content focuses on Spring Shell 3.3.x and JLine 3. Some keyboard shortcuts may differ when the terminal uses Vi keymap, custom JLine configuration, or environments that do not allocate an interactive terminal.

## 1. Where Is Command History Created and Used?

In an interactive session, JLine reads input lines, provides editing capabilities, and manages the commands submitted by the user. Spring Shell uses this history to support recall, search, and display via the `history` command.

Basic flow:

~~~mermaid
flowchart TD
    A[User enters command] --> B[JLine LineReader receives line]
    B --> C[Command is sent to Spring Shell]
    C --> D[Spring Shell resolves and executes]
    D --> E[JLine History records entered line]
    E --> F[Navigate and search in terminal]
    E --> G[History file saved per config]
    E --> H[history exports to script file]
    H --> I[script reads and re-executes]
~~~

History stores the **entered command line**, not the returned result, terminal output, or business state after the command ran. If `order show --id 42` is recorded, history keeps that command line; it does not save a snapshot of the order data at execution time.

A line enters history only after the user submits it. Half-typed text before pressing Enter is not an executed command.

## 2. Recalling Commands with the Keyboard

In the interactive shell, JLine provides common history navigation actions:

| Key | Typical behavior |
|---|---|
| `Up` | Moves to an older command |
| `Down` | Moves to a newer command after navigating backward |
| `Ctrl+R` | Reverse-searches history by the text being typed |
| `Ctrl+S` | Forward-searches in some terminals/keymaps; may be intercepted by the terminal for flow control |

For example, after running:

~~~text
shell:>customer list --status ACTIVE
shell:>customer show --code C102
shell:>invoice list --limit 20
~~~

Pressing `Up` once brings the most recent command back to the input line. You can edit `--limit 20` to `--limit 50` and press Enter to rerun the modified command.

### Searching Commands by Substring

When history grows long, use `Ctrl+R` to reverse-search by text:

1. Press `Ctrl+R`.
2. Type part of a command, such as `customer show`.
3. JLine finds a matching history entry and displays the matched line.
4. Continue pressing `Ctrl+R` to cycle to older matches if available.
5. Press Enter to run the current line, or use editing keys to modify it before running.

Exact keybindings depend on the keymap. With the Emacs keymap commonly used in terminals, `Ctrl+R` performs reverse search; the Vi keymap may provide different navigation bindings. If a key does not work, verify that the terminal is in interactive mode and the application uses the JLine line editor.

### Recalling Does Not Mean Immediate Re-Execution

When an old command is brought back to the input line, the user can still edit options or arguments. Only upon pressing Enter does Spring Shell accept and execute the line. Double-check impactful values such as customer codes, environments, paths, or overwrite flags before submitting.

## 3. Using the Built-In history Command

Spring Shell 3.x provides the built-in `history` command. This command displays the history of executed commands. It can also write history to a file readable by the built-in `script` command.

Run:

~~~text
shell:>history
~~~

To see the exact syntax of a specific application version, run:

~~~text
shell:>help history
~~~

The legacy 3.x API declares `history(File file)` with an optional file parameter. With the default parameter name `file`, the common invocation is:

~~~text
shell:>history --file ./commands-from-history.shell
~~~

Exporting produces a file containing command lines from history. This is a script file, not a formatted copy of JLine's internal history file. The file is designed to be read back by the built-in `script` command.

If the application's option syntax has been customized, prioritize the output of the application's own `help history` rather than guessing option names.

## 4. Saving History as a Script File and Re-Executing It

A practical way to reuse executed operations is to export history to a file, review its contents, and run the file with the `script` command.

Example:

~~~text
shell:>history --file ./customer-check.shell
shell:>script --file ./customer-check.shell
~~~

The `customer-check.shell` file might contain lines like:

~~~text
customer list --status ACTIVE
customer show --code C102
invoice list --limit 20
~~~

Built-in `script` reads each command and executes them in order from the file. You can add comments starting with `//` to annotate the purpose of each command group:

~~~text
// Check active customers
customer list --status ACTIVE
customer show --code C102

// View recent invoices
invoice list --limit 20
~~~

### Reviewing the File Before Replaying

Do not export the entire history and rerun it immediately. History may contain:

- Commands that created, modified, or deleted data.
- Commands that deployed or restarted services.
- Paths that only exist on an old machine or environment.
- IDs and data states that have changed.
- Secrets or private information passed directly on the command line.

Open the script file, remove unnecessary lines, verify ordering, and confirm any commands with side effects before executing. If you need a stable repeatable procedure, maintain a reviewed script as a separate operational artifact instead of relying on raw personal history.

## 5. Spring Shell's Automatic History File

Spring Shell 3.3 saves history to a log file by default. It can be configured with:

| Property | Effect |
|---|---|
| `spring.shell.history.enabled` | Enables or disables saving the history file |
| `spring.shell.history.name` | Sets the history file name |
| `spring.shell.config.location` | Specifies the directory containing config/history files; defaults to the current working directory |
| `spring.application.name` | Participates in determining the history file name when no custom name is set |

If no custom name is configured and no application name is available to substitute, the default file name is `spring-shell.log`. You can use the `{userconfig}` placeholder in `spring.shell.config.location` to point to the shared user config directory resolved by Spring Shell.

Example configuration in `application.yml`:

~~~yaml
spring:
  application:
    name: customer-shell
  shell:
    history:
      enabled: true
      name: customer-shell-history.log
    config:
      location: "{userconfig}/customer-shell"
~~~

With the configuration above, the application enables history persistence, names the file `customer-shell-history.log`, and uses the specified config directory. If a shared directory is not needed, omit `config.location` to use the current working directory by default.

### Disabling History File Persistence

If you do not want Spring Shell to write a history file, configure:

~~~yaml
spring:
  shell:
    history:
      enabled: false
~~~

This property controls saving the history file. It is distinct from disabling the built-in `history` command and distinct from JLine's in-memory history navigation during an interactive session.

## 6. Distinguishing the Two enabled Properties

Spring Shell has two configurations with different purposes:

| Property | Controls |
|---|---|
| `spring.shell.history.enabled` | Persistence of the history file |
| `spring.shell.command.history.enabled` | Registration of the built-in `history` command |

To hide the `history` command from the command catalog, use:

~~~yaml
spring:
  shell:
    command:
      history:
        enabled: false
~~~

When the command is disabled, users can no longer invoke `history` to view or export history via the built-in command. This setting is not a way to disable the history file itself. If you need to control both, configure both corresponding properties.

Spring Shell also lets you replace the built-in history command by registering a bean implementing the `History.Command` marker interface. When a replacement bean is present, the default implementation backs off. Only do this when the application needs custom history behavior, such as enforcing permissions on viewing or exporting history by policy.

## 7. Searching, Expanding, and Reusing History

JLine supports several capabilities beyond pressing arrow keys:

| Capability | Meaning |
|---|---|
| Forward/backward navigation | Stepping through history lines with navigation keys |
| Reverse search | Searching older commands by text substring |
| Forward search | Searching newer commands if the keymap and terminal support it |
| History expansion | Referencing past commands with Bash-style syntax if event expansion is enabled |
| Persistent storage | Loading and saving history via a file across sessions |

JLine supports Bash-style history expansion such as `!!`, `!n`, `!-n`, `!string`, and `^old^new`. However, how `!` characters and escapes are interpreted depends on event expansion configuration. Do not assume these expressions always work in every Spring Shell application; test them in your project's shell session before documenting them in operations guides.

The `!` character can also appear in valid strings or data. Notably, JLine documentation warns that event expansion can affect escape handling and Windows paths containing backslashes. If an application has special needs, configure and test the parser/expander appropriately.

## 8. Interactive Terminal and Non-Interactive Mode

Keyboard navigation, reverse search, and line editing are features of an interactive session using JLine. When running a command in non-interactive mode, for example:

~~~powershell
java -jar app.jar customer list --status ACTIVE
~~~

the application accepts the command for execution and exits per the runner; there is no REPL experience for pressing Up, Down, or `Ctrl+R`.

In Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. If the application needs an interactive REPL, set `spring.shell.interactive.enabled=true`:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
~~~

The terminal must also provide interactive input and support line editing. In containers or CI environments without a TTY, do not expect history keys to behave like a developer workstation terminal. For automated tasks, use script files and the appropriate runner instead of keystrokes.

## 9. Protecting Information in History

History can contain the entire command line, including arguments, paths, and identifiers entered by the user. Therefore, never pass passwords, access tokens, private keys, or other secrets as command options.

Example to avoid:

~~~text
shell:>service login --username admin --password MySecret123
~~~

Instead, use an appropriate secret input mechanism such as masked prompts, securely managed environment variables, or a system secret store. Avoid recording secrets in history, scripts, logs, or support output.

Operational guidelines:

- Restrict read permissions on history files and exported script files.
- Do not commit personal history files to Git.
- Review files before sharing with teammates or attaching to tickets.
- Do not treat scripts exported from history as approved artifacts.
- Disable history file persistence if environment policy requires it.
- Delete or rotate history files according to organizational retention policies.
- Do not assume Spring Shell automatically masks every sensitive value in a command.

JLine provides history filtering and entry-limit mechanisms at the `LineReader` level. If custom filtering rules are needed, configure JLine or replace the history mechanism appropriately for your version; do not confuse those settings with `spring.shell.history.enabled` and `spring.shell.command.history.enabled`.

## 10. Common Mistakes

| Symptom | Possible cause | How to fix |
|---|---|---|
| Pressing Up yields no previous command | Running non-interactively or terminal lacks JLine line editor | Enable the interactive runner and check TTY |
| `Ctrl+R` does not search | Different keymap, terminal intercepts the key, or binding changed | Try arrow keys, check keymap and terminal settings |
| `history` does not exist | Built-in command disabled or replaced | Check `spring.shell.command.history.enabled` and `History.Command` beans |
| History is gone after restart | History file disabled, storage directory changed, or file not writable | Check `spring.shell.history.enabled`, `spring.shell.history.name`, and `spring.shell.config.location` |
| History file is in a different location | Working directory or config location differs from expected | Check working directory and `spring.shell.config.location` |
| `history --file` fails to export | Invalid file path or missing write permission | Check `help history`, target directory, and filesystem permissions |
| Script replays unwanted actions | Exported file includes all old commands, including ones with side effects | Review and edit the script file before running |
| History contains secrets | Secrets were passed as arguments | Switch to a secure secret input mechanism and handle the history file per policy |
| Two shell sessions write history concurrently | Multiple processes share the same file | Use an appropriate directory/file per app or session and check JLine's write behavior |

## 11. History Usage Checklist

- Confirm the application runs an interactive shell if keyboard navigation is needed.
- Use Up/Down to recall commands and edit before pressing Enter.
- Use `Ctrl+R` when searching by a command substring in supported keymaps.
- Use `history` to view executed commands.
- Use `help history` to check the application's file export syntax.
- Explicitly configure history file name and location if persistence across sessions is needed.
- Distinguish `spring.shell.history.enabled` from `spring.shell.command.history.enabled`.
- Review exported files before running them with `script`.
- Never pass passwords or tokens directly on the command line.
- Protect access permissions and retention period of history files.

## 12. Hands-on Exercise

In a Spring Shell 3.3.x application, perform these steps:

1. Start the application in interactive mode.
2. Run at least three different commands, such as `help`, `version`, and a business command.
3. Use `Up` and `Down` to navigate, modify an option, and rerun.
4. Use `Ctrl+R` to search for a command by keyword and observe how the current keymap behaves.
5. Run `history` to view the list of entered commands.
6. Run `help history` and export history to a script file.
7. Open the file, add comments, remove lines you do not want to rerun, and inspect commands with side effects.
8. Use `script` to execute the reviewed file.
9. Configure `spring.shell.history.name` and `spring.shell.config.location`, restart the application, and verify the save location.
10. Try disabling only the built-in `history` command, then re-enable it; next try disabling history file persistence and observe the difference.
11. Explain why passwords or tokens should not be stored on the command line.

When finished, describe the differences among in-memory history of a terminal session, the automatically saved history file, and a script file exported for replay.

## References

- [Spring Shell 3.3 – History](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/history.html): `history` command, log file, filename, and save location.
- [Spring Shell 3.3 – History API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/commands/History.html): displaying or exporting history to a file readable by `Script`.
- [Spring Shell 3.3 – History.Command API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/commands/History.Command.html): replacing or disabling the built-in history command.
- [Spring Shell 3.3 – Script](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/script.html): reading and executing commands from a file.
- [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): interactive and non-interactive modes; interactive runner configuration.
- [JLine 3 – History](https://jline.org/versions/3.x/docs/history/): persistent storage, search, filtering, limits, and history lifecycle.
- [JLine 3 – Line Reader](https://jline.org/versions/3.x/docs/line-reader/): line editing, history navigation, and search in the terminal.
