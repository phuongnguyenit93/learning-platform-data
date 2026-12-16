# One-Shot Results, Updating Results, and Continuously Changing State

In declarative programming, the author describes the desired result or the relation to be maintained; the engine decides how to compute it and when to execute it. However, a "result" is not always a fixed value. A query may return a snapshot of data at a point in time, a stream pipeline may continuously update a result as new events arrive, and a controller may continuously adjust a system so that actual state converges toward desired state.

These three approaches look similar because they all start from a specification. However, they have different lifecycles and time semantics:

1. **One-shot result:** computes over a dataset or a snapshot, returns the result, and terminates.
2. **Updating result:** maintains a computation and emits changes as new data or mutations arrive.
3. **Continuously changing state:** continuously observes actual state, compares it against desired state, and performs adjustments to converge.

To choose the right model, you must specify at what point in time data is viewed, whether the result can change, how late-arriving events are handled, where state is stored, and when a result is considered final.

## 1. Three Types of Results in One Example

Suppose a sales system needs to track revenue and inventory.

### One-shot result

A manager runs the query "yesterday's total revenue". The query reads data from a snapshot and returns a single number at execution time. If an order is recorded afterward, the returned result does not automatically change.

~~~sql
SELECT SUM(total_amount) AS revenue
FROM orders
WHERE paid_at >= :day_start
  AND paid_at < :next_day_start;
~~~

To get updated figures, the user re-runs the query or the system explicitly creates a new snapshot.

### Updating result

A dashboard wants to display today's revenue and update as new payments arrive. The system maintains the aggregation, receives payment events, and emits new values or changes to apply to the view.

~~~text
revenueToday =
    SUM(amount)
    FOR payment events
    WHERE eventTime belongs to today
~~~

The displayed value may increase when new payments arrive, decrease when a refund event is processed, or be adjusted when late events are accepted.

### Continuously changing state

An inventory controller is configured with:

~~~yaml
product: SKU-42
desiredAvailableQuantity: 20
~~~

If the actual available quantity is 17, the controller may request restocking or adjust reservations to move toward 20. It continues observing and reconciling when changes, failures, or drift occur.

Here, the result is the actual state being maintained according to a desired specification. It is neither a query that returns and ends, nor merely a number recomputed when events arrive.

## 2. Comparing Snapshots, Changelogs, and Maintained State

| Characteristic | One-shot result | Updating result | Continuously changing state |
|---|---|---|---|
| Goal | Compute a result at a point in time | Maintain a computation over changing data | Drive actual state toward desired state |
| Input | Snapshot or bounded dataset | Continuous events or data changes | Desired state and observed state |
| Lifecycle | Runs and terminates | Runs continuously or periodically | Reconciles continuously or on events |
| Output | Value/result table | New values, changelog, upsert, or retract | Actual state and corrective actions |
| State storage | Typically managed by the database | The engine may retain computation state | Controller and target system hold observed state |
| Termination | When the query/job completes | When the job is stopped or the source ends | When the controller stops managing; state can still change |
| Examples | SQL report, Java Stream over a collection | Stream aggregation, continuous query | Kubernetes controller, inventory reconciler |

An important distinction is that **updating results** and **maintained state** are not synonymous. A stream processor may update an aggregation table, whereas a controller uses desired state to decide which resources to create, delete, or modify.

## 3. One-Shot Results: Batch and Bounded Queries

A bounded computation has a clear start and end. The engine reads data, computes, and returns the result.

Examples:

- A SQL query running over a snapshot under transaction/isolation semantics.
- A Java Stream processing a bounded collection.
- A batch job aggregating files from the previous day.
- A constraint solver finding a solution for a given set of constraints.

### Characteristics of one-shot results

- The inputs of the run can be identified.
- The result can be stored along with a timestamp or version.
- Easy to reproduce if the input data and configuration are preserved.
- Does not automatically update when the data source changes after the run finishes.
- Can be re-run to produce a new result.

### A snapshot does not mean data is immutable forever

A snapshot describes the dataset visible to a single computation. A database can provide a consistent snapshot via transaction isolation; another system might read different sources at different times. You must check the engine's specific semantics.

If a report needs to compare against the exact data state at 09:00, you must know which snapshot/version was used and whether all sources share the same consistency point.

### Java Stream is a one-shot bounded computation

Example:

~~~java
BigDecimal revenue = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .map(Order::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);
~~~

