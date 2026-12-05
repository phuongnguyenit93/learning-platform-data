# Unit Testing Logic Without Spring

> **Chapter:** Test types  
> **Scope:** Spring Modulith — verification & testing  
> **Focus:** Fast, isolated testing for pure Java business rules inside an application module.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the parts of a module's logic that can be tested by instantiating Java objects directly, without a Spring `ApplicationContext`.
- Write unit tests with JUnit Jupiter (JUnit 5) for outputs, edge cases, exceptions, and business invariants.
- Use a fake or stub to isolate a dependency through an interface when the object under test needs to collaborate with another component.
- Distinguish what unit tests prove from module boundary verification via `ApplicationModules.verify()` and integration testing via `@ApplicationModuleTest`.
- Place unit tests into a CI quality gate to catch regressions early.

In a Spring Modulith architecture, each application module owns a slice of business functionality. Even though modules are wired together by Spring, the calculations, decisions, and domain business rules inside a module can often be plain Java. **Unit tests should start with this logic.** Skipping Spring at this test level keeps feedback loops short, makes failures easy to isolate, and keeps the test suite less dependent on environment configuration.

## 2. What Do Pure Java Unit Tests Verify?

A unit test isolates **the smallest meaningful unit of behavior**, such as a fee calculation method, a discount policy, an order eligibility condition, or an aggregate state transition.

| Attribute | Spring-independent unit test |
| --- | --- |
| Subject Under Test (SUT) | Plain Java class, record, function, or domain service |
| Instantiation | Using `new`, constructor, or factory; no bean container required |
| Inputs | Parameters, value objects, interface fakes/stubs |
| Observations | Return values, exceptions, state, collaborator invocations when needed |
| Not required | `@SpringBootTest`, `@ApplicationModuleTest`, database, HTTP server, message broker |
| Strengths | Fast, deterministic, failure messages closely aligned with business rules |
| Limitations | Does not verify bean configuration, transactions, persistence, event delivery, or cross-module dependency rules |

For example, in the `order` module: subtotal and discount calculations can be tested in isolation. However, that test **does not automatically detect** whether the `order` module accidentally imports an `internal` class from the `inventory` module. That is the responsibility of architecture verification tests.

### Signs Logic Should Be Separated from Spring

- A method uses many `if` branches, `switch` statements, calculations, or domain business rules while living directly inside a `@RestController` or a class that depends on too many beans.
- The logic can be described as an **input → output** relationship without querying a real database or publishing real events.
- The same rule needs to run across multiple execution flows, and you want to test it without booting the entire module.

You can extract that rule into a plain Java class and have the Spring application layer call it. **There is no need to annotate every business class with `@Component` or `@Service`**; Spring only needs to know how to create and wire the objects it actually needs to manage.

## 3. Running Example: Order Price Calculation

Suppose the `order` module has the following illustrative rules:

1. Each order line has a non-negative unit price and a positive integer quantity.
2. An order must contain at least one line.
3. `STANDARD` receives no discount; `GOLD` receives a 10% discount on the subtotal.
4. The total payable equals the subtotal minus the discount.

These are **example rules**, not assumptions about any real system's policy. We implement them using Java 17+ and `BigDecimal` to avoid the binary floating-point inaccuracies of `double` when working with money.

**`src/main/java/com/example/order/domain/OrderLine.java`**

~~~java
package com.example.order.domain;

import java.math.BigDecimal;
import java.util.Objects;

public record OrderLine(BigDecimal unitPrice, int quantity) {

    public OrderLine {
        Objects.requireNonNull(unitPrice, "unitPrice");

        if (unitPrice.signum() < 0) {
            throw new IllegalArgumentException("unitPrice must be >= 0");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }
    }

    public BigDecimal amount() {
        return unitPrice.multiply(BigDecimal.valueOf(quantity));
    }
}
~~~

Placing validation in the `OrderLine` constructor prevents an invalid order line from ever being constructed. Other business tests can therefore assume input objects satisfy basic invariants.

**`src/main/java/com/example/order/domain/OrderPriceCalculator.java`**

