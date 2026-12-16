# Late, Out-of-Order, or Replayed Events

Within **VALIDATION_TESTING_TEST_DESIGN**, an asynchronous system may receive the same event multiple times, receive an event after state has already changed, or receive events in an order differing from business order. A consumer that handles each individual message accurately can still produce a wrong final state if it ignores timing, versions, and processing history.

Testing these scenarios requires modeling how the system reacts to late events, out-of-order events, and replayed/redelivered events. Tests must specify which events still apply, which are ignored or buffered, how previously computed states are corrected, and what conditions guarantee a side effect never runs twice.

This lesson presents how to design tests for event-driven and asynchronous workflows: distinguishing event time from processing time, understanding delivery semantics, handling duplicates and sequence gaps, using idempotency/versioning, defining watermarks and allowed lateness, testing retries/dead-letter queues, and building deterministic tests using clocks, barriers, and event recorders.

## 1. Why Do Events Not Always Arrive in Order?

In simple synchronous systems, one call normally finishes before the next starts. In asynchronous systems, producers, brokers, networks, and consumers operate independently. An event generated earlier can arrive after an event generated later.

Common causes:

- Network delays or retries causing older messages to arrive late.
- Consumers processing multiple partitions or messages in parallel.
- Messages redelivered after a consumer processed them without acknowledging.
- Brokers redelivering messages after a consumer restart.
- Producers retrying after timeouts even though the initial publish succeeded.
- Multiple producers emitting events affecting the same aggregate.
- Batches, buffers, or stream processors grouping data into windows.
- Historical replays running concurrently with live event streams.
- Clock skew between machines or timestamps generated at different stages.

Therefore, never assume message arrival order matches business occurrence order. Contracts must specify which ordering is guaranteed, the scope of that guarantee, and how consumers handle broken ordering.

## 2. Distinguishing Event Time, Processing Time, and Ingestion Time

Three timestamps are commonly used in event processing:

| Timestamp | Meaning | Question Answered |
|---|---|---|
| Event time | Time the event occurred per the business source | When did it actually happen? |
| Processing time | Time the consumer processed the event | When did the system process the message? |
| Ingestion time | Time the system/broker received the event | When did the event enter the pipeline? |

For example, a sensor records temperature at 10:00, loses connectivity, and transmits at 10:07. Event time is 10:00, ingestion time may be 10:07, and processing time may be 10:08.

If a report buckets temperatures by when the consumer received them, the reading lands in the wrong time slot. If the system uses event time, it needs a policy for late data and may need to update results of previously computed windows.

### Do Not Use Timestamps as Absolute Ordering

Timestamps can:
- Have coarse precision such as seconds or milliseconds.
- Collide across multiple events.
- Originate from skewed clocks.
- Be shifted by clock synchronization.
- Reflect client send time rather than transaction commit time.

Whenever business ordering matters, use sequence numbers, aggregate versions, offsets, or a well-defined ordering mechanism. Timestamps help analyze timing, yet are not always reliable proof of which event is newer.

## 3. Distinguishing Late, Out-of-Order, and Duplicate Events

These three cases can appear together, yet require separate tests:

| Type | Definition | Example |
|---|---|---|
| Late event | Event arrives after the expected time or after its window was already processed | 10:00 reading arrives at 10:07 |
| Out-of-order event | Event arrives ahead of an event preceding it in business order | Version 8 arrives before version 7 |
| Duplicate/replayed event | The same event is delivered or processed again | Event ID E42 received twice |

A late event is not necessarily a duplicate. An out-of-order event is not necessarily late in absolute wall-clock time. Duplicates can arrive immediately or days later due to replay.

Test cases should specify:
- Event ID.
- Related aggregate or entity.
- Event time.
- Sequence/version if applicable.
- State prior to receipt.
- History of already-applied events.
- Actual delivery order.
- Expected state and side effects.

## 4. Identifying Delivery Semantics

Brokers and producers provide varying delivery guarantees. Tests must match the system's actual semantics.

### At-Most-Once

Messages are delivered at most one time. Messages can be lost if failures happen at unfortunate moments. Tests must verify whether the system accepts potential loss or includes supplementary mechanisms to detect and recover.

