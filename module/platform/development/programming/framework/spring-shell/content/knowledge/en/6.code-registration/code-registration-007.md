# AbstractCommand and Execution Targets Returning ExitStatus in 4.x

Spring Shell 4.x allows registering commands in code via beans implementing `Command`. When you need explicit control over how a command runs, you can extend `AbstractCommand` and implement `doExecute(CommandContext)`. This method serves as the command's execution target and must return an `ExitStatus` describing the outcome.

This approach suits commands that coordinate services, handle low-level input, write custom output, or return distinct result codes for automated tasks. It also enables defining commands entirely in Java without declaring annotated methods.

The examples in this article use the Spring Shell 4.x API in the `org.springframework.shell.core.command` package. The 3.x API uses different packages and registration models; do not copy 3.x imports into a 4.x project.

## Command, AbstractCommand, and doExecute

`Command` is the contract the shell uses to describe and execute a command. It provides the name, description, help group, aliases, options, arguments, availability/completion mechanisms, and the `execute(CommandContext)` method.

`AbstractCommand` is an abstract base class implementing `Command`. It stores metadata such as name, description, group, and help text, while also providing utilities for handling `-h`/`--help` options and writing messages to shell output. Subclasses focus on implementing `doExecute(CommandContext)`.

| Component | Role |
|---|---|
| `Command` | Common contract for a registered command |
| `AbstractCommand` | Base class implementing `Command`, providing metadata and helpers |
| `CommandContext` | Context of a command invocation: parsed input, registry, reader, and writer |
| `doExecute(...)` | Specific execution logic implemented by the subclass |
| `ExitStatus` | Execution result consisting of a numeric code and description |

```mermaid
flowchart TD
    A[Bean implementing Command] --> B[CommandRegistry]
    U[User or process arguments] --> P[CommandParser]
    P --> C[CommandContext]
    B --> E[CommandExecutor]
    C --> E
    E --> F[Command.execute(context)]
    F --> G[AbstractCommand.execute(context)]
    G --> H[doExecute(context)]
    H --> I[Execute business logic and write output]
    I --> J[Return ExitStatus]
    J --> K[Shell handles result]
```

This flow illustrates conceptual responsibilities. The parser creates parsed input; `CommandExecutor` looks up the command in the registry and executes it with `CommandContext`. When a command subclasses `AbstractCommand`, custom processing resides in `doExecute`.

## Creating a Command as a Bean

In the programmatic model, a command can be declared as a bean of type `Command`. Spring Shell 4.x automatically registers `Command` beans from the application context into `CommandRegistry`. Therefore, in a typical Spring Boot application, declaring the command bean is sufficient for the shell to recognize it.

The example below creates a `health` command to check the status of a service:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class SystemCommandConfiguration {

    @Bean
    Command healthCommand(HealthService healthService) {
        return new AbstractCommand(
                "health",
                "Check service health",
                "System"
        ) {
            @Override
            public ExitStatus doExecute(CommandContext context) {
                if (healthService.isHealthy()) {
                    println("Service is running.", context);
                    return ExitStatus.OK;
                }

                println("Service is not ready.", context);
                return new ExitStatus(20, "SERVICE_UNHEALTHY");
            }
        };
    }
}
```

`HealthService` is an application-defined service. The `AbstractCommand` constructor accepts the command name, description, and group. `doExecute` calls the service, prints information for the user via the `println` helper, and returns the corresponding status.

When the bean is created, Spring Shell registers the `health` command. Users can invoke it in a shell session or pass it when launching the application in non-interactive mode. You do not need to manually call `CommandRegistry.registerCommand()` for beans already handled by auto-registration.

## Constructors and Metadata of AbstractCommand

Spring Shell 4.x provides the following constructors:

| Constructor | Metadata Passed |
|---|---|
| `AbstractCommand(name, description)` | Name and description |
| `AbstractCommand(name, description, group)` | Adds help group |
| `AbstractCommand(name, description, group, help)` | Adds detailed help text |
| `AbstractCommand(name, description, group, help, hidden)` | Adds flag to hide from regular command listings |

Choose the constructor matching the amount of information the command should expose. `description` should be concise for display in help listings; `help` can describe syntax and usage examples. `group` organizes commands by functional domain. The `hidden` flag only controls visibility in help listings; it is not a security or authorization mechanism.

In addition to constructor metadata, `AbstractCommand` provides getters for name, description, group, aliases, options, availability, and completion provider. You can configure aliases, options, availability providers, completion providers, and `ExitStatusExceptionMapper` via their corresponding setters.

## What Does CommandContext Provide?

`CommandContext` in 4.x is a record containing data for a command invocation. Its main components include:

- `parsedInput()`: input parsed by the parser.
- `commandRegistry()`: registry holding commands known to the shell.
- `outputWriter()`: `PrintWriter` used to write output.
- `inputReader()`: component for reading additional input from the user.

The context also provides convenience methods to fetch positional arguments and options by long name, short name, or any name. For example:

```java
import org.springframework.shell.core.command.CommandOption;

