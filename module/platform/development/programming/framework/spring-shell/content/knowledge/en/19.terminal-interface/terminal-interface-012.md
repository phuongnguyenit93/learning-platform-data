# Testing the Interface on a Real Terminal Instead of Only the IDE Run Window

A Spring Shell application may run normally inside an IDE Run window yet fail when users launch it from PowerShell, Windows Terminal, macOS Terminal, or a Linux terminal. The cause usually lies in the input/output environment: a Run window may only be a console receiving and displaying streams, whereas a real terminal also provides cursor control, window dimensions, function keys, signals, and ANSI codes.

Therefore, testing commands inside an IDE remains helpful, but it is not enough to validate the terminal experience. Before releasing, run the application's actual artifact in an OS terminal and test the actions users will perform: entering commands, editing lines, pressing Tab, using history, resizing the window, interrupting processes, and reading output containing Vietnamese diacritics.

## Distinguishing Run Console, IDE Terminal, and OS Terminal

These three environments do not share the same interactive contract:

| Environment | How It Works | What to Test With It |
|---|---|---|
| IDE Run/Debug console | The IDE launches the JVM and displays stdout/stderr; may not provide full TTY or terminal control | Logs, simple command results, breakpoints, and debugging |
| IDE Terminal tool window | The IDE opens an OS shell inside an integrated terminal emulator | Running builds, running the app from a shell, testing most terminal interactions |
| OS terminal outside the IDE | The JVM is launched directly from an OS terminal emulator or console | Final acceptance testing for TTY, keys, signals, ANSI, resize, and user environment |

Do not equate the Run console with the Terminal tool window. For instance, IntelliJ IDEA has both a Run tool window and a Terminal tool window. The Terminal tool window opens a shell such as PowerShell, Command Prompt, Bash, or Zsh; this environment is closer to an OS terminal than the Run console. Still, if the application has a complex interactive UI, test at least once in a standalone terminal outside the IDE.

JLine describes the system terminal as the terminal used to launch the JVM. If the JVM is started from a console lacking full terminal capabilities or from redirected streams, JLine may fail to detect the terminal as expected. JLine's troubleshooting documentation also recommends running the application in a real terminal when an IDE console lacks sufficient feature support.

## What Capabilities Does a Terminal Provide?

A terminal is more than a text display area. JLine provides abstractions for input/output, terminal size, attributes, signals, and capabilities. A CLI interface can depend on the following capabilities:

| Capability | Example in Spring Shell | What to Observe |
|---|---|---|
| Line input and editing | Typing commands, Backspace, Delete, Home, End, Left/Right | Characters are inserted/deleted at the exact cursor position |
| History | Up/Down to recall previous commands | Previous commands are restored without truncation or garbled joins |
| Completion | Pressing Tab while typing a command or option | Candidates appear and are inserted cleanly |
| Signals | Ctrl+C to interrupt an operation | Command stops per policy and the terminal remains usable |
| Terminal size | Tables, prompts, or TUI screens | Content adjusts when the window resizes |
| Colors and escape sequences | ANSI colors, cursor, progress indicators | Colors display properly without exposing raw escape sequences |
| Encoding and Unicode | Vietnamese, special characters, emoji | No broken diacritics, misaligned columns, or shifted cursor positions |
| Interactive mode | Prompts, confirmations, password input | Does not hang when stdin is not a terminal |

Not every terminal supports every capability. The application needs appropriate fallbacks: when colors or cursor control are unavailable, information should still render as readable text.

## Preparing the Artifact to Run Outside the IDE

Test the exact artifact users will install or run rather than relying solely on IDE Run configurations. This also verifies the classpath, resources, profiles, working directory, and packaging close to the release environment.

### Windows PowerShell

Open Windows Terminal or standalone PowerShell, navigate to the project directory, and build the artifact:

```powershell
Set-Location C:\work\customer-cli
.\mvnw.cmd clean package
$jar = ".\target\customer-cli.jar"
java -jar $jar
```

