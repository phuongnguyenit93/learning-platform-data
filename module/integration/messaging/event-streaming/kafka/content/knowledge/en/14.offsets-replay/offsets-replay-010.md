# Designing Rate-Limited and Side-Effect-Safe Replay

## Objectives

Replay is the act of re-reading previously written Kafka records to rebuild projections, backfill data, fix processing bugs, or recover consumers. Replay can place heavy load on brokers and downstream systems. If a consumer replays events and triggers side effects such as charging money, sending emails, or creating orders again, a business operation can be duplicated even though Kafka is merely re-reading old data.

A safe replay process needs clearly defined record scope, read rate limits, checkpoint storage, side-effect handling policies, and pause/resume controls. This lesson focuses on designing replay that is rate-limited and prevents duplicate business side effects.

After this lesson, you will be able to:

- Distinguish replay from retries and normal consumer restarts.
- Choose between a dedicated group, resetting the current group's offsets, or a dedicated replay topic depending on the goal.
- Define replay scope by partition, offset, or timestamp.
- Design rate limits by records/second, bytes/second, and downstream capacity.
- Use bounded queues, worker pools, and `pause()`/`resume()` to create backpressure while keeping polling alive.
- Prevent duplicate side effects using event IDs, inbox/deduplication, and idempotency keys.
- Monitor progress, checkpoints, errors, and stop/resume capability during replay.
- Perform controlled replay using Kafka CLI, Java consumer, and Spring Kafka.

## 1. What Is Replay and When Is It Needed?

Replay means re-reading some or all records that already exist in Kafka. A consumer can re-read by changing offsets, using a new consumer group, or reading from a copied topic. Kafka does not inherently know that this read is a business replay; to the broker, these are still normal record fetches.

Common scenarios:

- Rebuilding a read model/projection after fixing a bug in the consumer.
- Backfilling historical data for a new service.
- Re-running a time window to fill in missed data.
- Validating new processing logic on historical data.
- Recovering a consumer group after discovering committed offsets advanced too early.
- Reprocessing records from a dead-letter topic after fixing the root cause.

Replay differs from retry in scope and purpose:

| Concept | Meaning | Example |
|---|---|---|
| Retry | Re-attempting a failed operation during current processing | Consumer retries a record because the database is temporarily unavailable |
| Restart/resume | Consumer restarts and resumes from committed offset | Pod restarts, consumer reads the next record |
| Replay | Intentionally re-reading records already existing in the log | Rebuilding a projection from the first offset or a specific timestamp |
| Reprocess from DLT | Re-reading records previously routed to a dead-letter topic | Fixing bad data and feeding it back into the processing flow |

Replay can span millions of records and multiple days of data. Therefore, a clear plan for load, scope, and business impact is needed before running it.

## 2. Choosing a Replay Strategy

Three common implementation strategies are using a separate group ID, resetting the current group's offsets, or creating a separate replay stream/topic.

| Strategy | How It Works | Appropriate When | Risks/Caveats |
|---|---|---|---|
| Dedicated consumer group | Create a new group, read the topic independently from the production group | Backfill, rebuilding a new projection, testing logic | Can cause duplicate side effects if sharing write targets |
| Reset current group offsets | Stop consumer group, reset committed offsets, then restart | Recovering that specific consumer group | Alters production read position and may replay business actions |
| Separate replay topic/stream | Copy target records to a separate topic or pipeline | Fine-grained access, rate, audit, and routing control | Must preserve source metadata and avoid publish/consume loops |

### 2.1. Prefer a Dedicated Group for Independent Backfill

For example, production uses `orders-projection`. To rebuild the projection from scratch, create a new group such as `orders-projection-replay-20261120`. The replay group maintains its own committed offsets, so re-reading does not change the production group's offsets.

Both groups still read from the same physical partition logs of topic `orders`. This does not duplicate data inside Kafka, yet it adds fetch traffic, network load, and broker processing load. If replay runs alongside production, rate-limit it so it does not saturate cluster capacity.

A separate group also does not automatically prevent duplicate side effects. If production and replay both write to the same business table or call the same API, both may apply the same event. Isolate the replay target or apply idempotency/deduplication.

### 2.2. Reset Current Group When Recovering That Consumer

