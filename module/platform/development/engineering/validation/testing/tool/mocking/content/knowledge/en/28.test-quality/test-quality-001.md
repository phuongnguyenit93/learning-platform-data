# Only Mock Boundaries You Need to Control and Keep Domain Logic Using Real Objects

## 1. Mock Less to Test What Truly Matters

Mockito helps Java unit tests isolate dependencies that are hard to control: repositories, HTTP gateways, notification systems, or services that return environment-dependent data. However, if you **also mock domain objects and calculation policies**, the test may only verify values that the test itself declared, rather than verifying real business logic.

Consider a condensed example:

```java
Cart cart = mock(Cart.class);
PricingPolicy policy = mock(PricingPolicy.class);

when(cart.subtotalVnd()).thenReturn(200_000L);
when(policy.discountVnd(200_000L, CustomerTier.VIP))
        .thenReturn(20_000L);
```

If the test only concludes that the total is 180,000 VND, it has not proven whether:

- `Cart` sums the line items correctly.
- `CartLine` rejects invalid quantities or unit prices.
- `PricingPolicy` actually applies a 10% discount rate.
- The list of line items can be unexpectedly mutated after the cart is created.

Those behaviors were replaced by stubbed values. The test can pass even when the domain code is broken.

**Principle of this lesson:** Only mock **boundaries that need to be controlled**; run pure domain logic and domain data objects as real code. Tests need to isolate *unstable dependencies*, not *the very behavior you want to verify*.

This lesson belongs to the **Test Quality** chapter of the test doubles and Mockito practice module: from `stubbing`, argument matchers, `verify`, and `ArgumentCaptor` to choosing the right mock, stub, fake, or spy so tests remain readable and resilient to refactoring.

After this lesson, you will know how to:

1. Distinguish **dependency boundaries** from **domain logic**.
2. Choose a real object, mock, stub, or fake for each collaborator.
3. Test a service by mocking ports while still running real entities, value objects, and domain policies.
4. Avoid deep mocks, default stubs, over-verification, and tests that mirror implementation details.
5. Evaluate when a unit test is sufficient and when an integration test at the boundary is needed.

## 2. What Is a Boundary That Needs Control?

A boundary worth replacing with a test double typically has at least one of these characteristics:

- **External I/O:** accessing a database, HTTP, filesystem, SMTP, or a message broker.
- **Non-determinism:** depending on environment state, other users' data, network, or third-party systems.
- **Slow / error-prone:** retries, timeouts, rate limits, special resources.
- **Hard-to-reproduce scenarios:** returning a 503 error, record not found, missing data, or infrastructure exceptions.
- **An independent contract:** a port/interface where the unit under test only cares about the returned data or the requested side effect.

Conversely, domain objects and deterministic calculations from their inputs should usually be real:

- Records/value objects such as `CartLine`, `Money`, `Address`.
- Entities or aggregates with invariants that must be enforced.
- Pure domain policies such as tax calculation, discount application, status classification.
- Low-cost data transformations and input validation.

Not **every interface** needs to be mocked. If an interface implementation is a small pure calculation, you can use the real implementation in a service test. Likewise, not **every concrete class** must run for real: an HTTP adapter written as a concrete class is still an I/O boundary to isolate when testing a service.

### 2.1. Boundary Diagram

```mermaid
flowchart LR
    T["JUnit test"] --> S["Real CheckoutQuoteService"]
    S --> C["Real Cart/CartLine"]
    S --> P["Real PricingPolicy"]
    S --> U["CustomerTierPort"]
    S --> F["ShippingFeePort"]
    U -.->|unit test| M1["Mockito mock"]
    F -.->|unit test| M2["Mockito mock"]
    U -.->|production| A1["DB/API adapter"]
    F -.->|production| A2["HTTP carrier adapter"]
```

In the unit test, the test supplies **external data** through the two mock ports, while all line summation, discount calculation, and free-shipping threshold checks run with real code.

## 3. Choose Tools by Responsibility, Not by Habit

