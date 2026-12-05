# Testing Missing Options, Wrong Types, and Cross-Option Constraints

A Spring Shell command processes command-line input through several stages: syntax parsing, option mapping, type conversion, constraint validation, and finally method invocation. When testing, distinguish these stages so you know where errors originate and ensure the command never invokes business logic on invalid input.

This lesson uses Spring Shell 3.3.x and the legacy annotation model `@ShellMethod`/`@ShellOption`. Test examples use `@ShellTest`, `ShellTestClient`, and `ShellAssertions`. The same principles for parsing, conversion, and Bean Validation also apply to commands registered with `CommandRegistration`.

## 1. Distinguishing Input Error Layers

Suppose we have a command generating a report over an index range:

~~~text
report range --from 10 --to 20
~~~

Input passes through the following steps:

~~~text
User command line
        |
        v
1. Parser
   - Locate command
   - Recognize options
   - Check mandatory options and arity
        |
        v
2. Type conversion
   - Convert string "10" to Integer
   - Convert string "20" to Integer
        |
        v
3. Bean Validation
   - Validate individual parameters
   - Validate cross-parameter relationships
        |
        v
4. Command method
        |
        v
5. Service / business logic
~~~

Each layer handles a distinct error category:

| Layer | Invalid Input Example | Expected Result |
|---|---|---|
| Parser | Missing mandatory `--to` | Reports missing option; method never runs |
| Parser | Using undeclared option or wrong arity | Reports syntax error; method never runs |
| Conversion | `--from abc` when target type is `int` | Reports conversion failure; method never runs |
| Per-parameter validation | `--from 0` when annotated with `@Min(1)` | Reports constraint violation; method never runs |
| Cross-parameter validation | `--from 20 --to 10` | Reports invalid relationship between parameters |
| Business logic | Syntactically valid range with no data | Service returns corresponding business result |

Do not test every error inside a single test method. Each test should establish a single failure condition to isolate the responsible layer.

## 2. Declaring Required and Optional Options

In Spring Shell 3.x's legacy annotation model, an option without a default value is mandatory by default:

~~~java
@ShellMethod(key = "report range", value = "Generate a report for a range.")
public String range(
        @ShellOption(value = "from") int from,
        @ShellOption(value = "to") int to) {
    return "Generated report from " + from + " to " + to + ".";
}
~~~

If the user omits `--to`, Spring Shell rejects the command before calling the method. According to the 3.1.6 documentation, the message takes the form:

~~~text
Missing mandatory option --to.
~~~

To make an option optional in the legacy model, use the `ShellOption.NULL` sentinel:

~~~java
@ShellMethod(key = "report preview")
public String preview(
        @ShellOption(value = "format",
                defaultValue = ShellOption.NULL) String format) {
    String selectedFormat = format == null ? "text" : format;
    return "Format: " + selectedFormat;
}
~~~

An option with a default value receives that default when omitted by the user. When testing missing options, verify the exact contract:

- Mandatory option: must fail as missing when omitted.
- Optional option: command receives `null` or the declared default value.
- Option with default: omitting the option must not be confused with a parser error.

In the newer annotation model, you can declare `@Option(required = true)` or `@Option(required = false)` explicitly. With the programmatic model, use `.required()` or `.required(false)` on the option spec.

## 3. Testing Type Conversion

The parser receives input tokens as strings. Spring Shell uses `ConversionService` to convert strings into the command parameter's Java type.

Example numeric parameter:

~~~java
@ShellMethod(key = "stock reserve")
public String reserve(
        @ShellOption(value = "quantity") int quantity) {
    return "Received quantity: " + quantity;
}
~~~

Inputs:

~~~text
stock reserve --quantity 12
~~~

`12` converts to `int` and the command can execute.

~~~text
stock reserve --quantity twelve
~~~

`twelve` cannot convert to an integer. The failure occurs before calling the command method; the service must not execute.

Common types to verify:

| Java Type | Valid Input | Common Invalid Input |
|---|---|---|
| `int` / `Integer` | `12`, `-4` | `twelve`, `1.5` |
| `long` / `Long` | Integer within range | Non-numeric text, out-of-range integer |
| `boolean` / `Boolean` | `true`, `false` | Unsupported literal value |
| `enum` | Valid enum constant name | Value matching no constant |
| `String` | Any string | Usually does not fail conversion |
| `Path` | Convertible path string | Format rejected by converter |

