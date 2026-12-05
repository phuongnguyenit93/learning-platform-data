# Reading Additional Input with the Terminal API

## 1. When Does a Command Need to Prompt for More Data?

Normally, Spring Shell receives input directly on the command line through options and arguments. For example:

~~~text
project create --name demo --profile prod
~~~

This approach works well when the user already knows the values to pass, when the command runs in a script, or when the command line will be saved for later execution.

Some operations need to ask for additional information after the command starts, such as:

- Asking the user whether they really want to delete a project.
- Requiring a reason before locking an account.
- Asking for the target environment name after selecting a project.
- Requesting a line of notes or a final confirmation.
- Capturing a control key in a custom terminal UI.

Spring Shell 3.4 provides `CommandContext.getTerminal()` so commands can access the terminal currently used by the shell. From `Terminal`, the application can use JLine `LineReader` to read a whole line with a prompt and line editing, or use `Terminal.reader()` when low-level character reading is needed.

Only prompt for additional data when the command is running in an interactive session. For scripts or CI, required values should be passed via options, arguments, or configuration so the process does not stall waiting for a user.

## 2. Obtaining the Terminal from Command Context

In Spring Shell 3.4, `CommandContext` has a `getTerminal()` method returning `org.jline.terminal.Terminal`. Commands using the new annotation model or programmatic registration can accept `CommandContext` to access the terminal of the current invocation.

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.command.annotation.Command;

@Command(command = "project prompt")
public String promptProject(CommandContext context) {
    Terminal terminal = context.getTerminal();
    terminal.writer().println("Preparing to prompt for additional information");
    terminal.writer().flush();
    return "Terminal is ready";
}
~~~

`CommandContext` is the context of a single command execution. Besides the terminal, it lets you read parsed option values and registration metadata. You should not create a new `Terminal` with `TerminalBuilder` inside a command when the application already has a terminal managed by Spring Shell; creating a second terminal can read from a different input stream or compete with the active shell.

### With Legacy `@ShellMethod`

If the application still uses the legacy annotation model of Spring Shell 3.x, you can inject the `Terminal` bean provided by JLine auto-configuration:

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands {

    private final Terminal terminal;

    public ProjectCommands(Terminal terminal) {
        this.terminal = terminal;
    }

    @ShellMethod(key = "project terminal-info")
    public String terminalInfo() {
        return "Terminal type: " + terminal.getType();
    }
}
~~~

These two ways of obtaining the terminal serve two different command models. If using `@Command` or a target function, get the terminal from `CommandContext`; if using `@ShellMethod`, inject `Terminal` into the bean. Both use the Spring-managed terminal.

## 3. Using JLine LineReader to Prompt for a Line

`Terminal.reader()` is a low-level reader. If you need to ask for a line of text with a prompt, handle line-editing keys, and receive the result after the user presses Enter, use JLine's `LineReader`.

Create a `LineReader` bound to the current terminal:

~~~java
import org.jline.reader.LineReader;
import org.jline.reader.LineReaderBuilder;
import org.jline.terminal.Terminal;

LineReader lineReader = LineReaderBuilder.builder()
        .terminal(terminal)
        .build();

String owner = lineReader.readLine("Owner name: ");
~~~

`LineReader` provides a much better line-input experience than reading characters manually: users can type, delete, move the cursor, and finish with Enter. The `readLine(prompt)` method returns the string without the trailing newline character.

Example command asking for a deployment reason:

~~~java
import org.jline.reader.EndOfFileException;
import org.jline.reader.LineReader;
import org.jline.reader.LineReaderBuilder;
import org.jline.reader.UserInterruptException;
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.command.annotation.Command;

@Command(command = "project deploy-confirm")
public String confirmDeploy(CommandContext context) {
    LineReader reader = LineReaderBuilder.builder()
            .terminal(context.getTerminal())
            .build();

    try {
        String reason = reader.readLine("Deployment reason: ").trim();
        if (reason.isEmpty()) {
            return "Deployment reason is required";
        }

        deploymentService.deploy(reason);
        return "Deployment request submitted";
    }
    catch (UserInterruptException ex) {
        return "Operation cancelled by user";
    }
    catch (EndOfFileException ex) {
        return "Input ended; deployment aborted";
    }
}
~~~

`deploymentService` is an application service injected into the command. The example checks for an empty string before calling the service and handles two common cases separately: the user interrupts with Ctrl+C and input ends with EOF, typically Ctrl+D on Unix-like terminals.

