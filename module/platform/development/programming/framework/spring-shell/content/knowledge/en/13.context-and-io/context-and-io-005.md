# Behavior When There Is No Terminal or Input Has Ended

A Spring Shell application can run from a real terminal, an IDE Run window, a CI pipeline, cron, Docker, SSH, or a command with redirected stdin/stdout. In those environments, the application does not always have a terminal to display prompts and receive keystrokes. However, having no terminal does not mean having no input data: stdin can still receive content from a pipe or a file. Conversely, an open terminal can still send EOF when the user ends the input stream.

To prevent commands from hanging or mishandling data, distinguish four states: Spring Shell's interactive mode, the terminal's PTY capability, data available on stdin, and the EOF state. When you cannot prompt the user, the command must receive all required parameters via options/config/scripts or terminate with a clear message. When the data stream ends, the command must stop reading in time and process the received data according to the business contract.

## Distinguishing Terminal, PTY, stdin, and EOF

These concepts are related but not interchangeable:

| Concept | Meaning | Example |
|---|---|---|
| Terminal | Device/interface providing keyboard input and text display | Windows Terminal, macOS Terminal, GNOME Terminal |
| TTY/PTY | Operating system terminal interface; a PTY is a pseudo-terminal created by another program | SSH terminal, simulated terminal in tests, or container `-t` |
| stdin | Byte stream read by a process as standard input | Keyboard, redirected file, or pipe from another process |
| stdout | Standard output stream | Terminal or file receiving command results |
| stderr | Standard error stream | Terminal or file receiving diagnostic messages |
| EOF | Signal indicating the input stream has ended, with no more bytes to read | User sends EOF, file is fully read, or pipe writer closes the stream |
| Interactive mode | Spring Shell runner mode that keeps the shell session alive for further commands | REPL with prompt and history |
| Non-interactive mode | Runner that executes a command from startup arguments and exits | `java -jar app.jar customer-list` |

Common scenarios:

| Environment | Has PTY? | Can stdin have data? | Can prompt? |
|---|---:|---:|---:|
| OS terminal opened directly | Usually yes | Yes, from keyboard | Yes |
| IDE Run console | Varies by IDE, often lacks full terminal capabilities | May receive text | Should not assume |
| `cat file.csv \| java -jar ...` | No | Yes, from pipe | No |
| `java -jar ... < input.txt` | No | Yes, from file | No |
| CI job without terminal allocation | No | May have pipe/file or be empty | No |
| `docker run -it ...` | PTY allocated | Yes | Possible |
| `docker run ...` without `-t` | No | Possible if using pipe/redirect | No |
| Script file fully read | No PTY needed | Script provider reached end of file | No prompt needed |

Key point: `hasPty() == false` indicates there is no suitable interactive terminal; it does not prove stdin is empty. A pipe can hold millions of bytes even when the process has no PTY.

## Distinguishing InteractionMode and PTY Capability in Spring Shell 3.x

Spring Shell 3.x provides `ShellContext` so commands know which mode the shell is running in and whether the terminal has a PTY:

| API | Value | Meaning |
|---|---|---|
| `getInteractionMode()` | `INTERACTIVE` | The shell is running an interactive session and expects to stay alive for commands |
| `getInteractionMode()` | `NONINTERACTIVE` | The shell executes a command and exits |
| `hasPty()` | `true` | The terminal has a PTY and appropriate interactive capabilities |
| `hasPty()` | `false` | No PTY; for example, output is piped to a file or running in CI without a user |

These two pieces of information are independent. A runner may be configured as interactive while the launch environment provides no PTY. Conversely, a process may have a PTY while a command is invoked to run once and exit via a non-interactive flow.

Obtain `ShellContext` from `CommandContext`:

```java
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.context.ShellContext;

boolean canPrompt(CommandContext commandContext) {
    ShellContext shellContext = commandContext.getShellContext();
    return shellContext.getInteractionMode() == InteractionMode.INTERACTIVE
            && shellContext.hasPty();
}
```

