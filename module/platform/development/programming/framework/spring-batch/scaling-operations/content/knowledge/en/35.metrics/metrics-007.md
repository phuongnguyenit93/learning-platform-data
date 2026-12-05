# Queue Depth and Message Lag: Measuring Backlogs Correctly in Distributed Spring Batch

A Spring Batch job uses **remote chunking** to process 8 million transactions. The manager steadily sends 250 chunk requests/second, while workers succeed on only 180 chunks/second. The RabbitMQ dashboard shows 50,000 messages and climbing; within minutes, the message at the head of the queue has waited past the SLA. An operator scales up workers, yet the database pool starts exhausting, `unacked` messages rise, and actually committed items barely move. Looking at a single "queue depth" number makes it very easy to pick the wrong fix.

This lesson **"Queue depth and message lag"** belongs to the **Metrics** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is to measure and interpret **queues, message receipt/processing latency, committed throughput, in-flight requests, and worker capacity** when scaling Spring Batch across **multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking**. You will learn how to build instrumentation, dashboards, alerts, runbooks, load tests, and correctness checks under retries/restarts.

Examples use **Spring Batch 5.2.x, Spring Integration 6.2.x, Java 17+, Micrometer/Prometheus, RabbitMQ, and PostgreSQL**. Custom metric names in this lesson are **application conventions**, not metrics automatically emitted by Spring Batch. Built-in metric names are explicitly attributed by product/version; numbers and thresholds are illustrative only, not measured benchmarks. Extensions such as a pending request ledger, message timestamps, and reconciliation are the application's implementation responsibility.

## 1. Why Must You Measure Both Queue Depth and Message Lag?

**Queue depth** answers: *"How many units of work are sitting in a queue or awaiting ACK?"* **Message lag** answers: *"How long has work been waiting, or how far behind expected progress is it?"* The two questions can point in opposite directions:

| Observation | Possible meaning | Must check additionally |
| --- | --- | --- |
| High depth, low lag | High-throughput system, temporary backlog | Arrival/consume rates, burst duration |
| Low depth, high lag | Poison message, one stale message, or slow consumer | Oldest age, retries, unacked |
| Ready=0, very high unacked | Broker delivered, workers haven't ACKed | Worker/DB/API latency, prefetch |
| High ready, unacked=0 | Consumers offline or not receiving messages | Consumer count, routing, broker health |
| Depth and lag rising together | Sustained overload, slow consumers, or lost workers | Committed throughput, resource pools |
| Depth dropping fast | Consumed/ACKed, moved to DLQ, or dropped | Business output, ACK/reject/DLQ counters |
| Lag near 0 | May measure only since dequeue, excluding business commit | Define start and end timestamps |

**Core lesson:** No single metric proves a batch job is progressing **correctly and sustainably**. Always correlate queue measurements with `JobExecution`, `StepExecution`, broker ACKs, and **committed business output**.

## 2. Defining Queue Depth at Each Layer

In RabbitMQ, separate three states:

```text
ready    = messages waiting for the broker to deliver to consumers
unacked  = messages delivered, not yet ACKed by consumers
total    = ready + unacked
```

**Confusing naming:** "Queue length" in some RabbitMQ APIs/`queue.declare-ok.message_count` usually means **ready** only, whereas the HTTP API `messages` field and Prometheus `rabbitmq_detailed_queue_messages` represent **ready + unacked**. Every dashboard must therefore **explicitly label** whether it shows `ready`, `unacked`, or `total`.

At other layers:

- `ThreadPoolTaskExecutor`: **queued `Runnable` tasks**, excluding all currently running tasks.
- Spring Integration `QueueChannel`: messages currently **sitting in the in-memory channel**.
- Broker request queue: messages ready/unacked per the broker.
- Remote chunking manager: **pending `ChunkRequest`s** without a valid processing result yet; can differ from broker depth.
- Reply queue/aggregator: replies waiting for the manager to consume/aggregate.
- Work ledger/outbox table: logical operations in `PENDING/CLAIMED` state in the database.

Never add `queued Runnable tasks` to `rabbitmq_messages_total` as if they share the same unit: one message may hold 500 items, one task handles one chunk, and one partition can span millions of records.

## 3. Message Lag Has Multiple Meanings—Choose Explicitly

| Application metric | Start timestamp | End timestamp | What is it measuring? |
| --- | --- | --- | --- |
| Queue wait/age at dequeue | Accepted into queue | Consumer receives delivery | **Wait time for message delivery** |
| Oldest ready age | Oldest waiting message | Observation time | Age of head/waiting element per specific rules |
| Delivery-to-ACK | Consumer receives | Broker receives ACK | Time a delivery stays unacked |
| End-to-end message latency | Producer records intent/accepts request | Business commit + reply completed | Completion time of an operation |
| Processing latency | Worker starts processing | Processor/writer finishes | Worker-side service time |
| Commit lag | Input event creation time | Business state committed | Data freshness lag until usable |
| Watermark/offset lag | Published offset/sequence | Processed offset/sequence | Position gap, not seconds |
| Partition progress age | Last valid commit/checkpoint | Observation time | How long a partition had zero progress |

**Do not call everything `lag`.** For instance, `now - producedAt` is the **end-to-end age** of an in-flight message, not pure queue wait if it was delivered 3 minutes ago. `now - lastProgressAt` is partition progress age, not individual message age.

With Kafka, "consumer lag" usually means **offset difference** between log end and committed consumer offset; it does not automatically equal **seconds** if record rates vary. This lesson focuses on **RabbitMQ/Spring Integration**; do not blindly apply Kafka semantics to RabbitMQ.

## 4. Timeline Diagram of a Chunk Request

```mermaid
sequenceDiagram
    participant M as Batch Manager
    participant Q as RabbitMQ request queue
    participant W as Worker
    participant DB as Business DB
    participant R as Reply queue
    M->>Q: Publish ChunkRequest (t0)
    Note over Q: Ready, awaiting consumer
    Q->>W: Deliver (t1)
    Note over W: Unacked / processing
    W->>DB: Commit (t2)
    W->>R: ChunkResponse (t3)
    W->>Q: ACK request per contract (t4)
    R->>M: Manager receives reply (t5)
    Note over M: Aggregation / final state (t6)
```

Formulas:

```text
queue_wait       = t1 - t0
worker_commit    = t2 - t1
reply_delivery   = t5 - t3
end_to_end       = t6 - t0
```

**The sequence diagram is illustrative**, not a claim that every Spring Integration AMQP listener always ACKs after replying, or that a manager waits until `t6` via this exact mechanism. The ordering of ACK, reply, and DB commit depends on adapters, transaction managers, and topology; **verify it in integration tests**. Never substitute `t4` for `t2` when evaluating business correctness.

## 5. Ready, Unacked, and Total Backlog Can Tell Different Stories

Suppose two metric snapshots show:

| Time | Ready | Unacked | Total | Committed chunks/s |
| --- | ---: | ---: | ---: | ---: |
| 10:00 | 12,000 | 100 | 12,100 | 190 |
| 10:05 | 31,000 | 800 | 31,800 | 180 |

Looking only at `ready` shows backlog grew by 19,000; `unacked` jumping by 700 shows consumers are pulling work yet holding more unacknowledged items. While committed throughput **drops**, raising `prefetch` will only increase memory usage without boosting output.

Diagnostic checks needed:

1. Producer publish rate and growth trend.
2. Consumer count, active worker processes, and concurrency.
3. Consumer prefetched/unacked distribution.
4. Worker chunk processing P95/P99 and DB/HTTP pool waits.
5. Error, retry, redelivery, and DLQ rates.
6. Business commits/s and actual `StepExecution` progress.

If `ready` rises while `unacked` stays near 0, look for **missing consumers, broken routing, or connection errors**—do not immediately increase heap size.

## 6. Mathematical Model of Backlog

Let `λ(t)` be the arrival rate of **logical requests** into the queue, and `μ(t)` be the **completion/ACK** rate (in the same unit):

```text
Δbacklog ≈ (λ - μ) × Δt

If λ = 250 chunks/s, μ = 180 chunks/s:
backlog grows ≈ 70 chunks/s
after 10 minutes ≈ 70 × 600 = 42,000 chunks
```

This is an **approximate model**, assuming no dropped messages, no retries/requeues/TTL/DLQ altering message counts, and no sampling delay. On a real broker, `publish`, `deliver`, `ack`, and redelivery are rarely a simple 1-in/1-out flow; separate counters by lifecycle.

If each chunk holds 500 items, a 42,000-message backlog represents **a nominal maximum of ~21 million item-assignments**, not necessarily 21 million unique business items: retries/duplicates may exist and actual output must be reconciled.

