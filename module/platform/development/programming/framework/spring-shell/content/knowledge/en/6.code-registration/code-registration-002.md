# CommandRegistration.builder and Command Registration Beans in Spring Shell 3.x

## 1. The Programmatic Command Registration Model

Spring Shell 3.x provides two main ways to define commands: declaring them with annotations on methods and registering them via API. This article focuses on the second approach, in which **CommandRegistration** describes a command and **CommandRegistration.builder()** builds the registration object step by step.

A `CommandRegistration` describes details such as the command name, description, group, options, aliases, availability condition, and execution target. Once created, the registration is placed in **CommandCatalog** so the shell can look up and execute the command.

Related components:

| Component | Role |
|---|---|
| `CommandRegistration` | Object describing a command and how it receives data and invokes its handler. |
| `CommandRegistration.Builder` | Fluent API for declaring command, option, target, and metadata before calling `build()`. |
| `CommandContext` | Provides parsed input and runtime components to the target for a single invocation. |
| `CommandCatalog` | Stores existing registrations; supports registering and unregistering commands. |
| Spring `@Bean` | Lets Spring manage the lifecycle of a `CommandRegistration`; Spring Shell Boot automatically adds these beans to the catalog. |

Overall flow:

~~~mermaid
flowchart TD
    A[CommandRegistration.builder] --> B[Declare name and metadata]
    B --> C[Declare options and target]
    C --> D[build creates CommandRegistration]
    D --> E[Spring bean or CommandCatalog.register]
    E --> F[CommandCatalog]
    G[User enters command] --> H[Parser parses input]
    F --> H
    H --> I[Target receives CommandContext]
    I --> J[Method or Function/Consumer]
    J --> K[Output and execution status]
~~~

The examples in this article use the `org.springframework.shell.command` API of Spring Shell 3.x, especially suited for the 3.1–3.4 branches. Check your exact dependency version because some older APIs may differ.

## 2. Creating a CommandRegistration with the Builder

The starting point is calling the static method `CommandRegistration.builder()`. The builder lets you chain configurations and finish with `build()` to create a `CommandRegistration`.

Minimal example:

~~~java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration registration = CommandRegistration.builder()
        .command("hello")
        .description("Send a greeting")
        .build();
~~~

Here, `command("hello")` sets the command name and `description(...)` provides a description. This registration does not declare a target yet, so it is not enough to perform a useful action. A real command needs a target so Spring Shell knows what handler to invoke.

### Command Name and Group

The `command(String... commands)` method accepts one or more name parts. For example:

~~~java
.command("product show")
~~~

or:

~~~java
.command("product", "show")
~~~

Both forms create a command whose full name is `product show`. You can organize operations into parent/subcommand groups such as `product list`, `product show`, and `product delete`. `group("Inventory")` sets the display group in help; the group is presentation metadata, whereas the words in `command(...)` determine the syntax the user types.

Commonly used command-level configurations:

| Builder Method | Meaning |
|---|---|
| `command(...)` | Declares the command name and subcommand parts. |
| `description(...)` | Short description of the command. |
| `group(...)` | Groups commands in help. |
| `hidden()` or `hidden(true)` | Hides the command from normal help listings. |
| `interactionMode(...)` | Restricts which interaction modes the command supports. |
| `availability(...)` | Supplies a condition to determine whether the command is available in the current state. |
| `defaultOptionNameModifier(...)` | Applies a normalization rule for long option names on the command. |

Avoid overly generic command names like `run` or `do`. A contextual name such as `product show` helps users understand the purpose and reduces the risk of collisions when an application has many feature groups.

## 3. Declaring the Target: Where the Command Executes Its Work

`withTarget()` opens the target configuration section. Spring Shell 3.x supports three main target types:

- **method:** invokes a method on an existing Java object.
- **function:** invokes a `Function<CommandContext, ?>`; the return value is displayed in the shell.
- **consumer:** invokes a `Consumer<CommandContext>`; the target has no return value, so output can be written through the context.

After configuring the target, call `and()` to return to the main builder and continue declaring options or other metadata.

### Function Target

Example `hello` command that reads the `name` option and returns a string:

~~~java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration registration = CommandRegistration.builder()
        .command("hello")
        .description("Send a greeting")
        .withTarget()
            .function(context -> {
                String name = context.getOptionValue("name");
                return "Hello, " + name + "!";
            })
            .and()
        .build();
~~~

