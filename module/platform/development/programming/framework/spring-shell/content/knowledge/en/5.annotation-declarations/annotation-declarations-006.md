# The `@Command` Annotation on Spring Bean Methods in 4.x

In Spring Shell 4.x, a command can be declared directly on a Java method using the `@Command` annotation. That method must belong to a Spring-managed object, such as a bean annotated with `@Component` or `@Service`. Spring Shell reads metadata from the method and its parameters to register the command, convert input into Java types, and invoke the method when a user executes the command.

This declaration style keeps the command name, description, help text, and input contract close to the handler logic. Teams can group related commands into a single Spring bean, inject application services via constructor injection, and keep command methods focused on accepting input, calling business logic, and returning terminal-appropriate results.

## `@Command` Marks Methods

In Spring Shell 4.x, `@Command` has method-level target scope (`METHOD`). The class declaring the method must be a Spring bean. A minimal example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "greet", description = "Send a greeting")
    public String greet() {
        return "Hello from Spring Shell!";
    }
}
```

Once the command is registered, users can invoke it:

```text
greet
```

Because the method returns a `String`, Spring Shell writes the return value to the shell output. If `name` is omitted, the method name is used as the command name. Even so, for long-lived commands, declaring `name` explicitly prevents accidental CLI name changes when refactoring Java method names.

`@Command` is not an annotation for marking a command-container class. Do not place `@Command` on a class to create a prefix or command group as seen in some older examples. In 4.x, this annotation applies only to methods; grouping and prefixes have their own dedicated declaration mechanism.

## Registering Commands in the Spring ApplicationContext

Annotations can only be discovered when the containing class is a bean processed by the application's command registration mechanism. In Spring Boot applications using Spring Shell 4.x, auto-configuration enables command scanning. A `@Component` class within normal component-scan scope is discovered without needing `@EnableCommand`.

Example package structure:

```text
com.example.cli
  SpringShellApplication.java
  customer
    CustomerCommands.java
  greeting
    GreetingCommands.java
```

Startup class:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SpringShellApplication {

    public static void main(String[] args) {
        SpringApplication.run(SpringShellApplication.class, args);
    }
}
```

`@SpringBootApplication` performs component scanning from the startup class's package down into subpackages. Therefore, `CustomerCommands` and `GreetingCommands` must lie within the scan scope or be explicitly included via appropriate component scan configuration. If a command package is excluded by `excludeFilters` or falls outside the scan scope, the bean will not be created and its commands will not be registered.

When using Spring Framework without Spring Boot, enable command discovery with `@EnableCommand` on a configuration class and specify the classes containing `@Command` methods:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration
@EnableCommand({CustomerCommands.class, GreetingCommands.class})
public class ShellConfiguration {
}
```

`@EnableCommand` accepts a list of candidate command classes. How `ApplicationContext` and `ShellRunner` are initialized in a non-Boot application must also be configured to match the application's execution model. Do not blindly add `@EnableCommand` to a Spring Boot 4.x application that already relies on auto-configuration.

When upgrading to Spring Shell 4, align the underlying platform: Spring Shell 4 is built on Spring Framework 7 and supports Spring Boot 4 and up. The `spring-shell-core` module no longer pulls in Spring Boot as a default dependency; Boot applications need `spring-shell-core-autoconfigure` or the appropriate Spring Shell starter. Having the right annotations in source code is not enough if the command registration or auto-configuration dependency is missing from the classpath.

## Declaring Name, Description, and Help

`@Command` provides attributes to describe a command and control how it appears in the shell:

| Attribute | Meaning | Example |
| --- | --- | --- |
| `name` | Command name; can be a multi-word string or component array | `name = "customer show"` |
| `description` | Short description shown in the help listing | `description = "View customer details"` |
| `value` | Alias for `description` | `@Command("View customer")` |
| `alias` | Alternative invocation names for the command | `alias = {"customer get", "cust show"}` |
| `group` | Group name used to categorize commands in help | `group = "Customer Management"` |
| `help` | Detailed help text and usage examples | `help = "Usage: customer show CUS-123456"` |
| `hidden` | Hides the command from standard help listings | `hidden = true` |
| `availabilityProvider` | Bean name providing availability status | `availabilityProvider = "customerAvailability"` |
| `completionProvider` | Bean name providing completion proposals | `completionProvider = "customerCompletion"` |
| `exitStatusExceptionMapper` | Bean name mapping exceptions to exit codes | `exitStatusExceptionMapper = "commandErrorMapper"` |

Example:

```java
@Command(
        name = "customer list",
        description = "List customers",
        alias = {"customers", "cust list"},
        group = "Customer Management",
        help = "List customers. Example: customer list")