A Stream describes a data-processing pipeline. Intermediate operations such as `filter` and `map` are typically lazy; a terminal operation such as `reduce` triggers traversal. After the terminal operation, the Stream is consumed and cannot be reused.

The Java Stream API does not automatically turn a collection into an unbounded event stream. To process continuously arriving data, you need an event source and an appropriate runtime, such as Reactive Streams or a stream-processing engine. Those technologies have their own time, backpressure, and state semantics.

## 4. Updating Results: Continuous Queries and Stream Processing

In stream processing, data is viewed as events or changes arriving over time. The engine maintains the computation as inputs continue to appear.

Example:

~~~text
payments
  -> filter successful payments
  -> group by merchant
  -> sum amount per merchant
  -> publish updated revenue
~~~

The specification describes the computation. The engine decides how to partition data, maintain aggregates, checkpoint state, and emit results.

### Streams can be bounded or unbounded

- **Bounded stream:** a source with a known endpoint, such as a set of files or a closed data range.
- **Unbounded stream:** a source that continues generating events, such as clicks, transactions, telemetry, or device state changes.

An engine may handle both. The major difference is that with an unbounded source, you cannot wait to "finish reading all data" before producing a final result unless you define a boundary such as a window or cutoff.

### Continuous queries vs. snapshot queries

A snapshot query answers: "What data satisfies the condition at this read?"

A continuous query answers: "As data changes, how must the computation's result change?"

Some database management systems or platforms provide change streams, materialized view refreshes, or continuous query extensions. You should distinguish each product's specific features; an ordinary `SELECT` statement does not by default subscribe to infinite updates.

### Dynamic tables and changelogs

You can think of a continuous stream as mutating a logical table over time. At any moment, the dynamic table represents the current query result. A changelog represents the changes that must be applied to transform the previous version into the new version.

For example, an initial revenue-by-merchant table:

~~~text
merchant-17 -> 1,000,000
~~~

When a new payment arrives, the logical table state becomes:

~~~text
merchant-17 -> 1,150,000
~~~

The engine can emit a delta for key `merchant-17` instead of sending the entire table again. For complex queries, a single input change may affect multiple output rows; a single output row may also depend on multiple events.

A declarative specification describes the result table to be maintained. The engine chooses incremental computation, retains state, and emits the corresponding changelog. You should not assume every event causes the engine to re-run the entire query over all data.

## 5. Three Time Concepts to Distinguish

In an event system, a record can carry multiple timestamps:

- **Event time:** the time the event actually occurred according to the event source.
- **Ingestion time:** the time the system received or recorded the event into the platform.
- **Processing time:** the time the engine processes the event.

For example, a device records a transaction at 10:00 but loses connectivity. The event is sent at 10:12 and processed at 10:13.

| Time type | Example value | Meaning |
|---|---|---|
| Event time | 10:00 | Transaction occurred |
| Ingestion time | 10:12 | Platform received data |
| Processing time | 10:13 | Engine performed the computation |

If reporting revenue by transaction time, event time should be used. If measuring latency from when the platform received the data, ingestion time may be appropriate. If scheduling tasks or timeouts, processing time may be the right criterion.

### What happens if you use the wrong time?

If transactions are grouped by processing time, a transaction that occurred at 10:00 but arrived at 10:12 could be counted in the 10:12 interval. The dashboard would reflect system processing time rather than business time.

No single time type is right for every problem. The specification must explicitly state which time governs windows, deadlines, and ordering.

## 6. Event Time and Out-of-Order Events

In practice, events can arrive late or out of order:

~~~text
Event A: occurred at 10:01, arrived at 10:02
Event C: occurred at 10:03, arrived at 10:04
Event B: occurred at 10:02, arrived at 10:10
~~~

The engine receives A, C, and then B. Using processing time, B appears after C. Using event time, B belongs between A and C.

Common causes:

- Offline devices.
- Slow networks or retries.
- Partitions with different speeds.
- Upstream systems replaying events.
- Queue backlogs.
- Multiple sources with unsynchronized clocks.

If the specification does not define how out-of-order events are handled, the same aggregation can yield different results depending on network speed or execution schedule.

### What is a watermark?

A watermark is an estimate of a stream's event-time progress. It informs the engine that most events with event times earlier than a threshold have been observed, based on source assumptions and policies.

A watermark is not absolute proof that no older events will arrive. An event arriving after the watermark can still occur.

For example, a watermark at 10:05 may allow the engine to close or emit provisional results for certain windows prior to 10:05. If an event from 10:02 arrives afterward, the engine must apply its late-event policy.

