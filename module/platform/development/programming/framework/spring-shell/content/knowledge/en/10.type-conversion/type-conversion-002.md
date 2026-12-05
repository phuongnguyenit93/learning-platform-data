# Numeric Types, Booleans, Enums, and Representation Rules

When Spring Shell receives a command, the tokens entered by the user are initially plain text. Before invoking the Java method, Spring Shell converts those values to the declared parameter types, such as `int`, `BigDecimal`, `boolean`, or an `enum` type. This step is called **type conversion**.

Type conversion lets commands receive structured data and avoids manual parsing inside every method. However, CLI designers must clearly define how numbers, Boolean values, and enum names are written so that invocations remain predictable and consistent across environments. This article focuses on the Spring Shell 4.x annotation API, data representation, conversion errors, and how to extend conversion when default formats do not fit business requirements.

## 1. From Text Tokens to Java Parameters

Processing a command can be broken down into these steps:

```text
User enters command
        |
        v
Spring Shell parser splits command, options, and arguments
        |
        v
Read string value of each parameter
        |
        v
ConversionService converts String to target Java type
        |
        v
Check constraints (if command has validation)
        |
        v
Invoke command method with bound values
```

Example command declaring an integer parameter:

```java
@Command(name = "user-show", description = "Show a user")
public String showUser(@Argument(index = 0) long userId) {
    return "User id: " + userId;
}
```

When the user enters `user-show 42`, the token `42` is converted to a `long` value before calling `showUser`. The method receives a converted integer, not the string `"42"`.

Distinguish three concepts:

- **Command parsing:** determining which tokens are the command, positional arguments, or options.
- **Type conversion:** converting a string value into its corresponding Java type.
- **Validation:** checking whether the converted value complies with business rules.

For example, `500` may convert to `int` successfully, yet still be invalid if business rules only allow quantities from `1` to `100`. Type conversion does not replace validation.

## 2. Choosing the Right Numeric Type

Spring Shell can bind numeric values to their corresponding Java types through Spring's conversion mechanism. Choose types based on the value range and precision required by the domain.

| Java Type | When to Use | Notes |
|---|---|---|
| `int` / `Integer` | Moderate-range integers, quantities, page numbers | 32-bit limit; check for overflow |
| `long` / `Long` | Numeric identifiers or counters larger than `int` | 64-bit limit |
| `BigInteger` | Arbitrarily large integers | No fixed limit like `long` |
| `float` / `double` | Measurements, approximate calculations | Binary representation can introduce rounding |
| `BigDecimal` | Currency, rates, or decimals requiring precision | Suitable for decimal calculations more exact than `double` |

Example command accepting quantity and price:

```java
import java.math.BigDecimal;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class PriceCommands {

    @Command(name = "price-calculate", description = "Calculate a line total")
    public String calculate(
            @Option(longName = "quantity", defaultValue = "1") int quantity,
            @Option(longName = "unit-price", required = true) BigDecimal unitPrice) {

        BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(quantity));
        return "Total: " + total.toPlainString();
    }
}
```

Invocations:

```text
shell:>price-calculate --unit-price=12.50
Total: 12.50

shell:>price-calculate --quantity=3 --unit-price=12.50
Total: 37.50
```

`quantity` is converted to `int`; `unit-price` is converted to `BigDecimal`. `required = true` requires the user to provide a price; `quantity`'s `defaultValue` is used when the option is omitted.

### Numeric Representation Rules

For CLIs invoked from terminals or scripts, choose a stable numeric format independent of the machine's display language:

- Use a dot `.` as the decimal separator, e.g., `12.50`.
- Do not insert thousands separators into numeric values, e.g., use `12000` instead of `12,000` or `12.000`.
- Use `-` for negative numbers when permitted by business logic, e.g., `--adjustment=-2.5`.
- Make units explicit in the option name or a separate option, e.g., `--timeout-seconds=30`.
- Do not use locale-formatted display strings as machine input unless a converter handles that format.

Examples:

```text
price-calculate --unit-price=12500.75
report-query --min-score=8.5
job-start --timeout-seconds=30
```

A value like `12,50` is generally not a portable decimal representation for `BigDecimal` under standard Java number rules. If users need locale-specific input such as a decimal comma, implement a converter with an explicit locale and document that rule in the help text. Avoid guessing the locale from the host machine, as the same script could yield different results across environments.

