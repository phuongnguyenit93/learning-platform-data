# Clock failure — Testing clock failures

This lesson belongs to the **Failure Testing** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It focuses on scenarios where a time source is inaccurate, frozen, jumps, or is untrusted, causing the system to make wrong decisions about deadlines, permissions, pricing, and business execution counts.

A quote may be expired yet still accepted if a worker's clock runs behind. An idempotency record may be purged early when a clock jumps forward, allowing the same operation to execute a second time. An old approval decision may appear valid again when time jumps backward.

Clock failure testing must verify **business decisions and post-failure effects**, not merely confirm that timestamps changed.

After this lesson, you should be able to:

- Distinguish absolute time, calendar local time, and elapsed-time sources.
- Identify the authoritative time source for each business rule.
- Simulate forward jumps, backward jumps, frozen clocks, cross-node skew, and time-source read failures.
- Use Java `Clock` to write deterministic tests without sleeping or altering the development machine's clock.
- Verify system behavior when time trustworthiness cannot be confirmed.
- Protect invariants around expiration, state transitions, idempotency, and transactions.
- Identify what requires integration testing with databases, queues, and external systems.

## 1. How can clock failures cause business logic defects?

Consider a quote valid over the interval:

```text
validFrom = 10:00:00Z
expiresAt = 10:01:00Z

Contract:
  validFrom ≤ decision time < expiresAt
```

If the actual reference time is already 10:01:10Z while the worker reads 10:00:40Z, the comparison may evaluate as true against the input values yet violate the deadline meant to be enforced.

Several impact paths:

| Rule | Clock failure | Possible consequence |
|---|---|---|
| Quote must still be valid | Worker runs slow or is frozen | Accepting an expired price |
| Time-limited approval | Clock jumps backward | Stale decision gets reused |
| Promotion usable only within a window | Issuing node and consuming node skewed | Opening early or extending the promotion |
| Retry must create no new effect | Idempotency cleanup runs early | Losing track of already-executed operations |
| Lease must have only one valid holder | Nodes evaluate expiration inconsistently | Two workers both believe they hold processing rights |
| Timeout must end an attempt | Using wall clock that jumped backward to measure elapsed time | Waiting too long or retrying erroneously |
| Daily quota/limit | Wrong timezone or repeated day | Counting wrong period or re-granting quota |
| Audit must explain event sequence | Inconsistent timestamps across nodes | Hard to correlate actions with effects |

These consequences are hypotheses to test in a specific architecture. Not every clock skew automatically causes an impact; it also depends on the decision source, guards, durable state, and storage mechanisms.

## 2. Three time concepts that must be separated

### 2.1. Absolute time

Used to represent a point on a timeline, such as:

- When a quote expires.
- When an authorization begins and ends.
- When a job was claimed or a transaction was recorded.

In Java, `Instant` is typically used for absolute timestamps and `Duration` for lengths of time.

UTC is a consistent representation, but a timestamp recorded in UTC can still be wrong if the clock source is wrong. Switching timezones does not fix time accuracy.

### 2.2. Calendar local time

Used for rules such as:

```text
Quotas are calculated per business day in a specified timezone.
The request intake window closes at 17:00 per the operating unit's calendar.
```

This rule requires an explicit timezone and calendar policy. A `LocalDateTime` does not uniquely identify a single instant without the required timezone or offset.

Do not assume the application host machine's timezone is the business timezone.

### 2.3. Elapsed-time source

Used to measure how long an attempt has run or how much timeout budget remains within a process.

Java provides `System.nanoTime()` to measure elapsed time. This value is not an epoch timestamp; only differences between readings within the same JVM carry corresponding meaning. Do not persist that value as a shared deadline across nodes or reuse it after a restart. [Java System: nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()).

A design often needs both simultaneously:

```text
Instant / Clock:
  check absolute business deadlines

Elapsed-time source:
  bound wait duration of a local processing attempt
```

Using an elapsed-time source for timeouts does not by itself ensure the correctness of an absolute expiration deadline on a quote.

## 3. Lock down the time contract before injecting faults

### 3.1. Define boundaries clearly

For a half-open window:

```text
[validFrom, expiresAt)
```

Expectations:

| Timestamp | Outcome |
|---|---|
| Before validFrom | Not yet usable |
| Exactly validFrom | Usable if other guards pass |
| Immediately before expiresAt | Usable if other guards pass |
| Exactly expiresAt | Expired |
| After expiresAt | Expired |

