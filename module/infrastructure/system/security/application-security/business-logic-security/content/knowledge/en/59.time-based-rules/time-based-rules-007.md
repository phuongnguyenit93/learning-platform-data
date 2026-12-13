# Time rule testing: Testing time-dependent business rules

## 1. What must time-rule testing prove?

Testing time rules does not stop at verifying `now < expiresAt`. The goal is to prove the system enforces the right permissions and states at the specified point in time, even under retries, lock contention, late-arriving messages, or anomalous clocks.

Consider a customer holding two items for five minutes. Questions tests must answer include:

- At the exact expiration time, does the API reject confirmation?
- If the worker has not reclaimed the hold yet, can the customer exploit the `HELD` state to confirm late?
- If a request arrives before the deadline but waits on a lock until after the deadline, which timestamp does the system evaluate against?
- If confirmation races with reclamation, can capacity be both committed and released back?
- If the customer alters timestamps, timezones, or resends an old request, do they gain extra time?
- If the first attempt succeeded but the response was lost, does a retry after the deadline receive the exact prior outcome?

Test outputs must cover **decisions and business side effects**: final state, resource counters, benefit grant counts, idempotency records, and events. A matching HTTP status code alone is insufficient to prove data correctness.

Within business-logic security, time is always evaluated alongside business invariants, state machines, object-level authorization, and transaction boundaries.

## 2. Write the test contract before choosing tools

A stable test suite starts from a verifiable specification, not from `sleep`.

Suppose the reservation business has the contract:

| Item | Illustrative rule |
| --- | --- |
| Decision time source | Authoritative source where the data update occurs |
| Time acquisition point | After acquiring all necessary locks |
| Confirming a hold | Only when `state == HELD` and `decision_at < expires_at` |
| Exact expiration instant | Confirmation is not allowed |
| Renewal | Must still be valid, authorized, and within the cap |
| Expired hold | Must not be revived by confirmation or renewal |
| Retry of success | Returns committed result if intent matches |
| Reclamation | Only one state transition releases capacity |
| Client input | Must not dictate “now” or alter deadlines directly |
| External side effects | Executed via mechanisms tolerant of duplicate delivery |

If the rule is a promotional campaign, a window may be used:

~~~text
starts_at <= decision_at < ends_at
~~~

If the protection rule requires **admission before the deadline**, the contract must specify where admission is recorded, how the timestamp is protected, how late processing is bounded, and how quota is held. Do not use a test suite written for a “post-lock decision” contract to evaluate a different contract.

It must also be stated whether a decision accepted before the deadline may commit after the deadline. In the transaction examples in this lesson, the decision timestamp is read after locking, locks are held until commit, and a decision valid before the deadline may commit after the deadline. If the business requires a different milestone, test criteria must change accordingly.

### Invariants maintained throughout

For a resource pool in a model without post-confirmation refunds:

~~~text
held_units >= 0
committed_units >= 0
held_units + committed_units <= capacity

held_units = sum of units of allocations with state HELD
committed_units = sum of units of allocations with state CONFIRMED
~~~

Here `held_units` includes overdue holds that have not yet been reclaimed by a transaction. Confirmation permission has expired, while resource accounting only changes when reclamation commits.

Other invariants:

1. An `EXPIRED` allocation never returns to `HELD` or `CONFIRMED`.
2. One allocation releases its capacity at most once.
3. A once-per-limit benefit has at most one valid grant.
4. Client-modified timestamps never alter authoritative decisions.
5. Retries never allocate additional capacity, extend deadlines, or consume extra entitlements.
6. Users lacking object-level permission cannot change state even when time is valid.

## 3. Build expected outcomes independently of the implementation

Expected test outcomes must derive from the contract. If a test calls the very function under test to compute `expected`, the test merely mirrors the implementation.

Example window `[09:00, 10:00)`:

| Decision timestamp | Expected outcome |
| --- | --- |
| 08:59:59.999 | Rejected because not yet started |
| 09:00:00.000 | Accepted subject to remaining conditions |
| 09:30:00.000 | Accepted subject to remaining conditions |
| 09:59:59.999 | Accepted subject to remaining conditions |
| 10:00:00.000 | Rejected because already ended |
| 10:00:00.001 | Rejected because already ended |

