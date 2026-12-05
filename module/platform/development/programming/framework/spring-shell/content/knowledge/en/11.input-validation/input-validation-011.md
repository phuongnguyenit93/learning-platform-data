# Testing Constraints in the Annotation or Builder Model in Use

When a user enters a command, Spring Shell needs to validate inputs before invoking business logic. Some checks belong to the parser, such as whether an option was supplied and whether a string can be converted to an integer. Other checks are data constraints, such as a non-blank SKU code, a quantity greater than 0, or a password meeting minimum length. Afterward, the service must also enforce business rules such as whether the product exists and whether the user is authorized to adjust inventory.

Spring Shell integrates Bean Validation to check annotations on command parameters before execution. This declarative style fits annotation-based commands. When registering a command with `CommandRegistration` and a `Function<CommandContext, ?>`, the builder describes the option structure but provides no attributes equivalent to `@Min`, `@Pattern`, or `@NotBlank` per option. The target must invoke `jakarta.validation.Validator` or delegate to a service that already applies validation.

This lesson uses Spring Shell 3.1.3 as the baseline for the legacy annotation model, the new annotation model, and `CommandRegistration`; the final section compares annotation syntax in Spring Shell 4.0.4. Examples use Spring Boot 3.x, Jakarta Bean Validation, and Java 17.

## 1. Distinguishing Input Validation Layers

Not every input error is a Bean Validation error. Identify which stage the data is in and which mechanism is responsible for checking it.

| Validation Layer | Question to Answer | Example | Appropriate Mechanism |
|---|---|---|---|
| Syntax parsing | Do tokens match command syntax? | Missing `--sku`, wrong arity, unknown option | Spring Shell parser |
| Type conversion | Can the value convert to the Java type? | `abc` cannot convert to `Integer` | Spring `ConversionService` / parser |
| Data constraints | Does the bound value satisfy declared limits? | Non-blank SKU, quantity from 1 to 10,000 | Bean Validation |
| Business rules | Is the operation valid for current state? | SKU exists, sufficient stock, user authorized | Service/use case |

Example with the `stock adjust` command:

- Omitting `--sku`: the parser reports a missing required option.
- Passing `--quantity abc`: the parser cannot convert `abc` to an integer.
- Passing `--quantity 0`: conversion succeeds, but `@Min(1)` rejects the value.
- Passing `--quantity 5` for a non-existent SKU: data passes parsing and Bean Validation, but the service rejects it due to a business rule violation.

Separating these layers keeps error messages clear and targets tests at the exact component being verified.

## 2. Preparing Bean Validation

Spring Shell integrates with Jakarta Bean Validation. The application needs an implementation of this specification on the classpath; in a Spring Boot application, the standard dependency is `spring-boot-starter-validation`.

**Maven:**

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

With Spring Boot, this starter brings Hibernate Validator and required components into the application. If not using Spring Boot, configure a Bean Validation provider and optionally declare `LocalValidatorFactoryBean` to register a `Validator` in the Spring context.

Commonly used constraints:

| Annotation | Condition |
|---|---|
| `@NotNull` | Value is not `null` |
| `@NotBlank` | String is not `null`, not empty, and contains a non-whitespace character |
| `@NotEmpty` | String, collection, map, or array is not `null` and not empty |
| `@Size(min, max)` | Length/size of string/collection/array falls within bounds |
| `@Min(value)` / `@Max(value)` | Numeric value falls within bounds |
| `@Positive` / `@PositiveOrZero` | Numeric value is positive or non-negative |
| `@Pattern(regexp)` | String matches regular expression |
| `@Email` | String has an email format accepted by the validator |
| `@Valid` | Cascades validation into nested objects |

Constraints take effect only when a validator is actually invoked. Placing annotations on a field or parameter does not automatically validate every plain Java call across the application.

## 3. Legacy Annotation Model: `@ShellMethod` and `@ShellOption`

In Spring Shell 3.1.x, the legacy annotation model uses `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. Spring Shell reads constraints on command parameters and checks them before invoking the method.

For example, a product code must match `SKU-` followed by 3 to 12 uppercase letters or digits; adjustment quantity must fall between 1 and 10,000:

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class StockCommands {

    private final InventoryService inventoryService;

    public StockCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @ShellMethod(value = "Adjust inventory quantity.", key = "stock adjust")
    public String adjust(
            @ShellOption(value = "--sku")
            @NotBlank
            @Pattern(regexp = "SKU-[A-Z0-9]{3,12}")
            String sku,
            @ShellOption(value = "--quantity")
            @Min(1)
            @Max(10000)
            int quantity) {

        return inventoryService.adjust(sku, quantity);
    }
}
```

