# Verifying Exit Codes at the Process Level

A Spring Shell command can report an error to a human operator, yet the operating system or calling tool still needs to know whether the run succeeded or failed. Bash scripts, PowerShell, CI pipelines, cron jobs, and schedulers typically inspect only the **process exit code** to decide whether to continue, retry, or mark a job failed.

In Spring Shell 4, distinguish between two status layers:

- **Command ExitStatus:** the result of a single command execution, holding a numeric code and description.
- **Process exit code:** the integer the JVM returns to the operating system when the application terminates.

These two values are related, yet they are not automatically identical. Spring Shell's **ExitStatusExceptionMapper** translates exceptions into a command status. Spring Boot's **ExitCodeExceptionMapper** translates unhandled exceptions into the application's process exit code. When running non-interactively, Spring Shell bridges these two layers via **CommandExecutionException**.

This lesson focuses on Spring Shell 4 and Spring Boot 4, covering how to configure reliable exit codes, how to test them with real child processes, and known version caveats when running scripts.

## 1. Why Verify at the Process Level?

Suppose a data import command prints the message:

~~~text
Unable to read input file.
~~~

A human reader sees the message and understands the operation failed. However, if the command finishes with a process exit code of **0**, CI or a wrapper script will treat the run as successful.

Bash example:

~~~bash
java -jar task-cli.jar import --file=missing.csv
echo $?
~~~

PowerShell example:

~~~powershell
java -jar task-cli.jar import --file=missing.csv
$LASTEXITCODE
~~~

Windows Command Prompt example:

~~~bat
java -jar task-cli.jar import --file=missing.csv
echo %ERRORLEVEL%
~~~

If the process returns **0**, a shell script normally continues as though the import succeeded. Therefore, testing screen output alone is insufficient; you must verify the exact code returned by the process.

## 2. Distinguishing ExitStatus from Process Exit Codes

Spring Shell 4's **ExitStatus** is a record with two components:

~~~java
public record ExitStatus(int code, String description) {
}
~~~

The API includes built-in statuses such as **OK**, **USAGE_ERROR**, **EXECUTION_ERROR**, and **AVAILABILITY_ERROR**. Applications can also construct custom statuses with their own code and description.

| Layer | Type | Scope | Who Reads It? |
|---|---|---|---|
| Command | ExitStatus | A single command invocation | Spring Shell and the command caller |
| Shell exception mapping | ExitStatusExceptionMapper | One command | Spring Shell |
| Boot exception mapping | ExitCodeExceptionMapper | Entire application run | Spring Boot |
| Process | JVM exit code | Entire OS process | Operating system, shell scripts, CI |

In interactive mode, multiple commands can run inside a single JVM. A failing command does not necessarily terminate the shell; the user can keep typing subsequent commands. Consequently, the final process exit code does not represent the status of every individual command executed in the REPL.

When running commands from scripts or automation, choose non-interactive mode so each application invocation corresponds to a single task whose outcome can be checked at the process level.

## 3. Running Spring Shell in Non-Interactive Mode

Spring Shell 4 launches in interactive mode by default. To execute commands from process arguments, configure:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

When this property disables interactive mode, Spring Shell uses **NonInteractiveShellRunner**. This runner executes the command supplied via process arguments and exits. It also supports executing scripts referenced with the **@** prefix:

~~~bash
java -jar task-cli.jar task list
java -jar task-cli.jar @nightly-tasks.txt
~~~

Non-interactive mode fits:

- CI/CD pipelines.
- Bash or PowerShell scripts.
- Cron and job schedulers.
- Scheduled batch jobs or automated tasks.
- Containers that run a single task and exit.

Do not rely on the process exit code to convey the outcome of an individual command inside a long-lived REPL. Inside a REPL, print clear errors, keep the shell alive, and let the user decide what to run next.

## 4. Defining an Exit Code Convention

Standardize exit codes across your entire CLI so scripts can handle outcomes consistently. The following table shows an application-defined convention:

| Code | Meaning | Use Case |
|---:|---|---|
| 0 | Success | Command completed successfully |
| 2 | Syntax or usage error | Missing argument, malformed option value |
| 3 | Invalid data | File contents violate validation rules |
| 4 | Resource not found | Requested file or record does not exist |
| 5 | I/O or external dependency failure | Cannot read file, database, or external API |
| 10 | Unexpected execution error | Unclassified internal failure |

