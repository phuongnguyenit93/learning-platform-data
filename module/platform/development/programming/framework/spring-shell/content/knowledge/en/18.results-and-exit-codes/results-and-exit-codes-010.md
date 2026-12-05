# User-Facing Content Differs from Diagnostic Details

A CLI command needs to clearly inform the user whether an operation succeeded or failed and what they should do next. When an error occurs, the development team needs additional technical details such as the exception, root cause, stack trace, and execution context to pinpoint the problem. These two needs are related, yet they should never be merged into a single message.

User-facing messages should be brief, accurate, and actionable. Diagnostic information needs enough detail for investigation, yet must be recorded in the proper channel while protecting sensitive data. Spring Shell provides `CommandContext`, `ExitStatusExceptionMapper`, and result handlers to support separating these two layers of information.

This lesson uses Spring Shell 4.x, referencing the 4.0.4 documentation.

## 1. Two different audiences reading the information

A person running a command usually only needs to know the outcome and the next action. An operator or developer needs deeper information to determine the root cause. They can be separated as follows:

| Content | Audience | Example |
|---|---|---|
| Operation outcome | User | `Exported report report-42.` |
| Troubleshooting guidance | User | `Report not found. Check the report ID and try again.` |
| Reference ID | User and support team | `Reference ID: 7a6...` |
| Exception type and cause | Developer/operator | `AccessDeniedException`, `IOException` |
| Stack trace | Developer/operator | Call chain leading to the point of failure |
| Technical context | Developer/operator | command, report ID, timestamp, correlation ID, sanitized endpoint |

For example, if the user lacks write permission for a file, an appropriate message is:

```text
Unable to export report to the selected directory.
Please check write permissions or choose another directory.
Reference ID: 7a6f2d...
```

The diagnostic log can record:

```text
ERROR Report export failed: reportId=report-42, referenceId=7a6f2d..., cause=AccessDeniedException
```

Stack traces and system details stay in logs or diagnostic tools. Users do not need to read internal class names, absolute server paths, or Java call stacks to know how to proceed.

## 2. Designing user-facing messages

A good message typically answers three questions:

1. **What happened?** State the outcome or the incomplete operation.
2. **What can the user do?** Give a concrete next step if recoverable.
3. **What information should be provided when requesting support?** Supply a reference ID or stable error code if investigation is needed.

Prefer short sentences and terminology familiar to CLI users. Examples:

| Do not display | Display instead |
|---|---|
| `java.nio.file.AccessDeniedException: /srv/app/private/out.csv` | `No write permission for the target directory. Choose another directory or check write permissions.` |
| `NullPointerException at ReportService.java:84` | `Unable to generate report due to incomplete input data. Check the filters and try again.` |
| `HTTP 503 from https://internal-host:8443` | `The reporting service is currently unresponsive. Please try again in a few minutes.` |
| `ConstraintViolationException` | `End date must be on or after the start date.` |

Do not assert a specific cause when the application has not identified it. If you only know the operation failed, state clearly that it did not complete and provide a reference ID for investigation.

## 3. Using `CommandContext.outputWriter()` to write results

In Spring Shell 4, `CommandContext` provides a `PrintWriter` via `outputWriter()`. The documentation recommends using this writer to print command content rather than writing directly with `System.out`.

Example:

```java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class StatusCommands {

    @Command(name = "system status", description = "Display system status")
    public void status(CommandContext context) {
        context.outputWriter().println("System is running.");
        context.outputWriter().flush();
    }
}
```

`flush()` pushes written content to the writer immediately at that point. This is useful when a command produces output in stages or needs to show results before continuing work.

4.x `CommandContext` provides `outputWriter`, `inputReader`, parsed input data, and the command registry. This API does not have a separate `errorWriter()`. Therefore, do not write code assuming a nonexistent `context.errorWriter()` method. Use Spring Shell's result handling/exception mapping for command errors and the logging framework for diagnostic information.

## 4. Choosing output format by command purpose

For commands returning a single simple value, the return type can be `String`, a number, or an object suited for the result handler. When formatting multiple lines, tables, or structured output, you can use `CommandContext.outputWriter()`.

