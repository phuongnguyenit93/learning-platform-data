# Modeling Events That May Occur Before, At, or After a Deadline

## Objectives

Many business rules depend on when an event occurs relative to a deadline. A payment request may arrive before the deadline, right at the deadline, or after the deadline; a discount code may be used at the final second; a cancellation request may race against a confirmation process; a worker may process a message after the deadline has expired. If tests only check an ordinary timestamp, they easily miss boundary defects and asynchronous scheduling bugs.

Test design must precisely identify which time is being compared, which event serves as the basis, whether the boundary is inclusive, and what order is observed when multiple actions occur nearly simultaneously. A timestamp generated on the client, a timestamp received by the server, the database write time, and the worker processing time can differ. They cannot substitute for one another unless specified by the contract.

Within the scope of VALIDATION_TESTING_TEST_DESIGN, this lesson guides how to model events before, at, and after a deadline; distinguish calendar time from elapsed interval time; design a clock seam; handle timezones, precision, and clock skew; test timeouts, retries, cancellation, queues, and race conditions; and build reproducible asynchronous tests with clear traceability.

## 1. Why Do Time Boundaries Easily Cause Defects?

A time condition often differs by just a single operator:

~~~text
eventTime < deadline
eventTime <= deadline
~~~

These two expressions behave differently when `eventTime` equals `deadline`. If the requirement does not explicitly state whether an event right at the deadline is accepted or rejected, tests cannot reliably choose an expected result on their own.

Time-related defects commonly appear in:

- The start or end boundary of a validity window.
- Payment deadlines, registration deadlines, submission deadlines, or expiration timestamps.
- Timeouts for requests, locks, leases, or jobs.
- Retry wait times and backoff intervals.
- Events generated in one system but processed in another.
- Multiple workers processing the same resource.
- Day, month, year, or timezone transitions.
- Precision mismatches between milliseconds, microseconds, and seconds.
- System clocks being adjusted or drifting between machines.

### 1.1. Three Layers of Questions to Answer

When designing tests, clarify three layers:

1. **Timestamp reference:** Where is the deadline stored, in which timezone, and at what precision?
2. **Comparison rule:** How are before-deadline, at-deadline, and after-deadline cases handled?
3. **Processing order:** When an event, timeout, and cancellation compete, which action wins and what is the final state?

If you only have the answer to the second layer without knowing the timestamp reference or processing order, the test may still be non-deterministic.

## 2. Modeling the Deadline and Event Timestamp

Let:

- T be the deadline according to the contract.
- E be the event timestamp chosen as the basis.
- Δ be a very small offset corresponding to the supported precision.

Three basic cases:

~~~text
Before: E = T - Δ
At:     E = T
After:  E = T + Δ
~~~

Δ should not be chosen arbitrarily. If timestamps only have second precision, use one second or the smallest representable unit. If the system supports milliseconds, one millisecond can be used. When data is rounded or truncated in an intermediate layer, account for the actual precision after conversion.

### 2.1. Identify Which Event Is Decisive

A workflow may have multiple timestamps:

- Client creates the request.
- Server receives the request.
- Server validates and accepts the request.
- Database commits the change.
- Message broker receives the message.
- Worker starts processing.
- Worker completes processing.

For example, a submission is sent before the deadline but processed by a worker after the deadline. If the rule is based on when the server receives the submission, it is still on time. If the rule is based on processing time, the outcome may differ. Use the exact timestamp specified by the requirement.

### 2.2. Distinguish Occurrence Time from Recording Time

Event time describes when the event supposedly occurred. Processing time describes when the system processes the event. Ingestion time describes when the system receives or enters the event into the pipeline.

| Timestamp | Question Answered | Example |
|---|---|---|
| Event time | When did the event occur? | User clicks submit |
| Ingestion time | When did the system receive the data? | API gateway receives the request |
| Processing time | When did the component process it? | Worker starts processing the message |
| Commit time | When did the change take effect in storage? | Transaction commit |

Do not use a client timestamp as the sole proof of a deadline if the client can alter its clock or send data late. If the contract chooses server receipt time, the server must generate and store that timestamp consistently.

### 2.3. Specify Units and Precision

A timestamp may be represented as:

- Epoch seconds.
- Epoch milliseconds.
- Timestamp with fractional seconds.
- Local date-time without an offset.
- Timestamp with a UTC offset.
- Timestamp with a timezone name.

Tests must verify conversions between representations. Comparing a millisecond timestamp against a timestamp truncated to seconds can produce the wrong result right at the boundary.

### 2.4. Boundary Inclusion Rules

Two common interval types:

- Half-open interval (closed at start, open at end): [start, end).
- Closed interval (closed at both ends): [start, end].

For example, a promotion valid from 09:00 to 17:00 might be modeled as `start <= now` and `now < end`. In that case, at exactly 17:00 the promotion has already expired. If the requirement states it expires after 17:00, the condition may differ.

Do not infer boundary inclusion from natural-language phrasing like "until 5 PM." Translate the wording into a testable rule and confirm it with the requirement owner.

## 3. Decision Table for Before, At, and After Deadline Events

A decision table makes the expected result clear in each region.

Example: a submission is accepted only if the server receives it before or at the deadline.

| Case | E < T | E = T | E > T | Result |
|---|---:|---:|---:|---|
| Event before deadline | Yes | No | No | Accept |
| Event at deadline | No | Yes | No | Accept |
| Event after deadline | No | No | Yes | Reject |

Corresponding condition:

~~~text
accepted = eventTime <= deadline
~~~

If the contract only accepts strictly before the deadline:

~~~text
accepted = eventTime < deadline
~~~

### 3.1. Minimal Test Cases

| ID | Event time | Deadline | Expected |
|---|---|---|---|
| TIME-01 | T - Δ | T | Accept |
| TIME-02 | T | T | Accept |
| TIME-03 | T + Δ | T | Reject |

These three tests form the minimal set to distinguish strict conditions from inclusive boundary conditions. If different timezones or precisions are involved, add tests for each representation.

### 3.2. Adding Business State

A deadline is not always the only condition. A request may already be cancelled, processed, or locked. For example:

| Current State | Event Before Deadline | Event At Deadline | Event After Deadline |
|---|---|---|---|
| Pending | Can be accepted | Per policy | Reject |
| Approved | Do not reprocess | Do not reprocess | Do not reprocess |
| Cancelled | Reject or record late event | Per policy | Reject |
| Expired | Reject | Reject if expiration is committed | Reject |

This table is only a framework. Precedence between committed state and event timestamp must be defined. An event with an event time before the deadline that arrives after the record has transitioned to `Expired` needs an explicit rule.

### 3.3. Verify Both Result and Side Effects

For an after-deadline event, do not just assert that the response is "expired." Verify:

- Protected state is not modified.
- No success event is emitted.
- No transaction or ledger entry is created.
- Rejection reason is recorded if auditing is required.
- Retrying the same event produces no additional side effects.

## 4. Boundary Value Analysis for Time

Boundary values must align with the system's precision and storage representation.

### 4.1. Choosing Δ Based on Precision

| Actual Precision | Example Δ |
|---|---|
| Second | 1 second |
| Millisecond | 1 millisecond |
| Microsecond | 1 microsecond |
| Calendar day | 1 calendar day, do not default to 24 hours |

For calendar days, the distance between two days does not always equal a fixed number of hours in every timezone due to daylight saving rules. If the requirement says "next local calendar day," construct tests using the appropriate `LocalDate`/zone rather than hardcoding +24 hours.

### 4.2. Testing Immediately Before, Exactly At, and Immediately After

With a deadline of `12:00:00.000` and millisecond precision:

- `11:59:59.999`.
- `12:00:00.000`.
- `12:00:00.001`.

If the storage layer only keeps seconds, all three values may be rounded or truncated into the same value. Tests must verify behavior after passing through the real production data path, not merely calling an in-memory timestamp comparison function.

### 4.3. Testing Secondary Boundaries

- Deadline equal to the current time.
- Deadline already in the past before the request begins.
- Deadline far in the future.
- Min/max supported values.
- Timestamp missing an offset when the contract requires an offset.
- Unparseable timestamp.
- Null value or missing field.
- Timestamp with fractional precision exceeding limits.
- Time coinciding with local start/end of day.

### 4.4. Testing Rounding and Truncation