Resetting production group offsets is useful when you need to re-read a range of records within that exact group. However, all consumer members of the group must stop before resetting. If reset while consumers are still running, consumers may keep committing newer offsets and overwrite the reset result.

Safe workflow:

1. Announce a maintenance window and stop all group members.
2. Record current committed offsets per partition for comparison.
3. Run `--dry-run` and confirm target offsets.
4. Execute the reset.
5. Verify offsets changed as expected.
6. Start consumers and monitor lag, side effects, and processing errors.

If the goal is building a new projection while production keeps running, a separate group is usually easier to control than resetting a group actively serving production.

### 2.3. Dedicated Replay Topic

A pipeline can read the source topic, filter the target replay scope, and publish to `orders.replay`. Replay consumers read this topic with a dedicated group. When copying, preserve source metadata such as `originalTopic`, `originalPartition`, `originalOffset`, `originalTimestamp`, `eventId`, and `replayRunId` in headers or an envelope.

Never publish replayed records back to the source topic being read by the same consumer without an explicit loop-prevention condition. Never strip source markers or generate a new `eventId` for the same event merely because it was routed to a replay topic.

## 3. Defining Replay Scope

Replay must have a clear start and end point. Kafka stores offsets per partition, so there is no single global offset for an entire topic.

Ways to define scope:

- **From earliest retained log:** start at the earliest offset still remaining in each partition.
- **From a specific offset:** used when the exact position to re-read in a partition is known.
- **From a timestamp:** look up the first offset with a matching timestamp in each partition.
- **By time window:** choose start and end timestamps, then determine the corresponding offsets per partition.
- **By list of keys/event IDs:** consumer reads within a reasonable offset range and filters by business fields; filtering by key does not automatically skip other offsets in the log.

| Scope | Selection Method | Key Points |
|---|---|---|
| Whole topic | All partitions from earliest | Can only read data still within retention/compaction |
| Single partition | Partition ID and offset/timestamp | Must keep exact partition when reconciling checkpoints |
| From a point in time | Timestamp per partition | Timestamps are not a global order and may not be exact |
| Offset range | Start/end offsets per partition | End offset is typically treated as exclusive in read loops |
| Set of event IDs | Filter payload or auxiliary index | May require scanning many records; estimate load |

### 3.1. Retention and Log Compaction Limit Replay

Replay can only read data Kafka still retains. If records were deleted by `retention.ms`/`retention.bytes`, consumers cannot rewind to them via offset reset. For compacted topics, Kafka may keep only the latest value per key and remove older versions. Compacted topics therefore do not necessarily hold a complete history of all events.

If long-term replay is needed, design an appropriate archive or event store, inspect retention before starting, and save checkpoints per partition. `auto.offset.reset=earliest` means starting from the earliest surviving offset, not recovering deleted records.

### 3.2. Timestamps and Offsets

Kafka supports looking up offsets by timestamp per partition. Timestamps may be `CreateTime` provided by the producer or `LogAppendTime` assigned by the broker depending on topic settings. Do not treat timestamps as a global ordering across partitions, and do not assume every partition has a record at the exact requested timestamp.

When replaying from a timestamp, log the actual offsets discovered for each partition. Compare them against `beginningOffsets()` and `endOffsets()` to confirm the available range.

## 4. Separating Replay from Business Side Effects

Re-reading an event is a technical operation. Applying an event to a target system is a business operation. These two concerns should be designed separately.

For example, `PaymentCaptured` was already processed by the production consumer and recorded as paid. If replaying this event invokes the old handler directly, the application might call the payment gateway or add revenue a second time. This is a design flaw if replay is treated as a command to re-execute actions.

Before running a replay, classify consumer side effects:

| Processing Type | Examples | Suitable Replay Policy |
|---|---|---|
| Rebuildable projection | Summary tables, search indexes, caches | Use a separate replay table/index, then swap or rebuild in a controlled way |
| Deduplicatable state updates | Order updates by event ID | Persist processed event ID atomically with state updates |
| Sending notifications | Email, SMS, push notifications | Suppress duplicate sends or run replay in notification-disabled mode |
| Financial/irreversible actions | Capture/refund, money transfers, inventory deduction | Never re-invoke the action; reconcile or only rebuild projections from recorded facts |
| External API calls | Create ticket, create shipment | Use target system idempotency keys or dry-run mode |

