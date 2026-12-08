# Controllability of Inputs and Observability of Results

In the **Testability** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore two foundational conditions that make a piece of code easy to verify: **being able to proactively create the scenario to test** and **being able to tell what actually happened after execution**.

The goal of the module is to understand the properties that determine whether source code is **reliable, understandable, and easy to change**. When developers can control inputs and observe results, they can reproduce bugs, exercise edge cases, confirm business rules, and feel more confident when modifying code. If you have to wait for a specific date, call a live external service, inspect logs visually, or guess internal state, even a simple rule becomes costly to test.

> **A testable design allows us to proactively place the system into the state under consideration, perform an action, and compare the observed behavior against a clear expectation.**

*Controllability* and *observability* are **design properties**. They make *testing* more effective, though they do not by themselves guarantee that software is correct in every situation.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **controllability of inputs/conditions** from **observability of results/side effects**.
2. Recognize dependencies that make testing hard to control: system clock, random data, databases, external APIs, shared state, and asynchronous tasks.
3. Design methods with clear input–output contracts, placing variable dependencies at appropriate boundaries.
4. Use `Clock`, parameters, interfaces, and simulated implementations in Java to create repeatable tests.
5. Verify return values, exceptions, state mutations, and emitted events without depending on private implementation details.
6. Distinguish the scope of guarantees provided by unit tests versus integration tests and end-to-end tests.
7. Evaluate trade-offs such as over-mocking, exposing APIs just for tests, excessive logging, and over-engineering layers of abstraction.

## 2. Two Questions That Determine Testability

Every test needs at least three parts:

~~~text
Initial conditions + action
                |
                v
        Actual behavior
                |
                v
       Observed outcome
                |
                v
     Compare to expectation
                |
                v
         PASS / FAIL
~~~

If we cannot proactively set up the initial conditions, it is hard to ensure the test is checking the right scenario. If we cannot observe what happened, the test lacks sufficient data to conclude whether the behavior is right or wrong.

### 2.1. Controllability

**Controllability** is the degree to which a test can set up the factors affecting the behavior of the component under test, for example:

- Input values, invalid data, and boundary values.
- System time and time zone used to determine expiration.
- Responses from APIs, repositories, or notification systems.
- Generated random number sequences or identifiers.
- State prior to an operation and events that trigger state transitions.
- Timeouts, connection failures, or unexpected responses.

It is not always necessary to control **the entire real system**. For a unit test, you usually only need to control the dependencies that affect the rule under consideration. For an integration test, you keep some real components and organize data/environments to establish the desired scenario.

### 2.2. Observability

**Observability** is the degree to which the result or impact of an operation can be verified through meaningful signals:

- Return values and success/failure result types.
- Exceptions thrown according to contract.
- Persisted state or object state after the operation.
- Events or commands sent to an external communication port.
- HTTP responses, written data, or the outcome of a completed task.
- Traces needed to reproduce and diagnose failures.

Testing observability should not be equated with **writing huge amounts of logs**. Logs and metrics are valuable in operations, but a unit test that checks return values and events at a business boundary is usually clearer, faster, and less coupled to log formatting.

### 2.3. Distinguishing with an Example

Suppose the requirement is "a coupon remains valid on its exact expiration date."

| Aspect | Hard-to-Test Design | Testable Design |
| --- | --- | --- |
| Controlling time | Function calls `LocalDate.now()` directly; must wait for the real date or change the machine clock. | Function accepts the target date or depends on an injected `Clock`. |
| Controlling the coupon | Always queries a real database with hard-to-create data. | Rule takes a coupon object; a separate integration layer queries the database. |
| Observing the decision | Function only logs "processed". | Returns a well-defined decision. |
| Observing side effects | Sends real emails/API calls, hard to verify and may cause unwanted effects. | Side effects go through a port that can be recorded in tests. |
| Reproducibility | Results vary with date, network, or leftover data. | Same inputs and controlled dependencies yield stable expected outcomes. |

## 3. Factors to Control Often Lie Outside Parameters

A method taking two parameters may look simple yet still contain several **hidden inputs**:

~~~java
boolean isCouponValid(Coupon coupon, long subtotalCents) {
    return coupon.enabled()
            && subtotalCents >= coupon.minimumCents()
            && !LocalDate.now().isAfter(coupon.expiresOn());
}
~~~