### 6.1. When Does Backlog Drain on Its Own?

If the producer drops to `λ=100` while consumers keep processing `μ=180 chunks/s`, backlog shrinks nominally by **80 chunks/s**. For 42,000 chunks:

```text
estimated drain time ≈ 42,000 / (180 - 100) = 525 seconds
```

If `λ ≥ μ`, **no finite drain time exists** under constant-rate assumptions. A dashboard displaying "ETA to empty" without accounting for future arrivals is misleading.

## 7. Little's Law: How Backlog and Latency Relate

In a relatively steady-state system:

```text
L = λ × W
W = L / λ
```

Where `L` is the average number of requests inside the observed boundary, `λ` is **steady throughput**, and `W` is average residence time inside that same boundary. Measuring only **ready queue** uses `Lq` and queue-wait `Wq`; measuring ready + unacked gives total residence until ACK (not necessarily until business commit).

For example, average ready queue **1,800 chunks**, steady dequeue rate **90 chunks/s**:

```text
average queue wait ≈ 1,800 / 90 = 20 seconds
```

**Preconditions:** arrivals/departures steady long enough, matching units, and no batch retries/requeues causing double-counting. When backlog is surging or draining rapidly, Little's Law gives neither **P99 latency** nor the age of the oldest message. For tail-latency SLAs, measure **actual timestamps** per message/operation.

## 8. Low Queue Depth Does Not Guarantee Low Message Lag

Suppose a request queue holds exactly **1 ready message** from 40 minutes ago because every consumer rejects its malformed payload. `depth=1` looks tiny, yet `oldest_ready_age=40 minutes` violates the SLA.

Conversely, a queue of 10,000 messages in a system processing **100,000 messages/s** might represent only a few hundred milliseconds of wait when everything runs smoothly. Therefore:

- Monitor **depth** and **oldest ready age** together.
- Also monitor **P95/P99 queue wait on consumed messages**.
- Check **consumer count/prefetch** and **in-flight age** if ready drops while unacked climbs.
- Separate **completed operations** metrics from **delivered/ACKed messages** metrics.

In particular, queues using **priorities, delayed retries, requeues, or TTL** may not behave strictly FIFO. A broker's "head timestamp" is not necessarily the **oldest logical operation** system-wide; define metric semantics according to your topology.

## 9. Do Not Treat Broker Queue Size as Remaining Job Items

In Spring Batch:

| Architecture | Message unit | Progress source of truth |
| --- | --- | --- |
| Multi-threaded step | Runnable/chunk in executor | `StepExecution` and business DB |
| Parallel steps | Task/flow in process | Each `StepExecution` under `JobExecution` |
| Local partitioning | Partition `StepExecution` in executor | Child `StepExecution`/`ExecutionContext` |
| Remote partitioning | `StepExecutionRequest` for a partition | Shared `JobRepository`; broker only transports |
| Remote chunking | `ChunkRequest` containing many items | Manager step/checkpoint, replies, and business outcome |

A `ChunkRequest` can hold 100–10,000 items. A `StepExecutionRequest` represents an entire partition with millions of items. **Do not multiply queue message count by a fixed chunk size if data mix, partition skew, or retries vary.** With remote partitioning, a child step may already be `COMPLETED` while a lost reply leaves the manager waiting; with remote chunking, requests may redeliver even after a worker committed.

When reporting "95% processed," specify the denominator: **unique business items**, **partitions**, **chunks**, **input bytes**, or **execution attempts**. Counting `ACKed` messages is not equivalent to completed business operations.

## 10. Built-In RabbitMQ Metrics

RabbitMQ exposes queue metrics via the **Management HTTP API**, CLI, and **Prometheus plugin**. Notable fields include:

| HTTP API `/api/queues/{vhost}/{qname}` | Meaning |
| --- | --- |
| `messages_ready` | Messages waiting to be delivered |
| `messages_unacknowledged` | Messages delivered but not yet ACKed |
| `messages` | Total ready + unacknowledged |
| `consumers` | Registered consumer count |
| `message_stats.publish` | Published count per broker statistics |
| `message_stats.deliver_get` | Delivery count per broker statistics |
| `message_stats.ack` (when present) | ACKed deliveries per metric scope |

Not all fields always appear if a queue is idle, statistics are disabled, or plugins/permissions/versions differ; **never silently substitute 0 for missing fields**. The HTTP API observes broker state—it does not replace verifying final output in the business database.

### 10.1. Inspecting Queues via the HTTP API

For example, the default `/` vhost must be URL-encoded as `%2F`, with appropriate management permissions:

```bash
curl --fail --silent --show-error \
  -u "monitor:REDACTED" \
  "http://localhost:15672/api/queues/%2F/invoice.requests"
```

This command illustrates the endpoint only—**never put real credentials into shell history**. In production, use HTTPS and secret management; do not grant broker management privileges to workers that only need metrics. With very large queue counts, per-queue API polling can add monitoring overhead; consider RabbitMQ's Prometheus endpoint per documentation.

### 10.2. Inspecting Queues via the RabbitMQ CLI

```bash
rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged messages consumers
```

This is a **point-in-time snapshot**, not a time-series lag measurement. The CLI can run on a broker management node with proper permissions; never invoke `rabbitmqctl` per item or chunk inside a processor.

## 11. RabbitMQ Prometheus: Aggregate vs. Detailed Endpoints

The RabbitMQ Prometheus plugin provides an aggregate `/metrics` endpoint, `/metrics/per-object`, and filtered `/metrics/detailed`. With many queues, **full per-object scraping** can be expensive and produce many time series. A practical approach is scraping only the metric families needed:

```text
GET /metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count
GET /metrics/detailed?family=queue_delivery_metrics
GET /metrics/detailed?family=queue_metrics
```

For example, `queue_coarse_metrics` provides:

| RabbitMQ detailed Prometheus metric | Meaning |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Ready messages |
| `rabbitmq_detailed_queue_messages_unacked` | Unacked messages |
| `rabbitmq_detailed_queue_messages` | Total ready + unacked messages |
| `rabbitmq_detailed_queue_consumers` (consumer family) | Consumer count |

Under `queue_delivery_metrics`, you may see:

- `rabbitmq_detailed_queue_messages_delivered_ack_total`: deliveries in manual ACK mode.
- `rabbitmq_detailed_queue_messages_acked_total`: ACKed deliveries.
- `rabbitmq_detailed_queue_messages_redelivered_total`: redeliveries.

These metrics carry the **`rabbitmq_detailed_` prefix**, distinct from aggregate `/metrics`. **Never guess metric names from old dashboards**: check `/metrics/detailed` directly on your running broker version, including `vhost`/`queue` labels and enabled metric families.

### 11.1. Sample Prometheus Scrape Configuration

```yaml
scrape_configs:
  - job_name: "rabbitmq-batch-queues"
    scrape_interval: 15s
    metrics_path: /metrics/detailed
    params:
      family:
        - queue_coarse_metrics
        - queue_consumer_count
        - queue_delivery_metrics
    static_configs:
      - targets: ["rabbitmq-monitor.internal:15692"]
```

This is a **sample snippet**; adjust host/port, TLS/auth, labels, high availability, and version details. `scrape_interval=15s` cannot guarantee capturing a 2-second burst; sampling can miss peaks and counters must handle resets on broker restarts. On brokers with many queues, filter `vhost`/`queue` on the endpoint where supported.

### 11.2. PromQL for Ready, Unacked, and Total

With per-queue detailed metrics scraped and queue label `invoice.requests`:

```promql
sum(rabbitmq_detailed_queue_messages_ready{queue="invoice.requests"})
```

```promql
sum(rabbitmq_detailed_queue_messages_unacked{queue="invoice.requests"})
```

```promql
sum(rabbitmq_detailed_queue_messages{queue="invoice.requests"})
```

Across multiple vhosts or clusters, **filter accurately on `vhost`, `cluster`, and `job`** using actual labels; otherwise `sum` can merge identically named queues from different environments. Verify metric topology too: some aggregate/HA exporters already sum metrics, so **blindly summing risks double-counting**.

### 11.3. ACK and Redelivery Rates

```promql
sum(
  rate(rabbitmq_detailed_queue_messages_acked_total{
    queue="invoice.requests"
  }[5m])
)
```

```promql
sum(
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    queue="invoice.requests"
  }[5m])
)
```

`rate(counter[5m])` handles counter resets far better than subtracting raw snapshots. **ACK rate is not strictly business committed rate**: ACKs can happen before or separately from business DB commits depending on workflow, redelivery, and ACK mode.

