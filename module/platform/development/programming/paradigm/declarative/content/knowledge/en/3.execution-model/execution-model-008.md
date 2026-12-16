# Batch, Incremental, and Change-Driven Execution

A declarative specification describes desired results, relations, or states to achieve. Once a specification is defined, the system must still decide **when and over what slice of data to execute that specification**. Some systems wait for a complete dataset and process it all at once; some update results as new data arrives; some react to events or state changes to drive ongoing processing.

Three common patterns are **batch execution**, **incremental execution**, and **reactive / change-driven execution**. They can be combined within the same application. Which one to choose depends on acceptable latency, rate of data change, consistency requirements, computation cost, and how late or duplicate events are handled.

For example, a store needs daily revenue reporting. It could run an end-of-day query across all orders; update revenue totals whenever an order changes; or emit events whenever orders are created, paid, refunded, or canceled so interested components react. All three can produce revenue reports, yet they differ in calculation timing, data volume processed, and how results are corrected when past information changes.

## 1. Three Execution Organizations

### 1.1. Batch Execution: Processing One Dataset at a Time

In the batch model, the system collects or identifies a bounded dataset and then runs processing across it. Jobs are typically triggered on a schedule, by accounting periods, when input files arrive, or on operator demand.

For example, each night the system summarizes paid order counts and daily revenue:

```sql
SELECT
    CAST(paid_at AS DATE) AS sales_date,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY CAST(paid_at AS DATE);
```

The query describes the desired grouping of results. The database chooses how to read and aggregate data. Re-running the query against the same snapshot and semantics lets the system recompute results from scratch.

Batch fits well when:

- Data arrives periodically or has clear input boundaries.
- Results do not require immediate updates after every change.
- Sequential or parallel bulk processing over large datasets can be leveraged.
- Full period reprocessing is needed for reconciliation or recovery.

On the flip side, new data may have to wait until the next run. Large batches can also consume heavy resources in bursts; recomputing everything for minor changes wastes work.

### 1.2. Incremental Execution: Processing Only Relevant Changes

In the incremental model, the system retains previously computed results or state. When inputs change, it updates only the affected portion of results rather than recomputing everything.

Let $D_t$ be the data at time $t$, $Q$ be the query specification, and $R_t = Q(D_t)$ be the correct result at that time. Full recomputation is:

\[
R_t = Q(D_t)
\]

If data changes by $\Delta D$, the incremental approach finds an appropriate update function:

\[
R_t = \operatorname{update}(R_{t-1}, \Delta D)
\]

The goal is for the updated result to match re-running the specification on the new data:

\[
\operatorname{update}(Q(D_{t-1}), \Delta D) = Q(D_t)
\]

This equality is the key correctness requirement of incremental processing. It holds only if the update algorithm handles all possible change types, including inserts, updates, and deletes.

For example, when a paid order is added to daily revenue, the system increments the order count and adds the amount for that day. If an order is refunded or its amount adjusted, the system must subtract or recompute the affected slice. Merely adding new events without handling edits and deletions causes results to drift from the source of truth.

Incremental fits when data changes frequently, results must be fresher than batch without needing instant reaction, and the affected subset can be determined accurately. Incremental cost is usually lower than full recomputation for small deltas, though maintaining state, handling retractions, and recovering from failures add design complexity.

### 1.3. Reactive Execution: Changes Trigger Work

In the reactive or change-driven model, an event, notification, or state change triggers a reaction. For example, when an order transitions to `PAID`, the system emits an event so billing, reporting, and customer notification services run their respective work.

```mermaid
flowchart TD
    A[Order changes] --> B[Emit event or notification]
    B --> C[Subscribed components receive change]
    C --> D[Read related data]
    D --> E[Update state or results]
    E --> F[Observe and handle errors]
```

Reacting to changes enables low latency and avoids constant polling. However, an event typically only signals that something happened; the receiving component must still know how to interpret the event, identify related data, and safely update state.

