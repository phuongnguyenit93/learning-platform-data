# Separating Logs, Colors, and Progress Messages from the Data Stream

A CLI often both generates data for another program to process and needs to display operational information for users. For example, a command exporting JSON needs to write JSON to `stdout`, while startup logs, warnings, errors, and loading progress need to be shown separately. If everything is mixed into the same stream, a pipe like `| jq` or redirection `> report.json` will receive logs, ANSI colors, and progress spinners as well, rendering the data invalid.

This lesson belongs to the **Scripting and Automation** chapter. It focuses on splitting `stdout` and `stderr`, using Spring Shell's output writer, routing logging, controlling ANSI colors, displaying progress in the terminal, and testing output when run through pipes or CI.

After this lesson, you will be able to:

- Distinguish command data, diagnostic logs, and progress indicators.
- Use `CommandContext.outputWriter()` to write output via Spring Shell's mechanism.
- Route logs to `stderr` or files to keep `stdout` clean.
- Redirect and combine streams using shell syntax.
- Disable ANSI colors when output is redirected to files or pipelines.
- Choose progress indicators suitable for terminals and non-interactive mode.
- Test data output and diagnostic messages separately.

## Three Types of CLI Output to Separate

Before picking an output API, classify which content belongs in each category:

| Content type | Example | Appropriate destination |
| --- | --- | --- |
| Result data | JSON, CSV, ID list, exported file content | `stdout` or the command's output writer |
| Diagnostic logs | Connection start, retries, exceptions, elapsed time | Logging framework; typically routed to `stderr` or a file |
| UI signals | Spinner, progress bar, colors, loading status | Terminal/TUI; never placed in machine-readable data |

A command exporting JSON should emit exactly one JSON document on its primary output. `INFO` logs, warnings, and progress must not appear inside `{}` blocks or between CSV rows. Likewise, ANSI escape sequences used to colorize the terminal are not business data and must not be written into JSON/CSV files.

Basic stream model:

```mermaid
flowchart LR
    A[Command] --> B[Data output]
    A --> C[Diagnostic logs]
    A --> D[Terminal progress]
    B --> E[stdout / Shell output]
    C --> F[stderr or log file]
    D --> G[TTY / TUI]
    E --> H[Pipe, file, or next program]
```

## Process stdout and stderr

The JVM provides two standard streams commonly used by CLIs:

- `System.out` is the standard output stream. Shells typically redirect this stream into a file or pipe it to the next command in a pipeline.
- `System.err` is the standard error stream. This stream can be displayed separately on the terminal or redirected independently of standard output.

Bash example:

```bash
java -jar report-cli.jar report export --format json \
  > report.json \
  2> report.log
```

In the command above, `report.json` receives stdout and `report.log` receives stderr. Consumers can process the JSON file without stripping log lines.

By default, pipes pass stdout to the next program:

```bash
java -jar report-cli.jar report export --format json \
  2> report.log \
  | jq '.items[]'
```

`jq` receives only data from stdout. Logs are redirected to `report.log`. If you want to watch logs directly on the terminal, omit `2> report.log`; stderr is still shown separately while stdout flows through the pipe.

You can redirect both streams to the same file with `2>&1`:

```bash
java -jar report-cli.jar report export --format json \
  > combined.log 2>&1
```

This combines output for troubleshooting and is not appropriate when a file must contain pure JSON/CSV data. When using `2>&1`, logs and data go into the same stream.

On Windows Command Prompt, the redirection syntax `>`, `2>`, and `2>&1` has the same meaning. In PowerShell, native stream redirection behavior varies by version; when separating stderr of a native process, check the running PowerShell version and test with a small command before using it in a production pipeline.

## Writing Output via CommandContext

In Spring Shell 4.x, `CommandContext` provides a `PrintWriter` via `outputWriter()`. This is the approach recommended by the Spring Shell documentation for writing output to the shell:

```java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;

class ReportCommands {

    @Command(name = "report export")
    public void export(CommandContext context) {
        context.outputWriter().println("{\"status\":\"ok\"}");
        context.outputWriter().flush();
    }
}
```

