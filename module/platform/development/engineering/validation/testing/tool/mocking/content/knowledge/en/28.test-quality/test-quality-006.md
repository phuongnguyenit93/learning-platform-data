# Spot Deep Stubs and Partial Mocks Hiding Hard-to-Test Designs

## Learning Objectives

A Mockito unit test can be very short and still be **hard to maintain**. For example, `when(client.tenant("T-7").product("SKU-9").priceCents()).thenReturn(4_000L)` stubs an entire call chain in one line. Or a `spy` can override only `calculateBaseRate()` on the SUT itself to test the rest. These techniques are **not wrong in every case**, yet they can mask a design overly coupled to object structures or lacking clear dependency replacement boundaries.

In the **Test Quality** chapter of the test doubles and Mockito module for Java unit tests, this lesson helps you:

- Explain what `RETURNS_DEEP_STUBS` does and why it differs from an ordinary mock/stub.
- Spot signs of **deep stubs**: `a.b().c().d()` chains, multi-level generated mocks, assertions tied to internal traversal paths.
- Understand the two common forms of **partial mocks**: `spy(realObject)` and `mock(Class.class, CALLS_REAL_METHODS)`.
- Know the risk of `when(spy.method())` when **the real method executes during Arrange**, as well as how to use `doReturn(...).when(spy)`.
- Decouple business logic from SDK call chains using **port/adapter and constructor injection**.
- Write JUnit 5 + Mockito tests with a real SUT, data strong enough to separate right from wrong, and just-enough assertions and verifications.
- Distinguish a **test smell** from an absolute error: when deep stubs/partial mocks are justified versus hiding hard-to-test designs.
- Evaluate refactor resilience using mutations, comparing unit test evidence with integration/contract tests.

Examples use **Java 17+, JUnit Jupiter (JUnit 5), and Mockito**. Some ability to mock `final` classes depends on the MockMaker/JVM. The focus is understanding **test quality**, not merely learning more mock configuration syntax.

## 1. Why Are Tests with Many Mocks Still Not Guaranteed to Be Good Tests?

A test can PASS simply because fake answers were prepared to make it PASS:

```java
when(client.tenant("T-7").product("SKU-9").priceCents())
    .thenReturn(4_000L);
```

If the test then only checks that this very call returns `4_000L`, it mostly proves **Mockito returned the stubbed value**, without protecting business logic.

A good test must answer at least two questions:

1. **What behavior of the real SUT is being executed?** E.g.: multiplying price by quantity, rejecting invalid inputs, publishing an event.
2. **What will make this test fail if that behavior breaks?** E.g.: returning the wrong total, calling the wrong tenant/SKU, emitting an event despite invalid pricing data.

Deep stubs or partial mocks can shorten test preparation, yet can also couple tests to **how the SUT navigates objects**, rather than the contract callers actually observe.

> The quality criterion is not "as few `when(...)` lines as possible," but **tests that detect business bugs and do not break under valid refactoring**.

## 2. Comparing the Test Doubles in This Lesson

| Technique | Example | Characteristics | Warning |
|---|---|---|---|
| **Mock instance** | `mock(PriceLookup.class)` | Replaces one dependency; stub/verify at a single port | Verifying every internal method still makes tests brittle |
| **Stub** | `when(prices.priceCents(...)).thenReturn(...)` | Supplies fixed responses | A mock returning its own stub does not prove SUT correctness |
| **Stateful fake** | `InMemoryPriceLookup` with a `Map` | Keeps partial real behavior and state | Does not fully simulate real databases/SDKs |
| **Deep stub** | `mock(VendorClient.class, RETURNS_DEEP_STUBS)` | Creates mocks for eligible intermediate return values | Couples test to SUT's call chain |
| **Spy / partial mock** | `spy(new Calculator(...))` | Unstubbed methods normally call real code | Stubbing on the SUT can skip the part needing testing |
| **`CALLS_REAL_METHODS`** | `mock(Calculator.class, CALLS_REAL_METHODS)` | Default answer attempts to invoke real methods | Mocked object may lack initialized state |
| **Real adapter** | `new VendorPriceAdapter(client)` | Translates external API into a small contract | Test adapter separately; do not assume Mockito proves network behavior |

**Deep stubs** and **partial mocks** point to two distinct design smells:

- Deep stubs usually show the SUT knows too much about the **object graph structure** of a dependency.
- Partial mocks usually show the test needs to disable **part of the tested object's own methods** for the rest to run.

They are **signals to evaluate**, not reasons to blindly delete every test using them.

## 3. A SUT with a Long Call Chain: A Realistic Example

Suppose a sales SDK provides these interfaces:

```java
interface VendorPricingClient {
    TenantPricing tenant(String tenantId);
}

interface TenantPricing {
    VendorProduct product(String sku);
}

interface VendorProduct {
    long priceCents();
}
```

A service uses the SDK to calculate quotes:

```java
record Quote(
    String tenantId, String sku, int quantity, long totalCents
) {}

interface QuoteEvents {
    void publish(Quote quote);
}

final class CoupledQuoteService {
    private final VendorPricingClient vendor;
    private final QuoteEvents events;

    CoupledQuoteService(
            VendorPricingClient vendor,
            QuoteEvents events) {
        this.vendor = vendor;
        this.events = events;
    }

    Quote issue(String tenantId, String sku, int quantity) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        long unitPrice = vendor.tenant(tenantId)
            .product(sku)
            .priceCents();

        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        Quote quote = new Quote(tenantId, sku, quantity, total);
        events.publish(quote);
        return quote;
    }
}
```

**Notice:** `CoupledQuoteService` is doing two jobs:

1. Business rules: validation, price checking, total calculation, publishing.
2. Navigating an external SDK: calling `tenant(...).product(...).priceCents()`.

If the SDK renames `product` to `lookupProduct` or inserts a `catalog()` object in between, both the service and tests walking that chain must change, **even though the contract "get unit price by tenant and SKU" is unchanged**.

This mixing of responsibilities creates the opening for deep stubs.