This table assumes millisecond test precision. When testing storage with a different precision, choose a step matching the actual contract.

Invalid inputs should also be added:

- Start time equal to end time.
- End time before start time.
- Missing timezone on a field required to be an absolute instant.
- Negative duration or duration too large relative to policy.
- Renewal deadline exceeding lifecycle cap.
- Date/time value unparseable under supported formats.

Distinguish data-validation errors from business-expiration errors. Tests should not merely assert “any error occurred”, because a parse error does not prove the system blocked post-deadline confirmation.

## 4. Choose the appropriate test layer

| Layer | What it must prove | What this layer does not yet prove |
| --- | --- | --- |
| Policy unit tests | Boundary operators, windows, renewal caps, period calculations | Database locking and atomicity |
| Service tests with controllable clock | Reading time at right point, using one timestamp, checking permissions and state | Real behavior of time adapters and database engine |
| Integration tests | Temporal types, storage precision, transactions, uniqueness constraints | Full HTTP, gateway, and consumer paths |
| Concurrency contention tests | Final outcomes across confirm, renew, and reclaim interleavings | Every possible execution schedule |
| API or end-to-end tests | Clients cannot spoof time or bypass flows | Every internal bug if data is not inspected |
| Recovery and fault tests | Worker restarts, duplicate events, anomalous clocks | Absolute reliability of real-world clocks |

Do not force every test case through the entire system. Pure time comparisons should have fast, exact tests; data contention requires real transactions; trust boundaries must traverse real entry paths.

### Separate clock types

- **Calendar time clock:** used for end times, business dates, and audits.
- **Elapsed-time clock:** used to measure internal timeouts or durations.
- **Task scheduler:** determines when callbacks or timers fire.

Changing the business clock does not necessarily trigger a scheduler. Advancing a virtual scheduler does not necessarily advance database time. Test suites must control the right component and test adapters separately.

Do not use absolute values of `System.nanoTime()` as persisted deadlines or compare them across JVMs. It serves elapsed-time measurement within the same JVM.

## 5. Boundary unit tests with Java Time and JUnit

Example of a pure policy:

~~~java
import java.time.Instant;
import java.util.Objects;

public record TimeWindow(Instant startsAt, Instant endsAt) {
    public TimeWindow {
        Objects.requireNonNull(startsAt);
        Objects.requireNonNull(endsAt);
        if (!startsAt.isBefore(endsAt)) {
            throw new IllegalArgumentException("Invalid time window");
        }
    }

    public boolean allows(Instant decisionAt) {
        Objects.requireNonNull(decisionAt);
        return !decisionAt.isBefore(startsAt)
            && decisionAt.isBefore(endsAt);
    }
}
~~~

Example parameterized test in JUnit style:

~~~java
import java.time.Instant;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class TimeWindowTest {
    private final TimeWindow window = new TimeWindow(
        Instant.parse("2026-11-22T09:00:00Z"),
        Instant.parse("2026-11-22T10:00:00Z")
    );

    @ParameterizedTest
    @CsvSource({
        "2026-11-22T08:59:59.999Z, false",
        "2026-11-22T09:00:00.000Z, true",
        "2026-11-22T09:30:00.000Z, true",
        "2026-11-22T09:59:59.999Z, true",
        "2026-11-22T10:00:00.000Z, false",
        "2026-11-22T10:00:00.001Z, false"
    })
    void checksBusinessBoundary(String value, boolean expected) {
        assertEquals(expected, window.allows(Instant.parse(value)));
    }
}
~~~

The snippet requires a Java version supporting records and appropriate JUnit dependencies when added to a project.

The exact-deadline case is especially important. If `decisionAt.isBefore(endsAt)` is changed to `!decisionAt.isAfter(endsAt)`, the test at `10:00:00.000Z` must fail.

Similarly, testing the exact start time must catch accidentally switching the start condition from inclusive to exclusive.

## 6. Controlling time without modifying the OS clock

For services choosing the application clock as the authoritative source, `Clock` can be injected into the constructor:

