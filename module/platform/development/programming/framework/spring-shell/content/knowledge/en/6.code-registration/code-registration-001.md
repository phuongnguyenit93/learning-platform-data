# When the Programmatic Model Fits Better Than Annotations

Spring Shell lets you declare commands using annotations or register commands in Java code. With the annotation approach, you place `@ShellComponent` and `@ShellMethod` on classes and methods; parameters are described with `@ShellOption` or corresponding annotations. With the programmatic model, you create a `CommandRegistration` using a builder and provide it to Spring Shell as a bean or register it in `CommandCatalog`.

The programmatic model fits when command structure needs to be created or changed based on application state, when command metadata comes from configuration or plugins, or when you need fine-grained control over option parsing, target invocation, error handling, and exit codes. For a fixed, simple set of commands tied directly to business methods, annotations are usually shorter and easier to read.

The examples in this article use Spring Shell 3.1.3 and APIs in the `org.springframework.shell.command` package. This is the 3.x branch API; when upgrading to Spring Shell 4.x, read the migration guide and version-specific documentation because the command registration API has been reorganized.

## 1. Two Declaration Styles, One Registration Mechanism

Spring Shell 3.1.x has two ways to describe commands:

- **Annotation model:** declare commands on Java classes and methods. Spring Shell reads the annotation metadata and converts it into a command registration.
- **Programmatic model:** create a `CommandRegistration` object directly with `CommandRegistration.builder()`, describing the command name, options, target, and related behaviors.

The key point is that the programmatic model is also the underlying registration layer Spring Shell uses when processing commands. Even when you use annotations, the framework still converts that description into registration data. Therefore, the two declaration styles are not two independent execution engines; they are two ways of producing command metadata.

```mermaid
flowchart TD
    A[Annotation model] --> C[Command registration]
    B[Programmatic model] --> C
    C --> D[Command parser]
    D --> E[Command target]
    E --> F[Result handling]
```

In the annotation model, metadata sits close to the invoked method. In the programmatic model, metadata is built with a builder and can be held in a bean, generated from configuration data, or registered into the catalog at runtime.

## 2. Choosing a Model by Scenario

| Requirement | Annotations fit when | Programmatic fits when |
|---|---|---|
| Command lifecycle | Commands always exist from application startup | Commands need to appear or disappear when plugins/features are enabled or disabled |
| Metadata source | Names, options, and descriptions are fixed in source code | Metadata is read from configuration, schemas, plugins, or other data sources |
| Handler invocation | A single Java method clearly represents the action | You need a `Function` or `Consumer` target, or to register an existing method via API |
| Parser configuration | Standard options, aliases, and default values | You need fine control over arity, position, label, completion, or option naming rules |
| Operations | You want concise, business-focused, readable code | You need per-command control over the registry, availability, exception resolver, or exit codes |
| Number of commands | Few commands or commands with a stable structure | Many commands generated from data or sharing common builder rules |

A few practical examples help guide the decision:

- An application with five user-management commands that always exist and each map to a clear service method: annotations are the natural choice.
- An application with a report-export module loaded or unloaded at runtime: `CommandCatalog` can register or unregister commands as the module lifecycle changes.
- An application generating commands from plugin metadata or an administrator-configured schema: the programmatic model lets you build `CommandRegistration` from that data.
- A command requiring minimum/maximum arity, option positioning, a completion resolver, and custom exit codes: the builder provides direct configuration points.

Do not choose the programmatic model just because it has many configuration methods. If commands are fixed and simply call a service, a verbose builder can make the business flow harder to follow.

## 3. Creating a CommandRegistration with the Builder

`CommandRegistration` describes the command interface the user sees and how the framework routes input to the target. A registration typically contains:

1. Command name and subcommands.
2. Description, display group, and hidden state.
3. Options: long names, short names, data type, required flag, default value, arity, position, and completion.
4. Execution target: a method, `Function<CommandContext, ?>`, or `Consumer<CommandContext>`.
5. Availability, help, exception handling, and exit code configurations.

Minimal example:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("hello")
        .description("Display a greeting.")
        .withTarget()
            .function(context -> "Hello from Spring Shell!")
            .and()
        .build();
