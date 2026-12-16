# `@BeforeEach`, `@AfterEach`, and the Limits of Shared Setup

## Learning Objectives

In a test class with multiple `@Test` methods, we often want to avoid repeating the creation of services, mocks, and input data. JUnit Jupiter (JUnit 5) provides `@BeforeEach` and `@AfterEach` for setup and cleanup **for each test execution**. However, dumping every `when(...).thenReturn(...)` call into `@BeforeEach` can make tests hard to understand, create **unused stubbings**, and make results depend on shared data.

In the **JUnit Integration** chapter of the test double and Mockito practice module, this lesson helps you:

- Distinguish the `@BeforeEach`, `@Test`, and `@AfterEach` lifecycle and fixture scope.
- Combine `@ExtendWith(MockitoExtension.class)` with `@Mock`, `@Captor`, a real SUT, and strict stubbing.
- Place **genuinely shared setup** in `@BeforeEach`, while keeping scenario-specific stubs in individual tests.
- Explain why `STRICT_STUBS` can report `UnnecessaryStubbingException` when shared setup is overly broad.
- Use `@AfterEach` to close resources that actually need closing; prefer `try-with-resources` for locally scoped `MockedStatic` or `MockedConstruction`.
- Write independent tests that do not rely on execution order, mutable state, or configuration from earlier tests.

## 1. When Does JUnit Jupiter Invoke Lifecycle Methods?

In a standard test lifecycle, a single execution proceeds in this order:

```text
JUnit creates/prepares test instance
    ↓
Extensions run appropriate callbacks
    ↓
@BeforeEach: prepare fixture for the current test execution
    ↓
@Test: execute scenario and assertions
    ↓
@AfterEach: clean up for the current test execution
    ↓
Extensions complete lifecycle and post-test checks (if any)
```

The diagram depicts the high-level flow: the **exact ordering of individual extension callbacks** also depends on JUnit APIs and configuration. The key point is that `@BeforeEach` and `@AfterEach` belong to **each test execution**, not once for the entire class.

Minimal example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CounterLifecycleTest {
    private int counter;

    @BeforeEach
    void setUp() {
        counter = 0;
    }

    @AfterEach
    void tearDown() {
        // Only clean up if the test owns resources that must be released.
    }

    @Test
    void incrementsOnce() {
        counter++;
        assertEquals(1, counter);
    }

    @Test
    void incrementsTwice() {
        counter += 2;
        assertEquals(2, counter);
    }
}
```

With the default `@TestInstance(TestInstance.Lifecycle.PER_METHOD)`, JUnit Jupiter typically creates a **new test instance for each test method**. Even so, `@BeforeEach` remains very useful for expressing deliberate, uniform initialization across tests.

If using `@TestInstance(PER_CLASS)`, methods can share the **same test instance**; `@BeforeEach` still runs before every test execution, but fields that are not reset may retain state from the previous run. You should never rely on JUnit happening to run tests in a specific order.

## 2. Distinguishing Three Setup Categories

In Mockito tests, clearly separate three concerns:

| Category | Example | Usually Appropriate Location |
|---|---|---|
| **Common structural wiring** | Creating real `OrderService` from `@Mock PriceCatalog` and `@Mock ReceiptSender` | `@BeforeEach` |
| **Scenario-specific stubbing** | `when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L)` | **Inside the test that needs that stub** |
| **Resource cleanup** | Closing `MockedStatic`, sessions, or resources with explicit lifecycles | `try-with-resources` or `@AfterEach` |

What you should avoid is treating `@BeforeEach` as a "warehouse of every stubbing that might ever be needed", hoping individual tests will simply ignore unrelated stubs. **Reusing setup code** is not a higher priority than **test independence and readability**.

A pattern that usually works well:

```java
@Mock PriceCatalog catalog;
@Mock ReceiptSender sender;
private OrderService service;

@BeforeEach
void setUp() {
    service = new OrderService(catalog, sender);
}

