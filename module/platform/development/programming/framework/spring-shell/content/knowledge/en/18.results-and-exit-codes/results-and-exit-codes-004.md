# `CommandExceptionResolver` and `CommandHandlingResult` in Spring Shell 3.x

A command can fail because data already exists, an external service does not respond, access is denied, or an unexpected error occurs. If an exception simply escapes unhandled, the message may be too technical and the exit code may not fit the script calling the application. Spring Shell 3.x provides `CommandExceptionResolver` to process exceptions through a resolver chain and `CommandHandlingResult` to describe both the message and the exit code to return.

These two APIs serve two related but distinct roles: the resolver decides which exceptions are handled and how; the handling result carries the output of that decision. When a command runs non-interactively, the exit code helps CI, shell scripts, or calling processes distinguish success from failure. In the interactive REPL, the message is still displayed, but the exit code does not terminate the shell on its own.

This article focuses on Spring Shell 3.4.x, covering interface-based resolvers, resolvers declared with `@ExceptionResolver`, processing order, and how to test both messages and exit codes.

## Exception handling flow

When a command throws an exception, Spring Shell passes the exception into its result-handling mechanism. A `CommandExceptionResolver` chain can accept the exception and return a `CommandHandlingResult`. A resolver that does not handle an exception should return `null`, allowing the next resolver to try. If no custom resolver handles it, Spring Shell's default resolvers continue handling common cases such as parser errors.

```mermaid
flowchart TD
    A[Command invoked] --> B[Command body runs]
    B --> C{Exception thrown?}
    C -->|No| D[Normal command result]
    C -->|Yes| E[Command-specific resolver]
    E --> F{Returns result?}
    F -->|Yes| I[CommandHandlingResult]
    F -->|null| G[Global resolvers in order]
    G --> H{Resolver handles it?}
    H -->|Yes| I
    H -->|No| J[Default resolvers]
    J --> I
    I --> K[ResultHandlerService handles message]
    K --> L{Non-interactive?}
    L -->|Yes| M[Set process exit code]
    L -->|No| N[Display result in REPL]
```

A resolver can be attached directly to a `CommandRegistration` or registered globally as a Spring bean. Command-attached resolvers run before global resolvers. Default resolvers also participate in the chain; `@Order` or `Ordered` controls the order of global resolvers relative to defaults.

## What does `CommandHandlingResult` contain?

`CommandHandlingResult` belongs to package `org.springframework.shell.command`. It is an interface holding handling information, typically returned from `CommandExceptionResolver`.

| Factory/API | Meaning |
| --- | --- |
| `CommandHandlingResult.of(message)` | Creates a result with a message |
| `CommandHandlingResult.of(message, exitCode)` | Creates a result with a message and an explicit exit code |
| `CommandHandlingResult.empty()` | Creates an empty result with no message or exit code |
| `message()` | Reads the message; may be `null` |
| `exitCode()` | Reads the exit code; `Integer`, may be `null` |
| `isPresent()` / `isEmpty()` | Checks whether the result has content |

Examples:

```java
CommandHandlingResult messageOnly =
        CommandHandlingResult.of("Artifact not found.");

CommandHandlingResult messageAndCode =
        CommandHandlingResult.of("Artifact already exists.", 20);
```

`CommandHandlingResult` only describes the result for the framework to process. It does not print any message at creation time. `ResultHandlerService` and the shell's result handler render the message portion according to configuration.

One important detail: `null` returned from `CommandExceptionResolver.resolve(...)` means this resolver does not handle the exception and wants to forward it down the chain. `CommandHandlingResult.empty()` is an empty result object, not a substitute for `null` to tell the next resolver to run.

`exitCode()` is only meaningful in non-interactive mode. When a user is in the REPL, the result can still display an error message, but the exit code does not close the REPL or change the running process status.

## Default exit codes in Spring Shell 3.4.x

The default codes documented for Spring Shell 3.4.x:

| Scenario | Default exit code |
| --- | ---: |
| Command runs successfully | `0` |
| General execution error | `1` |
| Command option parsing error | `2` |

These are the default values when no custom mapping applies. If scripts need to distinguish business errors, you can return dedicated codes via `CommandHandlingResult` or configure exit code mappings for programmatically registered commands.

Choose codes with stable meanings across the application. For example, `20` could represent duplicate data, `30` an unavailable dependency service, and `40` a permission error. Document this convention in operational docs so scripts never have to guess from message strings.

## Implementing a global `CommandExceptionResolver`

