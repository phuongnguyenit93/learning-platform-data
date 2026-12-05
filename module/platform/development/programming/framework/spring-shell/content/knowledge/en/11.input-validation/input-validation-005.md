# Cross-Option Constraints Across Multiple Options

A command can accept multiple options whose individual values are valid, yet whose combination is invalid. For example, `--from` and `--to` are both valid dates, but the end date precedes the start date; `--username` has a value while `--password` is omitted; or the user passes two mutually exclusive input sources at the same time.

This is **cross-validation** (cross-field or cross-option validation). In Spring Shell 4.x, you can check this directly inside the command method, group options into an object and apply Bean Validation, or use Jakarta Bean Validation cross-parameter constraints when validating a method signature. The key requirement is completing combination checks before executing operations with side effects such as writing files, updating a database, or calling external systems.

## 1. What Is Cross-Validation?

Single-parameter validation checks one value independently. Cross-validation checks relationships between two or more values.

| Constraint Type | Example | Condition to Check |
|---|---|---|
| Ordering | `--from`, `--to` | End date must not precede start date |
| Dependent pair | `--username`, `--password` | If username is present, password must be present and vice versa |
| Mutual exclusion | `--file`, `--stdin` | Only one input source may be chosen |
| At least one value | `--email`, `--phone` | At least one contact channel must be provided |
| Combined limit | `--cpu`, `--memory` | Total requested resources do not exceed quota |
| Min/max relationship | `--min-price`, `--max-price` | Minimum value must not exceed maximum value |
| Flag dependency | `--encrypt`, `--key-file` | Enabling encryption requires providing a key file |

For example, each option in the following command converts to `LocalDate` cleanly:

```text
report-export --from=2026-12-20 --to=2026-12-01
```

Yet this date combination does not form a valid date range. `@Past`, `@Future`, or any single-parameter constraint cannot express the relationship between the two dates. A step checking both values together is required.

## 2. Distinguishing Per-Option Checks from Combination Checks

Suppose a search command accepts two bounds:

```text
product-search --min-price=100 --max-price=500
```

Each option can be validated with independent constraints:

```java
import java.math.BigDecimal;

import jakarta.validation.constraints.DecimalMin;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "product-search", description = "Search products")
public String search(
        @Option(longName = "min-price") @DecimalMin("0.00") BigDecimal minPrice,
        @Option(longName = "max-price") @DecimalMin("0.00") BigDecimal maxPrice) {
    // Search products
    return "Searching products";
}
```

The two `@DecimalMin` constraints only guarantee each value is non-negative. They still accept `--min-price=500 --max-price=100`, even though the price range is invalid.

Rules can be divided into two layers:

1. **Per-parameter validation:** data types, required values, lengths, numeric bounds, formats, or enum members.
2. **Combination validation:** relationships between options, dependent states, mutually exclusive choices, and aggregate business rules.

Keep simple constraints directly on parameters close to the data they check. Place rules spanning multiple values somewhere all of those values are visible together.

## 3. Simple Approach: Checking Directly in the Command Method

If a rule applies to only one command and has few branches, checking directly is the easiest approach to read.

Example of a date-range report export command:

```java
import java.time.LocalDate;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(name = "report-export", description = "Export a report")
    public String export(
            @Option(longName = "from", required = false) LocalDate from,
            @Option(longName = "to", required = false) LocalDate to) {

        if ((from == null) != (to == null)) {
            throw new IllegalArgumentException(
                    "Provide both --from and --to, or omit both.");
        }

        if (from != null && to.isBefore(from)) {
            throw new IllegalArgumentException(
                    "--to must be on or after --from.");
        }

        // Call the report service only after validating the option pair.
        return "Exporting report";
    }
}
```

Valid invocations:

```text
report-export
report-export --from=2026-12-01 --to=2026-12-20
```

In this example, `LocalDate` is entered in ISO `yyyy-MM-dd` format, such as `2026-12-01`. Document the date format in `description` or help text so users do not have to guess.

Invalid invocations:

```text
report-export --from=2026-12-01
report-export --to=2026-12-20
report-export --from=2026-12-20 --to=2026-12-01
```