Besides `coupon` and `subtotalCents`, the result also depends on the current time and the system's default time zone. Dependencies that do not appear in the signature or contract are very easy to overlook.

### 3.1. Table of Sources of Variability

| Source of Dependency | Common Problem | Controllable Design Point |
| --- | --- | --- |
| Clock and time zone | Test passes today, fails another day. | Pass `LocalDate` or `Clock`; state the business time zone. |
| Randomness | Cannot reproduce a failure case. | Pass a fixed-seed generator or an appropriate value provider. |
| Database | Tests require pre-existing records; one test affects another. | Dedicated data setup, test transactions, fake repositories, or isolated test databases. |
| External HTTP/API | Timeouts, rate limits, changing responses, or required credentials. | Clear communication port, stubbed responses, separate integration tests against the real service. |
| Files, config, env vars | Results differ between laptop and CI. | Pass config/paths and create temporary test data scoped to lifecycle. |
| Shared state | Test execution order determines results. | Isolate objects, reset fixtures, limit mutable `static` fields. |
| Asynchrony | Tests rely on `sleep` and thread scheduling. | Observe completion state, inject executor where appropriate, use conditional synchronization. |
| Event systems | Cannot tell whether a message was published. | Recordable event-publishing port; integration tests verify the real broker. |

The goal is not to turn every library into an interface. A method that only needs a date for comparison can simply take `LocalDate`, which is simpler than building a custom clock management system.

## 4. Java Example: Evaluating a Coupon by Date and Recording the Decision

Suppose the store's business requirements are:

- A coupon is accepted when it **exists**, **is enabled**, **the order subtotal meets the minimum**, and **the current date is not after the expiration date**.
- The coupon remains valid through the end of **its expiration date in the business time zone**.
- Each evaluation of **a coupon with a valid input subtotal** must return a result and send **one evaluation record** to the audit port.
- A negative subtotal is invalid input and is rejected with an exception **before emitting an audit record**.

We use Java 17+ with `record`, `LocalDate`, and `Clock` for illustration.

### 4.1. A Hard-to-Control and Hard-to-Observe Implementation

~~~java
// Illustrative code: repository and auditClient are external dependencies.
boolean apply(String couponCode, long subtotalCents) {
    Coupon coupon = repository.find(couponCode);
    boolean accepted = coupon != null
            && coupon.enabled()
            && subtotalCents >= coupon.minimumCents()
            && !LocalDate.now().isAfter(coupon.expiresOn());

    auditClient.send("evaluated");  // Cannot see the decision content
    return accepted;
}
~~~

There are several problems for testing:

1. The date is read from the machine's default clock and time zone.
2. The external repository requires matching data, coupling rule tests to the database.
3. The real audit port causes side effects during testing.
4. The `"evaluated"` record lacks the specific outcome needed to verify the decision.
5. An exception from the repository or audit service can make it hard for test authors to distinguish business errors from infrastructure errors.

This is not a reason to skip integration testing. The issue is that **business rules are mixed with sources of variability and side effects**, making even a small logic check require a complex environment.

### 4.2. Defining Input, Result, and Observation Port Contracts

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

record Coupon(boolean enabled, long minimumCents, LocalDate expiresOn) {
    Coupon {
        if (minimumCents < 0) {
            throw new IllegalArgumentException("Minimum must be non-negative");
        }
        Objects.requireNonNull(expiresOn, "expiresOn");
    }
}

enum Outcome {
    ACCEPTED, MISSING, DISABLED, BELOW_MINIMUM, EXPIRED
}

record Evaluation(Outcome outcome, LocalDate evaluatedOn) {}

interface AuditSink {
    void record(Evaluation evaluation);
}

final class CouponEvaluator {
    private final Clock clock;
    private final AuditSink audit;

    CouponEvaluator(Clock clock, AuditSink audit) {
        this.clock = Objects.requireNonNull(clock, "clock");
        this.audit = Objects.requireNonNull(audit, "audit");
    }

    Evaluation evaluate(Coupon coupon, long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Subtotal must be non-negative");
        }

        LocalDate today = LocalDate.now(clock);
        Outcome outcome;

