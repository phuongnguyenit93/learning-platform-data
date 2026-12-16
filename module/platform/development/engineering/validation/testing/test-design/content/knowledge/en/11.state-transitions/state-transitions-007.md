# Testing Transition Sequences and History Effects

An object may currently be in the same state yet require different handling depending on what happened previously. An order in `Payment Failed` after its first attempt may be allowed to retry; another order in the exact same state that has exhausted its allowed attempts must be rejected. If you inspect only the current state, testers will miss differences caused by history.

State transition testing must therefore consider both the event sequence and the object's history. The sequence tells which steps the object went through and in what order; history may include attempt counts, timestamps, actors, prior outcomes, or already-processed events. This information can affect permissions for the next action, transition conditions, and business outcomes.

In **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn business rules into test cases with preconditions, event sequences, expected results, and traceability. This article focuses on how to model history, select representative transition sequences, and catch defects that emerge only after multiple steps.

## 1. Why Test Transition Sequences?

A single test typically verifies one transition from a source state to a target state. However, many rules can only be verified by executing multiple consecutive transitions. Examples:

- A rejected application can be resubmitted after adding information, yet the number of resubmissions is limited.
- An account that recently changed its password may have to wait a period of time before changing it again.
- A request that was approved and then revoked may require higher-level authority if resubmitted.
- A paid order must not record a second payment even if callbacks arrive repeatedly.
- A support ticket reopened multiple times may need routing to a different handling workflow.

In these cases, current state alone is insufficient to determine behavior. The system also needs to know one or more prior events, action counts, elapsed intervals, or relationships among events.

### 1.1. Current State and History Are Two Different Sources of Information

Current state describes where the object is in its lifecycle. History describes how the object got there and which events have occurred. Two objects with the same current state but different histories can have different permissions or processing outcomes.

| Order | Current State | History | Next Action |
|---|---|---|---|
| ORD-A | Payment failed | Failed for the first time, no retries yet | Can retry |
| ORD-B | Payment failed | Exhausted allowed number of retries | Cannot retry |
| ORD-C | Payment failed | Most recent attempt exceeded allowed time window | Cannot retry |

If the system only stores and checks `status = PAYMENT_FAILED`, it cannot distinguish the three cases above. Business rules need additional history data such as `retryCount`, `lastAttemptAt`, or recorded payment events.

### 1.2. An Event Sequence Is Not an Arbitrary List of States

A transition sequence is a series of events processed in order on an object. Each event is evaluated in the context of the state and history at that point in time. For example, `Submit → PaymentFailed → Retry → PaymentSucceeded` describes a meaningful path. Reversing the order to `PaymentSucceeded → Submit` may be an invalid sequence.

When writing tests, record the initial state, events in sequence, conditions for each step, and state/results after each step. Recording only initial and final states can mask defects occurring mid-sequence.

## 2. Modeling History That Affects Rules

History only needs to be modeled at a level sufficient to express business rules. Some systems store all events; some store current state plus a few counters or timestamps; some combine both.

### 2.1. Common Types of History Information

| Information | Example | Rules That May Depend on It |
|---|---|---|
| Execution count | `retryCount = 2` | Limits on retries or resubmissions |
| Event timestamp | `lastAttemptAt` | Cooldowns, deadlines, lockout durations |
| Prior state | `previousStatus = REJECTED` | Recovery workflows or additional approval requirements |
| Acting actor | Creator, approver, revoker | Segregation of duties, no self-approval |
| Prior outcome | Success, failure, rejected | Selecting next step or processing branch |
| Processed events | Callback ID or idempotency key | Preventing duplicate processing and double effects |
| Object version | `version = 7` | Detecting stale updates or concurrency conflicts |
| Reasons and evidence | Rejection reason code, supplemental docs | Governing resubmission conditions or compliance checks |

Not every history field needs to be stored directly on the object. Events can be stored in a separate table, domain event log, or audit system. What matters is that data used to decide transitions comes from a reliable source, is updated consistently, and can be queried during testing.

### 2.2. History Can Be Represented by Counters or Events

