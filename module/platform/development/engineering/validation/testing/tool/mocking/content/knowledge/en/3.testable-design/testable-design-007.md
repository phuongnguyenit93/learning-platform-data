# Separating Object Construction from Object Use

> **Chapter:** Testable Design. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson lays the design foundation for using test doubles and Mockito in Java unit tests: isolating dependencies so you can stub, use argument matchers, `verify`, and `ArgumentCaptor` in the right places, while avoiding tests tightly coupled to implementation details.

## 1. The Problem: A Class Both Creates Dependencies and Uses Dependencies

Imagine `CheckoutService` processes a payment, then saves a receipt. The service needs a payment gateway (`PaymentGateway`) and a receipt store (`ReceiptStore`). The following design is problematic:

```java
public final class CheckoutService {
    public Receipt checkout(Order order) {
        PaymentGateway gateway = new HttpPaymentGateway(/* HTTP configuration */);
        ReceiptStore store = new JdbcReceiptStore(/* database configuration */);

        ChargeResult charge = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), charge.transactionId());
        store.save(receipt);
        return receipt;
    }
}
```

`HttpPaymentGateway` and `JdbcReceiptStore` are illustrative adapters; the snippet intentionally omits their implementations. The design flaw lies in the two `new` statements inside the business method.

In a `CheckoutService` unit test, calling `checkout` can pull in the network, database, environment config, credentials, or external resources. Tests become slow, hard to run independently, hard to simulate error paths, and hard to assert side effects accurately. To test the gateway-failure branch, the tester has to interfere with how the gateway is constructed rather than simply telling the gateway to return a prescribed result.

Two responsibilities are mixed together:

- **Construction/wiring:** Selecting implementations, reading configuration, opening resources, instantiating objects, and deciding their lifecycles.
- **Use (behavior):** Calling the payment gateway, interpreting the result, building the receipt, and requesting receipt persistence.

**Principle:** an object executing business logic should **receive** the collaborators it needs, rather than deciding how to create collaborators whose behavior depends on the environment. Wiring lives at the application boundary, while business processing can be tested independently.

This is not a demand to eliminate every `new` call. Creating a pure-data `Receipt` with `new` inside business logic remains completely reasonable. The issue is creating **dependencies that need replacement/control** inside the unit under test.

## 2. Benefits for Test Doubles and Mockito

When a class receives dependencies from the outside, unit tests can supply:

| Dependency type in tests | Purpose | Example |
| --- | --- | --- |
| Hand-written stub | Provide fixed answers | Payment gateway always returns transaction `TX-1`. |
| Fake | Simple working implementation, typically in memory | Receipt store backed by a `List<Receipt>`. |
| Mockito mock | Configure return values/exceptions and verify interactions | Stub `charge` and check `save` when payment succeeds. |
| Spy | Observe or override part of a real object's behavior | Special case when observing a real collaborator is needed; be careful with side effects. |

This separation lets tests control success branches, failures, simulated timeouts, and side effects without real systems. It also lets you swap the HTTP adapter for another implementation without editing the service's algorithm.

Distinguish two boundaries:

- **System under test (SUT):** the real object whose behavior is being verified, such as `CheckoutService`.
- **Dependency:** objects called by the SUT, such as `PaymentGateway` and `ReceiptStore`. When testing `CheckoutService`, we can replace these objects with test doubles. Testing the HTTP or JDBC adapter itself is the job of other tests, typically at the integration level.

## 3. Refactoring with Constructor Injection

**Constructor injection** is the right default choice when an object needs collaborators throughout its lifecycle. The constructor makes required dependencies public, ensures the object is created in a valid state, and lets tests pass desired implementations.

The Java 17 example below places each `public` type in a correspondingly named file in package `training.mocking`.

```java
// Order.java
package training.mocking;

public record Order(String id, long amountInCents) {
    public Order {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("order id is required");
        }
        if (amountInCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
    }
}
```

```java
// ChargeResult.java
package training.mocking;

public record ChargeResult(String transactionId) {}
```

```java
// Receipt.java
package training.mocking;

public record Receipt(String orderId, String transactionId) {}
```

In a real project, the two `record` snippets above are **two separate files**, each beginning with `package training.mocking;`. They are data values and do not need mocks to construct.

