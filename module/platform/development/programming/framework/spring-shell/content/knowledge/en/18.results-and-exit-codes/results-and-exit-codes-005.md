# Mapping Exit Codes and `@ExceptionResolver` in the 3.x Branch

A command-line application often needs to indicate whether a command succeeded or failed via a numeric code. Users can read messages on the terminal, while scripts, schedulers, or CI can inspect the exit code to decide the next step. For example, a pipeline runs the release step only when a data validation command returns code `0`.

In Spring Shell 3.x, exception handling results can include both a message and an exit code via `CommandHandlingResult`. For commands registered with legacy annotations, `@ExceptionResolver` lets you place exception-handling methods directly inside a `@ShellComponent`. For commands registered with `CommandRegistration`, you can use `CommandExceptionResolver` and `withExitCode()` for custom configuration. This article uses Spring Shell 3.4.3 APIs.

## What does an exit code indicate?

An exit code is an integer representing the execution outcome of a command in non-interactive mode. By common convention:

- `0`: command succeeded.
- Non-zero: command failed or could not complete as requested.

Spring Shell 3.4.x has default mappings:

| Case | Default exit code |
| --- | ---: |
| Command option parsing error | `2` |
| General error during execution | `1` |
| All other cases, including success | `0` |

Custom codes such as `3`, `4`, or `5` are defined by application convention. Document the meaning of each code so external scripts can handle them consistently. Do not return code `0` for a failed operation merely because the exception was caught and a message was displayed.

### Exit codes only matter in non-interactive mode

In an interactive REPL, the shell keeps running after a command completes. The exit code of `CommandHandlingResult` is not a process-termination signal for each individual command. This value matters when the shell executes a command in non-interactive mode, such as when invoked from a script or CI.

From Spring Shell 3.3.x onward, only `NonInteractiveShellRunner` is enabled by default. Other runners can be enabled or disabled with properties:

```yaml
spring:
  shell:
    noninteractive:
      enabled: true
    interactive:
      enabled: false
```

When you need to verify the process code received by the operating system or CI, run the packaged application in non-interactive mode and check the exit code of the process itself. Testing commands inside the REPL only verifies messages and shell-internal flow.

## `CommandHandlingResult` holds a message and an exit code

`CommandHandlingResult` belongs to package `org.springframework.shell.command`. It is the result type that exception resolvers can return. It can contain:

- `message()`: the message to be written to the shell.
- `exitCode()`: the result code, meaningful when the shell runs non-interactively.
- `isPresent()` and `isEmpty()`: indicate whether the result contains content.

Create results with the factory methods:

```java
CommandHandlingResult.of("Customer not found.\n", 4);
CommandHandlingResult.of("An error occurred.\n");
CommandHandlingResult.empty();
```

If only a message is passed, the exit code is determined by the applicable handling rules. When you want to control both the message and the code, pass two arguments to avoid relying on defaults.

## Handling exceptions with `@ExceptionResolver`

With Spring Shell 3.x's legacy annotation model, a `@ShellComponent` class can declare one or more `@ExceptionResolver` methods. These methods handle exceptions thrown by command methods inside the component.

Example of a customer lookup command:

```java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @ShellMethod(key = "customer show", value = "Display customer by code")
    public String show(@ShellOption(value = "--code") String code) {
        return customerService.findByCode(code)
                .orElseThrow(() -> new CustomerNotFoundException(code))
                .toString();
    }

    @ExceptionResolver
    public CommandHandlingResult handleCustomerNotFound(
            CustomerNotFoundException exception) {
        return CommandHandlingResult.of(
                "Requested customer was not found.\n", 4);
    }
}
```

When `customerService.findByCode(...)` finds no record, the command throws `CustomerNotFoundException`. Spring Shell finds the matching resolver method in `CustomerCommands`, invokes it, and writes the message from `CommandHandlingResult`. In non-interactive mode, this result carries exit code `4`.

`@ExceptionResolver` can be placed on an exception-handling method inside `@ShellComponent`. If the `value` attribute is omitted, the exception type is inferred from the method's exception parameter. You can also explicitly specify the types to catch:

```java
@ExceptionResolver({IllegalArgumentException.class, DateTimeException.class})
public CommandHandlingResult handleInvalidInput(Exception exception) {
    return CommandHandlingResult.of(
            "Invalid date or parameter value.\n", 2);
}
```

Declare specific exception types on the parameter whenever possible. When multiple resolvers match, Spring Shell uses `ExceptionDepthComparator` to prioritize the closest match; root exceptions are normally preferred over exceptions appearing only in nested causes. This mechanism enables handling exceptions wrapped inside another exception across multiple cause levels.

### Return types of `@ExceptionResolver`

Resolver methods support three main return types:

| Return type | Behavior | Default exit code |
| --- | --- | ---: |
| `String` | String content is written to the shell | `1` |
| `CommandHandlingResult` | Can set both message and exit code | Per returned result |
| `void` | Considered to have completely handled the exception | `0` |

With `String` or `void`, you can use `@ExitCode` to specify a different code. With `CommandHandlingResult`, pass the code directly in `CommandHandlingResult.of(message, code)`.

