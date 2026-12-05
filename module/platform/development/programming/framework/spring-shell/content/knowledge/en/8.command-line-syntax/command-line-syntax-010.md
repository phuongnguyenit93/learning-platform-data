# Multiline Input and Line Continuation Conditions When Terminal Supports It

A Spring Shell command can be long because it contains many options, paths, or descriptive strings. When entering commands in an interactive terminal, users can split a command across multiple lines for readability. Spring Shell combines JLine and the parser to detect when the current line is incomplete, display a secondary prompt, and wait for the remaining input before executing the command.

There are two common ways to continue a line: placing a backslash (`\`) at the end of a line or pressing Enter while a pair of quotes is still unclosed. When the complete command is sent to the parser, the lines are joined into a single command line; line breaks are replaced with spaces. Therefore, this is a way to break up command syntax, not a way to pass a literal multiline text string intact into a parameter.

Spring Shell supports command declaration, argument handling, validation, help, and autocompletion, while being able to run interactively or read commands from scripts. This article explains how to enter multiline input, the conditions required for a terminal to display a continuation prompt, how to use continuation in scripts, and how to handle environments that do not support interactive sessions.

After this lesson, you will be able to:

- Split a long command across multiple lines using `\` at the end of a line.
- Continue typing while inside a quoted string.
- Distinguish command line continuation from passing text data containing newlines.
- Identify the requirements for JLine and the interactive runner.
- Write command scripts with continuation and troubleshoot common errors.

## 1. Two concepts to distinguish

In a command, there are two very different kinds of line breaks:

- **Syntactic line continuation:** splitting a long command across multiple lines for easier typing. Spring Shell joins the parts together before execution.
- **Data containing newlines:** a parameter that genuinely needs to contain newline characters, such as email body text or multi-paragraph prose. Command continuation does not preserve newlines as data.

For example, the following command is written across three lines:

```text
shell:>customer create --name "Nguyen An" \
> --email an@example.com \
> --status ACTIVE
```

Syntactically, the shell processes this equivalently to a single line:

```text
customer create --name "Nguyen An" --email an@example.com --status ACTIVE
```

The lines are joined with spaces. Only then does the parser split the command name, options, and values to map them to Java parameters.

```mermaid
flowchart TD
    A[User enters part of a command] --> B{Continuation marker or unclosed syntax?}
    B -- Yes --> C[Display secondary prompt]
    C --> D[Read next line]
    D --> B
    B -- No --> E[Complete command buffer]
    E --> F[Join parts into complete input]
    F --> G[Parse, bind, and execute command]
```

## 2. First way: placing `\` at the end of a line

When a command is too long, put a backslash at the end of the line and press Enter. Spring Shell continues reading the rest instead of executing immediately.

```text
shell:>report export --from 2026-01-01 --to 2026-12-31 \
> --format csv \
> --output "reports/annual report.csv"
Report exported.
```

In this example:

1. The first line ends with `\`, signaling that the command continues.
2. The secondary prompt `>` indicates the shell is waiting for the next part.
3. The second line also ends with `\`, so the shell keeps waiting.
4. The last line has no continuation marker, so the entire command is submitted for processing.

When typing at the secondary prompt, supply only the remaining part of the command. Do not repeat the command name on each line unless it is actually an argument or value to pass.

### Example with a multi-option command

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ReportCommands {

    @ShellMethod(key = "report export", value = "Export report by date range.")
    public String export(
            @ShellOption("--from") String from,
            @ShellOption("--to") String to,
            @ShellOption("--format") String format,
            @ShellOption("--output") String output) {
        return "Received request to export " + format + " from " + from
                + " to " + to + " at " + output;
    }
}
```

The command above can be invoked on one line or across multiple lines:

```text
report export --from 2026-01-01 --to 2026-12-31 --format csv --output report.csv
```

```text
report export --from 2026-01-01 \
> --to 2026-12-31 \
> --format csv \
> --output report.csv
```

Both input styles pass the same set of values to the `export()` method.

### Rules for placing the continuation character

- Place `\` at the end of the line to join; keep it as the very last character, with no trailing whitespace or content after it.
- Only lines that continue should have `\`; omit it on the final line to end the command.
- Use the secondary prompt to verify that the shell is still waiting for input.
- If you accidentally press Enter without a continuation marker and the syntax is already complete, the command may execute immediately. Wait for the result and then enter a new command.
- Avoid ending a line with `\` simply because a path value contains a backslash; the parser may interpret it as a continuation marker.

## 3. Second way: continuing when quotes are unclosed

Spring Shell can also keep reading when the user presses Enter inside a string opened with single or double quotes. JLine recognizes that the string is incomplete and displays the corresponding secondary prompt.

Example with double quotes:

```text
shell:>customer note --id 42 --text "Customer requested
dquote> a callback tomorrow morning"
Note saved.
```

Example with single quotes:

```text
shell:>message send --text 'Please prepare
squote> the documents before the meeting tomorrow'
Message sent.
```

`dquote>` and `squote>` are examples of secondary prompts while inside a string with the corresponding quote character. Input must continue until the quote is closed. When the command is submitted, line breaks are treated as spaces, so the received value is equivalent to:

```text
Customer requested a callback tomorrow morning
```

### Using quotes to protect whitespace

Quotes also serve to keep words containing spaces together as a single value. For example:

```text
customer create --name "Nguyen An"
```

If a name contains spaces without quotes, the parser may split it into multiple tokens. You can use single or double quotes; if you need to include the enclosing quote character inside the content, escape it according to the active version's parser rules.

## 4. Secondary prompts show what the shell is waiting for

In an interactive session, secondary prompts help users understand why pressing Enter has not executed the command yet:

| Illustrative prompt | Cause | How to continue |
|---|---|---|
| `>` | Previous line ended with `\` | Enter the next part; omit `\` on the last line. |
| `dquote>` | Inside a string opened with `"` | Continue the content and close with `"`. |
| `squote>` | Inside a string opened with `'` | Continue the content and close with `'`. |

The name and formatting of secondary prompts depend on JLine, the parser, and shell configuration. The key point is that the buffer is incomplete, so the shell has not dispatched it as a command invocation yet.

If you make a mistake and want to cancel what you are typing, use the interrupt or line-clear action supported by your terminal/JLine, typically `Ctrl+C` to cancel the current input. This key may behave differently while a command is running; test it in your development environment to see how your terminal handles it.

## 5. Conditions for multiline input in an interactive terminal

Interactive continuation depends on the input reading path, not just the command content. Typical prerequisites include:

1. **The application runs the interactive runner.** Spring Shell must enter the interactive loop rather than accepting a command from startup arguments and exiting.
2. **Input is read through JLine.** The interactive runner uses JLine for line reading and editing, detecting incomplete syntax, and displaying secondary prompts.
3. **The terminal supports interactive input sessions.** The terminal emulator or console must transmit Enter keys, keyboard input, and prompt output. If stdin is redirected from a pipe or lacks a TTY, interactive behavior may not exist.
4. **The parser preserves incomplete syntax state.** The parser must recognize a trailing escape or an unclosed quote. If the application replaces the default parser, re-test both scenarios.

### Configuring the interactive runner in Spring Shell 3.3.x

Starting in Spring Shell 3.3.x, only `NonInteractiveShellRunner` is enabled by default. If the application needs an interactive prompt, enable the interactive runner in configuration:

```yaml
spring:
  shell:
    interactive:
      enabled: true
```

If you also use the script runner, configure script separately:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    script:
      enabled: true
```

Versions prior to 3.3.x have different runner defaults. When upgrading, verify `spring.shell.interactive.enabled` and `spring.shell.script.enabled` rather than inferring behavior from the Spring Boot version.

### Running in containers, IDEs, or automated environments

An application may work normally on a developer's local terminal yet lack continuation when run in CI, a container, or an IDE console. The usual cause is that the environment does not allocate an interactive terminal or the application selects the non-interactive runner.

- When running in a container, allocate a TTY and interactive stdin if you want to use JLine like a real terminal.
- When running in CI or piping input, prefer passing complete single-line commands or using a script file.
- When running from an IDE, check whether its console supports interactive input and secondary prompt updates.
- If the application starts with a command-line argument to execute directly, distinguish non-interactive mode from an interactive REPL session.

## 6. Line continuation in script files

Spring Shell can read multiple commands from a file via the built-in `script` command or `ScriptShellRunner`. In a script file, a line ending with `\` is joined with the next line before the command is executed.

Example contents of `reports.shell`:

```text
// Export annual report
report export --from 2026-01-01 \
  --to 2026-12-31 \
  --format csv \
  --output reports/annual.csv

report list --limit 10
```

Lines ending with `\` belong to the same command. The `report list` line starts the next command. In scripts, line joining is handled by the input provider reading the file; no user interaction with a secondary prompt is needed.

Spring Shell 3.3.x documents the built-in `script` command that reads a file and replays each command; lines ending with `\` trigger continuation. If using `ScriptShellRunner` to launch a script via runner, enable `spring.shell.script.enabled` according to your version's configuration. The built-in `script` command and `ScriptShellRunner` are two different ways of running scripts; check `help script` and runner configuration to see which one your application uses.

### Scripts vs. OS shell multiline commands

Distinguish three places that can receive `\`:

| Where input is entered | Who handles continuation? | Notes |
|---|---|---|
| Inside the Spring Shell prompt | JLine and Spring Shell's parser | Use `\` at end of line or leave a string unclosed. |
| Inside a script file read by Spring Shell | Spring Shell's input provider/script runner | Lines ending with `\` are joined with the next line. |
| OS terminal before Spring Shell starts | Bash, PowerShell, or another OS shell | Syntax depends on the host shell, e.g., PowerShell uses backtick for continuation. |

If you are typing `java -jar app.jar ...` at a PowerShell prompt, line continuation is handled by PowerShell before Java receives arguments. Once the application displays the `shell:>` prompt, command input rules belong to Spring Shell. Do not mix the syntax of the two shell layers.

## 7. Line continuation does not preserve newlines inside values

Continuation is meant for splitting long commands into readable lines. It is not a mechanism for entering multi-paragraph content with literal newlines preserved.

Example:

```text
shell:>message send --text "First line
dquote> Second line"
```

The received value is equivalent to:

```text
First line Second line
```

If business logic requires preserving line breaks, choose a different data-passing approach:

- Accept a file path via an option such as `--file`, then have the command read the raw file contents.
- Use a dedicated interactive command to read multiple lines until an application-defined terminator is reached.
- Use an explicit encoding for newlines, such as `\n` in a string, and decode it inside the command if the input contract allows.
- Use a script file or data file instead of trying to cram multi-paragraph text into one command line.

Example of designing a command that reads content from a file:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class MessageCommands {

    @ShellMethod(key = "message import", value = "Read message content from a file.")
    public String importMessage(@ShellOption("--file") String filePath) throws IOException {
        String content = Files.readString(Path.of(filePath), StandardCharsets.UTF_8);
        return "Read " + content.length() + " characters.";
    }
}
```

With this approach, file contents retain their newline characters. Check file access permissions and handle I/O errors according to application requirements.

## 8. Parser and customization capabilities

Spring Shell 3.x provides `ExtendedDefaultParser` in package `org.springframework.shell.jline`. This parser integrates with JLine and exposes configuration methods:

- `setQuoteChars(...)` and `getQuoteChars()` to configure quote characters.
- `setEscapeChars(...)` and `getEscapeChars()` to configure escape characters.
- `setEofOnEscapedNewLine(...)` to control whether the parser treats an escaped newline as EOF.
- `setEofOnUnclosedQuote(...)` to control whether the parser treats an unclosed quote as EOF.

These setters are parser-level APIs. If an application replaces the parser or changes how `LineReader` is constructed, verify both the line-reading flow and how the parser signals that input is still incomplete. Changing the parser without checking secondary prompts can leave users unaware that more input is expected or cause commands to be dispatched prematurely.

Do not replace the parser just to make long commands easier to read. Trailing `\` and in-quote continuation already cover most needs. Customize only when product syntax requires different rules and you have integration tests covering both interactive terminals and scripts.

## 9. Common errors and fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| Enter executes the command immediately | Line has no trailing `\` and quotes are closed | Add a continuation marker or keep the command on one complete line. |
| Secondary prompt does not appear | Not running interactive runner, stdin is not a TTY, or custom parser terminates the line immediately | Enable interactive runner, provide an interactive terminal, and check the parser. |
| `\` does not continue the line | Characters or whitespace follow `\`, or the parser was changed | Put `\` at the very end of the line and test with the default parser. |
| Shell keeps waiting even after full input | A quote remains unclosed or a trailing escape is still present | Close the quote, remove extra escapes, or cancel the current buffer. |
| Parameter content loses line breaks | Continuation replaces line breaks with spaces | Read content from a file or use a separate multiline input protocol. |
| Script stops mid-command | Continued line is missing `\` or line endings behave unexpectedly | Inspect the file contents and ensure each continued line ends with `\`. |
| Behavior differs between local machine and CI | One environment has a TTY while the other uses pipes/non-interactive runner | Use scripts or single-line input in CI; test interactive mode separately. |
| Windows path makes the shell wait for more input | Trailing `\` in the path is treated as continuation | Wrap the path in quotes and ensure the last character on the line is the closing quote. |

## 10. Checklist before releasing a CLI

- Long commands can be entered on a single line or using continuation.
- `\` is placed at the end of lines to be continued.
- Strings with spaces are quoted, and unclosed quotes trigger secondary prompts in interactive mode.
- The application enables the interactive runner when an interactive terminal is required.
- The application has a non-TTY execution option, usually single-line commands or scripts.
- Scripts are tested with continued lines followed by subsequent commands.
- Data requiring preserved newlines is passed via files or a dedicated input mechanism.
- Custom parsers, if any, are tested with escaped newlines and unclosed quotes.
- Spring Shell syntax is not confused with continuation syntax in Bash, PowerShell, or other OS shells.

## 11. Hands-on exercise

Create a `deployment create` command that accepts `--name`, `--environment`, `--version`, and `--description`.

1. Invoke the command on a single line.
2. Split the command across three lines using `\`.
3. Split the command by opening double quotes for `--description`, pressing Enter, and closing the quotes on the next line.
4. Observe the secondary prompts and explain why the command was not executed on intermediate lines.
5. Save the command into a script file, use `\` for line continuation, and run the script.
6. Try running the application in an environment without a TTY and explain why secondary prompts do not appear.
7. If the description must preserve real newlines, move the description text to a file and replace the option with `--description-file`.

When finished, compare the joined input from line continuation with the contents of a multiline file to identify which approach preserves newline characters.

## References

- [Spring Shell 3.0 – Interacting with the Shell](https://docs.spring.io/spring-shell/docs/3.0.0-M1/site/reference/htmlsingle/): continuation with `\`, continuation on unclosed quotes, and JLine behavior in interactive sessions.
- [Spring Shell 3.3.4 – Script](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/script.html): lines in a script file ending with `\` are joined with the next line.
- [Spring Shell 3.3.4 – Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): interactive, non-interactive, and script runners; configuration to enable runners.
- [Spring Shell 3.3.0 – ExtendedDefaultParser API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/jline/ExtendedDefaultParser.html): configuring quotes, escapes, and how the parser handles newlines.
- [JLine – Line Reader](https://jline.org/versions/3.x/docs/line-reader/): JLine's line reading, editing, and multiline input mechanism.
