# Verifying Process-Level Exit Codes in Non-Interactive Runs

A command may print a success or failure message, yet the program invoking it still needs to know whether the task succeeded. In automated environments, CI/CD, cron jobs, or shell scripts, the reliable signal is the process exit code. This value is returned by the operating system when the Java process terminates and can be inspected by the caller.

Spring Shell provides `ExitStatus` to describe the outcome of a command. However, command status and the JVM exit code are two distinct layers. This lesson explains how to connect them in non-interactive mode, how to verify them with Bash/PowerShell, and how to catch cases where a command reports an error yet the process still returns code `0`.

After this lesson, you will be able to:

- Distinguish output, command `ExitStatus`, and process exit code.
- Choose non-interactive mode to verify the exit code of a CLI run.
- Map exceptions to exit status in Spring Shell 3.x and 4.x.
- Connect `CommandExecutionException` with Spring Boot 4's `ExitCodeExceptionMapper`.
- Verify actual exit codes using Bash, PowerShell, and `ProcessBuilder`.
- Detect parse or script errors that may be silently ignored in some Spring Shell releases.
- Design stable exit codes for CI/CD and external callers to handle.

## What is a process exit code?

When a process terminates, the operating system supplies an integer to the calling process. By common CLI convention:

- `0`: task completed successfully.
- Non-zero: an error occurred or the outcome was unsuccessful.

An exit code is not the line of text a command prints to the terminal. For example, a command could print `Export failed` and still return code `0`; a pipeline would then mistakenly treat the task as successful. Conversely, a command might print very little yet return a non-zero code, allowing CI to mark the job as failed.

Three types of results to distinguish:

| Type | Meaning | Example |
| --- | --- | --- |
| Output | Display text or data written by the command to stdout/stderr. | `Report exported` |
| Command exit status | Outcome attached by Spring Shell to the command execution. | `ExitStatus(42, "Unsupported format")` |
| Process exit code | Code the Java process returns to the OS when the JVM exits. | `42` |

In Spring Shell, exit codes are primarily meaningful in non-interactive mode, where a single run accepts a command or script file and then exits. In the REPL, each command finishes while the shell keeps waiting for the next command; there is no separate process exit code per command.

## Flow from command to operating system

```mermaid
flowchart TD
    A[Process arguments] --> B[Non-interactive ShellRunner]
    B --> C[Parse and execute command]
    C --> D[ExitStatus or exception]
    D --> E[Spring Shell handles error]
    E --> F[CommandExecutionException if command fails]
    F --> G[Spring Boot ExitCodeExceptionMapper]
    G --> H[Process exit code]
    H --> I[Bash / PowerShell / CI reads exit code]
```

This is the typical flow for Spring Shell 4.x running with Spring Boot. Spring Shell determines the command outcome; Spring Boot translates the application-exiting exception into a process code. When testing, launch an actual Java process and read the code returned by the operating system.

## Selecting non-interactive mode

In Spring Shell 4.x, interactive mode is enabled by default. To run a command from process arguments and then exit, set:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

Or pass the system property when running the JAR:

```bash
java -Dspring.shell.interactive.enabled=false \
     -jar target/report-cli.jar report export --format csv
```

Place `-Dspring.shell.interactive.enabled=false` before `-jar`. When interactive mode is disabled, Spring Shell uses `NonInteractiveShellRunner` to execute commands passed via arguments or a script file and then terminate.

In Spring Shell 3.3.x, the non-interactive runner is enabled by default. The interactive runner must be enabled explicitly with `spring.shell.interactive.enabled=true` if the application needs a REPL. Verify configuration for your exact version before measuring process exit codes.

## Distinguishing exit code APIs in Spring Shell 3.x and 4.x

The two version lines use different models:

| Topic | Spring Shell 3.3.x | Spring Shell 4.x |
| --- | --- | --- |
| Command result | `CommandHandlingResult` with message and `exitCode`. | `ExitStatus` record with `code` and `description`. |
| Exception handling | `CommandExceptionResolver`, `@ExceptionResolver`, `@ExitCode`. | `ExitStatusExceptionMapper`. |
| Programmatic mapping | `CommandRegistration.withExitCode().map(...)`. | `Command.Builder.exitStatusExceptionMapper(...)` or `@Command(exitStatusExceptionMapper=...)`. |
| Bridge to process | Integrates with Spring Boot's exit-code mechanism; exceptions can implement `ExitCodeGenerator`. | Non-interactive runner throws `CommandExecutionException` when a command has a status other than `OK`; Spring Boot `ExitCodeExceptionMapper` maps it to a process code. |

