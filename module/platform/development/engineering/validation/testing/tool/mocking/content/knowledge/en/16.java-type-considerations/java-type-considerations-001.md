# Mocking Interfaces and Choosing Real Implementations

> **Chapter:** Java Type Considerations. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson explains how to choose between **mocking an interface** and **using a real implementation class** when writing Java unit tests with JUnit Jupiter and Mockito. The goal is to isolate the right dependencies, pick the appropriate test double (mock, stub, fake, spy), use stubbing and matchers sparingly and intentionally, verify meaningful interactions with `verify` or `ArgumentCaptor`, and keep tests resilient during refactoring.

## 1. An Interface Does Not Automatically Mean "Must Mock"

In Java, an **interface** represents a contract that multiple classes can implement. Mockito can create a mock for an interface and control the return values of its methods. However, the fact that a component is declared as an interface **does not automatically make a mock the best choice**.

Suppose a service that calculates the payable amount needs two collaborators:

- `DiscountPolicy`: a pure discount calculation rule that runs fast and uses no network, database, or system clock.
- `PaymentGateway`: a payment gateway that may actually send external requests, holds state, and carries side-effect risks.

Both can be interfaces, yet tests should usually treat them differently:

- **Use the real `TierDiscountPolicy` class** when the discount behavior is stable, predictable, and the discount result itself needs to be verified in the scenario.
- **Use a `PaymentGateway` mock** when unit tests must not call a real payment service, need to configure success/failure outcomes, and verify whether the SUT sends the expected data.

The decision principle is **the dependency's role and the test's objective**, not merely the `interface` or `class` keyword.

```text
           Unit test for CheckoutService
                         |
                         v
             CheckoutService (REAL SUT)
               /        |         \
              v         v          v
     DiscountPolicy  PaymentGateway ReceiptStore
         |                 |              |
  TierDiscountPolicy    Mockito mock   Mockito mock
     (runs real)          (no I/O)       (no DB)

Dedicated unit test for TierDiscountPolicy
    -> instantiate the real class and assert the discount rules.
```

**What to avoid:** creating a mock of `CheckoutService` itself and using `when(mock.checkout(...)).thenReturn(expected)` to "test" checkout functionality. Such a test only confirms the data assigned by the test itself; the checkout logic never runs.

## 2. Concepts to Keep Distinct

| Component / Technique | What it does | When it is appropriate |
| --- | --- | --- |
| **Interface** | Defines a method contract; does not dictate test double usage | Boundary between business logic and infrastructure, or swappable strategies. |
| **Real implementation class** | Executes actual Java code for a rule/algorithm | Pure logic, fast execution, no side effects, or the implementation itself is under test. |
| **Mockito mock** | Substitute object; unstubbed methods return default answers instead of running the collaborator's implementation | External dependencies, hard-to-set-up data, rare error branches, or interaction verification. |
| **Stub** | Supplies predetermined responses to calls; can be via Mockito or a hand-written class | When controlling indirect inputs to the SUT. |
| **Fake** | Simplified yet working implementation, often stateful (e.g., an in-memory repository) | Scenarios requiring multiple save/find operations where simulating state is clearer than chaining stubs. |
| **Spy** | Mockito test double that can call real methods by default unless stubbed | Legacy code, intentional partial mocking; carries risks of side effects and implementation coupling. |
| **SUT (System Under Test)** | The real object whose behavior is being protected | The center of the test; generally do not mock the SUT. |

A `@Mock PaymentGateway gateway` is a **Mockito mock of the interface**. It does not automatically pick or instantiate `StripePaymentGateway`, `BankPaymentGateway`, or any other implementation. If a test needs to exercise `BankPaymentGateway` logic, it must instantiate and test that real implementation in an appropriate test, rather than just calling `mock(PaymentGateway.class)`.

`@InjectMocks` does not resolve this distinction either: the annotation asks Mockito to try wiring mocks/spies into a real object, **not to decide which dependencies should be real and which should be mocked**. When mixing real implementations and mocks, constructing the SUT explicitly via its constructor is usually clearer.