### Avoiding Precision Errors with Money

`float` and `double` represent real numbers in binary form. Many decimal fractions such as `0.1` do not have an exact finite binary representation, so arithmetic results can suffer from rounding errors.

For money or values where decimal places must be controlled, use `BigDecimal`:

```java
BigDecimal price = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");
BigDecimal total = price.multiply(quantity);
```

Constructing `BigDecimal` from an input string preserves the exact decimal value entered. Avoid `new BigDecimal(19.95)` when the goal is to preserve the exact decimal representation `19.95`, because the `double` literal is already converted to binary before creating `BigDecimal`.

## 3. Handling Booleans as Flags or Explicit Values

A Boolean has two logical states: `true` and `false`. In CLIs, a Boolean option is often used as a feature flag, such as `--verbose`, `--force`, or `--dry-run`.

Example:

```java
@Command(name = "backup-create", description = "Create a backup")
public String createBackup(
        @Option(longName = "dry-run", defaultValue = "false") boolean dryRun,
        @Option(longName = "verify", defaultValue = "true") boolean verify) {

    return "dryRun=" + dryRun + ", verify=" + verify;
}
```

Starting in Spring Shell 4.0.1, the default parser supports Boolean options as flags without an attached value. Several bugs involving Boolean flags in subcommands and in combination with positional arguments were fixed in 4.0.2; therefore, use at least 4.0.2 if your CLI includes those cases. Examples:

```text
shell:>backup-create
dryRun=false, verify=true

shell:>backup-create --dry-run
dryRun=true, verify=true

shell:>backup-create --dry-run=false --verify=false
dryRun=false, verify=false
```

When the option appears as the flag `--dry-run`, the parser sets its value to `true`. When you need to express `false` explicitly, pass an explicit value like `--dry-run=false`. This syntax is readable in scripts and avoids relying on the position of a standalone `true` or `false` token.

### `boolean` and `Boolean`

These two types differ in their ability to represent an absent value:

| Type | Characteristics | Common Usage |
|---|---|---|
| `boolean` | Primitive type, always has value `true` or `false` | On/off flags with an explicit default |
| `Boolean` | Wrapper type, can receive `null` in Java | When you need to distinguish not provided from true/false |

For typical commands, `boolean` with an explicit `defaultValue` is the simplest choice. If the domain requires three states such as "unspecified", "enabled", and "disabled", you can use `Boolean` and clearly define the behavior when the option is omitted. Test the omission case on your exact Spring Shell version rather than assuming `null` automatically equals `false`.

Do not use Boolean options to represent mutually exclusive modes. For example, instead of combining `--csv`, `--json`, and `--xml`, use a single enum option `--format=CSV` to guarantee only one selection.

## 4. Converting Strings to Enums

Enums are suitable when a parameter only accepts a finite set of values, such as export formats, log levels, or deployment environments. Using an enum ensures the command method receives one of the defined values instead of an arbitrary string.

Example:

```java
public enum OutputFormat {
    CSV,
    JSON,
    XML
}
```

Command declaration:

```java
@Command(name = "report-export", description = "Export a report")
public String export(
        @Option(longName = "format", defaultValue = "CSV") OutputFormat format) {
    return "Export format: " + format;
}
```

Invocations:

```text
shell:>report-export
Export format: CSV

shell:>report-export --format=JSON
Export format: JSON
```

When converting by enum constant name, the value must match one of the declared constants. Publish canonical names clearly in help text, such as `CSV`, `JSON`, `XML`; do not rely on friendly descriptive strings like `comma separated` unless you have implemented a dedicated converter.

### Enums and Letter Casing

Do not force users to guess letter-casing rules. Choose a canonical representation and verify how the converter in your Spring Shell version handles casing. The safest default convention is to use the exact enum constant names like `JSON` or `CSV`.

If you want the CLI to accept `json`, `JSON`, and `Json`, normalize input with a custom converter. Do not write repetitive `if` branches across every command just to handle letter casing.

Spring Shell 4 provides `EnumCompletionProvider` to suggest enum values during option auto-completion. This allows the list of choices to be discovered right in the prompt instead of requiring users to memorize constant names.

## 5. A Command Combining Numbers, Booleans, and Enums

The following example combines three common data types in a report export command:

```java
import java.math.BigDecimal;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

enum ReportFormat {
    CSV,
    JSON
}

@Component
public class ReportCommands {

    @Command(name = "report-export", description = "Export a report")
    public String export(
            @Option(longName = "limit", defaultValue = "100") int limit,
            @Option(longName = "ratio", defaultValue = "1.0") BigDecimal ratio,
            @Option(longName = "format", defaultValue = "CSV") ReportFormat format,
            @Option(longName = "verbose", defaultValue = "false") boolean verbose) {

        return "limit=" + limit
                + ", ratio=" + ratio.toPlainString()
                + ", format=" + format
                + ", verbose=" + verbose;
    }
}
```

Invocations:

```text
shell:>report-export
limit=100, ratio=1.0, format=CSV, verbose=false

shell:>report-export --limit=25 --ratio=0.85 --format=JSON --verbose
limit=25, ratio=0.85, format=JSON, verbose=true
```

Here, each option has an explicit type and default. Values are converted before the command method executes, so the method code works directly with `int`, `BigDecimal`, `ReportFormat`, and `boolean` instead of parsing strings manually.

## 6. Handling Unconvertible Values

Conversion fails when the input text cannot be represented by the target type. Examples:

| Target Type | Input Value | Issue |
|---|---|---|
| `int` | `abc` | Not an integer |
| `int` | `999999999999` | Exceeds `int` range |
| `BigDecimal` | `12,50` | Uses a separator outside the chosen format |
| `boolean` | `yes` | Not a Boolean representation declared by the command |
| `OutputFormat` | `YAML` | No `YAML` constant in the enum |

When conversion fails, Spring Shell cannot invoke the method with parameters of the declared target types. Users should receive a message indicating which option/argument is invalid and what value needs to be fixed.

To reduce errors:

- Provide `description` for options and arguments, stating types or value ranges where needed.
- Use valid `defaultValue` strings in the same format as the target type.
- Choose option names that include units, such as `--timeout-seconds` instead of `--timeout`, when units could be ambiguous.
- For bounded numbers, combine conversion with validation such as `@Min`, `@Max`, or business checks in the service.
- For enums, expose valid choices in help or completion.
- Never catch parse errors and silently substitute `0`, `false`, or a default enum if doing so could cause the command to perform the wrong action.

## 7. Extending with Spring `Converter`

When a business data type has no default converter, you can create a custom converter. Spring Framework provides `Converter<S, T>` to convert from source type `S` to target type `T`. Spring Shell 4 uses Spring's type conversion mechanism for command parameters; Spring Shell 4.0.3 and later fixed custom converter registration for annotation-based `@Command` methods.

For example, an application with product codes formatted as `PRD-1234`:

```java
public record ProductCode(String value) {
}
```

Converter:

```java
import java.util.Locale;
import java.util.regex.Pattern;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class ProductCodeConverter implements Converter<String, ProductCode> {

    private static final Pattern FORMAT = Pattern.compile("PRD-\\d{4}");

    @Override
    public ProductCode convert(String source) {
        String normalized = source.trim().toUpperCase(Locale.ROOT);
        if (!FORMAT.matcher(normalized).matches()) {
            throw new IllegalArgumentException(
                    "Product code must use the format PRD-1234");
        }
        return new ProductCode(normalized);
    }
}
```

The command accepts `ProductCode` directly:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProductCommands {

    @Command(name = "product-show", description = "Show a product")
    public String show(@Argument(index = 0) ProductCode productCode) {
        return "Product code: " + productCode.value();
    }
}
```

User input:

```text
shell:>product-show prd-1234
Product code: PRD-1234
```

The converter normalizes letter casing, validates the format, and builds the `ProductCode` object. The command method does not need to repeat this parsing logic.

A converter should:

- Have a single, clear conversion responsibility.
- Validate input syntax and report meaningful errors.
- Avoid mutable per-call state; a converter may be used concurrently by multiple commands.
- Never access databases or perform side effects solely to convert a string.
- Normalize `toString()` or the target type's data representation so logs and error messages remain clear.

## 8. Using `ConversionService` for Programmatic Conversion

`ConversionService` is Spring's unified API for checking conversion capability and performing conversion. In addition to Spring Shell using conversion when binding parameters, the application can inject `ConversionService` into services to convert data elsewhere.

Example:

```java
import org.springframework.core.convert.ConversionService;
import org.springframework.stereotype.Service;

@Service
public class ImportService {

    private final ConversionService conversionService;

