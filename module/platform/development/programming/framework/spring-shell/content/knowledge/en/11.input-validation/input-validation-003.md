# `@Min`, `@Max`, `@Pattern`, and Value Range Constraints

A Spring Shell command may receive syntactically valid data that is still invalid under business rules. For example, the parser successfully converts the string `0` to an integer, yet a pagination command requires the record count to be greater than 0. Similarly, the string `abc-123` can be accepted as a `String`, yet fail to match the region code format required by the application.

Spring Shell integrates Bean Validation to check constraints on command parameters before calling the handler method. Annotations such as `@Min`, `@Max`, and `@Pattern` let you express numeric bounds and string formats right where inputs are declared. When rules involve more complex domain logic, you can add custom constraints or validate inside a service.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish syntax errors, type conversion errors, and validation errors.
- Use `@Min` and `@Max` to constrain numeric values with inclusive bounds.
- Use `@Pattern` to validate string formats with regular expressions.
- Combine `@NotNull` and `@NotBlank` with other constraints when input is required.
- Choose `@DecimalMin` and `@DecimalMax` for decimal value ranges.
- Design domain constraints using custom constraints or service validation.
- Unit-test constraints independently and verify that Spring Shell rejects invalid input before running commands.

## 1. Where Does Validation Sit in Command Processing?

A command line passes through multiple steps before the command method is invoked:

```mermaid
flowchart TD
    A[User enters command] --> B[Parser identifies command and options]
    B --> C[Converter converts tokens to Java types]
    C --> D[Bean Validation checks constraints]
    D --> E[Additional business rule checks]
    E --> F[Command method executes]
    B -->|Invalid syntax| X[Parse error]
    C -->|Conversion fails| Y[Conversion error]
    D -->|Constraint violated| Z[Validation message]
    E -->|Business rule violated| W[Business error]
```

Consider a command accepting `--limit` as an `Integer`:

```text
report list --limit abc
```

The parser can recognize `--limit` and the value `abc`, but the converter cannot convert `abc` to `Integer`. This is a type conversion error; `@Min` does not even get a chance to run.

In the case of:

```text
report list --limit 0
```

The value `0` converts to an integer successfully. If the parameter has `@Min(1)`, Bean Validation detects the violation and prevents the command method from running.

With:

```text
report list --limit 20
```

The value passes both conversion and the numeric constraint, so the command can proceed to execute, provided other conditions are also valid.

