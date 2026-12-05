# Starting Offset, Offset Tracking, and Replaying Data

**RabbitMQ Streams** store messages in a **replayable append-only log**. Rather than treating an ACKed message as gone from the queue as in classic queue processing, a stream retains records until its **retention policy** deletes older segments. Multiple consumers can read the same stream at different positions without competing for ownership of individual messages.

When building **SPRING_AMQP** applications, understanding **starting offsets**, **offset tracking**, and **replay** is essential for recovering consumers after failures, rebuilding projections, onboarding new consumers, or inspecting historical events. These concepts complement `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, delivery confirmations, retries, dead-lettering, and observability; exact usage depends on whether your application uses **AMQP 0-9-1** or the **native RabbitMQ Stream protocol**.

## 1. Why Does a RabbitMQ Stream Need Offsets?

Think of a stream as a sequence of records appended over time:

```text
        RabbitMQ stream: orders.stream
        +------+------+------+------+------+------+------+
        | 101  | 102  | 103  | 104  | 105  | 106  | 107  |
        +------+------+------+------+------+------+------+
           ^             ^                    ^
           |             |                    |
    Consumer A       Consumer B           Consumer C
    processed to 101 processed to 103     reads from 106

Consumer A: wants to resume from its completed position
Consumer B: wants to replay a range to fix a projection
Consumer C: only cares about new events near the tail
```

Each record receives an **offset** assigned by RabbitMQ when appended to the stream. An offset is a **position** inside a **specific stream**, telling where the data sits in log order:

- An offset **is not** a business `messageId`, `correlationId`, or another consumer's offset.
- A message read multiple times still keeps the **same record and offset** in the stream.
- Two different streams have independent offsets: offset 100 in stream A has no ordering relationship with offset 100 in stream B.
- Offsets increase in append order, yet should not be treated as a gapless business-event counter or system-wide primary key. Filtering, retention, and storage internals can create gaps in observed numbers.
- A consumer can receive a message and stop before recording progress; **offset read** does not necessarily equal **offset successfully processed**.

**Distinction from classic queues:** With a classic queue, `basic.ack` signals that a delivery was handled and the message normally leaves the queue. With a RabbitMQ Stream, **reading or saving progress does not delete messages from the log**; retention decides what remains. Offset tracking is a consumer checkpoint, distinct from per-message ACKs on standard AMQP queues.

## 2. Three Concepts to Keep Separate

| Concept | Question answered | Example |
|---|---|---|
| **Start offset / offset specification** | When a consumer *attaches*, where should it begin reading? | From earliest retained data, tail, offset 205, or timestamp |
| **Offset tracking / checkpoint** | How far has the consumer processed successfully? | Billing service records `lastProcessedOffset=214` |
| **Replay / reprocessing** | How do we intentionally re-read previously read data? | Re-read from offset 180 to rebuild a summary table |

These three actions do not substitute for one another. Calling `OffsetSpecification.first()` alone does not enable checkpointing. Storing checkpoints on the broker alone does not stop duplicate processing on crash. And starting with `last()` does not guarantee receiving “strictly the single latest message.”

A sound operational flow:

```text
[Consumer initializes]
      |
      +-- Look up saved checkpoint (if any)
      |
      +-- Choose starting offset
      |
      v
[Attach to stream / read messages]
      |
      v
[Read offset + eventId]
      |
      v
[Process business logic + DB commit]
      |
      v
[Save checkpoint / confirm progress]
      |
      v
