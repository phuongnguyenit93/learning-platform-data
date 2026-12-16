# Detect Tests That Still Pass When Business Logic Is Removed

## 1. A Green Test May Not Check What Matters Most

Suppose a checkout service must apply a 10% discount for VIP customers and request the payment gateway to charge the exact discounted amount. A Mockito unit test writes only:

```java
when(customerTierPort.tierOf("C-VIP")).thenReturn(CustomerTier.VIP);

CheckoutResult result = service.checkout(vipCart);

assertNotNull(result);
verify(customerTierPort).tierOf("C-VIP");
```

This test looks decent: it has Arrange, Act, Assert, and `verify(...)`. Yet if a developer **deletes the discount step completely**, or **removes the payment-gateway charge call**, the test can still pass. It only demands a non-`null` result and one tier lookup; it **demands neither the right amount nor that a charge actually occurred**.

That is a form of *false confidence*: the test runs green yet lacks the sensitivity to catch the business bug we trust it to guard against.

**Lesson goal:** proactively ask:

> If an important business rule is removed from the SUT, which test must turn from green to red, and why?

This lesson belongs to the **Test Quality** chapter of the Java test doubles and Mockito practice module. We will use **intentional logic removal** (*negative control*, a form of source-code mutation testing) to uncover missing assertions, while distinguishing outcome checks from boundary interaction verifications.

After this lesson, you can:

1. Spot tests with plenty of mocks/stubs that fail to test business rules.
2. Introduce a deliberate change that ought to alter the outcome.
3. Explain why high code coverage alone does not prove tests have value.
4. Strengthen tests with independent expected values, branch-discriminating data, outcome assertions, **and** side-effect assertions.
5. Use Mockito, `ArgumentCaptor`, and mutation testing tools where appropriate without over-verifying.

## 2. Distinguish Executed Code from Detected Bugs

**Code coverage** answers "which lines/branches executed when tests ran?". It does not answer "will a test fail if behavior on that line/branch breaks?".

Example:

```java
long discount = pricingPolicy.discountVnd(subtotal, tier);
paymentGateway.charge(customerId, subtotal - discount);
return new CheckoutResult(subtotal, discount, subtotal - discount);
```

A test calling `checkout(...)` executes these lines; yet if it only asserts `result != null`, changing `discount` to `0` or deleting `paymentGateway.charge(...)` may not fail the test.

| Concept | Question Answered | What Must **Not** Be Inferred |
| --- | --- | --- |
| Line coverage | Were these lines executed? | Are assertions sensitive to bugs on these lines? |
| Branch coverage | Were these conditional branches visited? | Are the values or effects of each branch right? |
| Assertion | Does observed outcome match expectations? | Are all boundaries or side effects covered? |
| Interaction verification | Did the mock receive the contractual call? | Were pre-call calculations definitely right if matchers are too broad? |
| Mutation testing | Did tests detect a deliberate behavioral change in code? | Will every real-world bug be caught? |

**Mutation testing** creates slightly altered code versions called *mutants*: flipping conditions, swapping constants, deleting calls, changing arithmetic operators, and so on. Then tests run to see whether any test fails.

- **Killed mutant:** A test detects the change (fails in a way recognized by the mutation testing system).
- **Survived mutant:** Tests run against the mutant yet still pass; possibly due to insensitive assertions or unexercised cases.
- **No coverage / not exercised:** Tests never reach the mutated code; appropriate data or tests are missing.
- **Equivalent mutant:** Code changed yet observable behavior stays identical across all valid inputs; tests cannot distinguish them.
- **Timeout/error:** Outcomes needing individual inspection; not every timeout is proof of quality assertions.

A surviving mutant is a **signal to investigate**, not an automatic conclusion that tests are broken. We must inspect whether the change actually represents observable behavior that needs protection.

## 3. Workflow to Check "Logic Removed, Test Still Green"

```mermaid
flowchart TD
    A["Pick an important business rule"] --> B["Identify observable outcome/side effect"]
    B --> C["Run test suite on original code: must be green"]
    C --> D["Temporarily remove or break one piece of logic"]
    D --> E["Re-run relevant tests"]
    E --> F{"Did a test turn red?"}
    F -->|Yes| G["Inspect failure reason: contract assertion or secondary error?"]
    F -->|No| H["Missing coverage, discriminating data, or assertion?"]
    H --> I["Add test observing outcome/effect"]
    G --> J["Restore original code"]
    I --> J
    J --> K["Run original tests; confirm green again"]
```

