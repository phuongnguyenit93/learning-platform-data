# RETURNS_DEEP_STUBS and the Risk of Coupling Tests to Call Chains

Mockito is commonly used to **replace an external dependency with a test double**. In simple form, you stub `when(repository.findById("C-42")).thenReturn(...)`, then call the **real service** and assert the result. However, some libraries have chained APIs:

```java
carrier.zones().forZone("HCM").quote(2).baseMinor();
```

To stub the final link, a test author might have to create mocks for `ZoneCatalog`, `ZoneRate`, and `CarrierQuote`, then wire each mock to the next. Mockito supports **`RETURNS_DEEP_STUBS`** to automatically create intermediate mocks, keeping the Arrange section short:

```java
CarrierSdk carrier = mock(CarrierSdk.class, RETURNS_DEEP_STUBS);
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

The trade-off: the test now **knows the entire internal call route** of the SDK. If production code switches from `zones().forZone(...).quote(...)` to a different API while still returning the accurate shipping price, the test can turn red solely because the method-call structure changed. Therefore, `RETURNS_DEEP_STUBS` is a **convenient tool to use sparingly**, not the default choice for every mock.

> Core rule: **deep stubbing reduces lines of mock setup, not the degree of coupling to the collaborator's structure**. In business unit tests, prefer real services, outer-boundary ports, and result assertions; use deep stubs only with a clear reason.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how `Answers.RETURNS_DEEP_STUBS` differs from an ordinary mock.
2. Create a deep-stub mock via `mock(Type.class, RETURNS_DEEP_STUBS)` or `@Mock(answer = Answers.RETURNS_DEEP_STUBS)`.
3. Stub the final call of a method chain and understand the behavior of intermediate mocks.
4. Understand the **intermediate mock reuse** mechanism when the same invocation matches and the effect of argument matchers.
5. Spot where deep stubs **cannot produce real business behavior**, such as `String`, `Optional`, `long` results, or unmockable types.
6. Verify only the necessary interaction point and avoid locking the entire method chain into the test.
7. Compare deep stubs with creating explicit intermediate mocks.
8. Recognize the **Law of Demeter** and "train wreck" design smells when a service knows too deeply about an SDK.
9. Refactor to **adapter + port + dependency injection** and use real data for DTOs/value objects.
10. Distinguish service unit tests from SDK adapter contract/integration tests.

## 2. The Initial Problem: Default Mocks Do Not Auto-Create Every Link

With an ordinary mock:

```java
CarrierSdk carrier = mock(CarrierSdk.class);

// zones() is unstubbed, usually returns null under RETURNS_DEFAULTS.
ZoneCatalog catalog = carrier.zones();
```

If you continue calling:

```java
carrier.zones().forZone("HCM").quote(2).baseMinor();
```

then `carrier.zones()` may return `null` and the code throws `NullPointerException` **before** reaching `baseMinor()`.

This is not a Mockito bug. Default mocks use **`RETURNS_DEFAULTS`**, returning default responses for unstubbed methods (such as `0` for integers, `false` for booleans, `null` for many references, or some empty containers depending on return type/version).

To continue calling multiple methods on a regular mock, you must configure **each returned object**.

## 3. Sample API: A Four-Layer Quoting SDK

Suppose a shipping carrier provides these interfaces:

```java
interface CarrierSdk {
    ZoneCatalog zones();
}

interface ZoneCatalog {
    ZoneRate forZone(String zone);
}

interface ZoneRate {
    CarrierQuote quote(int packages);
}

interface CarrierQuote {
    String currency();
    long baseMinor();
}
```

A client using the SDK:

```java
CarrierQuote quote = carrier.zones()
        .forZone("HCM")
        .quote(2);
long amount = quote.baseMinor();
String currency = quote.currency();
```

For an application using Vietnamese Dong, `baseMinor()` in the example represents the **amount in VND**. In multi-currency products, **do not** assume every currency has the same number of decimal places; clear currency data boundaries are required.

### Dependency Chain Diagram

```mermaid
flowchart LR
    S["DeliveryFeeService"] --> A["CarrierSdk"]
    A --> B["ZoneCatalog"]
    B --> C["ZoneRate"]
    C --> D["CarrierQuote"]
    D --> E["currency / baseMinor"]
```

This path may accurately mirror the external SDK, but the business service **does not necessarily need to know all four layers**. That is an architectural choice, not just a Mockito syntax issue.

## 4. Approach 1 — Building Explicit Mocks Layer by Layer

Without deep stubs, a test can be written as:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

CarrierSdk carrier = mock(CarrierSdk.class);
ZoneCatalog zones = mock(ZoneCatalog.class);
ZoneRate zoneRate = mock(ZoneRate.class);
CarrierQuote quote = mock(CarrierQuote.class);

when(carrier.zones()).thenReturn(zones);
when(zones.forZone("HCM")).thenReturn(zoneRate);
when(zoneRate.quote(2)).thenReturn(quote);
when(quote.currency()).thenReturn("VND");
when(quote.baseMinor()).thenReturn(20_000L);
```

**Pros:** every collaborator is visible directly. If you want to swap one link, inspect an individual mock, or verify a specific call, you know which object is used.

