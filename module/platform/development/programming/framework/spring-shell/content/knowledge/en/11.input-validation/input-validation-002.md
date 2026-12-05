# `@NotNull`, `@NotBlank`, `@Size`, and Required Data

A command needs to clearly specify which data users must provide and which data may be omitted. For example, when registering a customer, the customer code and display name must have values; notes can be omitted, but must not exceed a length limit. Spring Shell integrates Jakarta Bean Validation to check constraints placed on command parameters before invoking the handler method.

Three commonly used annotations are `@NotNull`, `@NotBlank`, and `@Size`. They check different conditions: whether a value exists, whether a string has actual non-whitespace content, and whether a length or size falls within bounds. Combining the right constraints allows a command to reject invalid data right at the command line interface and display errors tied to the corresponding option.

The main examples in this lesson use Spring Shell 4.x command annotations and the `jakarta.validation.constraints` package. Spring Shell 3.4.x also integrates Bean Validation, though it uses the legacy command declaration model such as `@ShellMethod` and `@ShellOption`.

## Preparing Bean Validation

Spring Shell needs the Bean Validation API along with an implementation to evaluate constraints. In a Spring Boot application, the standard approach is adding `spring-boot-starter-validation`; this starter brings Hibernate Validator and the necessary components onto the classpath.

Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Gradle:

```groovy
implementation("org.springframework.boot:spring-boot-starter-validation")
```

Let Spring Boot manage the dependency version via the project's BOM or dependency management. If the application does not use Spring Boot, declare the Jakarta Validation API and a compatible provider such as Hibernate Validator, and configure the integration according to the Spring environment in use.

Annotations in Jakarta Validation 3.x reside in the package:

```java
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
```

Do not mix the older Bean Validation `javax.validation.constraints.*` with `jakarta.validation.constraints.*` in modern Spring applications. The two packages belong to different API generations and are not directly interchangeable.

## Spring Shell Validates Constraints on Command Parameters

In Spring Shell 4.x, constraints placed on `@Command` method parameters are recognized and evaluated before the command method executes. If the data violates a constraint, Spring Shell reports the unmet constraint and does not invoke the business logic handler.

Minimal example:

```java
import jakarta.validation.constraints.Size;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class AccountCommands {

    private final AccountService accountService;

    public AccountCommands(AccountService accountService) {
        this.accountService = accountService;
    }

    @Command(name = "account change-password", description = "Change password")
    public String changePassword(
            @Option(longName = "password", required = true)
            @Size(min = 8, max = 40) String password) {

        accountService.changePassword(password);
        return "Password updated.";
    }
}
```

If a user enters a password shorter than 8 characters or longer than 40 characters, Spring Shell displays a validation error before invoking `changePassword(...)`. When writing commands that handle passwords or sensitive data, do not include the input value in success messages, logs, or terminal output.

Spring Shell 4.x enables constraint checking on command parameters automatically through its built-in integration. You do not need to add `@Validated` to a command class solely to activate this behavior. `@Validated` belongs to Spring's general AOP method validation mechanism, typically used for service methods; it is a separate mechanism requiring corresponding proxy/configuration.

## Distinguishing an Option's `required` from Validation Constraints

An option can be declared as required using `required = true`:

```java
@Option(longName = "code", required = true) String code
```

This is a command syntax rule. The parser requires the user to supply the `--code` option; if omitted, the command lacks sufficient input to proceed. Bean Validation constraints check the value after the parser has analyzed and converted the data.

| Mechanism | What Does It Check? | Error Example |
| --- | --- | --- |
| `@Option(required = true)` | Whether the user passed the required option | Omitting `--code` |
| `@NotNull` | Whether the bound Java value is non-`null` | Reference parameter receives `null` |
| `@NotBlank` | Whether the string has at least one non-whitespace character | `--name "   "` |
| `@Size` | Whether length or size is within the allowed range | Name exceeds the limit |

For data required by the CLI interface, use `required = true` so help output and the parser accurately reflect the input contract. Use Bean Validation to validate the actual content. Both mechanisms can be combined—for example, a required option that must also be a non-blank string of valid length.

If you use `@NotNull` on an option not marked `required`, an omitted value may be bound as `null` and rejected at the validation step. This still enforces presence at the Java value level, but the option metadata does not clearly indicate that the user must provide it. For commands that should report a missing option at the syntax stage, declare `required = true`.

## `@NotNull`: Value Must Not Be `null`

`@NotNull` applies to any data type. The constraint only checks whether a value is `null`; it does not reject empty strings, whitespace, numeric zero, or empty collections.

```java
@Command(name = "report show", description = "Show report")
public String show(
        @Option(longName = "report-id") @NotNull Long reportId) {
    return reportService.describe(reportId);
}
```

