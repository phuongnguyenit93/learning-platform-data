# Manual Conversion in Handler Methods When an Explicit Contract Is Needed

Spring Shell normally converts user-entered input into Java parameter types before invoking the command method. For common types such as numbers, booleans, or enums, Spring's conversion mechanism can handle this directly. However, some commands need strict control over how input is interpreted: custom date formats, status names with aliases, decimal numbers following a fixed convention, or strings requiring domain-specific normalization.

In those cases, you can declare the parameter to accept raw input as a `String`, then convert it directly inside the handler method or a helper function called by that method. This makes the CLI contract explicit: what format users enter, how the application interprets it, and what error message is shown when the input is invalid.

This lesson uses Spring Shell 4.x declarative annotations and APIs from the 4.0.4 documentation.

## 1. When Should Conversion Happen Inside the Command Handler?

Distinguish two situations:

- **Standard conversion:** the user enters `42` and the command parameter has type `int count`. Spring Shell and Spring `ConversionService` can convert the input string into an integer before invoking the method.
- **Custom-contract conversion:** the user enters `15/03/2026`, `in-progress`, or `12.50%`. The application must define the exact format and semantics, so it accepts `String` and parses it explicitly.

Examples:

| Input | Parameter Type | Handling Approach |
|---|---|---|
| `--count=12` | `int count` | Let Spring Shell convert |
| `--enabled=true` | `boolean enabled` | Let Spring Shell convert |
| `--date=2026-03-15` | `LocalDate date` | Use default conversion if the default format fits |
| `--date=15/03/2026` | `String rawDate` | Parse manually with an agreed-upon formatter |
| `--status=in-progress` | `String rawStatus` | Map aliases manually to an enum/domain type |
| `--rate=12.50` | `String rawRate` | Parse manually with `BigDecimal` and validate scale/range |

Manual conversion is helpful when a command requires a specific input contract, yet you should not turn every parameter into `String`. When a Java type and its default format already fit, letting the framework convert keeps method signatures expressive and reduces boilerplate parsing code.

## 2. Processing Flow When Receiving Raw Input

When a command parameter is declared as `String`, the flow can be described as follows:

```text
User enters command
          |
          v
Spring Shell parses command name,
options, and arguments
          |
          v
Bind String parameter
          |
          v
Command method is invoked
          |
          v
Normalize input
          |
          v
Parse String to target type
          |
          v
Validate business rules
          |
          v
Invoke application service
          |
          v
Return result or report error
```

Each step has its own purpose:

1. **Parsing:** determine which option or argument a value belongs to.
2. **Normalization:** handle whitespace, letter casing, or input conventions if allowed by the contract.
3. **Parsing value:** transform the text representation into a data type such as `BigDecimal`, `LocalDate`, or an enum.
4. **Validation:** verify whether the converted value falls within the allowed domain.
5. **Execution:** invoke business logic only once the data satisfies all required conditions.

If a parameter is declared directly as `int`, `LocalDate`, or another type, automatic conversion can fail before the command method is ever called. When you want full control over error messages and parsing rules, accept `String` at the CLI boundary.

## 3. Converting Decimal Strings with BigDecimal

Suppose a command applies a percentage discount. The CLI contract specifies that users enter a decimal number using a dot, between 0 and 100:

```text
invoice discount --rate=12.50
```

You can accept the raw string and convert it to `BigDecimal`:

```java
import java.math.BigDecimal;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class InvoiceCommands {

    @Command(
        name = "invoice discount",
        description = "Apply a discount rate to an invoice"
    )
    public String discount(
            @Option(longName = "rate", required = true)
            String rawRate) {

        BigDecimal rate = parseRate(rawRate);

        return "Discount rate: " + rate.toPlainString() + "%";
    }

    private BigDecimal parseRate(String rawRate) {
        if (rawRate == null || rawRate.isBlank()) {
            throw new IllegalArgumentException(
                "Discount rate must not be blank"
            );
        }

        String normalizedRate = rawRate.trim();
        if (!normalizedRate.matches("[+-]?\\d+(\\.\\d{1,2})?")) {
            throw new IllegalArgumentException(
                "Rate must be a decimal number using a dot and at most two digits after the decimal point"
            );
        }

        final BigDecimal rate;

        try {
            rate = new BigDecimal(normalizedRate);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "Rate must be a decimal number using a dot, e.g., 12.50",
                ex
            );
        }

        if (rate.compareTo(BigDecimal.ZERO) < 0
                || rate.compareTo(new BigDecimal("100")) > 0) {
            throw new IllegalArgumentException(
                "Discount rate must be between 0 and 100"
            );
        }

        return rate;
    }
}
```

The example throws `IllegalArgumentException` to halt the command immediately when input is invalid. In a real application, configure an appropriate error-handling policy or exception mapper so messages are user-friendly and exit codes accurately reflect failure. If scripts rely on exit codes, never catch parse errors and return a normal string as though the command succeeded.

Sample inputs:

| Input | Result |
|---|---|
| `--rate=12.50` | Accepted, value `12.50` |
| `--rate=0` | Accepted |
| `--rate=100` | Accepted |
| `--rate=120` | Rejected because it exceeds the limit |
| `--rate=-5` | Rejected because it is less than 0 |
| `--rate=twelve` | Rejected because it cannot be parsed |
| `--rate=12.500` | Rejected because it has more than two decimal places |
| `--rate=12,50` | Rejected because the contract uses a decimal dot |
| `--rate=` | Rejected because the value is empty |

Use `BigDecimal` for monetary data or decimal rates requiring precision. Do not convert via `double` before constructing `BigDecimal`, because `double`'s binary representation can introduce rounding errors.

If the command needs to calculate the discount amount, define the rounding rule explicitly:

Import `java.math.RoundingMode` at the top of the file. Once `total` and `rate` are available, the calculation expression can be written as:

```java
BigDecimal discountAmount = total
    .multiply(rate)
    .divide(new BigDecimal("100"), 2, RoundingMode.HALF_UP);
```

`RoundingMode.HALF_UP` is only an illustrative choice. The application must apply the rounding mode appropriate for its domain and publish it consistently across processing flows.

## 4. Converting Dates Using an Application-Defined Format

A command may require dates in `dd/MM/uuuu` format:

```text
report generate --from=15/03/2026
```