**Cons:** many lines of Arrange, many mocks, and coupling to the `zones → forZone → quote` chain.

This is where `RETURNS_DEEP_STUBS` can reduce boilerplate. Keep in mind, though, that **both the explicit approach and deep stubs know the SDK chain structure**; the second merely hides some of the mock wiring.

## 5. Approach 2 — Creating a Mock with RETURNS_DEEP_STUBS

`RETURNS_DEEP_STUBS` belongs to the `org.mockito.Answers` enum. It can be statically imported:

```java
import static org.mockito.Answers.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

CarrierSdk carrier =
        mock(CarrierSdk.class, RETURNS_DEEP_STUBS);

when(carrier.zones().forZone("HCM").quote(2).currency())
        .thenReturn("VND");
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

When evaluating the expression inside `when(...)`:

1. `carrier.zones()` is called on the deep-stub mock.
2. If the return type is mockable, Mockito provides a `ZoneCatalog` mock.
3. `forZone("HCM")` provides a `ZoneRate` mock for matching invocations.
4. `quote(2)` provides a `CarrierQuote` mock for matching invocations.
5. `currency()`/`baseMinor()` are the terminal methods; concrete values are stubbed via `thenReturn(...)`.

This makes the setup look like calling a real object, yet **the intermediate links are just mocks**, not real SDK data being queried.

### `@Mock` Form on JUnit Jupiter

```java
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.junit.jupiter.api.extension.ExtendWith;

@ExtendWith(MockitoExtension.class)
class CarrierDeepStubTest {
    @Mock(answer = Answers.RETURNS_DEEP_STUBS)
    CarrierSdk carrier;
}
```

**Note:** `@Mock(answer = ...)` is a Mockito annotation and does not automatically replace a Spring bean. For plain unit tests, instantiate the real service and inject this mock field via the constructor.

## 6. Business Service Using the SDK Chain Directly

To see why deep stubs are both convenient and brittle, let us write a service responsible for adding a handling surcharge based on package count.

```java
record DeliveryFee(
        String zone,
        int packages,
        long totalVnd) {
}

final class LegacyDeliveryFeeService {
    private final CarrierSdk carrier;

    LegacyDeliveryFeeService(CarrierSdk carrier) {
        this.carrier = java.util.Objects.requireNonNull(carrier);
    }

    DeliveryFee calculate(String zone, int packages) {
        if (zone == null || zone.isBlank() || packages <= 0) {
            throw new IllegalArgumentException(
                    "Invalid fee calculation request");
        }

        CarrierQuote quote =
                carrier.zones().forZone(zone).quote(packages);

        if (quote == null || !"VND".equals(quote.currency())) {
            throw new IllegalStateException(
                    "Quote is not in VND");
        }

        long base = quote.baseMinor();
        if (base < 0) {
            throw new IllegalStateException(
                    "Invalid base rate");
        }

        long handling =
                Math.multiplyExact(1_000L, packages);
        long total = Math.addExact(base, handling);

        return new DeliveryFee(zone, packages, total);
    }
}
```

**Contract of the illustrative service:**

- Reject blank zones or non-positive package counts **before calling the carrier**.
- Require a VND quote and a non-negative base rate.
- Total fee = carrier rate + 1,000 VND × packages; use overflow-checked arithmetic.
- Return a real `DeliveryFee`; no need to mock this record.

`LegacyDeliveryFeeService` is called "legacy" because it directly knows the SDK method chain, **not** because the calculation is wrong.

## 7. JUnit 5 + Mockito: Success Scenario with Deep Stubs

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Answers;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class LegacyDeliveryFeeDeepStubTest {

    @Mock(answer = Answers.RETURNS_DEEP_STUBS)
    CarrierSdk carrier;

    @Test
    void baoGiaThanhCongTinhThemPhiXuLy() {
        when(carrier.zones().forZone("HCM").quote(2).currency())
                .thenReturn("VND");
        when(carrier.zones().forZone("HCM").quote(2).baseMinor())
                .thenReturn(20_000L);

        LegacyDeliveryFeeService service =
                new LegacyDeliveryFeeService(carrier);

        DeliveryFee actual = service.calculate("HCM", 2);

        assertEquals(
                new DeliveryFee("HCM", 2, 22_000L),
                actual);

        // Only illustrating verifying the final call of a chain:
        verify(carrier.zones().forZone("HCM").quote(2))
                .baseMinor();
    }
}
```

The result is **22,000 VND**: base 20,000 + handling 2 × 1,000.

Note the sequence of operations:

1. Both stubbings for `currency()` and `baseMinor()` use the **same chain with identical arguments**.
2. The real service invokes that chain to obtain the quote.
3. Mockito uses the intermediate mocks attached to matching invocations, so both stubbings apply on the same branch.
4. `assertEquals(...)` tests the service's real calculation.
5. `verify(...)` at the end is a technical example; in normal business tests, **asserting results and verifying requests at a high-level port** is more stable.

**Limitation:** the test above **does not** prove the real carrier SDK looks up zones, computes rate tables, or returns the right currency unit. All methods are simulated.

## 8. Deep Stubs Reuse Intermediate Mocks When Invocations Match