The Function receives `CommandContext`, reads parsed data, and returns a result. Spring Shell sends the return value to shell output. In real applications, the function should call a business service rather than embedding database queries or complex processing logic directly.

### Consumer Target

When you want to write output explicitly and do not need to return a value, use a consumer:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("system status")
        .description("Display system status")
        .withTarget()
            .consumer(context -> {
                context.getTerminal().writer()
                        .println("System is running");
            })
            .and()
        .build();
~~~

Consumer is suitable for operations that need to write multiple lines or explicitly control formatting. Because a consumer does not return a result, ensure the handler writes output clearly.

### Method Target

If you already have a method in a POJO or service, you can reference that method directly instead of rewriting the logic inside a lambda:

~~~java
import org.springframework.stereotype.Component;

@Component
public class GreetingHandler {

    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

Registering the method:

~~~java
@Bean
CommandRegistration helloCommand(GreetingHandler handler) {
    return CommandRegistration.builder()
            .command("hello")
            .withOption()
                .longNames("name")
                .type(String.class)
                .required()
                .and()
            .withTarget()
                .method(handler, "greet", String.class)
                .and()
            .build();
}
~~~

`method(bean, methodName, parameterTypes...)` looks up the method by target object and method name. There is also an overload that directly accepts a `java.lang.reflect.Method` object. In this example, `GreetingHandler` is a Spring bean injected into the `@Bean` method; the `name` option is mapped to the `String` parameter of `greet`. This keeps dependency injection under Spring's management.

## 4. Declaring Options for a Command

Options are named inputs passed by the user, usually to adjust command behavior. In the builder, call `withOption()` to open an option configuration section. You can declare multiple options by calling `withOption()` multiple times.

Example `hello` command accepting a required `--name` option, along with short name `-n`:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("hello")
        .description("Send a greeting to a person")
        .withOption()
            .longNames("name")
            .shortNames('n')
            .type(String.class)
            .required()
            .description("Name of the person to greet")
            .and()
        .withTarget()
            .function(context -> {
                String name = context.getOptionValue("name");
                return "Hello, " + name + "!";
            })
            .and()
        .build();
~~~

Users can invoke:

~~~text
shell:>hello --name Lan
Hello, Lan!

shell:>hello -n Lan
Hello, Lan!
~~~

Commonly used option configurations:

| Method | Meaning |
|---|---|
| `longNames("name")` | Long option name, invoked with `--name`. Multiple names can be declared; the first is the primary name. |
| `shortNames('n')` | Short option name, invoked with `-n`. |
| `type(String.class)` | Data type that the parser needs to convert to. |
| `required()` or `required(true)` | Requires the user to provide the option. |
| `required(false)` | Allows omitting the option. |
| `defaultValue("World")` | Value used when the option is not passed. |
| `description(...)` | Option description in help. |
| `label(...)` | Display label for the option value. |
| `position(...)` | Position hint when the option participates in positional data mapping. |
| `arity(min, max)` | Limits the number of values the option can accept. |

### Options with Default Values

If an option is optional and needs a default value, use `defaultValue(...)`:

~~~java
.withOption()
    .longNames("name")
    .shortNames('n')
    .type(String.class)
    .defaultValue("World")
    .description("Name of the person to greet")
    .and()
~~~

When the user enters `hello`, the target receives `World`. When entering `hello --name Lan`, the target receives `Lan`. Default values are part of the option configuration, saving the target from manually handling missing data for an optional option.

### Multi-Valued Options

An option can accept multiple values, such as a list of product codes. Use `arity(min, max)` to limit the number of values and declare an appropriate type, such as `String[].class`:

~~~java
.withOption()
    .longNames("sku")
    .type(String[].class)
    .required()
    .arity(1, 5)
    .description("From one to five product codes")
    .and()
~~~

With this configuration, the user must pass at least one and at most five values for the option. Choose arity according to business rules and test both missing and excess values.

## 5. Creating a CommandRegistration Bean in Spring

In a Spring Boot application using the Spring Shell 3.x starter, the simplest way to register a programmatic command is to declare a bean with return type `CommandRegistration`. Spring Shell's auto-configuration collects these registration beans and adds them to `CommandCatalog`.

Complete example for a command that displays a product:

~~~java
package com.example.inventory;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class InventoryCommandConfiguration {

    @Bean
    CommandRegistration productShowCommand(ProductService productService) {
        return CommandRegistration.builder()
                .command("product show")
                .description("Display product information")
                .group("Inventory")
                .withOption()
                    .longNames("sku")
                    .shortNames('s')
                    .type(String.class)
                    .required()
                    .description("Product code")
                    .and()
                .withTarget()
                    .function(context -> {
                        String sku = context.getOptionValue("sku");
                        Product product = productService.findBySku(sku);
                        return "Code: " + product.sku()
                                + "\nName: " + product.name()
                                + "\nStock: " + product.quantity();
                    })
                    .and()
                .build();
    }
}
~~~

In this example:

1. Spring calls `productShowCommand(...)` when creating the bean and injects `ProductService`.
2. The builder creates a registration named `product show`, with a description and group `Inventory`.
3. The `sku` option is declared as required, with short name `-s` and type `String`.
4. The function target reads `sku`, calls the service, and returns the product info string.
5. `build()` produces the `CommandRegistration` object managed by Spring.

After the application starts, users can invoke:

~~~text
shell:>product show --sku SKU-001
Code: SKU-001
Name: Mechanical Keyboard
Stock: 18
~~~

You do not need to call `catalog.register(...)` manually for this bean in a Spring Boot application with auto-configuration enabled. Declaring the bean and manually registering the same registration can cause duplicate registrations or name conflicts.

## 6. Using CommandRegistration.BuilderSupplier and CommandRegistrationCustomizer

When multiple commands share conventions, Spring Shell 3.x provides **CommandRegistration.BuilderSupplier** to obtain a fresh builder. In a Boot application, the default supplier is configured so each `get()` call returns a separate builder, ensuring commands do not share configuration state.

Example injecting the supplier into a bean factory method:

~~~java
@Bean
CommandRegistration auditStatusCommand(
        CommandRegistration.BuilderSupplier builderSupplier) {

    return builderSupplier.get()
            .command("audit status")
            .description("Display audit status")
            .group("Audit")
            .withTarget()
                .function(context -> "Audit service is ready")
                .and()
            .build();
}
~~~

BuilderSupplier is useful when you want to leverage the application's default builder configuration. `CommandRegistrationCustomizer` is an extension point for centrally adjusting the builder, such as applying shared conventions for options or metadata. If you define your own BuilderSupplier bean, auto-configuration yields control of supplying the default supplier so the application can govern that behavior.

There is no need to create a custom BuilderSupplier if the application only has a few simple commands. Using the builder directly remains clearer and involves less configuration.

## 7. Registering Commands Dynamically via CommandCatalog

A `CommandRegistration` bean fits commands that exist throughout the application lifecycle. If a command should only appear when a feature is enabled or the user has connected to an external system, you can register and unregister it dynamically through **CommandCatalog**.

Example of a diagnostic command enabled only in support mode:

~~~java
import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.stereotype.Component;

@Component
public class DiagnosticsCommandManager {