For the rule "may retry up to two times," the system might store `retryCount`. This is simple and efficient for condition checks. However, a counter does not tell when each attempt occurred, who requested it, or what result was received. If rules require time-window limits, transaction investigation, or audit reporting, event history must also be stored.

An event record typically contains fields such as:

- Object identifier and event identifier.
- Event type and schema version.
- Business occurrence timestamp and system receipt timestamp.
- Actor or system emitting the event.
- Data needed to interpret the outcome, such as transaction ID and verification result.
- Correlation ID, request ID, or deduplication key.

Some architectures use event sourcing: current state is rebuilt by sequentially applying stored events. Other systems use a current-state model as the primary source and store audit logs for trail tracking. When designing tests, understand the actual architecture to know which source governs state and which serves only investigation.

### 2.3. Distinguishing Business History from Audit Logs

Business history holds data that processing rules may need to use, such as payment retry count or latest submission timestamp. Audit logs record who did what, when, on which object, and with what result for traceability. Both data types may share infrastructure, yet their purposes differ.

Do not assume a log line displayed in the UI suffices as the basis for business decisions. Audit logs may be delayed, stored in another system, or subject to separate retention policies. If a transition depends on history, identify the official data source, consistency model, update timing, and how missing history data is handled.

## 3. Transition Models That Account for History

A simple state machine determines transitions from current state and event. When history affects decisions, the model can be extended with context variables such as counters, timestamps, or processed flags. This is commonly called an extended state machine.

Example illustrative payment rules:

- Order starts in `Draft` with `retryCount = 0`.
- Upon valid submission, transitions to `Pending Payment`.
- Upon payment failure, transitions to `Payment Failed`.
- From `Payment Failed`, the user may retry up to two times within 30 minutes of the most recent failure.
- Each accepted retry increments `retryCount` by one and creates a new payment request.
- When `retryCount = 2`, subsequent retry requests are rejected.
- A valid success callback is recorded only once per transaction.

The model can be outlined as follows:

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> PendingPayment: Submit [valid]
    PendingPayment --> PaymentFailed: PaymentFailed
    PaymentFailed --> PendingPayment: Retry [retryCount < 2 and within 30m]
    PaymentFailed --> PaymentFailed: Retry [retryCount >= 2 or expired] / reject
    PendingPayment --> Paid: PaymentSucceeded [verified and not processed]
    Paid --> Paid: DuplicatePaymentSucceeded / no-op