The parameter is received as `String`, then parsed with `DateTimeFormatter`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    private static final DateTimeFormatter INPUT_DATE_FORMAT =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    @Command(
        name = "report generate",
        description = "Generate a report from the specified date"
    )
    public String generate(
            @Option(longName = "from", required = true)
            String rawDate) {

        LocalDate fromDate = parseDate(rawDate);

        return "Generating report from " + fromDate;
    }

    private LocalDate parseDate(String rawDate) {
        if (rawDate == null || rawDate.isBlank()) {
            throw new IllegalArgumentException(
                "Start date must not be blank"
            );
        }

        try {
            return LocalDate.parse(rawDate.trim(), INPUT_DATE_FORMAT);
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "Date must be in dd/MM/yyyy format, e.g., 15/03/2026",
                ex
            );
        }
    }
}
```

`ResolverStyle.STRICT` requires a genuinely valid calendar date. As a result, a date like `31/02/2026` is rejected instead of being silently adjusted to another date.

In `DateTimeFormatter` patterns, `uuuu` represents the proleptic year and is suited for strict date parsing. Avoid blindly using `yyyy` in strict formatters, because `yyyy` is year-of-era and may require era information to resolve fully.

Inputs:

| Value | Result |
|---|---|
| `15/03/2026` | Parses to `LocalDate` |
| `01/01/2025` | Parses to `LocalDate` |
| `31/02/2026` | Rejected because the date does not exist |
| `2026-03-15` | Rejected because it violates the published format |
| `15-03-2026` | Rejected because of wrong separator |

If the CLI contract uses ISO-8601, consider using `LocalDate.parse(rawDate)` directly with the ISO format instead of creating a custom formatter. Use manual parsing only when supporting a different specific format or when domain-specific error messages are needed.

## 5. Mapping Strings to Enums When the CLI Has Aliases

Automatic enum conversion typically relies on enum constant names. However, a CLI interface may need friendlier names or aliases that differ from Java constant names.

Suppose an application has an enum:

```java
public enum ExportFormat {
    CSV,
    JSON,
    YAML
}
```

Users want to enter `yml` as an alias for `YAML`, or use lowercase:

```text
data export --format=yml
data export --format=json
```

You can place the mapping method in the command class. The following example shows both the raw string parameter and the conversion helper:

```java
import java.util.Locale;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DataCommands {

    @Command(name = "data export")
    public String export(
            @Option(longName = "format", required = true)
            String rawFormat) {

        ExportFormat format = parseFormat(rawFormat);
        return "Export format: " + format;
    }

    private ExportFormat parseFormat(String rawFormat) {
        if (rawFormat == null || rawFormat.isBlank()) {
            throw new IllegalArgumentException(
                "Export format must not be blank"
            );
        }

        return switch (rawFormat.trim().toLowerCase(Locale.ROOT)) {
            case "csv" -> ExportFormat.CSV;
            case "json" -> ExportFormat.JSON;
            case "yaml", "yml" -> ExportFormat.YAML;
            default -> throw new IllegalArgumentException(
                "Invalid format. Choose one of: csv, json, yaml, yml"
            );
        };
    }
}
```

Use `Locale.ROOT` when normalizing technical tokens that do not depend on user language. Do not use the machine's default locale to change casing on CLI codes, as the same input can behave differently across environments.

Manual mapping also gives control over aliases and error messages. When adding a new format, update the enum, the parsing method, and the list of valid values in help text together.

## 6. Normalizing Strings Before Conversion

Input may contain leading/trailing whitespace or inconsistent casing. If the contract permits trimming whitespace and ignoring case, normalize before parsing.

Example:

Enum used in the example:

```java
public enum ProjectStatus {
    NEW,
    IN_PROGRESS,
    COMPLETED
}
```

In a command class that has imported `java.util.Locale`, the helper can map aliases as follows:

```java
private ProjectStatus parseStatus(String rawStatus) {
    if (rawStatus == null || rawStatus.isBlank()) {
        throw new IllegalArgumentException("Status code must not be blank");
    }

    String code = rawStatus.trim().toLowerCase(Locale.ROOT);
    return switch (code) {
        case "new" -> ProjectStatus.NEW;
        case "in-progress", "in_progress" -> ProjectStatus.IN_PROGRESS;
        case "done", "completed" -> ProjectStatus.COMPLETED;
        default -> throw new IllegalArgumentException(
            "Unsupported status: " + rawStatus
        );
    };
}
```

Do not arbitrarily normalize data whose casing is significant, such as passwords, tokens, case-sensitive identifiers, or free-form text. Normalization must be an intentional part of the published input contract.

## 7. Distinguishing Parsing from Validation

Parsing and validation often occur close together, yet answer two different questions:

- **Parse:** can the string be converted into the target data type?
- **Validation:** does the converted value satisfy the allowed constraints?

Example with a report start date:

| Input | Parse | Business Validation |
|---|---|---|
| `15/03/2026` | Succeeded | Potentially valid |
| `31/02/2026` | Failed | Does not reach validation |
| `15/03/2026` yet later than current date | Succeeded | May be rejected by reporting rules |
| `01/01/1900` | Succeeded | May be rejected if the system does not support data that old |

Similarly, the string `-5` can parse cleanly into an integer, yet be rejected by validation if the parameter must be positive.

Keep both error types distinct in source code and messages:

- Format error: "Date must be in dd/MM/yyyy format".
- Range error: "Start date must not be in the future".

Specific messages help users fix the exact problem. Avoid generic messages like "Invalid input" for every error.

## 8. Keeping Conversion Functions Small and Easy to Test

If parsing logic serves only one command, it can live in a private method on the command class. If multiple commands or services share the same rule, extract it into a shared component.

Example extracting a parser into its own class:

```java
import java.math.BigDecimal;