```

The builder uses calls like `withOption()` and `withTarget()` to open the corresponding configuration section. After configuring a section, call `and()` to return to the main builder and call `build()` to create the complete `CommandRegistration`.

## 4. Registering Static Commands as Spring Beans

In a Spring Boot application, a bean of type `CommandRegistration` is automatically added to the command catalog. This is a good fit when you want to use the builder while keeping the command fixed for the application's lifetime.

Suppose the application has an `InventoryService` that handles stock lookups:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class InventoryCommandConfiguration {

    @Bean
    CommandRegistration showStockCommand(InventoryService inventoryService) {
        return CommandRegistration.builder()
                .command("stock show")
                .description("Look up inventory by product code.")
                .group("Inventory Management")
                .withOption()
                    .longNames("sku")
                    .shortNames('s')
                    .type(String.class)
                    .required()
                    .description("Product code to look up")
                    .and()
                .withOption()
                    .longNames("warehouse")
                    .type(String.class)
                    .defaultValue("HN")
                    .description("Warehouse code")
                    .and()
                .withTarget()
                    .function(context -> {
                        String sku = context.getOptionValue("sku");
                        String warehouse = context.getOptionValue("warehouse");
                        return inventoryService.showStock(sku, warehouse);
                    })
                    .and()
                .build();
    }
}
```

Users can invoke the command in two ways:

```text
shell:>stock show --sku SKU-123
shell:>stock show -s SKU-123 --warehouse HCM
```

The `sku` option is required, with long name `--sku` and short alias `-s`. The `warehouse` option defaults to `HN`, so users do not need to pass it when checking the default warehouse. `type(String.class)` specifies the type the parser must convert to before the target receives the value.

In this example, `Function` returns a result. Spring Shell passes that result to the output handler to display in the shell. The builder does not need a `@ShellComponent` class or a method marked with `@ShellMethod`.

## 5. Choosing a Target: Method, Function, or Consumer

`CommandRegistration.TargetSpec` supports three target forms. Choosing a target determines where execution logic lives and how results are returned.

### 5.1. Function: Receive CommandContext and Return a Result

`function` receives a `CommandContext` and returns any value. The return value is displayed in the shell. This is a flexible option when you need to read options manually, coordinate multiple services, or process data before returning a result.

```java
.withTarget()
    .function(context -> {
        String sku = context.getOptionValue("sku");
        Integer quantity = context.getOptionValue("quantity");

        if (quantity == null || quantity < 1) {
            throw new IllegalArgumentException("Quantity must be greater than 0.");
        }

        return inventoryService.adjust(sku, quantity);
    })
    .and()
```

`CommandContext` lets you retrieve option values via `getOptionValue(name)` and check whether an option was mapped via `hasMappedOption(name)`. The return type of `getOptionValue` is determined by `type(...)` in the option configuration. When an option may be absent, check for its presence or use an appropriate default value.

### 5.2. Consumer: Execute and Write Output Directly

`consumer` receives `CommandContext` but returns no result. If you need to print to the shell, you can obtain the writer from the terminal:

```java
.withTarget()
    .consumer(context -> {
        String sku = context.getOptionValue("sku");
        InventoryReport report = inventoryService.createReport(sku);

        context.getTerminal().writer().println(report.toText());
        context.getTerminal().writer().flush();
    })
    .and()
```

Use `Consumer` when a command needs to write multiple lines, actively format output, or has no single return value. Flush the writer after writing if you need to ensure the content is sent to the terminal immediately.

### 5.3. Method: Register a Method on an Existing POJO

If the logic already lives in a Java object, you can use `method(bean, methodName, parameterTypes...)` or pass a `Method` directly as the target. This lets you reuse an existing method without wrapping it in a lambda.

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock show")
        .withTarget()
            .method(inventoryCommandHandler, "showStock", String.class)
            .and()
        .withOption()
            .longNames("sku")
            .type(String.class)
            .required()
            .and()
        .build();
