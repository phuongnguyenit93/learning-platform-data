# Separating Technical Logs from User-Facing Command Output

## 1. Why Separate These Two Output Types?

A Spring Shell application typically runs directly in a terminal. Users enter commands, read the results, and may redirect those results to a file or another program. At the same time, the application and Spring libraries need to record startup information, processing durations, connection errors, and diagnostic details.

These two needs serve different purposes:

- **Command output** is the result the user needs to read, copy, or pass into a script.
- **Technical logs** are information for operators and developers to find root causes, monitor activity, and troubleshoot incidents.

If startup logs or stack traces appear mixed into command data, users struggle to read the results. For commands outputting JSON or CSV, a single stray log line can corrupt the entire dataset and cause downstream scripts to fail parsing.

Spring Shell 3.4 has dedicated documentation warning that Spring Boot's default console logging can mix with shell command output. The recommended approach is to disable the console log pattern and write logs to a file when logs must be retained in a shell application.

## 2. Distinguishing Output Channels

| Channel | Appropriate Content | Usage |
|---|---|---|
| Command return value | Final result, success message, or user guidance | Return `String`, objects, or result types supported by Spring Shell. |
| Terminal writer | Progress, multi-line content, output printed while a command is running | With `@Command` or programmatic targets, obtain the writer from `CommandContext.getTerminal()`; with legacy `@ShellMethod`, inject JLine `Terminal`. |
| Logger | Technical events, processing duration, dependency status, and exceptions | Use SLF4J `Logger` with appropriate log levels. |
| Log file | Records that must persist after the command finishes | Configure `logging.file.name` or a Logback appender. |
| Process stdout/stderr | Integration channel with OS shells and scripts | Choose a stable convention and test with redirection in the target environment. |

A command should have a clear output contract. For example, `project list --format=json` returns only valid JSON; processing logs, execution times, and stack traces must go through the separate logging channel.

## 3. Using Return Values for Command Results

For commands that produce a single result, the simplest approach is returning a value. Spring Shell receives the return value and displays it in the shell.

~~~java
package com.example.cli.commands;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands {

    @ShellMethod(key = "project status", value = "Display project status")
    public String status() {
        return "Project is active";
    }
}
~~~

The returned content is user-facing data. Do not add timestamps, thread names, logger names, or stack traces to this string solely for diagnostics.

If a command returns JSON or CSV, keep that format pure. Do not prepend `Processing...` before JSON or append `Done` after CSV if users expect to pipe the output into a parser.

## 4. Using Terminal Writer for Multi-Line Output or Progress

Spring Shell 3.4 lets you obtain the terminal depending on the command model used. With programmatic targets or the newer `@Command` annotation model, `CommandContext` provides `getTerminal()`. With legacy `@ShellMethod`, inject JLine `Terminal` into the command bean and obtain the writer from it.

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DiagnosticsCommands {

    private final Terminal terminal;

    public DiagnosticsCommands(Terminal terminal) {
        this.terminal = terminal;
    }

    @ShellMethod(key = "diagnostics summary", value = "Print a multi-line report")
    public void summary() {
        var writer = terminal.writer();
        writer.println("Service status:");
        writer.println("- Database: ready");
        writer.println("- Storage: ready");
        writer.flush();
    }
}
~~~

The terminal writer is suitable for UI content such as progress or multi-line reports. Do not use it to print debug logs. If you need to show progress to the user, print a short message or update a progress view; details such as per-step timings and stack traces still belong in the logger.

Avoid calling `System.out.println(...)` directly in commands when a terminal context is available. `System.out` bypasses Spring Shell/JLine terminal abstraction and makes testing, redirection, or terminal integration harder to control.

## 5. Recording Technical Logs with SLF4J

Spring Boot starters configure Logback by default when the logging starter is present. In application code, use the SLF4J API rather than calling Logback directly so the logging implementation can be swapped without changing business logic.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class ExportService {

    private static final Logger log =
            LoggerFactory.getLogger(ExportService.class);

    public ExportResult export(ExportRequest request) {
        log.info("Export started: format={}", request.format());

        // Read, transform, and write data.
        ExportResult result = doExport(request);

        log.info("Export completed: rows={}", result.rows());
        return result;
    }
}
~~~

`ExportRequest`, `ExportResult`, and `doExport(...)` are example application types and logic. The logger is placed in the service because the service knows the technical events of the export process; the command is responsible for presenting the right result to the user.