Example of a resolver returning `String` and setting code `5`:

```java
import org.springframework.shell.command.annotation.ExitCode;

@ExceptionResolver
@ExitCode(code = 5)
public String handleRemoteServiceUnavailable(RemoteServiceUnavailableException exception) {
    return "Remote service is currently unavailable. Please try again later.";
}
```

If returning `String` without `@ExitCode`, the default code is `1`. The `@ExitCode` annotation overrides the resolver method's default code.

A `void` resolver can accept `Terminal` to write content directly:

```java
import java.io.PrintWriter;

import org.jline.terminal.Terminal;
import org.springframework.shell.command.annotation.ExitCode;

@ExceptionResolver
@ExitCode(code = 5)
public void handleRemoteServiceUnavailable(
        RemoteServiceUnavailableException exception,
        Terminal terminal) {

    PrintWriter writer = terminal.writer();
    writer.println("Remote service is currently unavailable.");
    writer.flush();
}
```

If a `void` resolver does not specify `@ExitCode`, the exception is treated as handled and the exit code is `0`. Therefore, if the method handles a real failure where the command did not succeed, specify a non-zero code.

## Distinguishing `@ExceptionResolver` and `CommandExceptionResolver`

These two APIs serve closely related purposes but are registered differently:

| API | How it works | Scope |
| --- | --- | --- |
| `@ExceptionResolver` | Spring Shell locates exception-handling methods inside `@ShellComponent` | Fits commands using the legacy annotation model |
| `CommandExceptionResolver` | Implements `resolve(Exception)` and returns `CommandHandlingResult` | Registered globally or attached to `CommandRegistration` |

`CommandExceptionResolver` belongs to package `org.springframework.shell.command`. Example implementation:

```java
import org.springframework.shell.command.CommandExceptionResolver;
import org.springframework.shell.command.CommandHandlingResult;

public class CustomerCommandExceptionResolver implements CommandExceptionResolver {

    @Override
    public CommandHandlingResult resolve(Exception exception) {
        if (exception instanceof CustomerNotFoundException) {
            return CommandHandlingResult.of(
                    "Customer not found.\n", 4);
        }

        // Do not handle this exception type; pass to the next resolver.
        return null;
    }
}
```

You can register the resolver as a Spring bean for global use:

```java
@Bean
CustomerCommandExceptionResolver customerCommandExceptionResolver() {
    return new CustomerCommandExceptionResolver();
}
```

Or attach it specifically to a `CommandRegistration`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class CustomerCommandConfiguration {

    @Bean
    CommandRegistration customerShowCommand(CustomerService customerService) {
        return CommandRegistration.builder()
                .command("customer show")
                .withOption()
                    .longNames("code")
                    .type(String.class)
                    .required()
                    .and()
                .withErrorHandling()
                    .resolver(new CustomerCommandExceptionResolver())
                    .and()
                .withTarget()
                    .function(context -> customerService.findByCode(
                                    context.getOptionValue("code"))
                            .orElseThrow(() -> new CustomerNotFoundException(
                                    context.getOptionValue("code")))
                            .toString())
                    .and()
                .build();
    }
}
```

A resolver attached directly to a command runs before global resolvers. Global resolvers are ordered by precedence; you can use `@Order` or `Ordered` to control their ordering relative to Spring Shell's default resolvers. If a resolver does not recognize an exception, return `null` so the next resolver has a chance to handle it.

Choose `@ExceptionResolver` when you want error handling close to annotated commands. Choose `CommandExceptionResolver` when you need to reuse logic across many commands or control resolvers via Java configuration.

## Mapping exit codes with `CommandRegistration.withExitCode()`

Commands registered with `CommandRegistration` can define mappings between exceptions and exit codes via `withExitCode()`:

```java
CommandRegistration.builder()
        .command("customer delete")
        .withExitCode()
            .map(CustomerNotFoundException.class, 4)
            .map(exception -> {
                if (exception instanceof DuplicateCustomerException) {
                    return 3;
                }
                return 1;
            })
            .and()
        .build();
```

You can map an exception class to a fixed code or provide a function taking `Throwable` to compute the code dynamically. This configuration belongs to each `CommandRegistration` and applies to programmatically registered commands.

The Spring Shell 3.4.x documentation notes that `withExitCode()` mappings are not configured via annotation-based command registration. This does not mean `@ExitCode` is ineffective: `@ExitCode` is an annotation for `@ExceptionResolver` methods, while `withExitCode()` is an exception-mapping API on `CommandRegistration`. The two mechanisms have different scopes.

## Using Spring Boot's `ExitCodeGenerator`

A custom exception can implement `org.springframework.boot.ExitCodeGenerator` to provide an exit code:

```java
import org.springframework.boot.ExitCodeGenerator;