    private final CommandCatalog commandCatalog;
    private CommandRegistration diagnosticsRegistration;

    public DiagnosticsCommandManager(CommandCatalog commandCatalog) {
        this.commandCatalog = commandCatalog;
    }

    public void enableDiagnostics() {
        if (diagnosticsRegistration != null) {
            return;
        }

        diagnosticsRegistration = CommandRegistration.builder()
                .command("system diagnostics")
                .description("Display diagnostic information")
                .withTarget()
                    .function(context -> "Diagnostic mode is enabled")
                    .and()
                .build();

        commandCatalog.register(diagnosticsRegistration);
    }

    public void disableDiagnostics() {
        if (diagnosticsRegistration == null) {
            return;
        }

        commandCatalog.unregister(diagnosticsRegistration);
        diagnosticsRegistration = null;
    }
}
~~~

The key is to retain the exact registration object that was registered so it can be passed back to `unregister(...)`. `CommandCatalog` also has an overload to unregister by command name. Choose one consistent approach and avoid accidentally removing another command with the same name or managed by another component.

If you need to build a command catalog from a dynamic data source, Spring Shell also has `CommandResolver`. The resolver is called every time the shell needs to resolve commands; therefore, do not put slow queries or expensive network operations directly in `resolve()`, otherwise command input responsiveness may degrade.

## 8. Additional Metadata and Mechanisms

Beyond targets and options, the builder provides several extensions to customize command behavior:

| API | Purpose |
|---|---|
| `withAlias()` | Declares alternative names for the command. |
| `withHelpOptions()` | Customizes help options such as `-h` and `--help`. |
| `availability(...)` | Sets a condition for whether the command can execute based on application state. |
| `withErrorHandling()` | Declares exception handling for the command. |
| `withExitCode()` | Maps execution outcomes to exit codes. |
| `interactionMode(...)` | Specifies whether the command supports interactive, non-interactive, or both via the corresponding enum. |
| `hidden()` | Hides the command from default help listings. |

Example alias letting users invoke a command with a shorter name:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("product list")
        .withAlias()
            .command("products")
            .and()
        .withTarget()
            .function(context -> "Product list")
            .and()
        .build();
~~~

An alias is simply an alternative way to invoke the same command. If two operations have different meanings or business rules, create separate registrations instead of using an alias to hide the difference.

## 9. Choosing the Right Registration Approach

| Registration Approach | When to Use | Characteristics |
|---|---|---|
| `@Bean CommandRegistration` | Command exists stably in the application | Spring manages the bean; Spring Shell Boot automatically adds the registration to the catalog. |
| Inject `BuilderSupplier` and call `get()` | Multiple commands share a builder creation mechanism | Receives a fresh builder from default configuration or a custom supplier. |
| `CommandCatalog.register/unregister` | Commands appear or disappear based on runtime state | Actively controls the registration lifecycle. |
| `CommandCatalogCustomizer` | Need to adjust the catalog centrally during configuration | Spring Shell invokes the customizer so the application can add or modify registrations. |
| `CommandResolver` | Command list is computed from state or a dynamic data source | Resolver is called when resolving commands; slow processing must be avoided. |

For most applications, start with `@Bean CommandRegistration`. Only move to a dynamic catalog when the command set genuinely changes at runtime. This keeps command lifecycles easy to understand and reduces the risk of duplicate registrations.

## 10. Common Pitfalls

**Forgetting to call `build()`:** builder calls only configure the registration. You must call `build()` to create the final object before returning a bean or passing it to the catalog.

**Forgetting to declare a target:** a command with a name and description but no target cannot perform its intended work. Check that you called `withTarget()` and closed it with `.and()`.

**Missing an appropriate option type:** if the target needs an integer, boolean, enum, or array, declare `.type(...)` accordingly so the parser converts values properly.

**Reading the wrong option name:** `getOptionValue("name")` uses the logical option name without `--` or `-` prefixes. Long names and short names are just ways the user enters the same option.

**Combining `required()` and `defaultValue(...)` unintentionally:** a required option and an option with a default value represent two different input policies. Be explicit about whether the user is allowed to omit the option.

**Duplicate registration:** registration beans are already added to the catalog by auto-configuration. Do not register the same registration again via a customizer or another initialization block.

**Using a consumer target without writing output:** a consumer returns no result. If you want the user to see output, write through the terminal in `CommandContext`.

**Using 3.x APIs in a 4.x project:** Spring Shell 4.x changed the programmatic command model. `CommandRegistration` and `CommandCatalog` from 3.x were replaced by `Command` and `CommandRegistry` in 4.x. Do not copy examples from this article verbatim into a 4.x project without migrating the APIs.

## 11. Workflow for Implementing a Programmatic Command

When creating a command in code, you can follow this sequence:

1. Choose the command name, group, and description according to the business action.
2. Identify input data and declare each option using `withOption()`.
3. Choose the appropriate target: `method`, `function`, or `consumer`.
4. Call `build()` to create the `CommandRegistration`.
5. Return the registration from a Spring `@Bean` if the command has a stable lifecycle.
6. Use `CommandCatalog` when you need to add or remove commands based on runtime state.
7. Verify the command using help, valid inputs, missing inputs, and invalid-type inputs.

## Conclusion

In Spring Shell 3.x, `CommandRegistration.builder()` provides a step-by-step way to define a command: set the name, description, group, options, and target, then call `build()`. Registering this object as a Spring bean works well for commands that exist stably in a Spring Boot application; `CommandCatalog` supports registering and unregistering when runtime state changes. Understanding the roles of registration, target, and catalog keeps commands well-organized, testable, and maintainable.

## References

- [Spring Shell 3.4 – Programmatic Registration](https://docs.spring.io/spring-shell/reference/3.4/commands/registration/programmatic.html)
- [Spring Shell 3.4 – Command Registration Builder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.Builder.html)
- [Spring Shell 3.4 – Command Target API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.TargetSpec.html)
- [Spring Shell 3.4 – Command Catalog](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/commandcatalog.html)
- [Spring Shell 3.4 – Programmatic Options](https://docs.spring.io/spring-shell/reference/3.4/options/basics/programmatic.html)
- [Spring Shell – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
