# Attaching Error Mappers with Annotations or Builders for the Right Version

When a command throws an exception, Spring Shell must decide which message to display and which status code represents that outcome. If every error turns into a single generic message, scripts and CI systems cannot tell input errors, missing resources, and execution failures apart.

The error-mapping API changed significantly between Spring Shell 3.x and 4.x:

- **Spring Shell 3.3:** the legacy annotation model uses `@ExceptionResolver` and can be combined with `@ExitCode`. The `CommandRegistration` model uses `.withErrorHandling().resolver(...)` and `.withExitCode().map(...)`.
- **Spring Shell 4.x:** the new API unifies around `ExitStatusExceptionMapper`. Annotated commands reference a bean via `exitStatusExceptionMapper`; builder commands receive the mapper via `.exitStatusExceptionMapper(...)`.

Do not mix 3.x's `CommandExceptionResolver` and `CommandHandlingResult` with 4.x's `ExitStatusExceptionMapper` and `ExitStatus`. This lesson uses Spring Shell 3.3.4 and 4.0.4 as reference versions.

## 1. Why is exception mapping needed?

A command can fail for many reasons:

| Scenario | Example exception | Expected CLI feedback |
|---|---|---|
| Invalid data | `IllegalArgumentException` | Guidance on fixing the input |
| Resource not found | `ProjectNotFoundException` | Specify which project ID does not exist |
| Insufficient permissions | `AccessDeniedException` | Notify that the operation was denied |
| Dependent service unavailable | `ServiceUnavailableException` | Notify that the operation may be retried |
| Unexpected error | `RuntimeException` | Generic execution error message |

A command can throw exceptions from the application service or domain layer. The mapper translates that exception into an outcome suited for CLI users and the calling environment.

For example, an application can define the convention: `0` is success, `2` is invalid input, `4` is resource not found, `5` is operation denied, and `1` is an uncategorized execution error. This is an application convention, not mandatory codes imposed by Spring Shell. Publish the code table and keep it stable when external scripts depend on it.

## 2. Distinguishing error handling and exit codes

Two responsibilities often happen together yet serve different roles:

- **Exception handling:** decides which errors are recognized, which message is displayed, and whether the exception is handled or forwarded.
- **Exit code mapping:** determines the numeric code representing the command outcome in non-interactive runs.

In Spring Shell 3.3, `CommandHandlingResult` can carry both a message and an exit code. In Spring Shell 4.x, `ExitStatus` is a record containing `code` and `description`.

A command's status code must also be distinguished from the JVM process exit code. Specifically in Spring Shell 4.x, `ExitStatusExceptionMapper` produces the command status; configuring a mapper alone does not automatically configure the process exit code. If CI needs to receive the process exit code, verify how the runner or Spring Boot integration layer translates command results into process codes in your deployed application.

Exit codes are most meaningful when commands run in non-interactive mode. Inside a REPL session, users normally keep entering commands after one command fails.

## 3. Spring Shell 3.3: handling errors with @ExceptionResolver

In the legacy Spring Shell 3.x annotation model, command classes are marked with `@ShellComponent`. You can declare `@ExceptionResolver` methods in that class to handle exceptions thrown by its command methods.

Example command throwing an exception when a project does not exist:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ProjectCommands {

    @ShellMethod("Deploy a project")
    public String deploy(String projectId) {
        throw new ProjectNotFoundException(projectId);
    }
}
```

Declaring the resolver in the same class:

```java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
public CommandHandlingResult handleProjectNotFound(
        ProjectNotFoundException exception) {

    return CommandHandlingResult.of(
        "Project not found: " + exception.getMessage(),
        4
    );
}
```

In this example, `@ExceptionResolver` marks the exception-handling method; the parameter type `ProjectNotFoundException` specifies which error type the method handles; `CommandHandlingResult.of(message, exitCode)` returns both the message and the status code.

If the resolver method takes an `Exception` parameter, you can specify the exception types in the annotation value:

```java
@ExceptionResolver({
    ProjectNotFoundException.class,
    IllegalArgumentException.class
})
public CommandHandlingResult handleKnownErrors(Exception exception) {
    return CommandHandlingResult.of(
        "Cannot execute command: " + exception.getMessage(),
        2
    );
}
```

Prefer declaring specific exception types as parameters whenever possible. When multiple resolver methods match, Spring Shell uses exception type depth to choose; matching the root exception is normally preferred over matching a nested cause.

### 3.1. Using @ExitCode when a resolver returns String or void

`@ExitCode` lets you set the exit code on an `@ExceptionResolver` method.

If the resolver returns `String`, the string is written to the console. Without `@ExitCode`, this case uses default code `1`:

```java
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.command.annotation.ExitCode;

