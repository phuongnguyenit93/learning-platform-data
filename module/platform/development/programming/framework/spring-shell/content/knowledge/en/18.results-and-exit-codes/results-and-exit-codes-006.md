# ExitStatus and ExitStatusExceptionMapper in the 4.x Model

A command can succeed, be rejected due to input data, be unavailable, or fail when calling an external service. In Spring Shell 4, command execution outcomes are represented by `ExitStatus`; exceptions raised while a command runs can be converted into this status using `ExitStatusExceptionMapper`.

These two APIs establish a clear contract for commands and error reporting. They are especially valuable when a CLI is invoked from scripts, pipelines, or CI, where stable error codes help the next step decide whether to continue or stop. Be careful to distinguish a single command's status from the exit code of the entire JVM process: they are related, but they are not the same result layer.

## 1. The result model in Spring Shell 4

In Spring Shell 4, `Command` has an execution method that returns `ExitStatus`:

```java
ExitStatus execute(CommandContext commandContext) throws Exception;
```

`ExitStatus` is a record with two components:

```java
public record ExitStatus(int code, String description) { }
```

`code` is a numeric status code for other programs to process. `description` is a brief description that helps operators understand the outcome. A command can return a built-in status or construct a custom one:

```java
return ExitStatus.OK;

return new ExitStatus(20, "requested project not found");
```

The `Command.execute(CommandContext)` API returns `ExitStatus`; `CommandExecutor.execute(...)` also returns the command execution status. This is the contract of the 4.x command model. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html" title="Command API — Spring Shell 4.0.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutor.html" title="CommandExecutor API — Spring Shell 4.0.3"/>.

## 2. Built-in statuses

Spring Shell 4 provides common `ExitStatus` constants:

| Constant | Intended usage |
| --- | --- |
| `ExitStatus.OK` | Command completed successfully |
| `ExitStatus.USAGE_ERROR` | Invalid command invocation or input data |
| `ExitStatus.AVAILABILITY_ERROR` | Command cannot execute in the current state |
| `ExitStatus.EXECUTION_ERROR` | Error occurred during execution |

These constants make code readable and standardize meanings across commands. When finer classification is needed for scripts, the application can create `new ExitStatus(code, description)` with a custom code. The API provides `code()` and `description()` to read the two components. <Link url="https://javadoc.io/static/org.springframework.shell/spring-shell-core/4.0.3/org/springframework/shell/core/command/ExitStatus.html" title="ExitStatus API — Spring Shell 4.0.3"/>.

Do not assign code `0` to a failure scenario merely because the command caught the exception. By common CLI convention, `0` represents success and non-zero codes represent an error or an outcome that scripts need to inspect. Specific codes should be documented as part of the application's conventions.

## 3. When does a command need to return a custom status?

If a command only performs an operation and prints a result, builder or annotation registration is enough. If the application needs to distinguish business outcomes without treating them as exceptions, the command needs to return an appropriate `ExitStatus`.

For example, a data synchronization command might have three outcomes:

| Business outcome | Recommended status |
| --- | --- |
| New records present and synchronized | `ExitStatus.OK` |
| No new data, no changes needed | Custom code such as `10`, description `no new data` |
| Unable to synchronize due to remote service failure | `ExitStatus.EXECUTION_ERROR` or custom code |

"No new data" may be a normal outcome in one application and a warning condition in another. Choose codes according to the command's contract instead of assuming every no-op scenario is an error.

## 4. Returning `ExitStatus` directly with `AbstractCommand`

`Command.Builder.execute(...)` provides adapters for commands using `Consumer<CommandContext>` or `Function<CommandContext, String>`. Those forms fit commands that simply process logic and write output in the usual way. When you need to decide `ExitStatus` per outcome branch, extend `AbstractCommand` and implement `doExecute`.

Example:

