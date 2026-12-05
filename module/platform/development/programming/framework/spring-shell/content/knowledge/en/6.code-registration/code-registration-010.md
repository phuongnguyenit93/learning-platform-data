# Customizing Completion, Availability, and Errors by Version Model

When a command needs to suggest values based on live data, run only after the user connects, or return meaningful error codes for scripts, we must attach extension components to the command. Spring Shell provides three corresponding mechanisms: `CompletionProvider`, `AvailabilityProvider`, and `ExitStatusExceptionMapper`.

The APIs for these mechanisms changed significantly between Spring Shell 3 and 4. In Spring Shell 4, they are attached directly to the command via `Command.Builder` when registering in code. This lesson uses the Spring Shell 4.x programmatic registration model while also pointing out the API names to recognize when maintaining 3.x applications.

Before upgrading, check platform compatibility: Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 or later when running with Spring Boot. The `spring-shell-core` module no longer pulls in Spring Boot or JLine; Spring Boot applications need the starter or `spring-shell-core-autoconfigure`, and applications needing JLine must add `spring-shell-jline`. These dependency changes are often why upgraded applications lack auto-configuration or lose Tab completion.

## 1. Choosing a Command Registration Model

Spring Shell supports two ways to define commands:

- **Annotation-based:** declare methods on a Spring bean and annotate them with `@Command`, `@Option`, `@Argument`, and related annotations.
- **Programmatic:** create a `Command` object with `Command.builder()` or by extending `AbstractCommand`, then expose the command to Spring.

With Spring Boot, a bean of type `Command` is automatically added to `CommandRegistry`. This fits when commands are constructed in code, depend on startup configuration, or need providers attached directly to the builder. If a command is simply a straightforward business method with a stable parameter structure, the annotation model is usually more concise.

Example registering a command as a bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
public class CommandConfiguration {

    @Bean
    Command pingCommand() {
        return Command.builder()
                .name("ping")
                .description("Check if the CLI is active")
                .execute(context -> "pong");
    }
}
```

`Command.builder()` creates a builder; methods such as `name`, `description`, `arguments`, `options`, and the providers configure command behavior. `execute` accepts the handler logic. For the string-returning example, Spring Shell prints that result to shell output. The `Command` bean is auto-registered by Spring Boot, so do not manually add another registration call for the same bean.

If the application does not use Spring Boot, configure the command registration mechanism according to the corresponding Spring Shell model, such as `@EnableCommand` for annotation-based registration. Do not assume that all Spring Boot auto-configurations are available in a plain Spring application context.

## 2. Attaching Arguments and Providers to `Command.Builder`

With programmatic registration, you can describe positional arguments with `CommandArgument.Builder` and options with `CommandOption.Builder`, then pass them into `Command.Builder`.

Example of a command accepting a project name at the first position:

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandArgument;

CommandArgument projectArgument = new CommandArgument.Builder()
        .index(0)
        .description("Project name to switch to")
        .type(String.class)
        .build();

Command command = Command.builder()
        .name("checkout")
        .description("Switch to a project")
        .arguments(projectArgument)
        .execute(context -> {
            String projectName = context.getArgumentByIndex(0).value();
            return "Requested switch to project " + projectName;
        });
```

`CommandContext` provides data for the current invocation. You can retrieve positional arguments via `getArgumentByIndex`, options via `getOptionByName`, `getOptionByLongName`, or `getOptionByShortName`, and write output via `outputWriter()`.

The builder also accepts multiple arguments via `arguments(...)` and multiple options via `options(...)`. Declare types, descriptions, default values, and required flags clearly so the parser, help, and completion agree on the same command contract.

## 3. Customizing Suggestions with `CompletionProvider`

Completion helps users discover valid values before executing a command. In Spring Shell 4, `CompletionProvider` is a functional interface accepting `CompletionContext` and returning `List<CompletionProposal>`.

`CompletionContext` describes the command line at the moment the user presses Tab. It provides the list of entered words, cursor position, current word, word prefix up to the cursor, the command being completed, and the current option if applicable. `CompletionProposal` describes the text to be inserted; you can add a description or category to explain the suggestion.

Example provider suggesting project names the user is allowed to access:

```java
import java.util.List;
import java.util.Optional;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;

CompletionProvider projectCompletion = context -> {
    String prefix = Optional.ofNullable(context.currentWordUpToCursor())
            .orElse("");

    return projectService.accessibleProjectNames().stream()
            .filter(name -> name.regionMatches(
                    true, 0, prefix, 0, prefix.length()))
            .sorted()
            .map(name -> new CompletionProposal(name)
                    .description("Project you have access to"))
            .toList();
};
```

The provider reads what the user is currently typing, filters the list by prefix, and builds proposals. `accessibleProjectNames()` is an illustrative service method in the application; the service should return only projects visible to the current user. For large datasets, filter and limit results at the query layer instead of loading the entire list every time the user presses Tab.

Attach the provider to the command via `completionProvider(...)`:

```java
return Command.builder()
        .name("checkout")
        .description("Switch to a project")
        .arguments(projectArgument)
        .completionProvider(projectCompletion)
        .execute(context -> {
            String projectName = context.getArgumentByIndex(0).value();
            projectService.checkout(projectName);
            return "Switched to project " + projectName;
        });
```

The provider is configured at the command level, so it can inspect the entire command-line context and produce suggestions that depend on multiple already-entered values. When you need to tell which option is being completed, inspect `context.getCommandOption()` and the corresponding option name. This is useful when `--environment` values depend on `--region`, or when resource lists change based on `--project`.

## 4. Using Built-in Providers and Combining Multiple Suggestion Sources

Spring Shell 4 provides several commonly used completion providers:

| Provider | Purpose |
| --- | --- |
| `EnumCompletionProvider` | Suggests constants of an enum; can add a prefix for `key=value` form |
| `FileNameCompletionProvider` | Suggests file and directory names relative to the current directory |
| `CompositeCompletionProvider` | Combines multiple providers into one suggestion source |
| `DefaultCompletionProvider` | Handles default completion for enum-typed options and option prefixes; available since 4.0.1 |

Example combining file name suggestions with enum values:

```java
import org.springframework.shell.core.command.completion.CompositeCompletionProvider;
import org.springframework.shell.core.command.completion.EnumCompletionProvider;
import org.springframework.shell.core.command.completion.FileNameCompletionProvider;
import org.springframework.shell.core.command.completion.CompletionProvider;

CompletionProvider formatCompletion =
        new EnumCompletionProvider(ExportFormat.class, "--format=");

CompletionProvider fileCompletion = new FileNameCompletionProvider();

CompletionProvider combined = new CompositeCompletionProvider(
        formatCompletion,
        fileCompletion);
```

This illustrates how providers can be composed; when using them in a real command, choose providers matching the current position or option to avoid noisy suggestions. If you need dynamic suggestions from a database or external service, implement `CompletionProvider` yourself and return appropriate `CompletionProposal` instances.

A proposal has attributes such as `value`, `displayText`, `description`, `category`, `complete`, and `dontQuote`. `value` is the text inserted; `displayText` is what appears in the listing; `description` explains the item; `dontQuote` can be used when the shell should not automatically wrap the value in quotes. Only set this metadata when it helps users choose the right value.

## 5. Command Execution Conditions with `AvailabilityProvider`

A command may be registered yet not executable due to application state. For instance, `download` is only valid after the user connects to a server. `AvailabilityProvider` tells Spring Shell whether a command is ready and supplies a reason if it is blocked.

The provider returns `Availability.available()` or `Availability.unavailable(reason)`. The reason should be a short, lowercase phrase without a trailing period, since Spring Shell appends it to a message like “command is currently unavailable because ...”.

Example:

```java
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;

AvailabilityProvider downloadAvailability = () ->
        sessionState.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected to the server");
```

Attach the provider to the command via the builder:

```java
return Command.builder()
        .name("download")
        .description("Download data from server")
        .availabilityProvider(downloadAvailability)
        .execute(context -> {
            downloadService.download();
            return "Data downloaded";
        });
```

When the command is unavailable, Spring Shell reports the reason before running execution logic. The provider should read fast state, such as login or connection state cached in a service. Avoid slow network API calls on every availability check because that makes the shell feel sluggish.