Replace the JAR filename with your project's actual artifact. If using Gradle:

```powershell
.\gradlew.bat bootJar
$jar = ".\build\libs\customer-cli.jar"
java -jar $jar
```

### macOS or Linux

Open Terminal, iTerm2, GNOME Terminal, or your OS terminal emulator:

```bash
cd ~/work/customer-cli
./mvnw clean package
java -jar target/customer-cli.jar
```

With Gradle:

```bash
./gradlew bootJar
java -jar build/libs/customer-cli.jar
```

Run without passing a command to test the REPL if your project's Spring Shell configuration enables interactive mode. If the application defaults to non-interactive or only executes commands when arguments are present, use the runner configuration appropriate to your version. Never change properties solely to make a test run look interactive; verify the exact configuration your product will ship with.

In Spring Shell 4.0.4, interactive mode is enabled by default; when you need to run a command from process arguments, you can set `spring.shell.interactive.enabled=false`. If the starter puts JLine on the classpath, the interactive runner is `JLineShellRunner`; without JLine, Spring Shell uses `SystemShellRunner`. 3.x versions changed default runner behavior across minor releases, so check the documentation for your exact version.

## Checking the Terminal Environment Before Running

Environment information helps explain differences across machines. These variables are only diagnostic signals; do not use a single variable alone to conclude whether a terminal is fully featured.

### Windows PowerShell

```powershell
$Host.Name
$env:TERM
$env:WT_SESSION
[Console]::InputEncoding
[Console]::OutputEncoding
chcp
java -version
```

`WT_SESSION` is normally present in Windows Terminal; `TERM` describes the terminal type if the shell sets that variable; `chcp` shows the current code page. Seeing different results between PowerShell in Windows Terminal, Windows Console, Git Bash, or WSL is normal.

### macOS and Linux

```bash
printf 'TERM=%s\n' "${TERM:-<unset>}"
tty
stty size
locale
tput colors
java -version
```

- `tty` indicates whether current input is attached to a terminal device.
- `stty size` shows row and column counts if stdin is a TTY.
- `TERM` is the terminal type name declared to programs.
- `tput colors` reports the number of colors described by terminfo if a matching database exists.
- `locale` helps inspect language and encoding settings.

If `tty` reports `not a tty`, `stty` fails, or `TERM=dumb`, the application may be running in an environment that does not provide a full interactive terminal. Do not manually set `TERM=xterm-256color` to mask the issue; declaring the wrong terminal type can cause the application to emit unsupported escape sequences.

## Testing Prompt and Command-Line Editing

Run the application and test basic input actions manually:

1. Type a long command with multiple options.
2. Use Left/Right to move the cursor to the middle of the line.
3. Insert a character at the cursor position and confirm the rest of the line is not overwritten.
4. Use Backspace and Delete to remove characters on both sides of the cursor.
5. Use Home/End to jump to the beginning and end of the line.
6. Use Up/Down to browse command history.
7. Paste a long string from the clipboard and confirm no characters are dropped and it does not execute prematurely.
8. Enter a quoted value containing spaces and verify the parser reads it accurately.

If the application has password prompts, confirm characters are not echoed to the screen, pasting behaves as required, and the prompt returns to normal after invalid input or cancellation.

## Testing Tab Completion in a Real Terminal

Completion may pass in unit tests or `ShellTestClient` yet fail on a real keyboard. Check:

- Pressing Tab on an empty line: the shell displays or handles the command list as designed.
- Typing part of a command name and pressing Tab: candidates are filtered accurately.
- Typing `--` or part of an option name and pressing Tab: accurate option suggestions appear.
- Typing an option that expects a value and pressing Tab: appropriate values are suggested.
- Pressing Tab with the cursor in the middle of a line: completion replaces the current token without truncating trailing text.
- Pressing Tab multiple times: the candidate list does not duplicate or hang.
- Choosing a value with spaces or special characters: the shell quotes/escapes properly so the command parser parses it back accurately.

