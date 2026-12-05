# Declaring Names, Descriptions, Options, and Execution Targets with the 3.x Builder

Spring Shell 3.x allows declaring commands via a programmatic API using `CommandRegistration`. Instead of annotating a method, the application constructs a registration object with a builder. This object describes the command name, help content, options, aliases, and execution target. Spring Shell uses that metadata to parse command lines and invoke the right handler when the user runs the command.

The builder model fits when you want to create commands in Spring configuration, assemble the command list conditionally, or manage metadata in one place. The examples in this article use the Spring Shell 3.4.x API; older 3.x versions may differ in some capabilities or API signatures, so check documentation matching your project's exact minor version.

## `CommandRegistration` Describes a Command

`CommandRegistration` is the command descriptor that Spring Shell can place in the command catalog. It specifies:

- The command name and subcommand words.
- Description and display group in help.
- Accepted options, data types, required flags, and default values.
- The execution target invoked after the command line is parsed.
- Aliases, help options, availability status, and error handling if needed.

The builder is created via `CommandRegistration.builder()`. Methods such as `command(...)`, `description(...)`, and `group(...)` set command-level information. Structured subsections are opened with `withOption()`, `withTarget()`, `withAlias()`, or `withHelpOptions()`. Each subsection provides `and()` to return to the main builder; `build()` creates the complete `CommandRegistration` object.

```mermaid
flowchart TD
    A[CommandRegistration.builder] --> B[command and description]
    B --> C[withOption: define options]
    C --> D[withTarget: choose execution target]
    D --> E[alias, help, availability if needed]
    E --> F[build]
    F --> G[Spring bean or CommandCatalog]
    G --> H[Parse input and create CommandContext]
    H --> I[Invoke target]
    I --> J[Present result]
```

Separating metadata from the target matters. `CommandRegistration` describes the interface the user sees; the target performs the work. As a result, you can change options or command names without rewriting business logic, as long as the input and output contracts remain compatible.

## Declaring Command Names and Descriptions

The command name is declared via `command(String... commands)`. You can pass a multi-word string or pass words individually:

```java
CommandRegistration.builder()
        .command("customer show")
        .description("Display customer information")
        .group("Customer Management")
        .build();
```

The following two forms are equivalent:

```java
.command("customer show")
```

```java
.command("customer", "show")
```

Spring Shell splits words and normalizes whitespace to construct the full command name. Multi-word names help organize commands by functional group, such as `customer list`, `customer show`, and `customer disable`.

Commonly used command-level attributes:

| Builder Method | Effect | Example |
| --- | --- | --- |
| `command(...)` | Sets a single-word or multi-word command name | `.command("customer show")` |
| `description(...)` | Short description in help listings | `.description("Display customer")` |
| `group(...)` | Categorizes the command in help | `.group("Customer Management")` |
| `hidden()` or `hidden(true)` | Hides the command from standard help listings | `.hidden()` |
| `availability(...)` | Supplies availability status at invocation time | `.availability(this::availability)` |
| `interactionMode(...)` | Restricts supported interaction modes | Choose the appropriate `InteractionMode` |

A command name is part of the CLI's public interface. If scripts or users are already accustomed to `customer show`, changing it to `customer get` can break existing workflows. When renaming, consider keeping an alias during a transition period.

Spring Shell 3.x models commands as words within a full name. As noted as a limitation in the 3.4 documentation, you cannot simultaneously register a command and a deeper subcommand underneath its exact full name—for example, having both `customer show` and `customer show details`. Design command names in structures supported by the parser.

## Declaring Options with `withOption()`

Each call to `withOption()` begins describing one option. A command can declare multiple options by calling this method multiple times. Option names are declared without leading dashes; Spring Shell automatically uses `--` for long names and `-` for short names.

```java
CommandRegistration.builder()
        .command("customer show")
        .withOption()
            .longNames("code")
            .shortNames('c')
            .type(String.class)
            .required()
            .description("Customer code")
            .and()
        .build();
```