```

In this example, `inventoryCommandHandler` is an object with a `showStock(String sku)` method. Make sure the method name and parameter types match the actual method. For overloaded methods, explicitly pass the parameter types to avoid selecting the wrong method.

## 6. Detailed Option Configuration

A major advantage of the builder is describing the parser directly using `OptionSpec`. You can declare multiple options by calling `withOption()` multiple times.

| Configuration | Meaning |
|---|---|
| `longNames("file")` | Creates the long option `--file` |
| `shortNames('f')` | Creates the short option `-f` |
| `type(Path.class)` | Declares the target data type |
| `required()` / `required(false)` | Required or optional |
| `defaultValue("...")` | Value used when the user omits the option |
| `description("...")` | Option description shown in help |
| `label("FILE")` | Display label for the option value in help |
| `arity(min, max)` | Minimum and maximum number of values |
| `position(0)` | Position hint for mapping unnamed positional arguments |
| `completion(resolver)` | Provides completion proposals for the option value |
| `nameModifier(function)` | Transforms the option name according to a naming rule |

### 6.1. Multi-Valued Options and Positional Arguments

When an option accepts a list of values, use an array or compatible type and declare arity. The following example requires at least one and at most three warehouse codes:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock report")
        .withOption()
            .longNames("warehouses")
            .type(String[].class)
            .required()
            .arity(1, 3)
            .and()
        .withTarget()
            .function(context -> {
                String[] warehouses = context.getOptionValue("warehouses");
                return reportService.createFor(warehouses);
            })
            .and()
        .build();
```

Users can pass:

```text
shell:>stock report --warehouses HN
shell:>stock report --warehouses HN HCM DN
```

`position(0)` tells the parser that the option can accept an unnamed argument at the first position. Without a position declaration in ambiguous argument situations, the parser may not know which option to map a standalone token to.

### 6.2. Value Completion Suggestions

With the programmatic model, the completion resolver is configured directly on the option. There is no need to create a `ValueProvider` class and reference it via an annotation.

```java
.withOption()
    .longNames("warehouse")
    .type(String.class)
    .completion(context -> Stream.of("HN", "HCM", "DN")
            .map(CompletionProposal::new)
            .collect(Collectors.toList()))
    .and()
```

`CompletionContext` provides the current context, such as the command registration and the option being completed. The resolver can fetch dynamic lists from a service, but it should return quickly because it is called while the user interacts with the shell.

### 6.3. Validation and Type Conversion

The builder describes data types, required flags, and arity so the parser can validate input. However, when the target receives `CommandContext`, there is no Java parameter signature on which to place Bean Validation constraints like `@Min` or `@NotBlank` directly on command parameters. Validate input rules in the target or, better yet, in the service/use case called by the target.

For example, declaring `quantity` as `Integer.class` lets the parser convert strings to integers. The rule that `quantity` must be greater than 0 still needs to be enforced at the business layer. Data-related rules such as whether a SKU exists, whether the user has permission to adjust inventory, or ensuring stock never goes negative must be protected by the service regardless of whether the command is invoked from the CLI or another channel.

## 7. Creating Dynamic Commands with CommandCatalog

A `CommandRegistration` bean works well for commands with a fixed structure. When commands need to be added or removed at runtime, you can use `CommandCatalog`.

`CommandCatalog` manages existing command registrations and provides `register(...)`, `unregister(...)`, and `getRegistrations()`. In an auto-configured Spring Shell application, you can inject the catalog and update it when a plugin or feature lifecycle changes.

```java
import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.stereotype.Component;

@Component
public class ReportCommandLifecycle {

    private final CommandCatalog commandCatalog;
    private final ReportService reportService;

    public ReportCommandLifecycle(
            CommandCatalog commandCatalog,
            ReportService reportService) {
        this.commandCatalog = commandCatalog;
        this.reportService = reportService;
    }

    public void enableExportFeature() {
        commandCatalog.register(exportRegistration());
    }

    public void disableExportFeature() {
        commandCatalog.unregister("report export");
    }

    private CommandRegistration exportRegistration() {
        return CommandRegistration.builder()
                .command("report export")
                .description("Export inventory report.")
                .withOption()
                    .longNames("format")
                    .type(String.class)
                    .defaultValue("csv")
                    .and()
                .withTarget()
                    .function(context -> reportService.export(
                            context.getOptionValue("format")))
                    .and()
                .build();
    }
}
```

When the report export plugin is loaded, call `enableExportFeature()` to register the command. When the plugin is unloaded, call `disableExportFeature()` to unregister it. The command catalog lets you change the command list without restarting the entire application.

Adding/removing commands should only reflect feature or module state. A command not appearing is not a complete authorization mechanism: the service must still verify the caller's permissions before reading or modifying data.

If a command always exists but can only run when a condition is met, using `availability(Supplier<Availability>)` is usually clearer than repeatedly registering and unregistering it:

```java
.availability(() -> connectionService.isConnected()
        ? Availability.available()
        : Availability.unavailable("you are not connected to the server"))
```

That way, the command still appears in help, and the shell explains why when the user invokes it while unavailable.

## 8. Shared Customization Across Multiple Commands

When multiple programmatic commands follow common conventions, Spring Shell provides `CommandRegistration.BuilderSupplier`. The default supplier creates a new builder; you can inject it to share baseline configuration.

```java
@Bean
CommandRegistration exportCommand(
        CommandRegistration.BuilderSupplier builderSupplier,
        ExportService exportService) {

    return builderSupplier.get()
            .command("report export")
            .description("Export report.")
            .withTarget()
                .function(context -> exportService.export())
                .and()
            .build();
}
```

If you need to customize the builder provided by the supplier according to centralized rules, you can declare a `CommandRegistrationCustomizer` bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.boot.CommandRegistrationCustomizer;

@Bean
CommandRegistrationCustomizer commandRegistrationCustomizer() {
    return builder -> {
        // Put shared builder rules here.
    };
}
```

Spring Shell uses the customizer to apply shared changes to the builder supplied by the supplier. If you define your own `BuilderSupplier` bean, auto-configuration yields default configuration control to your application. Only customize the supplier when you truly need to change how builders are created application-wide; for a few individual commands, calling `CommandRegistration.builder()` is usually easier to understand.

## 9. Controlling Aliases, Groups, Availability, and Hidden Commands

The builder lets you set command attributes without annotations:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock show")
        .description("Look up inventory.")
        .group("Inventory Management")
        .hidden(false)
        .availability(() -> inventoryService.isReady()
                ? Availability.available()
                : Availability.unavailable("inventory service is under maintenance"))
        .withAlias()
            .command("stock detail")
            .and()
        .withTarget()
            .function(context -> inventoryService.showStock(
                    context.getOptionValue("sku")))
            .and()
        .withOption()
            .longNames("sku")
            .type(String.class)
            .required()
            .and()
        .build();
```

`withAlias()` declares an alternative name for the command; `group(...)` organizes commands in help; `hidden()` excludes the command from standard help listings and completions; `availability(...)` provides the execution condition. A hidden command can still be invoked if the user knows its name and options, so `hidden()` only serves UI organization, not access control.

## 10. Per-Command Exception Handling and Exit Codes

When the application runs commands in non-interactive mode, exit codes help scripts or the operating system distinguish success from failure. Spring Shell 3.1.3 allows defining exception resolvers and exit code mappings directly on each `CommandRegistration`.

Example mapping a business exception to a custom exit code:

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock import")
        .withExitCode()
            .map(InvalidImportException.class, 3)
            .and()
        .withTarget()
            .function(context -> importService.run(
                    context.getOptionValue("file")))
            .and()
        .withOption()
            .longNames("file")
            .type(String.class)
            .required()
            .and()
        .build();
