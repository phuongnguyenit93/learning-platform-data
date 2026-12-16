# Specifications Over Bounded Datasets and Continuous Streams

## 1. Two Perspectives on Data

A declarative program describes the data to retrieve, the conditions to satisfy, or the result to maintain. How you specify it changes significantly depending on whether the data is a bounded set with all elements already present or an event stream that continues arriving over time.

Consider the same business question:

**How many orders are paid in each 5-minute interval?**

With a bounded dataset, the system can read all orders in the target range, group by 5-minute intervals, and return a complete result table.

With a continuous stream, the system must ingest new events, update the results for each time interval, handle late-arriving events, maintain grouping state, and keep running until the query is stopped.

The difference is not just in how data is read. It affects the meaning of the result, when the result is considered complete, how much memory must be retained, recoverability, and how the system is tested.

## 2. Bounded Datasets (Bounded Data)

A bounded dataset is a source with a finite number of elements and an identifiable point of completion.

Examples:

- A list of orders for a closed business day.
- An uploaded CSV file.
- A database table at a specific snapshot.
- A Java collection already created in memory.
- The result of a historical query.

Once the engine has read the entire source and finished all computations, the output can be regarded as the final result for that execution.

A bounded dataset is not necessarily small or already in RAM. A multi-terabyte file is still bounded data. An engine can read by partition, page, or chunk without loading all data into memory at once.

The key point is that the source has a meaningful completion boundary.

## 3. Continuous Streams (Unbounded Stream)

A continuous stream is a sequence of events for which the system knows no natural ending point:

~~~text
event 1 -> event 2 -> event 3 -> event 4 -> ...
                     time continues to pass
~~~

Examples:

- Website click events.
- Payment transactions.
- Device telemetry.
- Service logs.
- Order state changes.
- Vehicle location events.

A stream can continue indefinitely from the application's perspective, even though individual processes or partitions may be restarted.

Because there is no moment when the entire source has been read, a query over a stream is typically a continuous query. It produces new results or updates previous results as events arrive.

## 4. Bounded/Unbounded vs. Batch/Stream Processing

These two pairs of concepts are related, not synonymous:

| Classification axis | One side | Other side |
| --- | --- | --- |
| Data | Bounded: has an endpoint | Unbounded: has no natural endpoint |
| Execution | Batch: processes a set per run | Streaming: processes continuously as data arrives |

A bounded source can be processed record-by-record by a streaming engine. An unbounded source can be sliced into time intervals to create small batches or micro-batches.

Examples:

- A batch engine processing yesterday's logs is bounded batch.
- A streaming engine reading a bounded file record by record is bounded streaming.
- A micro-batch engine reading Kafka events in short intervals is unbounded micro-batch.
- A continuous query processing each new event as it arrives is unbounded record-at-a-time streaming.

When describing a system, clearly state both the shape of the data source and the execution model.

## 5. Declarative Specifications Over Bounded Data

With bounded data, a query usually describes an output relation:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

Meaning:

- Select paid orders.
- Group by customer.
- Compute the total amount per group.
- Return the result table after the query completes.

The author does not specify a loop to read each row or a hash map structure to accumulate totals. The database or query engine chooses an appropriate execution plan.

If the source data does not change within the snapshot and the computation is deterministic, running the same query on the same snapshot typically produces the same result.

## 6. Declarative Specifications Over Continuous Streams

Over a stream, the same requirement needs notions of time and accumulation scope:

~~~text
For each customer and each 5-minute window,
compute the total value of paid orders.
Continue updating as new events arrive.
~~~

A streaming specification must clarify:

- Which timestamp places an event into a window?
- How do windows start and end?
- Are late-arriving events accepted?
- When are results emitted?
- Can already-emitted results be revised?
- How long does the engine retain state?
- If a process restarts, how is state recovered?
- When the source emits faster than the consumer, how is backpressure handled?

Without these decisions, the business question is not precise enough to form a streaming query with stable semantics.

## 7. Static Relations and Streams of Changes

A static relation describes the state of data at a snapshot. A stream can describe:

- Newly appended events.
- Modifications to existing records.
- Deleted records.
- Updates to the results of a continuous query.

For example, a customer table may change over time:

~~~text
INSERT customer 42, tier = GOLD
UPDATE customer 42, tier = PLATINUM
DELETE customer 42
~~~

This is a changelog: a stream representing the change history of a relation.

A pure append-only event stream differs from a changelog containing updates and deletes. The query engine needs to know which kind the source is in order to correctly interpret aggregations, joins, and outputs.

