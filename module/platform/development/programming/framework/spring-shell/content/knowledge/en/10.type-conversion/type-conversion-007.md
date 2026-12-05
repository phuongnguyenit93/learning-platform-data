# Registering Converters for Domain Types When Supported by the Execution Model

Users enter commands as text, whereas the business layer usually works with domain types carrying clearer meaning. For example, an operator enters `SKU-123` while the service expects a `ProductId`; a user enters `HN` while the domain expects a `WarehouseCode`. Converters transform text values into domain objects right at the command input boundary.

Spring Shell builds on Spring Framework's type conversion mechanism. However, how converters are registered depends on the Spring Shell version and command execution model. Spring Shell 2.x has a documented mechanism for collecting converter beans automatically. Spring Shell 3.x and 4.x provide `ShellConversionServiceSupplier` to supply a shell-specific `ConversionService`. A command only receives a converted domain type when its execution path actually uses `ConversionService` and declares the corresponding target type.

## 1. When Is a Domain-Type Converter Needed?

Spring Shell already supports converting common types such as strings, numbers, Booleans, enums, and arrays. If a command only accepts `String`, `int`, `long`, `BigDecimal`, `boolean`, or a standard enum, a custom converter is usually unnecessary.

A converter becomes useful when input needs to become a domain type with its own rules:

| User Input | Desired Domain Type | Example |
|---|---|---|
| `SKU-123` | `ProductId` | Product identifier |
| `HN` | `WarehouseCode` | Warehouse code |
| `2026-11-26` | `BusinessDate` | Business date with a fixed format |
| `10.20.30.40` | `IpAddress` | Network address with format validation |
| `ORD-2026-0012` | `OrderNumber` | Structured order number |

Suppose an inventory lookup command takes `String sku`; the service would have to validate the SKU format at every call site. If conversion into `ProductId` happens as Spring Shell binds parameters, the command receives an object that is already structurally valid. The service remains responsible for checking business rules such as whether the product exists, whether the user is allowed to view it, or whether the warehouse has stock data.

## 2. Spring Framework's Converter Mechanism

Spring Framework provides `ConversionService` as the runtime conversion API and `ConverterRegistry` as the converter registration point. The simplest converter implements the `Converter<S, T>` interface:

```java
package org.springframework.core.convert.converter;

public interface Converter<S, T> {
    T convert(S source);
}
```

Where:

- `S` is the source type, typically `String` since users enter text.
- `T` is the target type, typically an application value object or domain type.
- `convert` produces the target value or throws an exception if the input is invalid.

Spring Framework also provides two extension SPIs:

| SPI | When to Use |
|---|---|
| `Converter<S, T>` | One specific source and target type pair, e.g., `String` to `ProductId` |
| `ConverterFactory<S, R>` | A family of target types sharing a base type, e.g., converting `String` to various enums |
| `GenericConverter` | Need to support multiple type pairs or read `TypeDescriptor` to inspect field/parameter metadata |

Start with `Converter<S, T>` because it is strongly typed and easy to test. Only use `ConverterFactory` or `GenericConverter` when you genuinely need multiple target types or conversion metadata.

## 3. Designing the Domain Type and Converter

The following example creates a `ProductId` type formatted as `SKU-` followed by 3 to 12 uppercase letters or digits. The converter trims whitespace and normalizes to uppercase before constructing the object.

**`ProductId` domain type:**

```java
package com.example.inventory.domain;

public record ProductId(String value) {

    public ProductId {
        if (value == null || !value.matches("SKU-[A-Z0-9]{3,12}")) {
            throw new IllegalArgumentException(
                    "Product code must start with SKU- followed by 3 to 12 letters or digits.");
        }
    }

    @Override
    public String toString() {
        return value;
    }
}
```

`ProductId` guards its own invariants. As a result, objects created from commands, REST APIs, batch jobs, or other parts of the application follow the exact same format.

**Converter from `String` to `ProductId`:**