The expression `(from == null) != (to == null)` catches cases where only one of the two options is supplied. The `to.isBefore(from)` check runs only when both dates are present, preventing any `null` dereference error.

The advantage of this approach is readability without creating extra constraint annotations. When the same rule is shared across multiple commands or requires structured error reporting, extract the rule into a dedicated object.

## 4. Grouping Options into an Object to Validate Together

A scalable way to organize options is creating a request object holding related options. This object represents a complete set of choices for a command, such as `DateRangeOptions`, `SearchFilter`, or `ImportOptions`.

Example record:

```java
import java.time.LocalDate;

public record DateRangeOptions(
        LocalDate from,
        LocalDate to) {
}
```

The command accepts options and builds the record:

```java
@Command(name = "report-export", description = "Export a report")
public String export(
        @Option(longName = "from") LocalDate from,
        @Option(longName = "to") LocalDate to) {

    DateRangeOptions options = new DateRangeOptions(from, to);
    validateDateRange(options);

    return reportService.export(options);
}
```

Benefits of a request object:

- Names a cohesive group of related options.
- Allows validating combinations independently of the command method signature.
- Reuses rules across multiple commands or inside services.
- Simplifies unit testing valid and invalid combinations.

This object should hold input data and validation rules. Avoid putting file-writing or API-calling logic inside its validator.

## 5. Using Bean Validation Class-Level Constraints

Jakarta Bean Validation supports class-level constraints. Such a constraint receives the entire object, allowing it to compare multiple properties simultaneously. This is a strong choice when you want to declare combination rules via annotations and reuse them across layers.

### Step 1: Declare the Annotation

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import jakarta.validation.Constraint;
import jakarta.validation.Payload;