```java
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.stereotype.Component;

@Component
public class SyncCommand extends AbstractCommand {

    private final SyncService syncService;

    public SyncCommand(SyncService syncService) {
        super("sync", "Sync data from the configured source");
        this.syncService = syncService;
    }

    @Override
    public ExitStatus doExecute(CommandContext context) {
        SyncResult result = syncService.sync();

        if (result.importedCount() == 0) {
            println("No new data.", context);
            return new ExitStatus(10, "no new data");
        }

        println("Synced " + result.importedCount() + " records.", context);
        return ExitStatus.OK;
    }
}
```

`AbstractCommand` provides the common command scaffolding; `doExecute` determines the result status. If you only need to return success or let exceptions flow through a mapper, `Command.Builder` or `@Command` is more concise. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html" title="AbstractCommand API — Spring Shell 4.0.3"/>.

## 5. What does `ExitStatusExceptionMapper` do?

When a command throws an exception during execution, Spring Shell can convert that exception into an `ExitStatus` via `ExitStatusExceptionMapper`. It is a functional interface taking an `Exception` and returning an `ExitStatus`:

```java
ExitStatus apply(Exception exception);
```

A mapper centralizes error-mapping rules. Instead of catching multiple exception types inside every command, the application can translate known business errors into stable codes and friendly messages.

For example, a project deployment application might have these errors:

- `ProjectNotFoundException`: project does not exist.
- `DeploymentPermissionException`: user lacks permission to deploy.
- `InvalidDeploymentRequestException`: deployment request is invalid.
- Other exceptions: uncategorized execution error.

## 6. Writing a mapper for business exceptions