The precision of "immediately before" must match the layer under test. A policy using `Instant` can evaluate nanoseconds; data persisted through a database keeping only milliseconds needs integration tests matching that actual precision.

### 3.2. Choose a meaningful decision point

A system may evaluate validity at:

- Command intake time.
- When the worker begins execution.
- When recording the durable decision.
- When creating an irreversible effect.

These choices are not equivalent when queues or long I/O exist. The contract must state clearly where the decision holds authority and which steps must re-check.

Reading one instant for one decision provides internal consistency. It does not freeze time throughout a transaction or guarantee an external source finishes before expiration.

If policy requires re-checking after a long wait step, tests must inject the time shift right between those two steps.

### 3.3. Choose the authoritative source

For each deadline, state explicitly:

```text
Who creates the deadline?
Who may use the deadline to decide?
Which time source is trusted?
What margin of error is acceptable?
What happens when time cannot be confirmed?
```

Do not treat a client-sent timestamp as the server's "now." Timestamps inside messages also need clear provenance: event emission time, receipt time, and execution time play different roles.

A database or centralized time service may be the decision source by design, yet they still require monitoring and testing. Moving every comparison into the database does not mean absolute time sources cannot be wrong.

## 4. Clock failure matrix

| Failure type | Simulation | What to verify |
|---|---|---|
| Fixed offset | One node fast/slow by an interval | Do nodes make decisions violating the contract |
| Forward jump | Time increases suddenly | Mass expirations, premature cleanup, retries, and effects |
| Backward jump | Time decreases suddenly | Reactivating old permissions, repeating quota periods |
| Drift | Gradually growing skew | Monitoring detection and degradation policy |
| Frozen clock | Instant stays unchanged as reference time advances | Deadlines are not kept alive indefinitely |
| Source read failure | Wrapped source throws an error | Checks are not skipped to proceed with sensitive business logic |
| Source no longer confirmed | Health signal degrades | Handled according to defined policy |
| Wrong timezone | Same instant, different day conversion | Absolute deadline unchanged; business period matches calendar |
| Precision loss | Timestamp truncated/rounded | Expiration boundaries do not shift outside contract |
| Cross-system skew | App, DB, worker, provider use different clocks | Do not rely on assuming sources always match |
| Restart/suspend | Lifecycle changes and elapsed source shifts | Local timestamps are not reused with wrong semantics |

You must separate failing to read a source from reading an inaccurate value. System clocks normally still return timestamps when time-sync services malfunction; do not assume the application will receive an exception to know time lost trustworthiness.

## 5. Decoupling time reads from business logic using Java Clock

Java `Clock` allows swapping the time source, and fixed or offset clocks support testing. However, `Clock` does not guarantee the returned value is the accurate current time; it is an abstraction for supplying time. [Java Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html).

Instead of having domain logic call global time in many places:

```java
Instant now = Instant.now();
```

inject `Clock` or pass an instant obtained from the appropriate source into the decision:

```java
Instant now = clock.instant();
```

Benefits:

- Tests control every step of time.
- No sleeping needed to cross deadlines.
- Can test the same data against multiple clock sources.
- Easy to spot places still using unintended time sources.

Injecting `Clock` does not replace state machine checks, object-level authorization, or persistence atomicity.

## 6. Controllable clock test double

The class below is for test environments, using Java 17 or newer. It supports setting time, jumping by a duration, and simulating an unreadable source.