Corresponding invocations:

```text
customer show --code CUS-123456
customer show -c CUS-123456
```

Key methods on `OptionSpec`:

| Method | Effect | Example |
| --- | --- | --- |
| `longNames(...)` | Sets one or more long names | `.longNames("code")` creates `--code` |
| `shortNames(...)` | Sets character-based short names | `.shortNames('c')` creates `-c` |
| `description(...)` | Describes the option in help | `.description("Customer code")` |
| `type(...)` | Declares the target data type for conversion | `.type(Integer.class)` |
| `required()` or `required(true)` | Requires the user to provide the option | `.required()` |
| `required(false)` | Allows omitting the option | `.required(false)` |
| `defaultValue(...)` | Sets a default value if omitted | `.defaultValue("20")` |
| `arity(min, max)` | Limits the number of values the option accepts | `.arity(1, 3)` |
| `position(...)` | Position hint when mapping unnamed tokens to options | `.position(0)` |
| `completion(...)` | Provides value suggestions for auto-completion | Uses a `CompletionResolver` |

### Data Types and Conversion

Terminal input starts as text. Declare `type(...)` so Spring Shell knows which type to convert to before calling the target. Common types include `String`, integers, floating-point numbers, `Boolean`, enums, and arrays. For custom domain types, the application can register converters in the `ConversionService` used by Spring Shell.

Example declaring an integer option and an enum option:

```java
enum ReportFormat {
    TEXT, CSV, JSON
}

CommandRegistration.builder()
        .command("report export")
        .withOption()
            .longNames("year")
            .type(Integer.class)
            .required()
            .description("Report year")
            .and()
        .withOption()
            .longNames("format")
            .type(ReportFormat.class)
            .defaultValue("CSV")
            .description("Output format")
            .and()
        .build();
```

When the user enters `--year 2026`, the value is converted to `Integer`. With `--format JSON`, the string is converted to `ReportFormat.JSON`. If a value cannot be converted, an error occurs during input parsing before the target executes.

Declare `type(...)` explicitly, even when the type is `String`. This clarifies the option contract and avoids relying on type inference in complex situations. For generic types, the API supports passing `ResolvableType` instead of `Class<?>` to describe the full type.

### Required Options, Optional Options, and Default Values

Required options use `.required()` or `.required(true)`. If the option is missing, Spring Shell rejects the call and reports which option is missing. Optional options can use `.required(false)` or be given a default value.

```java
CommandRegistration.builder()
        .command("report list")
        .withOption()
            .longNames("limit")
            .type(Integer.class)
            .defaultValue("20")
            .description("Maximum number of records")
            .and()
        .build();
```

In this example, if `--limit` is omitted, the target receives `20` after conversion. `defaultValue` is declared as a string and then converted to the type set via `type(...)`.

Only set a default value when it has a clear meaning for the operation. If a command requires a specific customer code, do not invent a dummy code just to avoid marking it required. Let the parser report the missing input.

### Multi-Valued Options and Positional Arguments

An option can accept multiple values. `arity(min, max)` defines the minimum and maximum count; the data type is typically an array or compatible collection type.

```java
CommandRegistration.builder()
        .command("label add")
        .withOption()
            .longNames("labels")
            .type(String[].class)
            .required()
            .arity(1, 5)
            .description("From one to five labels")
            .and()
        .build();
```

The option can be passed as `label add --labels urgent review`. `position(...)` serves a different purpose from declaring option names: it is a hint telling the parser to map positional tokens not attached to an option name onto the corresponding option. Avoid adding `position` arbitrarily, because when a command has multiple array options or multiple arguments, token mapping can become unpredictable. Prefer explicit option names when a command interface takes many inputs.

## Choosing an Execution Target with `withTarget()`

The target specifies what gets invoked once the command is parsed. Spring Shell 3.x supports three primary forms: `method`, `function`, and `consumer`.