Conversion tests should verify two things: the shell displays an appropriate error, and the command/service is never invoked. Do not assert solely on output text; a custom error handler might alter the message while still failing to block business execution on invalid data.

## 4. Testing Per-Parameter Constraints

Spring Shell integrates Bean Validation. Constraint annotations on command parameters are validated before the method executes.

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ReportExportCommands {

    @ShellMethod(key = "report export", value = "Export a report.")
    public String export(
            @ShellOption(value = "name") @NotBlank String name,
            @ShellOption(value = "limit") @Min(1) @Max(500) int limit) {
        return "Exported " + limit + " rows for report " + name + ".";
    }
}
~~~

Commonly used constraints:

| Constraint | Meaning | Example |
|---|---|---|
| `@NotNull` | Value must not be null | Required object |
| `@NotBlank` | String must not be null, empty, or whitespace-only | Report name |
| `@NotEmpty` | String/collection/array must not be empty | List of IDs |
| `@Min(1)` | Number must be at least 1 | Quantity |
| `@Max(500)` | Number must not exceed 500 | Record limit |
| `@Positive` | Number must be strictly positive | Page number |
| `@Size(min=3, max=40)` | Length or collection size bounds | Username |
| `@Pattern(...)` | String must match regular expression | SKU code |

For example, `--limit 0` violates `@Min(1)`. Spring Shell displays a constraint violation message and does not invoke the method. At runtime, the message can include the option name, the violated constraint, and the rejected value.

For Bean Validation to run, a Jakarta Bean Validation implementation must be on the classpath. In Spring Boot, the common dependency is:

~~~gradle
implementation("org.springframework.boot:spring-boot-starter-validation")
~~~

If only the API is present without a validation provider, constraint annotations may not run as expected. Check the application's validation dependencies before concluding that Spring Shell's test support is broken.

## 5. Testing Cross-Option Constraints

Per-parameter constraints cannot express every rule. For instance, `--from` and `--to` may both be positive numbers yet still form an invalid range when `from > to`.

Spring Shell 3.x supports method-level Bean Validation annotations and evaluates validation before running the command method. You can build a cross-parameter constraint to validate relationships across parameters.

### 5.1. Creating the ValidRange Annotation

The annotation is placed on the command method:

~~~java
import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Documented
@Constraint(validatedBy = ValidRangeValidator.class)
@Target({ElementType.METHOD, ElementType.CONSTRUCTOR, ElementType.ANNOTATION_TYPE})
@Retention(RetentionPolicy.RUNTIME)
public @interface ValidRange {

    String message() default "from must be less than or equal to to";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
~~~

### 5.2. Writing the Cross-Parameter Validator

The validator receives the parameter array in the method's declaration order. In the command below, `from` is declared before `to`, so `values[0]` is `from` and `values[1]` is `to`.

~~~java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;
import jakarta.validation.constraintvalidation.SupportedValidationTarget;
import jakarta.validation.constraintvalidation.ValidationTarget;

@SupportedValidationTarget(ValidationTarget.PARAMETERS)
public class ValidRangeValidator
        implements ConstraintValidator<ValidRange, Object[]> {

    @Override
    public boolean isValid(
            Object[] values,
            ConstraintValidatorContext context) {

        if (values == null || values.length != 2) {
            return false;
        }

        if (values[0] == null || values[1] == null) {
            return true;
        }

        if (!(values[0] instanceof Integer from)
                || !(values[1] instanceof Integer to)) {
            return false;
        }

        if (from <= to) {
            return true;
        }

        context.disableDefaultConstraintViolation();
        context.buildConstraintViolationWithTemplate(
                "from must be less than or equal to to")
                .addConstraintViolation();
        return false;
    }
}
~~~

A cross-parameter validator only checks the relationship between values. Individual parameter constraints such as `@Min(1)` remain responsible for validating each value on its own. If a value has the wrong type or is missing, the parser, conversion, or parameter constraint must report the error; the cross-parameter validator should never blindly cast values or throw exceptions.

### 5.3. Attaching the Constraint to the Command

~~~java
import jakarta.validation.constraints.Min;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ReportCommands {

    private final ReportService reportService;

    public ReportCommands(ReportService reportService) {
        this.reportService = reportService;
    }

    @ValidRange
    @ShellMethod(key = "report range", value = "Generate a report for a range.")
    public String range(
            @ShellOption(value = "from") @Min(1) int from,
            @ShellOption(value = "to") @Min(1) int to) {

        reportService.generate(from, to);
        return "Generated report from " + from + " to " + to + ".";
    }
}
~~~

Cases:

| Command | Outcome |
|---|---|
| `report range --from 10 --to 20` | Valid |
| `report range --from 20 --to 10` | Violates cross-option constraint |
| `report range --from 0 --to 10` | Violates `@Min(1)` |
| `report range --from abc --to 10` | Type conversion error |
| `report range --from 10` | Missing mandatory `--to` option |

Never put data-mutating logic inside a validator. A validator should be a pure check—no repository calls, no network requests, and no state mutations.

## 6. Preparing Spring Shell Test Support

Spring Shell provides two testing modules:

- `spring-shell-test` contains the client, screen, and shell assertions.
- `spring-shell-test-autoconfigure` supplies `@ShellTest` and test auto-configuration.

Gradle dependency example:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-validation")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.shell:spring-shell-test")
    testImplementation("org.springframework.shell:spring-shell-test-autoconfigure")
}
~~~