Not every reactive system processes each record instantly. A controller may coalesce notifications, process over time windows, or periodically reconcile state. An application may also emit events for fast reaction while running batch jobs to audit and correct drift.

## 2. Comparing Batch, Incremental, and Reactive

| Criterion | Batch | Incremental | Reactive / Change-Driven |
|---|---|---|---|
| Trigger condition | Schedule, ready dataset, or manual run | Data delta requiring update | Event, notification, or state change |
| Computation scope | Typically full set or partition | Affected portion of results | Work tied to event; may extend to related state |
| Intermediate state | May not require long-lived state | Must retain computed results/state | Model-dependent; often queues, checkpoints, or consumer state |
| Typical latency | Per run cycle | Low to moderate | Potentially low, depending on transport and processing |
| Recovery | Re-run batch on defined inputs | Restore checkpoint or recompute affected region | Replay events, reprocess messages, or reconcile |
| Key challenges | Batch size, runtime, input boundaries | Delta correctness, edits/deletes, state sync | Duplicate/late events, ordering, backpressure, distributed failures |

These terms describe different dimensions. Batch refers to input grouping and scheduling. Incremental refers to shrinking computation scope by reusing prior results. Reactive refers to triggering execution upon change. A streaming pipeline can process incrementally; a reactive controller can use micro-batches; a batch system can use incremental materialized views inside a database.

## 3. End-to-End Example: Order Revenue

Suppose a report must display paid order counts and total revenue per day. An order's business state can transition across multiple stages:

- A new order is created in `PENDING` state.
- Payment succeeds; the order transitions to `PAID`.
- A refund is recorded.
- The order is canceled or the payment transaction reversed.
- The order amount is corrected due to a data error.

### 3.1. Batch Recomputation Approach

A scheduled query recomputes the report from the orders table:

```sql
SELECT
    CAST(paid_at AS DATE) AS sales_date,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY CAST(paid_at AS DATE);
```

When an order is refunded, re-running the query reflects current state if the data model and query conditions accurately define revenue per business rules. You can recompute a single day or partition instead of all history.

The advantage is keeping reporting rules centralized in the query and easy to reconcile with source data. The drawback is that the report is only as fresh as the last run, and recomputing wide ranges can be expensive.

### 3.2. Incremental Summary Update Approach

The system can maintain a daily summary table:

```sql
CREATE TABLE daily_sales (
    sales_date DATE PRIMARY KEY,
    order_count BIGINT NOT NULL,
    revenue DECIMAL(18, 2) NOT NULL
);
```

When an order moves from `PENDING` to `PAID`, the system increments `order_count` and adds the amount to `revenue`. When reversed, it must subtract the corresponding count and amount. When an amount changes, the difference must be applied to the right date and total.

An update event should carry enough before-and-after information, or the system must read prior state from an authoritative source. Receiving only an "order updated" event without prior state makes computing deltas inaccurate.

### 3.3. Reactive Event-Driven Approach

When order status changes, the order service can emit an event such as:

```json
{
  "eventId": "evt-901",
  "eventType": "OrderPaid",
  "orderId": "ord-42",
  "occurredAt": "2026-12-09T09:15:00Z",
  "amount": 1250000,
  "currency": "VND"
}
```

The reporting consumer receives the event and updates totals. An invoicing consumer can generate an invoice; a notification consumer can alert the customer. Each consumer maintains its own progress and failure handling. One slow consumer need not block others, yet the system must monitor lag and support event replay when needed.

The `OrderPaid` event records only one business transition. If a refund event arrives later, reporting must treat it as a subsequent change and adjust results per revenue rules. Never assume a payment event is the final state of an order's lifecycle.

## 4. Incremental View Maintenance: Updating Query Results

An important form of incremental processing is maintaining query results or materialized views. Instead of re-running queries over entire tables each time, the system computes result deltas from source data deltas.