`CommandContext.outputWriter()` writes through Spring Shell's output abstraction. This fits command output and lets Spring Shell's testing utilities capture the content. Calling `System.out.println()` directly writes straight to the JDK stream and may bypass the output writer managed by the shell or test client.

A command can also return a value; Spring Shell prints the return value to shell output. For structured data, produce consistent output—such as one JSON document or one CSV table—and write it through the writer or return the serialized string.

### Command Outputting Data and Diagnostic Logs

The example below uses SLF4J for logging and `CommandContext` for data:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;

class ReportCommands {

    private static final Logger log =
        LoggerFactory.getLogger(ReportCommands.class);

    private final ReportService reportService;

    ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @Command(name = "report export")
    public void export(CommandContext context) {
        log.info("Starting report generation");

        String json = reportService.exportJson();
        context.outputWriter().println(json);
        context.outputWriter().flush();

        log.info("Report generated successfully");
    }
}
```

In this example, JSON is the primary data; the two log messages are operational information. Logging must be configured so logs do not pollute stdout when the command is used in a pipeline.

`CommandContext` provides a single `PrintWriter outputWriter()` for command output and does not provide a separate `errorWriter()`. Therefore, use a logging framework with an appender routed appropriately for diagnostic logs. For simple errors in a plain Java program, `System.err` can be used directly; in Spring applications, loggers are usually easier to manage for levels, formatting, files, and lifecycle.

## Routing Logs to stderr

Spring Boot configures console logging by default. When command output is redirected to a file or pipeline, console logs may appear alongside data output depending on how the appender is configured. A clean separation is to route Logback's console appender to `System.err`.

For an application using Logback, create `src/main/resources/logback-spring.xml`:

```xml
<configuration>
    <include resource="org/springframework/boot/logging/logback/defaults.xml"/>

    <appender name="STDERR" class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>${CONSOLE_LOG_PATTERN}</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
```

This appender writes logs to stderr. When running:

```bash
java -jar report-cli.jar report export --format json \
  > report.json \
  2> report.log
```

`report.json` receives the command output, while `report.log` receives the application logs. This configuration applies to Logback and Spring Boot; if using Log4j2 or JDK logging, configure the corresponding appender/handler.

### Writing Logs to a File

Spring Boot can write logs to a file using `logging.file.name` or `logging.file.path`:

```yaml
logging:
  file:
    name: logs/report-cli.log
```

When `logging.file.name` is set, Spring Boot writes logs to the file while still potentially keeping console logging active. If you want to log only to a file and not to the console, disable console logging:

```yaml
logging:
  console:
    enabled: false
  file:
    name: logs/report-cli.log
```

You can adjust log levels per package or on the root logger:

```yaml
logging:
  level:
    root: WARN
    com.example.report: INFO
```

For CLIs running in CI, log files are useful when you need to retain diagnostic history. Choose a writable path, rotation policy, and retention period suited to the deployment environment.

## Separating ANSI Colors from Data

ANSI escape sequences are terminal control sequences used to change text color, font style, or cursor position. Terminals render them as colors; text files or JSON parsers receive those raw control bytes verbatim.

Spring Shell 4.x has a theme system to define styles and figures. The default theme is named `default`; the built-in `dump` theme uses no color styling and avoids special figures. You can select a theme with:

```yaml
spring:
  shell:
    theme:
      name: dump
```

This is useful when you want simple shell output that reads cleanly in logs or constrained terminal environments. If the application manually prints ANSI escape sequences inside a command, the theme does not automatically strip sequences written by application code.

Spring Boot has the `spring.output.ansi.enabled` property with three values:

| Value | Behavior |
| --- | --- |
| `DETECT` | Auto-detect ANSI support; this is the default of `AnsiOutput`. |
| `ALWAYS` | Always enable ANSI color. |
| `NEVER` | Disable Spring Boot ANSI color. |

Example disabling colors when running in CI or exporting to files:

```yaml
spring:
  output:
    ansi:
      enabled: never
  shell:
    theme:
      name: dump
