# `replay`, `verify`, and `reset` in the Testing Lifecycle

## Learning Objectives

When practicing test doubles for Java unit tests, **Mockito** usually lets you write `when(...).thenReturn(...)`, call the SUT, and then `verify(mock)...` without manually transitioning mock state. **EasyMock** has a different model: the test author declares **expectations in the record phase**, switches the mock to the **replay phase**, invokes the real code under test, and then **verifies** the expectations. When a mock needs to be reused, `reset` returns the mock to a fresh expectation-recording state.

In the **EasyMock** chapter of the module on practicing mocks, stubs, fakes, spies, argument matchers, and verification, you will:

- Explain the **record → replay → exercise → verify** lifecycle accurately.
- Understand why calls to a mock before `replay` are **expectation declarations**, not actions of the SUT.
- Use `EasyMock.expect(...).andReturn(...).once()`, `expectLastCall()` for `void` methods, and `EasyMock.replay(...)/verify(...)`.
- Read errors caused by missing or extra calls, wrong arguments, or calling mocks in the wrong phase.
- Distinguish `createMock`, `createStrictMock`, and `createNiceMock` and each mode's verification scope.
- Know that `reset` clears the previous cycle's expectations/history and **does not automatically verify** unsatisfied expectations.
- Organize fixtures with JUnit 5, keep tests isolated, and avoid misusing `reset` in `@AfterEach`.
- Compare with Mockito to shift your mindset when reading or maintaining EasyMock test suites.
- Choose **just enough** assertions and verifications to catch business bugs without locking down every implementation detail.

## 1. Why Does EasyMock Have a `replay` Phase?

With Mockito, a call like:

```java
when(catalog.priceCents("SKU-7")).thenReturn(2_500L);
```

is expressed as **stubbing**, while calls during SUT execution are recorded by Mockito for later inspection. EasyMock separates the **expectation setup phase** from the **mock execution phase** more explicitly.

```text
Create mock
   ↓
RECORD: record expected calls and mock responses
   ↓
replay(mock): finalize expectations, switch to answering when SUT calls mock
   ↓
EXERCISE: call the real SUT; mock receives actual calls
   ↓
verify(mock): check that expectations were met
   ↓
[reset(mock) if truly wanting to declare a new cycle]
```

**Three fundamental rules:**

1. During **record**, `mock.method(...)` is interpreted by EasyMock as **defining an expected interaction**. It does not mean the SUT performed that behavior.
2. After `replay`, when the SUT invokes a method, EasyMock checks the call against expectations and returns the recorded data or throws the recorded exception.
3. `verify` checks whether required expectations were fully satisfied; some errors such as **unexpected calls** can be caught **immediately when the SUT calls the mock**, before reaching `verify`.

Do not confuse `replay` in EasyMock with **replaying business requests** (idempotency/retry). Here it is solely the name of the mock's state transition step.

## 2. Lifecycle Comparison Table: EasyMock vs. Mockito

| Need | EasyMock | Mockito |
|---|---|---|
| Create mock instance | `EasyMock.createMock(Port.class)` | `Mockito.mock(Port.class)` |
| Stub a value-returning method | `expect(mock.get("x")).andReturn(v)` during **record** | `when(mock.get("x")).thenReturn(v)` |
| Prepare a `void` call | `mock.send(...); expectLastCall()` | `verify(mock).send(...)` after Act; `doThrow(...)` when stubbing an error |
| Activate mock for SUT | **`replay(mock)` required** in standard EasyMock lifecycle | No equivalent `replay` step |
| Verify recorded expectations | `verify(mock)` | `verify(mock).method(...)` |
| Clear state to re-record | `reset(mock)` | `reset(mock)` (usually discouraged) |
| Default on unexpected calls | Normal mock usually **reports an error** | Unstubbed mock usually returns default values |
| Check ordering | `createStrictMock` or ordered control | `InOrder` when ordering is part of the contract |

**Do not port code mechanically**: EasyMock's `verify(mock)` checks **recorded expectations**, unlike Mockito's `verify(mock).someMethod(...)` which specifies the call to verify.

## 3. Sample SUT: Quote a Price and Send a Receipt

We use a real Java object containing business logic:

