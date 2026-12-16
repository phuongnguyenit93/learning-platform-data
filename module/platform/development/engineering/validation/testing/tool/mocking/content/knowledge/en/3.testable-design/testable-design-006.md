# Reducing Dependency on Static Methods, Singletons, and Global State

> **Testable Design — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Unit tests are difficult to isolate when a class looks up dependencies via `static` methods, fetches objects from a singleton, or reads/writes shared state. Those calls hide the SUT's true collaborators, forcing tests to depend on the environment or execution order. This lesson shows how to identify hidden dependencies, turn them into explicit dependencies, and use constructor injection, adapters, fakes, and Mockito to test behavior reliably.

## 1. Why Do Hidden Dependencies Make Tests Hard to Control?

A testable class typically receives the collaborators it needs from the outside. When a class looks up or instantiates collaborators itself, method signatures may look simple, yet behavior depends on the external environment.

For example, a quote service might call directly:

```java
final class QuoteService {
    Quote create(String currency, BigDecimal amount) {
        BigDecimal rate = ExchangeRates.getInstance().rateFor(currency);
        String id = UUID.randomUUID().toString();
        Instant createdAt = Instant.now();
        return new Quote(id, createdAt, amount.multiply(rate));
    }
}
```

In this example, three dependencies do not appear in the constructor or parameters:

- `ExchangeRates.getInstance()` accesses a singleton that may connect to an external service or shared data.
- `UUID.randomUUID()` generates a new value on every call, making exact results hard to predict.
- `Instant.now()` reads the system clock, making tests depend on execution time.

Tests can still run, but setting up fixed inputs and outputs is difficult. If the singleton holds a cache or mutable state, tests can also interfere with one another. Failures might then appear only when running the full test suite or running in parallel.

**Design principle:** a business unit should receive the collaborators that affect its behavior. Tests can supply appropriate replacements; the live application supplies adapters or real implementations.

## 2. Distinguishing Static Methods, Singletons, and Global State

These three concepts are related, though not synonymous:

| Concept | Signs | Risks for unit tests |
| --- | --- | --- |
| **Static method** | Direct call `SomeType.doWork()` without an object instance. | If the method reads time, files, network, or configuration, tests have no seam to swap the dependency. |
| **Singleton** | A single access point providing one shared instance, often via `getInstance()`. | State can persist across multiple tests; hard to control lifecycle and data between tests. |
| **Global state** | Data readable/writable from many places, such as static fields, registries, system properties, or environment variables. | Tests become order-dependent, require state restoration, and conflict when run in parallel. |

Not every static method is harmful. A **pure** utility function that takes inputs and only returns a result, without reading/writing external state, is usually easy to test:

```java
BigDecimal total = TaxCalculator.addTax(netAmount, taxRate);
```

If `addTax` always produces the same output for the same inputs and has no side effects, there is no need to turn it into an interface just to mock it. Problems arise when a `static` call hides I/O, the clock, random generation, configuration, or mutable state.

Similarly, an immutable, thread-safe singleton holding only fixed data may not cause practical problems. The highest risk lies in singletons with mutable state, out-of-process resources, observable caches, or a service locator that any class can reach into.

## 3. Turning Hidden Dependencies into Explicit Dependencies

You can apply a short workflow:

1. **Find non-deterministic points:** time, random numbers, IDs, environment, files, network, databases, or shared state.
2. **Name the needed capability:** for example, `ExchangeRateProvider`, `IdGenerator`, `Clock`, or `Configuration`.
3. **Pass that capability into the constructor:** the SUT does not look up implementations itself.
4. **Supply implementations at the application boundary:** the composition root creates real objects and wires dependencies.
5. **In unit tests, supply fakes or mocks:** control responses, time, and data so results are repeatable.

Dependency flow diagram after refactoring:

```mermaid
flowchart TD
    A[Composition root] -->|provides real implementation| B[QuoteService]
    C[Unit test] -->|provides mock / fake / Clock.fixed| B
    B --> D[ExchangeRateProvider]
    B --> E[IdGenerator]
    B --> F[java.time.Clock]
    D --> G[Adapter calling exchange rate service]
    E --> H[ID generation adapter]
```