[Continue reading]
```

To design accurately, **decide the source of truth for checkpoints up front**: the RabbitMQ broker, the application's own database, or a clearly governed combination.

## 3. Starting Offset Options in RabbitMQ Streams

The RabbitMQ Stream protocol supports standard starting points; the Java Stream client represents them via `OffsetSpecification`.

| Option | Practical meaning | When to use |
|---|---|---|
| `OffsetSpecification.first()` | Reads from the **earliest record still retained** | Initializing a projection, inspecting all remaining data |
| `OffsetSpecification.last()` | Starts at the **last chunk** of the stream; may deliver **multiple messages**, not just one final message | Reading near the tail while continuing with new arrivals |
| `OffsetSpecification.next()` | Starts **after existing data at attach time**; only receives future messages | Consumer only needs events occurring from the moment it attaches |
| `OffsetSpecification.offset(n)` | Requests reading from specific offset `n` onward if still retained | Resuming from a checkpoint; replaying a known range |
| `OffsetSpecification.timestamp(t)` | Starts from the position matching a timestamp in the stream, per broker chunk/offset mapping | Investigating data around a point in time |

### 3.1. `first` Is Not “the Very First Message Ever Published”

If a stream once held offsets 1..500, but retention purged older data leaving 300..500, `first()` places the consumer at the **still-retained** region—it cannot recover 1..299. No start offset can replay data already removed by retention.

### 3.2. `last` Is Not Equivalent to `next`

A common misunderstanding is that `last()` delivers only the single message with the highest offset. Streams store data in **chunks**; `last()` positions at the final chunk, which may deliver **multiple messages**. By contrast, `next()` exists specifically to receive **new messages after attach**, not to rebuild history.

Example assuming the last chunk holds offsets 490..500:

```text
Retained: [ 1 ... 489 ][ 490 491 492 ... 500 ] | appending continues 501 ...
                     ^                  ^        ^
                     |                  |        |
                   last()           messages     next()
                                 in final chunk
```

Before choosing `next()` for critical business logic, verify that **no backlog remains to be processed** or that another checkpoint/reconciliation mechanism exists. A brand-new consumer using `next()` can silently miss pre-existing backlog.

### 3.3. Specific Offsets and Timestamps

`OffsetSpecification.offset(200L)` asks to start around offset 200. If retention already purged offset 200, never assume the broker can reconstruct older messages; check the earliest retained offset and plan snapshots/reconciliation.

`OffsetSpecification.timestamp(...)` uses timestamps **associated with broker-managed records in the stream**, not an arbitrary `occurredAt` JSON field expecting exact boundary precision. The broker maps timestamps at the storage/chunk level, so delivery may start from a chunk containing a few records slightly earlier than the requested timestamp. When strict business-time boundaries are needed during replay, **filter by business timestamp** after receipt and account for differences between broker timestamps and event timestamps.

## 4. How Native Stream Protocol and Spring AMQP Differ

RabbitMQ can expose a `stream` queue type over two access paths:

1. **Native RabbitMQ Stream protocol** (default port **5552**): uses the RabbitMQ Java Stream client or Spring AMQP's stream integration. The client provides dedicated offset APIs, consumer names, offset tracking, and replay.
2. **AMQP 0-9-1** (typically port **5672**): clients such as `RabbitTemplate` and standard queue listeners speak AMQP; RabbitMQ also supports stream consumption over AMQP with dedicated consumer arguments and rules.

The two paths do not share the same API, nor are all features interpreted identically. For this lesson's `OffsetSpecification` and broker-side tracking, the primary examples use the **native Stream Java client**. In Spring integrations, use the **`spring-rabbit-stream`** module with components like `StreamListenerContainer` and `RabbitStreamTemplate` depending on your Spring AMQP version.

Do not take `@RabbitListener` code backed by a **classic queue** `SimpleRabbitListenerContainerFactory` assuming you can pass `OffsetSpecification.first()` to it. Likewise, `RabbitTemplate.convertAndSend(...)` uses AMQP 0-9-1, not the native Stream Java client publish path.

### 4.1. Minimal Infrastructure Prerequisites

To experiment with the Native Stream protocol:

- RabbitMQ must support Streams with `rabbitmq_stream` enabled; if using the Management UI, configure the corresponding management plugin too.
- The broker must expose the Stream listener (typically **5552**) and the client must have stream permissions in the target virtual host.
- The stream `orders.stream` must exist; create it via the stream client/API or appropriate admin tooling.
- The Java app needs `com.rabbitmq:stream-client` compatible with the RabbitMQ server version. With Spring AMQP, match `spring-rabbit-stream` to your Spring Boot/Spring AMQP version.
- Configure accounts, vhosts, TLS, and network policies properly; **never confuse port 5552 with 5672**.

Minimal illustration creating a native client environment:

```java
import com.rabbitmq.stream.Environment;

Environment environment = Environment.builder()
        .host("localhost")
        .port(5552)
        .build();