- Reject blank SKU or non-positive quantity.
- Look up unit price through a data port.
- Reject invalid unit prices.
- Compute the total and send a receipt through a port with side effects.
- Return the total to the caller.

```java
interface PriceCatalog {
    long priceCents(String sku);
}

interface ReceiptChannel {
    void send(String email, long totalCents);
}

final class CheckoutService {
    private final PriceCatalog catalog;
    private final ReceiptChannel channel;

    CheckoutService(PriceCatalog catalog, ReceiptChannel channel) {
        this.catalog = catalog;
        this.channel = channel;
    }

    long checkout(String sku, int quantity, String email) {
        if (sku == null || sku.isBlank()
                || quantity <= 0
                || email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        long unitPrice = catalog.priceCents(sku);
        if (unitPrice <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(unitPrice, quantity);
        channel.send(email, total);
        return total;
    }
}
```

In all tests below, **`CheckoutService` is the real SUT**. `PriceCatalog` and `ReceiptChannel` are the dependencies replaced with EasyMock mocks. Mocking the service itself would erase the validation logic, multiplication, and receipt-sending decision that this lesson aims to protect.

## 4. Complete Test: Record → Replay → Exercise → Verify

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutEasyMockTest {
    @Test
    void calculatesTotalAndSendsReceipt() {
        // 1. Create two independent mocks.
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);

        CheckoutService service =
            new CheckoutService(catalog, channel);

        // 2. RECORD: define expectations.
        expect(catalog.priceCents("SKU-7"))
            .andReturn(2_500L)
            .once();

        channel.send("an@example.com", 5_000L);
        expectLastCall().once();

        // 3. REPLAY: switch both mocks to execution mode.
        replay(catalog, channel);

        // 4. EXERCISE: call the real SUT.
        long total =
            service.checkout("SKU-7", 2, "an@example.com");

        // 5. ASSERT business output.
        assertEquals(5_000L, total);

        // 6. VERIFY: check recorded expectations.
        verify(catalog, channel);
    }
}
```

Key lines:

- `expect(catalog.priceCents("SKU-7"))`: the call is evaluated in the **record phase** so EasyMock knows which method and arguments are expected.
- `andReturn(2_500L)`: specifies the value the mock will return in the **replay phase**.
- `once()`: requires the call to occur **exactly once**; a meaningful constraint when only one receipt should be sent.
- `channel.send(...)`: because the method returns `void`, the test cannot pass the call into `expect(...)` like a value-returning method.
- `expectLastCall().once()`: attaches the expected call count to the **just-recorded mock call**.
- `replay(catalog, channel)`: if forgotten, SUT calls to the mock are still treated as **recording expectations** or cause a state error.
- `verify(catalog, channel)`: detects required expectations that were not fulfilled.

**Important:** the line `channel.send("an@example.com", 5_000L)` in the record phase **does not send a real email**. It is a call on the **mock** to record an expectation.

### Why Use Both Assertions and `verify`?

If a test only calls `verify` on the receipt-sending call with total `5_000L`, it can still miss a bug in the **value returned to the caller**. Conversely, if it only asserts `assertEquals(5_000L, total)`, the SUT could forget to call `channel.send(...)` and the test would still PASS.

The two pieces of evidence complement each other:

1. **Assertions** protect the output of `CheckoutService`.
2. **Verification** protects the interaction contract with dependencies—here, sending exactly one receipt with the accurate total.

## 5. The Record Phase Is Not the Act Phase

A frequent mistake is thinking that every call to a mock in a test counts as a real interaction. For example:

```java
PriceCatalog catalog = createMock(PriceCatalog.class);

// This is a call in RECORD, not the SUT reading a price.
expect(catalog.priceCents("SKU-7")).andReturn(2_500L);

// Neither replay nor any call from CheckoutService has happened yet.
```

Only after `replay` does EasyMock start checking **actual SUT calls** against the declared expectations.

If you want to test that the SUT **does not read the price on invalid input**, do not record a price lookup and expect `verify` to treat it as the SUT's call. Instead, **do not record** any catalog call, put the mock into replay, and call the SUT with invalid input.

## 6. Testing Validation: Zero Interactions Allowed

When input is invalid, the service must throw an exception **before calling** catalog or channel:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutValidationEasyMockTest {
    @Test
    void rejectsInvalidInputWithoutCallingCollaborators() {
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);
        CheckoutService service =
            new CheckoutService(catalog, channel);

        // RECORD: no calls expected.
        replay(catalog, channel);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout(" ", 2, "an@example.com")
        );

        // No unused expectations and no unexpected calls.
        verify(catalog, channel);
    }
}
```