## 8. Append-Only, Upsert, and Retract Streams

Three common data forms:

| Form | Content | Example |
| --- | --- | --- |
| Append-only | Only adds new records | Click event |
| Upsert | Inserts or replaces values by key | Latest state record |
| Retract/changelog | Adds, updates, or retracts prior results | Updated aggregate result |

Append-only is convenient for event counting and summation when there are no corrections.

Upsert requires a stable key to identify which record is being replaced.

A retract stream can emit a negative result or deletion message to signal that an old output is no longer valid. Consumers must understand the changelog rather than simply adding every received record.

Do not add an upsert update as if it were a new business event. Doing so will double-count state.

## 9. A Continuous Query Produces Changing Results

Suppose a stream receives orders:

~~~text
10:01:05  customer=A  total=100
10:02:10  customer=A  total=50
10:03:40  customer=B  total=80
~~~

In the 5-minute window starting at 10:00, the current totals may be:

~~~text
customer A -> 150
customer B -> 80
~~~

If a new event for A arrives, the result can update to 175. If an older event arrives late after the window has already emitted its result, the engine may emit a correction or ignore it depending on policy.

Therefore, the result of a streaming query is often a sequence of result versions over time, not a single final table.

## 10. Event Time, Ingestion Time, and Processing Time

An event can carry multiple timestamps:

- **Event time:** the time the event actually occurred in the domain.
- **Ingestion time:** the time the system received the event into the source or broker.
- **Processing time:** the time the operator processes the event.

Example:

~~~text
Payment event occurred:  10:00:03
Broker received event:   10:00:08
Consumer processed:      10:00:11
~~~

If the query reports revenue by payment time, event time usually reflects business meaning better.

If the goal is to measure system latency, ingestion time or processing time may be more suitable.

Do not use processing time instead of event time simply because it is easier to obtain. The two choices answer two different questions.

## 11. Out-of-Order Events

In distributed systems, the arrival order of events does not necessarily match the order in which they occurred:

~~~text
Event time:
  10:00 -> 10:01 -> 10:02 -> 10:03

Arrival order:
  10:00 -> 10:03 -> 10:01 -> 10:02
~~~

Causes may include:

- Network delay.
- Retries.
- Multiple producers.
- Different partitions.
- Offline devices re-sending buffered data.
- Parallel processing in brokers or consumers.

If an engine groups by event time yet assumes data arrives in order, it may close windows too early and miss events.

## 12. What Is a Watermark?

A watermark is an event-time progress marker that the engine uses to indicate it considers events with an event time earlier than that marker to have arrived sufficiently according to the source's assumptions and watermark strategy.

Example:

~~~text
Watermark = 10:05
~~~

can be understood as the engine assuming that events with event time before 10:05 have been observed. This is an assumption about progress, not absolute proof that no further late events will appear.

Watermarks help the engine decide when a window can emit results or when old state can be cleaned up.

Watermarks are generated according to source or engine rules, for example based on the maximum observed event time minus an out-of-order bound. This bound is a latency estimate for watermark generation; it is not necessarily the same as allowed lateness used to retain state after a window has emitted results.

In multi-partition sources, the aggregate watermark is typically constrained by the slowest-advancing partition. A temporarily idle partition can hold the watermark back and retain state longer. Engines may support marking a partition idle after a period of inactivity, but that decision requires care: if the partition was merely delayed and later emits old events, the watermark may have already advanced too far.

## 13. A Watermark Is Not an Absolute Cutoff

An event with an event time earlier than the watermark can still arrive afterward.

Example:

~~~text
Current watermark: 10:10
New event arrives: event time = 10:04
~~~

This event is a late event relative to the current watermark.

The system must have a policy:

- Drop events that are too late.
- Accept them within an allowed lateness period.
- Update old results and emit corrections.
- Route events to a separate backfill stream.
- Send to a dead-letter or quarantine topic for investigation.

Which policy to choose depends on business requirements and the cost of retaining state.

## 14. Time Windows (Window)

An unbounded stream often needs to be partitioned into bounded scopes to compute aggregates:

- Count clicks per minute.
- Total revenue per hour.
- Error count in the last 10 minutes.
- Average temperature per device session.

Windows bound the set of events participating in a computation. This allows the engine to maintain per-window state and clean up state when it is no longer needed.

A window must define:

- Size or start/end rules.
- The time attribute used.
- Time zone if using local calendar time.
- Emission trigger.
- Late-event policy.
- State cleanup timing.