Views created via `withZone` share the same source state, differing only in timezone interpretation. State uses `AtomicReference` so a single read obtains a consistent instant/availability pair.

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class ControlledClock extends Clock {
    private record Reading(Instant instant, boolean available) {}

    private final AtomicReference<Reading> reading;
    private final ZoneId zone;

    ControlledClock(Instant initial, ZoneId zone) {
        this(
                new AtomicReference<>(
                        new Reading(Objects.requireNonNull(initial), true)),
                zone);
    }

    private ControlledClock(
            AtomicReference<Reading> reading, ZoneId zone) {
        this.reading = Objects.requireNonNull(reading);
        this.zone = Objects.requireNonNull(zone);
    }

    void set(Instant instant) {
        reading.set(new Reading(Objects.requireNonNull(instant), true));
    }

    void jump(Duration amount) {
        Objects.requireNonNull(amount);
        reading.updateAndGet(current -> new Reading(
                current.instant().plus(amount),
                current.available()));
    }

    void makeUnavailable() {
        reading.updateAndGet(current ->
                new Reading(current.instant(), false));
    }

    @Override
    public Instant instant() {
        Reading current = reading.get();
        if (!current.available()) {
            throw new DateTimeException("Test clock is unavailable");
        }
        return current.instant();
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        Objects.requireNonNull(newZone);
        return zone.equals(newZone)
                ? this
                : new ControlledClock(reading, newZone);
    }
}
```

`set` in this fixture also restores availability. `jump` preserves the current availability state. That is the test double's contract, not a description of how a real operating system clock behaves.

A clock returning the same instant in a test simulates frozen time, but a fixed value alone is insufficient to detect failures in production. Two consecutive reads close together can be equal due to source resolution.

## 7. Example time gate for quotes

Suppose business requirements specify:

- A quote is usable only within `[validFrom, expiresAt)`.
- When the time source is marked untrusted, sensitive operations must not execute.
- When the source cannot be read, return a distinct outcome for the system to handle.
- The gate decides only on time; other guards are enforced at the corresponding domain layer.

```java
import java.time.Clock;
import java.time.DateTimeException;
import java.time.Instant;
import java.util.Objects;
import java.util.function.BooleanSupplier;

final class QuoteTimeGate {
    enum Decision {
        ALLOWED,
        NOT_YET_VALID,
        EXPIRED,
        TIME_UNTRUSTED,
        TIME_UNAVAILABLE
    }

    record Window(Instant validFrom, Instant expiresAt) {
        Window {
            Objects.requireNonNull(validFrom);
            Objects.requireNonNull(expiresAt);
            if (!validFrom.isBefore(expiresAt)) {
                throw new IllegalArgumentException(
                        "validFrom must be before expiresAt");
            }
        }
    }

    private final Clock clock;
    private final BooleanSupplier timeTrusted;

    QuoteTimeGate(Clock clock, BooleanSupplier timeTrusted) {
        this.clock = Objects.requireNonNull(clock);
        this.timeTrusted = Objects.requireNonNull(timeTrusted);
    }