Sample commands:

```text
shell:>stock adjust --sku SKU-123 --quantity 5
Inventory adjusted.

shell:>stock adjust --sku SKU-123 --quantity 0
The following constraints were not met:
  --quantity int : must be greater than or equal to 1

shell:>stock adjust --sku bad-code --quantity 5
The following constraints were not met:
  --sku String : must match "SKU-[A-Z0-9]{3,12}"
```

Actual messages depend on the version, message bundle, and result rendering. The key point is that when a constraint fails, the `adjust` method is never called.

### 3.1. Distinguishing `required` from `@NotBlank`

Required options and content-checking constraints solve two different problems:

- `@ShellOption` with no default (or corresponding mandatory configuration) makes the parser require the user to pass the option.
- `@NotBlank` validates the string value after binding.

If a user passes `--sku ""` or `--sku "   "`, the option is present, so a required check alone cannot reject empty strings. `@NotBlank` handles that case. `@NotNull` does not replace `@NotBlank` either, since an empty string is not `null`.

### 3.2. Constraints on Methods

Spring Shell 3.1.3 documentation states that constraints on command parameters and method-level constraints are triggered before command execution. Method-level constraints are useful for conditions spanning multiple parameters, such as a start date preceding an end date.

For custom cross-parameter constraints, declare the validator per the Bean Validation API with `@SupportedValidationTarget(ValidationTarget.PARAMETERS)`. This is an advanced extension; for simple commands, prefer per-parameter constraints or map inputs into a request object for centralized validation.

## 4. New Annotation Model in Spring Shell 3.1.x