| Object Type | Example | Preferred Approach in Service Unit Tests | Why? |
| --- | --- | --- | --- |
| Value object | `CartLine`, `Money` | **Real object** | Preserves real validation, equality, and calculations |
| Domain aggregate/entity | `Cart` | **Real object**, fixture creating valid data | Preserves invariants and consistent state |
| Pure domain policy | `PricingPolicy` | **Real implementation** | If mocked, calculation rules are not tested |
| Repository port | `CustomerTierPort` | Mock/stub or small fake | Persistence lies outside the unit under test |
| HTTP port | `ShippingFeePort` | Mock/stub | Avoids network calls and simulates error scenarios |
| Clock | `Clock` | `Clock.fixed(...)` when possible | Controls time without verifying `instant()` |
| Random ID generator | `IdGenerator` | Deterministic fake or stub | Controls output and tests duplicate/error cases |
| Event/email gateway | `NotificationPort` | Mock and verify important side effects | Contract specifies whether/what to send |
| Pure calculation service | `TaxCalculator` without I/O | Usually real | Mocking hides the algorithm that needs protection |
| Real Spring/JPA/HTTP adapter | `JpaRepository`, `RestClient` | Service unit test uses mocked port; test adapter separately | Mocks do not prove SQL mapping/query/HTTP contract |

A **mock** (Mockito object) can act as a **stub** when it only provides responses; you only need `verify(...)` when that interaction is meaningful in the contract. A **fake** is a simple stateful implementation, such as a map-backed repository; it fits when multiple read/write operations need consistency more than a chain of isolated stubbings.

### 3.1. Decide in 30 Seconds

For each collaborator, ask:

1. Is it **the behavior we want to test**? If yes, prefer real code.
2. Does it access external resources, depend on time/network, or rely on hard-to-control data? If yes, consider a test double at the port.
3. Can valid real data be constructed with a simple constructor/factory? If yes, do not mock the data.
4. Does the test need to verify an **outcome** or a **boundary interaction**? Assert the outcome first; verify interactions when they are a business requirement.
5. If the internal implementation changes while the right outcome stays the same, should the test still pass? If yes, avoid verifying helpers and internal details.

## 4. Example: Computing Checkout Totals with Real Domain Objects

Suppose an order quoting system has the following **illustrative** rules:

- A cart has a customer ID, a delivery zone, and at least one line item.
- Each line item has a SKU, a positive unit price in VND, and a positive quantity.
- Subtotal equals the sum of `unitPriceVnd × quantity`.
- `REGULAR` customers receive no discount; `VIP` customers receive **10% off the merchandise subtotal**, truncating fractional VND.
- Free shipping applies when **subtotal after discount** is 300,000 VND or higher.
- Below the threshold, fetch the shipping fee from `ShippingFeePort`.
- Shipping fee cannot be negative; invalid responses must be rejected.

The monetary thresholds are solely for learning testing techniques, not commercial pricing tables.

### 4.1. Domain Record `CartLine`

File `src/main/java/com/example/checkout/CartLine.java`:

```java
package com.example.checkout;

public record CartLine(String sku, long unitPriceVnd, int quantity) {
    public CartLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (unitPriceVnd <= 0 || quantity <= 0) {
            throw new IllegalArgumentException(
                    "Price and quantity must be positive");
        }
    }

    public long lineTotalVnd() {
        return Math.multiplyExact(unitPriceVnd, quantity);
    }
}
```

`CartLine` is a simple value object. Use it for real in tests so the constructor still enforces invariants and `lineTotalVnd()` still computes the total. **Do not mock `CartLine.lineTotalVnd()`**, because this is part of the domain logic that the test must protect.

### 4.2. Aggregate `Cart`

File `src/main/java/com/example/checkout/Cart.java`:

```java
package com.example.checkout;

import java.util.List;
import java.util.Objects;

public record Cart(
        String customerId,
        String zone,
        List<CartLine> lines) {

    public Cart {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        if (zone == null || zone.isBlank()) {
            throw new IllegalArgumentException("zone is required");
        }
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart must not be empty");
        }

        // Create an immutable snapshot without retaining the caller's mutable list reference.
        lines = List.copyOf(lines);
    }

    public long subtotalVnd() {
        long subtotal = 0L;
        for (CartLine line : lines) {
            subtotal = Math.addExact(subtotal, line.lineTotalVnd());
        }
        return subtotal;
    }
}
```

By using `List.copyOf(...)`, the cart is not mutated even if the test modifies the list used to construct it. Turning this object into a mock can cause tests to miss shared mutable state bugs and domain summation errors.

### 4.3. Domain Policy `PricingPolicy`

File `src/main/java/com/example/checkout/CustomerTier.java`:

```java
package com.example.checkout;

public enum CustomerTier {
    REGULAR,
    VIP
}
```

