# Distinguishing stdout, stderr, and Interactive Output

A Spring Shell application can run as a REPL where users enter multiple commands, or execute a single command and exit so scripts and CI can consume the result. The same message might be displayed on a terminal, written to standard output, or sent to standard error. Choosing the wrong channel can corrupt JSON/CSV, mix logs into displayed tables, or mislead automation into treating a failed command as successful.

When designing output, distinguish three concepts:

- **stdout (standard output):** the primary data stream that callers can read, redirect to a file, or pipe into a pipeline.
- **stderr (standard error):** the stream dedicated to errors, warnings, and diagnostic information.
- **Interactive output:** content rendered in the terminal such as prompts, questions, status updates, tables, notifications, and results read by a human user during a shell session.

Spring Shell 3.1.6 uses JLine Terminal and the ResultHandler mechanism to present command results. This lesson uses that version as its API baseline while explaining how to keep machine-readable data separate from interactive presentation.

## 1. Why Must Output Channels Be Distinguished?

Consider a command that exports a list of projects in JSON format:

~~~text
project list --format json
~~~

A script may save stdout to a file and parse it:

~~~bash
project-cli project list --format json > projects.json
jq '.[] | .name' projects.json
~~~

If the application prints the Spring Boot banner, startup logs, or a line like "Loading projects..." to the same stdout, the JSON file becomes invalid. The script fails even though the command queried the data properly.

Conversely, if all results are written to stderr, a human user can see them on the terminal, yet a pipeline fails to receive the expected data.

In a REPL, users need prompts, confirmation questions, and progress messages. That content should be drawn in the terminal in coordination with JLine rather than written arbitrarily to a global stream.

Therefore, output must be designed around the **caller's intent**:

| Intent | Appropriate Channel |
|---|---|
| Primary results for script processing | stdout |
| Pure JSON or CSV | stdout |
| Syntax or business errors in a single-command CLI | stderr or a suitably configured result handler |
| Diagnostic logs | Log file or logging system |
| Prompts and questions in a REPL | Terminal/JLine |
| Tables, progress, and interactive notices | Terminal/JLine |
| Exit code | Process exit status in non-interactive mode |

Do not choose a channel solely because content "looks like an error" or "looks like a result." Look at how the caller needs to consume it.

## 2. Java Process stdout and stderr

The JDK provides two global streams:

- **System.out:** standard output.
- **System.err:** standard error.

Example:

~~~java
System.out.println("Project created: 101");
System.err.println("Cannot connect to database");
~~~

When launched from an OS shell, callers can redirect each stream independently:

~~~bash
project-cli project create --name inventory-api \
  > result.txt \
  2> diagnostics.log
~~~

In this example, primary results go to result.txt, while errors and diagnostics go to diagnostics.log.

You can pipe stdout while keeping stderr visible on the terminal:

~~~bash
project-cli project list --format json | jq '.[]'
~~~

Or merge both streams:

~~~bash
project-cli project list > combined.log 2>&1
~~~

With 2>&1, stderr is redirected to the same destination as stdout. This is helpful when saving all output for investigation, but unsuitable if stdout must remain clean JSON/CSV.

### 2.1. The Streams Do Not Determine Command Success or Failure

Writing a line to stderr does not automatically make a process return a non-zero exit code. Similarly, writing an error message to stdout does not automatically fail the process.

Callers typically inspect both:

- stdout/stderr contents to understand the outcome.
- Exit code to determine whether the command succeeded.

In a shell script:

~~~bash
project-cli project show --id 999 > result.txt 2> error.txt
status=$?

if [ "$status" -ne 0 ]; then
  cat error.txt >&2
  exit "$status"
fi
~~~

Do not rely on the presence or absence of text in stderr as the sole rule for determining success.

## 3. How Does Spring Shell Handle Command Results?

In Spring Shell, a command method can return a value. That result goes through the shell's result-handling mechanism, typically coordinated by **ResultHandlerService** and implementations of **ResultHandler**.

