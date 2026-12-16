# Why Default Values Can Cause Tests to Pass for the Wrong Reason

## Learning objectives

When using Mockito to isolate dependencies in Java unit tests, a test showing **green (PASS)** does not guarantee it verified the right business behavior. In particular, an **unstubbed mock** still returns type-valid values. If that value happens to match what the test expects, the test can PASS **without proving that the logic under test works**.

In the *Default Behavior* chapter of the module on test doubles and Mockito practice, this lesson focuses on scenarios prone to **false positives**: tests passing due to default mock behavior, calling a mock instead of the real object by mistake, or assertions that fail to protect requirements. After this lesson, you can:

- Recognize the values Mockito typically returns when unstubbed.
- Explain why a test can PASS without executing the intended business branch.
- Distinguish **stubbing to set up data** from **assertions/verify to check outcomes**.
- Write tests covering happy paths, failure paths, and boundary values to avoid missing bugs.
- Use `verify`, argument matchers, and interaction checks in moderation, reducing brittle tests on refactoring.
- Introduce an intentional faulty change to check whether tests detect the difference.

## 1. What does Mockito do when you have not stubbed a method?

By default, a Mockito mock normally uses the `RETURNS_DEFAULTS` mechanism. When an unstubbed method is invoked, Mockito **does not run real logic** and supplies a default answer matching the return type.

| Method return type | Common value on an unstubbed mock | Example |
|---|---|---|
| `boolean` | `false` | `gateway.approved()` |
| `int`, `long`, `double`... | `0`, `0L`, `0.0`... | `stock.availableUnits(sku)` |
| Standard reference types | `null` | `repository.loadEntity(id)` |
| `Optional<T>` | `Optional.empty()` | `repository.findById(id)` |
| Collections/streams supported by Mockito | Empty collection/stream | `repository.findAll()` |
| `void` | Performs no real operation | `notifier.send(...)` |

These are common examples under Mockito's default configuration; **do not assume every reference type returns `null`**. Collections, `Optional`, certain wrappers, and custom `default Answer` configurations can behave differently. If a test depends on a specific rule, check the Mockito version and mock configuration in use.

Self-contained example:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

interface CatalogGateway {
    int count();
    boolean active();
    Optional<String> findName(String code);
    List<String> allNames();
    String loadRawName(String code);
    void refresh();
}

class MockitoDefaultsTest {
    @Test
    void illustratesUnstubbedAnswers() {
        CatalogGateway catalog = mock(CatalogGateway.class);

        assertEquals(0, catalog.count());
        assertFalse(catalog.active());
        assertEquals(Optional.empty(), catalog.findName("SKU-1"));
        assertTrue(catalog.allNames().isEmpty());
        assertNull(catalog.loadRawName("SKU-1"));
        catalog.refresh(); // Does not run a real implementation of refresh().
    }
}
```

The test above mainly **illustrates Mockito** and does not verify any business rule. `assertEquals(0, catalog.count())` passing only proves the mock defaults to `0`; it does not prove the system counted products accurately.

> **Foundational rule:** mocks are tools to create a controllable input environment. If the goal is to test `OrderService`, you must call **a real `OrderService` object**; mock dependencies such as `OrderRepository` or `PaymentGateway` when needed.

## 2. Main example: `false` appears without any inventory set up

Suppose an ordering system only accepts reservations when inventory has sufficient units. We have this contract:

- Requested quantity must be greater than `0`.
- If inventory has **at least** the requested quantity, return `true`.
- If inventory has less than the requested quantity, return `false`.

**Java 17+ code under test:**

```java
interface StockGateway {
    int availableUnits(String sku);
}

final class ReservationPolicy {
    private final StockGateway stock;

    ReservationPolicy(StockGateway stock) {
        this.stock = stock;
    }

    boolean canReserve(String sku, int requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException("requested must be positive");
        }
        return stock.availableUnits(sku) >= requested;
    }
}
```

### A weak test that still PASSES

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;

class WeakReservationPolicyTest {
    @Test
    void rejectsReservation() {
        StockGateway stock = mock(StockGateway.class);
        ReservationPolicy policy = new ReservationPolicy(stock);

        // Did not set up how many units are in stock.
        boolean allowed = policy.canReserve("SKU-7", 3);

        assertFalse(allowed);
    }
}
```

The actual execution path of the test is:

1. `policy.canReserve("SKU-7", 3)` calls `stock.availableUnits("SKU-7")`.
2. `stock` is a mock and its `int` method is **unstubbed**, so Mockito returns `0`.
3. `0 >= 3` is `false`, so `assertFalse(allowed)` PASSES.

This test checks an outcome, yet **it does not show that stock data for the scenario was intentionally arranged**. Worse, if someone breaks the logic to `return false;` for every request, the test above **still PASSES**. It does not protect the requirement "when enough stock exists, reservation must be allowed."