File `src/main/java/com/example/checkout/PricingPolicy.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class PricingPolicy {
    public long discountVnd(long subtotalVnd, CustomerTier tier) {
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("subtotal must be positive");
        }
        Objects.requireNonNull(tier, "tier");

        return switch (tier) {
            case REGULAR -> 0L;
            case VIP -> Math.multiplyExact(subtotalVnd, 10L) / 100L;
        };
    }
}
```

`PricingPolicy` does not call a database, HTTP, clock, or randomness. It is a pure calculation from its inputs. If you mock `discountVnd(...)` and return 10% yourself, the service test will no longer detect when the real implementation calculates discounts wrongly.

Technical note: because `long` and `Math.multiplyExact(...)` are used, the example throws on intermediate multiplication overflow; production monetary systems may prefer `BigDecimal`, a `Money` type, or an explicitly specified rounding strategy. Do not infer that this simple arithmetic covers all real-world financial requirements.

### 4.4. Two Ports at the External Boundary

File `src/main/java/com/example/checkout/CustomerTierPort.java`:

```java
package com.example.checkout;

public interface CustomerTierPort {
    CustomerTier tierOf(String customerId);
}
```

File `src/main/java/com/example/checkout/ShippingFeePort.java`:

```java
package com.example.checkout;

public interface ShippingFeePort {
    long feeFor(String zone);
}
```

In production, these interfaces may be implemented by a repository and an HTTP adapter. In service unit tests, **only these two ports need to be controlled** with Mockito because customer data and shipping rates can come from external systems.

### 4.5. Domain Output `CheckoutQuote`

File `src/main/java/com/example/checkout/CheckoutQuote.java`:

```java
package com.example.checkout;

public record CheckoutQuote(
        long subtotalVnd,
        long discountVnd,
        long shippingVnd,
        long totalVnd) {}
```

A real output record lets tests compare by value. There is no need to mock a result DTO just to check that getters return values you declared yourself.

### 4.6. SUT Coordinates Only Ports and Domain Policy

File `src/main/java/com/example/checkout/CheckoutQuoteService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutQuoteService {
    private static final long FREE_SHIPPING_FROM_VND = 300_000L;

    private final CustomerTierPort customerTierPort;
    private final ShippingFeePort shippingFeePort;
    private final PricingPolicy pricingPolicy;

    public CheckoutQuoteService(
            CustomerTierPort customerTierPort,
            ShippingFeePort shippingFeePort,
            PricingPolicy pricingPolicy) {
        this.customerTierPort =
                Objects.requireNonNull(customerTierPort, "customerTierPort");
        this.shippingFeePort =
                Objects.requireNonNull(shippingFeePort, "shippingFeePort");
        this.pricingPolicy =
                Objects.requireNonNull(pricingPolicy, "pricingPolicy");
    }

    public CheckoutQuote quote(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        // Real domain calculations are still executed.
        long subtotal = cart.subtotalVnd();
        CustomerTier tier = Objects.requireNonNull(
                customerTierPort.tierOf(cart.customerId()),
                "Customer tier is missing");
        long discount = pricingPolicy.discountVnd(subtotal, tier);
        long afterDiscount = Math.subtractExact(subtotal, discount);

        long shipping = 0L;
        if (afterDiscount < FREE_SHIPPING_FROM_VND) {
            shipping = shippingFeePort.feeFor(cart.zone());
            if (shipping < 0) {
                throw new IllegalStateException("Invalid shipping fee");
            }
        }

        return new CheckoutQuote(
                subtotal,
                discount,
                shipping,
                Math.addExact(afterDiscount, shipping));
    }
}
```

This is an example of **isolating I/O without isolating business logic**. If you mock `Cart` or `PricingPolicy`, the test skips the most reliable part it could verify quickly right in memory.

## 5. Java 17 + JUnit Jupiter + Mockito Test: Mock Only the Two Ports