`UserInterruptException` and `EndOfFileException` belong to `org.jline.reader`. Define explicit behavior when the user cancels or input ends; do not treat these cases as a valid empty string.

## 4. Reading Multiple Additional Values in One Command

The same `LineReader` can be used to ask multiple questions in sequence. This is useful when an operation has several optional pieces of information not passed on the command line.

~~~java
import org.jline.reader.EndOfFileException;
import org.jline.reader.LineReader;
import org.jline.reader.LineReaderBuilder;
import org.jline.reader.UserInterruptException;
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.command.annotation.Command;

@Command(command = "workspace configure")
public String configureWorkspace(CommandContext context) {
    LineReader reader = LineReaderBuilder.builder()
            .terminal(context.getTerminal())
            .build();

    try {
        String name = reader.readLine("Workspace name: ").trim();
        String region = reader.readLine("Region [ap-southeast-1]: ").trim();

        if (region.isEmpty()) {
            region = "ap-southeast-1";
        }
        if (name.isEmpty()) {
            return "Workspace name cannot be empty";
        }

        workspaceService.configure(name, region);
        return "Configured workspace " + name;
    }
    catch (UserInterruptException ex) {
        return "Cancelled workspace configuration";
    }
    catch (EndOfFileException ex) {
        return "Insufficient data; configuration not saved";
    }
}
~~~

The example assumes `workspaceService` has been injected. Both values are collected before calling the service. If a step is cancelled or EOF occurs, the command exits without saving a partial configuration.

When there are multiple fields, validate all data in memory before writing. If you need a wizard with choices, validation, and navigation between steps, components such as `StringInput`, `ConfirmationInput`, or `ComponentFlow` are usually better suited than building sequential prompts yourself.

## 5. Masked Input

JLine `LineReader` supports the `readLine(prompt, mask)` overload. If `mask` is a character such as `'*'`, JLine displays the masking character instead of what the user types:

~~~java
String accessCode = reader.readLine("Access code: ", '*');
~~~

If `null` is passed, characters are displayed normally. If the NUL character (`'\0'`) is passed, input is not echoed to the terminal.

Masking characters only changes display. The returned value is still a `String`; the application must still protect it from logs, command history, exception messages, and output. Never log secret values or print them back to the screen.

For sensitive data with strict security requirements, prefer retrieving secrets from a secret manager or protected environment variables rather than asking users to type them directly. The `InputReader.readPassword()` API returning `char[]` was introduced in Spring Shell 4.0; do not confuse that API with `CommandContext.getTerminal()` in Spring Shell 3.4.

## 6. Using Terminal.reader() to Read Characters Directly

When you need to capture a single key, such as in a minimal menu or `y`/`n` confirmation, you can access `NonBlockingReader` from `terminal.reader()`.

~~~java
import java.io.IOException;

import org.jline.terminal.Terminal;
import org.jline.utils.NonBlockingReader;

private int readCharacter(Terminal terminal) throws IOException {
    NonBlockingReader reader = terminal.reader();
    return reader.read();
}
~~~

`NonBlockingReader` is a reader owned by the terminal. `read()` returns the character code or `-1` on EOF; the API also provides read operations with a timeout. Although the class is named non-blocking reader, a plain `read()` call can still wait for input. If you need a line-input experience, do not use this API to rebuild a line editor; use `LineReader`.

Example confirmation using a line:

~~~java
private boolean confirmWithLine(Terminal terminal) {
    LineReader reader = LineReaderBuilder.builder()
            .terminal(terminal)
            .build();
    String answer = reader.readLine("Continue? [y/N] ").trim();
    return answer.equalsIgnoreCase("y");
}
~~~

For typical yes/no confirmations, use `LineReader` to read the whole line; if you read a single character directly in canonical mode, the remainder of the line (including Enter) may remain in the input stream and affect the next read. If you want immediate response on a single key press without pressing Enter, switch the terminal to raw mode and restore its attributes after reading.

## 7. When an Immediate Single Key Is Needed: Raw Mode

In canonical mode, the terminal processes input line by line. In raw mode, input can be received character by character; the terminal also changes how echo and signals are handled. JLine provides `Terminal.enterRawMode()` to switch modes and returns the original `Attributes`.

~~~java
import java.io.IOException;

import org.jline.terminal.Attributes;
import org.jline.terminal.Terminal;