`QuoteService` depends only on the contracts it needs. The application decides which real adapters to use; unit tests decide to use mocks, fakes, or fixed implementations.

## 4. Refactoring Example: Injecting Service, ID, and Clock

First, describe the capabilities using small interfaces. `Clock` is already built into Java, so there is no need to create a custom abstraction for time.

```java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;

interface ExchangeRateProvider {
    BigDecimal rateFor(String currency);
}

interface IdGenerator {
    String nextId();
}

final class Quote {
    private final String id;
    private final Instant createdAt;
    private final BigDecimal total;

    Quote(String id, Instant createdAt, BigDecimal total) {
        this.id = id;
        this.createdAt = createdAt;
        this.total = total;
    }

    String getId() { return id; }
    Instant getCreatedAt() { return createdAt; }
    BigDecimal getTotal() { return total; }
}

final class QuoteService {
    private final ExchangeRateProvider rates;
    private final IdGenerator ids;
    private final Clock clock;

    QuoteService(ExchangeRateProvider rates, IdGenerator ids, Clock clock) {
        this.rates = rates;
        this.ids = ids;
        this.clock = clock;
    }

    Quote create(String currency, BigDecimal amount) {
        BigDecimal rate = rates.rateFor(currency);
        String id = ids.nextId();
        Instant createdAt = Instant.now(clock);
        return new Quote(id, createdAt, amount.multiply(rate));
    }
}
```

The constructor clearly exposes the three collaborators the service needs. There are no singleton calls, no self-generated IDs, and no system clock reads inside the business logic. As a result, tests can dictate all three values.

### Unit Testing with Mockito and `Clock.fixed`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class QuoteServiceTest {
    @Test
    void tao_bao_gia_voi_ty_gia_id_va_thoi_gian_co_dinh() {
        ExchangeRateProvider rates = mock(ExchangeRateProvider.class);
        IdGenerator ids = mock(IdGenerator.class);

        when(rates.rateFor("USD"))
                .thenReturn(new BigDecimal("1.25"));
        when(ids.nextId()).thenReturn("quote-001");

        Instant fixedInstant = Instant.parse("2026-01-15T10:00:00Z");
        Clock fixedClock = Clock.fixed(fixedInstant, ZoneOffset.UTC);
        QuoteService sut = new QuoteService(rates, ids, fixedClock);

        Quote quote = sut.create("USD", new BigDecimal("100.00"));

        assertEquals("quote-001", quote.getId());
        assertEquals(fixedInstant, quote.getCreatedAt());
        assertEquals(new BigDecimal("125.0000"), quote.getTotal());
    }
}
```

The test does not need to mock `Clock`: `Clock.fixed` is a built-in Java implementation with deterministic behavior, well suited for controlling time. Mockito replaces only the two collaborators whose responses the test wants to prescribe. Assertions on the result show that the service used the right ID, timestamp, and exchange rate. If there were additional external effects such as publishing an event, that effect could be verified separately.

Note: `BigDecimal` multiplication preserves scale based on the operands. With `100.00 × 1.25`, the result has a scale of 4 (`125.0000`), so the assertion in the example uses the exact scale. If the domain requires monetary rounding rules, apply `setScale` with an explicitly specified `RoundingMode` and test that rule.

## 5. Handling Singletons: Managing Lifecycle at the Composition Root

Singletons typically appear in this form:

```java
final class LegacyRateService {
    private static final LegacyRateService INSTANCE = new LegacyRateService();

    private LegacyRateService() { }

    static LegacyRateService getInstance() {
        return INSTANCE;
    }

    BigDecimal rateFor(String currency) {
        // Reads cache or calls an external system.
        throw new UnsupportedOperationException("implementation omitted");
    }
}
```

A business class calling `LegacyRateService.getInstance()` becomes tightly coupled to how that service is created and its lifecycle. Tests struggle to substitute the instance, especially if the constructor is hidden and the singleton holds state.

One migration path is to create an adapter implementing the interface, then inject the adapter into the SUT:

```java
final class LegacyRateAdapter implements ExchangeRateProvider {
    private final LegacyRateService legacy;