## 4. What Is a Deep Stub?

Mockito supports a default answer named `RETURNS_DEEP_STUBS`:

```java
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;

VendorPricingClient vendor =
    mock(VendorPricingClient.class, RETURNS_DEEP_STUBS);
```

With `RETURNS_DEEP_STUBS`, when a mock call returns a mockable type, Mockito can create intermediate mocks so you can keep chaining method calls:

```java
TenantPricing tenant = vendor.tenant("T-7");
VendorProduct product = tenant.product("SKU-9");
```

Instead of manually mocking `TenantPricing` and `VendorProduct` and setting `thenReturn` at each level, you can stub the entire chain:

```java
when(vendor.tenant("T-7").product("SKU-9").priceCents())
    .thenReturn(4_000L);
```

Mockito creates/returns matching nested mocks when intermediate calls are supported.

### Properties to Understand

- `RETURNS_DEEP_STUBS` does **not** make real SDK methods run; intermediate returns are mocks.
- Mockito normally reuses nested mocks for **the same invocation/arguments** along the same path, so end-of-chain stubbing applies when the SUT calls again.
- Nested mock creation depends on **whether the return type is mockable**, generic metadata, and the MockMaker. Do not assume every return type can be deep-mocked.
- For a primitive like `long`, Mockito does not create a "nested long mock"; `thenReturn(4_000L)` supplies the value at the end of the chain.
- Deep stubs do not automatically implement side effects, business validation, network protocols, or persistence.
- Methods off the stubbed path may receive **default answers** and send the SUT down unintended branches if tests are not carefully prepared.

**Do not write a chain and conclude it connected to the real SDK.** In this unit test, `vendor` and all intermediate levels are test doubles.

## 5. Unit Test Using a Deep Stub: Works, Yet Needs Careful Reading

Full example with JUnit 5 and Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class CoupledQuoteServiceDeepStubTest {
    @Test
    void calculatesQuoteThroughVendorCallChain() {
        VendorPricingClient vendor =
            mock(VendorPricingClient.class, RETURNS_DEEP_STUBS);
        QuoteEvents events = mock(QuoteEvents.class);
        CoupledQuoteService service =
            new CoupledQuoteService(vendor, events);

        when(vendor.tenant("T-7")
                .product("SKU-9")
                .priceCents())
            .thenReturn(4_000L);

        Quote actual = service.issue("T-7", "SKU-9", 2);

        Quote expected =
            new Quote("T-7", "SKU-9", 2, 8_000L);
        assertEquals(expected, actual);
        verify(events).publish(expected);
    }
}
```

This test has **real value**:

- The SUT is the **real** `CoupledQuoteService`, not a mock.
- Stubbed price `4_000L` makes the test verify `4_000 × 2 = 8_000`.
- `verify(events).publish(expected)` protects a contractual side effect.
- Deep stubs help quickly isolate an API chain that cannot be refactored yet.

However, there are two important limitations:

1. The test is tied to the exact path `tenant(...).product(...).priceCents()`. Refactoring the traversal path forces **Arrange to change** even when pricing rules remain unchanged.
2. The test does not prove the real SDK returns properly structured objects, handles tenant/SKU accurately, or works under remote server errors. That is the job of adapter/contract/integration tests.

### Verifying at the End of a Chain: Possible, Yet Worth It?

Mockito can verify calls on nested mocks created by a deep stub:

```java
verify(vendor.tenant("T-7").product("SKU-9"))
    .priceCents();
```

This is meaningful when **reading the right unit price** is the contract you are protecting. Yet if the test only needs to verify the final quote and event, verifying like this increases coupling to the SDK path.

Do not treat deep stubs as a reason to `verifyNoMoreInteractions` across every level; that can turn the test into a mirror of the implementation.

## 6. Without Deep Stubs: Wiring Every Intermediate Mock Manually

Another approach is declaring each level explicitly:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class CoupledQuoteServiceExplicitMocksTest {
    @Test
    void wiresVendorGraphExplicitly() {
        VendorPricingClient vendor = mock(VendorPricingClient.class);
        TenantPricing tenant = mock(TenantPricing.class);
        VendorProduct product = mock(VendorProduct.class);
        QuoteEvents events = mock(QuoteEvents.class);

        when(vendor.tenant("T-7")).thenReturn(tenant);
        when(tenant.product("SKU-9")).thenReturn(product);
        when(product.priceCents()).thenReturn(4_000L);

        CoupledQuoteService service =
            new CoupledQuoteService(vendor, events);
        Quote actual = service.issue("T-7", "SKU-9", 2);

        Quote expected =
            new Quote("T-7", "SKU-9", 2, 8_000L);
        assertEquals(expected, actual);
        verify(events).publish(expected);
    }
}
```

This avoids `RETURNS_DEEP_STUBS` and lets readers see every object clearly. Yet **it still does not solve the root design smell**: the SUT still has to know a multi-level vendor SDK chain.

| Setup Approach | Pros | Cons |
|---|---|---|
| Deep stub | Fewer lines; convenient for hard-to-change API chains | Hides intermediate mocks; easily couples to deep structure |
| Mock each level | Shows each dependency and path explicitly | Verbose fixtures; still coupled to the chain |
| Fake whole SDK | Can model state across multiple calls | Reimplementing the SDK is bulky and error-prone |
| Port/adapter | Business SUT knows only a small contract | Requires an extra adapter class and boundary tests |

**Lesson:** replacing a deep stub with three manual mocks only changes **setup syntax**, not **dependency design**.

## 7. Signs Deep Stubs Are Hiding Hard-to-Test Designs

Watch for these signs in a repository:

1. **Many dots in Arrange:** `when(a.getB().getC().getD().result())`.
2. Every SDK object-graph change forces updates across dozens of **business service** unit tests.
3. A business test must know DTO/response types of outer layers that callers never observe.
4. Tests must stub many deep branches just to call a simple calculation method.
5. Tests catch `NullPointerException` from intermediate mocks more often than business logic bugs.
6. Assertions focus on `verify(a.b().c())` instead of outputs, exceptions, or meaningful side effects.
7. Tests miss **real tenant/SKU contracts** due to overly broad matchers or identical default data.
8. Switching from SDK A to SDK B forces rewriting all business unit tests even though the service provides the exact same business behavior.