Do not copy `CommandExceptionResolver` or `CommandHandlingResult` directly from 3.x to 4.x. The 4.x API replaces them with `ExitStatus` and `ExitStatusExceptionMapper`.

## Spring Shell 3.3.x: default codes and exception mapping

In Spring Shell 3.3.4, the defaults documented are:

| Case | Default code |
| --- | ---: |
| Success | `0` |
| Option parsing error | `2` |
| General error | `1` |

Spring Shell 3.x uses `CommandHandlingResult` to carry a message and exit code. A `CommandExceptionResolver` can return a custom result:

```java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

class ReportExceptionResolver implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof ReportNotFoundException) {
            return CommandHandlingResult.of(
                "Requested report was not found", 4);
        }
        return null;
    }
}
```

A resolver can be registered as a global bean or attached to a `CommandRegistration`. Command-specific resolvers are evaluated before global resolvers.

### Mapping exceptions in CommandRegistration

With programmatic registration, Spring Shell 3.x supports mapping exceptions to exit codes:

```java
CommandRegistration registration = CommandRegistration.builder()
    .command("report export")
    .withExitCode()
        .map(ReportNotFoundException.class, 4)
        .map(UnsupportedFormatException.class, 5)
        .and()
    .build();
```

This is programmatic-model configuration. The 3.3.x docs note that exit codes cannot be customized via annotation-based configuration in the same way. With legacy annotations, you can use `@ExceptionResolver` together with `@ExitCode` on exception-handling methods.

### Exceptions implementing ExitCodeGenerator

Spring Boot provides `ExitCodeGenerator`. In the Spring Shell 3.x model, business exceptions can implement this interface to supply a code to Spring Boot's exit-code mechanism:

```java
import org.springframework.boot.ExitCodeGenerator;

class ReportNotFoundException extends RuntimeException
        implements ExitCodeGenerator {

    ReportNotFoundException(String message) {
        super(message);
    }

    @Override
    public int getExitCode() {
        return 4;
    }
}
```

Always test from a real process. Having a resolver return a `CommandHandlingResult` with a code does not mean a unit test calling the Java method has verified the process exit code.

## Spring Shell 4.x: ExitStatus and two mapper layers

In Spring Shell 4.x, `ExitStatus` holds the command result code and description:

```java
import org.springframework.shell.core.command.ExitStatus;

ExitStatus success = ExitStatus.OK;
ExitStatus failure = new ExitStatus(42, "Unable to export report");
```

