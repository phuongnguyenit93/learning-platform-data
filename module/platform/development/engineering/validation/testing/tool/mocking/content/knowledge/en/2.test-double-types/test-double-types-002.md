# Stub: providing indirect inputs for a test scenario

## 1. What problem does a stub solve?

When testing a Java class, we usually want to evaluate only **the rules of the class under test** (system under test, abbreviated as SUT). However, that class may have to call another component to retrieve product prices, inventory, exchange rates, or data from an external service. If the real component is used, test results may depend on the network, database, execution time, or changing data.

A **stub** is a type of *test double* that replaces a dependency and **returns pre-arranged data** when the SUT calls it. A stub allows the test to control data flowing **into the SUT through calls to a dependency**, instead of only controlling arguments passed directly into the method under test.

For example, the call `totalVnd("BOOK-1", 3)` receives `"BOOK-1"` and `3` as **direct inputs**. The price `100_000` obtained by calling `priceLookup.unitPriceVnd("BOOK-1")` is an **indirect input**. In a unit test, a stub can deliberately supply the price `100_000` without needing a real pricing system.

```mermaid
flowchart LR
    T[JUnit test] -->|SKU and quantity| S[CartTotalService - SUT]
    S -->|unitPriceVnd\(SKU\)| D[PriceLookup stub]
    D -->|Fixed price 100,000 VND| S
    S -->|Total after discount rule| T
```

Stubs are especially useful when you need to deliberately reproduce rare cases, such as missing data, invalid prices, or failing dependencies. As a result, each scenario can run fast, repeatably, and independently of infrastructure.

## 2. Java example: configuring return prices to test pricing rules

Suppose a shopping cart applies the rule: buying **3 or more units of the same product** gets a **10%** discount on the subtotal. The unit price is provided by a lookup gateway; in the real system, price lookup might be performed via HTTP or a database.

Illustrative production code:

```java
interface PriceLookup {
    long unitPriceVnd(String sku);
}

final class CartTotalService {
    private final PriceLookup priceLookup;

    CartTotalService(PriceLookup priceLookup) {
        this.priceLookup = priceLookup;
    }

    long totalVnd(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        long unitPrice = priceLookup.unitPriceVnd(sku);
        if (unitPrice < 0) {
            throw new IllegalStateException("Unit price must not be negative");
        }

        long subtotal = Math.multiplyExact(unitPrice, quantity);
        return quantity >= 3 ? subtotal - subtotal / 10 : subtotal;
    }
}
```

**Passing `PriceLookup` via the constructor** lets the test replace the price-lookup component explicitly. The SUT does not need to know the test is using a stub, while the real system can use an implementation connected to an API or database. This example focuses on the pricing rule; other rules such as rounding, currency, and overflow handling need dedicated design when required by the application.

### 2.1. Using Mockito to supply data

