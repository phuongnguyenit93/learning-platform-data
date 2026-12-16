# `UnnecessaryStubbingException` and Unnecessary Shared Setup

When writing Java unit tests with **Mockito**, we often prepare mock responses via `when(...).thenReturn(...)` before running the service's real logic. In a test, if the SUT never uses that response, Mockito may throw `UnnecessaryStubbingException`. This error especially happens when teams put **all stubbing into `@BeforeEach` or shared helpers**, even though each test executes only one business branch.

This is a signal about **test quality and clarity**, not necessarily a bug in production. It can point to redundant setup, injecting the wrong mock, mismatched arguments, or a processing branch that is no longer executed. The right fix is usually **placing stubs close to the specific test that needs them**, rather than disabling strict checking globally.

This lesson belongs to the **Troubleshooting** chapter in the module on practicing test doubles and Mockito to isolate Java dependencies—from stubbing and argument matchers to `verify` and `ArgumentCaptor`. We will distinguish unused stubbing from wrong-argument errors, understand JUnit Jupiter's `MockitoExtension` lifecycle, fix shared fixtures, and use `lenient` only when there is a concrete reason. Examples use **Java 17, JUnit 5, and Mockito**, keeping the SUT real and verifying just enough business interactions so tests do not break during refactoring.

## 1. What Is an "Unused" Stubbing?

A *stubbing* is behavior configured before the SUT calls the mock:

~~~java
import static org.mockito.Mockito.when;

// Only declaring behavior, not yet a business call by the SUT.
when(prices.unitPriceCents("SKU-7")).thenReturn(1_250L);
~~~

It is meaningful when real code runs against the mock with a **matching** call:

~~~java
long price = prices.unitPriceCents("SKU-7"); // 1_250L
~~~

If the SUT exits early, calls a different mock, or calls `unitPriceCents("SKU-8")` instead of `"SKU-7"`, the stub above did not serve any required call.

A typical message at the end of a test:

~~~text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
Clean & maintainable test code requires zero unnecessary code.
...
Following stubbings are unnecessary:
  1. -> at ...CheckoutServiceTest.setUp(...:line)
Please remove unnecessary stubbings or use 'lenient' strictness.
~~~

The message above is an **illustrative template**, not guaranteeing exact wording or stack trace line numbers across every Mockito version. The most useful piece to read is the **declaration site of the suspected unnecessary stub**, often inside `setUp()` or a fixture helper.

**Do not confuse:** Calling `when(mock.method())` during stubbing does not count as the SUT having **used** that stub. And adding `verify(mock).method(...)` does not fabricate the missing call from business code.

## 2. Why Does Mockito Want to Catch Unused Stubs?

There are three practical reasons:

1. **Reduce noise:** A test for invalid input does not need to know SKU prices, payment status, or database responses. Stubbing them makes readers think they affect the outcome.
2. **Catch wiring mistakes:** If a test stubs `PricePort` A while the SUT uses `PricePort` B, the test may receive default prices, pass falsely, or fail cryptically. An ignored stub is a clue to investigate.
3. **Keep tests refactorable:** When a service removes an old lookup step, leftover stub setup reveals that the test still assumes obsolete behavior.

Yet **not every unused stub is a production bug**. A test intentionally verifying validation before calling dependencies can be completely right, while a shared fixture supplies an unrelated stub. In that case, **the test setup has the wrong scope**, not `validate()` having a bug.

### Do Not Just Make the Test "Green"

A common reaction:

~~~java
lenient().when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);
~~~

This statement suppresses strict-stubbing checks for the stub marked lenient. However, if the stub is genuinely unnecessary because the test needs no price, **deleting the stub** is the better answer. If the stub went unused because the SUT called the wrong dependency, leniency can **hide a real bug signal**.

## 3. Strict Stubbing Differs from Verification

Mockito has the concept of **strictness** to flag issues in how mocks are programmed. When using `MockitoExtension` with `Strictness.STRICT_STUBS`, Mockito can detect unused stubs or calls that conflict with declared stubbings.

| Mechanism | What does it check? | When does it happen? |
| --- | --- | --- |
| `when(...).thenReturn(...)` | Declares mock response. | Arrange / before calling SUT. |
| `UnnecessaryStubbingException` | One or more stubs went unused per strictness policy. | Usually at test/Mockito session teardown. |
| `PotentialStubbingProblem` | A mock method call has different arguments from stubbing where Mockito detects inconsistency. | Potentially right when the SUT calls the mock. |
| `verify(mock).method(...)` | Did a matching actual invocation occur? | After Act / after workflow completes. |
| `verifyNoInteractions(mock)` | Was any actual interaction recorded on the mock? | After Act; suitable for protecting uncalled branches. |
| `lenient()` on a stub | Skips certain strict stubbing checks for that stub. | When declaring the stub. |