`CommandExceptionResolver` is an interface with one method:

```java
CommandHandlingResult resolve(Exception ex);
```

The resolver receives an exception and returns a `CommandHandlingResult` if it can handle it. If the exception is outside the resolver's scope, return `null`.

Example of a resolver handling two business errors:

```java
import org.springframework.core.annotation.Order;
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.stereotype.Component;

@Component
@Order(CommandExceptionResolver.DEFAULT_PRECEDENCE - 1)
public class DomainCommandExceptionResolver
        implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof ArtifactAlreadyExistsException) {
            return CommandHandlingResult.of(
                    "Artifact already exists. Please choose another name.", 20);
        }

        if (exception instanceof RemoteServiceUnavailableException) {
            return CommandHandlingResult.of(
                    "Remote service is currently unavailable. Please try again later.", 30);
        }

        return null;
    }
}
```

`CommandExceptionResolver.DEFAULT_PRECEDENCE` is the ordering baseline for default resolvers. In Spring Shell 3.4.x, this value is `-100`; `@Order(DEFAULT_PRECEDENCE - 1)` places the resolver above before resolvers with default precedence. If you want default resolvers to try first, use a higher order value than that baseline. When using custom ordering, always return `null` for out-of-scope exceptions so default handling is not shadowed.

Do not write a global resolver that catches every `Exception` and returns a single code for all of them. Doing so can wipe out code `2` reserved for option parsing errors and hide helpful messages from default resolvers. Handle only exceptions belonging to the resolver's domain.

## Attaching a resolver to a specific command

If a resolver fits only a single command, attach it to the error-handling section of `CommandRegistration.Builder`:

```java
CommandRegistration.Builder builder = CommandRegistration.builder()
        .command("artifact publish");

builder.withErrorHandling()
        .resolver(new ArtifactPublishExceptionResolver())
        .and();

// Continue configuring command target/options, then call build().
```

Command-attached resolvers are tried before global resolvers. This is useful when the same exception type carries different meanings in different commands. For example, `ResourceNotFoundException` in a read command might mean "record not found", whereas in a deploy command it might mean "target environment has not been created yet".

If the same message and exit-code rules apply to multiple commands, a global bean is usually easier to maintain. Avoid registering the same resolver at both command and global levels unless there is a deliberate ordering reason.

## Resolvers declared with `@ExceptionResolver`

With the legacy Spring Shell 3.x annotation model, a `@ShellComponent` class can declare one or more `@ExceptionResolver` methods. These methods handle exceptions thrown by command methods within that component.

```java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class ArtifactCommands {

    private final ArtifactService artifactService;

    public ArtifactCommands(ArtifactService artifactService) {
        this.artifactService = artifactService;
    }

    @ShellMethod(key = "artifact publish", value = "Publish artifact")
    public String publish(String name) {
        artifactService.publish(name);
        return "Published " + name;
    }

    @ExceptionResolver
    CommandHandlingResult handleDuplicate(
            ArtifactAlreadyExistsException exception) {
        return CommandHandlingResult.of(
                "Artifact already exists: " + exception.getMessage(), 20);
    }
}
```

Placing a specific exception type as a method parameter lets Spring Shell identify which error type to handle. You can declare exception types in the annotation's attribute, though strongly typed method parameters are usually easier to read.

`@ExceptionResolver` can match the root exception or a nested cause inside a wrapper exception. When multiple methods match, Spring Shell prioritizes exceptions closer to the thrown exception via `ExceptionDepthComparator`. Therefore, write specific handlers for business exceptions and avoid overly broad handlers unless genuinely needed.

### Supported return types

`@ExceptionResolver` methods in Spring Shell 3.4.x support three return types:

| Return type | Behavior |
| --- | --- |
| `CommandHandlingResult` | Controls both message and exit code |
| `String` | String is printed to the shell; exit code is `1` |
| `void` | Exception is considered handled; default exit code is `0` |

When using `String` or `void`, you can add `@ExitCode(code = ...)` to specify the exit code:

```java
import org.springframework.shell.command.annotation.ExitCode;
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
@ExitCode(code = 30)
String handleRemoteFailure(RemoteServiceUnavailableException exception) {
    return "Remote service is currently unavailable.";
}
```

For errors that must return a non-zero code, do not use `void` without `@ExitCode`: a `void` method is considered successfully handled and defaults to code `0`. `CommandHandlingResult` is often clearer because the message and exit code sit side by side in one result.

## Resolver ordering and preserving default handling