Legacy annotation example:

~~~java
@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod(
            key = "project show",
            value = "Show a project.")
    public String show(@ShellOption("--id") Long id) {
        ProjectSummary project = projectService.getProject(id);

        return """
                ID: %d
                Name: %s
                Status: %s
                """.formatted(
                project.id(),
                project.name(),
                project.status());
    }
}
~~~

The method returns the content. Spring Shell receives the result and passes it to an appropriate result handler for display. This fits when a command produces a result ready to present after processing completes.

Spring Shell 3.1.x also includes **DefaultResultHandler**. This is the fallback handler for objects without a dedicated handler; it prints **Object.toString()** to standard output. Other handlers may use JLine Terminal to render terminal-styled content.

Crucially, **returning a value and writing directly to a stream are two distinct ways of emitting results**. If you both return a string and write the same content via the Terminal writer, the user may see duplicated output.

## 4. Using Terminal.writer() for Interactive Output

Spring Shell 3.1.6 recommends using JLine **Terminal** to write content to the console when a command needs direct control over display. **Terminal.writer()** returns a **PrintWriter**.

Example:

~~~java
import java.io.PrintWriter;

import org.jline.terminal.Terminal;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class MaintenanceCommands {

    private final Terminal terminal;

    public MaintenanceCommands(Terminal terminal) {
        this.terminal = terminal;
    }

    @ShellMethod(
            key = "maintenance refresh",
            value = "Refresh application data.")
    public void refresh() {
        PrintWriter writer = terminal.writer();

        writer.println("Refreshing application data...");
        writer.flush();

        // Perform required work.
        // ...

        writer.println("Refresh completed.");
        writer.flush();
    }
}
~~~

Use Terminal when a command needs to:

- Write multiple lines during processing.
- Display status before work completes.
- Update interactive content.
- Coordinate with Spring Shell prompts or components.
- Flush explicitly so content appears immediately.

**Terminal.writer()** is the writer of the JLine-managed terminal. It is the shell's display channel, **not a dedicated API for writing stderr**. Do not assume everything written to this writer will be routed to standard error.

### 4.1. Writing via CommandContext in Programmatic Registration

For commands registered with **CommandRegistration**, a consumer target receives **CommandContext**. The context provides the Terminal:

~~~java
@Bean
CommandRegistration statusCommand() {
    return CommandRegistration.builder()
            .command("system status")
            .withTarget()
                .consumer(ctx -> {
                    PrintWriter writer = ctx.getTerminal().writer();

                    writer.println("System is ready");
                    writer.flush();
                })
                .and()
            .build();
}
~~~

A consumer returns no result. It writes content directly through the Terminal writer.

If you use a function target, the return value becomes the command result and goes through result handling. Choose a function when returning data; choose a consumer when you need direct output control or perform an action with no return value.

## 5. When Should You Use System.out and System.err?

Spring Shell 3.1.6 allows using **System.out** directly since it is a standard JDK stream. However, the documentation recommends the JLine Terminal writer when writing to the shell console.

You can apply the following guidelines:

| Output Mechanism | Appropriate Use Case |
|---|---|
| Command return value | Command results processed by Spring Shell |
| Terminal.writer() | Interactive output or command content written directly to the terminal |
| System.out | Primary process data in simple/non-interactive CLIs, with result handling accounted for |
| System.err | Diagnostics or process-level errors in non-interactive mode |
| Logging framework | Technical logs, traces, debug, and operational telemetry |
| Custom ResultHandler | Result types needing custom formatting or routing |

Inside a running REPL, writing directly to System.out or System.err can interfere with prompts, tables, or screens managed by JLine. In that environment, prefer the Terminal writer or result handling.

In a one-shot command, System.out and System.err can be useful because the OS caller redirects them independently. Still, verify how Spring Shell renders return values to avoid duplicate output.