## 15. Tumbling Windows

A tumbling window has a fixed length and does not overlap:

~~~text
|---- 5 min ----|---- 5 min ----|---- 5 min ----|
10:00         10:05         10:10         10:15
~~~

Each event time belongs to exactly one window if boundaries are clearly defined.

Example:

- 10:00:00 up to before 10:05:00 belongs to the first window.
- 10:05:00 up to before 10:10:00 belongs to the second window.

A common convention is the half-open interval `[start, end)`, inclusive of `start` and exclusive of `end`. This prevents an event exactly on a boundary from being counted in two windows.

## 16. Sliding or Hopping Windows

Sliding windows can overlap:

~~~text
Window A: |------ 10 min ------|
Window B:       |------ 10 min ------|
Window C:             |------ 10 min ------|
~~~

For example, a 10-minute window sliding every 1 minute. A single event can belong to multiple windows.

Hopping windows are typically described by two parameters:

- Size: window duration.
- Slide: interval between consecutive window starts.

If slide is smaller than size, windows overlap. If slide equals size, the result is equivalent to a tumbling window with the same alignment.

Sliding/hopping windows are useful for rolling metrics, but require more state and computation than tumbling windows.

## 17. Session Windows

Session windows group nearby events based on an inactivity gap:

~~~text
Events:  10:00  10:01  10:02            10:20  10:21
Gap:       |-----|-----|                 |-----|

Session 1: 10:00 - 10:02
Session 2: 10:20 - 10:21
~~~

For example, with a 5-minute session gap:

- Consecutive events separated by no more than 5 minutes belong to the same session.
- When the interval exceeds the gap, the previous session can close.

A late-arriving event may bridge two earlier sessions into one larger session. Therefore, session windows may need to merge state and emit corrections.

## 18. Time-Based Windows vs. Count-Based Windows

Not all windows are based on time:

- Time window: groups by event time or processing time.
- Count window: groups every N events.
- Session window: groups by gaps between events.
- Global window: places all events into one logical scope, requiring a custom trigger to emit results.

Count windows depend on arrival order or partition order. They do not necessarily correspond to a business time interval.

A global window over an unbounded source cannot complete on its own without a trigger, eviction policy, or termination condition.

## 19. Window Boundaries and Time Zones

A business day is not necessarily 24 UTC hours. For instance, a day in a time zone can have 23 or 25 hours during daylight saving time transitions.

If the requirement is revenue by local calendar day:

- Identify the business time zone.
- Convert event-time timestamps to local calendar dates using explicit rules.
- Determine day boundaries in that time zone.
- Handle calendar offset changes.
- Store or propagate `Instant` along with any necessary time-zone/calendar context.

Do not add a fixed 24 hours to find the start of the next day if the domain uses a time zone with daylight saving time.

## 20. Triggers: When to Emit Results?

A window determines which events belong to a scope. A trigger determines when the engine emits results.

An engine can emit:

- When the first event arrives.
- After every event.
- Periodically by processing time.
- When the watermark passes the end of the window.
- When a late event arrives within allowed lateness.
- When a count or state condition is satisfied.

Early triggers provide faster results, though those results may be incomplete. Late triggers wait for more data, increasing latency.

Specifications should distinguish early results, on-time results, and late corrections if the engine supports these output types.

## 21. Allowed Lateness and Corrections

Allowed lateness is the period during which the engine continues retaining state to accept events arriving after the watermark has passed the window end.

Allowed lateness is typically measured in watermark progress, not simply elapsed wall-clock minutes. The engine may retain state until the watermark passes window end plus allowed lateness; exact boundary rules depend on the framework.

Example:

- Window ends at 10:05.
- Watermark reaches 10:05 at 10:07.
- Allowed lateness is 2 minutes.
- State may be retained until around watermark 10:07, depending on engine semantics.

If an event belonging to the window arrives within the accepted period, the engine can update the aggregate and emit a correction record.

Once allowed lateness expires, even later events may be dropped or routed to a side output. Exact timing and rules depend on the engine.

## 22. Append, Update, or Retract Outputs

A streaming query can emit results in multiple modes:

**Append output:** only emits new rows; previously emitted rows are not modified.

**Upsert output:** emits a new record replacing the old value by key.

**Retract output:** emits a message retracting the old result and then adds the new result.

Example window aggregate:

~~~text
10:00-10:05, customer=A, total=100
~~~