For order counts by customer, adding an order for customer `C42` increments `C42`'s group count by one. Deleting an order decrements by one. For sums, add or subtract the corresponding value. For joins, adding one row on one side can emit multiple result rows if the other side has multiple matching rows.

### 4.1. Positive and Negative Deltas

Deltas can be described using two change types:

- **Insert / positive delta:** a new element enters the result.
- **Retract / negative delta:** an existing element leaves the result.

A source record may transition from failing to satisfying a condition, generating an insert in the result. Transitioning from satisfying to failing requires a retract. Updating only a projected field can be expressed as retracting the old value and inserting the new value.

This is especially important for non-monotonic operations. With positive-only queries, inserting data generally only expands results. With `NOT EXISTS`, set difference, negation predicates, or certain aggregations, inserting data can cause old outputs to vanish or change. Incremental systems must support retractions or recompute affected regions.

### 4.2. Not Every Query Has a Cheap Delta

Filtering rows and updating counters are usually cheap to compute incrementally. Queries with `DISTINCT`, `ORDER BY`/top-N, complex joins, windows, negation, or sensitive aggregations may require retaining extra state. A small change can affect many outputs.

For example, if a report shows only the top 10 highest-value orders, a new order can push an old order out of the top 10. If a top-10 order is edited or deleted, the system may have to locate the next candidate from remaining data. Keeping only the current 10 rows is insufficient to update accurately.

Thus incremental does not mean "process only the single incoming record." It means leveraging prior state and computing the needed affected scope. That affected scope can still be substantial.

## 5. Streaming and Event-Driven Reactions

A *stream* is an unbounded sequence of elements or events arriving over time. Unlike a finite pre-existing dataset, a stream may continue indefinitely or have no known end point. Streaming systems process elements as they arrive, often maintaining state across elements.

For example, counting transactions in every 5-minute window:

```text
For each PaymentReceived event:
    determine the event's time window
    increment that window's counter
    emit updated result on change or when window completes
```

Streaming is commonly a time-oriented form of incremental processing. Yet streaming and reactive are not identical. Streaming emphasizes continuous data arrival and stream processing; reactive emphasizes reacting to signals or changes. A system can react to state notifications without processing infinite data streams.

### 5.1. Event Time and Processing Time

In stream processing, distinguish:

- **Event time:** when the event actually occurred in the business domain, usually recorded by the source.
- **Processing time:** when the system receives or processes the event.

These two times can diverge due to network delays, offline devices, queue backlogs, or event replays. For instance, a transaction occurs at 10:02 yet reaches the system at 10:07. Grouping by processing time puts it in the 10:05 window; grouping by event time puts it in the 10:00 window.

When business logic needs statistics by occurrence time, use event time and define a late-data policy. Using processing time reflects when the system handled work, which fits operational goals like measuring load or latency better.

### 5.2. Windows and Watermarks

An unbounded stream cannot retain all data in memory forever to compute totals. Systems typically partition data into windows:

- **Tumbling window:** fixed-size, non-overlapping windows, e.g., every 5 minutes.
- **Sliding window:** overlapping windows, e.g., last 10 minutes updated every minute.
- **Session window:** groups nearby events separated by inactivity gaps, suited to user sessions.

A watermark estimates event-time progress used to decide when a window can be considered sufficiently complete under a lateness policy. A watermark does not prove no older event will ever arrive. Events arriving after the watermark may be dropped, emitted as late updates, or routed to correction branches depending on configuration.

Therefore, clarify whether reports are provisional or finalized, how long late data is tolerated, and how post-finalization corrections are published.

## 6. Event Delivery, Ordering, and Duplicate Handling

In distributed systems, sending an event does not guarantee the consumer processes it exactly once. The network may drop after the consumer updates state but before acknowledging the message. The broker may redeliver because no acknowledgment arrived. The consumer may restart and reread from an older checkpoint.

Common delivery semantics have distinct characteristics:

| Model | Meaning | What Consumers Must Handle |
|---|---|---|
| At-most-once | Messages may be lost but are not redelivered by this mechanism | Accept possible loss or provide compensation |
| At-least-once | Messages are redelivered until acknowledged per policy | Possible duplicates; processing must be safe to repeat |
| Exactly-once (within guaranteed boundary) | Effects count once within a defined transactional/system boundary | Understand boundary scope; external side effects may still need separate protection |

Do not interpret "exactly-once" as guaranteeing every external side effect happens once. A platform may guarantee consistent internal state and checkpoints, yet calling an external payment API can still repeat if a response is lost. Use idempotency keys, unique transaction IDs, or appropriate coordination protocols.

### 6.1. Idempotency and Duplicate Detection

An idempotent operation can run multiple times while leaving the final result equivalent to running once. Setting order status to `PAID` can be idempotent if it simply sets the state. Incrementing a revenue counter by 1 is not idempotent: receiving the same event twice adds twice.

A consumer can persist processed `eventId`s inside the same transaction boundary as result updates:

```text
begin transaction
    if eventId already processed:
        skip event
    else:
        update summary table
        insert eventId into processed_events
commit transaction
```

Updating results and recording event IDs must be atomic in the same database. Recording before updating risks losing the effect on mid-way failure; updating before recording risks re-applying the event on failure. Across independent systems, use outbox/inbox patterns, distributed transactions, or reconciliation depending on requirements.

### 6.2. Event Ordering and Stale Updates

Two events for the same order can arrive out of order. For example, `OrderPaid` is emitted before `OrderRefunded`, yet the consumer receives the refund first. Applying events blindly in arrival order leaves incorrect final state.

Reduce this risk by:

- Attaching version numbers or sequence numbers to per-entity state.
- Ignoring events older than the already-processed version.
- Partitioning messages by entity key to preserve order within the needed scope.
- Reading authoritative current state on gaps or invalid transitions.

Global ordering is rarely needed. Usually ordering matters only across changes to the same order, account, or business key. Broader ordering constraints restrict parallelism and throughput.

## 7. Backpressure and Rate Control

A change-driven system must cope with fluctuating input rates. If producers emit faster than consumers process, queues grow, latency spikes, and resources exhaust.

**Backpressure** lets consumers signal current capacity to producers or intermediate layers. Depending on the platform, the system can slow emission, cap pending messages, batch items, scale consumers, or temporarily reject work.

A system without bounded queues can turn brief load spikes into prolonged outages. Designs should define:

- Maximum queue capacity and full-queue behavior.
- Whether to pause, throttle, drop data, or persist durably.
- Which events can be batched or compacted by key.
- Maximum acceptable latency and alerting thresholds.
- Recovery strategy after consumer pauses or slowdowns.

If events carry latest entity state snapshots, systems can coalesce intermediate updates and process only the latest state. Yet if every event represents an auditable business transaction, intermediate events must not be dropped arbitrarily.

## 8. Role of Execution Models Across Declarative Technologies

Declarative technologies can operate in batch, incremental, or reactive modes depending on the engine and integration.

| Technology / Model | Batch | Incremental | Reactive / Change-Driven |
|---|---|---|---|
| SQL | Run queries on snapshots or schedules | Materialized views, delta updates, partition processing | Triggers, CDC, or DBMS change notifications |
| Java Stream | Process a finite source in one pipeline | Retaining cross-run state requires extra code | Combine with `Flow`/Reactive Streams or specialized stream libraries |
| Logic | Run inference queries on current fact base | Maintain derived conclusions as facts are added/retracted | Update fact base and trigger affected queries/rules |
| Constraint | Solve a model over a fixed dataset | Reuse solutions or search structures on model changes if solver supports | Add/remove constraints or variables on events and re-solve affected parts |
| DSL / desired state | Apply configuration in bulk waves | Reconcile only drifted resources | Controller receives notifications and runs reconciliation loop |