If several signs appear together, ask: **Why must the business service know every layer of the vendor API?**

A small boundary like `PriceLookup.priceCents(tenantId, sku)` often expresses the real requirement much more clearly than `VendorPricingClient.tenant(...).product(...).priceCents()`.

## 8. When Are Deep Stubs Reasonable?

Yes, there are cases:

- **Testing a thin adapter for a fluent/chained SDK API**, where the call chain itself is the adapter contract under test.
- Legacy code urgently needing tests where changing dependencies is too risky or restricted.
- An API producing multiple intermediate objects with no interesting state or logic to test, where setting up each mock adds heavy noise.
- Small, localized tests where you can **clearly explain** why the chain path is what needs isolation.

Still, apply self-limits:

- Use deep stubs **on dependencies**, never to mock the real SUT.
- Avoid adding `RETURNS_DEEP_STUBS` to every mock in the project.
- Name data clearly, stub with exact tenant/SKU, and assert outcomes that separate right from wrong.
- Never treat them as proof that the real adapter/SDK ran.
- Weigh refactor cost: one adapter class owning deep coupling is often better than spreading coupling across business services.

For fluent builders or APIs returning **`this`**, `RETURNS_SELF`, real builders, or simple fakes often fit better than deep stubs. Choose test doubles by **API contract**, not dot-chain length.

## 9. Improving the Design: Create a Port for Unit Price

Instead of exposing the whole SDK graph to `QuoteService`, define a contract reflecting business needs:

```java
interface PriceLookup {
    long priceCents(String tenantId, String sku);
}
```

`PriceLookup` says nothing about `TenantPricing` or `VendorProduct`. It simply promises a unit price for the two required business keys.

A service using this port:

```java
import java.util.Objects;

final class QuoteService {
    private final PriceLookup prices;
    private final QuoteEvents events;

    QuoteService(PriceLookup prices, QuoteEvents events) {
        this.prices = Objects.requireNonNull(prices);
        this.events = Objects.requireNonNull(events);
    }

    Quote issue(String tenantId, String sku, int quantity) {
        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("Invalid quote");
        }

        long unitPrice = prices.priceCents(tenantId, sku);
        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        Quote quote = new Quote(tenantId, sku, quantity, total);
        events.publish(quote);
        return quote;
    }
}
```

**Core difference:** the SUT still executes validation, total calculation, and publishing, without knowing how many object levels the SDK has. Changing the SDK only affects the adapter.

### Real Adapter Containing SDK Navigation Logic

```java
import java.util.Objects;

final class VendorPriceAdapter implements PriceLookup {
    private final VendorPricingClient vendor;

    VendorPriceAdapter(VendorPricingClient vendor) {
        this.vendor = Objects.requireNonNull(vendor);
    }

    @Override
    public long priceCents(String tenantId, String sku) {
        TenantPricing tenant = Objects.requireNonNull(
            vendor.tenant(tenantId),
            "Vendor tenant not found"
        );
        VendorProduct product = Objects.requireNonNull(
            tenant.product(sku),
            "Vendor product not found"
        );
        return product.priceCents();
    }
}
```

This adapter **neither calculates totals nor publishes events**. It solely translates an external API into a small port the business service can consume.

Using `Objects.requireNonNull` makes sense at the adapter boundary: if the SDK returns `null` for tenant or product, the failure carries a clearer description. Production code may need domain-specific exceptions per contract, yet `QuoteService` unit tests need not know how the SDK signals missing products.

## 10. Unit Tests After Refactoring: Single-Level Stubs Protecting Business Logic

JUnit 5/Mockito tests with `@Mock`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock PriceLookup prices;
    @Mock QuoteEvents events;

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(prices, events);
    }

    @Test
    void quotesPriceAndPublishesExpectedEvent() {
        when(prices.priceCents("T-7", "SKU-9"))
            .thenReturn(4_000L);

        Quote actual = service.issue("T-7", "SKU-9", 2);

        Quote expected =
            new Quote("T-7", "SKU-9", 2, 8_000L);
        assertEquals(expected, actual);
        verify(prices).priceCents("T-7", "SKU-9");
        verify(events).publish(expected);
    }

    @Test
    void rejectsInvalidRequestBeforeReadingPrice() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.issue(" ", "SKU-9", 2)
        );

        verifyNoInteractions(prices, events);
    }

    @Test
    void missingPriceMustNotPublish() {
        when(prices.priceCents("T-7", "SKU-9"))
            .thenReturn(0L);

        assertThrows(
            IllegalStateException.class,
            () -> service.issue("T-7", "SKU-9", 2)
        );
        verifyNoInteractions(events);
    }
}
```

Strengths:

- **Real SUT** runs the logic under test.
- The test knows only one port, `PriceLookup`, rather than being forced to understand the SDK hierarchy.
- `verify(prices).priceCents("T-7", "SKU-9")` protects **the right tenant/SKU** if that is an important requirement.
- `verify(events).publish(expected)` protects the side effect.
- The validation test needs no price stubbing and touches no dependencies; there is no unused stubbing in `@BeforeEach`.

If the SDK changes from `tenant().product().priceCents()` to another API, these tests **need zero edits** as long as the `PriceLookup` contract stays intact.

## 11. Test the Adapter Separately, Where the SDK Chain Actually Matters

In `VendorPriceAdapter`, calling `vendor.tenant(tenantId)` and then `tenant.product(sku)` **is the adapter's contract**. An adapter test can use level-by-level mocks:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class VendorPriceAdapterTest {
    @Test
    void mapsTenantAndSkuToVendorApi() {
        VendorPricingClient vendor = mock(VendorPricingClient.class);
        TenantPricing tenant = mock(TenantPricing.class);
        VendorProduct product = mock(VendorProduct.class);

        when(vendor.tenant("T-7")).thenReturn(tenant);
        when(tenant.product("SKU-9")).thenReturn(product);
        when(product.priceCents()).thenReturn(4_000L);

        VendorPriceAdapter adapter = new VendorPriceAdapter(vendor);

        assertEquals(4_000L, adapter.priceCents("T-7", "SKU-9"));
        verify(vendor).tenant("T-7");
        verify(tenant).product("SKU-9");
    }
}
```