Strict stubbing **does not mean** "every method must be verified". And `UnnecessaryStubbingException` is **not equivalent** to `Wanted but not invoked`: one is about a **prepared stub that went unused**, while the other is about a **verification expecting an invocation that was not observed**.

With JUnit Jupiter, `MockitoExtension` manages Mockito sessions per test run through its integration and defaults toward strict stubbing. Exact behavior depends on version/config; to enforce explicitly, you can declare:

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class ExplicitStrictnessTest {
    // @Test methods will be checked under the chosen strictness.
}
~~~

You do not need to add `@MockitoSettings` to every class if your stack's defaults already suffice; this example merely shows strictness is a **deterministic setting**, not a random IDE glitch.

## 4. Error Lifecycle Flow in JUnit Jupiter

~~~mermaid
flowchart TD
    J["JUnit Jupiter runs a test"] --> B["@BeforeEach builds fixture"]
    B --> S["Stubbings declared"]
    S --> A["SUT processes scenario"]
    A --> C{"Any call matching stub?"}
    C -->|Yes| U["Stub is used"]
    C -->|No| N["Stub remains unused"]
    U --> E["Test run ends<br/>MockitoExtension checks"]
    N --> E
    E --> F{"Strictness requires<br/>zero unused stubs?"}
    F -->|Unused stub exists| X["UnnecessaryStubbingException"]
    F -->|No| P["Test completes"]
~~~

What surprises developers is that all assertions inside the test body can **pass**, yet the test still fails at the end because the extension runs checks during test teardown. That is why the error appears **after the assert lines**, and the stack trace points to `@BeforeEach` rather than where the SUT computed something wrong.

**Right way to read it:** locate the specific stub listed in the message, and compare it against the **execution path of the test that just ran**. Do not delete all setup or switch the whole class to `LENIENT` before identifying the reason.

## 5. Java 17 Domain: Checkout with Early-Exit Branches

We use a real service with two data-reading ports and one order-saving port:

~~~java
import java.util.Objects;

record CheckoutCommand(String orderId, String sku, int quantity) {}

record StoredOrder(
    String orderId, String sku, int quantity, long totalCents
) {}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK
}

record CheckoutResult(CheckoutStatus status, long totalCents) {}

interface InventoryPort {
    boolean available(String sku, int quantity);
}

interface PricePort {
    long unitPriceCents(String sku);
}

interface OrderStore {
    void save(StoredOrder order);
}

final class CheckoutService {
    private final InventoryPort inventory;
    private final PricePort prices;
    private final OrderStore orders;

    CheckoutService(
            InventoryPort inventory,
            PricePort prices,
            OrderStore orders) {
        this.inventory = Objects.requireNonNull(inventory);
        this.prices = Objects.requireNonNull(prices);
        this.orders = Objects.requireNonNull(orders);
    }

    CheckoutResult checkout(CheckoutCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException(
                "Đơn hàng không hợp lệ"
            );
        }

        if (!inventory.available(
                command.sku(), command.quantity())) {
            return new CheckoutResult(
                CheckoutStatus.OUT_OF_STOCK, 0L
            );
        }

        long unitPrice =
            prices.unitPriceCents(command.sku());
        if (unitPrice < 0) {
            throw new IllegalStateException(
                "Đơn giá không hợp lệ"
            );
        }

        long total = Math.multiplyExact(
            unitPrice, command.quantity()
        );

        orders.save(new StoredOrder(
            command.orderId(),
            command.sku(),
            command.quantity(),
            total
        ));

        return new CheckoutResult(
            CheckoutStatus.CONFIRMED, total
        );
    }
}
~~~

This is the real SUT code for the lesson. `InventoryPort` and `PricePort` can be stubbed to simulate responses from external systems; `OrderStore` is the port producing business side effects to verify.

Key branches:

| Branch | Inventory | Price | Save | Result |
| --- | --- | --- | --- | --- |
| Invalid input | Not called | Not called | Not called | Throws `IllegalArgumentException`. |
| Insufficient stock | Called, returns `false` | Not called | Not called | `OUT_OF_STOCK`. |
| In stock, negative price | Called, returns `true` | Called, returns negative | Not called | Throws `IllegalStateException`. |
| Success | Called, returns `true` | Called, returns valid price | Called with exact data | `CONFIRMED` and total amount. |

A fixture that **declares both stubs for every test** creates unused stubs on branches that do not run all the way through. That is the core problem of this lesson.

## 6. Anti-Pattern: Stubbing Everything Inside `@BeforeEach`

Example intentionally containing redundant setup:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BadSharedStubbingTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock OrderStore orders;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
            inventory, prices, orders
        );

        // WRONG SCOPE: not every test needs these 2 stubs.
        when(inventory.available("SKU-7", 2))
            .thenReturn(true);

        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(1_250L);
    }

    @Test
    void inputSaiThiDungTruocMoiPhuThuoc() {
        CheckoutCommand invalid =
            new CheckoutCommand("ORD-7", "SKU-7", 0);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(invalid)
        );

        verifyNoInteractions(inventory, prices, orders);
    }
}
~~~