// Assumes orders.stream already exists and the account has proper permissions.
// On shutdown, close consumers first and then close environment.
```

The snippet omits passwords; configure credentials and TLS per environment. Do not re-create streams on every startup if a separate topology-provisioning policy owns them.

## 5. Code to Choose an Offset When Creating a Consumer

The native Java client provides `ConsumerBuilder`, `OffsetSpecification`, and a message handler callback whose context supplies the delivered record's offset.

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;

public class ReadFromBeginning {
    public static Consumer start(Environment environment) {
        return environment.consumerBuilder()
                .stream("orders.stream")
                .offset(OffsetSpecification.first())
                .messageHandler((context, message) -> {
                    long offset = context.offset();
                    String payload = new String(
                            message.getBodyAsBinary(),
                            StandardCharsets.UTF_8);

                    System.out.printf(
                            "offset=%d payload=%s%n", offset, payload);
                })
                .build();
    }
}
```

This consumer **only reads and prints messages** without reliably tracking progress. It is useful for exploring and comparing `first()` against other start specifications; on restart with `first()`, retained data is delivered again.

### 5.1. Reading from the Tail and Watching Only New Messages

```java
// Start in the final chunk; may read multiple existing messages.
OffsetSpecification nearEnd = OffsetSpecification.last();

// Follow only new messages arriving after the consumer attaches.
OffsetSpecification newOnly = OffsetSpecification.next();

// Read from a specific position, suited for checkpoints/replay.
OffsetSpecification fromPosition = OffsetSpecification.offset(250L);

// Epoch milliseconds; broker maps to the stream region.
long epochMillis = java.time.Instant
        .parse("2026-11-01T00:00:00Z")
        .toEpochMilli();
OffsetSpecification fromTime =
        OffsetSpecification.timestamp(epochMillis);
```

These lines illustrate **individual options**: one consumer builder takes one offset specification per attach. Do not add 1 to a timestamp; timestamp units and semantics differ from integer offsets.

**Version note:** APIs and method names can evolve across RabbitMQ Java Stream client releases. Check your exact Java client version when adapting snippets to production.

## 6. Offset Tracking: Saving Progress on the Broker

With the native stream client, a **named** consumer can use broker-side tracking to save processed offsets. The consumer name is a logical identifier for the application reading the stream, such as `billing-projection-v1`.

### 6.1. Why Does the Consumer Name Matter?

If you generate a new name on every restart like `billing-2026-11-26-1230`, the broker treats it as a brand-new consumer and cannot link old checkpoints to it. Keep naming stable by **application and processing pipeline**, not randomized by process ID.

Examples:

| Pipeline | Suggested consumer name | Stream |
|---|---|---|
| Billing projection | `billing-projection-v1` | `orders.stream` |
| Search indexing | `search-indexer-v2` | `orders.stream` |
| Replay sandbox | `billing-replay-test-001` | `orders.stream` |

One stream can be read independently by two logical consumers; `billing-projection-v1`'s checkpoint is separate from `search-indexer-v2`'s. With multi-partition **super streams**, offsets belong to each partition/constituent stream; the same offset number in another partition has no shared meaning.

### 6.2. Manual Offset Tracking

Example using `manualTrackingStrategy()` and `context.storeOffset()`. Record progress **only after business work completes successfully**:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;

public class TrackedConsumer {
    private final OrderProjectionService projection;

    public TrackedConsumer(OrderProjectionService projection) {
        this.projection = projection;
    }

    public Consumer start(Environment environment) {
        return environment.consumerBuilder()
                .stream("orders.stream")
                .name("billing-projection-v1")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy()
                .messageHandler((context, message) -> {
                    long offset = context.offset();
                    // Application service:
                    // must commit DB / durable effect before returning.
                    projection.apply(message.getBodyAsBinary(), offset);

                    // Save checkpoint on the broker after apply succeeds.
                    context.storeOffset();
                })
                .build();
    }
}
```

`OrderProjectionService` is an illustrative service. The key point is where `storeOffset()` sits relative to the business commit: there is a **gap between broker and database**, not a single atomic transaction.

When restarting a named consumer, verify **how your specific Java client version resolves stored offsets versus configured `offset(...)`**. Clients can automatically resume from tracked offsets under matching conditions; when managing checkpoints yourself, fetch the checkpoint, choose the start position explicitly, and verify with restart tests. Never assume adding `name(...)` guarantees zero duplicates.

### 6.3. Automatic Offset Tracking

The Stream client also supports **automatic tracking** using batching/frequency strategies instead of calling `storeOffset()` in every callback. This reduces broker offset writes, though flushing by interval or count can cause **replay of the last few messages** if the consumer crashes.

Keep these distinct:

- **Message received:** the handler was invoked.
- **Message processed successfully:** business data committed.
- **Offset stored on broker:** latest checkpoint persisted by the broker.
- **Offset used on restart:** may depend on existing checkpoints, retained segments, and initialization policy.

If a callback merely **offloads work to an executor and returns immediately**, automatic tracking may save the offset before the task finishes. Design callbacks, backpressure, and checkpoints around **actual completion order**. Never advance the checkpoint to a newer offset while an earlier offset has not completed successfully.

### 6.4. Checkpoint Skew from Crashes

```text
Message offset 300 received
          |
          v
       Write DB
          |
     DB COMMIT OK
          |
     [CRASH HERE]
          |
   storeOffset(300) not run
          |
        restart
          |
   may re-read offset 300