An event describes a fact that already occurred; replaying an event does not mean re-issuing a command. If a consumer triggers commands or non-idempotent side effects, add protective boundaries before replaying.

## 5. Idempotency and Deduplication via Event ID

Each business event should have a stable `eventId`. When the same event is re-read, the producer/replay pipeline preserves that ID. Consumers record processed event markers to apply side effects only once.

### 5.1. Inbox / Processed Events Table

Example PostgreSQL table:

```sql
CREATE TABLE processed_events (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

The consumer inserts the event ID and updates the projection within the same database transaction:

```sql
BEGIN;

INSERT INTO processed_events (event_id, event_type)
VALUES (:event_id, :event_type)
ON CONFLICT (event_id) DO NOTHING;

-- Apply the projection only if INSERT added a new row.
-- If event_id already exists, skip the side effect for this event.

COMMIT;
```

In real applications, check the inserted row count or use `RETURNING` to detect whether the event is new or already processed. Apply projection updates only when insertion succeeds. Both deduplication and projection updates must reside in the same database transaction so you never end up saving the marker while failing the business update, or vice versa.

### 5.2. JDBC Processing Example

```java
public void applyOnce(EventEnvelope<OrderCreated> event) {
    transactionTemplate.executeWithoutResult(status -> {
        int inserted = jdbcTemplate.update("""
                INSERT INTO processed_events (event_id, event_type)
                VALUES (?, ?)
                ON CONFLICT (event_id) DO NOTHING
                """,
                event.eventId(), event.eventType());

        if (inserted == 0) {
            // Event already applied; replay causes no duplicate side effect.
            return;
        }

        orderProjection.apply(event.data());
    });
}
```

This example assumes a database supporting `ON CONFLICT DO NOTHING` such as PostgreSQL and that `transactionTemplate` shares the same transaction manager as `jdbcTemplate`. For other databases, substitute the corresponding insert-if-absent syntax. Do not use independent transaction managers for the two operations if atomicity is required.

### 5.3. Side Effects Outside the Database

If the consumer calls external APIs, a database transaction cannot be atomic with external systems. Use stable idempotency keys—commonly `eventId`—if the target API supports them. Where target idempotency does not exist, implement an outbox/command state machine, reconciliation, or manual remediation for indeterminate outcomes.

Do not truncate `processed_events` just to run a full replay. If a projection rebuild is needed, use a new namespace/table for the replay, verify, and cut over traffic; retain the production dedup table per appropriate retention rules.

## 6. Replay Modes and Side-Effect Routing

A consumer can identify replay via deployment configuration, group ID, headers, or replay run metadata. Do not rely solely on group naming for safety; use explicit configuration and deployment access controls.

Example envelope/header:

```json
{
  "eventId": "8b8a4d9f-6d9a-4d8b-9e75-3c8a5c7e4f10",
  "eventType": "OrderCreated",
  "aggregateId": "ORD-1001",
  "occurredAt": "2026-11-20T08:00:00Z",
  "replay": {
    "runId": "orders-backfill-20261120-01",
    "originalTopic": "orders.events",
    "originalPartition": 2,
    "originalOffset": 48120
  },
  "data": {
    "orderId": "ORD-1001",
    "customerId": "CUS-01",
    "totalAmount": 125000
  }
}
```

`replay` metadata can be placed in Kafka headers instead of the payload if the business schema should not carry operational metadata. The original `eventId` and event payload must stay intact; `runId` solely identifies the replay run.

Useful routing modes:

- **Projection rebuild:** write to a new projection, without sending emails or invoking business APIs.
- **Validation/dry-run:** execute logic and log comparison results without committing side effects.
- **Repair:** update only specific records identified as corrupted, with idempotency keys and audit logging.
- **Re-drive DLT:** reprocess failed records after fixing root causes, preserving original event IDs.

Have separate configuration flags for dangerous side effects and disable them by default during replay. Never grant replay consumers shared credentials with permission to capture payments, transfer funds, or perform irreversible actions when their task is solely rebuilding a projection.

## 7. Rate-Limiting Replay

Replay consumers can read faster than production consumers because they do not wait for live data. Left unconstrained, they can saturate network, disk reads, broker CPU, database connection pools, or API quotas.

Configure limits across multiple dimensions:

- **Records/second:** suitable when record sizes are relatively uniform.
- **Bytes/second:** protects network and systems when payloads are large or uneven.
- **Concurrent in-flight:** caps tasks awaiting completion in workers or downstream.
- **Per-partition rate:** prevents a hot partition or key from consuming the entire quota.
- **Downstream budget:** keeps requests/transactions below database/API capacity.

For example, replay targets 200 records/second, yet records vary in size. If you only cap records/s, a burst of 2 MB payloads creates vastly higher bandwidth than 2 KB payloads. Limit bytes/s as well or measure batch size.

### 7.1. Token Bucket

Token bucket is a common rate-limiting algorithm. A bucket has capacity `B` and refills `R` tokens per second. Each record consumes a token; large records can consume tokens proportional to byte size. The bucket allows short bursts up to capacity while keeping the long-term average rate near `R`.

\[
tokens(t) = \min(B, tokens(t_0) + R \times (t-t_0))
\]

For example, capacity 40 tokens, refill 200 tokens/second. Replay can burst up to 40 records when full, then sustain an average of roughly 200 records/second.

If multiple workers or replay pods run, an in-process limiter does not bound the cluster-wide rate. For example, four pods each capped at 200 records/second can produce 800 records/second total. For a global quota, divide the quota across instances or use a distributed/centralized rate limiter.

### 7.2. Backpressure via Bounded Queues

Do not poll indefinitely and push unbounded records into a queue. Use a bounded queue to cap memory. When the queue nears capacity, the poll thread pauses the relevant partitions. Once workers drain items and the queue drops below a resume threshold, the poll thread resumes fetching.

`pause()` does not leave the group and does not alter partition assignments. The consumer must still keep calling `poll()` to drive group protocol, heartbeats/rebalances, and other events. Never block the poll thread with long `Thread.sleep()` calls or unbounded token waits.

If a worker pool uses a rate limiter, let workers wait for tokens within queue bounds while the poll thread continues polling. Limit in-flight tasks and commit offsets only after contiguous per-partition completion.

### 7.3. Time Windows and Concurrency Limits

Replay should have both a rate limit and an operational deadline. Rate limits control speed; deadlines govern permitted execution windows. If downstream latency rises or error rates cross thresholds, reduce quota or pause replay. When production lag or latency approaches SLO limits, replay should yield resources.

## 8. Java Kafka Consumer: Dedicated Replay Group and Rate Limiting

The example below illustrates a consumer running with a separate group ID and using Guava `RateLimiter` inside workers. A single poll thread owns `KafkaConsumer`; workers never invoke consumer APIs. The snippet focuses on architectural boundaries, while completion tracking, bounded dispatch, and transaction dedup must be fully implemented per application.

```java
import com.google.common.util.concurrent.RateLimiter;
import org.apache.kafka.clients.consumer.*;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-replay-20261120-01");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 100);

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
RateLimiter rateLimiter = RateLimiter.create(200.0); // records/second per process
ThreadPoolExecutor workers = new ThreadPoolExecutor(
        4, 4, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(400));