### Late-event policies

A system may:

- Drop events that arrive too late.
- Route events to a side output for separate handling.
- Allow result updates within an allowed lateness period.
- Emit a finalized result and record separate corrections.
- Recompute part of the data if the cost is acceptable.

Which approach to choose depends on accuracy requirements, acceptable latency, state cost, and business accountability. You should not silently drop late data if the dashboard is used for financial reconciliation.

## 7. Windows Turn Unbounded Streams into Bounded Groups

An aggregation over an unbounded stream typically requires defining a time scope. Windows partition data into groups.

Windows can be based on event time or processing time. Event-time windows group events by when the business event occurred; processing-time windows group by when the engine processed them. The two choices can produce different results when events arrive late.

Window boundaries should also be specified. A common convention is the half-open interval `[start, end)`: an event exactly at `start` belongs to the window, while an event exactly at `end` belongs to the next window. This convention prevents counting an event in two adjacent windows.

### Tumbling window

Consecutive, non-overlapping windows:

~~~text
10:00 - 10:05
10:05 - 10:10
10:10 - 10:15
~~~

Suitable for revenue per five-minute interval or requests per minute.

### Sliding window

Fixed-length windows that slide by a step smaller than their length:

~~~text
10:00 - 10:10
10:01 - 10:11
10:02 - 10:12
~~~

Suitable for "last 10 minutes" metrics updated every minute. A single event can belong to multiple windows.

### Session window

Groups nearby events according to an inactivity gap. When no new event arrives within the gap duration, the session can be considered ended.

For example, a browsing session ends after 30 minutes of inactivity. Session windows have data-dependent boundaries, so a late event can merge two previously separate sessions.

### Choosing a window based on the business question

| Question | Potentially suitable window |
|---|---|
| Revenue every 5 minutes | Tumbling |
| Request count in the last 10 minutes | Sliding |
| Behavior within a user session | Session |
| Total revenue in a calendar day | Calendar/time-zone window |

A calendar day is not always 24 hours in every time zone due to daylight saving rules in some regions. For multinational systems, you must define the time zone and day boundaries.

## 8. Triggers and Provisional vs. Final Results

A window determines which events belong to a group. A trigger determines when the engine emits a result.

A system may emit:

- Early result: a provisional result before the window completes.
- On-time result: the result when the watermark reaches the window closing threshold.
- Late update: an adjustment when late events are accepted.

Example for 10:00–10:05 revenue:

| Emission time | Revenue | Meaning |
|---|---:|---|
| 10:03 | 1,000,000 | Provisional |
| 10:06 | 1,500,000 | Watermark-triggered result |
| 10:08 | 1,650,000 | Adjustment due to late event at 10:04 |

Consumers need to know whether a value is provisional or final. If the UI only shows a single number, users may mistakenly assume the figure is finalized.

### "Final" requires a contract

A window may be marked final based on the watermark and allowed lateness. That means the engine will not continue updating it under the current policy, not that older data can never appear in the real world.

If a financial system requires adjustments after closing, it can emit correction events or run a separate reconciliation process.

## 9. Stream Outputs: Append, Upsert, and Retract

When results change, the engine needs a representation for the sink or consumer.

### Append

Only adds new results; previously emitted records are not modified.

Suitable when each output is an independent event or when a window result is emitted once after completion. If late events are accepted, the system needs separate correction events or cannot alter previous outputs.

### Upsert

Sends a new value for a key, replacing the current value:

~~~text
key = merchant-17, revenue = 1500000
key = merchant-17, revenue = 1650000
~~~

The consumer stores the latest value per key. You must specify the key, version, or sequence to prevent an older update from overwriting a newer one.

### Retract

Sends information retracting the old result and adding the new result:

~~~text
RETRACT merchant-17 revenue=1500000
ADD     merchant-17 revenue=1650000
~~~

This model explicitly expresses that a previous result is no longer valid. Consumers must understand and handle both message types.

### Choosing an output mode

| Requirement | Potentially suitable output mode |
|---|---|
| Emitted events are valid only once | Append |
| Table of latest state per key | Upsert |
| Need to represent changes and retract old results | Retract/changelog |
| Need a history of every adjustment | Append changelog with version |

You should not treat every stream output as an append-only list of events. A continuous query can produce updated or retracted results.

## 10. Internal Computation State

A continuous aggregation usually requires state. For example, `SUM` per merchant must remember the current total for each merchant.