Spring Shell 3.1.x includes a newer annotation model using `@Command` and `@Option`. Bean Validation constraints are still placed directly on command method parameters; the difference lies in the annotations used to register commands and options.

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class StockCommands {

    private final InventoryService inventoryService;

    public StockCommands(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @Command(command = "stock adjust", description = "Adjust inventory quantity.")
    public String adjust(
            @Option(longNames = "sku", required = true)
            @NotBlank
            @Pattern(regexp = "SKU-[A-Z0-9]{3,12}")
            String sku,
            @Option(longNames = "quantity", required = true)
            @Min(1)
            @Max(10000)
            int quantity) {

        return inventoryService.adjust(sku, quantity);
    }
}
```

The command class must be registered via `@EnableCommand` or `@CommandScan` according to the application configuration. The example above illustrates only the command and constraint declarations.

### 4.1. Do Not Mix Annotations from Both Models

| Purpose | Legacy Model | New Annotation Model |
|---|---|---|
| Mark command class | `@ShellComponent` | Spring bean, typically `@Component` |
| Mark command method | `@ShellMethod` | `@Command` |
| Declare option name | `@ShellOption` | `@Option` |
| Data constraints | `@NotBlank`, `@Min`, `@Pattern`, ... | Same Bean Validation constraints |

Do not place `@ShellOption` on a `@Command` method or `@Option` on a legacy method and expect the framework to merge both models automatically. Pick one consistent command registration style; Jakarta Validation constraints work across both.

## 5. Programmatic Model: Distinguishing Parser Checks from Bean Validation

With `CommandRegistration`, the builder describes the command and options. Settings such as `.required()`, `.type(...)`, `.arity(...)`, and `.defaultValue(...)` control input parsing and binding.

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock adjust")
        .withOption()
            .longNames("sku")
            .type(String.class)
            .required()
            .and()
        .withOption()
            .longNames("quantity")
            .type(Integer.class)
            .required()
            .and()
        .withTarget()
            .function(context -> {
                String sku = context.getOptionValue("sku");
                Integer quantity = context.getOptionValue("quantity");
                return inventoryService.adjust(sku, quantity);
            })
            .and()
        .build();
```

The builder automatically rejects missing options or values that cannot convert to the declared type. However, `.required()` does not check whether a string is blank, `.type(Integer.class)` does not check whether quantity is positive, and `.arity(...)` only checks the number of received tokens. These configurations do not replace `@NotBlank`, `@Min`, or `@Max`.

For `Function<CommandContext, ?>` targets, the builder has no equivalent constraint attributes to attach `@Min` or `@Pattern` directly to each `OptionSpec`. Create an input object with constraints and invoke `Validator.validate(...)` before calling the service.

## 6. Manual Bean Validation Inside a Builder Target

Create a request object grouping the values to validate. Constraints placed on record components are used by Bean Validation when validating an instance.

```java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record AdjustStockRequest(
        @NotBlank
        @Pattern(regexp = "SKU-[A-Z0-9]{3,12}")
        String sku,
        @NotNull
        @Min(1)
        @Max(10000)
        Integer quantity) {
}
```

Next, inject `jakarta.validation.Validator` into the command registration configuration:

```java
import java.util.Comparator;
import java.util.stream.Collectors;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
public class StockCommandConfiguration {

    @Bean
    CommandRegistration adjustStockCommand(
            Validator validator,
            InventoryService inventoryService) {

        return CommandRegistration.builder()
                .command("stock adjust")
                .description("Adjust inventory quantity.")
                .withOption()
                    .longNames("sku")
                    .type(String.class)
                    .required()
                    .and()
                .withOption()
                    .longNames("quantity")
                    .type(Integer.class)
                    .required()
                    .and()
                .withTarget()
                    .function(context -> {
                        AdjustStockRequest request = new AdjustStockRequest(
                                context.getOptionValue("sku"),
                                context.getOptionValue("quantity"));

                        var violations = validator.validate(request);
                        if (!violations.isEmpty()) {
                            String message = violations.stream()
                                    .sorted(Comparator.comparing(v ->
                                            v.getPropertyPath().toString()))
                                    .map(v -> v.getPropertyPath() + ": " + v.getMessage())
                                    .collect(Collectors.joining("; "));
                            throw new IllegalArgumentException(
                                    "Invalid data: " + message);
                        }

                        return inventoryService.adjust(
                                request.sku(), request.quantity());
                    })
                    .and()
                .build();
    }
}
```

In this example, the parser still checks required options and converts `quantity` to `Integer`. After constructing `AdjustStockRequest`, Bean Validation checks the SKU format and quantity bounds. Only when zero violations remain does the target invoke `inventoryService.adjust(...)`.

To preserve friendly error messages and appropriate exit codes, use a dedicated input exception and configure a `CommandExceptionResolver` for the command. Never return a success result when validation fails.

### 6.1. Why Group Data into a Request Object?

A request object makes it easy to check multi-field constraints and reuse the same constraints across multiple input channels. For example, if `startDate` must precede `endDate`, place a class-level constraint on the request and validate the entire object with `validator.validate(request)`.

Avoid placing database queries inside a `ConstraintValidator` just to verify whether an SKU exists. That is a business rule belonging in the service, where transactions, permissions, and proper context reside.

## 7. Validating in the Service/Use Case

A service can be invoked from the CLI, a REST API, batch jobs, or message consumers. Critical rules must be enforced in the business layer so they do not depend on whether the caller went through Spring Shell.

Example:

```java
public String adjust(String sku, int quantity) {
    Product product = productRepository.findBySku(sku)
            .orElseThrow(() -> new ProductNotFoundException(sku));

    if (quantity > product.getMaximumAdjustment()) {
        throw new InvalidStockAdjustmentException(
                "Quantity exceeds allowed adjustment limit.");
    }

    // Check permissions, warehouse status, and update per business rules.
    return "Inventory adjusted.";
}
```

If you want to use Bean Validation at the service boundary, declare constraints on method parameters and enable Spring method validation with `@Validated` on the class. That is Spring Framework's method validation mechanism based on AOP proxies. It is distinct from Spring Shell checking constraints on command parameters prior to target execution.

## 8. Testing Constraints in the Annotation Model

Maintain two layers of tests: standalone validator/constraint tests and integration tests through Spring Shell. Unit tests verify the rule itself; integration tests verify Spring Shell actually activates the rule before invoking the command.

### 8.1. Unit Tests for the Request or Constraint

With the annotation model, you can directly test the object or validator used by the command. Example testing a request object:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Set;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class AdjustStockRequestValidationTests {

    @Autowired
    Validator validator;

    @Test
    void rejectsZeroQuantity() {
        AdjustStockRequest request = new AdjustStockRequest("SKU-123", 0);

        Set<ConstraintViolation<AdjustStockRequest>> violations =
                validator.validate(request);

        assertThat(violations)
                .anySatisfy(violation -> {
                    assertThat(violation.getPropertyPath().toString())
                            .isEqualTo("quantity");
                });
    }

    @Test
    void rejectsMalformedSku() {
        AdjustStockRequest request = new AdjustStockRequest("bad", 5);

        Set<ConstraintViolation<AdjustStockRequest>> violations =
                validator.validate(request);

        assertThat(violations)
                .anySatisfy(violation -> {
                    assertThat(violation.getPropertyPath().toString())
                            .isEqualTo("sku");
                });
    }
}
```

This unit test checks constraints on the request. For annotated commands, an integration test is still needed to prove Spring Shell reads the annotations on the method parameters.

### 8.2. Integration Tests via `ShellTestClient`

Spring Shell 3.1.3 provides `spring-shell-test` and `spring-shell-test-autoconfigure`. `@ShellTest` sets up the shell testing environment; `ShellTestClient` runs commands non-interactively and reads the resulting screen.

```java
import static org.awaitility.Awaitility.await;
import static java.util.concurrent.TimeUnit.SECONDS;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.annotation.DirtiesContext;

@ShellTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_EACH_TEST_METHOD)
class StockCommandValidationTests {

