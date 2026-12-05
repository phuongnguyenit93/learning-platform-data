# Application-Designed Mutually Exclusive or Co-Required Conditions

A Spring Shell command can accept several individual options whose meanings depend on one another. For example, a user may choose to authenticate with a password or a token, but must not pass both; a report date range needs both a start date and an end date; or a delimiter option may only be specified when the format is CSV. These are validation rules over **parameter combinations**.

Annotations such as `@NotBlank`, `@Min`, or `@Pattern` validate single values. They do not fully express relationships among multiple options. To ensure a command receives a consistent set of parameters, the application must define combination rules clearly and validate them before executing business logic.

## 1. Recognizing Types of Relationships Between Parameters

Several common rule patterns occur frequently:

| Rule Pattern | Meaning | Example |
|---|---|---|
| Mutually exclusive (at most one) | Two or more values in a group must not be passed simultaneously | Choose `--username` or `--token`, or omit both |
| Exactly one | Exactly one of the choices must be passed | Require either `--username` or `--token` |
| Co-required (both or neither) | Either pass the entire pair or omit the entire pair | `--from` and `--to` |
| One-way dependency | Having A requires B; having B does not necessarily require A | Passing `--proxy` requires `--proxy-port` |
| Complete group (all or none) | A group of parameters must all be passed or all be omitted | `--client-id`, `--client-secret`, `--tenant` |
| Value-dependent condition | Validity of one option depends on another option's value | `--delimiter` only applies when `--format csv` |

Before writing a validator, define the rule precisely. “Mutually exclusive” might mean merely not choosing both at once, or it might mean exactly one must be chosen. Those two requirements differ when the user supplies neither option.

## 2. Expressing Rules with Simple Logic

Let `A` and `B` represent whether each option has a valid value. Common rules can be expressed as follows:

| Rule | Expression | Accepted Outcomes |
|---|---|---|
| Cannot have both | `!(A && B)` | Neither option or at most one option |
| Must have exactly one | `A ^ B` | Only A or only B |
| Both or neither | `A == B` | Both A and B, or neither |
| A requires B | `!A || B` | No A, or both A and B |
| All three or none | `count(A, B, C) == 0 || count(A, B, C) == 3` | Zero values or all three values |

In Java, `^` on two boolean expressions is XOR: it evaluates to `true` when the two values differ. With three or more choices, count how many values were supplied rather than writing hard-to-read chains of conditionals.

### Example: Choosing Exactly One Authentication Method

Suppose a command accepts `--username` or `--token`, and requires exactly one:

```java
boolean hasUsername = username != null && !username.isBlank();
boolean hasToken = token != null && !token.isBlank();

if (hasUsername == hasToken) {
    throw new IllegalArgumentException(
            "Pass exactly one of --username or --token");
}
```

The two invalid cases are passing neither and passing both. If the requirement is merely “cannot be used together”, the condition must change to:

```java
if (hasUsername && hasToken) {
    throw new IllegalArgumentException(
            "Do not pass both --username and --token together");
}
```

Avoid using the phrase “mutually exclusive” alone in messages or design docs unless it is clear whether the user is allowed to omit all options.

## 3. Validating a Co-Required Pair of Options

A time-range filter typically needs both a start date and an end date. A user may choose not to filter by time, but if one endpoint is provided, the other must be provided too.

```java
boolean hasFrom = from != null && !from.isBlank();
boolean hasTo = to != null && !to.isBlank();

if (hasFrom != hasTo) {
    throw new IllegalArgumentException(
            "--from and --to must be passed together");
}
```

The condition `hasFrom != hasTo` fails only when one side is present and the other is missing. If both are absent or both are present, it passes. After the pair check, the application still needs to verify that the start date is not after the end date.

```java
if (hasFrom && LocalDate.parse(from).isAfter(LocalDate.parse(to))) {
    throw new IllegalArgumentException("--from must be on or before --to");
}
```

In a real application, you can accept `LocalDate` directly if the shell `ConversionService` supports it, or parse strings according to the documented format. Either way, separate checking “is the pair complete?” from checking “are the pair's values valid?”.

## 4. Validating a Multi-Parameter Group

A connection configuration may require all three options `--client-id`, `--client-secret`, and `--tenant`. You can count how many values have content:

```java
int provided = 0;
provided += hasText(clientId) ? 1 : 0;
provided += hasText(clientSecret) ? 1 : 0;
provided += hasText(tenant) ? 1 : 0;

if (provided != 0 && provided != 3) {
    throw new IllegalArgumentException(
            "--client-id, --client-secret, and --tenant must be passed together");
}
```