## 6. Keeping stdout Clean for JSON and CSV

When a command supports machine-readable output, stdout should contain only the published payload.

Example command returning JSON:

~~~java
@ShellComponent
public class ProjectExportCommands {

    private final ProjectService projectService;

    public ProjectExportCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod(
            key = "project export",
            value = "Export projects as JSON.")
    public String export() {
        return projectService.exportJson();
    }
}
~~~

Callers can save the result:

~~~bash
project-cli project export > projects.json
~~~

Content that must not leak into JSON stdout:

- Spring Boot banner.
- Startup logs.
- Lines like "Starting export...".
- Spinners or progress bars.
- Warnings outside the schema.
- Stack traces.
- Interactive prompts.

If progress notices are needed, send them to logging or stderr per contract. If logging is needed, redirect logs to a file:

~~~yaml
logging:
  file:
    name: logs/project-cli.log
~~~

To disable console logging and protect stdout, Spring Shell 3.1.6 recommends configuring:

~~~yaml
logging:
  pattern:
    console: ""
  file:
    name: logs/project-cli.log
~~~

You can disable the Spring Boot banner when commands require pure machine-readable output:

~~~yaml
spring:
  main:
    banner-mode: "off"
~~~

After configuring, still run the real process and inspect stdout. Do not assume stdout is clean merely from adding properties.

## 7. Using stderr for Diagnostics in Non-Interactive Commands

In single-command CLIs, stderr is generally right for error messages aimed at the caller or operator.

Example:

~~~java
public void reportFailure(String message) {
    System.err.println("ERROR: " + message);
}
~~~

However, with Spring Shell commands, prefer exception handling/result handling when errors belong to command processing. This keeps messages and exit codes managed together. Note that messages in resolver results go through result handling for console display; they are not automatically sent to stderr. If the contract requires separate stderr, explicitly route diagnostics as shown in section 8.2.

If writing to stderr yourself, decide clearly:

- Does the command continue running or terminate?
- Which exit code will the process return?
- Should stdout stay empty on failure?
- Should a stack trace be printed or only a brief message?
- Should the full cause be logged to a file?

For example, a validation error might need only a single line:

~~~text
ERROR: Project name is required
~~~

Full stack traces belong in log files or debug mode. Do not force CLI users to read a long stack trace for ordinary input mistakes.

In an interactive REPL, writing directly to stderr can break screen layout. Use an exception resolver or a Terminal-aware result handler to present errors consistently with the shell.

## 8. Handling Exceptions with ResultHandler and CommandExceptionResolver

Spring Shell 3.1.6 passes unhandled exceptions through **ResultHandlerService** and then to **ResultHandler**. You can use **CommandExceptionResolver** to map exceptions to messages and exit codes.

Example resolver:

~~~java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

public class ProjectExceptionResolver
        implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof ProjectNotFoundException notFound) {
            return CommandHandlingResult.of(
                    "Project not found: " + notFound.getProjectId(),
                    3);
        }

        return null;
    }
}
~~~

Register the resolver as a bean:

~~~java
@Bean
ProjectExceptionResolver projectExceptionResolver() {
    return new ProjectExceptionResolver();
}
~~~

**CommandHandlingResult** can carry a message and an exit code:

~~~java
CommandHandlingResult result =
        CommandHandlingResult.of("Project not found", 3);
~~~

The exit code in CommandHandlingResult only takes effect when the shell runs in non-interactive mode. In a REPL, the user receives the error message and can continue entering other commands.

### 8.1. @ExceptionResolver in the Legacy Annotation Model

For commands declared with **@ShellComponent**, you can place an **@ExceptionResolver** method inside the component:

~~~java
@ShellComponent
public class ProjectCommands {

    @ShellMethod("Show a project.")
    public String show(@ShellOption("--id") Long id) {
        // ...
        return "Project details";
    }

