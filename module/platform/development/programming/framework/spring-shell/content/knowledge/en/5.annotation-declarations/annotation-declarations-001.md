# Legacy 3.x Declarations with @ShellComponent, @ShellMethod, and @ShellOption

Spring Shell 3.x includes an older command declaration model referred to in the documentation as the *legacy annotation model*. This model uses three familiar annotations: `@ShellComponent` to mark a class containing commands, `@ShellMethod` to turn a method into a command, and `@ShellOption` to describe how a parameter receives data from the command line.

This model is useful when reading, maintaining, or upgrading a Spring Shell 3.x application that uses the traditional annotations. In Spring Shell 3.1, the documentation clearly distinguishes the legacy annotation model from the new annotation model based on `@Command`; this section focuses on the legacy model and how to use its three primary annotations properly. Examples use the Spring Shell 3.1.3, Spring Boot 3.1.x, Spring Framework 6, and JDK 17 APIs. Always check your project's actual patch version before copying code.

## 1. Roles of the Three Annotations

| Annotation | Where it is placed | Role |
|---|---|---|
| `@ShellComponent` | On a class | Marks a bean that can contain command methods for Spring Shell to inspect |
| `@ShellMethod` | On a method | Registers the method as a command, declaring its description, name, aliases, and group |
| `@ShellOption` | On a method parameter | Declares option names, short aliases, default values, token arity, and completion suggestion sources |

The registration flow works in sequence: Spring creates a bean from the `@ShellComponent` class; Spring Shell discovers `@ShellMethod` methods on that bean; then `@ShellOption` metadata is used to build parsing and conversion rules for parameters. When a user runs a command, Spring Shell parses the command line, converts values to Java types, runs validation, and then invokes the corresponding method.

## 2. Preparing Dependencies and Packages

The examples below use Spring Shell 3.1.3 as a reference baseline. The project uses Spring Boot 3.1.x and JDK 17. You can declare the starter alongside the BOM so that all Spring Shell artifacts use the same version.

**Maven**

```xml
<properties>
    <spring-shell.version>3.1.3</spring-shell.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.shell</groupId>
            <artifactId>spring-shell-dependencies</artifactId>
            <version>${spring-shell.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`spring-shell-starter` provides Spring Shell integration for Spring Boot applications. `spring-boot-starter-validation` adds a Bean Validation implementation so constraints such as `@NotBlank` and `@Min` are enforced. If the application does not use validation annotations, the validation dependency may not be needed.

The legacy annotations reside in the `org.springframework.shell.standard` package:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;
```

`Availability` belongs to the `org.springframework.shell` package. When option value completion is needed, `ValueProvider` and `CompletionContext` also belong to the Spring Shell 3.x API; concrete examples appear in the autocompletion section.

## 3. Marking a Command Class with @ShellComponent

`@ShellComponent` marks a class that can contain command methods. It is a stereotype annotation meta-annotated with `@Component`, so the class is also a Spring bean and participates in standard component scanning.

```java
package com.example.inventory.shell;

import org.springframework.shell.standard.ShellComponent;

@ShellComponent
public class InventoryCommands {
    // @ShellMethod methods are declared here.
}
```

Spring Shell uses `@ShellComponent` to narrow down which beans are inspected when discovering commands. The class must reside within a package scanned by Spring Boot component scanning, or be registered through appropriate Spring configuration. Simply adding the annotation to a class outside the scan scope may prevent the bean from being created, and its commands will not appear.

The `value` attribute of `@ShellComponent` sets the Spring bean name. It is not the command name. The command name is defined on the method using `@ShellMethod`.

You do not need to add `@Component` on the same class just to make it a bean, because `@ShellComponent` already includes that stereotype role.

## 4. Registering Methods with @ShellMethod

A method becomes a command when it is inside a `@ShellComponent` class and annotated with `@ShellMethod`.

```java
@ShellComponent
public class GreetingCommands {

    @ShellMethod("Display a greeting.")
    public String sayHello() {
        return "Hello from Spring Shell!";
    }
}
```

If `key` is omitted, Spring Shell infers the command name from the method name. CamelCase names are converted to kebab-case: `sayHello()` becomes `say-hello`. Users can invoke it as:

```text
shell:>say-hello
Hello from Spring Shell!
```

### 4.1. Declaring Command Names and Aliases

The `key` attribute lets you explicitly specify a command name independent of the method name. You can declare multiple keys to create aliases for the same action.

```java
@ShellMethod(
    value = "Look up inventory by product code.",
    key = { "stock show", "stock detail" }
)
public String showStock() {
    return "Inventory details";
}
```

Both invocations below execute the same method:

```text
shell:>stock show
Inventory details

shell:>stock detail
Inventory details
```

`key` can contain multiple words, allowing commands to be structured as `stock show`, `stock adjust`, or `user create`. Keep a consistent naming convention across the application so commands are predictable for users.

### 4.2. Writing Command Descriptions

The `value` attribute of `@ShellMethod` is a short description of what the command does. This text is displayed in the built-in help. Write one or two sentences, starting with an uppercase letter and ending with a period.

```java
@ShellMethod(
    value = "Create a new product record.",
    key = "product create"
)
public String createProduct() {
    return "Product created.";
}
```

`value` is the description, while `key` is the name used to invoke the command. Do not confuse these two attributes.

### 4.3. Grouping Commands

When an application has many commands, you can organize them into groups to make `help` output easier to read. By default, Spring Shell derives the group from the command class name. You can override the group using the `group` attribute on `@ShellMethod`, or by placing `@ShellCommandGroup` on the class or package.

```java
import org.springframework.shell.standard.ShellCommandGroup;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
@ShellCommandGroup("Inventory Management")
public class InventoryCommands {

    @ShellMethod(value = "Look up inventory.", key = "stock show")
    public String showStock() {
        return "Current stock";
    }

    @ShellMethod(
        value = "Adjust inventory quantity.",
        key = "stock adjust",
        group = "Stock Operations"
    )
    public String adjustStock() {
        return "Stock adjusted";
    }
}
```

Grouping only affects how the help list is organized. `group` does not create a prefix for the command name and does not change how input is parsed.

## 5. Parameter Mapping and @ShellOption

In the legacy annotation model, command method parameters are automatically mapped to options by parameter name. For example:

```java
@ShellMethod("Find a product by code.")
public String findProduct(String sku) {
    return "Product: " + sku;
}
```

The `sku` parameter can be passed as the `--sku` option:

```text
shell:>find-product --sku SKU-123
Product: SKU-123
```

When you want to rename an option or declare aliases, place `@ShellOption` directly on the parameter.

```java
@ShellMethod(value = "Find a product by code.", key = "product find")
public String findProduct(
        @ShellOption(value = "--sku") String productCode) {
    return "Product: " + productCode;
}
```

Even though the Java variable name is `productCode`, the user passes `--sku`. If the value in `@ShellOption` does not have a `-` or `--` prefix, the prefix is taken from the `prefix` attribute of `@ShellMethod`.

### 5.1. Long Options and Short Aliases

You can declare multiple names for the same parameter. A common pattern is a readable long name paired with a POSIX-style short alias.

```java
@ShellMethod(value = "Display product information.", key = "product show")
public String showProduct(
        @ShellOption(value = { "--sku", "-s" }) String sku) {
    return "Product: " + sku;
}
```

The following two commands are equivalent:

```text
shell:>product show --sku SKU-123
shell:>product show -s SKU-123
```

For boolean flags, `boolean` or `Boolean` types are commonly used to represent on/off state. Choose the type and default value deliberately so you can distinguish between a user omitting the option and explicitly passing `true` or `false`.

### 5.2. Required vs. Optional Values

An option without a declared default value is typically treated as required. If you want to allow users to omit the option, you can use the `ShellOption.NULL` constant as `defaultValue`.

```java
@ShellMethod(value = "Search products.", key = "product search")
public String search(
        @ShellOption(value = "--keyword") String keyword,
        @ShellOption(value = "--category", defaultValue = ShellOption.NULL)
        String category) {
    return "Keyword=" + keyword + ", category=" + category;
}
```