Spring Shell includes default resolvers for several common exceptions, especially parser errors. You can adjust global resolver order with `@Order` or `Ordered`.

| Resolver source | Processing order |
| --- | --- |
| Resolver attached to `CommandRegistration` | Before global resolvers |
| Global resolver bean | By `@Order`/`Ordered` |
| Spring Shell default resolvers | Uses `CommandExceptionResolver.DEFAULT_PRECEDENCE` |

For example, a global resolver that handles only business exceptions:

```java
@Override
public CommandHandlingResult resolve(Exception exception) {
    if (exception instanceof ArtifactAlreadyExistsException) {
        return CommandHandlingResult.of("Artifact already exists.", 20);
    }
    return null;
}
```

When receiving `CommandParserException`, the resolver returns `null`, so the default parser resolver still gets a chance to produce the syntax message and parse exit code `2`. If a custom resolver always returns `CommandHandlingResult.of("Error occurred", 1)`, helpful parse error details can be lost.

## Distinguishing exception resolving from exit code mapping

Spring Shell 3.x also has a mechanism to map exceptions to exit codes in `CommandRegistration`. That mechanism maps only the exit code; a resolver is where you can produce both a message and an exit code.

Example adding mappings to a programmatic builder configuring a command:

```java
builder.withExitCode()
        .map(ArtifactAlreadyExistsException.class, 20)
        .map(RemoteServiceUnavailableException.class, 30)
        .and();
```

`withExitCode()` supports mapping by exception class or by a function taking `Throwable` and returning `Integer`. The Spring Shell 3.4.x documentation notes that this exit code mapping cannot be customized using annotation-based configuration.

Choose the mechanism according to your needs:

| Need | Suitable mechanism |
| --- | --- |
| Only need to assign exit codes by exception in programmatic commands | `withExitCode().map(...)` |
| Need both a friendly message and an exit code | `CommandExceptionResolver` + `CommandHandlingResult` |
| Only one `@ShellComponent` needs error handling for its own commands | `@ExceptionResolver` |
| An exception carries its own exit code per application contract | Exception implementing `ExitCodeGenerator`, or a resolver returning an explicit result |

There is no need to configure both a mapping and a resolver for the same exception if the two could produce conflicting codes. Choose a single source of truth for that error's exit code.

## Using `ExitCodeGenerator` in exceptions

If you want the exit code to travel with the exception type itself, you can implement `org.springframework.boot.ExitCodeGenerator`:

```java
import org.springframework.boot.ExitCodeGenerator;

public class ArtifactAlreadyExistsException
        extends RuntimeException implements ExitCodeGenerator {

    public ArtifactAlreadyExistsException(String name) {
        super("Artifact already exists: " + name);
    }

    @Override
    public int getExitCode() {
        return 20;
    }
}
```

Spring Shell integrates with Spring Boot's exit code mechanism. This approach works well if an exception always carries the same exit code regardless of which command throws it. If the same exception needs different messages or codes per command, a specific resolver is usually more flexible.

## Exit codes are meaningful in non-interactive mode

An exit code is a signal to the calling process. For example:

```bash
java -jar app.jar artifact publish --name duplicate
echo $?
```

If the resolver returns `CommandHandlingResult.of("Artifact already exists.", 20)`, the non-interactive process terminates with code `20`. In PowerShell, you can read `$LASTEXITCODE` right after running the Java process.

In the REPL:

```text
shell:> artifact publish duplicate
Artifact already exists.
shell:>
```

The message is displayed and the user can still type the next command. Do not treat exit codes as a session-state mechanism or as a way to force the REPL to exit after a normal error.

When writing scripts, check the exit code instead of parsing message strings:

```bash
java -jar app.jar artifact publish --name duplicate
status=$?

if [ "$status" -ne 0 ]; then
    echo "Publish failed with exit code $status" >&2
    exit "$status"
fi
```

Keep `stdout` for output consumed by scripts and `stderr` for diagnostic information if your application separates output streams. Do not return `0` for an error merely because a resolver printed a friendly message.

## Testing resolvers

Test resolvers at two levels: unit tests for mapping rules and integration tests for how the shell renders messages/exit codes.

Unit test for a global resolver:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.command.CommandHandlingResult;

class DomainCommandExceptionResolverTests {

    private final DomainCommandExceptionResolver resolver =
            new DomainCommandExceptionResolver();