**Never leave mutants in production.** This is a temporary experiment in a controlled test environment; always restore original code after each edit. Test **one fault at a time** so you know exactly which assertion guards which behavior.

### 3.1. Pick Data Capable of "Killing" Mutants

To test "VIP gets 10% off," do not use subtotal `0` or only test `REGULAR` customers. Data must create an **observable difference** between correct code and code missing the discount.

Example:

| Scenario | Right Calculation | If Discount Removed | Discriminates? |
| --- | ---: | ---: | --- |
| REGULAR, subtotal 200,000 | Discount 0 | Discount 0 | **No** |
| VIP, subtotal 200,000 | Discount 20,000 | Discount 0 | **Yes** |
| VIP, subtotal 9 | Discount 0 via truncation | Discount 0 | **No** |
| VIP, subtotal 999 | Discount 99 | Discount 0 | **Yes**, also tests truncation |

A test can pass right through the VIP branch and still miss a "remove discount" mutant if the input makes the valid discount equal 0. That is why **test data matters as much as assertions**.

## 4. Java 17 Business Example: Cart, Discount, and Payment

Let us build a self-contained example to evaluate unit test quality.

**Illustrative** rules:

- Cart has at least one line; customer ID and SKU must be non-blank.
- Each line's unit price and quantity must be positive.
- Merchandise subtotal equals the sum of unit price times quantity.
- `REGULAR` customers receive no discount; `VIP` customers receive 10% off, truncating fractional VND.
- Service asks the payment gateway to charge **the exact post-discount amount**.
- Returns a successful `CheckoutResult` only if the charge call does not throw.

These figures are for learning Mockito, not real retail policies.

### 4.1. Real Value Object: `CartLine`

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

Do not mock `CartLine.lineTotalVnd()`; doing so prevents catching the bug "omitted multiplying by quantity."

### 4.2. Real Aggregate: `Cart`

File `src/main/java/com/example/checkout/Cart.java`:

```java
package com.example.checkout;

import java.util.List;
import java.util.Objects;

public record Cart(String customerId, List<CartLine> lines) {
    public Cart {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }
        Objects.requireNonNull(lines, "lines");
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Cart must not be empty");
        }
        lines = List.copyOf(lines);
    }

    public long subtotalVnd() {
        long total = 0L;
        for (CartLine line : lines) {
            total = Math.addExact(total, line.lineTotalVnd());
        }
        return total;
    }
}
```

`Cart` runs real code: validates inputs, takes an immutable copy of the list, and sums line items. `List.copyOf` also rejects `null` elements. Tests can construct objects concisely via factories, provided factories construct **real objects**.

### 4.3. Real Domain Policy

File `src/main/java/com/example/checkout/CustomerTier.java`:

```java
package com.example.checkout;

public enum CustomerTier {
    REGULAR,
    VIP
}
```

File `src/main/java/com/example/checkout/DiscountPolicy.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class DiscountPolicy {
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

`DiscountPolicy` has no I/O or environment dependencies. Therefore, in service unit tests, pass `new DiscountPolicy()`, not `@Mock DiscountPolicy`. Standalone tests for invariants and discount rates should run the real policy too.

### 4.4. Two Ports with Distinct Responsibilities

File `src/main/java/com/example/checkout/CustomerTierPort.java`:

```java
package com.example.checkout;

public interface CustomerTierPort {
    CustomerTier tierOf(String customerId);
}
```

File `src/main/java/com/example/checkout/PaymentGateway.java`:

```java
package com.example.checkout;

public interface PaymentGateway {
    void charge(String customerId, long amountVnd);
}
```

In production, `CustomerTierPort` might query a repository; `PaymentGateway` might make an HTTP call. In service unit tests, Mockito replaces these two **I/O boundaries** to supply mock tiers and observe charge requests. The gateway interface uses a `void` method for lesson clarity; payment failures are simulated via exceptions.

### 4.5. Output and SUT

File `src/main/java/com/example/checkout/CheckoutResult.java`:

```java
package com.example.checkout;

public record CheckoutResult(
        long subtotalVnd,
        long discountVnd,
        long chargedVnd) {}