Use the Spring Shell BOM matching the application version so all modules align. Never mix 3.x test modules with a 4.x runtime.

`@ShellTest` sets up a Spring test context focused on shell components. You can use `@ContextConfiguration` to point to the application configuration and inject `ShellTestClient`:

~~~java
@ShellTest
@ContextConfiguration(classes = ReportTestApplication.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class ReportCommandTests {

    @Autowired
    ShellTestClient client;
}
~~~

`@DirtiesContext` gives each test a clean context, which helps when the shell client or command state persists across runs.

## 7. Testing Missing Mandatory Options

Use a non-interactive session to send the command and inspect the screen afterward:

~~~java
@Test
void missingToOptionDoesNotCallService() {
    var session = client.nonInterative(
            "report", "range", "--from", "10").run();

    await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                    .containsText("Missing mandatory option --to"));

    verifyNoInteractions(reportService);
}
~~~

This test verifies two things:

1. The user receives a message reporting the missing mandatory option.
2. The service is not called when the parser cannot construct a valid parameter set.

In Spring Shell 3.3.x, the non-interactive session API method is spelled `nonInterative(...)`. This misspelled name was corrected to `nonInteractive(...)` in Spring Shell 3.4.2. When writing tests for a specific version, check that version's API rather than copying method names from newer releases.

## 8. Testing Invalid Value Types

Send a string that cannot be converted into a number:

~~~java
@Test
void invalidIntegerDoesNotCallService() {
    var session = client.nonInterative(
            "report", "range",
            "--from", "abc",
            "--to", "20").run();

    await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
            assertThat(session.screen().lines()).isNotEmpty());

    verifyNoInteractions(reportService);
}
~~~

Conversion messages can vary across converters, JDKs, and Spring Shell versions. If your application standardizes its own error message, assert on that exact string. In all cases, verify that the command method or service was not invoked.

You can extend this pattern to enums:

~~~java
enum OutputFormat {
    CSV, JSON
}

@ShellMethod(key = "report export")
public String export(
        @ShellOption(value = "format") OutputFormat format) {
    return "Format: " + format;
}
~~~

A test passing `--format XML` must confirm conversion fails and the report export service is not invoked. For custom converters, write dedicated unit tests for the converter itself alongside integration tests exercising the shell path.

## 9. Testing Single and Cross-Parameter Constraints

A test for `@Min(1)`:

~~~java
@Test
void zeroFromViolatesParameterConstraint() {
    var session = client.nonInterative(
            "report", "range",
            "--from", "0",
            "--to", "10").run();

    await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                    .containsText("The following constraints were not met"));

    verifyNoInteractions(reportService);
}
~~~

Test for the cross-parameter constraint:

~~~java
@Test
void reversedRangeViolatesCrossParameterConstraint() {
    var session = client.nonInterative(
            "report", "range",
            "--from", "20",
            "--to", "10").run();

    await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                    .containsText("from must be less than or equal to to"));

    verifyNoInteractions(reportService);
}
~~~

And a test for the valid path:

~~~java
@Test
void validRangeCallsService() {
    var session = client.nonInterative(
            "report", "range",
            "--from", "10",
            "--to", "20").run();

    await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
            ShellAssertions.assertThat(session.screen())
                    .containsText("Generated report from 10 to 20"));

    verify(reportService).generate(10, 20);
}
~~~

These examples use `await()` because the terminal emulator updates the screen asynchronously. Never assume every character is already rendered on the screen immediately after `run()`; wait for the expected condition.