```diff
- return stock.availableUnits(sku) >= requested;
+ return false; // Intentional bug: every request is rejected.
```

This is an example of **a test passing for the wrong reason**: it demonstrates a single rejection while the system must distinguish sufficient from insufficient stock.

## 3. Fixing the test: state input data and required behavior explicitly

Use Mockito `@Mock` and JUnit 5 `MockitoExtension` to isolate inventory, then stub **genuinely meaningful values for each scenario**:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationPolicyTest {
    @Mock StockGateway stock;

    @Test
    void allowsReservationWhenEnoughUnitsExist() {
        when(stock.availableUnits("SKU-7")).thenReturn(5);
        ReservationPolicy policy = new ReservationPolicy(stock);

        boolean allowed = policy.canReserve("SKU-7", 3);

        assertTrue(allowed);
    }

    @Test
    void rejectsReservationWhenUnitsAreInsufficient() {
        when(stock.availableUnits("SKU-7")).thenReturn(2);
        ReservationPolicy policy = new ReservationPolicy(stock);

        boolean allowed = policy.canReserve("SKU-7", 3);

        assertFalse(allowed);
    }

    @Test
    void allowsReservationAtExactStockBoundary() {
        when(stock.availableUnits("SKU-7")).thenReturn(3);
        ReservationPolicy policy = new ReservationPolicy(stock);

        assertTrue(policy.canReserve("SKU-7", 3));
    }

    @Test
    void rejectsInvalidQuantityBeforeConsultingStock() {
        ReservationPolicy policy = new ReservationPolicy(stock);

        assertThrows(
            IllegalArgumentException.class,
            () -> policy.canReserve("SKU-7", 0)
        );
        verifyNoInteractions(stock);
    }
}
```

Now the tests separate four requirements: **sufficient**, **insufficient**, **exact boundary**, and **invalid input**. Changing the logic to `return false;` makes the "enough units" and "exact boundary" tests FAIL. Changing `>=` to `>` makes the "exact boundary" test FAIL. Removing invalid-quantity validation lets the last test catch the discrepancy in exception or unwanted invocation.

Note:

- `when(stock.availableUnits("SKU-7")).thenReturn(5)` is **stubbing (Arrange)**: specifying how the mock responds.
- `assertTrue(allowed)` is an **assertion (Assert)**: specifying what outcome the business logic must produce.
- `verifyNoInteractions(stock)` in the invalid-input case protects a **meaningful contract**: do not query inventory when the request fails validation.

In the remaining success/failure tests, `verify(stock).availableUnits("SKU-7")` is not mandatory if the return value already proves the required rule. Checking too many incidental calls makes tests brittle when implementation changes while the contract stays intact.

## 4. `Optional.empty()` can make exception tests pass for the wrong reason

Suppose business logic checks order status and must throw an error when not found:

```java
import java.util.NoSuchElementException;
import java.util.Optional;

record Order(String id, boolean paid) {}

interface OrderRepository {
    Optional<Order> findById(String id);
}

final class OrderStatusService {
    private final OrderRepository orders;

    OrderStatusService(OrderRepository orders) {
        this.orders = orders;
    }

    boolean isPaid(String id) {
        Order order = orders.findById(id)
            .orElseThrow(() -> new NoSuchElementException("Order missing: " + id));
        return order.paid();
    }
}
```

The following test **PASSES without explicitly setting up "order does not exist"**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;

import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class WeakOrderStatusTest {
    @Test
    void reportsMissingOrder() {
        OrderRepository repository = mock(OrderRepository.class);
        OrderStatusService service = new OrderStatusService(repository);

        assertThrows(
            NoSuchElementException.class,
            () -> service.isPaid("ORD-9")
        );
    }
}
```

Mockito returns `Optional.empty()` for the unstubbed `repository.findById("ORD-9")`, so `orElseThrow(...)` throws the expected exception type. On the surface, the test verified the missing-order case; yet if the code is altered to look up **a different ID**, the mock still returns empty and the test still PASSES:

```diff
- Order order = orders.findById(id)
+ Order order = orders.findById("WRONG-ID")
      .orElseThrow(() -> new NoSuchElementException("Order missing: " + id));
```