With JUnit Jupiter (JUnit 5) and Mockito, we can create a test double using `mock(...)`, then configure it to **act as a stub** with `when(...).thenReturn(...)`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CartTotalServiceTest {
    private final PriceLookup priceLookup = mock(PriceLookup.class);
    private final CartTotalService service = new CartTotalService(priceLookup);

    @Test
    void quantityFromThreeGetsTenPercentDiscount() {
        // Arrange: create a stable indirect input for the SUT.
        when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(100_000L);

        // Act: execute only the SUT's logic.
        long total = service.totalVnd("BOOK-1", 3);

        // Assert: check the business outcome, not Mockito.
        assertEquals(270_000L, total);
    }

    @Test
    void quantityBelowThreeHasNoDiscount() {
        when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(100_000L);

        assertEquals(200_000L, service.totalVnd("BOOK-1", 2));
    }

    @Test
    void negativePriceIsRejected() {
        when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(-1L);

        assertThrows(IllegalStateException.class,
                () -> service.totalVnd("BOOK-1", 1));
    }

    @Test
    void nonPositiveQuantityIsRejectedBeforePriceLookup() {
        // No stub needed: the SUT rejects the quantity before looking up the price.
        assertThrows(IllegalArgumentException.class,
                () -> service.totalVnd("BOOK-1", 0));
    }
}
```

The first scenario illustrates the **Arrange – Act – Assert** pattern:

1. **Arrange:** Specify that calling `unitPriceVnd("BOOK-1")` returns `100_000L`.
2. **Act:** Call `totalVnd("BOOK-1", 3)`; the SUT receives the price from the stub and computes the total itself.
3. **Assert:** The result must be `270_000L`, corresponding to `3 × 100,000 × 90%`.

The object is created with Mockito's `mock(...)` API, but **its role in these tests is a stub**, because the test only uses it to supply prices and assert **the output result**. It is not necessary to call `verify(...)` after every time a stub returns data.

### 2.2. Scenarios requiring deliberate control

| Scenario | How to arrange data | SUT behavior to verify |
| --- | --- | --- |
| Buy 2 items, price 100,000 VND | `thenReturn(100_000L)` | Total 200,000 VND, no discount |
| Buy 3 items, price 100,000 VND | `thenReturn(100_000L)` | Total 270,000 VND after 10% discount |
| Price source returns `-1` | `thenReturn(-1L)` | Reject negative price with an exception |
| Quantity equals `0` | No stub setup needed | Reject input before price lookup |
| Price source throws exception | `thenThrow(...)` | Only test if business requirements define how the SUT handles the error |

Example of configuring a failing dependency case:

```java
when(priceLookup.unitPriceVnd("BOOK-1"))
        .thenThrow(new IllegalStateException("Price source unavailable"));
```

`thenThrow(...)` is useful when the SUT has a recovery rule, error translation, or explicit error reporting. For `CartTotalService` as currently written, the exception simply propagates outward because the class does not yet have a price-source error handling policy; do not add a test solely to prove that Mockito can throw an exception.

## 3. Hand-written stubs vs. Mockito stubs

Not every stub requires a mocking library. You can write a small implementation tailored to a specific scenario:

```java
final class FixedPriceLookup implements PriceLookup {
    @Override
    public long unitPriceVnd(String sku) {
        if (!"BOOK-1".equals(sku)) {
            throw new AssertionError("Unexpected SKU: " + sku);
        }
        return 100_000L;
    }
}

// Inside a @Test method:
CartTotalService service = new CartTotalService(new FixedPriceLookup());
assertEquals(270_000L, service.totalVnd("BOOK-1", 3));
```

Hand-written stubs are advantageous when the data-return rule is simple, reused across multiple tests, and immediately clear when reading the code. Mockito is often more concise when each test needs a different response or needs to simulate exceptions. Whichever approach you choose, provide only the minimal behavior the scenario needs; avoid building a complex replica of the real system.

## 4. Distinguishing stubs from other test doubles

| Type | Primary role | Example |
| --- | --- | --- |
| **Dummy** | Passed in to satisfy a signature, but not used in the scenario | An argument that is never called |
| **Stub** | Returns pre-arranged data/exceptions to drive the test scenario | `unitPriceVnd("BOOK-1") → 100_000` |
| **Fake** | Has a simple but working implementation, usually storing state | A repository storing records in a `Map` instead of a database |
| **Spy** | Observes calls, or wraps a real object and replaces only part of its behavior | Tracking how many times a method is called |
| **Mock** (in the interaction-testing role) | Verifies whether calls to a dependency match the contract | Verifying a payment command is sent exactly once |

Terminology note: Mockito refers to an object created by `Mockito.mock(...)` as a *mock object*, but **how it is used in each test** determines whether it is serving stubbing or interaction verification. A test can configure `when(...)` to provide data and also use `verify(...)` if the interaction itself is a business requirement; however, do not confuse every `when(...)` call with a mandatory interaction expectation that must be verified.

For a Mockito **spy**, `when(spy.realMethod())` may invoke the real method at configuration time; if you need to override it without running the real method, use the `doReturn(value).when(spy).realMethod()` form. This is an important distinction when using partial mocking later, not a required behavior of ordinary stubs.

## 5. Use stubbing sparingly and purposefully

### Prefer specific arguments when they matter

```java
// Clear intent: this test only works with SKU BOOK-1.
when(priceLookup.unitPriceVnd("BOOK-1")).thenReturn(100_000L);