## 10. Complete Test Structure Example

A test configuration can import the command under test and replace the service with a mock:

~~~java
@SpringBootConfiguration
@EnableAutoConfiguration
@Import(ReportCommands.class)
class ReportTestApplication {
}

@ShellTest
@ContextConfiguration(classes = ReportTestApplication.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class ReportCommandTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    ReportService reportService;

    @Test
    void missingRequiredOptionDoesNotCallService() {
        var session = client.nonInterative(
                "report", "range", "--from", "10").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Missing mandatory option --to"));

        verifyNoInteractions(reportService);
    }

    @Test
    void invalidTypeDoesNotCallService() {
        var session = client.nonInterative(
                "report", "range",
                "--from", "abc", "--to", "20").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                assertThat(session.screen().lines()).isNotEmpty());

        verifyNoInteractions(reportService);
    }

    @Test
    void invalidRangeDoesNotCallService() {
        var session = client.nonInterative(
                "report", "range",
                "--from", "20", "--to", "10").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("from must be less than or equal to to"));

        verifyNoInteractions(reportService);
    }

    @Test
    void validRangeCallsService() {
        var session = client.nonInterative(
                "report", "range",
                "--from", "10", "--to", "20").run();

        await().atMost(2, TimeUnit.SECONDS).untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Generated report from 10 to 20"));

        verify(reportService).generate(10, 20);
    }
}
~~~

This structure is illustrative. In a real project, place `ReportCommands`, `ReportService`, `ValidRange`, and `ValidRangeValidator` in appropriate packages and import the exact JUnit, Mockito, Spring Boot Test, Awaitility, and Jakarta Validation classes.

## 11. When to Use ShellTestClient vs Unit Tests?

Not every rule needs to boot the shell:

| Testing Scope | Suitable Tool | What to Verify |
|---|---|---|
| Range checking helper | Plain JUnit | `from <= to` |
| Cross-parameter validator | Jakarta Validator or JUnit | Validator returns violations when the range is inverted |
| Custom converter | Unit test | Strings convert to the right type or get rejected |
| Parser and option binding | `ShellTestClient` | Missing options, extra options, arity, and syntax |
| Type conversion via shell | `ShellTestClient` | Mistyped strings never reach the command |
| Bean Validation via shell | `ShellTestClient` | Constraints are displayed and method does not execute |
| Command and service integration | `@ShellTest` + mock/spy | Valid requests are forwarded properly to the service |
| Running artifact as OS process | Spring Boot integration test | Process output and exit code |

Unit tests run fast and stay focused on pure logic. Integration tests with `ShellTestClient` prove that the parser, conversion, validation, and result handlers are wired together properly in the application.

## 12. Input Testing Matrix

For the `report range` command, cover at least these cases:

| Category | Input | Expected Outcome | Service |
|---|---|---|---|
| Valid | `--from 10 --to 20` | Success | Called once |
| Missing option | Only `--from 10` | Reports missing `--to` | Not called |
| Missing option value | `--to` with no value | Syntax/arity error | Not called |
| Wrong type | `--from abc --to 20` | Conversion error | Not called |
| Wrong enum value | `--format XML` | Conversion error | Not called |
| Single constraint failure | `--from 0 --to 20` | Violates `@Min(1)` | Not called |
| Cross-constraint failure | `--from 20 --to 10` | Violates `@ValidRange` | Not called |
| Valid boundary | `--from 1 --to 1` | Succeeds if business rules allow | Called once |
| Invalid boundary | `--to 0` | Violates `@Min(1)` | Not called |
| Unknown option | `--form 10` | Reports invalid option or syntax error | Not called |

If a command defines a default value, add a test omitting the option to confirm the default applies. If an option is optional, test both the omitted (`null`) case and an explicitly provided value.

## 13. Verifying No Side Effects on Invalid Input

A common mistake is writing tests that only check the error message. That alone does not prove the service avoided executing before the error appeared.

For commands that write data, send emails, call external APIs, or delete resources, use mocks or spies to verify:

- `verifyNoInteractions(service)` whenever parsing, conversion, or validation fails.
- `verify(service).execute(expectedRequest)` when input is valid.
- Zero repository writes or external calls along failure paths.
- No partial records left behind when validation fails.

For multi-step business flows, test transaction rollback at the service layer using a dedicated integration test. `ShellTestClient` verifies the CLI execution path; it does not replace persistence or transaction testing.

## 14. Asserting Error Messages Without Fragile Tests