consumer.subscribe(List.of("orders.events"));

try {
    while (running) { // running managed by application lifecycle
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(100));

        for (ConsumerRecord<String, String> record : records) {
            TopicPartition tp = new TopicPartition(
                    record.topic(), record.partition());
            registerDispatched(tp, record.offset());

            try {
                workers.execute(() -> {
                    try {
                        rateLimiter.acquire(); // Wait in worker, do not block poll thread
                        ReplayEvent event = deserialize(record.value());
                        processedEventService.applyOnce(event); // Inbox/dedup transaction
                        completed.offer(new Completed(tp, record.offset(), null));
                    } catch (Exception ex) {
                        completed.offer(new Completed(tp, record.offset(), ex));
                    }
                });
            } catch (RejectedExecutionException full) {
                // Production implementation must hold records in a bounded pending
                // buffer and pause partitions; never drop records.
                pendingDispatch.add(new PendingRecord(tp, record));
                consumer.pause(Set.of(tp));
            }
        }

        drainCompletedAndAdvanceContiguousOffsets(completed);
        dispatchPendingWhenCapacityAvailable(consumer, workers, pendingDispatch);
        commitOnlyContiguousCompletedOffsets(consumer);

        resumePartitionsBelowBacklogThreshold(consumer, workers, pendingDispatch);
    }
} finally {
    // Stop dispatch, drain tasks with timeout, commit completed prefix,
    // then close consumer on the poll thread itself.
    stopDispatchAndDrainWorkers(workers);
    commitOnlyContiguousCompletedOffsets(consumer);
    consumer.close(Duration.ofSeconds(30));
    workers.shutdown();
}
```

Types `ReplayEvent`, `Completed`, `PendingRecord` and methods `registerDispatched`, `drainCompletedAndAdvanceContiguousOffsets`, `dispatchPendingWhenCapacityAvailable`, `commitOnlyContiguousCompletedOffsets`, `resumePartitionsBelowBacklogThreshold`, and `processedEventService` represent illustrative application logic. Key points:

- `pendingDispatch` must be a bounded queue; when nearly full, pause partitions to stop receiving more records.
- If `poll()` returns a batch larger than remaining worker slots, hold all undispatched records in the pending queue. Never drop records and never commit past them.
- `RateLimiter` above limits records/second within one JVM. To limit bytes/s, consume permits proportional to payload size or add a second limiter.
- Commit only the contiguous prefix of successfully processed records per partition. Do not commit the highest completed offset if an earlier record is still pending.
- If a record fails, keep it marked incomplete; apply retry/DLT or halt the partition per policy. Never mark it complete just to keep the replay moving.
- If business ordering within a partition is required, use a serial executor per partition or process sequentially per partition. A completion tracker only protects offset commits, not side-effect execution order.
- When rebalance revokes partitions, stop dispatching for those partitions, drain tasks with a bound, and commit only while still holding ownership. Late-finishing workers must be guarded by idempotency.

In production applications, a separate worker pool can serve replay, yet the poll thread must continue polling regularly so it does not exceed `max.poll.interval.ms`. Never put `rateLimiter.acquire()` on the poll thread if wait times can grow long.

## 9. Spring Kafka for Replay

With Spring Kafka, create a dedicated replay deployment and override `group-id`. Keep `enable-auto-commit=false` so the container manages commits according to the selected acknowledgment mode.

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: orders-replay-20261120-01
      enable-auto-commit: false
      auto-offset-reset: earliest
      max-poll-records: 100
    listener:
      concurrency: 2
      ack-mode: record
```