~~~java
package com.example.order.domain;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public final class OrderPriceCalculator {

    private static final BigDecimal GOLD_RATE = new BigDecimal("0.10");

    public enum CustomerTier {
        STANDARD, GOLD
    }

    public record Quote(
            BigDecimal subtotal,
            BigDecimal discount,
            BigDecimal total
    ) {}

    public Quote calculate(List<OrderLine> lines, CustomerTier tier) {
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(tier, "tier");

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                    "Order must contain at least one line");
        }

        BigDecimal subtotal = lines.stream()
                .map(line -> Objects.requireNonNull(line, "line").amount())
                .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal discount = tier == CustomerTier.GOLD
                ? subtotal.multiply(GOLD_RATE)
                : BigDecimal.ZERO;

        return new Quote(
                subtotal,
                discount,
                subtotal.subtract(discount));
    }
}
~~~

`OrderPriceCalculator` depends only on the JDK and types within the same module. There is no `@Autowired`, `ApplicationContext`, `Repository`, or infrastructure connection. Thus, the SUT can be instantiated directly with `new OrderPriceCalculator()` inside the test.

### Designing Test Cases Before Writing Test Code

| Scenario | Input | Expected result |
| --- | --- | --- |
| Sum multiple lines | 2 × 10,000 and 1 × 5,000, `STANDARD` | Subtotal 25,000, discount 0, total 25,000 |
| Apply customer tier | 1 × 10,000, `GOLD` | Discount 1,000, total 9,000 |
| Non-discounted tier | 1 × 10,000, `STANDARD` | Discount 0, total 10,000 |
| Empty order | Empty list | `IllegalArgumentException` |
| Invalid quantity | 0 or negative number | `IllegalArgumentException` when creating `OrderLine` |
| Negative unit price | `-1` | `IllegalArgumentException` when creating `OrderLine` |

## 4. Unit Testing with JUnit 5

**`src/test/java/com/example/order/domain/OrderPriceCalculatorTest.java`**

~~~java
package com.example.order.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import com.example.order.domain.OrderPriceCalculator.CustomerTier;

class OrderPriceCalculatorTest {

    private final OrderPriceCalculator calculator =
            new OrderPriceCalculator();

    @Test
    void sums_all_order_lines() {
        var lines = List.of(
                new OrderLine(new BigDecimal("10000.00"), 2),
                new OrderLine(new BigDecimal("5000.00"), 1));

        var quote = calculator.calculate(lines, CustomerTier.STANDARD);

        assertMoney("25000", quote.subtotal());
        assertMoney("0", quote.discount());
        assertMoney("25000", quote.total());
    }

    @ParameterizedTest
    @CsvSource({
            "STANDARD, 0, 10000",
            "GOLD, 1000, 9000"
    })
    void applies_discount_by_customer_tier(
            CustomerTier tier,
            String expectedDiscount,
            String expectedTotal) {

        var quote = calculator.calculate(
                List.of(new OrderLine(new BigDecimal("10000"), 1)),
                tier);

        assertMoney("10000", quote.subtotal());
        assertMoney(expectedDiscount, quote.discount());
        assertMoney(expectedTotal, quote.total());
    }

    @Test
    void rejects_empty_order() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(
                        List.of(), CustomerTier.STANDARD));
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -2})
    void rejects_non_positive_quantity(int quantity) {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderLine(new BigDecimal("10"), quantity));
    }

    @Test
    void rejects_negative_unit_price() {
        assertThrows(IllegalArgumentException.class,
                () -> new OrderLine(new BigDecimal("-1"), 1));
    }

    @Test
    void rejects_missing_tier() {
        assertThrows(NullPointerException.class,
                () -> calculator.calculate(
                        List.of(new OrderLine(BigDecimal.TEN, 1)),
                        null));
    }

    private static void assertMoney(String expected, BigDecimal actual) {
        assertEquals(0, new BigDecimal(expected).compareTo(actual));
    }
}
~~~

In this test:

- **Arrange:** create `OrderLine`, `CustomerTier`, and the `OrderPriceCalculator` instance.
- **Act:** invoke `calculate(...)` or the constructor whose invariants need to be verified.
- **Assert:** compare the subtotal, discount, total payable, or expected exception type.