### At-Least-Once

Messages are redelivered until acknowledged or retry policies exhaust. Duplicates are normal. Consumers must tolerate receiving the same event multiple times.

### Exactly-Once

Some platforms offer exactly-once mechanisms within a bounded scope, such as inside a single transaction or pipeline. That does not automatically guarantee external side effects happen only once. Calling external HTTP providers, sending emails, or updating another system can still duplicate unless idempotency exists at that boundary.

Do not rely merely on a broker's "exactly-once" label. Verify the protected scope, commit/offset states, and side effects outside the transaction.

## 5. Defining the Consumer Contract

Before writing tests, clarify what the consumer must do for each event class:

- New and valid event: apply.
- Already-processed duplicate: skip or return existing result.
- Event older than current version: ignore, record audit, or compensate per rules.
- Event with a sequence gap: wait, retry, request sync, or quarantine.
- Event arriving past watermark: update results, emit correction, or reject per policy.
- Invalid event: reject cleanly or route to DLQ.
- Temporarily unprocessable event: retry per policy.

A thorough contract specifies both data state and side effects. For example, a duplicate payment event must leave the payment record unchanged, emit no extra `OrderPaid` event, and send no extra receipt.

## 6. Using Event IDs to Detect Duplicates

An Event ID is the stable identifier of a logical event. If a producer retries the same event, its ID should stay identical. Consumers can store processed IDs or use an inbox/deduplication table.

Example structure:

~~~json
{
  "eventId": "evt-1042",
  "eventType": "PaymentCaptured",
  "aggregateId": "order-73",
  "aggregateVersion": 8,
  "occurredAt": "2026-12-10T10:00:00Z",
  "payload": {
    "paymentId": "pay-18",
    "amountMinor": 125000
  }
}
~~~

This is an illustrative example. Actual contracts must define format, uniqueness scope, and event ID generation.

### Basic Duplicate Test

Given:
- Order is in state `PENDING_PAYMENT`.
- Event `evt-1042` has not been processed.

When:
- Consumer receives `evt-1042` the first time.
- Consumer receives the exact same `evt-1042` a second time.

Then:
- Payment is recorded exactly once.
- Order transitions state exactly once logically.
- Only one required unique side effect occurs, e.g., one receipt request.
- Event is marked processed per contract.

Do not merely assert the consumer returned success the second time. Re-read state and count observable side effects.

## 7. Distinguishing Event Identity from Business Idempotency Keys

An Event ID identifies a logical message. A business idempotency key identifies a business operation needing duplicate protection. These two values can differ.

For example, two distinct event IDs might represent the same payment request because a producer re-emitted it with a new ID. Deduplicating solely by event ID would still charge twice. Consumers must know which business key identifies the payment action, such as `paymentIntentId` or the original request's idempotency key.

Tests should cover:
- Same event ID, same payload.
- Same event ID, different payload.
- Different event IDs, same business operation ID.
- Same business key across different aggregates or tenants if allowed by scope.
- Same key after deduplication TTL expires if TTL exists.

Expected results must match the contract. For instance, same event ID with different payload may be treated as conflicting data and routed to a DLQ rather than silently ignored.

## 8. Atomically Persisting Processed Markers

A consumer typically updates business state and records the processed event ID. If these two writes are not atomic, anomalies occur:

- Order updates successfully without saving event ID; broker redelivers and consumer applies it again.
- Event ID saves successfully while order update fails; redelivery gets skipped even though business work never finished.

When both business data and inbox/dedup records reside in the same database, persist them in one transaction:

~~~text
BEGIN
  check whether eventId already exists
  apply business state change
  insert processed-event record
COMMIT
ACK message
~~~

If the transaction rolls back, neither state change nor processed-event record commits. If commit succeeds but ACK fails, the message may be redelivered and the consumer recognizes it as a duplicate.

Tests should inject faults at points around the transaction:
- Before updating business state.
- After updating state but before writing inbox.
- After writing inbox but before commit.
- After commit but before ACK.

At each point, query via a fresh connection and verify business state and processed-event records stay consistent.