@ExceptionResolver
@ExitCode(code = 4)
public String handleProjectNotFound(ProjectNotFoundException exception) {
    return "Project not found: " + exception.getMessage();
}
```

If the resolver returns `void`, Spring Shell treats the exception as handled and defaults to code `0`. For errors that must signal failure, set `@ExitCode` explicitly:

```java
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.command.annotation.ExitCode;
import org.springframework.shell.jline.Terminal;

@ExceptionResolver
@ExitCode(code = 4)
public void handleProjectNotFound(
        ProjectNotFoundException exception,
        Terminal terminal) {

    terminal.writer().println(
        "Project not found: " + exception.getMessage()
    );
    terminal.writer().flush();
}
```

`CommandHandlingResult` is often easier to read when you need to return both a message and an exit code in one value. `@ExitCode` is handy when you want to keep a `String` or `void` return type.

## 4. Spring Shell 3.3: attaching a resolver via CommandRegistration.Builder

In the `CommandRegistration` command model, you can attach a `CommandExceptionResolver` directly to the registration via `withErrorHandling()`.

A resolver is an implementation of `CommandExceptionResolver`. The `resolve(Exception)` method returns a `CommandHandlingResult` if it handles the error, or `null` to pass the exception to the next resolver.

Example:

```java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

public class ProjectCommandExceptionResolver
        implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof ProjectNotFoundException) {
            return CommandHandlingResult.of(
                "Project not found: " + exception.getMessage(),
                4
            );
        }

        if (exception instanceof IllegalArgumentException) {
            return CommandHandlingResult.of(
                "Invalid command input: " + exception.getMessage(),
                2
            );
        }

        // Do not handle this error type; let the next resolver decide.
        return null;
    }
}
```

Attach the resolver to a `CommandRegistration`:

```java
CommandRegistration.builder()
    .command("project deploy")
    .withErrorHandling()
        .resolver(new ProjectCommandExceptionResolver())
        .and()
    // Declare target and command properties here.
    .build();
```

Resolvers attached directly to a command run before global resolvers. This works well when one command has custom error rules. If multiple commands share rules, register the `CommandExceptionResolver` implementation as a Spring bean for global handling. Use `@Order` or `Ordered` to adjust global resolver order relative to default resolvers.

## 5. Spring Shell 3.3: mapping exceptions to codes with withExitCode

`withErrorHandling()` lets you handle exceptions and return both a message and a code in `CommandHandlingResult`. If you only need to map exceptions to integers, `CommandRegistration.Builder` also provides `withExitCode()`.

Example mapping by exception class:

```java
CommandRegistration.builder()
    .command("project deploy")
    .withExitCode()
        .map(ProjectNotFoundException.class, 4)
        .map(IllegalArgumentException.class, 2)
        .and()
    // Declare target and command properties here.
    .build();
```

You can use a general mapping function if the error code is stored inside the exception:

```java
.withExitCode()
    .map(ProjectNotFoundException.class, 4)
    .map(throwable -> {
        if (throwable instanceof CodedProjectException coded) {
            return coded.getExitCode();
        }
        return 1;
    })
    .and()