Place the file `src/test/java/com/example/checkout/CheckoutQuoteServiceTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutQuoteServiceTest {
    @Mock CustomerTierPort customerTierPort;
    @Mock ShippingFeePort shippingFeePort;

    private CheckoutQuoteService service;

    @BeforeEach
    void setUp() {
        // Domain policy runs FOR REAL, do not use @Mock PricingPolicy.
        service = new CheckoutQuoteService(
                customerTierPort, shippingFeePort, new PricingPolicy());
    }

    @Test
    void combinesRealSubtotalAndDiscountWithStubbedShippingFee() {
        Cart cart = new Cart(
                "C-VIP",
                "HCM",
                List.of(
                        new CartLine("BOOK", 80_000L, 2),
                        new CartLine("PEN", 20_000L, 2)));

        when(customerTierPort.tierOf("C-VIP"))
                .thenReturn(CustomerTier.VIP);
        when(shippingFeePort.feeFor("HCM"))
                .thenReturn(15_000L);

        CheckoutQuote actual = service.quote(cart);

        // 160,000 + 40,000 = 200,000;
        // VIP discount 20,000; plus shipping fee 15,000 => 195,000.
        assertEquals(
                new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
                actual);
        verify(shippingFeePort).feeFor("HCM");
    }

    @Test
    void skipsExternalShippingLookupAtFreeShippingThreshold() {
        Cart cart = new Cart(
                "C-REG",
                "HN",
                List.of(new CartLine("TABLE", 150_000L, 2)));

        when(customerTierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);

        CheckoutQuote actual = service.quote(cart);

        assertEquals(
                new CheckoutQuote(300_000L, 0L, 0L, 300_000L),
                actual);
        verifyNoInteractions(shippingFeePort);
    }

    @Test
    void appliesFreeShippingThresholdAfterDiscountNotBefore() {
        Cart cart = new Cart(
                "C-VIP-2",
                "DN",
                List.of(new CartLine("CHAIR", 160_000L, 2)));

        when(customerTierPort.tierOf("C-VIP-2"))
                .thenReturn(CustomerTier.VIP);
        when(shippingFeePort.feeFor("DN"))
                .thenReturn(12_000L);

        CheckoutQuote actual = service.quote(cart);

        // Before discount: 320,000; VIP discount 32,000 leaves 288,000.
        // Below 300,000 threshold, so 12,000 shipping fee still applies.
        assertEquals(
                new CheckoutQuote(320_000L, 32_000L, 12_000L, 300_000L),
                actual);
    }

    @Test
    void rejectsNegativeFeeFromExternalPort() {
        Cart cart = new Cart(
                "C-REG",
                "HCM",
                List.of(new CartLine("BOOK", 100_000L, 1)));

        when(customerTierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);
        when(shippingFeePort.feeFor("HCM"))
                .thenReturn(-1L);

        assertThrows(IllegalStateException.class,
                () -> service.quote(cart));
    }

    @Test
    void doesNotAskForShippingWhenTierLookupFails() {
        Cart cart = new Cart(
                "C-OFFLINE",
                "HCM",
                List.of(new CartLine("BOOK", 100_000L, 1)));

        when(customerTierPort.tierOf("C-OFFLINE"))
                .thenThrow(new IllegalStateException(
                        "Customer directory unavailable"));

        assertThrows(IllegalStateException.class,
                () -> service.quote(cart));
        verifyNoInteractions(shippingFeePort);
    }
}
```

### 5.1. Why Does This Test Verify So Much Real Logic?

In the first test:

1. Real `CartLine` computes `80,000 × 2` and `20,000 × 2`.
2. Real `Cart` sums them into subtotal `200,000`.
3. Mock `CustomerTierPort` only supplies the external `VIP` tier information.
4. Real `PricingPolicy` applies the `10%` discount to get `20,000`.
5. Mock `ShippingFeePort` only supplies the shipping fee `15,000`.
6. Real `CheckoutQuoteService` computes total `195,000`.

Expected values are written as **predetermined numbers**. Do not call `cart.subtotalVnd()` or `policy.discountVnd(...)` to **compute expected values inside the test**, because doing so can duplicate a bug between the SUT and the assertion.

### 5.2. Why Not Verify Every Port in Every Test?

The successful quote test asserts the output and verifies the shipping fee lookup for the right zone when that is an important interaction. You do not need to add by default:

```java
verify(customerTierPort).tierOf("C-VIP");
verifyNoMoreInteractions(customerTierPort, shippingFeePort);
```

if the number of tier lookups and the absence of extra calls are not part of the contract. The exact stub for `tierOf("C-VIP")` together with the assertion already proves the indirect data took effect; not every used stub needs a redundant `verify`.

Conversely, `verifyNoInteractions(shippingFeePort)` in the free-shipping case **is meaningful** because the requirement explicitly states not to query the external fee service once the threshold is reached. That is a contractual interaction, not an incidental detail.

## 6. Test Domain Objects with Real Objects—Not Even Needing Mockito