`@ParameterizedTest` allows the same rule to be verified across multiple datasets without duplicating the test body. `BigDecimal("10.0").equals(BigDecimal("10.00"))` and `compareTo(...) == 0` have different meanings: `equals` also considers `scale`, whereas `compareTo` compares numeric value. The example uses `compareTo` because the business contract here specifies **monetary amounts**, not display decimal scale.

Note: if the application requires rounding to a currency unit, explicitly specify the `RoundingMode` policy and add tests for rounding boundaries. Do not add rounding arbitrarily to this example since the specification does not require it.

### Minimal Dependencies to Run Tests

A Spring Boot project likely already includes `spring-boot-starter-test`, which bundles the necessary testing tools at versions managed by Boot. The plain Java test above **does not use** the Spring Test Context even when the test library suite is present on the classpath.

If the project uses JUnit Jupiter standalone, you need the JUnit Jupiter API/engine and `junit-jupiter-params` for `@ParameterizedTest`, plus test runner configuration for JUnit Platform (for example `useJUnitPlatform()` in Gradle). You do not need `@SpringBootTest` just to be picked up by the test runner.

## 5. When Logic Has Dependencies: Using Ports and Fakes

In practice, the application layer of the `order` module may need to look up a customer's tier from an external source. If the pricing rules still live in `OrderPriceCalculator`, we can define a **port** for the lookup and substitute a fake/stub during unit testing.

**`src/main/java/com/example/order/application/CustomerTierLookup.java`**

~~~java
package com.example.order.application;

import com.example.order.domain.OrderPriceCalculator.CustomerTier;

@FunctionalInterface
public interface CustomerTierLookup {
    CustomerTier findTier(String customerId);
}
~~~

**`src/main/java/com/example/order/application/QuoteUseCase.java`**

~~~java
package com.example.order.application;

import java.util.List;
import java.util.Objects;

import com.example.order.domain.OrderLine;
import com.example.order.domain.OrderPriceCalculator;
import com.example.order.domain.OrderPriceCalculator.Quote;

public final class QuoteUseCase {

    private final CustomerTierLookup tierLookup;
    private final OrderPriceCalculator calculator;

    public QuoteUseCase(
            CustomerTierLookup tierLookup,
            OrderPriceCalculator calculator) {
        this.tierLookup = Objects.requireNonNull(tierLookup);
        this.calculator = Objects.requireNonNull(calculator);
    }

    public Quote quote(String customerId, List<OrderLine> lines) {
        var tier = tierLookup.findTier(customerId);
        return calculator.calculate(lines, tier);
    }
}
~~~

**`src/test/java/com/example/order/application/QuoteUseCaseTest.java`**

~~~java
package com.example.order.application;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;

import com.example.order.domain.OrderLine;
import com.example.order.domain.OrderPriceCalculator;
import com.example.order.domain.OrderPriceCalculator.CustomerTier;

class QuoteUseCaseTest {

    @Test
    void quotes_gold_customer_without_database_or_spring() {
        CustomerTierLookup fakeLookup = customerId -> {
            assertEquals("customer-42", customerId);
            return CustomerTier.GOLD;
        };
        var useCase = new QuoteUseCase(
                fakeLookup,
                new OrderPriceCalculator());

        var quote = useCase.quote(
                "customer-42",
                List.of(new OrderLine(new BigDecimal("10000"), 1)));

        assertEquals(0,
                new BigDecimal("9000").compareTo(quote.total()));
    }
}
~~~

Here, the lambda serves as a stub for `CustomerTierLookup`: it supplies a fixed result while asserting the ID passed to the port. We do not need a real database or a Spring adapter bean.

You can use Mockito with `mock(...)`, `when(...)`, and `verify(...)` when calls or interactions are an important part of the contract. However, do not mock `OrderPriceCalculator` in the `QuoteUseCase` test if the goal is to prove that the plain Java rules wire together properly. Clearly identify the **SUT** and only replace dependencies that make the test non-isolated or hard to control.

> **Important boundary:** Place interfaces and domain classes within the allowed public scope of each application module. Using fakes for unit testing **does not allow** another module to depend on this module's `internal` package. That rule must be verified separately at the architecture level.

## 6. Choosing the Right Test in Spring Modulith