A common misconception is that every call to `carrier.zones()` makes Mockito create **a brand new mock**. With `RETURNS_DEEP_STUBS`, calls treated as the **same invocation** can return the attached intermediate mock so chained stubbings work consistently.

```java
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.mockito.Answers.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;

CarrierSdk carrier =
        mock(CarrierSdk.class, RETURNS_DEEP_STUBS);

ZoneCatalog firstCatalog = carrier.zones();
ZoneCatalog secondCatalog = carrier.zones();

assertSame(firstCatalog, secondCatalog);

ZoneRate hcm1 = carrier.zones().forZone("HCM");
ZoneRate hcm2 = carrier.zones().forZone("HCM");
ZoneRate hanoi = carrier.zones().forZone("HN");

assertSame(hcm1, hcm2);
assertNotSame(hcm1, hanoi);
```

Here `ZoneRate` is a mockable type, and `forZone("HCM")` differs from `forZone("HN")` by argument, so separate branches can be created. This explains why stubbing for "HCM" **does not automatically apply** to "HN".

### But Matchers Can Broaden the Matching Scope

```java
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.anyInt;

when(carrier.zones()
        .forZone(anyString())
        .quote(anyInt())
        .baseMinor()).thenReturn(10_000L);
```

Stubbing like this can apply to **multiple calls accepted by the matchers**. Think carefully if the test needs to catch the SUT sending the wrong zone/package count. Broad matchers can make a test pass even when the request sent to the SDK is wrong.

Do not infer that every use of matchers yields the exact same intermediate mock instance; reuse mechanics depend on actual invocations/stubbings. For business tests, check the **actual arguments passed out** rather than relying on deep-stub mock identity.

## 9. How Deep Stubbing Can Mask Parameter Bugs

Suppose the SUT is expected to call `forZone("HCM").quote(2)` but has a bug calling:

```java
carrier.zones().forZone("HN").quote(2);
```

If the test only uses:

```java
when(carrier.zones()
        .forZone(anyString())
        .quote(anyInt())
        .baseMinor()).thenReturn(20_000L);
```

then the same response can apply to the wrong zone as well.

A more intentional approach:

```java
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

and test:

```java
assertEquals(
        new DeliveryFee("HCM", 2, 22_000L),
        service.calculate("HCM", 2));
```

If currency is also needed, stub `currency()` accordingly. For pure logic tests, **passing specific requests + asserting specific outputs** is better than overly broad stubbing.

Still, this approach locks the test to the SDK method chain. Section 16 onward shows how to protect important inputs **without knowing `zones().forZone().quote()`** in the service test.

## 10. Testing Invalid Data and Exception Branches with Deep Stubs

A deep-stub mock is still a mock. We can use it to test validation **without touching the dependency** when inputs are invalid:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void zoneRongBiTuChoiTruocKhiGoiCarrier() {
    LegacyDeliveryFeeService service =
            new LegacyDeliveryFeeService(carrier);

    assertThrows(IllegalArgumentException.class,
            () -> service.calculate(" ", 2));

    verifyNoInteractions(carrier);
}
```

This `@Test` snippet sits inside the test class with the `carrier` field from Section 7. Because there is no stubbing in `@BeforeEach`, the invalid-input test creates no unnecessary stubbing.

### When Currency Is Unsupported

```java
@Test
void currencyKhacVndBiTuChoi() {
    when(carrier.zones().forZone("HCM").quote(2).currency())
            .thenReturn("USD");

    LegacyDeliveryFeeService service =
            new LegacyDeliveryFeeService(carrier);

    assertThrows(IllegalStateException.class,
            () -> service.calculate("HCM", 2));
}
```

Do not stub `baseMinor()` in this test: the service rejects right after reading the currency. Do not place all stubbing in `@BeforeEach` and force unused stubs onto branches that do not use them.

### When Base Rate Is Negative

```java
@Test
void baseAmBiTuChoi() {
    when(carrier.zones().forZone("HCM").quote(2).currency())
            .thenReturn("VND");
    when(carrier.zones().forZone("HCM").quote(2).baseMinor())
            .thenReturn(-1L);

    LegacyDeliveryFeeService service =
            new LegacyDeliveryFeeService(carrier);

    assertThrows(IllegalStateException.class,
            () -> service.calculate("HCM", 2));
}
```

Here we still **run the real service** and verify business validation branches; deep stubbing merely replaces the data source.

## 11. Key Insight: Deep Stubs Do Not Auto-Generate Valid Business Values

`RETURNS_DEEP_STUBS` only creates mocks **when needed and when the return type can be mocked**. It does not know what valid shipping amounts are or which currencies are accepted.

If left unstubbed:

```java
long base =
        carrier.zones().forZone("HCM").quote(2).baseMinor();
```

`base` is usually **`0L`**, because `baseMinor()` returns a primitive `long`. That is **not** a real quote.

Similarly, if left unstubbed:

```java
String currency =
        carrier.zones().forZone("HCM").quote(2).currency();
```

`currency` is usually **`null`**. Mockito does not invent a business-appropriate `"VND"` string.

A test that only checks:

```java
assertTrue(service.calculate("HCM", 2).totalVnd() > 0);
```