If the option is omitted and the `Long` parameter receives `null`, validation rejects the invocation. However, `@NotNull` does not replace checking whether the data is valid from a business standpoint. The value `0` is still non-null and passes `@NotNull`; if an identifier must be positive, add an appropriate numeric constraint or business rule.

### `@NotNull` Does Not Mean a String Has Content

For a `String` parameter, all of the following values pass `@NotNull`:

| Value | `@NotNull` Result | Reason |
| --- | --- | --- |
| `"Spring Shell"` | Valid | Non-`null` |
| `""` | Valid | An empty string is still an object |
| `"   "` | Valid | A whitespace-only string is still non-`null` |
| `null` | Invalid | Value is `null` |

Therefore, when validating names, emails, or user-entered text, `@NotNull` is usually insufficient. Use `@NotBlank` or combine constraints matching the field's rules.

### Use Wrapper Types When Null Checking Is Needed

Primitive types such as `long`, `int`, and `boolean` cannot hold `null`. Placing `@NotNull` on a primitive does not detect an omitted option because Java already has a primitive value after binding. When you need to distinguish an unprovided value from `0` or `false`, use a wrapper type such as `Long`, `Integer`, or `Boolean`, or mark the option as required.

```java
@Option(longName = "limit") @NotNull Integer limit
```

If `limit` is required by the CLI syntax, a clearer declaration is:

```java
@Option(longName = "limit", required = true) @NotNull Integer limit
```

In the second example, `required` checks whether the user supplied the option, while `@NotNull` documents the contract that the Java value must not be null. For a simple option, the two checks may overlap when input is missing; choose the declaration style matching the clarity your API requires.

## `@NotBlank`: String Must Have Real Content

`@NotBlank` applies only to `CharSequence`, including `String`. The value must be non-`null` and contain at least one non-whitespace character. Consequently, the constraint rejects both empty strings and strings consisting solely of spaces, tabs, or whitespace characters recognized by the validator.

```java
@Command(name = "customer rename", description = "Rename customer")
public String rename(
        @Option(longName = "code", required = true) @NotBlank String code,
        @Option(longName = "name", required = true) @NotBlank String name) {

    customerService.rename(code, name);
    return "Customer name updated.";
}
```

Values of `name` are evaluated as follows:

| Input | `@NotBlank` Result | Explanation |
| --- | --- | --- |
| `"Nguyen Van An"` | Valid | Contains letter characters |
| `" A "` | Valid | Contains a non-whitespace character |
| `""` | Invalid | Contains no characters |
| `"     "` | Invalid | Contains only whitespace |
| `null` | Invalid | No value |

`@NotBlank` does not automatically trim or normalize strings. If a user enters `"  An  "`, the method still receives the string with leading and trailing spaces unless the parser strips them. Decide whether to trim/normalize in a converter or application service according to the application's data rules.

### When to Choose `@NotBlank` Over `@NotNull`

For required text fields, `@NotBlank` is generally more appropriate because it covers both non-null and non-empty-content conditions. There is no need to place both `@NotNull` and `@NotBlank` on the same string just to forbid null; the two constraints overlap.

For non-string data, such as `Long`, `LocalDate`, or a value object, `@NotNull` is the appropriate choice. `@NotBlank` does not support those types.

## `@Size`: Limiting Length or Size

`@Size` checks that size falls within an inclusive range defined by `min` and `max`. The constraint supports:

- `CharSequence`: string length.
- `Collection`: number of elements.
- `Map`: number of key/value entries.
- Arrays: number of elements.

A `null` value is considered valid by `@Size`. Thus, if a field must have a value and must fall within size bounds, combine `@Size` with `@NotNull` or `@NotBlank` depending on the data type.

Example limiting a display name to 2 through 80 characters:

```java
@Option(longName = "display-name", required = true)
@NotBlank
@Size(min = 2, max = 80)
String displayName
```

For an optional note field, use only a maximum limit:

```java
@Option(longName = "note")
@Size(max = 250)
String note
```

If the user omits `--note` and the parameter receives `null`, `@Size` reports no error. If the user passes a note longer than 250 characters, validation rejects it. An empty string has size 0 and remains valid because `min` defaults to 0.

### `@Size` Does Not Validate Format

`@Size(min = 8, max = 40)` only checks the number of characters in the string. It does not ensure the string has uppercase letters, lowercase letters, digits, special characters, or valid email structure. If those conditions are required, combine appropriate constraints such as `@Pattern`, `@Email`, or a custom constraint.

Similarly, `@Size` on a collection only counts elements; it does not check whether individual elements are null or contain valid content. Element constraints can be combined with type-use annotations when needed, such as `List<@NotBlank String>` inside a validated DTO.

## Combining the Three Constraints for Required Data

