# Replacing Static Dependencies With Injectable Adapters

A Java class that directly calls static APIs from an external library is notoriously difficult to isolate in unit tests. For instance, an invoice service calling `LegacyTaxSdk.calculateTax(...)` on every run forces tests to mock static methods, rely on special mock makers, or touch global SDK state. Whenever you need to swap SDKs, test error paths, simulate data, or run tests in parallel, that static call becomes a tight coupling point.

The sustainable solution is placing an **adapter** around the static API, defining an **interface/port** owned by the application, and **injecting that port into the service via constructor**. The service depends only on the contract it needs; the adapter handles calling the static library. Service unit tests mock the port with Mockito, while the adapter is tested separately at the integration boundary.

This lesson belongs to the **Integrated Practice** chapter of the `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING` module. Using Java 17, JUnit 5, and Mockito on a single invoice-calculation example, we start from a hard-to-test static dependency, write a characterization test for existing behavior, extract a port and adapter, wire the implementation at the composition root, and write tests for both service and adapter. The goal is isolating dependencies while preserving return values, exceptions, and observable behavior.

## 1. Learning Outcomes

After this exercise, you will be able to:

1. Spot static calls pulling business logic into SDKs, utilities, or global state.
2. Define the minimal contract the service truly needs from an external library.
3. Create an application-owned interface/port and an adapter implementing it via the static call.
4. Inject the adapter through the service constructor without letting the service look up or instantiate its dependency.
5. Use Mockito to stub/verify the port in service unit tests without static-mocking the SDK everywhere.
6. Test the adapter separately, managing `MockedStatic` lifecycle properly if static mocking is used.
7. Distinguish service unit tests, adapter tests, and SDK integration/contract tests.
8. Preserve existing behavior during refactoring, including validation, outputs, errors, and forwarded arguments.

## 2. Problem and Business Contract

Suppose an application calculates invoice totals. Callers supply a subtotal in VND; the service obtains tax from a legacy library exposing a static API and returns an invoice with subtotal, tax, and total.

Illustrative contract:

- Subtotal must not be negative.
- Call the tax calculator with the **exact subtotal**.
- Returned tax must not be negative.
- Total amount must not overflow `long`.
- Return value holds accurate subtotal, tax, and total.
- If the tax calculator throws an exception, the service propagates it.
- If input is invalid, never call the tax dependency.

To keep focus on testing techniques, the sample SDK below computes 10% tax via integer division. This is **strictly a placeholder rule for the exercise**, not real tax guidance or tax regulation.

```mermaid
flowchart TD
    A["InvoiceService.calculate(subtotal)"] --> B{"Valid subtotal?"}
    B -- "No" --> C["IllegalArgumentException"]
    B -- "Yes" --> D["TaxCalculatorPort.calculateTax"]
    D --> E{"Valid tax and no total overflow?"}
    E -- "No" --> F["IllegalStateException"]
    E -- "Yes" --> G["Invoice(subtotal, tax, total)"]
```

## 3. Legacy Code: Service Calling Static API Directly

Suppose a legacy library provides the class below. In a real project, this belongs to a vendor/SDK package we cannot edit:

```java
public final class LegacyTaxSdk {
    private LegacyTaxSdk() {}

    public static long calculateTax(long subtotalVnd) {
        // Illustrative logic. Real SDKs may read config or call services.
        return subtotalVnd / 10;
    }
}
```

The legacy service calls the static method directly:

```java
record Invoice(
    long subtotalVnd,
    long taxVnd,
    long totalVnd
) {}

final class LegacyInvoiceService {
    Invoice calculate(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                "Subtotal must not be negative");
        }

        // Direct dependency on an external static API.
        long tax = LegacyTaxSdk.calculateTax(subtotalVnd);

        if (tax < 0 || tax > Long.MAX_VALUE - subtotalVnd) {
            throw new IllegalStateException("Invalid tax result");
        }

        return new Invoice(
            subtotalVnd, tax, subtotalVnd + tax);
    }
}
```