public class CustomerNotFoundException
        extends RuntimeException implements ExitCodeGenerator {

    public CustomerNotFoundException(String code) {
        super("Customer not found: " + code);
    }

    @Override
    public int getExitCode() {
        return 4;
    }
}
```

Spring Shell 3.x integrates with Spring Boot's exit-code mechanism, so an exception can carry its own exit code via `getExitCode()`. This works well when an error code is tied to the exception type itself and used in multiple places. If you also need a tailored user-friendly message on the terminal, still use a resolver to translate the exception into a `CommandHandlingResult`.

Do not set exit codes arbitrarily across multiple layers at once. If an exception already implements `ExitCodeGenerator`, a resolver returns a different code, and the registration also defines a separate mapping, clearly determine which mechanism takes precedence in that flow and test it to avoid unpredictable outcomes.

## Exit code conventions for applications

Define a shared code table instead of letting each command pick numbers independently:

| Code | Example meaning |
| ---: | --- |
| `0` | Success |
| `1` | Uncategorized execution error |
| `2` | Syntax error or option parsing failure |
| `3` | Duplicate data or conflict |
| `4` | Resource not found |
| `5` | Dependent service unavailable |

This is only a sample convention. Applications should document codes and their meanings in operational guides, especially when scripts or CI branch based on those codes. Do not reuse the same code for two situations that pipelines need to handle differently.

## Testing exception resolvers and exit codes

Test both messages and exit codes. A resolver might display the right message yet return the wrong code; interactive users see a reasonable error while pipelines treat the command as successful.

| Case | What to verify |
| --- | --- |
| Successful command | No exception thrown and success returns code `0` in non-interactive mode |
| Parser error | Default exit code is `2` |
| Exception without custom resolver | Default handling applies with general error code `1` |
| `@ExceptionResolver` returning `String` | Message appears and default code is `1` |
| Resolver returning `String` with `@ExitCode` | Message appears and configured code is returned |
| Resolver returning `CommandHandlingResult` | Both message and custom code are accurate |
| `void` resolver | Output written via `Terminal`; default code is `0` |
| Nested cause exception | Resolver matches the right exception type with proper precedence |
| Multiple resolvers | Specific resolver is chosen; resolver returning `null` delegates onward |
| Command-level vs. global resolver | Command-attached resolver runs before global resolvers |
| Non-interactive process | Actual process code matches the defined contract |

Testing resolvers in isolation verifies exception classification. Testing commands through Spring Shell verifies exceptions actually reach the resolver. Finally, testing the packaged process verifies the code received by the shell runner and external environment.

## Common pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `@ExceptionResolver` on a non-`@ShellComponent` class in the legacy model | Spring Shell does not discover the resolver method through this mechanism | Place the resolver inside the matching `@ShellComponent` |
| Returning `String` and assuming exit code `0` | String resolvers default to code `1` | Use `CommandHandlingResult` or `@ExitCode(code = 0)` if truly successful |
| Using a `void` resolver for errors without setting a code | Exception is considered handled, default code `0` | Set a non-zero `@ExitCode` when the operation fails |
| Returning only a message without an exit code | Scripts cannot distinguish error categories | Return `CommandHandlingResult.of(message, code)` |
| Returning `null` from a resolver while assuming the error was handled | Next resolver will be invoked | Return `null` only when delegating onward |
| Configuring `withExitCode()` and expecting annotations to apply it automatically | Mapping belongs to programmatic registration | Use annotation resolvers or configure registration with the matching mechanism |
| Checking exit codes inside the REPL | Exit code does not act as a process exit signal in interactive mode | Run and test the non-interactive runner |
| Using `0` for a business exception | CI may treat a failed operation as a success | Use a non-zero code and document its meaning |
| Not testing the process code | Command result code may differ from what scripts expect | Test the packaged application from shell/CI |

## Exit code design workflow

1. Categorize the errors that commands can throw.
2. Establish a stable exit code table, reserving `0` for success.
3. For legacy annotated commands, place `@ExceptionResolver` in `@ShellComponent` and return `CommandHandlingResult` when controlling both message and code.
4. Use `@ExitCode` on `String` or `void` resolvers when overriding default codes.
5. For programmatic commands, choose `CommandExceptionResolver` or `withExitCode()` according to handling scope.
6. Return `null` from `CommandExceptionResolver` for unrecognized exceptions to delegate to the next resolver.
7. Test in non-interactive mode and verify the process exit code received by scripts/CI.

In Spring Shell 3.x, `@ExceptionResolver` places error handling alongside annotated commands, while `CommandHandlingResult` carries messages and exit codes back to the result-handling mechanism. Combined with `CommandRegistration` mappings or `ExitCodeGenerator`, an application can deliver clear feedback to users and reliable codes to automation systems.

## References

- [Exception Resolving – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/resolving.html)
- [@ExceptionResolver – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/annotation.html)
- [Exit Code Mappings – Spring Shell 3.4.2](https://docs.spring.io/spring-shell/reference/3.4/commands/exceptionhandling/mappings.html)
- [CommandExceptionResolver API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandExceptionResolver.html)
- [CommandHandlingResult API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandHandlingResult.html)
- [ShellComponent API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/standard/ShellComponent.html)
- [Execution – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/execution.html)
- [Spring Boot Exit Codes – Spring Boot 3.4](https://docs.spring.io/spring-boot/3.4/reference/features/spring-application.html)