    Decision evaluate(Window window) {
        Objects.requireNonNull(window);

        if (!timeTrusted.getAsBoolean()) {
            return Decision.TIME_UNTRUSTED;
        }

        final Instant now;
        try {
            now = clock.instant();
        } catch (DateTimeException failure) {
            return Decision.TIME_UNAVAILABLE;
        }

        if (now.isBefore(window.validFrom())) {
            return Decision.NOT_YET_VALID;
        }
        if (!now.isBefore(window.expiresAt())) {
            return Decision.EXPIRED;
        }
        return Decision.ALLOWED;
    }
}
```

The code separates time-source condition from expiration results. The system can map these outcomes to business errors, deferrals, or appropriate responses per contract.

`timeTrusted` is an input port for health signals in this example, not a clock-failure detection algorithm. In a real implementation, health data, freshness, and reading mechanisms must be designed clearly. The example also assumes the health adapter returns a boolean; failures retrieving health must be mapped per policy, not silently treated as trusted.

The gate does not persist used/expired history, check versions, or create transactions. Those guarantees must be added in the responsible layer.

## 8. Deterministic unit tests for boundaries, jumps, and failing sources

Place the example classes in the same package. Tests use JUnit Jupiter:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class QuoteTimeGateTest {
    private static final Instant START =
            Instant.parse("2030-01-01T10:00:00Z");

    private final ControlledClock clock =
            new ControlledClock(START, ZoneOffset.UTC);
    private final AtomicBoolean trusted = new AtomicBoolean(true);
    private final QuoteTimeGate gate =
            new QuoteTimeGate(clock, trusted::get);
    private final QuoteTimeGate.Window window =
            new QuoteTimeGate.Window(
                    START, START.plusSeconds(60));

    @Test
    void allowsExactlyAtTheStart() {
        clock.set(START);

        assertEquals(
                QuoteTimeGate.Decision.ALLOWED,
                gate.evaluate(window));
    }

    @Test
    void rejectsBeforeTheStart() {
        clock.set(START.minusNanos(1));

        assertEquals(
                QuoteTimeGate.Decision.NOT_YET_VALID,
                gate.evaluate(window));
    }

    @Test
    void allowsImmediatelyBeforeExpiry() {
        clock.set(window.expiresAt().minusNanos(1));

        assertEquals(
                QuoteTimeGate.Decision.ALLOWED,
                gate.evaluate(window));
    }

    @Test
    void expiresExactlyAtTheBoundary() {
        clock.set(window.expiresAt());

        assertEquals(
                QuoteTimeGate.Decision.EXPIRED,
                gate.evaluate(window));
    }

    @Test
    void forwardJumpCanMoveTheDecisionPastExpiry() {
        clock.jump(Duration.ofMinutes(5));

        assertEquals(
                QuoteTimeGate.Decision.EXPIRED,
                gate.evaluate(window));
    }

    @Test
    void anUnavailableSourceDoesNotAllowTheOperation() {
        clock.makeUnavailable();

        assertEquals(
                QuoteTimeGate.Decision.TIME_UNAVAILABLE,
                gate.evaluate(window));
    }

    @Test
    void anApparentlyValidTimestampDoesNotOverrideBadHealth() {
        clock.set(START.plusSeconds(120));
        clock.jump(Duration.ofSeconds(-100));
        trusted.set(false);

        assertEquals(
                QuoteTimeGate.Decision.TIME_UNTRUSTED,
                gate.evaluate(window));
    }

    @Test
    void aFrozenSourceIsRejectedWhenIndependentHealthIsLost() {
        clock.set(START.plusSeconds(10));
        assertEquals(
                QuoteTimeGate.Decision.ALLOWED,
                gate.evaluate(window));

        // Clock still holds the same instant; health comes from an independent mechanism.
        trusted.set(false);

        assertEquals(
                QuoteTimeGate.Decision.TIME_UNTRUSTED,
                gate.evaluate(window));
    }

    @Test
    void recoveryDoesNotExtendTheStoredDeadline() {
        trusted.set(false);
        assertEquals(
                QuoteTimeGate.Decision.TIME_UNTRUSTED,
                gate.evaluate(window));

        clock.set(window.expiresAt().plusSeconds(1));
        trusted.set(true);

        assertEquals(
                QuoteTimeGate.Decision.EXPIRED,
                gate.evaluate(window));
    }

    @Test
    void changingOnlyTheZoneDoesNotChangeAnInstantBasedDecision() {
        clock.set(START.plusSeconds(10));
        QuoteTimeGate anotherView = new QuoteTimeGate(
                clock.withZone(ZoneId.of("Asia/Ho_Chi_Minh")),
                trusted::get);

        assertEquals(
                gate.evaluate(window),
                anotherView.evaluate(window));
    }
}
```

### 8.1. What does this test suite prove?

It verifies the gate's policy given test-supplied time and health. It does not prove the real monitoring system detects frozen clocks or backward jumps.

The frozen-time test intentionally feeds an untrusted health signal. To test the detection mechanism, write dedicated tests for the monitor using a reference source or controllable elapsed-time source.

### 8.2. Never turn health into an always-true flag

If the production adapter always returns true, unit tests can still pass while real failures go unnoticed. Therefore, integration tests must verify the health-status propagation path and service behavior when that status changes.

### 8.3. Verify zero side effects at the service layer

At the application service layer, add assertions that `TIME_UNTRUSTED`, `TIME_UNAVAILABLE`, or contractually expired outcomes produce none of:

- Successful state transitions.
- Charges or payouts.
- Entitlement-grant records.
- Unauthorized success events.

Rejection audits may be recorded if that is by design. Do not equate an audit entry with a successful business side effect.

## 9. Frozen clocks and the reference-source problem

### 9.1. You cannot verify yourself using the same failing source

If both expiration logic and the health monitor query the same frozen wall clock, the system may see everything as normal.

An alternative checking basis is needed, such as:

- Comparing wall-clock progression against an elapsed-time source in the same process.
- Monitoring status and freshness of time-synchronization metadata.
- Cross-checking against an architecturally managed time source.
- Detecting inter-node skew per policy.

Comparing wall clock to elapsed time helps catch certain jumps or abnormal advance rates. It does not confirm absolute offset against UTC if both advance normally while the wall clock has a fixed offset.

### 9.2. Health also has an expiration

An old "clock healthy" result does not necessarily still apply. Health freshness must be checked using a mechanism that does not depend entirely on the suspected source.

Within the same process, an elapsed-time source can bound the age of health samples. Upon restart or node switch, rebuild context by design; do not reuse stale local tick values.

