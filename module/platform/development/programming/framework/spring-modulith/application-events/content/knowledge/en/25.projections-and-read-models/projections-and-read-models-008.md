# Data Lag

## What is data lag in projections?

In an architecture using application events, write data and read data can be updated at two different points in time. The Orders module commits the order state first; afterward, a listener receives OrderConfirmed and updates the read model for an admin screen.

The interval from when a business change is recorded until the read model reflects that change is called **projection lag**. During that window, the command may have succeeded while queries still return older data.

Example:

1. At 10:00:00, the order is confirmed and the Orders transaction commits.
2. At 10:00:00.150, the listener starts processing the event.
3. At 10:00:00.420, the projection commits the new data.
4. Queries after 10:00:00.420 see the new state.

In the example, the lag from business commit until the read model updates is roughly 420 ms. This figure is illustrative only; production systems must measure according to load and business requirements.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant W as Write model
    participant R as Publication Registry
    participant L as Async projection listener
    participant P as Read model
    participant Q as Query API

    C->>W: Confirm order
    W->>W: Commit transaction
    W-->>C: Command succeeded
    R->>L: Dispatch event after commit
    L->>P: Apply projection
    P-->>L: Commit read model
    Q->>P: Query order summary
    P-->>Q: Return updated data
~~~

Lag is a natural consequence of eventual consistency. The operational goal is not necessarily zero lag; the goal is keeping lag within bounds acceptable to the use case and detecting early when the system exceeds those bounds.

## Distinguishing types of lag

A single number can hide where slowness occurs. Break the flow down into measurement intervals:

| Interval | Meaning |
|---|---|
| Commit-to-dispatch | From when the business transaction commits until the listener starts |
| Queue wait | Time an event waits in the executor or queue before processing |
| Handler duration | Time the listener spends executing projection logic |
| Projection commit | Moment when the read-model transaction commits successfully |
| Query latency | Time the API or database takes to answer a query |
| End-to-end freshness lag | From when the event is recorded until the read model can return fresh data |

For instance, the handler may take only 20 ms while the event waits 8 seconds in the executor. Optimizing the projection's SQL query will not address the primary cause; you must address the backlog or asynchronous processing capacity.

Also distinguish projection lag from database replication lag. Projection lag refers to the read model not yet being updated from events. Replication lag refers to synchronization delay between primary and replica. A query can be slow for both reasons at once.

## Measuring lag from event to read model

An event can carry fields for measurement:

~~~java
public record OrderConfirmed(
    UUID eventId,
    UUID orderId,
    long aggregateVersion,
    Instant occurredAt,
    Instant publishedAt,
    String correlationId
) {}
~~~

Where:

- occurredAt is when the business event occurred, possibly from a domain clock.
- publishedAt is when the publisher created or emitted the event.
- eventId identifies the event emission.
- aggregateVersion helps determine the order of changes for an aggregate.
- correlationId links logs and traces for the same request.

The projection can record when it applied the update:

~~~java
public record ProjectionCheckpoint(
    UUID orderId,
    long appliedVersion,
    Instant appliedAt,
    UUID lastEventId
) {}
~~~

With timestamps measured against the same reliable clock source:

- Publish-to-start = handlerStartedAt - publishedAt.
- Handler duration = handlerFinishedAt - handlerStartedAt.
- Event-to-projection = appliedAt - publishedAt.
- Business-to-projection = appliedAt - occurredAt, if occurredAt and appliedAt share the same time convention.

If the publisher and projection run on different machines, system clocks can skew. Subtracting timestamps directly without synchronized clocks can yield negative or skewed values. Synchronize infrastructure time, use traces to measure duration across spans, or store timestamps from the same database source when exact comparison is required.

Do not use current query time minus business occurrence time as the sole metric if events can be replayed or backfilled. During a historical replay, an old event has an occurredAt from days ago while just now being applied to the projection; that is historical age, not current processing wait time. Store both event time and processing time.

## Percentile tracking and freshness SLOs

Lag typically has a skewed distribution: most events are processed quickly while a small group can wait much longer due to retries, locks, or slow dependencies.

Therefore, track multiple percentiles:

- p50 for the typical experience.
- p95 for most slower requests/events.
- p99 to spot long-tail behavior and rare incidents.
- Max or age of the oldest pending publication to detect long-stuck work.

Example of an illustrative operational target:

| Metric | Example target |
|---|---|
| Projection lag p50 | Under 300 ms |
| Projection lag p95 | Under 2 seconds |
| Projection lag p99 | Under 10 seconds |
| Oldest pending publication | Under 30 seconds |
| Projection success rate | Over 99.9% |

These thresholds are illustrative examples of setting targets, not defaults suitable for every application. Define SLOs based on user needs, traffic, cost, and data criticality.

An SLO must clearly define:

- Where measurement starts: transaction commit or event publish?
- Where measurement ends: when the handler starts or when the read model commits?
- Which event types and which read models are covered?
- Are replays/backfills excluded or included?
- What is the evaluation window?
- What action occurs on breach?

Without agreeing on start and end points, two dashboards can show different numbers while observing the same pipeline.

## Causes of slow projections

### Insufficient executor or worker capacity

Asynchronous listeners typically run via an executor. If worker count is below sustained processing demand, events wait in the queue. An executor with an unbounded queue can grow memory continuously when producers emit faster than consumers process.

Set limits on:

- Maximum thread count.
- Queue capacity.
- Rejection or backpressure policy when the queue is full.
- Thread naming to make log tracing easier.
- Wait timeout and execution timeout.
- Shutdown behavior so in-flight work completes safely.

Do not increase threads indefinitely to cut queue wait. Listeners may concurrently access a database, cache, or API with connection and throughput limits. Excessive concurrency can bottleneck downstream dependencies further.

### Slow handlers or read model queries

Projections can slow down due to missing indexes, multi-table updates, lock contention, or calling external services inside a transaction.

Recommendations:

- Update only the fields required for the read model.
- Batch when multiple events can be grouped safely.
- Create indexes matching real queries and inspect query plans.
- Avoid HTTP calls or long-running tasks inside projection transactions whenever possible.
- Keep transactions short and limit the amount of data read/written.

### Backlog growing faster than processing rate

Let λ be the event arrival rate and μ be the successful processing rate. If over an extended period λ exceeds μ, the backlog grows. Once a backlog builds up, even after the arrival rate returns to normal, the system still needs time to drain the accumulated queue.

Example:

| Quantity | Value |
|---|---|
| Arrival rate | 500 events/second |
| Processing capacity | 400 events/second |
| Backlog growth | 100 events/second |
| Backlog after 10 minutes | Roughly 60,000 events |

This is an idealized calculation, omitting retries, batching, and load variance. It shows that looking only at average per-event processing time is not enough; measure arrival rate, completion rate, and backlog together.

### Retries extending wait times

Events with transient errors can be retried multiple times. An event retrying repeatedly develops a large age even if each handler invocation runs briefly.

Monitor:

- Resubmission or retry counts.
- Exception categories causing retries.
- Age of incomplete publications.
- Retry success rate.
- Wait intervals between attempts.
- Counts of events failing repeatedly for the same reason.

Backoff helps dependencies recover, but increases event completion time. For unrecoverable data errors, repeated retries only prolong lag; establish an appropriate error classification and handling workflow.

### Lock contention and long transactions

Multiple listeners updating the same summary row concurrently can contend on locks. A projection using a single global counter record can become a bottleneck as load rises.

Reduce contention by partitioning data, updating per aggregate, batching, or designing read models so workers rarely write to the same row. When totals are needed, consider storing partial aggregates by key and computing the final sum at read time.

### Unstable external dependencies

If a listener calls a payment API, customer service, or search engine while updating a projection, dependency response times can dominate the entire pipeline.

Separate non-database calls from read-model transactions, apply timeouts, bulkheads, and bounded retries. If dependency results are needed to construct the projection, emit an event or introduce a dedicated workflow step so the waiting state is explicit.

## Lag in Spring Modulith

In Spring Modulith, @ApplicationModuleListener is the way to declare an asynchronous listener invoked after the publishing transaction commits and running in its own transaction per framework semantics.

Basic flow:

1. The publisher updates the write model and publishes an application event within a transaction.
2. The Event Publication Registry records the publication for the tracked listener.
3. The publisher transaction commits.
4. The listener is dispatched asynchronously.
5. The listener updates the read model in a separate transaction.
6. When the listener completes, the publication is marked complete.

Time between steps 3 and 4 is influenced by the executor and dispatch timing. Time between steps 4 and 6 depends on the handler, database, and dependencies.

The Event Publication Registry is useful for observing incomplete publications and supporting recovery based on persistence configuration. However, the registry does not automatically provide all metrics for executor queues, query latency, or data freshness. Add metrics in handlers and read models for the full picture.

If using @TransactionalEventListener(phase = AFTER_COMMIT) without an async mechanism, the listener may run synchronously on the publishing thread after commit. In that case, caller response time can include listener execution time. Choose annotations and executors based on actual latency goals.

To recover publications after a process stops, configure a persistent Event Publication Registry and the right transaction manager. An in-memory implementation cannot retain publication state across restarts.

## Data freshness and API response design

Command APIs and query APIs can reflect two different points in time. For example, POST /orders/{id}/confirm returns success immediately when the Orders transaction commits. GET /order-summaries/{id} may still return PENDING briefly.

Choose a clear API contract:

- Commands return the committed business status and resource ID.
- Read APIs return projection data along with applied timestamps or versions if clients need freshness awareness.
- UIs can show an "Updating" badge when the read model has not yet reached the expected version.
- Client polling should use backoff and timeouts, avoiding tight loops.
- For use cases needing read-your-writes, command responses can include an appropriate snapshot or queries can temporarily read the write model.

You can return a freshness metadata field such as:

~~~json
{
  "orderId": "7c5a...",
  "status": "CONFIRMED",
  "projectionVersion": 12,
  "projectedAt": "2026-11-25T10:00:00Z"
}
~~~

Clients can compare projectionVersion against the version returned by the command. When the read version is below the expected version, the UI knows the projection is still lagging without guessing based on wall-clock time.

Do not force every query onto the write model just to eliminate lag. That undermines read/write separation and increases load on aggregate repositories. Use synchronous reads only for use cases with explicit consistency requirements.

## Projection watermarks and checkpoints

A projection can store the latest applied version or checkpoint. This indicates how far the read model has processed.

Example checkpoint table:

~~~sql
CREATE TABLE projection_checkpoint (
    projection_name VARCHAR(100) NOT NULL,
    aggregate_id UUID NOT NULL,
    applied_version BIGINT NOT NULL,
    last_event_id UUID NOT NULL,
    applied_at TIMESTAMP NOT NULL,
    PRIMARY KEY (projection_name, aggregate_id)
);
~~~

When receiving an event with a new version, the handler updates the projection only if the version is higher than the current checkpoint. If an arriving event jumps from version 10 to 12, version 11 may be missing or processed elsewhere. Depending on business rules, the handler can:

- Accept the version 12 snapshot if the event carries complete state.
- Queue the event waiting for version 11 if ordered deltas must be applied sequentially.
- Record a gap for backfill or investigation.
- Skip updating the projection and leave the publication incomplete for appropriate retry handling.

Per-aggregate watermarks differ from Kafka partition offsets. If a projection consumes multiple partitions or multiple event sources, checkpoints must accurately reflect the ordering scope guaranteed by the system.

## Batching and batch projection updates

Batching can boost throughput when many events update the same type of read model. Instead of opening a transaction per event, a worker can gather a small group and write multiple rows in one transaction.

Benefits:

- Fewer database round trips.
- Takes advantage of bulk inserts or updates.
- Reduces transaction overhead under heavy load.

Risks:

- One failing record can roll back the entire batch.
- Events may wait longer to reach batch size.
- Marking each event's publication complete must be carefully defined.
- Per-aggregate ordering can get complex when a batch holds multiple events for the same aggregate.
- Overly large batch sizes cause long transactions and heavy locking.

Choose batch size and max wait time based on SLOs. Never let events wait indefinitely just because a batch isn't full. For critical low-latency events, process individually or use small batches.

## Backpressure and capacity tuning

When backlog grows, identify the root cause before increasing concurrency. You can tune:

- Executor worker count and queue bounds.
- Consumer or partition count if the projection runs from Kafka.
- Batch size and flush interval.
- Connection pools and transaction timeouts.
- Query plans, indexes, and read-model write patterns.
- Event emission rate or command load if throttling is possible.

A stable system needs average processing capacity exceeding the event arrival rate under expected load, plus headroom for bursts and retries. If capacity barely matches arrival rate, backlogs will struggle to drain after a traffic spike.

When queues fill up, define a clear policy: reject dispatch to retry later, apply backpressure, throttle producers, or offload work to a durable queue. Never silently drop events to keep latency low; data loss is not a backlog solution.

## Testing lag and data freshness

Projection tests should verify both correctness and responsiveness under load.

| Test type | What to measure or verify |
|---|---|
| Handler unit test | Event-to-read-model mapping is accurate |
| Transaction test | Listener runs only after commit; rollback creates no projection |
| Idempotency test | Duplicates do not corrupt data |
| Ordering test | Older versions do not overwrite newer snapshots |
| Integration test | Publication registry and listener coordinate properly |
| Load test | Throughput, queue wait, handler duration, and p95/p99 lag |
| Recovery test | Incomplete publications recover after restart as configured |
| Backfill test | Projection catches up within expected duration |

Measure latency under realistic or production-like load. A test emitting only a few dozen events cannot prove pipeline stability during large bursts.

With asynchronous listeners, use bounded wait mechanisms to verify the read model reaches the expected version. Avoid fixed sleeps. Transaction tests must commit at the right moment to trigger after-commit listeners.

## Observability and alerting

A projection lag dashboard should combine metrics from the application, registry, executor, and database:

- Projection lag p50, p95, p99 by projection name.
- Incomplete publication count and age of the oldest publication.
- Executor active threads, queue size, and task rejections.
- Handler duration and error counts.
- Event arrival rate and projection completion rate.
- Backlog or consumer lag if a broker is involved.
- Database connection usage, lock wait, and query duration.
- Version gaps and events skipped due to stale versions.

Set alerts around SLOs, such as p95 breaching thresholds over a sustained window or the oldest publication exceeding a limit. A single slow event does not necessarily warrant an urgent alert; growing backlog trends and prolonged lag indicate processing capacity cannot keep up.

Do not use event ID or aggregate ID as metric labels due to unbounded cardinality. Use them in controlled logs and traces. Avoid logging sensitive payloads.

## Runbook when a projection lags

When lag exceeds the SLO:

1. Identify which projection is lagging and the scope of affected events.
2. Compare event arrival rate against projection completion rate.
3. Check the age of incomplete publications and listener errors.
4. Check executor queues, task rejections, and concurrency.
5. Inspect handler duration, database locks, connection pools, and external dependencies.
6. Classify repeated retries, out-of-order events, or version gaps.
7. Choose a mitigation: optimize handlers, increase bounded workers, shed/throttle load, batch, or backfill.
8. Confirm the backlog shrinks and p95/p99 returns within the SLO.
9. Document the root cause and update capacity plans if load grew permanently.

Do not delete incomplete publications or skip events just to make dashboard numbers drop. Fix the root cause and verify the read model has caught up with the source.

## Data lag design workflow

When designing a new projection, answer:

1. What is the maximum tolerable lag for the read model?
2. Is lag measured from transaction commit, event publish, or a specific business milestone?
3. Do events carry appropriate timestamps, event IDs, and aggregate versions?
4. Which executor runs the listener and what are its queue bounds?
5. Are handlers short-lived transactionally, idempotent, and protected against stale events?
6. How are retries, resubmissions, and unrecoverable errors handled?
7. How do clients know which version the read model has updated to?
8. Are there checkpoints and data sources for backfill/rebuild?
9. Which metrics, dashboards, and alerts prove the projection meets its SLO?

Data lag is a manageable property of event-driven architectures. When each stage is measured accurately, SLOs match actual needs, backlogs are controlled, and projections are protected by versions and idempotency, the system can leverage asynchronous processing while still delivering sufficiently fresh and predictable read data.

## References

- Spring Modulith Reference — Working with Application Events: https://docs.spring.io/spring-modulith/reference/events.html
- Spring Framework Reference — Transaction-bound Events: https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html
- Spring Boot Reference — Task Execution and Scheduling: https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html