Use `{}` placeholders instead of string concatenation:

~~~java
log.debug("Loaded {} records for project {}", count, projectId);
~~~

The logger can skip formatting the message if the `DEBUG` level is disabled. This avoids unnecessary string allocations and makes logs easier to search.

## 6. Choosing Log Levels by Event Meaning

| Level | When to Use | Example |
|---|---|---|
| `ERROR` | An operation failed and needs investigation or intervention | Unable to write file, database unreachable. |
| `WARN` | An unusual situation occurred, but the application can still handle it | Using a default value because optional configuration is missing. |
| `INFO` | Significant operational milestones | Import started/completed, number of records processed. |
| `DEBUG` | Details for investigation during development or when diagnostics are enabled | Step names, per-step duration, retry counts. |
| `TRACE` | Very fine-grained trace of an execution flow | Loop details or low-level protocol details. |

Do not log every step at `INFO`; excessive logging makes important events hard to find and increases storage costs. Also do not log business errors caused by invalid user input as `ERROR` when those cases are expected and handled normally. Use `WARN` or simply return an appropriate validation message.

## 7. Example Command Returning Clean Output and Logging Errors with a Reference ID

The following example separates user-facing messages from exception details. The user receives a short message with a reference code; the log keeps the stack trace so operators can locate the root cause.

~~~java
package com.example.cli.commands;

import java.io.IOException;
import java.nio.file.Path;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ExportCommands {

    private static final Logger log =
            LoggerFactory.getLogger(ExportCommands.class);

    private final ExportService exportService;

    public ExportCommands(ExportService exportService) {
        this.exportService = exportService;
    }

    @ShellMethod(key = "report export", value = "Export a report")
    public String export(
            @ShellOption("--file") String file,
            @ShellOption(defaultValue = "csv") String format) {

        String operationId = UUID.randomUUID().toString();
        log.info("Export requested: operationId={}, format={}", operationId, format);

        try {
            ExportResult result = exportService.export(
                    new ExportRequest(Path.of(file), format));

            log.info("Export completed: operationId={}, rows={}",
                    operationId, result.rows());

            return "Exported " + result.rows()
                    + " rows. Operation ID: " + operationId;
        }
        catch (InvalidExportRequest ex) {
            log.warn("Export rejected: operationId={}, code={}",
                    operationId, ex.code());
            return "Unable to export report: " + ex.safeMessage();
        }
        catch (IOException ex) {
            log.error("Export failed: operationId={}", operationId, ex);
            throw new ExportCommandException(
                    "Unable to complete export. Reference ID: " + operationId, ex);
        }
    }
}
~~~

`ExportService`, `ExportRequest`, `ExportResult`, `InvalidExportRequest`, and `ExportCommandException` are example application types. The application's exception handler should present the safe message from `ExportCommandException`; the stack trace has already been written to the log. If the command needs to return a non-zero exit code to scripts on error, configure the application's dedicated exit code mechanism rather than relying on the returned string content.

A reference ID links the message the user sees with the corresponding log record. There is no need to expose the full stack trace or internal details such as JDBC URLs in command output.

## 8. Disabling Console Logs and Writing Logs to a File

This configuration is suitable when the terminal must be reserved for command results. In `application.yml`, set an empty console pattern and configure the log filename:

~~~yaml
logging:
  pattern:
    console: ""
  file:
    name: logs/spring-shell.log
  level:
    root: INFO
    com.example.cli: DEBUG
    org.springframework.shell: WARN
~~~

Meaning:

- `logging.pattern.console: ""` silences console logging as recommended by the Spring Shell 3.4 guide.
- `logging.file.name` enables logging to `logs/spring-shell.log`, resolved relative to the process's working directory.
- `logging.level.root` sets the default level for the entire application.
- `logging.level.com.example.cli` lets you view application code details when needed.
- `logging.level.org.springframework.shell` reduces unnecessary framework logs during normal operation.

If you only configure `logging.file.name` without disabling the console pattern, logs are still written to the console and may continue mixing with command results. These two settings address two distinct goals: persisting logs to a file and keeping the console clean.

Spring Boot defaults to Logback when using the standard starters. Log files rotate by default at a 10 MB size limit; retention policies can be configured further using `logging.logback.rollingpolicy.*` properties.

## 9. Adjusting Log Levels at Runtime