## 12. Limits of Measuring Oldest Ready Message Age

`messages_ready`/`messages_unacked` are **counts only**. They do not tell you whether a message has waited **3 seconds or 3 hours**. RabbitMQ Prometheus offers a metric depending on version and the `queue_metrics` family:

```text
rabbitmq_detailed_queue_head_message_timestamp
```

This is the **timestamp of the head message if present**, not a promise that the broker always reports the **age of the oldest logical business operation**. Verify message timestamp properties, queue type/priorities, requeue/TTL behavior, and exact version semantics. The queue head shifts as deliveries occur; an older item currently **unacked** is no longer in the ready set even though the operation is still unfinished.

**Never base critical alerts solely on head timestamp without verifying stable emission and consistent clock semantics.** For many workloads, measuring **enqueue→delivery** via application metadata and **oldest pending business operation** in a DB work ledger is more reliable.

### 12.1. Positional Consumer Lag Is Not Age

RabbitMQ's `messages_ready` is not a Kafka topic offset. Priority queues, TTLs, and redeliveries reorder messages. To compute **logical sequence lag**, the application must define a stable `eventSequence/commitWatermark`—never treat a RabbitMQ delivery tag as a business offset. Moreover, delivery tags are **channel-scoped**, not globally monotonic business sequences.

## 13. Spring Integration QueueChannel Has Built-In Depth Gauges

In Spring Integration 6.2, `QueueChannel` exposes Micrometer gauges:

```text
spring.integration.channel.queue.size
spring.integration.channel.queue.remaining.capacity
```

Gauges carry tags such as `name` (component) and `type=channel`. Configuring a bounded queue:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.PollableChannel;

@Configuration
public class BatchChannelConfiguration {

    @Bean("invoiceReplyBuffer")
    PollableChannel invoiceReplyBuffer() {
        return new QueueChannel(128);
    }
}
```

If a queue has capacity 128 and reads `size=100` with `remaining.capacity=28` in a snapshot, the channel is roughly 78% full. Note that measurements are not atomic, so monitoring tolerates slight races during concurrent enqueue/dequeue.

**`QueueChannel` keeps messages in RAM by default.** Its depth gauge drops to 0 when the receiver polls a message—it does **not** mean the business transaction or reply aggregation is finished. `DirectChannel` has no comparable backlog queue; `ExecutorChannel` shifts backlogs onto the executor queue, so monitor that pool accordingly.

**Note:** A `QueueChannel` without an explicit capacity is effectively unbounded; remaining capacity is huge and utilization percentages lose meaning. Design **bounded queues + timeouts + durable handoffs** rather than merely adding metrics to unbounded queues.

## 14. What Metrics Does Spring Batch 5.2 Provide Out of the Box?

Spring Batch 5.2 includes Micrometer metrics under `spring.batch`, including:

| Built-in Spring Batch metric | Type | Meaning |
| --- | --- | --- |
| `spring.batch.job` | Timer | Job duration |
| `spring.batch.job.active` | LongTaskTimer | Active jobs |
| `spring.batch.step` | Timer | Step duration |
| `spring.batch.step.active` | LongTaskTimer | Active steps |
| `spring.batch.item.read` | Timer | Item read duration |
| `spring.batch.item.process` | Timer | Item process duration |
| `spring.batch.chunk.write` | Timer | Chunk write duration |

These built-in metrics help check **whether workers are slow in reader/processor/writer**, yet **they do not automatically produce an "enqueue→delivery lag" histogram per broker message**. To measure queue wait, add instrumentation at producer/consumer or use supported broker telemetry.

Do not confuse `spring.batch.chunk.write` latency with **full transaction commit time** or queue wait. A chunk may wait 15 seconds in the broker, process in 2 seconds, and commit to the DB in 3 seconds; the writer timer alone misses the rest of the 20 seconds.

### 14.1. StepExecution Is Metadata, Not Per-Message Telemetry

`StepExecution` tracks `readCount`, `writeCount`, `filterCount`, `commitCount`, `rollbackCount`, skip counts, and `BatchStatus`. If a worker stays `STARTED` with an unchanged `commitCount` for long, it may be slow, stuck, or inside a huge chunk; it does not prove the worker crashed. `JobRepository` persists lifecycle/checkpoints transactionally, **not per-second message heartbeats**.

Never update `BATCH_STEP_EXECUTION` every second to manufacture a queue-lag metric: that causes contention, optimistic locking failures, and broken restarts. Keep telemetry in Micrometer or a separate application progress store.

## 15. Attaching Clear-Semantics Timestamps to Messages

To measure **producer-to-delivery latency**, the application can attach a header when the producer creates the request:

```java
import java.time.Clock;

import org.springframework.messaging.Message;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.support.MessageBuilder;

public final class TimestampedRequestPublisher {
    private final MessageChannel channel;
    private final Clock clock;

    public TimestampedRequestPublisher(MessageChannel channel, Clock clock) {
        this.channel = channel;
        this.clock = clock;
    }

    public void publish(String payload, String operationId) {
        Message<String> message = MessageBuilder.withPayload(payload)
                .setHeader("producedAtEpochMs", clock.millis())
                .setHeader("operationId", operationId)
                .build();

        boolean accepted = channel.send(message, 2_000);
        if (!accepted) {
            throw new IllegalStateException(
                    "Request channel did not accept message");
        }
    }
}
```

This example uses an **application-created message**, not code to inject directly into the framework's `ChunkMessageChannelItemWriter`/`StepExecutionRequestHandler`. To add headers to Spring Batch Integration requests, configure transformation/enrichment on the proper adapter while **preserving correlation, serialization, and reply routing**. `operationId` is a logical key for tracing/dedupe—never a metric label.

**Name it precisely:** `producedAtEpochMs` is recorded **before `channel.send()`**, so elapsed time until consumer receipt covers **channel wait, publish/confirm/network, and queue residence**. It is **not purely a broker enqueue timestamp**. To separate them, measure publish confirm (if used) and broker storage/delivery separately; never interpret a producer-side timestamp as if the broker stamped it on enqueue.

If a producer times out after the broker accepted the message, republishing can create a duplicate. Keep `operationId` stable across retries and protect business outcomes with idempotency.

## 16. Using Micrometer Timers to Measure Producer-to-Delivery

An application recorder can read the header when the worker **just receives a delivery**, before business processing:

```java
import java.time.Clock;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.messaging.Message;

public final class MessageQueueLatencyRecorder {

    private static final long MAX_REASONABLE_AGE_MS =
            TimeUnit.DAYS.toMillis(7);

    private final Clock clock;
    private final Timer producerToDeliveryTimer;
    private final Counter invalidTimestampCounter;

    public MessageQueueLatencyRecorder(
            MeterRegistry registry, Clock clock) {
        this.clock = clock;
        this.producerToDeliveryTimer =
                Timer.builder("batch.message.producer.to.delivery")
                        .description("Producer creation to worker delivery")
                        .tag("flow", "invoice")
                        .publishPercentileHistogram()
                        .register(registry);
        this.invalidTimestampCounter =
                Counter.builder("batch.message.timestamp.invalid")
                        .tag("flow", "invoice")
                        .register(registry);
    }

    public void onDelivery(Message<?> incoming) {
        Object raw = incoming.getHeaders().get("producedAtEpochMs");
        if (!(raw instanceof Number)) {
            invalidTimestampCounter.increment();
            return;
        }

        long createdAtMs = ((Number) raw).longValue();
        long elapsedMs = clock.millis() - createdAtMs;
        if (elapsedMs < 0 || elapsedMs > MAX_REASONABLE_AGE_MS) {
            invalidTimestampCounter.increment();
            return;
        }

        producerToDeliveryTimer.record(
                elapsedMs, TimeUnit.MILLISECONDS);
    }
}
```

This is **illustrative instrumentation**, assuming the adapter preserved the header as a numeric type; if a serializer converts it to a string, parse explicitly per schema. Call `onDelivery` upon message receipt—not after business writes—to measure producer→delivery. `Clock` is injected for testing. The 7-day threshold is only an example sanity bound for bogus timestamps; never silently drop legitimate multi-day backlogged messages without alerting.

**Clocks across JVMs must be synchronized.** Comparing `System.currentTimeMillis`/`Clock.millis` across two skewed hosts yields negative or wildly inflated lag. Never use `Math.max(0, lag)` to silence clock errors into "zero lag"; increment `timestamp.invalid` and investigate NTP, serialization, or malformed/stale headers. Within a **single process**, use `System.nanoTime()` for elapsed intervals without crossing the network.

### 16.1. Do Not Attach High-Cardinality Identifiers to Metrics

The code uses only a fixed `flow=invoice` tag. **Never use `jobExecutionId`, `stepExecutionId`, `messageId`, `invoiceId`, or UUIDs as `Timer` labels**: millions of label combinations exhaust metrics backend RAM/disk and hurt runtime. Keep detailed IDs in **structured logs/traces**.

## 17. Measuring ACK Latency, Commit Latency, and End-to-End Latency Separately

To pinpoint where requests slow down, define at least three application timers:

```text
batch.message.producer.to.delivery  = deliveredAt - producedAt
batch.message.worker.processing     = processingEnd - processingStart
batch.message.end.to.end            = confirmedBusinessOutcome - producedAt
```

Each timer needs a clear **semantic contract**:

- Producer→delivery measures before worker execution begins.
- Worker processing measures actual work, optionally including DB commit if ended after transaction completion.
- End-to-end success records only **when the business outcome is confirmed**, not when adapter `send()` returns true.

For example, **if the writer writes to the DB inside a Spring-managed chunk transaction**, you can emit an observation signal **after successful commit**:

```java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