public String list() {
    return customerService.listSummary();
}
```

A command name can be written as a multi-word string, such as `customer list`, or as an array like `name = {"customer", "list"}`. Elements are split and normalized into the words of the command name. `description` fits a short summary sentence in the help listing; `help` is for more detailed content, potentially showing invocation syntax and examples.

Use aliases only when genuinely needed to support short names or backward compatibility for existing users. Each alias should be intuitive and avoid colliding with other commands. Hidden commands can still be invoked if a user knows the name; `hidden` primarily controls visibility in help output.

## Receiving Options and Arguments on Method Parameters

In Spring Shell 4.x, method parameters are described using dedicated annotations:

- `@Option` is used for named values, typically written after `--` or `-`.
- `@Argument` is used for positional values, received in order on the command line.
- `@Arguments` is used to collect multiple arguments into an array or collection.

`@Option` can declare `shortName`, `longName`, `description`, `required`, and `defaultValue`. `required` defaults to `false`; if an option must be supplied, set `required = true`. `@Argument` requires `index` to specify position and may include `description` or `defaultValue`.

Example command for viewing a customer:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(
            name = "customer show",
            description = "Display customer details",
            group = "Customer Management",
            help = "Usage: customer show CUS-123456 [--details true]")
    public String show(
            @Argument(index = 0, description = "Customer code") String code,
            @Option(shortName = 'd', longName = "details",
                    description = "Display detailed information",
                    defaultValue = "false") boolean details) {

        return customerService.describe(code, details);
    }
}
```

Corresponding invocations:

```text
customer show CUS-123456
customer show CUS-123456 --details true
customer show CUS-123456 -d true
```

`@Argument(index = 0)` indicates the first positional argument; argument indices are zero-based. `@Option` explicitly names an option and can declare a short name, description, and default value. In Spring Shell 4.x, each option has at most one short name and one long name.

Note on option parsing: whenever an option is passed, Spring Shell 4.x always expects an option value, even for boolean options. Therefore, pass `--details true` or `--details false`; bare `--details` is not the default boolean flag syntax of the 4.x parser. If the option is omitted, the example above uses the default value `false`.

Spring Shell 4.x also integrates Bean Validation for command parameters. When the application has an appropriate validation provider, constraints such as `@NotBlank`, `@Size`, `@Min`, or `@Max` placed on parameters are checked before the command method executes. Confirm that the validation dependency is present in the application; constraint annotations alone do not substitute for configuring a provider.

### When to Use Arguments vs. When to Use Options?

Arguments suit concise positional data, usually the primary identifier of the operation, such as the customer code in `customer show CUS-123456`. Options suit named inputs that can appear in any order or carry default values, such as `--details true`, `--sort createdAt`, or `--limit 20`.

For commands with many parameters, prefer named options so users do not have to memorize the order of numerous values. Reserve arguments for positions that feel genuinely natural and obvious.

### Collecting Multiple Arguments with `@Arguments`

When a command needs to accept a variable number of arguments, `@Arguments` can gather the remaining tokens into an array or collection:

```java
@Command(name = "label add", description = "Add labels to an item")
public String addLabels(
        @Argument(index = 0, description = "Item code") String code,
        @Arguments List<String> labels) {

    return labelService.add(code, labels);
}
```

Users can invoke `label add ITEM-42 urgent review`. All remaining arguments are collected into `labels`. The parameter type must be an array or collection. Starting in Spring Shell 4.0.2, `@Arguments` provides an `arity` attribute to constrain the number of collected arguments; if you need this attribute, verify your project's minimum version.

## Grouping Commands with `@CommandGroup`

In Spring Shell 4.x, `@Command` is no longer placed on classes to define groups and prefixes. Starting from version 4.0.2, you can place `@CommandGroup` on a class to supply a prefix and shared group metadata:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
        prefix = "customer",
        name = "Customer Management",
        description = "Customer management operations")
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(name = "list", description = "List customers")
    public String list() {
        return customerService.listSummary();
    }

    @Command(name = "show", description = "View customer details")
    public String show(@Argument(index = 0) String code) {
        return customerService.describe(code, false);
    }
}
```

With the `customer` prefix, commands in the group are named `customer list` and `customer show`. `@CommandGroup` is also a Spring component stereotype, so the class is discovered as a bean when component scanning covers that package. If your project uses 4.0.0 or 4.0.1 before `@CommandGroup` existed, declare the full name in `@Command(name = "customer list")` and use the `group` attribute to categorize commands in help.

Do not confuse `group` on `@Command` with `prefix` on `@CommandGroup`: `group` categorizes commands in help, whereas `prefix` prepends a leading segment to command names.

## Return Values and `CommandContext`

For simple commands, a method can return a `String` or any value the shell can render. When a method returns a value, Spring Shell prints it to the shell output. This approach is concise and easy to test:

```java
@Command(name = "system status", description = "Display system status")
public String status() {
    return statusService.summary();
}
```

When you need to write multiple lines or access the current session's reader/writer, the method can accept `CommandContext`:

```java
import java.io.PrintWriter;
import org.springframework.shell.core.command.CommandContext;