```

File `src/main/java/com/example/checkout/CheckoutService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutService {
    private final CustomerTierPort customerTierPort;
    private final PaymentGateway paymentGateway;
    private final DiscountPolicy discountPolicy;

    public CheckoutService(
            CustomerTierPort customerTierPort,
            PaymentGateway paymentGateway,
            DiscountPolicy discountPolicy) {
        this.customerTierPort =
                Objects.requireNonNull(customerTierPort, "customerTierPort");
        this.paymentGateway =
                Objects.requireNonNull(paymentGateway, "paymentGateway");
        this.discountPolicy =
                Objects.requireNonNull(discountPolicy, "discountPolicy");
    }

    public CheckoutResult checkout(Cart cart) {
        Objects.requireNonNull(cart, "cart");

        long subtotalVnd = cart.subtotalVnd();
        CustomerTier tier = Objects.requireNonNull(
                customerTierPort.tierOf(cart.customerId()),
                "Customer tier is missing");

        long discountVnd =
                discountPolicy.discountVnd(subtotalVnd, tier);
        long chargedVnd =
                Math.subtractExact(subtotalVnd, discountVnd);

        // This is a mandatory side effect of the checkout business operation.
        paymentGateway.charge(cart.customerId(), chargedVnd);

        return new CheckoutResult(
                subtotalVnd, discountVnd, chargedVnd);
    }
}
```

**Two distinct outcomes must be protected:**

1. **Calculation result:** `CheckoutResult` reflects exact subtotal, discount, and charged amount.
2. **Business interaction:** Payment gateway is actually asked to charge the right amount to the right customer.

Asserting only the return value can miss "deleted payment charge call." Verifying only the gateway with broad matchers can miss "miscalculated amount." Combining both assertions where required by the contract is stronger.

## 5. Weak Test: Well-Structured on the Surface, Fails to Kill Mutants

This is an **intentionally poor-quality test** for analysis; it compiles and runs, yet **is not an example to keep in a test suite**:

```java
@Test
void weakTestDoesNotProtectDiscountOrCharge() {
    Cart cart = new Cart("C-VIP", List.of(
            new CartLine("BOOK", 80_000L, 2),
            new CartLine("PEN", 20_000L, 2)));

    when(customerTierPort.tierOf("C-VIP"))
            .thenReturn(CustomerTier.VIP);

    CheckoutResult result = service.checkout(cart);

    assertNotNull(result);
    verify(customerTierPort).tierOf("C-VIP");
}
```

Assume this test sits in a class with `service`, mock ports, and appropriate JUnit/Mockito imports. The test keeps passing if:

- SUT replaces `discountVnd` with `0L` while still looking up tier.
- SUT deletes `paymentGateway.charge(...)` while still returning a result.
- SUT passes `subtotalVnd` instead of `chargedVnd` to the gateway.

Why? `assertNotNull(result)` checks zero numbers; `verify(customerTierPort)` only says **the tier port was called**, not **the VIP discount applied** or **the right amount was charged**.

### 5.1. An Even Weaker Test: Mocking the SUT Itself

```java
CheckoutService service = mock(CheckoutService.class);
when(service.checkout(any(Cart.class)))
        .thenReturn(new CheckoutResult(200_000L, 20_000L, 180_000L));

assertEquals(
        new CheckoutResult(200_000L, 20_000L, 180_000L),
        service.checkout(cart));