```

`map(Class<? extends Throwable>, int)` declares a code for an exception class. `map(Function<Throwable, Integer>)` lets you compute the code dynamically from the received exception.

| Builder API | Role |
|---|---|
| `withErrorHandling().resolver(...)` | Handles exceptions and can return both a message and a code |
| `withExitCode().map(...)` | Maps exceptions to integers |
| Combining both APIs | Separates error messages from exit code rules when needed |

The Spring Shell 3.3 documentation explicitly states that exit codes cannot be customized via annotation-based configuration for the new `CommandRegistration` model. When code mapping is needed in that model, use the builder. `@ExceptionResolver` and `@ExitCode` belong to the legacy `@ShellComponent` resolver-method mechanism.

### 5.1. Global resolvers vs. per-command resolvers

Spring Shell 3.3 supports registering `CommandExceptionResolver` in two scopes:

- **Global:** declare the resolver as a bean in the ApplicationContext.
- **Per command:** attach the resolver on `CommandRegistration.Builder`.

Per-command resolvers are evaluated before global resolvers. Among global resolvers, order can be controlled with `@Order` or `Ordered`.

A resolver that does not handle an exception should return `null`. If a resolver returns a `CommandHandlingResult`, the exception is considered handled and the resolver chain stops processing it.

Do not write a global resolver that catches all exceptions and returns a success result. That discards failure information and causes scripts to proceed as though the command succeeded.

## 6. Spring Shell 4.x: ExitStatusExceptionMapper

Spring Shell 4.x replaces the 3.x exception-handling model with `ExitStatusExceptionMapper`. This interface is in package:

```java
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;
```

`ExitStatusExceptionMapper` is a functional interface accepting an `Exception` and returning an `ExitStatus`. `ExitStatus` represents command status using `code` and `description`.

Built-in statuses:

| Constant | Meaning |
|---|---|
| `ExitStatus.OK` | Command succeeded |
| `ExitStatus.EXECUTION_ERROR` | Error during execution |
| `ExitStatus.USAGE_ERROR` | Invalid syntax or usage |
| `ExitStatus.AVAILABILITY_ERROR` | Command unavailable |

You can create the mapper as a Spring bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class CommandErrorConfiguration {

    @Bean
    public ExitStatusExceptionMapper projectErrorMapper() {
        return exception -> {
            if (exception instanceof ProjectNotFoundException) {
                return new ExitStatus(
                    4,
                    "Project not found: " + exception.getMessage()
                );
            }

            if (exception instanceof IllegalArgumentException) {
                return new ExitStatus(
                    2,
                    "Invalid command input: " + exception.getMessage()
                );
            }

            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
```

The mapper can return a tailored `ExitStatus` for each exception type. For unrecognized exceptions, return an appropriate generic error status rather than returning `ExitStatus.OK`.

## 7. Attaching a mapper with `@Command` attributes in 4.x

In Spring Shell 4.x's new annotation model, `@Command` has an `exitStatusExceptionMapper` attribute. Its value is the mapper bean name in the Spring context.

Example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    @Command(
        name = "project deploy",
        description = "Deploy project",
        exitStatusExceptionMapper = "projectErrorMapper"
    )
    public String deploy(
            @Option(longName = "id", required = true) String projectId) {

        deployProject(projectId);
        return "Deployed project " + projectId;
    }

    private void deployProject(String projectId) {
        throw new ProjectNotFoundException(projectId);
    }
}
```

The name `projectErrorMapper` must match the declared bean name. If the `@Bean` method is named `projectErrorMapper`, Spring uses that as the default bean name. You can specify an explicit name in `@Bean("...")` if needed.

This is an attribute on the `@Command` annotation in the new 4.x API. Do not apply this attribute to `@ShellMethod` or assume `@Command` in every 3.x version shares the same attribute.

## 8. Attaching a mapper with Command.Builder in 4.x

When creating commands programmatically, pass the mapper directly into `Command.Builder.exitStatusExceptionMapper(...)`.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class ProjectCommandConfiguration {

    @Bean
    public Command deployProjectCommand(
            ExitStatusExceptionMapper projectErrorMapper) {

        return Command.builder()
            .name("project deploy")
            .description("Deploy project")
            .exitStatusExceptionMapper(projectErrorMapper)
            .execute(context -> {
                throw new ProjectNotFoundException("payments");
            });
    }
}
```

The builder takes an `ExitStatusExceptionMapper` instance. In the example, Spring injects the `projectErrorMapper` bean into the `@Bean` method, and the builder attaches the mapper to the command.

| Declaration style | How the mapper is linked |
|---|---|
| `@Command` annotation | Bean name via `exitStatusExceptionMapper = "projectErrorMapper"` |
| Programmatic `Command.Builder` | Instance via `.exitStatusExceptionMapper(projectErrorMapper)` |

Choose annotations when the command is declared on a Spring bean method. Choose the builder when the command is constructed directly in code and needs the mapper passed as a dependency.

## 9. API migration table between 3.x and 4.x

When upgrading, migrate the interface, the result type, and how the mapper is attached:

| Need | Spring Shell 3.3 | Spring Shell 4.x |
|---|---|---|
| Resolver type | `CommandExceptionResolver` | `ExitStatusExceptionMapper` |
| Result type | `CommandHandlingResult` | `ExitStatus` |
| Legacy annotation method | `@ExceptionResolver`, optionally with `@ExitCode` | Legacy mechanism removed |
| New command annotation | `@ExceptionResolver` in legacy `@ShellComponent`; `CommandRegistration` codes are not configured via annotation | `@Command(exitStatusExceptionMapper = "beanName")` |
| Exception handling builder | `.withErrorHandling().resolver(...)` | `.exitStatusExceptionMapper(mapper)` |
| Code mapping builder | `.withExitCode().map(...)` | Mapper returns `ExitStatus` with code and description |
| Primary command model | `CommandRegistration` or annotations | `Command` and `Command.Builder` |

Spring Shell 4.x replaces 3.x's `CommandExceptionResolver` with `ExitStatusExceptionMapper`. This is not just a class rename: the result API changed from `CommandHandlingResult` to `ExitStatus`, and the new builder attaches the mapper directly onto `Command`.

### 9.1. Example migrating an error rule

Business rule: when a project does not exist, show a message and return code `4`.

In Spring Shell 3.3:

```java
@ExceptionResolver
public CommandHandlingResult handleProjectNotFound(
        ProjectNotFoundException exception) {

    return CommandHandlingResult.of(
        "Project not found: " + exception.getMessage(),
        4
    );
}
```

In Spring Shell 4.x:

```java
@Bean
ExitStatusExceptionMapper projectErrorMapper() {
    return exception -> {
        if (exception instanceof ProjectNotFoundException) {
            return new ExitStatus(
                4,
                "Project not found: " + exception.getMessage()
            );
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
```

During migration, preserve the error code contract and message content that scripts or users rely on. Then update where the mapper is attached according to the new version's command model.

## 10. Testing error mappers

Mappers should be tested independently of the shell. Each exception type should have clear expectations for both code and message.

Example testing a Spring Shell 4.x mapper:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

class ProjectErrorMapperTests {

    private final ExitStatusExceptionMapper mapper = exception -> {
        if (exception instanceof ProjectNotFoundException) {
            return new ExitStatus(4, "Project not found");
        }
        if (exception instanceof IllegalArgumentException) {
            return new ExitStatus(2, "Invalid input");
        }
        return ExitStatus.EXECUTION_ERROR;
    };

    @Test
    void mapsMissingProject() {
        ExitStatus status = mapper.apply(
            new ProjectNotFoundException("payments")
        );

        assertEquals(4, status.code());
        assertEquals("Project not found", status.description());
    }

    @Test
    void mapsInvalidInput() {
        ExitStatus status = mapper.apply(
            new IllegalArgumentException("bad identifier")
        );

        assertEquals(2, status.code());
        assertEquals("Invalid input", status.description());
    }