```java
package com.example.inventory.shell.conversion;

import java.util.Locale;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

import com.example.inventory.domain.ProductId;

@Component
public class StringToProductIdConverter implements Converter<String, ProductId> {

    @Override
    public ProductId convert(String source) {
        if (source == null || source.isBlank()) {
            throw new IllegalArgumentException("Product code must not be blank.");
        }

        String normalized = source.trim().toUpperCase(Locale.ROOT);
        return new ProductId(normalized);
    }
}
```

Conversion examples:

| Input | Result |
|---|---|
| `SKU-123` | `ProductId("SKU-123")` |
| ` sku-123 ` | `ProductId("SKU-123")` |
| `SKU-ABC9` | `ProductId("SKU-ABC9")` |
| `123` | Format error |
| `SKU-` | Format error |
| Empty string | Blank input error |

A converter should hold no mutable state during conversion and should be safe for concurrent calls. By Spring Framework's contract, `Converter.convert` does not receive a `null` source; even so, checking for empty or whitespace-only strings remains necessary. When conversion fails, throw `IllegalArgumentException` with a message that helps the user fix their input.

## 4. Registering Converters by Spring Shell Version

Not every generation of Spring Shell shares the same extension point. Identify the version and how commands receive parameters before registering a converter.

| Version / Model | How to Supply Converter | Notes |
|---|---|---|
| Spring Shell 2.1.x, standard annotation API | Register `Converter`, `GenericConverter`, or `ConverterFactory` beans in `ApplicationContext` | The 2.1.x docs describe Spring Shell creating `DefaultConversionService` and collecting converter beans |
| Spring Shell 3.1.x, legacy `@ShellMethod` | Method parameters are converted via shell `ConversionService`; can provide `ShellConversionServiceSupplier` | Do not confuse with the `ConversionService` used to bind application properties |
| Spring Shell 3.1.x, new `@Command` or `CommandRegistration` | Execution path declares parameter/option types and uses a shell `ConversionService` able to convert domain types | For programmatic options, declare `.type(ProductId.class)` so the parser knows the target type |
| Spring Shell 4.x, `@Command` and `@Option` | Uses Spring converters and shell-specific `ConversionService` | Versions 4.0.0 through 4.0.2 had a bug with custom converters in `@Command`; fixed in 4.0.3 |

## 5. Spring Shell 2.1.x: Registering Converter Beans

The Spring Shell 2.1.x documentation states explicitly that the framework creates a `DefaultConversionService`, enables default converters, and registers any `Converter`, `GenericConverter`, or `ConverterFactory` beans found in the `ApplicationContext`.

In the `ProductId` example, the converter already has `@Component`, so Spring can discover the bean:

```java
@Component
public class StringToProductIdConverter implements Converter<String, ProductId> {

    @Override
    public ProductId convert(String source) {
        if (source == null || source.isBlank()) {
            throw new IllegalArgumentException("Product code must not be blank.");
        }
        return new ProductId(source.trim().toUpperCase(Locale.ROOT));
    }
}
```

The command declares its parameter directly using the domain type:

```java
@ShellComponent
public class ProductCommands {

    private final InventoryService inventoryService;

    public ProductCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @ShellMethod(value = "Look up inventory by product code.", key = "stock show")
    public String show(ProductId productId) {
        return inventoryService.showStock(productId);
    }
}
```

User input:

```text
shell:>stock show SKU-123
```

Spring Shell converts token `SKU-123` into `ProductId` before invoking `show`. If the converter cannot build the object, the command is not executed and the shell displays a conversion error.

When replacing the entire `ConversionService` in Spring Shell 2.x, the docs specify qualifying the service with `spring-shell`. In that case, you must register both your custom converters and all required default converters. Do not replace the service just to add a simple conversion pair if a converter bean works.

## 6. Spring Shell 3.1.x: Supplying the Shell ConversionService

Spring Shell 3.x includes the `ShellConversionServiceSupplier` interface in the `org.springframework.shell.config` package. This interface is a `Supplier<ConversionService>` dedicated to the shell. Auto-configuration uses this supplier when creating command parameter resolvers.