~~~text
state[merchant-17] = 1,500,000
new payment = 150,000
state[merchant-17] = 1,650,000
~~~

State can contain:

- Aggregate values.
- Open keys.
- Window boundaries.
- Timers.
- Deduplication IDs.
- Join buffers.
- Watermark progress.
- Metadata for emitting changelogs or corrections.

### State changes operational cost

A stateless query such as filtering individual events may not need to retain much data across processing steps. Aggregations, joins, sessionization, and deduplication typically require state.

If state is not bounded or cleaned up, it can grow indefinitely:

- A user map retaining every user ever seen.
- A join holding pending events forever.
- Sessions that never close.
- A dedup store that never deletes old event IDs.

The specification needs appropriate retention, TTL, windows, or deletion rules. Deleting state too early can lose the ability to handle late events; retaining it too long can exhaust system memory.

## 11. Checkpoints, Replay, and Recovery

A continuously running stream processor can be restarted, lose a machine, or deploy a new version. To resume properly, the engine usually needs to store:

- Source read positions (offsets/sequences).
- Computation state.
- Watermark or event-time progress.
- Transaction or output commit information depending on the mechanism.

A checkpoint records state at a specific point. After a failure, the engine can restore the checkpoint and replay subsequent events.

### Replay can process an event multiple times

If the engine re-reads an event after a restart, the logic must tolerate duplicate processing or have appropriate guarantees.

For example, addition:

~~~text
total = total + payment.amount
~~~

if the event is processed twice, the total increases twice. You may need deduplication by event ID, transactions with offsets, or an idempotent sink.

### Exactly-once must be understood within scope

An engine may guarantee that internal state is updated once according to its semantics. That does not automatically guarantee that every side effect to external systems is exactly-once.

If a sink is a payment API that does not support idempotency, a retry after a timeout can create duplicate operations. Transactions, idempotency keys, outboxes, or corresponding protocols are needed to extend guarantees to external boundaries.

### Event replay and time

During replay, an engine may process events faster than real time. If the logic uses processing time, the result may differ from the original run. If the logic uses event time and state/watermarks are properly restored, results are more reproducible, though they still depend on the data source, logic version, and late-event policy.

## 12. Continuously Changing State: Desired State and Reconciliation

A desired-state system describes the target state to achieve. A controller observes the current state, computes the difference, and performs actions to bring the system closer to the goal.

~~~text
Desired state
      |
      v
Observe actual state
      |
      v
Compare desired and actual
      |
      v
Compute required changes
      |
      v
Apply changes
      |
      v
Observe again
      |
      +------> repeat
~~~

Example:

~~~yaml
deployment:
  name: checkout
  desiredReplicas: 3
~~~

If only two replicas are running, the controller requests creating one more replica. If a replica fails, the controller continues observing and adjusting.

### Reconciliation differs from stream aggregation

Stream aggregation computes a result from events:

~~~text
revenueByMerchant = SUM(payment events)
~~~

Reconciliation manages a state:

~~~text
actualReplicas should converge to desiredReplicas
~~~

A stream processor may emit updates when events arrive. A controller may run on events or polling, but its goal is to maintain invariants or desired state over time.

### Controllers must tolerate retries and repeated observations

A controller may read the same state multiple times, receive duplicate events, or re-run after an error. Therefore:

- Reconcile should be idempotent or have mechanisms to avoid repeating actions.
- Actions need to check versions/resources before applying.
- Retries need backoff and limits.
- Status should express progress, readiness, and errors.
- The controller must detect drift and have a handling policy.

You should not assume a single reconcile pass will complete the entire target. Actual state may converge gradually.

## 13. Drift, Convergence, and Desired State

Drift is the difference between desired state and observed state.

Example:

| Property | Desired | Actual | Drift |
|---|---:|---:|---|
| Replicas | 3 | 2 | Missing 1 |
| Memory limit | 1 GiB | 2 GiB | Higher than desired |
| Feature flag | ON | OFF | Out of sync |

A controller can:

- Automatically fix drift.
- Raise an alert without auto-fixing.
- Wait for approval.
- Reject changes if risky.

The specification must clearly state who has permission to make fixes, which system is the source of truth, and the behavior when users edit resources directly.

### Convergence does not mean immediate success

A controller may repeatedly retry without converging due to missing quota, network errors, unready dependencies, or conflicting policies. Status should distinguish:

- Desired state reached.
- In progress.
- Blocked by dependency.
- Failed and retryable.
- Failed requiring intervention.