For simple listeners, use an idempotent service to prevent duplicate side effects:

```java
@KafkaListener(
        topics = "orders.events",
        groupId = "orders-replay-20261120-01"
)
public void replay(ConsumerRecord<String, String> record) {
    ReplayEvent event = objectMapper.readValue(
            record.value(), ReplayEvent.class);
    replayService.applyProjectionOnce(event);
}
```

For simple rate limiting, throttle inside the service layer without blocking the listener thread long enough to exceed `max.poll.interval.ms`. For high-volume replays, use listener container pause/resume mechanisms, bounded worker queues, and async acknowledgment/processing supported by your exact Spring Kafka version. Verify semantics of `AckMode`, `asyncAcks`, retries, and rebalances before switching a listener to asynchronous processing.

Do not change the production group ID just to run a replay. Keep the replay group separate, include `replayRunId` in logs/metrics, and assign separate access permissions to the replay deployment.

## 10. Using the Kafka CLI to Prepare Replay

The commands below use `localhost:9092` as the bootstrap server. Substitute your lab cluster address. Option names may vary slightly by Kafka CLI version; use tools matching your cluster version.

### 10.1. View Current Committed Offsets

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group orders-projection
```

Save `CURRENT-OFFSET`, `LOG-END-OFFSET`, and lag per partition before replaying.

### 10.2. Create a Separate Replay Group and Read from Earliest

For a brand-new group ID with no committed offsets, simply start consumers with the dedicated `group.id` and `auto.offset.reset=earliest`; consumers start from the earliest retained offset of each partition, without needing a reset before the group has committed offsets. The reset commands below apply to a replay group that has already run and has committed offsets. Stop all members of the group before resetting:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group orders-replay-20261120-01 \
  --topic orders.events \
  --reset-offsets --to-earliest --dry-run
```

