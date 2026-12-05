# Batch Processing

As application event volume grows, processing events one by one can generate many database calls, frequent transaction openings, and numerous small message sends. **Batch processing** groups a set of events or records to process in a single pass, reducing overhead and increasing throughput. However, batching also increases in-memory data, lengthens transactions, and widens the blast radius when a single element fails.

In **SPRING_MODULITH_APPLICATION_EVENTS**, distinguish batching at the application layer, the projection storage layer, and the message broker layer. Each layer has different confirmation boundaries. A batch is considered complete only when every element has been processed or transitioned into a durable error state according to policy.

## 1. What Problem Does Batch Processing Solve?

Suppose a listener receives 1,000 events and each event executes its own update statement. Sequential handling can trigger 1,000 database round trips. By grouping 100 events into a batch, the application can significantly reduce round trips.

Common benefits:

- Reduces database or broker calls.
- Uses prepared statements and network round trips more efficiently.
- Increases throughput when workloads involve many similar small operations.
- Reduces transaction creation overhead when operations can share a transaction.
- Makes traffic throttling easier via batch size and concurrent worker count.

Batching does not automatically speed up every workload. If an operation is bound by a slow query, an external service, or a hot partition, grouping more events may merely add latency. Measure the bottleneck before increasing batch size.

## 2. Distinguish Event, Batch, and Batch Event

There are three distinct concepts:

| Concept | Meaning | Example |
|---|---|---|
| Single event | One independent business occurrence | An order is paid |
| Processing batch | A group of independent events processed in one pass | A worker reads 100 pending events and updates a projection |
| Batch event | One event envelope containing multiple business items | A StockSnapshotImported event containing a list of inventory lines |

Normally, each application event should represent a single business event. Processing in batches is an execution detail that does not need to change the event contract. This lets consumers retry, audit, and deduplicate per event.

A batch event only fits when business semantics genuinely treat the entire group as one unit, such as completing a snapshot import. The contract must then explicitly define atomicity: whether the whole batch succeeds together or each item has an independent outcome. Do not merge unrelated events into one large payload solely to cut message counts if doing so sacrifices per-event error handling.

## 3. At Which Layers Does Batching Sit?

An event flow can batch at several points:

~~~text
Application events
       |
       v
Durable inbox / staging
       |
       v
Batch worker
       |
       v
Projection database batch write
       |
       v
Outbox (if side effects outside the DB are needed)
       |
       v
Kafka producer batching
       |
       v
Kafka topic
       |
       v
Kafka batch consumer
~~~

These layers serve distinct goals:

- **Application batching:** collecting durably stored events for workers to process in groups.
- **Database batching:** executing multiple inserts/updates via a batch API or shared transaction.
- **Producer batching:** Kafka client grouping multiple records before sending a request to the broker.
- **Consumer batching:** consumer fetching multiple records in a single poll and processing them as a group.

There is no need to enable batching at every layer. Pick the point causing real overhead. For example, database batch writes may suffice if listeners spend too much on round trips; producer batching helps when sending many small records; consumer batching can lift throughput when processing independent records.

## 4. Spring Modulith Listeners Are Not Automatically Batch Listeners

A Spring Modulith listener typically receives one application event per handler method invocation:

~~~java
@Component
class OrderProjectionListener {

    private final OrderProjectionService service;

    OrderProjectionListener(OrderProjectionService service) {
        this.service = service;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        service.apply(event);
    }
}
~~~

The **@ApplicationModuleListener** annotation organizes listeners using Spring Modulith mechanisms, including post-commit and asynchronous execution semantics per appropriate configuration. Do not assume the framework automatically groups multiple publications into a single method call accepting a List.

To group multiple events, build a separate accumulation layer or durable inbox. The listener can write events into the inbox in a short transaction; a worker then reads pending rows and processes them in batches. The listener should only complete successfully after the event has been processed or durably handed off to the inbox. Never write to an in-memory queue and return success, because a process restart can lose events already marked complete by the registry.

## 5. Designing a Durable Inbox for Batch Workers

An inbox stores events needing processing along with per-event status. A unique key on consumer and event ID prevents the same event from being recorded twice:

~~~sql
CREATE TABLE event_inbox (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    aggregate_id UUID,
    aggregate_version BIGINT,
    event_type VARCHAR(200) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    processed_at TIMESTAMP,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The listener receives the event and persists it to the inbox:

~~~java
@Component
class OrderInboxListener {

    private final EventInboxRepository inbox;

    OrderInboxListener(EventInboxRepository inbox) {
        this.inbox = inbox;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        inbox.insertIfAbsent(
            "order-summary",
            event.eventId(),
            event.orderId(),
            event.aggregateVersion(),
            "OrderPaid",
            event
        );
    }
}
~~~

Illustrative example; the repository must perform inserts backed by a unique constraint and handle duplicates atomically. Writing to the inbox should share the listener's transaction so that if the insert fails, the publication is not treated as successfully handed off.

Once the inbox transaction commits, the batch worker can process independently. At that point, the Event Publication Registry tracks that the event was delivered to the listener; the inbox tracks pending projection work. The two statuses carry different meanings.

## 6. Claiming Batches Safely Across Multiple Workers

When multiple instances run batch workers concurrently, they must not claim the same event. One PostgreSQL implementation uses row-level locks and SKIP LOCKED:

~~~sql
SELECT consumer_name, event_id, payload
FROM event_inbox
WHERE status = 'PENDING'
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
ORDER BY received_at, event_id
FOR UPDATE SKIP LOCKED
LIMIT :batch_size;
~~~

In a short transaction, a worker selects a batch of rows and transitions them to in-progress status or attaches a lease. Other workers skip locked rows and pick up a different group.

If a transaction cannot hold locks throughout processing, use leases:

- Claim the rows and record the worker ID alongside a lease expiration timestamp.
- Commit the claim to release the transaction.
- Process the batch outside the claim transaction.
- Finalize completion or schedule a retry in a separate transaction.
- Another worker may reclaim rows only once the lease expires.

Leases must have a timeout and a renewal mechanism if batch processing runs long. If a worker crashes, the lease expires so events can be picked up again. Do not hold a database transaction open while making HTTP calls or waiting on a broker.

SKIP LOCKED syntax is database-specific. For other database engines, use an equivalent claim mechanism such as conditional optimistic updates or queue partitioning.

## 7. Choosing Batch Size and Wait Time

Batch size is the maximum number of events processed in one pass. Larger batches lower per-event overhead but increase memory usage, processing duration, and rollback scope.

Multiple trade-offs must be weighed:

| Factor | Impact When Batch Is Too Large |
|---|---|
| Memory | More payloads and objects held concurrently |
| Transaction duration | Locks and connections held longer |
| Failure scope | One error can force many events to retry |
| Latency | First event in a batch waits for a full group or timeout |
| Database load | Large write bursts can saturate connection pools and I/O |
| Fairness | One large batch can occupy a worker for a long time, delaying other events |

Start with a small batch size, measure throughput and p95/p99 processing latency, and adjust incrementally. Values such as 50, 100, or 500 are starting points for experiments, not universal defaults.

Combine both a count threshold and a batching wait timeout. For example, a worker flushes when 100 events accumulate or when the oldest event has waited 500 ms. This balances throughput with latency during low traffic.

Never wait indefinitely to fill a batch. At low traffic, a flush timer ensures events still process within business latency bounds.

## 8. Batch Writes with JdbcTemplate

For many similar operations, JdbcTemplate supports batchUpdate to reduce round trips:

~~~java
@Repository
class OrderProjectionBatchWriter {

    private final JdbcTemplate jdbc;

    OrderProjectionBatchWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void upsertAll(List<OrderSummaryRow> rows) {
        jdbc.batchUpdate(
            """
            INSERT INTO order_projection (
                order_id, status, total_amount, version, updated_at
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE
            SET status = EXCLUDED.status,
                total_amount = EXCLUDED.total_amount,
                version = EXCLUDED.version,
                updated_at = EXCLUDED.updated_at
            WHERE order_projection.version < EXCLUDED.version
            """,
            rows,
            rows.size(),
            (statement, row) -> {
                statement.setObject(1, row.orderId());
                statement.setString(2, row.status());
                statement.setBigDecimal(3, row.totalAmount());
                statement.setLong(4, row.version());
                statement.setTimestamp(5, Timestamp.from(row.updatedAt()));
            }
        );
    }
}
~~~

This example uses PostgreSQL upsert syntax and Spring JDBC's batch API. Adapt the SQL, data types, and batch API to your specific database and Spring version.

Batch writes do not automatically prevent duplicate event application. If an event is redelivered, the upsert statement needs a version guard or inbox deduplication. For cumulative arithmetic updates, record the processed event ID in the same transaction before applying the delta.

## 9. Batching with JPA and the Persistence Context

With JPA, calling save on many entities does not mean they are all sent to the database in a single batch statement. Hibernate must be configured for JDBC batching, and entities must be flushed in groups.

Key points to watch:

- Configure an appropriate batch size in Hibernate.
- Call flush periodically to send SQL to the database.
- Call clear periodically to free the persistence context.
- Avoid holding tens of thousands of managed entities inside a single transaction.
- Check ID generation strategies, as some strategies restrict JDBC insert batching.
- Inspect actual executed SQL to confirm batching is active.

Example loop by chunk:

~~~java
@Transactional
public void persistChunk(List<OrderSummary> summaries) {
    int count = 0;

    for (OrderSummary summary : summaries) {
        entityManager.merge(summary);
        count++;

        if (count % 100 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

The number 100 is illustrative. If the method is invoked with a huge list, the transaction still spans the entire method even though the persistence context is cleared. To cap transaction duration, split the list into chunks and invoke each chunk in its own transaction.

Also note that merge can issue SELECT queries depending on mappings and entity state. For bulk projection writes, JdbcTemplate or native upserts often fit better than the JPA entity lifecycle.

## 10. Choosing Transaction Boundaries per Chunk

There are two common approaches:

| Approach | Advantage | Trade-off |
|---|---|---|
| One transaction for the whole batch | Everything succeeds or rolls back together | Long transactions, long locks, one error rolls back everything |
| One transaction per chunk | Bounds rollback scope and resource hold time | An overall batch may complete partially |

A batch of 1,000 events can be divided into 10 chunks of 100 events, each in a separate transaction. If the 7th chunk fails, earlier committed chunks stay intact; the worker only needs to continue or retry the remaining pending events.

Do not mark the entire batch complete before all chunks are persisted. Per-event or per-chunk status must remain granular enough to recover after a crash. If external side effects exist outside the database, write to an outbox in the same transaction as the projection and dispatch via a separate worker.

## 11. Handling Errors Inside a Batch

A batch can contain many independent events. When one event fails, choose between two semantics:

- **All-or-nothing:** the whole batch rolls back if any item fails. Fits when items form one atomic business unit.
- **Per-item result:** each event has its own outcome; successful items complete, while failed items are retried or quarantined. Fits independent events.

Never let a single poison event block other events indefinitely if business semantics allow independent processing. You can split a batch on failure to isolate the failing item, while capping split attempts to prevent exponential retry overhead.

A practical strategy:

1. Attempt to write the batch in a transaction.
2. On success, mark all items processed.
3. On transient database failure, retry the whole chunk after backoff.
4. On a data error from a single item, split the chunk or process items individually to isolate the bad record.
5. Move permanently failing items to quarantine, preserving the event ID and failure reason.
6. Confirm item success only after both business data and inbox status have committed.

Never catch an exception in a batch and mark all items successful. Partial outcomes must be represented explicitly in persistence.

## 12. Idempotency and Re-processing Batches

A batch worker can crash after committing to the database but before updating inbox status or acknowledging broker messages. On restart, some items may be processed again.

Design idempotency at the individual event level:

- The inbox has a unique constraint on consumer and event ID.
- Projections store the applied aggregate version or sequence.
- Upserts update only when the incoming event is newer.
- Cumulative operations use a ledger or deduplication check before adding.
- Replays preserve the original event ID.
- Inbox status and projection updates share the same transaction when stored in the same database.

Do not merely record a batch ID and treat the entire batch as processed. If a batch is re-grouped or item order changes, a batch ID cannot reliably identify which individual events finished.

If a batch contains events from multiple aggregates, each aggregate needs its own version guard. Do not apply a single version check across the entire batch.

## 13. Ordering Under Concurrent Processing

Batching and concurrency can alter processing order. If events are independent, they can be distributed across multiple workers. If events for the same aggregate require sequential handling, keep them on the same partition or processing key.

Common approaches:

- Group events by aggregate ID before processing.
- Preserve version order within each group.
- Run in parallel across aggregates while keeping execution sequential within an aggregate.
- Use aggregate-based Kafka keys so related records land on the same partition.
- Detect version gaps and wait or retry instead of applying deltas out of order.

Do not assume ORDER BY received_at guarantees business order. Timestamps can collide or skew. Use aggregate version/sequence when provided by the source.

## 14. Batching in Kafka Producers and Consumers

Kafka producers can automatically batch records per partition before sending. Key configuration settings:

~~~yaml
spring:
  kafka:
    producer:
      properties:
        batch.size: 32768
        linger.ms: 5
        compression.type: zstd
~~~

The values above are illustrative only. batch.size is the batch size threshold in bytes; linger.ms gives the producer extra time to accumulate records before sending; compression.type selects the compression algorithm. Increasing linger can increase throughput while also increasing latency. Producer batches are grouped per partition, not as a business transaction spanning multiple events.

On the consumer side, Spring Kafka can configure a batch listener to receive multiple records in one poll:

~~~java
@KafkaListener(
    topics = "inventory.stock-reserved.v1",
    groupId = "projection-service"
)
void consume(List<StockReserved> events) {
    projectionService.applyBatch(events);
}
~~~

This example must be paired with a container factory configured for batch listening and an appropriate deserializer. Factory settings, acknowledgment modes, and APIs may differ by Spring Kafka version.

If a consumer batch listener processes part of a batch and then fails, understand precisely which offsets are committed and which records will be redelivered. Depending on requirements, handle the entire batch atomically or use per-record acknowledgment/error handling. Never commit offsets for records that were neither processed nor durably saved to an inbox/DLT.

## 15. Backpressure and Resource Limits

If producers emit events faster than consumers can process them, the backlog grows. Raising batch size cannot resolve a sustained throughput deficit.

Control:

- Concurrent batch worker count.
- Maximum batch size and batch accumulation wait time.
- Concurrent database requests.
- Connection pools and I/O limits.
- Kafka consumer max.poll.records and max.poll.interval.ms aligned with processing duration.
- Retry rates and concurrency toward external dependencies.
- Backlog thresholds that trigger producer throttling or alerts.

When backlogs climb, reduce concurrency toward overloaded dependencies, add workers if spare resources exist, or pause non-urgent lanes. Raising consumer count past partition count does not increase parallelism on a topic without adding partitions or topics.

Backpressure should propagate cleanly. Avoid letting workers pull massive batches and hold them in memory while the database is slow.

## 16. Observing Batch Processing

Measure throughput alongside latency and error rates:

| Metric | Meaning |
|---|---|
| event_batch_size | Actual number of events in each batch |
| event_batch_duration | Duration to process one batch |
| event_batch_items_total | Total items processed |
| event_batch_failure_total | Number of failed batches |
| event_batch_partial_failure_total | Number of batches with failing items |
| event_batch_retry_total | Number of batch/chunk retries |
| event_batch_queue_depth | Number of items waiting |
| event_batch_oldest_age | Age of the oldest waiting item |
| projection_write_duration | Duration of projection writes |
| kafka_consumer_lag | Consumer lag behind the latest log offset |

Logs should capture batch ID, worker ID, item count, start/end timestamps, success count, retry count, and failed event IDs when investigating. Do not log full payloads.

Do not use batch ID, event ID, or aggregate ID as metric tags because of high cardinality. Use event type, destination, consumer group, and outcome as tags.

## 17. Testing Batch Processing

Tests should verify both data outcomes and recovery behavior:

1. Batches smaller than max batch size still flush when the wait timer expires.
2. Batches reaching the item limit process immediately.
3. Batch writes produce accurate data and reduce persistence calls as designed.
4. Duplicate events do not cause duplicate side effects.
5. A failing item follows the chosen all-or-nothing or per-item semantics.
6. A worker stopping mid-batch recovers cleanly from durable state.
7. Two concurrent workers do not claim the same item.
8. Events for the same aggregate maintain proper ordering/versioning.
9. Transaction rollbacks do not let the inbox mark completion when projections did not commit.
10. Kafka offsets commit only after the batch or items are processed or durably recorded as errors.
11. Backpressure bounds concurrency and queue growth.
12. Varying batch sizes does not change business outcomes.

Use appropriate test databases and brokers to verify locking, batch SQL, acknowledgments, and offsets. Mock repositories can verify orchestration, but they do not prove batching is actually performed by the database driver.

## 18. Pre-Production Batch Checklist

Before enabling batch processing in production, confirm:

- You know exactly which layer needs batching and have measured the bottleneck.
- Independent events vs. business batch events are clearly distinguished.
- Listeners acknowledge only after events are processed or durably handed off.
- The inbox has unique event IDs and per-item status tracking.
- Batch size is bounded by item count, bytes, and wait time.
- Claiming/leasing is safe across multiple concurrent workers.
- Transactions are chunked to bound duration and rollback scope.
- Upserts and deduplication guarantee idempotency.
- Per-aggregate ordering is preserved when business rules require it.
- Clear policies exist for per-item failures, retries, quarantine, and replay.
- Kafka producer/consumer batching and acknowledgments are configured consistently.
- Backpressure, metrics, logs, and alerts are in place.
- A mechanism exists to shrink batch size or disable workers when dependencies overload.

Batch processing boosts efficiency when many events execute similar operations, but it is safe only when per-event status continues to be tracked. Combining a durable inbox, bounded batch sizes, chunked transactions, idempotency, ordering, and backpressure enables a Spring Modulith application to increase throughput while still recovering accurately when part of a batch fails.