When a late event brings the total to 125, the engine may:

- Upsert `total=125` for the window/customer key.
- Retract `total=100` and then add `total=125`.
- Emit corrections only to a separate output topic.

Consumers must understand the output contract. If a consumer adds both 100 and 125 as two new results, it will compute the wrong total.

## 23. Stateful and Stateless Operators

Stateless operators only need to process each record without remembering history to compute the result:

- Map fields.
- Filter based on a single event.
- Parse schemas.
- Format conversions.

Stateful operators need to remember information across multiple events:

- Count or sum by key.
- Deduplication over a time period.
- Joining two streams.
- Sessionization.
- Pattern detection.
- Window aggregates.

State can grow with the number of keys, number of windows, retention duration, and data cardinality. Streaming specifications must clearly define state lifetime and cleanup conditions.

## 24. Keyed State and Aggregation

Example of summing amounts by customer:

~~~text
key = customer_id
state[key] = running_total

on event:
  state[key] += event.total
~~~

This illustrates state mechanics, not a requirement for a DSL author to write update loops. A declarative specification might simply state:

~~~text
GROUP BY customer_id
COMPUTE SUM(total)
~~~

The engine chooses how to store state, partition keys, checkpoint, and update results.

Keys must be stable and have clear semantics. If a key changes, the engine may treat it as a different group and will not automatically know to migrate old state.

## 25. State Cannot Grow Infinitely Without a Policy

A keyed aggregation over an unbounded stream may keep an entry for every key ever seen. If key cardinality grows continuously, state can grow forever.

Strategies:

- Time-bounded window state.
- TTL by processing time or event time.
- Capping the number of keys.
- Approximate aggregation.
- Compaction or materialized state.
- Off-heap or external state storage.
- Deleting state upon receiving a tombstone or ending a session.

TTL reduces state size but can alter semantics if events arrive after expiration. Decide whether state expiry is part of the business contract or merely an operational limit.

## 26. Stream-Stream Joins

Joining two streams usually requires retaining state on both sides because one event may arrive before its matching partner:

~~~text
Orders stream ----\
                   +---- Join by customer/order key
Payments stream --/
~~~

For example, matching `OrderCreated` with `PaymentReceived` by `order_id`. Whether payment arrives before or after order, the engine needs to buffer one side while waiting for the other.

Without a time bound, state can grow indefinitely. Therefore, stream-stream joins usually require a time window, temporal bound, or retention policy.

## 27. Window Joins and Temporal Joins

A window join only matches events falling within a defined time range:

~~~text
Order event time:   10:00
Payment event time: 10:03
Join interval:      ±5 minutes
Result:             match
~~~

A temporal join can join an event with the version of a dimension or state table valid at a specific point in time.

For example, an order must be associated with the customer's tier at the time the order was created, not the current tier when the query runs.

The specification must state:

- Join key.
- Time attribute of each side.
- Allowed time interval.
- Late-event policy.
- Policy when multiple versions match.
- How unmatched events are handled.

## 28. Stream-Table Duality

A table can be viewed as the current state of received changes. A changelog stream can be applied to maintain that table.

~~~text
Initial table
    |
    v
Changes: insert/update/delete
    |
    v
Materialized current table
~~~

Conversely, changes to a table can be emitted as a stream for downstream processing.

Stream-table duality bridges historical queries and continuous event processing, but requires defining:

- The table key.
- Semantics of updates/deletes.
- Initial snapshot.
- Starting offset or position in the changelog.
- How snapshot and stream are synchronized to avoid losing or duplicating changes.

## 29. Incremental View Maintenance

A batch query can be understood as defining a view. When source data changes, the engine can update the view by the difference rather than recomputing everything.

Example view:

~~~sql
SELECT customer_id, SUM(total)
FROM orders
GROUP BY customer_id;
~~~

If a new order of 50 is added for customer A, the aggregate can be updated by adding 50 to A's state.

If an order is deleted or `total` changes, the engine needs both negative and positive deltas to adjust the result. This is why changelog and retract semantics matter.

Incremental view maintenance is an efficient way to implement continuous queries. It does not change the logical definition of the view, but requires the engine to retain enough state to compute deltas accurately.

## 30. Stream Aggregates and Result Semantics

Different aggregates have different state characteristics:

| Aggregate | Typical state | Notes |
| --- | --- | --- |
| COUNT | Counter | Adjustable via deltas |
| SUM | Running sum | Must handle updates/deletes |
| AVG | Sum and count | Cannot keep only the average value |
| MIN/MAX | Extreme value and supporting structure | Deleting the extreme value may require extra state |
| DISTINCT count | Key set or approximate structure | State can be large |
| Percentile | Statistical structure | May use approximation algorithms |

An incrementally updated aggregate does not necessarily require only a single scalar variable. For instance, `AVG` must keep both sum and count; if an element is deleted, its value must be subtracted and the count decremented.

## 31. Approximate Aggregation

For high-volume streams, some statistics can tolerate bounded error:

- Cardinality estimation.
- Heavy-hitter frequency.
- Quantiles/percentiles.
- Distinct counts.

Structures like HyperLogLog or Count-Min Sketch reduce memory usage while returning estimated results.

The specification must state:

- Expected error or error bounds.
- Confidence level if applicable.
- State size.
- Mergeability across partitions.
- Behavior when deletes/retracts occur.

Do not present approximate results as exact values. Some algorithms suit append-only streams well but struggle to support retractions; check the engine's capabilities.

## 32. Exactly-Once Is Not Just a Buzzword

Streaming systems commonly discuss processing levels:

- **At-most-once:** an event may be lost, but is never processed more than once under the contract.
- **At-least-once:** an event is processed at least once, possibly multiple times.
- **Exactly-once effect:** the observable result is equivalent to applying each event once within the guaranteed boundary.

Exactly-once typically depends on:

- Source offsets or read positions.
- Checkpointed state.
- Transactional sinks or idempotent writes.
- Consistent recovery between state and output.
- The guaranteed boundaries of the system.

Do not interpret exactly-once as meaning an event traverses the network literally once. Retries and replays can still occur; what must be guaranteed is that the final effect is not duplicated within the contract scope.

## 33. Idempotency and Deduplication

An idempotent sink can receive the same operation multiple times without further changing the final state.

For example, writing order state by `event_id` or `version`:

~~~text
UPSERT order_state
KEY order_id
APPLY only if event_version > stored_version
~~~

Deduplication can use `event_id` and state storing processed IDs over a time window.

Deduplication requires a retention policy. If IDs are forgotten too early, an old retry can be treated as a new event. If kept forever, state can grow unboundedly.

Idempotency at the sink alone does not solve inconsistent state updates and offset commits. You must examine the entire transaction/checkpoint boundary.

## 34. Checkpoints and Recovery

Checkpoints store the state needed to resume processing after failures:

- Source offsets.
- Window state.
- Keyed aggregate state.
- Join buffers.
- Timers.
- Watermark progress.
- Sink transaction metadata if supported.

On restart, the engine restores the checkpoint and replays uncommitted data per the contract.

Checkpointing too frequently incurs heavy I/O; checkpointing too rarely increases recovery time and replay volume. Specifications must define recovery objectives and durability requirements.

## 35. Backpressure and Source Rate

If a producer emits faster than a consumer processes, queues or buffers grow.

~~~text
Producer rate: 100,000 events/s
Consumer rate:  60,000 events/s
Backlog:       grows over time
~~~

Backpressure is a throttling mechanism allowing consumers to signal intake capacity or the system to slow down the source when possible.

Strategies:

- Demand-based flow control.
- Bounded buffers.
- Pausing/resuming partitions.
- Scaling out consumers.
- Dropping or sampling by policy.
- Increasing parallelism if the bottleneck is partitionable.

Do not silently drop critical business events just to keep latency low. If sampling is needed, it must be part of the published semantics.

## 36. Ordering and Partitioning

A stream can be partitioned for parallel processing. Ordering is usually guaranteed only within a partition or by key, depending on the platform.

If ordering by `order_id` is required:

- Partition by `order_id`.
- Define event sequence/version numbers.
- Handle duplicates and out-of-order events.
- Do not assume global ordering across all partitions.

Unbalanced partition keys can cause hot partitions. A single high-volume customer can overload one worker even when the rest of the cluster has spare capacity.

## 37. Event Schemas and Schema Evolution

Event streams are long-lived, and producers and consumers may be deployed at different times. Schemas need versioning and compatibility rules:

- Adding optional fields.
- Changing types.
- Renaming fields.
- Changing enum values.
- Changing timestamp semantics.
- Changing key or partitioning strategies.

Adding a required field that older consumers do not understand can break pipelines. Changing a field's meaning while keeping its name can be more dangerous than a parse error because results still appear valid.

A schema registry or versioned contracts help producers and consumers check compatibility before release.

