# Private Methods and Testing Boundaries Through Public Behavior

> **Chapter:** Java Type Considerations. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson explains why, when writing Java unit tests, we normally **do not call, stub, or verify `private` methods directly**. Instead, we test the behavior the class promises through its public API while using Mockito to simulate **dependencies that genuinely live outside the SUT**. This approach helps distinguish mocks, stubs, fakes, and spies properly, apply stubbing, argument matchers, `verify`, and `ArgumentCaptor` for their intended purpose, and avoid tests breaking during refactoring.

## 1. Private Is an Implementation Detail; Public Is Where Contracts Are Observed

In Java, a `private` method is accessible directly only within its owning class (including Java's access rules for nested classes). It is typically used to decompose logic, reuse an internal processing step, and keep the class's public API surface minimal.

For example:

```java
public final class PriceCalculator {
    public long finalPrice(long subtotal) {
        validate(subtotal);
        return subtotal + shippingFee(subtotal);
    }

    private void validate(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("negative subtotal");
        }
    }

    private long shippingFee(long subtotal) {
        return subtotal >= 100_000 ? 0 : 5_000;
    }
}
```

For this class, the externally usable contract is `finalPrice(long)`:

- Negative input must be rejected.
- Orders of 100,000 cents or more qualify for free shipping.
- Orders below the threshold incur an additional 5,000 cents.

A valuable test calls `finalPrice(...)` and asserts those outcomes. It **does not need to know** whether internals use `validate`, `shippingFee`, a single expression, or a different structure.

If a developer later merges both private methods into one while keeping the `finalPrice` contract intact, tests should still pass. This is the single strongest reason to test **public behavior** rather than individual private steps.

> Rule of thumb: **Anchor expectations on what callers can observe and on valid dependencies**, not on private method names or call counts.

## 2. Does "Do Not Test Private Methods" Mean Do Not Test Private Logic?

**No.** Logic inside private methods must still be verified, typically through a public call path whose output or side effects are observable.

```text
JUnit Test
   |
   |  calls public API with intentional data
   v
CheckoutService.checkout(order)         <-- REAL SUT
   |
   +--> private validateOrder(order)
   |
   +--> private normalizeOrderId(...)
   |
   +--> private calculatePayableCents(...)
   |
   +--> PaymentGateway.charge(...)      <-- mock collaborator
   |
   +--> ReceiptRepository.save(...)     <-- mock collaborator
   |
   v
Receipt / exception / public interaction
   |
   v
assertEquals / assertThrows / verify(repository)
```

Here, every private method is exercised and can reveal bugs through tests on `checkout`:

- If `validateOrder` accepts a blank ID, the test observes wrong behavior or unwanted side effects.
- If `normalizeOrderId` fails to trim whitespace per contract, the mock gateway receives the wrong ID; tests can assert the exact ID.
- If `calculatePayableCents` miscalculates the discount, the receipt and amount charged at the gateway are wrong.
- If logic ignores a payment failure and still saves a receipt, tests observe the invalid side effect on the repository.

Thus, **coverage of private lines increases naturally by calling the public API**, though coverage is not an end in itself: tests need meaningful assertions that fail when results are actually wrong. There is no need for a separate test per private method when public scenarios already protect the contract.

## 3. Complete Java Example: Private Methods Serving Checkout

Let us build `CheckoutService` to process orders with three private steps:

1. `validateOrder` checks input preconditions.
2. `normalizeOrderId` trims leading/trailing whitespace from the ID.
3. `calculatePayableCents` computes the payable amount: `VIP` customers receive a 10% integer-truncated discount in cents; `STANDARD` customers receive no discount.

After these steps, the service calls the payment gateway, validates the returned transaction ID, and saves the receipt. Both external boundaries are declared as interfaces so tests can supply mocks instead of hitting real payment or database systems.

### 3.1. Production Code — Java 17+

Place in `src/main/java/training/privatecontract/CheckoutService.java`. Package-private `record`s and interfaces sit in the same file so the example is self-contained and easy to run; in larger applications, split them into files aligned with responsibilities.

```java
package training.privatecontract;

import java.util.Objects;

record Order(String id, long subtotalCents, String customerTier) {}

record Receipt(String orderId, long paidCents, String transactionId) {}

interface PaymentGateway {
    String charge(String orderId, long amountCents);
}

interface ReceiptRepository {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptRepository repository;

    public CheckoutService(PaymentGateway gateway, ReceiptRepository repository) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Receipt checkout(Order order) {
        validateOrder(order);

        String id = normalizeOrderId(order.id());
        long amount = calculatePayableCents(order);

        // Two external dependencies replaced by mocks in unit tests.
        String transactionId = gateway.charge(id, amount);
        if (transactionId == null || transactionId.isBlank()) {
            throw new IllegalStateException("Missing transaction id");
        }

        Receipt receipt = new Receipt(id, amount, transactionId);
        repository.save(receipt);
        return receipt;
    }

    private void validateOrder(Order order) {
        if (order == null
                || order.id() == null
                || order.id().isBlank()
                || order.subtotalCents() <= 0
                || (!"VIP".equals(order.customerTier())
                    && !"STANDARD".equals(order.customerTier()))) {
            throw new IllegalArgumentException("Invalid order");
        }
    }

    private String normalizeOrderId(String rawId) {
        return rawId.trim();
    }

    private long calculatePayableCents(Order order) {
        long subtotal = order.subtotalCents();
        long discount = "VIP".equals(order.customerTier())
                ? subtotal / 10
                : 0L;
        return subtotal - discount;
    }
}
```

**Business assumptions of the example:** input IDs may have surrounding whitespace, which the service proactively normalizes. `Order` here is a non-validating data record to illustrate private validation inside the service. In another domain design, you might move validation into the record constructor or value objects if that expresses invariants better.

`PaymentGateway.charge` returns a non-blank transaction ID on success, or throws an exception on failure. Real payment execution and repository behavior are verified separately via integration/contract tests, outside this unit test.

### 3.2. Why Not Mock the Three Private Methods?

Suppose we stub `calculatePayableCents` to always return `90_000`; a bug in the 10% calculation would be hidden. Likewise, if we stub `validateOrder` to do nothing, the test stops verifying input rejection rules.

In unit tests for `CheckoutService`, what must run for real is `checkout` and the private logic it uses. What should be isolated are **`PaymentGateway` and `ReceiptRepository`**, because that is where I/O and external side effects live.

This holds equally if private methods are `static` or if `CheckoutService` is `final`: test decisions are driven by **behavioral boundaries**, not by how deeply a framework can instrument bytecode.

## 4. Public Tests Protecting Private Logic

Using JUnit Jupiter and Mockito, place the tests in `src/test/java/training/privatecontract/CheckoutServiceTest.java`:

```java
package training.privatecontract;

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
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptRepository repository;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Real SUT: all three private methods run when applicable.
        sut = new CheckoutService(gateway, repository);
    }

    @Test
    void vipDuocGiamGiaVaIdDuocChuanHoa() {
        // Given: 123459 / 10 = 12345; payable is 111114 cents.
        Order order = new Order("  ORD-7  ", 123_459L, "VIP");
        when(gateway.charge("ORD-7", 111_114L)).thenReturn("TX-7");

        // When
        Receipt actual = sut.checkout(order);

        // Then: observe outputs and contractual side effects.
        Receipt expected = new Receipt("ORD-7", 111_114L, "TX-7");
        assertEquals(expected, actual);
        verify(repository).save(expected);
    }

    @Test
    void khachThuongKhongBiGiamGia() {
        Order order = new Order("ORD-8", 50_000L, "STANDARD");
        when(gateway.charge("ORD-8", 50_000L)).thenReturn("TX-8");

        Receipt actual = sut.checkout(order);

        assertEquals(new Receipt("ORD-8", 50_000L, "TX-8"), actual);
    }

    @Test
    void soTienVipNhoHonMuoiXuLamTronPhanNguyen() {
        Order order = new Order("ORD-9", 9L, "VIP");
        when(gateway.charge("ORD-9", 9L)).thenReturn("TX-9");

        assertEquals(9L, sut.checkout(order).paidCents());
    }

    @Test
    void idChiCoKhoangTrangBiTuChoiTruocThanhToan() {
        Order order = new Order("   ", 10_000L, "VIP");

        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(gateway, repository);
    }

    @Test
    void thanhToanLoiThiKhongLuuBienNhan() {
        Order order = new Order("ORD-10", 8_000L, "STANDARD");
        when(gateway.charge("ORD-10", 8_000L))
                .thenThrow(new IllegalStateException("Gateway unavailable"));

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(repository);
    }

    @Test
    void maGiaoDichRongThiKhongLuuBienNhan() {
        Order order = new Order("ORD-11", 20_000L, "STANDARD");
        when(gateway.charge("ORD-11", 20_000L)).thenReturn("");

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(repository);
    }
}
```

Running these tests requires `org.junit.jupiter:junit-jupiter`, `org.mockito:mockito-core`, and `org.mockito:mockito-junit-jupiter` in test scope with compatible versions; the runner must execute JUnit Platform. No Spring context or external resources are required.

### 4.1. Which Part of Private Code Does Each Test Protect?

| Public Scenario | Exercised Private Logic | Observable Evidence |
| --- | --- | --- |
| VIP checkout with whitespace-padded ID | `validateOrder`, `normalizeOrderId`, `calculatePayableCents` | Receipt has ID `ORD-7` and amount `111_114`; repository saves exact receipt. |
| STANDARD customer checkout | Validation, normalization, no-discount branch | Amount stays `50_000`. |
| VIP checkout for 9 cents | Integer division branch in discount calculation | Result remains `9` cents, not rounded down by 1 cent. |
| Whitespace-only ID | Validation rejection branch | `IllegalArgumentException`, no gateway/repository calls. |
| Gateway throws exception | Valid private logic reaches simulated I/O | Exception propagates; no receipt saved. |
| Gateway returns blank transaction ID | Result validation logic before saving | `IllegalStateException` and repository not invoked. |

The tests never invoke `validateOrder`, `normalizeOrderId`, or `calculatePayableCents` directly, yet still catch errors when their outputs violate the `checkout` contract. This is testing **through public behavior**, not ignoring internal logic.

### 4.2. Do You Need to Verify Every Call to the Gateway?

In the VIP test, an explicit stub:

```java
when(gateway.charge("ORD-7", 111_114L)).thenReturn("TX-7");
```

models the dependency's expected response for the exact ID and amount. If the service actually passes a different ID or amount, the call misses the stub; depending on Mockito strictness, the test fails on mismatch or wrong downstream results.

Do not blindly add all of these by default:

```java
verify(gateway).charge("ORD-7", 111_114L);
verify(repository).save(expected);
// verifyNoMoreInteractions(gateway, repository);
```

This snippet only illustrates verification options; it is **not a drop-in replacement** because `expected` must be declared in the test. If a specific requirement states "the gateway must be charged at most once," call-count verification is meaningful. Otherwise, focus on outputs and mandatory side effects.

## 5. Distinguishing Contract Testing From Implementation Testing

There are two different kinds of questions:

**Contract questions (should be tested):**

- Does checking out a `123_459`-cent VIP order charge `111_114` cents?
- Is the order ID normalized before sending to the payment gateway?
- Are invalid orders rejected before any side effects occur?
- When the payment gateway fails, do we avoid saving a bogus receipt?

**Implementation questions (usually should not be locked into tests):**

- Did the service call `normalizeOrderId` once or twice?
- Was `calculatePayableCents` called before or after allocating a local variable?
- Is the private method named `calculatePayableCents`?
- Is input validation implemented in one private method or three?
- Do private helpers call one another in a fixed call tree?

Contract-based tests typically survive refactoring. For example, if a developer splits `calculatePayableCents` into `discountCents` and `applyDiscount` while preserving results, the test suite in Section 4 needs zero changes.

Conversely, tests tied to private methods break even when behavior is unchanged. That creates **coupling between tests and internals** that adds little value for API consumers.

### Exception to the Rule: When the Contract Truly Specifies an Interaction

Not all interaction verification is bad. If a requirement states "never charge an order twice," the `gateway.charge` call and its count belong to the contract. Use `verify(gateway, times(1)).charge(...)` or verify idempotency at the right layer.

If a requirement states "never send an email when an order is rejected," `verifyNoInteractions(emailSender)` makes sense. By contrast, `verify(serviceSpy).privateHelper(...)` is neither valid nor necessary to express such rules.

## 6. Can Mockito Directly Stub or Verify Private Methods?

With **standard Mockito**, you cannot use `when(...)`, `doReturn(...)`, or `verify(...)` to access and stub or verify a private method directly from an external test. For example:

```java
CheckoutService sut = new CheckoutService(gateway, repository);

// INVALID illustration: Java does not allow calling private methods from the test.
// when(sut.calculatePayableCents(order)).thenReturn(1L);
// verify(sut).validateOrder(order);
```

There are two separate reasons:

1. **Java access rules:** private method names cannot be invoked directly here; such code does not compile.
2. **Mocking principles:** even if accessed via tricks, replacing a private step inside the SUT itself hides the exact logic under test. Mockito also provides no standard API to "verify a private method" by name.

**A Mockito spy does not solve this.** `spy(new CheckoutService(...))` can record/configure *mockable* calls on the spy, yet it does not turn private methods into public interception points. Avoid spying the SUT and trying to assert internal call sequences.

**Other capabilities do not imply mocking private methods:** modern Mockito versions and mock makers may support many `final` classes/methods and offer separate APIs for certain static or constructor operations. However, `private` is a separate access boundary; supporting `final` or static mocking does not create a sound way to unit-test individual private helpers.

### 6.1. What About Private Static Methods?

A private static helper such as:

```java
private static long roundDownToCents(long value) {
    return value;
}
```

is also internal logic. If called from a public API, test the public API. Do not set up static mocking merely to intercept a pure helper. If code needs to mock system time or randomness inside a static helper, inject a controllable source (such as a `Clock` or provider) instead of mocking private/static details.

## 7. Why Is Reflection Not the Default Solution?

Java Reflection allows **certain** introspection or non-public invocations when environment, permissions, and module rules permit. You may encounter tests like:

```java
// Anti-pattern illustration, NOT recommended test code:
var method = CheckoutService.class.getDeclaredMethod(
        "calculatePayableCents", Order.class
);
method.setAccessible(true);
long actual = (long) method.invoke(sut, order);
```

Weaknesses of this approach:

- **Couples to private method name and signature:** renaming `calculatePayableCents` to `netAmount` breaks the test even though public behavior is unchanged.
- **Bypasses encapsulation:** the test becomes an unauthorized consumer depending on details the API never promised to maintain.
- **Harder-to-read failures:** exceptions from the method get wrapped in `InvocationTargetException`, unlike normal API calls.
- **Java 9+ module restrictions:** `setAccessible(true)` can be blocked for modules/packages not opened for reflection, causing access errors.
- **Can mask integration bugs:** invoking a helper in isolation does not prove the public method uses its output properly or executes side effects in the right order.

This snippet only illustrates reflection mechanics, assuming `sut` and `order` exist in the test; real code must also handle checked exceptions. **Do not apply that technique** to `CheckoutService`, since all behaviors are testable via `checkout`.

Reflection has legitimate uses when testing frameworks, serializers, or mechanisms inherently built around introspection. Yet "wanting to test a private branch" is rarely enough reason to break a domain service's boundary.

## 8. When Private Logic Is Too Complex: Fix the Design Instead of Adding Mocking Tricks

Sometimes a private method grows to hundreds of lines with many branches, intricate math, or an independently meaningful strategy. Although still testable through the public API, setting up every indirect scenario becomes hard to follow and makes test fixtures heavy.

In that case, the right question is not "how do I call a private method with Mockito?" but rather:

> **Is this logic an independent responsibility that deserves its own API and tests?**

If yes, extract it into a collaborator class with a domain-meaningful name, inject it via constructor, or keep it as a pure value object/utility when appropriate.

### 8.1. Extracting Discount Logic Into a Real Class

For `calculatePayableCents`, as rules grow more complex, we can extract `DiscountCalculator`:

```java
package training.privatecontract;

public final class DiscountCalculator {
    public long payableCents(long subtotal, String tier) {
        if (subtotal <= 0) {
            throw new IllegalArgumentException("Invalid subtotal");
        }
        if (!"VIP".equals(tier) && !"STANDARD".equals(tier)) {
            throw new IllegalArgumentException("Invalid tier");
        }

        long discount = "VIP".equals(tier) ? subtotal / 10 : 0L;
        return subtotal - discount;
    }
}
```

This is **a class with a domain-meaningful public API**. It needs no Mockito to test its algorithm:

```java
package training.privatecontract;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void vipDuocGiamMuoiPhanTramLamTronPhanNguyen() {
        assertEquals(111_114L,
                calculator.payableCents(123_459L, "VIP"));
        assertEquals(9L, calculator.payableCents(9L, "VIP"));
    }

    @Test
    void khachThuongKhongDuocGiam() {
        assertEquals(50_000L,
                calculator.payableCents(50_000L, "STANDARD"));
    }

    @Test
    void tierLaKhongHopLeThiBiTuChoi() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.payableCents(10_000L, "UNKNOWN"));
    }
}
```

### 8.2. Updating the Service After Extraction

In the **refactored version** of `CheckoutService`, it can accept `DiscountCalculator` via constructor and replace the private call with:

```java
// Illustrates changed parts inside CheckoutService,
// not a standalone compilable class.
private final DiscountCalculator discounts;

// Refactored constructor also accepts DiscountCalculator discounts:
// this.discounts = Objects.requireNonNull(discounts, "discounts");

// Inside checkout(...) after validation:
long amount = discounts.payableCents(
        order.subtotalCents(), order.customerTier()
);
```

Then:

- `DiscountCalculatorTest` tests the pure algorithm directly without mocks.
- `CheckoutServiceTest` tests orchestration via `checkout`. It can pass a **real** calculator because it is fast and pure, or stub via an interface when simulating hard-to-produce rules.
- Former private logic is now a **meaningful public responsibility**, rather than flipping `private` to `public` solely so tests can call it.

**Do not mechanically extract every private method.** Short helpers for `null` checks, string trimming, or temporary conversions usually belong private. Extract only when behavior has a distinct lifecycle/rate of change or clarifies responsibility boundaries.

### 8.3. When to Choose an Interface for the Extracted Collaborator?

If logic has multiple configurable strategies—such as VIP, employee, and partner discounts—a `DiscountPolicy` interface can form a clean boundary:

```java
interface DiscountPolicy {
    long payableCents(long subtotal, String tier);
}
```

However, if there is only one simple pure formula with no need for swapping, a concrete `DiscountCalculator` class is enough. Never create an interface just because Mockito mocks interfaces easily. Design aims to **reduce coupling and express responsibilities**, not inflate mock counts.

## 9. Where Do Mocks, Stubs, Fakes, and Spies Fit With Private Methods?

| Tool | Proper Purpose | Do Not Use To |
| --- | --- | --- |
| **Mock `PaymentGateway`** | Isolate real HTTP/payments; simulate success/failure; verify charge calls when required by contract | Replace private methods of `CheckoutService`. |
| **Stub** on gateway | E.g. `when(gateway.charge(...)).thenReturn("TX-7")` | Treat stubbed output as proof that private algorithms work without invoking the SUT. |
| **Fake `ReceiptRepository`** | Replace DB in memory for tests doing multiple saves/reads | Assume the fake verifies real DB transactions or SQL constraints. |
| **Spy a safe collaborator** | Keep most real behavior while overriding one clear branch in legacy code | Try to verify/stub private methods of the SUT or accidentally trigger I/O during setup. |
| **Real `CheckoutService` object** | Execute public `checkout` and all related private logic | Stub `checkout` itself and claim the algorithm was tested. |

In the core example, the SUT is `CheckoutService` and mocked dependencies are the gateway and repository. If using `@InjectMocks` on `CheckoutService`, remember it **attempts to instantiate/inject a real object**, not turn the SUT into a mock. Explicit constructor injection is usually clearer, especially when combining real collaborators like `DiscountCalculator` with mocked I/O ports.

### 9.1. Why Does Spying the SUT Usually Make Tests Brittle?

A tempting idea:

```java
CheckoutService spySut = spy(new CheckoutService(gateway, repository));
```

You can verify eligible mockable calls on a spy, such as a public method invocation. Yet `verify(spySut).checkout(order)` merely confirms the test called its own Act step without adding behavioral evidence. It still gives no valid access to private helpers.

If tests rely on internal method call order, refactoring breaks them even when charged amounts and receipts remain correct. **Prefer observing outputs and collaborator side effects** over counting intermediate steps.

## 10. Mockito Matchers, `verify`, and `ArgumentCaptor`: Checking Observable Boundaries

Even without verifying private methods directly, we can protect **outputs of private logic at boundaries** with Mockito tools.

### 10.1. Verifying Arguments Sent to the Gateway

If the contract requires sending the normalized ID and computed amount, verify:

```java
verify(gateway).charge("ORD-7", 111_114L);
```

This checks an important interaction with a **mock collaborator**, not the private structure of the SUT.

### 10.2. Matchers: Broad Enough, Without Hiding Bugs

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyLong;

when(gateway.charge(eq("ORD-7"), anyLong()))
        .thenReturn("TX-7");
```

This is valid because **both arguments use matchers**. However, `anyLong()` lets the test stay green even if the service miscalculates the amount (unless asserted elsewhere). If exact payment amount is part of the requirement, prefer `eq(111_114L)` or literal values, and/or assert `paidCents`.

Never pass matchers as real data when calling the SUT. For instance, `anyString()` is not a real order ID; matchers only work within Mockito stubbing/verification contexts.

### 10.3. `ArgumentCaptor` When the SUT Builds Complex Objects

In our example, `Receipt` is a record with value-based `equals`, so this suffices:

```java
verify(repository).save(
        new Receipt("ORD-7", 111_114L, "TX-7")
);
```

When arguments are complex or you want to assert individual fields, use:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);
verify(repository).save(captor.capture());

Receipt saved = captor.getValue();
assertEquals("ORD-7", saved.orderId());
assertEquals(111_114L, saved.paidCents());
```

This snippet assumes the test already ran `sut.checkout(order)` successfully and the mock `repository` received the `save` call. `ArgumentCaptor` does not inspect private methods; it observes **data crossing the public/collaborator boundary**.

### 10.4. When Not to Verify?

Avoid appending `verifyNoMoreInteractions(gateway, repository)` at the end of every test just to "verify everything is clean." Adding a valid idempotency or metrics call later could break tests that only care about receipts despite the contract holding.

Verify call counts, zero interactions, or order only when genuinely required—such as never charging twice, never saving on failed payment, or never notifying before payment succeeds.

## 11. Other Pitfalls to Avoid: Private Methods Are Not a Mocking Framework API

### 11.1. Do Not Widen Visibility Just for Test Calls

A change like:

```java
// Before
private long calculatePayableCents(Order order) { /* ... */ }

// After: solely so tests can call it directly
public long calculatePayableCents(Order order) { /* ... */ }
```

**expands the class API** without any caller demand. Other production code can now couple to what was meant to be internal.

A `package-private` method lets same-package tests call it directly, yet also widens coupling within the package. Do not treat that as the default for every helper; check first whether public behavior is sufficient to verify it.

### 11.2. Do Not Test Implementation by Method Name

Tools like reflection, bytecode instrumentation, or specialized frameworks can peer into internals. Yet a test confirming "private method X ran twice" does not explain why callers of `CheckoutService` care.

If invocation counts matter to business rules, measure them at observable boundaries: charges made, events emitted, records saved, return values, or public state changes.

### 11.3. Do Not Test Solely to Chase 100% Coverage

A private branch unreachable through any valid public path may be:

- Dead code or an impossible condition in practice.
- Logic belonging to a separate responsibility that should be extracted.
- Defensive branching for invariants already guaranteed elsewhere.
- A signal that the public API/contract lacks a scenario users actually need.

Before using reflection to hit that branch, identify an **observable business scenario** that the branch protects. Coverage is a diagnostic indicator for unexecuted paths, not a goal outranking clean design and correctness.

### 11.4. Java Modules, `final`, `record`, and `static`

- **`private`** is an access level; JDK/Mockito support for mocking some `final` classes/methods does not make private helpers part of the contract.
- **`record`** types are data structures usually easy to instantiate directly and compare by value; do not mock records to reach private service logic.
- **`static`** methods may be pure helpers or global dependencies. Avoid rushing to mock pure static helpers; inject variable sources (clock, random, external clients) through a seam when needed.
- **Java Platform Module System** can restrict reflection and instrumentation. Testing through public APIs reduces dependence on `--add-opens` or access workarounds.

## 12. Diagnosing When Testing Private Logic Feels Too Hard

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Compile error when calling `sut.privateMethod(...)` | Java `private` access rules | Call the public API; assert results or side effects. |
| Cannot write `when(sut.privateMethod())` | Private method inaccessible; `sut` may be a real object | Mock external collaborators; do not stub private helpers. |
| Reflection test breaks on helper rename | Test coupled to implementation | Delete reflection test; express the scenario via public API. |
| `InaccessibleObjectException` on `setAccessible` | Module/package disallows deep reflection | Avoid private access outside true framework problems. |
| `NullPointerException` from unmatched gateway stub | Mockito mock returns default `null` | Check actual ID/amount; fix stub or logic instead of hiding bugs with broad `any()`. |
| `PotentialStubbingProblem` | Strict stubbing flagged mismatched stub arguments | Determine whether test or production code is wrong before changing stubs. |
| `UnnecessaryStubbingException` | Unused stub declared | Remove unnecessary stubbing and scope setup per test. |
| `NotAMockException` on `verify(sut)` | SUT is a real object | Assert real results; verify mock collaborators if needed. |
| Test needs excessive stubs to reach a private branch | SUT has too many responsibilities; fixture is coupled to internals | Consider extracting a class/collaborator and testing its own contract. |
| Refactoring a private method breaks many tests | Tests tied to helper names, call counts, or internal order | Switch assertions to observable behavior and business side effects. |
| Test stays green despite broken private calculation | Only stubbed an external result or asserted "does not throw" | Add boundary tests and assertions distinguishing right vs. wrong values, not just coverage. |

**Effective debugging:** start with expected public behavior; inspect inputs passed to the SUT; verify injected mock instances and stub arguments; then trace how private calculations alter outputs or side effects. Never start by looking for "private hacking" tricks.

## 13. Self-Check Practice Exercises

### Exercise A — Switching From "Testing Private" to "Testing Contracts"

Given `PriceCalculator` from Section 1, write three JUnit Jupiter tests calling `finalPrice(...)`:

1. `subtotal = 100_000`: no shipping fee added.
2. `subtotal = 99_999`: adds 5,000 cents.
3. `subtotal = -1`: throws `IllegalArgumentException`.

**Hint:**

```java
PriceCalculator calculator = new PriceCalculator();

assertEquals(100_000L, calculator.finalPrice(100_000));
assertEquals(104_999L, calculator.finalPrice(99_999));
assertThrows(IllegalArgumentException.class,
        () -> calculator.finalPrice(-1));
```

Mockito is unnecessary because `PriceCalculator` is pure logic.

### Exercise B — Catching a Discount Calculation Bug Without Calling Private Methods

Temporarily change the VIP discount in `calculatePayableCents` from `subtotal / 10` to `subtotal / 20`. Predict which tests in `CheckoutServiceTest` will fail and why. Restore the code after the experiment.

Add another boundary test for integer division, such as `subtotal = 19`: 1 cent discount, 18 cents due. Do not add a public getter just to inspect the discount amount.

### Exercise C — Protecting Meaningful Side-Effect Order

Add an external `AuditPublisher` requiring a `PAID` event **only after** the gateway returns a valid transaction ID and the receipt is saved. Design tests around public outputs/interactions using mocks for I/O dependencies and `InOrder` **only if ordering is contractual**. Do not verify private calls.

### Exercise D — Rejecting Invalid Inputs Before I/O

Add tests for an `Order` with `customerTier = "UNKNOWN"` and an `Order` with `id == null`. In each case, invoke `checkout`, assert `IllegalArgumentException`, and call `verifyNoInteractions(gateway, repository)`. Explain why this tests `validateOrder` through the public API.

### Exercise E — When to Extract a New Class?

A private method `calculateShippingRisk` has grown long with many branches, is used across two public workflows, and changes frequently with shipping policies. Analyze: keep it private or extract `ShippingRiskPolicy` into a separate class/interface? List at least two signs of an independent responsibility, then propose direct tests on the real policy and mocked I/O dependencies on the service.

### Exercise F — Spotting the Reflection Anti-Pattern

A test uses `getDeclaredMethod("calculatePayableCents", Order.class)` and `setAccessible(true)` while another test already asserts VIP/Standard receipts properly. List reasons to delete the reflection test, and name one rare situation where private reflection is more justified (such as testing a serialization framework whose own responsibility is introspection).

### Guided Answers and Acceptance Criteria

- **A:** Assertions through `finalPrice` protect both validation and shipping fees without calling `validate` or `shippingFee`.
- **B:** The VIP test with `123_459` and related boundaries catch the wrong formula because `paidCents` differs from expected; STANDARD tests alone will not catch a VIP-only bug.
- **C:** Verify ordering across **external collaborators** when required by spec; never verify private helpers.
- **D:** Combining `assertThrows` + `verifyNoInteractions` protects pre-side-effect rejection conditions.
- **E:** Extract when the policy has its own domain name, independent rate of change, multiple consumers, or overly heavy public test setup; do not extract merely to expose a method to tests.
- **F:** Reflection tests couple to names and signatures and are brittle to maintain; framework introspection is a different problem from domain unit testing.

## 14. Checklist When Testing Classes With Private Methods

- [ ] I can describe the **public behavior** callers or peer components expect.
- [ ] I invoke the real SUT via its public API and do not mock the logic under test.
- [ ] I choose inputs that exercise private branches with **observable consequences**.
- [ ] I assert contractual outputs, exceptions, or side effects rather than merely "executing lines."
- [ ] I mock only I/O boundary dependencies or hard-to-create sources; I do not try to stub private methods.
- [ ] I do not use reflection/`setAccessible` just to call private helpers in business unit tests.
- [ ] I do not widen visibility from `private` to `public`/`package-private` merely to write tests.
- [ ] I verify interactions and order only when truly required, avoiding over-verification on refactor.
- [ ] When private logic becomes overly complex, I evaluate **extracting a component with a clear responsibility**.
- [ ] I treat mocks, fakes, and spies as choices for collaborators, not the goal of tests.
- [ ] I do not treat 100% coverage or private test count as the sole measure of quality.
- [ ] I still maintain separate integration/contract tests for real payment/database adapters when required.

**Conclusion:** Private methods in Java are **implementation details of public behavior**. Good unit tests verify meaningful outcomes and side effects through the public API, catching bugs in private validation, normalization, and calculation without depending on helper names or structure. Mockito should isolate external collaborators, not break SUT encapsulation. When private logic genuinely represents an independent responsibility, extract it into a clearly named component and test that component's API. This keeps tests both effective at catching business bugs and resilient to refactoring.