    LegacyRateAdapter(LegacyRateService legacy) {
        this.legacy = legacy;
    }

    @Override
    public BigDecimal rateFor(String currency) {
        return legacy.rateFor(currency);
    }
}
```

At the composition root, the application creates one shared adapter and passes it to services needing exchange rates. If the legacy API only permits access via `getInstance()`, the singleton call can remain inside the adapter during a transitional phase. `QuoteService` still accepts `ExchangeRateProvider`, allowing unit tests to mock the interface without touching the real singleton.

Example at application startup:

```java
ExchangeRateProvider rates = new LegacyRateAdapter(
        LegacyRateService.getInstance());
IdGenerator ids = new UuidGenerator();
Clock clock = Clock.systemUTC();

QuoteService quoteService = new QuoteService(rates, ids, clock);
```

`UuidGenerator` and the adapter are implementations provided by the application. The singleton call exists only at the wiring point, where lifecycle and configuration are decided.

In the long run, if you can modify the legacy class, convert it into an ordinary implementation with an appropriate constructor. The composition root or dependency injection container can manage a single shared instance. **Sharing one instance is an application-level lifecycle decision; it does not require every class to call a global accessor itself.**

Avoid adding `setInstanceForTest(...)`, `resetSingleton()`, or public setters just so unit tests can swap state. Such hooks widen the global API and can cause race conditions when tests run in parallel. If state needs resetting to test an adapter or integration, scope the object lifecycle to a fixture/test container, or supply an independent instance via constructor.

## 6. Handling Static Methods and Environment APIs

For a static call, determine which case it falls under:

| Case | Example | Handling approach |
| --- | --- | --- |
| Pure, deterministic function | `Money.round(amount, scale)` | Keep static; test directly with inputs/outputs. |
| Reading time | `Instant.now()` | Inject `Clock`; use `Clock.fixed` in tests. |
| Generating IDs/randomness | `UUID.randomUUID()` | Inject `IdGenerator` if business logic needs control or asserts on IDs. |
| Reading config/environment | `System.getenv`, `System.getProperty` | Read at the composition root, convert into an immutable config object or provider interface. |
| File or network access | `Files.*`, global static client | Place behind an adapter/interface; use a temp directory or fake server in appropriate tests. |
| Static mutable state | `static Map`, registry with setters | Convert into an instance with a clear lifecycle and inject where used. |

For example, instead of letting every class read system properties directly:

```java
final class AppConfig {
    private final URI paymentEndpoint;

    AppConfig(URI paymentEndpoint) {
        this.paymentEndpoint = paymentEndpoint;
    }

    URI paymentEndpoint() {
        return paymentEndpoint;
    }
}