Only invoke `ComponentFlow`, `StringInput`, selectors, or password prompts when `canPrompt(...)` returns `true`. Otherwise, obtain values from options/config/secret providers or report a helpful error. Do not rely on `getInteractionMode()` alone to decide whether keystrokes can be read.

`ShellContext.hasPty()` is documented in the Spring Shell 3.x API; check the Javadoc of your exact minor version if the application is on an older line. Do not infer terminal capability from whether the process has `System.in`.

## Choosing the Right ShellRunner

Spring Shell 3.x has three primary runners:

| Runner | Responsibility | When to Use |
|---|---|---|
| `InteractiveShellRunner` | Opens a REPL and takes commands from interactive input | Users interacting in a terminal |
| `NonInteractiveShellRunner` | Executes commands from process arguments without opening a REPL | Scripts, CI, cron, and one-shot commands |
| `ScriptShellRunner` | Reads a script filename starting with `@`, runs commands in the file, then exits | Batches of multiple commands |

Since Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. To enable interactive or startup script execution, configure them explicitly:

```yaml
spring:
  shell:
    noninteractive:
      enabled: true
    interactive:
      enabled: true
    script:
      enabled: true
```

Versions up to 3.2.x had different runner defaults: all three runners were enabled by default. Therefore, when upgrading from 3.2 to 3.3, check runner configuration rather than assuming REPL or `@script` will still run automatically.

### Running a Command Without a Terminal

With the non-interactive runner, the command is passed at startup:

```bash
java -jar customer-cli.jar customer-list --status ACTIVE --limit 20
```

The process executes the command and exits. There are no prompts to ask for missing options. Commands must validate parameters and return an instructive error if required data was not supplied.

### Running a Script File

`ScriptShellRunner` accepts an argument starting with `@` and treats the remainder as a script file path:

```bash
java -jar customer-cli.jar @release-check.shell
```

Example contents of `release-check.shell`:

```text
version
health-check --target staging
customer-count --status ACTIVE
```

The script file is the source of command lines; stdin remains a separate stream. When the script reaches the end of the file, the runner stops reading the script. Do not place prompts requiring keyboard input in the middle of a script if the goal is unattended execution.

Note: the built-in `script` command inside a REPL session and `ScriptShellRunner` handling `@file` arguments are two different invocation mechanisms. The `@file` runner must be enabled with `spring.shell.script.enabled=true` in Spring Shell 3.3.x.

## No Terminal, Yet stdin Still Has Data

An import command can receive CSV data via a pipe. In that case, the command line carries the command syntax and options, while stdin carries the file content:

```bash
cat customers.csv | java -jar customer-cli.jar customer-import --stdin
```

Or redirected from a file:

```bash
java -jar customer-cli.jar customer-import --stdin < customers.csv
```

For this to work reliably:

- Run the command with the non-interactive runner; do not let the JLine REPL read from the same stdin before the command.
- Define an explicit option such as `--stdin` so the command knows it owns the stdin stream.
- Do not display prompts or wait for Enter while reading from a pipe.
- Separate command results from machine-readable data; avoid printing banners or tables to stdout if the caller expects CSV/JSON.
- Define encoding, size limits, malformed-line handling, and empty-input policy.