Choose constraints based on data semantics rather than attaching all three annotations to every parameter.

| Requirement | Appropriate Declaration | Notes |
| --- | --- | --- |
| A reference object must not be null | `@NotNull Long id` | Applies to any type, does not check for value 0 |
| Required string with content | `@NotBlank String name` | Forbids null, empty, and whitespace-only |
| Required string with content and length limits | `@NotBlank @Size(min = 2, max = 80) String name` | Forbids blank strings and enforces size limits |
| Optional string, if present at most 250 chars | `@Size(max = 250) String note` | Null is valid |
| Required collection with 1 to 5 elements | `@NotNull @Size(min = 1, max = 5) List<?> values` | Validate individual elements separately if needed |
| Option must be entered by the user | `@Option(required = true)` | Checks presence in the parser |

### Complete Example: Customer Registration

The following command requires code and name while allowing an optional note:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @Command(name = "customer register", description = "Register a customer")
    public String register(
            @Option(longName = "code", required = true,
                    description = "Customer code")
            @NotBlank(message = "Customer code must not be blank")
            @Size(min = 6, max = 20,
                    message = "Customer code must be between 6 and 20 characters long")
            String code,

            @Option(longName = "name", required = true,
                    description = "Display name")
            @NotBlank(message = "Customer name must not be blank")
            @Size(min = 2, max = 80,
                    message = "Customer name must be between 2 and 80 characters long")
            String name,

            @Option(longName = "note", description = "Optional note")
            @Size(max = 250,
                    message = "Note must not exceed 250 characters")
            String note) {

        customerService.register(code, name, note);
        return "Registered customer " + code;
    }
}
```

Valid invocations:

```text
customer register --code CUS-123456 --name "Nguyen Van An"
customer register --code CUS-123456 --name "Nguyen Van An" --note "Enterprise customer"
```

Rejected cases:

```text
# Missing required option
customer register --name "Nguyen Van An"

# Whitespace-only name
customer register --code CUS-123456 --name "   "

# Code too short
customer register --code C1 --name "An"

# Note exceeds limit
customer register --code CUS-123456 --name "Nguyen Van An" --note "<content longer than 250 characters>"
```

When `--code` is missing, the parser reports that a required option was not supplied. When the option is present but its value is a blank string or invalid length, Bean Validation reports the corresponding constraint. In both cases, `customerService.register(...)` is not called.

## Validation Order and Reading Errors

For a command with validation annotations, the processing flow can be understood as follows:

```mermaid
flowchart TD
    A[Enter command] --> B[Parser checks syntax and required options]
    B --> C[Binding and type conversion]
    C --> D[Evaluate Bean Validation constraints]
    D --> E{All constraints valid?}
    E -- No --> F[Display error tied to parameter/option]
    F --> G[Do not invoke command method]
    E -- Yes --> H[Invoke command method]
    H --> I[Invoke application service]