If the IntelliJ Terminal tool window has its own Bash, Zsh, or PowerShell completion, distinguish terminal emulator popups from completion provided by Spring Shell. Test in a standalone OS terminal to confirm whether candidates come from the application or the OS shell.

## Testing Colors, Unicode, and Layout

Run commands with colorful output, tables, or progress indicators. Test both with and without ANSI support.

### Colors and Escape Sequences

- Foreground/background colors render accurately and reset after each message.
- Bold, dim, or other styles do not bleed unintentionally into subsequent output.
- When the terminal lacks color support, the application still outputs readable text.
- When output is redirected to a file, the file contains no stray escape sequences if non-interactive mode requires plain text.
- Do not assume all terminals support the same color count or control sequences.

JLine exposes terminal type and capabilities so the application can select how to render. When using colors or cursor control, check capabilities first and provide fallbacks for minimal terminals.

### Unicode and Vietnamese

Test strings such as:

```text
Nguyễn Thị Ánh — Processed successfully
Path: C:\Users\An\Documents\báo-cáo.txt
Status: Pending confirmation
```

Check Vietnamese diacritics, combining characters, wide characters, and emoji if the product uses them. A string can be properly UTF-8 encoded yet occupy different column counts depending on the terminal/font; inspect actual alignment and line wrapping visually rather than comparing only byte counts or Java character lengths.

### Window Size and Line Wrapping

Test at least three sizes: narrow window, standard window, and wide window. Resize the terminal while the application is running.

- The prompt does not overwrite prior output.
- Tables do not silently drop critical columns.
- Long lines wrap cleanly and the cursor stays at a predictable position.
- Progress bars or TUI screens redraw to fit the new dimensions.
- When the terminal is too narrow, the application switches to a simpler layout or notifies clearly.

JLine provides APIs to read terminal dimensions and listen for resize events. If the application uses Spring Shell full-screen components, also test screen switching, content updates, and exiting back to the prompt.

## Testing Ctrl+C, Ctrl+D, and Terminal Restoration

Interrupting an application is part of the CLI experience. Test at different moments:

1. While the prompt is waiting for a command.
2. While a long-running command is executing.
3. While entering a multi-line value or confirmation.
4. While a progress indicator or TUI is displayed.

After Ctrl+C, the application should stop the operation per policy, release resources, and return the terminal to normal input state. Re-verify:

- Subsequent typed characters echo properly.
- The cursor has not disappeared.
- Colors are not stuck on.
- New lines are not written at the wrong position.
- Another command can run in the same terminal session.

Ctrl+D usually signals EOF in Unix-like terminals; Windows console and shell behavior can differ. Test on target operating systems instead of assuming both keys mean the same thing. If the application changes terminal attributes or enters raw mode, it must restore them even when a command is interrupted or throws an exception.

## Distinguishing Interactive Terminals from Redirected Output

A CLI can be invoked directly, through a pipe, or with output redirected to a file. These environments must not receive the same interactive UI:

```bash
java -jar target/customer-cli.jar customer-list
java -jar target/customer-cli.jar customer-list > customers.txt 2>&1
```

The first command runs directly in a terminal. The second redirects stdout/stderr to a file; the application should not wait for Tab, confirmation prompts, or move the cursor inside redirected output.

In Spring Shell 4.0.4, interactive mode is enabled by default even when process arguments are provided. To run a one-shot command in automation environments, configure non-interactive mode in the corresponding profile:

```yaml
# application-batch.yml
spring:
  shell:
    interactive:
      enabled: false
```