Availability is a UX mechanism for guiding users. Services must still verify connection state, permissions, and business preconditions during execution, because state can change between the availability check and actual command execution.

## 6. Mapping Exceptions with `ExitStatusExceptionMapper`

A command can throw exceptions when inputs are invalid, resources do not exist, or dependent services fail. Spring Shell 4 lets you attach an `ExitStatusExceptionMapper` to translate exceptions into an `ExitStatus` with a code and description.

The mapper is a functional interface accepting an `Exception` and returning an `ExitStatus`. Example:

```java
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

ExitStatusExceptionMapper projectErrorMapper = exception -> {
    if (exception instanceof ProjectNotFoundException) {
        return new ExitStatus(3, "Requested project not found");
    }
    if (exception instanceof IllegalArgumentException) {
        return ExitStatus.USAGE_ERROR;
    }
    return ExitStatus.EXECUTION_ERROR;
};
```

Attach the mapper to the command:

```java
return Command.builder()
        .name("checkout")
        .description("Switch to a project")
        .arguments(projectArgument)
        .exitStatusExceptionMapper(projectErrorMapper)
        .execute(context -> {
            String projectName = context.getArgumentByIndex(0).value();
            projectService.checkout(projectName);
            return "Switched to project " + projectName;
        });
```

In this example, a successful command returns a result string. If the service throws `ProjectNotFoundException`, the mapper returns code `3` along with the error description. Other errors map to the generic execution error status. Application codes should be standardized and documented in the README so scripts can handle them reliably.

Do not map all exceptions to a success status or catch and swallow errors. If you need to return a specific status from a normal execution branch, you can implement the command by extending `AbstractCommand` and returning `ExitStatus` in `doExecute(CommandContext)`. With the builder's `execute(Function<CommandContext, String>)`, the returned string is success output; exceptions are routed through the attached mapper.

## 7. Registering and Unregistering Commands at Runtime

Spring Shell 4 provides `CommandRegistry` to manage known commands. Beans of type `Command` are automatically registered in the application context. When a command only exists during a certain phase, such as a command provided by a plugin or a feature enabled only after activating a module, you can register and unregister commands using the registry.

Example of a component managing command lifecycles:

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
public class OptionalCommandRegistrar {

    private final CommandRegistry commandRegistry;

    public OptionalCommandRegistrar(CommandRegistry commandRegistry) {
        this.commandRegistry = commandRegistry;
    }

    public void enable(Command command) {
        commandRegistry.registerCommand(command);
    }

