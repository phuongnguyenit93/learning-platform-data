# Unit Testing Business Logic Without Starting a Terminal

A Spring Shell command typically receives options, translates input data into service calls, and formats the result for display. Pricing rules, order status checks, discount calculations, or access-control checks belong to the business logic layer. Those rules need to be tested frequently, without opening a terminal, starting a REPL, or creating a Spring application context for every single test.

Business logic unit tests invoke the target object directly, pass in test data, and assert on the return value or side effects. External dependencies such as repositories, payment gateways, or inventory services can be replaced with mocks or fakes. The tests run fast, remain deterministic, and focus squarely on the behavior of the business layer.

In Spring Shell 3.x, a command acts as an adapter that communicates with the user. You can test business services independently first, and then unit test command methods by instantiating the command object and injecting mock services. Concerns like command syntax parsing, option binding, command registration, and terminal output require a different kind of test at the integration layer.

After this lesson, you will be able to:

- Distinguish business logic unit tests from command tests and integration tests.
- Write JUnit Jupiter tests without starting a Spring context or terminal.
- Use Mockito to replace external dependencies and AssertJ to verify results.
- Test valid inputs, boundary values, error cases, and dependency interactions.
- Test command methods as adapters without emulating a terminal.
- Choose appropriately between fakes, mocks, and stubs.
- Recognize the limits of direct method calls when transactions or AOP proxies are involved.
- Structure tests to run fast, reliably, and remain easy to maintain.

> Examples use Java 17+, JUnit Jupiter 5, Mockito, and AssertJ. Spring Shell 3.x only appears at the command layer; business unit tests do not need to initialize Spring Shell.

## 1. Separating Business Logic from the Terminal Interface

Consider the command:

~~~text
orders quote --customer-id C102 --sku BOOK-01 --quantity 2
~~~

The command accepts options, invokes the pricing service, and returns the result. Parsing `--quantity 2` into an integer is Spring Shell's responsibility. Calculating the subtotal, applying discounts, and determining the total belongs to business logic.

~~~mermaid
flowchart TD
    A[User enters command] --> B[Spring Shell parser and argument binding]
    B --> C[OrderCommands]
    C --> D[OrderPricingService]
    D --> E[Business rules]
    E --> F[ProductCatalog / DiscountPolicy]
    F --> D
    D --> C
    C --> G[Displayed output]
~~~

Unit tests for `OrderPricingService` start directly at the service and bypass parsing, the terminal, and the renderer. As a result, when a discount rule changes, the tests do not need to spin up a shell session just to verify a calculation.

| Test Type | What It Verifies | Terminal Needed? | Spring Context Needed? |
|---|---|---:|---:|
| Domain/service unit test | Business rules in a single class or small group of classes | No | No |
| Command method unit test | Logic converting bound options into service calls and messages | No | No |
| Spring Shell command test | Command registration, command/option parsing, and command output | Usually no physical terminal; uses test support | Usually has a test context |
| Integration test | Multiple beans, database, transactions, configuration, or external systems | Depends on goal | Usually yes |
| End-to-end terminal test | Keypresses, prompts, terminal rendering, and real output | Yes | Possibly |

You do not need to test every layer using the same kind of test. Place tests close to where the rules live: test business rules in the domain/service layer, and test parsing and terminal behavior at the Spring Shell layer.

## 2. Configuring Test Dependencies

If the project uses Spring Boot, `spring-boot-starter-test` normally provides JUnit Jupiter, Mockito, AssertJ, and common testing utilities. Declare the dependency with test scope:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

If the project does not use the Spring Boot starter, declare the required libraries individually:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.assertj</groupId>
    <artifactId>assertj-core</artifactId>
    <scope>test</scope>
</dependency>
~~~

Dependency versions should be managed by the Spring Boot BOM or the project's dependency management to avoid mixing incompatible versions.

A typical JUnit Jupiter test only needs:

~~~java
import org.junit.jupiter.api.Test;

class ExampleTest {