Create the mapper as a Spring bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class ExitStatusConfiguration {

    @Bean
    ExitStatusExceptionMapper deploymentExceptionMapper() {
        return exception -> {
            if (exception instanceof ProjectNotFoundException) {
                return new ExitStatus(3, "project not found");
            }
            if (exception instanceof DeploymentPermissionException) {
                return new ExitStatus(4, "no permission to deploy this project");
            }
            if (exception instanceof InvalidDeploymentRequestException) {
                return ExitStatus.USAGE_ERROR;
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
```

Codes `3` and `4` in this example are application-defined conventions, not mandatory Spring Shell defaults. Descriptions should be short, suitable for operators, and free of stack traces, tokens, or sensitive information.

Map only exceptions the application clearly understands. Never convert every exception into `ExitStatus.OK`, and never return a success code for unknown errors. If an exception is uncategorized, return a general execution error status so scripts recognize that the operation failed.

## 7. Attaching a mapper with the `@Command` annotation

With annotation-based registration, the `exitStatusExceptionMapper` attribute takes the mapper bean name:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    private final DeploymentService deploymentService;

    public DeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @Command(
            name = "deploy",
            description = "Deploy a project",
            exitStatusExceptionMapper = "deploymentExceptionMapper")
    public void deploy(
            @Argument(index = 0, description = "Project name") String projectName) {
        deploymentService.deploy(projectName);
    }
}
```

Spring Shell retrieves the `deploymentExceptionMapper` bean when handling exceptions from the command. This fits well when a group of commands shares one error convention. If each command has a distinct error-code policy, create separate mappers or use programmatic configuration per command.

## 8. Attaching a mapper with `Command.Builder`

When creating commands in code, pass the mapper to `.exitStatusExceptionMapper(...)`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Bean
Command deployCommand(
        DeploymentService deploymentService,
        ExitStatusExceptionMapper deploymentExceptionMapper) {

    CommandArgument projectNameArgument = new CommandArgument.Builder()
            .index(0)
            .description("Project name")
            .type(String.class)
            .build();

    return Command.builder()
            .name("deploy")
            .description("Deploy a project")
            .arguments(projectNameArgument)
            .exitStatusExceptionMapper(deploymentExceptionMapper)
            .execute(context -> {
                String projectName = context.getArgumentByIndex(0).value();
                deploymentService.deploy(projectName);
                context.outputWriter().println("Deployed " + projectName);
            });
}
```

In the example, `execute` uses a `Consumer<CommandContext>` to perform the action and write output. If processing succeeds, the command adapter returns the default success status. If the service throws an exception, the mapper attached to the command translates it according to application rules.

If you need to return a custom code for a normal business outcome, such as "no changes", use `AbstractCommand` as shown in Section 4. A mapper only handles the exception branch; it does not override a status explicitly returned by the command.

## 9. Classifying errors at the right layer

Not every error appearing during a command invocation originates inside the command method body. Distinguish syntax parsing, conversion, validation, and execution errors:

| Layer | Examples | How it is handled |
| --- | --- | --- |
| Parsing | Missing required option, invalid command syntax | Parser reports a usage error |
| Type conversion | String `abc` cannot be converted to an integer | Conversion/binding reports an input error |
| Validation | Project name fails a constraint | Validation reports a parameter error |
| Availability | Command cannot run because not connected | `AVAILABILITY_ERROR` and unavailable reason |
| Command execution | Remote service timeout or project not found | Exception mapper or status returned by the command |

`ExitStatusExceptionMapper` is designed to map exceptions thrown during command execution. Do not assume a command's mapper will handle every parser error occurring before the command is invoked. Verify parsing and validation errors separately with integration tests.

## 10. Designing a stable error code table for scripts and CI

Exit codes form the interface between the CLI and the program calling it. If a script relies on code `3` to know a project does not exist, do not change that code arbitrarily in a minor release.

Example of an application-specific code table:

| Example code | Meaning | Script action |
| ---: | --- | --- |
| `0` | Success | Proceed to the next step |
| `3` | Project not found | Report misconfiguration or stop the pipeline |
| `4` | Permission denied | Stop and request access permissions |
| `10` | No new data | Skip the publish step if this is a valid outcome |
| `20` | Remote service error | Retry according to retry policy |
| Other codes | Uncategorized error | Stop and save logs for investigation |

This is a design example, not a fixed Spring Shell code table. Publish the code table in your README or operational docs, keep codes stable across versions, and use descriptions only to add context for operators.

Do not embed ever-changing values like timestamps, request IDs, or stack traces into `code`. Those belong in `description`, logs, or observability systems.

## 11. `ExitStatus` differs from the JVM process exit code

`ExitStatus` describes the outcome of a single command execution. In an interactive shell, one command may fail while the shell session stays alive for the user to run another command. Therefore, a command's status code does not automatically mean the JVM process exited with that code.

Spring Shell 4 provides `NonInteractiveShellRunner` for running a command or script and exiting. You can select non-interactive mode via configuration:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

When implementing automation, verify both layers:

1. The command returns the right `ExitStatus` and description.
2. The launched process actually returns the exit code expected by scripts/CI.

After running the application in non-interactive mode, check the process code in the terminal:

```bash
java -jar app.jar deploy demo
echo $?
```

In PowerShell:

```powershell
java -jar app.jar deploy demo
$LASTEXITCODE
```

The Spring Shell 4.0.4 exception-handling docs emphasize that command status and JVM process exit code are two distinct concepts; configuring a mapper alone does not configure all process exit behavior. Spring Shell 4.0.2 also fixed a bug where the non-interactive runner always returned `0`, so use at least version 4.0.2 when relying on runner exit codes and test the exact deployed artifact. <Link url="https://docs.spring.io/spring-shell/reference/execution.html" title="Execution — Spring Shell 4.0.3"/> · <Link url="https://github.com/spring-projects/spring-shell/releases" title="Spring Shell Releases"/>.

## 12. Integrating process-level exit codes with Spring Boot

Spring Boot provides `ExitCodeGenerator` and `SpringApplication.exit(...)` to determine the application's exit code. If your application needs to expose command outcomes to the operating system under a custom policy, record the final outcome in a component managing process state and supply that code to `ExitCodeGenerator`.

Minimal example of a Spring Boot launcher:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ConfigurableApplicationContext;

@SpringBootApplication
public class CliApplication {

    public static void main(String[] args) {
        ConfigurableApplicationContext context =
                SpringApplication.run(CliApplication.class, args);
        int exitCode = SpringApplication.exit(context);
        System.exit(exitCode);
    }
}
```

The launcher calls `SpringApplication.exit` to collect codes from `ExitCodeGenerator` beans or exceptions implementing that contract, then passes the code to `System.exit`. In a real application, an `ExitCodeGenerator` bean must read the final command outcome or exception according to application policy. Never put `System.exit` inside a command body, as that terminates the JVM in the middle of an interactive session and bypasses context shutdown.

If the application only runs an interactive shell, terminating the process after each command is usually unnecessary. Design a process-level bridge only when running non-interactively or when operational requirements call for it.

The Spring Boot docs describe `ExitCodeGenerator`, `SpringApplication.exit`, and passing the return code to `System.exit`. <Link url="https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.application-exit" title="Spring Boot — Application Exit"/>.

## 13. `CommandExecutionException` in the 4.x API

Spring Shell 4.0.2 added the `CommandExecutionException(String message, int exitCode)` constructor and the `getExitCode()` method. This API represents an execution error carrying an error code at the command executor/runner layer.

```java
import org.springframework.shell.core.command.CommandExecutionException;

throw new CommandExecutionException(
        "Unable to complete sync operation", 20);
```

This is a low-level API when you need to throw an execution exception with an explicit code. For business errors thrown inside commands, `ExitStatusExceptionMapper` is usually easier to manage because it centralizes mapping rules by exception type. Never wrap an exception in `CommandExecutionException` and then map it to a success code.

If you use the constructor accepting `exitCode`, check your Spring Shell version, since that constructor was introduced in 4.0.2. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html" title="CommandExecutionException API — Spring Shell 4.x"/>.

## 14. Testing `ExitStatus` and mappers

Test the mapper independently first, then test the command, and finally test the non-interactive process.

Unit test for a mapper:

```java
import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DeploymentExceptionMapperTest {

    private final ExitStatusExceptionMapper mapper = exception -> {
        if (exception instanceof ProjectNotFoundException) {
            return new ExitStatus(3, "project not found");
        }
        if (exception instanceof DeploymentPermissionException) {
            return new ExitStatus(4, "no permission to deploy this project");
        }
        return ExitStatus.EXECUTION_ERROR;
    };

    @Test
    void mapsMissingProject() {
        ExitStatus status = mapper.apply(new ProjectNotFoundException("demo"));
        assertEquals(3, status.code());
    }

    @Test
    void mapsUnknownFailureToExecutionError() {
        ExitStatus status = mapper.apply(new IllegalStateException("unexpected"));
        assertEquals(ExitStatus.EXECUTION_ERROR, status);
    }
}
```

Integration test matrix:

| Case | What to verify |
| --- | --- |
| Successful command | Returns `ExitStatus.OK` |
| Command explicitly returns custom code | `code()` and `description()` are accurate |
| Known business exception | Mapper returns the agreed-upon code |
| Unknown exception | Returns general error status, never a false success |
| Syntax error or missing option | Parser reports usage error; do not assume the command mapper handles it |
| Unavailable command | Availability status is reported properly |
| Annotation registration | Mapper bean is referenced by exact name |
| Programmatic registration | Mapper is attached via builder or appropriate setter |
| Interactive shell | Command fails yet shell stays active |
| Non-interactive runner | Process returns the exit code expected by automation |
| Multi-command script | Behavior when one command fails is verified on the target version |

Unit tests or `ShellTestClient` can verify command output and framework-level status. To verify the JVM exit code, run the JAR in a separate process and read its process exit code; in-JVM tests alone are not enough to prove the code CI receives.

## 15. Common pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| Command always returns success | Builder adapter only handles output, while error logic is swallowed or throws no exception | Return custom status via `AbstractCommand` or let exceptions pass through a mapper |
| Mapper is not called | Exception happens before the command starts or mapper is not attached to the right command | Separate parser/validation from execution; verify bean name and builder |
| Every error becomes `EXECUTION_ERROR` | Mapper does not classify business exceptions or exception was wrapped | Inspect exception types and causes according to clear rules |
| Custom codes change across releases | No stable error-code table | Publish codes and preserve backward compatibility for scripts |
| Interactive shell exits when a command fails | Calling `System.exit` directly inside a command | Return `ExitStatus` and let the shell manage the loop |
| CI always receives code `0` | Only testing output or using Spring Shell 4.0.0/4.0.1 with the runner bug | Use 4.0.2 or later and test the real process |
| Command code differs from process code | Confusing `ExitStatus` with JVM process exit code | Design runner and Spring Boot bridge explicitly when needed |
| Error message leaks internal details | Putting raw exception messages/stack traces into description | Return safe messages; store details in controlled logs |

## 16. Comprehensive hands-on exercise

Build a `deploy` command with stable result codes for automation:

1. Create business exceptions `ProjectNotFoundException`, `DeploymentPermissionException`, and `InvalidDeploymentRequestException`.
2. Create an `ExitStatusExceptionMapper` mapping those three exceptions to custom codes or appropriate `ExitStatus` constants.
3. Attach the mapper with `@Command(exitStatusExceptionMapper = "deploymentExceptionMapper")`.
4. Create an equivalent programmatic command and attach the mapper with `.exitStatusExceptionMapper(...)`.
5. Create a command extending `AbstractCommand` to return a custom code when there is no new data.
6. Document the error code table in README for scripts and CI to use.
7. Run the command in interactive mode and verify the shell stays responsive after errors.
8. Run the application with the non-interactive runner for each success and failure case; verify the exit code at the process level.
9. Test on Spring Shell 4.0.3 or newer and verify the runner bug always returning `0` was fixed since 4.0.2.
10. Write unit tests for the mapper, integration tests for the command, and end-to-end tests for the JAR.

After the exercise, you should be able to explain why a command returns `ExitStatus`, how the exception mapper converts errors to status, why command status and JVM exit code can differ, and how to verify the code CI actually receives.

## 17. Completion criteria

| Competency | Criterion |
| --- | --- |
| ExitStatus | Can read and construct `ExitStatus(code, description)` |
| Built-in constants | Properly chooses `OK`, `USAGE_ERROR`, `AVAILABILITY_ERROR`, `EXECUTION_ERROR` |
| Command | Returns custom status with `AbstractCommand` when needed |
| Exception mapping | Writes mappers classifying business exceptions with a fallback |
| Registration | Attaches mappers using `@Command` or `Command.Builder` |
| Error layering | Distinguishes parsing, conversion, validation, availability, and execution |
| Automation | Designs stable codes for script/CI handling |
| Process exit | Distinguishes command status from JVM exit code and tests the non-interactive runner |
| Version | Knows the non-interactive always-0 exit code bug was fixed in Spring Shell 4.0.2 |

## References

- [Spring Shell 4.0.3 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.3 — `ExitStatus` API](https://javadoc.io/static/org.springframework.shell/spring-shell-core/4.0.3/org/springframework/shell/core/command/ExitStatus.html)
- [Spring Shell 4.0.3 — `ExitStatusExceptionMapper` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/exit/ExitStatusExceptionMapper.html)
- [Spring Shell 4.0.3 — `AbstractCommand` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html)
- [Spring Shell 4.0.3 — Execution](https://docs.spring.io/spring-shell/reference/execution.html)
- [Spring Shell 4.0.3 — `NonInteractiveShellRunner` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/NonInteractiveShellRunner.html)
- [Spring Shell 4.0.3 — `CommandExecutionException` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandExecutionException.html)
- [Spring Shell — Release Notes](https://github.com/spring-projects/spring-shell/releases)
- [Spring Boot — Application Exit](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.application-exit)