```

This is **at-least-once processing**. If business logic increments balances, generates invoices, or fires HTTP calls on every receipt, re-reading can produce duplicate side effects. Solve this with **idempotency** keyed by `eventId` or a business key committed alongside the side effect.

The opposite mistake is even worse: saving a checkpoint **before** committing to the DB and crashing risks **skipping an unprocessed event** on restart. Never checkpoint before commit just to avoid duplicates.

## 7. Storing Checkpoints in the Application Database

Broker-side offset tracking is convenient, yet some workflows require **checkpoint and projection database updates to commit together**. In those cases, use an **application-owned checkpoint table** in the same DB transaction as your business write.

### 7.1. PostgreSQL Table Schema

```sql
CREATE TABLE billing_projection (
    order_id       uuid PRIMARY KEY,
    amount_cents   bigint NOT NULL,
    state          varchar(30) NOT NULL
);

CREATE TABLE processed_stream_events (
    consumer_name  varchar(100) NOT NULL,
    event_id       uuid NOT NULL,
    processed_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE stream_checkpoints (
    consumer_name       varchar(100) NOT NULL,
    stream_name         varchar(150) NOT NULL,
    last_applied_offset bigint NOT NULL,
    updated_at          timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, stream_name)
);
```

The checkpoint table is keyed by **`consumerName` + `streamName`**. For super streams, checkpoint per **partition stream** or partition identifier; never use a single global offset across multiple partitions.

`processed_stream_events` protects against a business event being published twice under a **new offset**. Relying on `stream offset` alone misses duplicates caused by producers re-sending the same event into a different position.

### 7.2. Code for Atomic Projection Update, Dedup, and Checkpoint

Suppose JSON events carry `eventId`, `orderId`, `amountCents`, and `state`. `OrderSnapshot` looks like:

```java
public record OrderSnapshot(
        UUID eventId,
        UUID orderId,
        long amountCents,
        String state) {
}
```

The service uses Spring JDBC in one database transaction. This assumes **one sequential worker per stream/partition** for this logical consumer; concurrent workers would need a ledger tracking contiguous completed offsets rather than taking a simple maximum.

```java
@Service
public class BillingProjectionService {
    private static final String CONSUMER = "billing-projection-v1";
    private static final String STREAM = "orders.stream";

    private final JdbcTemplate jdbc;

    public BillingProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderSnapshot event, long offset) {
        // Sequential single worker/stream: apply only offsets newer than checkpoint.
        List<Long> rows = jdbc.query("""
                SELECT last_applied_offset
                FROM stream_checkpoints
                WHERE consumer_name = ? AND stream_name = ?
                FOR UPDATE
                """,
                (rs, n) -> rs.getLong(1),
                CONSUMER, STREAM);

        if (!rows.isEmpty() && offset <= rows.get(0)) {
            return; // Replay of an already committed position.
        }

        int firstProcessing = jdbc.update("""
                INSERT INTO processed_stream_events (consumer_name, event_id)
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """,
                CONSUMER, event.eventId());

        if (firstProcessing == 1) {
            jdbc.update("""
                    INSERT INTO billing_projection (
                        order_id, amount_cents, state
                    ) VALUES (?, ?, ?)
                    ON CONFLICT (order_id)
                    DO UPDATE SET
                        amount_cents = EXCLUDED.amount_cents,
                        state = EXCLUDED.state
                    """,
                    event.orderId(), event.amountCents(), event.state());
        }

        jdbc.update("""
                INSERT INTO stream_checkpoints (
                    consumer_name, stream_name, last_applied_offset
                ) VALUES (?, ?, ?)
                ON CONFLICT (consumer_name, stream_name)
                DO UPDATE SET
                    last_applied_offset = EXCLUDED.last_applied_offset,
                    updated_at = now()
                """,
                CONSUMER, STREAM, offset);
    }
}
```

Imports: `java.util.UUID`, `java.util.List`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.stereotype.Service`, and `org.springframework.transaction.annotation.Transactional`.