Example result for human users:

```text
Synced 18 accounts.
Succeeded: 16
Skipped: 2
Failed: 0
```

For automation, output should be stable and machine-parseable. If a command emits JSON, never mix greeting lines, debug logs, or stack traces into the same stdout stream. Extra lines will break the JSON or CSV that scripts are reading.

JSON example:

```json
{
  "status": "success",
  "reportId": "report-42",
  "rowsExported": 18
}
```

If you need to support both interactive users and scripts, consider a formatting option such as `--output json` or `--output text`. Each format needs a clear, tested schema/contract. Do not arbitrarily change field names or error representations across versions.

## 5. Distinguishing command output from logging

Command output is part of the interface consumed by users or calling programs. Logging records events and context for operations, monitoring, or diagnostics.

| Channel | Purpose | Appropriate content |
|---|---|---|
| Command output | Direct feedback to the user | Results, instructions, data tables, reference IDs |
| Application log | Diagnostics and operations | Exceptions, causes, stack traces, timestamps, sanitized business IDs |
| Process exit code | Report success/failure to the OS | Stable numeric codes per application convention |

Do not use `System.out.println()` in place of a logger inside services. If stdout is piped into another program, logs can be mistaken for result data. In an interactive CLI, logs continuously printing to the console can also interleave with the prompt and hurt readability. You can configure the logging backend to write to a file or an environment-appropriate log sink.

Spring Boot example logging to a file:

```yaml
logging:
  file:
    name: logs/admin-cli.log
  level:
    root: INFO
    com.example.admin: DEBUG
```

Choose log levels by environment. `DEBUG` and `TRACE` help during investigations but can produce high log volume or accidentally capture sensitive data. In production, enable verbose levels only with a clear justification and time limit.

## 6. Writing diagnostic logs with SLF4J

Use a logger to record technical information at the layer that has sufficient context. When logging an exception, pass the exception itself to the logger so the backend records its stack trace and causes.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
class ReportService {

    private static final Logger log =
            LoggerFactory.getLogger(ReportService.class);

    public void export(String reportId, Path output, String referenceId) {
        try {
            String csv = loadReportCsv(reportId);
            Files.writeString(output, csv);
        } catch (IOException exception) {
            log.error(
                    "Report export failed. reportId={}, referenceId={}",
                    reportId,
                    referenceId,
                    exception);
            throw new ReportExportException(referenceId, exception);
        }
    }

    private String loadReportCsv(String reportId) {
        // Replace with a repository query; this example only illustrates the processing flow.
        if (!"report-42".equals(reportId)) {
            throw new ReportNotFoundException(reportId);
        }
        return "id,name\n42,Example\n";
    }
}
```

Structured logging with `{}` placeholders keeps values separate from message templates. Avoid manual string concatenation when the logger supports parameterized logging. Log exceptions at an appropriate handling boundary; if every layer logs the same exception and rethrows it, one error generates duplicate entries and adds noise during investigations.

Log only data needed for diagnostics. If paths, usernames, queries, or URLs could contain private data, truncate, mask, or replace them with controlled identifiers.

## 7. Returning user-friendly error messages with `ExitStatusExceptionMapper`

Spring Shell provides `ExitStatusExceptionMapper` to map exceptions thrown inside commands to an `ExitStatus` with a user-appropriate code and message. For commands declared with annotations, you can reference the mapper bean via the `exitStatusExceptionMapper` attribute.

Example of a business exception carrying a reference ID:

```java
class ReportExportException extends RuntimeException {

    private final String referenceId;

    ReportExportException(String referenceId, Throwable cause) {
        super("Report export failed", cause);
        this.referenceId = referenceId;
    }

    String referenceId() {
        return referenceId;
    }
}
```

A business error for a missing report can be represented by a dedicated exception:

```java
class ReportNotFoundException extends RuntimeException {