Here, level-by-level verification has a **clear reason**: the adapter exists to forward those two keys from the port to the SDK. We verify only what the adapter is responsible for.

If you want to use a deep stub **here** to shorten setup, that is acceptable:

```java
VendorPricingClient vendor =
    mock(VendorPricingClient.class, RETURNS_DEEP_STUBS);

when(vendor.tenant("T-7").product("SKU-9").priceCents())
    .thenReturn(4_000L);

assertEquals(
    4_000L,
    new VendorPriceAdapter(vendor)
        .priceCents("T-7", "SKU-9")
);
```

This short snippet illustrates the idea within a test having the right imports. **The architectural difference** is not that the adapter can never use deep stubs, but that **only the adapter depends on the SDK graph**; business unit tests no longer depend on that graph.

Adapter tests with mocks still do not prove the real SDK/HTTP server works properly. When the adapter is a critical integration point, add **contract/integration tests** with the SDK and an appropriate environment.

## 12. Risk of Overly Broad Matchers in Deep Stubs

A deep stub can hide a bug that passes the wrong tenant or SKU if the test uses overly broad matchers:

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

when(vendor.tenant(anyString())
        .product(anyString())
        .priceCents())
    .thenReturn(4_000L);
```

If the SUT accidentally calls tenant `"WRONG"` instead of `"T-7"`, those matchers still return `4_000L`. A test asserting only the total `8_000L` misses the routing bug.

Do not blame `RETURNS_DEEP_STUBS` alone for bugs; **how you place matchers** also determines whether a test distinguishes right from wrong. For important business data, use specific keys or targeted verification/argument capture.

After refactoring behind `PriceLookup`:

```java
when(prices.priceCents("T-7", "SKU-9"))
    .thenReturn(4_000L);
```

If the service passes the wrong tenant/SKU, the call misses the stub; under appropriate Mockito strictness it can be flagged early, or default return values fail the service. The test can also add `verify(prices).priceCents("T-7", "SKU-9")` if forwarding both keys is contractual.

**Never apply `anyString()` unconditionally just to make a test PASS.** That signals the test is losing its ability to catch a class of bugs.

## 13. Deep Stubs and Default Answers: Simulation Is Not Real Behavior

Suppose real code changes to:

```java
long cents = vendor.tenant("T-7")
    .product("SKU-9")
    .priceCents();
```

If you forget to stub the final call, the mock's primitive `long` can receive default `0L`; the SUT rejects it as "Price unavailable."

This is not evidence that the vendor server returns zero. It is merely the **test double's default value**.

In other chains, if an intermediate return type is not mockable or has a special default answer, intermediate calls may return `null` or another value and raise exceptions downstream. Nested mock support depends on Java types, generic metadata, and MockMaker.

Common pitfalls:

- Tests PASS for the wrong reason when default values collide with a valid business branch.
- Tests FAIL with `NullPointerException` from missing stubs without clearly naming the violated requirement.
- Complex return-type chains (final/sealed/generic) do not get deep-stubbed as the author assumed.
- Tests sprinkle `lenient()` to silence unused stubs instead of trimming fixtures.

**Solution:** construct concrete test data, assert both outcomes and key branches, and **mock at small boundaries** rather than expecting the framework to simulate an entire SDK.

## 14. What Is a Partial Mock?

Deep stubs complicate the **dependency graph**; partial mocks complicate **the system under test itself**.

Two common Mockito mechanisms:

```java
ShippingCalculator spyCalculator =
    spy(new ShippingCalculator(gateway));

ShippingCalculator partial =
    mock(ShippingCalculator.class, CALLS_REAL_METHODS);
```

With a spy, unstubbed calls normally forward to **real methods** via Mockito's spy mechanism. With `CALLS_REAL_METHODS`, unstubbed mock methods are configured to **attempt calling the real implementation**.

Both can produce a state where part of a class's methods run real code while another part is stubbed out.

### Why Can a Partial Mock Be a Bad Sign?

Suppose a test author needs:

```java
doReturn(10_000L)
    .when(spyCalculator)
    .baseRateCents("ZONE-1");
```

just so they can call:

```java
long price = spyCalculator.quote("ZONE-1", true);
```

If `baseRateCents(...)` is an internal method of **the SUT itself**, the question to ask is:

**Why does the test need to replace an internal method of the SUT instead of replacing the dependency that supplies the unit rate?**

Perhaps the SUT has not separated responsibilities, hits a database/network directly, or is a bloated method that had to be sliced with a spy to be testable.

## 15. Sample SUT for Partial Mocks: Shipping Fee Calculation

```java
import java.util.Objects;

interface ShippingRateGateway {
    long baseRateCents(String zone);
}

class ShippingCalculator {
    private final ShippingRateGateway gateway;

