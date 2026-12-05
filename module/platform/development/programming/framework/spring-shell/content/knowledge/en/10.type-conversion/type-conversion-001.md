# From String Tokens to Command Parameter Types

Users enter commands in the terminal as plain text. For example, when running `order show 2026-11-26 --id 1042`, the parser receives string tokens such as `order`, `show`, `2026-11-26`, `--id`, and `1042`. Meanwhile, a Java method may declare parameters of type `LocalDate`, `Long`, an enum, or an application-specific type.

Spring Shell bridges both sides using Spring's type conversion mechanism. After identifying the command and binding tokens to arguments or options, the framework converts the text value to the type required by the Java parameter. This allows commands to receive structured data and focus on invoking business logic instead of manually parsing strings in every method.

## Flow from Command Line to Java Method

A command method typically goes through the following steps:

```mermaid
flowchart TD
    A[User enters command line] --> B[Parser splits tokens]
    B --> C[Identify command name, options, and arguments]
    C --> D[Bind tokens to parameters]
    D --> E[ConversionService converts types]
    E --> F{Conversion succeeded?}
    F -- No --> G[Return conversion error]
    F -- Yes --> H[Parameter validation]
    H --> I{Data valid?}
    I -- No --> J[Return validation error]
    I -- Yes --> K[Invoke command method]
    K --> L[Call application service]
    L --> M[Return result to terminal]
```

These steps address different concerns:

1. **Parsing** determines which words are the command name, options, or arguments.
2. **Binding** maps the parsed values to the corresponding command parameters.
3. **Type conversion** converts a text representation into a Java type, such as `"1042"` into `Long`.
4. **Validation** checks whether the converted value satisfies constraints.
5. **Execution** invokes the command method and the underlying business logic.

If a user enters `--id abc` when the parameter requires a `Long`, the error occurs during conversion. If they enter `--id -1`, conversion to a number may succeed, while validation or business rules may reject the negative value. Distinguishing these steps helps pinpoint where errors should be handled.

## Declaring Parameter Types in Commands

In Spring Shell 4.x, a command can be declared on a Spring bean method using `@Command`. `@Argument` describes positional data, while `@Option` describes named data. The Java type of the parameter is the target type that the conversion mechanism must produce.

```java
import java.math.BigDecimal;
import java.time.LocalDate;

import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @Command(name = "order search", description = "Search orders")
    public String search(
            @Argument(index = 0, description = "Customer code") String customerCode,
            @Option(longName = "from", description = "Start date") LocalDate from,
            @Option(longName = "min-total", description = "Minimum order total") BigDecimal minTotal) {

        return orderService.search(customerCode, from, minTotal);
    }
}
```

When invoking the command:

```text
order search CUS-123456 --from 2026-11-01 --min-total 250000.50
```

`customerCode` receives the string `CUS-123456`; `from` requires a `LocalDate`; `minTotal` requires a `BigDecimal`. The command syntax only describes how input is entered, while the Java parameters declare the types the handler will receive.

The example above illustrates the type contract. For `LocalDate` and custom types to be converted in the desired format, the application must have a corresponding converter or formatter registered in the `ConversionService` used by Spring Shell. Do not assume every Java type automatically has a converter simply because the parameter declares that type.

## Common Types

Spring Shell uses Spring's conversion mechanism to support common data types. Specific capabilities depend on the `ConversionService` and the registered converters.

| Parameter Type | Input Example | Meaning |
| --- | --- | --- |
| `String` | `CUS-123456` | Keeps the text content as-is after the parser processes quotes |
| `int`, `Integer` | `42` | Converts an integer numeric string into an integer |
| `long`, `Long` | `1042` | Converts a string into a long integer |
| `double`, `Double` | `12.75` | Converts a string into a floating-point number |
| `BigDecimal` | `250000.50` | Represents exact decimal numbers for currency and financial calculations |
| `boolean`, `Boolean` | `true`, `false` | Converts a text value into a boolean |
| Enum | `PAID` | Converts an enum constant name into an enum element |
| Array or collection | Multiple values per command syntax | Converts elements to the target type if supported by the conversion service and parser |

### Strings

`String` is the most direct type because tokens from the terminal are inherently text. If a parameter is `String`, no extra conversion is usually needed.

```java
@Command(name = "customer find", description = "Find customer by name")
public String find(@Argument(index = 0) String name) {
    return customerService.findSummary(name);
}
```

Values containing spaces need to be quoted so the parser keeps them as a single argument:

```text
customer find "Nguyen Van An"
```

The command receives a single string `Nguyen Van An`, rather than three separate arguments.