These numbers form an application contract; not all of them are mandatory Spring Shell defaults. Pick a stable set of codes, document them, and never change the meaning of codes already consumed by external scripts.

Reserve **0** strictly for success. Never return **0** on an exception just to avoid stack traces or let the command exit quietly. When you want to show a user-friendly error message, render the message and still map the exception to a non-zero code.

## 5. Two Layers of Exception Mappers

Spring Shell 4 and Spring Boot 4 provide two distinct interfaces:

| Mapper | Package | Input | Output |
|---|---|---|---|
| **ExitStatusExceptionMapper** | org.springframework.shell.core.command.exit | Exception thrown by a command | ExitStatus |
| **ExitCodeExceptionMapper** | org.springframework.boot | Throwable causing the app to terminate | Integer process exit code |

**ExitStatusExceptionMapper** is configured per command. On annotation-based commands, the **exitStatusExceptionMapper** attribute references a Spring bean name. For builder-registered commands, configure the mapper on **Command.Builder**.

**ExitCodeExceptionMapper** is Spring Boot's mechanism. It inspects exceptions terminating the application and maps them to the integer exit code returned to the runtime environment.

Do not use one mapper as a substitute for the other. Mapping an exception to a Spring Shell ExitStatus does not by itself guarantee the JVM returns the matching process exit code.

## 6. Mapping Business Errors to ExitStatus

Suppose the application defines two error types—missing input files and invalid import data:

~~~java
public class InputFileNotFoundException extends RuntimeException {

    public InputFileNotFoundException(String message) {
        super(message);
    }
}

public class InvalidImportDataException extends RuntimeException {

    public InvalidImportDataException(String message) {
        super(message);
    }
}
~~~

Register Spring Shell's mapper:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class CommandExitStatusConfiguration {

    @Bean
    ExitStatusExceptionMapper commandExitStatusMapper() {
        return exception -> {
            if (exception instanceof InputFileNotFoundException) {
                return new ExitStatus(4, "Input file not found.");
            }
            if (exception instanceof InvalidImportDataException) {
                return new ExitStatus(3, "Invalid import data.");
            }
            return new ExitStatus(10, "Command could not complete.");
        };
    }
}
~~~

Attach the mapper to the command:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ImportCommands {

    private final ImportService importService;

    public ImportCommands(ImportService importService) {
        this.importService = importService;
    }

    @Command(
            name = "import",
            description = "Import data from a file.",
            exitStatusExceptionMapper = "commandExitStatusMapper"
    )
    public String importFile(
            @Option(longName = "file", required = true) Path file) {

        if (!Files.exists(file)) {
            throw new InputFileNotFoundException(
                    "File not found: " + file
            );
        }

        importService.importFile(file);
        return "Import succeeded.";
    }
}
~~~

The mapper returns an **ExitStatus** with code 4 or 3 depending on the exception type. For unclassified errors, it falls back to code 10 instead of defaulting to success.

For commands registered via builder, **Command.Builder.exitStatusExceptionMapper(...)** lets you pass the mapper directly rather than referencing a bean name in an annotation.

## 7. Translating Command Codes to Process Exit Codes

In non-interactive mode, when a command yields a non-zero ExitStatus, **NonInteractiveShellRunner** wraps that result in **CommandExecutionException**. This exception carries the command's exit code via **getExitCode()**.

Spring Boot can inspect that exception and map it to a process exit code using **ExitCodeExceptionMapper**:

~~~java
import org.springframework.boot.ExitCodeExceptionMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandExecutionException;

@Configuration
public class ProcessExitCodeConfiguration {

    @Bean
    ExitCodeExceptionMapper processExitCodeMapper() {
        return exception -> {
            for (Throwable current = exception;
                    current != null;
                    current = current.getCause()) {
                if (current instanceof CommandExecutionException commandException) {
                    return commandException.getExitCode();
                }
            }
            return 1;
        };
    }
}
~~~

The mapper walks the cause chain to locate **CommandExecutionException** and extract the exact code generated by Spring Shell. If no command exit code is present, it returns 1 to signal a generic failure. Never return 0 for unrecognized exceptions, as that silently masks errors.

Processing flow in non-interactive mode:

~~~mermaid
flowchart TD
    A["Process receives command"] --> B["NonInteractiveShellRunner"]
    B --> C["Command executes"]
    C --> D{"Error?"}
    D -->|No| E["ExitStatus.OK"]
    D -->|Yes| F["ExitStatusExceptionMapper"]
    F --> G["Non-zero ExitStatus"]
    G --> H["CommandExecutionException"]
    H --> I["Spring Boot ExitCodeExceptionMapper"]
    I --> J["Process exit code"]
    E --> K["Process exits with code 0"]
    J --> L["Shell script / CI verifies"]
    K --> L
~~~

**ExitStatusExceptionMapper** captures error semantics at the command level. **ExitCodeExceptionMapper** propagates that code to the application's OS exit status. Both layers work together to preserve domain exit codes when commands execute in their own process.

## 8. Spring Boot Apps Do Not Need System.exit Inside Commands

A Spring Shell 4 application can use a standard main method:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class TaskCliApplication {

    public static void main(String[] args) {
        SpringApplication.run(TaskCliApplication.class, args);
    }
}
~~~

To have the non-interactive runner execute a command, configure the property in **application.yml** and pass the command name and arguments when running the JAR.

Never call **System.exit()** from a command method or service. Doing so halts the JVM on the spot, potentially bypassing Spring context cleanup, transactions, logging flushes, and resource bean destruction.

Spring Boot also offers **ExitCodeGenerator** and **SpringApplication.exit()** when an application intentionally shuts down cleanly with a code. That mechanism suits runners managing their own lifecycle; for failing commands in non-interactive Spring Shell, let exceptions flow through Spring Boot's handling pipeline and use ExitCodeExceptionMapper.

## 9. Running Commands and Reading the Process Exit Code

With non-interactive configuration active, you can run:

~~~bash
java -jar task-cli.jar import --file=tasks.csv
echo $?
~~~

If the import succeeds, the process exits with 0. If the file does not exist and the mappers are configured, the process exits with 4.

In Bash, you can branch directly on the exit status:

~~~bash
if java -jar task-cli.jar import --file=tasks.csv; then
    echo "Import succeeded"
else
    code=$?
    echo "Import failed, exit code: $code"
    exit "$code"
fi
~~~

In PowerShell:

~~~powershell
java -jar task-cli.jar import --file=tasks.csv
if ($LASTEXITCODE -ne 0) {
    Write-Error "Import failed, exit code: $LASTEXITCODE"
    exit $LASTEXITCODE
}
~~~

When orchestrating multi-step workflows, proceed only when the exit code is 0 or an explicitly documented success code. Never rely solely on grepping for words like "succeeded" in output, since wording can vary across languages, formats, or versions.

## 10. A REPL's Exit Code Does Not Represent the Last Command

In interactive mode, Spring Shell keeps the process alive so users can issue multiple commands. A failing command may display an error message without terminating the REPL. The user can correct the input and try again.

Example:

~~~text
$ task-cli.jar
shell> import --file=missing.csv
Input file not found.
shell> task list
...
shell> quit
~~~

Do not expect the final process exit code to be 4 simply because an earlier command failed. The process exit code reflects how the entire application exited. Whenever a scheduler needs per-task exit codes, invoke commands in non-interactive mode—one task per process.

## 11. Unit Testing the Mappers

Unit testing mappers in isolation verifies that exceptions are classified properly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.ExitStatus;

class CommandExitStatusMapperTests {

    private final CommandExitStatusConfiguration configuration =
            new CommandExitStatusConfiguration();

    @Test
    void mapsMissingFileToCodeFour() {
        ExitStatus status = configuration.commandExitStatusMapper()
                .apply(new InputFileNotFoundException("missing.csv"));

        assertThat(status.code()).isEqualTo(4);
    }

    @Test
    void mapsInvalidDataToCodeThree() {
        ExitStatus status = configuration.commandExitStatusMapper()
                .apply(new InvalidImportDataException("invalid row"));

        assertThat(status.code()).isEqualTo(3);
    }
}
~~~

Unit testing Spring Boot's mapper:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.CommandExecutionException;

class ProcessExitCodeMapperTests {

    private final ProcessExitCodeConfiguration configuration =
            new ProcessExitCodeConfiguration();

    @Test
    void preservesCommandExitCode() {
        int code = configuration.processExitCodeMapper()
                .getExitCode(new CommandExecutionException("Not found", 4));

        assertThat(code).isEqualTo(4);
    }

    @Test
    void mapsUnknownFailureToNonZero() {
        int code = configuration.processExitCodeMapper()
                .getExitCode(new IllegalStateException("Unexpected"));

        assertThat(code).isEqualTo(1);
    }
}
~~~