    ShippingCalculator(ShippingRateGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    // Non-final method, can be spied/overridden in the example.
    long baseRateCents(String zone) {
        return gateway.baseRateCents(zone);
    }

    long quote(String zone, boolean loyaltyMember) {
        if (zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("Invalid zone");
        }

        long base = baseRateCents(zone);
        if (base < 0) {
            throw new IllegalStateException("Invalid rate");
        }

        return loyaltyMember ? base - base / 10 : base;
    }
}
```

Business contract:

- Blank zone is rejected.
- Base rate comes from the gateway; if negative, it is invalid.
- Loyalty customers receive a **10%** discount off the base rate.
- For `10_000L` cents, final fee must be `9_000L` cents.

The SUT already has `ShippingRateGateway` as a **clear seam**. Thus, we can test by mocking the gateway — no partial mock of `ShippingCalculator` itself is needed.

## 16. Test Using a Spy: Runs, Yet Can Hide Dependencies

A partial-mock test might look like this:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class ShippingCalculatorSpyTest {
    @Test
    void stubsInternalBaseRateMethod() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        ShippingCalculator calculator =
            spy(new ShippingCalculator(gateway));

        // Replaces an INTERNAL method of the SUT itself.
        doReturn(10_000L)
            .when(calculator)
            .baseRateCents("ZONE-1");

        assertEquals(9_000L, calculator.quote("ZONE-1", true));

        // This test reaches neither the real nor the mocked gateway.
        verify(calculator).baseRateCents("ZONE-1");
        verifyNoInteractions(gateway);
    }
}
```

The test **can PASS**, yet look closely at the evidence:

- `quote(...)` runs for real and applies the discount calculation.
- `baseRateCents(...)` was replaced by a stub; gateway-reading logic **never ran**.
- `verifyNoInteractions(gateway)` illustrates that the test bypassed the very dependency meant to be isolated.
- The test depends on `quote` calling an internal method specifically named `baseRateCents`.

If you refactor the service to remove the wrapper method or inline the gateway call inside `quote`, the partial-mock test may break **even though the discount rule did not change**.

**Do not claim the test above is useless:** it can protect discount math in legacy code that cannot be split yet. Yet for a SUT that already has the `ShippingRateGateway` port, using a spy to replace an internal method is a less clear choice.

## 17. Better Test: Keep the SUT Real, Mock the Gateway

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class ShippingCalculatorTest {
    @Test
    void appliesLoyaltyDiscountToGatewayPrice() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        when(gateway.baseRateCents("ZONE-1"))
            .thenReturn(10_000L);

        ShippingCalculator calculator =
            new ShippingCalculator(gateway);

        assertEquals(9_000L, calculator.quote("ZONE-1", true));
        verify(gateway).baseRateCents("ZONE-1");
    }

    @Test
    void invalidZoneDoesNotReachGateway() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        ShippingCalculator calculator =
            new ShippingCalculator(gateway);

        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.quote(" ", true)
        );
        verifyNoInteractions(gateway);
    }

    @Test
    void negativeRateIsRejected() {
        ShippingRateGateway gateway = mock(ShippingRateGateway.class);
        when(gateway.baseRateCents("ZONE-1"))
            .thenReturn(-1L);

        ShippingCalculator calculator =
            new ShippingCalculator(gateway);

        assertThrows(
            IllegalStateException.class,
            () -> calculator.quote("ZONE-1", false)
        );
    }
}
```

This test is better because:

1. **No SUT methods are stubbed**. `ShippingCalculator` is instantiated for real.
2. **The dependency port** `ShippingRateGateway` is controlled with Mockito.
3. Validation, gateway lookup logic, error checks, and discount calculation all run for real.
4. Outcomes and key interactions are verified without forcing the service to keep a `baseRateCents` wrapper method.
5. Restructuring internal methods does not break tests as long as the external contract remains intact.

**Remember:** test quality depends on **which constraints are placed**, not merely the presence or absence of the keyword `spy`.

## 18. The `when(spy.method())` Trap: Real Code Runs During Arrange

With a Mockito spy, the familiar stubbing syntax can **execute the real method before creating the stub**:

```java
ShippingCalculator calculator = spy(
    new ShippingCalculator(realGateway)
);

// May actually call realGateway DURING ARRANGE:
when(calculator.baseRateCents("ZONE-1"))
    .thenReturn(10_000L);
```

Because Java evaluates `calculator.baseRateCents("ZONE-1")` before calling `when(...)`, the spy can run the real implementation, triggering I/O or exceptions.

### Test Reproducing the Trap and Fixing It with `doReturn`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class SpyStubbingTimingTest {
    @Test
    void whenOnSpyExecutesRealMethodDuringArrange() {
        ShippingRateGateway dangerousGateway = zone -> {
            throw new IllegalStateException("External call forbidden");
        };
        ShippingCalculator calculator =
            spy(new ShippingCalculator(dangerousGateway));

        assertThrows(
            IllegalStateException.class,
            () -> when(calculator.baseRateCents("ZONE-1"))
                .thenReturn(10_000L)
        );
    }

    @Test
    void doReturnSkipsRealMethodDuringStubbing() {
        ShippingRateGateway dangerousGateway = zone -> {
            throw new IllegalStateException("External call forbidden");
        };
        ShippingCalculator calculator =
            spy(new ShippingCalculator(dangerousGateway));

        doReturn(10_000L)
            .when(calculator)
            .baseRateCents("ZONE-1");

        assertEquals(9_000L, calculator.quote("ZONE-1", true));
    }
}
```

`doReturn` solves **the timing problem of running real methods in Arrange**. Yet it **does not solve the design problem itself**: the test is still stubbing a method of the SUT instead of injecting a mocked gateway.

Use `doReturn` selectively when a spy is genuinely necessary; do not replace every `when(...)` with `doReturn(...)` just to avoid thinking about the right dependency.

## 19. `CALLS_REAL_METHODS`: Not a Fully Initialized Real Object

Another partial-mock style:

```java
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

ShippingCalculator calculator =
    mock(ShippingCalculator.class, CALLS_REAL_METHODS);
```

Without special constructor configuration, Mockito **ordinarily does not execute the class constructor** when creating a mock. Thus required object state may remain uninitialized. In `ShippingCalculator`, the `gateway` field must be assigned via constructor.

### A Test Illustrating the Risk

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.CALLS_REAL_METHODS;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;