### Integers and Decimals

Numeric types allow commands to receive already-parsed data instead of calling `Integer.parseInt` or `Double.parseDouble` manually:

```java
@Command(name = "inventory restock", description = "Restock inventory")
public String restock(
        @Argument(index = 0, description = "Product code") String productCode,
        @Option(longName = "quantity", description = "Restock quantity") int quantity) {
    inventoryService.restock(productCode, quantity);
    return "Restocked " + quantity + " units of " + productCode;
}
```

Command invocation:

```text
inventory restock SKU-100 --quantity 25
```

If `quantity` receives a non-numeric string, conversion fails before the command method is called. For monetary amounts or decimal values requiring precision, consider `BigDecimal` instead of `float` or `double`.

Number formatting can depend on the converter/formatter and locale configuration. For commands often run in scripts, choose a stable format—such as a dot as the decimal separator and no thousands separators—and document it clearly in the help text.

### Boolean

Booleans have two Java forms:

- `boolean` is a primitive type and cannot accept `null`.
- `Boolean` is a reference type that can represent `true`, `false`, or `null` when no value is passed and no default is set.

With Spring Shell 4's default parser, when an option is passed, it always requires a value, even for boolean options. Therefore, write:

```text
customer show CUS-123456 --include-history true
customer show CUS-123456 --include-history false
```

Do not use an option name alone like `--include-history` as a valueless boolean flag. If the option is omitted, `defaultValue` or the parameter type determines the received value according to the configuration. Declare an explicit default if the command needs predictable behavior.

```java
@Command(name = "customer show", description = "Show customer")
public String show(
        @Argument(index = 0) String code,
        @Option(longName = "include-history", defaultValue = "false") boolean includeHistory) {
    return customerService.describe(code, includeHistory);
}
```

### Enum

Enums are useful when an option only accepts a finite set of values, such as order statuses or report formats:

```java
public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}
```

A command receives the enum directly:

```java
@Command(name = "order list", description = "List orders by status")
public String list(@Option(longName = "status") OrderStatus status) {
    return orderService.listByStatus(status);
}
```

Invocation example:

```text
order list --status PAID
```

Enum conversion is typically based on the constant name. Case-sensitivity rules depend on the converter used and the Spring Shell version; if you want to accept multiple casings such as `paid`, `PAID`, or `Paid`, define an explicit converter and test those cases. Do not rely on implicit behavior once the syntax becomes a contract for scripts.

### Arrays and Collections

Arrays or collections can be used when an option or argument group accepts multiple values. Two concerns should be kept separate:

- The parser decides how many tokens belong to the parameter.
- The `ConversionService` converts each value to the appropriate element type.

For example, with `CommandRegistration`, you can declare an array type and arity for a multi-value option. In the annotation model, use `@Arguments` when collecting multiple positional tokens or configure the option according to the API of the version in use. Do not assume commas within a single string are automatically split into multiple elements; define token syntax and arity explicitly.

## Spring `ConversionService`

Spring provides a type conversion system in the `org.springframework.core.convert` package. The primary API is `ConversionService`; converters are registered in this service to transform data from a source type to a target type.

Commonly used methods:

```java
public interface ConversionService {
    boolean canConvert(Class<?> sourceType, Class<?> targetType);

    <T> T convert(Object source, Class<T> targetType);
}
```

`canConvert(...)` indicates whether the service can convert between two types. `convert(...)` performs the conversion and returns an object of the target type. For generic collections or types requiring extra metadata, Spring provides `TypeDescriptor` to describe source and target types in greater detail.

In Spring Shell 4, the adapter invoking a command method receives a `ConversionService` to convert parameters. This means the converter must reside in the exact service that Spring Shell uses. Creating a converter bean in the `ApplicationContext` and ensuring that the converter is registered in Shell's service are two separate things to verify in application configuration. When replacing or customizing `ConversionService`, check the qualifier/bean used by Spring Shell and preserve the necessary default converters.

## Writing Custom Converters

When input has a custom format, create a Java type representing that data and write a converter from `String` to that type. For example, a customer code formatted as `CUS-123456`.

Data type:

```java
public record CustomerCode(String value) {
}
```

Converter:

```java
import java.util.Locale;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class StringToCustomerCodeConverter
        implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        String normalized = source.trim().toUpperCase(Locale.ROOT);

        if (!normalized.matches("CUS-[0-9]{6}")) {
            throw new IllegalArgumentException(
                    "Customer code must be in the format CUS-123456");
        }

        return new CustomerCode(normalized);
    }
}
```

The command can accept the domain type directly:

```java
@Command(name = "customer show", description = "Show customer details")
public String show(@Argument(index = 0) CustomerCode code) {
    return customerService.describe(code);
}
```

When a user runs `customer show cus-123456`, the converter normalizes it to `CustomerCode("CUS-123456")`. The application service receives a structured type and does not need to duplicate code-parsing rules across multiple places.

The converter above is a Spring component, yet the application still needs to ensure it is registered in the `ConversionService` used by Spring Shell. How auto-discovery or conversion service configuration works can vary by version and Boot setup. After adding a converter, test by executing an actual command to confirm the method invoker uses that converter. If the project creates its own conversion service, add the converter to that service or configure the corresponding integration mechanism.

### Choosing the Right SPI

Spring provides several converter contracts:

| SPI | When to Use | Characteristics |
| --- | --- | --- |
| `Converter<S, T>` | One specific source type and one specific target type | Simple, strongly typed, suitable for most cases |
| `ConverterFactory<S, R>` | One source type converting to multiple target types in the same hierarchy | Creates converters per target type, e.g., an enum family |
| `GenericConverter` | Need to support multiple type pairs or require type metadata | More flexible but more complex |
| `ConditionalGenericConverter` | Only convert when a condition on `TypeDescriptor` is met | Combines generic conversion with an applicability condition |

Prefer `Converter` for standard conversions. Only use `GenericConverter` when you truly need to inspect source/target type metadata or support multiple type pairs.

### Rules for Writing Converters

- Only convert data representation; do not execute business logic.
- Keep converters safe for concurrent calls; avoid storing mutable state per conversion.
- Do not query a database or call network services just to parse a token.
- Report invalid input with an appropriate exception, usually `IllegalArgumentException`.
- Provide an error message clear enough for users to know the expected format.
- Do not drop information or silently alter values according to undocumented rules.

For example, the `CustomerCode` converter should check the code's structure. Whether the customer exists or whether the user has permission to view that customer belongs to the application service and security layer. Keeping this boundary allows the converter to be reused across commands and avoids infrastructure dependencies.

## Converting Dates and Custom Formats

Dates are a case that requires explicit formatting conventions. A string like `03/04/2026` could be interpreted as April 3 or March 4 depending on convention. For CLIs used in scripts, choose an unambiguous format such as ISO `yyyy-MM-dd`.

If you want to accept a custom format, you can write a converter:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;

import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

@Component
public class StringToReportDateConverter implements Converter<String, LocalDate> {

    private static final DateTimeFormatter FORMATTER =
            DateTimeFormatter.ofPattern("dd-MM-yyyy");

    @Override
    public LocalDate convert(String source) {
        try {
            return LocalDate.parse(source.trim(), FORMATTER);
        }
        catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                    "Date must be in dd-MM-yyyy format", ex);
        }
    }
}
```

Once the converter is registered in Shell's conversion service, the command can accept `LocalDate`:

```java
@Command(name = "report by-date", description = "View report by date")
public String byDate(@Option(longName = "date") LocalDate date) {
    return reportService.summary(date);
}
```

Command invocation:

```text
report by-date --date 26-11-2026
```

If the project already has a suitable date formatter/converter, reuse that configuration instead of creating duplicate converters. If the same `LocalDate` type requires multiple formats across different commands, consider a dedicated wrapper type or a shared input convention to avoid converter conflicts.

## Default Values, Primitive Types, and Wrapper Types

Default values declared on options are usually strings. `ConversionService` converts that default string into the parameter type just like user-entered data.

```java
@Command(name = "report list", description = "List reports")
public String list(
        @Option(longName = "limit", defaultValue = "20") int limit,
        @Option(longName = "include-archived", defaultValue = "false") Boolean includeArchived) {
    return reportService.list(limit, includeArchived);
}
```

When the options are omitted, `limit` receives `20` and `includeArchived` receives `false`. If using `Integer` or `Boolean` without a default value, verify whether omitting the option can produce `null` in your specific configuration. Primitive types cannot represent `null`; wrapper types can represent an unprovided state.

Do not use `null` as an implicit value without defining its meaning. If an option can be omitted, decide on one of these approaches: use a default value, use a wrapper to distinguish absence from `false`/`0`, or require the option with `required`.

## Diagnosing Conversion Errors

When conversion fails, check in this order:

1. Did the parser recognize the token properly as the value of the option or argument?
2. Does the Java parameter type match the expected data?
3. Does `ConversionService` support that source and target type pair?
4. Is the custom converter registered in the exact service that Spring Shell uses?
5. Does the input format match the convention, locale, and separators?

Common error examples:

| Input | Target Type | Possible Cause | How to Handle |
| --- | --- | --- | --- |
| `abc` | `Integer` | String is not an integer | Report the valid numeric format |
| `12,5` | `BigDecimal` | Decimal separator does not match the active converter | Document clearly whether dot or comma is used |
| `paid` | `OrderStatus` | Enum name not recognized by the converter | List valid values or add a case-insensitive converter |
| `CUS-12` | `CustomerCode` | Invalid code structure | State the expected code format |
| `31-02-2026` | `LocalDate` | Non-existent date | Report invalid date and required format |
| `--limit` without a value | `int` | Parser did not receive a value token | Pass a value after the option |

Do not catch every exception and substitute a default value. That hides invalid input and can cause commands to execute with incorrect data. Only apply a default when it is the intentional behavior of the command.

## Testing Conversion

Converters should be tested independently first, then integration-tested with commands.

### Converter Unit Tests

For `StringToCustomerCodeConverter`, cases to test include:

| Input | Expected Result |
| --- | --- |
| `CUS-123456` | Creates a valid `CustomerCode` |
| `cus-123456` | Normalizes to `CUS-123456` |
| `CUS-12345` | Throws a format error |
| `CUS-1234567` | Throws a format error |
| `CUSTOMER-123456` | Throws a format error |
| Empty or whitespace-only string | Throws a format error |

Test example:

```java
class StringToCustomerCodeConverterTests {