    @ExceptionResolver
    public CommandHandlingResult handleNotFound(
            ProjectNotFoundException exception) {
        return CommandHandlingResult.of(
                "Project not found: " + exception.getProjectId(),
                3);
    }
}
~~~

A resolver can return:

- **String:** the message is printed to the console; Spring Shell 3.1.6 uses exit code 1.
- **CommandHandlingResult:** both message and exit code are specified explicitly.
- **void:** the exception is considered handled; the default exit code is 0 unless a separate exit code configuration applies.

The last point is crucial: if a resolver catches a failure and returns void without setting an error code, automation may receive exit code 0 and mistakenly assume the command succeeded.

### 8.2. When the Contract Requires Separate stderr in Non-Interactive Mode

`CommandHandlingResult` holds a message sent through Spring Shell's result handling, not a guarantee that the message goes to stderr. If a single-command CLI must keep stdout empty and emit diagnostics to stderr, you can explicitly write to `System.err` inside the resolver and return a result containing only the exit code:

~~~java
@Bean
CommandExceptionResolver projectExceptionResolver() {
    return exception -> {
        if (exception instanceof ProjectNotFoundException notFound) {
            System.err.println(
                    "Project not found: " + notFound.getProjectId());
            return CommandHandlingResult.of(null, 3);
        }
        return null;
    };
}
~~~

This pattern is intended for non-interactive mode, where process streams are redirected independently by the caller. In a REPL, prefer letting Spring Shell render errors through the Terminal/result handler; writing straight to stderr can intrude on the JLine-managed screen. When a resolver writes to stderr directly, do not also return the same message inside `CommandHandlingResult`, or the text may appear twice or on the wrong stream.

## 9. Distinguishing Displayed Errors from Exit Codes

An error may be styled in red, yet color does not determine process failure. Exit codes are determined by result/exception handling and only serve as the process outcome in non-interactive mode.

Spring Shell 3.1.6 has default mappings:

| Situation | Default Exit Code |
|---|---:|
| Option parsing failure | 2 |
| General error | 1 |
| Success | 0 |

You can customize mappings via CommandRegistration or use ExitCodeGenerator with Spring Boot integration.

Do not rely on message text to guess exit codes. Inspect both messages and process exit status.

A good CLI convention:

- 0: command completed successfully.
- Non-zero: command failed, invalid input, or unmet business precondition.
- stdout: primary result.
- stderr: diagnostics or process-level errors.
- Logs: detailed technical information.

## 10. Output in Interactive Mode

In a REPL, output targets the human user interacting with the shell. It may include:

- Current prompt.
- Input questions.
- Menu selections.
- Processing status.
- Command results.
- Warnings and error messages.
- Tables and colored content.

Example session:

~~~text
project-cli:> project create
Project name: inventory-api
Owner: platform

Creating project...
Created project 101: inventory-api

project-cli:>
~~~

Prompts and interactive components belong to the shell UI. When gathering input, use Spring Shell's components or input abstractions rather than reading System.in directly in a command. This keeps input, navigation keys, and terminal state under shell control.

Do not print progress using multiple System.out.println() calls while JLine controls the prompt. If status display is needed, use the Terminal writer or appropriate UI components.

### 10.1. Interactive Output Is Not Machine-Readable Output

A table formatted for human readers may include borders, colors, aligned columns, and headers. That is not a stable schema for script parsing.

If a command must support both human users and automation, offer a format option:

~~~text
project list --format table
project list --format json
~~~

- **table:** for terminal users.
- **json:** for scripts and other tools.

Do not try to make a single output string both look pretty in a terminal and serve as valid JSON/CSV.

## 11. Prompts and Input Must Match the Execution Mode

Spring Shell distinguishes interactive and non-interactive modes. A prompt may make sense in a REPL yet hang a script because nobody is there to answer.

Example:

~~~java
@ShellMethod("Delete a project.")
public String delete(@ShellOption("--id") Long id) {
    // Ask user for confirmation in REPL.
    // ...
    return "Deleted";
}
~~~

