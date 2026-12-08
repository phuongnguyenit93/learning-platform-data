# Recognizing Hard-to-Test Design from a Concrete Scenario

A development team received a requirement: "When a buyer confirms the cart, the system must fetch the shipping fee from the shipping service, save the order successfully, and show the buyer the order ID and total amount. If the shipping service fails, the order must not be saved with an undefined shipping fee." The author tested the feature by running the app, connecting to a real database, calling the shipping service, and checking records after each run. Even checking order creation timestamps produced different results across runs.

From the outside, the feature does not look overly complex. Yet **verifying one small rule depended on far too many components outside the test's control**. That is a sign of low *testability*: setting inputs, triggering failure conditions, and observing outcomes are all costly or unstable.

In the **Testability** chapter of the `CODE_QUALITY_FUNDAMENTALS` module, testability connects directly to building code that is **reliable, understandable, and easy to change**. A testable design helps someone confirm what is guaranteed, catch defects before release, and modify requirements with predictable regression scope.

This lesson starts from **one concrete Java scenario**, analyzes why it is hard to test, tries improving dependency boundaries, and writes meaningful tests. The goal is learning to diagnose design through evidence, not adding interfaces to every class.

After this lesson, you will be able to:

- Look at a scenario and pinpoint **hard-to-control inputs, hard-to-observe outcomes, and destabilizing dependencies**.
- Distinguish product design problems from test environment and test-authoring problems.
- Evaluate the use of system time, random IDs, I/O, global variables, and side effects in business logic.
- Separate business decisions from external system interactions when doing so makes code clearer.
- Write controlled unit tests using fakes/stubs, then identify what still needs integration testing.
- Avoid improving "testability" by breaking contracts or overcomplicating design.

## 1. Scenario: Placing an Order Dependent on External Services

Suppose the checkout flow consists of these steps:

1. Receive customer ID and cart subtotal.
2. Call the shipping service to get the fee.
3. Generate a random order ID and record creation timestamp.
4. Persist the order to the database.
5. Return order ID and total amount.

Defined business requirements:

- Order subtotal is non-negative and customer ID is non-blank.
- Shipping fee received from the external service must not be negative.
- When shipping fee cannot be obtained, do not save the order with a default fee.
- Total equals subtotal plus shipping fee.
- If saving the order fails, never return a success result.

### Initial Version: Easy to Write, Hard to Test

The snippet below is **illustrative code**; `HttpShippingClient` and `JdbcOrderStore` are assumed to be existing application adapters:

```java
import java.time.Instant;
import java.util.UUID;

final class CheckoutService {
    Purchase checkout(String customerId, long subtotalVnd) {
        long feeVnd = new HttpShippingClient()
                .quoteFee(customerId, subtotalVnd);
        long totalVnd = subtotalVnd + feeVnd;

        String orderId = UUID.randomUUID().toString();
        Instant createdAt = Instant.now();

        Purchase order = new Purchase(
                orderId, customerId, subtotalVnd, feeVnd, totalVnd, createdAt
        );

        new JdbcOrderStore().save(order);
        return order;
    }
}
```

The code looks short. Yet to test "negative shipping fee must be rejected" or "if the external service fails, do not save," test authors hit many obstacles:

- Cannot pass a simulated response from `HttpShippingClient` without editing code or using tools that intercept object creation.
- Every run needs network connectivity, the external service, and possibly credentials.
- `UUID.randomUUID()` and `Instant.now()` cause exact results to vary across runs.
- `new JdbcOrderStore()` forces tests to provision a database or manipulate infrastructure.
- There is no validation for negative fees or bad inputs; tests might catch the business bug, yet injecting abnormal responses is cumbersome.
- To tell whether the record was saved, tests must query a real database.

These issues **do not prove HTTP, JDBC, or UUID themselves are bad**. They show that the business-decision code chooses and constructs its own dependencies, forcing one test to run almost the entire system.

## 2. Recognizing Hard-to-Test Code Through Three Questions

When reading a function or workflow, ask:

**A. Can I control the test's inputs and conditions?**

Inputs are more than direct parameters. They include current timestamp, random numbers, database state, network responses, environment variables, config files, locale, and state left from prior runs. If testing an error branch requires waiting for a real service outage, the test lacks controllability.