Example reading stdin line by line in a command intended for non-interactive mode:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class CustomerImportCommands {

    private final CustomerImportService importService;

    CustomerImportCommands(CustomerImportService importService) {
        this.importService = importService;
    }

    @ShellMethod(key = "customer-import")
    public String importCustomers(
            @ShellOption(value = "stdin", defaultValue = "false") boolean fromStdin)
            throws IOException {

        if (!fromStdin) {
            throw new IllegalArgumentException(
                    "Please provide --stdin or use the --file option.");
        }

        int imported = 0;
        try {
            BufferedReader reader = new BufferedReader(
                    new InputStreamReader(System.in, StandardCharsets.UTF_8));
            String line;
            while ((line = reader.readLine()) != null) {
                if (line.isBlank()) {
                    continue;
                }
                importService.importLine(line);
                imported++;
            }
        } catch (IOException ex) {
            throw new IOException("Unable to read data from stdin.", ex);
        }

        if (imported == 0) {
            throw new IllegalArgumentException("stdin ended with no records.");
        }
        return "Imported " + imported + " records.";
    }
}
```

This example illustrates line-by-line reading, not a full CSV parser. `System.in` is used directly because the command is designed for a non-interactive process; do not use this same pattern in a REPL reading commands from stdin itself. The code does not close `System.in` so it avoids closing a process-owned stream before the application finishes. For large datasets, the service should process in batches and enforce memory limits.

## When stdin Ends: Understanding EOF Properly

EOF (End Of File / End Of Stream) is the state where a stream has no more data to read. It is not a blank line.

| Situation | Outcome |
|---|---|
| User presses Enter on an empty line | Receives a length-0 line; stream remains open |
| File has a trailing blank line | Reader receives the blank line, then can continue reading |
| File has been completely read | Next read returns EOF |
| Process writing to pipe closes output | Receiving reader sees EOF after buffered data is drained |
| User sends terminal EOF character | Terminal/reader signals end of input per terminal configuration |
| `Ctrl+C` | Interrupt/cancel signal; not EOF |

Do not use `line.isBlank()` to detect EOF. Use the return value or exception defined by the reading API.

### BufferedReader: EOF Returns null

With `BufferedReader.readLine()`, a `null` result means end of stream. The string `""` is a valid blank line:

```java
String line;
while ((line = reader.readLine()) != null) {
    if (line.isBlank()) {
        // Policy for blank lines, not EOF.
        continue;
    }
    process(line);
}
// Here the reader has exhausted all data.
```

After receiving `null`, do not repeat the read call in a `while (true)` loop without an exit condition. Doing so can cause the command to spin continuously without receiving further data.

### JLine LineReader: EOF Throws EndOfFileException

JLine 3 `LineReader.readLine(...)` can throw `EndOfFileException` when input ends; documentation uses Ctrl+D as an example. `UserInterruptException` indicates the user pressed Ctrl+C. Handle the two cases separately:

```java
import org.jline.reader.EndOfFileException;
import org.jline.reader.LineReader;
import org.jline.reader.UserInterruptException;