can **pass falsely** if the test accidentally stubs only currency while `baseMinor()` is `0L`, because the handling fee already makes the total positive. That is a false positive from a weak assertion, **not** a sign that deep stubs produced a valid rate.

**How to prevent it:** stub the exact business data needed and assert **specific output values**, not just `!= null` or `> 0`.

## 12. Chains Returning Optional, String, and Unsuitable Types

Deep stubbing **does not mean** every method of every return type can run automatically:

```java
// Suppose there is an optionalQuote() method returning Optional<CarrierQuote>.
// Do not assume the chain below contains an object:
client.optionalQuote().orElseThrow().baseMinor();
```

If `optionalQuote()` is unstubbed, the mock maker/default answer may return `Optional.empty()` for this return type; `orElseThrow()` will throw an exception before reaching `baseMinor()`. Create an **`Optional` containing real data or an intentional mock**:

```java
CarrierQuote quote = mock(CarrierQuote.class);
when(quote.baseMinor()).thenReturn(20_000L);
when(client.optionalQuote())
        .thenReturn(java.util.Optional.of(quote));
```

`client` is a separate hypothetical interface having `optionalQuote()` returning `Optional<CarrierQuote>`; this is a **wrapper illustration snippet**, not part of `CarrierSdk` in Section 3.

Likewise, `String`, primitive, enum, and business-meaningful value object results **should not** be treated as endless links of deep stubs. For certain final types, mockability also depends on the mock maker and environment; do not design tests assuming Mockito will successfully mock every object.

**Rule:** deep stubs help traverse **mockable return types**, not generate a domain-valid production data graph.

## 13. Deep Stubs and Generic Return Types

Java has *type erasure*. Mockito can use available generic information when creating deep stubs for a method chain, but limits remain with raw types, wildcards, or unmockable types.

Example:

```java
interface ResultPort<T> {
    T value();
}

interface InvoiceViewPort {
    String invoiceNumber();
}

interface InvoiceApi {
    ResultPort<InvoiceViewPort> invoice();
}
```

With an explicit generic type:

```java
InvoiceApi api = mock(InvoiceApi.class, RETURNS_DEEP_STUBS);

when(api.invoice().value().invoiceNumber())
        .thenReturn("INV-42");

assertEquals("INV-42",
        api.invoice().value().invoiceNumber());
```

Mockito can leverage the `ResultPort<InvoiceViewPort>` signature to create an `InvoiceViewPort` mock at the `value()` link.

However, if the API uses raw type `ResultPort`, the compiler may only know `value()` returns `Object`; `api.invoice().value().invoiceNumber()` will **fail to compile** if the static type of `value()` is `Object`. Deep stubs do not bypass Java's type system.

**Note on test goal:** this example only illustrates Mockito handling generics. In business unit tests, a real `InvoiceView` record is usually easier to understand than a mock chain retrieving an invoice number.

## 14. Verifying on a Chain: Check Only Meaningful Points

Mockito supports verifying the final call on the deep-stub mock returned from a chain:

```java
CarrierQuote quote =
        carrier.zones().forZone("HCM").quote(2);

verify(quote).baseMinor();
```

or:

```java
verify(carrier.zones().forZone("HCM").quote(2))
        .baseMinor();
```

Both approaches illustrate checking `baseMinor()` **on the returned `CarrierQuote` mock**. The service must run in the Act step before verifying; if the test has not called the service, verification will lack the required interaction.

### Why Not Verify Every Link as a Contract?

Suppose you verify:

```java
verify(carrier).zones();
verify(carrier.zones()).forZone("HCM");
verify(carrier.zones().forZone("HCM")).quote(2);
verify(carrier.zones().forZone("HCM").quote(2))
        .baseMinor();
```

These lines **should not be treated as a template**. Setting up stubbing and accessing intermediate mocks also trigger calls along the chain; verifying across multiple levels easily runs into confusing interaction counts while locking the test to detailed SDK structure. Deep stubbing is primarily designed to **stub chains** and optionally verify **the final call on the corresponding mock**, not to map out every internal method.

For service tests, it is usually better to:

- Assert the final `DeliveryFee`.
- If the request needs guarding, verify `CarrierRatePort.rate("HCM", 2)` after refactoring.
- Only verify deep SDK methods in an **adapter test**, where the mapping chain itself is the responsibility under test.

## 15. Main Risk: Tests Depend on the Call Chain Instead of the Contract

Suppose a new version of the SDK adds a `pricing()` method:

```java
// Old SDK
carrier.zones().forZone("HCM").quote(2).baseMinor();

// New SDK (hypothetical)
carrier.pricing().estimate("HCM", 2).baseMinor();
```

If the business outcome is still a base price of 20,000 VND, the `DeliveryFeeService` test **should not fail solely because the adapter calls the SDK differently**.

Yet when the service test stubs:

```java
when(carrier.zones().forZone("HCM").quote(2).baseMinor())
        .thenReturn(20_000L);
```

it becomes directly dependent on the old call path. After refactoring, the stubbing no longer matches (or the source fails to compile if the API is removed), and the test turns red even though the handling-fee addition algorithm is still right.

**This is the risk of tests breaking easily during refactoring**: the test describes **how the service reaches inside the SDK**, rather than describing **the contract inputs/outputs the service needs**.

