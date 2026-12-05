# BuilderSupplier and Shared Builder Customization in 3.x

When registering commands programmatically in Spring Shell 3.x, each command is typically created using `CommandRegistration.Builder`. If multiple commands share conventions such as display group, option naming rules, or help options, repeating the same configuration in every bean makes the code verbose and prone to drifting apart.

Spring Shell provides `CommandRegistration.BuilderSupplier` to obtain a pre-configured shared builder and `CommandRegistrationCustomizer` to apply those rules centrally. The supplier is a shared access point in the application context, while each `get()` call returns a fresh builder. Thus, commands can share common policies without sharing a single mutable builder.

Spring Shell supports both annotation-based command declarations and programmatic registration. This article focuses on the programmatic registration model in the 3.x line, where a `CommandRegistration` bean is created from a builder and automatically added to the command catalog.

After this article, you will be able to:

- Distinguish `CommandRegistration.Builder`, `BuilderSupplier`, and `CommandRegistrationCustomizer`.
- Inject the supplier to create multiple commands with shared configuration conventions.
- Write a customizer bean to establish defaults for builders.
- Understand when auto-configuration provides a default supplier and when it defers to a custom bean.
- Avoid sharing a mutable builder across multiple commands or inadvertently bypassing centralized configuration.

## 1. Three Components and Their Responsibilities

In Spring Shell 3.x, the three components have distinct roles:

| Component | Role | How to Use |
|---|---|---|
| `CommandRegistration.Builder` | Builder object used to declare a command, options, target, and related attributes | Call methods such as `command()`, `description()`, `withOption()`, `withTarget()`, then `build()`. |
| `CommandRegistration.BuilderSupplier` | Provides a builder that has passed through the shared configuration mechanism | Inject into `@Bean` methods and call `get()` for each command. |
| `CommandRegistrationCustomizer` | Callback that modifies the builder before command-specific configuration is added | Register one or more customizer beans to apply shared policies. |

Overall flow:

```mermaid
flowchart TD
    A[Spring Boot auto-configuration] --> B[BuilderSupplier]
    C[CommandRegistrationCustomizer beans] --> B
    B -->|get()| D[New builder]
    D --> E[Apply shared configuration]
    E --> F[Add command name, options, and target]
    F --> G[build()]
    G --> H[CommandRegistration bean]
    H --> I[Command catalog]
```

The key point is that the supplier provides a new builder for each registration. You can use the same supplier to create multiple commands; shared configuration is applied to each builder before the command adds its own details.

## 2. Creating Commands Directly with Builder

Before using the supplier, let's look at how to create a basic command using the programmatic API:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class ShellCommandsConfiguration {

    @Bean
    CommandRegistration helloCommand() {
        return CommandRegistration.builder()
                .command("hello")
                .description("Display a greeting.")
                .withTarget()
                    .function(context -> "Hello from Spring Shell!")
                    .and()
                .build();
    }
}
```

`CommandRegistration.builder()` creates a new builder. `command()` sets the command name, `description()` provides a description, `withTarget()` declares the handler, `function()` takes a function accepting `CommandContext` and returning a result, and `build()` creates the complete `CommandRegistration`.

A bean of type `CommandRegistration` is automatically registered by Spring Shell in the command catalog. This works well when there are few commands and each has its own configuration. As the number of commands grows, repeated rules should move to a supplier and customizers.

## 3. Default BuilderSupplier in the Application Context

Spring Shell 3.x auto-configuration provides a `CommandRegistration.BuilderSupplier` bean if the application has not defined a bean of the same type. You can inject the supplier into command factory methods:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class OrderCommandsConfiguration {

    @Bean
    CommandRegistration orderListCommand(
            CommandRegistration.BuilderSupplier builderSupplier) {
        return builderSupplier.get()
                .command("order list")
                .description("List orders.")
                .withTarget()
                    .function(context -> "Order list.")
                    .and()
                .build();
    }

    @Bean
    CommandRegistration orderCountCommand(
            CommandRegistration.BuilderSupplier builderSupplier) {
        return builderSupplier.get()
                .command("order count")
                .description("Count orders.")
                .withTarget()
                    .function(context -> "There are 0 orders in this example.")
                    .and()
                .build();
    }
}
```

Both beans inject the same supplier. Each method calls `get()` once to receive its own builder, then declares its corresponding command. Do not store a builder in a shared field and call `build()` multiple times; a builder is stateful and is meant for constructing one specific registration.

### Why Does the Supplier Return a Fresh Builder?

Suppose an application has two commands:

```text
order list
order count
```

If the same mutable builder were reused, the `command("order list")` configuration could still be present when starting to declare `order count`. This creates a risk of a command accidentally inheriting the previous command's name, options, target, or metadata. Spring Shell's default supplier solves this by returning a fresh builder on every `get()` call.

You can picture it as:

```text
builderSupplier.get() -> builder A -> order list -> build()
builderSupplier.get() -> builder B -> order count -> build()
```