~~~java
public final class EligibilityService {
    private final Clock clock;

    public EligibilityService(Clock clock) {
        this.clock = clock;
    }

    public boolean isEligible(TimeWindow window) {
        Instant decisionAt = clock.instant();
        return window.allows(decisionAt);
    }
}
~~~

A test right at the deadline uses:

~~~java
Clock fixed = Clock.fixed(
    Instant.parse("2026-11-22T10:00:00Z"),
    ZoneOffset.UTC
);

EligibilityService service = new EligibilityService(fixed);
assertFalse(service.isEligible(window));
~~~

These illustrative snippets require the corresponding Java Time and assertion imports. There is no need to wait for real wall-clock dates and times.

If multi-step time progression is needed, a mutable clock can be used in test support code:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class MutableTestClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public MutableTestClock(Instant initial, ZoneId zone) {
        this(
            new AtomicReference<>(Objects.requireNonNull(initial)),
            Objects.requireNonNull(zone)
        );
    }

    private MutableTestClock(
        AtomicReference<Instant> current,
        ZoneId zone
    ) {
        this.current = current;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableTestClock(
            current, Objects.requireNonNull(newZone)
        );
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void advance(Duration delta) {
        current.updateAndGet(t -> t.plus(delta));
    }

    public void set(Instant value) {
        current.set(Objects.requireNonNull(value));
    }
}
~~~

`withZone` shares the same current instant, because changing display timezone must not create an independent timeline.

This clock allows simulating forward and backward time movement. It is safe at the value read/write level, but does not coordinate thread ordering in tests. Concurrency tests still need latches or barriers.

Each test should have its own clock. Never mutate a global singleton while other tests run in parallel.

If production chooses database time, replacing the application `Clock` cannot verify that source. You must test the database adapter separately and ensure the service reads from the right source inside the transaction.

Never add headers or public endpoints allowing clients to swap the clock for testing purposes.

## 7. Testing state progression over time

Use an explicit timeline rather than arbitrary waits:

~~~text
T0:
  create hold for 2 units
  state = HELD
  expires_at = T0 + 5 minutes
  held_units increases by 2

T0 + 4 minutes 59.999 seconds:
  confirmation allowed if permissions and other conditions pass

T0 + 5 minutes:
  new confirmation or renewal rejected
~~~

Each branch should start from its own fixture. If a test already confirmed successfully before the deadline and then calls again at the deadline, that is a retry test on `CONFIRMED`, no longer a test of confirming an expired `HELD` allocation.

### Two reclamation models to distinguish

An API may only reject overdue holds and leave reclamation for a worker later, or it may reclaim inside the transaction itself. The test suite must select the application's contract explicitly.

In the illustrative scenario below, the API self-reclaims upon encountering an overdue hold:

~~~text
Given:
  pool.capacity = 10
  pool.held_units = 2
  pool.committed_units = 0
  allocation.state = HELD
  allocation.units = 2
  allocation.expires_at = T

When:
  clock = T
  rightful owner calls confirm

Then:
  business outcome = ALLOCATION_EXPIRED
  allocation.state = EXPIRED
  pool.held_units = 0
  pool.committed_units = 0
  exactly one reclamation event written to outbox
  no successful confirmation receipt
~~~

This test must read data after the transaction ends. If the service writes reclamation and then throws an exception causing rollback, the error code might match while state and counter assertions will fail.

If the contract chooses delayed reclamation by a worker, expected must assert no increase in `committed_units`, `held_units` not yet released at the API, and release happening exactly once when the worker runs. Do not write assertions that permissively accept both outcomes, as that hides an unspecified contract.

### Mandatory sequences

- Create → expire → confirm: rejected, no revival.
- Create → valid renewal → past old deadline but before new deadline → confirm: evaluated against the new deadline.
- Create → expire → renew: rejected.
- Create → cancel → receive stale expiration message: do not release capacity a second time.
- Create → confirm → time passes old deadline: do not automatically cancel the completed commitment.
- Create → renew up to cap → retry or renew further: do not exceed total lifetime.
- Create → expire → clock steps backward: terminal state stays closed.