### Connection to the Law of Demeter

A business method like `calculate(...)` having to know `carrier.zones().forZone().quote()` is a sign that it **talks to objects of objects of objects**. Not every chain is bad—purpose-built fluent APIs can be sensible—but deep coupling to a collaborator's structure typically makes code hard to switch SDKs and hard to test.

## 16. Refactor: Replace the SDK Chain with a Business Port

An outer-boundary interface can hide the SDK's internal structure:

```java
record BaseRate(long amountMinor, String currency) {
}

interface CarrierRatePort {
    BaseRate rateFor(String zone, int packages);
}
```

New business service:

```java
import java.util.Objects;

final class DeliveryFeeService {
    private final CarrierRatePort rates;

    DeliveryFeeService(CarrierRatePort rates) {
        this.rates = Objects.requireNonNull(rates);
    }

    DeliveryFee calculate(String zone, int packages) {
        if (zone == null || zone.isBlank() || packages <= 0) {
            throw new IllegalArgumentException(
                    "Invalid fee calculation request");
        }

        BaseRate rate = rates.rateFor(zone, packages);
        if (rate == null || !"VND".equals(rate.currency())) {
            throw new IllegalStateException(
                    "Quote is not in VND");
        }
        if (rate.amountMinor() < 0) {
            throw new IllegalStateException(
                    "Invalid base rate");
        }

        long handling = Math.multiplyExact(1_000L, packages);
        long total = Math.addExact(
                rate.amountMinor(), handling);

        return new DeliveryFee(zone, packages, total);
    }
}
```

The service only knows **"get base rate by zone and package count"**. It does not need to know `zones()`, `forZone()`, or `quote()`.

### The Right Boundary for Using Mockito

`CarrierRatePort` is an easy-to-mock dependency:

```java
CarrierRatePort rates = mock(CarrierRatePort.class);
when(rates.rateFor("HCM", 2))
        .thenReturn(new BaseRate(20_000L, "VND"));

DeliveryFeeService service = new DeliveryFeeService(rates);

assertEquals(
        new DeliveryFee("HCM", 2, 22_000L),
        service.calculate("HCM", 2));

verify(rates).rateFor("HCM", 2);
```

No deep stubs needed, no `ZoneCatalog` or `CarrierQuote` mocks needed. `BaseRate` and `DeliveryFee` are real data: the test reads the business meaning immediately.

## 17. JUnit Jupiter + MockitoExtension for the Refactored Service

Here is a concise test suite protecting the critical branches:

```java
import org.junit.jupiter.api.BeforeEach;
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
class DeliveryFeeServiceTest {
    @Mock CarrierRatePort rates;
    DeliveryFeeService service;

    @BeforeEach
    void setUp() {
        service = new DeliveryFeeService(rates);
    }

    @Test
    void tinhDungPhiVanChuyen() {
        when(rates.rateFor("HCM", 2))
                .thenReturn(new BaseRate(20_000L, "VND"));

        DeliveryFee actual = service.calculate("HCM", 2);

        assertEquals(
                new DeliveryFee("HCM", 2, 22_000L),
                actual);
        verify(rates).rateFor("HCM", 2);
    }

    @Test
    void inputSaiKhongTraCuuCarrier() {
        assertThrows(IllegalArgumentException.class,
                () -> service.calculate("", 2));

        verifyNoInteractions(rates);
    }

    @Test
    void currencySaiThiBiTuChoi() {
        when(rates.rateFor("HCM", 2))
                .thenReturn(new BaseRate(20_000L, "USD"));

        assertThrows(IllegalStateException.class,
                () -> service.calculate("HCM", 2));
    }

    @Test
    void giaAmThiBiTuChoi() {
        when(rates.rateFor("HCM", 2))
                .thenReturn(new BaseRate(-1L, "VND"));

        assertThrows(IllegalStateException.class,
                () -> service.calculate("HCM", 2));
    }

    @Test
    void ratePortTraNullThiFailFast() {
        when(rates.rateFor("HCM", 2)).thenReturn(null);

        assertThrows(IllegalStateException.class,
                () -> service.calculate("HCM", 2));
    }
}
```

This test suite verifies **business behavior** without needing the SDK method chain. If an SDK version renames `forZone` or adds an object level, only the adapter may need updating; the `DeliveryFeeService` unit tests have a good chance of staying untouched.

**Key point:** Mockito is still used to simulate the outer boundary, but the test mocks **a first-level collaborator** and uses **real records** for data.

## 18. Adapter: Where the SDK Chain Belongs

The production adapter wraps the API call chain:

```java
import java.util.Objects;

final class CarrierSdkRateAdapter implements CarrierRatePort {
    private final CarrierSdk carrier;

    CarrierSdkRateAdapter(CarrierSdk carrier) {
        this.carrier = Objects.requireNonNull(carrier);
    }

    @Override
    public BaseRate rateFor(String zone, int packages) {
        CarrierQuote quote = carrier.zones()
                .forZone(zone)
                .quote(packages);

        if (quote == null) {
            throw new IllegalStateException(
                    "SDK did not return a quote");
        }
        return new BaseRate(
                quote.baseMinor(), quote.currency());
    }
}
```