## 9. Handling Out-of-Order Events via Sequences or Versions

When an aggregate emits ordered events, sequences/versions let consumers detect before-and-after relationships.

Example:

| Event | Aggregate version | Meaning |
|---|---:|---|
| OrderCreated | 1 | Order created |
| ItemAdded | 2 | Item added |
| PaymentCaptured | 3 | Payment recorded |
| OrderShipped | 4 | Order shipped |

If a consumer already applied version 4 and then receives version 2, it recognizes an older event. Whether to skip it depends on the model:
- If events are full state snapshots, older versions can usually be skipped.
- If events are cumulative deltas, skipping an older version loses data if version 2 was never applied.
- If versions have a gap, the consumer must identify which events are missing.

Never apply one blanket "skip lower versions" rule to every event type. Know whether payloads are snapshots or deltas and what the contract dictates.

## 10. Distinguishing Snapshot Events from Delta Events

A snapshot describes full state at a version. A delta describes a change to apply atop prior state.

| Characteristic | Snapshot | Delta |
|---|---|---|
| Content | Full state or sufficient to replace | A single change relative to prior state |
| Receiving older version event | Usually safe to ignore if newer snapshot exists | May lose updates if skipped without ever applying |
| Receiving newer version with missing intermediate version | Can replace state if snapshot is self-contained | Requires gap recovery or replay |
| Example | `OrderStateUpdated` with full order state | `InventoryDecremented` with delta quantity |

Tests must state the event type and expected state. For example, if version 5 is a full snapshot, the consumer may apply version 5 without seeing version 4 if permitted by contract. If version 5 is a delta, clarify whether delta 4 is required to compute accurate state.

## 11. Handling Sequence Gaps

A sequence gap occurs when a consumer receives version 12 while current version is 10 and version 11 has not yet been applied.

Common strategies:
- Buffer version 12 and wait for version 11.
- Retry or ask the broker to redeliver.
- Fetch the latest snapshot from the source of truth.
- Request the producer to replay the missing range.
- Place the aggregate into a reconciliation-needed state.
- Reject and move message to DLQ past a threshold if unrecoverable.

Choose the strategy matching latency, completeness, and audit requirements. Never wait indefinitely, because an event might be permanently lost.

### Testing Sequence Gaps

Initial state:
- Current aggregate version is 10.

Input:
- Event version 12 arrives before version 11.

Possible expected outcomes:
- Version 12 is buffered; state stays at version 10.
- When version 11 arrives, consumer applies 11 then 12.
- Final state has version 12 with accurate mutations.

If the contract uses snapshot recovery:
- Consumer fetches snapshot version 12.
- State is replaced with the snapshot.
- Event version 11 arriving later is treated as stale.

Tests must distinguish these two policies rather than asserting only the final version.

## 12. Late Events in Stream and Window Processing

Stream processors often group events into time windows:
- Tumbling windows: fixed-size, non-overlapping windows.
- Sliding windows: moving windows that may overlap.
- Session windows: windows bounded by inactivity gaps.

An event whose event time belongs to an already-closed window can arrive after the window's output was emitted. The system needs an allowed lateness policy.

For example, the 10:00–10:05 window had a total of 20 transactions. A transaction occurring at 10:03 arrives at 10:08. The system may:
- Recompute and update window output.
- Emit a correction/retraction event.
- Record the late event separately for reconciliation.
- Drop it past the published lateness limit.

Tests must define the initial result, the post-late-event result, and whether corrections emit.

## 13. Watermarks and Allowed Lateness

A watermark estimates event-time progress: the system believes most events earlier than that timestamp have arrived. A watermark does not prove no older events remain.

Allowed lateness defines how long the system keeps accepting late events after the watermark passes the window.

Example:
- Window: 10:00–10:05.
- Watermark: 10:07.
- Allowed lateness: 3 minutes.
- Event time 10:04 arriving at processing time 10:08: may be accepted.
- Event time 10:04 arriving at processing time 10:12: may be dropped or routed to reconciliation per policy.