**Key limitations of this example:**

- This code is **only valid when offsets are processed sequentially per consumer/stream**. If two workers invoke `apply` concurrently while no checkpoint row exists yet, concurrent upserts can race unexpectedly; production needs ownership locking and monotonic progress guards.
- If offset 301 finishes before 300 concurrently, never store `checkpoint=301` treating 300 as done. Either process sequentially or track a ledger of finished offsets and advance only the **highest contiguous completed offset**.
- `billing_projection` here is a direct snapshot upsert; delta or state-machine events need version/order checks so stale snapshots never overwrite newer state.
- If `processed_stream_events` is pruned by retention, define how long deduplication remains guaranteed. If the same business event can reappear much later, retain the dedup ledger accordingly.

**Benefit:** If the DB commits, projection, processed marker, and checkpoint all commit together. If the DB rolls back, all three roll back. Broker checkpoints may still be used for optimization, while the **DB checkpoint serves as the source of truth** under this design.

### 7.3. Picking the Resume Offset from the Database

On service startup:

```java
Long lastApplied = checkpointRepository.findLastApplied(
        "billing-projection-v1", "orders.stream");

OffsetSpecification start = lastApplied == null
        ? OffsetSpecification.first()
        : OffsetSpecification.offset(lastApplied + 1);
```

`checkpointRepository` is an application abstraction querying `stream_checkpoints`. Validate against overflow, invalid values, and retention boundaries. If the native consumer auto-resumes from a broker-stored offset, configure it so the **DB checkpoint takes precedence** rather than letting a newer broker checkpoint override an older DB checkpoint.

### 7.4. When Offsets Can Jump

Do not enforce `offset == last + 1` mechanically everywhere: an offset is a stream position, and broker internal records, filtering, or retention can make visible numbers non-contiguous unlike an application counter. What you **must** ensure is processing **in delivered stream order** without checkpointing past unfinished messages. To detect missing business events, combine `eventId`, `aggregateId`, `aggregateVersion`, reconciliation events, and retention monitoring.

## 8. Replaying Data: Intent, Starting Point, and Expected Outcome

Replay means **re-reading historical messages still on the stream**, not necessarily re-sending them from producers. A service can launch a new consumer at a chosen start position and read the existing log.

### 8.1. Replay Scenarios

| Goal | Choosing the start position | Caveats |
|---|---|---|
| Build a new projection from stored data | `first()` or snapshot checkpoint | Older data may have been purged by retention |
| Fix a projection after a prior logic bug | Older offset than checkpoint or app reset | Never alter the live production checkpoint during test runs |
| Investigate events in a time window | `timestamp(t)` plus exact filtering | Broker timestamps can differ from event timestamps |
| Reprocess one order from the event log | Early offset in range + filter `aggregateId` | Avoid triggering duplicate side effects |
| New consumer wanting only future data | `next()` | Does not recover existing backlog |
| Inspect the last few records | `last()` | May read the whole final chunk, not strictly one record |

### 8.2. Safe Replay Procedure

Suppose the billing service is checkpointed at offset 900, and you want to fix how a batch of orders was processed starting at offset 700:

1. **Clarify the goal:** rebuild a projection table or re-run external side effects? If only fixing a projection, do not re-send emails or payments.
2. **Verify retention:** is offset 700 still retained by the broker? If not, use snapshots/backups or another source of truth.
3. **Isolate the replay consumer/checkpoint:** use a separate name like `billing-rebuild-2026-11` and separate rebuild tables/schema. Never overwrite the live `billing-projection-v1` checkpoint.
4. **Start from `OffsetSpecification.offset(700L)`** and read up to a fixed cutoff (e.g., offset 900) or a controlled catch-up point.
5. **Process idempotently:** each event carries `eventId`; rebuild the projection following proper state-machine/version rules.
6. **Verify results:** compare row counts, checksums, aggregate totals, and diffs against source data.
7. **Cut over the projection version:** only after verification, switch readers/consumers to the rebuilt projection while handling events produced during the replay.
8. **Record an audit trail:** start/end offsets, applied event count, duplicates, poison records, retention gaps, and completion timestamp.