Execution trace:

1. JUnit and `MockitoExtension` prepare `@Mock` fields.
2. `setUp()` instantiates the SUT, then declares two stubs.
3. `service.checkout(invalid)` sees `quantity == 0` and throws `IllegalArgumentException`.
4. Zero calls to `inventory` or `prices` actually happen.
5. `assertThrows` and `verifyNoInteractions` in the test body are both **business-correct**.
6. When `MockitoExtension` ends the test under strict stubbing, both stubs from `setUp()` may be flagged **unused** and raise `UnnecessaryStubbingException`.

**Do not fix by making the SUT call inventory/price before validation.** That breaks business boundaries just to consume stubs. Fix the **test fixture**, not the SUT's validation rules.

### Why Does Shared Setup Easily Trigger This Error?

Any *early return*, exception, validation, or feature flag can cause some dependencies not to be called. Sharing `@BeforeEach` across tests does not mean every test follows the same execution path.

The more `when(...)` calls placed in setup, the harder it becomes for readers to tell which data **actually affects** each test's assertions.

## 7. Preferred Fix: `@BeforeEach` Builds the SUT, Each Test Stubs Its Own Data

Keep **shared structure** (constructing the service, wiring mocks) in `@BeforeEach`, and move **scenario data** into the specific test that needs it.

~~~java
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
class CheckoutServiceTest {
    @Mock InventoryPort inventory;
    @Mock PricePort prices;
    @Mock OrderStore orders;

    private CheckoutService service;

    @BeforeEach
    void setUp() {
        // Only construct the SUT. No shared stubs declared.
        service = new CheckoutService(
            inventory, prices, orders
        );
    }

    @Test
    void inputSaiThiKhongGoiPhuThuoc() {
        CheckoutCommand invalid =
            new CheckoutCommand("ORD-7", "SKU-7", 0);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(invalid)
        );

        verifyNoInteractions(inventory, prices, orders);
    }

    @Test
    void hetHangThiKhongHoiGiaVaKhongLuu() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(false);

        CheckoutResult actual = service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", 2)
        );

        assertEquals(
            new CheckoutResult(
                CheckoutStatus.OUT_OF_STOCK, 0L
            ),
            actual
        );

        verifyNoInteractions(prices, orders);
    }

    @Test
    void giaAmThiKhongLuu() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(true);
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout(
                new CheckoutCommand("ORD-7", "SKU-7", 2)
            )
        );

        verifyNoInteractions(orders);
    }

    @Test
    void thanhCongThiLuuDonDungDuLieu() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(true);
        when(prices.unitPriceCents("SKU-7"))
            .thenReturn(1_250L);

        CheckoutResult actual = service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", 2)
        );

        assertEquals(
            new CheckoutResult(
                CheckoutStatus.CONFIRMED, 2_500L
            ),
            actual
        );

        verify(orders).save(new StoredOrder(
            "ORD-7", "SKU-7", 2, 2_500L
        ));
    }
}
~~~

All methods above run the same **real SUT** and mock dependencies created by `MockitoExtension`. Stubbing mirrors the exact needs of each branch:

- Invalid input: **no stubs**.
- Out of stock: **only stub inventory**.
- Negative price: **stub inventory and prices**.
- Success: **stub inventory and prices**, verify saved order data.

Because `StoredOrder` is a Java `record`, `equals` compares by value; `verify(orders).save(expected)` is clear enough without an `ArgumentCaptor` unless a test genuinely needs to inspect an object hard to compare directly.

**Rule:** Shared setup should construct **test objects and wiring**; scenario-specific setup belongs in **that test's own Arrange section**.

## 8. Reusable Helpers Are Still Fine, Called from the Tests That Need Them

You do not need to duplicate long stubbing blocks across tests when multiple scenarios share the exact same preconditions. You can write helpers that **do not auto-run in `@BeforeEach`**:

~~~java
private void givenAvailableWithUnitPrice(
        String sku, int quantity, long price) {
    when(inventory.available(sku, quantity))
        .thenReturn(true);
    when(prices.unitPriceCents(sku))
        .thenReturn(price);
}
~~~

Only call the helper in tests where the SUT definitely uses **both stubs**:

~~~java
@Test
void thanhCongVoiHelperChung() {
    givenAvailableWithUnitPrice("SKU-7", 2, 1_250L);

    CheckoutResult actual = service.checkout(
        new CheckoutCommand("ORD-7", "SKU-7", 2)
    );

    assertEquals(
        new CheckoutResult(
            CheckoutStatus.CONFIRMED, 2_500L
        ),
        actual
    );
}
~~~