Do not set an arbitrarily tiny threshold and treat any equal consecutive reads as frozen. Thresholds must fit resolution, observation window, load, and environment characteristics.

### 9.3. Keep outcomes explicit when trustworthiness is insufficient

For operations requiring proof of non-expiration, the contract may require rejection or deferral when time is untrusted.

Read-only operations or deadline-independent tasks may have different policies. You do not need to turn every clock failure into a full application outage, yet you must avoid unconditional fallback paths for sensitive business flows.

Fallbacks such as using epoch 0, keeping the "last valid value" forever, or skipping guards must all be scrutinized because they can extend validity outside the contract.

## 10. Clock uncertainty and inconclusive regions

Suppose the architecture has a time estimate `t` and a grounded error bound `ε`:

```text
The decision point lies within [t - ε, t + ε]
```

For a valid window `[validFrom, expiresAt)`, the conservative condition guaranteeing the entire estimate interval is still valid is:

```text
t - ε ≥ validFrom
AND
t + ε < expiresAt
```

If the estimate interval crosses a boundary, the outcome may be "validity unconfirmed" per contract.

Example:

```text
t = 10:00:59.500Z
ε = 1 second
expiresAt = 10:01:00Z

Possible interval:
  10:00:58.500Z to 10:01:00.500Z
```

There are insufficient grounds to confirm the request is definitely unexpired. Arbitrarily adding a "one-second grace period" can allow post-expiration usage; that is a policy change, not merely a technical error correction.

The bound `ε` must come from a defined trust model, not a number guessed to make tests pass. An offset measured during a single sync does not prove an absolute error bound for all future instants.

Cases to test:

- Entire interval lies inside the valid window.
- Upper bound equals the exact expiration instant.
- Entire interval lies before or after the window.
- Uncertainty exceeds policy limit.
- No sufficiently fresh uncertainty sample exists.
- Time addition/subtraction near representation limits.

## 11. Local timeouts must be independent of wall clock

### 11.1. Avoid measuring elapsed time with absolute timestamps

A wait loop like:

```text
deadline = wallClockNow + timeout
loop while wallClockNow < deadline
```

can be prolonged or terminated early when the wall clock changes.

For a single-attempt budget within the same JVM, tick differences can be used:

```java
long started = System.nanoTime();
long timeoutNanos = timeout.toNanos();

boolean expired =
        System.nanoTime() - started >= timeoutNanos;
```

Java recommends comparing differences rather than computing `started + timeout` to avoid overflow issues in addition. Measurements and configurations must stay within appropriate representation bounds. [Java System: Measuring Elapsed Time](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()).

### 11.2. Inject a tick source for testing

```java
import java.time.Duration;
import java.util.Objects;
import java.util.function.LongSupplier;

final class ElapsedBudget {
    private final LongSupplier ticker;
    private final long started;
    private final long timeoutNanos;

    ElapsedBudget(Duration timeout, LongSupplier ticker) {
        Objects.requireNonNull(timeout);
        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be positive");
        }
        this.ticker = Objects.requireNonNull(ticker);
        this.timeoutNanos = timeout.toNanos();
        this.started = ticker.getAsLong();
    }

    boolean expired() {
        return ticker.getAsLong() - started >= timeoutNanos;
    }
}
```

A test without sleeping:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ElapsedBudgetTest {
    @Test
    void expiresAtTheConfiguredElapsedBoundary() {
        AtomicLong ticks = new AtomicLong(100L);
        ElapsedBudget budget =
                new ElapsedBudget(Duration.ofNanos(10), ticks::get);

        ticks.set(109L);
        assertFalse(budget.expired());

        ticks.set(110L);
        assertTrue(budget.expired());
    }
}
```

The tick source must satisfy elapsed-time semantics. This class does not verify whether the source advances properly and is not a durable deadline across restarts.

Behavior when the host or process is suspended must be verified on the actual platform if it affects timeout goals. Do not assume every time-measurement source accounts for suspend time the same way.

## 12. Backward jumps must not revive terminal states

A gate that only compares timestamps may return:

```text
10:01:01Z → EXPIRED
clock jumps back to 10:00:30Z → ALLOWED
```

That may be accurate for a pure function given new inputs, yet insufficient for a workflow with irreversible expiration states.

If the contract specifies that an ended quote or authorization does not reactivate automatically, protect it with durable state or an equivalent mechanism:

```text
ACTIVE → EXPIRED
ACTIVE → USED
ACTIVE → CANCELLED