### `Function` Target

`function(...)` receives a `CommandContext` and returns a value. The return value is sent to shell output. This is a convenient choice for commands that return a result:

```java
CommandRegistration.builder()
        .command("customer show")
        .withOption()
            .longNames("code")
            .type(String.class)
            .required()
            .and()
        .withTarget()
            .function(context -> {
                String code = context.getOptionValue("code");
                return customerService.describe(code);
            })
            .and()
        .build();
```

`CommandContext` provides converted option values. The generic type of `getOptionValue(...)` is inferred from the call site or can be assigned to a typed variable. Function targets fit well when you need to turn inputs into a return value and let Spring Shell handle rendering.

### `Consumer` Target

`consumer(...)` receives `CommandContext` without returning a value. Use this form when the command needs to write output explicitly, perform an action with no return value, or work directly with the terminal:

```java
CommandRegistration.builder()
        .command("system refresh")
        .withTarget()
            .consumer(context -> {
                refreshService.refresh();
                context.getTerminal().writer()
                        .println("System data refreshed.");
            })
            .and()
        .build();
```

With a consumer target, output rendering is handled by the target code. Obtain the writer from `CommandContext` to write to the current session's terminal; avoid writing directly to `System.out`, as doing so bypasses shell I/O configuration and makes testing harder.

### `Method` Target

`method(...)` points to a method on an existing Java object. This is useful when you want to keep processing inside a separate bean/service:

```java
import org.springframework.stereotype.Component;

@Component
public class CustomerCommandHandler {

    private final CustomerService customerService;

    public CustomerCommandHandler(CustomerService customerService) {
        this.customerService = customerService;
    }

    public String show(String code) {
        return customerService.describe(code);
    }
}
```

Registering the method as the target:

```java
@Bean
CommandRegistration customerShowCommand(CustomerCommandHandler handler) {
    return CommandRegistration.builder()
            .command("customer show")
            .withOption()
                .longNames("code")
                .type(String.class)
                .required()
                .and()
            .withTarget()
                .method(handler, "show", String.class)
                .and()
            .build();
}
```

You can pass a `Method` retrieved via reflection, or a method name along with parameter types. When using a method name, passing parameter types identifies the right overload if the class has multiple methods with the same name. Options must be compatible with the parameters accepted by the target method; write integration tests to verify binding in the version you use.

### Which Target Form Should You Choose?

| Target Form | When It Fits | How Results Are Returned |
| --- | --- | --- |
| `function(...)` | Command processes context and returns a value | Return value is displayed by Spring Shell |
| `consumer(...)` | Command writes output directly or only produces side effects | Target writes via terminal writer |
| `method(...)` | You want to delegate to a method on a bean/POJO | Method return value is handled as the command result |

There is no need to put full business logic inside lambdas. If a target enforces multiple rules or coordinates multiple components, inject an application service and call it from the function, consumer, or method target. The builder is purely for registering the command interface.

## Aliases and Help for Commands

### Declaring Aliases

`withAlias()` creates an alias for the command. Each alias is a complete command name:

```java
CommandRegistration.builder()
        .command("customer show")
        .withAlias()
            .command("cust show")
            .and()
        .withAlias()
            .command("customer get")
            .and()
        .build();
```

Users can invoke the command using the primary name or an alias. When renaming a command, aliases help preserve compatibility for older scripts during a migration window. Each `withAlias()` call defines one alias; pass multiple words to `.command("...")` inside the alias to create a multi-word alias, not multiple independent aliases.

### Customizing Help Options

Spring Shell has a built-in `help` command and can automatically add `--help` and `-h` to commands by default. The builder model lets you customize this behavior per command:

```java
CommandRegistration.builder()
        .command("customer show")
        .withHelpOptions()
            .enabled(true)
            .longNames("help")
            .shortNames('h')
            .command("help")
            .and()
        .build();
```