```java
// PaymentGateway.java
package training.mocking;

public interface PaymentGateway {
    ChargeResult charge(Order order);
}
```

```java
// ReceiptStore.java
package training.mocking;

public interface ReceiptStore {
    void save(Receipt receipt);
}
```

```java
// CheckoutService.java
package training.mocking;

import java.util.Objects;

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(PaymentGateway gateway, ReceiptStore store) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        ChargeResult charge = gateway.charge(order);
        Receipt receipt = new Receipt(order.id(), charge.transactionId());
        store.save(receipt);
        return receipt;
    }
}
```

Key design points:

1. `CheckoutService` knows only the **contracts** of `PaymentGateway` and `ReceiptStore`, not how they connect externally.
2. Both required dependencies are passed to the constructor; `Objects.requireNonNull` catches miswiring early.
3. The `final` fields keep collaborators constant throughout the service's lifecycle.
4. The SUT still **creates `Receipt`** because it is a result value belonging to its logic, not a system connection or service to simulate.
5. `checkout` takes no Mockito parameters, checks no "running in test" flag, and does not need to know whether passed implementations are real or fake.

This is small-scale application of **dependency inversion**: business logic relies on the contracts it needs, while concrete adapters fulfill those contracts. Spring, Guice, or a DI framework is not required; Java itself supports constructor injection.

### Before and After Separation

```mermaid
flowchart LR
  subgraph BEFORE["Before: self-instantiating inside SUT"]
    A[CheckoutService] -->|new| B[HTTP gateway]
    A -->|new| C[JDBC store]
  end
  subgraph AFTER["After: wired externally"]
    D[Composition root] -->|creates and passes| E[CheckoutService]
    D -->|creates| F[PaymentGateway implementation]
    D -->|creates| G[ReceiptStore implementation]
    E -->|uses via interface| F
    E -->|uses via interface| G
  end
```

## 4. Wiring Objects at the Composition Root

The **composition root** is where the application instantiates concrete adapters, reads configuration, and wires them into business-executing objects. Typically this is startup (`main`), bootstrap code, or dependency injection configuration at the application edge.

Illustrative production wiring:

```java
// Wiring example: HttpPaymentGateway, JdbcReceiptStore,
// httpClient, config, and dataSource are hypothetical application components.
PaymentGateway gateway =
        new HttpPaymentGateway(httpClient, config.paymentApiKey());
ReceiptStore store = new JdbcReceiptStore(dataSource);

CheckoutService checkoutService = new CheckoutService(gateway, store);
```

Real adapters receive resources/connections per their own requirements; `CheckoutService` receives only two interfaces. This separates technical choices (HTTP/JDBC) from payment behavior.

**Resource lifecycle** still needs to be decided at the wiring site: an HTTP client may be reusable, a database pool must be closed properly, and a stateful request-scoped object should not be shared carelessly. DI does not automatically solve scoping or thread-safety bugs.

For small applications, writing a few direct `new` calls at the composition root suffices. A DI container helps when dependency graphs grow complex, yet testability value comes from **clear injection boundaries**, not from framework annotations.

## 5. Testing with Stubs and Fakes Before Using Mockito

Because `CheckoutService` accepts collaborators, a JUnit Jupiter test can use simple lambda implementations. Both `PaymentGateway` and `ReceiptStore` are functional interfaces as defined above.

```java
// CheckoutServicePlainTest.java
package training.mocking;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CheckoutServicePlainTest {

    @Test
    void thanhToanThanhCongThiLuuBienNhan() {
        // Arrange: payment stub and in-memory store.
        PaymentGateway gateway = order -> new ChargeResult("TX-1");
        List<Receipt> saved = new ArrayList<>();
        ReceiptStore store = receipt -> saved.add(receipt);
        CheckoutService sut = new CheckoutService(gateway, store);

        // Act
        Receipt result = sut.checkout(new Order("O-1", 120_000));

        // Assert
        Receipt expected = new Receipt("O-1", "TX-1");
        assertEquals(expected, result);
        assertEquals(List.of(expected), saved);
    }

    @Test
    void thanhToanLoiThiKhongLuuBienNhan() {
        PaymentGateway gateway = order -> {
            throw new IllegalStateException("gateway unavailable");
        };
        List<Receipt> saved = new ArrayList<>();
        ReceiptStore store = receipt -> saved.add(receipt);
        CheckoutService sut = new CheckoutService(gateway, store);

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(new Order("O-2", 50_000)));
        assertTrue(saved.isEmpty());
    }
}
```