private int readSingleKey(Terminal terminal) throws IOException {
    Attributes original = terminal.enterRawMode();
    try {
        terminal.writer().print("Press any key to continue: ");
        terminal.writer().flush();
        return terminal.reader().read();
    }
    finally {
        terminal.setAttributes(original);
        terminal.writer().println();
        terminal.writer().flush();
    }
}
~~~

Restoring attributes in `finally` is mandatory. If the command throws an exception or is cancelled without restoring the terminal, echo, line editing, or Ctrl+C handling may break in subsequent commands.

Raw mode disables some special terminal processing. Therefore, Ctrl+C may be read as data instead of being converted into a signal; the application must decide how to handle it if necessary. Do not use raw mode just to prompt for a line of text. `LineReader` already manages line editing and appropriate terminal modes for line input.

## 8. Do Not Close Spring-Managed Terminals or Readers

`Terminal` is created and managed by Spring Shell/JLine according to the lifecycle of the application context. `terminal.reader()` and `terminal.writer()` are streams owned by the terminal.

Do not call:

~~~java
terminal.close();
terminal.reader().close();
terminal.writer().close();
~~~

inside a regular command. Closing them can cause the shell to lose the ability to read input or write output for subsequent commands. Only close the terminal where its lifecycle is owned, typically when the application context shuts down.

Similarly, do not create multiple independent readers reading from the same terminal at the same time. Two readers reading from the same input stream can steal data from each other. When a command is reading additional input, ensure only one control flow performs terminal reads.

## 9. Distinguishing Additional Input from Options and Arguments

Not every piece of data should be requested via prompts. Choose the input mechanism based on how the command is used:

| Need | Appropriate Approach |
|---|---|
| Required value when running in a script | Option or argument. |
| Value with a sensible default | Option with a default value. |
| A confirmation question in an interactive session | `LineReader.readLine(...)` or `ConfirmationInput`. |
| Several additional input fields | `LineReader` or `ComponentFlow`. |
| Selecting from a list | `SingleItemSelector` or corresponding component. |
| Capturing a control key | `Terminal.reader()`; raw mode if immediate response is needed. |
| Secrets requiring secure management | Secret manager or protected secret source; never log values. |

If a command always needs a value, prefer declaring a required option. Prompts should only be a supplementary step when the user is genuinely interacting with a terminal.

## 10. Avoiding Hanging Scripts on Interactive Prompts

A command can work fine in a REPL yet hang in a pipeline because it waits on `readLine()` while no user is typing. That is why interactive and non-interactive use cases must be clearly separated.

For example, a command can accept `--reason`; if the option is absent, only prompt when the application allows interactivity:

~~~java
import org.jline.reader.LineReader;
import org.jline.reader.LineReaderBuilder;
import org.springframework.shell.command.CommandContext;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command(command = "project deploy")
public String deploy(
        @Option(longNames = "reason") String reason,
        CommandContext context) {

    String finalReason = reason;
    if (finalReason == null || finalReason.isBlank()) {
        if (!promptingEnabled) {
            return "Missing --reason; pass a value when running non-interactively";
        }

        LineReader reader = LineReaderBuilder.builder()
                .terminal(context.getTerminal())
                .build();
        finalReason = reader.readLine("Deployment reason: ").trim();
    }

    if (finalReason.isBlank()) {
        return "Deployment reason cannot be empty";
    }

    deploymentService.deploy(finalReason);
    return "Deployment request submitted";
}
~~~

`promptingEnabled` is an application boolean configuration and `deploymentService` is an injected service. Do not assume prompting is possible solely because a `Terminal` object exists; the terminal might be attached to redirected input or have no interactive user. Decide explicitly based on runner mode or application configuration.

For automation, commands should return a clear error when a required option is missing instead of waiting indefinitely. If confirmation is needed in scripts, provide an explicit option such as `--yes` and clearly define its effect.

## 11. Handling Cancellation, EOF, and Input Read Errors

When reading additional input, distinguish these situations:

- The user enters a valid string and presses Enter.
- The user presses Ctrl+C to cancel the current operation.
- Input ends, such as Ctrl+D or a closed pipe.
- The reader throws an I/O error.
- Data is entered but fails validation.

With `LineReader`, handle `UserInterruptException` and `EndOfFileException` explicitly. With `NonBlockingReader`, check for `-1` for EOF and handle `IOException`. Do not swallow exceptions and proceed to call services with empty values.

