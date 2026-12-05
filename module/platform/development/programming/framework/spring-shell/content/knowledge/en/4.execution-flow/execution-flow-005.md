# Type Conversion and Validation Before Invoking Business Logic

When a user enters a command, Spring Shell receives text tokens from the terminal. Handler methods typically need well-defined types such as integers, dates, enums, or application identifier types. Before invoking business logic, the application must convert input into the right types and verify necessary conditions to avoid passing invalid data into use cases.

Type conversion and validation solve two different questions. **Type conversion** answers whether the input can be represented as the data type required by the command. **Validation** answers whether the converted value satisfies the operation's constraints. A string `abc` cannot be converted to an integer; `-3` converts to an integer but may be invalid for an operation requiring a positive quantity.

Placing these two steps before invoking business logic helps the command provide early, clear feedback. The business layer must still protect critical domain invariants, because the same use case might be invoked from a REST API, a background job, or another adapter outside Spring Shell.

## Input Processing Flow

A command typically goes through the following steps:

```mermaid
flowchart TD
    A[User enters command] --> B[Parse command name and tokens]
    B --> C[Bind options and arguments]
    C --> D[Convert data types]
    D --> E{Conversion succeeded?}
    E -- No --> F[Report input error]
    E -- Yes --> G[Validate converted data]
    G --> H{Data valid?}
    H -- No --> I[Return validation errors]
    H -- Yes --> J[Invoke application service]
    J --> K[Present result]
```

If parsing, binding, or conversion fails, the command method may not be invoked at all. If conversion succeeds but validation fails, the command can return an error at the interface boundary without calling the application service. Only when the data passes the input checks does the command forward the request to the use case.

## Data Type Conversion

### Basic Data Types

Spring Shell relies on Spring's type conversion mechanism to map text input into command parameter types. Common types such as `String`, integers, floating-point numbers, booleans, enums, and several date/time types can be converted by matching converters registered in the application.

Example:

```java
@ShellComponent
public class ReportCommands {

    @ShellMethod(key = "report summary", value = "Display report")
    public String summary(
            @ShellOption(value = "--year") int year,
            @ShellOption(value = "--month") int month,
            @ShellOption(value = "--format") ReportFormat format) {

        return format + " report for " + month + "/" + year;
    }
}

public enum ReportFormat {
    TEXT,
    CSV,
    JSON
}
```

A valid invocation might be:

```text
report summary --year 2026 --month 11 --format CSV
```

In this example, `year` and `month` are converted to `int`; `format` is converted to a `ReportFormat` value. If the user passes `--month eleven`, Spring Shell cannot convert that string to an integer. If a value is passed that does not match the enum, enum conversion also fails. These errors occur before the command can use those converted parameters.

Parameter types should accurately reflect the data the command needs. If a value is a quantity, use an appropriate numeric type rather than accepting a `String` and parsing it manually in multiple places. This clarifies the input contract and lets the shared conversion mechanism handle syntax errors.

### Default Values and Optional Input

An option can be declared with a default value if the operation has a sensible default choice:

```java
@ShellMethod(key = "report recent", value = "View recent reports")
public String recent(
        @ShellOption(value = "--limit", defaultValue = "10") int limit) {
    return "Displaying up to " + limit + " reports";
}
```

When the user omits `--limit`, Spring Shell uses the declared default value. The default value must also be convertible to the parameter type. Choose defaults that make business sense and document them clearly in help so users understand the behavior when omitting the option.

Do not use a default value to mask missing required data. If an operation requires a customer code or transaction identifier, declare the input as required according to the API of your Spring Shell version and report an error when the user omits it.

### Custom Domain Type Conversion

Application-specific types can be converted using a Spring converter. For example, instead of passing a customer code as a raw string everywhere, the application can define a `CustomerCode` type:

```java
public record CustomerCode(String value) {}
```

The converter is responsible for validating the text format and constructing the domain type:

```java
@Component
public class CustomerCodeConverter implements Converter<String, CustomerCode> {

    @Override
    public CustomerCode convert(String source) {
        String normalized = source == null ? "" : source.trim().toUpperCase();

        if (!normalized.matches("CUS-[0-9]{6}")) {
            throw new IllegalArgumentException(
                    "Customer code must be in the format CUS-123456");
        }

        return new CustomerCode(normalized);
    }
}
```

The command can directly declare the target type:

```java
@ShellMethod(key = "customer show", value = "View customer information")
public String show(@ShellOption(value = "--code") CustomerCode code) {
    return customerService.describe(code);
}
```

A converter should only handle parsing and converting the input representation, such as trimming whitespace, normalizing to uppercase, and checking code structure. Whether the customer code exists or whether the user is authorized to view that customer is a business rule or permission check in the application layer.

Ensure the converter is registered in the `ConversionService` used by Spring Shell. Declaring the converter as a bean is a common pattern in Spring applications, though collection and configuration of the conversion service can vary between versions. Check the documentation for the release in use and verify via command tests that the converter is actually invoked.

## Validation After Conversion

Successful conversion does not mean the data is suitable for the operation. For instance, `--quantity -2` is a valid integer in terms of data type, yet invalid if quantity must be greater than zero. Validation checks constraints such as:

- Required values must not be blank or empty.
- Quantities, ages, or limits must fall within allowed bounds.
- Emails, postal codes, or reference codes must match the required format.
- Related fields must be consistent with one another.
- Certain combinations of options must not be used simultaneously if the operation does not support them.

### Using Jakarta Bean Validation

You can describe data constraints on a request using Jakarta Bean Validation annotations. Example:

```java
public record RegisterCustomerRequest(
        @NotBlank
        @Size(max = 80)
        String name,

        @NotBlank
        @Email
        String email,

        @Min(18)
        @Max(120)
        int age) {
}
```

The application needs a Jakarta Bean Validation implementation on the classpath, typically brought in through the validation dependency matching your Spring Boot version. You can inject `jakarta.validation.Validator` to validate the request before invoking the service:

```java
@ShellComponent
public class CustomerCommands {

    private final Validator validator;
    private final CustomerService customerService;

    public CustomerCommands(
            Validator validator,
            CustomerService customerService) {
        this.validator = validator;
        this.customerService = customerService;
    }

    @ShellMethod(key = "customer register", value = "Register a customer")
    public String register(
            @ShellOption(value = "--name") String name,
            @ShellOption(value = "--email") String email,
            @ShellOption(value = "--age") int age) {

        var request = new RegisterCustomerRequest(name, email, age);
        var violations = validator.validate(request);

        if (!violations.isEmpty()) {
            return violations.stream()
                    .map(v -> v.getPropertyPath() + ": " + v.getMessage())
                    .collect(Collectors.joining(
                            System.lineSeparator(),
                            "Invalid data:" + System.lineSeparator(),
                            ""));
        }

        Customer customer = customerService.register(request);
        return "Created customer " + customer.getCode();
    }
}
```

In this example, `Validator` checks the request built from the converted parameters. If there are violations, the command lists the fields and corresponding messages and exits the branch before calling `customerService.register(...)`. Only when the data is valid is the use case invoked.

This snippet illustrates explicit validation. In a real application, you can extract validation message formatting into a helper or dedicated component so multiple commands share a consistent presentation. If pipelines or scripts need to detect errors via a non-zero exit code, map validation errors to the error and exit-code mechanism appropriate for your Spring Shell version; merely printing an error string is not enough to guarantee the process returns a failure code.

### Validation at the Method Boundary

Spring supports method validation through Jakarta Bean Validation and Spring's proxy mechanism. Under an appropriate configuration, you can annotate the bean with `@Validated` and place constraints on method parameters. Example:

```java
@ShellComponent
@Validated
public class InventoryCommands {

    private final InventoryService inventoryService;

    public InventoryCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @ShellMethod(key = "inventory reserve", value = "Reserve inventory quantity")
    public String reserve(
            @ShellOption(value = "--quantity") @Min(1) @Max(1000) int quantity) {
        return inventoryService.reserve(quantity);
    }
}
```

This approach requires a validation provider, method validation configuration, and invocations going through a Spring proxy. Verify that command beans are invoked by Spring Shell in a proxy-compatible manner in the version you are using. If you are unsure about the configuration or need precise control over CLI feedback, explicit validation on a request object makes the flow easier to see.

Do not assume that simply adding `@Min` or `@NotBlank` onto parameters causes every Spring Shell application to validate automatically. Annotations take effect only when the corresponding validation mechanism is configured and active.

## Distinguishing Conversion Errors, Validation Errors, and Business Errors

These three error categories frequently appear close together yet carry distinct meanings:

| Error category | Example | Detection time | Appropriate handling layer |
| --- | --- | --- | --- |
| Parsing or conversion | `abc` cannot convert to `int`; string does not match code format | When Spring Shell binds and converts parameters | Conversion service and CLI input feedback |
| Input validation | Quantity is `0`; malformed email; name exceeds limit | After converted values exist, before invoking the use case | Validator or request checker at the adapter/application boundary |
| Business error | Customer does not exist; insufficient stock; operation rejected | During execution of the use case | Application service and domain model |

Example with `inventory reserve --quantity ...`:

- `--quantity abc`: cannot be converted to an integer; the command handler is typically not called.
- `--quantity 0`: converts successfully but violates the positive-quantity constraint; validation rejects it before calling business logic.
- `--quantity 5`: valid in type and input constraints; the use case is invoked, though it may return a business error if the warehouse only has two items left.

This distinction helps locate where to fix issues. Do not query the database inside a converter just to verify whether a code exists; likewise, do not let the command decide rules like whether inventory is sufficient if that rule belongs to business logic.

## Designing Helpful Error Messages

Error messages should tell the user what they entered incorrectly and how to fix it. Rather than merely saying `Invalid input`, state the option name and accepted format clearly, for example:

```text
Input error:
- --month: must be between 1 and 12.
- --format: only accepts TEXT, CSV, or JSON.
```

A good error message should:

- Tie the error to the relevant option name or data field.
- State valid bounds or formats whenever possible.
- Avoid showing stack traces or internal details for ordinary input errors.
- Avoid exposing sensitive data entered by the user.
- Keep information structured enough for testing and logging when needed.

If a request has multiple violations, displaying all errors together usually helps the user fix them in one go. For conversion errors occurring before the command runs, configure or leverage Spring Shell's messages so the user knows which option is invalid.

## Testing Conversion and Validation

Tests should cover the different boundaries rather than checking only a happy-path case.

| Scenario | Sample input | What to verify |
| --- | --- | --- |
| Successful conversion | `--year 2026` | Handler receives the integer value `2026` |
| Wrong type | `--year abc` | Conversion error occurs and the use case is not called |
| Invalid enum | `--format XML` | User receives a message listing supported values |
| Custom converter | `--code cus-123456` | Code is normalized and constructed as `CustomerCode` |
| Invalid code format | `--code customer-one` | Converter rejects it before calling the command handler |
| Constraint violation | `--age 15` | Validator reports out-of-range age and the service is not called |
| Valid input | Valid name, email, and age | Service is invoked once with the expected request |
| Business error | Valid code, but customer does not exist | Error is handled in the business layer and displayed appropriately |

For converters, test valid, invalid, empty, and whitespace-padded strings directly. For validators, test each constraint and cases with multiple violations. For commands, mock or spy on the application service to verify the service is not invoked when conversion or validation fails.

Integration tests should confirm that the converter is registered in the actual conversion service used by Spring Shell. An isolated unit test of a converter does not prove Spring Shell uses that converter when parsing commands.

## Common Design Mistakes

| Practice | Problem | How to adjust |
| --- | --- | --- |
| Accepting all parameters as `String` and re-parsing in services | Conversion logic is scattered and hard to standardize | Declare explicit parameter types or dedicated converters |
| Putting database queries inside converters | Converter depends on infrastructure and becomes unpredictable | Only convert format; check existence inside the use case |
| Calling the service first and validating afterward | Business logic may trigger side effects before detecting bad input | Validate the request before invoking the use case |
| Validating only in the command | Other adapters can bypass important rules | Enforce business invariants in the domain/application layer |
| Adding constraint annotations without a provider or method validation | Constraints are not enforced as expected | Check dependencies and validation activation mechanisms |
| Returning an error message while always exiting with a success code | Scripts may mistakenly assume the command succeeded | Map validation errors to appropriate exit codes |

## Workflow for New Commands

1. Determine the proper data type for each option and argument; prefer specific types over taking everything as strings.
2. Use a custom converter when input must be transformed into a domain type or follows custom parsing rules.
3. Create a request object representing the data the use case needs and declare independently verifiable constraints.
4. Perform validation before calling the application service; collect and present errors by field or option name.
5. Let the application service and domain model protect business rules that all adapters must obey.
6. Test success, conversion errors, validation errors, business errors, and verify the service is not invoked when input is rejected.

When type conversion and validation are placed properly, commands receive structured data, users understand how to correct bad input, and business logic starts only after data passes checks at the CLI boundary. This makes the execution flow easier to control in both interactive terminals and automated pipelines.