public final class CommitObservationHook {

    public static void onSuccessfulCommit(Runnable observation) {
        if (!TransactionSynchronizationManager.isActualTransactionActive()
                || !TransactionSynchronizationManager.isSynchronizationActive()) {
            throw new IllegalStateException(
                    "Expected active Spring-managed transaction");
        }

        TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        observation.run();
                    }
                });
    }
}
```

This method is only an **illustrative hook for local transactions**; it does not know which items committed, does not measure remote chunking reply completion, and does not guarantee exactly-once telemetry (a JVM can die **after commit before emitting the metric**). If a logical operation replays and an idempotent writer no-ops, define whether you count attempts or unique business completions. For **exact business committed counts**, reconcile against business tables/operation logs rather than substituting an in-memory counter for the source of truth.

If the writer calls an external API, DB `afterCommit` **does not prove** whether the API applied side effects. Measure end-to-end against downstream outcome contracts and idempotency/reconciliation.

## 18. Oldest Pending Business Operation in PostgreSQL

If an application maintains its own **work ledger** (distinct from `BATCH_STEP_EXECUTION`), age can be queried from the DB:

```sql
CREATE TABLE batch_work_ledger (
    operation_key    VARCHAR(180) PRIMARY KEY,
    snapshot_id      VARCHAR(100) NOT NULL,
    state            VARCHAR(20) NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    claimed_at       TIMESTAMPTZ,
    completed_at     TIMESTAMPTZ,
    next_attempt_at  TIMESTAMPTZ
);

CREATE INDEX batch_work_pending_age_idx
    ON batch_work_ledger(state, created_at);
```

Querying the age of the **oldest `PENDING`** operation:

```sql
SELECT COUNT(*) AS pending_count,
       EXTRACT(EPOCH FROM
               (clock_timestamp() - MIN(created_at))) AS oldest_pending_seconds
FROM batch_work_ledger
WHERE state = 'PENDING'
  AND snapshot_id = :snapshotId;
```

When no rows match, `MIN(created_at)` is `NULL`; exporters must handle **empty sets** cleanly by design (e.g., omit age or emit a dedicated no-pending state) rather than producing arbitrary negative numbers or NaNs. `next_attempt_at` is when a **retry becomes eligible**, distinct from operation creation time: separate pending items awaiting their retry window to avoid false alarms.

This is **business-ledger age**, not exact age inside a RabbitMQ queue. Its strength is using the DB clock and measuring **unprocessed work even when the broker is empty**; its cost is extra transactions/indexes/query load plus lifecycle cleanup. Never run a `MIN(created_at)` full scan every second on a billion-row table without benchmarking indexes/caching.

### 18.1. Pending Age Does Not Replace Claimed/In-Progress Age

If 500 operations moved to `CLAIMED` and the worker hung, `WHERE state='PENDING'` returns 0: a dashboard might look backlog-free while work remains unfinished. Also track `oldest_claimed_age`, `lastProgressAt`, `lease_until`, and `COMPLETED` counts under business semantics. Claim timestamps may reset on reassignment; preserve the original `createdAt` to measure logical age across attempts.

## 19. A Metric Vocabulary to Standardize Before Production

**Suggested application-defined** metric names:

| Logical metric name | Type | Unit | Counting boundary |
| --- | --- | --- | --- |
| `batch.message.produced` | Counter | messages | Producer intent/publish attempts, explicitly defined |
| `batch.message.delivered` | Counter | deliveries | Consumer deliveries; may include duplicates |
| `batch.message.committed` | Counter | operations | Confirmed outcomes per contract |
| `batch.message.producer.to.delivery` | Timer | seconds | Producer timestamp → delivery |
| `batch.message.worker.processing` | Timer | seconds | Processing start → end |
| `batch.message.end.to.end` | Timer | seconds | Logical creation → committed outcome |
| `batch.message.timestamp.invalid` | Counter | events | Missing/skewed/malformed headers |
| `batch.work.oldest.pending.age` | Gauge | seconds | Oldest work-ledger `PENDING` |
| `batch.work.oldest.claimed.age` | Gauge | seconds | Oldest claimed/in-progress |
| `batch.manager.pending.requests` | Gauge | chunks | Requests lacking valid completion |
| `batch.reply.unmatched` | Counter | replies | Unmatched correlation |
| `batch.reply.stale` | Counter | replies | Reply for an expired execution |
| `batch.business.duplicate.suppressed` | Counter | operations | Business idempotency blocked duplicate |

With Spring Boot Actuator + Micrometer Prometheus, dotted Java names are typically **normalized to underscores**, and Timers emit `_seconds_count`/`_seconds_sum`/`_seconds_bucket` when histograms are enabled. Never assume every exporter/registry behaves identically; inspect `/actuator/prometheus` and live labels.

**Control metric cardinality:** sensible tags include `application`, `role=manager/worker`, `flow=invoice`, `phase=request/reply`, and `status=success/failure`. Avoid `jobExecutionId`, `stepExecutionId`, `messageId`, or `partitionId` tags if values grow continuously; keep those in logs and traces.

### 19.1. Pick Consistent Units

Use **seconds** for latencies exported to Prometheus, and **messages/chunks/items** for capacities/rates depending on the metric. Never plot `chunks/s` and `items/s` on the same axis to judge worker speed. When chunk size varies, 100 messages/s can represent 10,000 or 100,000 items/s.

## 20. Histograms and P95/P99 Message Lag

The `batch.message.producer.to.delivery` timer enabled `publishPercentileHistogram()` in the example, which exports classic histogram buckets with a matching Prometheus registry. Illustrative 5-minute P95 PromQL:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(batch_message_producer_to_delivery_seconds_bucket{
      flow="invoice"
    }[5m])
  )
)
```

If bounded queue/role labels exist, include them in `sum by (le, queue, role)` to match the comparison scope. **Never average per-Pod P95 values**: averaging quantiles is statistically invalid. Aggregate buckets/counts first and compute quantiles afterward, or use the method appropriate for your histogram type/version.

### 20.1. Consumption-Only Bias in Lag Histograms

Histograms record samples **only when messages are delivered**. If consumers die and zero messages arrive:

```text
Queue depth:               50,000 ready
Consumer deliveries:       0/s
Observed latency samples:  0
P95 lag query:             may return no data
```

**Never interpret missing samples as P95 = 0.** Pair histograms with **oldest pending age** and **ready backlog** to catch stalled messages that never reach the latency timer. This is one of the most common blind spots when workers die or reply consumers vanish.

### 20.2. Measuring Oldest Message Lag Differs from Histograms

A 5-minute histogram reflects **messages processed within those 5 minutes**, not a message sitting for hours at the head of a DLQ. Oldest pending age is a **gauge over unfinished work**, requiring an explicit no-data policy. For proper diagnosis, view all three together: `oldest age`, `queue depth`, and `consumer processing histogram`.

## 21. Minimal Four-Zone Dashboard

```mermaid
flowchart TD
    A["Queue health: ready, unacked, consumers"] --> D["Correlated incident view"]
    B["Time: oldest age, p50/p95/p99 lag"] --> D
    C["Worker capacity: concurrency, GC, DB pool"] --> D
    E["Business outcome: committed throughput, job status"] --> D
```

**Zone 1 — Queue state**

- Request queue: ready/unacked/total, consumer count.
- Reply queue: ready/unacked, oldest reply age if available.
- Redeliveries, dead-letters, publish confirms/nacks, and broker disk/memory alarms.
- Queue growth rate and utilization when capacity is bounded.

**Zone 2 — Time/lag**