The supplier is shared; the builder is not shared. This design gives each command an independent configuration lifecycle.

## 4. Centralizing Builder Customization with CommandRegistrationCustomizer

If all commands need the same convention, define a `CommandRegistrationCustomizer` bean. The callback receives the builder provided by the supplier and modifies shared properties.

For example, suppose an application wants to place commands into the `Application Commands` group and normalize long option names to lowercase with hyphens:

```java
import java.util.Locale;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.boot.CommandRegistrationCustomizer;

@Configuration
public class SharedCommandBuilderConfiguration {

    @Bean
    CommandRegistrationCustomizer sharedCommandDefaults() {
        return builder -> {
            builder.group("Application Commands");
            builder.defaultOptionNameModifier(name ->
                    name.toLowerCase(Locale.ROOT).replace('_', '-'));
        };
    }
}
```

A customizer neither creates a command nor calls `build()`. It only mutates the builder. When a bean method calls `builderSupplier.get()`, the builder passes through the supplier's customizer mechanism before the command's own configuration is chained onto it.

`group()` sets the display group for the command. `defaultOptionNameModifier()` provides a function to transform long option names, useful when a project wants consistent option naming across the entire CLI. For example, `page_size` can be normalized to `page-size`.

### Separating Shared and Command-Specific Configuration

Customizers should hold truly shared conventions. Command names, specific descriptions, individual options, targets, and availability conditions should still be declared on the command bean:

```java
@Bean
CommandRegistration orderListCommand(
        CommandRegistration.BuilderSupplier builderSupplier) {
    return builderSupplier.get()
            .command("order list")
            .description("List orders with a limit.")
            .withOption()
                .longNames("limit")
                .type(Integer.class)
                .defaultValue("20")
                .and()
            .withTarget()
                .function(context -> "Limit: " + context.getOptionValue("limit"))
                .and()
            .build();
}
```

In this example, the command group and option-name normalization rule come from the customizer. The `order list` name, description, `limit` option, default value, and target belong to this specific command. When another command also uses `limit`, it gets the same normalization policy without rewriting the conversion function.

If a customizer sets a property that the command later sets again, the final value depends on the order of operations on the builder. Clearly distinguish shared defaults from command-specific settings allowed to override them. Avoid having multiple customizers modify the same property with conflicting rules.

## 5. Where Are Customizers Applied During Command Creation?

In the default setup, auto-configuration creates `BuilderSupplier` with a list of `CommandRegistrationCustomizer` beans. When `get()` creates a builder, the customizers are used to configure that builder. Afterwards, application code appends the command's details and calls `build()`.

```mermaid
sequenceDiagram
    participant Spring as Spring Application Context
    participant Supplier as BuilderSupplier
    participant Customizer as Customizer beans
    participant Config as Command @Bean method
    Spring->>Supplier: Inject supplier
    Spring->>Customizer: Discover customizer beans
    Config->>Supplier: get()
    Supplier->>Supplier: Create new builder
    Supplier->>Customizer: Apply shared customization
    Supplier-->>Config: Return configured builder
    Config->>Config: Add command-specific settings
    Config->>Config: build()
    Config-->>Spring: CommandRegistration bean
```

Following this sequence makes troubleshooting easier:

1. No builder supplier available: check auto-configuration and bean creation conditions.
2. Customizer does not run: check whether the customizer bean is component-scanned or imported via configuration, and verify it implements the right interface.
3. Shared configuration is present but altered: check builder calls after `get()` and other customizers.
4. Registration does not appear: check that the `@Bean` method returns `CommandRegistration` and the bean is created in the application context.

## 6. When Should You Define a Custom BuilderSupplier?

In most applications, keep the default supplier and add `CommandRegistrationCustomizer` beans. This requires the least code to establish shared configuration.

Spring Shell uses conditional auto-configuration: if the application defines its own `CommandRegistration.BuilderSupplier` bean, the default configuration backs off and does not create a default supplier. That allows changing how builders are allocated, but it also means the application assumes responsibility for the custom supplier's behavior.