| Question to answer | Appropriate test type | Spring context? |
| --- | --- | --- |
| Given unit price, quantity, and customer tier, is the total correct? | Plain Java JUnit unit test | No |
| Does the port receive the right customer ID and is its result used to calculate the price? | Unit test with fake/mock | No |
| Does a module depend on the wrong module, create a dependency cycle, or access a hidden package? | Architecture check via `ApplicationModules.of(Application.class).verify()` | No need to boot the full app like an integration test |
| Are the module's beans configured, injected properly, and executed within Spring? | `@ApplicationModuleTest` | Yes |
| Do repositories, transactions, and event publishing/consumption work properly with infrastructure? | Appropriate integration/module test, sometimes requiring a database or broker | Usually yes |

`@ApplicationModuleTest` is designed to initialize the application context for the module under test according to Spring Modulith's scope options. It is very useful for integration testing, but using it for every plain Java calculation slows tests down and lets environment configuration errors obscure business rule failures.

`ApplicationModules.verify()` checks the module model and architectural rules; it does not prove that a discount formula is right. Conversely, all the unit tests in section 4 can pass while the module structure violates dependency rules. **A quality gate should include both unit tests and architecture verification**, then add module/integration tests for real execution paths through Spring and infrastructure.

### Common Mistakes

1. **Putting `@SpringBootTest` on every test:** turns a small calculation into a context startup check; run times and failure root causes become harder to predict.
2. **Mocking the very object that holds the rule under test:** the test only confirms the mock returns configured data and does not protect the business rule.
3. **Testing only the happy path:** missing empty inputs, boundary values, nulls, and invalid-data handling policies.
4. **Conflating unit tests with module boundaries:** plain Java tests do not prevent invalid cross-module access on their own.
5. **Using real dates/times, randomness, network, or databases in unit tests:** results become flaky; pass `Clock`, random sources, or ports via constructor when truly needed.
6. **Using `BigDecimal.equals` unintentionally:** tests can fail due to differing `scale` even when two monetary values are numerically equal; or conversely miss formatting requirements if `scale` is part of the contract.

## 7. Integrating Tests into CI and Organizing the Test Suite

Following standard Maven/Gradle conventions, place tests under `src/test/java`, mirror the package of the class under test, and choose clear names like `OrderPriceCalculatorTest`. The `test` step in the pipeline runs unit tests on every commit or pull request. If the project also has `ApplicationModules.verify()` and `@ApplicationModuleTest` suites, make sure they are placed in appropriate check jobs as well, grouping by execution speed as the test count grows.

A quality gate can run in this order:

1. **Unit tests:** run fast and frequently for domain logic; no external services needed.
2. **Architecture verification:** block invalid module dependencies, dependency cycles, and visibility violations.
3. **Module/integration tests:** verify wiring, database, events, and communication between integrated parts.
4. **Accept the change** when all required stages pass; failures must clearly display the failing test and condition.

Do not interpret passing unit tests as proof that system-wide testing is complete. They only verify the behaviors described by the tests within the scope of isolated dependencies.

## 8. Hands-On Exercises

Extend the example without starting Spring:

- Add a `SILVER` customer tier with a 5% discount; write tests for `STANDARD`, `SILVER`, and `GOLD` before updating the logic.
- Define the behavior for a zero unit price and a `null` line; add tests matching your chosen contract.
- Add a maximum discount cap rule if required by the problem, then test cases where the subtotal is equal to, below, and above the threshold.
- Create another implementation of `CustomerTierLookup` backed by in-memory data to test `QuoteUseCase` across multiple customers; explain when a fake is more useful than a mock.

**Self-check criteria:** Each test prepares its own data, does not depend on execution order, does not read external environment state, has a behavior-describing name, and fails if the discount policy is intentionally broken. When running the test class standalone, you do not need to start Spring or provision a database.

## Key Takeaways

In Spring Modulith, plain Java unit tests are the first line of defense for **business logic inside a module**. Keep rules easy to invoke and verify with direct input data; use ports and fakes when you need to isolate collaborators. Then complement them with **architecture verification** to preserve module boundaries and **integration tests** to confirm Spring, persistence, transactions, and events work together when assembled.