In this example, `--keyword` is required, whereas `--category` can be omitted. If omitted, `category` receives `null`.

### 5.3. Setting Default Values

If an option has a default value, the user can omit it from the command. Default values are declared as strings, and Spring Shell converts them to the target parameter type.

```java
@ShellMethod(value = "List products.", key = "product list")
public String listProducts(
        @ShellOption(value = "--limit", defaultValue = "20") int limit,
        @ShellOption(value = "--sort", defaultValue = "name") String sort) {
    return "limit=" + limit + ", sort=" + sort;
}
```

When running `product list`, the method receives `limit = 20` and `sort = "name"`. Users can override them with `product list --limit 50 --sort createdAt`.

Default values should be valid for the Java type and business rules. Avoid using a default string that could trigger unintended data writes or deletions.

### 5.4. Option Token Count (Arity)

The `arity` attribute of `@ShellOption` controls how many tokens the parser consumes for an option. This is useful when an option accepts an array or a value spanning multiple tokens.

```java
@ShellMethod(value = "Record multiple tags.", key = "product tag")
public String addTags(
        @ShellOption(value = "--tags", arity = 2) String[] tags) {
    return "Tags: " + String.join(", ", tags);
}
```

The example above requires two values for `--tags`:

```text
shell:>product tag --tags new sale
Tags: new, sale
```

The legacy annotation model has limitations around arity configuration compared to the new annotation model and `CommandRegistration`; the 3.1.3 documentation explicitly notes that the legacy model does not support declaring a lower bound for arity. If you need complex input count rules, consider the new registration model instead of forcing every case into `@ShellOption`.

## 6. Type Conversion and Validation

User input starts as text. Spring Shell uses Spring's type conversion mechanism to bind values to Java parameters. Common types include `String`, integers, floating-point numbers, booleans, enums, and arrays of supported types.

```java
public enum StockStatus {
    AVAILABLE,
    OUT_OF_STOCK,
    DISCONTINUED
}

@ShellMethod(value = "Filter products by status.", key = "product by-status")
public String findByStatus(
        @ShellOption(value = "--status") StockStatus status,
        @ShellOption(value = "--min-stock", defaultValue = "0") int minStock) {
    return "status=" + status + ", minStock=" + minStock;
}
```

Users can enter:

```text
shell:>product by-status --status AVAILABLE --min-stock 5
```

For enums, the input value must match an enum constant; Spring Shell 3.1.x supports case-insensitive conversion under the default configuration described in the documentation. If a value cannot be converted, the command is not invoked and the shell returns a parsing/conversion error.

### 6.1. Validation with Bean Validation

Type conversion only checks whether the text can be converted into the target Java type. It does not replace business rule checks. You can place Bean Validation annotations on parameters or methods to validate inputs before the method body runs.

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class StockCommands {

    @ShellMethod(value = "Adjust inventory.", key = "stock adjust")
    public String adjust(
            @ShellOption(value = "--sku") @NotBlank String sku,
            @ShellOption(value = "--quantity") @Min(1) int quantity) {
        return "Received request to adjust " + quantity + " units for " + sku;
    }
}
```

With `@NotBlank`, the product code cannot be empty or whitespace-only. With `@Min(1)`, the quantity must be at least one. If the user passes `--quantity 0`, Spring Shell displays a constraint violation message and does not call the command method.

Critical business domain constraints should still be validated inside your service or use case layer. Parameter validation gives fast feedback and clear error messages; it does not replace checking actual stock levels, access permissions, or data consistency.

## 7. Controlling Command Availability

A command may be registered yet only make sense when the application is in a particular state. For instance, a report download command might only be available after connecting to a server. The legacy model supports this check via a method returning `Availability`.

If you name the method using the `<commandMethodName>Availability` convention, Spring Shell discovers it automatically. Alternatively, you can use `@ShellMethodAvailability` to specify the availability method name explicitly.

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;

@ShellComponent
public class RemoteCommands {

    private boolean connected;

    @ShellMethod(value = "Connect to the remote server.", key = "remote connect")
    public String connect() {
        connected = true;
        return "Connected.";
    }

    @ShellMethod(value = "Download data from the server.", key = "remote download")
    @ShellMethodAvailability("downloadAvailability")
    public String download() {
        return "Data downloaded.";
    }

    public Availability downloadAvailability() {
        return connected
                ? Availability.available()
                : Availability.unavailable("you are not connected to the server");
    }
}
```