import org.springframework.stereotype.Component;

@Component
public class RateParser {

    public BigDecimal parsePercentage(String rawValue) {
        if (rawValue == null || rawValue.isBlank()) {
            throw new IllegalArgumentException(
                "Rate must not be blank"
            );
        }

        final BigDecimal value;

        try {
            value = new BigDecimal(rawValue.trim());
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(
                "Rate must be a valid decimal number",
                ex
            );
        }

        if (value.signum() < 0
                || value.compareTo(new BigDecimal("100")) > 0) {
            throw new IllegalArgumentException(
                "Rate must be between 0 and 100"
            );
        }

        return value;
    }
}
```

The command simply coordinates:

```java
@Component
public class PricingCommands {

    private final RateParser rateParser;

    public PricingCommands(RateParser rateParser) {
        this.rateParser = rateParser;
    }

    @Command(name = "pricing set-rate")
    public String setRate(
            @Option(longName = "rate", required = true)
            String rawRate) {

        BigDecimal rate = rateParser.parsePercentage(rawRate);
        return "Rate: " + rate.toPlainString();
    }
}
```

This organization makes it possible to test the parser without booting the shell. Command handlers also become easier to read because they focus on orchestrating data usage.

## 9. When Should You Use Converter or ConversionService?

Manual conversion inside a command handler works well when a rule applies to only one command or is tightly bound to that command's CLI contract. If the same data type is accepted across many commands and components, duplicating parse helpers creates inconsistent interpretations.

When reuse is needed, consider:

- **Spring `Converter<S, T>`:** suited for one clear conversion from a source type to a target type.
- **`ConverterFactory<S, T>`:** suited when converting across a family of target types, such as enum types.
- **`GenericConverter`:** used when source/target type metadata is needed or multiple complex type pairs must be supported.
- **`ConversionService`:** API for invoking registered converters from any component that needs conversion.

Spring Shell uses Spring's conversion mechanism when binding command parameters. The `MethodInvokerCommandAdapter` API receives a `ConfigurableConversionService` to convert method parameters. Therefore, if you want a custom type bound automatically across many commands, registering a converter in the Spring context is usually the better direction.

| Need | Approach |
|---|---|
| Only one command accepts `dd/MM/uuuu` format | Accept `String` and parse in the handler |
| Multiple commands accept the same identifier type | Create `Converter<String, ProjectId>` |
| Multiple enum types share a common mapping rule | Consider `ConverterFactory` |
| Need context-specific parsing per command | Keep logic in the handler or application service |
| Need conversion invoked across multiple application layers | Inject `ConversionService` and call `convert(...)` |

Do not create a custom converter just to replace a simple `Integer.parseInt` in a single command. Conversely, do not copy-paste a shared identifier or formatting rule into multiple handlers.

## 10. Testing Conversion Cases

Manual conversion helpers should be tested with both valid and invalid inputs. A test-case table prevents testing only the happy path:

| Group | Test Input | Expectation |
|---|---|---|
| Decimal | `12.50` | Parses to `BigDecimal` |
| Decimal | `abc` | Reports format error |
| Decimal | `-1` | Parses successfully, validation rejects |
| Decimal | Blank string | Reports required error |
| Date | `15/03/2026` | Parses successfully |
| Date | `31/02/2026` | Reports non-existent date error |
| Date | `2026-03-15` | Reports error if contract requires `dd/MM/uuuu` |
| Enum alias | `yml` | Maps to `YAML` |
| Enum alias | `JSON` | Normalizes then maps to `JSON` |
| Enum alias | `toml` | Reports list of supported formats |

You can write unit tests directly for the parser:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class RateParserTests {

    private final RateParser parser = new RateParser();

    @Test
    void parsesValidPercentage() {
        assertEquals(
            new BigDecimal("12.50"),
            parser.parsePercentage(" 12.50 ")
        );
    }

    @Test
    void rejectsInvalidNumber() {
        assertThrows(
            IllegalArgumentException.class,
            () -> parser.parsePercentage("twelve")
        );
    }

    @Test
    void rejectsPercentageAboveMaximum() {
        assertThrows(
            IllegalArgumentException.class,
            () -> parser.parsePercentage("120")
        );
    }
}
```