Suppose the deadline is stored at second precision while the client sends milliseconds. If the system truncates, an event at `12:00:00.900` may become `12:00:00`. If the system rounds, it may become `12:00:01`. Both behaviors can lead to different decisions.

Tests must determine:

- Where normalization takes place.
- Whether rounding or truncation is used.
- Whether comparison happens before or after normalization.
- Whether both timestamps are normalized using the same rule.
- Whether that rule is applied consistently across all services.

## 5. Clocks: Wall Clock and Monotonic Clock

Not all time measurements should use the same type of clock.

### 5.1. Wall Clock

A wall clock represents calendar time, typically read as a UTC instant or local time. It is suited for date-time deadlines, record creation timestamps, published expiration times, and schedules.

A wall clock can be adjusted by time synchronization, system administrators, or configuration changes. Therefore, the difference between two wall-clock reads is not always a reliable measure of duration.

### 5.2. Monotonic Clock

A monotonic clock is used strictly to measure time intervals and is expected never to move backward within a process. It is suited for timeouts, elapsed time, retry delays, and execution time limits.

Do not use monotonic timestamps to store long-lived business deadlines or display to users. Monotonic values are usually meaningful only within a specific system or process.

### 5.3. Choosing the Right Clock

| Need | Suitable Clock | Reason |
|---|---|---|
| Submission deadline by date-time | Wall clock / instant | Compares against a calendar point in time |
| 2-second request timeout | Monotonic clock | Measures duration stably |
| Audit record creation time | Wall clock UTC | Requires a storable, exchangeable timestamp |
| 500 ms retry wait | Monotonic scheduler or duration source | Avoids being affected by calendar clock adjustments |
| Displaying local appointment schedule | Zoned date-time | Needs timezone and calendar rules |
| Measuring processing duration | Monotonic clock | Measures elapsed duration |

### 5.4. Do Not Mix the Two Clock Domains

Do not directly compare a UTC instant deadline with a monotonic value. Likewise, do not add a duration to a monotonic value and save it as a calendar timestamp without converting through an appropriate clock.

A design may use a wall clock to determine a business deadline, compute the remaining interval, and then use a monotonic clock to drive the timeout during execution. Specify how changes to the wall clock while waiting are handled.

## 6. Controlling the Clock in Tests

If code reads system time directly, tests may run differently depending on when they execute. Clock injection enables tests to determine the exact point in time.

### 6.1. Injecting a Clock

Instead of calling current time in multiple places, provide an interface:

~~~text
interface Clock:
    instant()
~~~

Production uses the system clock. Tests use a fixed or adjustable clock.

~~~text
clock = FixedClock("2026-12-10T12:00:00Z")
service = SubmissionService(repository, clock)
~~~

Tests can control the timestamp and reliably reproduce an exact case.

### 6.2. Fixed Clock

A fixed clock always returns the same instant. It is suited for testing pure logic around deadlines, expirations, and record creation timestamps.

Example:

~~~text
clock = FixedClock(T)
result = service.submit(requestWithDeadline(T))
assert result == Accepted
~~~

### 6.3. Adjustable or Mutable Clock

An adjustable clock allows tests to move time forward or backward per scenario. It is useful for expiry, retries, and time-evolving state.

~~~text
clock.set(T - delta)
assert service.checkStatus() == Active

clock.set(T)
assert service.checkStatus() == Active

clock.set(T + delta)
assert service.checkStatus() == Expired
~~~

Only move time backward when a test needs to simulate wall-clock correction or clock skew. For duration logic, prefer a monotonic fake clock that never goes backward.

### 6.4. Fake Scheduler

A fake scheduler allows registering callbacks for a duration and triggering them deliberately. Tests can advance time without waiting in real time.

The scheduler must define:

- Do callbacks run right at the deadline or after the deadline?
- If multiple callbacks share the same timestamp, is ordering guaranteed?
- Does cancelling before a callback runs prevent execution?
- How is a callback registered while another callback is running handled?
- Does an exception in one callback affect other callbacks?

### 6.5. One Time Source per Test

Avoid having one part of the code use a fixed clock while another calls the system clock directly. This creates confusing tests because components observe different times. Pass the same clock or scheduler across related components.

## 7. Modeling Asynchronous Events

In an asynchronous system, send time, receipt time, processing start time, and completion time can differ. Tests must determine which event mutates state and at which step the deadline is checked.