With this design, unit tests cannot simply pass a test double into a constructor because the service has no constructor dependency. One workaround is Mockito static mocking:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class LegacyInvoiceServiceTest {
    @Test
    void calculatesInvoiceUsingLegacyStaticSdk() {
        try (MockedStatic<LegacyTaxSdk> sdk =
                 mockStatic(LegacyTaxSdk.class)) {
            sdk.when(() -> LegacyTaxSdk.calculateTax(10_000L))
                .thenReturn(800L);

            Invoice actual =
                new LegacyInvoiceService().calculate(10_000L);

            assertEquals(new Invoice(10_000L, 800L, 10_800L), actual);
            sdk.verify(() -> LegacyTaxSdk.calculateTax(10_000L));
        }
    }
}
```

That test helps characterize legacy behavior or test adapters, yet it couples business tests directly to the vendor's static class name. When a service uses multiple static dependencies, tests have to juggle multiple static scopes. Swapping vendors or tax mechanisms ripples right into service tests.

**Refactoring goal:** keep `LegacyInvoiceService.calculate(long)`'s exact contract while moving the static call outside the service.

## 4. Step 1 — Define a Port Tailored to Application Needs

Do not create an interface mirroring the entire SDK if the service needs only one operation. Name it for the **business capability the application requires**:

```java
interface TaxCalculatorPort {
    long calculateTax(long subtotalVnd);
}
```

This port belongs to the application. It knows nothing about vendor class names, static vs. instance methods, HTTP, or config files. It states only that the service needs a tax amount for a subtotal.

The `Invoice` model remains:

```java
record Invoice(
    long subtotalVnd,
    long taxVnd,
    long totalVnd
) {}
```

Interface names should reflect **application roles**. Names like `TaxCalculatorPort`, `ExchangeRateProvider`, or `IdentityLookup` read much better than `LegacyTaxSdkWrapper2`. The new adapter's name may mention the vendor because the adapter owns vendor integration.

## 5. Step 2 — Write an Adapter Wrapping the Static Method

The adapter implements the port and forwards calls:

```java
final class LegacyTaxSdkAdapter implements TaxCalculatorPort {
    @Override
    public long calculateTax(long subtotalVnd) {
        return LegacyTaxSdk.calculateTax(subtotalVnd);
    }
}
```

Adapter responsibilities:

- Invoke the right static SDK API.
- Convert data types if the SDK and application use different representations.
- Translate vendor exceptions into application-contract exceptions when required.
- Keep SDK details from leaking into the service.

**Never put invoice business logic inside the adapter.** The adapter is a boundary translator; total calculations, validation, and error policies belong to the service/domain.

If the static API takes extra technical parameters while the application passes a single concept, the adapter builds the vendor request:

```java
// Illustration if the SDK expects extra parameters:
// return LegacyTaxSdk.quote(
//     subtotalVnd, LegacyRegion.DEFAULT, LegacyMode.STANDARD
// ).taxAmount();
```

Technical defaults like region, mode, or client config should be wired at composition/configuration time, not scattered across business services and tests.

## 6. Step 3 — Inject the Port via Constructor

The refactored service accepts `TaxCalculatorPort`. Invoice calculation logic stays identical:

```java
import java.util.Objects;

interface InvoiceUseCase {
    Invoice calculate(long subtotalVnd);
}

final class InvoiceService implements InvoiceUseCase {
    private final TaxCalculatorPort taxCalculator;

    InvoiceService(TaxCalculatorPort taxCalculator) {
        this.taxCalculator = Objects.requireNonNull(taxCalculator);
    }