If the command is invoked from a script, require an explicit confirmation option:

~~~text
project delete --id 101 --force
~~~

The design must clarify:

- Does interactive mode ask for confirmation?
- Does non-interactive mode require --force?
- If the option is missing, does it return an error or reject the operation?
- Can prompting be disabled?
- What message and exit code are produced on rejection?

Do not use prompts as a substitute for validation. Non-interactive callers need to know exactly which options to pass.

## 12. Logging Can Clutter Shell Output

Spring Boot console logging can interleave with command output. In an interactive shell, startup logs or service logs can appear between prompts and results.

Spring Shell 3.1.6 recommends tuning logging for shell applications. You can disable console logging with an empty logging.pattern.console and write logs to a file:

~~~yaml
logging:
  pattern:
    console: ""
  file:
    name: logs/shell.log
  level:
    root: INFO
~~~

When debugging Spring Shell:

~~~yaml
logging:
  file:
    name: logs/shell.log
  level:
    org.springframework.shell: DEBUG
~~~

Guidelines:

- Use loggers for technical logs, never as a substitute for command output.
- Never log JSON/CSV payloads to the console when stdout carries primary data.
- Never write credentials, tokens, or sensitive data to logs.
- Separate INFO/WARN/ERROR levels according to operational purpose.
- Enable debug logging in diagnostic environments, not by default on every run.

If logs still appear on the console, inspect the actual logging configuration and process output; never assume loggers always write to stderr or stdout by a fixed rule.

## 13. Flushing and Buffering

**PrintWriter** and streams may buffer data. If a command writes status during a long operation, the user might not see the line just written until the buffer is flushed.

Example:

~~~java
PrintWriter writer = terminal.writer();

writer.println("Starting export...");
writer.flush();

// Perform export.

writer.println("Export completed.");
writer.flush();
~~~

Flushing is especially useful when:

- Displaying status before a long task.
- Writing prompts or questions awaiting a response.
- Sending output over a pipe a caller is actively waiting on.
- The command is about to finish right after writing.

Do not flush after every character or tiny write. Over-flushing can degrade performance. Flush at boundaries meaningful to the user.

## 14. Newlines, Encoding, and Stable Output

Output is a contract. For scripts, pay attention to:

- Encoding, usually UTF-8.
- Trailing newlines.
- Representation of null and empty strings.
- Decimal separator and locale.
- Date/time timezone.
- Field order in JSON or CSV columns.
- Whether ANSI colors are enabled.
- Unicode characters and display widths.

If a command emits JSON, use a JSON serializer instead of manual string concatenation. This avoids bugs escaping quotes, newlines, backslashes, and Unicode.

Do not do this:

~~~java
return "{\"name\":\"" + project.getName() + "\"}";
~~~

Use the serializer already available in the application:

~~~java
return objectMapper.writeValueAsString(projectSummary);
~~~

For CSV, use a library or writer with clear quoting and escaping rules. Do not assume commas inside a data field are safe with manual string concatenation.

## 15. ANSI Colors and Terminal Rendering

Colors help users spot status, but ANSI control codes can break parsing when output is redirected to a file.

Practical rules:

- Use colors and styling only for human-oriented output.
- JSON/CSV must contain no ANSI escape sequences.
- Never embed raw ANSI codes into business data.
- Use JLine/Spring Shell styling APIs when color is needed.
- Check output when stdout is redirected to a file.
- Provide a plain-text mode if automation needs uncolored output.