EXPIRED / USED / CANCELLED
  never revert to ACTIVE just because timestamp moved backward
```

Test sequence:

```text
Create time-limited object
→ record expired or used per contract
→ jump time backward
→ attempt reuse
→ still blocked, no new side effect created
```

The gate example above does not implement this state machine. Real aggregates/services/repositories must be tested to verify atomicity when multiple nodes contend for usage.

Do not blindly apply `max(now, previousNow)` system-wide without design analysis. A value jumping far into the future can pin that watermark and cause prolonged denials. Any watermark mechanism, if used, requires its own scope, trust source, persistence, concurrency handling, and recovery policy.

## 13. Clock failure with queues, idempotency, and leases

### 13.1. Jobs arriving past deadline

Test sequence:

```text
API accepts command while quote is valid
→ job waits in queue
→ worker reads skewed clock or picks up job after deadline
→ execution decision
```

Expected behavior depends on the established authoritative decision point. If the requirement is validity at execution time, verify the worker does not blindly trust the intake timestamp.

If the message is an event of an already-committed decision, process it per the event contract; do not drop a valid historical event solely because it was delivered late.

### 13.2. Premature idempotency cleanup

Scenario:

```text
Operation K completed effect successfully
→ cleanup clock jumps forward
→ deduplication record deleted early
→ same operation redelivered
```

Verify the effect is not recreated. A durable business constraint on the object may be a necessary defense alongside key TTLs.

Conversely, a backward clock jump can retain deduplication data longer than expected, impacting resources or key reuse per contract. Do not test only one direction.

### 13.3. Expired lease while old worker keeps running

If worker A believes the lease is valid while worker B believes it expired, both may execute concurrently.

Tests must not read only lease state. Observe where data is written or final effects are created:

- Is the stale worker rejected once it lost processing ownership?
- Is versioning/fencing or an equivalent check enforced at the destination?
- Do external effects have appropriate idempotency or business bounds?

Attaching a fencing token to a request without the writer enforcing it provides no guarantee.

## 14. Clock skew across app, database, and provider

Set up at least two controllable clock sources:

```text
Clock A: request-receiving node
Clock B: executing node
Clock C: decision source or reference data in test
```

Test combinations:

| Receiving node | Executing node | Goal |
|---|---|---|
| Normal | Slow | Do not use past expiration per decision source |
| Fast | Normal | Do not produce wrong deadlines or extended validity |
| Slow | Fast | Do not reject against contract without clear status |
| Frozen | Normal advance | Detect source losing freshness |
| Same wrong offset | Same wrong offset | Do not confuse node agreement with absolute time accuracy |

If the database is the deadline comparison source, verify data types, precision, and semantics of the time functions in the product used. Fixed transaction time versus per-statement time can carry different semantics depending on the DBMS.

Providers may enforce timeouts or transaction expirations using their own sources. Tests must distinguish application deadlines, request timeouts, and actual transaction outcomes. An HTTP timeout does not prove the provider did not execute the effect.

Not every discrepancy can be fixed by endlessly increasing tolerance. Tolerance alters the behavior window and requires an explicit policy.

## 15. Timezones, DST, and precision

### 15.1. Same instant must not alter absolute expiration

Changing display from UTC to another timezone must not extend an absolute quote's validity.

Test the same `Instant` under multiple `ZoneId` values to catch logic accidentally relying on machine default date/time.

### 15.2. Calendar rules must handle gaps and overlaps

In timezones observing DST, a local hour may not exist or may occur twice. Java `ZonedDateTime` defines rules for gaps and overlaps, yet library defaults do not replace business decisions on applying quotas or schedules. [Java ZonedDateTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZonedDateTime.html).

For daily quotas, define:

- Which timezone defines the day.
- Period start/end boundaries.
- How calendar transitions are handled.
- How periods are identified via durable data.
- Whether backward clock jumps may reopen an old period.

Do not assume a calendar day is always a 24-hour `Duration` in every timezone.

### 15.3. Round-trip through storage and serialization

Test:

```text
Create expiresAt
→ serialize
→ persist to database
→ read back on another node
→ compare at exact boundary
```

Check for dropped offsets, seconds/milliseconds confusion in epoch fields, truncated timestamps, and local times interpreted with another timezone.

These are integration defects in time semantics even while hardware clocks operate normally.

## 16. Complete failure test scenario

A practical procedure:

1. **Choose invariant:** e.g., an expired quote creates no new transaction.
2. **Lock source and decision point:** at intake, processing, or persistence per contract.
3. **Build fixture:** valid actor, tenant, state, amount, version, and deadline.
4. **Run control:** trusted time, inside window, operation succeeds exactly once.
5. **Inject one fault type:** backward jump, forward jump, freeze, or unreadable source.
6. **Execute operation:** keep other guards valid to isolate the time issue.
7. **Observe effects:** persisted data, success events, ledger/provider if in scope.
8. **Recover source:** verify restoration behavior without extending deadlines or reviving states.
9. **Reconcile:** every operation has an outcome, no lost audit trail or duplicate effects.
10. **Keep regression case:** record traces and exact timestamps.

Use injectable test clocks first. If testing system-clock changes is necessary, run in an isolated planned environment and measure all affected components. Machine-wide clock shifts can impact databases, brokers, authentication, and observability tools, making root causes hard to distinguish.

### 16.1. Integration case: single-use quote under fluctuating clock

This case connects time decisions with object-level authorization, pricing, and transactions. Use the real application service with real repositories in a test environment; the pure gate in section 7 is only one component of the processing path.

Fixed fixture:

```text
Quote Q:
  tenant = T, buyer = U, amount = 100000 VND
  state = ACTIVE, version = 7
  validFrom = 2030-01-01T10:00:00Z
  expiresAt = 2030-01-01T10:01:00Z