    @Override
    public Invoice calculate(long subtotalVnd) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                "Subtotal must not be negative");
        }

        long tax = taxCalculator.calculateTax(subtotalVnd);

        if (tax < 0 || tax > Long.MAX_VALUE - subtotalVnd) {
            throw new IllegalStateException("Invalid tax result");
        }

        return new Invoice(
            subtotalVnd, tax, subtotalVnd + tax);
    }
}
```

Key differences:

| Before refactor | After refactor |
| --- | --- |
| `LegacyInvoiceService` calls `LegacyTaxSdk.calculateTax` directly | `InvoiceService` calls `TaxCalculatorPort.calculateTax` |
| Service coupled to SDK name and call style | Service depends on an application-owned interface |
| Unit tests must mock statics or run real SDK | Unit tests pass a Mockito mock into constructor |
| Swapping vendor can require editing service | Swapping vendor usually touches only adapter and composition root |

**Constructor injection** makes dependencies explicit whenever constructing the SUT. Never write `new LegacyTaxSdkAdapter()` inside `InvoiceService`; if the service instantiates its own adapter, tests still cannot substitute dependencies and inversion of control is lost.

## 7. Step 4 — Wire the Adapter at the Composition Root

Where the application builds its object graph, pick the production implementation:

```java
TaxCalculatorPort taxCalculator = new LegacyTaxSdkAdapter();
InvoiceUseCase invoiceService = new InvoiceService(taxCalculator);
```

This is the **composition root**: the single place connecting interfaces to concrete implementations. The service does not care which constructor created the adapter.

If using Spring, configuration looks similar:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceConfiguration {
    @Bean
    TaxCalculatorPort taxCalculatorPort() {
        return new LegacyTaxSdkAdapter();
    }

    @Bean
    InvoiceUseCase invoiceUseCase(TaxCalculatorPort taxCalculator) {
        return new InvoiceService(taxCalculator);
    }
}
```

The Spring snippet shows one assembly option; this exercise does not require Spring. Whether using CDI, Guice, or manual wiring, keep the same principle: **one place decides which adapter is used**.

## 8. Step 5 — Unit Test the Service With Mockito

After refactoring, service tests no longer know `LegacyTaxSdk` exists. We mock the port:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock
    TaxCalculatorPort taxCalculator;

    InvoiceService service;

    @BeforeEach
    void setUp() {
        service = new InvoiceService(taxCalculator);
    }

    @Test
    void calculatesTotalFromTaxReturnedByPort() {
        when(taxCalculator.calculateTax(10_000L))
            .thenReturn(800L);

        Invoice actual = service.calculate(10_000L);

        assertEquals(new Invoice(10_000L, 800L, 10_800L), actual);

        ArgumentCaptor<Long> subtotal =
            ArgumentCaptor.forClass(Long.class);
        verify(taxCalculator, times(1))
            .calculateTax(subtotal.capture());
        assertEquals(10_000L, subtotal.getValue());
    }
}
```

The test has three clear phases:

1. **Arrange:** stub the port to return `800`.
2. **Act:** invoke the real service with `10_000`.
3. **Assert/verify:** check the invoice and confirm the service sent the exact input to the port once.

`ArgumentCaptor<Long>` receives primitive `long` values boxed as `Long`. With a fixed parameter, `verify(taxCalculator).calculateTax(10_000L)` suffices; a captor becomes handy when asserting multiple properties on SUT-constructed arguments.

No need for `verifyNoMoreInteractions(taxCalculator)` at the end. `times(1)` already checks the call count on tax calculation, and this port has only one method. When the interface grows later, tests should not break just because new valid methods are added unless forbidden by contract.

## 9. Testing Invalid Input: Dependency Never Called

Validation must run before calling the port:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Add to InvoiceServiceTest.
@Test
void rejectsNegativeSubtotalBeforeCallingTaxPort() {
    assertThrows(IllegalArgumentException.class,
        () -> service.calculate(-1L));

    verifyNoInteractions(taxCalculator);
}
```

This is a meaningful negative verification: if a refactor accidentally calls the SDK before validating, the test fails. No tax stub is needed here because the port is never called.

You can expand this into parameterized tests for negative values and zero per your contract. In this exercise, `0` is valid and allows zero tax; do not unilaterally treat 0 as invalid.

## 10. Testing Invalid Responses From the Adapter

The service must protect its invariants even when a dependency returns bad data:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