class CallsRealMethodsWithoutConstructorTest {
    @Test
    void realMethodMayUseUninitializedField() {
        ShippingCalculator partial =
            mock(ShippingCalculator.class, CALLS_REAL_METHODS);

        // quote() calls real baseRateCents(),
        // yet the mock's gateway was never assigned by a constructor.
        assertThrows(
            NullPointerException.class,
            () -> partial.quote("ZONE-1", true)
        );
    }
}
```

This is an **anti-pattern diagnostic example**, not advice to make `NullPointerException` a test contract. If a test needs to call real methods on a stateful object, you should usually **construct the real object and mock dependencies**.

Mockito has settings that invoke constructors when creating mocks, or allow spying an already initialized object. However, the more flags you need to initialize a partial mock, the more you should ask whether a simple interface/constructor seam can be extracted instead.

### Do a Spy and the Original Object Share State?

Do not assume `spy(realObject)` is a live proxy that always delegates every call to **the exact `realObject` instance**. Mockito's spy creation semantics rely on **state copying**, so modifying the original object after creating the spy is not necessarily reflected in the spy.

For stateful tests, inspect **the object actually used by the SUT** and prefer clear fakes or real objects over relying on implicit state synchronization between a spy and its original.

## 20. `@Spy` and `@InjectMocks` Do Not Eliminate Design Smells

Mockito supports annotations:

```java
@Spy ShippingCalculator calculator;
@InjectMocks SomeService service;
```

Yet these two annotations **do not redesign dependencies**:

- `@Spy` creates/sets up a spy for a spyable object; unstubbed methods can run real code.
- `@InjectMocks` attempts to inject mocks/spies into the SUT per Mockito's injection rules; it does not create a Spring context or guarantee every dependency was properly declared/initialized.
- A `@Spy` field depending on complex state can be hard to wire cleanly.
- If a test uses `@InjectMocks` and still has to stub dozens of methods on **the SUT**, the root cause is usually unclear responsibility boundaries, not missing annotations.

With small constructors, the following code is usually easier to read:

```java
ShippingRateGateway gateway = mock(ShippingRateGateway.class);
ShippingCalculator calculator = new ShippingCalculator(gateway);
```

This makes **the real SUT** and **mocked dependency** explicit right in Arrange, without guessing how Mockito injects fields.

## 21. When Are Partial Mocks Acceptable?

There are practical situations:

- **Legacy code not yet refactorable**: a huge method mixing many behaviors, needing urgent coverage on one branch while planning a responsibility split.
- **Adapters/plugins with real default methods**: wanting to stub one expensive call while keeping a few real methods to test a specific contract.
- **Step-by-step migrations**: partial tests preserve temporary coverage while replacing call sites with ports incrementally.
- **Objects whose real behavior is the test target**: spies can observe outer interactions, provided call-through and state are well understood.

Using partial mocks can make sense **when immediate refactoring cost is too high**, though you should document clearly in the test:

1. Which method is stubbed and **why**.
2. Which real logic is still tested.
3. Which real side effects are avoided.
4. Which properties **remain unproven**.
5. Where a dependency seam can be extracted in a future improvement.

**Do not use partial mocks to turn every private/helper method into a hidden "dependency."** If a piece of logic needs replacing, an injected interface is usually more resilient.

## 22. When to Use a Fake Instead of Deep Stubs or Spies?

Sometimes a dependency has state and tests need to observe behavior across multiple calls. A small fake is clearer than a chain of stubs:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryPriceLookup implements PriceLookup {
    private record Key(String tenantId, String sku) {}

    private final Map<Key, Long> prices = new HashMap<>();

    void put(String tenantId, String sku, long cents) {
        prices.put(new Key(tenantId, sku), cents);
    }

    @Override
    public long priceCents(String tenantId, String sku) {
        return prices.getOrDefault(new Key(tenantId, sku), 0L);
    }
}
```

Test with the fake:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

class QuoteServiceWithFakeTest {
    @Test
    void changesOnlyWhenTenantPriceChanges() {
        InMemoryPriceLookup prices = new InMemoryPriceLookup();
        prices.put("T-7", "SKU-9", 4_000L);
        QuoteEvents events = mock(QuoteEvents.class);
        QuoteService service = new QuoteService(prices, events);

        Quote first = service.issue("T-7", "SKU-9", 2);
        assertEquals(8_000L, first.totalCents());

        prices.put("T-7", "SKU-9", 5_000L);
        Quote second = service.issue("T-7", "SKU-9", 2);
        assertEquals(10_000L, second.totalCents());

        verify(events).publish(first);
        verify(events).publish(second);
    }
}
```

The fake preserves state by tenant/SKU across two calls. However, it **does not simulate SQL, transactions, permissions, or networking**; it does not replace adapter/database integration tests.

**Choose test doubles by the observation needed:** mocks for a side-effecting call, fakes for changing state, adapter tests for SDK traversal, and real objects for pure logic.

## 23. Avoid Mocking Data Objects and Value Objects Unnecessarily

Another smell that often accompanies deep stubs is mocking **DTOs/records/value objects**. For example, instead of `new Quote(...)`, a test mocks `Quote` and stubs each accessor:

```java
Quote quote = mock(Quote.class);
// when(quote.sku()).thenReturn("SKU-9");
// when(quote.totalCents()).thenReturn(8_000L);
```

This is usually unnecessary overhead and may rely on MockMaker support for mocking `record`/final classes. `Quote` is a simple value with real `equals` and accessors. In this lesson's tests, the clearest form is:

```java
Quote expected = new Quote("T-7", "SKU-9", 2, 8_000L);
assertEquals(expected, actual);
```

Using real objects for data keeps tests reflecting **real business values**, lowers stub maintenance, and prevents assertions from passing just because a mock was told to return the right value.

## 24. Verification Should Focus on Boundaries, Not Every Helper

A test can over-verify:

```java
verify(vendor).tenant("T-7");
verify(tenant).product("SKU-9");
verify(product).priceCents();
verify(events).publish(expected);
verifyNoMoreInteractions(vendor, tenant, product, events);
```

This snippet is an **illustrative example** using mocks from the matching setup. If this is a **business logic test**, multi-level SDK verifications can force the test to FAIL when the adapter changes how it fetches prices while business logic stays right.

Questions to ask yourself:

- **Does the contract require** the right tenant/SKU, total, and one publish, or does it demand calling helpers in the current order?
- If the vendor SDK is replaced by a new API, which tests **should** change? Adapter tests, not all business tests.
- If the SUT adds a cache or metrics call, should the test fail because of `verifyNoMoreInteractions`?
- Are there enough assertions on **real outputs** and critical side-effect interactions?
- Are we checking too many details simply because mocks make them easy to check?

For a business event that must fire **exactly once**, you can verify count:

```java
verify(events, times(1)).publish(expected);
```

Yet `times(1)` only counts **invocations matching the argument**; if the contract forbids any extra event, check other interactions purposefully rather than assuming a single `times(1)` catches calls with different arguments.

### `ArgumentCaptor` When Payloads Need Individual Inspection

If the SUT builds a complex event with dynamic fields, `ArgumentCaptor` helps verify **the data actually sent out the port** without verifying every helper that built the object:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Then block in a test that called service.issue("T-7", "SKU-9", 2).
ArgumentCaptor<Quote> captor =
    ArgumentCaptor.forClass(Quote.class);
verify(events).publish(captor.capture());

Quote sent = captor.getValue();
assertEquals("T-7", sent.tenantId());
assertEquals("SKU-9", sent.sku());
assertEquals(8_000L, sent.totalCents());
```