## 3. When to Mock an Interface vs. Use a Real Implementation?

| Question | Leans toward mocking the interface | Leans toward the real class |
| --- | --- | --- |
| Does the component make real HTTP, SQL, queue, filesystem, email, or payment calls? | **Yes**: unit tests should stop at the I/O boundary. | **No**: can run real if lightweight and deterministic. |
| Does the component contain business algorithms you want to verify? | Mock only when the test focuses on another SUT's logic and this algorithm is out of scope. | **Yes**: instantiate the real object to test the algorithm or share reliable business rules. |
| Does the result depend on time, randomness, or global state? | Can mock an injected interface such as `Clock` or an appropriate provider. | Use real if the source of variation is controlled, e.g., `Clock.fixed(...)`. |
| Is real setup expensive, slow, hard to repeat, or flaky? | Mock/stub to create deterministic situations. | Use real if setup is brief and involves no external resources. |
| Do you need to test an error branch that is hard to trigger with the real implementation? | Mocking is often convenient for producing controlled failures. | If a fake or real API supports triggering errors reliably, Mockito is not mandatory. |
| Does the test need to simulate a stateful sequence of save/find operations? | Can use a mock, though it easily leads to chained stubs. | An **in-memory fake** is often clearer when the state contract is simple enough. |
| Is the collaborator itself the target under test? | Mocking the collaborator bypasses the exact logic that needs testing. | **Use the real implementation** and mock dependencies external to it. |

Do not optimize for mock count. A test with **0 mocks** is still a unit test if it runs fast, is independent, and verifies one unit of behavior. Conversely, a test that uses Mockito yet connects to a real database does not automatically become a unit test just because mocks exist elsewhere.

### Short Rules of Thumb

1. **Keep the logic you want to protect real.**
2. **Isolate boundaries involving I/O, non-determinism, or hard-to-control behavior.**
3. **Use a fake when you need simple stateful behavior.**
4. **Only verify interactions that are part of the contract, rather than snapshotting the entire implementation.**

## 4. Example Design: Three Interfaces, Three Potentially Different Choices

Let us build `CheckoutService` with these responsibilities:

- Accept a valid order.
- Calculate the payable amount using `DiscountPolicy`.
- Call `PaymentGateway` to charge the payment.
- Save a `Receipt` via `ReceiptStore` if payment succeeds.
- Return the receipt to the caller.

`DiscountPolicy` has a real implementation `TierDiscountPolicy`: `VIP` customers receive a 10% discount (cents rounded down via integer division), while other tiers receive no discount. `PaymentGateway` and `ReceiptStore` are external boundaries capable of calling real services; in service unit tests we replace them with mocks.

Place the Java 17+ code in `src/main/java/training/mocktypes/CheckoutService.java`. To keep the example self-contained, helper `record`s, interfaces, and implementations use package-private visibility in the same file.

```java
package training.mocktypes;

import java.util.Objects;

record Order(String id, long subtotalCents, String customerTier) {
    Order {
        if (id == null || id.isBlank()
                || subtotalCents <= 0
                || customerTier == null || customerTier.isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}

record Receipt(String orderId, long paidCents, String transactionId) {}

interface DiscountPolicy {
    long discountCents(Order order);
}

// A real, pure implementation with no I/O.
final class TierDiscountPolicy implements DiscountPolicy {
    @Override
    public long discountCents(Order order) {
        Objects.requireNonNull(order, "order");
        return "VIP".equals(order.customerTier())
                ? order.subtotalCents() / 10
                : 0L;
    }
}

interface PaymentGateway {
    String charge(String orderId, long amountCents);
}

interface ReceiptStore {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final DiscountPolicy discounts;
    private final PaymentGateway gateway;
    private final ReceiptStore store;

    public CheckoutService(
            DiscountPolicy discounts,
            PaymentGateway gateway,
            ReceiptStore store
    ) {
        this.discounts = Objects.requireNonNull(discounts, "discounts");
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.store = Objects.requireNonNull(store, "store");
    }

    public Receipt checkout(Order order) {
        Objects.requireNonNull(order, "order");

        long discount = discounts.discountCents(order);
        if (discount < 0 || discount > order.subtotalCents()) {
            throw new IllegalStateException("Invalid discount");
        }

        long amountToCharge = order.subtotalCents() - discount;
        String transactionId = gateway.charge(order.id(), amountToCharge);

        Receipt receipt =
                new Receipt(order.id(), amountToCharge, transactionId);
        store.save(receipt);
        return receipt;
    }
}
```