Do not return just a boolean `ready` if operators need to understand the cause and next steps.

## 14. Three Models Across Declarative Technologies

### SQL

An ordinary SQL query describes the data to read from a database. A single execution returns results according to the DBMS's snapshot and transaction semantics.

~~~sql
SELECT merchant_id, SUM(amount)
FROM payments
WHERE status = 'SUCCESS'
GROUP BY merchant_id;
~~~

To have continuously updating results, a separate mechanism is needed such as change data capture, materialized view refresh, or a continuous query engine. You must know which type the product supports and what its output semantics are.

### Java Stream

Java Stream describes a pipeline over a traversed data source. For bounded collections, a terminal operation computes the result and terminates:

~~~java
long paidCount = orders.stream()
    .filter(order -> order.status() == PAID)
    .count();
~~~

To process continuous events, a different abstraction/runtime is needed. Reactive Streams provides backpressure to regulate data flow, but backpressure itself does not define event-time windows, watermarks, or state recovery like a stream-processing engine.

### Logic and constraints

A constraint solver typically finds a solution for a specific set of constraints and input data. The output may be a solution or a conclusion that no solution exists.

If inputs change, the system can re-run the solver or use a solver supporting incremental solving. You should not assume a single constraint solve automatically maintains state as the world changes.

### DSL

A DSL can explicitly express result types and time semantics:

~~~text
query daily-revenue:
  snapshot at execution
  group payments by merchant
  sum amount
~~~

~~~text
view live-revenue:
  update continuously from payment events
  use event-time windows of 5 minutes
  allow late updates for 10 minutes
  publish upserts by merchant and window
~~~

~~~text
controller inventory-target:
  desired available quantity is 20
  reconcile when observed inventory changes
  retry transient failures with backoff
~~~

This is illustrative syntax. The engine must fully define snapshot consistency, event-time semantics, late events, output modes, retries, and side-effect behavior.

## 15. Time Must Be Part of the Declarative Contract

A continuous specification should not contain only data expressions. It needs a time and lifecycle contract.

Questions to answer:

- Is the data source bounded or unbounded?
- Is the result computed once or continuously maintained?
- Which timestamp determines ordering and windows?
- What window type and duration are used?
- By what rule are watermarks generated?
- How long are late events allowed?
- Can results be modified or retracted?
- When is a result considered final?
- How is state stored and cleaned up?
- Can restarts/replays process events multiple times?
- How are side effects protected by idempotency/transactions?
- For desired state, what is the source of truth and how does the controller handle drift?

### Example contract for a revenue dashboard

~~~yaml
view: merchant-revenue
source: payment-events
time:
  basis: event-time
  window:
    type: tumbling
    duration: 5m
  watermark:
    allowedLateness: 10m
output:
  mode: upsert
  key: [merchantId, windowStart]
  provisionalUpdates: true
  finalAfterWindowAndLateness: true
state:
  retention: 24h
~~~

This is a structural example, not the schema of a specific product. Each field needs clear semantics and defaults.

## 16. Testing the Three Types of Results

### One-shot results

- Same snapshot and same logic version produce deterministic results.
- Transaction isolation meets requirements.
- Empty inputs and nulls are handled explicitly.
- Retries or re-runs do not cause unintended side effects.

### Updating results

- In-order events.
- Out-of-order events.
- Late events before and after the watermark.
- Duplicate events.
- Window closing and final result emission.
- Late corrections/upserts/retracts.
- Restart from checkpoint.
- Replay does not double-count totals.
- Backpressure and burst load.

### Continuously changing state

- Actual state already equals desired state.
- Actual state has drifted.
- Dependencies not yet ready.
- Reconcile action fails.
- Retries and backoff.
- Two controllers or two actors editing concurrently.
- User changes desired state while reconcile is running.
- Controller restarts and resumes from observed state.

### Using virtual time in tests

Real-time tests are often slow and flaky. If the engine supports a test clock or virtual time, you can deterministically control timestamps, watermarks, timers, and timeouts.

Example:

1. Inject an event with event time 10:01.
2. Inject an event with event time 10:04.
3. Advance the watermark to 10:06.
4. Check the output of window 10:00–10:05.
5. Inject an event with event time 10:03 after the watermark.
6. Verify whether the late-event policy emits a correction.

Tests must verify the value, the final/provisional status, and the output type.

## 17. Observing Systems Over Time

A continuous result can be wrong or delayed even if the code throws no exceptions. Metrics reflecting progress and state are needed.

### For stream processing