Here, EasyMock **normal mocks** are not prepared to permit unexpected calls. If the SUT accidentally calls `catalog.priceCents(...)` in the replay phase, EasyMock throws `AssertionError` right on that call; `assertThrows(IllegalArgumentException.class, ...)` will not accept the wrong exception type. Thus the test catches validation bypassing into dependencies.

There is no need to record/stub a price of `2_500L` that the validation branch will never use. Putting stubbing only where each scenario needs it keeps tests concise, avoids unused expectations, and improves maintainability.

## 7. `verify` Catches Under-Called Expectations — Not Only Wrong Calls

A test can leave recorded expectations unmet without failing while the SUT runs. For example, expecting the catalog to be read **twice**, while the SUT only reads it once:

```java
PriceCatalog catalog = createMock(PriceCatalog.class);

expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .times(2);

replay(catalog);

// Only one call happened:
assertEquals(2_500L, catalog.priceCents("SKU-7"));

// Must FAIL: one call short of times(2).
verify(catalog);
```

This is an **intentionally FAILING example** to observe `verify` behavior, not a test to commit as-is to CI.

Several call-count modes:

| Expectation Syntax | Basic Meaning |
|---|---|
| `once()` | Exactly one call |
| `times(2)` | Exactly two calls |
| `times(1, 3)` | From one to three calls |
| `anyTimes()` | Zero or more calls allowed |
| `atLeastOnce()` | One or more calls |

Depending on the expectation, when the count is **exceeded** or an unexpected call appears, EasyMock may fail immediately when the mock is invoked during replay. When the count is **too low**, `verify` is typically the step that catches it.

**Do not add `times(2)` merely because the current implementation happens to read the catalog twice.** If the number of reads is not part of the business contract, that constraint makes tests brittle when refactoring to optimize or add caching.

## 8. `void` Methods and `expectLastCall()`

For value-returning methods, EasyMock uses:

```java
expect(catalog.priceCents("SKU-7")).andReturn(2_500L);
```

For `void` methods:

```java
channel.send("an@example.com", 5_000L);
expectLastCall().once();
```

**Keep the two `void` lines logically adjacent:** `expectLastCall()` configures the most recently recorded mock call. If you put other mock calls in between before calling `expectLastCall()`, the test can configure the **wrong expectation**.

To simulate an error from a `void` method:

```java
channel.send("an@example.com", 5_000L);
expectLastCall()
    .andThrow(new IllegalStateException("mail provider down"))
    .once();
```

This is still the **record phase**. The exception is only thrown when the SUT makes the matching call in the **replay phase**.

### Testing a Receipt-Sending Failure

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutChannelFailureTest {
    @Test
    void propagatesChannelFailure() {
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);
        CheckoutService service =
            new CheckoutService(catalog, channel);

        expect(catalog.priceCents("SKU-7"))
            .andReturn(2_500L)
            .once();
        channel.send("an@example.com", 5_000L);
        expectLastCall()
            .andThrow(new IllegalStateException("mail provider down"))
            .once();

        replay(catalog, channel);

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.checkout("SKU-7", 2, "an@example.com")
        );

        assertEquals("mail provider down", error.getMessage());
        verify(catalog, channel);
    }
}
```

`verify` can still PASS even though the SUT threw an exception: the expected calls happened, and the exception was the behavior declared by the test. **Do not confuse** "interaction expectations passed" with "business operation succeeded."

If you need to verify the policy **do not send a receipt when the catalog has no price**, record only the catalog call returning `0L`, and do not record a send call.

## 9. When a Dependency Returns an Invalid Value

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class CheckoutUnavailablePriceTest {
    @Test
    void skipsSendingReceiptWhenPriceUnavailable() {
        PriceCatalog catalog = createMock(PriceCatalog.class);
        ReceiptChannel channel = createMock(ReceiptChannel.class);
        CheckoutService service =
            new CheckoutService(catalog, channel);

        expect(catalog.priceCents("SKU-7"))
            .andReturn(0L)
            .once();
        // RECORD: no expectation for channel.send(...).

        replay(catalog, channel);

        assertThrows(
            IllegalStateException.class,
            () -> service.checkout("SKU-7", 2, "an@example.com")
        );

        verify(catalog, channel);
    }
}
```