@Documented
@Constraint(validatedBy = DateRangeValidator.class)
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidDateRange {

    String message() default
            "--from and --to must be provided together, and --to must not precede --from";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
```

`@Target(ElementType.TYPE)` allows placing the annotation on a class or record. `validatedBy` points to the validator implementing the rule. The three attributes `message`, `groups`, and `payload` are standard parts of a custom Bean Validation constraint.

### Step 2: Attach the Constraint to the Request Object

```java
import java.time.LocalDate;

@ValidDateRange
public record DateRangeOptions(
        LocalDate from,
        LocalDate to) {
}
```

### Step 3: Write the Validator Checking Both Fields

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class DateRangeValidator
        implements ConstraintValidator<ValidDateRange, DateRangeOptions> {

    @Override
    public boolean isValid(
            DateRangeOptions value,
            ConstraintValidatorContext context) {

        if (value == null) {
            return true;
        }

        boolean onlyOneDateProvided =
                (value.from() == null) != (value.to() == null);

        if (onlyOneDateProvided) {
            return reject(context,
                    "Provide both --from and --to, or omit both.");
        }

        if (value.from() != null && value.to().isBefore(value.from())) {
            return reject(context,
                    "--to must be on or after --from.");
        }

        return true;
    }

    private boolean reject(
            ConstraintValidatorContext context,
            String message) {
        context.disableDefaultConstraintViolation();
        context.buildConstraintViolationWithTemplate(message)
                .addConstraintViolation();
        return false;
    }
}
```

The validator handles three cases:

| `from` | `to` | Result |
|---|---|---|
| `null` | `null` | Valid: user is not filtering by date |
| Has value | `null` or vice versa | Invalid: both options in the pair must be provided |
| `2026-12-01` | `2026-12-20` | Valid: end date is not before start date |
| `2026-12-20` | `2026-12-01` | Invalid: date order is reversed |

If business rules require both dates, you can add `@NotNull` to each record component. The class-level constraint still checks the ordering relationship between them.

## 6. Calling `Validator` Before Executing Business Logic

Spring Boot can configure Bean Validation via a provider such as Hibernate Validator. In a Boot application, add `spring-boot-starter-validation`, then inject `jakarta.validation.Validator` into the command bean.

Example:

```java
import java.time.LocalDate;
import java.util.Set;
import java.util.stream.Collectors;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    private final Validator validator;
    private final ReportService reportService;

    public ReportCommands(Validator validator, ReportService reportService) {
        this.validator = validator;
        this.reportService = reportService;
    }

    @Command(name = "report-export", description = "Export a report")
    public String export(
            @Option(longName = "from") LocalDate from,
            @Option(longName = "to") LocalDate to) {

        DateRangeOptions options = new DateRangeOptions(from, to);
        Set<ConstraintViolation<DateRangeOptions>> violations =
                validator.validate(options);

        if (!violations.isEmpty()) {
            String message = violations.stream()
                    .map(ConstraintViolation::getMessage)
                    .collect(Collectors.joining("; "));
            throw new InvalidCommandOptionsException(message);
        }

        return reportService.export(options);
    }
}
```

`validator.validate(options)` executes the class-level constraint and returns the set of violations. If there are violations, the command stops before invoking `reportService.export`. This is critical: never start operations with side effects when the option set is invalid.

Besides class-level constraints, a request object can contain single-property constraints like `@NotNull`, `@Positive`, `@Size`, or `@Pattern`. Calling `validator.validate(options)` runs both property-level and class-level constraints.

## 7. Returning Clear Validation Errors and Appropriate Exit Status

Use a dedicated exception for invalid option combinations to distinguish user input errors from unexpected runtime failures:

```java
public class InvalidCommandOptionsException extends RuntimeException {

    public InvalidCommandOptionsException(String message) {
        super(message);
    }
}
```

In Spring Shell 4, you can declare an `ExitStatusExceptionMapper` bean and attach it to a command via the `exitStatusExceptionMapper` attribute:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class ShellErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper commandValidationMapper() {
        return exception -> {
            if (exception instanceof InvalidCommandOptionsException) {
                return new ExitStatus(
                        ExitStatus.USAGE_ERROR.code(), exception.getMessage());
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
```

Attach the mapper to the command:

```java
@Command(
        name = "report-export",
        description = "Export a report",
        exitStatusExceptionMapper = "commandValidationMapper")
public String export(
        @Option(longName = "from") LocalDate from,
        @Option(longName = "to") LocalDate to) {
    // Keep the steps of creating DateRangeOptions, calling Validator, and stopping on errors.
    // Only call reportService.export(...) after the combination is valid.
    return "Report export accepted";
}
```

The mapper lets the command return error details alongside an appropriate `ExitStatus`. Spring Shell's `ExitStatus` represents command status; it differs from the JVM process exit code. If commands run non-interactively in scripts or CI, configure and verify how command status translates to the process exit code.

Do not return an error string as if the command succeeded if automation needs to distinguish success from failure. Use typed exceptions, mappers, and exit statuses so callers can handle results consistently.

## 8. Distinguishing Class-Level and Cross-Parameter Constraints

Jakarta Bean Validation provides two ways to express multi-value constraints:

| Approach | Target Object Passed to Validator | Usage |
|---|---|---|
| Class-level constraint | One object with multiple properties | `@ValidDateRange` on `DateRangeOptions` |
| Cross-parameter constraint | Array of method or constructor parameters | Annotation placed on method; validator receives `Object[]` |

Class-level constraints work well when a command constructs a request object from multiple options and validates that object. They also make rules reusable in services or elsewhere.

Cross-parameter constraints fit when a rule is tied directly to a method signature, such as start and end dates on `schedule(start, end)`. The validator must be annotated with `@SupportedValidationTarget(ValidationTarget.PARAMETERS)` and implement `ConstraintValidator<..., Object[]>`.

Example validator declaration:

```java
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

import jakarta.validation.Constraint;
import jakarta.validation.Payload;

@Documented
@Constraint(validatedBy = ConsistentRangeParametersValidator.class)
@Target({ElementType.METHOD, ElementType.CONSTRUCTOR})
@Retention(RetentionPolicy.RUNTIME)
public @interface ConsistentRangeParameters {
    String message() default "--to must be on or after --from";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Validator:

```java
import java.time.LocalDate;

import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;
import jakarta.validation.constraintvalidation.SupportedValidationTarget;
import jakarta.validation.constraintvalidation.ValidationTarget;

@SupportedValidationTarget(ValidationTarget.PARAMETERS)
public class ConsistentRangeParametersValidator
        implements ConstraintValidator<ConsistentRangeParameters, Object[]> {

    @Override
    public boolean isValid(Object[] values, ConstraintValidatorContext context) {
        if (values == null || values.length != 2) {
            throw new IllegalArgumentException("Expected from and to parameters");
        }

        LocalDate from = (LocalDate) values[0];
        LocalDate to = (LocalDate) values[1];

        if (from == null || to == null) {
            return from == null && to == null;
        }
        return !to.isBefore(from);
    }
}
```

Attach the annotation to the method and invoke `ExecutableValidator` explicitly:

```java
import java.lang.reflect.Method;
import java.time.LocalDate;
import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

@Command(name = "report-export", description = "Export a report")
@ConsistentRangeParameters
public String export(
        @Option(longName = "from") LocalDate from,
        @Option(longName = "to") LocalDate to) throws NoSuchMethodException {

    Method method = ReportCommands.class.getMethod(
            "export", LocalDate.class, LocalDate.class);
    Set<ConstraintViolation<ReportCommands>> violations =
            validator.forExecutables().validateParameters(
                    this, method, new Object[] { from, to });

    if (!violations.isEmpty()) {
        throw new InvalidCommandOptionsException(
                violations.iterator().next().getMessage());
    }

    return reportService.export(new DateRangeOptions(from, to));
}
```

Spring Shell 4 automatically applies Bean Validation to annotations on **command parameters**. Spring Shell 4's Option Validation documentation does not guarantee automatic execution of constraints placed on the method declaration itself. Therefore, do not simply attach a cross-parameter annotation to a `@Command` method and assume the shell will invoke it.

If you choose a cross-parameter constraint, explicitly invoke `ExecutableValidator.validateParameters(...)` with the method and argument array, or use a class-level constraint on a request object as shown earlier. For most commands, a request object is easier to read and test.

## 9. Common Cross-Option Constraint Patterns

### Two Mutually Exclusive Options

Example command accepting input from a file or stdin:

```java
public record InputOptions(String file, Boolean stdin) {
}
```

Rules:

- Neither provided: no input source.
- Both provided: user selected two sources simultaneously.
- Exactly one provided: valid choice.

Logical condition:

```java
boolean valid = (file != null) ^ Boolean.TRUE.equals(stdin);
```

`^` is XOR: true only when exactly one side is true. If `stdin` can be explicitly passed as `false`, determine whether `false` should be treated as “stdin not chosen”.

### One Option Requires Another Option

Example account authentication:

```java
boolean valid = (username == null) == (password == null);
```

This expression allows both to be absent or both to be present. If only one value is provided, the combination is invalid. If business rules only require “if username is present, password must be present”, use a one-way condition:

```java
boolean valid = username == null || password != null;
```

### Min and Max

```java
boolean valid = minPrice == null
        || maxPrice == null
        || minPrice.compareTo(maxPrice) <= 0;
```

If business rules require both values, check presence first before comparing. With `BigDecimal`, use `compareTo` for numeric comparison; `equals` also compares scale, so `10.0` and `10.00` are not equal under `equals`.

### Feature-Enabling Option Requires Configuration Option

For example, `--encrypt` requires `--key-file`:

```java
boolean valid = !encrypt || keyFile != null;
```

If `encrypt` is `true`, `keyFile` must be present. If `encrypt` is `false`, the key file may be omitted.

## 10. Be Careful with Default Values and Absent Values

Cross-validation often needs to know which options were actually supplied. If `defaultValue` is set, the command receives the value after applying the default; at that point it may be impossible to tell whether the user entered the value or the system filled it in.

For example, if `--format` defaults to `CSV`, the command receives `CSV` in both cases:

```text
report-export
report-export --format=CSV
```

If a rule only depends on the final value, defaults cause no trouble. If a rule needs to know whether the user actively chose the option, consider:

- Omitting the default on that option; use wrapper types like `Boolean`, `Integer`, or `LocalDate` to represent absence.
- Clarifying whether `false`, `null`, and “not provided” have distinct meanings.
- If you must distinguish an entered value from a default value, read presence info from the command context or an appropriate binding layer rather than inferring solely from the Java value.

Avoid primitives like `boolean` or `int` when rules must distinguish absence from `false` or `0`; primitives always have a Java default value and lose presence information.

## 11. Testing Cross-Option Constraints

Each rule needs valid and invalid test cases. For a date range, you can build a test matrix:

| `--from` | `--to` | Expectation |
|---|---|---|
| Absent | Absent | Valid if both options are optional filters |
| Present | Absent | Invalid |
| Absent | Present | Invalid |
| `2026-12-01` | `2026-12-20` | Valid |
| `2026-12-01` | `2026-12-01` | Valid if same day is allowed |
| `2026-12-20` | `2026-12-01` | Invalid |

Beyond validation outcomes, verify that:

1. The command displays an actionable message pointing out which options to fix.
2. The service is not invoked when the option combination is invalid.
3. No files are written, databases updated, or APIs called before the cross-validation step.
4. Default values do not mask omitted options when presence is part of the rule.
5. Exit status is appropriate when the command runs non-interactively.
6. Multiple violations can be aggregated into a readable message.

You can unit-test class-level validators using `Validator.validate()` with various record instances. Then write Spring Shell integration tests to verify that options bind properly, validation runs, and commands trigger no side effects on invalid data.

## 12. Common Design Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Using only `@Min` and `@Max` per option | Individual values are valid yet their relationship is broken | Add class-level or cross-option validation |
| Calling service before checking combination | May cause side effects with invalid data | Validate the entire option set before business actions |
| Putting too many conditionals inside command methods | Hard to read and hard to reuse | Extract a request object and validator |
| Placing method-level cross-parameter annotation without calling validator | Constraint may not be executed by Spring Shell 4's automatic integration | Call `ExecutableValidator` explicitly or validate a DTO |
| Using default when needing to know if an option was entered | Presence information is lost | Remove default or inspect presence from context |
| Using primitives for options with an absent state | Cannot distinguish `null` from `false`/`0` | Use wrapper types and define semantics |
| Using `BigDecimal.equals` for numeric comparisons | Equal numeric values with different scales are treated as unequal | Use `compareTo` for numeric comparisons |
| Accessing database or external services inside validator | Validation becomes slow, side-effectful, and hard to test | Keep constraints pure; perform external business checks in a dedicated step |

## 13. Pre-Execution Checklist for Commands

- [ ] Listed all relationships between options in the command.
- [ ] Separated single-parameter constraints from combination constraints.
- [ ] Selected an appropriate validation approach: direct condition, request object, or cross-parameter constraint.
- [ ] If using Bean Validation, added an appropriate provider and injected `Validator`.
- [ ] Class-level constraint validates all related properties.
- [ ] Not assuming Spring Shell 4 automatically runs method-level cross-parameter constraints.
- [ ] Tested `null`, defaults, `false`, `0`, and partially supplied option pairs.
- [ ] Validated combinations before invoking services with side effects.
- [ ] Error messages clearly explain how to correct the option combination.
- [ ] Mapped input errors to appropriate exit statuses/codes for scripts and CI.
- [ ] Wrote unit tests for validators and integration tests for commands.

## References

1. [Spring Shell 4 – Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html) – automatic Bean Validation on command parameters and single-parameter constraint examples.
2. [Spring Shell 4 – Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html) – `ExitStatusExceptionMapper`, error messages, and command status.
3. [Spring Framework – Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html) – `Validator` configuration, class-level/custom constraints, and method validation.
4. [Hibernate Validator – Cross-parameter constraints](https://docs.hibernate.org/stable/validator/reference/en-US/html_single/#section-cross-parameter-constraints) – validators accepting parameter arrays and `@SupportedValidationTarget(ValidationTarget.PARAMETERS)`.
5. [Hibernate Validator – Class-level constraints](https://docs.hibernate.org/stable/validator/reference/en-US/html_single/#section-class-level-constraints) – constraints validating multiple properties of an object.

Cross-option constraints ensure a command executes its task only when all choices form a valid combination. Validate options together before calling services, use request objects when rules need reuse, and keep error messages clear enough for users to know which options to fix.