**B. Can I observe the important outcomes?**

Outcomes can be return values, exceptions, saved records, or sent messages. If a test must read logs, sleep a few seconds and guess, or query unrelated tables, observation boundaries are probably unclear. You need not expose internal state just for tests; observe through the contract the behavior actually produces.

**C. Are tests independent, fast, and consistently repeatable?**

If identical data produces varying results due to timing, shared state, or test order, fault localization suffers. Try running one test alone, running with the full suite, and repeating runs: differences hint at hidden dependencies or uncontrolled environments.

| Question | Example in Initial `CheckoutService` | Observable Evidence |
| --- | --- | --- |
| Controlling conditions | Cannot choose HTTP responses, timestamps, or order IDs | Hard to trigger negative fees, timeouts, or fixed IDs |
| Observing outcomes | Persists data through a repository created inline | Must query DB to tell whether save was called |
| Independent repeatability | Uses real network, DB, clock, and UUID | Tests must boot multiple services and can flake |
| Isolating failure causes | Too many steps execute in a single check | Failures obscure whether rule, network, or DB broke |

An intentional integration test can still touch network and database. The problem is when **every test**, even checking one simple rule, pays that cost.

## 3. Concrete Warning Signs in Source Code

### 3.1. Constructing Dependencies Inside Processing Methods

```java
new HttpShippingClient().quoteFee(...);
new JdbcOrderStore().save(...);
```

This mixes `CheckoutService`'s job with deciding "which provider to use" and "how to initialize adapters." To test business rules alone, you must modify production code or use complex interception tricks.

The standard fix is **passing dependencies from outside** via constructors, letting production supply real adapters and tests supply controlled substitutes. You do not need a complex dependency injection framework just to do this.

### 3.2. Hidden Time, Randomness, and Global Configuration

```java
Instant createdAt = Instant.now();
String id = UUID.randomUUID().toString();
String region = System.getenv("SHIPPING_REGION");
```

These sources introduce implicit inputs. Tests checking boundary timestamps or specific IDs become hard to write accurately. Suitable replacements:

- `Clock` for timestamps.
- An ID source with a clear contract when ID values affect asserted outcomes.
- Configuration passed in or supplied through a clearly scoped component.

Not every `Instant.now()` needs refactoring; a small logging helper may accept reading the clock directly. Pay attention when a variable source makes **behavior under test** non-deterministic.

### 3.3. Intertwined Rules and Side Effects

Example:

```java
long fee = shippingClient.quoteFee(...);
orderStore.save(...);
if (fee < 0) {
    throw new IllegalStateException("Invalid fee");
}
```

Checking for a negative fee after saving means throwing an exception does not undo the side effect that already happened. This structure forces tests to inspect persisted data just to catch the bug.

Putting validation and decisions **before side effects** clarifies the flow; this does not replace transactions across multiple dependent writes, yet narrows partial-state failure cases.

### 3.4. Shared Mutable State Across Tests

A mutable `static Map`, stateful singleton counter, or unreset cache makes results depend on execution order. Test A leaves data that breaks test B, even though B always passes alone.

Define ownership and lifecycle of test data clearly. Each test can construct fresh instances or clean up inside a controlled transaction/fixture. Avoid patching with "run tests in exact order" when tests ought to be independent.

### 3.5. Swallowing Errors or Turning Them into Success Values

```java
try {
    return shippingClient.quoteFee(...);
} catch (Exception ignored) {
    return 0L;
}
```

If `0L` means **free shipping**, the code turns a network outage into a free-shipping policy. That both hides business bugs and prevents tests from observing dependency failure.

Good testability requires distinguishing **valid success**, **rule-based rejection**, and **failure due to incident**. A specific exception or explicit result type may suit; choose per contract.

### 3.6. Needing Sleep to Wait for Controllable Outcomes

```java
Thread.sleep(2000);
assertTrue(jobCompleted());
```

This often signals reliance on scheduling, real time, or weak synchronization. For expiration logic, use a fixed/fake clock; for asynchrony, use completion signals, futures, latches, or bounded waits. Never rely on long sleeps as the main way to "stabilize tests."

In integration tests against external systems, bounded waits checking final state may be necessary. Yet assumed delays should be replaced with observable conditions.

## 4. Redesigning Only What Needs Testing