Parser and converter error wording can evolve across Spring Shell, Spring Framework, and JDK versions. Prefer:

1. Asserting on application-defined business error messages when they are part of your public contract.
2. For framework errors, asserting on a stable message fragment rather than the entire stack trace.
3. Verifying that the command method or service was never invoked.
4. Avoiding full-screen snapshot comparisons when line ordering, ANSI colors, or prompts might shift.
5. When using a custom exception resolver, testing both the error code and the message it produces.

For example, with an application-owned cross-parameter validator, you can assert verbatim on `from must be less than or equal to to`. For conversion errors, verify that the screen displays diagnostic output and the service had zero interactions, without coupling tightly to the converter's exact full sentence.

## 15. Common Pitfalls When Testing

| Mistake | Consequence | Fix |
|---|---|---|
| Calling command methods directly | Bypasses parser and conversion | Submit command lines via `ShellTestClient` |
| Failing to declare required options explicitly | Missing-option tests do not match the real contract | Use `@ShellOption` without default or declare `required` |
| Using primitives for optional options | Cannot clearly distinguish absent vs default values | Use wrappers such as `Integer` and define defaults |
| Missing Bean Validation provider | Constraints silently do not execute | Add `spring-boot-starter-validation` |
| Testing parameters only individually | Misses rules spanning multiple parameters | Add method-level cross-parameter constraints |
| Unsafe casts in validators | Invalid inputs trigger exceptions inside the validator | Check null, array length, and types before casting |
| Validator calling services | Validation tests trigger side effects | Keep validators pure with no external access |
| Asserting only on error text | Service might still have executed | Verify with Mockito `verifyNoInteractions` |
| Reading screen immediately | Flaky tests due to async terminal updates | Use Awaitility or bounded wait conditions |
| Using wrong API name for version | Tests fail to compile | 3.3.x uses `nonInterative`; 3.4.2+ uses `nonInteractive` |
| Comparing the entire screen | Brittle tests broken by prompts, colors, and layout | Assert on stable text fragments |

## 16. Recommended Testing Workflow

1. Identify which options are mandatory, optional, or have default values.
2. Document each option's Java type and active converter.
3. Identify per-parameter constraints.
4. Identify cross-parameter relationships, such as `from <= to`.
5. Write unit tests for custom validators and converters.
6. Use `@ShellTest` and `ShellTestClient` to submit commands like a user.
7. Test missing options, missing option values, wrong types, single-parameter constraint violations, and cross-parameter violations.
8. Use mocks/spies to verify services are never invoked on invalid input.
9. Verify valid commands invoke the service exactly once with the right arguments.
10. Run separate integration tests for transactions or side effects that must be guarded.

## 17. Summary

Testing Spring Shell input requires separating parser errors, type conversion errors, per-parameter constraints, and cross-option constraints. Missing mandatory options must be rejected before the method runs; mistyped strings must fail at `ConversionService`; Bean Validation constraints must be evaluated before invoking the command method.

Spring Shell 3.x supports Bean Validation on parameters as well as method-level annotations. For rules like `from <= to`, build a cross-parameter constraint annotated with `@SupportedValidationTarget(ValidationTarget.PARAMETERS)`. Use `@ShellTest` and `ShellTestClient` to exercise the full shell pipeline, then verify zero service interactions on invalid inputs. For valid commands, assert that the service receives the exact values and is invoked the expected number of times.

## References

- [Spring Shell 3.1.6 — Optional Value and Mandatory Options](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html) — mandatory options, optional options, and missing-option messages.
- [Spring Shell 3.1.6 — Validation](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html) — Bean Validation on parameters and methods prior to command execution.
- [Spring Shell 3.3.4 — Validation](https://docs.spring.io/spring-shell/reference/3.3/options/validation.html) — Bean Validation integration for command parameters.
- [Spring Shell 3.3.4 — Testing Basics](https://docs.spring.io/spring-shell/reference/3.3/testing/basics.html) — interactive and non-interactive testing with `@ShellTest` and `ShellTestClient`.
- [ShellTest API 3.3.0](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/autoconfigure/ShellTest.html) — annotation configuring the shell test context.
- [ShellTestClient API 3.3.0](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html) — creating interactive and non-interactive test sessions.
- [ShellAssertions API 3.3.0](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellAssertions.html) — assertions for content displayed on the shell screen.
- [Spring Framework — Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html) — Bean Validation and method validation integration in Spring.