Because `Cart` and `PricingPolicy` are pure logic, they can be tested separately with plain JUnit without mocks:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DomainPricingTest {
    @Test
    void sumsActualCartLines() {
        Cart cart = new Cart(
                "C-1", "HCM",
                List.of(
                        new CartLine("A", 25_000L, 3),
                        new CartLine("B", 10_000L, 2)));

        assertEquals(95_000L, cart.subtotalVnd());
    }

    @Test
    void rejectsInvalidQuantityBeforeAnyGatewayIsInvolved() {
        assertThrows(IllegalArgumentException.class,
                () -> new CartLine("A", 10_000L, 0));
    }

    @Test
    void rejectsEmptyCart() {
        assertThrows(IllegalArgumentException.class,
                () -> new Cart("C-1", "HCM", List.of()));
    }

    @Test
    void copiesMutableInputList() {
        List<CartLine> input = new ArrayList<>();
        input.add(new CartLine("A", 10_000L, 1));
        Cart cart = new Cart("C-1", "HCM", input);

        input.add(new CartLine("B", 20_000L, 1));

        assertEquals(10_000L, cart.subtotalVnd());
        assertEquals(1, cart.lines().size());
    }

    @Test
    void calculatesVipDiscountUsingRealPolicy() {
        PricingPolicy policy = new PricingPolicy();

        assertEquals(10L, policy.discountVnd(100L, CustomerTier.VIP));
        assertEquals(9L, policy.discountVnd(99L, CustomerTier.VIP));
        assertEquals(0L, policy.discountVnd(99L, CustomerTier.REGULAR));
    }
}
```

These tests catch bugs in constructors, arithmetic, or immutability that mocking domain objects would miss. There is no repository, HTTP, or SMTP to control, so **there is no reason to add Mockito**.

### 6.1. Do Separate Domain Tests Make Service Tests Redundant?

Not necessarily. Domain tests verify small rules where they are defined; service tests verify **how policies, the free-shipping threshold, and port data combine**. What to avoid is repeating every price/quantity combination at both layers if doing so adds no extra testing value.

An economical strategy:

- Domain tests check invariants, arithmetic, boundary values, and rounding of `PricingPolicy`.
- Service tests check meaningful combined decisions: VIP applied, post-discount threshold, when to query ports, external error handling.
- Adapter/integration tests verify real repositories/HTTP against the contract, rather than expecting mocked ports to prove SQL or request JSON.

## 7. Anti-Pattern: Mocking Domain Objects and Testing Your Own Stubs

Suppose someone writes:

```java
Cart cart = mock(Cart.class);
PricingPolicy policy = mock(PricingPolicy.class);

when(cart.customerId()).thenReturn("C-1");
when(cart.zone()).thenReturn("HCM");
when(cart.subtotalVnd()).thenReturn(200_000L);
when(policy.discountVnd(200_000L, CustomerTier.VIP))
        .thenReturn(20_000L);
```

This is a **not recommended** setup for the example above. The test becomes coupled to implementation calls:

- Replacing `Cart.subtotalVnd()` with another equivalent calculation can break the test.
- `Cart` constructors/invariants are not executed.
- `PricingPolicy` logic is not executed.
- An unstubbed mock method can return `null`, `0`, or another default answer, leading to confusing failures.
- The test is more verbose than creating a real object via `new Cart(..., List.of(...))`.

**Mocking a domain object is not always wrong in every circumstance.** A domain dependency might be extremely expensive or have a non-deterministic source, and sometimes tests at another boundary need a test double. But treat that as a signal to evaluate **design, responsibilities, and whether pure functions can be extracted**, not as a default for every entity or value object.

### 7.1. Do Not Use a Spy to Mock Half a Domain Algorithm

For example:

```java
PricingPolicy policy = spy(new PricingPolicy());
doReturn(20_000L)
        .when(policy).discountVnd(200_000L, CustomerTier.VIP);