    public void disable(Command command) {
        commandRegistry.unregisterCommand(command);
    }
}
```

The `Command` object passed in can be constructed from plugin configuration or feature state. Do not re-register a command bean that Spring has already auto-registered in the registry. When removing a command, ensure in-flight invocations using that command are handled according to application policy.

For a fixed command list, declaring `Command` beans is enough. Only use dynamic registry manipulation when the command list genuinely changes at runtime; doing so avoids creating unnecessary lifecycle state management.

## 8. Key Differences Between Spring Shell 3.x and 4.x

Spring Shell 4 redesigned the command model and how customization components are attached. When reading examples or upgrading a project, identify the exact version's APIs carefully.

| Topic | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| Command definition | Legacy registration APIs, commonly `CommandRegistration` and `@ShellComponent` / `@ShellMethod` annotations | `Command` bean with `Command.Builder`, or `@Command` on a Spring bean method |
| Dynamic registration | `CommandCatalog` and `CommandRegistration` | `CommandRegistry` and `Command` |
| Completion | Per-option providers, `ValueProvider` / `@OptionValues`, and resolvers | Command-level `CompletionProvider`, attached via `completionProvider(...)` |
| Availability | `@CommandAvailability` or legacy availability configuration | `AvailabilityProvider` attached via `availabilityProvider(...)` |
| Exceptions | `CommandExceptionResolver` and `CommandHandlingResult` | `ExitStatusExceptionMapper` and `ExitStatus` |
| Custom annotations | Multiple separate annotations | Customization attributes centralized in `@Command` |

In Spring Shell 4, `@ShellComponent`, `@ShellMethod`, `@ShellOption`, `@OptionValues`, and related legacy annotations were removed. `@CommandAvailability` was replaced by the `availabilityProvider` attribute on `@Command`. `CommandExceptionResolver` was replaced by `ExitStatusExceptionMapper`. `EnumValueProvider` was renamed to `EnumCompletionProvider`; `FileValueProvider` was renamed to `FileNameCompletionProvider`.

The 4.x completion model is centralized at the command level, allowing a provider to inspect the entire command-line context and offer cross-option dependent suggestions. The 3.x model typically split providers per option, so when upgrading you need to consolidate legacy logic into a unified `CompletionProvider`.

When using annotation-based registration in Spring Shell 4, you can reference provider beans directly on `@Command`, such as `@Command(name = "download", availabilityProvider = "loginAvailability", completionProvider = "downloadCompletion", exitStatusExceptionMapper = "downloadErrors")`. With programmatic registration in this article, pass the provider instances directly into `Command.Builder`.

One note when choosing a registration model: Spring Shell's migration guide currently notes that as of 4.0.0, annotation-based command registration is not yet supported when compiling GraalVM native images, whereas programmatic registration is supported. If your application targets native images, check the status of the corresponding issue for your exact release before finalizing the architecture.

## 9. Interactive Completion vs. OS Shell Completion

Tab completion inside a Spring Shell application is provided by the JLine-based shell. If an application only uses `SystemShellRunner`, advanced features such as command history, tab completion, and rich text formatting are not fully available. To get the JLine experience, the application needs the `spring-shell-jline` dependency and corresponding runner configuration.

Spring Shell 4 removed the built-in `completion` command that previously generated completion scripts. Command-level completion still assists users interactively via Tab in JLine; direct completion inside Bash, Zsh, or OS shells requires integration through those shells' own mechanisms.

In non-interactive mode, users pass the command and parameters immediately when launching the application. `CompletionProvider` does not replace validation. Whether the user picks a suggested value or types one manually, the command must still validate inputs and access rights before executing.

## 10. Combining All Three Providers in One Command

A real-world command may need all three mechanisms. For instance, `checkout` only works after connecting, suggests project names the user can access, and returns an explicit error code if the project does not exist.

```java
import java.util.Optional;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.availability.Availability;
import org.springframework.shell.core.command.availability.AvailabilityProvider;
import org.springframework.shell.core.command.completion.CompletionProposal;
import org.springframework.shell.core.command.completion.CompletionProvider;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class ProjectCommandConfiguration {

    @Bean
    Command checkoutCommand(
            ProjectService projectService,
            SessionState sessionState) {

        CommandArgument projectArgument = new CommandArgument.Builder()
                .index(0)
                .description("Project name")
                .type(String.class)
                .build();

        CompletionProvider completionProvider = context -> {
            String prefix = Optional.ofNullable(context.currentWordUpToCursor())
                    .orElse("");
            return projectService.accessibleProjectNames().stream()
                    .filter(name -> name.startsWith(prefix))
                    .map(CompletionProposal::new)
                    .toList();
        };

        AvailabilityProvider availabilityProvider = () ->
                sessionState.isConnected()
                        ? Availability.available()
                        : Availability.unavailable("you are not connected to the server");

        ExitStatusExceptionMapper exceptionMapper = exception -> {
            if (exception instanceof ProjectNotFoundException) {
                return new ExitStatus(3, "Project not found");
            }
            return ExitStatus.EXECUTION_ERROR;
        };

        return Command.builder()
                .name("checkout")
                .description("Switch to a project")
                .arguments(projectArgument)
                .completionProvider(completionProvider)
                .availabilityProvider(availabilityProvider)
                .exitStatusExceptionMapper(exceptionMapper)
                .execute(context -> {
                    String projectName = context.getArgumentByIndex(0).value();
                    projectService.checkout(projectName);
                    return "Switched to project " + projectName;
                });
    }
}
```

`ProjectService`, `SessionState`, and `ProjectNotFoundException` are sample application domain components. In a real project, replace them with actual services and exceptions. This configuration demonstrates clean separation of concerns: completion assists input entry, availability explains preconditions before running, and the exception mapper turns execution errors into actionable statuses.

## 11. Testing Completion, Availability, and Exception Mapping

Do not only test that a command is registered. Verify each provider operates properly across states and inputs.

| Component | Cases to Test |
| --- | --- |
| Completion | Empty prefix, partial prefix, no matches, values with spaces, and empty list |
| Authorization in completion | Do not suggest projects the user lacks permission to access |
| Availability | Disconnected, connected, disconnected mid-session, and state transitions during a session |
| Availability reason | Short, clear lowercase phrase with no trailing period |
| Exception mapper | Business exceptions, parameter errors, and unexpected exceptions |
| Exit status | Correct code and description for each error type |
| Registry | Command added once, exact command removed, and no longer present in help/completion |
| Runner | Behavior in both JLine interactive and non-interactive modes |

For unit tests, call `CompletionProvider.apply(context)` directly with an appropriate context and inspect the returned proposals. Invoke the availability provider with different session states and assert the `Availability` result. Call the mapper with each exception type to verify `ExitStatus`.

For integration tests, boot the Spring context and use `ShellTestClient` for your Spring Shell version to run commands. Verify that an unavailable command is blocked before running business logic, errors are mapped accurately, and the command runs once connection state changes.

For end-to-end tests, run the JAR in both interactive and non-interactive modes. Check Tab completion in JLine, error output messages, and exit codes received by scripts. Do not treat provider unit tests as a substitute for testing the real terminal experience.

## 12. Common Mistakes When Customizing

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Command bean does not appear | Bean not created or does not have type `Command` | Check Spring configuration and bean type |
| Provider is never invoked | Command missing `completionProvider` or runner does not support Tab | Check builder and use JLine-based shell |
| Too many or slow suggestions | Provider loads all data or queries network on every Tab press | Filter by prefix, limit results, and cache appropriately |
| Command stays unavailable | Availability provider checks wrong state or session not updated | Inspect state service and returned reason |
| Command still executes without permission | Relying solely on availability to guard business logic | Re-check permissions in service during execution |
| Errors always become `EXECUTION_ERROR` | Mapper does not recognize exception type or exception was wrapped | Inspect exception type and nested cause |
| Script gets success code on failure | Exception was caught and converted to a normal string before mapper | Let exceptions propagate or return a failing `ExitStatus` per command design |
| Fails to compile after upgrading from 3.x | Still using `CommandExceptionResolver`, `ValueProvider`, or legacy annotations | Migrate to the corresponding 4.x APIs |

## 13. Comprehensive Practice Exercise

Build a project management command group using programmatic registration:

1. Register `connect` and `checkout` as `Command` beans.
2. Define a positional argument for the project name on `checkout`.
3. Create a `CompletionProvider` suggesting projects the user can access, filtered by prefix.
4. Create an `AvailabilityProvider` so `checkout` is only available once the session is connected.
5. Create an `ExitStatusExceptionMapper` mapping project-not-found errors to a business error code, while unexpected errors return a generic execution error code.
6. Add an optional command registered via `CommandRegistry.registerCommand` when a plugin is enabled and removed via `unregisterCommand` when disabled.
7. Test each provider and run commands in both JLine interactive and non-interactive modes.
8. Write a README explaining command preconditions, how completion works, and the exit code table.

After completing the exercise, explain why completion does not replace validation, why availability does not replace service-layer authorization checks, and why an exception mapper must return explicit statuses for scripts to handle reliably.

## 14. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Programmatic registration | Create and register `Command` beans using `Command.Builder` |
| Completion | Produce proposals based on context and user-typed prefix |
| Availability | Return `Availability.available()` or an accurate unavailable reason matching state |
| Exception mapping | Map exceptions to `ExitStatus` with stable codes and descriptions |
| Registry | Dynamically register and unregister commands without duplicates |
| Version compatibility | Distinguish legacy 3.x APIs from new 4.x APIs |
| Testing | Verify providers, registry, output, and exit codes in appropriate modes |

## References

- [Spring Shell 4.0.3 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.3 — Command Completion](https://docs.spring.io/spring-shell/reference/commands/completion.html)
- [Spring Shell 4.0.3 — Command Availability](https://docs.spring.io/spring-shell/reference/commands/availability.html)
- [Spring Shell 4.0.3 — Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.3 — `Command` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
- [Spring Shell 4.0.3 — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