When the user runs `customer show --help` or `customer show -h`, Spring Shell switches to help handling instead of executing the target. You can change global defaults via `spring.shell.help.*` properties; per-command configuration allows overrides when needed. Avoid creating business options colliding with `help` or `h`.

`description(...)` provides a short summary so users recognize the command. Options also have their own `description(...)`. Keep text concise, use action verbs, and clarify required inputs. Good help lets users quickly see the command name, required options, options with defaults, and usage examples.

## Registering Commands in Spring

### Registering as a Bean

In applications using Spring Shell auto-configuration (typically Spring Boot applications), you can declare `CommandRegistration` as a `@Bean`. Auto-configuration collects command registration beans and adds them to the catalog:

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
                .description("Display customer information")
                .group("Customer Management")
                .withOption()
                    .longNames("code")
                    .shortNames('c')
                    .type(String.class)
                    .required()
                    .description("Customer code")
                    .and()
                .withOption()
                    .longNames("details")
                    .type(boolean.class)
                    .defaultValue("false")
                    .description("Display detailed information")
                    .and()
                .withTarget()
                    .function(context -> {
                        String code = context.getOptionValue("code");
                        Boolean details = context.getOptionValue("details");
                        return customerService.describe(
                                code, Boolean.TRUE.equals(details));
                    })
                    .and()
                .withAlias()
                    .command("cust show")
                    .and()
                .withHelpOptions()
                    .enabled(true)
                    .longNames("help")
                    .shortNames('h')
                    .command("help")
                    .and()
                .build();
    }
}
```

In this example, Spring injects `CustomerService` into the bean factory method. The builder declares the name, description, group, two options, target, alias, and help options. `--code` is required; `--details` defaults to `false`. The command can be invoked as follows:

```text
customer show --code CUS-123456
customer show -c CUS-123456 --details true
cust show --code CUS-123456
customer show --help
```

In real applications, help options may already be configured globally and added automatically to programmatic commands. Only declare `.withHelpOptions()` when you want per-command control or need to change default settings.

### Using `BuilderSupplier` and Customizers

When multiple commands need to follow a shared builder policy, you can inject `CommandRegistration.BuilderSupplier` to obtain fresh builders. A default supplier is provided by Spring Shell; applications can combine it with `CommandRegistrationCustomizer` to apply shared conventions to builders:

```java
@Bean
CommandRegistration reportCommand(
        CommandRegistration.BuilderSupplier builderSupplier) {
    return builderSupplier.get()
            .command("report status")
            .description("Display report status")
            .withTarget()
                .function(context -> "Report service is ready")
                .and()
            .build();
}
```

`CommandRegistrationCustomizer` lets you apply shared policies to supplied builders, such as normalizing option names or adding default settings. Only create a customizer when multiple commands genuinely need the same rule; for a few simple commands, using the builder directly is usually easier to read.

### Dynamic Registration via `CommandCatalog`

When a command should only appear in a specific application state, you can register or unregister it via `CommandCatalog`:

```java
import org.springframework.stereotype.Component;
import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;

@Component
public class AdminCommandManager {

    private final CommandCatalog commandCatalog;

    public AdminCommandManager(CommandCatalog commandCatalog) {
        this.commandCatalog = commandCatalog;
    }

    public void enableAdminCommand(CommandRegistration registration) {
        commandCatalog.register(registration);
    }

    public void disableAdminCommand(String commandName) {
        commandCatalog.unregister(commandName);
    }
}
```

The example illustrates the catalog API: `register(...)` adds a registration and `unregister(...)` removes a command by name. The application can construct registrations with the builder when needed and add them to the catalog. For commands fixed throughout the application's lifecycle, declaring a `@Bean` is simpler. Do not register the same command simultaneously through bean auto-registration and dynamic logic, as duplicate names can cause conflicts or unexpected behavior.

## Availability Status and Option Completion

A command may be registered yet not ready to run—for example, `download` only works after the user connects to a server. The builder supports `availability(Supplier<Availability>)` to provide the current state and a reason if the command is unavailable:

```java
.availability(() -> connected
        ? Availability.available()
        : Availability.unavailable("You need to connect to the server first"))