### 8.1. SQL and Data Changes

SQL typically describes queries over a data state exposed by the DBMS. An ordinary `SELECT` query does not automatically become a reactive stream. To react to changes, applications can use triggers, change data capture (CDC), database notifications, or transaction-log readers.

Materialized views store query results for fast reads. Depending on the DBMS and view type, refreshes may recompute fully or update incrementally. Never assume every materialized view updates instantaneously when base tables change; check your DBMS's capabilities and refresh policies.

### 8.2. Java Stream and Reactive Streams

Java Stream typically describes transformations over a finite data source. A pipeline has intermediate operations and a terminal operation; it does not keep an unbounded event stream alive to react to future changes.

Reactive Streams / Flow API targets asynchronous element exchange between publisher and subscriber with demand signaling for backpressure. It is a distinct streaming model from `java.util.stream.Stream`. API choice depends on data source characteristics, asynchronicity requirements, and subscription lifecycle management.

### 8.3. Logic and Constraints When Data Changes

In logic systems, a new event can assert or retract a base fact, altering derived conclusions. If the engine supports incremental reasoning, it can update dependent conclusions. Otherwise, queries or portions of the knowledge base must be re-evaluated.

In constraint solvers, a change in data or constraints can invalidate previous solutions. Search can be restarted, or structures/warm-start solutions reused if the solver supports it. Never keep using an old solution without verifying it still satisfies the updated model.

### 8.4. Desired State and Reconciliation Loops

Desired-state controllers typically operate in a loop:

1. Observe current state.
2. Read desired state.
3. Compute diff.
4. Perform actions to reduce diff.
5. Re-observe and continue if needed.

Change notifications can trigger the loop earlier, yet the controller still compares actual state against desired state. Because events can be duplicated or missed, periodic reconciliation loops ensure convergence even when notifications are lost.

Reconcile actions should be idempotent or able to detect already-converged state to avoid creating duplicate resources per run. The goal is converging toward target state, not blindly repeating the same action sequence.

## 9. Consistency, Snapshots, and Recovery

Batch, incremental, and reactive processes may observe data at different points in time. If multiple tables update in one transaction, a batch job running on a consistent snapshot sees state strictly before or after the transaction depending on isolation level. An event consumer may receive notifications after commit. An incremental job might update a summary table while source data continues mutating.

During design, specify:

- **Snapshot:** at what point does a computation read data? Do all parts reflect a consistent version?
- **Consistency lag:** how far behind source data may results trail?
- **Checkpoint:** how are processing state and stream offsets persisted?
- **Replay:** can inputs be replayed to reproduce results? Are input data and rule versions retained?
- **Reconciliation:** is there a way to compare maintained state against full recomputation to detect drift?

An incremental or reactive system needs a reliable recovery path. Periodically running a batch job over a slice of data and comparing it with maintained state catches drift; if discrepancies arise, recompute affected partitions or rebuild summary tables. This combines incremental freshness with batch verifiability.

## 10. Side Effects and Transaction Boundaries

An event-processing pipeline can produce side effects: sending emails, posting ledger entries, charging payments, granting access, or calling external APIs. If consumers re-run, side effects can repeat. Updating an internal table and emitting an external message rarely share a single ACID transaction.

Design principles:

- Clearly separate pure computations from operations changing external systems.
- Use idempotency keys on retryable requests.
- Record event emission intent in the same transaction as source data updates, e.g., using a transactional outbox.
- Design consumers to tolerate duplicate messages without duplicating business effects.
- Provide compensation mechanisms or manual remediation workflows for irreversible actions.
- Log business identifiers and event IDs to trace full execution lifecycles.

Do not equate "incremental processing" with "small side effects." A tiny event can trigger broad state changes. Impact scope must be determined from business semantics and the permissions a consumer holds.

## 11. Testing and Observing the Three Models