```

You can provide a dedicated `CommandExceptionResolver` for a command via `withErrorHandling().resolver(...).and()`. A resolver attached to a command runs before global resolvers. This is suitable when a command needs to translate specific exceptions into friendly messages or distinct exit codes.

Spring Shell 3.1.3 documentation notes default exit codes of `2` for option parsing errors, `1` for general errors, and `0` on success. Exit codes are meaningful in non-interactive runs; they do not replace error messages in a REPL session. Notably, the documentation explicitly states that per-command exit code configuration is not available in annotation-based configuration. This is a concrete reason to choose the programmatic model when scripts need stable exit codes to distinguish business errors.

## 11. CommandResolver and When to Avoid It

Besides `CommandCatalog`, Spring Shell has `CommandResolver` to supply command registrations when the framework needs to resolve command names. This can be useful when you want to compute the list of command registrations from state or a custom data source.

However, the resolver is called every time a command is resolved. If querying data or building registrations inside the resolver is expensive, the shell will feel sluggish. For features that only need to add or remove commands on specific events, `CommandCatalog.register(...)` and `unregister(...)` are usually easier to control.

`CommandCatalogCustomizer` is another extension point for modifying the catalog during auto-configuration, such as adding a pre-built group of commands. Choose the right mechanism for the lifecycle:

| Mechanism | Appropriate Scenario |
|---|---|
| `@Bean CommandRegistration` | Static commands registered with the Spring context |
| `CommandCatalog.register/unregister` | Adding or removing commands when features/modules change |
| `CommandRegistrationCustomizer` | Applying shared rules to builders provided by `BuilderSupplier` |
| `CommandCatalogCustomizer` | Adjusting the catalog during auto-configuration |
| `CommandResolver` | Computing registrations from a custom resolver; resolution must stay fast |

## 12. Costs and Limitations of the Programmatic Model

The programmatic model provides greater control, but the application must manage more details itself:

- **More configuration code:** command names, descriptions, options, and targets all have to be described via the builder. For simple commands, annotations are usually easier to read.
- **Less direct binding to business signatures:** targets using `Function<CommandContext, ?>` read options by string name. Misspelled option names may not be caught at compile time.
- **Intentional validation required:** the parser converts types and checks required/arity constraints; business rules should reside in services. There are no method parameters to attach Bean Validation constraints directly as in annotation methods.
- **Registry lifecycle management:** when commands are added or removed dynamically, you must avoid duplicate registrations, unregistering the wrong name, or leaving commands behind after a module is unloaded.
- **Keeping builders consistent:** if multiple commands share conventions, consider `BuilderSupplier` and customizers to avoid duplicated configuration.

When using `CommandContext`, you can reduce risk by grouping option names into constants, writing helper factory methods per command group, and testing the parser/target with missing options, invalid types, default values, and invalid arity.

## 13. Selection and Implementation Workflow

Before writing a command, answer these questions:

1. Does the command always exist when the application starts? If yes, annotations or a `CommandRegistration` bean may both fit. If command lifecycle depends on plugins or features, prefer the catalog.
2. Is the metadata fixed in source code? If not, the builder helps turn configuration data into registrations.
3. Can the target be expressed naturally as a single method? If yes, annotations or a method target are usually easy to follow. If you need to read multiple options, call multiple services, and return context-dependent results, Function/Consumer may fit.
4. Are there parser or operational requirements that annotations cannot express cleanly? Check arity, position, label, completion, error resolver, exit code, and availability.
5. Can business logic stay independent of Spring Shell? Have commands only forward data into services/use cases; do not place domain rules inside builder lambdas.

After choosing the programmatic model, implement in order: create `CommandRegistration`, describe the command and options, select the target, configure availability/error/exit/completion if needed, then register the bean or update the catalog. Finally, verify `help`, command invocation, option mapping, defaults, parse errors, availability, and exit codes in the appropriate execution mode.

## 14. Version Boundaries

The examples in this article are based on Spring Shell 3.1.3, where `CommandRegistration`, `CommandCatalog`, `CommandRegistration.BuilderSupplier`, and the spec builders live in the `org.springframework.shell.command` package. The new annotation model based on `@Command` was added to provide a more modern declarative experience, while the legacy annotation model still exists in the 3.x branch.

Spring Shell 4.x introduces major API structural changes. Do not take 3.1.x `CommandRegistration` examples and assume imports, builders, or registration mechanisms remain unchanged. When upgrading versions, check the migration guide and Javadoc for that exact branch before converting.

## 15. Summary

Choose the programmatic model when commands need to be generated from data, added or removed at runtime, use flexible targets, or require fine-grained control over parsing, completion, exceptions, and exit codes. `CommandRegistration` describes a command; bean registration fits fixed commands; `CommandCatalog` fits dynamic command lifecycles; `BuilderSupplier` and customizers help apply shared rules.

For fixed, concise commands tied directly to business methods, annotations remain the easier-to-read option. Whichever approach you choose, keep business logic in services, enforce authorization at the business layer, and test both interactive behavior and script mode.

## References

- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 3.1 Reading Docs, 4.1 Registration, 4.4 Exception Handling, chapter 5 Options, chapter 6 Completion, and Appendix A.
- [CommandRegistration API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandRegistration.html) — builder, option, target, alias, availability, error handling, and exit code.
- [CommandRegistration.Builder API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandRegistration.Builder.html) — command attributes and builder extension points.
- [CommandRegistration.OptionSpec API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandRegistration.OptionSpec.html) — type, names, arity, default, completion, and option position.
- [CommandRegistration.TargetSpec API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandRegistration.TargetSpec.html) — method, function, and consumer targets.
- [CommandCatalog API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandCatalog.html) — registering, unregistering, and querying command registrations.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — changes to consider when migrating from 3.x to 4.x.