Approval A:
  state = APPROVED
  bound to Q, T, U, version 7, and amount 100000 VND

Command:
  actor = U, tenant = T, quoteId = Q, idempotencyKey = K
```

Lock the contract for this lab: the validity window is evaluated when the service decides to consume the quote, after fetching required data. Consuming the quote, consuming the approval, creating the order, and saving the result for K must be consistent within the transaction by design. If using an outbox, the record requesting success-event emission belongs to the same transaction. Guard evaluation time and physical commit time must be distinguished; this case does not require the provider to finish before `expiresAt`.

To reproduce the exact fault position, place a test-controlled barrier right before the decision step. Wait for the service to reach the barrier, mutate clock or health, then release it. Do not use sleep to guess that the service has finished reading the quote.

Each row below uses a fresh fixture, unless noted as continuing after a success. Reference clock and health are controlled by the test independently of the faulted clock.

| Test sequence | Expected outcome per contract |
|---|---|
| Trusted source, decision at `10:00:30Z` | Creates one order of 100000 VND; Q is used and A is consumed exactly once |
| Read Q at `10:00:59Z`, pause at barrier, jump to `10:01:00Z` | Reject as expired; do not reuse check result from before barrier |
| Worker clock frozen at `10:00:30Z`, reference passes expiry and monitor signals untrusted | Defer or reject per policy; create no order |
| At barrier, clock source becomes unreadable | Outcome time unavailable; consume neither Q nor A |
| Same valid instant but actor or tenant mismatches fixture | Reject per object authorization; good clock does not replace permission checks |
| Client sends price 1 VND or alters quote version while keeping old A | Do not create wrong-price order or use approval no longer bound to approved data |
| After K succeeds and commits, retry K once expired | Return stored result for same command per idempotency contract; create no new order |
| After success, jump clock backward before expiry then use Q with a different key | Used state still blocks second consumption |

For cases rejected before a successful decision, read back storage to confirm Q remains `ACTIVE`, A remains `APPROVED`, no order exists, and no success outbox record exists. Rejection audits or attempt-tracking records may exist by design. For the success case and retries, total orders for Q must equal one, consumptions of A equal one, and success-event intents equal one. If the broker redelivers events multiple times, also check final effects at consumers; do not infer message delivery counts from outbox row counts.

The post-expiry retry case applies only when K is bound to a durable success result with identical command content. In-progress keys, uncertain outcomes, or keys reused with different payloads need separate branches; never assume they all represent prior success.

## 17. Pass/fail criteria and evidence

### 17.1. Business correctness

- Client time is never used to grant extra validity.
- Sensitive operations do not run when time conditions are unconfirmed per policy.
- Start and end boundaries are strictly enforced.
- Terminal states do not revert merely because a clock jumps backward.
- Cleanup and retries create no duplicate effects.
- Guards on permissions, objects, versions, and limits still apply.
- Clock recovery does not silently alter stored deadlines.

### 17.2. Degradation behavior

- Distinguish expired, not yet valid, unreadable source, and untrusted source.
- Explicit deferral or rejection states exist per contract.
- Do not infinitely retry a clock error that fast retries cannot fix.
- Do not treat every exception as a valid business decision.
- Sufficient observability signals exist for investigation.

### 17.3. Evidence to retain

```text
Fault type and injection timeline
Each node's clock and reference source in the test
Health/uncertainty along with freshness
Deadline, timezone, precision, and data version
Decision timestamp per selected source
Expected/actual outcomes
Operation ID and durable effects
Recovery timestamp and post-recovery results
Scope limits: unit, fake, database, queue, or provider sandbox
```

Do not rely solely on timestamps from a failing node to prove total ordering of events. Combine correlation IDs, sequence numbers, versions, or an appropriate reference time source.

## 18. Common pitfalls

| Pitfall | Consequence | How to improve |
|---|---|---|
| Injecting Clock and thinking clock failure is solved | Only added a swap point, no trust policy | Test health, skew, and effects |
| Tests relying only on sleep | Slow, non-deterministic, hard to hit boundaries | Control clocks and elapsed sources |
| Both monitor and business logic use the same frozen source | Fails to detect time not advancing | Have an appropriate independent check basis |
| Treating UTC as an accuracy guarantee | Timestamps can still be skewed | Separate timezone from source quality |
| Using nanoTime as a shared deadline | Values lack a common origin across JVMs | Use each source with proper semantics |
| Using wall clock for elapsed budgets | Wrong timeouts when clocks jump | Use an appropriate elapsed-time source |
| Ignoring all clock read errors | Opens paths for ineligible business actions | Explicit degraded outcomes |
| Adding grace periods to make tests pass | Extends authority outside contract | Define uncertainty and boundary policies |
| Testing only timestamps, not side effects | Orders or payments may still be written wrongly | Reconcile data and effects |
| Backward clock jump reactivates expired objects | Reuses stale permissions or prices | Proper state machines/durable constraints |
| Idempotency TTL as the sole defense | Early cleanup opens duplicate processing | Keep object invariants and check lifecycles |
| Assuming transactions synchronize all clocks | Does not protect external-source time | Lock decision points and integration test |

## 19. Practice exercises

### Exercise 1: Validity boundaries

Use the `[validFrom, expiresAt)` window and write cases for exactly at start, before start, immediately before expiry, at expiry, and after expiry.

Add a storage/readback round-trip at millisecond precision and explain differences from nanosecond unit tests.

### Exercise 2: Frozen clock

Hold the wall clock constant while advancing the elapsed source in a test. Design expectations for the monitor after a defined observation interval.

Explain why a monitor reading only the same wall clock cannot confirm freshness.

### Exercise 3: Backward jump after terminal state

Create an object that is expired or used per contract. Jump the clock backward before expiry and attempt to re-execute.

Verify durable state and effect counts instead of only calling the pure gate again.

### Exercise 4: Idempotency cleanup

An operation completes, then the cleanup process's clock jumps forward. Describe how to verify retries create no second effect.

Distinguish retaining keys within a window from business constraints on the object itself.

### Exercise 5: Two skewed nodes

The receiving node and worker have different clocks. Lock down the authoritative source, simulate skew in both directions, and define expected outcomes.

If time cannot be confirmed within error bounds, specify degraded behavior instead of loosely extending deadlines.

## 20. Self-check criteria

- Every time rule has a clear source and decision point.
- Distinguished wall clock, local calendar, and elapsed time.
- Included boundary tests plus forward jump, backward jump, freeze, and unreadable tests.
- Health is not assumed valid merely because the clock returns an Instant.
- Degradation patterns are tested against real business effects at the proper layer.
- Recovery neither revives states nor extends deadlines outside contract.
- Queues, cleanup, retries, and restarts are evaluated where impactful.
- Expectations do not rely entirely on the same time source being faulted.
- Evidence links operation, data, time source, and effect.
- Guarantees not proven by unit tests have corresponding integration tests.

Clock failure testing tests time conditions as part of the business contract. The desired outcome is that the system decides accurately when sources remain trustworthy, handles unconfirmable cases explicitly, and upholds invariants on permissions, state, money, and execution counts.
