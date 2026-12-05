# Bean Validation and Parameter Validation Activation Conditions

Spring Shell integrates Jakarta Bean Validation to validate command parameter values before invoking the handler method. You can place constraints such as `@NotBlank`, `@Email`, `@Size`, `@Min`, or `@Pattern` directly on parameters declared with `@Option` or `@Argument`. When a value fails a constraint, Spring Shell reports a usage error and does not execute the command body.

This lesson belongs to the **Input Validation** chapter of Spring Shell. It explains the conditions required to activate parameter validation, how to declare constraints, the difference between Bean Validation and syntax checking/type conversion, and how to test behavior when input data is invalid.

After this lesson, you will be able to:

- Explain the role of Bean Validation in the command execution flow.
- Identify the conditions required for Spring Shell to automatically validate parameters.
- Use standard Jakarta Validation constraints on options and arguments.
- Distinguish an option's `required` attribute from `@NotNull` and other constraints.
- Recognize when `@Validated` and `MethodValidationPostProcessor` are needed for services.
- Test valid cases, constraint violations, and type conversion errors.

## What Does Bean Validation Check?

A user may enter a syntactically valid value that is invalid according to the application's data rules. For example, `--age=12` is a valid numeric value and the parser can convert it to an `int`, but the application may only allow users aged 18 or older. Bean Validation helps describe these conditions directly on method parameters using annotations.

Spring Shell 4.x integrates Bean Validation in the command method execution step. Constraint annotations on parameters are checked before the method is invoked. If there are violations, Spring Shell creates a validation error and routes it through the shell's result-handling mechanism.

```mermaid
flowchart TD
    A[User enters command] --> B[Parser identifies options and arguments]
    B --> C[Binding and type conversion]
    C --> D[Read constraints on command parameters]
    D --> E[Jakarta Bean Validation]
    E -->|Valid| F[Invoke command method]
    E -->|Invalid| G[ParameterValidationException]
    G --> H[Display error and USAGE_ERROR]
```

Bean Validation does not replace the parser or the conversion service. The parser determines which tokens are options or arguments; the conversion service converts values to Java types; Bean Validation checks values after they have been mapped and converted.

## Conditions for Spring Shell to Automatically Validate Parameters

For constraints to be applied in the command method flow, the following conditions must be met:

1. **The command is recognized by Spring Shell.** The handler method must be declared as a command using `@Command` inside a Spring-managed bean, such as a class annotated with `@Component`.
2. **The parameter is mapped by Spring Shell.** The parameter must be an option, argument, or parameter type supported by the command adapter. Constraints must be placed directly on the parameter to be validated.
3. **A Jakarta Bean Validation provider is present.** The `jakarta.validation` API defines the annotations and validation contract; a provider such as Hibernate Validator performs constraint evaluation at runtime.
4. **The constraint matches the data type.** For example, `@NotBlank` and `@Email` apply to strings; `@Min` and `@Max` apply to numeric values; `@Size` applies to strings, collections, maps, or arrays.

With a standard Spring Shell 4.x configuration, `spring-shell-core` already brings Hibernate Validator into the dependency graph. If a project excludes transitive dependencies or assembles a minimal classpath, ensure a compatible Jakarta Validation provider is included. Having annotations in the source code without a provider at runtime will not produce a working validation mechanism.

**You do not need to place `@Validated` on a command class just to enable Spring Shell parameter validation.** Spring Shell uses the validator inside its command method adapter to validate parameters before invoking the method. `@Validated` belongs to method validation via Spring AOP; a later section distinguishes these cases.

## Example: Validating Email and Age When Creating a User