When you want exact control over which converters the shell uses, you can supply a `ShellConversionServiceSupplier` bean. `DefaultConversionService` already contains default converters for common types; simply add your domain converters.

```java
package com.example.inventory.shell.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.support.DefaultConversionService;
import org.springframework.shell.config.ShellConversionServiceSupplier;

import com.example.inventory.shell.conversion.StringToProductIdConverter;

@Configuration
public class ShellConversionConfiguration {

    @Bean
    ShellConversionServiceSupplier shellConversionServiceSupplier(
            StringToProductIdConverter productIdConverter) {

        DefaultConversionService conversionService = new DefaultConversionService();
        conversionService.addConverter(productIdConverter);

        return () -> conversionService;
    }
}
```

Then, the legacy annotation model can declare a `ProductId` parameter:

```java
@ShellComponent
public class ProductCommands {

    @ShellMethod(value = "Look up inventory by product code.", key = "stock show")
    public String show(@ShellOption(value = "--sku") ProductId productId) {
        return inventoryService.showStock(productId);
    }
}
```

With the command above, an invocation can look like:

```text
shell:>stock show --sku SKU-123
```

`ShellConversionServiceSupplier` is used to supply the service for the shell's parameter binding mechanism. When defining a custom supplier, keep the default converters via `DefaultConversionService` if your application relies on them. If you use an empty implementation or one containing only domain converters, numeric, enum, and collection types may stop working as expected.

### 6.1. New Annotation Model in 3.1.x

Spring Shell 3.1.x adds a new annotation model based on `@Command` and `@Option`. When a command method declares a domain-typed parameter, the execution path must use argument resolvers configured with the shell `ConversionService`.

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProductCommands {

    @Command(command = "stock show", description = "Look up inventory by product code.")
    public String show(@Option(longNames = "sku") ProductId productId) {
        return inventoryService.showStock(productId);
    }
}
```

The command class must also be registered according to the new annotation model's mechanism, such as `@EnableCommand` or `@CommandScan`. Whether a converter runs depends on whether the parameter-binding execution path receives the shell `ConversionService`—not merely on whether the converter exists as a Spring bean.

### 6.2. Programmatic Model and Option Types

With `CommandRegistration`, the builder needs to know the option's target type. Declare `.type(ProductId.class)` instead of leaving the option as `String`.

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock show")
        .withOption()
            .longNames("sku")
            .type(ProductId.class)
            .required()
            .description("Product code to look up")
            .and()
        .withTarget()
            .function(context -> {
                ProductId productId = context.getOptionValue("sku");
                return inventoryService.showStock(productId);
            })
            .and()
        .build();
```

In this model, `type(ProductId.class)` provides metadata so the parser converts input tokens into the domain type. When the target reads the option from `CommandContext`, the value has already been converted to the declared type.

If the option remains declared as `String.class`, `getOptionValue("sku")` returns a string. In that case, the target must call `ConversionService.convert(...)` explicitly or change the option metadata to the domain type.

## 7. Spring Shell 4.x: Custom Converters with @Command

Spring Shell 4.x uses the new annotation package `org.springframework.shell.core.command.annotation`. Example command declaring `ProductId` directly on the parameter:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProductCommands {

    private final InventoryService inventoryService;

    public ProductCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Command(name = "stock show", description = "Look up inventory by product code.")
    public String show(@Option(longName = "sku") ProductId productId) {
        return inventoryService.showStock(productId);
    }
}
```

Spring Shell 4.x still provides `ShellConversionServiceSupplier` in the `org.springframework.shell.config` package. You can supply a shell-specific `ConversionService` using the same pattern as in the 3.1.x example, using 4.x dependencies and packages.

**Release note:** Spring Shell 4.0.0, 4.0.1, and 4.0.2 had a bug that prevented custom converters from working properly with commands declared using `@Command`. The Spring Shell 4.0.3 release notes record that this bug was fixed. If using the new annotation model, use 4.0.3 or later and verify your converter on the exact patch version.

## 8. ConverterFactory and GenericConverter

`Converter<String, ProductId>` is ideal when there is a single target type. If you need to convert a family of domain types sharing common rules, you can use `ConverterFactory`.

For example, an application with multiple identifier types inheriting from a shared abstraction:

```java
public interface DomainCode {
    String value();
}