```

This is also **not recommended**: the test merely confirms Mockito returns the value declared by the test. Not a single business line of `CheckoutService` runs. The test can stay green even if the real implementation is completely deleted.

Do not mock the **unit under test** just to write assertions against stubbed methods on itself.

## 6. Strong Test: Independent Expected Values and Necessary Side-Effect Verification

Place `src/test/java/com/example/checkout/CheckoutServiceTest.java`. Example uses **Java 17, JUnit Jupiter, and Mockito**:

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
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock CustomerTierPort customerTierPort;
    @Mock PaymentGateway paymentGateway;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
                customerTierPort,
                paymentGateway,
                new DiscountPolicy()); // Use real policy.
    }

    private static Cart vipCart() {
        return new Cart("C-VIP", List.of(
                new CartLine("BOOK", 80_000L, 2),
                new CartLine("PEN", 20_000L, 2)));
    }

    @Test
    void chargesVipDiscountedTotalAndReturnsCorrectBreakdown() {
        when(customerTierPort.tierOf("C-VIP"))
                .thenReturn(CustomerTier.VIP);

        CheckoutResult actual = service.checkout(vipCart());

        // 80,000*2 + 20,000*2 = 200,000;
        // VIP discount 20,000, amount to charge 180,000.
        assertEquals(
                new CheckoutResult(200_000L, 20_000L, 180_000L),
                actual);
        verify(paymentGateway).charge("C-VIP", 180_000L);
    }

    @Test
    void doesNotDiscountRegularCustomer() {
        Cart cart = new Cart("C-REG", List.of(
                new CartLine("BOOK", 75_000L, 2)));
        when(customerTierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);

        CheckoutResult actual = service.checkout(cart);

        assertEquals(
                new CheckoutResult(150_000L, 0L, 150_000L),
                actual);
        verify(paymentGateway).charge("C-REG", 150_000L);
    }

    @Test
    void calculatesVipDiscountWithTruncatedFraction() {
        Cart cart = new Cart("C-EDGE", List.of(
                new CartLine("PEN", 999L, 1)));
        when(customerTierPort.tierOf("C-EDGE"))
                .thenReturn(CustomerTier.VIP);

        CheckoutResult actual = service.checkout(cart);

        // 10% * 999 = 99.9 VND -> truncate fractional VND to 99 VND.
        assertEquals(
                new CheckoutResult(999L, 99L, 900L),
                actual);
        verify(paymentGateway).charge("C-EDGE", 900L);
    }

    @Test
    void propagatesChargeFailureInsteadOfReturningSuccess() {
        when(customerTierPort.tierOf("C-VIP"))
                .thenReturn(CustomerTier.VIP);
        doThrow(new IllegalStateException("Payment unavailable"))
                .when(paymentGateway)
                .charge("C-VIP", 180_000L);

        IllegalStateException error =
                assertThrows(IllegalStateException.class,
                        () -> service.checkout(vipCart()));

        assertEquals("Payment unavailable", error.getMessage());
        verify(paymentGateway).charge("C-VIP", 180_000L);
    }

    @Test
    void doesNotChargeWhenTierLookupFails() {
        when(customerTierPort.tierOf("C-VIP"))
                .thenThrow(new IllegalStateException("Tier service down"));

        assertThrows(IllegalStateException.class,
                () -> service.checkout(vipCart()));

        verifyNoInteractions(paymentGateway);
    }
}
```

### 6.1. Which Test Catches Which Fault?

| Deliberately Introduced Fault | Affected Test | Detecting Assertion |
| --- | --- | --- |
| Remove all VIP discounts | `chargesVipDiscountedTotal...` | `CheckoutResult` expects 20,000 discount |
| Charge subtotal instead of post-discount total | `chargesVipDiscountedTotal...` | `verify(...).charge("C-VIP", 180_000L)` |
| Delete `paymentGateway.charge(...)` call | Success tests and gateway-error test | `verify(...)` fails; `assertThrows(...)` fails if not called |
| Swap REGULAR and VIP | `doesNotDiscountRegularCustomer` | Expects 0 discount and 150,000 charged |
| Round up instead of truncating | `calculatesVipDiscountWithTruncatedFraction` | Expects 99 discount and 900 charged |
| Swallow gateway error | `propagatesChargeFailure...` | `assertThrows(...)` fails if SUT catches it |
| Still charge when tier lookup fails | `doesNotChargeWhenTierLookupFails` | `verifyNoInteractions(paymentGateway)` |

This is an **expectation table of fault-detection capability**, not an executed mutation testing report. Conclusions should be verified by running real tests in the project during QA/build steps.

### 6.2. Why Are Both Output and Interaction Needed?

`CheckoutResult` is returned data; `PaymentGateway.charge(...)` is a side effect. The SUT can compute the right result while skipping the side effect, or call the gateway once with the **wrong amount**. Two assertion kinds protect two distinct halves of the contract.

Still, there is no need to verify how many times helpers like `cart.subtotalVnd()` or `discountPolicy.discountVnd(...)` ran. Just ensure real code executes and outcomes are right. Verifying pure helpers step by step only locks tests to implementation style.

## 7. Keep Domain Logic Real: Tests Protect Both Invariants and Math

Relying solely on service tests can leave constructor or boundary-calculation bugs lacking discriminating data. We can write domain tests **without Mockito**.

File `src/test/java/com/example/checkout/CartAndDiscountPolicyTest.java`:

```java
package com.example.checkout;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CartAndDiscountPolicyTest {
    @Test
    void lineTotalMultipliesUnitPriceByQuantity() {
        assertEquals(30_000L,
                new CartLine("PEN", 10_000L, 3).lineTotalVnd());
    }

    @Test
    void subtotalAddsEveryLine() {
        Cart cart = new Cart("C-1", List.of(
                new CartLine("A", 25_000L, 3),
                new CartLine("B", 10_000L, 2)));

        assertEquals(95_000L, cart.subtotalVnd());
    }

    @Test
    void rejectsNonPositiveQuantity() {
        assertThrows(IllegalArgumentException.class,
                () -> new CartLine("PEN", 10_000L, 0));
    }

    @Test
    void rejectsEmptyCart() {
        assertThrows(IllegalArgumentException.class,
                () -> new Cart("C-1", List.of()));
    }

    @Test
    void doesNotExposeMutableInputList() {
        List<CartLine> source = new ArrayList<>();
        source.add(new CartLine("A", 10_000L, 1));
        Cart cart = new Cart("C-1", source);

        source.add(new CartLine("B", 20_000L, 1));

        assertEquals(10_000L, cart.subtotalVnd());
        assertEquals(1, cart.lines().size());
    }

    @Test
    void discountPolicyKeepsRegularAndDiscountsVip() {
        DiscountPolicy policy = new DiscountPolicy();

        assertEquals(0L,
                policy.discountVnd(200_000L, CustomerTier.REGULAR));
        assertEquals(20_000L,
                policy.discountVnd(200_000L, CustomerTier.VIP));
        assertEquals(99L,
                policy.discountVnd(999L, CustomerTier.VIP));
    }
}
```

If someone removes the `quantity <= 0` check in `CartLine`, `rejectsNonPositiveQuantity` turns red. If quantity multiplication or line summation is dropped, concrete expected numbers differ.

**Never use Mockito to fake the very domain output under test.** Mocking `CartLine` and stubbing `lineTotalVnd()` lets a multiplication bug live on while tests pass.

## 8. Step-by-Step Logic-Removal Experiments (Negative Controls)

Once baseline tests are green, you can introduce a **temporary, isolated** fault to verify sensitivity.

### Experiment A — Remove the Discount Step

In `CheckoutService.checkout(...)`, temporarily replace:

```java
long discountVnd =
        discountPolicy.discountVnd(subtotalVnd, tier);
```

with:

```java
// INTENTIONAL MUTANT, solely to test suite sensitivity:
long discountVnd = 0L;
```

Prediction:

- Weak tests using `assertNotNull(result)` and `verify(tierPort)` can stay green.
- The VIP test expecting `discountVnd = 20_000L` must turn red.
- The REGULAR test expecting `discountVnd = 0L` cannot distinguish this mutant; that is normal.

Do not turn one mutant into a blanket rule: the goal is confirming **tests protect VIP behavior properly**.

### Experiment B — Delete the Payment Interaction

In the SUT, temporarily remove:

```java
paymentGateway.charge(cart.customerId(), chargedVnd);
```

If a test checks only `CheckoutResult`, the SUT can still return the right object and pass. Yet a test with:

```java
verify(paymentGateway).charge("C-VIP", 180_000L);
```

must fail because the call never occurred. In the `doThrow(...)` test, `assertThrows(...)` also fails if the gateway is no longer invoked.

**Note:** Under strict stubbing, deleting the call may also trigger `UnnecessaryStubbingException` for the gateway error stub. That is a secondary signal. A good suite should still assert **required side effects**, not rely solely on unused-stub errors.

### Experiment C — Change the Amount Sent to the Gateway

Temporarily change:

```java
paymentGateway.charge(cart.customerId(), chargedVnd);
```

to:

```java
paymentGateway.charge(cart.customerId(), subtotalVnd);
```

A test using only `verify(paymentGateway).charge(anyString(), anyLong())` struggles to catch this. A test verifying exact `180_000L` in the VIP scenario must fail. That is why broad argument matchers are not the best default at every boundary.

### Experiment D — Remove Quantity Validation

In `CartLine`, remove the `quantity <= 0` validation branch. `rejectsNonPositiveQuantity` must fail. Tests constructing only valid carts will not notice the change.

### Experiment E — Drop Multiplication by Quantity

Change:

```java
return Math.multiplyExact(unitPriceVnd, quantity);
```

to:

```java
return unitPriceVnd;
```