The following example declares two required options: email must have a valid email format and age must be between 18 and 120.

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class UserCommands {

    @Command(name = "user create", description = "Create a user")
    public String create(
            @Option(longName = "email", required = true)
            @NotBlank
            @Email
            String email,
            @Option(longName = "age", required = true)
            @Min(18)
            @Max(120)
            int age) {

        // Runs only after both parameters pass validation.
        return "Created user with age " + age;
    }
}
```

Valid command:

```text
user create --email=lan@example.com --age=25
```

Command violating constraints:

```text
user create --email=not-an-email --age=16
```

Spring Shell displays the unmet constraints, such as the email format error and age limit. The `create()` method is not invoked, so the user creation logic does not run when input data is invalid.

For sensitive data such as passwords, do not print parameter values to the terminal or logs inside the handler method. Only display a generic success message and let the validation message state the violated rule without exposing the data entered by the user.

## Commonly Used Constraints

Jakarta Bean Validation provides many standard constraints. Choose constraints according to the data type and business rule:

| Constraint | Common Data Types | Condition |
| --- | --- | --- |
| `@NotNull` | Any reference type | Value must not be `null`. |
| `@NotBlank` | `CharSequence` | String must not be `null`, empty, or whitespace-only. |
| `@NotEmpty` | String, collection, map, array | Value must not be `null` and must not be empty. |
| `@Size(min, max)` | String, collection, map, array | Size must be within the allowed range. |
| `@Min(value)` / `@Max(value)` | Numeric types | Value must not be less than or greater than the specified threshold. |
| `@Positive` / `@PositiveOrZero` | Numeric types | Value must be positive or non-negative. |
| `@Email` | `CharSequence` | Value must conform to the provider's email address rules. |
| `@Pattern(regexp)` | `CharSequence` | String must match the regular expression. |
| `@Past` / `@Future` | Supported date/time types | Point in time must be before or after the present. |

Example validating a project code with uppercase letters, a hyphen, and digits:

```java
@Option(longName = "project-code", required = true)
@NotBlank
@Pattern(regexp = "[A-Z]{2,5}-[0-9]{3,6}")
String projectCode
```

A few notes:

- `@NotBlank` does not replace `@Email`, `@Pattern`, or format constraints. Multiple constraints can be combined on the same parameter.
- `@Size` checks the number of characters or elements, not numeric magnitude. For age numbers, use `@Min` and `@Max`.
- `@Email` checks basic format; it does not verify that the mailbox actually exists or that the user owns the address.
- `@NotNull` does not automatically replace declaring an option as required in the CLI syntax.

## Distinguishing required, default value, and constraint

These three mechanisms check different conditions:

| Mechanism | Timing / Meaning | Example |
| --- | --- | --- |
| `required = true` on `@Option` | Checks whether the user supplied the option according to the CLI contract. | Missing `--email` prevents the command from being parsed successfully. |
| `defaultValue` on option/argument | Provides a fallback value when the user passes no data. | `--limit` defaults to `10`. |
| Bean Validation constraint | Validates the value after it has been mapped and converted. | `@Min(1)` rejects `--limit=0`. |

For example, the `--limit` option may be optional and default to `10`, yet still need `@Min(1)` to forbid negative or zero values. When a default value is applied, the constraint also validates the final value passed into the method.

If you want to require the user to supply a value, use `required = true`. If you want to allow omission while forbidding `null` on a bound object, use an appropriate constraint. For primitive types like `int`, Java always has a default value of `0`, so `@NotNull` has no meaning on a primitive parameter; use the wrapper type `Integer` if `null` needs to be represented.

## Nested Validation with @Valid

When a command parameter receives an object with its own properties, `@Valid` instructs Bean Validation to descend into that object to check constraints on its properties. This is useful when the command adapter or an application resolver is already capable of constructing an input object from CLI data.

Example model:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record UserInput(
        @NotBlank String name,
        @Email String email) {
}
```

When a method parameter receives a bound `UserInput`:

```java
import jakarta.validation.Valid;

public String create(@Valid UserInput input) {
    return "Received user creation request";
}
```

`@Valid` triggers cascade validation for the `name` and `email` properties. `@Valid` itself does not define data rules; constraints such as `@NotBlank` and `@Email` describe the specific conditions. Object creation/binding must still be supported by a configured command parameter resolver or conversion.

## What Happens When Validation Fails?

When one or more constraints are violated, Spring Shell throws a `ParameterValidationException`, containing a set of `ConstraintViolation` instances. Execution stops before the command method is called. The error-handling mechanism displays the constraint messages and reports the `USAGE_ERROR` status.

Example message format:

```text
The following constraints were not met:
    --password: size must be between 8 and 40
Error while executing command change-password: USAGE_ERROR
```

The exact message depends on the constraint, the message bundle, and how the application customizes the result handler. When writing messages, include the option/argument name and the rule to satisfy so users know how to fix their input.