Before running `remote connect`, the `remote download` command exists but is not yet available. Spring Shell displays the reason when the user attempts to invoke it. Following the framework's guidelines, the reason text should read naturally after the word "because", without a leading capital letter or trailing period.

You can place `@ShellMethodAvailability` on an availability check method to govern multiple commands at once. If you omit specifying a check method name on a command, the `<method>Availability` naming convention is a simple approach for individual commands.

## 8. Autocompletion with ValueProvider

In an interactive shell session, users can press Tab to receive suggestions for option names or option values. In the legacy annotation model, you can provide value suggestions by implementing `ValueProvider` and referencing that class in `@ShellOption`.

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import org.springframework.shell.CompletionContext;
import org.springframework.shell.CompletionProposal;
import org.springframework.shell.standard.ValueProvider;
import org.springframework.stereotype.Component;

@Component
public class WarehouseValueProvider implements ValueProvider {

    @Override
    public List<CompletionProposal> complete(CompletionContext context) {
        return Stream.of("HN", "HCM", "DN")
                .map(CompletionProposal::new)
                .collect(Collectors.toList());
    }
}
```

Declare the provider on the command parameter:

```java
@ShellComponent
public class WarehouseCommands {

    @ShellMethod(value = "Look up warehouse.", key = "warehouse show")
    public String show(
            @ShellOption(value = "--code", valueProvider = WarehouseValueProvider.class)
            String warehouseCode) {
        return "Warehouse: " + warehouseCode;
    }
}
```

The `ValueProvider` must be registered as a Spring bean. When the user starts typing a value for `--code` and presses Tab, the provider returns a list of `CompletionProposal` instances for the shell to display. You can replace the static list with a service query for warehouses, though completion should stay fast so terminal interaction does not lag.

Interactive shell completion and OS command-line completion are two different contexts. `ValueProvider` supplies value suggestions inside the running shell; external OS command-line completion requires integrating with the operating system shell through the corresponding mechanism.

## 9. Complete Example: Inventory Management Commands

The following example combines `@ShellComponent`, `@ShellMethod`, `@ShellOption`, command groups, aliases, default values, validation, and availability state. The method bodies illustrate receiving parameters and returning responses; in a real application, call a business service to read or update data.

```java
package com.example.inventory.shell;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellCommandGroup;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
@ShellCommandGroup("Inventory Management")
public class InventoryCommands {

    private boolean inventoryReady = true;

    @ShellMethod(
        value = "Look up inventory by product code.",
        key = { "stock show", "stock detail" }
    )
    public String show(
            @ShellOption(value = "--sku") @NotBlank String sku,
            @ShellOption(value = { "--warehouse", "-w" }, defaultValue = "HN")
            String warehouse) {
        return "SKU=" + sku + ", warehouse=" + warehouse;
    }

    @ShellMethod(
        value = "Adjust inventory quantity.",
        key = "stock adjust"
    )
    @ShellMethodAvailability("adjustAvailability")
    public String adjust(
            @ShellOption(value = "--sku") @NotBlank String sku,
            @ShellOption(value = { "--quantity", "-q" }) @Min(1) int quantity,
            @ShellOption(value = "--reason", defaultValue = "Manual adjustment")
            String reason,
            @ShellOption(value = "--dry-run", defaultValue = "false") boolean dryRun) {

        if (dryRun) {
            return "Simulated adjustment of " + quantity + " for " + sku
                    + "; reason: " + reason;
        }

        // Replace this illustration with an InventoryService call in a real application.
        return "Recorded adjustment of " + quantity + " for " + sku
                + "; reason: " + reason;
    }

    public Availability adjustAvailability() {
        return inventoryReady
                ? Availability.available()
                : Availability.unavailable("the inventory service is under maintenance");
    }
}
```

Sample commands:

```text
shell:>stock show --sku SKU-123
SKU=SKU-123, warehouse=HN