    ReportNotFoundException(String reportId) {
        super("Report not found: " + reportId);
    }
}
```

Mapper turning exceptions into understandable messages:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class CommandErrorConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(CommandErrorConfiguration.class);

    @Bean
    ExitStatusExceptionMapper commandErrorMapper() {
        return exception -> {
            if (exception instanceof ReportNotFoundException) {
                return new ExitStatus(4,
                        "Report not found. Please check the report ID.");
            }
            if (exception instanceof ReportExportException exportException) {
                return new ExitStatus(5,
                        "Unable to export report. Reference ID: "
                                + exportException.referenceId());
            }
            log.error("Unexpected command failure", exception);
            return new ExitStatus(1,
                    "Command could not complete. Please check the application logs or contact support.");
        };
    }
}
```

Attach the mapper to the command:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    private final ReportService reportService;

    ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @Command(
        name = "report export",
        description = "Export report",
        exitStatusExceptionMapper = "commandErrorMapper"
    )
    public String export(
            @Option(longName = "id", required = true) String reportId,
            @Option(longName = "output", required = true) String output) {
        String referenceId = java.util.UUID.randomUUID().toString();
        reportService.export(reportId, java.nio.file.Path.of(output), referenceId);
        return "Exported report " + reportId + ".";
    }
}
```

Codes `4`, `5`, and `1` are illustrative application conventions. Define stable codes so scripts or operators can classify errors. A mapper only controls the command's `ExitStatus`; it does not automatically configure the JVM process exit code. Those are two separate result layers.

## 8. How does Spring Shell handle exceptions?

Spring Shell includes a result handler for `Throwable`. `ThrowableResultHandler` displays the exception message on the terminal in red and stores the last exception so users can inspect details in interactive mode. In non-interactive mode, the stack trace is printed because there is no open shell session left for the user to run an inspection command.

In the interactive shell, the built-in `stacktrace` command prints the full stack trace of the most recent error. This is a diagnostic tool, not a routine success/failure message that business commands should print after every run.

Spring Shell also has a debug mode:

```yaml
spring:
  shell:
    debug:
      enabled: true