CommandOption option = context.getOptionByName("verbose");
if (option != null && Boolean.parseBoolean(option.value())) {
    context.outputWriter().println("Running in verbose mode.");
}
```

`getOptionByName()` may return `null` if the option is absent from the context. When reading an optional option, check the result before accessing `value()`. Similarly, `getArgumentByIndex()` may have no element at the requested position.

In the `health` example, the command takes no arguments and simply uses `println`. For commands with multiple parameters or interactive prompting, use `CommandContext` to retrieve the data prepared by the parser and shell.

## Returning ExitStatus

`ExitStatus` is a Spring Shell 4.x record with two components:

```java
ExitStatus status = new ExitStatus(20, "SERVICE_UNHEALTHY");
int code = status.code();
String description = status.description();
```

In your application, use Spring Shell's `org.springframework.shell.core.command.ExitStatus`. It is a record comprising `code` and `description`, readable via `code()` and `description()`.

Spring Shell provides built-in statuses:

| Constant | Common Use Case |
|---|---|
| `ExitStatus.OK` | Command completed successfully |
| `ExitStatus.USAGE_ERROR` | Invalid invocation or input data |
| `ExitStatus.AVAILABILITY_ERROR` | Command exists but is currently unavailable |
| `ExitStatus.EXECUTION_ERROR` | An error occurred during execution |

When built-in statuses do not express a business outcome precisely enough, create a custom status:

```java
return new ExitStatus(20, "SERVICE_UNHEALTHY");
```

`code` is the numeric code the application uses to classify outcomes; `description` is text explaining the result. Standardize codes across commands and operations documentation so scripts, CI pipelines, or CLI callers can handle results reliably.

Do not return `null` as a success result. Every execution branch should return an explicit `ExitStatus`. Also avoid returning a single generic error code for every failure if callers need to distinguish input errors, business errors, and infrastructure failures.

### ExitStatus Differs from Command Output

Output and execution status solve two different concerns:

- `println(...)` or `context.outputWriter().println(...)` writes information the user sees.
- `ExitStatus` indicates which code and description the command ended with.

For example, a command might print `Customer C1024 not found` and return a business status `CUSTOMER_NOT_FOUND`. Scripts can read the output to show operators while branching on the returned code to decide the next step. Do not just print an error message and always return `ExitStatus.OK`.

### Command ExitStatus vs. Process Exit Code

`ExitStatus` is the result of a single command execution. `Command.execute(CommandContext)` and `CommandExecutor.execute(CommandContext)` return this object. The Java process exit code is an application/runner-level outcome observed by the launch environment after the program terminates.

The two concepts are related but sit at different boundaries. In an interactive session, a command can return an error status and the shell continues waiting for the next command. When using Spring Shell as an automation tool, verify both the command's `ExitStatus` and the actual process exit code in an end-to-end test. Never call `System.exit()` inside `doExecute()` to force process termination; doing so skips shell result handling and application context shutdown.

## Handling Exceptions with ExitStatusExceptionMapper

If `doExecute()` throws an exception, the error propagates to the shell. Spring Shell 4.x provides `ExitStatusExceptionMapper` to map exceptions into an appropriate `ExitStatus` and message. This interface is a function accepting an `Exception` and returning an `ExitStatus`.

Example mapping a business error:

```java
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;
import org.springframework.context.annotation.Bean;