If output is accurate, execute:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group orders-replay-20261120-01 \
  --topic orders.events \
  --reset-offsets --to-earliest --execute
```

Then start the consumer with this exact group ID and `enable.auto.commit=false` or per your designed replay commit policy.

### 10.3. Replay from Timestamp

Dry run to inspect chosen offsets for each partition:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group orders-replay-20261120-01 \
  --topic orders.events \
  --reset-offsets --to-datetime 2026-11-01T00:00:00.000 \
  --dry-run
```

If the scope is correct, replace `--dry-run` with `--execute`. Timestamps must match the format and timezone supported by your CLI version. Compare resulting offsets with beginning/end offsets before running.

### 10.4. Replay from a Specific Offset

You can reset a specific partition to an identified offset using `--topic topic:partition` syntax if supported by your CLI:

```bash
bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group orders-replay-20261120-01 \
  --topic orders.events:2 \
  --reset-offsets --to-offset 48120 --dry-run
```

Run `--execute` only after verifying the partition, confirming the offset is within retained bounds, and confirming the corresponding event matches the replay goal.

### 10.5. Resetting an Existing Group

If you need to reset the existing `orders-projection` group, stop all consumer members first. Save old committed offsets, run dry-run, and then execute. Never reset an active production group. Upon restart, consumers will re-read records from the new offsets and can cause duplicate side effects without idempotency.

## 11. Checkpointing, Stopping, and Resuming Replay

Long replays can be interrupted by deployments, broker issues, or downstream incidents. To resume at the exact position, persist checkpoints per partition.

A minimal checkpoint should include:

| Field | Meaning |
|---|---|
| `replayRunId` | Unique ID of the replay run |
| `sourceTopic` | Source topic |
| `partition` | Partition being read |
| `startOffset` | Chosen starting offset |
| `targetEndOffset` | Expected end boundary (exclusive) |
| `lastContiguousCompletedOffset` | Last offset of the contiguous prefix of successfully processed records |
| `committedNextOffset` | Next position to read after checkpoint |
| `status` | Pending, running, paused, completed, or failed |
| `updatedAt` | Timestamp when checkpoint was updated |

Never checkpoint the highest completed offset if earlier records are still unfinished. With parallel workers, track contiguous completion per partition.

When stopping a replay:

1. Stop dispatching new records and pause partitions.
2. Allow workers to finish in-flight tasks within a bounded timeout.
3. Commit/checkpoint only the contiguous completed prefix.
4. Save replay run status and any remaining errors.
5. Shut down the consumer and worker pool cleanly per lifecycle.

When resuming, use the same `replayRunId` or a new run linked to the prior run, and inspect checkpoints and the dedup store before continuing. When unsure whether a side effect completed, rely on event ID/idempotency keys to reconcile.

## 12. Monitoring Replay and Protecting Production

Replay needs a dedicated dashboard to separate backfill load from production traffic.

| Metric | Purpose |
|---|---|
| Replay records/sec | Verify actual read throughput |
| Replay bytes/sec | Track bandwidth and payload sizes |
| Replay lag / remaining records | Estimate progress and time to completion |
| In-flight task count | Bound pending work |
| Worker queue depth | Detect slow downstream and backpressure |
| Processing latency | Track record processing time |
| Deduplicated event count | Measure events already applied previously |
| Side-effect error rate | Detect API/database failures |
| Retry/DLT count | Track unprocessable records |
| Production consumer lag | Ensure replay does not cause production to fall behind |
| Broker request latency/network/disk | Detect cluster load caused by replay |

Define thresholds to stop or throttle:

- Production consumer lag grows continuously or oldest record age breaches SLO.
- Database connection pool approaches saturation or query latency exceeds threshold.
- Downstream API returns 429/5xx or approaches rate limits.
- Broker request latency, network, or disk utilization spikes abnormally.
- Replay error rate or DLT count increases rapidly.
- Worker queue stays near high-water mark for a sustained period.