public record ProductCode(String value) implements DomainCode {}
public record WarehouseCode(String value) implements DomainCode {}
```

A `ConverterFactory<String, DomainCode>` can produce a converter matching the requested target type. This approach only fits when the types share conversion rules; if each type has a distinct format, individual converters are usually clearer and safer.

`GenericConverter` fits when a single converter must support multiple source/target pairs or read `TypeDescriptor`. For instance, a converter can inspect a collection's generic type or parameter annotations. Because `GenericConverter` is more complex, use it only when `Converter` or `ConverterFactory` is insufficient.

## 9. Distinguishing Converters from Validation and Completion

These three mechanisms serve distinct roles:

| Mechanism | Question It Answers | Example |
|---|---|---|
| Converter | What object type does this string represent? | `SKU-123` → `ProductId` |
| Validation | Does the converted value satisfy constraints? | Quantity must be greater than `0` |
| Completion provider | What values can the user type? | Suggest `SKU-123`, `SKU-456` on Tab |

Converters should validate syntax and produce valid value objects. Validation can check additional constraints on parameters or methods. Services/use cases enforce business rules requiring real data or state, such as whether a product code exists and whether the user has permission to access it.

Do not use a converter to query a database or call remote services for each token. If converting `SKU-123` requires loading the product from the database, commands become hard to reason about for performance, network failures, and transactions. Convert to `ProductId` first, then let the service query the product during the business step.

## 10. Designing Safe and Maintainable Converters

**Keep converters simple and side-effect free.** A converter should process one input value and return one target value. Avoid writing data, sending notifications, or mutating application state.

**Normalize intentionally.** You may trim whitespace or normalize letter casing when domain rules allow it. Never silently alter formats in ways that discard data meaning.

**Report actionable errors.** When input is invalid, messages should indicate the expected format. Never return `null` to hide parse failures.

**Keep `toString()` meaningful.** Spring Shell may display `value.toString()` in validation messages. For value objects, return the canonical string form used to create the object, e.g., `SKU-123`, rather than debug output like `ProductId[value=SKU-123]`.

**Ensure thread-safety.** `ConversionService` and converters are typically shared across multiple commands and threads. Never store per-conversion state in mutable fields.

**Avoid duplicate type-pair converters.** Do not register multiple converters for the same source/target pair producing different results. If multiple parse styles are needed, use an explicit format or separate target types to avoid ambiguity.

## 11. Common Pitfalls

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Spring Shell still receives `String` | Parameter or `OptionSpec.type` still declared as `String` | Declare the domain type on the parameter or `.type(ProductId.class)` |
| Converter bean exists, yet command does not use it | Execution path does not use shell `ConversionService` or service lacks the converter | Check `ShellConversionServiceSupplier` and argument resolvers for your model |
| Configured a `conversionService` bean, yet shell does not convert | That may be Spring Boot's property-binding service | Supply a shell-specific service via `ShellConversionServiceSupplier` when needed |
| Default numeric/enum types stop working after customization | Custom service dropped default converters | Start from `DefaultConversionService` and add custom converters |
| `@Command` ignores custom converter in Spring Shell 4.0.0–4.0.2 | Bug in early releases of the 4.x line | Upgrade to Spring Shell 4.0.3 or later |
| Converter not invoked in programmatic model | Option declared with wrong type or target reads raw string | Declare `.type(ProductId.class)` or convert explicitly in target |
| Format error only appears in service | Converter fails to check input syntax | Validate string structure in converter/value object; leave business rules to service |
| Validation messages are hard to read | `toString()` returns debug or unstable formatting | Return a canonical, recognizable string |

Do not confuse Spring Shell converters with Spring Boot's `@ConfigurationPropertiesBinding`. That annotation is for converting external configuration when binding `@ConfigurationProperties`; it is not a dedicated converter registration point for command parameters.

## 12. Testing Converters and Command Execution Paths

Test the converter independently first, then integration-test with the shell. This separates converter parsing bugs from command registration issues or conversion service misconfiguration.

### 12.1. Converter Unit Tests

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class StringToProductIdConverterTests {

    private final StringToProductIdConverter converter =
            new StringToProductIdConverter();

    @Test
    void convertsAndNormalizesSku() {
        ProductId productId = converter.convert(" sku-123 ");

        assertThat(productId.value()).isEqualTo("SKU-123");
        assertThat(productId.toString()).isEqualTo("SKU-123");
    }

    @Test
    void rejectsInvalidSku() {
        assertThatThrownBy(() -> converter.convert("123"))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessageContaining("SKU-");
    }
}
```