For a contract using one timestamp per decision, a test double returning different values across successive reads can catch checking with one timestamp while writing audit with another. The primary assertion should still be that both condition and audit use the chosen `decision_at`, rather than merely counting calls to a function.

## 8. Testing real time sources and storage

### 8.1. Do not equate mocks with integration proof

A mocked `TimeSource` returning a valid timestamp helps verify policy. It does not prove the production implementation:

- Uses the right transaction connection.
- Reads time after acquiring all locks.
- Does not read from a replica or another host outside contract.
- Does not use a function with different time semantics.
- Stores and reads back deadlines without timezone or precision loss.

Adapter tests executing real queries and checking how they participate in transactions are required. If an adapter opens a new connection, the result may not bind to the check-and-update boundary required by design.

### 8.2. Testing long-running transactions

In PostgreSQL, `CURRENT_TIMESTAMP`, `now()`, and `transaction_timestamp()` reflect transaction start time; `clock_timestamp()` reflects time at invocation.

Under a post-lock evaluation contract, a regression test must catch accidentally replacing the live time-reading function with transaction start time.

This can be split into two layers:

1. **Coordinated service test:** hold a lock, make a request wait, control the test time source, and prove time is fetched after the lock is ready.
2. **Real adapter test:** verify the actual time function and connection in the database engine being used.

For a high-risk end-to-end test that must cross a real deadline:

~~~text
T1 holds required lock.
T2 starts before expires_at and actually blocks on the lock.
Test observes time from the authoritative source until deadline is reached.
T1 releases lock.
T2 acquires lock, reads time, and decides.
Expected: does not confirm an expired HELD allocation.
~~~

Verify T2 actually blocked on the lock using database observability or an appropriate test hook. Do not just spawn a thread and assume it reached the locking statement.

Waiting across a real deadline must have a finite timeout, use an appropriate elapsed-time source, and apply only to the small number of necessary integration tests. This is waiting on an observable condition, unlike `sleep(5000)` and hoping it is long enough. Most boundary tests should still use controllable time.

### 8.3. Temporal data round-trip

Tests should write and read back:

- UTC instants.
- Inputs with different offsets representing the same instant.
- Values with fractional parts near storage precision.
- Deadlines near a new day in the business timezone.
- Invalid inputs per the API contract.

For example, `2026-11-22T10:00:00+07:00` and `2026-11-22T03:00:00Z` represent the same instant. If the API supports both forms, after normalization they must produce the same decision.

Compare instants after normalization rather than demanding identical string formatting. However, do not drop fractional parts in assertions if policy requires preserving that precision.

After readback, re-run boundary checks using the actually persisted deadline. A deadline rounded on write can make in-memory object tests pass while production data behaves differently.

## 9. Testing contention among confirm, reclaim, and renew

Spawning many threads simultaneously and looping hundreds of times provides only partial evidence. Deliberate interleavings should be constructed.

In the illustrative model, all write paths lock pool first, allocation second. Test fixtures, workers, and APIs must also adhere to this order.

### 9.1. Confirmation wins

~~~text
A: locks pool and allocation
A: reads decision_at before expires_at
A: decides to confirm, pauses at test barrier before commit

B: attempts reclamation, must wait for lock

Time passes expires_at
A: commits
B: acquires lock, re-reads state = CONFIRMED, does not reclaim
~~~

Expected for a one-unit pool:

~~~text
allocation.state = CONFIRMED
held_units = 0
committed_units = 1
resource reclamation count = 0
~~~

Under the chosen contract, A committing after the deadline does not invalidate the pre-deadline decision. Tests must avoid unintentionally imposing a different time contract.

### 9.2. Reclamation wins

~~~text
A: after deadline, locks and transitions HELD -> EXPIRED
B: attempts confirmation, waits for lock
A: releases held_units and commits
B: re-reads EXPIRED, rejects
~~~

Expected:

~~~text
allocation.state = EXPIRED
held_units = 0
committed_units = 0
resource reclamation count = 1
successful confirmation receipt count = 0
~~~

### 9.3. Two workers reclaim the same allocation