// Add to InvoiceServiceTest.
@Test
void rejectsNegativeTaxReturnedByPort() {
    when(taxCalculator.calculateTax(10_000L))
        .thenReturn(-1L);

    assertThrows(IllegalStateException.class,
        () -> service.calculate(10_000L));

    verify(taxCalculator).calculateTax(10_000L);
}
```

Do not call `verifyNoInteractions(taxCalculator)` here: the port **must be called** and returned the bad value. The assertion proves the service refuses to build a corrupted invoice.

Total-overflow case:

```java
@Test
void rejectsTotalThatWouldOverflowLong() {
    when(taxCalculator.calculateTax(Long.MAX_VALUE))
        .thenReturn(1L);

    assertThrows(IllegalStateException.class,
        () -> service.calculate(Long.MAX_VALUE));
}
```

The `tax > Long.MAX_VALUE - subtotal` guard prevents addition from wrapping negative. That is an application calculation invariant, not the adapter's responsibility.

## 11. Testing the Adapter: Verifying Static Call Delegation

Service unit tests need no static mocking, yet the adapter's specific job is calling the SDK properly. You can verify the adapter with Mockito's `MockedStatic` inside a tight scope:

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

class LegacyTaxSdkAdapterTest {
    @Test
    void delegatesToLegacyStaticSdk() {
        try (MockedStatic<LegacyTaxSdk> sdk =
                 mockStatic(LegacyTaxSdk.class)) {
            sdk.when(() -> LegacyTaxSdk.calculateTax(12_000L))
                .thenReturn(900L);

            TaxCalculatorPort adapter = new LegacyTaxSdkAdapter();

            assertEquals(900L, adapter.calculateTax(12_000L));
            sdk.verify(() -> LegacyTaxSdk.calculateTax(12_000L));
        }
    }
}
```

The static mock closes automatically on exiting `try`. This keeps the adapter test focused on mapping/delegation. However, this test **proves only that the adapter invokes the right static method with the right argument**; it does not prove the real SDK works, connects, or returns accurate external data.

### Mockito Version Requirements

Static mocking is supported since Mockito 3.4.0 via the inline mock maker; in Mockito 5, the inline mock maker is the default. Older projects may need a compatible `mockito-inline` dependency. Always align dependencies with your project's BOM/version; do not bump a single Mockito artifact out of sync with the rest.

If your environment disallows static mocking, test the adapter using a function seam as in Section 12 or via integration tests against a suitable SDK sandbox.

## 12. Adapter Variant With a Function Seam Avoiding Static Mocks

Another option is injecting the static function into the adapter as a `LongUnaryOperator`. The production constructor still binds the SDK method reference:

```java
import java.util.Objects;
import java.util.function.LongUnaryOperator;

final class InjectableLegacyTaxAdapter implements TaxCalculatorPort {
    private final LongUnaryOperator calculateTax;

    InjectableLegacyTaxAdapter() {
        this(LegacyTaxSdk::calculateTax);
    }

    InjectableLegacyTaxAdapter(LongUnaryOperator calculateTax) {
        this.calculateTax = Objects.requireNonNull(calculateTax);
    }

    @Override
    public long calculateTax(long subtotalVnd) {
        return calculateTax.applyAsLong(subtotalVnd);
    }
}
```

Testing the adapter with a fake function:

```java
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InjectableLegacyTaxAdapterTest {
    @Test
    void forwardsSubtotalToInjectedFunction() {
        AtomicLong received = new AtomicLong(-1L);

        TaxCalculatorPort adapter =
            new InjectableLegacyTaxAdapter(amount -> {
                received.set(amount);
                return 900L;
            });

        assertEquals(900L, adapter.calculateTax(12_000L));
        assertEquals(12_000L, received.get());
    }
}
```

This variant verifies forwarding logic without static mocks. Because it adds a constructor test seam, **you do not need it for every adapter**. For a one-line forwarding adapter when Mockito static mocking is available, Section 5's direct adapter is simpler. Choose the least complex approach that still verifies the boundary.

## 13. Comparing Three Ways to Handle Static Dependencies

| Approach | Advantages | Limitations | When to use |
| --- | --- | --- | --- |
| Service calls static directly | Less initial code | Coupling; tests must static-mock or run real SDK | Legacy code that cannot yet be refactored |
| Adapter + constructor-injected port | Service easy to unit test; swap vendor in one spot | Adds an interface and adapter | Default choice for external business-significant dependencies |
| Adapter + injected function seam | Adapter tests need no static mocking | Adds function-injection abstraction | Static API is hard to mock or mapping needs isolated testing |