This test illustrates how EasyMock expresses a **negative interaction**: not recording any call on `channel` when the failure branch must not send. With normal mocks, an unexpected send will be rejected during SUT execution.

When testing with Mockito, the same contract usually uses `verifyNoInteractions(channel)`. There is no need to force both frameworks into identical syntax.

## 10. What Does `reset` Do in the EasyMock Lifecycle?

`reset(mock)` returns an EasyMock mock to its **initial record phase**, erasing expectations, call state, and verification status stored from the previous cycle. It **does not automatically call `verify`** before clearing.

```text
Record expectations A
   ↓
replay(mock)
   ↓
SUT calls mock, expectations A are processed
   ↓
verify(mock)       ← checks expectations A
   ↓
reset(mock)        ← clears state A, returns to Record
   ↓
Record expectations B
   ↓
replay(mock)
   ↓
SUT calls mock again
   ↓
verify(mock)       ← checks expectations B
```

**Warning:** if you call `reset` before `verify` to "clean up," unmet expectations from the previous cycle can be wiped **without producing a verification failure**. Therefore, `reset` is never a substitute for `verify`.

### A Valid Example, Though Not the Recommended Default

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.reset;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.Test;

class EasyMockResetCycleTest {
    @Test
    void canStartSecondRecordReplayCycleOnSameMock() {
        PriceCatalog catalog = createMock(PriceCatalog.class);

        // First cycle.
        expect(catalog.priceCents("SKU-7"))
            .andReturn(2_500L)
            .once();
        replay(catalog);
        assertEquals(2_500L, catalog.priceCents("SKU-7"));
        verify(catalog);

        // Wipe old state and return to record mode.
        reset(catalog);

        // Second cycle: new configuration, new expectations.
        expect(catalog.priceCents("SKU-7"))
            .andReturn(3_000L)
            .once();
        replay(catalog);
        assertEquals(3_000L, catalog.priceCents("SKU-7"));
        verify(catalog);
    }
}
```

The test above demonstrates the **`reset` API mechanism**. However, when testing two independent business behaviors, it is usually better to **write two `@Test` methods**, each creating fresh mocks. Using `reset` halfway through a long test blurs Given/When/Then clarity and makes failures harder to diagnose.

### What `reset` Does Not Do

- Does not restore database records or real file contents.
- Does not undo side effects the SUT performed on real objects.
- Does not verify old expectations before deleting them.
- Does not turn a mock into a different kind of dependency.
- Does not replace cleanup for real resources such as `ExecutorService`, sockets, or temp files.

## 11. Why Shouldn't You Habitually Call `reset` in `@AfterEach`?

A pattern that harms maintainability:

```java
@AfterEach
void tearDown() {
    reset(catalog, channel);
}
```

If `reset` is called **without `verify`**, unmet expectations can be wiped before ever being checked. Tests can finish without evidence for required interactions.

Even if you put `verify` before `reset` in `@AfterEach`, tests become harder to read because each scenario's assertions are separated from its Then section. On a test that already failed an assertion, a teardown verification failure can also obscure root-cause diagnostics.

**Prefer:**

1. Create **fresh mocks per test**.
2. Record scenario-specific expectations.
3. Call `replay` before calling the SUT.
4. Assert outputs and `verify` before the test ends.
5. Use `reset` only if **the test itself** has a genuine reason to exercise multiple cycles on the same mock.

JUnit Jupiter uses `PER_METHOD` test-instance lifecycle by default, so ordinary test fields do not need `reset` to isolate subsequent tests. If using `@TestInstance(PER_CLASS)`, avoid reusing mock state across tests; recreating mocks in `@BeforeEach` remains clearer.

## 12. Organizing Fixtures with JUnit 5 `@BeforeEach`

When a class has multiple tests sharing the same SUT/dependency structure, you can create fresh mocks in `@BeforeEach` while keeping expectations inside each test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutWithLifecycleTest {
    private PriceCatalog catalog;
    private ReceiptChannel channel;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        // Freshly initialized for EACH test.
        catalog = createMock(PriceCatalog.class);
        channel = createMock(ReceiptChannel.class);
        service = new CheckoutService(catalog, channel);
    }

    @Test
    void completesSuccessfulCheckout() {
        expect(catalog.priceCents("SKU-7")).andReturn(2_500L);
        channel.send("an@example.com", 5_000L);
        expectLastCall().once();

        replay(catalog, channel);
        assertEquals(
            5_000L,
            service.checkout("SKU-7", 2, "an@example.com")
        );
        verify(catalog, channel);
    }

    @Test
    void rejectsInvalidRequestBeforeReadingCatalog() {
        // Record no interactions because request is invalid upfront.
        replay(catalog, channel);
        org.junit.jupiter.api.Assertions.assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("", 2, "an@example.com")
        );
        verify(catalog, channel);
    }
}
```