```

When `spring.shell.debug.enabled` is turned on, Spring Shell prints extra debug information, including stack traces of command errors. This is helpful during development and troubleshooting. In production, enable it only when necessary because stack traces can expose packages, classes, paths, and infrastructure details.

If you already use `ExitStatusExceptionMapper`, test the interaction between the mapper and result handlers in your application's actual execution mode. Do not assume a mapper automatically logs stack traces or replaces application logging.

## 9. Classifying errors before displaying them

Not every exception calls for the same kind of message. Errors can be divided into three groups:

| Group | Examples | Appropriate message |
|---|---|---|
| User-correctable errors | Missing option, invalid date format, file does not exist | State the invalid field and how to enter it properly |
| Known business errors | Report does not exist, account locked, operation forbidden | State the business outcome and allowed next step |
| Unexpected technical errors | Database unavailable, programming bug, broken connection | Generic message, reference ID; details stay in logs |

For validation errors, prefer specific messages:

```text
Value for --limit must be between 1 and 500.
```

For technical errors:

```text
Unable to complete the operation due to a system error.
Reference ID: 7a6f2d...
```

Never display internal details such as SQL statements, JDBC URLs, access tokens, passwords, stack traces, or secret paths to regular users. If operators need extra detail, provide a controlled diagnostic mechanism.

## 10. Protecting sensitive data in output and logs

CLIs often run inside terminals with command history, log files, CI output, or console collectors. Consequently, anything printed may be retained longer than expected.

Never write the following into user messages or regular logs:

- Passwords, access tokens, refresh tokens, API keys, or private keys.
- `Authorization` headers, cookies, or session secrets.
- Full contents of files holding personal or customer data.
- Connection strings containing usernames/passwords.
- Queries or URLs with sensitive parameters.

If you need to correlate an account or resource, use an internal ID or masked value. For example, log `userId=U-1042`, never that user's auth token.

Reference IDs should be random identifiers or task IDs containing no secret data. Never use passwords, full email addresses, or access tokens as correlation IDs.

## 11. Keeping stdout stable for automation

In non-interactive mode, output may be read by scripts or CI. If a command returns JSON/CSV, stdout should contain only data conforming to the published contract. Diagnostic logs should go to a file or dedicated channel; avoid mixing timestamps, stack traces, and log lines into the payload.

Example of a successful run:

```text
{"status":"success","reportId":"report-42","rowsExported":18}
```

Example of a failure with a machine-readable payload:

```text
{"status":"error","code":"REPORT_EXPORT_FAILED","referenceId":"7a6f2d..."}
```

If a command uses JSON as its output contract, ensure errors also follow JSON consistently. Do not let some errors return JSON while another exception dumps a stack trace onto stdout without an agreed structure. Test output with a real JSON/CSV parser instead of only matching a substring on the terminal.

With a strict JSON contract, handle expected errors at the command boundary and produce a JSON response with a uniform error schema. Letting exceptions pass to the default result handler can produce plain error text or stack traces depending on mode rather than the application's JSON envelope. `ExitStatusExceptionMapper` helps standardize command status and messages, though by itself it does not turn all error output into JSON.

## 12. Testing messages and diagnostics

Tests should confirm that users see the right information and logs preserve sufficient technical data:

1. On success, output clearly states the operation and meaningful results.
2. On invalid input, output pinpoints the option or value to fix.
3. On known business errors, the mapper returns the expected message and command status.
4. On technical errors, users receive a generic message plus a reference ID.
5. Logs contain the original exception, cause, and context required for investigation.
6. Logs contain no tokens, passwords, or sensitive data.
7. Interactive mode allows using `stacktrace` to inspect the latest error details.
8. Non-interactive mode has tested error behavior and exit codes.
9. JSON/CSV output is not corrupted by logs or stack traces.
10. `spring.shell.debug.enabled` is enabled only in profiles or environments needing debugging.

Command tests using `@ShellTest` and `ShellTestClient` should verify user-visible output. Logging can be tested separately with a logging backend test appender or an integration test writing logs to a temporary file.

## 13. Hands-on exercise

Build a `report export --id <report-id> --output <path>` command. The command must handle missing reports, unwritable target directories, and unexpected technical errors.

Complete the following steps:

1. Use `CommandContext.outputWriter()` to display successful results.
2. Create `ReportNotFoundException` for the known business error.
3. Create `ReportExportException` carrying a reference ID and cause.
4. Log the exception along with report ID and reference ID using SLF4J.
5. Use `ExitStatusExceptionMapper` to return brief, understandable messages.
6. Keep stack traces and internal paths out of user-facing messages.
7. Try the command in interactive mode and inspect details with `stacktrace`.
8. Try non-interactive mode, verifying exception behavior, output, and process exit code.
9. Run with JSON output and verify stdout still parses cleanly.
10. Inspect logs and output to ensure no tokens, passwords, or sensitive data appear.

**Deliverables:** command, exception mapper, sample success/failure output, diagnostic logs, and information-security test results.

## 14. Output and diagnostics design checklist

- [ ] User-facing messages describe the outcome and next step.
- [ ] Correctable errors specify the field or value to check.
- [ ] Technical errors use safe messages and a reference ID.
- [ ] Commands use `CommandContext.outputWriter()` when writing directly to the shell.
- [ ] Code does not assume `CommandContext` has an `errorWriter()`.
- [ ] Exceptions are mapped with `ExitStatusExceptionMapper` when stable command codes and messages are needed.
- [ ] Logs preserve exceptions/causes/stack traces on an appropriate diagnostic channel.
- [ ] Secrets, tokens, passwords, and unnecessary personal data are never logged or printed.
- [ ] Machine-readable output is never mixed with logs or stack traces.
- [ ] Command `ExitStatus` is distinguished from JVM process exit code.
- [ ] `stacktrace` and debug mode are used in a controlled manner.
- [ ] Both interactive and non-interactive modes are tested.

## References

- [Spring Shell Reference — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html)
- [Spring Shell Reference — Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell Reference — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell Reference — Execution and Debug Mode](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell Reference — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
- [Spring Shell API — `CommandContext`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell API — `ThrowableResultHandler`](https://docs.spring.io/spring-shell/docs/current-SNAPSHOT/api/org/springframework/shell/result/ThrowableResultHandler.html)
- [Spring Shell API — `ExitStatusExceptionMapper`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/exit/ExitStatusExceptionMapper.html)
- [Spring Boot Reference — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