Not every static method needs an adapter. Pure, deterministic, stateless functions such as `Math.max` or small conversions can be called directly. Adapters shine when a static method:

- Touches network, files, databases, or external SDKs.
- Reads environment/global configuration.
- Depends on time, randomness, or process state.
- Initializes clients or static caches.
- Exposes vendor exceptions/data types requiring translation.
- Makes tests environment-dependent or hard to parallelize.

**Never create interfaces for every utility simply because a method is static.** Weigh substitutability, side effects, and genuine isolation needs.

## 14. Splitting Multiple Static Dependencies Into Focused Ports

If a service calls several static libraries:

```java
// Anti-pattern: one business class coupled directly to many APIs.
LegacyTaxSdk.calculateTax(subtotal);
LegacyFxSdk.convertToUsd(amount);
LegacyAuditSdk.writeEntry(orderId);
```

Do not lump them all into one huge `LegacySdkFacade` interface. Identify the distinct capabilities the service needs:

```java
interface TaxCalculatorPort {
    long calculateTax(long subtotalVnd);
}

interface ExchangeRatePort {
    java.math.BigDecimal vndToUsdRate();
}

interface AuditPort {
    void recordInvoice(String invoiceId);
}
```

Each adapter owns one vendor boundary:

```java
final class LegacyTaxAdapter implements TaxCalculatorPort {
    @Override
    public long calculateTax(long subtotalVnd) {
        return LegacyTaxSdk.calculateTax(subtotalVnd);
    }
}

final class LegacyExchangeRateAdapter implements ExchangeRatePort {
    @Override
    public java.math.BigDecimal vndToUsdRate() {
        return LegacyFxSdk.vndToUsdRate();
    }
}

final class LegacyAuditAdapter implements AuditPort {
    @Override
    public void recordInvoice(String invoiceId) {
        LegacyAuditSdk.writeEntry(invoiceId);
    }
}
```

`LegacyFxSdk` and `LegacyAuditSdk` are **placeholders for hypothetical vendor APIs**; substitute actual libraries when applying. Never copy snippets verbatim if those APIs do not exist in your project.

Splitting ports lets you:

- Mock only the capability each service test uses.
- Replace the tax vendor without touching the exchange-rate adapter.
- Plug in a fake exchange rate for calculation tests.
- Avoid static-mocking multiple vendor classes inside one unit test.

Still, do not create tiny ports for every internal helper method. Boundaries should represent stable capabilities with clear names and semantics.

## 15. Translating Exceptions at the Adapter

An SDK may throw vendor-specific exceptions:

```java
final class VendorTaxException extends RuntimeException {
    VendorTaxException(String message) {
        super(message);
    }
}

final class TaxProviderUnavailableException extends RuntimeException {
    TaxProviderUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

If the application contract hides vendor types, the adapter translates them:

```java
final class MappingLegacyTaxAdapter implements TaxCalculatorPort {
    @Override
    public long calculateTax(long subtotalVnd) {
        try {
            return LegacyTaxSdk.calculateTax(subtotalVnd);
        } catch (VendorTaxException exception) {
            throw new TaxProviderUnavailableException(
                "Tax provider is unavailable", exception);
        }
    }
}
```

Tests then divide clearly:

- **Adapter test:** vendor exception maps to the application exception, preserving cause if contractual.
- **Service test:** when the port throws `TaxProviderUnavailableException`, the service propagates it or applies defined policy.
- **Integration test:** real SDK performs proper mapping/transport in a sandbox environment.

Do not force the service to import `VendorTaxException` when the adapter exists to shield against the vendor. Conversely, if an app deliberately exposes vendor exceptions as part of its API, do not silently alter semantics during refactoring.

## 16. Common Mistakes When Applying Adapters

| Design flaw | Consequence | Fix |
| --- | --- | --- |
| Service keeps calling static after port added | Adapter exists in name only | Find and remove all static calls from service |
| Service runs `new LegacyTaxSdkAdapter()` | Unit tests cannot swap dependency | Constructor injection |
| Interface mirrors entire SDK | Domain dragged into vendor types | Port exposes only application-needed capability |
| Adapter contains invoice calculation logic | Business logic hard to test, blurred boundary | Adapter converts/delegates; service owns business logic |
| Static mocking inside every service test | Tests coupled to vendor and static scopes | Mock the port in service tests |
| Untested adapter | Wrong parameter forwarding or broken mapping | Adapter delegation/contract tests |
| Testing adapter with `mockStatic` then claiming real SDK works | Confuses mocks with real integration | Add contract/integration tests when needed |
| Mutable static cache inside adapter | Parallel tests leak state | Manage state explicitly; prefer instance dependencies |
| Vendor exception leaks unexpectedly into domain | Domain depends on SDK | Translate exceptions in adapter per contract |
| Adapter returns bad data unchecked by service | Corrupted domain results | Enforce data invariants at appropriate boundaries |
| Wrapping every pure helper in an interface | Extra classes yielding no testability gain | Wrap only dependencies with real side effects or coupling |

## 17. Lifecycle and Thread Limits of Static Mocking

`MockedStatic` is a scoped resource. Use `try-with-resources` so it always closes:

```java
try (MockedStatic<LegacyTaxSdk> sdk =
         mockStatic(LegacyTaxSdk.class)) {
    sdk.when(() -> LegacyTaxSdk.calculateTax(1_000L))
        .thenReturn(100L);

    // Execute only synchronous behavior inside this scope.
}
```

Keep in mind:

- Mockito static mocks are scoped to **the thread that created them**; do not expect worker threads to see those stubs.
- Never open a static mock in one test and leave it active for another.
- Never store `MockedStatic` in shared static fields.
- Always close scopes before the test finishes, even when assertions fail.
- Static mocking can be constrained by mock makers, native methods, or special classes.
- For async tests, inject the port into workers; never rely on thread-local static mocks to control dependencies on background threads.

Anti-pattern example:

```java
// Do NOT assume a static mock on the test thread controls a worker:
try (MockedStatic<LegacyTaxSdk> sdk =
         mockStatic(LegacyTaxSdk.class)) {
    sdk.when(() -> LegacyTaxSdk.calculateTax(1_000L))
        .thenReturn(100L);

    executor.submit(() -> service.calculate(1_000L));
}
```

The worker may run outside the static mock's thread scope. With a port design, the worker receives a `TaxCalculatorPort` instance via constructor, allowing explicit dependency control without static scopes.

## 18. Service Unit Tests, Adapter Tests, and Integration Tests Do Not Replace Each Other

| Test layer | Primary subject | Dependency | What it proves |
| --- | --- | --- | --- |
| **Service unit test** | `InvoiceService` | Mockito mock `TaxCalculatorPort` | Validation, totals, error handling, how service uses port |
| **Adapter test** | `LegacyTaxSdkAdapter` | Static mock or function seam | Arguments and results are forwarded accurately |
| **SDK contract/integration test** | Adapter + real SDK | Sandbox/provider test env | Compatibility with real SDK, config, and communication |
| **Composition/wiring test** | Object graph / Spring context | Production beans/adapters | Application wires the right adapter into the service |

A passing service unit test **does not** prove the real SDK returns right numbers. A passing `mockStatic` adapter test **does not** prove the network/provider is ready. Place every assertion at the layer with matching evidence.

## 19. Step-by-Step Migration Process

```mermaid
flowchart TD
    A["Locate static dependency with side effects"] --> B["Document contract and baseline tests"]
    B --> C["Define application-oriented port"]
    C --> D["Write adapter calling static API"]
    D --> E["Inject port into service constructor"]
    E --> F["Switch unit tests to mock port"]
    F --> G["Test adapter mapping separately"]
    G --> H["Wire adapter at composition root"]
    H --> I["Run unit, adapter, wiring/integration tests"]
    I --> J{"Before/after behavior equivalent?"}
    J -- "No" --> K["Investigate mapping, exceptions, config, contract"]
    K --> D
    J -- "Yes" --> L["Remove static coupling from service"]