Example activating the profile in PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "batch"
java -jar .\target\customer-cli.jar customer-list
```

In Bash:

```bash
SPRING_PROFILES_ACTIVE=batch java -jar target/customer-cli.jar customer-list
```

With Spring Shell 3.x, verify the runner defaults of your minor version before applying this configuration; default interactive/non-interactive behavior changed across 3.x releases.

In Bash, you can inspect the exit code after redirection:

```bash
java -jar target/customer-cli.jar customer-list > run.log 2>&1
status=$?
printf 'exit=%s\n' "$status"
```

In PowerShell:

```powershell
java -jar .\target\customer-cli.jar customer-list *> .\run.log
$LASTEXITCODE
```

If a command requires interactive confirmation, provide an option such as `--yes` or require the user to run in interactive mode per the application contract. Never leave a command waiting indefinitely for input in CI or when stdin is piped.

Test both cases: interactive terminal and non-interactive/redirection. Machine-readable output such as JSON or CSV must never have prompts, colors, or progress bars mixed into the same data stream.

## Testing in Docker, WSL, and SSH

The application may run inside containers or SSH sessions. Distinguish sessions with a pseudo-terminal (PTY) from stream-only sessions.

Docker example:

```bash
docker run --rm -it customer-cli:latest
```

`-i` keeps stdin open; `-t` allocates a pseudo-terminal. To test non-interactive execution, run without `-t` and pass an explicit command:

```bash
docker run --rm customer-cli:latest customer-list
```

With SSH, `ssh -t host` requests a pseudo-terminal; `ssh host command` normally runs the command without an interactive PTY by default. Test the exact deployment pattern your users follow.

In WSL, Git Bash, or remote terminals, verify the JDK, encoding, terminal type, and paths. Do not assume Windows host environment variables or terminal providers match the Linux environment inside WSL/containers.

## IDEs Remain Useful When Using the Right Window

You do not need to drop the IDE from your workflow. Use each window for its intended purpose:

| Tool | How to Open | Role |
|---|---|---|
| IntelliJ Run | Run a Run/Debug configuration | Debug commands, view logs, inspect startup errors |
| IntelliJ Terminal | `View \| Tool Windows \| Terminal` or `Alt+F12` | Open PowerShell/Bash/Zsh in the integrated terminal emulator and run the artifact as from a shell |
| External terminal | Windows Terminal, PowerShell, macOS Terminal, iTerm2, GNOME Terminal... | Final testing in a standalone terminal environment |

IntelliJ IDEA includes an integrated terminal emulator running an OS shell; this is a helpful development tool. Nevertheless, JLine documentation notes that some IDE consoles do not support full terminal features. Therefore, if an issue appears only in an external terminal or only in the IDE Run console, compare the environments and capabilities instead of assuming the app is broken.

## Terminal Acceptance Test Suite

Use the following table as a checklist for each release:

| Area | Action | Expected Result |
|---|---|---|
| Startup | Run JAR from a terminal outside the IDE | App starts with the right profile and runner |
| Prompt | Enter commands and options | Prompt renders reliably with no dropped characters |
| Line editing | Home/End, Left/Right, Backspace/Delete | Edits occur at the exact position |
| History | Up/Down | Recalls previous commands accurately |
| Completion | Tab on commands, options, and values | Correct suggestions and token insertion |
| Unicode | Vietnamese output and wide characters | No encoding errors, no broken layout |
| ANSI | Colors, styles, and resets | Displays properly or falls back to plain text |
| Resize | Shrink and enlarge window | Tables, prompts, and TUIs adjust automatically |
| Signal | Ctrl+C at prompt and during execution | Cancels cleanly and restores the terminal |
| EOF | Ctrl+D or closing stdin | App exits according to contract |
| Redirection | Write stdout/stderr to files | No interactive prompts or inappropriate control sequences |
| PTY | Run in Docker/SSH with and without PTY | Selects the right interactive/non-interactive behavior |
| Exit code | Run succeeding and failing commands | Process returns the proper code to the calling shell |

Record the OS, terminal emulator, shell, JDK, Spring Shell version, terminal type, and window dimensions when reporting bugs. These details make issues reproducible instead of merely writing "terminal looks misaligned".

## Automated Testing Does Not Replace a Real Terminal

Spring Shell provides test support to verify commands, output, and certain interactions in a test environment. These tests are ideal for verifying logic and automated regressions, yet they do not fully replicate a user's terminal emulator, fonts, code pages, key mappings, PTY, and signal handling.

Split testing into three tiers:

1. **Unit tests:** verify command logic, formatters, parsers, or services with mock data.
2. **Shell integration tests:** use Spring Shell's test client to verify command registration, output, and supported interactive flows.
3. **Terminal acceptance tests:** run the real artifact from an OS terminal and exercise keyboard/resize/signal interactions like a user.

You do not need to repeat the entire manual test suite after every tiny edit. Run unit/integration tests frequently; run terminal acceptance tests for terminal-dependent features, before releases, or when changing the JDK, Spring Shell, JLine, OS, or terminal emulator.

## Common Errors

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Run console works but external terminal fails | Differences in TTY, terminal type, encoding, or native terminal provider | Re-run using the artifact and capture the real terminal environment |
| Tab or arrow keys do not work | JVM did not receive an interactive terminal or line reader/provider failed | Run in a terminal with a TTY; check JLine and active runner |
| Screen shows `\u001B` or raw escape sequences | Terminal does not support ANSI control sequences or output is redirected | Check capabilities and switch to plain text when non-interactive |
| Table columns are misaligned | Different Unicode display widths, terminal widths, or fonts | Test wide characters and resizing; compute display width rather than UTF-16 code units |
| Cannot type or cursor vanishes after Ctrl+C | Terminal attributes/raw mode were not restored | Restore attributes in finally/shutdown path and handle signals |
| App hangs in CI | Command waits for input when stdin is not a TTY | Provide non-interactive options and avoid prompts in automation |
| Docker run shows no prompt | Container lacks a PTY or interactive runner is disabled | Use `-it` when a REPL is needed; pass explicit commands for batch |
| Terminal displays broken Vietnamese accents | Incompatible encoding/code page/font | Check locale, code page, and process/terminal encodings |
| IntelliJ Terminal and Windows Terminal behave differently | Different terminal engine, shell, environment, or capabilities | Record both configurations and verify on the target environment |

## Pre-Release Verification Workflow

1. Build the artifact and run it with `java -jar` from an OS shell.
2. Record the JDK, Spring Shell/JLine version, OS, shell, terminal type, and encoding.
3. Test prompt, line editing, history, and completion.
4. Test colors, Unicode, line wrapping, and resizing.
5. Test Ctrl+C, EOF, and terminal restoration.
6. Run commands with redirected output and confirm no stray prompts or ANSI codes appear.
7. Check process exit codes for both succeeding and failing commands.
8. If supporting Docker/SSH/WSL, test both PTY and non-PTY environments.
9. Compare results against the IDE Run console and IDE Terminal to isolate differences.
10. Document the environment and reproduction steps if bugs are found.

Testing in a real terminal catches defects that unit tests or the IDE Run window cannot expose: unrecognized keys, unrendered colors, tables broken by resizing, signals leaving the terminal in a bad state, or an app blocking for input in a pipeline. It is an essential step to confirm the CLI works properly in the environment users will actually use.

## References

- [Spring Shell 4.0.4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html): interactive/non-interactive modes and choosing `JLineShellRunner` or `SystemShellRunner`.
- [Spring Shell 3.4.3 — InteractiveShellRunner API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/InteractiveShellRunner.html): JLine-based interactive runner in the 3.x line.
- [JLine 3.x — Terminal](https://jline.org/versions/3.x/docs/terminal/): system terminal, input/output, terminal size, signals, terminal type, and capabilities.
- [JLine 3.x — Troubleshooting](https://jline.org/versions/3.x/docs/troubleshooting/): system terminal creation errors, non-interactive environments, IDE console limitations, and ANSI output.
- [IntelliJ IDEA — Terminal](https://www.jetbrains.com/help/idea/terminal-emulator.html): distinguishing the Terminal tool window from other IDE windows, supported shells, and the integrated terminal emulator.
- [Spring Shell 3.4.3 — ShellTestClient API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/test/ShellTestClient.html): testing interactive and non-interactive sessions in tests.