        if (coupon == null) {
            outcome = Outcome.MISSING;
        } else if (!coupon.enabled()) {
            outcome = Outcome.DISABLED;
        } else if (subtotalCents < coupon.minimumCents()) {
            outcome = Outcome.BELOW_MINIMUM;
        } else if (today.isAfter(coupon.expiresOn())) {
            outcome = Outcome.EXPIRED;
        } else {
            outcome = Outcome.ACCEPTED;
        }

        Evaluation result = new Evaluation(outcome, today);
        audit.record(result);
        return result;
    }
}
~~~

In this version:

- `Coupon` and `subtotalCents` are direct inputs.
- `Clock` is a controllable dependency; `LocalDate.now(clock)` evaluates the date in the time zone carried by the clock.
- `AuditSink` is a **side-effect boundary**, which can be replaced by an in-memory recorder in unit tests.
- `Evaluation` tells the caller **which outcome** occurred and on which date it was evaluated.
- A negative amount has a clear **exception contract** and does not send an audit record.

**Business condition to confirm:** the precedence order among `DISABLED`, `BELOW_MINIMUM`, and `EXPIRED`. In this example, we choose the order shown in the code; a real system must align with product requirements. If the business wants to report expiration before insufficient subtotal, both the contract and tests must change—do not merely reorder branches to make code look shorter.

### 4.3. Creating a Simulated Environment to Observe Side Effects

Instead of sending audits to a real service, unit tests use an implementation that records events:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryAuditSink implements AuditSink {
    final List<Evaluation> events = new ArrayList<>();

    @Override
    public void record(Evaluation evaluation) {
        events.add(evaluation);
    }
}
~~~

`InMemoryAuditSink` is a tiny **fake**: it fulfills the `AuditSink` contract just enough for tests to verify recorded events. It opens no network or database connections, so tests can run and observe outcomes on their own.

Within the scope of this example, each test creates a new instance. `ArrayList` is not protected against concurrent updates; this fake is only for illustrative sequential unit tests. To test concurrent threads or a real audit system, an appropriate design and test level are required.

### 4.4. Fixing Points in Time and Testing Date Boundaries

Suppose the expiration date is **31/12/2026** in the **Asia/Ho_Chi_Minh (UTC+07:00)** time zone. At UTC instant `2026-12-31T16:59:59Z`, local time is still 23:59:59 on 31/12; one second later, local time has crossed into 00:00:00 on 01/01/2027.

JUnit 5 unit test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import org.junit.jupiter.api.Test;

class CouponEvaluatorTest {
    private static Clock at(String instant) {
        return Clock.fixed(
                Instant.parse(instant),
                ZoneId.of("Asia/Ho_Chi_Minh"));
    }

    private static Coupon activeCoupon() {
        return new Coupon(true, 100_000, LocalDate.of(2026, 12, 31));
    }

    @Test
    void acceptsCouponAtEndOfExpiryDay() {
        var audit = new InMemoryAuditSink();
        var evaluator = new CouponEvaluator(
                at("2026-12-31T16:59:59Z"), audit);

        Evaluation result = evaluator.evaluate(activeCoupon(), 100_000);

        assertEquals(Outcome.ACCEPTED, result.outcome());
        assertEquals(LocalDate.of(2026, 12, 31), result.evaluatedOn());
        assertEquals(List.of(result), audit.events);
    }

    @Test
    void rejectsCouponAfterLocalMidnight() {
        var audit = new InMemoryAuditSink();
        var evaluator = new CouponEvaluator(
                at("2026-12-31T17:00:00Z"), audit);

        Evaluation result = evaluator.evaluate(activeCoupon(), 100_000);

        assertEquals(Outcome.EXPIRED, result.outcome());
        assertEquals(LocalDate.of(2027, 1, 1), result.evaluatedOn());
        assertEquals(List.of(result), audit.events);
    }

    @Test
    void rejectsOrderBelowMinimum() {
        var audit = new InMemoryAuditSink();
        var evaluator = new CouponEvaluator(
                at("2026-12-01T00:00:00Z"), audit);

        Evaluation result = evaluator.evaluate(activeCoupon(), 99_999);

        assertEquals(Outcome.BELOW_MINIMUM, result.outcome());
        assertEquals(1, audit.events.size());
    }