**Contract note:** this example assumes `PaymentGateway.charge` returns a transaction ID on success and throws an exception on failure. In a real production system, you must also decide how to handle timeouts, idempotency, missing transaction IDs, and delayed confirmations. The unit tests below focus on the stated boundary and do not replace contract tests against a real payment gateway.

This design is test-friendly because `CheckoutService` **does not instantiate** the gateway or store internally with `new`. Depending on the test, we can pass real implementations, fakes, or mocks into the same constructor without modifying the service.

## 5. Mixed Test: Real Policy, Mocked I/O Interfaces

This is often the most useful approach: **let the business calculation run for real**, and only mock the two collaborators that perform I/O. Create `src/test/java/training/mocktypes/CheckoutServiceTest.java`:

```java
package training.mocktypes;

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
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptStore store;

    @Test
    void vipDuocGiamGiaVaLuuBienNhanSauKhiThanhToan() {
        // Arrange: real implementation for the discount calculation rule.
        DiscountPolicy discounts = new TierDiscountPolicy();
        CheckoutService sut = new CheckoutService(discounts, gateway, store);
        Order order = new Order("ORD-1", 100_000L, "VIP");

        // Stub only the call to the external payment boundary.
        when(gateway.charge("ORD-1", 90_000L)).thenReturn("TX-1");

        // Act: CheckoutService and TierDiscountPolicy algorithms execute for real.
        Receipt actual = sut.checkout(order);

        // Assert: 90,000 cents and the receipt contents must match.
        Receipt expected = new Receipt("ORD-1", 90_000L, "TX-1");
        assertEquals(expected, actual);

        // This is an important side effect of the checkout contract.
        verify(store).save(expected);
    }

    @Test
    void thanhToanThatBaiThiKhongLuuBienNhan() {
        CheckoutService sut = new CheckoutService(
                new TierDiscountPolicy(), gateway, store
        );
        Order order = new Order("ORD-2", 50_000L, "STANDARD");

        when(gateway.charge("ORD-2", 50_000L))
                .thenThrow(new IllegalStateException("Gateway unavailable"));

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        // Do not record a successful receipt when charging fails.
        verifyNoInteractions(store);
    }

    @Test
    void nullOrderBiTuChoiTruocMoiSideEffect() {
        CheckoutService sut = new CheckoutService(
                new TierDiscountPolicy(), gateway, store
        );

        assertThrows(NullPointerException.class,
                () -> sut.checkout(null));

        verifyNoInteractions(gateway, store);
    }
}
```

**Three layers of value being verified:**

1. `CheckoutService` logic: calculating the payable amount, charging, and then creating and saving the receipt.
2. Real `TierDiscountPolicy` logic: the VIP rule is applied accurately.
3. Interaction contract with `ReceiptStore`: do not save if the gateway fails, and save the exact data if it succeeds.

Using the real policy avoids declaring an extra stub like `when(discounts.discountCents(order)).thenReturn(10_000L)`. The discount value is **computed by real Java code**, so the test protects a broader real business path.

On the flip side, if `TierDiscountPolicy` legitimately changes due to new product requirements, the checkout test may need its expectations updated. That is not automatically a drawback: sometimes service-level end-to-end requirements themselves demand the new amount. If you want to strictly isolate just the orchestration algorithm, you can mock the policy in targeted tests (see Section 7).

**Takeaway:** `@Mock` creates a double for the annotated field. `@InjectMocks` is optional: here we explicitly call `new CheckoutService(new TierDiscountPolicy(), gateway, store)` so it is obvious which dependency is real and which is mocked.

## 6. Testing the Real Implementation Directly: No Mockito Needed