void runPrompt(LineReader reader) {
    while (true) {
        try {
            String line = reader.readLine("customer> ");
            processCommand(line);
        } catch (EndOfFileException eof) {
            // EOF: exit the REPL cleanly.
            return;
        } catch (UserInterruptException interrupted) {
            // Ctrl+C: cancel current operation or return to prompt per policy.
            cancelCurrentOperation();
        }
    }
}
```

The snippet above illustrates handling when managing `LineReader` directly; Spring Shell applications using runners may already handle the read loop and EOF at the framework level. Do not create an extra JLine read loop inside a command without a clear reason.

Which key sends EOF depends on the terminal, shell, and control-character configuration. On many POSIX terminals, Ctrl+D is typically VEOF; some Windows consoles use Ctrl+Z followed by Enter for redirected input. With JLine, active key bindings and providers can also alter behavior. Operational documentation should specify the exact key combination tested on the target environment rather than treating one key as universal.

## Distinguishing EOF, Ctrl+C, and I/O Errors

| Condition | Meaning | Appropriate Action |
|---|---|---|
| EOF | No more input data | Stop the read loop; complete or report incomplete input per contract |
| Ctrl+C / interrupt | User wants to cancel the operation | Cancel safely, release resources, and return to prompt/exit per policy |
| IOException | Error reading stream, device, or pipe | Stop operation, report technical error, and preserve processed data per transaction policy |
| Blank line | A record/line with no content | Skip, accept, or report validation error per data format |
| Timeout | No data within the specified interval | Apply separate timeout/cancel handling; do not treat as EOF while stream stays open |

Do not catch `Exception` and return success for every case. A normal EOF may be a valid end of file; an EOF before receiving required headers or records may represent incomplete input. That decision belongs to the command contract.

## Handling Prompts When There Is No PTY

Commands supporting both terminals and CI should have a clear fallback path. For example, a command lets users pick a file in interactive mode but requires `--file` when run automatically:

```java
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.context.InteractionMode;
import org.springframework.shell.context.ShellContext;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class ImportCommands {

    private final ImportPromptService promptService;

    ImportCommands(ImportPromptService promptService) {
        this.promptService = promptService;
    }

    @ShellMethod(key = "customer-import-file")
    public String importFile(
            @ShellOption(value = "file", defaultValue = ShellOption.NULL)
            String file,
            CommandContext commandContext) {

        ShellContext shellContext = commandContext.getShellContext();
        boolean canPrompt =
                shellContext.getInteractionMode() == InteractionMode.INTERACTIVE
                && shellContext.hasPty();

        if (file == null && !canPrompt) {
            throw new IllegalArgumentException(
                    "Missing --file. Example: customer-import-file --file customers.csv");
        }

        if (file == null) {
            file = promptService.askForFile();
        }

        validateReadableFile(file);
        importFromFile(file);
        return "Imported data from " + file;
    }

    private void validateReadableFile(String file) {
        // Validate path, read permission, and format.
    }

    private void importFromFile(String file) {
        // Call business service.
    }
}
```

The example uses `ShellOption.NULL` so the option can be omitted, allowing the method to be invoked and decide for itself whether it can prompt. If the parser requires the option before calling the method, the command never gets a chance to open a prompt. Use the optional syntax appropriate for your application's annotation model/version.

Do not pick a dangerous default value when there is no PTY. For destructive operations, production deployments, or data overwrites, require an explicit confirmation option such as `--yes` and still verify authorization/preconditions.

## JLine When stdin/stdout Are Redirected

JLine creates a system terminal based on the terminal the JVM was launched with. When the process runs with stdin/stdout attached to a pipe or file, JLine may fail to detect a TTY and fall back to a dumb terminal. In that case, line editing, completion, terminal size, and cursor control may not behave like a real terminal.

On POSIX, JLine can be configured to use `/dev/tty` to access the controlling terminal even when stdin/stdout are redirected:

```bash
java -Dorg.jline.terminal.devtty=true -jar customer-cli.jar
```

Only enable this fallback when the application genuinely needs to prompt the user over the controlling terminal while stdin/stdout carry other data. It does not conjure a terminal for a CI runner that has no controlling terminal, does not solve pipe EOF, and should not be used to force prompts in batch jobs.

If the goal is automated execution, choose `NonInteractiveShellRunner` and use arguments/files/pipes. If the goal is a REPL, launch from a terminal with a PTY. Do not try to fix every no-TTY issue by forcing `TERM=xterm` or enabling `/dev/tty`; declaring the wrong terminal type can cause the application to emit unsupported control sequences.

## Inspecting the Runtime Environment

On Linux/macOS, you can check whether stdin and stdout are terminals:

```bash
if [ -t 0 ]; then
  echo "stdin is a terminal"
else
  echo "stdin is redirected or piped"
fi

if [ -t 1 ]; then
  echo "stdout is a terminal"
else
  echo "stdout is redirected or piped"
fi

tty
```

`test -t 0` and `test -t 1` inspect two separate file descriptors. stdin can be a pipe while stdout is still a terminal, or vice versa. That is why a single check should not be used to deduce the entire environment.

In Java, `System.console() == null` is one sign that the JVM has no directly attached console, but it does not fully describe the state of every pipe/PTY. In Spring Shell 3.x, prefer `ShellContext.hasPty()` when deciding prompt capability; use dedicated stream checks when a command needs to read data.

Example checking both conditions in a command:

```java
ShellContext shellContext = commandContext.getShellContext();
boolean interactiveMode =
        shellContext.getInteractionMode() == InteractionMode.INTERACTIVE;
boolean terminalAvailable = shellContext.hasPty();