Unit tests verify mapping rules, yet they do not prove the JVM actually terminates with that code. Add separate process-level tests to verify real termination.

## 12. Testing Commands with ShellTestClient

**@ShellTest** and **ShellTestClient** submit commands just like a user and assert on displayed output:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.core.command.annotation.Command;

@SpringBootApplication
public class TestCliApplication {

    @Command(name = "ping")
    public String ping() {
        return "ready";
    }
}
~~~

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTest;
import org.springframework.shell.test.ShellTestClient;

@ShellTest
@ContextConfiguration(classes = TestCliApplication.class)
class ShellCommandTests {

    @Autowired
    ShellTestClient client;

    @Test
    void displaysCommandOutput() throws Exception {
        var screen = client.sendCommand("ping");

        ShellAssertions.assertThat(screen).containsText("ready");
    }
}
~~~

For failing commands, test the mapper separately to verify the generated code. **ShellTestClient** verifies command execution and screen output; it does not replace verifying the exit code of a standalone JVM process.

## 13. Testing the Process with ProcessBuilder

To verify the exit code seen by the operating system, launch the JAR in a child process and check **Process.exitValue()**. The example below assumes the build has produced the JAR and passes its path via the **app.jar** system property:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.fail;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ProcessExitCodeIntegrationTests {

    @TempDir
    Path tempDir;

    @Test
    void missingInputFileReturnsExitCodeFour() throws Exception {
        Path java = Path.of(
                System.getProperty("java.home"),
                "bin",
                System.getProperty("os.name").startsWith("Windows")
                        ? "java.exe"
                        : "java"
        );
        Path jar = Path.of(System.getProperty("app.jar")).toAbsolutePath();
        Path missingFile = tempDir.resolve("missing.csv");
        Path output = tempDir.resolve("process.log");

        Process process = new ProcessBuilder(
                java.toString(),
                "-jar",
                jar.toString(),
                "import",
                "--file=" + missingFile
        )
                .redirectErrorStream(true)
                .redirectOutput(output.toFile())
                .start();

        boolean finished = process.waitFor(30, TimeUnit.SECONDS);
        if (!finished) {
            process.destroyForcibly();
            fail("CLI did not finish within the allotted time.");
        }

        assertThat(process.exitValue()).isEqualTo(4);
        assertThat(Files.readString(output))
                .contains("Input file not found.");
    }
}
~~~

This test launches a real Java process. Redirecting stdout and stderr to a file prevents pipe buffers from filling up while the test waits for the process. The timeout protects the test suite against a hanging application.

The packaged application under test must have **spring.shell.interactive.enabled=false** configured. If the runner enters the REPL and waits for input, the process test will never terminate on its own and will time out.

You can expand this into cases covering:

- Succeeding command returns 0.
- Invalid data returns 3.
- Missing file returns 4.
- Internal error returns 10.
- Invalid option or argument.
- Multi-command script where one command fails.
- Missing or unreadable script file.

When testing parse or script errors, keep the version caveat in the next section in mind.

## 14. Known Exit Code Caveat in Spring Shell 4.0.4

Spring Shell 4.0.2 fixed a bug where **NonInteractiveShellRunner** returned process exit code 0 even when a command yielded a non-zero ExitStatus. For command execution failures, the runner now creates a **CommandExecutionException** carrying that code, which Spring Boot can map to a process exit code via **ExitCodeExceptionMapper**.

However, as of November 26, 2026, Spring Shell 4.0.4 still has a reported bug in issue **#1391**: when the parser fails to parse a command, when an **@file** script does not exist or cannot be opened, or when a script line fails to read, the runner can simply log the error and exit normally with process code 0.

Pull request **#1393** proposes converting these failures into **CommandExecutionException**, though at the time of writing the PR remains open and unmerged. Therefore:

- Do not assume parse errors in non-interactive mode always yield a non-zero process exit code on 4.0.4.
- Test command execution failures separately from command parsing failures.
- Separately test missing script files, unreadable permissions, and line read errors.
- Watch for a Spring Shell release containing the fix for #1393 before relying on the new behavior.
- If strict guarantees are needed immediately on the current version, validate syntax and script existence in a launcher/wrapper layer prior to invoking Spring Shell, while keeping process-level tests to detect future changes.

This is a critical distinction between a command that parses cleanly yet fails at runtime versus a command that fails to parse upfront. Do not lump both scenarios into a single generic "error command" test.