### 7.1. Milestones in a Flow

~~~text
Client creates event
        |
        v
API receives event
        |
        v
Event accepted / persisted
        |
        v
Message queued
        |
        v
Worker starts processing
        |
        v
Side effect committed
~~~

Each step can have its own timestamp. For instance, a submission is received before the deadline but processed after the deadline. If the contract decides based on receipt time, the worker must use the persisted receipt timestamp rather than reading the current time and rejecting the submission.

### 7.2. Event Time and Processing Time

In event streaming or message processing, event time may arrive late or out of order. Processing time reflects when the worker processes it. An event window may be based on event time, whereas a worker timeout is based on processing time.

Tests should construct cases for:

- Event time before deadline, processing time after deadline.
- Event time after deadline, processing time before or near deadline.
- Late-arriving events.
- Out-of-order events.
- Duplicate events.
- Events with missing or untrusted timestamps.

Expected results must follow the pipeline contract.

### 7.3. Persist Timestamps at the Boundary

If deadline decisions must remain consistent across multiple workers, persist the chosen timestamp alongside the event or record. Downstream workers then use the persisted value. Do not let each worker infer occurrence time from its local clock.

### 7.4. Late-Arriving Events

An event whose event time is before the deadline but arrives at the system after the deadline is called late-arriving in many pipelines. Define whether to:

- Accept based on event time.
- Reject based on ingestion time.
- Accept within a grace period.
- Route to an adjustment or reconciliation flow.
- Record without changing primary state.

Tests must cover each chosen rule and inspect side effects.

## 8. Grace Period, Lateness, and Deadline Extensions

Some workflows have a grace period or tolerate late events within bounds. Model this explicitly rather than loosening conditions with an arbitrary additive number.

### 8.1. Grace Period

Let T be the deadline and G be the grace period. If accepted through the end of the grace period:

~~~text
accepted = eventTime <= T + G
~~~

If the grace interval is open at the end:

~~~text
accepted = eventTime < T + G
~~~

### 8.2. Distinguish Business Deadline from Technical Timeout

A business deadline determines whether the user is still eligible. A technical timeout limits a single request or processing attempt. A request may start before the business deadline but hit a technical timeout before completing.

Do not automatically extend a business deadline because of a technical timeout. Specify whether the result is preserved if the request was already accepted or committed.

### 8.3. Tests for Grace Periods

| ID | Event time | Expected |
|---|---|---|
| GRACE-01 | T | Accept |
| GRACE-02 | T + G - Δ | Accept |
| GRACE-03 | T + G | Per boundary inclusion rule |
| GRACE-04 | T + G + Δ | Reject |

If G equals 0, verify that behavior matches the original deadline.

### 8.4. Deadline Extensions

If a deadline can be extended, tests must determine:

- Who has permission to extend it.
- Whether the old or new deadline applies to already-received events.
- Whether the extension takes effect when committed or when entered.
- Whether workers that already read the old deadline must reload it.
- How two concurrent extensions are resolved.

Store deadline change history if auditing or traceability is required.

## 9. Timeout and Cancellation

A timeout occurs when an operation does not finish within the allowed duration. Cancellation is a request to stop the operation. They are related but not identical.

### 9.1. A Timeout Does Not Always Mean the Operation Failed

A client timeout while waiting for payment does not prove the provider did not charge the user. The request may have been processed while the response was lost. The system needs an uncertain state, status query, or idempotent retry per the contract.

### 9.2. Timeout Checkpoints

- Immediately before timeout.
- Exactly at timeout.
- Immediately after timeout.
- Dependency completes before timeout.
- Dependency completes concurrently with or close to timeout.
- Dependency completes after timeout.
- Timeout while waiting on a lock or queue.
- Timeout after side effects have committed.

### 9.3. Cancellation

Cancellation can originate from the user, client disconnect, shutdown, or deadline. Tests must verify:

- Is cancellation propagated to dependencies?
- Are held resources released?
- Are committed side effects preserved?
- Is automatic retry suppressed?
- Can the final outcome distinguish `cancelled`, `timed out`, and `failed`?

Do not assume cancellation always reverses a side effect that has already occurred.

### 9.4. Pseudocode for Deterministic Timeouts