`TierDiscountPolicy` has its own rules, so it should be tested directly without mocking the `DiscountPolicy` interface. Create `src/test/java/training/mocktypes/TierDiscountPolicyTest.java`:

```java
package training.mocktypes;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TierDiscountPolicyTest {
    private final TierDiscountPolicy policy = new TierDiscountPolicy();

    @Test
    void khachVipDuocGiamMuoiPhanTram() {
        Order order = new Order("ORD-10", 123_459L, "VIP");

        // Integer division: 123459 / 10 = 12345 cents.
        assertEquals(12_345L, policy.discountCents(order));
    }

    @Test
    void khachThuongKhongDuocGiam() {
        Order order = new Order("ORD-11", 80_000L, "STANDARD");

        assertEquals(0L, policy.discountCents(order));
    }

    @Test
    void nullOrderKhongDuocChapNhan() {
        assertThrows(NullPointerException.class,
                () -> policy.discountCents(null));
    }
}
```

This test directly executes `TierDiscountPolicy.discountCents`, so it can catch an accidental change to the discount rate, rounding behavior, or customer tier handling. If you replaced `policy` with `mock(DiscountPolicy.class)` and wrote `thenReturn(12_345L)`, the test **would no longer protect** the 10% calculation.

Common question: "Is a test without Mockito still a unit test?" **Yes.** JUnit assertions on a pure class with no external resource dependencies are often the clearest example of a unit test.

### Does Every Interface Need Its Own Dedicated Test?

No. Tests target **implementation behavior**, not abstract method declarations. If `DiscountPolicy` only declares a method signature, there is no algorithm to test on its own; each implementation such as `TierDiscountPolicy` must be tested according to its requirements.

A shared *contract test* suite for multiple implementations is an optional supplement if there are genuinely shared invariants—such as "must never return a negative discount" or "must not exceed the subtotal." Even then, it does not automatically replace integration tests with real I/O gateways.

## 7. When Should You Still Mock `DiscountPolicy` Itself?

There are tests where you only want to verify how `CheckoutService` handles **a specific collaborator response**, without depending on how `TierDiscountPolicy` computes values. For example: a buggy policy returns a discount greater than the subtotal; the service must reject that result **before** charging or saving a receipt.

We can mock the `DiscountPolicy` interface to force the error branch:

```java
package training.mocktypes;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class CheckoutInvalidDiscountTest {
    @Test
    void mucGiamKhongHopLeThiKhongThanhToan() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptStore store = mock(ReceiptStore.class);

        Order order = new Order("ORD-3", 100_000L, "VIP");
        when(discounts.discountCents(order)).thenReturn(100_001L);

        CheckoutService sut = new CheckoutService(discounts, gateway, store);

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(gateway, store);
    }
}
```

**Why is mocking reasonable here?** We want to **isolate how `CheckoutService` reacts to an anomalous value** without having to create an intentionally broken real implementation. An explicit stub makes the scenario exact and avoids touching the VIP algorithm.

This does not contradict Section 6: the same interface can be mocked in an **orchestration test** while its real implementation is tested in an **algorithm test**. The test objective determines the choice.

### Do Not Use a Mock as the Object Under Test

The following example is very weak:

```java
DiscountPolicy policy = mock(DiscountPolicy.class);
Order order = new Order("ORD-10", 123_459L, "VIP");

when(policy.discountCents(order)).thenReturn(12_345L);

assertEquals(12_345L, policy.discountCents(order));
```

The assertion merely echoes back the stubbed value. If a developer accidentally changes `TierDiscountPolicy` to return 5% instead of 10%, this mock test still stays green. When verifying discount rules, **call the real implementation** as in Section 6.

## 8. Fake Instead of Mock: When You Need In-Memory State

For repositories, tests sometimes need to **save and then look up multiple objects**. In those cases, a fake can be easier to understand than scripting individual `when(...).thenReturn(...)` calls.

A fake for the `ReceiptStore` interface in our example looks like:

```java
package training.mocktypes;

import java.util.ArrayList;
import java.util.List;

final class InMemoryReceiptStore implements ReceiptStore {
    private final List<Receipt> receipts = new ArrayList<>();

    @Override
    public void save(Receipt receipt) {
        receipts.add(receipt);
    }

    List<Receipt> all() {
        return List.copyOf(receipts);
    }
}
```

A test can combine a **fake store**, **real policy**, and **mock gateway**:

```java
package training.mocktypes;

import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class CheckoutWithFakeStoreTest {
    @Test
    void receiptDuocLuuVaoKhoTrongBoNho() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        InMemoryReceiptStore store = new InMemoryReceiptStore();

        when(gateway.charge("ORD-4", 40_000L))
                .thenReturn("TX-LOCAL");

        CheckoutService sut = new CheckoutService(
                new TierDiscountPolicy(), gateway, store
        );

        Receipt actual =
                sut.checkout(new Order("ORD-4", 40_000L, "STANDARD"));

        assertEquals(
                List.of(new Receipt("ORD-4", 40_000L, "TX-LOCAL")),
                store.all()
        );
        assertEquals(store.all().get(0), actual);
    }
}
```

The fake holds real state in an `ArrayList`. The test reads `store.all()` to assert **observable outcomes**, without needing to verify every `save` invocation.

However, fakes have limits: `InMemoryReceiptStore` **does not guarantee** transaction handling, concurrency, unique constraints, or rollbacks like a production database. To know whether a real JDBC adapter works properly, you need appropriate integration tests.

**Quick rule of thumb:** mock when you need to control a few responses or verify interactions; fake when operating across multiple stateful steps; use the real implementation when the algorithm is simple and safe.

## 9. Characteristics of Java Interfaces to Understand When Mocking

### 9.1. A Mockito Interface Mock Does Not Auto-Select an Implementation Class

When you call:

```java
PaymentGateway gateway = mock(PaymentGateway.class);
```

Mockito creates a test double compatible with the `PaymentGateway` type, not `new RealPaymentGateway()`. Thus, an unstubbed call to `charge(...)` normally returns a default value (such as `null` for `String`), rather than sending a payment request.

If you forget to declare:

```java
when(gateway.charge("ORD-1", 90_000L)).thenReturn("TX-1");
```

the SUT may receive `null` for the transaction ID, or the test may fail with strict stubbing mismatch depending on configuration. Never treat a passing test whose default answer happens to match expectations as proof that business logic was tested.

### 9.2. Interface `default` Methods Do Not Run for Real by Default

Java allows a `default method` in an interface to have a method body. Yet when an interface is mocked normally, Mockito still applies the **mock's default answer** to unstubbed calls instead of automatically executing the `default method` body.

Standalone example:

```java
interface MinimumQuantityPolicy {
    default int minimumQuantity() {
        return 3;
    }
}
```

When mocking the interface:

```java
MinimumQuantityPolicy policy = mock(MinimumQuantityPolicy.class);

// Default int return value from a mock: 0, not the default method logic.
assertEquals(0, policy.minimumQuantity());
```

If a test specifically needs to run the real default method on a mock, Mockito can be configured to call the real method:

```java
import static org.mockito.Mockito.doCallRealMethod;

doCallRealMethod().when(policy).minimumQuantity();
assertEquals(3, policy.minimumQuantity());
```

The snippets above assume a test context where `mock` and `assertEquals` are imported. **Consideration:** if `minimumQuantity` itself is the logic under test, a real implementation or concrete class is usually clearer than mocking and asking Mockito to call the real method.

### 9.3. Generic Interfaces and Type Erasure

Java allows declaring:

```java
interface Repository<T> {
    void save(T value);
    T find(String id);
}
```

In a test, a field typed as `Repository<Order>` helps the compiler type-check data passing. Using `@Mock Repository<Order> repository` with `MockitoExtension` is usually more readable than `mock(Repository.class)` with an unchecked cast, because **type erasure** means generic type parameters are not preserved as a distinct `Class<Order>` at runtime.

However, a generic interface **does not verify data contents by itself**. If the SUT constructs an `Order` and calls `save`, you still need to assert results or use `verify(repository).save(expected)` / `ArgumentCaptor` when required by the contract.