- Producer→delivery P50/P95/P99 and sample count.
- Oldest ready age from supported sources with verified semantics.
- Oldest business `PENDING`/`CLAIMED` age.
- Worker processing and DB commit latency, manager reply lag.

**Zone 3 — Capacity**

- Active worker processes, active chunks/partitions, in-flight window.
- CPU usage/throttling, heap/cgroup memory, GC pauses.
- Executor active/queued/rejected, JDBC/Hikari pending, DB lock waits.
- Broker prefetch and consumer unacked distribution.

**Zone 4 — Job/business**

- `JobExecution`/`StepExecution` status and commit/read/write/rollback counts.
- Unique committed business operations/s or rows/s with an explicit contract.
- Remaining SLA headroom, expected vs. completed IDs.
- Suppressed duplicates, stale/unmatched replies, restart/reconciliation drift.

**Share one time axis** and distinguish sources: broker, manager, worker, and business DB. A dashboard showing only broker queue depth will never explain why workers stopped committing.

## 22. Designing Alerts Based on Trends, SLAs, and Progress

Illustrative **hypothetical thresholds for practice**:

```text
WARN:
  ready > 10,000 for 5 minutes
  OR oldest PENDING age > 180 seconds
  OR producer-to-delivery p95 > 60 seconds (with sufficient samples)

CRITICAL:
  ready keeps rising and committed throughput < arrival rate
  OR oldest PENDING age > 600 seconds
  OR consumers = 0 when pending work > 0
  OR worker progress age exceeds workload budget
```

Calibrate thresholds to **SLAs, input volume, chunk size, worker capacity, and legitimate partition durations**. A queue of 10,000 small chunks might clear in 1 minute on a healthy cluster, whereas 100 chunks carrying heavy payloads might legitimately take 1 hour.

### 22.1. Example PromQL Alert

Assuming `rabbitmq_detailed_queue_messages_ready` is scraped and labels filter to production properly:

```promql
sum(rabbitmq_detailed_queue_messages_ready{
  queue="invoice.requests"
}) > 10000
```

Alerting rules can combine `for: 5m` to ignore brief bursts. A **backlog growth rate** alert can use `delta` on the gauge:

```promql
sum(
  delta(rabbitmq_detailed_queue_messages_ready{
    queue="invoice.requests"
  }[10m])
) > 5000
```

Here `delta` measures change in the **ready gauge** over the window, **not the counter publish rate**; metric resets/recreation/queue migration and scrape gaps can distort it. Pair it with arrival/ACK/commit rates and active-consumer checks to cut false positives.

### 22.2. Oldest Age Alerts Need a No-Data Policy

If a DB exporter returns `NULL` when `PENDING` is empty, do not silently turn it into "lag 0" without explicit semantics. Conversely, when an exporter dies, a missing series does **not** mean an empty backlog. Separate:

- `no_pending_work`: known **zero** pending work.
- `no_metric_samples`: monitoring lost signal.
- `oldest_age_seconds > threshold`: genuine aged backlog.

Add `up == 0` or missing-series alerts per real job/target so alerts do not silently vanish when an age metric disappears after a worker dies.

## 23. Sizing Queue Capacity to a Lag Budget

Suppose a cluster steadily processes **100 chunks/s**, with an average queue-wait SLA ≤ 10 seconds. Use Little's Law as an **initial design estimate**:

```text
Lq ≈ 100 chunks/s × 10 s = 1,000 chunks
```

If broker/memory budget is 500 MiB and each serialized chunk request is ~1 MiB, memory-bounded logical capacity is tighter:

```text
Q_memory ≈ 500 MiB / 1 MiB per message = 500 messages
```

Set capacity/backpressure using **`min(memory budget, latency budget)`**, then test tail behavior under P95/P99 payloads and bursts. **This is not an exact broker max-queue-length formula**: RabbitMQ per-message memory overhead, persistence, replication, ACKs, and in-flight deliveries also consume resources.

If publishers can push work into the broker faster than long-term processing rate, bumping `max-length` from 5,000 to 500,000 only **delays** the failure. Throttle producers, cap the manager's pending window, scale workers if downstream has headroom, or split workloads across SLA-compatible windows.

### 23.1. Never Use Queue Limits That Silently Drop Business Messages

Some brokers offer TTL, reject-publish, drop-head, or overflow policies. For financial/invoice batches, **silently dropping messages to cut lag is data corruption**. If publishing is rejected, retain intent in a durable source/outbox and retry with backoff; if a message hits the DLQ, inspect/quarantine and reconcile rather than treating the job as complete.

## 24. When Scaling Up Workers Still Increases Lag

Remote chunking example:

```text
Workers:             4  -> 8
Request ready:       20,000 -> 24,000
Unacked:             80 -> 160
Committed chunks/s:  175 -> 180
DB pool pending:     0 -> 90
```

Primary hypothesis: **downstream DB saturation**, not a shortage of consumers. Adding workers spawns competing transactions, lengthening chunk duration and growing `unacked` while committed throughput barely moves.

Diagnosis:

1. Compare worker CPU, active thread pools, and JDBC connection acquisition wait.
2. Inspect DB locks, WAL/fsync, `max_connections`, slow queries, and I/O CPU.
3. Review chunk size, partition skew, transaction duration, and index contention.
4. Check upstream HTTP quotas if processors call APIs.
5. If the DB is truly the bottleneck, **lower concurrency/transaction hold times** and optimize queries before scaling further.

**Queue depth is not an autoscaling success KPI.** Judge scaling by **committed business throughput, lag, resource cost, and correctness**.

## 25. Broker Prefetch: Ready Drops While Lag May Not Improve

RabbitMQ `basic.qos`/prefetch caps **unacked** deliveries sent to a consumer (per broker/configuration), not total ready queue depth. With manual ACK:

```text
16 consumers × prefetch 20 = nominal max 320 unacked deliveries
16 consumers × prefetch 2  = nominal max 32 unacked deliveries
```

Raising prefetch from 2 to 20:

- Lets the broker **deliver sooner**, lowering `messages_ready`.
- Makes workers buffer many large requests on the heap before actually processing them.
- Can push `messages_unacked` and **delivery-to-ACK age** higher.
- Causes more redeliveries on worker crash when the connection closes.
- Allows one consumer to hoard heavy partitions, hurting load balance.

**RabbitMQ prefetch count 0 means unlimited**, not "receive zero messages." Prefetch is a **consumer in-flight** guardrail, not full manager admission control.

**Post-tuning yardsticks:** committed items/s, P95 producer→commit, worker memory, ready/unacked/age, and retry/duplicate counts. Never raise prefetch just to make the `ready` chart look smaller.

### 25.1. Hold Other Variables Constant When Testing Prefetch

When benchmarking prefetch 2/5/10/20, freeze:

- Consumer count and worker replicas.
- Chunk size, payload distribution, and business input snapshot.
- JDBC/HTTP connection pools, transaction policy, and broker topology.
- Metrics scrape interval and measurement window.

Changing chunk size and worker count at the same time prevents attributing any lag change to prefetch.

## 26. Remote Chunking: Three Critical Types of Lag

In remote chunking, the **manager** acts as both reader/producer and reply consumer. Monitor:

1. **Request lag:** `ChunkRequest` from manager to worker receipt; ready/unacked queue depth.
2. **Worker processing/commit lag:** from delivery until valid business output is persisted.
3. **Reply lag:** from worker emitting `ChunkResponse` until manager receives and correlates it.

```mermaid
flowchart LR
    M["Manager read + dispatch"] --> Q["Request queue"]
    Q --> W["Worker process/write"]
    W --> B[("Business DB")]
    W --> R["Reply queue"]
    R --> A["Manager correlator"]
    Q -. "request lag" .-> W
    W -. "processing/commit" .-> B
    R -. "reply lag" .-> A
```

**Easy-to-misread failure:** workers already `COMMIT`ted and sent replies, yet the manager processes replies slowly or replies route to the wrong consumer. Request queue drops to 0 and the business DB is right, yet the manager step stalls and eventually times out. Adding workers **will not fix** that; check manager CPU/GC, reply queue, correlation, and pending-map cleanup.

In Spring Batch Integration 5.2, `RemoteChunkingManagerStepBuilder.throttleLimit(long)` bounds the number of pending chunk-processing requests. It is a **pending window** cap, **not** the broker's max ready queue length. `maxWaitTimeouts(int)` controls wait cycles for replies while requests remain outstanding alongside receive timeout—**not a worker-kill timer**.

When the manager's pending map grows endlessly, inspect **request/reply correlation and timeout/recovery**. Never drop pending messages from RAM and mark items complete just because they grew old.