**Strength of this fixture:** `@BeforeEach` only builds the **shared structure**, while expectations stay right inside the relevant test. No `@AfterEach` is needed just to reset mocks.

When tests need completely different expectations, centralizing them in `@BeforeEach` introduces unnecessary constraints and prevents validation tests from reading independently. This mirrors the **shared stubbing** issue in Mockito, differing only in how EasyMock enforces expectations.

## 13. `createMock`, `createStrictMock`, and `createNiceMock`

EasyMock provides mock variants controlling **how unrecorded calls are handled** and **interaction ordering**.

| Creation Method | Characteristics | When to Use |
|---|---|---|
| `createMock(Port.class)` | **Normal mock**: checks expected calls, usually without enforcing call order | **Default choice** for most unit tests |
| `createStrictMock(Port.class)` | Checks expectations in **recorded order** | Call order is an **important contract** |
| `createNiceMock(Port.class)` | Accepts unrecorded unexpected calls and returns default values | Only for cases needing intentional tolerance |

### Normal Mock: Counts and Arguments, Without Enforcing Order

Suppose a valid service can check a cache before or after reading a metadata port. If order does not affect the outcome, use `createMock` instead of `createStrictMock` so tests do not break on refactoring.

Still, a normal mock **checks presence, arguments, and call counts** for recorded expectations. "Not enforcing order" does not mean "every call is allowed."

### Strict Mock: Only When Sequence Is Part of the Contract

```java
import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

interface TransferPort {
    void reserve(String id);
    void commit(String id);
}

TransferPort transfer = createStrictMock(TransferPort.class);

// RECORD: order is treated as significant.
transfer.reserve("TX-1");
expectLastCall().once();

transfer.commit("TX-1");
expectLastCall().once();

replay(transfer);

// EXERCISE: in the right order.
transfer.reserve("TX-1");
transfer.commit("TX-1");

verify(transfer);
```

This illustrates the **strict order** mechanism on a single mock. If `reserve → commit` is a real rule, a strict mock makes sense. If they are two independent calls, it can force tests to FAIL when code changes order without altering business behavior.

If you need to check ordering **across multiple mocks**, look into a shared `IMocksControl`/strict control; creating two **separate** strict mocks does not automatically enforce a global order between the two objects.

### Nice Mock: Easily Masks Unexpected Calls

```java
import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.replay;

PriceCatalog catalog = createNiceMock(PriceCatalog.class);
replay(catalog);

// No explicit expectation: nice mock can return 0L.
long value = catalog.priceCents("UNKNOWN");
```

If the SUT treats a default `0L` as "unavailable," the test may PASS even though it queried the wrong SKU. Nice mocks are **not a safe default** for sensitive logic like payments, authorization, transactions, or data persistence.

Tolerating **unexpected calls** does not mean recorded expectations are ignored. If a required expectation is recorded and left unsatisfied, `verify` still follows EasyMock's expectation rules.

## 14. Call Counts and Argument Matchers: Don't Lock Down Internal Details

EasyMock provides argument matchers such as `eq(...)` and `anyString()` when recording expectations. Example:

```java
import static org.easymock.EasyMock.anyString;
import static org.easymock.EasyMock.expect;

expect(catalog.priceCents(anyString()))
    .andReturn(2_500L)
    .once();
```

Overly broad matchers can hide bugs: if the SUT calls `"WRONG-SKU"`, it still matches `anyString()`. When the business rule requires a specific SKU, use the concrete value:

```java
expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .once();
```

With multi-parameter methods, when using an argument matcher in a call, use appropriate matchers for **all parameters** per EasyMock's rules rather than arbitrarily mixing matchers and literals.

Example:

```java
import static org.easymock.EasyMock.eq;
import static org.easymock.EasyMock.expectLastCall;

channel.send(eq("an@example.com"), eq(5_000L));
expectLastCall().once();
```

Matchers only have meaning in the **expectation-recording context**. Do not call `eq("SKU-7")` as a way to "create data" outside EasyMock expecting it to return a real string.

## 15. Phase Mismatch Errors: How to Diagnose Them

| Symptom | Possible Cause | Fix |
|---|---|---|
| Test runs, then `verify` reports missing calls | SUT did not perform enough expected calls | Check SUT logic, recorded counts/arguments |
| SUT throws `AssertionError` immediately on calling mock | Unexpected call, wrong arguments, excess count, or wrong order | Compare expectation against actual requirement |
| Forgot `replay` | Mock is still in record phase; SUT does not get expected responses | Call `replay` on **all involved mocks** before Act |
| Called `expect(...)` after `replay` | Trying to declare expectations during replay | Declare in record; for a new cycle, `verify` then `reset` |
| Used `expect(mock.voidMethod())` | Java disallows passing `void` call as a value | Call `voidMethod()` in record, then `expectLastCall()` |
| Used `expectLastCall()` after the wrong call | Last expectation was not the `void` method you meant to configure | Place immediately after the mock call to configure |
| `reset` before `verify` turns test spuriously "green" | Unmet expectations were wiped | `verify` before `reset` or split into separate tests |
| `createNiceMock` hides argument bug | Unexpected call slipped through with default value | Use normal mock and concrete data |
| `createStrictMock` FAILS after valid refactoring | Internal order was recorded too tightly | Use normal mock if order is not part of the contract |
| `verify` sees no real email sent | Dependency is a mock performing no I/O | Integration test real adapter/mail provider when needed |
| `@BeforeEach` shares too many expectations | Scenarios do not share the same Given | Create shared mocks only; record expectations in each test |

### A Concise Diagnostic Checklist

1. Check whether the test has **one clean record block** before `replay`.
2. Check whether `replay` was called on **all** mocks used by the SUT.
3. Determine whether the error occurs **during Act** or **at `verify`**.
4. Compare recorded arguments and counts against the business contract.
5. If the error involves order, evaluate whether `createStrictMock` is truly needed.
6. Before making a test PASS via `reset`/nice/`anyTimes`, make sure you are not masking a real bug.

## 16. `EasyMockSupport` and Managing Multiple Mocks

When a test has many mocks, EasyMock provides `EasyMockSupport` to create and manage a group of mocks together via operations like `replayAll()`, `verifyAll()`, and `resetAll()`.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;

import org.easymock.EasyMockSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutWithEasyMockSupportTest extends EasyMockSupport {
    private PriceCatalog catalog;
    private ReceiptChannel channel;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        catalog = createMock(PriceCatalog.class);
        channel = createMock(ReceiptChannel.class);
        service = new CheckoutService(catalog, channel);
    }

    @Test
    void handlesSuccessfulCheckout() {
        expect(catalog.priceCents("SKU-7")).andReturn(2_500L);
        channel.send("an@example.com", 5_000L);
        expectLastCall().once();

        replayAll();

        assertEquals(
            5_000L,
            service.checkout("SKU-7", 2, "an@example.com")
        );

        verifyAll();
    }
}
```

`EasyMockSupport` reduces repeating mock lists, but it **does not remove the need for phase transitions**. When adding a mock to the fixture, manage its expectations and lifecycle explicitly.

**Note on `resetAll()`:** it also erases expectations across the managed mocks. Do not call it in place of `verifyAll()` or as unconditional "post-test cleanup."

When a test class is simple, calling `replay(catalog, channel)` and `verify(catalog, channel)` directly can be more transparent than inheriting a base class.

## 17. EasyMock and Mockito: Switching Mindsets Between Frameworks

A team may have legacy tests written in EasyMock and new tests written in Mockito. What matters is not merely renaming APIs, but shifting the **verification mindset**.

### EasyMock: Expectations Declared Before Act

```java
expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .once();
channel.send("an@example.com", 5_000L);
expectLastCall().once();