// Each @Test stubs only the dependency responses it needs.
```

`@Mock` fields are initialized by Mockito via the extension; `OrderService` remains a real object. Do not call `Mockito.mock(...)` on the service containing the logic under test.

## 3. Running Example: An Ordering Service with Two Dependencies

Suppose a service takes a product SKU, quantity, and email. It queries the price, computes the total, sends a receipt, and returns the result. If the input is invalid, it must stop **before calling any dependency**.

**Application code (Java 17+):**

```java
record Receipt(String sku, int quantity, long totalCents) {}

record OrderResult(String sku, long chargedCents) {}

interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface ReceiptSender {
    void send(String email, Receipt receipt);
}

final class OrderService {
    private final PriceCatalog catalog;
    private final ReceiptSender sender;

    OrderService(PriceCatalog catalog, ReceiptSender sender) {
        this.catalog = catalog;
        this.sender = sender;
    }

    OrderResult place(String sku, int quantity, String email) {
        if (sku == null || sku.isBlank()
                || quantity <= 0
                || email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }

        long price = catalog.unitPriceCents(sku);
        if (price <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(price, quantity);
        sender.send(email, new Receipt(sku, quantity, total));
        return new OrderResult(sku, total);
    }
}
```

In the tests below, `PriceCatalog` and `ReceiptSender` are mocks. Mockito does not read a real price catalog or send real emails. `OrderService` **must be the real SUT** so we can verify validation, multiplication, and the decision of when to send a receipt.

## 4. Recommended Style: Shared Wiring, Separate Stubbing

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
class OrderServiceTest {
    @Mock PriceCatalog catalog;
    @Mock ReceiptSender sender;

    private OrderService service;

    @BeforeEach
    void setUp() {
        // Only set up shared objects and dependency wiring.
        service = new OrderService(catalog, sender);
    }

    @Test
    void sendsReceiptForValidOrder() {
        // Given: only this test needs a valid unit price.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);

        // When
        OrderResult result = service.place(
            "SKU-7", 2, "an@example.com"
        );

        // Then
        assertEquals(new OrderResult("SKU-7", 5_000L), result);
        verify(sender).send(
            "an@example.com",
            new Receipt("SKU-7", 2, 5_000L)
        );
    }

    @Test
    void rejectsBlankSkuWithoutTouchingCollaborators() {
        // Given: no stubbing needed because validation must stop early.

        // When + Then
        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(" ", 2, "an@example.com")
        );
        verifyNoInteractions(catalog, sender);
    }

    @Test
    void doesNotSendReceiptWhenPriceUnavailable() {
        // Given: only the missing-price branch needs an invalid price.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(0L);

        // When + Then
        assertThrows(
            IllegalStateException.class,
            () -> service.place("SKU-7", 2, "an@example.com")
        );
        verifyNoInteractions(sender);
    }
}
```

**Why is this approach stable?**

- All three tests share the same SUT and dependencies, so placing the constructor in `@BeforeEach` makes sense.
- The two tests that query the catalog declare their **own answers**, avoiding reliance on ambiguous default return values.
- The validation test stubs nothing; `verifyNoInteractions` protects the requirement of **no side effects on invalid input**.
- The success test asserts the **result** and verifies the **receipt payload** — without checking every internal step just because Mockito allows it.

`Receipt` is a `record`, so value-based equality works well. For complex DTOs or mutable objects, `ArgumentCaptor<Receipt>` can help inspect specific fields; you do not need to add a captor when direct comparison is already sufficient.

## 5. Error-Prone Style: Stubbing Everything in `@BeforeEach`

Consider the following version. It appears to eliminate repeating `when(...)`, yet it creates an unused stub in the validation test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OversharedStubbingExampleTest {
    @Mock PriceCatalog catalog;
    @Mock ReceiptSender sender;
    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(catalog, sender);
        // Avoid: every test creates this stub, even when not needed.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
    }