## Distinguishing Command Validation from Service Validation

An application typically has two places that need data validation:

1. **Command parameters:** validates input directly from the CLI before running the command method. Spring Shell automatically invokes Bean Validation for constraints on command method parameters.
2. **Service methods:** validates every call site to the service, including CLI, REST APIs, or batch jobs. This case uses Spring Framework's method validation.

To enable method validation on a service, you need a Bean Validation provider, a `MethodValidationPostProcessor` declaration, and the `@Validated` annotation on the service class:

```java
import jakarta.validation.constraints.Min;

import org.springframework.stereotype.Service;
import org.springframework.validation.annotation.Validated;

@Service
@Validated
class UserService {

    public void changeAge(@Min(18) int age) {
        // The rule is enforced when the call goes through the Spring proxy.
    }
}
```

In plain Spring Framework, register the post processor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.validation.beanvalidation.MethodValidationPostProcessor;

@Configuration
class ValidationConfiguration {

    @Bean
    static MethodValidationPostProcessor methodValidationPostProcessor() {
        return new MethodValidationPostProcessor();
    }
}
```

Spring Boot can auto-configure method validation when a Bean Validation implementation is on the classpath. In that case, `@Validated` is still required on the bean whose methods need to be proxied for validation.

Method validation relies on Spring AOP proxies. Self-invocation from one method to another within the same instance can bypass the proxy; therefore, do not assume every internal call automatically runs validation. Organize services and test through Spring-managed beans.

Important distinction: `@Validated` and `MethodValidationPostProcessor` are for validating service methods through a proxy. They are not required for Spring Shell to validate command method parameters directly.

## Separating Validation from Parsing and Type Conversion

Not every input error is a Bean Validation error:

| Input | Detection Step | Outcome |
| --- | --- | --- |
| `--age=abc` when parameter is `int` | Type conversion | Cannot convert string `abc` to an integer. |
| Missing `--email` option with `required = true` | Parsing/binding | Missing required option. |
| `--age=16` with `@Min(18)` | Bean Validation | Numeric value has valid type but fails the age rule. |
| `--email=abc` with `@Email` | Bean Validation | String converted successfully but is not a valid email format. |
| `--name="   "` with `@NotBlank` | Bean Validation | String contains only whitespace. |

Handle each type of error at the right layer. The parser should not check minimum age; the conversion service should not contain email rules; command methods should not manually reimplement common constraints if Bean Validation already expresses them.

## Customizing Constraints and Error Messages

When standard constraints do not cover a domain rule, you can create a custom annotation with `@Constraint` and a class implementing `ConstraintValidator`. For example, a customer code must follow the system's convention:

```java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.Retention;
import java.lang.annotation.Target;

import static java.lang.annotation.ElementType.PARAMETER;
import static java.lang.annotation.RetentionPolicy.RUNTIME;