### 9.4. An Interface With Multiple Implementations Still May Not Need Mocking

Consider two implementations of `DiscountPolicy`: `TierDiscountPolicy` and `NoDiscountPolicy`. In a test for VIP rules, select the exact implementation you want to verify. The fact that `DiscountPolicy` has multiple implementations only shows they are interchangeable; it **does not require** mocking the interface in every test.

### 9.5. `final` Classes, `record`s, and `sealed` Types Should Not Be Mocked by Default

Java has `final class`, `record` (typically immutable value objects), and `sealed interface`. Mockito's ability to mock them depends on the Mockito version, mock maker, and JDK environment. Modern Mockito supports many `final` types via the inline mock maker, though sealed types and bytecode/runtime constraints have specific cases to check.

**Do not abuse mocking capability simply because the tool supports it.** `Order` and `Receipt` are data records: instantiating them directly via their constructors and using `equals`/assertions is shorter and more meaningful. If a pure `final` class contains an algorithm, running the real class is the natural choice.

## 10. Matchers, Verification, and `ArgumentCaptor` When Mocking Interfaces

Mockito does not change stubbing/verification rules just because a mock represents an interface instead of a concrete class.

### Stubbing Known Responses

```java
when(gateway.charge("ORD-1", 90_000L)).thenReturn("TX-1");
```

The test supplies this response to the SUT. `"TX-1"` comes from the **mock**, while `amountToCharge` and `Receipt` are computed/created by the service's **real logic**.

### Matchers Should Only Be as Broad as Required

If the ID matters and the amount can vary by scenario:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyLong;

when(gateway.charge(eq("ORD-1"), anyLong())).thenReturn("TX-1");
```

Mockito requires that if any argument in a call uses a matcher, all other arguments in that call must also use matchers. However, `anyLong()` can prevent a test from catching the gateway receiving an incorrect amount; when exact charging is required, literal `90_000L` or `eq(90_000L)` is stronger.

### Verify Only When the Interaction Belongs to the Contract

For example, "save a receipt only if payment succeeds":

```java
Receipt expected = new Receipt("ORD-1", 90_000L, "TX-1");
verify(store).save(expected);
```

Because `Receipt` is a record with value-based `equals`, direct verification is usually sufficient.

If the SUT constructs a complex object and the test needs to check specific fields, you can use `ArgumentCaptor`:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);

verify(store).save(captor.capture());
Receipt saved = captor.getValue();

assertEquals("ORD-1", saved.orderId());
assertEquals(90_000L, saved.paidCents());
```

This snippet assumes the test has already invoked checkout successfully and the mock store recorded the invocation. Do not use `ArgumentCaptor` solely to replace an already clear `verify(store).save(expected)`.

### Be Careful With Verifying Every Single Call

Calling `verifyNoMoreInteractions(gateway, store)` after every test can make tests fragile to refactoring when the SUT adds legitimate calls, such as an idempotency check before charging. Use it only when the contract genuinely forbids additional interactions. Before writing `verify`, ask: **if the implementation changes while business outcomes remain correct, is this interaction still mandatory?**

## 11. Should You Mock Concrete Implementation Classes?

Mockito can mock many concrete Java classes, depending on the mock maker and runtime:

```java
TierDiscountPolicy policy = mock(TierDiscountPolicy.class);
```

However, a test like this normally **does not run the 10% discount algorithm** of `TierDiscountPolicy`; the mock returns default values unless stubbed. Thus, "mocking a concrete class" may be valid in terms of Mockito API while being conceptually wrong for testing an algorithm.

There are a few cases where mocking a concrete class may be considered:

- A legacy API exposes only a class without a convenient interface, and you want to isolate I/O.
- A dependency is very slow, has side effects, or is hard to instantiate while you gradually improve the design.
- A third-party library exposes a concrete client, and the test needs to control errors/responses.

Still, do not rush to introduce an interface **just so Mockito can mock it**. Interfaces are valuable when expressing a meaningful **architectural contract** for dependency injection, supporting alternate implementations, or decoupling from external technology. If a pure class has a single simple implementation, using the concrete class with constructor injection is completely fine.