**Why is the adapter allowed to know the SDK chain?** Because its job is precisely to **translate the SDK API into `CarrierRatePort`**. If the provider changes methods, the adapter is the class that needs to change.

Do not interpret this refactor as requiring four intermediate mocks in every adapter test. You can use an HTTP stub, a fake SDK client, or an integration test against a sandbox to verify real communication. What matters is **not letting business service tests couple tightly to the SDK chain**.

### Dedicated Unit Test for the Adapter

For the adapter, verifying accurate mapping of the API chain is **the adapter's own contract**. Here, explicit intermediate mocks can be preferable to deep stubs:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class CarrierSdkRateAdapterTest {
    @Test
    void docBaoGiaTuChuoiSdk() {
        CarrierSdk carrier = mock(CarrierSdk.class);
        ZoneCatalog zones = mock(ZoneCatalog.class);
        ZoneRate zoneRate = mock(ZoneRate.class);
        CarrierQuote quote = mock(CarrierQuote.class);

        when(carrier.zones()).thenReturn(zones);
        when(zones.forZone("HCM")).thenReturn(zoneRate);
        when(zoneRate.quote(2)).thenReturn(quote);
        when(quote.currency()).thenReturn("VND");
        when(quote.baseMinor()).thenReturn(20_000L);

        CarrierRatePort adapter =
                new CarrierSdkRateAdapter(carrier);

        assertEquals(
                new BaseRate(20_000L, "VND"),
                adapter.rateFor("HCM", 2));

        verify(zones).forZone("HCM");
        verify(zoneRate).quote(2);
    }
}
```

The adapter test **may have to change** when the SDK changes. That is appropriate: the adapter itself owns calling the SDK.

However, this test also does not verify serialization, authentication, timeouts, or real PSP/carrier pricing. Infrastructure-dependent behaviors require **contract/integration tests** with the real API or a controlled simulated environment.

## 19. When Can Deep Stubs Be a Pragmatic Choice?

You do not always have permission to modify production code. There are situations such as:

- A third-party SDK has a deeply fluent API and its signature cannot be changed.
- **Characterization** tests for legacy code are needed quickly before a refactor.
- Adapter tests whose **responsibility** is traversing that SDK chain.
- The chain is very stable with few links, and deep stubs make the fixture clearer than building many mocks.
- A test checking a specific client operation where **the call chain itself is the adapter's contract**.

When using it, set boundaries:

1. Use intentionally in **adapter tests** or legacy tests, without spreading deeply into all business tests.
2. Keep chains short and readable; extract intermediate variables if horizontal scrolling is needed repeatedly.
3. Stub **sufficient specific business values**; do not rely on `0`/`null` defaults.
4. Assert outputs/exceptions first, and verify only meaningful points.
5. Do not treat `RETURNS_DEEP_STUBS` as a fix for a design with too many hidden dependencies.
6. Treat it as a transitional step when planning to extract an adapter/port.

**Balance:** deep stubs can be a pragmatic option when you do not own the SDK or need to stabilize early tests. It becomes a problem when test authors **no longer distinguish service unit tests from SDK mapping tests**.

## 20. Comparing Three Strategies for Mocking the Same API

| Criterion | Layer-by-layer mocks | `RETURNS_DEEP_STUBS` | First-level adapter + port |
| --- | --- | --- | --- |
| Explicitly constructed mocks | Many | Few | Usually one mock |
| SDK links the service test must know | Many | **Still many** | **None** |
| Separate stubbing per layer | Explicit | Automatic | Not needed |
| Protects SDK API mapping | Yes, at mock level | Yes, at mock level | In dedicated adapter test |
| Protects business logic | Yes, but complex fixture | Yes, but high coupling | Usually **clearest** |
| Ease of swapping SDK while keeping service tests | Low | Low | High if port contract holds |
| Risk of hidden default values | Yes | **Easier to mask** | Reduced when using real records |
| Fits uneditable legacy code | Yes | **Pragmatic for long chains** | Needs refactoring |
| Long-term maintainability | Context-dependent | Use with caution | Usually better |

**What to notice:** even though deep stubbing reduces boilerplate, it **does not change architectural boundaries**. A deep API is still a deep API.

## 21. RETURNS_DEEP_STUBS and Other Answers

Mockito has several default answers, each solving a different problem:

| Default answer | Core idea | Do not confuse with |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Default values for unstubbed calls | Navigating multi-level object chains |
| `RETURNS_DEEP_STUBS` | Creates intermediate mocks when return types are mockable, allowing chain stubbing | Building real business data or understanding the SDK automatically |
| `CALLS_REAL_METHODS` | Runs real implementations by default where possible | Deep stubs; can hit side effects/uninitialized state |
| `RETURNS_SELF` | Returns the mock itself when the return type fits, handy for certain builder APIs | A new mock per API level |
| `RETURNS_SMART_NULLS` | Provides better error-hinting responses on certain reference types | Deep stubs or non-null domain data |

### Fluent Builders May Not Need Deep Stubs

Suppose:

```java
interface RequestBuilder {
    RequestBuilder withZone(String zone);
    RequestBuilder withPackages(int packages);
    String build();
}
```

With a builder returning the **same interface type**, `RETURNS_SELF` can be an appropriate choice to keep the call chain on **one mock**:

```java
import static org.mockito.Answers.RETURNS_SELF;