A test using `quantity = 1` will not distinguish the two implementations; a test with `quantity = 3` must fail. This is a classic case of **test data not discriminating a mutant**, even though the line was covered.

### Experiment F — Swap VIP/REGULAR Conditions

In `DiscountPolicy`, swap the results of the two `switch` branches. With tests covering both VIP and REGULAR data, the change must be caught.

**Run only one experiment at a time**; then restore proper code and confirm all tests are green before trying the next experiment.

## 9. Mutant and Assertion-Gap Matrix

| Hypothetical Mutant | Weak Test That Could Stay Green | Test/Input to Add |
| --- | --- | --- |
| `discountVnd = 0` | Asserts non-null only; tests REGULAR only | VIP with sizable subtotal, independent expected discount/total |
| Remove `paymentGateway.charge(...)` | Asserts return value only | Verify charge request at gateway |
| Charge subtotal instead of post-discount amount | `verify(...anyLong())` | Verify exact VIP charged amount |
| Omit adding second cart line | Single-line cart only | Two-line cart, independent expected subtotal |
| Omit multiplying by quantity | Uses `quantity = 1` only | Quantity greater than 1 |
| Omit quantity validation | Valid data only | `assertThrows` for 0 and negative values |
| Round discount up | Subtotals divisible by 10 only | VIP subtotal 999, expected 99 |
| Swallow gateway failure | Happy-path tests only | `doThrow(...)` and `assertThrows` |
| Look up fixed customer ID | Uses `anyString()` and one ID | Multiple IDs, stub/verify concrete arguments |
| Send charge twice | `verify(atLeastOnce())` only | `verify(gateway).charge(...)` when contract is exactly once |

This table separates **data gaps** from **oracle gaps** (how the test decides pass/fail). Strong assertions paired with data that triggers no difference still fail to kill mutants; conversely, good data paired with weak assertions still fails to catch bugs.

## 10. What Does "Mutation Score" Tell You — and What Does It Not?

One way to summarize mutation testing results is the **mutation score**: the percentage of meaningful mutants detected by tests within the scored mutant set. How equivalent mutants, uncovered lines, compile errors, and timeouts are excluded varies by tool and configuration; therefore **always read the specific report's definitions** before comparing percentages.

Hypothetical example: if a report counts 20 scored mutants, 15 are killed and 5 survive, then:

\[
\text{Mutation score} = \frac{15}{20}\times 100\% = 75\%.
\]

The number 75% **is not a universal standard** and does not prove tests catch 75% of real bugs. It indicates 5 places worth investigating, prioritizing mutants touching critical business behaviors like pricing, payment confirmation, or access control.

When inspecting a surviving mutant, ask:

1. Did the code edit **change observable behavior** on valid inputs?
2. Does any test actually execute that branch/method?
3. Does existing data make outcomes differ between original and mutant?
4. Do tests assert the contractual outcome or interaction?
5. Is this an **equivalent mutant** or dead code no longer needed?
6. If a new test is needed, at **which layer** should it sit to test the right responsibility?

Do not chase scores by adding tests checking every implementation detail. Some mutants lack business significance or demand overly brittle tests. Focus on **risk and real regression detection**.

## 11. Combining Mutation Testing with Mockito

In Java projects using tools like PIT, the usual flow is:

1. Run the baseline unit test suite and ensure all pass.
2. Select key business classes (e.g. `DiscountPolicy` and `CheckoutService`).
3. Let the tool generate mutants using supported mutators.
4. Run targeted tests against mutants; inspect killed/survived/no-coverage results.
5. Inspect surviving mutants; add assertions or data scenarios where genuinely warranted.
6. Re-run original tests and mutation tests to verify improvement.

Task names, plugin config, mutator sets, and JUnit/Mockito compatibility vary by version; consult tool documentation and your project's dependency management. This lesson explains **principles and workflow**, without assuming PIT was run or claiming an observed mutation score.

### 11.1. Do Not Let a "Killed Mutant" Mask a Test Failing for the Wrong Reason

For instance, a test fails with a `NullPointerException` in setup when a mutant drops returning an object, while the requirement meant protecting "charged the exact amount." Mutation reports may mark the mutant killed, yet **oracle quality still needs review**.

Prefer direct assertions:

```java
assertEquals(
        new CheckoutResult(200_000L, 20_000L, 180_000L),
        result);
verify(paymentGateway).charge("C-VIP", 180_000L);
```