### 26.1. Remote Chunking Does Not Create One Child StepExecution per Chunk

Manager `StepExecution`/reader checkpoints and pending `ChunkRequest`/`ChunkResponse` state differ from remote partitioning. **Do not infer per-chunk `StepExecution`s from queue message lag** where that model does not exist. On manager restart, the same input can emit chunks under new message IDs; measure duplicate attempts while deduplicating by stable **business operation keys**.

## 27. Remote Partitioning: Partition Lag Differs from Single-Message Lag

A `StepExecutionRequest` merely triggers **one partition**, whose `ExecutionContext` in the shared `JobRepository` may span a huge data range. A worker may pick up the message in 100 ms and spend 50 minutes processing the partition:

```text
Request queue wait           = 0.1 s
Partition processing time    = 3,000 s
Last committed chunk age     = 8 s
End-to-end partition age     ≈ 3,000 s
```

Small request queue lag **does not mean** the partition finishes fast. Measure:

- `partition_dispatch_to_start_seconds`: from preparing/publishing the request to worker start.
- `partition_running_seconds`: active processing window (where status/callbacks allow).
- `partition_last_progress_age_seconds`: since the last valid checkpoint/commit.
- `partition_completion_delay_seconds`: from worker finish to manager observation.
- `partition_count_by_status` and `partition_skew` from partition read/write counts.

These names are **suggested application metrics**, not all built-in. Never attach raw partition names/IDs as Prometheus tags when a job creates hundreds of thousands of partitions; use logs/traces for per-partition drilldowns and aggregate metrics by workload class.

**`JobRepository` polling differs from reply aggregation:** the manager may poll child `StepExecution` status instead of a reply queue, yet repository polling also introduces lag via poll intervals and DB load. `MessageChannelPartitionHandler.setTimeout` in repository polling does not prove a worker died; monitor worker liveness/progress independently.

## 28. Lag Under Retries, TTL, and DLQ: One Operation, Many Attempts

Suppose logical request `invoice9107:normalize:v1` goes through:

```text
T0: operation created
T1: publish attempt 1
T2: worker receives, DB timeout
T3: request NACKed / placed in 30s retry delay
T4: publish/route attempt 2
T5: worker completes business commit
```

Depending on the question:

```text
attempt_2_queue_wait = T5_delivery - T4
logical_end_to_end   = T5_commit - T0
retry_delay          ≈ T4 - T3
```

If the retry creates a fresh `producedAtEpochMs` header, the producer→delivery histogram can look tiny even though **logical end-to-end latency is already one minute behind**. Therefore:

- Keep `logicalCreatedAt` **immutable** across all attempts.
- Keep a separate `attemptEnqueuedAt` for the latest queue entry.
- Distinguish `queue_wait_attempt` from `logical_operation_age`.
- Never reset the business SLA after retry/requeue.
- Track retry counts, DLQ counts, and unreconciled items.

**TTL expires or moves messages** by policy; queue depth falling after TTL **does not prove work finished**. When a message lands in a DLQ, the operation must be quarantined, repaired, or replayed under control. An aged poison message leaving the main queue does not mean the business task is done.

### 28.1. ACK, Completion, and Idempotency

Common crash sequence:

```text
worker writes business DB successfully
worker crashes before consumer ACK/reply
broker redelivers message to another worker
```

This is a valid failure window under at-least-once delivery. Message delivery counts rise due to redelivery, yet **each business operation must produce only one valid final outcome**. Instrument duplicate-suppression metrics keyed by stable business keys and reconcile outputs—never treat two ACKs or two responses as two successful invoices.

## 29. Queue Metrics Can Lose Continuity Across Restarts

Events that disrupt observability:

| Event | Impact on charts | How to interpret |
| --- | --- | --- |
| Broker restart | Counters may reset, brief metric gap | Use `rate` appropriately, check `up` and restart events |
| Queue delete/redeclare | Gauge on new queue starts at 0 | Do not assume old items were processed |
| Worker restart | In-memory timers/counters reset | Aggregate across instances; never use local counts as truth |
| Pod autoscaling | New pod labels appear, old series vanish | Aggregate by service/role; avoid double-counting |
| Network partition | Broker and workers see different views | Reconcile via timestamps and ownership |
| Manager JVM crash | In-memory pending reply map lost | Reconcile `JobRepository`, broker, and business DB |
| Prometheus scrape failure | Stale series / missing samples | Alert on monitoring health separately |

**Missing data is not zero.** Configuring dashboards to turn missing series into 0 hides the worst possible incident: a dead broker or dead exporter.

### 29.1. Never Subtract Unsynchronized Clocks Unconditionally

Suppose the producer clock runs 20 seconds ahead of the worker clock, and the request arrives 1 second later:

```text
workerTime - producerTime ≈ -19 seconds
```

That is not "negative queue wait"; it is a skew signal. Run NTP/chrony and monitor clock offsets; use monotonic `System.nanoTime()` within a single process, and across nodes either accept uncertainty or use a shared time source where feasible. When millisecond precision matters, `Clock.millis` across two hosts is not sufficient proof by itself.

## 30. Never Turn a Lag Alert Automatically into "Worker Dead, Re-Dispatch"

A 10-minute-old request can happen because:

- The worker truly died and the message stays unacked until the broker detects the closed connection.
- The worker is alive but waiting on a DB lock.
- The worker committed yet its reply got lost.
- Consumers rejected a schema mismatch into DLQ and retried.
- The manager stopped consuming replies even though workers are healthy.
- The queue has a legitimate post-burst backlog while workers maintain positive committed throughput.

**A timeout or lag proves time expectations were missed, not that work failed to commit.** Before reassigning:

1. Verify liveness and ownership of the old worker.
2. Check ready/unacked, redeliveries, DLQ, and replies.
3. Inspect `JobRepository`/`StepExecution`/`ExecutionContext`.
4. Reconcile business outputs and external side effects.
5. Restart/reassign only when framework state is valid and idempotency/fencing prevents overlapping writes.

Never manually run `UPDATE BATCH_JOB_EXECUTION SET STATUS='FAILED'` or blindly republish every high-lag request. If a `JobExecution` stays orphaned in `STARTED` after `SIGKILL`, follow a controlled metadata recovery runbook; `JobOperator.restart` does not automatically resolve ownership conflicts or external side effects.

## 31. Runbook When Queue Depth or Lag Breaches Thresholds

### Step 1 — Identify the Exact Job and Queue

Record `jobInstance`, `jobExecutionId`, manager/worker step names, request/reply queue names/vhosts, environment, and alert timestamp. Clarify whether the metric is **ready, unacked, total**, or **P95/oldest age**, measured by broker, app, or DB. One queue may serve multiple jobs—never attribute the entire backlog to one alerting job blindly.

### Step 2 — Determine Backlog Trend

Plot arrival/publish rate, delivery/ACK rate, **committed business throughput**, and queue depth on the same timeline. If `λ > μ` persists, record **backlog growth rate**, estimated drain time if arrivals pause, and sampling reliability.

### Step 3 — Inspect Ready and Unacked Separately

| Condition | Check immediately |
| --- | --- |
| Ready rising, consumers=0 | Worker deployment, broker bindings, queue vhost/permissions |
| High ready, low unacked, consumers>0 | Prefetch, ACK mode, idle workers, or flaky connections |
| Ready falling, unacked high | Slow worker/DB, overly high prefetch, blocking transactions |
| Request ready=0, reply ready high | Manager reply consumer, routing, or CPU |
| Both request/reply queues small, job hung | Pending correlation state, `JobRepository`, external I/O |
| DLQ growing fast | Poison messages, schema versions, retry budget |

### Step 4 — Check Worker/Manager and Resource Pools

Check worker process liveness/progress, thread dumps if needed, JVM heap/GC, container CPU throttling, JDBC/Hikari pending, DB locks/WAL, and upstream HTTP 429/503s. A manager saturated on CPU/GC can fall behind on replies and create "phantom" worker lag.

### Step 5 — Throttle Producers at Safe Boundaries

If overload drives the backlog, **pause/throttle admissions** at durable work-intent sources, capping remote chunk pending windows, executor queues, and broker prefetch. Never ACK upstream before durable handoff; never hold transactions open indefinitely waiting on queues.

### Step 6 — Distinguish Slow from Dead Before Failover

Check broker deliveries/ACKs, worker heartbeats, `StepExecution`/checkpoints, partition ownership, and external side effects. If an old worker may still be writing, never dispatch duplicates before fencing or reconciling. For DLQ requests, use an audited repair/replay runbook rather than blindly ACKing messages.

### Step 7 — Reconcile Outputs Before Closing the Incident