RequestBuilder builder =
        mock(RequestBuilder.class, RETURNS_SELF);
when(builder.build()).thenReturn("ready");

assertEquals("ready",
        builder.withZone("HCM").withPackages(2).build());
```

`RETURNS_SELF` does not create distinct `ZoneCatalog` or `ZoneRate` objects. It only fits if the return type is compatible with the mock in use. Whether `RETURNS_SELF` or deep stubs is right depends on **API semantics**, not how long the chain looks.

## 22. Signs a Test Depends Too Heavily on Implementation

A deep-stub test deserves a second look if:

- One SDK method rename turns **dozens of service tests** red.
- The test must stub `client.a().b().c().d().e().value()` just to test a business addition.
- Many tests repeat the same chain in `@BeforeEach` even though each test only uses one branch.
- Numerous `verify(...)` calls check the entire path with no assertion on the final result.
- Many `any()` matchers make the test ignore business-meaningful arguments.
- Returned DTOs are mocked completely instead of constructing real records/value objects.
- When the test fails, the maintainer must understand intermediate-mock caching and identity rather than looking at the contract.
- A harmless SDK adapter refactor forces updates across many business-logic tests.

### Do Not Make "How Many Mocks" the Sole Goal

A test with two mocks that clearly verifies real logic is **better than** a test with one deep mock and 12 chained calls. Coupling should be measured by:

1. How many implementation details outside the contract does the test know?
2. Which **business bug** will make the test fail?
3. Does the test stay green when implementation changes while behavior remains the same?
4. Are external side effects isolated at the right boundary?

This is a more substantive way to evaluate tests than counting `when(...)` lines.

## 23. STRICT_STUBS and Deep Stubs Configuration

`MockitoExtension` normally uses `Strictness.STRICT_STUBS`. This also affects deep stubs.

An example not to put in `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    when(carrier.zones().forZone("HCM").quote(2).currency())
            .thenReturn("VND");
    when(carrier.zones().forZone("HCM").quote(2).baseMinor())
            .thenReturn(20_000L);
}
```

A test that only calls `service.calculate("", 2)` is stopped at validation **before calling the SDK**; the two stubbings above are unused, which can cause `UnnecessaryStubbingException`.

**Better approach:** only instantiate the SUT in `@BeforeEach` (if needed), and place chain stubbing in the specific test that uses it. This reduces coupling between tests and lets strict stubbing catch redundant fixtures.

If Mockito reports `PotentialStubbingProblem` or unexpected default values:

1. Check **arguments at every link**.
2. Check whether stubbings actually apply to the **same intermediate mock**.
3. Check whether the terminal return type can be mocked/stubbed.
4. Avoid turning every literal into `anyString()`/`anyInt()` just to make the test green.

`lenient()` is an intentional exception for a stubbing that truly must be shared, not a switch to silence warnings across the whole class because of unused deep stubs.

## 24. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `NullPointerException` at `carrier.zones().forZone(...)` | Ordinary mock returns `null` at unstubbed link | Stub intermediate links explicitly, or consider deep stubs in the right place |
| Deep stub still returns `null` at final method | Final `String`/reference is unstubbed; has unsuitable type | Stub business value explicitly or use a real DTO |
| Base amount unexpectedly `0` | Unstubbed primitive method | Assert exact values; avoid relying on defaults |
| Chain stubbing fails to match when zone changes | Each invocation with different arguments takes a different branch | Inspect actual arguments, fix bug, or design proper matchers |
| Test passes even with wrong zone | Overly broad `anyString()` | Verify port-level inputs or use important literals |
| `UnnecessaryStubbingException` | Setting up shared chains in `@BeforeEach` | Stub per test |
| `WrongTypeOfReturnValue` or type error | Returning wrong type from `thenReturn(...)`, raw/generic API | Check return type signature and data type |
| Cannot mock type | Return type/setting/mock maker unsupported in environment | Use real value object or adapter; investigate root cause |
| Test turns red when SDK adds a new method | Service test locks the entire SDK chain | Extract `CarrierRatePort`/adapter |
| Confusing intermediate call counts on verify | Chain evaluated during stubbing/verification | Verify meaningful final call or first-level port |
| Stubbing `Optional` as a deep object | Wrapper usually lacks real data to navigate | Stub `Optional.of(value)`/`Optional.empty()` explicitly |
| Test only has `verify`, no total assertion | Calculation business logic unprotected | Assert specific `DeliveryFee` |
| Test has many mocks even with deep stubs | API structure too deep or too many collaborators | Review service boundary and dependency injection |
| Unexpected behavior combining deep stub with spy / CALLS_REAL_METHODS | Mixing multiple execution strategies on one object | Pick mock/spy by purpose; reduce complex config |

**When debugging:** check whether the test is missing **a business value**, stubbing **the wrong invocation branch**, or checking **too many SDK details**. Those three root causes need different fixes.

## 25. Practice Exercise: Product Lookup System

Suppose an e-commerce SDK has this API:

```java
interface CatalogSdk {
    ProductQuery products();
}

interface ProductQuery {
    ProductSelection bySku(String sku);
}