```

These two settings control two distinct layers: `spring.output.ansi.enabled` controls Spring Boot's ANSI output; `spring.shell.theme.name` selects Spring Shell's theme. If you use both console logging and shell styling, check both settings.

In Spring Boot's default Logback configuration, `%clr` is the conversion word used to colorize by log level or specified colors/styles. If you write custom patterns with `%clr`, disabling Spring Boot ANSI removes color codes when the environment does not support them or when plain logs are required.

Never manually embed ANSI sequences into JSON or CSV. If you want to represent a status in machine-readable data, use a data field such as `"status":"warning"`; the terminal UI layer can colorize that field when rendering it.

## Separating Progress Indicators from stdout

Progress indicators such as spinners, percentage bars, or in-place status updates are designed for terminals with cursor control. They commonly overwrite the current line using `\r`, ANSI escape sequences, or terminal operations. When those characters enter a file or pipeline, the result becomes hard to read or unparseable.

Spring Shell 4.x includes the `ProgressView` TUI component in the JLine module. `ProgressView` supports built-in `text`, `spinner`, and `percent` items; its state tracks start, end, percentage, and update ticks. The API provides `start()`, `stop()`, `setDescription(...)`, `setTickValue(...)`, and `tickAdvance(...)` to control progress.

Example view initialization per the documentation:

```java
import org.springframework.shell.jline.tui.component.view.control.ProgressView;

ProgressView progress = new ProgressView();
progress.setDescription("Loading data");
progress.start();

try {
    // Perform work and update progress.
    progress.setTickValue(50);
}
finally {
    progress.stop();
}
```

To use `ProgressView`, the application needs the corresponding JLine/TUI components and must attach the view to the application's terminal display loop. The snippet above illustrates the view lifecycle; concrete layout and rendering depend on the TUI container the application uses.

When a command runs in non-interactive mode or stdout is redirected, pick one of these strategies:

- Disable progress UI and write only the result data.
- Write sparse, readable progress milestones to stderr.
- Log progress via a logger so entries have timestamps and levels.
- Provide an option such as `--quiet` or `--no-progress` so callers can explicitly disable UI output.

Never continuously update a spinner through `CommandContext.outputWriter()` while primary output is used for JSON/CSV. Writing multiple status lines into the output writer corrupts the command's data output.

## Designing quiet and no-progress Options

A CLI can offer options allowing users to control verbosity:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ExportCommands {

    @Command(name = "report export")
    public String export(
            @Option(longName = "quiet", defaultValue = "false") boolean quiet,
            @Option(longName = "no-progress", defaultValue = "false") boolean noProgress) {

        if (!quiet) {
            // Log start/completion through the logger.
        }

        // If noProgress=false and the terminal supports TUI, progress can be shown.
        return "{\"status\":\"ok\"}";
    }
}
```

In practical designs, `quiet` typically suppresses informational logs; errors still must be reported so callers know the task failed. `no-progress` disables only the progress UI. Neither option should suppress the command's actual result data.

For CLIs used in pipelines, a helpful convention is:

- stdout: result data only.
- stderr: warnings, errors, and progress updates.
- log file: detailed diagnostic history.
- terminal TUI: spinner or progress bar during interactive runs.

## Complete Example: Exporting JSON with Separate Logging

Suppose the command exports JSON via the output writer and uses SLF4J for logging. Logback is configured to route logs to stderr as shown in the earlier section.

Run the command and save the data:

```bash
java -jar report-cli.jar report export --format json \
  > report.json \
  2> report.log
```

Inspect the data:

```bash
jq . report.json
```

Read the logs:

```bash
tail -f report.log
```

Or pipe data directly into another program:

```bash
java -jar report-cli.jar report export --format json \
  2> report.log \
  | jq -r '.items[].id'
```

If the command succeeds, `jq` receives only JSON. If the command also wrote `INFO: Starting export` to stdout, the JSON would no longer be valid. This is why logging routing must be verified before using a CLI as a pipeline component.

## Testing Output and Logs Separately

Test both command content and how the process emits data:

1. Use `ShellTestClient` to verify output is written through `CommandContext.outputWriter()`.
2. Use integration tests with a real child process redirecting stdout and stderr to two separate files.
3. Parse stdout as JSON or CSV to catch logs, banners, or ANSI leaking into data.
4. Check stderr for expected diagnostic logs.
5. Run with `spring.output.ansi.enabled=never` and the `dump` theme, then verify the output file contains no ANSI escape sequences.
6. Run in a no-TTY environment or with stdout piped to verify progress UI does not corrupt data.
7. Test `--quiet` and `--no-progress` if the application provides those options.