Reconcile input vs. output business IDs, checksums/amounts if applicable, unexpected duplicates, and final `JobExecution` status. Watch queue drain, P95/oldest lag, errors, and memory after adjustments. Close the incident only once **missing work is completed or responsibly quarantined**—not simply when `ready` hits 0.

## 32. Reconciling Business Throughput with Queue Metrics

Suppose a system stores normalized invoices by `snapshot_id`, `invoice_id`, and recorded commit time:

```sql
CREATE TABLE normalized_invoice (
    snapshot_id       VARCHAR(100) NOT NULL,
    invoice_id        BIGINT NOT NULL,
    normalized_amount NUMERIC(18,2) NOT NULL,
    committed_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_id, invoice_id)
);
```

Query to check outcomes:

```sql
SELECT COUNT(*) AS unique_committed_invoices,
       SUM(normalized_amount) AS amount_total
FROM normalized_invoice
WHERE snapshot_id = :snapshotId;
```

Query for **windowed row growth** as a reference (assuming `committed_at` reflects commit semantics):

```sql
SELECT COUNT(*) AS committed_last_five_minutes
FROM normalized_invoice
WHERE snapshot_id = :snapshotId
  AND committed_at >= clock_timestamp() - INTERVAL '5 minutes';
```

**Limitations:** with `ON CONFLICT DO UPDATE` or idempotent replays, `committed_at` may change on updates if coded that way, or stay at initial insert time otherwise. Design timestamps/operation logs around **unique committed business outcomes**, rather than treating `COUNT(*)` as transaction commit count. Full-table queries multiple times per second load the DB; use indexes/aggregated metrics and run full reconciliation periodically in large environments.

### 32.1. Read-Only SQL Against JobRepository