~~~text
test "times out when operation exceeds its deadline":
    scheduler = FakeScheduler()
    operation = DeferredOperation()
    result = service.run(operation, timeout = 5 seconds)

    scheduler.advanceBy(5 seconds)

    assert result.state == TimedOut
    assert operation.wasCancelled
~~~

This pseudocode assumes the contract specifies a timeout at exactly 5 seconds and requires cancelling the operation. If the operation can complete concurrently, add dedicated tests for the arbitration rule.

## 10. Race Conditions at the Deadline

A race condition occurs when the outcome depends on the relative order or timing of competing operations. Setting the clock before/at/after may be insufficient if two threads or workers can concurrently update state.

### 10.1. Example: Event vs. Expiration Race

A submission is `Pending`. One worker receives a confirmation event while another worker transitions the submission to `Expired`. Both may read `Pending` and then write different outcomes.

Scenarios to test:

- Event commits before expiration.
- Expiration commits before event.
- Both read the same initial state.
- Event is received before the deadline but commits after expiration.
- Two identical events processed concurrently.

### 10.2. Identify the Linearization Point

The linearization point is the logical moment at which an operation is considered to have occurred atomically. It may be a transaction commit, a successful compare-and-set, or a conditional state write.

If the rule depends on commit time, tests must observe transaction and concurrency control. If the rule depends on receipt time, the record must persist the receipt time and state transition logic must use that exact value.

### 10.3. Use Synchronization Instead of Sleep

To deterministically trigger a race:

- Use a barrier to pause two workers right before the update operation.
- Use a latch or deferred promise to control ordering.
- Use transaction tests and hooks at the boundary.
- Use a virtual scheduler when logic runs on a replaceable scheduler.

Fixed sleeps do not guarantee two threads reach the exact point under test. They make tests slow and flaky.

### 10.4. Assertions for Races

Do not just assert that one request succeeded. Assert invariants:

- Only one valid final state is committed.
- No two transactions or duplicate side effects occur.
- An invalid transition is rejected.
- Retries do not alter the committed outcome.
- Audit logs or events reflect the winning transition.

### 10.5. Repetition and Concurrency Testing

Running the same scenario multiple times increases the chance of detecting races, but does not prove the absence of races. Combine ordering-controlled tests, concurrency stress tests, and storage-level invariant checks.

## 11. Timezones and Calendar Time

Local date-time deadlines can depend on timezone. A local time without a timezone is insufficient to identify a unique instant.

### 11.1. Store Instants and Business Timezones

For resolved deadlines, storing a UTC instant enables consistent comparison. If a rule is tied to a local date and time, preserve the timezone or original calendar details to compute accurately.

For example, "expires at 17:00 branch local time" requires the branch's timezone. Do not use the server's or browser's timezone if they may differ.

### 11.2. Daylight Saving Time

In timezones with daylight saving time (DST), a local time may:

- Not exist when the clock springs forward.
- Occur twice when the clock falls back.

Tests must specify the policy for ambiguous or non-existent local times: reject, pick the earlier/later offset, adjust to the next valid time, or apply another published rule.

### 11.3. Calendar Days Are Not Fixed Durations

A calendar day can be 23 or 25 hours long in a timezone with DST. If the business rule says "until the end of the local day," compute using the calendar and timezone rather than hardcoding +24 hours.

### 11.4. Timezone Test Suite

- UTC.
- Positive and negative offsets.
- Two timezones sharing the same instant but having different local dates.
- Day/month/year rollovers.
- Leap days.
- Non-existent DST times.
- Repeated DST times.
- Deadlines created in one timezone and read in another.

## 12. Clock Skew and Distributed Systems

In multi-machine systems, node clocks can drift apart. NTP synchronization reduces drift but does not guarantee every node holds the exact same time at every moment.

### 12.1. Why Does Clock Skew Matter?

Suppose API node A receives an event before the deadline according to A's clock, while worker node B reads the clock as past the deadline according to B's clock. If each node decides independently using local time, the same event could be accepted on one node and rejected on another.

### 12.2. Choose an Authoritative Time Source

Options may include:

- The receiving server generates a receipt timestamp.
- The database generates a timestamp at write time.
- A managed time service.
- An event source with a trusted and verified timestamp.