replay(catalog, channel);

long result = service.checkout(
    "SKU-7", 2, "an@example.com"
);
assertEquals(5_000L, result);
verify(catalog, channel);
```

### Mockito: Stubbing Before Act, Verification After Act

```java
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

when(catalog.priceCents("SKU-7")).thenReturn(2_500L);

long result = service.checkout(
    "SKU-7", 2, "an@example.com"
);
assertEquals(5_000L, result);
verify(channel).send("an@example.com", 5_000L);
```

The Mockito snippet assumes `catalog` and `channel` are **Mockito mocks**, not EasyMock mocks. Never mix `EasyMock.replay(...)` with Mockito-created mocks, or `Mockito.verify(...)` on EasyMock-created mocks expecting them to interoperate.

**Core comparison:**

- EasyMock uses **record/replay**: expectations—including `void` calls—are recorded **before** Act.
- Mockito uses **stub/act/verify**: `when(...)` prepares responses, and `verify(mock).method(...)` confirms interactions **after** Act.
- `EasyMock.verify(mock)` checks recorded expectations; `Mockito.verify(mock).method(...)` explicitly names the call to verify.
- In modern Mockito, `STRICT_STUBS` warns about unused stubs; EasyMock has its own rules for expectations and call counts.

Never judge which framework is "right" by line count alone. Keep tests readable, check real SUT outputs, and verify interactions at the right boundaries.

## 18. When Does an Expectation Make a Test Brittle?

Consider:

```java
expect(catalog.priceCents("SKU-7"))
    .andReturn(2_500L)
    .times(3);
```

If the business requirement is simply "the final price must equal 5,000," forcing the service to **read the catalog exactly three times** may be an unnecessary constraint. A refactoring that adds caching or batches lookups will make the test FAIL even though the result remains accurate.

Conversely, when sending a receipt or charging payment, "**exactly once**" can be an essential contract to avoid duplicate side effects:

```java
channel.send("an@example.com", 5_000L);
expectLastCall().once();
```

Ask yourself for every expectation:

- Do the **arguments** carry business meaning (customer ID, amount, email), or are they internal details?
- Does the **call count** matter for cost, idempotency, or external side effects?
- Is the **order** needed for correctness, or does it merely reflect how the code happens to be written today?
- If the implementation changes without altering observable behavior, **should the test continue to PASS**?

That is how you use EasyMock to guard contracts without turning mocks into a mirror of the implementation.

## 19. Mutation Exercises: Intentionally Breaking the SUT

The following mutations are for learning purposes only. After confirming the test FAILS, **restore the correct code**.

### Mutation A — Skipping Receipt Sending

```diff
- channel.send(email, total);
  return total;
```

The test `calculatesTotalAndSendsReceipt` still passes the `5_000L` assertion, yet `verify(channel)` must FAIL because the receipt-sending expectation was not met. This shows verification protecting a genuinely critical side effect.

### Mutation B — Passing the Wrong Amount

```diff
- channel.send(email, total);
+ channel.send(email, 0L);
```

During the replay phase, the EasyMock normal mock reports an **unexpected method call** because the argument differs from the `5_000L` expectation. Do not change the expectation to `anyLong()` just to make it PASS if the amount is part of the contract.

### Mutation C — Extra Catalog Lookup

```diff
  long unitPrice = catalog.priceCents(sku);