Spring Shell provides `ExitStatusExceptionMapper` to turn exceptions thrown inside a command into an `ExitStatus`. Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class ShellExceptionConfiguration {

    @Bean
    ExitStatusExceptionMapper reportExitStatusMapper() {
        return exception -> {
            if (exception instanceof ReportNotFoundException) {
                return new ExitStatus(4, "Report not found");
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
```

Attach the mapper to an annotated command by bean name:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

class ReportNotFoundException extends RuntimeException {
    ReportNotFoundException(String message) {
        super(message);
    }
}

@Component
class ReportCommands {

    @Command(
        name = "report export",
        exitStatusExceptionMapper = "reportExitStatusMapper")
    public String export(@Option(longName = "format") String format) {
        if (!"csv".equals(format)) {
            throw new ReportNotFoundException("Unsupported format");
        }
        return "Report exported";
    }
}
```

`ExitStatusExceptionMapper` controls the result at the Spring Shell layer. It does not directly set the JVM process exit code. When the non-interactive runner encounters a command status other than `OK`, the runner turns the execution failure into a `CommandExecutionException` carrying the corresponding code. Spring Boot needs to map that exception to a process code.

### Configuring Spring Boot ExitCodeExceptionMapper

In a Spring Boot 4 application, declare an `org.springframework.boot.ExitCodeExceptionMapper` bean to extract the code from `CommandExecutionException`:

```java
import org.springframework.boot.ExitCodeExceptionMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandExecutionException;

@Configuration
class ProcessExitCodeConfiguration {

    @Bean
    ExitCodeExceptionMapper processExitCodeMapper() {
        return exception -> {
            if (exception instanceof CommandExecutionException commandException) {
                return commandException.getExitCode();
            }
            return 1;
        };
    }
}
```

This is a Spring Boot-layer mapper. It takes an exception as input and returns the integer Spring Boot uses as the process exit code. The fallback branch returns `1` so application errors are never reported as success.

You can declare both the command mapper and the process mapper at the same time:

- `ExitStatusExceptionMapper`: chooses the `ExitStatus` for command exceptions.
- `ExitCodeExceptionMapper`: chooses the process exit code from exceptions received by Spring Boot.

The two interface names look similar, yet they serve two different layers. Never configure only Spring Shell's mapper and assume the process code is already set.

### Programmatic commands returning non-zero codes

For commands implemented with `AbstractCommand`, you can return a non-`OK` `ExitStatus` directly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class ProgrammaticCommandConfiguration {

    @Bean
    Command failCommand() {
        return new AbstractCommand("report fail", "Simulate report export failure") {

            @Override
            public ExitStatus doExecute(CommandContext context) {
                return new ExitStatus(42, "Unable to export report");
            }
        };
    }
}
```

In Spring Shell 4.0.2 and later, the non-interactive runner converts any status other than `OK` into a `CommandExecutionException` with the corresponding code. The `ExitCodeExceptionMapper` bean shown earlier reads this code and returns it to Spring Boot.

## Running the actual JAR to verify exit codes

Test the packaged artifact, such as `target/report-cli.jar`. Calling command methods directly or using `ShellTestClient` does not prove what code the JVM returns to the operating system.

Suppose:

- `report export --format csv` succeeds and returns `0`.
- A business error has been mapped to `42`.

### Verifying in Bash

```bash
if java -Dspring.shell.interactive.enabled=false \
    -jar target/report-cli.jar report export --format csv; then
  code=0
else
  code=$?
fi

printf 'Process exit code: %s\n' "$code"
```

Testing the failure case:

```bash
if java -Dspring.shell.interactive.enabled=false \
    -jar target/report-cli.jar report export --format unsupported; then
  code=0
else
  code=$?
fi

printf 'Process exit code: %s\n' "$code"
test "$code" -eq 42
```

`$?` holds the exit code of the command that just finished, so assign it to a variable immediately after the command. Using `if ...; then ...; else code=$?; fi` also prevents `set -e` from aborting the script before you can read the error code.

### Verifying in PowerShell

```powershell
& java -Dspring.shell.interactive.enabled=false `
    -jar target/report-cli.jar report export --format csv

$code = $LASTEXITCODE
Write-Host "Process exit code: $code"
```

For the failure case:

```powershell
& java -Dspring.shell.interactive.enabled=false `
    -jar target/report-cli.jar report export --format unsupported

$code = $LASTEXITCODE
Write-Host "Process exit code: $code"

if ($code -ne 42) {
    throw "Expected exit code 42 but received $code"
}
```

`$LASTEXITCODE` stores the exit code of the most recent native process. Read it immediately after invoking `java`, before running another native command that could overwrite it.

### Verifying in Windows Command Prompt

```bat
java -Dspring.shell.interactive.enabled=false -jar target\report-cli.jar report export --format csv
echo Process exit code: %ERRORLEVEL%
```

`%ERRORLEVEL%` is the exit code of the most recently executed native command in Command Prompt.

## Checking exit codes in pipelines

When a command is piped into another program, make sure Java failures are not masked by the success code of the final command in the pipeline.

In Bash, use `pipefail`:

```bash
set -o pipefail

java -Dspring.shell.interactive.enabled=false \
    -jar target/report-cli.jar report export --format json \
    2> report.log \
    | jq '.items[]'

code=$?
printf 'Pipeline exit code: %s\n' "$code"
```

Without `pipefail`, `$?` is normally the exit code of the last command in the pipeline (`jq`). If Java fails yet `jq` receives empty input and exits with `0`, the script may mistakenly treat the whole pipeline as successful.

When running multiple commands in a script, explicitly stop or propagate the error code:

```bash
java -Dspring.shell.interactive.enabled=false \
    -jar target/report-cli.jar report export --format csv
code=$?

if [ "$code" -ne 0 ]; then
  printf 'Export failed with code %s\n' "$code" >&2
  exit "$code"
fi

echo "Export completed"
```

Wrapper scripts must preserve and propagate the error code if CI or a scheduler needs the Java program's actual outcome.

## Process testing with Java ProcessBuilder

An integration test can launch the JAR as a child process and assert the real exit code:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.File;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class ProcessExitCodeTests {

    @Test
    void unsupportedFormatReturns42() throws Exception {
        File logFile = new File("target/process-test.log");

        Process process = new ProcessBuilder(
                "java",
                "-Dspring.shell.interactive.enabled=false",
                "-jar",
                "target/report-cli.jar",
                "report", "export", "--format", "unsupported")
            .redirectErrorStream(true)
            .redirectOutput(logFile)
            .start();

        boolean finished = process.waitFor(30, TimeUnit.SECONDS);
        if (!finished) {
            process.destroyForcibly();
        }
        assertTrue(finished, "CLI process did not terminate within 30 seconds");
        assertEquals(42, process.exitValue());
    }
}
```

This test verifies that the JAR process terminated within the allowed timeout and returned code `42`. The JAR must be built before running the test, or the test must depend on the packaging task. For tests using Maven/Gradle to launch the app directly, verify that the checked return code belongs to the Java process rather than just the build tool.

## Testing distinct error categories separately

Do not test only a single business error case. Build a test matrix covering each layer:

| Case | Detection layer | What to verify |
| --- | --- | --- |
| Command succeeds | Command execution | Process returns `0`. |
| Business error with custom code | Exception mapper/ExitStatus | Process returns the agreed-upon code, e.g., `42`. |
| Unexpected exception | Exception handling | Process returns a non-zero code, typically `1`. |
| Wrong option type or missing option | Parser/binding | Error message and process status are not mistaken for success. |
| Command does not exist | Parser/command lookup | Process returns an error matching the active version's behavior. |
| Script file does not exist | Script runner | Process returns an error and does not continue as if the script succeeded. |
| Command inside script fails | Script runner | Verify whether the script stops or continues per policy and the process returns an appropriate code. |

### Parse error note in Spring Shell 4.0.4

Spring Shell 4.0.2 fixed a bug where commands returned a non-`OK` `ExitStatus` yet the non-interactive runner always exited with `0`. However, in Spring Shell 4.0.4 there are still reports of certain parse errors, unopenable script files, or unreadable script files being logged and then allowing the runner to return normally. Issue #1391 and pull request #1393 describe these cases; at the time of writing, the pull request had not yet been released in a stable version.

Therefore, separately test business errors, parse errors, and script-file errors on the exact patch version your application deploys. Do not assume all errors are mapped properly just because one command returning `ExitStatus(42)` works.

## Exit code design conventions

Exit codes form the contract between the CLI and calling programs. Keep the code table stable and document it in operational docs:

| Code | Suggested meaning |
| ---: | --- |
| `0` | Success. |
| `1` | Uncategorized error or general execution failure. |
| `2` | Invalid syntax or parameters. |
| `3` | Resource not found. |
| `4` | Insufficient permissions or authentication failure. |
| `5` | Dependent service unavailable. |
| `42` | Illustrative code for a custom business error in the examples. |

This is an application convention table; not all entries are Spring Shell defaults. On Unix-like systems, shells normally keep only the low 8 bits of a process status, so use small codes between `0` and `255` and avoid values reserved for execution errors or signals.

Do not use exit codes to pass rich business payloads. Write detailed error descriptions to stderr/logs and reserve exit codes for coarse statuses that calling programs can act on.

## Common pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Command prints an error message yet process code is `0` | Output text does not set the process exit code. | Map exceptions/`ExitStatus` and test the real process. |
| `ExitStatus` is non-zero yet CI sees no failure | Command status is not bridged to Spring Boot's process mapper, or running a buggy version. | Configure `ExitCodeExceptionMapper` and check the patch version. |
| Only `ExitStatusExceptionMapper` is configured yet process is still `0` | That mapper only returns command status. | Add a Spring Boot-layer mapper or corresponding process exit mechanism. |
| `$?` reads the wrong value | Another command ran after Java. | Capture `$?` immediately after the command being checked. |
| PowerShell shows an error yet `$LASTEXITCODE` is stale | Invoked command was not a native process or variable was not updated. | Invoke `java` directly and read `$LASTEXITCODE` right afterward. |
| Pipeline succeeds despite Java failure | Bash lacks `pipefail`; last command's code masks Java's code. | Use `set -o pipefail` or check individual process statuses. |
| Unit tests pass yet CI still gets code `0` | Unit tests do not launch a real JVM process. | Add process integration tests with `ProcessBuilder` or a shell script. |
| Parse error returns code `0` in 4.0.4 | Certain parse/script errors may only be logged and skipped. | Test separately, watch for a stable fix, and do not extrapolate from business-error test codes. |
| Calling `System.exit()` in a command method | Terminates the JVM directly, bypassing normal handling and complicating tests. | Use mappers and let the runner/bootstrap manage exit codes. |

## Checklist before putting a CLI into CI/CD

- [ ] Interactive mode is disabled for one-shot runs in Spring Shell 4.x.
- [ ] Command `ExitStatus` is distinguished from process exit code.
- [ ] Mappers are configured at the right layers: Spring Shell and Spring Boot.
- [ ] `0` is standardized for success and non-zero codes for errors.
- [ ] At least one success case and one business error case have been verified.
- [ ] Parse errors, unknown commands, and script-file errors are tested separately.
- [ ] `$?`, `$LASTEXITCODE`, or `%ERRORLEVEL%` is read immediately after the process under test.
- [ ] Bash pipelines enable `pipefail` when output passes through pipes.
- [ ] Integration tests launch the real JAR and assert `Process.exitValue()`.
- [ ] Wrapper scripts preserve and propagate error codes to CI/CD.
- [ ] `System.exit()` is not called inside regular command handlers.

## Key takeaways

A process exit code is the signal the operating system returns when the JVM exits. Spring Shell 3.x uses `CommandHandlingResult` and exception resolvers; Spring Shell 4.x uses `ExitStatus` and `ExitStatusExceptionMapper`. In Spring Boot 4 applications, `ExitCodeExceptionMapper` is the bridge that maps `CommandExecutionException` to a process code. Run the JAR in non-interactive mode and verify with Bash, PowerShell, or `ProcessBuilder`; terminal output is no substitute for verifying the process exit code. Always test parse and script errors separately on the exact patch version you deploy.

## References

- [Spring Shell 3.3.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/index.html): exit codes are primarily meaningful in non-interactive shells.
- [Spring Shell 3.3.4 — Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/mappings.html): default codes 0/1/2 and `CommandRegistration.withExitCode()` configuration.
- [Spring Shell 3.3.4 — Exception Resolving](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/resolving.html): `CommandExceptionResolver`, `CommandHandlingResult`, and `ExitCodeGenerator`.
- [Spring Shell 4.0.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html): `ExitStatusExceptionMapper` and the difference between command status and process exit code.
- [Spring Shell 4.0.4 API — `ExitStatus`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html): code and description of command status.
- [Spring Shell 4.0.3 API — `CommandExecutionException`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html): exception carrying the command execution exit code.
- [Spring Boot 4 — Application Exit](https://docs.spring.io/spring-boot/4.0/reference/features/spring-application.html): `ExitCodeGenerator`, `ExitCodeExceptionMapper`, and `SpringApplication.exit()`.
- [Spring Shell issue #1339](https://github.com/spring-projects/spring-shell/issues/1339): fixes exit code always being 0 when a command returns a non-`OK` `ExitStatus` in the non-interactive runner.
- [Spring Shell issue #1391](https://github.com/spring-projects/spring-shell/issues/1391) and [pull request #1393](https://github.com/spring-projects/spring-shell/pull/1393): cases where parse/script errors may still exit with code `0` in unpatched releases.