Choose the source based on contract, threat model, and technical capability. Do not assume database time suits every business case or that client time is always trustworthy.

### 12.3. Tolerance Window

Some systems tolerate drift within a small window. If using tolerance, specify:

- Maximum allowed skew.
- Accepted skew direction.
- Which timestamp sources are permitted.
- How skew exceeding the threshold is handled.
- How skew is logged and monitored.

Do not add tolerance merely to make tests less flaky. It alters business or security conditions.

### 12.4. Testing Skew

Simulate node A being faster or slower than node B by a defined offset. Send the same event across processing paths and verify consistent outcomes per the authoritative time source. Test both skew within tolerance and skew outside tolerance if specified by the contract.

## 13. Retry, Backoff, and Scheduling

Retries often depend on wait durations and an overall deadline. Tests must verify attempt counts, attempt timings, jitter, and behavior when time runs out.

### 13.1. Exponential Backoff

A common policy increases wait time with the attempt number:

~~~text
delay(n) = min(initialDelay * multiplier^n, maxDelay)
~~~

If jitter is present, actual wait time falls within a range or follows a specific algorithm. Tests should not assert a single exact value if the contract only specifies a range.

### 13.2. Retry Test Cases

| ID | Scenario | Expected |
|---|---|---|
| RETRY-01 | First attempt succeeds | No retry |
| RETRY-02 | First attempt transient error, next succeeds | Retry per policy |
| RETRY-03 | Non-retryable error | Stop and return error |
| RETRY-04 | Retry budget exhausted | Stop exactly at limit |
| RETRY-05 | Overall deadline expires before next attempt | Do not start a new attempt |
| RETRY-06 | Retry same request with side effects | Preserve idempotency per contract |
| RETRY-07 | Retry delay hits max cap | Do not exceed `maxDelay` |

### 13.3. Do Not Wait in Real Time

Use a fake scheduler or controllable clock to step through each delay. Tests verify the next attempt has not run before the scheduled time, runs when the time arrives, and does not run after cancellation or deadline expiry.

### 13.4. How Can Jitter Be Tested?

If the generator randomizes delays, inject a seeded or stubbed random source. Verify the delay stays within bounds and the algorithm obeys policy. For property tests, generate multiple seeds to verify distribution at an appropriate level; do not rely on a single random run.

## 14. Queues, Leases, and Workers

Message queues and distributed workers often rely on deadlines, visibility timeouts, or leases. These milestones must be distinguished.

### 14.1. Queue Delay

A message may be enqueued before the deadline but dequeued after the deadline. The contract must state whether the worker may still process that message. If the deadline is a business deadline, the worker may need to inspect the persisted timestamp. If the deadline is a processing deadline, inspect start or completion time.

### 14.2. Lease Expiration

A lease grants a worker ownership of a resource for a period. When the lease expires, another worker can take over. Tests must verify:

- Owner is valid before expiration.
- Old owner cannot commit after the lease expires and has been superseded.
- New worker can acquire the lease per policy.
- Renewal before expiration and at the boundary is handled properly.
- Two workers cannot hold commit rights simultaneously.

### 14.3. Fencing Tokens

In some designs, each lease grant carries a monotonically increasing token. Storage rejects operations from workers carrying an old token. Tests should simulate an old worker continuing execution after a new lease is granted and verify the old token cannot overwrite the newer state.

### 14.4. Visibility Timeout and Redelivery

If a worker fails to acknowledge before the visibility timeout, the message may be redelivered. Tests must check:

- Worker finishes and acks before timeout.
- Worker takes longer than the timeout.
- Message is redelivered.
- Old worker continues after redelivery.
- Idempotency prevents duplicate side effects.

Do not treat redelivery as a bug if it is the broker's semantics. What must be protected is the final business outcome.

## 15. Designing a Deterministic Asynchronous Harness

The harness must control time, execution schedule, and state so tests are reproducible.

### 15.1. Harness Components

- Clock or time provider.
- Controllable scheduler or executor.
- Deferred task/promise to pause and resume operations.
- Fake queue or broker where appropriate.
- Barrier/latch to synchronize multiple workers.
- Fixtures and state reset.
- Test-runner deadline to prevent tests from hanging indefinitely.

### 15.2. Control Ordering Instead of Guessing with Waits

Instead of:

~~~text
startWorker()
sleep(100 milliseconds)
expireRecord()
~~~

use synchronization signals:

~~~text
startWorker()
await workerReachedCheckpoint
advanceClockTo(deadline)
releaseWorker()
assert finalState
~~~

The harness must expose observable checkpoints at the boundaries under test. Avoid adding test-only hooks into business logic if you can control execution through dependencies or synchronization primitives.

### 15.3. Flushing Microtasks and Scheduled Tasks

Some runtimes maintain multiple queues: microtasks, timers, event loops, or executors. A fake scheduler must specify whether advancing time executes callbacks immediately, flushes microtasks, or only moves timers to a ready state. Tests must invoke the appropriate flush steps and avoid relying on ordering not guaranteed by the runtime.

### 15.4. Cleanup

When a test fails or times out:

- Cancel running tasks if possible.
- Close connections and workers.
- Restore the fake clock or scheduler.
- Delete remaining fixtures and messages.
- Release barriers/latches so other tests do not hang.

## 16. Complete Example: On-Time Submission via a Queue

Suppose the requirements state:

- A submission is considered on time if the API receives it before or at the deadline.
- The API persists a server-generated receipt timestamp.
- A worker may process it after the deadline but must use the receipt timestamp.
- An already-accepted submission must not be rejected solely due to queue delay.
- Duplicate events must not create duplicate submissions or side effects.

### 16.1. Test Table

| ID | Receipt time | Processing time | Scenario | Expected |
|---|---|---|---|---|
| SUB-01 | T - Δ | T - Δ | Received and processed before deadline | Accept |
| SUB-02 | T | T + Δ | Received at deadline, worker processes late | Accept |
| SUB-03 | T + Δ | T + 2Δ | API receives after deadline | Reject |
| SUB-04 | T - Δ | T + 2Δ | Long queue delay | Accept per receipt time |
| SUB-05 | T | T | Exactly on boundary | Accept if boundary is inclusive |
| SUB-06 | T - Δ | T + Δ | Message redelivered | Only one submission |

### 16.2. Pseudocode

~~~text
test "accepts a submission received at deadline even if worker runs later":
    clock.set(T)
    apiResult = api.submit(validPayload)
    assert apiResult.status == Accepted
    receiptTime = repository.savedSubmission.receivedAt
    assert receiptTime == T

    clock.set(T + delta)
    queue.deliverNext()
    worker.processNext()

    assert repository.savedSubmission.status == Accepted
    assert eventStore.count("SubmissionAccepted") == 1
~~~

This pseudocode assumes server receipt time is the deciding source. If the contract uses commit time or processing time, expected outcomes must be designed differently.

### 16.3. Traceability

| Requirement | Test | Evidence |
|---|---|---|
| On-time receipt is accepted | SUB-02, SUB-05 | Receipt timestamp and response |
| Queue delay does not cause valid submission rejection | SUB-04 | Processing time after deadline, status remains Accepted |
| Duplicate events produce no duplicate side effects | SUB-06 | One record and one effective event |
| After deadline is rejected | SUB-03 | Rejection response and no accepted submission created |

## 17. Complete Example: Payment Timeout and Uncertain Outcome

Suppose the API sends a charge request to a provider. The client times out after 3 seconds, but the provider may have already processed the transaction.

### 17.1. Rules to Specify

- Timeouts must not default to treating the payment as declined.
- Requests carry an idempotency key.
- The system queries status or retries with the same key per policy.
- No second effective charge is created.
- Final state can be `Approved`, `Declined`, or `PendingReconciliation`.

### 17.2. Key Tests

| ID | Scenario | Expected |
|---|---|---|
| PAY-T01 | Provider returns Approved before timeout | Approved |
| PAY-T02 | Provider returns Declined before timeout | Declined |
| PAY-T03 | No response by timeout, provider has not charged | Timeout/Unknown; handle per policy |
| PAY-T04 | Provider charged but response lost | Query or idempotent retry; no duplicate charge |
| PAY-T05 | Response arrives right after timeout | Per arbitration rule and committed state |
| PAY-T06 | Client retries the same request | Same idempotency key or prior transaction result |

### 17.3. Assertions