If the operation already started mutating data before prompting for more input, consider transactions or redesign the flow to finish collecting and confirming all inputs before applying mutations. Cancelling a prompt should not leave unexpected partial state.

## 12. Testing Commands That Read Additional Input

Tests should verify both results and cancellation behavior:

1. Valid additional input is passed accurately to the service.
2. Empty or malformed input is rejected before calling the service.
3. Ctrl+C terminates the operation as specified without calling the service.
4. EOF is not misinterpreted as a valid empty string.
5. Prompts do not appear in non-interactive mode.
6. Terminal attributes are restored after raw mode reads, even when an exception occurs.
7. Subsequent commands continue reading from and writing to the terminal normally.
8. Consecutive commands do not lose characters due to multiple readers reading the same terminal.
9. Sensitive values do not appear in logs, output, or command history.

With `ShellTestClient`, test commands inside a shell test context and supply input via an interactive session appropriate for the Spring Shell version's test harness. For raw-mode key reading, supplement unit tests with pseudo-terminal or real terminal emulator tests because ordinary unit tests do not fully simulate terminal attributes and signals.

## 13. Common Pitfalls

**Using `Scanner(System.in)` inside a command:** a scanner can compete with JLine because both read from the same input stream. Use the current `Terminal` and JLine `LineReader`.

**Using `Terminal.reader()` to read a long sentence:** the low-level reader provides no line editing. Use `LineReader.readLine(prompt)`.

**Forgetting to flush the prompt:** the user may not see the question before the application waits for input. Call `terminal.writer().flush()` when printing prompts manually via the writer; `LineReader` manages its own prompt.

**Not handling Ctrl+C or EOF:** the command may terminate unexpectedly or use incomplete data. Catch the corresponding JLine exceptions and stop before mutating state.

**Closing the reader or terminal:** breaks input/output for subsequent commands. Let Spring Shell manage the terminal lifecycle.

**Not restoring raw mode:** the terminal may continue without echo or fail to process Enter normally. Always restore `Attributes` in `finally`.

**Prompting in scripts:** the command can wait forever. Use options/arguments or explicit non-interactive configuration.

**Assuming masked input makes a secret safe:** characters are only hidden on screen; the value is still a `String`. Do not log, save in history, or redisplay the secret.

## 14. API Selection Workflow

1. Check whether the value can be received via an option or argument.
2. If a single-line prompt is needed, retrieve `Terminal` from `CommandContext` or inject the terminal for legacy `@ShellMethod`.
3. Build a `LineReader` using `LineReaderBuilder` bound to the current terminal.
4. Call `readLine(prompt)` and handle `UserInterruptException`, `EndOfFileException`.
5. Validate input before calling services or writing data.
6. If a single key is needed, use `terminal.reader()`; only enable raw mode when immediate response is truly necessary.
7. If terminal attributes were changed, restore them in `finally`.
8. Never close the terminal or reader managed by Spring Shell.
9. Do not prompt when running non-interactively; require callers to pass data on the command line.
10. Test on pseudo-terminals and in real script environments.

## Conclusion

In Spring Shell 3.4, commands can obtain the terminal via `CommandContext.getTerminal()` or inject `Terminal` when using legacy `@ShellMethod`. To prompt for an extra line, use JLine `LineReaderBuilder` and `LineReader.readLine(...)`; to read characters directly, use `Terminal.reader()` with `NonBlockingReader`. Only switch to raw mode when immediate key handling is required, and always restore `Attributes` in `finally`. Never close the Spring-managed terminal, never let multiple readers read from the same terminal concurrently, and never prompt in automated flows. For sensitive data, character masking does not replace secure secret management.

## References

- [Spring Shell 3.4.3 – Command Context](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/commandcontext.html)
- [Spring Shell 3.4.3 API – CommandContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandContext.html)
- [Spring Shell 3.4.3 – Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [JLine 3 – Line Reader](https://jline.org/versions/3.x/docs/line-reader/)
- [JLine 3 – Terminal](https://jline.org/versions/3.x/docs/terminal/)
- [JLine 3 – Terminal Attributes](https://jline.org/versions/3.x/docs/advanced/terminal-attributes/)
- [JLine 3 – Non-blocking Input](https://jline.org/versions/3.x/docs/advanced/non-blocking-input/)
- [Spring Shell 4.0 API – InputReader](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/InputReader.html)