```

Steps in detail:

1. **Scope:** locate static calls causing I/O, state, or vendor coupling; do not wrap pure functions unnecessarily.
2. **Baseline:** document existing inputs, returns, exceptions, side effects, and boundaries.
3. **Define port:** pick application types; keep vendor classes inside the adapter.
4. **Write adapter:** forward arguments and translate results/exceptions as required.
5. **Inject dependency:** replace static calls with a `final` field initialized via constructor.
6. **Migrate unit tests:** mock the port, keep business assertions; strip static mocking from service tests.
7. **Test adapter:** verify delegation and mapping; add contract tests if SDK semantics are complex.
8. **Assemble:** configure composition root / Spring beans to supply the production adapter.
9. **Check wiring:** verify no code path still calls the legacy service or builds a duplicate adapter.
10. **Delete legacy path:** only after all callers migrate and tests pass.

Do not swap static dependencies across many services at once without baselines. Migrating one small boundary at a time isolates any mapping or exception discrepancies.

## 20. Fault Matrix: Verifying the Refactor Preserved Behavior

The matrix below lists deliberate faults you can inject in an experimental branch to see which tests catch them:

| ID | Fault after refactor | Violated contract | Test that must catch it |
| --- | --- | --- | --- |
| F1 | Service passes wrong subtotal to port | Must compute on exact subtotal | Captor/verify argument in service test |
| F2 | Adapter calls SDK with altered value | Forward exact argument | Adapter test |
| F3 | Adapter returns wrong field or unit | Accurate result mapping | Adapter contract test |
| F4 | Service adds tax twice | Accurate invoice total | Assertion on `Invoice` |
| F5 | Negative input still calls SDK | Validation before dependency | `assertThrows` + `verifyNoInteractions` |
| F6 | Negative tax still produces invoice | Port data invariant | Service test stubbing negative tax |
| F7 | Total overflows | Total must not wrap `long` | Service test with `Long.MAX_VALUE` |
| F8 | SDK exception swallowed into valid invoice | Failures must not report success | `assertThrows` in adapter/service per contract |
| F9 | Composition root wires wrong adapter | Production uses right provider | Wiring test |
| F10 | Adding harmless metric preserves invoice | Unchanged invoice contract | Service contract test stays green |

F1–F9 test fault detection; F10 probes resilience against behavior-preserving changes. This is a **test plan**, not executed mutation-testing results. When practicing, introduce one fault at a time on a clean branch/worktree, run tests, record `KILLED` or `SURVIVED`, and revert.

## 21. Practice Exercises

### Exercise A — Extract Static Call

**Requirement:** replace `LegacyInvoiceService` with `InvoiceService` accepting `TaxCalculatorPort`.

Completion criteria:

- Service neither imports nor calls `LegacyTaxSdk`.
- `LegacyTaxSdkAdapter` is the sole implementation calling the static API in this flow.
- Adapter is instantiated at the composition root.
- Service constructor rejects a `null` dependency.

### Exercise B — Write Service Unit Tests

**Requirement:** write the following Mockito tests:

1. Subtotal 10,000, stubbed tax 800, invoice total 10,800.
2. Negative subtotal throws `IllegalArgumentException` with zero port interactions.
3. Port returning negative tax throws `IllegalStateException`.
4. Total exceeding `Long.MAX_VALUE` throws `IllegalStateException`.
5. Port throwing an exception propagates it from the service.
6. Port is called once with the exact subtotal on the happy path.

### Exercise C — Write an Adapter Test

Pick one:

- Use `MockedStatic<LegacyTaxSdk>` inside `try-with-resources` to verify the adapter calls the right static method.
- Use the `LongUnaryOperator` variant to inject a function and verify argument forwarding.

State clearly whether the test proves **delegation** or **real SDK integration**; never equate the two.

### Exercise D — Swap Vendors

Implement `FakeTaxCalculator` returning tax from an in-memory lookup table. Swap the production adapter for the fake in a test; `InvoiceService` needs zero edits.

```java
import java.util.Map;

final class FakeTaxCalculator implements TaxCalculatorPort {
    private final Map<Long, Long> taxes;