Verify payment state, count of effective transactions, idempotency key, outbound requests, and reconciliation records. Checking only the HTTP timeout is insufficient to prove no duplicate transaction occurred.

## 18. Flaky Tests and Time-Related Causes

Flaky tests can pass or fail inconsistently even when code has not changed. For time and async tests, common causes include:

- Using the system clock instead of a fixed clock.
- Fixed sleeps assuming the scheduler runs on time.
- Tests depending on thread execution order.
- Sharing a global clock or mutable state.
- Parallel tests sharing ports, queues, or database records.
- Test runner timeouts set too close to actual execution time.
- Unsynchronized clocks in containers or test environments.
- Tests failing to clean up leftover tasks or messages.
- Comparing timestamps with inconsistent precision.

### 18.1. Investigating Flakiness

Record:

- Input timestamps and clock source.
- Start/end times of each step.
- Scheduler or worker ID.
- Event order and correlation ID.
- Configured timeout and actual elapsed time.
- Before/after state.
- Seed or random state if any.

Reproduce with the same seed and controlled ordering. Re-running multiple times can provide signal, but does not replace identifying the race or missing synchronization.

### 18.2. Do Not Increase Timeouts to Mask Defects

Increasing timeouts can reduce some environment-induced false failures, but it can hide deadlocks, starvation, or slow processing. Measure baselines, verify contract limits, and separate operation timeouts from test-runner timeouts.

## 19. Time and Asynchronous Test Design Process

1. **Read the rules:** identify deadlines, timeouts, grace periods, and acceptance conditions.
2. **Choose the event timestamp:** event time, receipt time, processing time, or commit time.
3. **Identify the clock source:** wall clock, monotonic clock, or storage-provided timestamp.
4. **Determine precision:** units, rounding, truncation, and normalization.
5. **Define boundaries:** before, at, and after; open/closed intervals.
6. **Build a decision table:** combine time with state and other conditions.
7. **Identify competing orderings:** event, timeout, cancellation, expiration, and retry.
8. **Design seams:** controllable clocks, schedulers, queues, executors, and dependencies.
9. **Create deterministic tests:** fixed clocks, fake schedulers, barriers, and deferred tasks.
10. **Verify side effects:** state, events, payments, audits, and idempotency.
11. **Test distributed aspects:** timezones, late events, clock skew, leases, and redelivery where relevant.
12. **Preserve evidence:** timestamps, clock source, event order, correlation ID, and outcomes.
13. **Convert defects to regressions:** keep minimal tests reproducing the race or boundary defect.

## 20. Pre-Signoff Test Checklist

- [ ] Deadlines and timestamp sources are clearly documented.
- [ ] Event time, ingestion time, processing time, and commit time are distinguished.
- [ ] Behavior right at the exact deadline is confirmed.
- [ ] Tests cover before, exactly at, and after the deadline.
- [ ] Δ matches the system's actual precision.
- [ ] Rounding/truncation is verified through real data paths.
- [ ] Wall clock and monotonic clock are used for their intended purposes.
- [ ] Clocks are injected or controlled in tests.
- [ ] Async tasks and timers are controlled via appropriate schedulers or synchronization.
- [ ] Fixed sleeps are not used to create races.
- [ ] Timeouts, cancellations, and late completions have separate expected outcomes.
- [ ] Post-timeout side effects are checked, especially payments and messages.
- [ ] Retries, backoff, jitter, and idempotency are tested per policy.
- [ ] Queue delays, redelivery, leases, and stale workers are considered where relevant.
- [ ] Timezones, DST, calendar days, and ambiguous local times are handled per contract.
- [ ] Clock skew and authoritative time sources are defined for distributed systems.
- [ ] Race tests assert invariants and final state, not just responses.
- [ ] Harness cleans up tasks, schedulers, queues, and fixtures even when tests fail.
- [ ] Evidence is sufficient for reproduction: timestamps, clock source, event order, and correlation ID.
- [ ] Tests are traced to corresponding requirements or risks.

Modeling events before, at, and after a deadline turns a time rule into cases with unambiguous expected results. When combined with the right timestamp, appropriate clock, controllable scheduler, and assertions on both state and side effects, tests can detect boundary bugs, timeouts, late processing, and race conditions without depending on real wall-clock execution time. This is the foundation for testing asynchronous workflows reproducibly and traceably.