When you need to enable debugging temporarily, Spring Shell 3.4 recommends using Spring Boot's configuration mechanisms such as JVM system properties or environment variables. Do not assume every logging property can be passed as a Spring Shell command option.

Linux/macOS:

~~~bash
java -Dlogging.level.com.example.cli=DEBUG -jar build-cli.jar report export --file=data.csv
~~~

Windows PowerShell:

~~~powershell
$env:LOGGING_LEVEL_COM_EXAMPLE_CLI = "DEBUG"
java -jar .\build-cli.jar
~~~

Reset the level to `INFO` after finishing investigation. Avoid leaving `DEBUG` or `TRACE` enabled long-term if logs contain sensitive data or produce high volume.

## 10. When Logs Must Appear on the Terminal Without Mixing into stdout

Some operational environments want to see logs live while keeping stdout reserved for command data. You can configure a Logback ConsoleAppender writing to `System.err`.

Create `src/main/resources/logback-spring.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <include resource="org/springframework/boot/logging/logback/defaults.xml"/>

    <appender name="CONSOLE_ERR"
              class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>${CONSOLE_LOG_PATTERN}</pattern>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="CONSOLE_ERR"/>
    </root>
</configuration>
~~~

With this configuration, logs go through stderr while command output goes through Spring Shell's terminal writer. Verify behavior with the non-interactive runner and the application's actual terminal before relying on this redirection convention in scripts. If logs must be retained long-term, configure an additional file appender rather than writing only to stderr.

This is an alternative configuration to disabling the console pattern in section 8. When using this appender, remove `logging.pattern.console: ""`; keeping that property can leave `CONSOLE_LOG_PATTERN` empty, causing stderr logs to display no content either.

Example when a command runs in non-interactive mode and the channels have been verified:

~~~bash
java -jar build-cli.jar report export --file=data.csv > result.txt 2> diagnostic.log
~~~

`result.txt` holds command output; `diagnostic.log` holds console logs sent via stderr. If the application uses the file-only configuration from the previous section, logs are written to the configured log file instead of `diagnostic.log`.

Do not assume every terminal emulator, test harness, or interactive session handles stdout/stderr identically. Test directly in the terminal, with redirection, and when output is piped to another program.

## 11. Keeping Logs Contextual for Troubleshooting

Useful logs must show what event occurred, which task it relates to, and the outcome. For long-running commands or commands with multiple background tasks, generate an operation ID or task ID and include it in related logs.

~~~java
String operationId = UUID.randomUUID().toString();
log.info("Import started: operationId={}", operationId);

try {
    ImportResult result = importService.run(request);
    log.info("Import completed: operationId={}, rows={}",
            operationId, result.rows());
}
catch (IOException ex) {
    log.error("Import failed: operationId={}", operationId, ex);
    throw ex;
}
~~~

If you need a correlation ID on every log line in a synchronous execution flow, you can use SLF4J's MDC. Always clear MDC in a `finally` block because thread pools reuse threads across multiple executions:

~~~java
import org.slf4j.MDC;

String operationId = UUID.randomUUID().toString();
MDC.put("operationId", operationId);
try {
    importService.run(request);
}
finally {
    MDC.remove("operationId");
}
~~~

To display the MDC value, configure the Logback pattern with `%X{operationId}`. MDC does not propagate automatically across threads or executors; if work moves to worker threads, pass the operation ID explicitly or configure an appropriate context propagation mechanism.

## 12. Never Log Secrets or Sensitive Inputs

Logs may be retained longer than terminal output, shipped to centralized systems, and accessed by many operators. Never log directly:

- Passwords, access tokens, refresh tokens, API keys, or private keys.
- `Authorization` headers, cookies, or credential contents.
- Personal data unnecessary for diagnostics.
- Full payloads or user files when only size, data type, or record ID is needed.

Instead of logging a token, log the authentication type, provider name, or a non-sensitive reference ID. Instead of logging the entire request payload, log the operation ID, action type, record count, and outcome.

If you must log user-supplied values, bound their length and sanitize newline characters to prevent log injection. Do not concatenate arbitrary input into multiple log lines that appear as separate events.

## 13. Distinguishing Command History from Application Logs

Spring Shell can save command history so users can review previously entered commands. Command history serves the shell user experience; application logs serve operations and diagnostics.

These two have different retention policies and access permissions. Command history may contain options or paths entered by users. If a command accepts a secret via parameters, avoid putting the secret directly on the command line because it may appear in shell history, process listings, or runtime environment logs.

For sensitive data, prefer secure input prompts or retrieve secrets from a secret store/protected environment, and avoid writing those values to output and logs.

## 14. Testing to Ensure Logs Do Not Pollute Output

Test both contracts separately:

1. **Output contract:** the command returns the expected content and format without timestamps, log levels, logger names, or stack traces.
2. **Log contract:** significant events are logged at appropriate levels; errors include stack traces and operation IDs; no secrets appear.

Cases to verify:

- Successful command: user receives a properly formatted message or JSON/CSV; logs contain the completion event.
- Validation failure: user receives actionable guidance; logs record the business error code at an appropriate level.
- Infrastructure failure: output has a safe message and reference ID; logs contain the full exception.
- Console logging disabled: command output still renders normally.
- File logging enabled: logs are written to the expected file and directory with proper permissions.
- stdout/stderr redirection: command data and logs are separated according to the chosen convention.
- Temporary debug enabled: detailed logs appear for configured packages and can be turned off again.
- Sequential command invocations: MDC or operation IDs do not leak from one invocation to the next.

With Spring Shell test support, use `@ShellTest` and `ShellTestClient` to verify shell screen contents. Verify log files using a dedicated temporary directory per test; do not depend on leftover log files from previous runs.

## 15. Common Design Mistakes

**Using a logger to print command results:** logs include timestamps, levels, and metadata; formatting may change across environments. Return results via the command or terminal writer.

**Using `System.out` for all content:** this bypasses terminal abstraction and complicates testing or interactive rendering. Use Spring Shell's APIs.

**Setting only `logging.file.name` and assuming the console is clean:** this enables file output, but the default console appender may still run. In Spring Shell 3.4, set `logging.pattern.console` to empty or configure an appropriate appender.

**Printing stack traces in user output:** stack traces are diagnostic details that can expose internal paths or system structure. Log exceptions via the logger and display a safe message with a reference ID.

**Logging everything at `INFO`:** excessive logging makes operational logs hard to read. Pick levels based on event meaning and enable `DEBUG` when investigating.

**Writing secrets to logs or command history:** sensitive data can persist long-term and be accessed unexpectedly. Strip or mask sensitive data before writing.

**Not testing redirection:** output may look fine in a terminal but break when piped or redirected. Test stdout/stderr in the actual runtime environment.

## 16. Pre-Release Checklist

- [ ] Command results are returned via Spring Shell or the terminal writer.
- [ ] SLF4J loggers are used strictly for technical events.
- [ ] Console logs do not mix with command output in the chosen execution mode.
- [ ] Log files have appropriate paths and write permissions.
- [ ] Default log levels are not overly verbose.
- [ ] An operation ID or task ID is included for tasks requiring investigation.
- [ ] Exceptions are logged with stack traces on the technical channel.
- [ ] Error output does not leak stack traces or internal details.
- [ ] Passwords, tokens, keys, or sensitive payloads are never logged.
- [ ] MDC is cleared after every execution and context propagation is handled for worker threads.
- [ ] Output, log files, and stdout/stderr redirection have been tested.
- [ ] Log rotation and retention periods have been verified against operational policy.

## Conclusion

Command output is a communication contract with users or scripts; technical logs are operational data. In Spring Shell 3.4, use return values or the terminal writer for shell content (inject JLine `Terminal` for legacy `@ShellMethod`, or get the terminal from `CommandContext` for `@Command`/programmatic targets), use SLF4J for logs, and configure Spring Boot to direct logs to a file or separate stderr stream. When the two channels are properly separated, output keeps a stable format, logs retain sufficient context for investigation, and scripts can process results without interference.

## References

- [Spring Shell 3.4.3 – Logging](https://docs.spring.io/spring-shell/reference/3.4/customization/logging.html)
- [Spring Shell 3.4.3 – Writing](https://docs.spring.io/spring-shell/reference/3.4/commands/writing.html)
- [Spring Shell 3.4.3 API – CommandContext](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandContext.html)
- [Spring Shell 3.4.3 – Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [Spring Boot 3.4 – Logging](https://docs.spring.io/spring-boot/3.4/reference/features/logging.html)
- [Spring Boot 3.4 – Logging Configuration](https://docs.spring.io/spring-boot/3.4/how-to/logging.html)
- [SLF4J Manual](https://www.slf4j.org/manual.html)