```

This also skips the real discount calculation right where it needs testing, while adding the complexity of a partial mock. If you want to test the calculation, use `new PricingPolicy()`. If the policy is currently loading data from a database at the same time, extract the data-loading dependency into a port and keep the pure calculation as real code.

## 8. Appropriate Isolation Level Depends on the **Unit Under Test**

The question “mock or real?” cannot be answered from class names alone.

| Unit Under Test | Should Run Real | Should Replace with Test Double | What Does the Test Prove? |
| --- | --- | --- | --- |
| `PricingPolicy` | Policy and domain inputs | Usually no mocks needed | Discount algorithm is correct |
| `CheckoutQuoteService` | Service, Cart, CartLine, PricingPolicy | CustomerTierPort, ShippingFeePort | Quoting rules and orchestration |
| HTTP shipping adapter | Adapter, HTTP client/mapping | Mock/loopback HTTP server | URL, status, JSON, and error handling |
| JPA tier repository | JPA repository, mapping, queries | Controlled test database | Persistence/reads and queries work |
| API controller | Controller/request mapping; depends on goal | Mocked or real service | HTTP contract, validation, response |
| End-to-end | Multiple production layers | External systems unusable in tests | Integrated flow within scope |

Mockito returning `CustomerTier.VIP` **does not prove** the real repository queries the tier correctly. Similarly, mocking `ShippingFeePort` to return 15,000 VND **does not prove** the HTTP adapter sends the right URL. Add integration/adapter tests at the right layer when those responsibilities must be guaranteed.

### 8.1. Use a Fake When Interactions Are Stateful

If a service needs to sequentially create, read, and update the same record, a simple fake repository storing data in a `Map` can be clearer than a series of:

```java
when(repository.save(any())).thenAnswer(...);
when(repository.findById(any())).thenAnswer(...);
```

A fake is still a **test double at the storage boundary**, not a mock entity. Domain data passed into the fake should still be real objects. Note that an in-memory fake does not automatically verify transactions, constraints, JPA mappings, or real database queries.

## 9. Use Fixture Factories to Keep Real Objects Easy to Create

One reason test authors mock entities is constructors with too many required fields. A better solution is usually a **fixture factory** or **Test Data Builder**, not mocking every getter.

Example helper in test sources:

```java
final class CartFixtures {
    private CartFixtures() {}

    static Cart aVipCartBelowThreshold() {
        return new Cart(
                "C-VIP", "HCM",
                List.of(
                        new CartLine("BOOK", 80_000L, 2),
                        new CartLine("PEN", 20_000L, 2)));
    }

    static Cart aCart(
            String customerId, String zone, CartLine... lines) {
        return new Cart(customerId, zone, List.of(lines));
    }
}
```

This helper lives in the test package `com.example.checkout` and requires `import java.util.List;`. It builds real domain objects in valid states; it can be reused across tests without touching Mockito.

### 9.1. Do Not Hide Data That Determines the Expected Result

Replacing the entire Arrange block with:

```java
Cart cart = CartFixtures.aVipCartBelowThreshold();
```

can be convenient, but factory names must clarify the scenario condition. If a test checks the **exact threshold** case, keep the number `300_000L` visible or use a clear name like `aCartExactlyAtFreeShippingThreshold()`; do not hide boundary values inside a vague helper like `defaultCart()`.

Expected values should also be written independently:

```java
assertEquals(195_000L, actual.totalVnd());
```

Avoid:

```java
long expected = cart.subtotalVnd()
        - new PricingPolicy().discountVnd(
                cart.subtotalVnd(), CustomerTier.VIP)
        + 15_000L;
assertEquals(expected, actual.totalVnd());
```

The latter re-runs part of the domain algorithm in the expected value; if the same bug exists in the tested policy and the expected calculation, the assertion can falsely pass.

## 10. Minimal and Precise Stubbing Improves Test Quality

### 10.1. Stub Only the Path of the Current Scenario

For the free-shipping test:

```java
when(customerTierPort.tierOf("C-REG"))
        .thenReturn(CustomerTier.REGULAR);

CheckoutQuote quote = service.quote(cartAtThreshold);
verifyNoInteractions(shippingFeePort);
```

**Do not stub `shippingFeePort.feeFor(...)`**, because if the service is correct, this port is never called. Extra stubs lengthen Arrange and can trigger `UnnecessaryStubbingException` under `STRICT_STUBS`.

### 10.2. Matchers Must Reflect the Contract

For example:

```java
when(customerTierPort.tierOf("C-VIP"))
        .thenReturn(CustomerTier.VIP);
```

If the test wants to ensure the quote uses the tier for the **right customer**, stubbing by the scenario's actual ID is meaningful. Changing it to:

```java
when(customerTierPort.tierOf(anyString()))
        .thenReturn(CustomerTier.VIP);