## 15. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Output shows an error yet process code is 0 | Only checking message text or returning success status | Verify both ExitStatus and the process exit code |
| Spring Shell mapper runs yet process code stays unchanged | Confusing ExitStatusExceptionMapper with the JVM mapper | Configure Spring Boot's ExitCodeExceptionMapper |
| Command returns non-zero code yet script misses it | Running interactive REPL or wrong runner | Set spring.shell.interactive.enabled=false |
| Every exception becomes code 0 | Boot mapper returns 0 for unrecognized exceptions | Use a non-zero fallback |
| Custom error code is lost | Ignoring CommandExecutionException.getExitCode() | Extract and return the code from the exception |
| One command fails yet REPL keeps running | Interactive mode continues its loop | Do not treat process code as per-command REPL status |
| Output tests pass yet CI stays erroneously green | Tests only inspect ShellScreen or logs | Add standalone JVM process tests |
| Process test hangs | Missing timeout or process awaits input | Run non-interactively and enforce waitFor(timeout) |
| Test deadlocks while reading output | Waiting on process while stdout/stderr pipe fills up | Redirect output to a file or drain streams concurrently |
| Parse error still returns 0 on 4.0.4 | Issue #1391 in NonInteractiveShellRunner | Test separately and track fix #1393 |
| Calling System.exit in command | Terminates JVM abruptly, bypassing cleanup | Let Spring Boot manage lifecycle and exit codes |

## 16. Pre-Release CLI Checklist

- [ ] Distinguished command ExitStatus from process exit code.
- [ ] Defined the application's exit code convention.
- [ ] Configured **ExitStatusExceptionMapper** for business exceptions.
- [ ] Configured Spring Boot's **ExitCodeExceptionMapper**.
- [ ] Boot mapper preserves codes from **CommandExecutionException.getExitCode()**.
- [ ] Unrecognized exceptions always produce a non-zero process code.
- [ ] Enabled non-interactive mode for automation runs.
- [ ] Tested both succeeding and failing commands.
- [ ] Verified behavior using a separate JVM process.
- [ ] Enforced timeouts on process tests.
- [ ] Tested script and parser failures separately.
- [ ] Checked known caveats of the deployed Spring Shell version.
- [ ] No calls to **System.exit()** in commands or services.
- [ ] CI inspects exit codes rather than only grepping logs.

Process-level verification is the final gate proving your CLI integrates reliably with shell scripts, CI pipelines, and job schedulers. Keep error codes consistent from commands down to the JVM, test using real child processes, and verify both parser and script error paths. That way, human-readable messages and machine-readable exit signals accurately reflect execution outcomes.

## References

- [Spring Shell 4 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html) — ExitStatusExceptionMapper and per-command mapper configuration.
- [Spring Shell 4 — Execution](https://docs.spring.io/spring-shell/reference/execution.html) — interactive mode, non-interactive mode, and ShellRunner.
- [Spring Shell 4 API — ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html) — command status, code, and description.
- [Spring Shell 4 API — CommandExecutionException](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html) — exception carrying the command's exit code.
- [Spring Shell 4 API — NonInteractiveShellRunner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html) — runner executing commands or scripts without entering the REPL.
- [Spring Boot 4 API — ExitCodeExceptionMapper](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/ExitCodeExceptionMapper.html) — mapping exceptions to application exit codes.
- [Spring Boot 4 — SpringApplication / Application Exit](https://docs.spring.io/spring-boot/4.0/reference/features/spring-application.html) — application context lifecycle, ExitCodeGenerator, and SpringApplication.exit.
- [Spring Shell 4 — Testing](https://docs.spring.io/spring-shell/reference/testing.html) — ShellTest, ShellTestClient, and end-to-end testing.
- [Spring Shell issue #1339](https://github.com/spring-projects/spring-shell/issues/1339) — fix for non-zero command ExitStatus still returning process code 0; fixed in Spring Shell 4.0.2.
- [Spring Shell issue #1391](https://github.com/spring-projects/spring-shell/issues/1391) — process exit code 0 bug when command parsing or script files fail.
- [Spring Shell pull request #1393](https://github.com/spring-projects/spring-shell/pull/1393) — proposal to throw CommandExecutionException for parse and script-reading errors.
- [Spring Shell releases](https://github.com/spring-projects/spring-shell/releases) — release history and changes across Spring Shell 4.x.