First, identify three responsibilities:

1. **Business rules:** valid request, valid shipping fee, non-overflowing total, save only when data is complete.
2. **Infrastructure interaction:** calling shipping provider and saving order to database.
3. **Variable data sources:** creation timestamp and order ID.

We can introduce small boundaries. Below is a structurally self-contained Java 17 version; real interface implementations are supplied at application startup.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

record CheckoutRequest(String customerId, long subtotalVnd) {
    CheckoutRequest {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Customer ID is required");
        }
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("Subtotal cannot be negative");
        }
    }
}

record Purchase(
        String id,
        String customerId,
        long subtotalVnd,
        long shippingFeeVnd,
        long totalVnd,
        Instant createdAt
) {}

@FunctionalInterface
interface ShippingFeeGateway {
    long quoteFee(CheckoutRequest request);
}

@FunctionalInterface
interface PurchaseStore {
    void save(Purchase purchase);
}

@FunctionalInterface
interface OrderIdSource {
    String nextId();
}

final class CheckoutService {
    private final ShippingFeeGateway shipping;
    private final PurchaseStore store;
    private final Clock clock;
    private final OrderIdSource ids;

    CheckoutService(
            ShippingFeeGateway shipping,
            PurchaseStore store,
            Clock clock,
            OrderIdSource ids
    ) {
        this.shipping = Objects.requireNonNull(shipping);
        this.store = Objects.requireNonNull(store);
        this.clock = Objects.requireNonNull(clock);
        this.ids = Objects.requireNonNull(ids);
    }

    Purchase checkout(CheckoutRequest request) {
        Objects.requireNonNull(request, "request");

        long feeVnd = shipping.quoteFee(request);
        if (feeVnd < 0) {
            throw new IllegalStateException("Shipping fee cannot be negative");
        }

        long totalVnd = Math.addExact(request.subtotalVnd(), feeVnd);
        String id = Objects.requireNonNull(ids.nextId(), "order ID");
        if (id.isBlank()) {
            throw new IllegalStateException("Order ID cannot be blank");
        }

        Purchase purchase = new Purchase(
                id, request.customerId(), request.subtotalVnd(),
                feeVnd, totalVnd, clock.instant()
        );

        store.save(purchase);
        return purchase;
    }
}
```

In this example, `totalVnd` is calculated using `Math.addExact` to detect numeric overflow **before saving**, becoming part of `Purchase`. Production systems might place that calculation in a domain model or sum components per business rules. The goal here is avoiding persisting a record before discovering an invalid arithmetic result.

### What Actually Improved?

`CheckoutService` still coordinates the main steps without knowing how HTTP or JDBC connections are constructed. Test authors can choose:

- Gateway returning `25_000L`, `0L`, `-1L`, or throwing an exception.
- Store recording received `Purchase` instances without a database.
- `Clock.fixed(...)` for an immutable creation timestamp.
- `OrderIdSource` returning `"order-123"` to assert exact outcomes.

These boundaries make inputs easier to control and results easier to observe, while clarifying the contract: non-negative shipping fee, required order ID, and quote or save failures never count as success.

### What Remains Unsolved?

This example **does not yet** handle concurrency control, duplicate-order prevention when clients retry, multi-record transactions, HTTP timeouts/retries, or correctness of the real `PurchaseStore` implementation. Those responsibilities must be designed and tested at the integration layer. Good unit tests do not prove all operational boundaries are safe.

We also omitted notifications or event publishing since the scenario requirements did not include them. Adding an outbox, message broker, or generic factories solely for testing would introduce needless complexity.

## 5. A Meaningful Test Suite for the Scenario

Use JUnit 5 with a simple fake store: the fake records what was requested to save; the stub gateway returns test-selected data. We **observe the business contract** rather than checking every internal call.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

class CheckoutServiceTest {
    static final Instant FIXED_TIME =
            Instant.parse("2026-11-16T08:00:00Z");

    static final class RecordingStore implements PurchaseStore {
        final List<Purchase> saved = new ArrayList<>();

        @Override
        public void save(Purchase purchase) {
            saved.add(purchase);
        }
    }

    @Test
    void savesPurchaseWithKnownFeeIdAndTimestamp() {
        RecordingStore store = new RecordingStore();
        ShippingFeeGateway shipping = request -> 25_000L;
        CheckoutService service = new CheckoutService(
                shipping,
                store,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "order-123"
        );

        Purchase result = service.checkout(
                new CheckoutRequest("customer-1", 200_000L));

        assertEquals("order-123", result.id());
        assertEquals(25_000L, result.shippingFeeVnd());
        assertEquals(225_000L, result.totalVnd());
        assertEquals(FIXED_TIME, result.createdAt());
        assertEquals(List.of(result), store.saved);
    }

    @Test
    void invalidShippingFeeDoesNotSaveOrder() {
        RecordingStore store = new RecordingStore();
        CheckoutService service = new CheckoutService(
                request -> -1L,
                store,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "order-123"
        );

        assertThrows(IllegalStateException.class, () ->
                service.checkout(new CheckoutRequest("customer-1", 200_000L)));
        assertTrue(store.saved.isEmpty());
    }

    @Test
    void shippingFailureDoesNotSaveOrder() {
        RecordingStore store = new RecordingStore();
        CheckoutService service = new CheckoutService(
                request -> {
                    throw new IllegalStateException("Shipping unavailable");
                },
                store,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "order-123"
        );

        assertThrows(IllegalStateException.class, () ->
                service.checkout(new CheckoutRequest("customer-1", 200_000L)));
        assertTrue(store.saved.isEmpty());
    }

    @Test
    void overflowingTotalIsRejectedBeforeSaving() {
        RecordingStore store = new RecordingStore();
        CheckoutService service = new CheckoutService(
                request -> 1L,
                store,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "order-123"
        );

        assertThrows(ArithmeticException.class, () ->
                service.checkout(
                        new CheckoutRequest("customer-1", Long.MAX_VALUE)));
        assertTrue(store.saved.isEmpty());
    }

    @Test
    void storageFailureIsNotReportedAsSuccess() {
        PurchaseStore unavailableStore = purchase -> {
            throw new IllegalStateException("Storage unavailable");
        };
        CheckoutService service = new CheckoutService(
                request -> 25_000L,
                unavailableStore,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                () -> "order-123"
        );

        assertThrows(IllegalStateException.class, () ->
                service.checkout(new CheckoutRequest("customer-1", 200_000L)));
    }

    @Test
    void rejectsInvalidInputBeforeAnyExternalCall() {
        assertThrows(IllegalArgumentException.class,
                () -> new CheckoutRequest("", 200_000L));
        assertThrows(IllegalArgumentException.class,
                () -> new CheckoutRequest("customer-1", -1L));
    }
}
```