    @Test
    void calculatesExpectedValue() {
        // Arrange, Act, Assert.
    }
}
~~~

There is no `@SpringBootTest`, `SpringApplication.run(...)`, `Terminal`, `ShellTestClient`, or REPL startup in this test. JUnit creates the test instance, runs the method, and finishes.

## 3. Business Example: Order Quote Calculation

Extract external dependency contracts away from the service:

~~~java
import java.math.BigDecimal;

public interface ProductCatalog {
    BigDecimal unitPriceOf(String sku);
}

public interface DiscountPolicy {
    BigDecimal discountFor(String customerId, BigDecimal subtotal);
}
~~~

Define the data models:

~~~java
import java.math.BigDecimal;

public record OrderLine(String sku, int quantity) {
}

public record Quote(
        BigDecimal subtotal,
        BigDecimal discount,
        BigDecimal total) {
}
~~~

The service encapsulating the business rules:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;

public class OrderPricingService {

    private static final BigDecimal ZERO = BigDecimal.ZERO;

    private final ProductCatalog catalog;
    private final DiscountPolicy discountPolicy;

    public OrderPricingService(
            ProductCatalog catalog,
            DiscountPolicy discountPolicy) {
        this.catalog = catalog;
        this.discountPolicy = discountPolicy;
    }

    public Quote calculate(String customerId, List<OrderLine> lines) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId must not be blank.");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain at least one line.");
        }

        BigDecimal subtotal = ZERO;
        for (OrderLine line : lines) {
            if (line == null || line.sku() == null || line.sku().isBlank()) {
                throw new IllegalArgumentException("Invalid SKU.");
            }
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException("Quantity must be greater than 0.");
            }

            BigDecimal unitPrice = Objects.requireNonNull(
                    catalog.unitPriceOf(line.sku()),
                    "Product price not found.");
            if (unitPrice.signum() < 0) {
                throw new IllegalStateException("Product price must not be negative.");
            }

            subtotal = subtotal.add(
                    unitPrice.multiply(BigDecimal.valueOf(line.quantity())));
        }

        BigDecimal discount = Objects.requireNonNull(
                discountPolicy.discountFor(customerId, subtotal),
                "DiscountPolicy must return a value.");

        if (discount.signum() < 0 || discount.compareTo(subtotal) > 0) {
            throw new IllegalStateException("Invalid discount amount.");
        }

        return new Quote(subtotal, discount, subtotal.subtract(discount));
    }
}
~~~

The service has no dependency on Spring Shell, a terminal, or an application context. It receives `ProductCatalog` and `DiscountPolicy` via its constructor, allowing tests to pass mocks or fakes.

In a real project, you can replace `IllegalArgumentException` and `IllegalStateException` with clearly named domain exceptions. This example keeps the code concise to focus on test structure.

## 4. Writing Unit Tests with JUnit, Mockito, and AssertJ

The test uses `MockitoExtension` to create mocks and inject them into the service. This extension runs with JUnit Jupiter without starting Spring:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderPricingServiceTest {

    @Mock
    ProductCatalog catalog;

    @Mock
    DiscountPolicy discountPolicy;

    @InjectMocks
    OrderPricingService service;

    @Test
    void calculatesSubtotalDiscountAndTotal() {
        when(catalog.unitPriceOf("BOOK-01"))
                .thenReturn(new BigDecimal("12.50"));
        when(discountPolicy.discountFor(
                "C102", new BigDecimal("25.00")))
                .thenReturn(new BigDecimal("2.50"));

        Quote quote = service.calculate(
                "C102",
                List.of(new OrderLine("BOOK-01", 2)));

        assertThat(quote.subtotal()).isEqualByComparingTo("25.00");
        assertThat(quote.discount()).isEqualByComparingTo("2.50");
        assertThat(quote.total()).isEqualByComparingTo("22.50");

        verify(catalog).unitPriceOf("BOOK-01");
        verify(discountPolicy).discountFor(
                "C102", new BigDecimal("25.00"));
    }
}
~~~

The test follows three phases:

1. **Arrange:** stub the unit price returned by the catalog and the discount amount.
2. **Act:** invoke `service.calculate(...)` directly.
3. **Assert:** verify subtotal, discount, total, and the expected dependency invocations.

`isEqualByComparingTo` is suited for `BigDecimal` when comparing numeric values regardless of scale. For instance, `25.0` and `25.00` represent the same numeric value even though `BigDecimal.equals()` distinguishes scale.

### Testing Invalid Input

Input validation rules should be tested without setting up irrelevant mock behavior:

~~~java
@Test
void rejectsAnEmptyOrder() {
    assertThatThrownBy(() -> service.calculate("C102", List.of()))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("at least one line");

    verifyNoInteractions(catalog, discountPolicy);
}
~~~

This test verifies that the service rejects an empty order before accessing the catalog or discount policy. It checks both the failure outcome and the critical short-circuit order.

### Testing Boundary Quantities

~~~java
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(ints = {0, -1, -10})
void rejectsNonPositiveQuantity(int quantity) {
    assertThatThrownBy(() -> service.calculate(
            "C102",
            List.of(new OrderLine("BOOK-01", quantity))))
            .isInstanceOf(IllegalArgumentException.class)
            .hasMessageContaining("Quantity must be greater than 0");

    verifyNoInteractions(catalog, discountPolicy);
}
~~~

A parameterized test exercises the same rule across multiple boundary values. This approach is shorter and clearer than duplicating nearly identical test methods.

### Testing Invalid Results from Dependencies

~~~java
@Test
void rejectsDiscountGreaterThanSubtotal() {
    when(catalog.unitPriceOf("BOOK-01"))
            .thenReturn(new BigDecimal("10.00"));
    when(discountPolicy.discountFor(
            "C102", new BigDecimal("10.00")))
            .thenReturn(new BigDecimal("12.00"));

    assertThatThrownBy(() -> service.calculate(
            "C102",
            List.of(new OrderLine("BOOK-01", 1))))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("Invalid discount");
}
~~~

This test ensures the service does not accept invalid outputs from a dependency. Even if the policy is maintained by the same team, the test catches contract mismatches between collaborators. Do not mock every method indiscriminately; only mock the boundaries the test needs to control.

## 5. When to Use a Mock, Fake, or Stub?

Mocks are not the only option. Choose a test double based on your testing goal:

| Type | Characteristics | Use When |
|---|---|---|
| Stub | Returns predefined data | You only need to supply inputs from a dependency |
| Mock | Allows verifying calls and arguments | Interaction behavior itself is part of the contract to assert |
| Fake | Lightweight working implementation, typically in-memory | You need to test multiple rules against a dependency with realistic behavior |
| Spy | Wraps a real object and observes selected calls | You want to track specific interactions while keeping the real implementation |

Example fake catalog:

~~~java
import java.math.BigDecimal;
import java.util.Map;

class InMemoryProductCatalog implements ProductCatalog {

    private final Map<String, BigDecimal> prices;

    InMemoryProductCatalog(Map<String, BigDecimal> prices) {
        this.prices = Map.copyOf(prices);
    }

    @Override
    public BigDecimal unitPriceOf(String sku) {
        BigDecimal price = prices.get(sku);
        if (price == null) {
            throw new IllegalArgumentException("SKU not found: " + sku);
        }
        return price;
    }
}
~~~

A test can use the fake to verify pricing rules across multiple products:

~~~java
@Test
void calculatesTotalForSeveralProducts() {
    ProductCatalog catalog = new InMemoryProductCatalog(Map.of(
            "BOOK-01", new BigDecimal("12.50"),
            "PEN-02", new BigDecimal("3.00")));

    DiscountPolicy noDiscount = (customerId, subtotal) -> BigDecimal.ZERO;
    OrderPricingService service = new OrderPricingService(catalog, noDiscount);

    Quote quote = service.calculate("C102", List.of(
            new OrderLine("BOOK-01", 2),
            new OrderLine("PEN-02", 3)));

    assertThat(quote.total()).isEqualByComparingTo("34.00");
}
~~~