## 38. Null, Missing, and Tombstones in Streams

In an event stream, distinguish between:

- Field absent.
- Field with `null` value.
- Tombstone event indicating key deletion.
- Field with default value.

A tombstone is not the same as an event with an arbitrary null payload. In compacted topics or upsert changelogs, a tombstone can carry the semantics of deleting the key's current state.

Queries must specify how missing/null values affect filters, joins, and aggregates. Do not treat a missing field as `0` or `false` unless specified by the contract.

## 39. Java Streams and Continuous Data Streams

The Java Stream API in `java.util.stream` describes a pipeline of operations over a data source. It is commonly used with bounded collections:

~~~java
List<Order> paid = orders.stream()
    .filter(order -> order.status() == OrderStatus.PAID)
    .toList();
~~~

The pipeline only executes when a terminal operation is invoked. With a bounded source, a terminal operation like `toList` can complete.

A Java Stream can also be created from a non-terminating source:

~~~java
Stream<Long> sequence = Stream.iterate(0L, n -> n + 1);
~~~

Calling a terminal operation that must traverse the entire stream may never terminate. You can bound it:

~~~java
List<Long> firstTen = sequence.limit(10).toList();
~~~

Java Stream does not natively provide full semantics for event-time windows, watermarks, checkpoints, durable state, or distributed recovery. Those are the responsibilities of a streaming framework or other application components.

## 40. Reactive Streams and Demand

Reactive Streams describes asynchronous communication between a `Publisher` and a `Subscriber`, in which the `Subscriber` can request the number of elements it wants to receive via demand.

This helps throttle transmission rates and prevent unbounded buffering.

The Java Flow API provides the `Publisher`, `Subscriber`, `Subscription`, and `Processor` interfaces. A streaming framework can be built on top of this mechanism.

Backpressure solves data flow and intake capacity. It does not by itself solve event-time semantics, windowing, late events, or exactly-once guarantees.

## 41. Batch SQL and Continuous SQL

Traditional SQL typically describes queries over existing data:

~~~sql
SELECT customer_id, COUNT(*)
FROM orders
GROUP BY customer_id;
~~~

Continuous SQL applies relational query ideas to continuously changing sources. Results are updated as new events or changelogs arrive.

An illustrative syntax in the style of some streaming SQL dialects:

~~~sql
SELECT
    customer_id,
    window_start,
    window_end,
    COUNT(*) AS order_count
FROM TABLE(
    TUMBLE(
        TABLE orders,
        DESCRIPTOR(event_time),
        INTERVAL '5' MINUTE
    )
)
GROUP BY customer_id, window_start, window_end;
~~~

Window function syntax and watermark mechanisms vary across engines. This example illustrates the idea, not portable SQL across all databases.

## 42. Continuous Queries Can Emit Changelogs

A `GROUP BY` query over a stream can update counts after every event. Output is not necessarily append-only rows:

~~~text
Initial:
  customer=A, count=1

After next event:
  customer=A, count=2
~~~

If the sink only supports append, consumers may receive both versions and must interpret them as snapshots/corrections per the contract. If the sink supports upsert, the engine can overwrite by key.

Output specifications must clarify:

- The primary key of the result.
- Append/upsert/retract mode.
- Whether updates can be emitted before the window finishes.
- Whether corrections occur after the watermark.
- How consumers must handle versions.

## 43. DSLs for Bounded and Unbounded Queries

A DSL can express the same computation over both types of sources:

~~~text
query PaidOrders {
  from orders
  where status == PAID
  select customerId, total
}
~~~

With a bounded source, the query returns results after reading the entire source.

With an unbounded source, the query can run continuously but requires an output mode and a state policy. If it includes an aggregate, it needs a window or an appropriate state lifetime strategy.

A DSL should compel the author to declare necessary details rather than silently assuming them:

- Whether the source is bounded or unbounded.
- Time attribute.
- Window strategy.
- Watermark/late-data policy.
- Output mode.
- Retention and state limits.
- Delivery/recovery contract.

## 44. Execution Engines and Plans for Streams

A streaming plan may include:

~~~text
Source
  |
  v
Parse / Validate
  |
  v
Assign event time
  |
  v
Watermark generation
  |
  v
Key / Window
  |
  v
Stateful aggregate
  |
  v
Trigger / Changelog
  |
  v
Sink
~~~

The engine may execute record-at-a-time or in micro-batches. Regardless of execution style, the semantics of event time, windows, late events, and output must be defined.