The first test checks the **return value** and the **business side effect** (the receipt is saved). The second checks the rule "if the gateway fails, do not save." Neither needs a network, database, Mockito, or environment configuration access.

In this example, the gateway lambda is a **stub** because it returns a programmed result; the store implementation appending to a list is a **state-recording test double** (which can be viewed as an in-memory fake). There is no need to force every test double to be a Mockito mock.

## 6. Testing the Same Design with Mockito

When you want to configure multiple scenarios or verify calls to collaborators, create mocks in the test and pass them to the constructor like ordinary Java objects.

```java
// CheckoutServiceMockitoTest.java
package training.mocking;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceMockitoTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void thanhToanThanhCongThiLuuBienNhanDungNoiDung() {
        Order order = new Order("O-1", 120_000);
        when(gateway.charge(order)).thenReturn(new ChargeResult("TX-1"));
        CheckoutService sut = new CheckoutService(gateway, store);

        Receipt result = sut.checkout(order);

        Receipt expected = new Receipt("O-1", "TX-1");
        assertEquals(expected, result);
        verify(store).save(expected);
    }

    @Test
    void gatewayLoiThiKhongLuuBienNhan() {
        Order order = new Order("O-2", 50_000);
        when(gateway.charge(order))
                .thenThrow(new IllegalStateException("gateway unavailable"));
        CheckoutService sut = new CheckoutService(gateway, store);

        assertThrows(IllegalStateException.class, () -> sut.checkout(order));
        verifyNoInteractions(store);
    }
}
```

Meaning of each operation:

- `@Mock` and `MockitoExtension` prepare the two fake dependencies; **the SUT remains a real object** created by the test.
- `when(...).thenReturn(...)` or `thenThrow(...)` steers the collaborator to exercise the target branch.
- `assertEquals` verifies the receipt returned by the service.
- `verify(store).save(expected)` is meaningful because saving the receipt after successful payment is **part of the business requirement**.
- `verifyNoInteractions(store)` is meaningful on the error branch because the requirement is **not to save** if payment fails.

The test does not need `verify(gateway).charge(order)` just to count an invocation already implied by the result containing `TX-1`. Nor should `verifyNoMoreInteractions(...)` be added out of habit: checking every invocation can cause tests to fail on valid refactorings.

### When to Use `ArgumentCaptor`?

If the service constructs an object itself and passes it to a collaborator, `ArgumentCaptor` lets you inspect fields of that object. The snippet below separately illustrates capturing the saved receipt:

```java
import org.mockito.ArgumentCaptor;

// After executing sut.checkout(order) in the test:
ArgumentCaptor<Receipt> receiptCaptor =
        ArgumentCaptor.forClass(Receipt.class);
verify(store).save(receiptCaptor.capture());

Receipt savedReceipt = receiptCaptor.getValue();
assertEquals("O-1", savedReceipt.orderId());
assertEquals("TX-1", savedReceipt.transactionId());
```

In simple cases, `verify(store).save(expected)` is already sufficient and more readable. Use a captor when you need to inspect an **object built by the SUT**, not to replace every assertion or every `verify`. Likewise, argument matchers such as `any()` or `eq(...)` should only be used when concrete values cannot or do not need to be written explicitly; prefer exact arguments when they express the requirement.

## 7. Choosing the Right Way to Pass Dependencies

| Approach | Use when | Notes |
| --- | --- | --- |
| Constructor injection | Dependency is required and used across the SUT's lifecycle | Good default: explicit, easy to build a valid SUT, easy to replace with mocks. |
| Method parameter | Dependency or data is supplied per operation and part of the call contract | Avoid passing the same infrastructure collaborator through every method just to dodge constructors. |
| Factory injection | SUT must create *multiple new instances* per request data or specific lifecycle | Pass a factory; let the factory decide the implementation and instantiation details. |
| Supplier/Provider injection | SUT needs a fresh object or value at runtime, usually with no creation arguments | Useful for time, IDs, tokens, sessions... avoid overusing for plain data. |
| Setter/property injection | Dependency can change after creation and is genuinely optional | Watch out for unconfigured state and mid-execution changes. |