Spring Shell 3.x integrates Bean Validation and checks constraints on command parameters before executing the method. Thus, constraints both protect input and document the command contract. [Spring Shell 3.4 Validation Documentation](https://docs.spring.io/spring-shell/reference/3.4/options/validation.html).

## 2. Preparing the Bean Validation Provider

Bean Validation API annotations only describe constraints. To evaluate them, the application needs an implementation such as Hibernate Validator on the classpath.

In a Spring Boot 3.x application, the standard dependency is `spring-boot-starter-validation`:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

When using Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-validation'
```

Spring Boot manages compatible versions through dependency management. You do not need to pin a separate version if your project already uses the appropriate Spring Boot dependency management. This starter provides the API along with Hibernate Validator as the provider. [Spring Boot 3.4 — Validation](https://docs.spring.io/spring-boot/3.4/reference/io/validation.html).

Spring Shell requires a Bean Validation provider to enforce constraints. Adding only `jakarta.validation.constraints.*` imports without a provider may compile, but there will be no implementation to validate data at runtime.

Spring Boot 3 and Spring Shell 3.x use the `jakarta.validation` namespace. Older applications based on Spring Boot 2 or earlier Spring Shell versions may use `javax.validation`; do not mix the two package hierarchies in the same application.

## 3. Using `@Min` and `@Max` for Numeric Values

`@Min` specifies the minimum accepted value, while `@Max` specifies the maximum accepted value. Both are inclusive:

- `@Min(1)` accepts 1 and any greater value.
- `@Max(100)` accepts 100 and any lesser value.
- Combining `@Min(1)` and `@Max(100)` creates a value range from 1 to 100.

Example limiting record count in a command:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(command = "report list", description = "List reports")
    public String list(
            @Option(longNames = "limit", defaultValue = "50",
                    description = "Maximum number of records")
            @Min(value = 1, message = "limit must be greater than or equal to {value}")
            @Max(value = 500, message = "limit must not exceed {value}")
            Integer limit) {
        return "Showing up to " + limit + " reports.";
    }
}
```

The example assumes the application runs with Spring Boot and the Spring Shell starter so that command beans are registered via Boot auto-configuration. If managing the Spring context manually, register command targets according to Spring Shell's annotation model, such as via `@EnableCommand` or `@CommandScan`.

The following commands illustrate the results:

```text
shell:> report list --limit 20
Showing up to 20 reports.

shell:> report list --limit 0
The following constraints were not met:
--limit : limit must be greater than or equal to 1

shell:> report list --limit 700
The following constraints were not met:
--limit : limit must not exceed 500
```

Exact messages may vary by result handler, version, and message bundle. The key point is that the command method is not invoked when a parameter violates a constraint.

### 3.1. Appropriate Data Types

`@Min` and `@Max` support numeric types such as `byte`, `short`, `int`, `long`, their wrapper counterparts, `BigInteger`, and `BigDecimal`. They do not support `float` or `double` because binary floating-point representation errors can make boundary comparisons unreliable.

For decimal numbers or monetary domains requiring exact decimal string bounds, use `@DecimalMin` and `@DecimalMax`. Pair them with `BigDecimal` and avoid `float` or `double` for monetary amounts when business logic requires exact comparisons.

### 3.2. Are Bounds Inclusive or Exclusive?

`@Min` and `@Max` always check bounds inclusively. For example, `@Min(10)` accepts 10. If business logic requires greater than 10, you can set `@Min(11)` for integer types or use an appropriate constraint for decimal ranges.

With `@DecimalMin` and `@DecimalMax`, the `inclusive` attribute lets you choose whether the boundary value itself is included:

```java
@DecimalMin(value = "0.00", inclusive = false)
@DecimalMax(value = "100.00", inclusive = true)
BigDecimal percentage
```

This example accepts values strictly greater than 0 and less than or equal to 100.

## 4. Using `@Pattern` to Validate String Format

`@Pattern` checks whether a `CharSequence` value matches a regular expression. This constraint suits identifiers, region codes, product codes, environment names, or any string with a stable format.

For example, an order code structured as two uppercase letters, a hyphen, and four digits:

```java
import jakarta.validation.constraints.Pattern;

@Command(command = "order show")
public String show(
        @Option(longNames = "code", required = true,
                description = "Order code, e.g. AB-1234")
        @Pattern(
                regexp = "^[A-Z]{2}-\\d{4}$",
                message = "code must match the format AA-1234")
        String code) {
    return "Viewing order " + code;
}
```

Evaluated values:

| Value | Result | Reason |
|---|---|---|
| `AB-1234` | Valid | Two uppercase letters and four digits |
| `VN-0007` | Valid | Correct structure |
| `ab-1234` | Invalid | Lowercase letters are not allowed |
| `ABC-1234` | Invalid | Contains three letters |
| `AB1234` | Invalid | Missing hyphen |
| `AB-12` | Invalid | Fewer than four digits |

In tests, include boundary cases such as `AB-0000`, `AB-9999`, empty strings, and `null` to verify both formatting rules and requiredness. In the example above, `AB-0000` and `AB-9999` are structurally valid; if the sequence number must fall within a narrower range, add a numeric constraint or business check after parsing.

Regular expressions in Java require escaping backslashes. Thus, `\d` in regex is written as `\\d` inside a Java string literal. The `^` and `$` anchors pin the pattern to the start and end of the string, ensuring the entire expected format is matched.

### 4.1. `@Pattern` Does Not Replace Required Checks

According to the Bean Validation specification, constraints like `@Pattern`, `@Min`, and `@Max` treat `null` as valid. They validate format or bounds when a value is present; they do not enforce that a value must be provided.

If a string must contain content, combine with `@NotBlank`:

```java
@NotBlank(message = "code must not be blank")
@Pattern(regexp = "^[A-Z]{2}-\\d{4}$",
         message = "code must match the format AA-1234")
String code
```

`@NotBlank` rejects `null`, empty strings, and whitespace-only strings. `@NotNull` only rejects `null`; it still accepts empty strings. Choose constraints matching the actual business semantics.

### 4.2. Regex Should Describe Structure, Not All Business Logic

Regex is useful for well-defined structural formats. Avoid writing overly complex expressions trying to enforce every business rule.

For example, a regex can verify a product code starts with `PRD-` followed by six digits. However, whether that code exists in the database, belongs to the current warehouse, or whether the user has access permissions are rules that belong in the business layer.

## 5. Combining Multiple Constraints on One Parameter

A single parameter may require several simultaneous conditions. For instance, an environment code must:

- Be provided.
- Contain only lowercase letters, digits, and hyphens.
- Be between 3 and 20 characters long.
- Start with a letter.

You can combine `@NotBlank`, `@Size`, and `@Pattern`:

```java
@NotBlank(message = "environment must not be blank")
@Size(min = 3, max = 20,
      message = "environment must be between 3 and 20 characters long")
@Pattern(regexp = "^[a-z][a-z0-9-]*$",
         message = "environment must start with a lowercase letter and contain only lowercase letters, digits, or -")
String environment
```

Each constraint checks one aspect. This combination is far easier to read and maintain than one monolithic regex trying to express length, character set, and requiredness all at once.

Complete command example:

```java
@Component
public class EnvironmentCommands {

    @Command(command = "environment select")
    public String select(
            @Option(longNames = "name", required = true)
            @NotBlank
            @Size(min = 3, max = 20)
            @Pattern(regexp = "^[a-z][a-z0-9-]*$")
            String name) {
        return "Selected environment " + name;
    }
}
```

`required = true` controls whether the option is passed according to the command syntax. `@NotBlank` validates the content after binding. These two layers complement each other: an option can be present yet contain only whitespace.

## 6. Distinguishing Syntax Limits from Business Value Domains

Not every value domain is merely a numeric range or a string pattern.

| Requirement | Appropriate Representation |
|---|---|
| Page number from 1 to 500 | `@Min(1)` and `@Max(500)` |
| Ratio greater than 0 and at most 100 | `@DecimalMin` and `@DecimalMax` |
| Order code matching `AB-1234` | `@Pattern` |
| Environment name non-empty and up to 20 chars | `@NotBlank` and `@Size(max = 20)` |
| Status limited to `NEW`, `ACTIVE`, `CLOSED` | Enum, custom constraint, or set check |
| End date must be after start date | Cross-field validation or class-level constraint |
| User may only act on authorized warehouses | Business validation and authorization in service |
| Order quantity must not exceed current stock | Business validation based on live data |

`@Min`, `@Max`, and `@Pattern` are static constraints. They fit rules independent of changing system state. Conditions such as inventory levels, access permissions, account limits, or order statuses must be checked in the business layer because state may change between command entry and execution.

## 7. Creating Custom Constraints for Domain-Specific Rules

When a rule is reusable and fits Bean Validation, you can create a custom annotation paired with a `ConstraintValidator`.

For example, the application only permits page sizes from the set `10`, `25`, `50`, or `100`:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;

import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.FIELD;
import static java.lang.annotation.ElementType.PARAMETER;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Constraint(validatedBy = AllowedPageSizeValidator.class)
@Target({ FIELD, PARAMETER })
@Retention(RUNTIME)
public @interface AllowedPageSize {

    String message() default "page size must be 10, 25, 50, or 100";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
```

Corresponding validator:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

import java.util.Set;

public class AllowedPageSizeValidator
        implements ConstraintValidator<AllowedPageSize, Integer> {

    private static final Set<Integer> ALLOWED = Set.of(10, 25, 50, 100);

    @Override
    public boolean isValid(Integer value, ConstraintValidatorContext context) {
        return value == null || ALLOWED.contains(value);
    }
}
```

The new constraint can be used in a command:

```java
@Command(command = "customer list")
public String list(
        @Option(longNames = "page-size", defaultValue = "25")
        @AllowedPageSize Integer pageSize) {
    return "Page size: " + pageSize;
}
```

The validator returns `true` for `null` to follow the principle that constraints do not enforce requiredness themselves. If the parameter must not be null, combine with `@NotNull`. When using a default value, make sure the default also belongs to the valid set.

Custom constraints work well when a rule is reused across multiple commands or classes. If a rule applies to a single operation and depends on current data, a service validation call is usually clearer and better aligned with separation of concerns.

## 8. Command Validation vs. Service Validation

Spring Shell checks Bean Validation on command parameters before invoking the method. This rejects bad input early and ties error messages to option names.

However, a business service may be called from multiple places: commands, schedulers, REST APIs, or other components. Core rules should not be enforced only in commands because other callers can bypass the CLI layer.

You can structure this in two layers:

```java
@Component
public class OrderCommands {

    private final OrderService orderService;

    public OrderCommands(OrderService orderService) {
        this.orderService = orderService;
    }

    @Command(command = "order reserve")
    public String reserve(
            @Option(longNames = "quantity", required = true)
            @Min(1) @Max(100) Integer quantity,
            @Option(longNames = "warehouse", required = true)
            @NotBlank String warehouse) {
        orderService.reserve(quantity, warehouse);
        return "Order reservation request accepted.";
    }
}
```

The service continues checking rules that depend on system state:

```java
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    public void reserve(Integer quantity, String warehouse) {
        if (!warehouseExists(warehouse)) {
            throw new IllegalArgumentException("Warehouse does not exist.");
        }
        if (quantity > availableStock(warehouse)) {
            throw new IllegalStateException("Quantity exceeds available stock.");
        }

        // Perform reservation within an appropriate transaction.
    }

    private boolean warehouseExists(String warehouse) {
        return true;
    }

    private int availableStock(String warehouse) {
        return 50;
    }
}
```

The `warehouseExists` and `availableStock` methods in this example merely illustrate data lookups. In a real application, the service uses an appropriate repository or client and executes updates inside a transaction.

Here, the command validates static input bounds: quantity from 1 to 100 and a non-blank warehouse name. The service validates time-varying state: whether the warehouse exists and whether sufficient stock remains.

If you want to use Bean Validation to protect service methods, Spring Boot supports method validation when a provider is on the classpath and the target class is annotated with `@Validated`. This is Spring's AOP mechanism for bean methods; it is distinct from Spring Shell automatically validating command parameters prior to execution. [Spring Boot — Method Validation](https://docs.spring.io/spring-boot/3.4/reference/io/validation.html).

## 9. Error Messages and User Experience

When validation fails, Spring Shell can display the list of unmet constraints without invoking the command. Example from the Spring Shell documentation:

```text
shell:> change-password hello
The following constraints were not met:
    --password : size must be between 8 and 40
Error while executing command change-password: USAGE_ERROR
```

A helpful message should indicate:

- Which option or parameter is invalid.
- What condition is required.
- Valid values or range if concisely expressible.
- How to correct the input.

You can customize the message directly in the annotation:

```java
@Min(value = 1, message = "page must start from 1")
@Max(value = 500, message = "page must not exceed 500")
Integer page
```

For reusable messages, place them in a resource bundle and use Bean Validation message templates. For instance, `message = "{report.limit.min}"` allows managing message text in a properties file rather than hardcoding it in code.

Never include secret values in error messages. For passwords, tokens, or credentials, avoid echoing invalid input to the terminal or logs. Messages should explain the constraint without exposing sensitive data.

## 10. Testing Constraints

Test at two levels: individual constraints and commands executed through Spring Shell.

### 10.1. Testing Bean Validation Directly

You can use `Validator` to verify constraints on method parameters via `ExecutableValidator`:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import jakarta.validation.Validation;
import jakarta.validation.Validator;
import jakarta.validation.executable.ExecutableValidator;

import java.lang.reflect.Method;

import org.junit.jupiter.api.Test;

class ReportCommandsValidationTests {

    private final Validator validator =
            Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void acceptsLimitInsideRange() throws Exception {
        ReportCommands commands = new ReportCommands();
        Method method = ReportCommands.class.getMethod("list", Integer.class);
        ExecutableValidator executable = validator.forExecutables();

        var violations = executable.validateParameters(
                commands, method, new Object[] { 20 });

        assertTrue(violations.isEmpty());
    }

    @Test
    void rejectsLimitBelowMinimum() throws Exception {
        ReportCommands commands = new ReportCommands();
        Method method = ReportCommands.class.getMethod("list", Integer.class);
        ExecutableValidator executable = validator.forExecutables();

        var violations = executable.validateParameters(
                commands, method, new Object[] { 0 });

        assertFalse(violations.isEmpty());
    }
}
```

This example verifies constraints using the Bean Validation API directly. In real tests, construct `ReportCommands` with your project's actual constructor and dependencies. You can reuse a `ValidatorFactory` across a test suite and close it afterward.

### 10.2. Testing Through the Spring Shell Runtime

Testing `Validator` alone does not prove the command is registered or that Spring Shell renders errors properly. Add integration tests that send commands through the runtime to verify:

1. Valid input invokes the command method.
2. Input violating `@Min` or `@Max` does not invoke the service.
3. Malformed strings are rejected by `@Pattern`.
4. Missing required options are handled properly.
5. Error messages identify the appropriate option and constraint.
6. Default values are tested and always fall within valid bounds.

Example test matrix for a pagination command:

| Input | Expected Outcome |
|---|---|
| `--limit 1` | Valid at lower bound |
| `--limit 500` | Valid at upper bound |
| `--limit 0` | Violates `@Min(1)` |
| `--limit 501` | Violates `@Max(500)` |
| `--limit abc` | Conversion error before validation |
| Omit `--limit`, default is 50 | Valid if default satisfies constraints |

## 11. Common Mistakes

### Using `@Min` Without Checking Requiredness

`@Min` accepts `null`. If the parameter is required, combine with `@NotNull` or use the option's `required` rule alongside appropriate constraints.

### Assuming `@Pattern` Rejects Empty Strings in All Cases

`@Pattern` accepts `null`; a regex might not match an empty string, yet it does not replace `@NotBlank`. Use `@NotBlank` if the string must contain content.

### Placing `@Min` on a Numeric String

`@Min` applies to supported numeric types and does not parse strings automatically. Declare the parameter as `Integer`, `Long`, or `BigDecimal`, or use a converter before validation.

### Using `@Min` and `@Max` for Decimals Without Considering Precision

For currency or percentages, use `BigDecimal` with `@DecimalMin` and `@DecimalMax` to represent exact decimal ranges.

### Trying to Use Regex for System-Dependent Data

Regex cannot verify whether a code exists in a database or whether a user has permission. Put those checks in the appropriate service or repository.

### Validating Only in Commands

Services can be called from many entry points. Core business rules must be protected in the service or domain layer, not solely in the CLI.

### Annotations Present but Validation Does Not Run

Verify that a Bean Validation provider is on the classpath, imports use `jakarta.validation`, and commands run through a Spring Shell runtime with validation integrated.

### Overly Technical Error Messages

Messages like “must match regular expression” offer little help to users. Use messages describing the expected format, such as “code must match the format AA-1234”.

## 12. Value Range Design Checklist

- [ ] Distinguished parse errors, conversion errors, Bean Validation errors, and business errors.
- [ ] Added an appropriate Bean Validation provider.
- [ ] Used `@Min` and `@Max` for integer ranges with inclusive bounds.
- [ ] Used `@DecimalMin` and `@DecimalMax` for decimal ranges.
- [ ] Used `@Pattern` for stable string formats.
- [ ] Combined `@NotNull` or `@NotBlank` when values are required.
- [ ] Default values also satisfy all constraints.
- [ ] Regexes have tests for valid, invalid, and boundary inputs.
- [ ] Rules depending on live state are checked inside services.
- [ ] Error messages clearly state how to fix input without leaking secrets.
- [ ] Added unit tests for constraints and integration tests for command runtime execution.

## 13. Self-Check

**Question 1.** Does `@Min(1)` accept `null`?

**Answer hint:** Yes. Constraints such as `@Min`, `@Max`, and `@Pattern` do not require a value to be non-null on their own. Use `@NotNull` if the parameter is required.

**Question 2.** Why is `--limit abc` not a `@Min` error?

**Answer hint:** Because `abc` cannot be converted to a numeric type. The error occurs at the conversion step before Bean Validation checks bounds.

**Question 3.** Does `@Min(10)` accept 10?

**Answer hint:** Yes. `@Min` and `@Max` are inclusive of boundary values.

**Question 4.** Why is `@NotBlank` needed alongside `@Pattern` for a required code?

**Answer hint:** `@Pattern` does not reject null. `@NotBlank` ensures the string is provided and contains at least one non-whitespace character.

**Question 5.** Where should the rule “order quantity must not exceed current stock” be placed?

**Answer hint:** In the service or domain layer because the condition depends on live data and must be enforced for all callers, not just the CLI.

## Conclusion

`@Min` and `@Max` constrain numeric ranges with inclusive bounds; `@Pattern` checks strings against regular expressions. When input is required, combine with `@NotNull` or `@NotBlank`. For decimal values, use `@DecimalMin` and `@DecimalMax` to represent exact bounds.

Spring Shell integrates Bean Validation to check command parameters before invoking methods. However, input validation only addresses static rules. Conditions depending on live data, permissions, or system state belong in the service/domain layer. Properly separating parsing, conversion, constraints, and business rules yields clear error messages, accurate tests, and consistent core rules across the CLI and other callers.

## References

- [Spring Shell 3.4 — Validation](https://docs.spring.io/spring-shell/reference/3.4/options/validation.html)
- [Spring Shell 4.0.4 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Boot 3.4 — Validation](https://docs.spring.io/spring-boot/3.4/reference/io/validation.html)
- [Jakarta Bean Validation — Specification](https://jakarta.ee/specifications/bean-validation/3.0/)