    @Test
    void invalidSubtotalThrowsWithoutAudit() {
        var audit = new InMemoryAuditSink();
        var evaluator = new CouponEvaluator(
                at("2026-12-01T00:00:00Z"), audit);

        assertThrows(IllegalArgumentException.class,
                () -> evaluator.evaluate(activeCoupon(), -1));
        assertTrue(audit.events.isEmpty());
    }
}
~~~

These tests demonstrate both **sides of testability**:

- **Control:** creating instants right before and right after the date boundary, supplying desired coupons and subtotals.
- **Observation:** checking `Evaluation`, the evaluation date, event count/content, and that exception cases emit no events.

The example snippet uses JUnit 5's JUnit Jupiter API; in a real project, place types and test classes in valid files/packages and configure JUnit in the build tool.

### 4.5. Scope of the Example

This example only checks **the rule and the record sent to the audit port**. It does not yet prove:

- Whether the repository fetches the right coupon from the database.
- Whether the real audit service receives and persists the record.
- Whether a transaction keeps the outcome and audit consistent if auditing fails.
- Whether a multi-instance system updates a coupon usage count accurately.

In particular, in the current code, if `audit.record(result)` throws an exception, `evaluate` also throws and does not return an `Evaluation`. This is a **meaningful contract behavior** that must be decided based on real requirements. If auditing must not fail a business decision, a different error-handling or durable event-recording mechanism is needed than in the illustrative version.

## 5. Controlling Time Without Interfering with the Machine Clock

Time is a very common dependency in rules for token expiration, discounts, ticket booking, appointments, and usage limits.

### 5.1. Passing a Date Value When Only a Comparison Is Needed

If a function only computes against a known date, the simplest approach may be:

~~~java
import java.time.LocalDate;

static boolean isValidOn(LocalDate today, LocalDate expiresOn) {
    return !today.isAfter(expiresOn);
}
~~~

The test directly passes `today = expiresOn` or the next day. No interface or dependency injection framework is needed.

### 5.2. Passing Clock When the Component Is Responsible for Obtaining Current Date

When a service needs to determine "now" itself, `Clock` is a suitable dependency:

~~~java
Clock productionClock = Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
Clock testClock = Clock.fixed(
        Instant.parse("2026-12-31T17:00:00Z"),
        ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

`Clock` holds both the instant source and the time zone. Tests can set an exact point in time without waiting, changing the machine date, or using `Thread.sleep`. For date-based rules, which time zone to use must still come from the business specification.

### 5.3. Avoid Reading Time Multiple Times Within a Single Decision

If a method calls `LocalDate.now(clock)` in three different branches and runs right across midnight, the branches may use two different dates. When you want the entire decision to be consistent at one point in time, **read the timestamp once and pass that value to the steps that need it**.

However, for long-running operations that genuinely need the time across multiple stages, fixing a single timestamp may not be right. You must define the "decision timestamp" according to business semantics rather than applying a blanket trick to every feature.

## 6. Controlling Dependency Responses and Infrastructure Failures

A payment or shipping service may return success, decline, timeout, or invalid data. You cannot wait for a real system to accidentally produce every error in order to write stable unit tests.

A clear dependency boundary may look like:

~~~java
interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
~~~

In unit tests, we provide a simulated `PaymentGateway` implementation that returns a result or throws an exception for the chosen scenario. This lets us verify logic handling **declined payments**, **transient errors**, and **retry decisions** without making real transactions.

### 6.1. Distinguishing Common Types of Replacements

| Type | Role in Testing | Example |
| --- | --- | --- |
| **Stub** | Returns predefined values to set up a scenario. | API returns "out of stock". |
| **Fake** | Simplified implementation with working behavior. | Repository using an in-memory `Map`. |
| **Spy** | Records interactions for later inspection. | Records events sent to `AuditSink`. |
| **Mock** | Sets expectations on calls and arguments, often via a framework. | Verifies the payment gateway was called once. |

In practice, the naming boundaries between test double types can vary across teams and frameworks. What matters is that **the replacement reflects the part of the contract the test needs**, not merely making the test pass.

### 6.2. Do Not Simulate Away Important Behavior

A fake repository can store data in memory, but it does not automatically simulate:

- Constraints and isolation levels of a real database.
- Transactions, rollbacks, or deadlocks.
- Serialization/deserialization and data-type mapping.
- Timeouts, retries, or permissions of an external system.

Therefore, tests with fakes can verify logic that uses a repository; **integration tests** are still needed to verify real connectivity and guarantees owned by the database.

### 6.3. Do Not Create Interfaces for Every Operation

Passing `Math.max` through an interface just to mock it is redundant. For pure logic, using real values is usually simpler. An interface/port makes sense when there is **an external boundary, non-determinism, high cost, or independent change**.

The principle is to place **control points where variability needs to be tested**, not to add abstraction layers everywhere.

## 7. Observing Results: Beyond Checking Return Values

A method can cause side effects even if it returns `void`, or its primary outcome may be mutating external data. Observation points must match the contract.

### 7.1. Observing Return Values

For a fee-calculation function:

~~~java
long shippingFee(long subtotalCents) {
    return subtotalCents >= 500_000 ? 0 : 30_000;
}
~~~

A test can assert:

~~~java
assertEquals(0, shippingFee(500_000));
assertEquals(30_000, shippingFee(499_999));
~~~

Inputs are controllable and outputs are returned directly, so no logs or mocks are needed. The example assumes non-negative inputs and that the stated policy is valid.

### 7.2. Observing Exceptions and Failure Outcomes

If the specification requires negative amounts to be rejected, checking the exception type is part of the contract:

~~~java
assertThrows(IllegalArgumentException.class,
        () -> evaluator.evaluate(activeCoupon(), -1));
~~~

Do not catch every exception and return a default value if doing so hides from callers that the operation failed. Conversely, not every "invalid" business situation requires an exception; a result value carrying a rejection reason can be clearer. The choice must be based on the contract.

### 7.3. Observing Post-Operation State

With `OrderRepository`, saving an order should be verified by reading the data back through a public interface or querying the test environment's data store. Do not merely assert that "`save` was called" and conclude that the data was durably persisted: a method call does not guarantee a successful commit.

If an operation must preserve the invariant "a paid order cannot be canceled," the test should verify both the final state and the appropriate failure path.

### 7.4. Observing Events and Side Effects Through Clear Ports

When the requirement is "after accepting a coupon, emit an evaluation event," recording the data sent through `AuditSink` lets tests check **content, count, and relative timing**.

If the requirement is simply "return the right result," forcing tests to verify an exact sequence of private helper calls couples tests to internal structure. A single code reorganization can break tests even though user-facing behavior has not changed.

**Observe what the contract promises.** Implementation details should only be checked when they themselves are critical requirements, such as "do not send a payment command twice."

### 7.5. Observing Asynchrony

A `CompletableFuture<Result>` method should allow tests to observe **completion or failure** via a future, callback, or event with a clear contract. Having a test call `Thread.sleep(1000)` and hope the work is done is a signal of instability: slower CI machines or different thread scheduling can cause random test failures.

You can use `future.get(timeout, unit)` to bound wait time and distinguish timeouts from business outcomes, or synchronize on appropriate conditions/events. **Timeouts prevent infinite waiting**; they do not replace a mechanism for confirming the work completed properly.

## 8. Just Enough Observability to Diagnose Discrepancies

A test reporting `expected: ACCEPTED, actual: EXPIRED` is more helpful than a generic "test failed" message. Yet checking only the final outcome can still make it hard to tell why the system decided as it did.

You can add diagnostic signals such as:

- Business-meaningful rejection reason codes.
- Timestamp and time zone used during evaluation.
- Correlation ID linking the request and the event.
- Data source or policy version information where appropriate.
- Exceptions that preserve the root cause during error handling.

### 8.1. Distinguishing Observability for Testing vs. Operations

In **unit tests**, return values and fakes at communication ports are usually direct observation points. In **production**, logging, tracing, and metrics help operations identify where errors occur and how often, but they do not replace assertions verifying rules.

Diagnostic data must obey security requirements. Do not log passwords, access tokens, sensitive payment details, or full customer data just to make tests easier to observe.

### 8.2. Do Not Expose Private State Mutation Just for Tests

For example, adding `public void setInternalCounter(...)` to a service so tests can force state can break invariant boundaries. Better alternatives are:

- Establish state through permitted public behavior.
- Pass input data or dependencies via the constructor.
- Extract a pure rule with a clear interface.
- Use test fixtures or seed data at the appropriate persistence boundary.

The goal is to **expose meaningful control points in the design**, not to turn an object's entire internals into public API.

## 9. Test Oracles: Observability Does Not Mean Knowing the Right Result

A *test oracle* is how a test determines **which result must occur**. A system can be highly observable yet tests can still be wrong if expectations do not match the specification.

For instance, given the requirement "a coupon is valid on its expiration date," the assertion:

~~~java
assertEquals(Outcome.EXPIRED,
        evaluator.evaluate(coupon, amount).outcome());
~~~

would be a **wrong oracle** if `coupon.expiresOn()` equals the current date and all other conditions are met. The test may still run reliably; it is simply protecting buggy behavior.

To make oracles more trustworthy:

1. Translate requirements into concrete acceptance criteria.
2. Confirm rules at boundaries and abnormal cases.
3. Distinguish input errors from business rejections.
4. Use decision tables or input–output examples confirmed by stakeholders.
5. When a bug occurs, keep a regression test reflecting the **desired outcome**, rather than copying the buggy version's output.

Testing only provides evidence from the cases actually run. **Good input controllability** helps select necessary cases; **good observability** helps read outcomes; a **correct oracle** is what lets you conclude whether a case passed or failed.

## 10. A Test Matrix by Condition and Outcome

For the `CouponEvaluator` rule, we can draw up a table before writing tests:

| Case | Coupon State | Amount | Evaluation Date | Expected Outcome | Additional Observation |
| --- | --- | ---: | --- | --- | --- |
| 1 | Enabled, exists | Exactly minimum | Before expiry | `ACCEPTED` | One audit with chosen date. |
| 2 | Enabled, exists | Exactly minimum | Exact expiry date | `ACCEPTED` | One audit. |
| 3 | Enabled, exists | Exactly minimum | One day after expiry | `EXPIRED` | One audit. |
| 4 | Enabled, exists | One unit below threshold | Before expiry | `BELOW_MINIMUM` | One audit. |
| 5 | Disabled, exists | Meets threshold | Before expiry | `DISABLED` | One audit. |
| 6 | Missing (`null`) | Meets threshold | Before expiry | `MISSING` | One audit. |
| 7 | Enabled, exists | Negative | Before expiry | `IllegalArgumentException` | No audit. |

This table helps test authors separate **what can be proactively set up** from **what must be observed**. When requirements change, we also know which cases need review.

All scenarios above reflect only the assumed policy. If the organization does not want to record an audit for missing coupons, that is a contract change to confirm rather than a flaw in the testing mechanism.

## 11. Risks When Controllability and Observability Are Poor

### 11.1. Flaky Tests Caused by Time and Environment

A test running right around midnight can return different results. A real API may occasionally time out; shared data may be modified by another test.

**Improvement:** use a fixed clock, isolated data, explicit dependency setup, avoid arbitrary sleeps, and control resource lifecycles.

### 11.2. Outcomes Hidden Behind Logs or Implicit State

A function that only logs "done" may not reveal whether the operation succeeded or failed. A shared mutable field holding the previous request's state can make outcomes depend on execution scheduling.

**Improvement:** return meaningful results or errors, pass data per request, and provide ports to record important side effects.

### 11.3. Order-Dependent Tests

If test A creates a record for test B to use, running test B alone can fail. If a service uses mutable `static` state, one test can leak state into another.

**Improvement:** explicit setup/teardown, independent fixtures, per-case data, lifecycle-scoped resource cleanup, and avoiding reliance on leftover state.

### 11.4. Overly Tight Mocks Making Tests Brittle

A unit test asserting exact internal calls can fail during refactoring that splits or extracts helpers even when outcomes are unchanged. Such tests create maintenance overhead and discourage teams from improving code structure.

**Improvement:** prefer assertions on outcomes, state, events, and interactions that genuinely belong to the contract. Do not measure test quality solely by the number of mocks or `verify` calls.

### 11.5. Missing Concurrent Update Bugs

Two requests can both be accepted when both read inventory before either writes. Unit tests for the eligibility-check function can pass completely while the database invariant is still broken.

**Improvement:** test atomicity at the data layer and combine with reasoning about concurrency. An in-memory fake does not prove real database isolation.

## 12. Across Multiple Test Layers, Control and Observe at the Right Boundaries

| Test Layer | Typical Controls | What Can Be Observed | Limits to Remember |
| --- | --- | --- | --- |
| **Unit test** | Input values, `Clock`, stub/fake, local data. | Return values, exceptions, port events, object state. | Does not verify integration with real systems. |
| **Integration test** | Test database, simulated service, explicit transactions/fixtures. | Persisted data, API contracts, rollbacks, boundary messages. | Typically slower and affected by environment. |
| **Contract test** | Schema/contract-compliant responses or requests. | Whether both sides interact per agreed interface. | Does not guarantee all user flows. |
| **End-to-end test** | Production-like data and environment. | Responses across the full application and business outcomes. | Less control, harder to isolate root causes on failure. |
| **Operational / resilience test** | Scripted load, latency, network faults, or component failures. | Metrics, logs, traces, recovery time, data state. | Conclusions depend on test conditions and simulated risks. |

Higher layers do not automatically make everything "more correct." Higher layers provide evidence that real connected parts work together; lower layers verify many business cases faster and more accurately.

A good strategy places **many small, stable logic cases at the unit level**, combined with **key integration cases at boundaries** and **selected end-to-end flows with high business value**. Exact proportions must follow the system's risk and cost profile.

## 13. Testing Failures and Hard-to-Reproduce Cases

A hallmark of a testable system is not just running well on valid inputs, but being able to **proactively create abnormal situations** and observe how the system reacts.

A checklist of scenarios worth considering:

- API rejects requests or returns `5xx`.
- Request exceeds timeout.
- Repository throws an exception while saving.
- Events are delivered twice or arrive late.
- Data contains `null`, numeric overflow, or non-existent codes.
- Two operations race to update the same resource.
- Clock crosses a day, month, year, or time-zone boundary.
- Policy configuration changes between two reads.

For example, if the system retries an API call, tests need to control the response sequence "transient failure → success" while observing **call count** and **final outcome**. However, avoid testing retries by waiting in real time when scheduler/backoff can be substituted via a clear interface.

For distributed systems, it is sometimes impossible to control everything in a single unit test. Combine integration testing and controlled fault-injection techniques, and state conclusions strictly within the scope actually tested.

## 14. Trade-Offs When Increasing Testability

Designing for good testability also carries costs.

### 14.1. Passing Dependencies Clarifies Contracts but Increases Object Wiring

`Clock` and `AuditSink` add constructor parameters. The benefit is that time source and side effects become visible; the cost is that initialization sites must supply those dependencies.

Do not move them into hard-to-control global singletons just to reduce parameter counts. On the other hand, do not create 20 interfaces for 20 pure calculations either.

### 14.2. Rich Results Aid Debugging but Must Stay Stable

`Evaluation` carrying `Outcome` and the evaluation date helps tests and callers understand why. If a public result exposes lots of temporary implementation details, every refactor can become an API change. Expose **meaningful, contract-stable information**, not every local variable.

### 14.3. Creating Doubles Can Mask Differences from Real Systems

Fakes make tests fast, yet cannot automatically emulate real-environment transactions, timeouts, serialization, or authorization. Fakes also carry the maintenance cost of keeping them aligned with the contract.

Some components may be better suited to integration tests against real dependencies in an isolated environment; balance speed, reliability, and representativeness.

### 14.4. High Observability Must Not Leak Private Data

Traces, logs, and debug events can increase storage costs and expose sensitive information. Only record necessary data, use suitable correlation identifiers, and obey security contracts. Do not arbitrarily expose internal state just to accommodate a short-term testing shortcut.

## 15. Practical Scenario: Midnight Delivery Notification Bug

Suppose a team has a feature sending an "order overdue" notification if the current time exceeds the estimated delivery deadline. Some customers report notifications arriving early on a time-zone change day. Tests on developers' machines still pass.

**Signs of poor controllability:** code reads the default system time; tests cannot choose exact timestamps immediately before and after the date boundary.

**Signs of poor observability:** the email-sending method returns `void`; tests only look for a `"sent"` log line without confirming the right customer, right order, and right timestamp.

A well-grounded fix is:

1. Determine from business requirements whether "overdue" is compared by `Instant` or local date, and which time zone applies.
2. Put the time source into `Clock` or pass the target timestamp to the decision logic.
3. Return a decision with a reason, and separate the notification port so events can be recorded in unit tests.
4. Write tests **one second before** and **at the exact overdue boundary**; verify recipient, order, reason, and no duplicate sends when required by business rules.
5. Add integration tests at the queue/email boundary if needed to verify real delivery and retry mechanisms.

That way, the team does not have to wait for the bug to recur in production to reproduce it. Logic tests become stable; integration tests verify external dependencies within their own scope.

## 16. Self-Assessment Exercises

### Scenario A: Interest Calculation Function

An `calculateInterest` function accepts a balance but calls the configuration system itself to fetch the current interest rate. Tests want to check exact amounts when the rate changes.

**Question:** What hidden input needs control, what is the simplest organization, and how should results be observed?

**Hint:** The interest rate is an input directly affecting the calculation. You can pass the rate as a parameter to a pure function, keeping configuration reading at the caller layer. Tests check the resulting amount and rounding rules on boundary values. There is no need to mock the configuration system in every unit test of the calculation function.

### Scenario B: Order Save Command

A service calls `repository.save(order)` and returns `void`. A test uses a mock to assert `save` was called, yet in the real environment the transaction rolls back.

**Question:** What does the current test actually prove? Where should additional observation points be placed?

**Hint:** The test confirms the service asked the repository to save. It does not prove the commit succeeded. You need an integration test with an appropriate database, verifying persisted data and transaction error handling; the service's return value should reflect the success/failure contract if callers need to know.

### Scenario C: Background Task Sending Two Emails

A test invokes async processing, then calls `Thread.sleep(1000)` and checks for two log lines containing `"sent"`.

**Question:** Why is the test still error-prone, and how can it observe more accurately?

**Hint:** Completion time is non-deterministic; logs do not guarantee the right recipient or prevent duplicate sends. Wait on a bounded completion signal, use a fake recording the content/correlation ID of send commands, and verify the exact expected events. Integration with the real email provider is the responsibility of another test level.

## 17. Checklist When Designing or Reviewing Testable Code

- [ ] I can set up typical inputs, boundary cases, and invalid data.
- [ ] Sources of variability such as time, randomness, configuration, or external APIs are controlled at appropriate boundaries.
- [ ] Each test case has isolated data and state or a clear cleanup mechanism.
- [ ] Outcomes can be checked via return values, exceptions, post-operation state, or contracted events.
- [ ] Tests do not merely assert that a method was called if the real requirement is that data must be persisted or an operation completed.
- [ ] Fakes/stubs/mocks reflect enough of the contract under test, with integration tests covering important differences.
- [ ] Tests have requirement-based oracles, especially at thresholds, expiration dates, and error-handling precedence.
- [ ] I avoid relying on `Thread.sleep` or real time when completion can be observed via clear mechanisms.
- [ ] Refactoring internal details does not break scores of tests when public behavior is unchanged.
- [ ] Dependencies are injected because of real variability or boundaries, not merely to increase interface counts.
- [ ] The system provides sufficient diagnostic information without exposing unnecessary sensitive data.
- [ ] I can clearly state what has been verified at the unit level, what needs verification at the integration level, and what risks remain.

## 18. Conclusion

**Input controllability** enables proactively creating and reproducing the conditions to test. **Output observability** makes it possible to inspect the behavior being verified through clear contracts, rather than guessing from internal details or generic logs. Together with a **correct test oracle**, these two properties form the foundation for meaningful tests.

In **CODE_QUALITY_FUNDAMENTALS**, designing source code with appropriate control and observation points helps make code **reliable, understandable, and easy to change**. Start from business-meaningful inputs and outcomes, separate variable dependencies at necessary boundaries, use automated tests to protect critical behaviors, and continue verifying integration where real dependencies live. The goal is not to make every detail mockable, but so that **when a requirement changes or a bug appears, we can recreate the situation and know exactly which behavior needs fixing**.