    @Test
    void rejectsBlankSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(" ", 2, "an@example.com")
        );
    }
}
```

With `MockitoExtension` using **`STRICT_STUBS`**, the validation assertion may PASS, yet after the test Mockito detects that the stub `unitPriceCents("SKU-7")` was never used and reports **`UnnecessaryStubbingException`**.

The error does not mean the service's validation is wrong. It indicates that the fixture prepared behavior **that does not belong to the scenario under test**. Preferred fix: remove the stub from `@BeforeEach` and place it in the success test if actually needed.

### Why shouldn't you immediately reach for `lenient()`?

```java
// May suppress the warning, but does not make the test clearer:
lenient().when(catalog.unitPriceCents("SKU-7"))
    .thenReturn(2_500L);
```

`lenient()` is helpful in specific justified cases, but using it to keep a meaningless stub around is **hiding the symptom instead of fixing the fixture**. If every test in the class genuinely uses a common stub, confirm that across the actual scenarios; if only a subset needs it, move the stub to those specific tests.

## 6. Conditional Shared Helpers: Reducing Duplication Without Unused Stubs

If multiple tests need a product with a unit price, you can create a helper that **does not run automatically**:

```java
private void givenPrice(String sku, long cents) {
    when(catalog.unitPriceCents(sku)).thenReturn(cents);
}
```

In a test:

```java
@Test
void discountsAreNotAppliedToBasePrice() {
    givenPrice("SKU-7", 2_500L);

    assertEquals(
        new OrderResult("SKU-7", 5_000L),
        service.place("SKU-7", 2, "an@example.com")
    );
}
```

Here `givenPrice` is an illustrative helper **inside the same test class** that holds the `catalog` and `service` fields from Section 4. The benefit of a helper is expressing input setup in readable domain language. However, if a helper merely hides a clear single line behind a vague name like `initAllMocks()`, it can make it harder for readers to diagnose why a test failed.

**Rule of thumb:** extract helpers for **meaningful** repeated setup, not mechanically for every Mockito call. A helper should not contain assertions or interact with multiple dependencies unrelated to its name.

## 7. What Should `@AfterEach` Actually Do?

`@AfterEach` runs after each test execution and is typically used to **release resources owned by the test**: closing a test session/connection, deleting test-specific temporary files, unregistering listeners, or closing a scoped mock.

It is **not** the place to put `Mockito.reset(mock)` for every mock just to prepare for the next test. When using `MockitoExtension` and per-test independent fixtures, mocks are managed according to the test lifecycle; resetting unnecessarily discards stubbings/interaction history and can mask design issues.

| Situation | Is `@AfterEach` Needed? | Preferred Handling |
|---|---|---|
| `@Mock` field managed by `MockitoExtension` | **No** just to reset | Let the extension manage it |
| Real SUT containing only pure logic | Usually **no** | No artificial cleanup needed |
| `MockedStatic` used in a single test | Usually **no** | Use `try-with-resources` directly in the test |
| Scoped mock opened in `@BeforeEach` | **Yes**, if choosing lifecycle-based opening | Close the scope properly in `@AfterEach` |
| Manually created test file/connection/listener | Usually **yes** or local `AutoCloseable` | Clean up the exact resource |
| Mutable static application variable modified by a test | May need explicit restoration | Do not assume Mockito rolls it back |

In JUnit Jupiter, `@AfterEach` is a cleanup hook, and the test framework still invokes it when a test fails. Still, if a resource is opened locally, **`try-with-resources` close to where it is opened** usually makes ownership much clearer to readers.

## 8. `try-with-resources` Example: Scoped Static Mock Without Leaks

Mockito provides `MockedStatic<T>` and `MockedConstruction<T>` controllers for static/constructor mocking. They are not regular mock instances; **they must be closed** to prevent the mock scope from remaining active on the thread holding the registration.

Example using a static method with a deterministic real result:

```java
final class LegacyFeeTable {
    private LegacyFeeTable() {}

    static int percent() {
        return 2;
    }
}