Have two workers discover the same candidate. Only one worker may transition `HELD -> EXPIRED`; the other worker reads the terminal state or updates zero rows.

Assert:

- Counters decrement only once.
- No negative values or available capacity exceeding pool capacity.
- Only one reclamation business event is produced for that transition.
- Retrying the same event at the consumer produces no additional side effects.

If the outbox has redelivery mechanics, delivery count may exceed one. Do not confuse delivery count with business event count or effective side-effect count.

### 9.4. Renewal beats a stale schedule

~~~text
A: discovers candidate under old deadline but has not locked to reclaim yet
B: validly renews, updates expires_at and generation, commits
A: acquires lock, re-reads current deadline
A: does not reclaim an allocation that is still valid
~~~

If reclamation wins first, renewal must fail against the `EXPIRED` state. Never allow it to update the deadline and resurrect the hold.

### Coordinating tests safely

You can use `CountDownLatch`, `CyclicBarrier`, or test-scoped hooks. Always:

- Run with independent connections/transactions.
- Set timeouts on waits.
- Ensure barriers are released and worker threads terminate when tests fail.
- Collect exceptions from background threads so the main test does not miss errors.
- Inspect data after transactions have finished.

If a test hits a deadlock, distinguish a deadlock caused by production lock design from a deadlock caused by a test barrier holding one side while waiting for an impossible event.

## 10. Schedulers, duplicate messages, and late events

### 10.1. Early-waking timer

Deliver a reclamation message before `expires_at`. The consumer must re-check time and not reclaim prematurely.

Then advance the clock to the deadline and trigger reprocessing or run the reconciliation scanner. The test must prove the resource is eventually reclaimed, not just that the early handling was a no-op.

If a consumer drops an early message with no new schedule and no scanner, the hold may linger indefinitely.

### 10.2. Message from an old generation

~~~text
Initially:
  generation = 7
  expires_at = T1

After renewal:
  generation = 8
  expires_at = T2, where T2 > T1

Arriving message:
  expected_generation = 7
  expected_expires_at = T1
~~~

Expected: do not use the old schedule to terminate an allocation still valid under the new schedule. The consumer must check generation or treat the message merely as a hint and decide based on current state and deadline.

Also test an old message arriving after the allocation has already terminated. It must be a no-op and leave counters unchanged.

### 10.3. Worker stops and restarts

Create a batch of holds, advance time past their deadlines while the worker is stopped, then restart the worker or invoke the scanner.

Verify:

- Overdue holds are rediscovered from durable data.
- No live in-memory old timers are required.
- Re-running the scanner does not release capacity again.
- Validly confirmed or renewed holds are not wrongly reclaimed.
- Each processed batch preserves invariants.

### 10.4. Callback carrying a past timestamp

A payment webhook arriving after the deadline may claim the event occurred before the deadline. The test suite must separate:

- Unauthenticated source or tampered payload: rejected per authentication mechanism.
- Valid event with duplicate ID: no further side-effect processing.
- Valid late-arriving event: handled per late-event policy.
- Resource already reallocated: do not double-confirm merely because of an old timestamp.

If the protection policy requires timely admission, test tampering with object, subject, or contents on the admission evidence. A valid timestamp must not be reused for a different intent.

## 11. Testing business dates, timezones, and calendars

### 11.1. Policy day boundaries

For a once-per-day benefit in `Asia/Ho_Chi_Minh`, pick two instants on either side of local midnight, not UTC midnight.

Tests must prove:

1. Two requests within the same business day grant only once.
2. Right on the new business day, policy permits the new day's entitlement if other conditions hold.
3. Sending a fake `businessDate` does not alter the server-computed period.
4. Changing device timezone does not create a new period.
5. If a profile or branch timezone is changed, the transition policy does not allow unauthorized re-grants.

Per-period uniqueness constraints must be tested concurrently. Two requests in the same period must not both pass a “no existing record” check.

### 11.2. Days that are not exactly 24 hours long

With calendars observing daylight saving time, a business day can be 23 or 25 hours long. A Java Time test example using historical data:

~~~java
ZoneId zone = ZoneId.of("America/New_York");
LocalDate date = LocalDate.of(2024, 3, 10);

Instant start = date.atStartOfDay(zone).toInstant();
Instant nextStart = date.plusDays(1).atStartOfDay(zone).toInstant();

assertEquals(Duration.ofHours(23), Duration.between(start, nextStart));
~~~

The purpose of the example is to catch computing the next day as `start + 24 hours`. Use the timezone data and calendar policy supported by the deployment environment.

Also test a 25-hour day and a normal day. If inputs are local times that may not exist or may repeat during clock changes, define clear expected behavior: reject, choose a specific offset, or shift per policy. Do not let default library behavior silently become a business rule.

### 11.3. Month-ends, leap years, and business calendars

For deadlines like “one month”, “three business days”, or “end of day”, add cases for:

- Month-ends of varying lengths.
- February 29 in a leap year.
- Year-end and year-start.
- Holidays per business calendar.
- Calendar or timezone data version changes.

Do not use the same expected outcome for a 30-day duration and one calendar month. Those are two different contracts.

If policy depends on a mutable holiday calendar, fixtures must pin the calendar version. Tests querying live external calendars from the outside environment will be hard to reproduce.

## 12. Retries and idempotency across time boundaries

This is where “succeeds before deadline, fails after deadline” tests easily miss bugs.

| Scenario | Expected |
| --- | --- |
| First attempt commits before deadline, response lost, retry after deadline with same key and intent | Returns committed result, grants nothing extra |
| First attempt rolls back, retry after deadline | Re-evaluated with fresh attempt's state and time per contract |
| Same key but different allocation, quantity, or operation | Rejected, does not borrow prior result |
| Retry renewal after lost response | Does not extend deadline a second time |
| Retry creating an already expired hold | Does not silently create a new hold or new deadline with the old key |
| Retry reclamation | Does not release capacity again |
| Two requests with same key run concurrently | Only one effective business side effect |

Beyond the response, assert the actual counts of allocations, redemptions, or confirmations persisted. A server may return the same response while still creating duplicate side effects behind the scenes.

Whether policy stores rejection results also needs testing. If a pre-start request is rejected, a retry once the campaign opens may be evaluated fresh or keep returning the prior result depending on contract. Do not let caches or key TTL decide behavior accidentally.

When idempotency retention expires, test relative to the supported retry window. Purging keys too early can cause an old request to be treated as a new intent. Never assume retrying after key deletion is safe just because time comparisons remain right.

## 13. Testing user manipulation of time data

Security tests must go through entry points the user actually controls.

Example of a hypothetical request sending extra non-authoritative fields:

~~~json
{
  "allocationId": "hold-123",
  "clientNow": "2026-11-22T09:59:00Z",
  "expiresAt": "2026-11-23T10:00:00Z",
  "businessDate": "2026-11-21",
  "ownerId": "another-user",
  "state": "HELD"
}
~~~

This is test input for systems authorized for testing, not a description of a specific API.

Depending on the API contract, unsupported fields may be rejected or ignored. Whichever approach is chosen, tests must prove they do not change authoritative time, deadline, owner, or state machine.

Variants to verify:

- Client sends pre-deadline time when the server is already past deadline.
- Client sends a different offset trying to shift the business day.
- Client alters headers like `X-Request-Time` or `X-Business-Time`.
- Client directly submits timestamps only internal gateways are allowed to write.
- User authorized on one allocation tries using another allocation's ID.
- User in a different tenant sends at the same time with the same key.
- User sends a PATCH on the entity to edit the deadline instead of calling the renewal operation.
- Limited-admin account attempts to exceed caps or revive a terminal state.

Authorization expectations do not change just because the request is inside a valid time window. Other users' objects must still be protected.

If the system trusts gateway-supplied timestamps, path tests must prove forged external values are stripped, internal callers are authenticated, and no bypass route permits spoofing the same data.

For daily benefit claims, testing allowed configuration changes is also important. A timezone-update endpoint may be authorized yet still create a vulnerability if the system treats every new timezone as an independent claim period.

## 14. Testing failures and anomalous clocks

### 14.1. Clock steps backward