shell:>stock detail --sku SKU-123 --warehouse HCM
SKU=SKU-123, warehouse=HCM

shell:>stock adjust --sku SKU-123 --quantity 5 --reason "Restock"
Recorded adjustment of 5 for SKU-123; reason: Restock

shell:>stock adjust --sku SKU-123 -q 5 --dry-run true
Simulated adjustment of 5 for SKU-123; reason: Manual adjustment
```

`stock show` and `stock detail` are aliases for the same method. If `--warehouse` is omitted, `HN` is used. For `stock adjust`, `--sku` and `--quantity` must be valid; `--reason` and `--dry-run` have default values. Before the method executes, Spring Shell checks availability through `adjustAvailability`.

## 10. Verifying Registered Commands

After starting the application, run `help` to confirm the commands appear and their descriptions are shown. Use `help <command>` to inspect the name, synopsis, options, data types, and required status.

```text
shell:>help
shell:>help stock show
shell:>help stock adjust
```

At minimum, verify the following cases:

| Case | Expected Result |
|---|---|
| Run command with all valid options | Command method is invoked and returns the result |
| Omit a required option | Shell reports a missing option and does not invoke the method |
| Omit an option with a default value | Method receives the default value |
| Pass an option via its short alias | Value binds to the corresponding parameter |
| Pass a value that cannot be converted | Shell reports a conversion error before invoking the command |
| Violate `@NotBlank` or `@Min` | Shell reports a constraint violation |
| Command is unavailable | Shell explains why the command cannot run yet |
| Press Tab on an option with a `ValueProvider` | Shell presents matching suggestions |

You can unit or integration test the command class using Spring Boot tests to verify output and service side effects. For integration tests that bootstrap the full Spring Shell context, configure the execution mode appropriately so the REPL does not block waiting for interactive input during automated tests.

## 11. Limitations and Version Boundaries

The legacy annotation model is convenient for simple commands and existing Spring Shell 3.x codebases, but it lacks the full capabilities of the new annotation model or `CommandRegistration`. The 3.1.3 documentation cites specific limitations: legacy annotations do not support setting a custom option label or specifying a lower bound for arity. When command requirements grow more complex, evaluate the new model instead of stretching the legacy annotations.

Starting with Spring Shell 3.1.x, the documentation covers both annotation models: the legacy model based on `@ShellMethod`/`@ShellOption` and the new model based on `@Command`/`@Option`. They are distinct declaration styles with their own attribute names and registration mechanisms. Do not mix annotations from both models on the same command.

Legacy annotations were retained for compatibility in the 3.x line and have been removed in Spring Shell 4. If you are preparing to upgrade to 4.x, you will need to migrate to `@Command`, `@Option`, `@Argument`, and the corresponding `spring-shell-core` packages; this change involves more than just updating imports.

## 12. Summary

In Spring Shell 3.x's legacy annotation model, `@ShellComponent` identifies a Spring-managed command class, `@ShellMethod` declares methods callable from the shell, and `@ShellOption` controls how parameters receive values. Together, these three annotations integrate with type conversion, Bean Validation, help generation, availability checks, and autocompletion to build an ergonomic CLI.

When writing commands, choose clear names and descriptions, define intentional aliases, provide defaults for optional parameters, validate inputs before mutating state, and keep business logic inside services. When reading or upgrading code, always verify whether the project is on Spring Shell 3.x and distinguish the legacy model from the `@Command` model introduced in 3.1.

## References

- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 4.1.3 Legacy Annotation, 4.2 Organizing Commands, 4.3 Dynamic Command Availability, chapter 5 Options, and chapter 6 Completion.
- [Spring Shell 3.1.x API: org.springframework.shell.standard](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/package-summary.html) — list of `ShellComponent`, `ShellMethod`, `ShellOption`, `ShellMethodAvailability`, `ShellCommandGroup`, and `ValueProvider`.
- [Spring Shell 3.1.x API: ValueProvider](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ValueProvider.html) — contract for providing completion proposals for parameters.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — compatibility boundaries and the removal of legacy annotations when upgrading to 4.x.