If you need to mock a `final` class and run into instrumentation/agent errors on newer JDKs, check your Mockito and Byte Buddy configuration. Even after resolving tooling issues, still decide **whether that class truly ought to be mocked**.

### An Interface "For Every Class" Can Be Over-Engineering

For example, creating `IPriceCalculator` just to mock a pure addition increases the number of abstractions without providing a real business boundary. A real, I/O-free `PriceCalculator` is usually easier to instantiate in tests.

Conversely, a `PaymentGateway` interface draws a clear boundary with an external service and keeps unit tests from charging real money. The benefit here is **dependency structure**, not merely Mockito syntax.

## 12. Common Mistakes and How to Fix Them

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Interface mock returns `null`, `0`, or `false` even though the production implementation does not | The mock is unstubbed; Mockito does not automatically run real implementations | Stub the expected call, or use the real implementation if you need the algorithm. |
| Test stays green even when changing the policy algorithm | The test mocked `DiscountPolicy` and asserted the exact stubbed value | Write a dedicated test using the real `TierDiscountPolicy` and invoke real code. |
| `PotentialStubbingProblem` | The SUT call did not match the stub under strict stubbing, possibly due to wrong ID or amount | Inspect actual arguments; fix the test data or logic rather than blindly widening with `any()`. |
| `UnnecessaryStubbingException` | A stub was declared but never invoked | Remove unused stubs and keep stubs close to the scenarios that need them. |
| `Wanted but not invoked` on `verify(store)` | The SUT did not save, or the test verified the wrong mock/arguments | Check the business branch and contract; compare with actual invocations. |
| `NotAMockException` on `verify(policy)` | Policy is a real object created with `new`, not a Mockito mock/spy | Assert the policy's output; only verify mock collaborators. |
| `NullPointerException` inside the SUT after using `@InjectMocks` | Required real dependencies or mocks were not provided | Use an explicit constructor so all dependencies are visible; `@InjectMocks` does not instantiate arbitrary implementations. |
| Cannot instantiate a mock for a `final` class | Unsupported mock maker/Byte Buddy/JDK or missing instrumentation | Check Mockito version, mock maker, and agent setup; if pure logic, use the real class. |
| Test passes with a fake store, but production database fails | The fake does not fully simulate transactions, unique constraints, concurrency, or SQL | Add integration/contract tests for the real adapter. |
| A single test has too many mocks | The SUT has too many responsibilities, or the test mocks an internal call chain | Review design boundaries, keep pure logic real, and mock essential I/O. |
| Using a spy to avoid constructing a hard dependency | A spy may run real methods and trigger side effects during stubbing | Prefer mocking an interface or refactoring constructor injection; reserve spies for deliberate legacy use. |
| Test fails after refactoring even though outputs and side effects remain valid | Verifying call counts or order of calls not belonging to the contract | Reduce interaction verification and keep assertions on observable behavior. |

To isolate problems, identify: **which SUT must run for real**, **which collaborators perform I/O**, **whether a mock call has a matching stub**, and **what the test assertions actually protect**.

## 13. Decision Tree for Choosing a Test Double

```text
Am I testing a Java component?
 |
 +-- Is this the class containing the logic to protect?
 |     -> Use a real instance (new), assert behavior.
 |
 +-- Is it a dependency with HTTP/DB/queue/file/payment?
 |     -> Appropriate interface mock / stub / fake in unit tests.
 |
 +-- Is it an interface with a pure, fast, stable implementation?
 |     -> Consider the real implementation instead of a mock.
 |
 +-- Do I need to force an error branch that is hard for the real implementation to produce?
 |     -> Mock/stub the interface with a controlled response.
 |
 +-- Do I need stateful data across multiple save/find operations?
 |     -> Consider an in-memory fake, and test the real adapter separately.
 |
 +-- Am I spying many methods or chaining static/constructor mocks?
       -> Revisit the design and dependency boundaries.
```

A good choice makes tests **read like product behavior**: when a VIP order is paid successfully, the customer pays the right amount and the receipt is saved; when the gateway fails, no receipt is recorded. The test does not need to know which internal getters or helpers the service called.