Notable points:

- Tests control **fee, timestamp, and ID** without running HTTP or a DB.
- Tests assert both **outcomes** and **meaningful side effects**: when fee is invalid or gateway fails, no order is saved.
- Tests do not depend on real time, random numbers, or run order.
- No need to mock every internal method; a fake store suffices to observe behavior.

These tests use the interfaces and records defined in section 4; storage failures and numeric overflow are also tested directly. Do not equate high test counts with high reliability; a good test usually targets **one named contract or risk**.

### Test Case Table Derived from Requirements

| Condition | Observed Outcome to Verify | Test Level |
| --- | --- | --- |
| Valid cart, gateway returns 25,000 VND | Saves matching order and returns identical contents | Unit |
| Gateway returns negative fee | Raises error, does not invoke save | Unit |
| Gateway throws error | Does not save order; error not turned into 0 fee | Unit |
| Total exceeds `long` range | Never saves corrupted overflow value | Unit |
| Store throws error | Does not return `Purchase` as success | Unit |
| Real HTTP gateway returns valid JSON | Adapter parses and maps data accurately | Integration |
| Gateway times out, returns error status, or malformed JSON | Adapter classifies errors per contract | Integration |
| Database rejects write | Transactions, rollbacks, and error responses match | Integration |
| Two requests with same business key | Deduplication enforced if required by product | Integration/concurrency |

This table also reminds us we cannot look solely at unit tests and claim all external interactions work.

## 6. Hard-to-Write Tests Can Reveal Real Design Flaws

Often a testing obstacle is more than inconvenience.

**Example 1: unable to simulate a negative fee.** When forced to write a stub returning `-1L`, we noticed old code did not validate fees before saving. The new design puts validation where decisions belong.

