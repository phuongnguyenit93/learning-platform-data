# Distinguishing Syntax Errors, Type Conversion Errors, and Domain Validation Errors

## 1. Three Distinct Error Classes

When a user enters input for a command, the input string must pass through multiple stages before business logic executes. An error can occur because the command syntax is invalid, because a string cannot be converted to the Java type, or because the converted value violates business rules.

These three error classes should be kept distinct:

| Error Type | What Happens? | Example |
|---|---|---|
| **Syntax error** | The parser cannot understand the command structure or cannot find the invoked target. | Typing `product shwo`, omitting the value for a required-value option, or unbalanced quotes. |
| **Type conversion error** | The command parses, yet a token cannot be converted to the Java parameter type. | `--limit=abc` when the parameter is `int`; `--date=2026-02-30` when the parameter is `LocalDate`. |
| **Domain validation error** | The data has the right type, yet the value is rejected by domain rules. | `--limit=0` when the limit must be 1 to 1000; an end date earlier than the start date. |

For example, with the command `report run --limit=100`:

- If you type `report rn --limit=100`, the shell cannot find command `report rn`: syntax or command-lookup error.
- If you type `report run --limit=abc`, the parser recognizes option `limit`, yet the string `abc` cannot convert to an integer: conversion error.
- If you type `report run --limit=0`, conversion to `int` succeeds, yet `0` falls outside the allowed range: validation error.

Accurate classification helps choose the right handling layer and produce useful messages. Avoid a generic "invalid input" message for all three cases.

## 2. Processing Flow from Tokens to Business Logic

In Spring Shell 4.x, the parser breaks the command line into command, options, and arguments. Once the command is found, the framework maps input values to method parameters. Mapping may require converting strings to Java types; Bean Validation constraints are then checked before the command method body executes.

~~~mermaid
flowchart TD
    A[User enters command line] --> B[Parser reads syntax]
    B --> C{Valid structure?}
    C -->|No| S[Syntax error / help]
    C -->|Yes| D[Look up command and options]
    D --> E[Convert String to Java type]
    E --> F{Conversion succeeded?}
    F -->|No| T[Type conversion error]
    F -->|Yes| G[Bean Validation]
    G --> H{Constraints valid?}
    H -->|No| V[Domain / validation error]
    H -->|Yes| I[Execute command method]
    I --> J[Service checks business rules]
    J --> K[Result and execution status]
~~~

This ordering is a conceptual model. Some checks may run in the parser, the adapter, or business code depending on how the command is declared. The key insight is that a token can fail at different stages.

## 3. Syntax Errors: The Parser Cannot Understand the Command

Syntax errors occur before values are converted into parameter types. Common cases include:

- Non-existent command or subcommand name.
- Undeclared option name.
- Missing value for an option that expects a value.
- Missing required argument or token passed in the wrong position.
- Unbalanced quotes or syntactically malformed tokens.

Example command:

~~~java
@Component
class ReportCommands {

    @Command(name = "report run", description = "Run report")
    public String run(
            @Option(longName = "format", required = true) String format,
            @Option(longName = "limit", defaultValue = "100") int limit) {
        return "Generating report";
    }
}
~~~

The following commands have syntax or input-structure problems:

~~~text
report rn --format=csv
report run --format
report run --unknown=value --format=csv
~~~

The first command uses the wrong command name. The second includes the option name without a value. The third uses an undeclared option. Exact error messages depend on the parser and result handler of the Spring Shell version in use; check `help report run` to verify the published syntax.

In Spring Shell 4.x, `@Option` declares named options; `@Argument` declares positional data. Command and option names should be clearly documented in `@Command`, `@Option`, and `@Argument` so help text can guide users in fixing commands.

## 4. Type Conversion Errors: Structurally Valid Token, Invalid Format

After the parser recognizes an option or argument, Spring Shell must convert the text value into the Java type requested by the method. Example:

~~~java
@Command(name = "report run")
public String run(
        @Option(longName = "limit") int limit,
        @Option(longName = "date") LocalDate date,
        @Option(longName = "format") OutputFormat format) {
    return "...";
}
~~~

The following input has valid structure, yet its values cannot be converted:

~~~text
report run --limit=one-hundred --date=2026-02-30 --format=csvv
~~~

Reasons:

- `one-hundred` does not represent an `int` value.
- `2026-02-30` is not a valid calendar date and cannot produce a `LocalDate`.
- `csvv` does not match any constant of the `OutputFormat` enum.

Enum example:

~~~java
public enum OutputFormat {
    CSV,
    JSON
}
~~~

With enums, the entered value must match the configured conversion rules. Do not assume all names are automatically uppercased or that aliases are accepted. If you want to support `csv`, `CSV`, and `comma-separated`, define a converter with explicit rules.

### Common Data Types

Spring Framework provides a conversion system for standard data types. Spring Shell uses `ConversionService` to convert command inputs into parameter types.

| Java Type | Input Example | Notes |
|---|---|---|
| `String` | `--name=Lan` | Receives text; validation may still need to check emptiness or length. |
| `int`, `long` | `--limit=50` | Must be an integer within the type's representable range. |
| `BigDecimal` | `--price=125000.50` | Used for decimals requiring precision; define decimal separator and units explicitly. |
| `boolean` | `--enabled=true` | Converts to `true` or `false`; flag syntax is also supported depending on the version's parser. |
| `LocalDate` | `--date=2026-11-26` | When the shell `ConversionService` has a matching converter, typically ISO `yyyy-MM-dd`; non-existent dates cause conversion errors. |
| Enum | `--format=JSON` | Accepts only values mappable to enum constants. |
| Array or collection | `--tag=java --tag=spring` or multi-value arguments | Must declare the right element type and arity per command syntax. |

Not every type can be converted in the desired way simply by declaring the parameter type. For custom domain types, special formats, or custom input rules, add a converter.

For date-time types, confirm that the format and converter are actually registered in the application's shell `ConversionService`. Do not infer that every Spring application shares the exact same formatters just because they both use Spring Framework.

## 5. Domain Validation Errors: Conversion Succeeded, Value Is Invalid

A value can convert cleanly in technical terms yet still violate business rules. For example, `0` is a valid integer, `2027-01-01` is a valid date, and `JSON` is a valid enum constant. However, each command may enforce additional bounds.

Spring Shell integrates Bean Validation to check parameter annotations before calling the command method. Example:

To use Jakarta constraints such as `@Min`, `@Max`, `@NotBlank`, and `@Positive`, a Spring Boot application needs a Bean Validation implementation on the classpath. Typically, you add the `spring-boot-starter-validation` dependency.

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(name = "report run", description = "Run report")
    public String run(
            @Option(longName = "name", required = true)
            @NotBlank String name,
            @Option(longName = "limit", defaultValue = "100")
            @Min(1) @Max(1000) int limit,
            @Option(longName = "workers", defaultValue = "1")
            @Positive int workers) {

        return "Report " + name + ": limit=" + limit
                + ", workers=" + workers;
    }
}
~~~

In this example:

- `@NotBlank` requires the report name to contain at least one non-whitespace character.
- `@Min(1)` and `@Max(1000)` restrict `limit` to the range 1 through 1000.
- `@Positive` requires `workers` to be greater than 0.

All of the commands below can be parsed and type-converted, yet several violate validation:

~~~text
report run --name="   " --limit=10 --workers=1
report run --name=daily --limit=0 --workers=1
report run --name=daily --limit=5000 --workers=1
report run --name=daily --limit=10 --workers=0
~~~

Spring Shell's default validation output can identify the parameter and violated constraint, for example:

~~~text
The following constraints were not met:
    --limit: must be greater than or equal to 1
Error while executing command report run: USAGE_ERROR
~~~

Exact wording depends on the constraint, version, and result rendering. Keep error messages tied to the parameter so users know which option to fix.

### Business Rules Checked by Services

Not every rule fits parameter-level Bean Validation. Conditions depending on existing data or multiple input fields generally belong in a business service.

Examples:

- Product code matches the format yet does not exist in inventory.
- End date must be later than start date, requiring comparison across two parameters.
- Quantity is arithmetically valid yet exceeds available stock.
- Current user lacks permission to act on the resource.

The command can invoke the service and let typed domain errors surface:

~~~java
@Command(name = "booking create")
public String create(
        @Option(longName = "start", required = true) LocalDate start,
        @Option(longName = "end", required = true) LocalDate end) {

    if (end.isBefore(start)) {
        throw new InvalidBookingPeriodException(
                "End date must be on or after start date");
    }

    bookingService.create(start, end);
    return "Booking created";
}
~~~

In larger applications, move date-range validation into the service or domain object so other interfaces share the same rule. The example above simply illustrates how a domain error can arise after both values have already converted to `LocalDate`.

## 6. When Should You Write a Custom Converter?

If the target type is a standard type like `int`, `BigDecimal`, `LocalDate`, or a normal enum, rely on default converters. Create a dedicated converter when:

- The command parameter is a value object or custom domain type.
- The input format differs from default conversion rules.
- Input needs normalization before object creation, such as trimming whitespace or uppercasing.
- A structured string must be turned into a specific data type.

Spring Framework defines `Converter<S, T>` to convert from source type `S` to target type `T`. Converters receive a non-null source and should throw `IllegalArgumentException` when the source value is invalid. Because converters are shared across the application, they must be thread-safe and hold no per-call mutable state.

### Example: Converting a String to ProductCode

Suppose product codes start with `PRD-` followed by six uppercase letters or digits. Create the value object:

~~~java
package com.example.inventory;

public record ProductCode(String value) {

    public ProductCode {
        if (value == null || !value.matches("PRD-[A-Z0-9]{6}")) {
            throw new IllegalArgumentException(
                    "Product code must be in the format PRD-XXXXXX");
        }
    }
}
~~~

Create the converter:

~~~java
package com.example.inventory;

import java.util.Locale;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class ProductCodeConverter implements Converter<String, ProductCode> {

    @Override
    public ProductCode convert(String source) {
        String normalized = source.trim().toUpperCase(Locale.ROOT);
        return new ProductCode(normalized);
    }
}
~~~

Then use `ProductCode` directly in the command:

~~~java
package com.example.inventory;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProductCommands {

    private final ProductService productService;

    public ProductCommands(ProductService productService) {
        this.productService = productService;
    }

    @Command(name = "product show", description = "Show product")
    public String show(
            @Option(longName = "code", required = true) ProductCode code) {

        Product product = productService.findByCode(code)
                .orElseThrow(() -> new ProductNotFoundException(code));

        return product.name();
    }
}
~~~

When a user runs `product show --code=prd-a1b2c3`, the converter normalizes the string to `PRD-A1B2C3` and constructs `ProductCode`. If the string fails the pattern, the constructor rejects it and conversion fails. If the code matches the pattern yet no product exists, the service throws `ProductNotFoundException`: that is a business error, not a conversion error.

`Product`, `ProductService`, and `ProductNotFoundException` are example application domain types; define them in your real project.

In Spring Shell 4.x, the shell uses its own `ConversionService` to convert command data. `ShellConversionServiceSupplier` is the extension point supplying the conversion service to the shell; in Spring Boot applications, auto-configuration supplies a default supplier. Custom converters with command annotations are supported starting in Spring Shell 4.0.3; the bug preventing converter beans from applying to `@Command` was fixed in that release. Use 4.0.3 or later, preferring the latest stable patch compatible with your project's Spring Boot version.

### Converter, ConverterFactory, and GenericConverter

Spring Framework provides three main SPIs:

| SPI | When Appropriate |
|---|---|
| `Converter<S, T>` | One specific source type and target type, e.g., `String` to `ProductCode`. |
| `ConverterFactory<S, R>` | One source type converting to multiple target types in the same hierarchy, e.g., a factory creating converters for enum types. |
| `GenericConverter` | Need to support multiple type pairs or inspect source and target `TypeDescriptor` metadata to decide how to convert. |

Prefer `Converter` for simple cases. Only use `ConverterFactory` or `GenericConverter` when there is a real need for a type hierarchy or multiple conversion pairs.

## 7. Do Not Mix Type Conversion with Business Lookups

Converters should focus on transforming an input representation into a typed object. Do not turn a converter into the place where business logic executes.

For example, turning `PRD-A1B2C3` into `ProductCode` is type conversion. Querying the database to verify that the code exists is a business check. Putting a database query inside a converter causes unexpected I/O during conversion, makes testing harder, and blurs format errors with missing-record errors.