    @Autowired
    ShellTestClient client;

    @MockBean
    InventoryService inventoryService;

    @Test
    void rejectsQuantityBelowMinimumBeforeCallingService() {
        var session = client.nonInterative(
                "stock", "adjust",
                "--sku", "SKU-123",
                "--quantity", "0")
                .run();

        await().atMost(2, SECONDS).untilAsserted(() -> {
            ShellAssertions.assertThat(session.screen())
                    .containsText("The following constraints were not met")
                    .containsText("--quantity");
        });

        org.mockito.Mockito.verifyNoInteractions(inventoryService);
    }
}
```

`nonInterative(...)` is the API name in Spring Shell 3.1.x. Newer versions may provide `nonInteractive(...)`; use the API matching your dependency version. In Spring Shell 4.0.4, the validation section illustrates command errors with status `USAGE_ERROR`, so verify both the error content and that the target is not executed.

## 9. Testing Constraints in the Programmatic Builder

For `Function`-based builder targets, test both the validator and the command execution path:

1. Unit test `validator.validate(request)` with valid and invalid data.
2. Integration test sending tokens through `CommandRegistration` and verify the target does not invoke the service when the request violates constraints.
3. Separately test parser errors such as missing options, wrong types, or wrong arity; these are not Bean Validation violations.

Example unit test for a request used in a builder:

```java
@Test
void builderRequestRejectsQuantityAboveLimit() {
    AdjustStockRequest request = new AdjustStockRequest("SKU-123", 10001);

    var violations = validator.validate(request);

    assertThat(violations)
            .anySatisfy(violation -> {
                assertThat(violation.getPropertyPath().toString())
                        .isEqualTo("quantity");
            });
}
```

In the integration test for the builder command, send `stock adjust --sku SKU-123 --quantity 0`, verify the `Invalid data` message references `quantity`, and assert `InventoryService` was never called. Send `--quantity abc` in a separate test to confirm the parser rejects conversion errors before the Function executes.

If the builder uses `.withTarget().method(...)` to call a POJO method instead of a Function, verify the method target adapter's behavior on your exact version. When consistent behavior is needed, place validation explicitly in the request/service or use a Function and call `Validator` directly as shown above.

## 10. Testing Custom and Multi-Field Constraints

When built-in constraints cannot express a rule, create a `@Constraint` annotation and a `ConstraintValidator` class.

For example, business rules require a start date not to follow an end date. Create a request object with a class-level `@ValidDateRange` constraint and call `validator.validate(request)` in the builder target. With annotated commands, the constraint can be placed on a request parameter type and cascaded via `@Valid` if the binding pipeline supports that type.

When testing custom constraints, include:

- Values right on the lower and upper bounds.
- Values one unit outside each bound.
- `null`, empty strings, or empty collections if those cases are meaningful.
- Both cross-field cases: start date before end date and start date after end date.
- Message templates and interpolated messages.
- Verification that the constraint never mutates data or calls services unexpectedly.

## 11. Common Testing Pitfalls

| Symptom | Cause | Solution |
|---|---|---|
| Annotations exist on parameters yet no validation error occurs | Missing Bean Validation provider or command bypasses Spring Shell's validation mechanism | Check `spring-boot-starter-validation` dependency, registration model, and version |
| Missing option fails yet empty string passes | Only `required` was configured without `@NotBlank` | Combine requiredness with content constraints |
| `--quantity abc` produces parse error instead of `@Min` | Type conversion fails before Bean Validation | Test parse errors separately; use a valid integer outside bounds to test `@Min` |
| Builder command does not trigger `@Min` on Function target | Function only receives `CommandContext`; builder does not apply constraints to option values automatically | Construct a request object and call `Validator.validate` in the target |
| Validation fails yet service still runs | Target calls service before checking violations | Call the service only when the violations set is empty |
| Shell startup test hangs or flakes | Test accidentally launches interactive REPL or reads screen too early | Use non-interactive `ShellTestClient` and wait for output with Awaitility |
| Test cannot find error message text | Text varies by locale or version | Assert stable substrings, option names, or `ConstraintViolation` instead of exact full-string matches |
| Service constraint does not run | Service lacks method validation or call bypasses Spring proxy | Verify `@Validated`, provider, and proxy call path |

## 12. Recommended Test Matrix

For the inventory adjustment command, cover at least these cases:

| Input | Expected Handling Layer | Expected Outcome |
|---|---|---|
| Omit `--sku` | Parser | Reports missing required option |
| `--sku ""` | Bean Validation | `@NotBlank` fails |
| `--sku bad` | Bean Validation | `@Pattern` fails |
| `--quantity abc` | Parser/conversion | Cannot convert to Integer |
| `--quantity 0` | Bean Validation | `@Min(1)` fails |
| `--quantity 10001` | Bean Validation | `@Max(10000)` fails |
| `--quantity 5` with non-existent SKU | Service | Reports product not found |
| `--quantity 5` with valid SKU | Service | Adjustment succeeds |

With the annotation model, verify constraints activate before the command method runs. With the builder model, verify the Function calls `Validator` before calling the service. In both models, verify error messages are clear enough for operators to fix the right option.

## 13. Design Principles

- Use constraints on command parameters for simple, independent per-parameter checks.
- Use a request object when multiple fields must be validated together or constraints must be reused across inputs.
- Use `.required()`, `.type()`, `.arity()`, and `.defaultValue()` in builders for option structure and parsing.
- Use `Validator` inside Function targets when a builder needs Bean Validation constraints.
- Keep business rules and state invariants protected inside services, even when commands already passed Bean Validation.
- Never substitute `@NotNull` for `@NotBlank`; never substitute `required` for string content checks.
- Test parsing, Bean Validation, and business rules separately to pinpoint which layer owns each failure.
- Avoid putting sensitive information such as passwords in error messages or logs. Official Spring Shell examples likewise advise against printing passwords to the terminal.

## 14. Version Boundaries

Spring Shell 3.1.3 documents the legacy annotation model (`@ShellMethod`, `@ShellOption`), the new annotation model (`@Command`, `@Option`), and the programmatic model (`CommandRegistration`). The Validation section of the 3.1.3 docs states that constraints on command parameters and method-level constraints are triggered prior to execution.

Spring Shell 4.x removed the legacy annotation model. In Spring Shell 4.0.4, the Option Validation documentation illustrates constraints on `@Option` parameters of `@Command` methods; errors are displayed with the option name and `USAGE_ERROR` status. For builder targets receiving `CommandContext`, continue separating parser configuration from explicit Bean Validation checks.

When upgrading versions, rerun integration tests for every command. Do not rely solely on `Validator` unit tests, because unit tests do not prove Spring Shell wired annotations, parser, target, and result handler together properly.

## 15. Summary

In the annotation model, Spring Shell reads Bean Validation constraints directly on command parameters and validates them before invoking the method. Use `@NotBlank`, `@Pattern`, `@Min`, `@Max`, and other suitable constraints; combine option requiredness with content constraints to handle both missing and blank values.

In the programmatic builder, `.required()`, `.type()`, and `.arity()` check input structure. For Function targets, build a constrained request object, call `Validator.validate(...)`, handle violations, and only then call the service. Always test across all three layers—parser, Bean Validation, and business logic—using `ShellTestClient` integration tests to confirm commands enforce constraints end to end.

## References

- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 5.7 Validation, 4.1 Registration, and 11 Testing.
- [Spring Shell 4.0.4 Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html) — constraints on `@Option` parameters, violation messages, and `USAGE_ERROR` status.
- [Spring Shell 4.0.4 Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — `@Command`, `@Option` declarations, and parameter structure.
- [Spring Shell 3.1.x ShellTestClient API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/test/ShellTestClient.html) — running interactive and non-interactive shell sessions in tests.
- [Spring Framework: Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html) — providers, `Validator`, custom constraints, and method validation.
- [Spring Boot: Validation](https://docs.spring.io/spring-boot/reference/io/validation.html) — method validation setup and Bean Validation dependencies in Spring Boot applications.