Fakes work well when testing collaborating objects without having to assert on every individual call. Mocks are useful when you need to guarantee a dependency is called with exact arguments or never called on invalid input.

## 6. Testing Command Methods Without Booting a Terminal

A command is an adapter between Spring Shell and a service. If a command method accepts plain Java parameters, you can invoke the method directly in a unit test. Instantiate the command object via its constructor and pass a mock service:

~~~java
@ShellComponent
public class OrderCommands {

    private final OrderPricingService pricingService;

    public OrderCommands(OrderPricingService pricingService) {
        this.pricingService = pricingService;
    }

    @ShellMethod(key = "orders quote", value = "Calculate an order quote.")
    public String quote(
            @ShellOption("--customer-id") String customerId,
            @ShellOption("--sku") String sku,
            @ShellOption("--quantity") int quantity) {

        Quote quote = pricingService.calculate(
                customerId,
                List.of(new OrderLine(sku, quantity)));

        return "Total: " + quote.total().toPlainString();
    }
}
~~~

Command test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.anyList;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class OrderCommandsTest {

    @Test
    void delegatesToPricingServiceAndFormatsTheResult() {
        OrderPricingService pricingService =
                Mockito.mock(OrderPricingService.class);

        when(pricingService.calculate(eq("C102"), anyList()))
                .thenReturn(new Quote(
                        new BigDecimal("25.00"),
                        new BigDecimal("2.50"),
                        new BigDecimal("22.50")));

        OrderCommands commands = new OrderCommands(pricingService);

        String output = commands.quote("C102", "BOOK-01", 2);

        assertThat(output).isEqualTo("Total: 22.50");
        verify(pricingService).calculate(
                eq("C102"),
                eq(List.of(new OrderLine("BOOK-01", 2))));
    }
}
~~~

This test verifies that the command method calls the service with the bound arguments and formats the returned string. It does not test whether Spring Shell accurately parses the command string `orders quote --customer-id C102 ...`. When calling a Java method directly, `@ShellMethod` and `@ShellOption` annotations are passive metadata; the parser is not involved.

If a command method only forwards arguments and returns the result, you may not need exhaustive tests for every trivial line. Focus on meaningful mapping, error messaging, or conversion logic.

## 7. Keeping Business Rules in Services Instead of Commands

A common design smell is putting calculations or business decisions directly inside commands:

~~~java
@ShellMethod(key = "orders discount")
public String discount(String customerId, BigDecimal amount) {
    if (amount.compareTo(new BigDecimal("100")) > 0) {
        amount = amount.multiply(new BigDecimal("0.9"));
    }
    // More rules...
    return amount.toPlainString();
}
~~~

When rules live in the command, tests have to instantiate the command class and may become coupled to CLI presentation details. If the same business logic is later invoked from a REST API or scheduler, the logic risks being duplicated.

Move the rules into a service or domain object:

~~~java
public class DiscountCalculator {

    public BigDecimal apply(BigDecimal amount) {
        if (amount.compareTo(new BigDecimal("100")) > 0) {
            return amount.multiply(new BigDecimal("0.9"));
        }
        return amount;
    }
}
~~~

Then unit test `DiscountCalculator` directly. The command only accepts input, delegates to the service, and formats the result. This keeps tests independent of the terminal and preserves a single source of truth across all adapters.

## 8. Testing Exceptions and Error Messages

Services should throw exceptions describing business failures; commands or UI layers decide how to present them. You can verify both the exception type and relevant context:

~~~java
@Test
void rejectsUnknownProduct() {
    when(catalog.unitPriceOf("UNKNOWN"))
            .thenThrow(new ProductNotFoundException("UNKNOWN"));

    assertThatThrownBy(() -> service.calculate(
            "C102",
            List.of(new OrderLine("UNKNOWN", 1))))
            .isInstanceOf(ProductNotFoundException.class)
            .hasMessageContaining("UNKNOWN");
}
~~~