```sql
SELECT JOB_EXECUTION_ID, STATUS, EXIT_CODE,
       START_TIME, END_TIME
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;

SELECT STEP_EXECUTION_ID, STEP_NAME, STATUS,
       READ_COUNT, WRITE_COUNT, COMMIT_COUNT,
       ROLLBACK_COUNT, START_TIME, END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

These tables are Spring Batch metadata. `WRITE_COUNT`/`COMMIT_COUNT` help observe execution progress, yet may diverge from external business side effects outside local transactions. Metadata after a crash can remain `STARTED`; never treat `LAST_UPDATED` as a 1-second heartbeat.

## 33. Validating Metrics Before Alerting on Them

A plausible-looking metric is not automatically accurate. Test **semantics**, **units**, **identity**, and **edge cases**:

1. Verify scope: one queue/vhost/cluster, or aggregated across multiple queues?
2. Verify metric names, `Gauge`/`Counter`/`Timer` types, and units (seconds/messages/items).
3. Verify `messages = messages_ready + messages_unacknowledged` in same-source snapshots.
4. Compare `QueueChannel.size` against actual messages in send/receive tests.
5. Verify `producedAtEpochMs` survives serializer/broker adapters as a `Number`.
6. Check producer/worker system clocks, NTP drift, and missing timestamps.
7. Check histograms when consumers stop: verify **no samples**, not `lag=0`.
8. Check counter resets across broker/worker restarts and queue redeclarations.
9. Audit high-cardinality tags before running large workloads.
10. Reconcile finally against the business DB and `JobRepository`, never metrics alone.

When using exemplars/tracing for slow messages, keep **operation identity** inside trace attributes governed by sampling/privacy policies while keeping Prometheus labels low-cardinality.

## 34. Failure Injection and Load Testing for Queue Metrics

Test in an **isolated environment** with a fixed input snapshot, real broker/manager/workers, and a controllable downstream DB or mock API. Never deliberately disrupt production brokers or dispatch real payments. Define expected counts and outputs before each test.

| # | Scenario | Expected metrics | Correctness invariants |
| --- | --- | --- | --- |
| 1 | Producer=250/s, worker=180/s sustained | Ready rises with net arrival | Zero silent input loss |
| 2 | 10s burst then producer stops | Depth spikes briefly, then drains | Output complete |
| 3 | Stop all consumers | Ready climbs; delivery timer loses samples | Never reports `lag=0` |
| 4 | Only one worker hits DB lock | Unacked/processing age rises | No duplicate dispatch on timeout |
| 5 | Worker very slow yet making progress | Worker latency tail rises | No false failover |
| 6 | Raise prefetch 2→20 | Ready may fall, unacked/memory rise | Commit throughput measured separately |
| 7 | Worker crashes before ACK | Redeliveries rise | Idempotent business outcome |
| 8 | Worker commits then crashes before ACK | Redelivery and duplicate suppression | No duplicate side effects |
| 9 | Manager loses reply consumer | Reply ready/age rise, pending map grows | Does not falsely assume workers died |
| 10 | Late/duplicate `ChunkResponse` | Stale/unmatched counters rise | Never aggregated twice |
| 11 | RabbitMQ restart | Metrics gap / counter reset | Depth drop not mistaken for completion |
| 12 | Producer clock 30s ahead | Invalid timestamp counter rises | Negative lag never recorded as 0 |
| 13 | Serialized header missing | Missing timestamp counter rises | Business flow does not drop silently |
| 14 | Poison message and DLQ | DLQ rises, main ready may drop | Incomplete work quarantined |
| 15 | Producer publish rejected | Publish failure/confirm alert | Durable intent preserved for retry |
| 16 | Priority queue / requeue | Head age != oldest logical operation | Business age ledger stays accurate |
| 17 | Scale workers 2→4→8 with saturated DB | ACK/ready do not prove higher commits | Zero lost or doubled output |
| 18 | Reset/new `JobExecution` and restart | App counters restart, IDs change | Stable business keys / dedupe |
| 19 | Prometheus scrape outage 5 min | `up=0` / missing series | Missing never treated as 0 |
| 20 | 6-hour soak with 2 `JobInstance`s | Steady lag/queue or clean drain | No memory or pending leak |

### 34.1. Sample Results Sheet to Populate with Real Measurements

| Case | Ready peak | Unacked peak | Oldest age (s) | P95 delivery lag (s) | Committed items/s | Correctness |
| --- | --- | --- | --- | --- | --- | --- |
| A: baseline | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |
| B: worker down | Measure | Measure | Measure | N/A if no samples | Measure | PASS/FAIL |
| C: DB slowdown | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |
| D: retry/DLQ | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |
| E: manager crash | Measure | Measure | Measure | Measure | Measure | PASS/FAIL |

This table **contains no executed test data**. Collect metrics across a long enough window before, during, and after faults to measure MTTD, MTTR, queue drain time, and business reconciliation. Never accept a dashboard screenshot lacking job identity, snapshot, and version as proof.

## 35. Misconceptions to Avoid

| Misconception | Why it is dangerous | Replace with |
| --- | --- | --- |
| "Queue length means ready + unacked in every API" | RabbitMQ `queue.declare-ok.message_count` is ready only | Specify exact metric/endpoint |
| "`Ready=0` means the job is done" | Work may sit unacked, in DLQ, or ACKed pre-commit | `JobRepository` + business outcomes |
| "High depth means high lag" | Throughput may be very high | Measure timestamps/ages |
| "Low depth means zero SLA risk" | One poison message can be very old | Oldest age / in-flight age |
| "ACK/s equals committed items/s" | ACK does not equal business commit | Dedicated business metrics/ledger |
| "No queue P95 data means P95=0" | Dead consumers emit zero samples | Oldest age + exporter health alerts |
| "RabbitMQ head timestamp is oldest business op" | Priorities/requeues/clocks differ | Verify metric semantics; business ledger |
| "Message timestamp is always set by broker on receipt" | Apps may stamp before publishing | Define producer vs. broker timestamps |
| "Clamp negative timestamps to 0" | Hides clock skew or schema bugs | Invalid counter and investigation |
| "Ready dropping after raising prefetch means faster throughput" | Messages merely moved from ready to unacked | Committed throughput / ACK age |
| "In remote partitioning one message = one chunk" | One request can span an entire partition | Distinguish work units |
| "Watch only the request queue, ignore the reply queue" | Manager reply lag can be the bottleneck | Two-way dashboard |
| "Adding workers always lowers lag" | Downstream DB/API may already be saturated | Resource metrics and committed rate |
| "Tag Prometheus with 1 million job IDs" | Extreme cardinality explosion | Put identifiers in logs/traces |
| "Counter reset = vanished messages" | Broker/exporter restarted | `rate` / restart timeline |
| "Lag timeout means worker died" | Slow reply/network/DB may still commit | Liveness + fencing + reconciliation |
| "DLQ means done" | Business operation still lacks an outcome | Repair/quarantine/replay audit |
| "Infinite queues handle bursts" | Memory, disk, and SLAs are finite | Admission control / backpressure |
| "`JobStatus COMPLETED` proves exactly-once external side effects" | External effects live outside local TX | Business idempotency / checksums |

## 36. Self-Check Questions

**Q1.** RabbitMQ Management API reports `messages_ready=900`, `messages_unacknowledged=100`. What is `messages`? Which metric does `queue.declare-ok.message_count` usually match?

**Answer:** `messages=1,000`; `queue.declare-ok.message_count` normally reflects **ready** (900), not total ready + unacked.

**Q2.** Request queue `ready` is 0, while `unacked=400`. Can you declare those 400 chunks processed?

**Answer:** No. Those deliveries were sent but not yet ACKed; they may still be processing, stuck on DB locks, freshly committed without ACK, or dropped mid-connection. Check worker progress and business outputs.

**Q3.** Producer sends 300 requests/s and consumers finish 220 requests/s. After 5 minutes, roughly how much does backlog grow with no drops or retries?

**Answer:** `(300 − 220) × 300 = 24,000 requests` under the constant-rate model.

**Q4.** Average ready queue is 1,000 chunks and consumers steadily dequeue 100 chunks/s. What average queue wait does Little's Law estimate?

**Answer:** `Lq/λ ≈ 1,000/100 = 10 seconds` under steady state and matching scope. Do not infer P99 or oldest age from this number.

**Q5.** A queue has just 1 ready message from 40 minutes ago. Why might a queue-depth alert miss this incident?

**Answer:** Depth is tiny, yet a 40-minute oldest age breaches the SLA. Monitor oldest age and poison-message/DLQ metrics.

**Q6.** Workers died and zero deliveries happened for 10 minutes. Why can the producer→delivery histogram look "empty"?

**Answer:** Histograms record samples when messages **are received**; with no new events there are no samples. Never read absence as 0 latency—watch ready/oldest pending age and monitoring health.

**Q7.** Raising RabbitMQ prefetch made `ready` drop and `unacked` rise. Does that prove workers process faster?

**Answer:** No. The broker simply delivered earlier and workers are holding more messages. Check committed items/s, processing duration, and memory.

**Q8.** Header `producedAtEpochMs` is stamped before `channel.send`. Does `now − producedAt` measure pure broker queue waiting time?

**Answer:** No. It includes pre-broker send time, publishing/transport, and queue wait. Name it properly as producer-to-delivery latency, and add dedicated instrumentation if pure broker residence is needed.

**Q9.** Lag measures `-20` seconds when a worker receives a request. Should you clamp negatives to 0?

**Answer:** No. That signals clock skew, malformed timestamps, or serializer bugs. Increment an invalid counter and investigate clocks rather than hiding it in histograms as "zero lag."

**Q10.** Are `rabbitmq_detailed_queue_messages_acked_total` and business committed count always equal?

**Answer:** No. One message can hold multiple items; ACKs can happen at different times than DB commits; redeliveries/duplicate ACKs and external effects cause counts to diverge.

**Q11.** Remote partitioning sends 12 messages for 12 partitions. Does that mean only 12 business records?

**Answer:** No. Each `StepExecutionRequest` represents a partition that may cover millions of records via `ExecutionContext`.

**Q12.** Workers finished chunks quickly, yet the reply queue backlog is growing. Should you scale workers or inspect the manager?

**Answer:** Inspect the manager's reply consumer, routing/correlation, CPU/GC, pending map, and ACK policy first. Adding workers can worsen the reply backlog.

**Q13.** A logical operation is retried after 2 minutes. If `attemptEnqueuedAt` resets per attempt, which metric must stay unchanged so the SLA is not masked?

**Answer:** Keep `logicalCreatedAt` immutable and measure logical end-to-end age/latency across retries; attempt queue wait reflects only the current attempt's wait.

**Q14.** Can `lastUpdated` in `BATCH_STEP_EXECUTION` serve as a 1-second heartbeat for individual messages?

**Answer:** No. It is lifecycle/commit batch metadata; per-second updates are not guaranteed and you should not write status/timestamps every second outside the framework.

**Q15.** Why shouldn't you add `jobExecutionId` as a label on every Prometheus timer?

**Answer:** Job executions accumulate continuously, causing high cardinality. Put IDs in logs/traces and use stable tags like flow/role/status on metrics.

**Q16.** Why shouldn't you average per-worker P95 values?

**Answer:** Percentiles do not add or average linearly like means. For histograms, aggregate buckets/counts across the scope and then apply `histogram_quantile`.

**Q17.** A broker restart causes queue message metrics to disappear or reset. Does that prove batch input finished processing?

**Answer:** No. Separate metric gaps/counter resets from business progress; check `JobRepository`, post-restart broker queue state, and business outputs.

**Q18.** An alert fires for oldest age over 10 minutes. Should the first automated action be republishing all aged requests?

**Answer:** No. First separate ready/unacked/reply, verify worker liveness, business commits, and idempotency. Premature republishing risks double writes.

## 37. Queue Depth and Message Lag Operations Checklist

- [ ] Dashboards clearly distinguish `ready`, `unacked`, and `total`.
- [ ] Request, reply, retry, and DLQ queues each have appropriate monitoring.
- [ ] Arrival, delivery, and ACK rates are measured separately from **committed business throughput**.
- [ ] Queue-age semantics are defined: produced→delivery, broker residence, in-flight, or logical end-to-end.
- [ ] `oldest pending age` is measured even when consumers stop receiving messages.
- [ ] P50/P95/P99 latencies require sufficient samples; no-samples never renders as 0.
- [ ] Producer/worker clocks are synchronized, with missing/negative timestamps tracked.
- [ ] Micrometer/Prometheus names and units are verified against live endpoints.
- [ ] Labels remain low-cardinality; execution IDs go to logs/traces.
- [ ] Prometheus scrapes fast enough, with missing-target / `up==0` alerts.
- [ ] Dashboards share a unified time axis across manager, workers, broker, and DB.
- [ ] Queue capacity, prefetch, and remote-chunk pending windows are bounded to workload capacity.
- [ ] Alerts exist for sustained ready growth, oldest age breaching SLA, and stalled workers.
- [ ] Runbooks distinguish dead workers, slow DBs, and manager reply lag.
- [ ] Retries/DLQs never artificially drop depth metrics and mask missing business work.
- [ ] Reconcile `JobRepository`, business output, and replay/idempotency after failures.
- [ ] Load test bursts, sustained overloads, worker/manager crashes, and broker restarts.
- [ ] Scale/tune based on committed throughput, tail latency, and resource headroom.

## 38. References and Verification Sources

- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): `spring.batch.job/step/item/chunk` timers list.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded steps, local/remote partitioning, remote chunking.
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): `ChunkRequest/ChunkResponse`, `StepExecutionRequest`, and manager/worker communication.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, execution status.
- [Spring Integration 6.2 — Metrics and Management](https://docs.spring.io/spring-integration/reference/6.2/metrics.html): `QueueChannel` gauges and Micrometer/Observation.
- [Spring Integration 6.2 — Message Channel Implementations](https://docs.spring.io/spring-integration/reference/6.2/channel/implementations.html): `QueueChannel`, `DirectChannel`, and queue semantics.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): HTTP API fields `messages_ready`, `messages_unacknowledged`, `messages`.
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): `/metrics/detailed` endpoint, queue-level metric families, and `rabbitmq_detailed_queue_head_message_timestamp`.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ready/unacked state, queue length, and backlog behavior.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): `basic.qos`/prefetch and unacknowledged deliveries.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK vs. publisher confirm, redelivery on consumer crash.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timer metrics, recording elapsed time, and histograms.
- [Micrometer — Meters](https://docs.micrometer.io/micrometer/reference/concepts/meters.html): `Counter`/`Gauge`/`Timer` and dimensions.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): quantile aggregation and `histogram_quantile`.
- [PostgreSQL — Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html): `COUNT`/`MIN`; handling empty sets in oldest-age queries.

> **Key takeaway:** **Queue depth tells you how much work is waiting or unacked; message lag tells you how late work is relative to an explicit time boundary.** Always read them alongside **arrivals, ACKs, consumer count, worker progress, business commits, retries, and reply correlation**. In distributed Spring Batch, backlogs are **operational signals**, never replacements for `JobRepository` or business reconciliation. Good observability catches **full queues**, **a single ancient message**, **dead workers leaving timers without samples**, **managers dropping replies**, and **cases where queues shrink while output is still missing**. Only then can you throttle producers, add worker capacity when downstream has headroom, and restart or fail over safely without losing or duplicating data.