```

This state can vary per session. It is useful when you want shell help to explain why a command cannot be used yet. Availability does not replace authorization or business checks inside application services; the target must still protect sensitive operations.

`OptionSpec.completion(...)` lets you attach a `CompletionResolver` to provide suggestions for option values. For example, `--format` can suggest `CSV`, `JSON`, and `TEXT`, while `--customer` can suggest eligible customer codes. Only query necessary data during completion; avoid slow tasks on every Tab press because that degrades terminal responsiveness.

## Testing Registrations and Targets

A command builder can compile while still declaring wrong option names, data types, or targets. Test both metadata and execution:

| Aspect | What to Verify |
| --- | --- |
| Name and description | `getCommand()` and `getDescription()` return the expected text |
| Group and visibility | Group and hidden state match expectations |
| Options | Long/short names, types, required flags, defaults, and arity are configured accurately |
| Target | Function, consumer, or method receives properly converted values |
| Aliases | Each alias triggers the same behavior as the primary command |
| Help | `--help` and `-h` route to help as configured |
| Availability | Command reflects the proper state and unavailability reason |
| Catalog | Registration is added once and can be removed when needed |

Unit tests for services verify business rules. Integration tests with Spring Shell verify that commands are added to the catalog, the parser binds options, and targets execute with the right context. Cover missing required options, invalid types, default values, and aliases.

## Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `longNames("--code")` | Option name is declared incorrectly because Spring Shell adds prefixes | Use `longNames("code")` |
| Omitting `type(...)` for non-String types | Parser lacks an explicit type contract | Declare target type explicitly |
| Marking `required()` on an option that already has a default | Contradictory or confusing input contract | Choose one appropriate policy |
| Using a `defaultValue` incompatible with `type` | Default value conversion fails | Test default value against the same data type |
| Setting `position(...)` arbitrarily on multiple options | Positional tokens may map unexpectedly | Prefer named options and test the parser |
| Choosing `consumer` without writing output | User sees no command output | Use `function` or write via the terminal writer |
| Registering duplicate names via bean and catalog | Command catalog may conflict | Pick one ownership mechanism for the command |
| Placing complex business logic inside builder lambdas | Hard to reuse and test | Call an application service from the target |

## Workflow for Adding a Command with the Builder

1. Define the command name, description, and display group.
2. List options, short/long names, data types, required flags, defaults, and value counts.
3. Choose the appropriate target: `function`, `consumer`, or `method`.
4. Connect the target to an application service via dependency injection.
5. Add aliases, help options, availability, or completion when actually needed.
6. Register the registration as a bean or via `CommandCatalog` if dynamic changes are required.
7. Test metadata, parser, target, output, and error behavior.

The 3.x builder lets you describe a command interface clearly piece by piece. When names, descriptions, options, and targets are declared intentionally, Spring Shell parses input consistently and calls the right handler; the development team can also change how commands are registered or extended while keeping business logic in the appropriate layer.

## References

- [Command Registration – Spring Shell 3.4](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [Programmatic Registration – Spring Shell 3.4](https://docs.spring.io/spring-shell/reference/3.4/commands/registration/programmatic.html)
- [Options and Programmatic Option Registration – Spring Shell](https://docs.spring.io/spring-shell/reference/options/basics/programmatic.html)
- [Option Types – Spring Shell](https://docs.spring.io/spring-shell/reference/options/types.html)
- [Help Options – Spring Shell 3.4](https://docs.spring.io/spring-shell/reference/3.4/commands/helpoptions.html)
- [CommandRegistration.Builder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.Builder.html)
- [CommandRegistration.OptionSpec API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.OptionSpec.html)
- [CommandRegistration.TargetSpec API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.TargetSpec.html)