Spring Shell provides `ShellTestClient`, `ShellScreen`, and `ShellAssertions` to simulate input, capture shell output, and assert content. For process-level testing, use process tests to verify exact stdout, stderr, and exit codes, because shell test screens do not fully replace testing OS stream redirection.

## Common Errors

| Symptom | Cause | How to resolve |
| --- | --- | --- |
| JSON fails to parse | Logs or banners emitted to stdout. | Route logs to stderr/file and write only JSON to primary output. |
| CSV has unexpected leading lines | Command prints progress messages to output writer. | Write progress via logger/stderr or disable progress when exporting data. |
| File contains `ESC` characters or `\u001b` codes | ANSI colors written to file or pipe. | Disable ANSI and use the `dump` theme; never concatenate escape sequences into data. |
| `jq` errors on pipe | stdout contains log lines or progress output. | Check log routing and ensure the command runs non-interactively. |
| Logs missing from stderr file | Logging appender still writes to stdout or another file. | Check `logback-spring.xml`, ConsoleAppender `target`, and active logging config. |
| Tests fail to capture command output | Code uses `System.out` instead of the shell output writer. | Use `CommandContext.outputWriter()` for command output. |
| Progress bar flickers or garbles output | TUI enabled without a real terminal or while output is piped. | Disable progress UI in non-interactive mode or log milestones to stderr. |
| Excessive logs make terminal unreadable | Log level too verbose or progress updates too frequent. | Tune `logging.level`, throttle progress updates, and offer `--quiet`. |
| Logs lost after disabling console logging | Console disabled without configuring a file appender. | Configure `logging.file.name` or an equivalent file appender. |

## Pre-Release Checklist for CLI Output

- [ ] Defined that command data goes to stdout/output writer.
- [ ] Diagnostic logs are routed to stderr or a file.
- [ ] Logs and progress are never written into JSON/CSV.
- [ ] Commands use `CommandContext.outputWriter()` instead of raw `System.out` for shell output.
- [ ] ANSI color is auto-detected or disabled in CI/pipelines.
- [ ] Spring Shell uses the `dump` theme when unstyled output is required.
- [ ] Progress UI is enabled only when a suitable terminal is present.
- [ ] `--quiet` or `--no-progress` options are available if users need output control.
- [ ] Verified redirection with `>`, `2>`, and `2>&1`.
- [ ] Integration tests confirm stdout parses cleanly and stderr contains expected logs.

## Key Takeaways

Reserve stdout for command data, stderr or files for diagnostic logs, and the terminal/TUI for colors and progress. In Spring Shell 4.x, use `CommandContext.outputWriter()` to write output through the shell abstraction. With Spring Boot/Logback, route the console appender to `System.err` when you need to keep stdout clean. Use `spring.shell.theme.name=dump` and `spring.output.ansi.enabled=never` when uncolored output is needed; disable progress UI when running in pipelines. A CLI with clean stream separation integrates effortlessly with `jq`, CSV tools, shell scripts, and CI/CD.

## References

- [Spring Shell 4.0.2 — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html): using `CommandContext.outputWriter()` instead of writing directly via `System.out`.
- [Spring Shell 4.0.3 — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html): accessing the output writer and input reader inside commands.
- [Spring Shell 4.0.3 — Theming](https://docs.spring.io/spring-shell/reference/customization/styling.html): `default` theme, `dump` theme, styles, figures, and `ThemeResolver`.
- [Spring Shell 4.0.4 — ProgressView](https://docs.spring.io/spring-shell/reference/tui/views/progress.html): progress text, spinner, percent, and progress view lifecycle.
- [Spring Boot 4 — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): console logging, ANSI colors, file output, log levels, and custom logging configuration.
- [Spring Boot 4 API — `AnsiOutput.Enabled`](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ansi/AnsiOutput.Enabled.html): `ALWAYS`, `DETECT`, and `NEVER` modes.
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html): `ShellTestClient`, `ShellScreen`, and `ShellAssertions` for testing output.