// The composition root reads configuration once and passes AppConfig
// into the components that need it.
```

Tests can construct `new AppConfig(URI.create("https://example.test/payments"))` without modifying the process's system properties. Config objects should be immutable so one test cannot silently alter configuration used by another test.

### Should You Use Static Mocking?

Mockito supports mocking certain static methods via `MockedStatic` in compatible versions and configurations. This can serve as a transitional solution to test legacy code when immediate refactoring is not possible. However, static mocks have an open/close scope and must be closed properly; they also couple tests to how the implementation calls static APIs.

```java
try (MockedStatic<LegacyIds> mocked = mockStatic(LegacyIds.class)) {
    mocked.when(LegacyIds::next).thenReturn("id-test");

    // Call legacy code and assert here.
}
```

This illustration requires `import org.mockito.MockedStatic;` and `import static org.mockito.Mockito.mockStatic;`, and the project must use a Mockito version supporting static mocking. The `try` block ensures the mock closes after the test. Treat this as a temporary seam for legacy code; if a static method represents a swappable dependency, an injected interface/adapter usually makes the boundary clearer and couples tests less to internal details.

## 7. Global State and Independent Tests

Global state can appear outside of singletons:

- A `static` collection modified by multiple services.
- `System.setProperty(...)` or environment variables read directly.
- A registry holding handlers/plugins registered during initialization.
- A shared cache with no defined lifecycle management.
- Process default locale, timezone, or working directory.

These mutations can cause tests to pass in isolation yet fail when running the full suite. For example, test A changes `user.timezone`, while test B assumes the default timezone; B's outcome depends on whether A ran before or after it. With static collections, a test may leave elements behind and cause the next test to see stale data.

Ways to reduce risk:

1. Prefer test-local data and short-lived objects.
2. Put configuration into immutable objects created per application or fixture.
3. Use JUnit 5's `@TempDir` for temporary files instead of sharing a fixed directory.
4. If a test must modify a system property or default locale/timezone, save the old value and restore it in a `finally` block or teardown callback, even when assertions fail.
5. Do not rely on test ordering; run in parallel only when tests do not write to the same shared state.

Example of restoring a system property when legacy access cannot yet be removed:

```java
String previous = System.getProperty("app.mode");
try {
    System.setProperty("app.mode", "test");
    // Run legacy test.
} finally {
    if (previous == null) {
        System.clearProperty("app.mode");
    } else {
        System.setProperty("app.mode", previous);
    }
}
```

This is an isolation safeguard for transitional tests. If multiple tests modify the same property, they can still contend when run in parallel; serialize those tests or remove process-wide state from the business logic path.

## 8. Choosing Just Enough Abstraction

Do not turn every function into an interface merely because it can be mocked. The goal is to clarify **boundaries that vary or have side effects**:

- Keep pure calculations in real code and verify with assertions.
- Inject external dependencies such as databases, HTTP clients, filesystems, clocks, or ID sources when tests need to control them.
- Use a fake when a small stateful implementation makes tests clearer than many mock calls.
- Use Mockito mocks when you need to stub responses or verify an interaction across a boundary.
- Keep the SUT as a real object; avoid mocking the class under test itself.

If an interface has only one implementation, that does not automatically mean the abstraction is redundant. It may describe a boundary with an external system. Conversely, an interface for pure addition adds no value without another design reason.

## 9. Roadmap for Refactoring Legacy Code

When code already contains many static or singleton calls, you can change it in small steps:

1. Pick one business class that is hard to test and list hidden calls affecting its output.
2. Create an interface/adapter around one dependency at a time; preserve adapter behavior when calling the real system.
3. Add a constructor accepting the dependency and switch business logic to use the injected field.
4. Update the composition root to wire the real adapter; keep the old facade if legacy callers still need compatibility.
5. Write unit tests with fakes/mocks/`Clock.fixed`, then add adapter tests at the integration boundary if needed.
6. Once no callers remain, remove old global access paths and unnecessary reset hooks.

Refactoring one dependency at a time keeps change scopes easy to review. You can keep a thin adapter around a static API for a period; what matters is that new business logic stops propagating hidden dependencies.

## 10. Self-Check

1. `TaxCalculator.addTax(amount, rate)` is a pure function that reads no state. Does it need to be mocked? **No.** Verify outputs directly with representative inputs.
2. A service calls `Instant.now()` and tests need a fixed date/time. What should be done? **Inject `Clock`** and use `Clock.fixed(...)` in tests.
3. Why does a singleton with a mutable cache easily make tests order-dependent? **Because data persists across multiple tests and one test can mutate state that another test reads.**
4. The application still wants to use a single `ExchangeRateProvider`. Do all classes need a singleton accessor? **No.** The composition root can instantiate one instance and inject that same instance into consumers.
5. When a legacy static API cannot yet be modified, can static mocking be used? **Yes**, if Mockito and project configuration support it; limit its scope, close the mock properly, and treat it as a transitional solution.

**Remember:** hidden dependencies make tests hard to control because the SUT looks up resources or reads state outside its scope. Keep pure functions simple, pass I/O and mutable state through interfaces or config objects, and wire real implementations at the composition root. Unit tests can then supply mocks, fakes, and fixed clocks to verify behavior without relying on singletons, real time, or global state.