```

can hide a bug where the SUT passes the wrong `customerId`. Only use broad matchers when the argument truly does not matter and the relaxation is intentional; never use `anyString()` just to make a mismatching test pass.

### 10.3. Enable Strict Stubs; Avoid Spreading `lenient()`

When using `@ExtendWith(MockitoExtension.class)`, Mockito can detect unused stubs and certain mismatches during testing. Good practice is to keep stubbing per scenario so these warnings help catch broken test setups.

Avoid:

```java
@BeforeEach
void setUp() {
    when(customerTierPort.tierOf(anyString()))
            .thenReturn(CustomerTier.VIP);
    when(shippingFeePort.feeFor(anyString()))
            .thenReturn(15_000L);
    service = new CheckoutQuoteService(
            customerTierPort, shippingFeePort, new PricingPolicy());
}
```

because a test checking only the free-shipping branch might not use the shipping fee stub. Switching everything to `lenient()` just to suppress errors is a sign that shared setup is hiding scenario conditions.

## 11. `verify(...)` Just Enough and Avoid Locking Tests to Implementation

A good test does not need to verify the entire call graph. Compare two assertion styles:

```java
// Observable behavior:
assertEquals(
        new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
        actual);

// Boundary interaction when meaningful:
verify(shippingFeePort).feeFor("HCM");
```

Versus:

```java
verify(customerTierPort, times(1)).tierOf("C-VIP");
verify(shippingFeePort, times(1)).feeFor("HCM");
verifyNoMoreInteractions(customerTierPort, shippingFeePort);
```

The second structure is not necessarily wrong, but each verification should only be kept if the contract specifies the exact lookup count and forbids extra interactions. If a valid refactoring switches tier reading from one method to a cache or another method, the test could fail solely due to coupling to implementation details.

Check:

- **Outcome:** is the final result, exception, or domain state correct?
- **Boundary effect:** was email sent, payment charged, audit written, or carrier called when required?
- **Forbidden effect:** did we ensure the shipping fee service is not accessed when eligible for free shipping?
- **Do not check:** invocation counts of a pure helper, internal call order, or transformations outside the contract.

`ArgumentCaptor` should also be used at boundaries with payloads worth inspecting, such as an `OrderPlaced` event or email request. Do not use a captor just to extract an object and re-run domain algorithms if you can assert the output directly.

## 12. Exceptions: When Domain Logic Is Complex or Stateful

### 12.1. Aggregates with Complex Invariants

If an aggregate has multiple states (`DRAFT → CONFIRMED → PAID`), using real objects may require building data via valid domain factories or APIs. That is an advantage: tests cannot accidentally create an entity that is "paid but unconfirmed" if constructors/invariants forbid it.

When fixtures are too hard to build, revisit:

- Is the test targeting too broad a unit?
- Does the aggregate have sensible public factories/builders?
- Can pure policies be separated from adapters and infrastructure state?
- Does the test genuinely need an invalid state, or just a fake response from a port?

The solution is not defaulting to `mock(Aggregate.class)` and stubbing dozens of getters.

### 12.2. Time, UUID, and Randomness Can Be Controlled Without Mockito

If domain logic depends on time, use an injectable time source:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock clock = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC);
```

This is a real, immutable, deterministic object. It lets you test business deadlines without mocking `Clock.instant()` or system time. Similarly, you can use a fake `IdGenerator` returning predictable strings when IDs are non-deterministic inputs.

### 12.3. When a Domain Collaborator Mixes I/O into Calculations

For example, `PricingPolicy` querying a DB itself for discount rates is a sign it can be split:

```java
interface DiscountRulesPort {
    DiscountRule loadRuleFor(String customerId);
}
```

Have the adapter supply `DiscountRule` as a **real value object**; the policy takes the rule and computes the real discount. Mock the rule-loading port in unit tests instead of mocking the policy itself. This technique keeps domain logic tested while isolating external systems.

### 12.4. Is Spy a Replacement for This Design?

A spy runs real methods except for stubbed parts; with mutable domain objects or ones with side effects, it forces tests to know many state details and call orders. If tests repeatedly use `doReturn(...)` to intercept policy helpers, reconsider where boundaries are placed or extract a collaborator.

Some legacy code needs partial mocks as a transitional measure; document the reason clearly rather than treating it as a long-term optimal choice.

## 13. Anti-Patterns and Fixes