@Bean
ExitStatusExceptionMapper commandExceptionMapper() {
    return exception -> {
        if (exception instanceof CustomerNotFoundException) {
            return new ExitStatus(4, "CUSTOMER_NOT_FOUND");
        }
        return ExitStatus.EXECUTION_ERROR;
    };
}
```

`CustomerNotFoundException` is an application-defined exception. For commands extending `AbstractCommand`, you can attach a mapper via `setExitStatusExceptionMapper(...)` before returning the bean to Spring. The `Command.Builder` model also offers an `exitStatusExceptionMapper(...)` option.

Distinguish two error-handling styles:

- Expected business cases, such as missing records, can be checked and returned directly as an `ExitStatus` inside `doExecute()`.
- Unexpected exceptions or centralized mapping policies can be handled with `ExitStatusExceptionMapper`.

The mapper should retain enough error detail for callers to distinguish outcomes without exposing stack traces, connection strings, or sensitive data in user-facing descriptions.

## Dynamic Command Registration with CommandRegistry

In Spring Shell 4.x, `CommandRegistry` holds the set of commands known to the shell application. `Command` beans in the application context are registered automatically. When you need to add or remove commands at runtime, use the registry via your version's API.

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
class DynamicCommandManager {

    private final CommandRegistry registry;

    DynamicCommandManager(CommandRegistry registry) {
        this.registry = registry;
    }

    void register(Command command) {
        registry.registerCommand(command);
    }

    void unregister(Command command) {
        registry.unregisterCommand(command);
    }
}
```

Dynamic registration fits when commands depend on enabled features, session state, or configuration loaded at runtime. For a fixed command set, declaring beans is usually simpler and easier to manage. When dynamically adding or removing commands, ensure names and aliases do not collide with existing commands.

## How Does CommandExecutor Invoke the Execution Target?

`CommandExecutor` is the component that executes commands based on `CommandContext`. It uses `CommandRegistry` to locate the command matching the parsed input. Once found, the executor calls `execute(context)` and receives the returned `ExitStatus`.

If the command does not exist, the executor may throw `CommandNotFoundException`. If an error occurs during execution, it may be represented by `CommandExecutionException`. Thus, lookup errors and errors inside `doExecute()` belong to two separate phases:

| Phase | Outcome |
|---|---|
| Command name resolution | Look up command in registry; if missing, report command-not-found error |
| Availability and argument checks | Verify command can run and inputs are valid |
| Execution | Invoke `Command.execute(context)`; for `AbstractCommand`, this enters `doExecute()` |
| Completion | Receive `ExitStatus` so the shell handles the result |

`CommandExecutor` is a useful API when testing or integrating low-level execution flows. In standard Spring Shell applications, the runner and parser already orchestrate these steps; commands should not create a `CommandExecutor` to invoke themselves.

## Running Commands in Non-Interactive Mode

Spring Shell 4.x provides `NonInteractiveShellRunner` to execute a command or script without opening an interactive prompt. According to the 4.x documentation, this mode is enabled via configuration:

```yaml
spring:
  shell:
    interactive:
      enabled: false
```

When interactive mode is disabled, Spring Shell uses `NonInteractiveShellRunner`. The runner can execute a command from process arguments or run a script file specified with the `@` prefix, depending on the runner's input syntax.

Example application invocation:

```bash
java -jar customer-cli.jar health
```

Or running a script:

```bash
java -jar customer-cli.jar @daily-checks.txt
```

In automated environments, verify output, `ExitStatus`, and process exit code with an integration test. This is especially important when a script contains multiple commands or when the runner is configured differently from defaults. Do not infer the process exit code solely from a single line of terminal output.

## When Should You Use AbstractCommand?

| Need | Appropriate Implementation |
|---|---|
| Simple command executed with a lambda | Use `Command.builder()` |
| Dedicated command class with multi-step logic | Extend `AbstractCommand` |
| Want to use `println` helper and built-in help behavior | Extend `AbstractCommand` |
| Need a reusable custom command base for multiple commands | Create an application base class extending `AbstractCommand` |
| Command only needs an annotated Java method | Use the `@Command` annotation model |