@Command(name = "system diagnostics", description = "Display system diagnostics")
public void diagnostics(CommandContext context) {
    PrintWriter writer = context.outputWriter();
    writer.println("Checking services...");
    writer.println(statusService.detailedReport());
    writer.flush();
}
```

`CommandContext` provides details about the current command invocation, including the output writer, input reader, and parsed data. Only use it when a command needs direct I/O stream access or contextual metadata; ordinary commands should take explicit domain parameters and return results.

## Separating Command Methods from Business Logic

A class containing `@Command` acts as an adapter for the terminal. It should handle receiving options and arguments, invoking services, and formatting the result. Rules such as pricing calculation, authorization checks, state updates, inventory checks, and repository access belong in application services or the domain model.

Using constructor injection in `CustomerCommands` lets the command invoke `CustomerService` without instantiating the service via `new`. This lets Spring manage dependencies, configure transactions, and swap implementations during testing.

If multiple commands share the same rule, place that rule in a shared service. Do not duplicate logic across `@Command` methods; if a REST API or background job is added later, those adapters will also need the exact same rule.

## Testing Annotation-Declared Commands

Test both command discovery and invocation behavior. A unit test on the service alone does not prove that annotations were scanned or options bound properly.

Key areas to verify:

| Area | What to Check |
| --- | --- |
| Bean discovery | Is the `@Command` class present in the Spring `ApplicationContext`? |
| Command registration | Are command names and aliases registered exactly once? |
| Metadata | Are `description`, `help`, `group`, and `hidden` set as declared? |
| Argument | Are positional values bound by the correct index? |
| Option | Do short names, long names, defaults, and data types work properly? |
| Delegation | Does the command invoke the expected application service with the expected parameters? |
| Output | Is the return value or writer output accurate? |
| Failure | Are invalid inputs, unavailable commands, or exceptions handled appropriately? |

With Spring Boot, integration tests can spin up the application context and inspect the command registry. For non-Boot applications, also test the `@EnableCommand` configuration. When testing boolean options, explicitly pass `true` or `false` per Spring Shell 4.x syntax.

## Common Errors

| Error | Cause | Fix |
| --- | --- | --- |
| Placing `@Command` on a class | In 4.x, `@Command` only applies to methods | Place it on individual methods; use `@CommandGroup` for group prefixes starting in 4.0.2 |
| Command class is not discovered | Not a Spring bean or outside component scan scope | Add an appropriate stereotype and check scan boundaries |
| Using `@ShellComponent` or `@ShellMethod` in 4.x | Legacy annotations have been removed | Use `@Component`, `@Command`, `@Option`, and `@Argument` |
| Using `command` attribute instead of `name` | The 4.x API renamed the attribute | Use `@Command(name = "...")` |
| Adding `@CommandScan` from older examples | This mechanism was removed in 4.x | Use Boot auto-configuration or `@EnableCommand` outside Boot |
| Passing a boolean option without a value | The 4.x parser expects a value for every option | Pass `--flag true` or `--flag false` |
| Using too many positional arguments | Hard for users to remember argument order | Convert optional parameters to `@Option` |
| Putting business logic directly in command methods | Hard to reuse and test | Inject application services and delegate to use cases |

## Workflow for Adding a New Command

1. Identify the Spring bean or command group that will own the new method.
2. Annotate the method with `@Command` and configure `name`, `description`, `group`, or `help` as needed.
3. Use `@Argument`, `@Option`, or `@Arguments` to describe inputs and pick appropriate Java types.
4. Inject application services via the constructor; keep the command method acting as an adapter.
5. Confirm bean discovery: use auto-configuration in Spring Boot or `@EnableCommand` outside Boot.
6. Test command names, metadata, parameter binding, output, and input errors.

Declaring `@Command` on Spring bean methods establishes a clean boundary between the terminal interface and application execution. When command names, metadata, and parameters are described explicitly, Spring Shell registers commands consistently while your team can evolve help, autocompletion, testing, and business logic independently.

## References

- [Command Registration – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Command Syntax – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [API `@Command` – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [API `@CommandGroup` – Spring Shell 4.x](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell 4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