A log file or JSON payload containing sequences like ESC[31m can break parsers or show garbage characters. Test both interactive terminals and redirected output.

## 16. Testing Each Output Channel

A unit test calling a command method directly is not enough to verify output streams. Split testing into layers:

| Test Type | What to Verify |
|---|---|
| Command/service unit test | Return values and business rules |
| Shell test | Command registration, results, and interactive screen |
| Process integration test | Real stdout, stderr, and exit code |
| Script test | Stream redirection, pipelines, and failure behavior |

**ShellTestClient** and **ShellAssertions** are suitable for verifying output rendered inside the simulated shell. However, to verify OS-level process stdout/stderr, run the real executable and redirect the two streams separately.

### 16.1. Testing Processes with ProcessBuilder

Example:

~~~java
@Test
void commandWritesDataAndDiagnosticToSeparateStreams() throws Exception {
    Path stdout = tempDir.resolve("stdout.txt");
    Path stderr = tempDir.resolve("stderr.txt");

    Process process = new ProcessBuilder(
            javaExecutable,
            "-jar",
            cliJar.toString(),
            "project", "show",
            "--id", "999")
            .redirectOutput(stdout.toFile())
            .redirectError(stderr.toFile())
            .start();

    boolean completed = process.waitFor(10, TimeUnit.SECONDS);

    if (!completed) {
        process.destroyForcibly();
        process.waitFor(5, TimeUnit.SECONDS);
        fail("CLI did not finish before timeout");
    }

    int exitCode = process.exitValue();
    String out = Files.readString(stdout);
    String err = Files.readString(stderr);

    assertThat(exitCode).isEqualTo(3);
    assertThat(out).isEmpty();
    assertThat(err).contains("Project not found");
}
~~~

The example assumes the test provides tempDir, javaExecutable, cliJar, and JUnit/AssertJ imports. Exit code 3 is an illustrative contract; replace it with your application's actual code.

For the assertions of empty stdout and stderr containing the message to match the example, the tested process must run with the stderr-routing resolver from section 8.2, along with banner and console logging disabled as configured above. If using a resolver that returns a message inside CommandHandlingResult, the message flows through result handling and the test must inspect that configuration's actual console channel.

This test verifies three independent things:

1. Whether stdout holds the expected payload.
2. Whether stderr holds the expected diagnostics.
3. Whether the process returns the expected exit code.

Use a timeout so the test does not hang if the command fails to exit. If the process generates substantial output, redirect to files or consume both streams concurrently so pipes do not fill up.

## 17. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Structure |
|---|---|---|
| Using System.out.println() for all output | Cannot control REPL UI | Return results or use the Terminal writer |
| Writing errors to stdout | Scripts fail to parse output | Use error handling or stderr per contract |
| Writing everything to stderr | Pipelines never receive primary results | Keep primary data on stdout |
| Treating Terminal writer as stderr | Confuses terminal output with error stream | Distinguish process streams explicitly |
| Returning a string and also writing it via Terminal | Duplicated output | Pick one output path |
| Logging to console while exporting JSON | JSON becomes invalid | Log to files or separate streams |
| Printing stack traces for every input error | Hard-to-read output | Show concise messages, keep causes in logs |
| Prompting in non-interactive mode | Scripts may hang | Require explicit options or --force |
| Not flushing status output | Users think the command hung | Flush at display checkpoints |
| Embedding ANSI into JSON/CSV | Callers fail to parse | Separate terminal format from machine-readable format |
| Using a void exception resolver on failure | May return exit code 0 | Return CommandHandlingResult with an error code |

## 18. Output Design Workflow for a New Command

Before implementing a command, answer these questions:

1. Does the command run in REPL, non-interactive mode, or both?
2. Is the primary caller a human user or a script?
3. Is the primary result plain text, table, JSON, CSV, or a file?
4. Is the result returned through ResultHandler or written directly?
5. Is the Terminal writer needed to display status or prompts?
6. Which errors should be shown to the user?
7. Which diagnostics belong in stderr or log files?
8. Which exit codes represent success and each failure category?
9. Could any banner, log, or progress output pollute stdout?
10. Does output stay stable when redirected to a file or piped?
11. Should prompts, color, or interactive UI be disabled in scripts?
12. Which tests will verify screen output, streams, and exit codes?

Then write a brief contract for the command:

| Attribute | Example |
|---|---|
| Command | project export |
| Mode | Non-interactive |
| Input | --format json |
| stdout | JSON array |
| stderr | Connection errors and diagnostics |
| Exit code | 0 success, 1 general error |
| Prompt | No |
| Logging | File |
| Color | No |
| Test | Process test with both streams redirected |

## 19. Hands-On Exercise: Separating Results and Diagnostics

Create a project export command covering two cases:

- Success: emit JSON to stdout.
- Failure: emit no partial JSON, write the error message to stderr, and return a non-zero exit code.

Requirements:

1. Use a service returning DTOs or structured data.
2. Serialize data using ObjectMapper.
3. Have the command return results via result handling or use an output writer per your design.
4. Configure logging so it never intrudes on stdout.
5. Disable the banner in machine-readable mode.
6. Map exceptions to messages and exit codes using CommandExceptionResolver.
7. Write a shell test verifying command registration and displayed output.
8. Write a process test redirecting stdout/stderr separately.
9. Verify exit codes on success and failure.
10. Run the command through a pipe and verify the JSON parses cleanly.

Success scenario:

~~~bash
project-cli project export > projects.json 2> diagnostics.log
jq 'length' projects.json
~~~

Failure scenario:

~~~bash
project-cli project export > projects.json 2> diagnostics.log
status=$?

if [ "$status" -ne 0 ]; then
  echo "Export failed with code $status" >&2
  exit "$status"
fi
~~~

Do not merely assert that the terminal displays "Export completed." Verify payload, diagnostics, and exit codes on their proper channels.

## 20. Pre-Release Checklist

- [ ] Determined whether output targets human readers or machine parsers.
- [ ] Distinguished stdout, stderr, and JLine Terminal writer.
- [ ] Command return values flow through result handling.
- [ ] No duplicate returning and writing of the same content.
- [ ] JSON/CSV stdout contains no banner, logs, prompts, or ANSI codes.
- [ ] Diagnostics and errors have clearly defined channels.
- [ ] Logging does not pollute command output.
- [ ] Prompts appear only in appropriate modes.
- [ ] Non-interactive commands do not depend on interactive stdin.
- [ ] Terminal writer is flushed at needed checkpoints.
- [ ] Encoding, newlines, and output format are stable.
- [ ] Exception resolvers return proper exit codes on failure.
- [ ] No void resolver accidentally treats errors as success.
- [ ] Shell tests cover displayed content.
- [ ] Process tests verify stdout, stderr, and exit codes.
- [ ] Tested output under redirection and pipelines.

## 21. Conclusion

stdout, stderr, and interactive output serve different callers. stdout carries primary data for scripts or pipelines; stderr is for diagnostics and process-level errors; JLine Terminal writer handles content rendered inside an active shell.

In Spring Shell 3.1.6, commands can return results through the result-handling pipeline or write proactively via Terminal.writer(). Use System.out and System.err when working directly with process streams, but avoid arbitrary writes to global streams inside a REPL. Route technical logs to files or dedicated configuration so they do not clutter output.

In non-interactive mode, verify messages, stdout, stderr, and exit codes together. In interactive mode, verify prompts, tables, status updates, and terminal rendering. Separating these channels cleanly makes commands pleasant for humans and reliable in scripts and CI.

## References

- [Spring Shell 3.1.6 Reference: Writing to the Console](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1.6 Reference: Exception Handling and Exit Codes](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1.6 Reference: Logging](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1 API: CommandContext](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandContext.html)
- [Spring Shell 3.1 API: CommandHandlingResult](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandHandlingResult.html)
- [Spring Shell 3.1 API: CommandExceptionResolver](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandExceptionResolver.html)
- [Spring Shell 3.1 API: DefaultResultHandler](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/result/DefaultResultHandler.html)
- [Spring Shell 3.1 API: ResultHandler](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/ResultHandler.html)