**Example 2: unable to simulate a save failure.** When trying a fake store throwing an exception, the team had to specify what the API should return. It cannot return "order placed successfully" simply because the fee was computed if nothing persisted.

**Example 3: unable to determine ID as required.** If the feature needs deduplication by idempotency key, tests reveal that a random order ID differs from the client's request identifier. Generating an internal order ID makes sense, yet does not solve "process the same request only once." Durable request IDs, unique constraints, and integration tests may be required.

**Example 4: test had to wait for a real timestamp.** Given a promotion expiring at 00:00 UTC, `Clock.fixed` allows testing right before, at, and after the boundary. If `Instant.now()` still lurks elsewhere, tests can uncover two inconsistent time sources.

Thus testability acts as **a design feedback tool**: when you cannot express an error scenario in a test, you often have not clearly defined who owns inputs, invariants, and failure behavior.

## 7. Separating Pure Decisions from I/O Orchestration

Having an HTTP dependency does not require the whole class to grow complex. In many problems, pure calculation can live in its own function:

```java
final class PurchaseTotals {
    static long totalVnd(long subtotalVnd, long shippingFeeVnd) {
        if (subtotalVnd < 0 || shippingFeeVnd < 0) {
            throw new IllegalArgumentException("Amounts cannot be negative");
        }
        return Math.addExact(subtotalVnd, shippingFeeVnd);
    }
}
```

Test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PurchaseTotalsTest {
    @Test
    void addsShippingToSubtotal() {
        assertEquals(225_000L,
                PurchaseTotals.totalVnd(200_000L, 25_000L));
    }

    @Test
    void rejectsNegativeFeeAndOverflow() {
        assertThrows(IllegalArgumentException.class,
                () -> PurchaseTotals.totalVnd(100L, -1L));
        assertThrows(ArithmeticException.class,
                () -> PurchaseTotals.totalVnd(Long.MAX_VALUE, 1L));
    }
}
```

This method determines output solely from arguments with no side effects. Unit tests run very fast and cover arithmetic boundaries. When the team updates total rules (such as adding discounts), separated responsibilities clarify where edits belong.

However, **do not extract every expression into its own class**. If an addition appears in one place, is simple, and is already clear, a small method or inline validation inside the business class can make sense. Extraction should be driven by clear responsibility and risk verification, not chasing "100% pure functions."

## 8. Distinguishing Stubs, Fakes, Mocks, and Real Systems

Different dependency substitutes serve different aims:

| Tool | What Is It Used For? | In the Checkout Scenario |
| --- | --- | --- |
| **Stub** | Supply controlled responses | Gateway always returns 25,000 VND or throws |
| **Fake** | Simplified working implementation, not equivalent to real system | Store appends to an in-memory list |
| **Mock/spy** | Verify expected interactions, often via library | Verify save command issued once if contracted |
| **Real adapter** | Verify real protocol and infrastructure properties | Real HTTP client and JDBC repository |

You can write tests using lambdas without a mocking framework. Conversely, mocks help when the critical contract lies in **interaction**, such as never repeating a command. The danger is coupling tests too tightly to implementation details:

```text
Test verifies:
  controller calls facade
  facade calls service
  service calls helper
  helper calls mapper

Yet never verifies:
  negative fee is rejected
  total amount is right
  order is saved only when data is valid