Exact anchors must be clarified: is lateness measured from end-of-window, watermark, or first emission time? Stream processing frameworks carry distinct semantics; tests must use the system's exact definition.

### Lateness Test Matrix

| Case | Event time | Processing arrival | Expected |
|---|---|---|---|
| In order | Inside window | Before window closes | Included |
| Late within allowed lateness | Inside old window | Within limit | Update/correction per contract |
| Right at lateness boundary | Inside old window | Exactly at deadline | Per inclusive/exclusive rule |
| Overdue | Inside old window | Past deadline | Drop or reconcile |
| Future timestamp | Beyond current watermark | Arrives early | Handle per future-skew policy |

Do not use real wall-clock time to test these boundaries. Use a test clock or virtual time to advance watermarks and processing time deterministically.

## 14. Late Events in State Machines

For stateful aggregates, an older event may arrive after a newer state transition.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Paid
    Pending --> Cancelled
    Paid --> Shipped
    Paid --> Refunded
    Shipped --> Delivered
~~~

Suppose `OrderShipped` was applied, and `PaymentCaptured` arrives late. The consumer must not blindly revert state from `SHIPPED` to `PAID` if doing so breaks invariants. It must inspect version, current state, and event semantics.

Tests should cover:
- Events valid for the current state.
- Older events arriving after newer transitions.
- Events invalid in all states.
- Events arriving after cancellation or refund.
- Two competing events attempting to transition the same aggregate.

Expected behavior may be ignoring the stale event, logging an audit entry, raising an alert, or triggering reconciliation. Avoid turning every invalid event into an infinite retry loop.

## 15. Distinguishing Stale Events from Invalid Events

A stale event was once valid yet is outdated relative to current state. An invalid event violates the contract or cannot apply in any valid state.

Example:
- Version 6 arriving after version 8 was applied: likely stale.
- `PaymentCaptured` referencing a non-existent order: invalid data or missing order-creation event.
- `OrderShipped` before payment: out-of-order or business rule violation.

Consumers must classify:
- Stale and superseded: safely ignore and record metric.
- Missing predecessor: wait or request recovery.
- Invalid payload/schema: reject or route to DLQ.
- Business violation: handle per policy, potentially requiring investigation.

Tests must assert the exact handling category, not merely that the message disappeared from the queue.

## 16. Retries and Redelivery

Retries fit transient faults such as network unavailability, database deadlocks, or provider timeouts. However, retries do not solve duplicates, out-of-order delivery, or permanent data errors.

Retry policies should define:
- Which errors are retryable.
- Maximum attempts.
- Fixed or exponential backoff.
- Whether jitter applies.
- Total retry time cap.
- ACK/NACK or visibility timeout behavior.
- Conditions for routing to a DLQ.
- How side effects are protected from duplication.

### Exponential Backoff

An illustrative retry schedule:

~~~text
delay(attempt) = min(maxDelay, baseDelay * 2^attempt)
~~~

Jitter can spread out retries across multiple consumers. Tests should not wait in real time; inject a scheduler or clock to verify retry schedules and invocation counts.

### Retries Must Not Loop Forever on Permanent Errors

Schema errors, missing required fields, or inherently invalid events rarely fix themselves via retries. Tests should verify these errors are classified and sent to a DLQ or quarantine per contract.

## 17. Dead-Letter Queues and Quarantine

A DLQ stores messages that cannot be processed after exhausting retries or due to non-retryable errors. Quarantine can isolate events needing manual review or reconciliation.

DLQ tests must verify:
- Messages route cleanly after retry thresholds.
- Original payloads and required metadata are preserved.
- Failure reason, exception class, or error code is attached.
- Event ID, correlation ID, aggregate ID, and version are preserved.
- Messages are not retried infinitely.
- Reprocessing from the DLQ has clear procedures and access controls.

Do not merely assert the main queue is empty. Inspect the DLQ or management API to confirm the artifact is investigable and recoverable.

## 18. Historical Replay and Projection Rebuilds

Replay re-runs old events to rebuild projections or repair data. This differs from natural redelivery, even though both present previously seen events to consumers.