The plan also needs to describe partitioning, parallelism, state backend, checkpoint interval, and sink transactions if those factors affect result guarantees.

## 45. Determinism and Replay

A query can be replayed from the beginning or from a checkpoint to reconstruct results. For reproducible replay:

- Events have stable IDs or offsets.
- Schema versions are preserved.
- Functions in the query have deterministic semantics.
- Event time is taken from the payload or a deterministic source.
- No implicit dependence on the current wall clock.
- External lookups are versioned/snapshotted or recorded.
- Randomness must be seeded or excluded from computations requiring reproducibility.

If a query calls an API to fetch current exchange rates, replaying a month later may yield different results. Use a rate snapshot from the business timestamp or store lookup results in the event.

## 46. Error Handling and Dead-Letter Streams

An event may fail to parse or violate the schema:

- Missing key.
- Malformed timestamp.
- Invalid decimal.
- Unknown enum value.
- Oversized payload.
- Incompatible version.

Policies:

- Fail the pipeline.
- Drop the event with logging/metrics.
- Route the event to a dead-letter stream.
- Quarantine by partition/key.
- Retry if the error is transient.

Do not infinitely retry unfixable data errors. Dead-letter records should include source offset, schema version, error code, and enough metadata for investigation without exposing sensitive data.

## 47. Testing Bounded Queries

With bounded data, tests typically:

1. Create fixtures.
2. Run the query.
3. Read the completed result.
4. Compare against the expected result.

You should test:

- Empty input.
- Single element.
- Duplicates.
- Null/missing values.
- Boundary values.
- Ordering if required by the contract.
- Aggregations and joins.
- Schema versions.

For SQL queries, distinguish bag semantics (with duplicates) from set semantics when comparing test results.

## 48. Testing Stream Queries

Stream tests must control time and event ordering:

- In-order events.
- Out-of-order events.
- Events exactly on window boundaries.
- Events arriving after the watermark.
- Events within allowed lateness.
- Events arriving after state cleanup.
- Duplicate events and retries.
- Restarts from checkpoints.
- Backpressure.
- Schema evolution.

Do not rely solely on real-time sleeps to test watermarks. The test harness should provide controllable virtual clocks, event timestamps, and watermarks.

## 49. Deterministic Stream Tests with Virtual Time

An illustrative test:

~~~text
Given:
  window size = 5 minutes
  allowed lateness = 2 minutes

Send:
  event A at 10:01, amount=100
  event B at 10:03, amount=50

Advance watermark to 10:05
Expect:
  window [10:00, 10:05), total=150

Send late event C at 10:04, amount=25
Advance watermark within allowed lateness
Expect:
  correction total=175
~~~

The test must specify the output mode to know whether the correction is represented as an upsert or a retract/add.

## 50. Testing Recovery and Delivery Guarantees

To test exactly-once effects:

1. Send a set of events with deterministic IDs.
2. Let the engine update state.
3. Inject failures around checkpoints or sink commits.
4. Restart from checkpoint.
5. Let replay complete.
6. Verify outputs are neither lost nor duplicated per the contract.

Tests should cover failures before/after commit, timeouts when sink state is unknown, and retries of the same event.

Checking only that the consumer received each message once is insufficient. You must inspect the effect at the sink or final state table.

## 51. Observing and Operating Streaming Jobs

Useful metrics:

- Input events per second.
- Processing throughput.
- Backlog and consumer lag.
- Event-time lag relative to the watermark.
- Late event count.
- Dropped/quarantined event count.
- State size.
- Checkpoint duration/failure.
- Restart count.
- Sink commit latency.
- Output correction/retraction count.
- P50/P95/P99 processing latency.

Stalled watermarks can prevent window state from being cleaned up and delay final outputs. Throughput lower than input rate increases backlog. Abnormal state growth may point to key cardinality or an incorrect TTL.

## 52. Choosing Semantics Based on Business Requirements

| Question | Choice to determine |
| --- | --- |
| Does the data have an endpoint? | Bounded or unbounded |
| Need a final result or continuous updates? | Batch result or continuous output |
| Which time defines the event? | Event, ingestion, or processing time |
| What intervals to group by? | Tumbling, hopping, session, or count window |
| When are results emitted? | Triggers and watermarks |
| Are late events accepted? | Allowed lateness/corrections |
| Can output revise old results? | Append, upsert, or retract |
| How long is state retained? | Windows, TTL, and cleanup |
| How are failures handled? | Checkpoints, replay, idempotency |
| Rate exceeds processing capacity? | Backpressure and capacity policy |