Conversely, **do not call that helper in the out-of-stock test**: that test must stub `inventory.available(...)` returning `false` and needs no price. A helper like `givenReadyForEverything()` returning all kinds of data is usually too broad, making hidden stubbings hard to trace.

As helpers grow, consider splitting them:

~~~java
private void givenStockAvailable(String sku, int qty) {
    when(inventory.available(sku, qty)).thenReturn(true);
}

private void givenUnitPrice(String sku, long price) {
    when(prices.unitPriceCents(sku)).thenReturn(price);
}
~~~

Helper names describe **preconditions** rather than exposing "Mockito stubbing" details; more importantly, each test must **call only the exact helpers it needs**.

## 9. Be Careful with `@Nested`, `@ParameterizedTest`, and Lifecycles

JUnit Jupiter provides many structures for reusing setup. None of them automatically make all stubs used.

### `@Nested`

If a `@BeforeEach` in the outer class sets up both inventory and price, nested tests checking invalid input or out-of-stock scenarios will still receive **unused stubs from the outer class**.

A readable organization:

~~~java
@Nested
class KhiTonKhoKhongDu {
    @Test
    void khongTraGia() {
        when(inventory.available("SKU-7", 2))
            .thenReturn(false);

        CheckoutResult result = service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", 2)
        );

        assertEquals(
            CheckoutStatus.OUT_OF_STOCK,
            result.status()
        );
    }
}
~~~

This snippet sits inside `CheckoutServiceTest`; it requires importing `org.junit.jupiter.api.Nested`. The outer class still creates the SUT in `@BeforeEach` **with zero stubbing**.

### `@ParameterizedTest`

A parameterized test executes multiple **independent invocations**. If two stubs are placed in setup while some cases pass invalid input, those invalid runs will not use them.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

// Placed in CheckoutServiceTest, using service/inventory/prices/orders fields.
@ParameterizedTest
@ValueSource(ints = {0, -1, -50})
void soLuongKhongHopLeThiKhongHoiCongNgoai(int quantity) {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            new CheckoutCommand("ORD-7", "SKU-7", quantity)
        )
    );

    verifyNoInteractions(inventory, prices, orders);
}
~~~

Never stub for **forbidden calls**. With multiple scenarios having different conditions inside a single test template, split the cases or configure Arrange from an **explicit contract** per case instead of one all-purpose fixture.

### `@TestInstance(PER_CLASS)`

`PER_CLASS` reuses the test class instance; it is **not a directive telling Mockito to auto-clear arbitrary fields**. If a test holds a stateful fake `Map`, a stateful counter on the SUT, or a manually created mock outside the extension lifecycle, state can leak across tests. The simplest approach for unit tests is the default **`PER_METHOD`** and constructing a fresh SUT in `@BeforeEach`.

How `UnnecessaryStubbingException` is reported by **JUnit 4 runners/rules** vs. **JUnit Jupiter `MockitoExtension`** can differ due to session scope and versions. Do not assume a shared setup is clean simply because it once passed under another runner.

## 10. Wrong-Argument Errors: Not Always Just an Extra Stub

A stub may go unused because the SUT called the **same method with different arguments**:

~~~java
// Arrange:
when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

// Act (suppose real code calls):
// prices.unitPriceCents("sku-7")
~~~

If the test uses `Strictness.STRICT_STUBS`, Mockito may report `PotentialStubbingProblem` upon detecting a **stubbing argument mismatch**, often right when the SUT calls the mock. In other situations, it may return the default answer for the unmatched call and then report an unused stub at teardown.

Do not immediately mask it with `lenient()`. First ask:

1. **Business contract:** Must SKUs be normalized to uppercase?
2. **Test data:** Does the stub use the exact SKU the SUT is permitted to send?
3. **Mockito matchers:** Should you use `eq("SKU-7")`, or would a broader matcher hide bugs?
4. **Overloads:** Is Java resolving the right method and parameter types?
5. **Mock instance:** Is the stub placed on the exact object injected into the SUT?

Example when a typed matcher is warranted:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyInt;

when(inventory.available(eq("SKU-7"), anyInt()))
    .thenReturn(true);
~~~

Once a matcher is used in a Mockito call, wrap remaining literals in `eq(...)`. Yet if quantity `2` is an important contract, stubbing the exact `available("SKU-7", 2)` catches bugs better than `anyInt()`.

**Do not fix stubbing mismatches by replacing every argument with `any()`.** That can make tests green by accepting bad data that ought to be caught.

## 11. Injecting the Wrong Mock: A Stronger Signal Than Simple Setup Clutter

Another anti-pattern is stubbing one mock while passing a second mock to the service:

~~~java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

PricePort prepared = mock(PricePort.class);
PricePort actuallyUsed = mock(PricePort.class);