```

For example, if `--name` is a required option:

- Omitting `--name`: parser syntax/required error.
- Passing `--name ""`: the option is present, but `@NotBlank` rejects the value.
- Passing `--name "A"`: `@NotBlank` passes, but `@Size(min = 2)` rejects it.
- Passing `--name "An"`: both constraints pass.

Spring Shell displays unmet constraints before the command executes. Spring Shell 4.0.4 documentation illustrates validation errors with the option name, constraint message, and `USAGE_ERROR` status. When invoking from scripts, check the process exit code rather than only searching for error strings in the output.

## Customizing Validation Messages

Constraints support a `message` attribute to replace the default message:

```java
@NotBlank(message = "Please enter customer name")
@Size(max = 80, message = "Customer name must not exceed 80 characters")
String name
```

Messages should clearly state which field is invalid and how the user needs to adjust it. Do not include sensitive values in messages. For multi-language applications, you can use message keys:

```java
@NotBlank(message = "{customer.name.required}")
@Size(max = 80, message = "{customer.name.max-size}")
String name
```

Place the corresponding entries in `ValidationMessages.properties` or a resource bundle configured for Bean Validation:

```properties
customer.name.required=Please enter customer name.
customer.name.max-size=Customer name must not exceed 80 characters.
```

Spring Boot can integrate with the application's `MessageSource` when resolving parameterized messages. Test message bundles with real locales to ensure CLI users see messages in the expected language and format.

## Command Validation vs. Business Logic Validation

Constraints on command parameters protect the CLI input boundary. They help users fix mistakes early, but do not replace rules that every invocation channel must obey.

For example, `@Size(max = 80)` on a display name is an appropriate interface check. If a REST API or background job can also create customers, the name limit still needs protection in the application/domain layer or on a shared request object. Similarly, `@NotNull` does not prove a customer code exists, and `@NotBlank` does not prove the caller has permission to register customers.

Divide responsibilities clearly:

- Parser and `required = true`: check whether the user supplied required options according to syntax.
- Bean Validation on command parameters: check nullability, blank strings, and size limits before invoking the command method.
- Application service/domain: check business rules such as whether a code already exists, execution permissions, account status, or limits based on existing data.

For critical operations, do not rely solely on command-level validation because business logic may be called from other adapters. Keep critical invariants in the shared application layer.

## Testing Constraints

Tests should verify both boundary values and that the command does not invoke business logic when data is invalid.

| Constraint | Valid Values | Invalid Values |
| --- | --- | --- |
| `@NotNull` | Any non-null object | `null` |
| `@NotBlank` | `"An"`, `" Nguyen "` | `null`, `""`, `"   "` |
| `@Size(min = 2, max = 5)` on String | Length 2, 3, 4, or 5 | Length 0, 1, or greater than 5 |
| `@Size(max = 3)` on Collection | 0 to 3 elements | 4 or more elements |
| `@Size(max = 3)` with null value | Valid | No null case is rejected by `@Size` alone |

Include unit tests for business logic and Spring Shell integration tests for parsing/validation. Important test cases include:

1. Omit an option marked `required = true` and verify the parser rejects it.
2. Pass an empty string and a whitespace-only string to a `@NotBlank` parameter.
3. Pass strings of length equal to `min`, equal to `max`, shorter than `min`, and longer than `max`.
4. Omit an optional `@Size` option and verify null is accepted.
5. Pass null to a `@NotNull` parameter and verify validation fails.
6. Use a mock/spy to verify the application service is not called when the parser or validation rejects input.

Example unit test directly using `Validator`:

```java
@Test
void rejectsBlankCustomerName() {
    Set<ConstraintViolation<CustomerInput>> violations =
            validator.validate(new CustomerInput("   ", "CUS-123456"));

    assertTrue(violations.stream()
            .anyMatch(v -> v.getPropertyPath().toString().equals("name")));
}
```

This example assumes `CustomerInput` has constraints on its `name` property. For command methods, also write integration tests that execute commands through Spring Shell to verify that parameter annotations are actually enforced by the framework.

## Common Mistakes

| Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Using `@NotNull` to forbid empty strings | An empty string is not null | Use `@NotBlank` |
| Using `@Size` to require a value | `@Size` accepts null | Combine with `@NotNull` or `@NotBlank` |
| Assuming `@NotBlank` trims strings automatically | The constraint only checks, it does not normalize values | Trim/normalize in a converter or application service |
| Using `@NotBlank` on `Long` | The constraint only supports `CharSequence` | Use `@NotNull` for reference types |
| Using `@NotNull` on primitives to detect missing options | Primitives cannot be null | Use a wrapper type or `required = true` |
| Using `@NotNull` without marking the option required | Help output does not clearly show input is required | Use `@Option(required = true)` for CLI-required data |
| Assuming constraints run without a provider | Annotations become mere metadata without an implementation | Add a Bean Validation provider and run integration tests |
| Validating only in commands and skipping business rules | Other adapters can bypass the rules | Keep invariants in the application/domain layer |

## Workflow for Declaring Required Data

1. Identify which options users must provide; set `required = true` so the parser and help output reflect this.
2. Choose appropriate Java types; use wrapper types when null needs to be represented.
3. For required strings, use `@NotBlank`; for required reference values, use `@NotNull` when null checking is needed.
4. Use `@Size` to limit string length, collection element count, map entry count, or array length.
5. Combine constraints when needed, such as `@NotBlank @Size(min = 2, max = 80)`.
6. Write clear messages without exposing sensitive data.
7. Test missing options, null, blank strings, boundary values, and verify business logic does not run when validation fails.

When you clearly understand the differences between `required`, `@NotNull`, `@NotBlank`, and `@Size`, commands can accurately describe the input data they expect. The parser ensures required syntax is provided; Bean Validation checks bound values; and the application service continues to enforce application business rules.

## References

- [Option Validation – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Validation – Spring Boot 4.x](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Java Bean Validation – Spring Framework 7](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Jakarta Validation 3.1 Specification](https://jakarta.ee/specifications/bean-validation/3.1/jakarta-validation-spec-3.1.html)
- [Jakarta `@NotNull` API](https://jakarta.ee/specifications/bean-validation/3.1/apidocs/jakarta/validation/constraints/NotNull.html)
- [Jakarta `@NotBlank` API](https://jakarta.ee/specifications/bean-validation/3.1/apidocs/jakarta/validation/constraints/NotBlank.html)
- [Jakarta `@Size` API](https://jakarta.ee/specifications/bean-validation/3.1/apidocs/jakarta/validation/constraints/Size.html)