Simply lowering the **production consumer's** start offset from 900 to 700 without controlling side effects can trigger duplicate emails, payments, notifications, or double-applied deltas.

### 8.3. Example: Replay Consumer from a Specific Offset

```java
Consumer replay = environment.consumerBuilder()
        .stream("orders.stream")
        .offset(OffsetSpecification.offset(700L))
        .messageHandler((context, message) -> {
            long offset = context.offset();

            // RebuildService writes to a sandbox projection; no external side effects.
            rebuildService.accept(offset, message.getBodyAsBinary());
        })
        .build();
```

`rebuildService` is a placeholder service. This snippet neither stops automatically at offset 900 nor stores checkpoints: add both according to your replay scope. To close a consumer after reaching a target offset, manage lifecycle safely outside the callback rather than assuming calling `close()` inside the callback is always valid.

## 9. Retention Determines How Far Back You Can Replay

RabbitMQ Streams store logs under retention policies typically based on **maximum size** and/or **maximum age**. Policies purge old **segments** rather than deleting individual messages at the exact second a threshold expires.

```text
Stream on broker:
  [segment 1][segment 2][segment 3][segment 4][segment 5]
           ^                                          ^
        old data                                 current tail

After retention:
              [segment 3][segment 4][segment 5]
                    ^
              earliest retained
              (start of replayable data)
```

Scenarios to plan for:

- Consumer's last checkpoint is offset 120, while the broker only holds data starting around 350: replaying from 121 **cannot reconstruct 121..349** from the stream alone.
- A consumer runs slower than retention cleanup: data can expire before it catches up, even while the consumer stays alive.
- Rebuilding a projection takes hours: if retention continues purging older segments before the replay finishes reading them, results will be incomplete.
- Using `first()` does not guarantee full enterprise history: maintain snapshots, backups, or long-term archives if required by business/compliance.

**Never size retention from average wait times alone.** Account for maximum acceptable outage duration, peak backlog, single-pass replay time, consumer throughput, and storage budget.

If a checkpoint ends up **past the tail** due to a bug, or points into data purged by retention, never blindly “auto-reset to `first()`” in production pretending recovery succeeded. Raise alerts, reconcile against sources of truth, restore from snapshots, or make an explicit business decision.

## 10. Streams, Super Streams, and Multiple Consumers

### 10.1. One Stream with Multiple Logical Consumers

Different application consumers can read the same stream independently:

```text
orders.stream: [e1][e2][e3][e4][e5][e6][e7]
                   |          |              |
                   v          v              v
               Billing      Search         Audit
            checkpoint=2  checkpoint=4   checkpoint=7
```

Each logical consumer tracks its own progress. Replaying Billing does not force Search or Audit to replay, and closing one consumer does not delete data from the stream.

### 10.2. Super Streams: Per-Partition Offsets

A **super stream** groups multiple stream partitions to enable key-based routing and horizontal scaling. With this layout:

```text
super stream: orders.super
           |
           +-- orders.super-0: offsets 0,1,2,...
           +-- orders.super-1: offsets 0,1,2,...
           +-- orders.super-2: offsets 0,1,2,...
```

Offset 50 of partition 0 is **not** equivalent to offset 50 of partition 1. A meaningful checkpoint must bind to the **stream partition**, consumer identity, and data scope. Never take `max(offset)` across the whole super stream and treat it as a valid checkpoint.

When a consumer group runs multiple instances, enforce **partition ownership** so two instances never apply the same partition simultaneously without coordination. When ownership moves on failover, the new instance resumes from that partition's checkpoint and tolerates redelivery. Ordering per aggregate holds only within the limits of routing key/partition assignment and application-level concurrency.

### 10.3. Never Replace `aggregateVersion` with Offsets

An offset answers: **where does the message sit in a stream partition?** `aggregateVersion` answers: **which version has the business entity reached?** Two events for the same aggregate reside at different offsets; if an old event is republished, it receives a new offset while still carrying the same `eventId` and `aggregateVersion`.

When building projections, use offsets for resuming/replaying and use event IDs/versions to detect duplicates, enforce business order, and validate state transitions.