when(prepared.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

// SUT receives actuallyUsed; prepared is never called.
CheckoutService service = new CheckoutService(
    inventory, actuallyUsed, orders
);
~~~

In this conceptual example, `inventory` and `orders` come from the test fixture. The test may receive the default price `0L` from `actuallyUsed`, while the stub on `prepared` serves nothing. When `prepared` is managed in a strict stubbing session, the unused-stubbing error helps expose the wiring defect.

**Fix:** pass the **exact stubbed mock** to the constructor:

~~~java
CheckoutService service = new CheckoutService(
    inventory, prepared, orders
);
~~~

Do not add `lenient()` to hide that the SUT is using the wrong dependency. With Spring `@SpringBootTest`, a local `@Mock` field does not automatically replace a bean in `ApplicationContext`; to control Spring wiring, use the bean-override mechanism suited to your Spring version rather than inferring from matching field names.

Also, a test calling a mock directly and asserting the value returned by `when(...)` is only testing the **test double**, not real SUT code.

## 12. When Can `lenient()` Be Acceptable?

There are special fixtures with valid reasons to **allow** a stub to go unused across some tests:

- A test harness reused across many third-party scenarios where splitting setup is prohibitively costly during migration.
- Optional framework callbacks behaving differently across environments, while the test still maintains **independent assertions** protecting the contract.
- Low-risk mock configuration that may or may not be invoked, while critical business interactions are verified separately with normal mocks.

When an exception is genuinely warranted, **limit leniency to that specific stubbing**:

~~~java
import static org.mockito.Mockito.lenient;
import static org.mockito.Mockito.when;

@BeforeEach
void setUp() {
    service = new CheckoutService(
        inventory, prices, orders
    );

    // Only use when a common stub is deliberate
    // and cannot cleanly be moved to individual tests.
    lenient().when(prices.unitPriceCents("SKU-7"))
        .thenReturn(1_250L);
}
~~~

This is an **exceptional** example, not a recommended design. If tests only use `prices` in one or two scenarios, **move the stub into those specific tests** and drop `lenient()`.

### Three Option Scopes and Trade-offs

| Configuration | Scope | Trade-off |
| --- | --- | --- |
| Local stub, keeping strict default | One scenario | **Preferred:** clear, catches unused stubs. |
| `lenient().when(...)` | One specific stubbing | Permits that stub to be unused; relaxes strictness for that stub only. |
| `@MockitoSettings(strictness = Strictness.LENIENT)` | Entire extension-managed test class | Much broader; can mask other wrong/unused stubbings. |

Broadest configuration:

~~~java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyCompatibilityTest {
    // Deliberate migration measure if agreed by the team.
}
~~~

**Do not make global `LENIENT` the project's default template.** Disabling checks silences signals that detect misused dependencies, wrong matchers, or bloated setup. If applied temporarily, document the scope, reason, owner, and plan to narrow it down.

## 13. Do Not Confuse `lenient` with `stubOnly` or `reset`

These concepts all affect test doubles yet solve **different problems**:

| API / mechanism | Meaning | Fixes root cause of unused stubs? |
| --- | --- | --- |
| `lenient().when(...)` | Relaxes strict stubbing checks for the selected stub. | **No**, only alters warning handling. |
| `@MockitoSettings(strictness = LENIENT)` | Relaxes strictness at class level. | **No**, with an even wider scope. |
| `withSettings().stubOnly()` | Mock only supplies answers and retains no history for verification. | **Should not be treated as a way to turn off strict stubbing**; distinct concepts. |
| `Mockito.reset(mock)` | Clears stubbings and interaction history on the mock. | May erase traces, yet usually masks bad fixture design. |
| `clearInvocations(mock)` | Clears invocation history, keeps stubbing. | Does not make an unused stub used. |
| `verify(mock).method(...)` | Demands an actual invocation occurred. | Does not cause an unused stub to be consumed. |
| `verifyNoMoreInteractions(...)` | Checks for unverified interactions. | Does not substitute for unused stubbing checks. |

Anti-pattern example:

~~~java
// Do not "fix" strictness by resetting right before teardown.
// Resetting the mock also wipes diagnostic information.
// Mockito.reset(prices);
~~~

A `stubOnly` mock does not record invocations for verification, yet should never be chosen just to "cure" `UnnecessaryStubbingException`. If a test actually needs to prove a method **was not called**, it still needs a **verifiable** mock; `stubOnly` discards the very evidence you need to check.

## 14. Notes When Using Spies and `void` Methods

Sometimes setup errors get confused with another problem: stubbing a **spy** can **execute real code during setup**.

~~~java
import static org.mockito.Mockito.spy;
import static org.mockito.Mockito.when;
import java.util.List;

List<String> real = new java.util.ArrayList<>();
List<String> spyList = spy(real);

// DO NOT do this if the real call has side effects,
// needs unavailable data, or throws exceptions:
// when(spyList.get(0)).thenReturn("first");
~~~

With a spy, `when(spy.method())` can run the real method during declaration. For instance, `get(0)` on an empty list throws `IndexOutOfBoundsException` **before the SUT even runs**, which is completely different from `UnnecessaryStubbingException`.

When intentional partial mocking is required, use do-style:

~~~java
import static org.mockito.Mockito.doReturn;

doReturn("first").when(spyList).get(0);
~~~

By default, mock the SUT's **I/O ports** instead of spying stateful services. If a test must call real code in `@BeforeEach` just to stub, the fixture becomes hard to understand and prone to hidden side effects.

For `void` methods, Mockito mocks default to doing nothing; writing `doNothing().when(writer).save(...)` in every test is often **unnecessary stubbing**. If the goal is verifying "when failing, do not save", simply run the SUT and write:

~~~java
verifyNoInteractions(orders);
// Or verify(orders, never()).save(any()) if reading on the port is still allowed.
~~~

Do not stub a method that is forbidden to be called just to assert it was never called.

## 15. Asynchronous Code: Test Ends Before the Mock Is Called

With an SUT running a `CompletableFuture` or background worker, a stub can be seen by Mockito as **unused** when the test/session finishes, even though the worker intends to call it **later**.

~~~java
// DELIBERATELY INSUFFICIENT pattern:
when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

service.startAsync(); // Fire-and-forget API returning immediately.

// Test finishes without a workflow completion signal.
~~~

When the extension checks strict stubbing, the unexecuted callback leaves the stub unused. If the worker runs late, it also risks calling the mock **after teardown**, contaminating other tests.

**The solution is not adding `Thread.sleep(200)`.** Design the SUT to return a `CompletionStage`/`Future` or expose a completion signal, then wait with a timeout bound:

~~~java
import java.util.concurrent.CompletionStage;
import java.util.concurrent.TimeUnit;

// Illustrative skeleton for a service with a proper async API.
CompletionStage<CheckoutResult> completion =
    asyncService.checkoutAsync(command);

CheckoutResult result = completion
    .toCompletableFuture()
    .get(2, TimeUnit.SECONDS);

// Only assert + verify / finish test after completion.
assertEquals(CheckoutStatus.CONFIRMED, result.status());
~~~

The snippet above is a **design skeleton**, not a runnable method on the synchronous `CheckoutService` in section 5; `asyncService` assumes a separate SUT with a proper completion-contract API.

**Important:** a completion future is only sufficient if that future represents **all work under test**, including calls to the relevant dependencies. If the implementation spawns a detached "fire-and-forget" task not tied to the future, the test can still exit too early.

## 16. Step-by-Step `UnnecessaryStubbingException` Diagnostic Workflow

When CI fails, do not start with `lenient()`. Follow the flowchart:

~~~mermaid
flowchart TD
    A["UnnecessaryStubbingException"] --> B["1. Inspect listed stub declaration line"]
    B --> C{"Is stub in shared setup/helper?"}
    C -->|Yes| D["Move stub into the test that actually needs it"]
    C -->|No| E{"Does SUT take the branch needing the stub?"}
    E -->|No| F["Remove stub if outside scenario"]
    E -->|Yes| G{"Correct mock instance, method, and arguments?"}
    G -->|No| H["Fix wiring / overload / matcher / data"]
    G -->|Yes| I{"Has async workflow completed?"}
    I -->|No| J["Await completion signal; clean up workers"]
    I -->|Yes| K["Check versions, mock session, and strictness"]
    D --> L["Re-run single test and suite"]
    F --> L
    H --> L
    J --> L
    K --> L
~~~

### Step 1 — Read the Highlighted Stubbing Line

If the stack trace points to `CheckoutServiceTest.setUp()`, start with the stubs inside `@BeforeEach`. Do not conclude "Mockito library bug" without inspecting the stubbing itself.

### Step 2 — Confirm the Actual Execution Path

Use outcome assertions or breakpoints to tell whether the SUT stopped at validation, inventory, pricing, or saving. A stub for an unvisited branch is a candidate for **deletion or relocation**.

### Step 3 — Confirm the Exact Mock Instance

If the test declares `@Mock PricePort prices` yet the SUT was built with another fake/real `PricePort`, stubbing on `prices` is irrelevant. Check constructor wiring before touching matchers.

### Step 4 — Check Arguments and Overloads

Stubbing `price("SKU-7")` does not serve `price("sku-7")`. Overloaded methods with the same name do not share stubs either. If the real issue is wrong arguments, fix the data/SUT per contract.

### Step 5 — Confirm No Background Work Remains Pending

If the test is async, wait for bounded completion and clean up. Do not bump arbitrary sleeps or replace knowing workflow completion with `verify(timeout(...))`.

### Step 6 — Consider Leniency Only When Intentional

If a fixture has a documented reason for an optional stub, apply `lenient()` to **that specific stub**, not by lowering strictness across the entire test suite reflexively.

### Step 7 — Re-Run Isolated and Inside the Suite

An error appearing only in the full suite may relate to shared state, lifecycle, test ordering, or manually created unreset mocks. Check `@Nested`/`@ParameterizedTest` setups and context caching if using external frameworks.

## 17. Table of Related Yet Distinct Errors

| Symptom | Likely cause | Appropriate handling |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Unused stub, often in shared setup. | Delete or move stub to the test using it; verify wiring. |
| `PotentialStubbingProblem` | Invocation mismatches stub arguments under strict stubbing. | Check method/arguments/overloads and stub policy. |
| `Wanted but not invoked` | `verify(...)` expects an unobserved call. | Check branch, exact mock, async completion. |
| `NoInteractionsWanted` | `verifyNoInteractions(...)` met a real call. | Determine if it is a business bug or overly broad verification. |
| `InvalidUseOfMatchersException` | Matcher used in wrong context or mixed with literals. | Use Mockito matchers of right types and `eq(...)` as needed. |
| `WrongTypeOfReturnValue` | Stub returns incompatible type for chosen method. | Check overloads/generics, spy stubbing, and return type. |
| `NullPointerException` on `@Mock` field | Missing `MockitoExtension`/mock init, or shadowed field. | Fix annotation lifecycle and wiring. |
| `NotAMockException` | Real object passed to mock-only Mockito API. | Identify right test double; never `verify` real objects. |
| `UnfinishedStubbingException` | `when(...).thenReturn(...)` chain incomplete. | Complete stubbing and avoid unsafe nested stubbing. |
| `MockitoException` mocking final/static | Mock maker, agent, JDK, or unsupported class type. | Diagnose engine/instrumentation; unrelated to unused stubs directly. |
| Fails only under parallel CI | Shared mutable fixture, background task, or overlapping mock sessions. | Isolate per-test, await completion, manage lifecycle. |

**Each exception maps to a distinct mechanism.** A change like enabling `lenient` might hide `UnnecessaryStubbingException` yet **will not fix** a `NullPointerException` from forgetting to initialize mocks or a `ClassCastException` from bad data.

## 18. Anti-Patterns Making Tests Brittle After Refactoring

### "Base Test Class Prepares All Stubs"

A base class holding 15 `when(...)` statements to serve 30 tests is a design smell: modifying one branch breaks unrelated tests due to unused stubs, and readers must scroll across multiple classes to understand Arrange.

Prefer builders/fixtures for **real input data** and small helpers for **scenario-required stubs**, avoiding a sprawling global stubbing script.

### "Keep the Stub Alive with a Dummy Call in the Test"

~~~java
// Counterexample: do not call the mock just to "consume" the stub.
when(prices.unitPriceCents("SKU-7"))
    .thenReturn(1_250L);

prices.unitPriceCents("SKU-7"); // Not a call made by the SUT.

service.checkout(invalid);
~~~

A manual call on the mock may stop strict stubbing from complaining, yet the test has **cheated the unused-stubbing detector** while adding zero business evidence.

### "Stub Everything Then Call `verifyNoMoreInteractions`"

`verifyNoMoreInteractions(...)` checks for unverified interactions, not unused-stub cleanup. Verifying every internal read just to be "clean" makes tests fragile during refactoring even when outputs stay identical.

### "Enable `LENIENT` Across the Whole Repository"

This reduces visible errors while silencing valuable diagnostics. Keep strict stubbing as the default, fix test structure, and scope exceptions narrowly.

### "Test Mainly Tests the Framework"

If a test merely does `when(mock.foo()).thenReturn(x)` then `assertEquals(x, mock.foo())`, it never exercises the SUT. When warned, do not pile on verifications; rewrite the test to invoke the real production code you want to protect.

## 19. Practice Exercises and Suggested Answers

### Exercise A — Detecting Unused Stubs by Branch

Given fixture:

~~~java
@BeforeEach
void init() {
    service = new CheckoutService(inventory, prices, orders);
    when(inventory.available("SKU-7", 2)).thenReturn(true);
    when(prices.unitPriceCents("SKU-7")).thenReturn(1_250L);
}
~~~

Write three tests: (1) quantity `0`; (2) out of stock; (3) success. Explain **which stub is unnecessary** in each test and move stubs to the proper scope.

**Suggested answer:**

- Quantity `0`: **both** stubs are unnecessary; the test needs no stubbing at all.
- Out of stock: only `inventory.available("SKU-7", 2)` returning `false` is needed; **no price stub needed**.
- Success: both inventory `true` and price `1_250L` are used by the SUT; verify `orders.save(...)` and assert total `2_500L`.

Never alter the service to query prices on invalid input.

### Exercise B — Error Due to Wrong Argument

Test declares:

~~~java
when(prices.unitPriceCents("SKU-7")).thenReturn(1_250L);
~~~

yet the SUT calls `unitPriceCents("sku-7")`. Determine:

1. When do you see `PotentialStubbingProblem`, and when might you see an unused stub?
2. If the contract requires normalizing SKU to uppercase, fix the SUT or switch the matcher to `anyString()`?
3. If the contract allows preserving lowercase, is test data setting the wrong expectation?

**Hint:** check the contract first, inspect the mock invocation, and keep data/arguments specific enough. Never assume broader matchers are the default fix.

### Exercise C — When Is a `lenient` Stub Reasonable?

A legacy test harness has a default response for an optional callback invoked by a framework in certain configurations.

Write two options: (1) move stubbing into tests that actually use the callback; (2) apply `lenient().when(...)` to **one stub** if splitting is infeasible during migration. Explain **why you should not** set `@MockitoSettings(strictness = LENIENT)` for all new tests.

**Hint:** document the reason for leniency, affected scope, remaining business assertions, and the plan to remove the temporary config.

### Exercise D — Proper Negative Testing

Requirement: on invalid input, the SUT must throw an error and **must not call any external dependency**.

~~~java
@Test
void validationFail() {
    CheckoutCommand invalid =
        new CheckoutCommand("ORD-7", "SKU-7", 0);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(invalid)
    );

    verifyNoInteractions(inventory, prices, orders);
}
~~~