### Example: When to Inject a Factory Instead of an Instance?

If generating each receipt requires a locale-dependent formatter that must be instantiated separately, `ReceiptPresenter` can accept a factory instead of calling `new LocalizedReceiptFormatter(...)` itself:

```java
import java.util.Locale;

interface ReceiptFormatter {
    String format(Receipt receipt);
}

interface ReceiptFormatterFactory {
    ReceiptFormatter forLocale(Locale locale);
}

final class ReceiptPresenter {
    private final ReceiptFormatterFactory formatterFactory;

    ReceiptPresenter(ReceiptFormatterFactory formatterFactory) {
        this.formatterFactory = formatterFactory;
    }

    String present(Receipt receipt, Locale locale) {
        ReceiptFormatter formatter = formatterFactory.forLocale(locale);
        return formatter.format(receipt);
    }
}
```

This snippet assumes `Receipt` was already defined in the same package above. Tests can configure a mock factory to return a fake formatter corresponding to the `Locale` under test. If the formatter is completely stateless and shareable, injecting a single instance directly is simpler; a factory is only needed when contextual/per-lifecycle instantiation is meaningful.

### When Values Must Vary Over Time

Cases where a service directly calls `Instant.now()` or `UUID.randomUUID()` can make tests unpredictable because the data source cannot be controlled. When appropriate, inject a Java `Clock` or `Supplier<UUID>` so tests control time/IDs. This is also a way to separate the **non-deterministic data source** from the algorithm using that data.

For example: `Clock.fixed(...)` in tests supplies fixed time, while production uses `Clock.systemUTC()`. There is no need to build an elaborate interface hierarchy when Java's standard library already provides suitable abstractions.

## 8. Not Every Instantiation Needs to Be Externalized

An extreme interpretation is "any `new` is wrong." That leads to over-abstraction and harder-to-read tests.

| Object created | Should it be injected? | Reason |
| --- | --- | --- |
| `new Receipt(orderId, txId)` | Usually **no** | Pure-data value object; constructing it is part of the logic under test. |
| `new ArrayList<>()` for local computation | Usually **no** | Simple internal resource with no external side effects. |
| `new HttpPaymentGateway(...)` inside `checkout` | **Yes**, via interface or factory | System connection and behavior needing control in unit tests. |
| `new JdbcReceiptStore(...)` inside a service | **Yes** | Database dependency, configuration, and connection lifecycle. |
| `new SecureRandom()` where repeatable randomness tests are required | **Consider** injecting randomness source | Decide based on determinism requirements, security, and usage site. |
| `new File(...)` solely to represent a path | Context-dependent | Path values are usually harmless; actual I/O operations are the boundary to isolate. |

The goal is to **isolate dependencies with significant behavior and side effects**, not to turn every constructor into an interface or factory. A class doing pure computation can be tested directly without mocks.

## 9. How to Refactor Legacy Code Safely

When inheriting a service that instantiates its own dependencies, proceed step by step:

1. **Identify observable behavior:** For example, "successful payment creates and saves the right receipt," "failed payment does not save." If possible, write tests at the current public level as a baseline.
2. **List instantiations with side effects:** HTTP clients, JDBC repositories, email senders, clock reads, ID generation, filesystem access. Separate them from value objects and local collections.
3. **Choose small contracts:** Use existing interfaces/domain ports, or extract needed interfaces at boundaries; do not create interfaces for every class solely to mock them.
4. **Move dependencies into the constructor:** Preserve the current algorithm, replacing calls on locally instantiated variables with `final` fields on the SUT. Name them by role, such as `gateway`, `store`.
5. **Move `new` out to the composition root:** Startup code creates concrete implementations, manages configuration and resources, and passes them to the SUT.
6. **Write isolated tests:** Pass stubs or mocks to simulate success and failure; assert outcomes and verify only contract-required side effects.
7. **Review behavior after refactoring:** Did exceptions, side-effect ordering, transactions, or resource lifecycles change? Such changes can be bugs even when simple mock tests stay green.

Example signs of progress during refactoring:

```text
Before:
checkout() -> new HttpPaymentGateway(...) -> network
           -> new JdbcReceiptStore(...)  -> database

After:
bootstrap -> creates gateway + store -> new CheckoutService(gateway, store)
test      -> creates stub/mock       -> new CheckoutService(stub, fake)
checkout() -> calls interface        -> independent behavior testing
```