Do not assert merely that an exception occurred without verifying what triggered it. Confirm the exact exception type, ensure relevant details are preserved, and check that downstream dependencies are not called after the error occurs.

If a command catches exceptions to produce user-friendly messages, write a dedicated command unit test for that mapping. You do not need to launch a terminal just to verify a formatted return string.

Never expose stack traces, passwords, tokens, or sensitive data in user-facing error messages. Tests can assert that public messages omit those sensitive fields.

## 9. Testing Time, Randomness, and Files Without Booting the Application

A reliable unit test should not depend on wall-clock time, the network, or a developer's local directories. Inject volatile sources as replaceable dependencies:

| Source of Volatility | How to Make It Testable |
|---|---|
| Current time | Inject `Clock`, use `Clock.fixed(...)` in tests |
| Random ID generation | Inject a generator or supplier |
| External HTTP/API | Inject a client interface and use a mock or fake |
| Database | Unit test services with repository mocks; use separate integration tests for real queries |
| File system | Inject a storage interface or use JUnit's temporary directory |
| External processes | Inject a process runner interface; avoid launching real executables in unit tests |
| Environment variables | Inject configuration via constructor or configuration objects |

Example with `Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-10-01T00:00:00Z"),
        ZoneOffset.UTC);
~~~

Services using an injected clock can test daily quotas or expiration logic without waiting on the real system clock.

For the file system, JUnit provides `@TempDir` to supply a temporary directory for tests. For example, a small writer accepting a target directory instead of hardcoding a fixed path:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

class CsvFileWriter {

    Path write(Path directory, String fileName, String content)
            throws IOException {
        Path output = directory.resolve(fileName);
        return Files.writeString(output, content, StandardCharsets.UTF_8);
    }
}
~~~

Test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class CsvFileWriterTest {

    @TempDir
    Path temporaryDirectory;

    @Test
    void writesCsvToTheProvidedDirectory() throws IOException {
        CsvFileWriter writer = new CsvFileWriter();

        Path output = writer.write(
                temporaryDirectory,
                "orders.csv",
                "id,total\n1024,22.50\n");

        assertThat(Files.readString(output, StandardCharsets.UTF_8))
                .isEqualTo("id,total\n1024,22.50\n");
    }
}
~~~

Tests using temporary files still touch the file system, yet they require neither a terminal nor a Spring context. Use them when file I/O behavior is a core part of the contract.

## 10. What Unit Tests Do Not Prove

When instantiating a service with `new` or `@InjectMocks`, the test calls the target object directly. This is desirable for testing business rules, but several Spring mechanisms are bypassed:

- `@Transactional` is not applied through a transaction proxy.
- `@PreAuthorize` and method security proxies do not execute automatically.
- `@Cacheable`, `@Async`, retry advice, and other interceptors are not triggered merely because annotations are present.
- Dependency injection, bean lifecycle, configuration binding, and auto-configuration are not verified.
- Spring Shell parsing, command discovery, option binding, availability, and terminal rendering are not tested.

For example, a test instantiating `new DefaultOrderService(...)` can verify a pricing formula. It does not prove that a transaction manager opens a transaction or rolls back data when an exception is thrown.

Add tests at the appropriate layer for those guarantees:

| Guarantee to Verify | Suitable Test Type |
|---|---|
| Pricing and discount rules | Domain/service unit test |
| Service bean injection and active proxies | Spring context/integration test |
| `@Transactional` commit/rollback against a database | Integration test with a transaction manager and compatible database |
| `@PreAuthorize` rejects a principal lacking authority | Spring Security method test or integration test |
| Spring Shell parses commands and binds options | Spring Shell command test support |
| Terminal renders prompts, colors, and interactive keys | Terminal/end-to-end test |

You do not need to convert every unit test into a `@SpringBootTest`. Reserve the Spring context for tests that specifically verify container-configured behavior.

## 11. Common Pitfalls When Writing Unit Tests

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Tests are slow despite checking simple calculations | Booting the entire Spring Boot context | Call the service directly and mock dependencies |
| Tests require keypresses or wait on prompts | Testing business logic through the terminal | Extract business logic from the command and test the service |
| Tests depend on a shared database | Unit tests connecting to a live database | Mock repositories or use fakes; keep real databases for integration tests |
| Tests fail intermittently depending on time | Calling `now()` directly inside business logic | Inject `Clock` and fix the time in tests |
| Verifying too many internal calls | Tests coupled to implementation details | Prefer asserting on outputs and significant side effects |
| Mocking domain objects themselves | Tests no longer execute the actual rules under test | Instantiate real domain objects; only mock external boundaries |
| `@InjectMocks` leaves dependencies missing | Constructor or mock setup mismatch | Instantiate the service explicitly via its constructor when needed |
| Testing `@Transactional` via `new` | No Spring proxy or transaction manager exists | Use an integration test with a Spring context |
| Testing command methods expecting parser behavior | Calling Java methods directly | Use Spring Shell command tests for parsing and binding |
| Tests only cover a single happy path | Omitting boundary and error inputs | Add tests for empty, null, boundary values, and dependency failures |
| Tests assert overly rigid strings | Coupling tightly to insignificant formatting details | Assert on the meaningful information presented to users |

## 12. Business Logic Unit Testing Checklist

- Keep business rules in domain/service classes, free of terminal dependencies.
- Instantiate the class under test directly via its constructor.
- Mock only dependencies outside the boundary under test.
- Use fakes when you need a small, deterministic implementation with real behavior.
- Structure tests using Arrange – Act – Assert.
- Verify results using AssertJ or JUnit assertions.
- Test exceptions and boundary inputs.
- Verify that critical dependencies are called properly or not called at all.
- Use `BigDecimal` for money and compare by numeric value.
- Inject `Clock`, ID generators, and other volatile sources.
- Avoid `@SpringBootTest` for tests covering a single plain Java class.
- Do not expect transaction or AOP proxies to run when calling target objects directly.
- Separate command method tests from parser/terminal tests.
- Use dedicated integration tests to verify Spring wiring, proxies, databases, and command registration.

## 13. Practice Exercise

Create unit tests for the `orders quote` command and pricing service:

1. Create `OrderPricingService` accepting `ProductCatalog` and `DiscountPolicy` via constructor.
2. Write a test computing subtotal, discount, and total for a valid order.
3. Write tests rejecting an empty customer ID and an empty order line list.
4. Write a parameterized test for zero and negative quantities.
5. Write tests rejecting negative product prices or discounts exceeding the subtotal.
6. Use `MockitoExtension` to create mock dependencies and `verify` key invocations.
7. Write a fake `ProductCatalog` to test multiple order lines without mocking individual calls.
8. Instantiate `OrderCommands` via constructor with a mock service; call `quote(...)` directly and assert on the returned string.
9. Confirm that the command unit test does not verify parsing, option binding, or the terminal.
10. Run all unit tests using the Maven/Gradle test task without launching the Spring Shell REPL.
11. List what requires a separate integration test: transaction proxies, method security, databases, and command registration.

When finished, explain why testing a service directly with `new` is ideal for business rules, yet cannot prove that `@Transactional` is active.

## References

- [Spring Shell 3.3 – Testing](https://docs.spring.io/spring-shell/reference/3.3/testing.html): testing commands and Spring Shell testing utilities.
- [Spring Boot – Testing](https://docs.spring.io/spring-boot/reference/testing/index.html): testing layers and Spring Boot test support.
- [JUnit 5 – User Guide](https://junit.org/junit5/docs/current/user-guide/): JUnit Jupiter, parameterized tests, and the extension model.
- [Mockito – MockitoExtension API](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html): integrating Mockito with JUnit Jupiter.
- [Mockito – Documentation](https://site.mockito.org/): mocks, stubs, verification, and test doubles.
- [AssertJ – Core](https://assertj.github.io/doc/): fluent assertions for Java.
- [Spring Framework – Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): limits and behavior of transaction proxies requiring integration-level testing.