    public ImportService(ConversionService conversionService) {
        this.conversionService = conversionService;
    }

    public ProductCode parseProductCode(String rawValue) {
        return conversionService.convert(rawValue, ProductCode.class);
    }
}
```

`Converter` is appropriate when defining one specific conversion. `ConversionService` is appropriate when code needs to query `canConvert(...)` or convert across multiple types through a unified API. For more complex cases, Spring also provides `ConverterFactory` and `GenericConverter`; use them only when a simple `Converter<S, T>` is insufficient.

## 9. Distinguishing Conversion from Validation

Conversion answers the question: "Can this string become the declared Java type?". Validation answers the question: "Is the converted value valid according to application rules?".

For example, `--quantity=500` converts validly to `int`, yet may exceed a business limit. Use validation to enforce value ranges:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class OrderCommands {

    @Command(name = "order-create", description = "Create an order")
    public String createOrder(
            @Option(longName = "quantity")
            @Min(1) @Max(100) int quantity) {
        return "Creating order with quantity " + quantity;
    }
}
```

Spring Shell 4 supports Bean Validation on command parameters when the application has the appropriate validation dependency. If validation is not configured, business checks can be performed in the service. Do not confuse successfully converting `"500"` into `500` with `500` being allowed by business rules.

## 10. Common Errors in Data Type Representation

| Symptom | Cause | How to Fix |
|---|---|---|
| Decimal cannot be parsed | Using a comma or thousands separator outside the CLI format | Publish a locale-neutral format, e.g., `12.50` |
| Currency results have precision errors | Using `double` for decimal arithmetic requiring accuracy | Use `BigDecimal` and initialize from string |
| Integer is rejected | Value exceeds `int` or `long` range | Choose a larger type or `BigInteger` |
| Boolean flag does not behave as expected | Confusing flag presence with explicit Boolean value | Use `--verbose` to enable or `--verbose=false` to disable |
| Cannot distinguish "not provided" from `false` | Using primitive `boolean` for a domain needing three states | Use `Boolean` and define omission behavior explicitly |
| Enum is rejected | Value does not match any declared enum constant | Use canonical names or a normalizing converter |
| Default value is invalid | `defaultValue` is a string that cannot convert to the target type | Validate defaults against the same rules as input |
| Commands contain duplicated parse logic | Accepting everything as `String` and parsing in each method | Declare target types or create shared converters |
| Converter mutates data unexpectedly | Converter performs business logic/side effects during conversion | Keep converters purely focused on conversion and syntax checks |

## 11. Checklist for Designing Command Data Types

- [ ] Selected Java types according to value range and required precision.
- [ ] Used `BigDecimal` for currency and decimals requiring accuracy.
- [ ] Standardized decimal separators, negative signs, units, and number formatting.
- [ ] Boolean flags have clear defaults and unambiguous on/off usage.
- [ ] Decided whether to distinguish an unprovided Boolean state.
- [ ] Enums have clear constant lists and canonical names.
- [ ] Default values can convert cleanly to target types.
- [ ] Error messages identify the invalid value or option.
- [ ] Separated conversion from business validation.
- [ ] Custom converters are registered as Spring beans and tested with annotation-based commands.
- [ ] Converters are concurrency-safe and free of side effects.
- [ ] Tested commands with valid values, malformed input, out-of-range values, and omitted values.

## References

1. [Spring Shell 4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) – parser rules, options, arguments, and value representation.
2. [Spring Shell 4 – `@Option` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html) – `defaultValue`, `required`, `longName`, `shortName`, and description.
3. [Spring Shell 4 – `EnumCompletionProvider` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/completion/EnumCompletionProvider.html) – suggesting enum values in command completion.
4. [Spring Framework – Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html) – `Converter`, `ConverterFactory`, `GenericConverter`, and `ConversionService`.
5. [Spring Shell 4 – Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html) – Bean Validation on command parameters and pre-execution checks.
6. [Spring Shell releases](https://github.com/spring-projects/spring-shell/releases) – version changes, including valueless Boolean option support from 4.0.1, Boolean flag fixes in subcommands in 4.0.2, and custom converter fixes with `@Command` in 4.0.3.

Publish a stable representation rule for each data type. Use appropriate numeric types, Booleans with clear defaults, and enums for finite choices; when business formats differ from default rules, centralize the logic in converters so every command handles them uniformly.