- Input event rate.
- Processing throughput.
- Consumer lag.
- Event-time skew.
- Watermark lag.
- Late event count.
- Dropped event count.
- State size and state growth.
- Checkpoint duration/failure.
- Output update/retraction count.
- End-to-end latency.

### For desired-state controllers

- Reconcile frequency.
- Reconcile duration.
- Desired/observed drift.
- Retry count and backoff.
- Dependency readiness.
- Action failure.
- Time-to-convergence.
- Resource quota or API errors.

### For one-shot results

- Snapshot/version read.
- Query duration.
- Input row count.
- Result version/time.
- Retries and transaction errors.

If operators only monitor CPU and exceptions, they may miss stalled watermarks, unbounded state growth, or controllers continuously reconciling without converging.

## 18. Common Mistakes

### Treating Java Stream as stream processing

The Java Stream API primarily processes pipelines over traversed, usually bounded data sources. It does not natively provide event time, watermarks, checkpoints, or continuous state.

### Using processing time when the business needs event time

Late events can be assigned to the wrong day or wrong window. Define timestamps according to business meaning.

### Assuming watermarks completely eliminate late events

A watermark is an estimated progress point per policy. Older events can still arrive; allowed lateness, corrections, or drops must be specified.

### Not bounding state

Aggregations, joins, and deduplication can hold data indefinitely. Windows, TTLs, retention, and deletion policies are required.

### Emitting provisional results as final results

Consumers need to know outputs may be updated or retracted. Otherwise, dashboards and reports can draw false conclusions.

### Assuming exactly-once covers all external systems

An engine may recover state accurately, yet external APIs can still receive duplicate requests. Idempotency, transactions, or proper sink protocols are required.

### Confusing stream aggregation with desired-state reconciliation

Aggregation computes a result from events. Reconciliation compares desired and observed state and executes changes. The two models have different failure modes and side effects.

### Not defining who owns state

If both users and controllers modify the same resource without a source of truth, the system can continuously overwrite back and forth.

## 19. Process for Choosing a Model by Requirement

1. Identify the question the user needs answered.
2. Determine whether the data is a snapshot, bounded set, or unbounded stream.
3. Determine whether the result should be returned once, emit changes, or maintain state.
4. Choose a meaningful timestamp: event, ingestion, or processing time.
5. If it is a stream, define windows, watermarks, and late-event policies.
6. Choose append, upsert, or retract for output.
7. Determine state to retain, retention, and recovery.
8. If it is desired state, define source of truth, drift, and convergence.
9. Establish retry, idempotency, and side-effect contracts.
10. Build tests for duplicates, out-of-order, late data, restarts, and drift.
11. Set up metrics for latency, state, lag, and convergence progress.

### Quick selection table

| If the question is... | Suitable model to consider |
|---|---|
| "At execution time, what is the data?" | Snapshot/batch query |
| "When new events arrive, how must the aggregation change?" | Continuous query/stream processing |
| "How do we ensure the system always has three replicas?" | Desired-state controller/reconciliation |
| "Compute once over an in-application collection?" | Java Stream or collection API |
| "Find a solution for the current set of constraints?" | Constraint solver |

## 20. Checklist for Reviewing Time Specifications

- Is the input bounded or unbounded?
- Is the result one-shot, continuously updated, or maintained state?
- Are snapshot consistency or source versions clear?
- Which timestamp is used and what is the time zone?
- Can events arrive late or out of order?
- Are watermarks and allowed lateness defined?
- Do windows and triggers match the business question?
- Is output append, upsert, or retract?
- Do consumers distinguish provisional from final?
- Does state have retention/TTL and size limits?
- Are checkpointing, replay, and duplicate handling clear?
- Do side effects have necessary idempotency or transactions?
- Does desired state have a source of truth and drift rules?
- Are there tests with virtual time and failure injection?
- Do metrics detect lag, watermark stalls, and lack of convergence?

## Conclusion

One-shot results, updating results, and continuously changing state are three distinct temporal contracts in declarative systems. Snapshot queries compute over data at a single read; stream processing maintains computations and emits appends, upserts, or retracts as data changes; desired-state controllers continuously compare desired state with observed state and adjust to converge. For a specification to execute consistently, you must specify boundedness, event/ingestion/processing time, windows, watermarks, late events, output modes, state retention, recovery, and side effects. When these decisions are explicitly declared, the engine can optimize and operate the computation while users still understand what point in time a result represents, how far it can change, and when state is considered to have reached its target.