Replay requires specifying:
- Start and end boundaries (offset, timestamp, or event ID).
- Which projections are reset before replay.
- Whether it runs concurrently with live traffic.
- How event IDs and business idempotency behave.
- Whether external side effects are suppressed or deduplicated.
- How to cut over from replay to live without gaps or duplicates.

A projection rebuild may wipe projection state and reconstruct it from the event log. In that case, deduplication stores must also be reset or rebuilt accordingly. Keeping the old inbox while wiping the projection causes the consumer to skip every event needed for reconstruction.

### Testing Replay

1. Create a deterministic sequence of events.
2. Run the consumer to build the initial projection.
3. Reset projection and processing markers per rebuild policy.
4. Replay the exact event sequence.
5. Compare the new projection against expected output.
6. Verify emails, charges, or external side effects do not fire again if replay is strictly for rebuilding read models.

If replay intentionally re-emits side effects, require a dedicated contract and safeguards; never assume replay is harmless.

## 19. Reconciliation When Events Are Missing or Unorderable

When a consumer cannot recover ordering from sequences, reconciliation against the source of truth may be needed:
- Read current aggregate snapshot.
- Compare version/sequence.
- Recompute the projection.
- Log discrepancies.
- Emit corrections or request missing replay ranges.

Reconciliation tests should intentionally create corrupted/stale state, run reconciliation, and verify:
- Final state matches the source of truth.
- Side effects are not duplicated.
- Discrepancies are recorded.
- Re-running reconciliation does not corrupt state.

Reconciliation can run periodically, though it should not replace routine event controls. Test both discrepancy detection and repair capabilities.

## 20. Designing Test Cases with Given–When–Then

An event test should specify:

- Given: initial aggregate state, version, already-processed events, clock, and watermark.
- When: delivery order, delivery timing, and retries/replays.
- Then: final state, ACK/DLQ disposition, side effects, and metrics.

Template:

~~~text
Test ID: EVT-ORDER-OUT-OF-ORDER-003

Given:
  Order version = 5, status = PAID.
  Event version 7 is not yet processed.

When:
  Consumer receives version 7 before version 6.
  Consumer later receives version 6.

Then:
  Behavior follows the declared gap policy.
  Final projection has version 7.
  Each business transition is applied at most once.
  No duplicate notification is emitted.
~~~

Adapt this template to snapshot vs. delta semantics and your system's gap policy. If event version 7 is a delta, you cannot assume immediate application.

## 21. Ordering and Replay Test Matrix

For a given aggregate, construct diverse arrival sequences:

| Case | Arrival Order | Objective |
|---|---|---|
| O1 | 1, 2, 3 | Standard flow |
| O2 | 2, 1, 3 | Older event arrives late |
| O3 | 1, 3, 2 | Sequence gap then gap filled |
| O4 | 1, 2, 2, 3 | Consecutive duplicate |
| O5 | 1, 2, 1, 3 | Replay of older event |
| O6 | 3, 2, 1 | Completely reversed order |
| O7 | 1, 3, 3, 2, 2 | Gap combined with duplicates |
| O8 | 1, 2, restart, 2, 3 | Redelivery after restart |

For each sequence, expectations depend on snapshot vs. delta semantics, delivery guarantees, and policy. Never reuse one generic expectation across every aggregate type.

Beyond final state, verify:
- Which events are marked processed.
- Which events remain pending/buffered.
- Count of external side-effect invocations.
- Retry counts and DLQ entries.
- Committed versions/offsets.
- Late/duplicate/out-of-order metrics if operationally required.

## 22. Deterministic Async Testing with Virtual Time

Tests must not depend on machine wall-clock execution speed. Use:
- Fake clocks or virtual schedulers.
- Controlled executors to dictate task order.
- Barriers/latches to synchronize consumers and producers.
- In-memory or test brokers with controllable delivery.
- Event recorders to inspect outputs.
- Test-runner timeouts as safety bounds, never sleeps as synchronization.

Example pseudocode:

~~~ts
test("late event updates the open window within allowed lateness", async () => {
  const clock = new VirtualClock("2026-12-10T10:00:00Z");
  const sink = new RecordingSink();
  const processor = createProcessor({ clock, sink, allowedLatenessMs: 180000 });

  await processor.accept(eventAt("10:02:00", "reading-1"));
  clock.advanceTo("2026-12-10T10:08:00Z");
  await processor.accept(eventAt("10:03:00", "reading-2"));

  expect(sink.latestWindowTotal()).toBe(expectedTotal);
  expect(sink.corrections()).toHaveLength(1);
});
~~~

This is illustrative pseudocode. Clock, processor, and sink APIs depend on the actual framework. The key point is that tests drive time deliberately and observe corrections.

### Why Do Sleeps Weaken Tests?

Sleep merely tells a thread to pause. It does not guarantee the message reached the broker, the consumer processed it, or the transaction committed. Slow CI causes failures; fast CI races right past bugs without reproducing them.

Replace sleeps with meaningful signals:
- Await acknowledgement.
- Await consumer checkpoint.
- Await event recorder receiving the target event.
- Await barrier reaching required participants.
- Advance virtual time.

## 23. Testing Offset and ACK Boundaries

Consumers usually ACK or commit offsets after processing. Ordering between business commit and ACK dictates redelivery risks:

### ACK Before Persisting Data

If a consumer ACKs and crashes before committing business state, the message disappears from the stream even though business work was never saved.

### Persist Data First, ACK Later

If business commit succeeds yet ACK fails, the broker redelivers the message. Consumers must deduplicate or remain idempotent.

### Transactional Consume

Some broker/database integrations bundle offset commits and state updates into one transaction or use outbox/inbox patterns. Tests must verify the actual transaction boundary rather than assuming two distinct systems are jointly atomic without explicit support.

Tests should simulate crashes at these points:
1. Before processing.
2. After processing but before business commit.
3. After business commit but before ACK.
4. After ACK.

Expectations:
- No confirmed business work is lost.
- No side effect applies twice on redelivery.
- Offsets/ACKs reflect true processing status per contract.

## 24. Testing Partition Ordering and Multiple Consumers

Some brokers only guarantee ordering within a single partition. If two events for the same aggregate land on different partitions, consumers may process them concurrently and out of order.

Tests must verify:
- Partition keys derive from aggregate IDs.
- Events for the same aggregate route to the same partition if required by contract.
- Different aggregates can still process in parallel.
- Consumer restarts/rebalances neither lose nor duplicate state.
- Offset commits obey processing order within a partition.

Do not assume global ordering across multiple partitions. When business logic requires per-aggregate order, partition keys and sequences must reflect that scope.

With consumers running concurrently inside a single partition, verify offset commits never advance past unprocessed earlier messages if sequential semantics are required. Tests should deliberately delay an earlier message behind a later message and inspect state and checkpoints.

## 25. Clock Skew and Untrusted Timestamps

Different producers can have skewed clocks. A later event may carry an earlier timestamp than a preceding event. Sorting solely by `occurredAt` breaks order.

Strategies:
- Use sequences issued by the authoritative source.
- Use aggregate versions.
- Use broker offsets within partitions.
- Use hybrid logical clocks if distributed ordering is needed.
- Record both `occurredAt` and `receivedAt` for investigation.
- Bound future skew and late arrival tolerances.

Tests should inject:
- Duplicate timestamps.
- Backward timestamps.
- Future timestamps past thresholds.
- Old event time with newer version.
- New event time with older version.

Expectations must align with the defined ordering authority. When sequence is authoritative, clock skew must never invert business order.

## 26. Schema Evolution and Replay Compatibility

Replays may run historical events through newer consumers. Schemas may have evolved:
- New fields with defaults.
- Deprecated older fields.
- New enum values unknown to older consumers.
- Changed data types.
- Expanded field semantics.

Tests should keep event fixtures across supported schema versions:
- Newer consumer reading older events.
- Consumer handling unknown fields per policy.
- Defaults applied accurately.
- Incompatible events rejected or sent cleanly to DLQ.
- Replays preserving intended business semantics.

Do not delete historical fixtures when releasing a new schema. They prove backward compatibility during replay.

## 27. Operational Observability: Metrics and Traces

