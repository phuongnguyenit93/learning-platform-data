# Using Exit Codes to Coordinate with OS Shells or CI

When a command runs inside a script or CI pipeline, the calling system needs to know whether the operation succeeded or failed without parsing every message printed on screen. Exit codes provide a concise signal for operating system shells, scripts, and automation tools.

Spring Shell 4.x represents an execution outcome using `ExitStatus`. In non-interactive mode, `NonInteractiveShellRunner` runs a command or script and then terminates. To integrate properly with the operating system, you need to understand two layers of results: the command status inside Spring Shell and the exit code of the JVM process. These two layers are related, but they are not the same value.

## 1. Exit Codes Are Signals to the Calling Process

A process returns an integer when it terminates. Following the standard convention of Unix and most CI tools:

- `0` indicates that the operation succeeded.
- Any non-zero value indicates an error or a result requiring special handling.

For example, a pipeline might run a validation check before deploying:

~~~text
validate-config
deploy
notify
~~~

If `validate-config` returns `0`, the script can continue. If the command returns a non-zero code, the script or CI can stop the pipeline, mark the job failed, or execute an error-handling branch.

An exit code does not replace an error message. The message explains what happened; the exit code tells the calling process whether to continue or stop.

## 2. Designing an Exit Code Convention for the CLI

Standardize on a small, stable code table used consistently across commands:

| Code | Suggested meaning | Script/CI action |
|---:|---|---|
| `0` | Success | Proceed to the next step |
| `1` | Unclassified execution error | Stop and report failure |
| `2` | Invalid input or syntax | Fix parameters or configuration |
| `3` | Insufficient permissions | Check account or access rights |
| `4` | Unable to connect to dependent service | Check service and retry per policy |
| `5` | Resource not found | Check name or path |

This is an application convention, not a mandatory Spring Shell code table. Pick small, memorable codes and document them in the CLI documentation. Avoid changing the meaning of a code across versions if external scripts depend on it.

In Unix environments, certain values have special meaning to shells or represent signals. For compatibility, choose small error codes in the range `1` to `125`, while reserving `0` for success.

## 3. ExitStatus in Spring Shell 4.x

Spring Shell 4.x uses the `ExitStatus` record in package `org.springframework.shell.core.command`:

~~~java
import org.springframework.shell.core.command.ExitStatus;
~~~

This record contains two components:

| Component | Type | Meaning |
|---|---|---|
| `code` | `int` | Status code of the command execution |
| `description` | `String` | Status description or failure reason |

Spring Shell provides standard statuses:

| Constant | Purpose |
|---|---|
| `ExitStatus.OK` | Command executed successfully |
| `ExitStatus.USAGE_ERROR` | Invocation or input data error |
| `ExitStatus.AVAILABILITY_ERROR` | Command is unavailable in the current state |
| `ExitStatus.EXECUTION_ERROR` | Error while executing the command |

When application-specific codes are needed, create a status using the constructor:

~~~java
new ExitStatus(2, "invalid input file")
new ExitStatus(4, "remote service is unavailable")
~~~

Custom codes must follow the convention published by your CLI. Do not let each command invent arbitrary numbers without shared documentation.

## 4. Returning ExitStatus Directly from Programmatic Commands

For commands built with the programmatic API, `AbstractCommand` allows returning `ExitStatus` directly from `doExecute`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class HealthCommandConfiguration {

    @Bean
    Command checkRemoteService(RemoteHealthService healthService) {
        return new AbstractCommand(
                "check-remote",
                "Check the availability of the remote service") {

            @Override
            public ExitStatus doExecute(CommandContext context) {
                if (healthService.isHealthy()) {
                    println("Remote service is healthy.", context);
                    return ExitStatus.OK;
                }

                println("Remote service is unavailable.", context);
                return new ExitStatus(4, "remote service is unavailable");
            }
        };
    }
}
~~~

`doExecute` determines the final status. When the service is healthy, the command returns `ExitStatus.OK`. When the service is unavailable, the command returns code `4` with a description. `NonInteractiveShellRunner` inspects this status to decide whether the process continues normally or raises an execution error.

Commands declared with `@Command` typically return data for Spring Shell to display or throw an exception when an error occurs. For this command style, you can use `ExitStatusExceptionMapper` to map exceptions into statuses.

## 5. Mapping Exceptions to ExitStatus