interface ProductSelection {
    ProductDetails details();
}

interface ProductDetails {
    String title();
    long priceVnd();
}
```

Legacy service uses:

```java
record ProductCard(String sku, String title, long priceVnd) {}

final class LegacyProductCardService {
    private final CatalogSdk catalog;

    LegacyProductCardService(CatalogSdk catalog) {
        this.catalog = catalog;
    }

    ProductCard get(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        ProductDetails d =
                catalog.products().bySku(sku).details();
        if (d == null || d.title() == null
                || d.title().isBlank() || d.priceVnd() < 0) {
            throw new IllegalStateException("Invalid product data");
        }
        return new ProductCard(sku, d.title(), d.priceVnd());
    }
}
```

### Part A — Layer-by-Layer Mocking

1. Create four mocks: `CatalogSdk`, `ProductQuery`, `ProductSelection`, `ProductDetails`.
2. Wire the three intermediate calls with `thenReturn(...)`.
3. Stub `title()` to return `"Notebook"` and `priceVnd()` to return `15_000L`.
4. Call `LegacyProductCardService.get("SKU-7")` and assert `new ProductCard("SKU-7", "Notebook", 15_000L)`.
5. Explain how many SDK methods the test has to know about.

### Part B — RETURNS_DEEP_STUBS

1. Replace the four mocks with `CatalogSdk catalog = mock(CatalogSdk.class, RETURNS_DEEP_STUBS)`.
2. Stub the two chains ending at `title()` and `priceVnd()`.
3. Re-run the test to pass.
4. Try stubbing only `title()` without stubbing `priceVnd()`. Predict the default value and explain why assertions must be strict enough.
5. Try `bySku("SKU-8")` with stubbing only for `"SKU-7"`; analyze the mismatched branch call.
6. Use `verify(catalog.products().bySku("SKU-7").details()).priceVnd()` to illustrate verifying the final link, then evaluate why you should not verify the entire path in a business test.

### Part C — Refactor

Design:

```java
record ProductData(String title, long priceVnd) {}

interface ProductCatalogPort {
    ProductData findBySku(String sku);
}
```

1. Create `ProductCardService` accepting `ProductCatalogPort` via its constructor.
2. Have the test stub `findBySku("SKU-7")` to return `new ProductData("Notebook", 15_000L)`.
3. Assert the same `ProductCard` as before, without deep stubs.
4. Create `CatalogSdkAdapter implements ProductCatalogPort` responsible for calling the `CatalogSdk` chain.
5. Write a separate adapter test or contract test confirming the SDK mapping.
6. Suppose the SDK switches to `catalog.search().product("SKU-7")`; indicate which test **must change** and which test **should remain unchanged**.

### Self-Check Questions

- Does `RETURNS_DEEP_STUBS` solve **boilerplate** or **architectural coupling**?
- Why does stubbing `carrier.zones().forZone("HCM")` not guarantee `forZone("HN")` has the same response?
- Does `when(client.a().b().c()).thenReturn(x)` actually execute the implementations of `a`/`b`?
- Do deep stubs automatically pick valid currencies or correct amounts?
- Why can verifying an entire chain make tests brittle?
- When is `RETURNS_SELF` better than deep stubs for a builder?
- Why is `@Mock(answer = ...)` not synonymous with `@MockitoBean` in Spring?
- When should an adapter test know the SDK chain, while a service test should not?

## 26. Checklist When Considering RETURNS_DEEP_STUBS

1. Am I testing a **business service** or an **SDK adapter**?
2. Can I inject a port like `CarrierRatePort` instead of letting the SUT call a multi-layer chain?
3. Is the method chain a **contract worth protecting**, or just an SDK detail?
4. Are the intermediate return types genuinely **mockable**?
5. Are there `Optional`/value object/primitive wrappers that must be stubbed with **real values**?
6. Are important arguments (zone, package count, amount, customer ID) hidden by overly broad matchers?
7. Is the final result asserted thoroughly, not merely checked for `> 0` or `!= null`?
8. Am I unnecessarily verifying every link?
9. Does each test stub only its needed branch, without creating unused stubbings in `@BeforeEach`?
10. Does the test fail when a **business bug** occurs?
11. Does the test stay green when the SDK adapter is refactored while the port contract holds?
12. Is a **contract/integration test** needed to verify the real SDK instead of trusting mocks?
13. If working on legacy code, is there a plan to replace the chain with an adapter/port when appropriate?

A "no" on key items is a signal to **reduce how deep into objects the test has to know**, not to increase matchers or turn on lenient.

## 27. Summary

`RETURNS_DEEP_STUBS` lets Mockito automatically create **intermediate mocks** for a method chain, allowing tests to stub `when(client.a().b().c()).thenReturn(value)` without building each mock by hand. It is useful in certain adapter tests, stable fluent APIs, or legacy characterization stages. However, it **does not produce valid business data**, **does not fix coupling**, and can make tests dependent on SDK structure.

When testing a service executing business logic, the durable choice is usually **real service + first-level dependency mock + real value objects**, while an adapter owns calling the SDK chain and is tested separately. As a result, tests fail when **results, validation, or important interactions are wrong**, rather than merely because a provider renamed a method mid-chain.