final class FeeCalculator {
    long withFee(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return Math.addExact(
            amount,
            Math.multiplyExact(amount, LegacyFeeTable.percent()) / 100
        );
    }
}
```

Unit test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class FeeCalculatorScopedTest {
    @Test
    void restoresRealStaticBehaviorAfterEachLocalScope() {
        FeeCalculator calculator = new FeeCalculator();
        assertEquals(102L, calculator.withFee(100L));

        try (MockedStatic<LegacyFeeTable> fees =
                 mockStatic(LegacyFeeTable.class)) {
            fees.when(LegacyFeeTable::percent).thenReturn(5);

            assertEquals(105L, calculator.withFee(100L));
            fees.verify(LegacyFeeTable::percent);
        }

        // After close(), static calls run real logic again.
        assertEquals(2, LegacyFeeTable.percent());
        assertEquals(102L, calculator.withFee(100L));
    }
}
```

Here, `try-with-resources` invokes `close()` even if an assertion inside the scope throws an error. Both the Then phase and `verify` stay **inside the open scope**. This matters because `MockedStatic` does not share the same lifecycle as a `@Mock` instance.

Calling `reset()` or `clearInvocations()` on a scoped mock does not replace `close()`: they modify stubbing/invocation state, not terminate the interception registration.

### When opening the scope in `@BeforeEach` is required

This is an alternative, though it adds field management and cleanup overhead:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class FeeCalculatorLifecycleScopeTest {
    private MockedStatic<LegacyFeeTable> fees;

    @BeforeEach
    void openScope() {
        fees = mockStatic(LegacyFeeTable.class);
    }

    @AfterEach
    void closeScope() {
        if (fees != null) {
            fees.close();
            fees = null;
        }
    }

    @Test
    void quotesFivePercent() {
        fees.when(LegacyFeeTable::percent).thenReturn(5);
        assertEquals(105L, new FeeCalculator().withFee(100L));
    }
}
```

**Do not** open a shared `MockedStatic` in `@BeforeAll` and leave multiple tests inheriting it indefinitely, unless you truly control its scope, threads, and lifecycle. Static mocks are scoped to the **thread that created the scope**; calls on another thread (such as `CompletableFuture`) do not automatically receive stubs from the JUnit thread. Even when avoiding sharing a Java field across tests, you must still close the scope accurately so subsequent tests on the same thread are unaffected.

## 9. `MockitoAnnotations.openMocks(this)`: Using Without the Extension

`@ExtendWith(MockitoExtension.class)` is usually the cleanest way to integrate JUnit 5 and Mockito. If an environment cannot use the extension, you can initialize annotations manually:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

class ManualMockitoInitializationTest {
    @Mock PriceCatalog catalog;
    @Mock ReceiptSender sender;

    private AutoCloseable mocks;
    private OrderService service;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
        service = new OrderService(catalog, sender);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (mocks != null) {
            mocks.close();
        }
    }

    @Test
    void quotesPrice() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        assertEquals(
            new OrderResult("SKU-7", 5_000L),
            service.place("SKU-7", 2, "an@example.com")
        );
    }
}
```

`openMocks(this)` returns an `AutoCloseable` that must be closed according to the lifecycle. **Do not use both `MockitoExtension` and `openMocks(this)` together** to initialize the same `@Mock` fields, as this can trigger duplicate initialization and confuse readers about which instance the SUT is actually using.

Important: `openMocks(this)` is not a full replacement for `MockitoExtension`'s **strictness and session** mechanism. If a project needs strict stubbing management without the extension, you can use `MockitoSession` with `finishMocking()` in cleanup; do not assume all strict stubbing rules automatically activate just because annotations were initialized.

## 10. `@Mock`, `@Captor`, `@InjectMocks`, and the Limits of "Automatic"

`MockitoExtension` typically initializes fields marked `@Mock`, `@Spy`, and `@Captor`, and applies injection for `@InjectMocks` where supported. However:

- `@Mock` creates a test double; **it does not choose business-accurate stubs**.
- `@Captor` creates a captor; **it does not automatically capture** any calls. You still need `verify(mock).method(captor.capture())`.
- `@Spy` allows partial real behavior; if stubbed with `when(spy.method())`, the real method **may execute during Arrange**.
- `@InjectMocks` is a utility where Mockito attempts to wire mocks into the SUT by constructor/setter/field. It is **not a full dependency injection container**, does not guarantee all dependencies are injected as expected, and does not turn the SUT into a mock.

When an example has only two dependencies, `service = new OrderService(catalog, sender)` inside `@BeforeEach` is usually clearer and shows readers **which exact mocks the SUT receives**. For SUTs with many dependencies, `@InjectMocks` can cut boilerplate, but understand its injection rules and favor clean constructor design in production code.

## 11. Other Limits of Shared Setup

### 11.1. Mutable data and cross-test state

If `@BeforeEach` assigns a new `List` to a field, tests generally get their own data:

```java
private java.util.List<String> events;

@BeforeEach
void setUpEvents() {
    events = new java.util.ArrayList<>();
}
```

However, if `events` is declared `static` and multiple tests mutate the same list, reinitializing other fields **does not guarantee** eliminating shared state. Similarly, `@TestInstance(PER_CLASS)` can retain mutable fields if setup does not actively reset them.

Only share immutable, explicit data (such as the constant `"SKU-7"` or immutable value objects) when it is genuinely identical across every scenario.

### 11.2. Test ordering and parallel execution

Never design tests such that "test A creates data and test B consumes data from test A". JUnit can run tests individually, run a single method from the IDE, or run tests in parallel. Every test must have a **self-contained Given**, without relying on a `when(...)` call from another test.

With `@ParameterizedTest`, `@BeforeEach` and `@AfterEach` also participate in **each invocation**, not just once for the entire data set. This is an advantage when per-invocation setup/cleanup is done right, but it also means an unnecessary stub in `@BeforeEach` repeats the problem across every invocation.

### 11.3. `@Nested` and inherited setup

JUnit Jupiter supports `@Nested` for groups of scenarios sharing a Given context. `@BeforeEach` callbacks in the outer class and nested classes execute from outside in; `@AfterEach` runs cleanup in reverse order. This makes setup easy to **stack**: if the outer class stubs too much, nested validation tests can still hit unused stubbings.

Keep outer-class setup at the level of common structural wiring. Scenarios sharing the same kind of stubbing can be placed in an appropriate nested class, without letting nesting obscure the data each test actually needs.

## 12. Common Error Troubleshooting Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `UnnecessaryStubbingException` after a validation test | `@BeforeEach` stubbed the catalog even though the validation branch does not use it | Move the stub to the test that needs it; do not rush to `lenient()` |
| `NullPointerException` on a `@Mock` field | Missing `MockitoExtension` or appropriate annotation initialization | Choose one consistent initialization mechanism |
| Test PASSES alone but FAILS when running the whole class | Mutable state / shared static / fixture leak or ordering dependency | Isolate data per test, close scopes/resources, check globals |
| Error that static mock is already registered on thread | Previous `MockedStatic` scope was not closed | Use `try-with-resources` or reliable `@AfterEach` cleanup |
| Test relies on default `0` or `null` return values | Missing stub for a path that requires a response | Stub each scenario explicitly and assert proper behavior |
| `reset(mock)` appears after every test | Unnecessary cleanup or masking improper fixture reuse | Use per-test mocks and remove routine resets |
| `@InjectMocks` creates SUT but a dependency stays `null` | Injection cannot satisfy the specific constructor/structure | Instantiate SUT explicitly and review design |
| Parallel test does not see static stub | `MockedStatic` is bound to a different thread | Inject dependencies or verify thread scoping |
| Captor has no captured value | SUT has not run or `verify` with `capture()` has not run | Act first, Verify next, then call `getValue()` |

## 13. Workflow for Writing Clean and Reliable Fixtures

A practical routine for each test class:

1. Identify the **real SUT** and which dependencies should be mocks/fakes/spies.
2. Enable `MockitoExtension` when using JUnit 5 and Mockito annotations.
3. Place the **SUT constructor and common wiring** in `@BeforeEach`, only when genuinely repeated.
4. Inside each test, stub **the exact calls belonging to that scenario**, using matchers that are not overly broad.
5. Execute the SUT and assert **outputs, exceptions, or state**; `verify` meaningful side effects.
6. Close scoped mocks/files/connections using `try-with-resources` or explicitly managed cleanup.
7. If `STRICT_STUBS` reports an unused stub, **fix the setup** before considering lowering strictness.
8. Run tests individually and across the whole class to spot ordering risks, while **never treating a single PASS run as absolute proof** of zero shared state.

### Mini mutation exercise

Temporarily change `OrderService.place(...)`:

```diff
- sender.send(email, new Receipt(sku, quantity, total));
+ sender.send("wrong@example.com", new Receipt(sku, quantity, total));
```

The `sendsReceiptForValidOrder` test should FAIL because `verify(sender).send("an@example.com", ...)` protects the exact recipient email. If the test had only written `verify(sender).send(anyString(), any(Receipt.class))`, this bug could slip past.

After observing the failure, **restore the correct code** and confirm the test PASSES. This technique helps verify assertion/verification quality without adding useless `verify` lines.

## 14. Self-Check Questions

**Q1.** Should `new OrderService(catalog, sender)` or `when(catalog.unitPriceCents("SKU-7"))...` go in `@BeforeEach`?

**Answer:** Instantiating the SUT is common structural wiring suitable for `@BeforeEach`. Unit-price stubbing should live inside each test that actually needs it; do not apply it mechanically if tests have differing conditions.

**Q2.** Why can a validation test fail with `UnnecessaryStubbingException` even though `assertThrows` PASSED?

**Answer:** `@BeforeEach` created a catalog stub, but validation stopped before querying the price. With `STRICT_STUBS`, Mockito detects the unused stub after the test.

**Q3.** Does every `@Mock` field need `Mockito.reset(...)` in `@AfterEach`?

**Answer:** No. With `MockitoExtension`, mock lifecycles are managed per test. Routine resetting is generally redundant and can even make faulty setup harder to spot.

**Q4.** Do you have to use `@AfterEach` for `MockedStatic`?

**Answer:** Not required. If you open the scope inside an individual test, `try-with-resources` is clearer and safer. If opened in `@BeforeEach`, you must close it in `@AfterEach` or an equivalent cleanup mechanism.

**Q5.** Does `@TestInstance(PER_CLASS)` change whether `@BeforeEach` runs before each test?

**Answer:** No. `@BeforeEach` still runs for every test execution; the key detail is that the test instance may be reused, so mutable fields must be intentionally reinitialized.

**Q6.** Is it good to use `MockitoAnnotations.openMocks(this)` together with `MockitoExtension` "just to be sure mocks are created"?

**Answer:** No. Using both can double-initialize fields and confuse the lifecycle. Choose one appropriate mechanism; if using `openMocks`, close the `AutoCloseable` properly.

**Q7.** Why should tests not depend on execution order or stubs from an earlier test?

**Answer:** JUnit can run a single test in isolation, reorder tests, or run them in parallel. Independent per-test fixtures keep results stable and prevent CI-only failures.

### Takeaways

- `@BeforeEach` prepares the **fixture for each test execution**; `@AfterEach` cleans up resources from that test execution.
- With JUnit 5, `MockitoExtension` is usually the cleanest mechanism to initialize `@Mock`, `@Captor`, and `@Spy` and manage strictness.
- Put **common wiring** in setup; put **behavior-specific stubbing** inside individual tests. Overly broad setup easily triggers `UnnecessaryStubbingException`.
- Do not reset mocks out of habit; only close resources that truly need cleanup, especially `MockedStatic`/`MockedConstruction` scopes.
- `try-with-resources` works best for local scopes; if opening resources in `@BeforeEach`, ensure a reliable closing strategy.
- Organize independent tests and check **business outcomes plus just-enough interactions**, so valid refactors do not break tests needlessly.