The `hasText` helper can be shared:

```java
private static boolean hasText(String value) {
    return value != null && !value.isBlank();
}
```

Counting populated fields scales cleanly when a group has more than two options. If a multi-field group has specific valid subsets, describe those combinations explicitly or use a dedicated validator instead of cramming every rule into an arithmetic expression.

## 5. Checking One-Way Dependencies

Not every relationship is symmetric. For instance, `--proxy` requires `--proxy-port`, yet a user might pass a default port or a port configured elsewhere without using a proxy.

```java
boolean hasProxy = hasText(proxy);
boolean hasProxyPort = proxyPort != null;

if (hasProxy && !hasProxyPort) {
    throw new IllegalArgumentException(
            "When using --proxy, you must also pass --proxy-port");
}
```

If the port only makes sense when a proxy is present, check the reverse direction as well:

```java
if (!hasProxy && hasProxyPort) {
    throw new IllegalArgumentException(
            "Do not pass --proxy-port without passing --proxy");
}
```

Add the second check only when business logic genuinely requires the two parameters to go together. If the port can be configured independently, do not reject that case.

## 6. Conditions Dependent on Option Values

Some rules depend not only on whether parameters are present, but also on their values. For example, `--delimiter` only applies to the `csv` format; with `json`, it must be rejected.

```java
boolean hasDelimiter = hasText(delimiter);

if (hasDelimiter && !"csv".equalsIgnoreCase(format)) {
    throw new IllegalArgumentException(
            "--delimiter can only be used when --format is csv");
}
```

If a delimiter is optional for CSV, validate that the delimiter value is a single character or belongs to the supported set. If `format` is an enum, comparing enum values directly is safer than free-form string comparison.

Conditional rules generally belong near the place where the application decides behavior from configuration. Do not turn an option into a no-op by silently ignoring it; either reject it or state clearly that the value is not applied.

## 7. Validating Directly Inside the Command