Spring Shell's `ExitStatusExceptionMapper` is a functional interface taking an `Exception` and returning an `ExitStatus`. You can declare the mapper as a Spring bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class CommandExitStatusConfiguration {

    @Bean
    ExitStatusExceptionMapper importExitStatusMapper() {
        return exception -> {
            if (exception instanceof InvalidInputException) {
                return new ExitStatus(2, "invalid input");
            }
            if (exception instanceof AccessDeniedException) {
                return new ExitStatus(3, "access denied");
            }
            if (exception instanceof RemoteServiceException) {
                return new ExitStatus(4, "remote service is unavailable");
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
~~~

The annotated command references the mapper by bean name:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ImportCommands {

    private final ImportService importService;

    ImportCommands(ImportService importService) {
        this.importService = importService;
    }

    @Command(
            name = "import-users",
            description = "Import users from a file",
            exitStatusExceptionMapper = "importExitStatusMapper"
    )
    public String importUsers(
            @Option(
                    longName = "file",
                    required = true,
                    description = "Path to the input file"
            )
            String file) {

        importService.importUsers(file);
        return "Users imported successfully.";
    }
}
~~~

When `ImportService` throws `InvalidInputException`, the mapper returns an `ExitStatus` with code `2`. When the service throws `AccessDeniedException`, the mapper returns code `3`. Unhandled exceptions receive `ExitStatus.EXECUTION_ERROR`.

In the programmatic model, you can attach a mapper directly with `Command.Builder.exitStatusExceptionMapper(...)`. Registering by bean name in `@Command` fits annotated commands; the builder fits commands constructed in code.

## 6. Distinguishing the Two Mapper Types

This is crucial when integrating Spring Shell with the operating system:

| Mapper | Package | Input | Output | Scope |
|---|---|---|---|---|
| `ExitStatusExceptionMapper` | `org.springframework.shell.core.command.exit` | `Exception` inside a command | `ExitStatus` | Command status |
| `ExitCodeExceptionMapper` | `org.springframework.boot` | `Throwable` causing the application to terminate with an error | `int` | Spring Boot process exit code |

The two interfaces have similar names, but they solve problems at two different layers.

`ExitStatusExceptionMapper` helps Spring Shell classify command errors and produce readable descriptions. In non-interactive mode, when a command returns a status other than `OK`, the runner creates a `CommandExecutionException` carrying that error code.

Spring Boot's `ExitCodeExceptionMapper` receives the exception that terminates the application and maps it to a process exit code. This is where you can extract the code from `CommandExecutionException` so the operating system or CI receives the expected result.

The Spring Shell 4.0.4 documentation emphasizes that command status differs from the JVM exit code. Configuring Spring Shell's mapper alone does not mean you have configured the process exit code.

## 7. Forwarding Command Codes to Process Exit Codes in Spring Boot

When the application runs via `NonInteractiveShellRunner`, command errors are converted into `CommandExecutionException`. This exception provides `getExitCode()`. You can declare a Spring Boot mapper to preserve that code:

~~~java
import org.springframework.boot.ExitCodeExceptionMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.CommandExecutionException;

@Configuration
class ProcessExitCodeConfiguration {

    @Bean
    ExitCodeExceptionMapper shellProcessExitCodeMapper() {
        return exception -> {
            Throwable current = exception;

            while (current != null) {
                if (current instanceof CommandExecutionException commandException) {
                    return commandException.getExitCode();
                }
                current = current.getCause();
            }

            return 1;
        };
    }
}
~~~

The mapper walks the cause chain because Spring Boot may wrap the exception in another exception when the runner fails. If it finds a `CommandExecutionException`, the mapper returns the exact code Spring Shell attached to the command. If the error did not come from a command—such as a startup failure or another infrastructure error—the mapper returns `1` per the application's general convention.

Spring Boot uses `ExitCodeExceptionMapper` when `SpringApplication` handles an error that causes the application to exit. In the non-interactive startup flow, `NonInteractiveShellRunner` executes as an `ApplicationRunner`; command errors are thrown out of the runner and can be mapped by Spring Boot to a process exit code.

Do not confuse the Spring Boot mapper in this example with the Spring Shell mapper in the previous section. One produces an `ExitStatus`; the other produces an integer for the process.

## 8. Choosing Non-Interactive Mode for Single-Shot Commands

In Spring Shell 4.x, interactive mode is enabled by default. When an application needs to run one command from process arguments and exit, set:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
~~~

You can set this property in configuration for batch/CI environments or via an environment variable:

~~~text
SPRING_SHELL_INTERACTIVE_ENABLED=false
~~~

In interactive mode, a command may return an error status while the shell session continues so the user can enter another command. The process exit code only has meaning when the application terminates. Therefore, scripts and CI should run the application in non-interactive mode instead of opening a REPL and waiting for the user to exit.

When running in non-interactive mode, the runner handles a single command or script and exits. Example:

~~~text
java -jar user-admin.jar import-users --file=users.csv
~~~

The command above assumes the application is configured with `spring.shell.interactive.enabled=false`. If the command succeeds, the process returns `0`. If the command returns an error status, the runner converts that status into an execution failure and Spring Boot can use the process mapper to return a non-zero code.

## 9. Reading Exit Codes in Operating System Shells

After the process exits, the operating system shell provides the exit code so the script can decide the next step.

### Bash or POSIX-Compatible Shells

`$?` holds the code of the command that just ran. Read it immediately after the command:

~~~bash
java -jar user-admin.jar import-users --file=users.csv
status=$?

if [ "$status" -eq 0 ]; then
    echo "Import completed"
else
    echo "Import failed with exit code $status"
    exit "$status"
fi
~~~

If a command is inside a pipeline, Bash by default takes the exit code of the last command in the pipeline. Use `set -o pipefail` when the pipeline must fail if any component command fails:

~~~bash
set -o pipefail
java -jar user-admin.jar export --format=csv | gzip > users.csv.gz
~~~

### Windows PowerShell

For native processes like `java.exe`, `$LASTEXITCODE` holds the process exit code:

~~~powershell
java -jar user-admin.jar import-users --file=users.csv
$status = $LASTEXITCODE

if ($status -eq 0) {
    Write-Host "Import completed"
}
else {
    Write-Error "Import failed with exit code $status"
    exit $status
}
~~~

`$?` in PowerShell is the boolean success/failure status of the most recent statement, whereas `$LASTEXITCODE` is the integer returned by the native program. When forwarding Java's exact exit code to the next step, save `$LASTEXITCODE` immediately after running the process.

### Windows Command Prompt

In `cmd.exe`, `%ERRORLEVEL%` holds the exit code of the program that just ran:

~~~bat
java -jar user-admin.jar import-users --file=users.csv
if errorlevel 1 exit /b %ERRORLEVEL%
~~~

## 10. Using Exit Codes in CI

Most CI runners treat code `0` as success and any non-zero code as failure. Therefore, a command can be placed directly in a step:

~~~yaml
steps:
  - name: Import users
    run: java -jar user-admin.jar import-users --file=users.csv
~~~

If the application runs properly in non-interactive mode and propagates exit codes accurately, CI automatically marks the step failed when the command returns an error code.

Do not catch an error and merely print a message while still returning `0`. For example, the following script swallows the error signal:

~~~bash
java -jar user-admin.jar import-users --file=missing.csv || echo "Import failed"
~~~

Because `echo` succeeds, the final status of that line can be `0`. If you need to log first and still preserve the failure, save the code before logging and return that code:

~~~bash
java -jar user-admin.jar import-users --file=missing.csv
status=$?

if [ "$status" -ne 0 ]; then
    echo "Import failed; stopping pipeline"
    exit "$status"
fi
~~~

In a multi-step workflow, let commands return an error code immediately when an error occurs. Subsequent steps should run only when the preceding step succeeded, unless the pipeline is explicitly configured to continue after errors.

## 11. Scripts Containing Multiple Commands

`NonInteractiveShellRunner` can accept a script by placing `@` before the file path:

~~~text
java -jar user-admin.jar @nightly-import.shell
~~~

Example script contents:

~~~text
check-connection
import-users --file=users.csv
rebuild-index
~~~

The runner executes each line sequentially. When a command returns a status other than `OK`, the runner reports an error and stops subsequent commands in the script. Order scripts by dependency: check the environment first, import data second, and run aggregation tasks last.

Syntax errors on script lines, missing script files, and file-read errors must also be verified at the process level. These conditions happen before or outside command execution and therefore do not necessarily pass through the command's `ExitStatusExceptionMapper`.

## 12. Version Notes and Parse Errors

Spring Shell 4.0.2 fixed a bug in which `NonInteractiveShellRunner` always returned `0` when command execution failed. Therefore, when relying on command error codes, use 4.0.2 or later and verify the actual packaged version.

Another case requires attention: in Spring Shell 4.0.4, issue #1391 noted that command parse errors, unopenable script files, or script read errors might only be logged and then the runner exits normally with code `0`. PR #1393 proposed converting these cases into `CommandExecutionException`, though at the time of inspection the PR had not yet landed in a release. Therefore, do not assume every syntax error is guaranteed to return a non-zero code solely because a command mapper is configured.

For CLIs used in CI, test these cases separately:

- Command runs successfully.
- Command executes but business logic fails.
- Option/argument has the wrong type or is missing.
- Unparseable command line.
- Missing script file.
- An invalid line inside a script.

If your running version returns `0` for parse errors, validate syntax ahead of time in scripts, upgrade to a version with the fix once released, or add an application-level launcher/validation layer. Never let a pipeline treat a syntactically invalid command as successful.

## 13. Testing Exit Codes at Two Levels

`ShellTestClient` is useful for testing command behavior inside the application:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ShellTest
@ContextConfiguration(classes = ImportCommands.class)
class ImportCommandsTests {

    @Autowired
    ShellTestClient client;

    @MockitoBean
    ImportService importService;

    @Test
    void printsSuccessMessage() throws Exception {
        ShellScreen screen = client.sendCommand(
                "import-users --file=users.csv");

        ShellAssertions.assertThat(screen)
                .containsText("Users imported successfully");
    }
}
~~~

This test verifies command behavior and displayed messages. It does not replace testing the JVM process exit code.

To verify the code received by the operating system, run the packaged application in a child process:

~~~java
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class ImportProcessExitCodeTests {

    @Test
    void returnsZeroWhenImportSucceeds() throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
                "java",
                "-jar",
                "user-admin.jar",
                "import-users",
                "--file=users.csv"
        );
        builder.environment().put(
                "SPRING_SHELL_INTERACTIVE_ENABLED", "false");
        Process process = builder.redirectErrorStream(true).start();

        String output = new String(
                process.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8
        );
        int exitCode = process.waitFor();

        assertThat(exitCode).isEqualTo(0);
        assertThat(output).contains("Users imported successfully");
    }
}
~~~

This test assumes the artifact has been built and resides at the path passed to `ProcessBuilder`. You can add similar tests for business error codes and parse errors.

For failure cases, configure tests so the service throws an exception classified by the mapper, then assert the process returns the expected standardized code. Also add tests for parse and script errors because they follow a different handling path than in-command errors.

## 14. Maintaining Exit Code Conventions as a CLI Contract

Once external scripts depend on error codes, those codes become part of the application's public interface:

- Publish the code table in the CLI documentation.
- Keep code meanings stable across releases.
- Use the same code for the same category of error across commands.
- Put detailed information in output or logs; do not try to cram every detail into a numeric code.
- Test both success and failure codes at the process level.
- Never return a success code after catching an error and merely printing a warning.

A small, clear convention allows shell scripts and CI to handle failures consistently without parsing message text.

## 15. Common Errors

| Symptom | Cause | How to resolve |
|---|---|---|
| CI always succeeds even when the command prints an error | Only checking output or script swallowed the error code | Check the process exit code and propagate non-zero codes |
| Command has error `ExitStatus` but process lacks matching code | Only configured `ExitStatusExceptionMapper` | Add Spring Boot-level mapping and test the process |
| All errors return code 1 | Using a single generic code for all exceptions | Map error types to documented codes |
| Cannot retrieve code in PowerShell | Reading `$?` instead of `$LASTEXITCODE` | Save `$LASTEXITCODE` immediately after the native process |
| Bash pipeline masks failure | `pipefail` not enabled or taking the last command's code | Use `set -o pipefail` and check the code |
| Error in script stops subsequent lines | Runner stops script when a command returns an error status | Order commands by dependency and handle errors in the calling script |
| Parse error still returns code 0 | Parser branch only logs and exits normally in the running version | Test parse errors separately and check version-specific fixes |
| Exit codes change across releases | No shared convention | Publish and maintain the code table as a CLI contract |

## 16. Hands-On Exercise

Create a `backup` command with these cases:

- Success: backup finishes, returns `ExitStatus.OK`.
- Failure due to missing source path: returns code `2` with description `source path does not exist`.
- Failure due to unreachable storage service: returns code `4` with description `storage service is unavailable`.

Requirements:

1. Create a Spring Shell `ExitStatusExceptionMapper` to map the two business exceptions.
2. Create a Spring Boot `ExitCodeExceptionMapper` to extract the code from `CommandExecutionException`.
3. Run the application in non-interactive mode.
4. Write a Bash or PowerShell script that reads the exit code and stops when backup fails.
5. Write tests for success output, business error codes, and process exit codes.
6. Try a syntactically invalid command and a missing script file to check the behavior of your Spring Shell version.

Test commands:

~~~text
backup --source=documents --destination=archive
backup --source=missing --destination=archive
backup --source=documents --destination=remote-store
java -jar backup-cli.jar backup --source=documents
~~~

After completing the exercise, make sure you can explain the difference between `ExitStatus.code()`, `CommandExecutionException.getExitCode()`, and the process exit code read by the operating system shell.

## References

- [Spring Shell 4.0.4 – Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.4 – Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell API – ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html)
- [Spring Shell API – ExitStatusExceptionMapper](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/exit/ExitStatusExceptionMapper.html)
- [Spring Shell API – CommandExecutionException](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html)
- [Spring Shell 4.0.2 Release Notes – non-interactive exit-code fix](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.2)
- [Spring Shell issue #1391 – parse errors and process exit code](https://github.com/spring-projects/spring-shell/issues/1391)
- [Spring Shell PR #1393 – proposed parse-error exit-code fix](https://github.com/spring-projects/spring-shell/pull/1393)
- [Spring Boot 4 – Application Exit](https://docs.spring.io/spring-boot/4.0/reference/features/spring-application.html)
- [Spring Boot API – ExitCodeExceptionMapper](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/ExitCodeExceptionMapper.html)