    private final StringToCustomerCodeConverter converter =
            new StringToCustomerCodeConverter();

    @Test
    void convertsAndNormalizesCode() {
        CustomerCode result = converter.convert("cus-123456");

        assertEquals("CUS-123456", result.value());
    }

    @Test
    void rejectsInvalidCode() {
        assertThrows(IllegalArgumentException.class,
                () -> converter.convert("CUS-12"));
    }
}
```

### Testing with `ConversionService`

In addition to unit tests, you can verify that the service has the converter:

```java
assertTrue(conversionService.canConvert(String.class, CustomerCode.class));

CustomerCode code = conversionService.convert("CUS-123456", CustomerCode.class);
assertEquals("CUS-123456", code.value());
```

In applications with multiple `ConversionService` instances, inject the exact bean that Spring Shell uses. Testing a different conversion service in the context does not prove that the command adapter uses the same service.

### Command Integration Tests

Execute commands through Spring Shell's testing mechanism to verify the entire path: the parser receives tokens, the converter is invoked, the method receives the right types, and the application service receives the right arguments. Include cases for success, invalid formats, missing options, default values, and inputs with spaces.

## Common Design Mistakes

| Practice | Problem | How to Fix |
| --- | --- | --- |
| Accepting all parameters as `String` and parsing manually | Conversion logic is duplicated and error messages are inconsistent | Declare appropriate Java types or converters |
| Writing a converter without registering it in Shell's service | Method invoker cannot find the converter | Verify the bean and the exact `ConversionService` in use |
| Replacing the entire conversion service and forgetting default converters | Built-in numeric, enum, or collection types may stop working | Extend or re-register necessary converters |
| Querying the database inside a converter | Conversion depends on infrastructure and is hard to test | Parse format only; perform lookups in the use case |
| Using `double` for currency | Can suffer from floating-point precision errors | Use `BigDecimal` with explicit scale/rounding rules |
| Relying on the default locale | Scripts may behave differently across machines | Choose a stable format or configure locale explicitly |
| Catching all exceptions and returning a dummy value | Input errors are hidden | Return a clear conversion error and do not execute the command |
| Not testing with the real parser | Converter may be right, but command fails to bind parameters properly | Add Spring Shell integration tests |

## Workflow for New Commands

1. Determine the appropriate Java type for each argument and option.
2. Choose a built-in type if Spring `ConversionService` supports it directly.
3. Define a converter when input has a custom format or needs a value object.
4. Register the converter in the exact `ConversionService` used by Spring Shell.
5. Declare default values, required flags, and nullability matching the command contract.
6. Separate conversion errors from validation and business rules.
7. Test the converter in isolation, the conversion service, and the command through the real parser.

When command parameters declare explicit Java types, Spring Shell can convert text tokens into structured data before invoking methods. Using `ConversionService` and converters properly keeps commands concise, input errors consistent, and domain types reusable across multiple commands.

## References

- [Spring Shell 3.4.1 – Types](https://docs.spring.io/spring-shell/reference/options/types.html)
- [Spring Shell 4.x – MethodInvokerCommandAdapter API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/adapter/MethodInvokerCommandAdapter.html)
- [Spring Framework 7 – Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