Simple example of a custom supplier:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class CustomBuilderSupplierConfiguration {

    @Bean
    CommandRegistration.BuilderSupplier customBuilderSupplier() {
        return CommandRegistration::builder;
    }
}
```

This supplier always calls `CommandRegistration.builder()` to create a new builder. However, it does not automatically inherit the customizer mechanism that default auto-configuration wires into the supplier. If you replace the supplier just to set a group or rename options, you have chosen too broad an extension point and may unintentionally bypass existing shared configuration.

Only replace the supplier when you need deep control over builder allocation or want to integrate a custom builder factory mechanism. If you still want existing customizers applied, the custom supplier must actively collect and invoke them on each new builder. Maintain the rule that every `get()` returns an independent builder.

The example below illustrates how to preserve the customizer chain when replacing the supplier is genuinely necessary. `ObjectProvider.orderedStream()` retrieves customizer beans in Spring's sorted order; each `get()` creates a new builder and applies each callback:

```java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.boot.CommandRegistrationCustomizer;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class CustomBuilderSupplierConfiguration {

    @Bean
    CommandRegistration.BuilderSupplier customBuilderSupplier(
            ObjectProvider<CommandRegistrationCustomizer> customizers) {
        return () -> {
            CommandRegistration.Builder builder = CommandRegistration.builder();
            customizers.orderedStream()
                    .forEach(customizer -> customizer.customize(builder));
            return builder;
        };
    }
}
```

This is an advanced extension example; if you do not need to replace the allocation mechanism, use the default supplier. When multiple customizers modify the same property, you can use `@Order`/`Ordered` to specify ordering and verify the final configured result.

## 7. BuilderSupplier Does Not Replace CommandRegistrationCustomizer

The two extension points solve different problems:

| Need | What to Use |
|---|---|
| Every command needs the same group or option naming rule | `CommandRegistrationCustomizer` |
| Every command needs a fresh builder via the same mechanism | Default `CommandRegistration.BuilderSupplier` |
| Need to completely replace how builders are created | Custom `BuilderSupplier` bean |
| Only one command needs specific options, target, or availability | Configure the builder in that command's `CommandRegistration` bean |
| Commands are declared with annotations | Corresponding annotation model; no need to create `CommandRegistration` builders per method |

Do not define a custom supplier just to call `CommandRegistration.builder()` inside each bean. Injecting the supplier routes the application through Spring Shell's shared configuration. If you intentionally replace the supplier, verify the default behaviors previously provided by auto-configuration.

## 8. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cannot inject `BuilderSupplier` | Wrong version, missing auto-configuration, or overridden bean configuration | Check the Spring Shell 3.x dependency and auto-configuration conditions. |
| Customizer has no effect on commands | Commands created via static builder or a custom supplier does not invoke customizers | Use the supplier injected from context or invoke customizers inside the custom supplier. |
| Two commands mix up names or options | Reusing a mutable builder | Call `get()` for each command and never store a builder for reuse. |
| A shared property gets overwritten | Command resets the property after the supplier returns the builder, or another customizer modifies the same property | Clarify configuration order and assign one source of truth per rule. |
| Help options or option naming differ from defaults | Custom supplier suppresses the default supplier with default customizers | Check required `CommandRegistrationCustomizer` beans and help option settings. |
| Command does not appear in `help` | Registration bean not created or command catalog did not receive the bean | Check `@Bean`, configuration conditions, and the command catalog. |

## 9. Checklist for Designing Shared Builder Configuration

- Use Spring Shell 3.x and import from `org.springframework.shell.command` and `org.springframework.shell.boot`.
- Inject `CommandRegistration.BuilderSupplier` into each programmatic command factory method.
- Call `get()` exactly once per command registration.
- Put shared conventions in `CommandRegistrationCustomizer`.
- Keep command-specific names, descriptions, options, targets, and availability in the command bean.
- Never store or reuse a mutable builder across multiple commands.
- Replace the supplier only when you genuinely need to change the builder allocation mechanism.
- If replacing the supplier, verify default customizers such as help options and option-name modifiers.
- Check the command list with `help` and detailed help for each command after application startup.

## 10. Practice Exercise

Create two programmatic commands `customer list` and `customer count` with the following requirements:

1. Both commands are created using `CommandRegistration.BuilderSupplier` injected from the Spring context.
2. Write a `CommandRegistrationCustomizer` to set a shared group `Customers`.
3. Configure a rule normalizing long options to lowercase and hyphens.
4. `customer list` declares a `page_size` option with default value `20`; after normalization, users invoke it with `--page-size`. The target returns a string describing the limit.
5. `customer count` has a target returning a mock customer count.
6. Verify that each `get()` call produces an independent builder by confirming the two commands have separate names, targets, and options.
7. Run `help` and verify both commands appear in the expected group.
8. Temporarily replace the default supplier with a custom supplier, observe which default customizers stop applying, and then restore the standard setup.

When finished, explain why the supplier is shared while the builder must be fresh for each command, and why a customizer is the right place for shared policies.

## References

- [Spring Shell 3.3 – Programmatic Registration](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/programmatic.html): registering `CommandRegistration`, using `BuilderSupplier` and `CommandRegistrationCustomizer`.
- [Spring Shell 3.3 – CommandRegistration.Builder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandRegistration.Builder.html): builder configuration methods.
- [Spring Shell 3.3 – CommandCatalogAutoConfiguration API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/CommandCatalogAutoConfiguration.html): auto-configuration of the supplier and default customizers.
- [Spring Shell 3.1 – CommandRegistrationCustomizer API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/boot/CommandRegistrationCustomizer.html): callback for customizing `CommandRegistration.Builder`.
- [Spring Shell 4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): command registration model changes when upgrading to 4.x.