Because `Quote` is a `record` with value-based `equals`, `verify(events).publish(expected)` is usually **simpler than a captor**. Use a captor only when it genuinely makes the contract easier to read.

## 25. Try Mutations to Assess Whether Tests Catch Real Bugs

**Mutation A — wrong tenant used:**

```diff
- long unitPrice = prices.priceCents(tenantId, sku);
+ long unitPrice = prices.priceCents("WRONG-TENANT", sku);
```

`QuoteServiceTest` in section 10 must FAIL because the stub for `"T-7"` no longer matches and/or `verify(prices).priceCents("T-7", "SKU-9")` fails. If you used `anyString()` for tenant and only checked total, the test risks missing this bug.

**Mutation B — drop total calculation rule:**

```diff
- long total = Math.multiplyExact(unitPrice, quantity);
+ long total = unitPrice + quantity;
```

The assertion `new Quote("T-7", "SKU-9", 2, 8_000L)` must FAIL. This is proof the test actually checks SUT logic.

**Mutation C — omit publish:**

```diff
- events.publish(quote);
  return quote;
```

The total assertion may still PASS, yet `verify(events).publish(expected)` must FAIL. That is why verifying important side effects remains necessary, even though we should not over-verify helpers.

**Mutation D — change SDK structure while keeping port contract:**

```diff
- return vendor.tenant(tenantId).product(sku).priceCents();
+ return vendor.lookupPrice(tenantId, sku);
```

This is a **refactoring illustration**: `lookupPrice` exists only if the new vendor API supports it. After the matching adapter change, `QuoteServiceTest` tests using `PriceLookup` **need zero edits**, while adapter tests are updated. A business test deep-stubbing the vendor chain directly would break because the old structure vanished.

**Mutation E — remove wrapper method in a SUT using a spy:**

```diff
- long base = baseRateCents(zone);
+ long base = gateway.baseRateCents(zone);
```

The shipping fee contract did not change, yet `ShippingCalculatorSpyTest` can FAIL because it stubbed a wrapper method that is no longer called. `ShippingCalculatorTest` using a mocked gateway still verifies the exact same contract.

After each mutation, **restore the correct code**. The goal is separating **business bugs that must be caught** from **valid refactors that should not break tests**.

## 26. Diagnostic Table for Deep Stubs and Partial Mocks

| Symptom | Hypothesis | Improvement |
|---|---|---|
| `when(a.b().c().d())` appears across tests | Business code depends deeply on SDK/object graph | Extract port/adapter or confine deep stubs to adapter tests |
| Many intermediate mocks just to fetch one price | Dependency boundary is too wide | `PriceLookup.priceCents(tenant, sku)` |
| Deep stub returns unexpected `0`/`null` | Unmatched stub or return type not mocked as assumed | Stub accurately; check default answer/MockMaker |
| Test PASSES when passing wrong tenant | Overly broad `anyString()` | Use concrete tenant/SKU and targeted assertions/verifications |
| `when(spy.method())` hits real network | Spy runs real method during Arrange | `doReturn(...).when(spy)` or better, mock dependency |
| Partial mock has uninitialized fields | `CALLS_REAL_METHODS` does not imply constructor ran | Create real object and inject mock ports |
| Spy test FAILS after renaming internal helper | Test coupled to SUT method | Verify behavior/output instead of stubbing helpers |
| `@InjectMocks` still does not isolate I/O | Dependency not yet extracted as a port | Extract adapter/factory; inspect constructor |
| `verifyNoMoreInteractions` FAILS after adding cache/metrics | Over-constrained implementation | Verify only contractual interactions |
| Complex unnecessary mock of `Quote` record | Data object mocked instead of using real values | Construct real records/DTOs |
| Test asserts only `mock.method() == stubbedValue` | SUT never runs | Call real SUT; check business logic |
| Adapter test PASSES while production API differs | Mocks do not check real protocol | Contract/integration test against real SDK/environment |

## 27. Measuring Test Quality by "Refactor Resilience"

A practical check is posing two scenarios:

| Production Change | What Should a Quality Test Do? |
|---|---|
| Break total math from multiplication to addition | **FAIL** |
| Omit publishing a required event | **FAIL** |
| Pass wrong tenant/SKU to price port | **FAIL** |
| Swap SDK class or change query chain inside adapter | Business unit test **stays PASSING** if port keeps contract |
| Rename an internal helper without changing output | Business unit test **stays PASSING** |
| Inline multiple helpers into one without changing behavior | Contract-based unit test **stays PASSING** |
| Adapter sends wrong real request to vendor | Adapter/contract test **FAILS** |
| Switch databases while keeping repository port semantics | Business unit test **stays PASSING**; update integration test |