### 12.2. Checking ConversionService

```java
DefaultConversionService conversionService = new DefaultConversionService();
conversionService.addConverter(new StringToProductIdConverter());

assertThat(conversionService.canConvert(String.class, ProductId.class)).isTrue();

ProductId productId = conversionService.convert("SKU-123", ProductId.class);
assertThat(productId).isEqualTo(new ProductId("SKU-123"));
```

### 12.3. Command Integration Tests

Boot the Spring Shell test context with the real converter configuration and run commands via the test client. Verify these cases:

1. Valid values convert to the right domain type and the service receives the expected object.
2. Malformed values are rejected before the service is invoked.
3. Values with whitespace or lowercase letters are normalized per contract.
4. The converter still works in non-interactive mode if the application supports scripts/automation.
5. Default types such as numbers, enums, and Booleans still work after replacing the shell `ConversionService`.
6. On Spring Shell 4.x, run tests on 4.0.3 or later to verify custom converters work alongside `@Command`.

## 13. Implementation Workflow

1. Identify the domain type to accept from a command and define its string representation clearly.
2. Create a value object to guard invariants and implement `Converter<String, DomainType>`.
3. Write unit tests for valid inputs, invalid inputs, whitespace, and normalization.
4. Identify the Spring Shell version and command model in use.
5. Register the converter through the supported mechanism: converter bean in 2.1.x, shell-specific `ConversionService` via `ShellConversionServiceSupplier` in 3.x/4.x, and version 4.0.3+ for `@Command`.
6. Declare parameters or options with the exact domain type so the framework performs conversion.
7. Run integration tests covering both parse errors and default converters.
8. Keep data queries and business rules in services/use cases, not inside converters.

## 14. Summary

Converters let Spring Shell transform text tokens into domain types before invoking commands. `Converter<S, T>` fits a single type pair; `ConverterFactory` and `GenericConverter` cover more general cases. Spring Shell 2.1.x documents automatic collection of converter beans; Spring Shell 3.x/4.x provides `ShellConversionServiceSupplier` to supply a shell-specific `ConversionService`.

Registering a converter only takes effect when the command execution path uses that service and knows the target type to produce. Declare domain types on method parameters or option registrations, unit-test converters, and verify through shell integration tests. With Spring Shell 4.x's annotation model, use version 4.0.3 or later for the fix enabling custom converters with `@Command`.

## References

- [Spring Shell 2.1.x Reference Documentation — Customizing Arguments Conversion](https://docs.spring.io/spring-shell/docs/2.1.0-M2/site/reference/htmlsingle/) — mechanism for registering `Converter`, `GenericConverter`, and `ConverterFactory` beans.
- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 3.1 Reading Docs, 4.1 Registration, and 5.9 Types.
- [ShellConversionServiceSupplier API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/config/ShellConversionServiceSupplier.html) — entry point supplying a shell-dedicated `ConversionService`.
- [ParameterResolverAutoConfiguration API 3.1.x](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/boot/ParameterResolverAutoConfiguration.html) — argument resolvers receiving `ShellConversionServiceSupplier`.
- [Spring Framework Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) — `Converter`, `ConverterFactory`, `GenericConverter`, and `ConversionService`.
- [Spring Shell 4.x Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — new annotation model and changes when upgrading from 3.x to 4.x.
- [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases) — release 4.0.3 notes fixing custom converters not working with `@Command`.