## 11. Typical Tracking and Replay Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Always using `next()` on restart | Silently skips backlog | Resume from checkpoint or explicit start policy |
| Assuming `last()` yields strictly one final message | May process multiple messages in the final chunk | Understand chunk semantics; enforce idempotency |
| Calling `storeOffset()` before DB commit | Can skip unprocessed data after crash | Commit business state first, then checkpoint |
| Never storing offsets or using unstable names | Every restart replays huge history | Use named consumer tracking or DB checkpoints |
| Offloading async tasks and checkpointing immediately | Marks processed before tasks finish | Track contiguous completions, add backpressure |
| Starting replay under the production consumer name | Overwrites/corrupts production checkpoint | Use dedicated replay name and separate checkpoint |
| Replaying events with non-idempotent side effects | Duplicate payments/emails | Sandbox projections, event ID dedup, replay mode |
| Multiple workers saving `MAX(offset)` as checkpoint | Skips over unfinished offsets | Advance only in committed contiguous order |
| Not monitoring retention | Checkpoint falls behind purged region | Alert on lag vs. retention; keep snapshots/backups |
| Confusing global offset with partition offset | Resumes at wrong position in super streams | Checkpoint per partition |
| Confusing `RabbitTemplate` with native stream client | Offset configs do not apply as expected | Match protocol, API, and container |
| Relying on broker checkpoints for exactly-once | Duplicates on crash/retry | Idempotent dedup inside the business transaction |

**Operational rule:** On startup, log the checkpoint source, stream/partition, chosen starting offset, and earliest retained offset (when queryable), and emit warnings if full recovery cannot be guaranteed.

## 12. Observing Offsets, Lag, and Replay Readiness

Metrics and telemetry worth tracking:

| Metric | Meaning |
|---|---|
| `last_received_offset` | Highest offset entering the handler; not necessarily succeeded |
| `last_applied_offset` | Highest offset committed in business order |
| `last_stored_offset` | Latest checkpoint known to broker or DB |
| `stream_tail_offset` | Approximate tail position of the stream on the broker |
| `consumer_offset_lag` | Gap between tail and checkpoint; may not equal exact remaining message count |
| `oldest_retained_offset` | Earliest data offset still retained by the broker |
| `retention_safety_margin` | Estimated gap/time before unread data is purged by retention |
| `offset_store_failures_total` | Checkpoint persistence failures |
| `stream_replay_events_total` | Records processed during a replay run |
| `consumer_duplicate_total` | Redelivered/duplicate event IDs encountered |
| `stream_handler_latency` | Duration from handler entry to business commit |

**Do not confuse “offset lag” with “time lag”:** offsets increment by stream position, whereas the business cares about elapsed time from `occurredAt` to committed side effect. Combine both with append/consume rates and retention windows to forecast lag risk.

Logs can carry `streamName`, `consumerName`, `offset`, `eventId`, `aggregateId`, `correlationId`, and action `APPLIED`/`DUPLICATE`/`REPLAYED`. In metrics, avoid putting individual event IDs as labels due to high cardinality.

## 13. Step-by-Step Practice with RabbitMQ Streams

Use a RabbitMQ instance with the Stream plugin active, a stream `orders.stream`, and the native Java Stream client. Publish a sequence of 10 messages with fixed event IDs using a native producer or a RabbitMQ Streams-capable tool.

### Experiment 1 — `first`, `last`, and `next`

1. Publish 10 messages to `orders.stream`.
2. Start a consumer with `first()`; record the offsets and count read.
3. Start a new consumer with `last()`; observe that it can receive **multiple messages** from the final chunk.
4. Start a consumer with `next()`, then publish 2 more messages; verify it primarily receives **new messages** after attach.
5. Record the exact first and last offsets each consumer observed, not just message counts.

### Experiment 2 — Starting from a Specific Offset

1. From Experiment 1, pick the recorded offset of the 4th message.
2. Create a new consumer with `OffsetSpecification.offset(chosenOffset)`.
3. Verify the received event IDs; confirm replaying did not delete earlier messages.
4. Record the replayed count and verify everything fell within retention.

### Experiment 3 — Manual Checkpointing

1. Use consumer name `billing-projection-test` and `manualTrackingStrategy()`.
2. Process/commit messages, calling `context.storeOffset()` **only after successful processing**.
3. Stop the consumer at a saved offset, then restart with a verified resume policy.
4. Compare the first offset on restart and any duplicates observed. Never treat “zero duplicates” in a single run as proof of exactly-once guarantees.