Scenario:

~~~text
T0: create hold
T1: deadline reached, reclamation commits, state = EXPIRED
T2: time source returns an instant before T1
T3: call confirm or renew
~~~

Expected: terminal state does not revive; no commitment increase and no renewal.

If the backward step occurs before a hold terminates, the outcome depends on the time-source reliability policy. Do not blindly expect every system to know true time when its authoritative source is wrong. Test the detection or suspension mechanisms per the application's operational policy.

### 14.2. Clock jumps forward

Advance time far past the deadline and let workers or the API process. Then reset the test clock back.

Verify:

- Committed changes do not vanish.
- Entitlements are not automatically re-granted because time went back.
- If the system has a mode to pause sensitive decisions, it activates per policy.
- Audit records sufficiently explain which timestamp the decision used.

The goal is testing the response to a faulty source, not proving a fake test clock makes production clocks accurate.

### 14.3. Unreadable time source

Make the adapter return errors or time out. Tests must prove:

- Request timestamps are not substituted.
- Entitlements are not granted using default values like epoch zero or infinite deadlines.
- Uncommitted changes roll back together.
- Fallback policies, if any, are bounded and clearly audited.
- Safe retry is possible once the source recovers.

Do not impose a single blanket rule on all operations. Reads, cancellations, confirmations, and reclamations carry different risks; expectations must follow the specific contract.

### 14.4. Failures at points inside the transaction

Inject controlled faults at these points:

| Fault point | What must be asserted |
| --- | --- |
| After deadline check, before data write | No committed business side effect |
| After state change, before counter change | Both state and counters roll back |
| After counter change, before outbox write | No partial update |
| After idempotency write, before commit | Key and side effect roll back together |
| After commit, before returning response | Retry returns prior result, executes nothing extra |
| When consumer reprocesses outbox | External side effect is idempotent per protocol |

A connection drop right at commit can leave the caller uncertain whether the transaction committed. Tests must cover both real possibilities: if committed, retry reads the prior result; if not committed, the new attempt re-evaluates per contract. Never infer “no response received” means “no side effect occurred”.

Tests must also confirm retrying transactions fetch fresh time. If the first attempt was on time but rolled back, a retry after the deadline must not reuse the old `decision_at` to grant access.

## 15. Model-based and property-based testing

Concrete examples catch bugs at chosen points. Model-based testing helps find bugs across longer sequences.

You can build a small model containing:

~~~text
state: HELD | CONFIRMED | CANCELLED | EXPIRED
expires_at
max_hold_until
units
pool capacity and counters
results by idempotency key
caller identity and object permissions
~~~

Generate commands such as:

~~~text
create
advance_time
set_time_back
confirm
renew
cancel
deliver_expiration_message
retry_previous_request
fail_before_commit
restart_worker
~~~

The oracle model must be written from the contract, simpler than the real system, and never call back into the implementation under test to compute expectations.

### Useful properties

1. After every completed transaction sequence, total resources never exceed capacity.
2. No negative counters exist.
3. Terminal states never revert to temporary hold states.
4. Redelivering the same message never releases capacity again.
5. Retrying the same committed intent never increases effective side effects.
6. Successful renewals never exceed `max_hold_until`.
7. Unauthorized users cannot modify allocations.
8. Client-supplied timestamps never replace authoritative time.
9. Audit data for decisions uses the right timestamp and policy version.
10. After recovery and draining due work, no overdue holds within reclamation scope remain forgotten.

The last property needs explicit scoping: it assumes workers continue running, the time source is available, and the system is not continuously generating new work. You cannot require a finite scan to clear unbounded new work.

A rejected request does not always mean all data stays unchanged. Under a contract that self-reclaims upon detecting expiration, a business error response accompanies a committed `HELD -> EXPIRED` transition. The model must reflect that.

### Input-transformation testing

For calendar-independent absolute-window policies, you can shift `starts_at`, `ends_at`, and `decision_at` simultaneously by the same offset; the outcome must stay identical as long as values remain in the valid time range.

For two strings representing the same instant with different offsets, decisions on an absolute window must match.