Late, duplicate, and out-of-order events require observability to distinguish normal traffic from system faults. Useful metrics include:
- Late event counts bucketed by lateness.
- Duplicate/replay counts.
- Sequence gap counts and gap wait durations.
- Retry counts and DLQ counts.
- Consumer lag and processing latency.
- Emitted correction/retraction counts.
- Required reconciliation counts.

Traces/logs should preserve event ID, aggregate ID, version, partition/offset, correlation ID, and processing attempt. Avoid logging full payloads if they contain sensitive data.

Tests can assert metric increments for targeted scenarios, while avoiding fragile assertions on non-contract details like log ordering or stack trace text. Verify key metrics via recorders or test registries.

## 28. Complete Example: PaymentCaptured Arriving After OrderCancelled

Suppose an order is `PENDING_PAYMENT`. The user cancels the order, transitioning it to `CANCELLED` and emitting `OrderCancelled` version 5. A `PaymentCaptured` event version 4 arrives late afterward.

Before writing tests, clarify semantics:
- Does `PaymentCaptured` share the same aggregate sequence/version or belong to a separate payment aggregate?
- If the payment actually captured prior to cancellation yet the event arrived late, is a refund or reconciliation required?
- If payment happened after cancellation, is it a business error?
- Should `PaymentRefundRequested` be emitted?

This cannot be decided from message arrival order alone. Event time, provider transaction time, aggregate version, and real payment status may all matter.

### Illustrative Test Case

Given:
- Order `order-73` is in status `CANCELLED`, version 5.
- No payment capture has been recorded yet.
- Event `PaymentCaptured` carries payment ID `pay-18` with capture timestamp prior to cancellation, arriving late at the consumer.

When:
- Consumer receives `PaymentCaptured`.

Then per the example policy:
- Do not revert Order to `PAID` or `PENDING`.
- Record the real payment capture.
- Issue a refund/reconciliation command per contract.
- Do not send a receipt as if it were a normal newly paid order.
- Duplicate `PaymentCaptured` events do not trigger a second refund.

This test separates late event delivery from when the payment actually occurred. Never automatically discard a payment solely because the order is `CANCELLED` if the provider already captured real funds.

## 29. Complete Example: Updating Projections from Out-of-Order Events

A read model receives:
- `AccountOpened` version 1.
- `MoneyDeposited` version 2.
- `MoneyWithdrawn` version 3.

The consumer receives versions 1, 3, then 2.

If events are deltas:
- Version 3 cannot apply immediately because version 2 is missing.
- Consumer buffers version 3.
- When version 2 arrives, apply 2 then 3.
- Final balance equals opening balance plus deposit minus withdrawal.

If version 3 is a full snapshot:
- Snapshot version 3 can apply immediately if contracted.
- Version 2 arriving later is treated as stale.
- Final balance comes from snapshot version 3.

Tests must prove results follow the exact event model rather than merely asserting final version is 3.

## 30. Testing Properties and Invariants Across Arrival Orders

Beyond single-sequence tests, verify general properties:
- Processing duplicates never alters business outcomes.
- Replaying the same event set per policy creates no extra side effects.
- Once all required events arrive, projections converge to the authoritative state.
- For sequenced deltas, applying any valid order yields the same outcome as the canonical sequence.
- Stale events never regress versions or state.
- Balances or quantities never violate invariants after any transaction commit.

One technique creates a canonical sequence, computes expected state, and generates multiple delivery permutations. Compare only permutations permitted by policy to converge; never demand convergence if events are permanently lost or the contract omits ordering guarantees.

For generated permutations, record the seed and arrival order so failures remain reproducible.

## 31. Common Mistakes When Testing Asynchronous Events