### Experiment 4 — Crash Between DB Commit and `storeOffset`

1. Have the DB projection commit successfully, then stop the app before the broker checkpoint saves.
2. Restart; the last message may be delivered again.
3. Use `processed_stream_events` with unique `eventId` to confirm side effects do not repeat.
4. Observe the eventual checkpoint converging with committed progress.

### Experiment 5 — Replay into a Sandbox Projection

1. Leave the production consumer and its checkpoint untouched.
2. Start a consumer with a dedicated name starting from an older offset.
3. Write events into a separate projection table.
4. Compare checksums/aggregates and plan cutover procedurally, ensuring replay never triggers payment or notification APIs.

### Experiment 6 — Timestamps

1. Record timestamps across multiple messages spaced over time.
2. Choose `OffsetSpecification.timestamp(epochMillis)` for a midpoint in the sequence.
3. Observe which offset actually arrives first.
4. Filter messages by `occurredAt` if strict **business-time** boundaries are needed.

### Experiment 7 — Retention

1. In a test environment, set a short retention age or small max size so older segments expire.
2. Publish enough data and wait for broker retention to kick in.
3. Test `first()` and an older expired offset.
4. Document which data **cannot be replayed**; practice recovering from a snapshot or source backup.

### Experiment 8 — Super Streams and Per-Partition Offsets

1. Create a multi-partition super stream and publish with a consistent partition key per aggregate.
2. Observe offsets per partition.
3. Simulate moving ownership of one partition to another consumer instance.
4. Verify offsets resume per partition and business event IDs still block duplicates.

**Pass criteria:** You can distinguish start offsets from checkpoints, never checkpoint before DB commits, understand `last()`/`next()`, run replays without disturbing production consumers, respect retention limits, and use idempotency to survive redeliveries.

## 14. Self-Check Questions

1. Why is `first()` not always the very first message ever published to a stream?
2. Does `last()` always return strictly one final message?
3. What is the difference between `next()` and `offset(n)` when a consumer restarts?
4. If DB processing succeeds but the consumer crashes before `storeOffset()`, what can happen and how do you handle it?
5. If `storeOffset()` runs before DB commit, why is there a risk of losing processing?
6. How does `eventId` differ from stream offset when a producer republishes the same event?
7. Why can a consumer processing only one stream partition safely update `last_applied_offset` sequentially per message?
8. When you must rebuild a projection from scratch after retention purged historical data, what recovery path applies?
9. Why does a broker timestamp not necessarily match the event timestamp inside JSON?
10. Can you share one single checkpoint offset across all partitions of a super stream?

**Suggested answers:** (1) retention may have purged older messages; (2) no, `last` typically starts at the final chunk; (3) `next` skips existing backlog while `offset(n)` explicitly reads from position `n`; (4) duplicate replay can occur, requiring idempotency; (5) the checkpoint may advance past an uncommitted side effect; (6) the same event ID can appear at multiple offsets; (7) prevents marking progress past unfinished messages; (8) snapshots/backups/reconciliation; (9) broker timestamps and business event times have different sources/semantics; (10) no.

## 15. Summary

RabbitMQ Streams let consumers **choose where to start reading**, **save processed progress**, and **replay retained history**. `first()`, `last()`, `next()`, `offset(n)`, and `timestamp(t)` address different initialization needs. None of them create an exactly-once guarantee on their own: true progress must rest on **committed business work**, while broker checkpoints may lag behind and trigger replays.

When using Streams with Spring AMQP, distinguish the native stream client from classic-queue `RabbitTemplate`/`@RabbitListener` and choose the right container and API for your protocol. Combine **stable event IDs, idempotent consumers, transaction-aligned checkpoint boundaries, adequate retention, lag monitoring, and controlled replay** to achieve end-to-end reliability.

### References

- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): storage behavior, retention, and stream usage mechanics.
- [RabbitMQ — Stream Protocol](https://www.rabbitmq.com/docs/stream): native protocol, offsets, and consumption options.
- [RabbitMQ Stream Java Client — Consumer Offset Tracking](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#consumer-offset-tracking): named consumers, tracking strategies, and storing offsets.
- [RabbitMQ Stream Java Client — Consuming](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/#consuming): `OffsetSpecification`, consumer builder, and callbacks.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): Spring AMQP integration with native RabbitMQ Streams.