    @Test
    void mapsDuplicateArtifactToExitCode20() {
        CommandHandlingResult result = resolver.resolve(
                new ArtifactAlreadyExistsException("report.zip"));

        assertThat(result.message()).contains("Artifact already exists");
        assertThat(result.exitCode()).isEqualTo(20);
    }

    @Test
    void returnsNullForExceptionOutsideItsScope() {
        assertThat(resolver.resolve(new IllegalStateException("unexpected")))
                .isNull();
    }
}
```

Integration tests should verify:

| Case | What to verify |
| --- | --- |
| Recognized business exception | Correct message and correct exit code |
| Out-of-scope exception | Resolver returns `null` so the next resolver handles it |
| Exception wrapped as a cause | Matching handler is selected when the cause is supported |
| Multiple matching handlers | Specific/root match is prioritized per framework rules |
| Command-level vs. global resolver | Command resolver runs before global resolver |
| Parser exception | Default resolver still produces syntax message and parse exit code `2` |
| Generic exception with no custom handler | Default exit code `1` |
| Successful command | Exit code `0` |
| `@ExceptionResolver` returning `String` | Default exit code `1` or `@ExitCode` value |
| `@ExceptionResolver` returning `void` | Default exit code `0`, or `@ExitCode` value |
| Interactive shell | Message displays and REPL continues running |
| Non-interactive process | Process exit code matches `CommandHandlingResult` |

To verify real exit codes, run the packaged JAR as a child process and read the process exit value. Calling the resolver method directly in a unit test does not prove that `NonInteractiveShellRunner` propagated that code to the OS process.

## Common pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Resolver returns a result for every exception | Masks parser errors and default codes | Handle only in-scope exception types; return `null` for others |
| Returning `null` when intending to handle the error | Next resolver/default handler keeps running | Return `CommandHandlingResult` once handled |
| Using `CommandHandlingResult.empty()` instead of `null` | An empty result does not mean "forward to next resolver" | Use `null` for unhandled exceptions |
| Using a `void` resolver for errors while forgetting `@ExitCode` | Errors may exit with code `0` | Return `CommandHandlingResult` or add a non-zero code |
| Using `String` and expecting a custom exit code | String-only defaults to code `1` | Add `@ExitCode` or return `CommandHandlingResult` |
| Testing only the message | Scripts may receive the wrong exit code | Assert both `message()` and `exitCode()`; test the real process |
| Assuming exit codes affect the REPL | Expecting the REPL to exit or change state on exception | Use exit codes for non-interactive runs; REPL displays the message and continues |
| Giving a global resolver too high precedence and catching broadly | May block default parser resolvers | Narrow exception types and keep `null` for out-of-domain errors |
| Configuring both mapping and resolver for the same exception with different codes | Unpredictable and hard to maintain | Pick one mechanism as the source of truth for the exit code |
| Printing stack traces for all business errors | Hard-to-read output and possible internal detail leaks | Return a concise message; log details per policy |

## Workflow for building exception handling

1. Classify the business exceptions a command can throw.
2. Choose where to handle them: global resolver, command-specific resolver, or `@ExceptionResolver` in `@ShellComponent`.
3. In `CommandExceptionResolver`, return `CommandHandlingResult` for recognized exceptions and `null` for out-of-scope exceptions.
4. Assign stable exit codes for errors meaningful to scripts/CI.
5. Order global resolvers appropriately relative to default resolvers.
6. Preserve default parse error messages and parse exit codes.
7. Test messages, exit codes, resolver chaining, and interactive/non-interactive behavior.
8. Verify the process exit code on the packaged JAR or image.

`CommandExceptionResolver` and `CommandHandlingResult` separate exception recognition from response content. When a resolver handles only the right error types, returns `null` for everything else, and supplies conventional exit codes, a Spring Shell application delivers consistent messages to users and reliable signals to scripts, CI, or external systems.

## References

- [Exception Handling – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/index.html)
- [Exception Resolving – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/resolving.html)
- [@ExceptionResolver – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/annotation.html)
- [Exit Code Mappings – Spring Shell 3.4.2](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/mappings.html)
- [CommandExceptionResolver API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandExceptionResolver.html)
- [CommandHandlingResult API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandHandlingResult.html)
- [CommandRegistration.ErrorHandlingSpec API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.ErrorHandlingSpec.html)
- [CommandRegistration.ExitCodeSpec API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.ExitCodeSpec.html)
- [ExitCode annotation API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/ExitCode.html)
- [Spring Boot ExitCodeGenerator API](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/ExitCodeGenerator.html)