A maintainable flow:

1. The parser checks command structure.
2. The converter creates a Java type from the string.
3. Bean Validation checks local constraints on the value.
4. The service validates rules requiring system state or multiple objects.
5. The command presents results and maps errors appropriately.

## 8. Consistent Error Handling and Presentation

Error messages should state which input failed, why, and how to fix it. They can follow a pattern like:

~~~text
Error: --limit must be an integer.
Fix: report run --limit=100
Help: help report run
~~~

Suggestions by error class:

| Error Type | What to Display |
|---|---|
| Syntax | Invalid command/option/argument name and valid syntax. |
| Conversion | Parameter name, expected type, and example format. |
| Validation | Parameter name and violated constraint, e.g., min/max bounds. |
| Business | Unsatisfied entity or rule, plus next action if applicable. |

For validation errors, Spring Shell can display the option name and unsatisfied constraints. For errors during execution, `ExitStatusExceptionMapper` can map exceptions to an appropriate `ExitStatus`. However, the mapper only handles exceptions passing through the command execution stage; parser or conversion errors can occur before the method body runs. Therefore, do not assume a command mapper catches all syntax and conversion errors.

Never expose stack traces, passwords, tokens, connection details, or sensitive data in user-facing messages. Log technical details at an appropriate log level.

## 9. Testing the Three Error Classes

Tests should verify both the error message and whether the command was executed. With `@ShellTest`, `ShellTestClient`, and `ShellAssertions`, you can send commands and assert terminal output. Organize tests by error class:

| Test Case | Input | Expectation |
|---|---|---|
| Syntax | Mistyped command name | Business method not invoked; lookup/help error shown. |
| Syntax | Omitted required option or missing value | Prompts for the missing option. |
| Conversion | `--limit=abc` for an `int` parameter | Command not invoked; type conversion error shown. |
| Conversion | Non-existent date like `2026-02-30` | Command not invoked; invalid date format shown. |
| Conversion | Enum with no matching value | Reports unsupported value. |
| Validation | `--limit=0` with `@Min(1)` | Conversion succeeds, yet validation rejects. |
| Validation | `--limit=1001` with `@Max(1000)` | Validation rejects out-of-range value. |
| Business | Well-formed product code that does not exist | Converter succeeds; service returns product-not-found error. |

For custom converters, test specifically:

- Valid strings convert into the expected value object.
- Strings with whitespace or lowercase letters normalize per convention.
- Malformed strings throw the expected exception.
- The converter bean is actually used by annotation commands in the running Spring Shell version.
- Missing-resource errors are caught in the service, not mistaken for conversion errors.

## 10. Diagnostic Workflow When a Command Fails

When a command does not behave as expected, check in this order:

1. **Verify syntax:** are command name, options, arguments, quotes, and required values correct?
2. **Check parameter types:** do the Java types match the input format users provide?
3. **Check converters:** for custom types, is the converter registered in the shell `ConversionService` and handling the format properly?
4. **Check validation:** does the converted value satisfy `@Min`, `@Max`, `@NotBlank`, `@Pattern`, or other constraints?
5. **Check business logic:** does the entity exist, is its state valid, and is the caller authorized?
6. **Check error status:** at which stage did the exception occur, and was it mapped to an appropriate message and exit code?

This sequence narrows down failures faster. For example, if the command method was never called, inspect parsing, conversion, and validation before debugging service logic.

## Conclusion

Syntax errors, type conversion errors, and domain validation errors happen at different stages of command execution. The parser handles command structure; `ConversionService` converts tokens into Java types; Bean Validation and services enforce value rules. For custom domain types, a custom `Converter<String, T>` normalizes input and builds typed objects. Keep each rule in its proper layer, tie error messages to the offending parameter, and test each error class separately so Spring Shell commands remain easy to diagnose and reliable.

## References

- [Spring Shell 4.0.4 – Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell 4.0.4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.0.4 API – Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Framework – Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
- [Spring Shell – Fix for custom converters with @Command annotations](https://github.com/spring-projects/spring-shell/pull/1353)
- [Spring Shell 4.0.4 Release Notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4)