Explain why there is no `when(...)` in this test, and why `verifyNoInteractions(...)` adds business value **without being a workaround for an unused stub**.

### Exercise E — Async and Teardown Timing

A service returns `CompletableFuture<CheckoutResult>`; the test stubs pricing and calls the service without awaiting the future. After the test finishes, the worker finally calls `prices.unitPriceCents(...)`.

Propose how the test can use `get(timeout, unit)` or a controllable executor to ensure all SUT calls are observed before Mockito checks stubbing. If the future only represents "request accepted" rather than "processing finished", what completion signal is needed?

**Hint:** `Thread.sleep` cannot replace a completion signal; a worker still running post-test causes flakiness or interacts with torn-down mocks.

## 20. Diagnostic Checklist Before Using `lenient`

- **Exact message:** Is it truly `UnnecessaryStubbingException`, not an argument mismatch or verification failure?
- **Exact line:** Did you inspect the stubbing line Mockito listed?
- **Scope:** Is the stub inside `@BeforeEach`/base class/shared helper while only some tests use it?
- **Branch:** Does the SUT have an early return, validation, exception, or feature flag preventing the stub from being reached?
- **Mock instance:** Does the SUT use the exact stubbed mock instead of another mock or bean?
- **Arguments:** Do method, overload, data, and matchers match the actual call?
- **Timing:** If async, did the test await workflow completion before teardown?
- **Test isolation:** Are there no uncontrolled shared mocks/stubs/fakes between tests?
- **Deletable?** If the stub belongs to an unexecuted branch, can it be **deleted** outright?
- **Movable?** Can `when(...)` live inside the test that uses it rather than every test?
- **Helpers:** If duplication is high, do helpers create **only the required stubs**?
- **Strictness:** Are you keeping `STRICT_STUBS` as a useful diagnostic tool?
- **Exception:** If `lenient()` is truly needed, is it scoped to **one stub** with a documented reason?
- **No reset:** Are you avoiding `reset(...)`/dummy calls just to erase traces?
- **Verification:** Do assertions check real outcomes, and do verifications guard only business-critical interactions?
- **Regression:** Did you run the test alone and in the full suite to detect ordering/state dependencies?
- **Boundaries:** Did you distinguish unit test mocking from integration tests for HTTP, database, and Spring wiring when real behavior must be verified?

**References:** [Mockito `UnnecessaryStubbingException` Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/exceptions/misusing/UnnecessaryStubbingException.html), [Mockito `Strictness`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/quality/Strictness.html), [Mockito `PotentialStubbingProblem`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/exceptions/misusing/PotentialStubbingProblem.html), [Mockito `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html), and [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/). Always verify exact strictness and lifecycle details against your project's Mockito/JUnit versions.

**Key takeaway:** `UnnecessaryStubbingException` usually does not ask for an extra `lenient()` call; it asks you to **question why a response was declared when the SUT did not use it**. In most cases, the cause is overly broad stubbing in `@BeforeEach`, an early-exit branch, mismatched arguments, or injecting the wrong mock. Prefer **constructing the SUT in setup and stubbing right inside the scenario needing the data**, keep strict stubbing enabled to catch real mistakes, and relax only a single stub when there is a well-understood reason. That keeps Mockito tests focused, low-noise, and resilient to refactoring.