`AbstractCommand` fits when a command has custom behavior and needs a clear extension point. If it only writes one output line and returns success, `Command.builder()` is usually more concise. If commands need shared logic, you can create an application base class to standardize logging, input validation, or status formatting, while avoiding stuffing multi-domain business logic into one large command class.

## Testing Commands and ExitStatus

Test both command behavior and returned results:

1. Verify the `Command` bean is registered in `CommandRegistry` under the right name.
2. Invoke the command in a success scenario and assert `ExitStatus.OK`.
3. Trigger a business failure scenario and verify the `ExitStatus` code and description match the contract.
4. Check that output written via `println` or `outputWriter` is not mixed with status descriptions.
5. Verify exceptions are mapped properly by `ExitStatusExceptionMapper`.
6. Check that non-existent commands and execution errors are distinguished.
7. Run the non-interactive runner to verify the actual exit code received by shell scripts/CI.
8. If commands are registered dynamically, verify they are callable after `register` and no longer found after `unregister`.

You can unit-test service business logic independently, test commands with mocked dependencies, and run integration tests through the parser/runner. Calling the service directly does not verify command registration, while calling `doExecute()` directly does not verify that the parser and `CommandExecutor` selected the right command.

## Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Bean created but command does not appear | Bean is not of type `Command` or registry did not pick it up | Check `@Bean` return type and Spring Shell configuration |
| `AbstractCommand` fails to compile | Using Spring Shell 3.x imports | Use the `org.springframework.shell.core.command` package in 4.x |
| `doExecute()` runs but output does not appear | Writing to `System.out` instead of shell writer, or forgetting to flush a custom writer | Use `println(message, context)` or `context.outputWriter()` |
| Always returns success even when business fails | Every branch returns `ExitStatus.OK` | Return a distinct status for business errors or use an exception mapper |
| Exception causes unexpected shell error | Mapper not configured or does not handle that exception type | Add `ExitStatusExceptionMapper` and test error types |
| Command does not receive options | Option metadata not declared or reading wrong option name from context | Check command configuration and `getOptionByName()` |
| Script/CI receives wrong exit code | Only tested output, not runner and process exit code | Run end-to-end tests in non-interactive mode |

## API Differences from 3.x to 4.x

Spring Shell 4.x changed packages and module structure. Core APIs moved to the `org.springframework.shell.core` namespace; `AbstractCommand`, `Command`, `CommandContext`, and `ExitStatus` live in `org.springframework.shell.core.command`. `ExitStatusExceptionMapper` lives in the `org.springframework.shell.core.command.exit` subpackage.

The programmatic registration model in 4.x uses `Command` beans and `CommandRegistry`. Spring Shell 3.x used older APIs such as `CommandRegistration` and `CommandCatalog`. Legacy annotations `@ShellComponent`, `@ShellMethod`, and `@ShellOption` were removed in 4.x; when upgrading, migrate to the new annotations or register commands in code.

Additionally, Spring Shell 4.x decoupled `spring-shell-core` from JLine. If an application needs a JLine terminal, add the corresponding dependency; the examples in this article use only the core API and have no dependency on JLine.

## References

- [Spring Shell 4.0.x — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html): annotation registration, programmatic beans, and `AbstractCommand`.
- [Spring Shell 4.0.x API — AbstractCommand](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html): constructors, `execute`, `doExecute`, and helper methods.
- [Spring Shell 4.0.x API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html): command contract and `Command.Builder`.
- [Spring Shell 4.0.x API — CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html): runtime data for a command invocation.
- [Spring Shell 4.0.x API — CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html): option metadata and runtime values.
- [Spring Shell 4.0.x API — CommandRegistry](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html): command collection, lookup, and dynamic registration.
- [Spring Shell 4.0.x API — ExitStatus](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/ExitStatus.html): record with `code`, `description`, and built-in statuses.
- [Spring Shell 4.0.x — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html): mapping exceptions to `ExitStatus`.
- [Spring Shell 4.0.x — Execution](https://docs.spring.io/spring-shell/reference/execution.html): interactive mode and `NonInteractiveShellRunner`.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): package, module, and command registration model changes.