### 11.1. Testing Batch

- Use fixed datasets covering empty, boundary, duplicate, and invalid records.
- Re-run identical batches to verify repeatability and result reproducibility.
- Test period boundaries, time zones, cutoff times, and late-arriving data after batch completion.
- Measure runtime, memory, bytes read, and partitionability.

### 11.2. Testing Incremental

- Build initial data and compute full reference result $Q(D_0)$.
- Apply sequences of insert, update, and delete deltas.
- Compare maintained results after each delta against full recomputation on the corresponding dataset.
- Test multiple changes on the same key, concurrent edits, reversals, and changes spanning multiple groups.
- Test checkpoint recovery and state rebuilding when checkpoints are corrupt or missing.

A core test property is:

\[
R_{\text{incremental}}(D_t) = Q(D_t)
\]

Incremental results must match reference results recomputed from current data. For unordered results, compare as sets or multisets rather than relying on incidental ordering.

### 11.3. Testing Reactive / Streaming

- Send the same event multiple times to verify duplicate handling.
- Reorder events for the same entity and check versioning/final state.
- Send late, missing, and malformed events.
- Kill the consumer after updating state but before committing acknowledgment to verify replay.
- Drive input load beyond processing capacity to verify backpressure, queue limits, and alerts.
- Test time windows, watermarks, and late corrections after provisional window emissions.

### 11.4. Operational Observability

Useful metrics include:

- Latency from event occurrence to result update.
- Input event counts, processed counts, failed or skipped counts.
- Queue depth, oldest message age, and consumption rate.
- Retry counts, duplicate counts, and late-event counts.
- State size, checkpoint duration, and recovery time.
- Drift between maintained results and recomputed reference results.

Do not measure throughput alone. A system can process huge event volumes while results lag, arrive out of order, or fail to converge. Tie metrics to business contracts: how stale a report may be, within what SLA transactions must reflect, and maximum tolerable drift.

## 12. Choosing the Right Execution Model

Use these questions to guide selection:

| Question | Suggested Direction |
|---|---|
| Are results needed only hourly, daily, or per accounting period? | Batch is typically simpler and easy to reconcile |
| Must results refresh frequently with short acceptable lag? | Incremental or micro-batch |
| Must actions trigger as soon as a business event happens? | Reactive / change-driven |
| Does data arrive continuously with no clear end? | Stateful streaming with time policies |
| Is full recomputation easy and data size modest? | Batch can be easiest to operate |
| Is full recomputation expensive while changes are small? | Incremental can cut costs |
| Can messages duplicate, arrive late, or reorder? | Needs idempotency, versioning, replay, and reconciliation |
| Are there external side effects? | Needs transaction boundaries, outbox/inbox, and compensation |

You do not have to pick only one model. An architecture might ingest reactive events for fast updates, use incremental processing to maintain reports, and run periodic batch jobs to audit and repair drift. Crucially, every processing path must share the same business semantics and define clear rules when provisional outputs differ from finalized results.

## 13. Checklist for Designing Change-Driven Execution

1. Are inputs bounded periodic datasets or continuous event streams?
2. How quickly must results update after data changes?
3. Can we recompute from scratch, or must we maintain state and deltas?
4. Can data be inserted, updated, deleted, or state-reversed?
5. Can events duplicate, arrive late, drop, or arrive out of order?
6. Are we using event time or processing time; how are windows and watermarks defined?
7. What backpressure, queue bounds, and retry policies does the consumer need?
8. What side effects can occur, and are operations idempotent?
9. How do checkpoints, replay, and reconciliation enable recovery and correctness verification?
10. Can incremental/reactive outputs be compared against a reference batch computation?

Declarative programming describes the conditions of results; batch, incremental, and reactive determine how the system organizes computation as data becomes available or continues changing. Understanding both lets you pick execution strategies that satisfy business latency, cost, and correctness while controlling duplicates, late changes, and side effects.