No single streaming configuration is optimal for every domain. Choose semantics from the business question first, then select the engine and operational settings.

## 53. End-to-End Example: Revenue by 5-Minute Windows

### Specification

~~~text
For each customer:
  compute total amount of succeeded payments
  in 5-minute event-time windows.

Watermark:
  event-time out-of-order bound is 2 minutes.

Allowed lateness:
  retain state for 2 additional minutes by watermark after window end.

Output:
  upsert by (window_start, customer_id).

Late event:
  update total and emit corrections within allowed lateness.
~~~

### Event schema

~~~json
{
  "eventId": "evt-1001",
  "customerId": "cust-42",
  "status": "SUCCEEDED",
  "amount": {
    "value": "125.00",
    "currency": "USD"
  },
  "eventTime": "2026-12-09T10:02:15Z"
}
~~~

### Logical plan

~~~text
Source(payments)
  |
Validate schema and deduplicate eventId
  |
Assign eventTime
  |
Watermark(eventTime, outOfOrderness=2m)
  |
Filter(status = SUCCEEDED)
  |
TumblingWindow(size=5m, allowedLateness=2m)
  |
GroupBy(window_start, customer_id)
  |
Sum(amount)
  |
Upsert(key=(window_start, customer_id))
  |
Sink(revenue_by_customer_5m)
~~~

### An event sequence

~~~text
10:01 event A, customer 42, amount 100
10:03 event B, customer 42, amount 25
10:06 observe event with eventTime 10:07; watermark passes 10:05
10:07 late event C, eventTime 10:04, amount 10
  (watermark has not yet passed 10:07)
~~~

Window `[10:00, 10:05)` results:

- Initial result: 125 USD.
- After late event: 135 USD.
- Sink upserts the same key with the new value.

This result holds if the late event is still within allowed lateness, the engine's watermark/trigger permits corrections, and amounts are summed in the same currency. If multiple currencies exist, the query must group by currency or apply conversion rules with effective timestamps.

## 54. Common Design Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Treating an unbounded stream like a `List` | Terminal operation never completes | Define continuous queries and outputs |
| Using processing time instead of event time | Reports wrong relative to business time | Specify explicit time attributes |
| Assuming events always arrive in order | Drops late events | Watermarks and lateness policies |
| Not bounding state | Memory grows endlessly | Windows, TTL, cleanup |
| Adding every upsert as a new event | Double-counting | Keys and changelog semantics |
| Treating corrections as new appends | Consumer computes wrong sums | Define output mode |
| Using exactly-once without checking the sink | Effects can still duplicate | Transactions/idempotency |
| Testing with real sleeps | Flaky and slow | Virtual time |
| Not controlling backpressure | Queues grow and jobs lag | Demand, bounded buffers, capacity |
| Replay depending on external clock | Non-reproducible results | Snapshot inputs and functions |

## 55. Specification Design Checklist for Bounded and Unbounded Data

Before implementation, specify:

- Is the source bounded or unbounded?
- Is there a clear snapshot or starting point?
- Does the query return a completed result or a continuous changelog?
- Is event time, ingestion time, or processing time the standard?
- Is there a partition key and ordering contract?
- Which window type, and what size/slide/gap?
- How are window boundaries and time zones defined?
- How are watermarks generated?
- What are the allowed lateness and late-event output?
- When do triggers emit results?
- Is output append, upsert, or retract?
- How long do stateful operators retain keys/state?
- Do stream-stream joins have time bounds?
- What are the deduplication key and retention?
- How far do checkpoints and recovery guarantees extend?
- Do exactly-once effects cover the sink?
- What are the backpressure and overload policies?
- How is schema evolution compatible?
- Do tests cover virtual time, replay, and fault injection?
- Do metrics monitor lag, state, watermarks, and late events?

## Conclusion

Specifications over bounded datasets usually describe a result that can complete once the engine finishes reading the source. Specifications over continuous streams describe a computation living over time, continuously updating as events arrive. Consequently, streaming requires additional semantics for event time, watermarks, windows, late data, state, output changelogs, recovery, and backpressure.

Bounded/unbounded describes whether data ends; batch/stream describes how execution proceeds. These two axes can be combined in various ways. Define the business question and output contract before choosing an engine. Only when time attributes, window boundaries, lateness, state lifetimes, and delivery guarantees are explicitly described can the engine execute, optimize, and test the specification consistently.