instead of relying on an indirect setup crash. A solid test clearly states **which contract was violated**, not merely causing red execution by accident.

### 11.2. Strict Stubbing Helps, Yet Does Not Replace Assertions

Mockito's `STRICT_STUBS` mode helps catch unused stubs and argument mismatches in applicable scenarios. If you delete a line calling a port, strict stubbing may flag an unused stub. Yet it does not answer:

> If the SUT still calls the port, yet misuses the return value or miscalculates the amount, which assertion fails?

In the VIP example, only exact amount assertions and accurate gateway interaction checks fully protect the contract.

## 12. Test Patterns That Commonly Let Mutants Survive

| Anti-Pattern | Why Omitted Logic Goes Undetected | Improvement |
| --- | --- | --- |
| Only `assertNotNull(...)` | Object exists yet inner data is wrong | Assert concrete values |
| Only `assertDoesNotThrow(...)` | Business logic can be deleted without throwing | Assert outcomes/side effects |
| Test with zero assertions | Only proves code did not crash | Write contract-based oracles |
| Mock the SUT itself | Real business code never runs | Create real SUT; mock collaborators |
| Mock `DiscountPolicy` | Treats discount as test-declared data | Use real policy and real domain data |
| `verify(port)` without asserting output | Port called yet return value misused | Assert returned amounts/data |
| `verify(gateway).charge(anyString(), anyLong())` | Cannot detect wrong ID/amount | Verify concrete args when contractual |
| Expected computed using same algorithm | Test and SUT can share the exact same bug | Write expected numbers independently from specs |
| Test only one customer tier | Leaves other branch unguarded | Cover both REGULAR and VIP scenarios |
| Test only `quantity = 1` | Dropping quantity multiplication has no effect | Add quantity 2/3 and multiple lines |
| Skip error paths | Removing exception handling stays green | Simulate errors and assert contract |
| Mark every stub `lenient()` | Suppresses unused-stub signals | Stub per test; preserve strictness |
| Use `verifyNoMoreInteractions(...)` everywhere | Tests become brittle when implementation changes | Verify only contractual effects |

### 12.1. "Assert Exact Numbers" Does Not Mean Copying the Algorithm

Avoid:

```java
long expectedDiscount =
        new DiscountPolicy().discountVnd(cart.subtotalVnd(), CustomerTier.VIP);
assertEquals(expectedDiscount, actual.discountVnd());
```

because the test computes expected using the **very code** under test. If the policy is broken, both expected and actual change together.

Use values computed independently from the specification:

```java
assertEquals(20_000L, actual.discountVnd());
assertEquals(180_000L, actual.chargedVnd());
```

For complex rules, expected values can come from domain-expert-approved example tables or an independent reference model — never copy/pasting the implementation itself.

### 12.2. `ArgumentCaptor` Only Helps If the Test Truly Inspects Payloads

Instead of `verify(paymentGateway).charge("C-VIP", 180_000L)`, you can capture the argument:

```java
ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

verify(paymentGateway).charge(eq("C-VIP"), amountCaptor.capture());

assertEquals(180_000L, amountCaptor.getValue());
```

This illustrates the API and requires importing `org.mockito.ArgumentCaptor`, static importing `org.mockito.ArgumentMatchers.eq`, and `assertEquals`. For a simple primitive `long`, direct verification is shorter; captors are more useful for multi-field payloads.

Never use a captor and then only `assertNotNull(captor.getValue())` — that is the same weak assertion in a different disguise.

## 13. Check Whether Tests Are Locked to Implementation Details

A test symmetric to logic removal:

- **Faulty behavior change:** Tests **should turn red**.
- **Behavior-preserving refactor:** Tests **should stay green**.

For instance, replacing the loop in `Cart.subtotalVnd()` with an equivalent summation algorithm **still preserving overflow protection**, or extracting fee calculation to a private method, should not require changing outcome assertions or gateway verifications. Conversely, changing the algorithm in a way that drops multiplying by quantity must turn tests red.

Tests too tightly coupled to internal calls turn red on valid refactors; tests too loose stay green when business logic vanishes. High quality sits in the middle: **sensitive to bugs, stable across implementation changes that keep contracts intact**.