+ catalog.priceCents(sku); // Extra call.
```

With `once()`, EasyMock catches the unexpected second call. Yet is this actually a business bug? If it is a pure query, the read count may not belong to the requirements; the test may be **over-specifying** and should be relaxed appropriately.

### Mutation D — Removing Validation

```diff
- if (sku == null || sku.isBlank() || quantity <= 0
-         || email == null || email.isBlank()) {
-     throw new IllegalArgumentException("Invalid checkout request");
- }
```

The test `rejectsInvalidInputWithoutCallingCollaborators` must FAIL: either the right exception is no longer thrown, or the SUT calls dependencies that have no recorded expectations.

## 20. EasyMock Lifecycle Checklist

1. **Create fresh mocks per scenario** and keep the SUT as a real object.
2. **Record** expectations only for needed dependencies and branches.
3. For value-returning methods, use `expect(...).andReturn(...)` or `andThrow(...)` appropriately.
4. For `void` methods, call the mock in record and then use `expectLastCall()`.
5. Specify `once()`/`times(n)`/strict order only when **count or order** belongs to the contract.
6. **Call `replay(...)` on all mocks** before calling the SUT.
7. **Exercise** the real SUT, asserting outputs or exceptions.
8. **Call `verify(...)` on all mocks** with required expectations before the test ends.
9. **Do not use `reset` in place of `verify`**; create fresh mocks in other tests instead of sharing state.
10. Distinguish normal/strict/nice and avoid overly permissive settings that mask bugs.
11. Do not verify interactions alone; assertions on **business logic** remain essential.
12. When integrating with databases, email, or HTTP, remember mocks do not prove external systems worked.

## 21. Self-Check Knowledge Quiz

**Question 1.** In EasyMock, does `expect(catalog.priceCents("SKU-7")).andReturn(2500L)` prove the SUT called the catalog?

**Answer:** No. It only **records an expectation** in the record phase. The actual call must occur after `replay`; `verify` confirms the expectation was met.

**Question 2.** If you forget `replay(catalog)` before the SUT calls the catalog, what goes wrong?

**Answer:** The mock remains in the record phase and does not execute its runtime response contract. The test may raise state errors or produce unexpected behavior; always replay before Act.

**Question 3.** Which API should you use to expect a `void` call like `channel.send(...)`?

**Answer:** Call `channel.send(args)` in the record phase, followed by `expectLastCall().once()`. Do not use `expect(channel.send(...))` because `void` methods produce no value to pass to `expect`.

**Question 4.** What is `verify(mock)` called for?

**Answer:** To check whether recorded expectations were fully executed. Some invalid/extra call errors may be thrown earlier during the replay phase.

**Question 5.** Does `reset(mock)` automatically report an error if an expectation from the previous cycle was never called?

**Answer:** No. It clears expectation/call state and returns to record; you must call `verify` before `reset` if you want to confirm the previous cycle met its contract.

**Question 6.** When is `createStrictMock` useful?

**Answer:** When call order is **truly part of the contract**, such as `reserve` before `commit`. It should not be used just to lock the current implementation's incidental ordering.

**Question 7.** Why can `createNiceMock` cause a test to pass for the wrong reason?

**Answer:** Nice mocks permit unrecorded calls and return default values, potentially hiding cases where the SUT passed wrong arguments or called the wrong method.

**Question 8.** Should you call `reset(catalog, channel)` in every `@AfterEach`?

**Answer:** Usually no. Creating fresh mocks per test and verifying inside each relevant test is clearer; unconditional reset can wipe unchecked expectations.

**Question 9.** Does `verify(channel)` PASSING prove a real email was sent?

**Answer:** No. `channel` is a mock. The test only proves the SUT made the call matching expectations; real email protocol/adapters require separate integration tests.

### Key Takeaways

- **EasyMock has a `record → replay → exercise → verify` lifecycle**: skipping `replay` or `verify` undermines the test.
- **`expect(...).andReturn(...)`** declares data-returning calls; `void` methods use **`expectLastCall()`** after the mock call in record.
- **`verify(mock)`** checks recorded expectations; unexpected or extra calls can also surface immediately while the SUT runs.
- **`reset(mock)`** clears state and returns to record; it **does not** replace verification and is not needed in every `@AfterEach`.
- **Normal/strict/nice** describe how expectations, order, and unexpected calls are enforced; tighten or relax only to fit requirements.
- Whether using EasyMock or Mockito, **keep the SUT real, assert outputs, and verify just enough side effects** so tests catch bugs without breaking on refactoring.