// Only use when the scenario genuinely does not care about the SKU.
when(priceLookup.unitPriceVnd(org.mockito.ArgumentMatchers.anyString()))
        .thenReturn(100_000L);
```

Matchers like `anyString()` and `eq(...)` are helpful when an argument varies without affecting the requirement under test. Overly broad matchers can hide bugs where the wrong SKU is passed. When a call has multiple parameters and a matcher is used for one parameter, Mockito requires the remaining parameters to also be passed through corresponding matchers, such as `eq(...)` for fixed values.

### Only arrange data that the execution path actually needs

In the `quantity == 0` test, `CartTotalService` validates the input condition and throws an exception immediately. Stubbing the price is redundant and makes the test look as if it depends on price lookup. Mockito provides detection for unused stubbings (for example, when using `MockitoExtension` with its default strict configuration), which helps catch this kind of redundant setup. Do not rush to use `lenient()` to suppress warnings if you can simply remove unnecessary configuration.

### Be careful with default responses

If a call is not stubbed, Mockito usually returns a default value matching the return type, such as `0` for `long`, `false` for `boolean`, `null` for many reference types, or empty values for certain supported types. Therefore, **missing stubbing does not necessarily fail immediately**: the test might take an unintended branch. Explicitly arrange important indirect inputs and assert meaningful outputs.

### Avoid coupling tests to implementation details

Techniques such as sequential `thenReturn(a, b)`, `verify(..., times(1))`, `verifyNoMoreInteractions(...)`, or `ArgumentCaptor` have their place, but should not become the default for tests that only check return values. They easily cause tests to fail when the SUT changes the number of lookups or splits methods even though **the business rule remains correct**.

Only verify interactions when **calling the dependency is part of the contract**, such as ensuring a notification is sent to the right recipient, not writing data twice, or publishing an event when an order succeeds. When you need to inspect data sent to a dependency, `ArgumentCaptor` helps capture the argument; for pure indirect inputs like product prices, asserting on the total amount is usually clearer and more resilient.

## 6. Process for designing a test using stubs

1. **Identify SUT behavior:** For example, "buying 3 or more items gets a 10% discount."
2. **Isolate the dependency:** Extract the price-lookup source into an interface and pass it via the constructor.
3. **Choose direct inputs:** SKU `BOOK-1`, quantity `3`.
4. **Choose indirect inputs:** Stub returning price `100_000L` specifically for that SKU.
5. **Execute and assert:** Check the total `270_000L` or the specified exception.
6. **Review resilience:** Remove unused stubs and call-count verifications unrelated to the contract.

Short checklist before finishing: does the test run independently of a real database/API? Does the stub data make the scenario immediately understandable to a reader? Do assertions verify **business outcomes**? Would internal refactoring of the SUT that preserves behavior break the test unnecessarily?

## 7. Self-check exercises

Using `CartTotalService` above, try writing the following additional tests:

1. `quantity = 1`, stub returns `75_000L`: expected result is `75_000L`.
2. `quantity = 4`, stub returns `50_000L`: subtotal `200_000L`, discount `20_000L`, result is `180_000L`.
3. `quantity = -2`: which exception type should be asserted? Do you need to configure `when(priceLookup.unitPriceVnd(...))`?

In the third exercise, the expected result is `IllegalArgumentException`, and **no stub is needed** because the call to `PriceLookup` has not occurred yet. If your test has to depend on a server or real data to complete these three scenarios, the unit test boundary is not yet properly isolated.

**Takeaway:** A stub controls *indirect inputs* with pre-programmed responses. In Java unit tests with Mockito, use stubbing to create deterministic scenarios, and prefer checking the observable behavior of the SUT; only add interaction testing when the contract genuinely requires it.