    FakeTaxCalculator(Map<Long, Long> taxes) {
        this.taxes = Map.copyOf(taxes);
    }

    @Override
    public long calculateTax(long subtotalVnd) {
        Long tax = taxes.get(subtotalVnd);
        if (tax == null) {
            throw new IllegalArgumentException(
                "No fake tax configured for subtotal");
        }
        return tax;
    }
}
```

Fakes shine when multiple tests share scenario tax tables. For a single test needing one return value, a Mockito stub is often shorter.

## 22. Review Checklist

1. **Does the static dependency carry real side effects or vendor coupling?** If it is a pure function, skip unnecessary adapters.
2. **Does the port belong to the domain/application?** Keep SDK classes out of the service.
3. **Is the adapter strictly a boundary layer?** Mapping, delegation, and exception translation; no business logic stuffed inside.
4. **Does the service receive dependencies via constructor?** Never instantiate adapters internally.
5. **Do service unit tests mock the port?** No vendor static mocking scattered across business tests.
6. **Do adapter tests have clear boundaries?** Separate static delegation checks from SDK integration tests.
7. **Are static scopes closed?** Use `try-with-resources`; never share `MockedStatic` across tests.
8. **Are threading semantics understood?** Do not assume test-thread static mocks apply to worker threads.
9. **Are return, exception, and input behaviors preserved?** Compare against baseline tests.
10. **Does the composition root wire the right adapter?** Add wiring tests for complex DI configurations.
11. **No over-abstraction?** Ports represent stable capabilities, not every utility method.
12. **Was the fault matrix actually executed before claiming detection?** Never report a plan as verified output.

## 23. Self-Check Questions

**Q1.** Why is a service calling `LegacyTaxSdk.calculateTax` directly hard to unit test?

**A:** Because the dependency is hardcoded to a static API and cannot be replaced by a constructor-injected test double. Tests must resort to static mocking or the real SDK, coupling tests to the vendor and static scopes.

**Q2.** Should the port be named after the SDK or after application needs?

**A:** After the capability the application needs, such as `TaxCalculatorPort`. Only the adapter needs to know the vendor SDK's name and API.

**Q3.** Why shouldn't `InvoiceService` instantiate `new LegacyTaxSdkAdapter()` itself?

**A:** When the service instantiates its own adapter, the dependency still cannot be swapped easily in unit tests. Constructor injection lets the composition root pick the implementation.

**Q4.** Which class should `InvoiceService` unit tests mock?

**A:** Mock `TaxCalculatorPort`. There is no need to static-mock the SDK in every service test; the adapter is tested separately.

**Q5.** Does a `MockedStatic` adapter test prove the real SDK works?

**A:** No. It proves the adapter forwards to the right static method/arguments inside the mock scope. Real SDKs require contract or integration tests.

**Q6.** Why should `MockedStatic` be closed via `try-with-resources`?

**A:** Static mocks are scoped and bound to the creating thread. Closing the scope prevents leaking into other tests and makes lifecycle explicit.

**Q7.** When is a function seam preferred over static mocking?

**A:** When testing adapter delegation without static-mocking support, or when a lightweight function seam is desired. Avoid adding the abstraction if a direct adapter is already simple and testable.

**Q8.** Should you wrap `Math.max` or every pure static helper in an adapter?

**A:** No. Create ports/adapters only when dependencies bring meaningful coupling, side effects, state, or replacement/isolation needs.

**Q9.** If an adapter translates vendor exceptions into application exceptions, which test checks that translation?

**A:** Adapter tests verify the resulting application exception type and cause; service tests verify how the service handles the port's contract exceptions.

**Takeaway:** Replacing static dependencies with injectable adapters **moves vendor boundaries out of business logic**. The service receives a port via constructor and is unit tested with Mockito; the adapter becomes the sole caller of the static SDK, handling argument forwarding and error translation. Test service, adapter, and SDK at their proper layers; scope static mocks cleanly; and wire implementations at the composition root. As a result, the application can swap SDKs or use mocks/fakes in tests while keeping public behavior intact, lowering coupling, and making unit tests far more stable.