In addition to unit tests for parse helpers, write command tests verifying that the option binds to the `String` parameter and errors display per application policy. These two test layers verify two distinct boundaries.

## 11. Common Mistakes

**Accepting the target type and parsing it again.** If the parameter is already `int`, `BigDecimal`, or `LocalDate`, Spring Shell has already bound it before calling the handler. There is no need to re-convert from that same type.

**Accepting String without publishing the format.** Users will not know whether to enter `2026-03-15` or `15/03/2026`. Document the format explicitly in `description`, `help`, and error messages.

**Using double for money.** Floating-point precision errors can affect calculation results. Use `BigDecimal` whenever decimal accuracy is required.

**Using the machine's default formatter.** The same string can be interpreted differently depending on locale. Explicitly specify the decimal separator, day/month/year order, and locale.

**Using a non-strict formatter.** Invalid dates may be silently adjusted or unexpectedly interpreted. Use `ResolverStyle.STRICT` when the contract requires valid calendar dates.

**Mixing parsing and validation into a hard-to-read branch.** Parse first, then check value ranges so errors report the exact root cause.

**Lowercasing every string unconditionally.** Case-sensitive data can be corrupted. Only normalize technical tokens permitted by the contract.

**Catching errors and continuing silently with a default value.** This can cause commands to execute the wrong operation. If required input is invalid, report a clear error and stop the flow.

**Duplicating the same parse rule across multiple commands.** Move shared logic into a helper, application service, or Spring `Converter` to preserve a single consistent interpretation.

## 12. Checklist for Manual Conversion in Command Handlers

- [ ] Clearly identified why default type conversion does not satisfy the input contract.
- [ ] Declared raw parameters as `String` at the CLI boundary.
- [ ] Published the format and example input in description/help.
- [ ] Normalized strings strictly according to the published rules.
- [ ] Used parsing APIs matching the target type (`BigDecimal`, `LocalDate`, enum mapping, etc.).
- [ ] Used explicit formatters and locales when handling custom date or number formats.
- [ ] Distinguished parsing errors from validation errors.
- [ ] Avoided `double` for monetary calculations requiring decimal accuracy.
- [ ] Avoided silently replacing invalid input with default values.
- [ ] Extracted parsing functions into helpers/services when reuse is needed.
- [ ] Used Spring `Converter` when the same rule applies across multiple commands.
- [ ] Tested valid, blank, malformed, and out-of-range inputs.

## 13. Official References

- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): declaring options/arguments, parameter binding, and command validation.
- [Spring Shell 4.0.4 — Option API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): `required`, `defaultValue`, `longName`, and `shortName` attributes.
- [Spring Shell 4.x — MethodInvokerCommandAdapter API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html): adapter that invokes command methods and uses `ConfigurableConversionService` for parameter conversion.
- [Spring Framework — Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html): `Converter`, `ConverterFactory`, `GenericConverter`, and `ConversionService`.
- [Java — DateTimeFormatter](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/format/DateTimeFormatter.html): formatting and parsing dates and times.
- [Java — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html): exact decimal representation and arithmetic.

Manual conversion is appropriate when a command needs control over input formats, aliases, or custom interpretation. Accept raw data at the CLI boundary, parse using APIs with explicit rules, enforce business rules after parsing, and move logic into a shared converter only when multiple places genuinely need the same conversion.