| Change | Expected Test Outcome |
| --- | --- |
| Replace `for` with an equivalent summation | **Green** |
| Rename a private helper | **Green** |
| Extract `DiscountPolicy` into an equivalent pure function | **Green**, if outputs match |
| Remove VIP discount | **Red** |
| Remove gateway charge | **Red** |
| Charge right amount to wrong customer ID | **Red** |
| Remove quantity validation | **Red** in domain test |
| Add internal logging | **Green**, if behavior unchanged |

## 14. Do Not Use Mockito Unit Tests to Claim Adapters Are Tested

The tests above mock `CustomerTierPort` and `PaymentGateway` because the target is `CheckoutService` behavior. They **do not prove**:

- The real repository queries the right customer, JPA mappings are right, or schema matches.
- The HTTP adapter builds the right URL, headers, JSON, and interprets provider error codes.
- The real provider receives and completes payments or transactions commit.

To protect those responsibilities, test at the right layer:

- **Domain unit tests:** real domain objects, invariants, policies, and math.
- **Service unit tests:** real service, mocked external ports, asserting contractual outputs/effects.
- **Adapter tests:** real adapter against a controlled test DB or HTTP test server.
- **Integration/contract tests:** verify collaboration with corresponding database/schema/provider where needed.

Do not force a mocked `PaymentGateway` to prove real HTTP requests were sent; it only records mock invocations. Yet removing payment side-effect verification from service tests loses detection of "omitted payment." Each layer protects a distinct contract.

## 15. Practice Exercises

1. **False-green test.** Write a test using only `assertNotNull(service.checkout(cart))`. Remove `paymentGateway.charge(...)` in the SUT and explain why the test can still pass.
2. **Kill the discount mutant.** Temporarily set `discountVnd = 0L`. Add concrete VIP expected values `CheckoutResult(200_000, 20_000, 180_000)` so the test catches the change.
3. **Check charge amount.** Pass `subtotalVnd` instead of `chargedVnd` to the gateway. Compare `verify(...anyLong())` against `verify(...180_000L)`.
4. **Quantity other than 1.** Change `lineTotalVnd()` to return unit price without multiplying by quantity. Construct data with quantity 3 and expected 30,000 so the test turns red.
5. **Removed validation.** Remove `quantity <= 0` from `CartLine`'s constructor. Write `assertThrows` for zero and negative quantities without Mockito.
6. **Boundary condition.** For VIP subtotal 999, verify discount 99. Try a round-up mutant and explain why subtotals divisible by 10 fail to distinguish them.
7. **Error path.** Mock the gateway to throw `IllegalStateException("Payment unavailable")`. Delete the gateway call or swallow the exception; identify which assertion must fail.
8. **Build your own mutant matrix.** Pick a service with at least two branches and one side effect. List five deliberate changes, discriminating data, and required assertions.
9. **Evaluate a surviving mutant.** A mutant alters code yet all tests pass. Distinguish missing coverage, weak expected values, non-discriminating inputs, and equivalent mutants.
10. **Safe refactor.** Change the subtotal summation implementation while keeping output, invariants, and overflow semantics. Verify tests stay green; eliminate verifications of non-contractual private/helper calls.

### Quality Checklist Before Finishing

- [ ] I understand a passing test does not prove all business logic works.
- [ ] I can name a specific faulty change that **must turn the test red**.
- [ ] Tests run the real SUT and domain policies; mocks replace only boundaries needing control.
- [ ] I choose data that separates right code from code missing logic.
- [ ] I assert concrete expected numbers independent of implementation.
- [ ] I verify mandatory side effects using accurate arguments when needed.
- [ ] I have tests for opposite branches, error paths, and key boundary values.
- [ ] I understand line/branch coverage does not replace mutation testing.
- [ ] I investigate surviving mutants rather than chasing a context-free score.
- [ ] I never leave temporary mutants in source code after experiments.
- [ ] I avoid `verifyNoMoreInteractions` and overly broad matchers that cause false confidence.
- [ ] Tests stay green under valid refactors and turn red under contract-breaking bugs.

**Key takeaway:** A quality test must be able to **catch important business logic being removed or broken**, rather than merely achieving coverage or stepping through methods. Use Mockito to control external dependencies, keep domain logic running for real, derive expected values from requirements, and verify boundary side effects when needed. Practice removing logic intentionally, observe which tests turn red and which stay green, and add missing assertions or discriminating data. At the same time, ensure contract-preserving refactors do not break tests: that is how to raise test quality over the long run.