```

Here, the same `PaymentFailed` state can permit or reject `Retry` depending on `retryCount` and time. Thus, testing the `PaymentFailed → PendingPayment` transition once is not enough; you must test history values on both sides of the guard condition.

### 3.1. Specifying History-Dependent Guards

A guard should be written as a verifiable condition. For example:

`retryAllowed = (retryCount < 2) AND (currentTime <= lastFailureAt + 30 minutes)`

When the condition is true, the transition is permitted and the system updates counters and history. When false, state and attempt counts must not change, and no new payment request may be created.

Clarify details prone to misinterpretation:

- Does `retryCount` count only retries or total payment attempts, and starting from when?
- Is the 30-minute window measured from the latest failure, the first failure, or order creation?
- At the exact expiration boundary, is the request still accepted?
- Does the counter increment when the user clicks the button, when the system accepts the request, or when the payment gateway actually receives the transaction?
- If a request times out yet the payment gateway received it, how is the next attempt handled?

These questions must be answered in requirements before locking expected results. Otherwise, tests may run cleanly yet verify a wrong interpretation.

## 4. Transition Sequence Coverage Levels

The sequence space can be huge, especially when workflows contain loops like retries, reopenings, or application updates. Testing every sequence is not always possible. Select coverage criteria and bound path lengths based on risk.

| Criterion | Meaning | Example |
|---|---|---|
| State coverage | Each state is reached at least once | Reach `Draft`, `Pending Payment`, `Payment Failed`, `Paid` |
| Transition coverage | Each allowed transition is executed at least once | Test submit, fail, retry, and payment success |
| Transition-pair coverage | Each consecutive transition pair is tested | Fail → retry; retry → fail; retry → succeed |
| Bounded path coverage | Key paths up to a bounded length are tested | Sequences up to 3 attempts or 4 approval steps |
| Loop coverage | Loops are tested at representative iteration counts | 0 times, 1 time, maximum, and exceeding maximum |
| History/guard coverage | Valid and invalid history-condition classes are tested | `retryCount` below limit, at limit; before and after timeout |
| Event-order coverage | Risky event orders are tested | Success callback arriving before or after failure callback |

State coverage does not guarantee transition coverage. Transition coverage does not guarantee all transition pairs or longer sequences. When loops exist, full path coverage can be infinite; hence bounded paths, loop boundaries, and representative sequences must be used.

### 4.1. Choosing Sequence Length by Risk

A practical approach is testing:

- The shortest sequence reaching each state.
- Each critical transition and consecutive transitions prone to defects.
- Loops at zero iterations, one iteration, at limit, and beyond limit.
- Sequences with recovery, cancellation, resubmission, or rollback branches.
- Sequences where a late event could alter an already-progressed state.

For example, if policy permits two retries, check state after the first retry, after the second retry, and upon submitting a third request. Testing only one retry will miss a bug where `retryCount < 2` was mistakenly written as `retryCount <= 2`.

## 5. Testing History Effects

To verify a rule genuinely depends on history, keep the current state identical while preparing two different histories. Then send the same event and compare outcomes. This is an effective way to catch a system looking only at current state.

Examples:

| Test | Current State | Prepared History | Event | Expected Result |
|---|---|---|---|---|
| HIST-01 | Payment failed | `retryCount = 0`, within time limit | Retry | Accept, increment counter, and create new request |
| HIST-02 | Payment failed | `retryCount = 2`, within time limit | Retry | Reject, keep state and counter unchanged |
| HIST-03 | Payment failed | `retryCount = 0`, past 30 minutes | Retry | Reject per time limit |

These three tests share the same current state yet yield different outcomes due to history. They directly verify that guards use history data properly.

### 5.1. Testing Counter and Time Boundaries

If a rule sets `maxRetries = 2`, test values `0`, `1`, `2`, and `3` under reachable conditions. If the time limit is 30 minutes, test right before the limit, at the exact boundary, and right after the limit. Fix time zones and clock sources in the test environment so results are reproducible.

Avoid editing counters directly in the database if doing so bypasses system invariants. When possible, generate history through real workflow events. If seeding data to reach a long history is necessary, verify that state, counters, and event logs are mutually consistent.

### 5.2. Testing Actor History

Some rules depend on who performed a prior step. For example, a requester cannot self-approve; someone who rejected an application cannot be the final approver; a delegate has authority only during the delegation period. Tests must hold state and record data constant while changing the actor in history to verify access decisions.

### 5.3. Testing Duplicate Events and Idempotency

An event may be sent multiple times due to timeouts, network-layer retries, or external callbacks. If the same event has already been processed, receiving it again must produce defined behavior: ignore, return prior result, or log the resend without re-executing business effects.

Tests must check both state and side effects: transaction count, charge count, notification count, history record count, and resource issuance count. An unchanged final state is not enough to prove idempotency if side effects still executed twice.

### 5.4. Testing Late or Out-of-Order Events

Suppose a `PaymentSucceeded` callback is processed first, and an older `PaymentFailed` callback arrives later. The old event must not automatically revert the paid order back to a failed state. Likewise, a success callback arriving after order cancellation must follow late-transaction policy—such as reconciliation or refund—rather than arbitrarily overwriting state.

To test this, prepare explicit transaction IDs, versions, or event timestamps. Send events in the chosen order and verify the system compares identifiers, versions, or business ordering properly. Do not rely on event receipt time on the receiving machine as the sole proof of order if integrations can deliver with delays.

## 6. History, Recovery, and Rollback

Many workflows have recovery steps after failure. A recovery action may create a new path, yet it does not necessarily erase old history. For example, a rejected application that is resubmitted may retain the prior rejection for auditing while starting a new approval round.

When designing tests, determine:

- Is old history retained or not?
- Does the new processing round get a separate identifier or version?
- Are counters reset or accumulated across recovery?
- Can already-executed actions be undone, or is a compensating action required?
- Do permissions and guards change in the new round?
- Do reports and audit logs distinguish the prior round from the new round?

For example, when a paid order is refunded, the system should not delete the original payment transaction. Instead, it records an additional refund transaction and links the two transactions. Current state may be `Refunded`, yet history must reflect both the initial payment and the refund. Tests need to verify net amounts, transaction counts, linkage, and that a second refund cannot exceed the permitted amount.

## 7. Example of Sequence-Based Test Design

Suppose the payment rules in Section 3 apply: at most two retries within 30 minutes of the latest failure; success callbacks must be verified and processed only once. The table below illustrates key sequences:

| Test ID | Event Sequence | History / Condition | Expected Result |
|---|---|---|---|
| SEQ-01 | Create order → Submit → Payment succeeds | No retries yet | Order moves from Draft to Pending payment then Paid |
| SEQ-02 | Create order → Submit → Fail → Retry → Succeed | Initial `retryCount` equals 0 | Retry accepted; counter increments by 1; payment success recorded |
| SEQ-03 | Submit → Fail → Retry → Fail → Retry → Fail → 3rd retry | Used both allowed retries | Order is in Payment failed; 3rd retry is rejected |
| SEQ-04 | Submit → Fail → Wait over 30 minutes → Retry | Counter still below limit | Retry rejected due to expired window |
| SEQ-05 | Submit → Fail → Retry → Duplicate success callback | Same event/transaction ID | Only one transaction and one set of side effects recorded |
| SEQ-06 | Submit → Succeed → Old failure callback arrives late | Failure event has older version | Order stays Paid; old event ignored or handled per policy |
| SEQ-07 | Submit → Cancel → Success callback arrives late | Order already cancelled before callback arrives | Does not auto-overwrite state; handles reconciliation per confirmed rules |
| SEQ-08 | Submit → Fail → Retry right at expiration boundary | Time guard at 30-minute boundary | Result matches inclusive or exclusive boundary rule |
| SEQ-09 | Submit → Fail → Two concurrent retry requests | Only one retry attempt remains | Only one request accepted; counter and transaction do not increment twice |
| SEQ-10 | Submit → Fail → Retry → Fail → Retry → Fail → Recover via support channel | History has two retries | Support workflow does not erase old history; new action has separate trail |

These tests cover happy paths, loop limits, time limits, duplicate events, out-of-order events, and concurrency. In real tests, record specific timestamps, time zones, transaction IDs, state after each event, and effects to count. Example rules must be replaced with product-approved policies.

## 8. Data Preparation and Sequence Test Execution

Sequence tests easily become flaky if they depend on real clocks, external services, or leftover data from prior runs. Design controlled preparation and cleanup:

1. **Create a separate object per test:** use fresh identifiers or isolated fixtures so history from another test does not alter outcomes.
2. **Explicitly document initial history:** describe events that already occurred, counters, timestamps, and current state.
3. **Control time:** use mock clocks or fixed timestamps when testing timeouts, deadlines, and wait windows.
4. **Control external systems:** use stubs or sandboxes capable of returning success, failure, duplicate, and delayed callbacks per scenario.
5. **Verify after each step:** check state, history, counters, and side effects after every event, helping pinpoint the exact failing step.
6. **Clean up data safely:** close or remove fixtures per environment policy; prevent background events from affecting the next test.
7. **Save evidence:** record object ID, event ID, correlation ID, timestamps, and outcomes for reproducibility.

If seeding a complex history state is needed, use supported fixtures or test admin APIs. Avoid directly updating a single status column without updating related counters and events, as inconsistent data can produce false results.

## 9. Traceability and Sequence Coverage Assessment

Each sequence test must link to the rule or transition it verifies. Beyond standard test case fields, record:

| Field | Content |
|---|---|
| History fixture | Initial history, counters, actors, and timestamps |
| Event sequence | Ordered list of events and accompanying data |
| Checkpoint | State, history, and side effects to check after each step |
| History guard | Conditions based on counts, time, actors, or prior outcomes |
| Expected path | Expected transitions in order |
| Idempotency / ordering | Deduplication keys, versions, or stale-event handling rules |
| Evidence | Event logs, audit logs, persisted data, transactions, and correlation IDs |

When reporting, do not merely state "tested state transitions." Clearly state which state coverage, transition coverage, transition-pair coverage, bounded path, or loop boundaries were achieved. For history-dependent rules, list tested condition classes such as `retryCount = 0`, `retryCount = max`, `retryCount > max`, before/at/after deadline timestamps, and different actors.

One test can traverse multiple transitions, yet it contributes only to the pairs or paths that genuinely appear in that sequence. When there are multiple branches or loops, maintain a traceability matrix linking requirements, transitions, test sequences, and execution evidence.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only current state | Misses rules dependent on prior counts, times, or actors | Prepare different histories for the same state |
| Testing only one loop iteration | Misses defects at maximum or beyond-maximum limits | Test 0, 1, max, and max + 1 iterations |
| Not recording state after each step | Hard to find which transition failed in a long sequence | Place checkpoints after critical events |
| Using real clocks in timeout tests | Tests depend on run timing and become flaky | Freeze or mock the clock |
| Checking only state after duplicate callbacks | Side effects might still happen twice | Count transactions, notifications, and side effects |
| Letting stale events overwrite newer states | Workflows regress or data conflicts | Check event version, sequence, or ordering rules |
| Seeding state while ignoring related history | Inconsistent fixtures, skewed test results | Build history through business flows or seed all related data consistently |
| Deleting history during recovery | Loses trail and breaks audit rules | Retain old history, create new processing round or compensating events |
| Trying to cover unbounded sequences | Test count grows infinitely when loops exist | Use transition-pair, bounded path, loop boundary, and risk prioritization |

## 11. Process for Designing Transition Sequence Tests

1. **Identify workflow and states:** list states, events, valid transitions, and prohibited transitions.
2. **Find history-dependent rules:** identify counters, timestamps, actors, prior outcomes, processed events, or versions affecting decisions.
3. **Specify guards and invariants:** write permit/reject conditions, side actions, and invariants that must hold after every step.
4. **Select representative sequences:** cover happy paths, failure branches, recovery, loops, boundaries, and late arrivals.
5. **Hold state constant, vary history:** create different fixtures to prove history genuinely affects outcomes.
6. **Test history boundaries:** test before, at, and after count or time limits; test different actors and prior outcomes.
7. **Test consistency and concurrency:** send duplicates, out-of-order, or concurrent events; verify idempotency, versioning, and side effects.
8. **Prepare reproducible environments:** control clocks, external services, fixtures, event IDs, and data cleanup.
9. **Trace and report:** link sequences to requirements, transitions, guards, coverage criteria, and evidence.

Before finalizing, check:

- Do any rules depend on whether an event has previously occurred?
- Can the same current state with different histories lead to different outcomes?
- Are counters, timestamps, and actors updated at the right time and consistently?
- Have loops been tested at 0, 1, maximum, and beyond maximum?
- Have duplicate, late, out-of-order, and concurrent events been tested?
- Are state, history, and side effects verified after each step?
- Are fixtures reproducible and independent of other tests' data?
- Have sequence coverage and remaining bounds been clearly reported?

## 12. Conclusion

Testing transition sequences verifies how an object progresses across multiple steps, while testing history effects verifies whether prior occurrences are used accurately when deciding subsequent actions. The same current state can require different outcomes when attempt counts, deadlines, actors, or prior results differ.

Model meaningful history data, clearly specify guards and invariants, select sequences by transition-pair, bounded path, and loop boundary, and test duplicate, late, and concurrent events. When tests clearly record initial history, event order, checkpoints, and evidence, the team can uncover defects that emerge only after multiple steps and accurately trace their root causes.