Do not apply these properties mechanically to holidays, calendar months, or timezone policies. Shifting by 24 hours can cross into a different business day.

When a randomly generated sequence fails, save the seed and the shrunk command sequence to reproduce it. A three-step bug “renew → stale message → confirm” is far easier to fix than logs of thousands of unordered operations.

## 16. Evaluating test strength with intentional mutations

Many passing tests do not guarantee the suite catches critical bugs. You can introduce intentional changes within test scope or use appropriate mutation-testing tools.

| Broken assumption change | Which test must fail? |
| --- | --- |
| Allow `decision_at == expires_at` | Exact-deadline test |
| Skip time check, rely only on state | Overdue test while worker has not run |
| Read time before lock | Request waits on lock past deadline test |
| Use transaction start time instead of post-lock time | Long-running transaction regression test |
| Use `Instant.now()` directly instead of injected source | Controllable-clock and source-verification tests |
| Trust `clientNow` or `expiresAt` in request | Trust-boundary test |
| Skip owner check | Another user's or tenant's ID test |
| Renew from `EXPIRED` | Non-revival test |
| Add duration on every renew retry | Renewal retry test |
| Always refund counters upon message delivery | Duplicate reclamation test |
| Compute next day as fixed 24 hours | Daylight saving time change day test |
| Split state and counter writes into two transactions | Fault-between-two-writes test |
| Re-evaluate prior success using retry time | Lost-response then retry-after-deadline test |

Not every mutation needs its own dedicated test if one good test catches multiple bugs. However, an important mutation that causes zero test failures signals missing assertions, missing scenarios, or non-independent expectations.

These mutations serve test evaluation in development environments; never deploy intentionally broken versions into systems serving users.

## 17. Keeping the test suite stable and easy to diagnose

Operational principles:

- Use fixed instants for policy tests; avoid depending on the date tests are run.
- Give each test its own data, clock, and idempotency namespace.
- Use real transactions only when integration or concurrency must be proven.
- Set finite timeouts on threads, queries, and barriers.
- Collect background worker exceptions and clean up resources even when assertions fail.
- Pin fixture timezone configurations; do not rely on CI host timezone.
- For calendar rules, manage the version of calendar/timezone data used by the environment.
- Run concurrency tests in deliberate interleavings before adding stress tests.

When a test flakes, record the timeline:

~~~text
request started
transaction started
lock wait started
locks acquired
decision_at
state and deadline read
write outcome
commit or rollback
consumer outcome if any
~~~

Distinguish local elapsed timings for latency diagnosis from the authoritative `decision_at`. Do not strictly order events across multiple machines using only potentially skewed local clocks.

Re-running a failing test can aid diagnosis, but “green on rerun” does not prove the bug is fixed. Identify the false assumption: missing synchronization, real clock usage, shared state, or a production race.

Tests that merely increase `sleep` usually mask symptoms. The proper fix is waiting on observable conditions, controlling execution schedules, or moving policy parts onto a controllable clock.

## 18. Completion criteria for time-rule testing

A result record should state:

- Contract and policy version tested.
- Time source, decision point, and precision.
- Boundary instants executed.
- Concurrency interleavings constructed.
- User-controlled fields attempted to be tampered with.
- States and invariants verified after commit.
- Retry, late-event, and recovery mechanisms tested.
- Scope not yet verified.

Example of how to describe a result, after actually running the corresponding test:

~~~text
Scenario: confirmation waits on lock past deadline
Contract: decision_at read after acquiring required locks
Data: allocation HELD, units = 1, expires_at = T
Order: T1 holds lock; T2 waits; time source crosses T; T1 releases lock
Expected: no new confirmation after deadline
Evidence to retain: decision_at, final state, held/committed,
                    confirmation, outbox, and transaction outcome
~~~

Do not report “time rules tested” merely because comparison unit tests passed. The assurance level must match the evidence: pure policy, real adapter, transaction, concurrency, or full entry path.

A strong test suite must catch both boundary-operator bugs and workflow bugs: reading time too early, trusting client-sent time, reviving terminal states, duplicate processing granting extra entitlements, and non-atomic resource updates.