```

When refactoring renames or merges internal methods, mechanical interaction tests break even when behavior holds. For business logic, prefer verifying outcomes and side effects visible at supported boundaries.

### A Fake Is Not a Real Database

A `RecordingStore` backed by `ArrayList` cannot test:

- SQL syntax, column mappings, or migrations.
- Unique constraints, foreign keys, or transactions.
- Locks and isolation levels under concurrent requests.
- Connection failures, timeouts, or large datasets.

Therefore good testability **does not mean replacing all integration tests with fakes**. Fakes check business decisions quickly; integration tests verify real adapters and constraints fakes cannot reliably emulate.

## 9. Testability Does Not Depend on Having Many Interfaces

A class can implement an interface and still be very hard to test:

```java
interface OrderWorkflow {
    Object execute(String type, Object payload);
}
```

`Object` types and string dispatch hide information; test authors struggle to know valid inputs/outputs and must cast everywhere. Creating an interface does not fix a vague contract.

Conversely, a plain Java method with clear data can be effortless to test without any interface:

```java
boolean eligibleForFreeShipping(long subtotalVnd) {
    return subtotalVnd >= 500_000L;
}
```

Evaluate testability by **your ability to set conditions and verify behavior**, not by abstraction count. Create substitution boundaries only when they correspond to real uncertainty, I/O, or variation.

### When Is a Single-Implementation Interface Still Useful?

If `ShippingFeeGateway` currently has only `HttpShippingGateway`, an interface still has a valid reason: the application needs to isolate the shipping-fee contract from a specific HTTP library, test network errors, or manage external integration risk.

By contrast, an `OrderTotalCalculator` that only performs addition, has no dependencies, and expects no variants rarely needs a separate `IOrderTotalCalculator` interface just for tests.

## 10. Difficulties Caused by Tests Themselves, Not Always Design

An unstable test may stem from how the test is written. Do not rush to modify production code before diagnosing the cause.

### Unisolated Test Data

Tests sharing a database without cleanup become order-dependent. Use fixture strategies, transaction rollbacks, or per-test isolated data. Well-designed business methods still fail if the test environment is polluted.

### Asserting at the Wrong Boundary

Checking entire JSON payloads including field ordering when the contract only specifies named fields creates false failures. Assert values that truly belong to the contract.

### Using Real Clocks in Time-Sensitive Tests

A test calling `Instant.now()` at two different points can fail around deadlines. If production code supports passing `Clock`, use a fixed clock; if the test failed to use an existing seam, that is a test-authoring issue.

### Tests Depending on Unstable External Systems

Integration tests can use team-managed test environments, stub servers, or protocol simulators to control responses. Then keep selected end-to-end checks to detect drift from real providers. Depending on risk, provider contract tests or staging checks may be warranted.

### Tests Too Broad for a Tiny Rule

If testing "change one threshold" requires booting UI, HTTP server, database, and queues, slow feedback is not solely class design's fault. It may also stem from an **unsuitable test level choice**. Balance unit, integration, and end-to-end tests against real risk.

## 11. Workflow to Diagnose Hard-to-Test Design from a Change Request

When encountering a class or new feature, follow this sequence.

### Step 1: Write One Concrete Behavior to Verify

For example: "If the shipping gateway returns a negative fee, the system refuses to create the order and persists nothing."

Avoid starting with the conclusion "this class must use dependency injection." Stating the behavior clarifies what tests need to control and observe.

### Step 2: List Visible Inputs and Hidden Inputs

| Direct Inputs | Initial Hidden Inputs |
| --- | --- |
| Customer ID | HTTP responses |
| Cart subtotal | System clock |
| | Random UUID |
| | DB connection config |
| | Current DB state |

Hidden inputs point out where controlled boundaries may be needed.

### Step 3: List Side Effects and Observable State

Beyond returning `Purchase`, the feature has the side effect of **saving the order**. If later it sends emails, processes payments, or emits events, each side effect needs a clear contract for ordering, failure, and retry. Never overlook side effects simply because the return value looks right.

### Step 4: Mark Where Error Scenarios Are Hard to Trigger

Try writing tests where the gateway returns a negative fee, throws an exception, or the store refuses to save. If you cannot construct that state cleanly, examine dependency boundaries.

### Step 5: Make the Minimal Change

It might only take:

- Passing `Clock` instead of calling `Instant.now()` in multiple places.
- Passing the gateway into the constructor instead of calling `new` inline.
- Separating pure calculation from I/O adapters.
- Moving validation before write operations.

You rarely need a service locator, DI container, or an abstraction layer for every line of code.

### Step 6: Verify Which Risks Were Resolved

Fast, stable tests are positive signals, yet confirm:

- Business rules are tested with boundary values.
- Important side effects are observed.
- Error contracts were not silently altered.
- Integration tests cover what fakes fail to emulate accurately.
- Production execution paths remain easy to read.

### Step 7: Assess Maintenance Cost

A new interface pays off when it reduces effort to create test conditions and isolates a real dependency. If it merely adds a factory, generic types, and config for a simple addition, design complexity may have worsened.

## 12. Matrix from Test Symptoms to Likely Causes and Remedies

| Test Symptom | Possible Cause | Investigation / Improvement Direction |
| --- | --- | --- |
| Test only runs with a DB connection | Business class creates repository itself | Inject store, test logic with fake; add separate integration test |
| Test fails randomly around midnight | Logic reads wall-clock time directly | Inject `Clock`, test before/at/after boundary |
| Cannot simulate API error responses | HTTP client hardcoded inside method | Introduce gateway boundary with explicit contract |
| Passes alone, fails in full suite | Shared mutable state or dirty fixtures | Isolate state and data per test |
| Must `Thread.sleep` to guess outcome | Lacks completion signal or scheduling-dependent | Wait on bounded condition, use completion signals |
| Test varies with random generated IDs | Hidden ID source | Provide controllable ID source |
| Many mocks yet little behavior verified | Test coupled to internal call details | Assert final state and business contracts |
| Network errors appear as empty data | Exceptions swallowed | Distinguish errors from valid absent results |
| Many interfaces yet testing remains hard | Overly generic contracts, vague types | Name APIs in business terms, control inputs/outputs |
| Fake tests pass yet production hits concurrency bugs | Missing storage-layer constraint tests | Add integration/concurrency tests and transactional design |

This table is an **investigation guide**, not an automatic diagnostic rule. Every symptom can have multiple causes; gather evidence from call flows, data, and runtime environment.

## 13. Scenario Exercises

### Scenario A: Promotion Expiring at Exact Timestamp

A `DiscountService` calls `LocalDateTime.now()` and compares it to the promotion end time. Tests run at 23:59 and 00:00 produce different results.

Identify the hidden input and propose how to model the deadline with a time zone. Write three test cases: before deadline, at deadline, and after deadline. Explain why `Clock.fixed` is better than sleeping until the target time.

### Scenario B: Inventory and Concurrency

A unit test using a fake repository always reports 1 item in stock and confirms order placement succeeds. In production, two concurrent requests order the last item and both get accepted.

Explain why unit tests with fakes fail to verify the shared inventory invariant; describe a concurrent integration test and atomic database update mechanism to observe. Never conclude code is concurrency-safe simply because injecting a repository made unit tests easy to write.

### Scenario C: Email After Save

A service saves an order and calls `new SmtpClient().send(...)`. An SMTP failure makes the API return an error even though the order was saved. The user retries and risks creating duplicate orders.

Identify hard-to-test boundaries and business states that must be distinguished. How would you test behavior when SMTP fails? When should email delivery move to a separate process, use an outbox, or use idempotency?

### Scenario D: Tests with Many Mocks Yet Low Value

A test suite asserts `CheckoutController` calls `CheckoutFacade`, facade calls `CheckoutService`, and service calls `CheckoutHelper` once. Yet there are no tests for negative fees or save failures.

Propose behavior tests covering critical business contracts, identifying which mocks/fakes are genuinely needed and which merely bind tests to internal structure.

### Scenario E: Long Method with Many Special Cases

A 200-line `calculatePrice` method computes taxes, fees, and discounts with zero I/O. The team proposes creating an interface for every calculation just to "mock easily."

Evaluate whether extracting business rules into pure functions with explicit data first makes more sense. Explain how to supply inputs and assert boundaries without mocks. If tax rates and discounts come from external sources, where is the right boundary to split?

For each scenario, answer along the chain: **behavior to verify → hard-to-control conditions → hard-to-observe outcomes → minimal design change → remaining missing tests**.

## 14. Takeaways

Testability is not determined by test count, interface count, or whether a mocking framework is used. It shows in whether **we can place the system into scenarios needing verification and observe the right behavior at reasonable cost**.

- Start from a concrete requirement, then hunt for hidden inputs like time, randomness, I/O, and shared state.
- Clarify which outcomes and side effects belong to the contract so tests assert what matters.
- Separate independently testable decisions from external dependencies when doing so clarifies the flow.
- Use stubs/fakes to control business scenarios; keep integration tests for protocols, transactions, concurrency, and real adapters.
- Avoid brittle tests caused by verifying internal details, real-time clocks, or shared test data.
- When tests are hard to write, inspect **production design, business contracts, and test construction**, changing only what evidence warrants.

A testable design is usually easier to understand too: key inputs are visible, side effects have boundaries, errors carry meaning, and every change has a clear place to verify behavior.