@Documented
@Target(PARAMETER)
@Retention(RUNTIME)
@Constraint(validatedBy = CustomerCodeValidator.class)
public @interface ValidCustomerCode {
    String message() default "Invalid customer code";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
```

Validator enforcing the rule:

```java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class CustomerCodeValidator
        implements ConstraintValidator<ValidCustomerCode, String> {

    @Override
    public boolean isValid(String value, ConstraintValidatorContext context) {
        if (value == null || value.isBlank()) {
            return true; // Use @NotBlank separately if the value is required.
        }
        return value.matches("CUS-[0-9]{6}");
    }
}
```

You can combine `@ValidCustomerCode` with `@NotBlank` on a command parameter. If the validator needs Spring dependencies, configure a Spring-compatible provider/validator factory so custom validators can be instantiated and injected with dependencies.

Constraint messages can use the default message or a message key in `ValidationMessages.properties`. For example:

```properties
jakarta.validation.constraints.NotBlank.message=Value must not be blank
jakarta.validation.constraints.Email.message=Please enter a valid email address
ValidCustomerCode.message=Customer code must match CUS-123456
```

Do not include sensitive data in messages or logs. Only describe the condition that needs to be fixed.

## Testing Validation

Test at both the constraint level and the command level:

1. **Valid constraint:** pass a value within limits and verify the command is invoked.
2. **Invalid constraint:** pass a violating value and verify the command method does not run.
3. **Missing data:** omit a required option to verify parser/binding.
4. **Wrong type:** pass a string that cannot be converted to the Java type to verify conversion.
5. **Multiple violations:** pass input violating multiple constraints to verify all messages are displayed.
6. **Cascade validation:** if using `@Valid`, also test constraints on nested objects.
7. **Service method validation:** if the service uses `@Validated`, call the service through the Spring bean proxy and verify violations are rejected.

Example with Spring Shell Test Client:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@SpringBootApplication
class UserShellApplication {
}

@ShellTest
@ContextConfiguration(classes = UserShellApplication.class)
class UserCommandValidationTests {

    @Test
    void rejectsAgeBelowMinimum(@Autowired ShellTestClient client) throws Exception {
        ShellScreen screen = client.sendCommand(
            "user create --email=lan@example.com --age=16");

        ShellAssertions.assertThat(screen)
            .containsText("must be greater than or equal to 18");
    }
}
```

The exact message text depends on the message bundle and provider. In project tests, you can assert a stable substring of the message or check the exit status corresponding to `USAGE_ERROR`.

## Common Errors and Solutions

| Symptom | Cause | Solution |
| --- | --- | --- |
| Constraint is not applied | Annotation placed in the wrong position or method not recognized by Spring Shell as a command method. | Place the constraint directly on the parameter and verify the `@Command` declaration. |
| No provider at runtime | Provider dependency excluded from the runtime classpath. | Check the dependency tree and add a compatible Hibernate Validator if needed. |
| `@NotBlank` does not work on numeric parameter | Constraint does not match the data type. | Use `@Min`, `@Max`, `@Positive`, or an appropriate numeric constraint. |
| `@NotNull` does not catch omitted option | Option has a default value or uses a primitive type. | Check `required`, default value, and parameter type. |
| Service validation does not run | Missing `@Validated`, post processor, or call bypasses the proxy. | Check method validation configuration and how the service is injected. |
| Only outer object is validated, not child properties | Missing `@Valid` on object parameter or object not bound properly. | Annotate with `@Valid` and check parameter resolver/conversion. |
| Confusing error messages | Constraint uses default message unsuitable for CLI users. | Configure a message bundle or custom message for the constraint. |
| Command still writes data despite bad input | Persistence logic runs before validation or manual validation happens too late. | Place constraints on parameters and perform business logic only after the command method is invoked. |

## Checklist Before Completing a Command

- [ ] Each parameter has a Java type matching the CLI data.
- [ ] Required options are marked `required` when needed.
- [ ] Constraints are placed directly on the parameters to validate.
- [ ] Constraints match the data types and do not mistakenly replace parsing/conversion.
- [ ] Runtime classpath contains a Jakarta Bean Validation provider.
- [ ] Nested data needing cascade validation is annotated with `@Valid`.
- [ ] Service method validation is configured separately if business logic needs validation across all call sites.
- [ ] Tests cover valid cases, constraint violations, missing options, and wrong types.
- [ ] Error messages are clear and do not leak sensitive data.

## Key Takeaways

Spring Shell automatically validates Bean Validation constraints placed on command method parameters before executing the method. For this to work, the command must be registered and its parameters properly mapped, constraints must match the parameter types, and a Jakarta Validation provider must be on the runtime classpath. `required` handles option presence; Bean Validation checks the quality of bound values. `@Validated` together with `MethodValidationPostProcessor` is a separate mechanism for service method validation via Spring AOP, not the switch that enables Spring Shell command parameter validation.

## References

- [Spring Shell 4.0.4 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html): constraints on command parameters and pre-execution behavior.
- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): declaring options/arguments via method parameters and type conversion.
- [Spring Shell 4.0.3 API — ParameterValidationException](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/ParameterValidationException.html): exception containing parameter constraint violations.
- [Spring Shell 4.0.4 Release Notes](https://github.com/spring-projects/spring-shell/releases): dependency updates, including Hibernate Validator.
- [Spring Framework 7 — Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): provider configuration, `LocalValidatorFactoryBean`, custom constraints, and method validation.
- [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html): automatic activation of method validation when a provider is present and `@Validated` requirement on target classes.