For small commands with few rules, validating directly in the method is straightforward. Example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(name = "report export", description = "Export report")
    public String export(
            @Option(longName = "from") String from,
            @Option(longName = "to") String to,
            @Option(longName = "format", defaultValue = "csv") String format,
            @Option(longName = "delimiter") String delimiter) {

        boolean hasFrom = hasText(from);
        boolean hasTo = hasText(to);
        if (hasFrom != hasTo) {
            throw new IllegalArgumentException(
                    "--from and --to must be passed together");
        }

        if (hasText(delimiter) && !"csv".equalsIgnoreCase(format)) {
            throw new IllegalArgumentException(
                    "--delimiter can only be used when --format is csv");
        }

        return "Exporting report";
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

Valid invocations:

```text
report export
report export --from 2026-01-01 --to 2026-01-31
report export --format csv --delimiter ";"
```

Invalid invocations:

```text
report export --from 2026-01-01
report export --format json --delimiter ";"
```

As the number of parameters or rules grows, the command method becomes harder to read. At that point, map bound data into a request object and extract validation out of the command.

## 8. Using a DTO to Validate Object-Level Rules

A DTO groups related options into a named structure. Example:

```java
public record ExportOptions(
        String from,
        String to,
        String username,
        String token,
        String format,
        String delimiter) {
}
```

The command receives options and constructs the DTO:

```java
ExportOptions options = new ExportOptions(
        from, to, username, token, format, delimiter);
```

Now the application can validate the entire object at once. This approach works well when:

- Multiple commands share the same set of rules.
- Rules need unit testing independent of the parser and terminal.
- Configuration needs to be passed to a service or stored as a request.
- You want to use Jakarta Bean Validation with a class-level constraint.

A DTO merely aggregates data. Creating a DTO does not automatically trigger validation; the application must invoke a validator or use an integration layer configured to do so.

## 9. Using Class-Level Constraints with Jakarta Bean Validation

Spring Shell integrates Bean Validation and automatically validates constraints placed on command parameters before calling the command. Spring Shell 4.0.4 documentation clearly describes applying constraints to command parameters. For rules spanning multiple fields at once, you can use a class-level constraint on a DTO and explicitly call `jakarta.validation.Validator.validate(dto)`.

First, add a Bean Validation implementation to the Spring Boot application if the project does not already have one:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Define the annotation for the DTO:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.TYPE;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Target(TYPE)
@Retention(RUNTIME)
@Constraint(validatedBy = ExportOptionsValidator.class)
public @interface ValidExportOptions {
    String message() default "Export options are inconsistent";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Attach the annotation to the record:

```java
@ValidExportOptions
public record ExportOptions(
        String from,
        String to,
        String username,
        String token,
        String format,
        String delimiter) {
}
```

Validator inspecting multiple fields on the same object:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class ExportOptionsValidator
        implements ConstraintValidator<ValidExportOptions, ExportOptions> {

    @Override
    public boolean isValid(
            ExportOptions value,
            ConstraintValidatorContext context) {
        if (value == null) {
            return true;
        }

        boolean valid = true;
        boolean hasFrom = hasText(value.from());
        boolean hasTo = hasText(value.to());
        boolean hasUsername = hasText(value.username());
        boolean hasToken = hasText(value.token());

        boolean hasIncompletePeriod = hasFrom != hasTo;
        boolean hasInvalidAuthentication = hasUsername == hasToken;
        boolean hasInvalidDelimiter = hasText(value.delimiter())
                && !"csv".equalsIgnoreCase(value.format());

        if (hasIncompletePeriod || hasInvalidAuthentication || hasInvalidDelimiter) {
            context.disableDefaultConstraintViolation();
        }

        if (hasIncompletePeriod) {
            context.buildConstraintViolationWithTemplate(
                    "--from and --to must be passed together")
                    .addPropertyNode(hasFrom ? "to" : "from")
                    .addConstraintViolation();
            valid = false;
        }

        if (hasInvalidAuthentication) {
            context.buildConstraintViolationWithTemplate(
                    "Pass exactly one of --username or --token")
                    .addPropertyNode("username")
                    .addConstraintViolation();
            valid = false;
        }

        if (hasInvalidDelimiter) {
            context.buildConstraintViolationWithTemplate(
                    "--delimiter can only be used when --format is csv")
                    .addPropertyNode("delimiter")
                    .addConstraintViolation();
            valid = false;
        }

        return valid;
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

In this example, `hasFrom != hasTo` checks the date pair; `hasUsername == hasToken` ensures exactly one authentication method; and the last condition checks the format-dependent delimiter. `addPropertyNode` associates the message with the corresponding field in the DTO.

Invoke the validator from the command or service:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

import java.util.Set;
import java.util.stream.Collectors;

Set<ConstraintViolation<ExportOptions>> violations = validator.validate(options);
if (!violations.isEmpty()) {
    String message = violations.stream()
            .map(v -> v.getPropertyPath() + ": " + v.getMessage())
            .collect(Collectors.joining("; "));
    throw new IllegalArgumentException("Invalid options: " + message);
}
```

In the application, inject `Validator` from the Spring context into the command or service. Only invoke the report export service after validation succeeds. Do not log DTOs containing tokens or authentication secrets; display only field names and rejection reasons.

## 10. Cross-Parameter Constraints and Method Validation

Jakarta Bean Validation also defines *cross-parameter constraints*: constraints placed directly on a method or constructor to validate its parameter array together. For example, a method accepting `from` and `to` can use a constraint ensuring the start date is not after the end date.

This is a capability of Jakarta Bean Validation, but it must be distinguished from Spring Shell's built-in integration. Spring Shell 4.0.4 documentation describes automatic validation of constraints placed on command parameters. Do not assume that any cross-parameter constraint placed on a command method is invoked automatically by Spring Shell.

If you choose this approach, the application must trigger executable validation via `ExecutableValidator.validateParameters(...)` or a configured method-validation interceptor. Conceptual example:

```java
import jakarta.validation.Validator;
import jakarta.validation.executable.ExecutableValidator;

import java.lang.reflect.Method;
import java.util.Set;

ExecutableValidator executableValidator = validator.forExecutables();
Method method = ReportCommands.class.getMethod(
        "export", String.class, String.class);

Object[] values = { from, to };
Set<ConstraintViolation<ReportCommands>> violations =
        executableValidator.validateParameters(this, method, values);
```

A custom constraint must declare a validator targeting `ValidationTarget.PARAMETERS` using `@SupportedValidationTarget`. This suits describing a method contract, but is more complex than DTO class-level validation. For CLI commands, a DTO plus `Validator.validate(dto)` is typically easier to test and read.

## 11. Choosing Where to Place Rules

Not every condition needs a custom annotation. Choose the implementation style based on scope of use:

| Approach | Best When | Advantages |
|---|---|---|
| Direct check in command | Single command, a few short conditions | Easy to understand, minimal setup |
| Dedicated validator helper | Multiple commands share simple rules | Reusable without framework constraint boilerplate |
| DTO and class-level constraint | A group of parameters has multiple combined rules | Uses Bean Validation; object can be tested independently |
| Cross-parameter constraint | Rule belongs to a specific method/constructor contract | Expresses relationships directly across method parameters |
| Service/domain validation | Rule spans multiple interfaces or depends on business state | Not confined to CLI; reusable from APIs or batch jobs |

Rules involving system state, user permissions, existing resources, or per-tenant quotas belong in the service/domain layer. A command may fail fast with a friendly message, yet the service must still enforce invariants when invoked from elsewhere.

## 12. Error Messages and Validation Timing

Validate parameter combinations after the parser finishes binding all arguments and options, but before executing side effects such as writing files, sending requests, or updating databases.

A helpful message should state:

- Which options are involved.
- Whether the user must pass all of them, pick only one, or omit all of them.
- Any conditions tied to another option's value.
- A minimal valid invocation example.

Example:

```text
Invalid: --from and --to must be passed together.
Valid example: report export --from 2026-01-01 --to 2026-01-31
```

For invalid input combinations, map the error to a command usage error (`USAGE_ERROR`) if the application configures an `ExitStatusExceptionMapper`. This helps scripts and CI distinguish user mistakes from execution or system errors. Avoid putting tokens, passwords, or secrets in error messages.

## 13. Testing Input Combinations

Do not test only one valid case. For two options A and B, test at least all four combinations:

| A | B | Both-or-neither rule | Exactly-one rule |
|---|---|---|---|
| Absent | Absent | Valid | Invalid |
| Present | Absent | Invalid | Valid |
| Absent | Present | Invalid | Valid |
| Present | Present | Valid | Invalid |

For three options, also test having only one, only two, and all three. For value-dependent rules, test each value branch—such as `csv`, `json`, unsupported values, and delimiter present/absent.

Example testing a DTO with Jakarta Validator:

```java
assertThat(validator.validate(
        new ExportOptions(null, null, "alice", null, "csv", null)))
        .isEmpty();

assertThat(validator.validate(
        new ExportOptions("2026-01-01", null, "alice", null, "csv", null)))
        .isNotEmpty();

assertThat(validator.validate(
        new ExportOptions(null, null, "alice", "secret", "csv", null)))
        .isNotEmpty();
```

These assertions illustrate object-level validator testing. Supplement them with command integration tests to verify options bind properly, errors are displayed, and business services are never invoked when combinations are invalid.

## 14. Practice Exercise

Build a `connection test` command accepting the following options:

- `--url`: server address, required.
- `--username` and `--password`: must be passed together.
- `--token`: mutually exclusive with the username/password pair.
- `--proxy` and `--proxy-port`: must be passed together.

Requirements:

1. Write a rule table for each parameter pair and group.
2. Define `--token` and the username/password pair as an “exactly one authentication method” rule.
3. Implement a validator for the username/password pair.
4. Check that `--token` does not appear simultaneously with username or password.
5. Check that `--proxy` and `--proxy-port` are both present or both absent.
6. Call the connection-testing service only when all rules pass.
7. Write tests for both missing, exactly one present, complete pair, and conflicting inputs.
8. Ensure error messages do not expose passwords or tokens.

**Deliverables:** the command, DTO or validator, input combination table, tests for valid/invalid branches, and proof that the service is not invoked when validation fails.

## 15. Combination Validation Design Checklist

- [ ] Distinguished “cannot have both” from “must have exactly one”.
- [ ] Identified which pairs must go together and whether omitting both is allowed.
- [ ] Distinguished one-way dependencies from two-way relationships.
- [ ] Checked value-based conditions, not merely option presence.
- [ ] Executed rules after parameter binding and before side effects.
- [ ] Chose the right location for logic: command, validator, DTO, or service/domain.
- [ ] If using Bean Validation, explicitly triggered validation for the DTO or executable method.
- [ ] Not assuming Spring Shell automatically runs cross-parameter constraints without configured integration.
- [ ] Error messages clearly state involved options and how to fix them.
- [ ] Excluded passwords, tokens, and secret data from logs/error messages.
- [ ] Tested all critical combinations and verified the service does not run on bad input.

## References

- [Spring Shell Reference Documentation — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell Reference Documentation — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Jakarta Bean Validation 3.0 — Class-level and cross-parameter constraints](https://jakarta.ee/specifications/bean-validation/3.0/jakarta-bean-validation-spec-3.0.html)
- [Jakarta Bean Validation API — `ConstraintValidator`](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraintvalidator)
- [Jakarta Bean Validation API — `ExecutableValidator`](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/executablevalidator)
- [Spring Framework Reference — Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