| Symptom | Consequence | Improvement |
| --- | --- | --- |
| Mocking entity/record just to stub getters | Skips constructor, invariants, equality | Create real objects via fixtures |
| Mocking calculation policies | Test does not run rules under test | Use real policy; test policy separately |
| Mocking fluent HTTP client chain in service test | Test coupled to infrastructure API | Inject HTTP port; test adapter separately |
| Mocking repository then claiming JPA mapping works | No SQL/JPA executes | Add `@DataJpaTest` with real repository |
| Stubbing multiple branches in `@BeforeEach` | Unused stubs, obscured conditions | Stub per test |
| `verifyNoMoreInteractions(...)` everywhere | Fragile tests on refactoring | Verify only important effects |
| `any()`/`anyString()` for all arguments | Can hide passing wrong IDs | Use specific arguments when contractual |
| Calling `reset(mock)` between tests | Clears history, hides poor setup | Fresh mocks per test lifecycle |
| Using `lenient()` to silence unused stubs | Loses strict stubbing signal | Remove unused stubs and fix matchers |
| Computing expected using SUT methods | Duplicates bugs between expected and actual | Specify expected independently from requirements |
| Static shared mocks or mutable fixtures | Order-dependent / parallel execution failures | Give each test its own instances |
| Using `spy()` to replace half a domain algorithm | Hides logic needing verification | Extract I/O into a port; keep policy real |

## 14. Practice Exercises

1. **Choose objects to mock.** Among `Cart`, `CartLine`, `PricingPolicy`, `CustomerTierPort`, and `ShippingFeePort`, determine which objects should run real and which should use test doubles when testing `CheckoutQuoteService`. State specific responsibilities.
2. **Spot false positives.** Mock `PricingPolicy.discountVnd(...)` to return `20_000L`, then intentionally change the real implementation to always return 0. Why can the test with a mocked policy still pass?
3. **Boundary condition.** Write a test for a subtotal of exactly `300_000L` with `REGULAR` tier, without stubbing shipping, and assert `verifyNoInteractions(shippingFeePort)`. Explain why not calling the port is a meaningful requirement.
4. **Post-discount threshold.** Given subtotal `320_000L`, `VIP` tier, and shipping fee `12_000L`, determine the expected total and use real domain objects to catch a bug where the service checks the threshold before discounting.
5. **Invariants.** Create a `CartLine` with quantity 0 or an empty `Cart`. Use plain JUnit to verify the exception; why can `mock(CartLine.class)` not test this?
6. **Immutability.** Create a `Cart` from an `ArrayList<CartLine>`, then modify the list afterwards. Assert that the cart's subtotal does not change. What logic is this that mocking the entity can obscure?
7. **Mocking wrong arguments.** Stub the tier for `C-VIP` while intentionally passing `C-REG` into the port inside the SUT. Compare a test stubbing by specific ID with a test using `anyString()`.
8. **Behavior-preserving refactor.** Replace the `for` loop in `Cart.subtotalVnd()` with `stream().mapToLong(...).sum()` (and review overflow semantics). Which tests should continue to pass, and which should not depend on helper call order?
9. **Adapter boundary.** Use a mocked `ShippingFeePort` for service tests; propose an adapter test with a mock/loopback HTTP server to verify URI/status/JSON that port unit tests do not cover.
10. **Self-assess verification.** From a test with 7 `verify(...)` statements, identify which calls are part of the business contract and which merely reflect the current implementation style.

### Pre-Completion Checklist

- [ ] I identify the unit under test before choosing test doubles.
- [ ] I only mock boundaries that need control, not a value object just for convenience.
- [ ] I use real `Cart`, `CartLine`, and `PricingPolicy` in service tests.
- [ ] I have plain JUnit domain tests for invariants and calculations.
- [ ] I stub ports per scenario without gratuitous broad matchers.
- [ ] I write expected values from requirements, not by re-running SUT algorithms to compute expected.
- [ ] I verify only important interactions; I do not over-verify.
- [ ] I do not rely on mocked repository/HTTP ports to conclude that real adapters work.
- [ ] I use fixture factories to build real objects and keep tests readable.
- [ ] I distinguish mock, stub, fake, and spy and choose by responsibility.

**Key takeaway:** High-quality unit tests are not the ones with the most mocks. They **run the real business logic that needs protection** and only replace boundaries that make tests hard to control. In Java/Mockito, construct real entities, records, value objects, and domain policies; mock repository/HTTP/email ports when you need to control data or observe effects. Assert independent outcomes, verify just enough, and test adapters at their own layer so tests remain trustworthy as code is refactored.