if (interactiveMode && terminalAvailable) {
    // Can use prompts, history, completion, and interactive components.
} else {
    // Require input via options, files, or pipes; do not wait for keyboard input.
}
```

## Testing No-Terminal and EOF Scenarios

Tests must cover both the state where there is no PTY yet stdin has data, and the state where stdin ends immediately from the start. Do not collapse both into a single "non-interactive" test.

| Scenario | What to Verify |
|---|---|
| Interactive + PTY | Prompt appears and command receives input |
| Interactive mode without PTY | Command does not invoke prompt; missing option returns guidance |
| Non-interactive + piped stdin data | Command reads all data and processes the exact record count |
| Non-interactive + empty stdin | Command reports empty input or completes 0 records per contract |
| File with blank lines | Blank lines are handled per policy; not treated as EOF |
| EOF after valid records | Stops reading and preserves committed results per transaction policy |
| EOF mid-record or missing required header | Reports incomplete data instead of pretending success |
| Ctrl+C while reading | Cancels operation, releases resources, and is not confused with EOF |
| Pipe producer error | I/O error is reported rather than turned into success |
| `@file` script finishes lines | Runner finishes reading script and process exits cleanly |
| Script with failing command | Exit/status follows the application's continue-or-halt policy |
| Redirected output | No prompts/ANSI codes printed into machine-readable output |
| Docker with `-it` and without `-t` | Interactive/non-interactive behavior works as intended |
| Terminal raw mode | Attributes are restored after EOF, interrupt, and exceptions |

In unit tests, use `StringReader("")` or `ByteArrayInputStream(new byte[0])` to simulate immediate EOF; use a stream with data followed by termination to simulate a pipe. In Spring Shell tests, use a non-interactive session to verify commands do not wait for keyboard input and an interactive session for prompt flows. Choose test APIs according to the Spring Shell minor version in use.

Example pure-Java reader test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.BufferedReader;
import java.io.StringReader;

import org.junit.jupiter.api.Test;

class InputReaderTests {

    @Test
    void emptyInputIsEofNotAnEmptyLine() throws Exception {
        BufferedReader reader = new BufferedReader(new StringReader(""));
        assertThat(reader.readLine()).isNull();
    }

    @Test
    void blankLineIsDataBeforeEof() throws Exception {
        BufferedReader reader = new BufferedReader(new StringReader("\n"));
        assertThat(reader.readLine()).isEmpty();
        assertThat(reader.readLine()).isNull();
    }
}
```

## Restoring the Terminal and Releasing Resources

If the application modifies terminal attributes directly, enters raw mode, or disables echo, it must restore the original state in `finally`. If the process exits while the terminal remains in raw mode, users may not see characters they type, the cursor may vanish, or Ctrl+C may not work as expected.

Example with JLine:

```java
import org.jline.terminal.Attributes;
import org.jline.terminal.Terminal;

void readRawInput(Terminal terminal) {
    Attributes original = terminal.getAttributes();
    try {
        Attributes raw = new Attributes(original);
        raw.setLocalFlag(Attributes.LocalFlag.ICANON, false);
        raw.setLocalFlag(Attributes.LocalFlag.ECHO, false);
        raw.setLocalFlag(Attributes.LocalFlag.ISIG, false);
        terminal.setAttributes(raw);
        // Read input in raw mode.
    } finally {
        terminal.setAttributes(original);
    }
}
```

This illustrates code that directly controls the terminal; if using JLine `LineReader` or a Spring Shell runner, let the library manage its own mode. Do not call `enterRawMode()` just to read a regular line.

Upon receiving EOF, Ctrl+C, or an I/O error, close application-owned files, sockets, and streams, and release locks/transactions appropriately. Do not close `System.in` inside a REPL command if the shell still needs it for subsequent commands.

## Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Command hangs in CI | Still calling prompts or interactive components without a PTY | Check `InteractionMode` and `hasPty()`; require options/config |
| `hasPty()` is false yet pipe has data | Confusing lack of PTY with empty stdin | Read stdin according to non-interactive contract |
| Command treats blank lines as EOF | Using `isBlank()` instead of checking `null`/EOF exception | Distinguish empty lines from end-of-stream |
| Read loop spins forever after EOF | Not exiting when `readLine()` returns `null` or not catching `EndOfFileException` | Terminate the read loop properly |
| Ctrl+C handled like EOF | Lumping interrupt and end-of-stream into one catch block | Handle `UserInterruptException` separately |
| REPL does not open after upgrading to 3.3.x | `InteractiveShellRunner` is no longer enabled by default | Enable `spring.shell.interactive.enabled=true` |
| `@script` does not run | `ScriptShellRunner` is not enabled | Enable `spring.shell.script.enabled=true` |
| JLine only shows dumb terminal | stdin/stdout redirected or terminal provider missing | Run in a terminal with PTY or choose non-interactive mode |
| `/dev/tty` fallback fails in CI | No controlling terminal to open | Use command arguments, script files, or pipes |
| Prompt consumes piped data | REPL and command both reading stdin | Designate one stdin owner; use non-interactive runner when command reads payload |
| CSV output contains prompts/banners | Command writes messages to stdout alongside data | Separate machine-readable output from diagnostic messages |
| Terminal cannot be typed into after exception | Raw mode/attributes were not restored | Save attributes and restore in `finally` |
| EOF mid-import still reports success | Missing check for required records/headers | Validate completeness before committing or report partial result |

## Workflow for Handling No-Terminal and EOF

1. Identify the runner to use: interactive REPL, non-interactive command, or script runner.
2. Check `InteractionMode` and `ShellContext.hasPty()` before opening prompts.
3. Decide whether the command reads data from options, files, pipes, or the terminal; never share stdin for two purposes.
4. When reading with `BufferedReader`, treat `null` as EOF; when using JLine, handle `EndOfFileException`.
5. Handle Ctrl+C/interrupt separately from EOF and I/O errors.
6. Specify clearly how empty input, blank lines, and mid-record EOF are handled.
7. Never wait for prompts in CI; if required data is missing, return an error with an invocation example.
8. Only enable `/dev/tty` fallback when there is a specific interactive reason on POSIX.
9. Restore terminal attributes and release resources on every exit path.
10. Test with a real terminal, populated pipe, empty pipe, finished script file, interrupt, and redirected output.

Having no terminal simply means you cannot rely on ordinary keyboard UI. Data can still arrive via stdin, files, or process arguments. EOF is the signal that the stream has ended. By keeping these two concepts separate and choosing the right ShellRunner, Spring Shell commands can run reliably in terminals, scripts, and CI without hanging or mishandling data.

## References

- [Spring Shell 3.3.4 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): `InteractiveShellRunner`, `NonInteractiveShellRunner`, `ScriptShellRunner`, and default changes since 3.3.x.
- [Spring Shell 3.3.0 API — ShellContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/context/ShellContext.html): `getInteractionMode()` and `hasPty()`.
- [Spring Shell 3.3.0 API — CommandContext](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandContext.html): retrieving `ShellContext` via `getShellContext()`.
- [Spring Shell 3.4.2 API — NonInteractiveShellRunner](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/NonInteractiveShellRunner.html): executing commands without entering an interactive shell.
- [Spring Shell 3.4.3 API — ScriptShellRunner](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/ScriptShellRunner.html): accepting `@file` arguments to run a script and exit.
- [Spring Shell 3.4.3 API — FileInputProvider](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/jline/FileInputProvider.html): `readInput()` returning `null` when data ends and requesting shell exit.
- [JLine 3.x — Line Reading](https://jline.org/versions/3.x/docs/line-reader/): `LineReader.readLine()`, `EndOfFileException`, `UserInterruptException`, and REPL read loops.
- [JLine 3.x — Terminal](https://jline.org/versions/3.x/docs/terminal/): system terminal, terminal capabilities, pipe redirection, and `/dev/tty` fallback.
- [JLine 3.x — Terminal Attributes](https://jline.org/versions/3.x/docs/advanced/terminal-attributes/): VEOF, VINTR, canonical/raw mode, and restoring attributes.
- [JLine 3.x — Troubleshooting](https://jline.org/versions/3.x/docs/troubleshooting/): non-interactive terminal limitations, terminal size, and terminal provider issues.