If **looking up the exact requested ID** is part of the contract, we must arrange the scenario and verify the interaction in the right place:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.NoSuchElementException;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class ExplicitMissingOrderTest {
    @Test
    void usesRequestedIdAndReportsMissingOrder() {
        OrderRepository repository = mock(OrderRepository.class);
        when(repository.findById("ORD-9")).thenReturn(Optional.empty());
        OrderStatusService service = new OrderStatusService(repository);

        assertThrows(
            NoSuchElementException.class,
            () -> service.isPaid("ORD-9")
        );
        verify(repository).findById("ORD-9");
    }
}
```

An additional test for an **existing order** should stub `Optional.of(new Order("ORD-9", true))` and `assertTrue(service.isPaid("ORD-9"))`, so an implementation that always throws is caught.

**Why not use `verify(repository).findById(anyString())`?** That matcher only checks that some string was passed; it will not catch `"WRONG-ID"`. When the ID is part of the contract, check the exact value or use `eq("ORD-9")`.

## 5. Mocking the SUT itself by mistake: test passes even though real logic never ran

Another mistake is mocking **the class under test** and comparing against default return values:

```java
class DiscountCalculator {
    int discount(int subtotal) {
        return subtotal / 10;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import org.junit.jupiter.api.Test;

class WeakDiscountCalculatorTest {
    @Test
    void incorrectlyTestsMockInsteadOfProductionLogic() {
        DiscountCalculator calculator = mock(DiscountCalculator.class);

        assertEquals(0, calculator.discount(1_000));
    }
}
```

The test PASSES because `discount(...)` on an unstubbed mock defaults to `0`. The real method **must return `100`**, yet it was never called once. A proper test must instantiate the real SUT:

```java
@Test
void calculatesTenPercentDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(100, calculator.discount(1_000));
}
```

Only when a class has hard-to-isolate dependencies should you mock **those dependencies**. For instance, a real `CheckoutService` is passed `@Mock PaymentGateway`; you do not `@Mock CheckoutService` to test checkout algorithms.

## 6. Returning defaults is not "real behavior has been proven"

Beyond `0` and `false`, two frequently misunderstood cases are **empty collections** and **`void` methods**.

**Empty collections:** mocking `ProductRepository.findAll()` to return an empty list can let `assertTrue(service.listProducts().isEmpty())` PASS. That outcome does not prove the service filters, sorts, or authorizes properly; tests need input data that exercises those branches (for example, at least one permitted product and one disallowed product).

**`void` does nothing:** a mock of `Notifier.send(...)` does not send real emails or write to the network. `verify(notifier).send("an@example.com", "READY")` only proves **the SUT requested sending** with the checked arguments; **it does not prove the email was delivered**. Integration tests for the email-sending adapter verify actual connection and delivery.

| Situation | What `PASS` can prove | What has NOT been proven |
|---|---|---|
| `assertFalse(...)` after mocking an unstubbed `boolean` | SUT outputs `false` under default mock conditions | Whether the SUT handles the `true` case properly |
| `assertEquals(0, ...)` with an `int` mock | The value `0` matches expectation | Whether the right numeric source was used |
| `assertThrows(...)` with default `Optional.empty()` | Missing-data branch raises exception | Whether the right ID was queried and existing data is handled |
| `verify(notifier).send(...)` | The invocation was recorded | Whether a real email was sent successfully |
| Stubbing many methods without asserting | How the mock configuration was declared | Final business behavior |

## 7. Does Mockito strict stubbing automatically prevent tests from passing for the wrong reason?

When using `@ExtendWith(MockitoExtension.class)`, Mockito has a **strict stubbing** mechanism that detects certain unused stubs and certain cases where call arguments differ from declared stubs, depending on version and configuration. For example, if a test stubs `findById("ORD-9")` while code calls `findById("WRONG-ID")`, a mismatch or unused stub may be reported.

However, strict stubbing **does not replace assertions**:

- A mock with **no stubs at all** returning `0`, `false`, or `Optional.empty()` can still let weak assertions PASS.
- A properly used stub where the SUT miscalculates still needs assertions on the **outcome** to be caught.
- Casually using `lenient()` to hide warnings can make test setup mistakes harder to spot.

Treat strict stubbing as a fixture-quality safeguard; the source of business verification remains **what the test itself asserts/verifies**.

### Are `RETURNS_SMART_NULLS` and `RETURNS_DEEP_STUBS` silver bullets?

Mockito lets you specify a different `Answer` when creating a mock (such as `mock(MyType.class, RETURNS_SMART_NULLS)`). `RETURNS_SMART_NULLS` can provide more traceable messages for certain unstubbed calls leading to `null`; it **does not** prove the test checks the right requirement. `RETURNS_DEEP_STUBS` helps stub deep call chains, yet it can make tests depend heavily on object structure and hard to maintain when refactoring. Use these modes only for clear reasons; the primary solution remains **designing testable dependencies and explicitly describing each scenario**.

## 8. Injecting an intentional bug to evaluate whether tests catch defects

One way to verify that tests genuinely protect a contract is to introduce **a deliberate bug** in a practice copy or temporary branch, rerun tests, and then revert:

```diff
// ReservationPolicy.canReserve(...)
- return stock.availableUnits(sku) >= requested;
+ return stock.availableUnits(sku) > requested;
```

If the test suite only checks `availableUnits = 5` and `requested = 3`, both expressions yield `true`: the mutant **survives**. A test at the boundary `availableUnits = 3`, `requested = 3` expects `true` on the correct code yet gets `false` on the mutated code, and therefore **FAILS**.

Another check is changing the expression to `return false;`. If `allowsReservationWhenEnoughUnitsExist()` fails, you know the test protects at least one success case.

Steps to perform:

1. Run the tests on the valid code and confirm PASS.
2. Modify **just one small rule** so the code still compiles and expected behavior changes.
3. Run the tests, find the **business assertion** that fails, and explain why.
4. If tests still PASS, examine whether your data and assertions exercise the differing case.
5. **Restore the valid code**, rerun tests, and ensure PASS before finishing.

A FAIL caused by a compilation error or test setup issue does not prove the test catches behavioral defects. Conversely, not every surviving mutant indicates a weak test: some changes are **behaviorally equivalent** across the entire valid input domain.

## 9. Workflow for writing tests that do not rely on default-value luck

When testing a service with mocks, ask three questions:

1. **Arrange – What is the source data?** For each dependency call affecting the result, decide whether the test is intentionally using a stub, a fake, or a deliberately chosen default case. Do not treat accidental `0` or `empty` as declared data.
2. **Act – Which object is running?** The object holding the logic you want to test must be the **real SUT**. Mocks are mainly for repositories, gateways, clients, and hard-to-control boundaries.
3. **Assert – If the rule is broken, which statement turns red?** Check business outcomes or state. Only verify invocations, call counts, or arguments when **that interaction itself is the contract to protect**.

Practice checklist:

| Check question | Example of clear evidence |
|---|---|
| Did the test set up complete meaningful conditions? | `when(stock.availableUnits("SKU-7")).thenReturn(5)` |
| Does the test cover both positive and negative cases? | `assertTrue` when sufficient stock, `assertFalse` when insufficient |
| Does the test check important boundaries? | `availableUnits == requested` |
| Does the SUT run real logic? | `new ReservationPolicy(stock)` |
| Are broad matchers overused? | Use `eq("SKU-7")` if exact SKU is part of the contract |
| Does verification protect external behavior? | `verifyNoInteractions(stock)` on invalid input |
| Does the test catch an intentional defect? | Changing `>=` to `>` causes the boundary test to FAIL |

There is no need to force every test to contain every type of assertion. Value-returning tests may only need `assertEquals` or `assertTrue`; interaction-focused tests can use `verify`. The goal is for each test to answer **one clear business question** and fail when that answer changes.

## 10. Knowledge check

**Scenario A:** `@Mock PaymentGateway gateway` has `boolean charge(...)`. You do not stub it and `assertFalse(gateway.charge(...))` PASSES. Has the test verified the declined-payment flow?

**Answer:** No. It mainly confirms the mock's default value `false`, without running any real payment service logic. Create a real SUT, stub the gateway per scenario, and assert the required outcome or interaction.

**Scenario B:** A test uses an unstubbed `OrderRepository` mock, yet `assertThrows(NoSuchElementException.class, ...)` PASSES. What gap may remain?

**Answer:** Default `Optional.empty()` triggers the exception for **any ID**. The test may fail to catch the SUT passing the wrong ID or failing to handle existing orders. Explicitly stub `Optional.empty()`/`Optional.of(...)` and check the ID when the contract requires it.

**Scenario C:** `MockitoExtension` reports no unused stubbing; does that guarantee the test is strong enough?

**Answer:** No. Strict stubbing helps detect certain stub usage mistakes; it does not verify business rules that the test never asserted.

**Scenario D:** With `stock = 3`, `requested = 3`, does changing `>=` to `>` cause `assertTrue(canReserve(...))` to fail?

**Answer:** Yes. This is the boundary case distinguishing "exactly enough" from "must have at least one extra unit."

**Scenario E:** Does `verify(notifier).send(email, message)` PASSING mean the email reached the inbox?

**Answer:** No. It only proves the call was sent to the mock; adapter or integration tests are needed to test the real email system.

### Remember

- Unstubbed mocks still respond: `0`, `false`, `null`, `Optional.empty()`, empty collections, or doing nothing for `void`, depending on return type.
- **A green test is not enough to prove the test hit the right target**; cross-check outcomes against arranged data and business requirements.
- **Mock dependencies, run the real SUT** to test the logic you need to protect.
- **Stubs create conditions**, **assertions/verify check contracts**; stubbing by itself is not a check.
- Test **success paths, failure paths, and boundary values** so default-return bugs cannot slip through easily.
- Strict stubbing and `verify` are helpful, yet they do not replace asserting business outcomes.
- Introduce an intentional defect, confirm the test FAILS for the right reason, then restore the original code to ensure your test suite is both useful and stable.