Replay should expose a pause/resume control or quota adjustment mechanism at runtime. Never leave a replay job running indefinitely without a deadline, owner, and completion criteria.

## 13. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Replay causes production lag to grow | Replay exhausts broker/network/downstream capacity | Lower records/s and bytes/s, run off-peak, or isolate infrastructure |
| Duplicate emails/orders/payments | Replay re-invoked non-idempotent side effects | Deduplicate by event ID, use idempotency keys, or disable side effects |
| Offset reset has no effect | Consumer group still active and keeps committing | Stop all members before resetting |
| Replay cannot read very old data | Records expired past retention or removed by compaction | Check beginning offsets; use archives if available |
| One partition replays much slower | Key skew, large records, or uneven downstream processing | Monitor per-partition rates, split quotas, and inspect payloads |
| Worker queue grows unbounded | Polling outpaces processing without backpressure | Use bounded queues, pause/resume, and cap in-flight work |
| Offset checkpoint skips unfinished records | Committed highest completed offset instead of contiguous prefix | Track completion per partition |
| Replay triggers an infinite loop | Consumer reads a topic and publishes back to the same source topic | Use a dedicated replay topic and preserve source metadata |
| Resumed replay misses records | Checkpoint saved wrong partition/offset or reset wrong scope | Persist checkpoints by topic-partition and verify dry-run |
| Multiple pods exceed expected quota | Each pod enforces a local rate limiter with the full quota | Split quota per instance or use a global limiter |

## 14. Pre-Replay Checklist

- [ ] Clear replay objective: rebuild, backfill, repair, or re-drive DLT.
- [ ] Topic, partitions, start offset/timestamp, and end boundary defined.
- [ ] Retention, compaction, and beginning/end offsets verified.
- [ ] Dedicated replay group chosen or stop-and-reset plan ready for existing group.
- [ ] Original event IDs and source metadata preserved.
- [ ] Side effects classified and unsafe actions disabled/rerouted.
- [ ] Inbox/deduplication or idempotency keys present in target systems.
- [ ] Limits configured for records/s, bytes/s, concurrency, and queue depth.
- [ ] Poll thread continues polling; pause/resume called only from owning thread.
- [ ] Commits/checkpoints advance only by contiguous completed offset per partition.
- [ ] Pause, resume, shutdown, and replay resumption controls exist.
- [ ] Separate metrics exist for replay and production, with downstream guardrails.
- [ ] Owner, deadline, and completion verification criteria defined.

## 15. Self-Check Questions

1. How does replay differ from retry in scope and purpose?
2. Why does a separate group not automatically prevent duplicate side effects?
3. When should you use a separate group vs. resetting the existing group's offsets?
4. Why must all members be stopped before resetting offsets of an active group?
5. Does `auto.offset.reset=earliest` read records already deleted by retention?
6. Why might a compacted topic not retain complete history for event-sourcing replay?
7. How does a token bucket limit average rate and burst?
8. Why does a per-pod local rate limiter not enforce a cluster-wide quota?
9. Why should you not block the poll thread with `sleep()` or infinite token waits?
10. How can you save an event ID and update a projection in the same transaction to avoid duplicate side effects?
11. Why must a completion tracker commit only the contiguous prefix per partition?
12. Which metrics indicate that replay is impacting production or downstream?

## References

- [Apache Kafka — Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs): `auto.offset.reset`, `enable.auto.commit`, `max.poll.records`, and consumer settings.
- [Apache Kafka — Consumer API](https://kafka.apache.org/documentation/#consumerapi): `seek`, `beginningOffsets`, `endOffsets`, `offsetsForTimes`, `pause`, `resume`, and commits.
- [Apache Kafka — Consumer Group CLI](https://kafka.apache.org/documentation/#basic_ops_consumer_group): describing groups, resetting offsets, and dry-run/execute options.
- [Apache Kafka — Log Compaction](https://kafka.apache.org/documentation/#compaction): retention, compacted topics, and historical storage limits.
- [Spring for Apache Kafka — Message Listener Containers](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html): concurrency, acknowledgment, pause/resume, and lifecycle.

> Safe replay is more than rewinding offsets. Throttle load, checkpoint per partition, protect side effects with idempotency, and monitor production throughout the run.