**Refactoring warning:** Do not move `new` outside and then share a stateful object across all requests without examining lifecycle. Nor do you need to turn everything into a singleton. Dependencies that must be freshly created per operation can be supplied via an appropriate factory.

## 10. Common Design and Testing Mistakes

| Sign | Consequence | Fix |
| --- | --- | --- |
| SUT calls `new` on database or HTTP clients inside methods | Unit tests must connect to real systems or use invasive instrumentation | Inject interfaces or factories; move instantiation to the composition root. |
| Constructor creates default dependencies even when tests pass mocks | Mocks go unused, tests are confusing | Constructor accepts required dependencies and uses those exact instances. |
| Calling `ServiceLocator.get(...)` deep in logic | Dependencies are hidden, code is hard to read, test setup is hard | Convert dependencies into explicit constructor parameters. |
| Using `@InjectMocks` without understanding which dependencies get injected | Tests may miss missing or misconfigured wiring | Instantiate the SUT explicitly via `new CheckoutService(gateway, store)`. |
| Mocking `Receipt` and simple value objects too | Long tests coupled to getter details and internal structure | Use real objects for pure data; mock collaborators whose behavior needs control. |
| `verify` on every call, exact order, exact count | Valid internal refactorings break tests | Verify only contract-level interactions; prioritize outputs and business side effects. |
| Wrapping an adapter with real I/O in a spy | Tests may accidentally hit network/database | Prefer stub/mock interfaces; if using a spy, understand when real methods execute. |
| Dependency is injected yet still holds uncontrolled shared state | Order-dependent tests, flaky failures under parallel runs | Define lifecycles, build fresh fixtures, and avoid sharing mutable state across tests. |

One point to remember about spies: `when(spy.someMethod())` can execute the real method while setting up the stub. When you genuinely must spy, you may need `doReturn(value).when(spy).someMethod()`. Yet if the goal is simply isolating network or database access, injecting a mock or stub is usually safer and clearer.

## 11. Self-Check Practice Exercises

### Exercise A: Extracting Dependencies from Hardcoded Construction

A `WelcomeService` has a `welcome(userId)` method that instantiates `SmtpMailSender` internally and sends an email. Do the following:

1. Define `MailSender` with behavior `send(userId, body)`.
2. Modify `WelcomeService` to accept `MailSender` via constructor and use only the interface.
3. Create a stub/fake to record sent emails; write a test for the case where one welcome email is dispatched.
4. Write a Mockito version with `verify(sender).send(...)` specifically because **sending the email** is a business requirement.

Passing criteria: tests run without SMTP and without modifying production code to enable a "test mode."

### Exercise B: Choosing Where a Factory Is Needed

An `ExportService` needs a new `CsvWriter` for **each exported file** because the writer holds a buffer and closed state. Design `CsvWriterFactory` and inject the factory. Indicate where instances are created, where `close` is called, and who owns the resource. Explain why injecting one shared writer for the entire service would have an incorrect lifecycle.

### Exercise C: Classifying `new`

Mark each of the following statements as "keep inside SUT" or "externalize / consider abstracting": `new Receipt(...)`, `new ArrayList<>()`, `new JdbcReceiptStore(...)`, `Instant.now()`, `new HttpPaymentGateway(...)`. For each choice, state whether **side effects or non-determinism** require tests to control that object.

### Self-Assessment Questions

- Looking at the constructor, can you immediately identify the SUT's required collaborators?
- Can tests replace real dependencies with stubs, fakes, or Mockito mocks without touching external systems?
- Does the SUT still naturally construct value objects and local data structures itself?
- If the adapter switches from HTTP to another mechanism, do business-logic unit tests need to change?
- Which `verify` calls reflect business rules, and which reflect mere implementation details?
- Does the dependency have application, request, or operation scope? Who creates it and who releases it?

**Conclusion:** Separating construction from use clarifies the boundary between **infrastructure wiring** and **business behavior**. Thanks to constructor injection (or factories when needed), tests can swap collaborators for appropriate stubs, fakes, mocks, or spies. Use JUnit to assert outcomes and Mockito to verify meaningful interactions; this makes tests more durable when implementations change or internal code is refactored.