    @Test
    void mapsUnexpectedFailure() {
        ExitStatus status = mapper.apply(
            new IllegalStateException("unexpected")
        );

        assertEquals(
            ExitStatus.EXECUTION_ERROR.code(),
            status.code()
        );
    }
}
```

For Spring Shell 3.3, test `CommandExceptionResolver.resolve(...)` with the corresponding exceptions and assert both `CommandHandlingResult.message()` and `exitCode()`.

In addition to unit tests, write non-interactive integration tests to verify:

- Command exceptions are converted into the expected message.
- Command status codes match the defined convention.
- Unrecognized exceptions fall through to default handling.
- Process exit codes are tested separately if pipelines depend on them.

## 11. Design principles for resolvers and mappers

**Map by meaningful exception type.** Do not map every exception to the same code if callers need to distinguish input errors, missing resources, and system failures.

**Keep error codes stable.** Scripts may use exit codes to decide retries, rollbacks, or pipeline stops. Changing a published code should be treated as a breaking CLI contract change.

**Write user-oriented messages.** Explain what condition needs fixing or what step to take next. Avoid putting stack traces or internal details in default messages.

**Never mask unexpected errors.** In 3.x resolvers, return `null` when unhandled so other resolvers can run. In 4.x mappers, return a generic error status for uncategorized exceptions.

**Never return a success code for a failure exception.** A `void` resolver in the legacy model can be considered handled with code `0`; only use that when the operation truly resolved cleanly, or attach an appropriate `@ExitCode`.

**Do not confuse command status with process exit code.** Verify how the runner and application translate results into process codes, especially in Spring Shell 4.x.

**Keep resolvers low in dependencies.** Mapping should rely on the exception type and error payload. Avoid making remote service calls or executing new business logic inside a resolver.

## 12. Common pitfalls

**Using 3.x `@ExceptionResolver` in Spring Shell 4.x.** The legacy model was removed in 4.x. Migrate to `ExitStatusExceptionMapper`.

**Using `CommandExceptionResolver` with 4.x `Command.Builder`.** The 4.x builder takes `ExitStatusExceptionMapper` via `.exitStatusExceptionMapper(...)`.

**Returning `CommandHandlingResult` in a 4.x mapper.** The 4.x API result type is `ExitStatus`.

**Passing the wrong bean name in `@Command`.** `exitStatusExceptionMapper` takes a bean name. If the name does not match, Spring Shell cannot resolve the intended mapper.

**Confusing `withErrorHandling()` and `withExitCode()` in 3.3.** One API handles exceptions and messages; the other maps exceptions to integers.

**Expecting 3.3 `@Command` to have an exit mapper attribute like 4.x.** In 3.3, the exit-code documentation states that codes cannot be customized via annotation configuration on the `CommandRegistration` model; use the builder. `@ExceptionResolver` is the method mechanism of the legacy `@ShellComponent` model.

**Resolver returning `null` when no other resolver handles the error.** When unrecognized, the error continues along the default handling chain. Define the fallback behavior clearly.

**Mapper always returning `ExitStatus.OK`.** This makes failed commands look successful. Only return a success status when the operation actually completed properly.

**Assuming a 4.x mapper sets the JVM exit code.** `ExitStatus` is a command status. Verify process exit codes separately in a non-interactive environment.

## 13. Implementation checklist

- [ ] Confirm which Spring Shell version is in use.
- [ ] Pick the version's right API: 3.3 resolvers or 4.x exception mappers.
- [ ] For 3.3 legacy, use `@ExceptionResolver` inside a `@ShellComponent` class.
- [ ] For 3.3 legacy, use `@ExitCode` when setting codes for resolvers returning `String` or `void`.
- [ ] For 3.3 `CommandRegistration`, use `.withErrorHandling().resolver(...)` when exception handling is needed.
- [ ] Use `.withExitCode().map(...)` to map exceptions to numbers in 3.3.
- [ ] For 4.x, implement or declare an `ExitStatusExceptionMapper` bean.
- [ ] Attach the bean via `@Command(exitStatusExceptionMapper = "...")` or the instance via `Command.Builder`.
- [ ] Distinguish `CommandHandlingResult` from `ExitStatus`.
- [ ] Define codes for business errors and unexpected errors.
- [ ] Keep messages clear and free of sensitive data.
- [ ] Test both mapped exceptions and unrecognized exceptions.
- [ ] Verify command exit status and process exit code separately.
- [ ] Verify scripts or CI honor the published error-code contract.

## 14. Official references

- [Spring Shell 3.3.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/index.html): overview of exception handling and exit codes.
- [Spring Shell 3.3.4 — Exception Resolving](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/resolving.html): CommandExceptionResolver, global resolvers, and command-attached resolvers.
- [Spring Shell 3.3.4 — Exit Code Mappings](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/mappings.html): withExitCode().map(...) and annotation configuration limits.
- [Spring Shell 3.3.4 — @ExceptionResolver](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/annotation.html): resolver methods, @ExitCode, and return types.
- [Spring Shell 3.3 API — CommandRegistration.ErrorHandlingSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandRegistration.ErrorHandlingSpec.html): the resolver(...) method.
- [Spring Shell 3.3 API — CommandRegistration.ExitCodeSpec](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandRegistration.ExitCodeSpec.html): map(...) overloads.
- [Spring Shell 4.0.4 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html): implementing and attaching ExitStatusExceptionMapper via annotation or builder.
- [Spring Shell 4.0.4 — Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): the exitStatusExceptionMapper attribute.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): migrating from CommandExceptionResolver to ExitStatusExceptionMapper.

When configuring error handling, start from your Spring Shell version and command registration model. Spring Shell 3.3 has legacy resolver methods and the CommandRegistration builder; Spring Shell 4.x uses ExitStatusExceptionMapper with `@Command` or `Command.Builder`. Keep messages, command status, and process exit codes distinct so both terminal users and automation systems receive consistent outcomes.