1. **Assuming messages always arrive in emission order.** Misses out-of-order delivery.
2. **Using timestamps as the sole ordering key.** Fails on clock skew and duplicate timestamps.
3. **Skipping deduplication.** Redelivery triggers repeated side effects.
4. **Deduplicating solely by event ID.** Different event IDs can still represent the same business operation.
5. **Marking processed before business commit.** Crashes lose business updates.
6. **Committing state without atomically saving inbox.** Redelivery applies the event twice.
7. **Ignoring all lower versions.** Drops unapplied deltas.
8. **Buffering sequence gaps forever.** Aggregates get stuck indefinitely.
9. **Closing windows with no allowed lateness policy.** Late events vanish or results stay uncorrected.
10. **Using sleeps to synchronize tests.** Flaky and fails to prove consumer processing finished.
11. **Retrying all errors.** Permanent data bugs loop endlessly.
12. **Not inspecting DLQs.** Messages vanish from main queues without being investigable.
13. **Replays re-sending emails or charges.** External side effects duplicate.
14. **Resetting projections while keeping old dedup state.** Replays skip events needed to rebuild.
15. **Assuming exactly-once covers external APIs.** External side effects can still duplicate.
16. **Committing offsets before business state is safe.** Messages can be lost.
17. **Skipping restart/rebalance tests.** Redelivery after faults goes untested.
18. **Omitting event ID/version/offset from traces.** Hard to debug ordering and duplicates.
19. **Deleting historical schema fixtures.** Replaying older events breaks after upgrades.
20. **Asserting only that queues are empty.** Fails to prove final state and side effects are right.

## 32. Test Design Checklist for Late, Out-of-Order, and Replayed Events

- [ ] Contract distinguishes event time, ingestion time, and processing time.
- [ ] Ordering authority is defined: sequence, version, offset, or timestamp.
- [ ] Snapshot vs. delta event semantics are identified.
- [ ] Delivery semantics and exact scope of exactly-once are documented.
- [ ] Duplicates with the same event ID are tested.
- [ ] Same business key with different event IDs is tested where applicable.
- [ ] Inbox/dedup records and business state share appropriate atomicity.
- [ ] Stale events, sequence gaps, and invalid events are classified separately.
- [ ] Late events inside and outside allowed lateness have clear expected outcomes.
- [ ] Watermark/window boundaries are tested with virtual time.
- [ ] Retries, backoff, ACK/NACK, and DLQs are covered.
- [ ] Replays do not repeat external side effects outside policy.
- [ ] Restarts/rebalances and crashes at ACK boundaries are tested.
- [ ] Partition ordering and per-aggregate concurrency are verified.
- [ ] Clock skew, duplicate timestamps, and future timestamps are tested.
- [ ] Historical event schemas are included in replay compatibility tests.
- [ ] Assertions inspect projections/state, processed markers, and side effects.
- [ ] Tests use barriers/virtual clocks instead of sleeps.
- [ ] Required metrics/traces preserve event IDs, aggregate IDs, and versions.

## 33. Applied Exercise

A shipment tracking system receives events:
- `ShipmentCreated` version 1.
- `PackageScanned` version 2.
- `ShipmentDeparted` version 3.
- `ShipmentDelivered` version 4.

The consumer may receive messages multiple times, out of order, or after a broker restart.

Design tests for:

1. Standard flow 1, 2, 3, 4.
2. Event 3 arriving before event 2.
3. Event 4 arriving before event 3.
4. Event 2 redelivered three times.
5. New event ID carrying the same package scan operation ID.
6. Consumer commits state yet fails to ACK.
7. Consumer crashes before committing state.
8. Version 4 arrives while version 2 is still missing.
9. Full event replay to rebuild the read model.
10. Stale `Delivered` event arriving after the shipment was validly cancelled in a business flow.

For each test, document:
- Initial state and already-applied event history.
- Event IDs, aggregate versions, event times, and delivery order.
- Final expected state and version.
- Which events ACK, retry, buffer, or route to DLQ.
- Number of allowed notifications or side effects.
- How time and concurrency are controlled deterministically.

**Self-assessment criteria:** Tests separate delivery order from business order; duplicates never multiply side effects; sequence gaps never drop deltas; late events obey watermarks/policies; replays accurately reconstruct projections; crashes and ACK failures neither drop nor duplicate business work.

Asynchronous systems must be tested on both event content and delivery history. When tests control event time, ordering, duplicates, versions, retries, and commit/ACK boundaries, they uncover defects that appear only when messages arrive late, out of order, or replayed in production.