Quality is not measured merely by **mock count**, **test line count**, or **coverage %**. A test with high coverage that only verifies implementation paths can be weak against business bugs and brittle during refactoring.

### A Useful Review Question

> "If I completely replace how this service executes internally while still returning the exact promised output and side effects, will this test stay PASSING?"

If the answer is "no, because I stubbed the service's private helpers and verified every method in the chain," revisit the mocking boundaries.

## 28. Review Checklist for Tests Using Deep Stubs or Partial Mocks

1. **Is the SUT a real object or mocked?** If the SUT is mocked, the test may miss testing necessary logic.
2. **Why is there a long chain?** Does it belong to an SDK adapter, or does a business service know too much?
3. **Is the deep stub at the right boundary?** If a small port can replace it, prefer the port.
4. **Are real data objects used?** Avoid mocking pure DTOs/records unnecessarily.
5. **Are matchers too broad?** Correct tenant/SKU/amounts must be protected when important.
6. **Are methods on the SUT itself stubbed via spy?** If so, why not mock a collaborator instead?
7. **Could `when(spy.method())` execute real code?** If yes, understand side effects or use `doReturn` purposefully.
8. **Does a partial mock have valid initialized state?** Watch out for `CALLS_REAL_METHODS`.
9. **Do tests cover success, validation, and error paths?** Do not verify only one stubbed happy path.
10. **Does `verify` protect contracts or lock internal details?** Avoid habitual `verifyNoMoreInteractions`.
11. **Does a valid refactor break tests?** Consider moving verifications to ports or outputs.
12. **Do mocks/fakes provide sufficient evidence?** Real adapters, HTTP, and databases need contract/integration tests when appropriate.
13. **Are fixtures independent?** Create fresh mocks/fakes per test; avoid leaked state and unused stubs in `@BeforeEach`.
14. **Is there a design improvement path?** If forced to use legacy partial mocks, document limits and the seam-extraction plan.

## 29. Knowledge Self-Check

**Question 1.** What problem does `RETURNS_DEEP_STUBS` solve?

**Answer:** It lets Mockito create nested mocks when intermediate calls return mockable types, enabling stubbing a chain such as `vendor.tenant(...).product(...).priceCents()` without creating each level's mock manually.

**Question 2.** Is a test using a deep stub and asserting the right business outcome worthless?

**Answer:** No. If the real SUT runs and assertions catch logic bugs, the test still has value. You should additionally evaluate coupling to the SDK chain and maintainability during refactors.

**Question 3.** Why does replacing a deep stub with three manual mocks not necessarily improve design?

**Answer:** It only makes setup explicit; the SUT still depends on the entire object graph. Extracting `PriceLookup` and `VendorPriceAdapter` is what actually removes SDK coupling from business logic.

**Question 4.** Should `verify(vendor.tenant(...).product(...)).priceCents()` always be added to business tests?

**Answer:** No. It couples to internal traversal paths. Only verify at that level if the call chain itself is the contract under test, such as in an adapter test.

**Question 5.** Why can `when(spy.baseRateCents("ZONE-1"))` call the real gateway?

**Answer:** Java evaluates the argument to `when` first; the spy can execute the real method during Arrange, and that method calls the gateway. `doReturn(...).when(spy)` avoids calling the real method while stubbing.

**Question 6.** Does `doReturn` fix the partial-mock design smell by itself?

**Answer:** No. It mainly prevents the real method from running during stubbing; the test may still be replacing internal methods of the SUT itself instead of a dependency.

**Question 7.** Does `mock(ShippingCalculator.class, CALLS_REAL_METHODS)` always construct a complete object like `new ShippingCalculator(gateway)`?

**Answer:** No. Constructors do not normally run without special configuration; required fields may remain uninitialized, causing real methods to throw exceptions.

**Question 8.** When is a stateful fake more appropriate than a deep stub?

**Answer:** When tests need to observe changing data across multiple calls, such as updating prices in `InMemoryPriceLookup`. Fakes should stay small and avoid trying to simulate an entire vendor SDK.

**Question 9.** Why can `anyString()` cause a test to miss a wrong-tenant bug?

**Answer:** Because the stub accepts invalid values. When the SUT passes `"WRONG-TENANT"`, it can still receive the same unit price and return a "right" total under weak assertions.

**Question 10.** What tests should prove an adapter uses the real SDK properly?

**Answer:** Adapter unit tests with mocks protect parameter mapping/call chains; when you must prove the real SDK/protocol and server work together, add contract/integration tests in an appropriate environment.

**Question 11.** If a refactor replaces a SUT wrapper method without changing output, yet a spy test FAILS, what does that reveal?

**Answer:** The test is likely coupled to a non-contractual internal method. Switch to testing the real SUT with mocked dependencies and asserting business outcomes.

**Question 12.** What is the ultimate goal of reducing deep stubs and partial mocks?

**Answer:** Not reaching "zero mocks," but **isolating the right dependencies, keeping tested logic running for real, and verifying only meaningful outputs/interactions** to catch bugs without creating brittle tests during refactoring.

### Key Takeaways

- **Deep stubs** simplify API chain setup, yet can couple business unit tests too deeply to SDK structures.
- **Partial mocks/spies** can replace part of the SUT's methods; if internal methods must be stubbed to run tests, consider extracting a dependency.
- **`when(spy.method())` can run real methods in Arrange**; `doReturn(...).when(spy)` avoids call-through during stubbing without fixing design on its own.
- **`CALLS_REAL_METHODS` does not guarantee initialized object state**; real objects with mocked dependencies are usually safer and clearer.
- **Port/adapter + constructor injection** keeps business tests focused on validation, calculations, and side effects; adapter tests own the vendor call chain.
- **Use fakes for state, mocks for interactions, real records/value objects for data**, and reserve deep stubs/partial mocks for concrete justified cases.
- Quality tests must **FAIL when business logic breaks and PASS on valid refactors**, not merely PASS because mocks returned requested values.