## 14. Practice Exercises and Acceptance Criteria

### Exercise A — Classifying Dependencies

Given a `BookingService` that uses `RoomPriceCalculator` (pure price calculation), `Clock` (time), `ReservationApi` (HTTP), `BookingRepository` (database), and `BookingEventPublisher` (queue).

Propose for each dependency whether unit tests should use a real implementation, fixed source, mock, or fake. Explain your choice based on **determinism, I/O, and test objective**, not just whether it is an interface or class.

**Hint:** pure calculations typically use real implementations; `Clock.fixed(...)` for time; mocks or fakes as appropriate for HTTP/DB/queue.

### Exercise B — Fixing a "Mocking the Logic Itself" Test

A teammate wrote:

```java
TierDiscountPolicy policy = mock(TierDiscountPolicy.class);
Order order = new Order("ORD-10", 100_000L, "VIP");
when(policy.discountCents(order)).thenReturn(10_000L);
assertEquals(10_000L, policy.discountCents(order));
```

Replace it with a test using `new TierDiscountPolicy()` and add two more cases: a non-VIP customer, and a subtotal in cents not divisible by 10. Explain what bugs this catches that the old test missed.

### Exercise C — Mixing Real Implementation and Interface Mocks

Write a `CheckoutService` test using the real policy and two mocks (`PaymentGateway`, `ReceiptStore`) for a 200,000-cent VIP order.

Requirements: charge 180,000 cents, gateway returns `"TX-200"`; `Receipt` has the exact amount and transaction ID; store receives the exact receipt. Do not add `verifyNoMoreInteractions` out of habit.

### Exercise D — Forcing an Error Branch With a Mock Policy

Write a test where `DiscountPolicy.discountCents(order)` returns a negative value or exceeds the subtotal. The SUT must reject it before calling the gateway or store. Use `verifyNoInteractions(gateway, store)` and explain why a mock policy is more suitable than the real policy in this test.

### Exercise E — Fake Repository or Mock Repository?

Suppose `ReceiptService` performs `save` followed by `find` three times across changing states. Design a fake backed by `Map<String, Receipt>`, write state-based assertions, and compare it with stubbing multiple Mockito calls. List at least two things the fake does not fully simulate compared to a real database (such as transactions and concurrency).

### Exercise F — Interface Default Method

Create an interface with a `default method` returning a non-zero value. Verify:

1. An unstubbed regular mock returns Mockito's default value.
2. A real implementation executes the method body.
3. Deliberately using `doCallRealMethod` on a mock.

Explain why mocking an interface **does not** mean all default methods will automatically execute for real.

### Pre-Test Checklist

- [ ] I know which object is the **real SUT** and am not mocking the very logic under test.
- [ ] I distinguish the role of an interface from the choice of test double.
- [ ] I use real implementation classes for pure, fast, safe logic when it helps verify business behavior.
- [ ] I isolate I/O, time, non-determinism, and side effects at appropriate boundaries.
- [ ] I use mocks when controlled responses or interaction verification are needed, and fakes when state is needed.
- [ ] I construct the SUT via an explicit constructor when combining real objects and mocks.
- [ ] I know interface mocks return default answers and do not automatically run real implementations or default methods.
- [ ] I use matchers intentionally and avoid masking bad arguments with overly broad `any()`.
- [ ] I only verify side effects/interactions that truly belong to the contract.
- [ ] I still have integration/contract tests for real adapters that fakes/mocks cannot cover.
- [ ] A valid refactoring that preserves the contract will not break tests merely because internal call structure changed.

**Conclusion:** Mocking an interface is an effective way to isolate dependencies, but **an interface is not a mandatory signal to mock**. In Java, many real implementations—especially pure logic—are fast, easy to instantiate, and let tests protect valuable algorithms. Use Mockito to replace I/O boundaries or simulate hard-to-produce responses; use fakes when state simulation is needed; keep the SUT and key business rules running for real. Choosing based on responsibility and contract keeps tests readable, capable of catching bugs, and resilient to refactoring.
