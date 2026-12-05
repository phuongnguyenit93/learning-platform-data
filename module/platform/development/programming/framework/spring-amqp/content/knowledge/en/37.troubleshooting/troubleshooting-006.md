# Unacked Continuously Growing Due to Slow Processing, Blocked Threads, or Missing ACKs

## 1. Understand the Incident Before Changing Configuration

In the **Troubleshooting** chapter of **SPRING_AMQP**, we have producers sending via `RabbitTemplate`, consumers receiving with `@RabbitListener`, exchanges–queues–bindings routing messages, and acks/retries/dead-lettering protecting processing. A common operational incident is seeing the **Unacked** column rise and assuming the queue "is broken."

For example, queue `orders.payments.q` has three consumers, the app is receiving messages, yet after 10 minutes:

```text
12:00   Ready=   20   Unacked=  30   Consumers=3
12:03   Ready=  300   Unacked= 150   Consumers=3
12:06   Ready= 1200   Unacked= 300   Consumers=3
12:09   Ready= 2800   Unacked= 300   Consumers=3
```

Here, **Unacked hits a nearly flat ceiling** while **Ready keeps climbing**. If each consumer has `prefetch=100`, an approximate cap of `3 x 100 = 300` unacknowledged deliveries explains why the broker stopped dispatching more messages. The root cause could be overly slow tasks, blocked consumers, or code failing to acknowledge.

Do not immediately purge the queue, restart all pods, or raise prefetch into the thousands. Such actions can destroy data, trigger redeliveries with duplicate side effects, or merely shift the backlog from the broker into JVM memory.

**Goal:** read metrics accurately, isolate what is holding deliveries, prove why acknowledgements are not advancing, fix safely, and verify full business pipeline recovery.

After this lesson, you will be able to:

1. Distinguish `Ready`, `Unacked`, `Total`, delivery rate, and ack rate.
2. Use RabbitMQ Management UI, `rabbitmqctl`, HTTP API, and Spring/Micrometer metrics to pinpoint problematic queues, channels, and consumers.
3. Separate three root-cause groups: **slow processing**, **blocked threads/deadlocks**, and **missing or incorrect acknowledgement**.
4. Understand `AcknowledgeMode.AUTO`, `MANUAL`, `NONE` and how they interact with prefetch, batching, transactions, and async listeners.
5. Distinguish transient processing, bounded retries, dead-lettering, and connection/channel recovery.
6. Write reproducible tests and recovery runbooks without losing messages.

## 2. How Does RabbitMQ Count Unacked?

RabbitMQ AMQP 0-9-1 tracks messages **delivered to a consumer** in acknowledgement-required mode that have **not yet received an ack/nack/reject settling that delivery** on the channel. Those messages cannot yet be handed to another consumer.

| Queue metric | Meaning | Interpretation |
|---|---|---|
| `messages_ready` | Messages waiting to be delivered | Can rise when there are no consumers or consumers hit credit limits |
| `messages_unacknowledged` | Messages delivered but not yet confirmed by consumers | May be actively executing, sitting in prefetch buffers, blocked, or missing acks |
| `messages` | `Ready + Unacked` at the queue snapshot | Total waiting/in-flight messages, not historical event totals |
| `consumers` | Consumers currently subscribed to the queue | Does not prove handlers are making progress |
| `deliver/get rate` | New deliveries sent to clients over a window | Must be compared against `ack rate` |
| `ack rate` | Rate at which the broker receives acknowledgements | Near 0 while Unacked is high is an investigation signal |
| `redeliver rate` | Messages redelivered | May come from connection loss, nack/requeue, or ack timeout |

A rough conceptual balance over a measurement window:

```text
Unacked(t + Δt) ≈ Unacked(t)
               + deliveries_requiring_ack
               - deliveries_settled
               ± changes from closed channels/connections, requeues
```

This is **not** a formula meant to replace broker metrics; values are sampled at different instants, with batch acks, requeues, and reconnects. Still, it explains why high delivery rates combined with low ack rates expand in-flight counts.

### 2.1. High Unacked Is Not Automatically a Bug

With 10 consumers, each processing 100 messages/second and prefetch 200, seeing hundreds of unacked messages continuously can be normal while ack rate remains high and business latency meets SLOs. Conversely, **Unacked=1 stuck for 40 minutes** on a queue holding a critical job is an incident despite the small number.

Evaluate based on **time spent unacked**, ack rate, job age, business side effects, and real load—not just one raw dashboard counter.

### 2.2. Unacked Differs from "Messages Currently Executing in Java Methods"

With large prefetch, a consumer receives many deliveries upfront while executing the handler for only one or a few. The rest sit in client/container buffers, **already counted as Unacked**. Thus `Unacked=250` does not mean the application is running 250 Java tasks concurrently.

```mermaid
flowchart LR
    P["Producer"] --> Q["Queue"]
    Q -->|"prefetch=4"| C["Consumer channel"]
    C --> M1["Delivery A: processing"]
    C --> M2["Delivery B: prefetch buffer"]
    C --> M3["Delivery C: prefetch buffer"]
    C --> M4["Delivery D: prefetch buffer"]
    M1 -. "only upon completion" .-> ACK["basicAck"]
```

## 3. How Does Prefetch Create a Ceiling?

`prefetchCount` caps the number of unacked deliveries RabbitMQ permits outstanding within the consumer/channel QoS scope. In standard setups, the ceiling on a queue can be estimated as:

```text
unacked_capacity ≈ active_consumers × prefetch_per_consumer
```

For example, `concurrency=4`, `prefetch=50`: Unacked plateaus near `4 × 50 = 200` when all consumers fill their buffers. This is an **operational estimate**, not a rigid invariant: shared channels, global QoS, quorum queues, runtime prefetch changes mid-delivery, multiple queues/containers, and recovery can alter observations.

| Symptom | Likely interpretation |
|---|---|
| Unacked rises then plateaus near `consumers × prefetch` | Consumers exhausted credit; processing/acking is slow or blocked |
| Low Unacked, very high Ready, Consumers=0 | No consumers or listeners not subscribed |
| High Unacked, Ready=0, high ack rate | May simply be healthy pipeline/prefetch utilization |
| High Unacked, ack rate near 0, handler duration climbing | Tasks stuck, overly slow, or missing acks |
| Unacked drops suddenly, Ready/redeliver spike | Channel/connection closed; broker requeued unacked deliveries |
| Unacked grows with no plateau | Check rising consumers, huge/unlimited prefetch, QoS, or wrong queue scope |

**Note:** `prefetch=0` in AMQP 0-9-1 means **unlimited QoS**, not "zero prefetch." Depending on queue type, the broker may still enforce internal limits. When in doubt, inspect the **actual prefetch reported by the broker per consumer**, not just the YAML property.

### 3.1. Do Not "Fix" It by Raising Prefetch Immediately

If each job takes 30 seconds and one handler processes sequentially, raising prefetch from 20 to 500 **does not make jobs finish faster**. It simply shifts more messages from `Ready` to `Unacked`, pressures JVM heap with buffered payloads, and skews dispatch toward slower consumers.

Lowering prefetch to 1–10 suits **heavy, large, or uneven-duration jobs**; for tiny messages and fast handlers, overly low prefetch can hurt throughput. Always measure before and after changing it.

## 4. Evidence-Based Diagnostic Order

When Unacked climbs, combine **time-aligned signals** to isolate the broker, Spring AMQP, and dependencies:

```mermaid
flowchart TD
    A["Unacked rising / staying high"] --> B{"Is ack rate progressing?"}
    B -->|"Yes"| C["Compare processing time, throughput, backlog age"]
    C --> D{"Ingress rate > completion rate?"}
    D -->|"Yes"| E["Capacity/backpressure; not missing acks by default"]
    D -->|"No"| F["Check prefetch, consumer count, bursts"]
    B -->|"Near 0"| G{"Are handlers active?"}
    G -->|"Running but slow"| H["DB/API/storage timeouts, CPU, GC, locks"]
    G -->|"Blocked/waiting"| I["Thread dumps, deadlocks, executor starvation"]
    G -->|"Finished yet unsettled"| J["Ack mode, manual basicAck, wrong channel, batch/transaction"]
    J --> K["Check error handling, nack/requeue, ack timeout"]
    H --> L["Test controlled fix + verify business result"]
    I --> L
    K --> L
    E --> L
```

**Never conclude root cause from a single snapshot.** Collect at least several consecutive samples (e.g., every 30 seconds over 3–5 minutes) and line them up alongside CPU, heap/GC, thread pools, DB pools, and listener logs. Intervals are illustrative; very short jobs or urgent incidents require faster sampling.

## 5. Observing via RabbitMQ Management UI, CLI, and HTTP API

### 5.1. In the Management UI

On the target queue page, inspect:

1. `Ready / Unacked / Total` and trends over the same time window.
2. Publish, deliver/get, ack, and redeliver rates.
3. Consumer count, consumer tags, connection/channel status, and prefetch.
4. Queue type (classic/quorum), redeliveries, DLQ, and memory/disk alarms if present.
5. Which **channels**, nodes, and connections hold the unacked messages.

If a queue has thousands of unacked messages, **do not use "Get messages" on a production queue to peek**: that acts as a real consumer operation and can consume or alter message states, especially if requeue options are misselected. Never purge/delete queues to "reset numbers."

### 5.2. `rabbitmqctl` Commands for Investigation

Run these **on a RabbitMQ node** or authorized CLI environment; they are **read-only** and do not modify messages:

```bash
# Overview of queues in vhost "/":
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Inspect unacked counts by channel/connection:
rabbitmqctl list_channels \
  connection number user consumer_count messages_unacknowledged prefetch_count

# Inspect consumer tags and prefetch per subscription:
rabbitmqctl list_consumers -p /
```

For vhosts other than `/`, substitute the exact vhost after `-p` and check permissions. Supported CLI fields vary by RabbitMQ version; verify with `rabbitmqctl help list_queues`, `help list_channels`, or version documentation.

Simulated output for reasoning:

```text
Queue                Ready   Unacked  Consumers
orders.payments.q     1600       300          3

Channel              Unacked  Prefetch
worker-a/channel-1       100       100
worker-b/channel-1       100       100
worker-c/channel-1       100       100
```

This shows each channel has consumed its full credit. It **does not reveal** whether execution is stuck in SQL, waiting on an external API, or skipping `basicAck`; continue to application logs and threads.

### 5.3. HTTP API and Prometheus

The Management HTTP API exposes `GET /api/queues/{vhost}/{qname}`, where vhost `/` must typically be URL-encoded as `%2F`. Useful fields include `messages_ready`, `messages_unacknowledged`, `consumers`, `message_stats.deliver_get_details.rate`, and `message_stats.ack_details.rate` (when rate stats are enabled/returned in your version/config).

The RabbitMQ Prometheus plugin exposes queue metrics such as `rabbitmq_detailed_queue_messages_unacked` in the detailed queue metric family when enabled. Some environments expose only aggregate metrics by default; if detailed metrics are missing, enable the right family/endpoint while weighing cardinality and scrape cost.

When dashboards show high Unacked, **plot side by side**:

- Ready, Unacked, ack rate, delivery rate, redelivery rate;
- Active consumers, prefetch, channel closes, and connection resets;
- `@RabbitListener` processing latency p50/p95/p99;
- Thread pool usage, DB connection pool, CPU, heap, and GC pauses;
- Message age, retry/DLQ rate, and **business completion rate**.

## 6. Root Cause A: Business Processing Is Too Slow

A synchronous listener performing heavy work:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentConsumer {
    private final PaymentService service;

    public PaymentConsumer(PaymentService service) {
        this.service = service;
    }

    @RabbitListener(id = "paymentConsumer", queues = "orders.payments.q")
    public void onMessage(String message) {
        // AUTO ack: acks only when the method returns normally.
        service.applyOnce(message);
    }
}

interface PaymentService {
    void applyOnce(String message);
}
```

If `service.applyOnce` takes 15 seconds due to an HTTP call without a timeout, Unacked holds credit the entire time. Even when business logic is right, an arrival rate exceeding completion rate builds backlog.

### 6.1. Analyzing from the Numbers

Suppose each worker processes sequentially at 10 seconds per job on average:

```text
1 worker ≈ 0.1 job/sec
5 workers ≈ 0.5 job/sec (ideal, assuming no resource contention)
Producer sends 3 jobs/sec -> backlog grows ≈ 2.5 jobs/sec
```

Scaling from 5 to 20 workers while the DB pool has only 8 connections will not scale throughput linearly. Workers pile up waiting for connections, pushing Unacked higher; some jobs wait long enough to hit the consumer acknowledgement timeout.

### 6.2. Measure Each Handler Step Precisely

Instead of measuring only total method duration:

| Stage | What to measure | Clues |
|---|---|---|
| Deserialize/validate | Payload size, parse time, schema errors | High CPU or poison messages |
| Connection pool wait | Hikari active/idle/pending/timeouts | DB pool exhausted, transactions holding connections |
| SQL transaction | Slow queries, lock waits, commit time | Lock contention, deadlocks, missing indexes |
| External HTTP/gRPC | Latency, timeouts, retries, status codes | Slow dependency, missing deadlines |
| Object storage | Throughput, upload latency, throttling | Oversized payloads or low bandwidth |
| Ack/settlement | Ack rate and channel errors | Method finished yet ack fails to send |

Fix the actual bottleneck: tune queries/indexes, enforce HTTP timeouts, reduce synchronous fanout, split long jobs, add bulkheads/circuit breakers, and match concurrency to DB pools. **Never** raise `prefetch` just to mask insufficient service capacity.

## 7. Root Cause B: Threads Are BLOCKED, WAITING, or Deadlocked

A consumer can receive messages and hold them unacked while handlers make zero progress because of:

- Waiting on `synchronized` monitors, `ReentrantLock`, or DB transaction/row locks;
- Blocking on `CompletableFuture.join()` or `Future.get()` without timeouts;
- Thread pool starvation: handlers submit subtasks onto the same saturated executor and wait for completion;
- Waiting indefinitely on request–reply or external HTTP calls;
- Long GC pauses, CPU throttling, memory pressure, or blocking native I/O;
- Deadlocks when two transactions acquire locks in opposite orders.

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant L as Listener thread
    participant E as Executor 2 threads
    participant D as Database
    R->>L: Deliver M1
    L->>E: Submit subtask
    Note over E: All workers busy<br/>or waiting on the same pool
    L->>L: future.get() waits forever
    Note over R,L: M1 stays Unacked, no ACK
    R-->>L: Stops delivering once prefetch full
```

**Diagram caveat:** This sequence illustrates a blocked waiting thread; actual starvation behavior depends on executor, queue, and worker counts.

### 7.1. Finding It via Thread Dumps and Metrics

In staging or pods where JVM diagnostics are authorized:

```bash
# List Java processes to find the exact PID inside the container:
jcmd -l

# Capture a thread dump for that Java PID (replace <JAVA_PID>):
jcmd <JAVA_PID> Thread.print -l
```

Production containers often lack `jcmd`/JDK tools. Use authorized operational thread dump/JFR/Actuator endpoints or compatible debug images. Never install debug tools into production pods without approval.

In the dump, locate listener threads by executor name and stack trace:

| Thread state/stack | Indication | Next step |
|---|---|---|
| `BLOCKED` on app lock | Contention or deadlock | Inspect lock owner, lock ordering, critical section length |
| `WAITING` at `CompletableFuture.get()/join()` | Untimed wait or executor starvation | Inspect thread pool, completion callbacks, timeouts |
| `WAITING/TIMED_WAITING` on pool/HTTP | I/O or connection pool dependency | Correlate pool saturation, request latency, deadlines |
| Continuously `RUNNABLE` with high CPU | Infinite loop, serialization, heavy algorithm | CPU profile/JFR, payload size |
| Missing workers or stopped container | Listener lifecycle/connection | Check consumer tags, `RabbitListenerEndpointRegistry`, recovery |

A thread in `WAITING` **is not always a bug**: idle threads legitimately wait. Correlate the stack trace with unacked counts held by that consumer and **lack of completions over time**. Take multiple thread dumps spaced apart to verify whether stacks advance instead of judging from one snapshot.

### 7.2. Anti-Pattern Causing Starvation

```java
// AVOID: waiting on a subtask on an executor that may already be exhausted.
public void process(String message) {
    CompletableFuture<Void> future =
            CompletableFuture.runAsync(() -> saveToDatabase(message),
                    boundedExecutor);
    future.join(); // Can hang if boundedExecutor is saturated.
}
```

If handlers must wait, provide sufficient executor capacity, timeouts/budgets, and rejection/backpressure policies. If designing true async processing, use framework-supported async listener APIs and tie acknowledgement to **future completion**, not task submission.

## 8. Root Cause C: Missing ACK or Wrong Acknowledgement Mode

Spring AMQP has three common `AcknowledgeMode` values. Do not confuse Spring's `AUTO` with RabbitMQ's automatic acknowledgement.

| Spring mode | Does broker expect ack? | Who acks? | Consequence if misused |
|---|---|---|---|
| `AUTO` (**default**) | Yes | Container after listener returns normally; errors follow exception/requeue policy | Slow/stuck handlers hold Unacked; no manual `basicAck` needed |
| `MANUAL` | Yes | App must call `basicAck`, `basicNack`, or `basicReject` on the receiving channel | Forgetting to settle pins Unacked until channel closes or times out |
| `NONE` | No, broker treats delivery as settled | No ack from listener | Unacked is generally not tracked for these deliveries; crash risks data loss |

**Never "fix Unacked" by switching to `NONE`** for critical workloads. Clearing Unacked from the broker merely converts the problem into **lost work when consumers crash**.

### 8.1. Spring Boot Configuration and Related Properties

Example `application.yml` for Spring Boot's default `SimpleRabbitListenerContainerFactory` with `spring-rabbit`:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 3
        max-concurrency: 3
        prefetch: 10
        default-requeue-rejected: false
```

With this setup, three consumers hold roughly 30 in-flight deliveries under normal load. `default-requeue-rejected=false` does not magically cure errors: you need a proper DLX/DLQ or recoverer to avoid losing failed messages. A listener specifying a custom `containerFactory` **may not inherit** all `spring.rabbitmq.listener.simple.*` properties; inspect the actual factory bean and broker-reported consumer prefetch.

### 8.2. Safest Pattern for Synchronous Processing: Let Container `AUTO` Ack

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceWorker {
    private final InvoiceApplicationService service;

    public InvoiceWorker(InvoiceApplicationService service) {
        this.service = service;
    }

    @RabbitListener(queues = "invoices.jobs.q")
    public void onMessage(String raw) {
        try {
            service.processOnce(raw); // Transaction/idempotency inside service.
            // Normal return: container AUTO acks.
        } catch (BadInvoicePayloadException invalid) {
            // With DLX, reject(no requeue) routes to DLQ.
            throw new AmqpRejectAndDontRequeueException("BAD_INVOICE_PAYLOAD");
        }
        // Never catch Throwable and return normally: that ACKs failed messages.
    }
}

interface InvoiceApplicationService {
    void processOnce(String raw);
}

class BadInvoicePayloadException extends RuntimeException {}
```

If `service.processOnce` throws transient errors, the container applies configured retries/recoverers/error handlers; do not assume every error goes to DLQ or retries within budget without verifying config. For DB transactions, ensure commits finish **before the listener returns**, because broker ACKs do not commit atomically with the database.

### 8.3. `MANUAL` Acknowledgement Pattern with Correct Delivery Tag

When manual ack is necessary, `Channel` and `deliveryTag` are injected into the listener:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.stereotype.Component;

@Component
public class ManualInvoiceWorker {
    private final InvoiceApplicationService service;

    public ManualInvoiceWorker(InvoiceApplicationService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "manualInvoiceWorker",
            queues = "invoices.manual.q",
            ackMode = "MANUAL")
    public void onMessage(String raw, Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {
        try {
            service.processOnce(raw); // Return only after commit.
            channel.basicAck(tag, false); // ACK only the current delivery.
        } catch (BadInvoicePayloadException permanent) {
            channel.basicReject(tag, false); // To DLQ if DLX is configured.
        } catch (TemporaryInvoiceException transientFailure) {
            // Minimal pattern: reject to DLQ/quarantine, NO hot requeue.
            // Delayed retries belong in a separate bounded pipeline.
            channel.basicNack(tag, false, false);
        }
    }
}

class TemporaryInvoiceException extends RuntimeException {}
```

This is an **alternative** to the `AUTO` listener and uses its own queue in the example; do not run both competing on one queue while studying. In production, verify the queue has a DLX, bounded retries, tracing/metrics, and avoid logging raw exceptions containing payloads or PII.

Critical rules for `MANUAL`:

- Every delivery must be settled **exactly once**: ack, nack, or reject appropriately.
- Send the ack on the **exact `Channel` that received the delivery tag**. Delivery tags are channel-scoped.
- `basicAck(tag, false)` acks one delivery; `multiple=true` can ack **all earlier outstanding delivery tags** on that channel—dangerous with concurrent processing.
- Never ack twice or ack an unknown tag: RabbitMQ can close the channel with `PRECONDITION_FAILED - unknown delivery tag`.
- If `basicAck` throws `IOException`, do not assume the broker never received the ack. Rely on idempotency because redelivery may occur.
- If the method throws **before entering try/catch**, or code merely logs and returns without acking, the delivery stays unacked. Audit converters/error handlers and every control-flow branch.

### 8.4. Classic Leak Pattern: Early Return

```java
@RabbitListener(queues = "invoices.manual.q", ackMode = "MANUAL")
public void bad(String raw, Channel channel,
        @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

    if (raw.isBlank()) {
        return; // BUG: No ACK/NACK/REJECT.
    }

    service.processOnce(raw);
    channel.basicAck(tag, false);
}
```

When many messages hit `raw.isBlank()`, Unacked climbs to the prefetch ceiling and Ready backs up behind it. This is a true **missing ack** leak, distinct from a slow handler.

## 9. Spring AMQP Traps: Async, Batching, and Transactions

### 9.1. Listener Spawns Async Task and Returns Too Early

```java
@RabbitListener(queues = "invoices.jobs.q")
public void brokenAsync(String raw) {
    executor.submit(() -> service.processOnce(raw));
    // AUTO acks as soon as this method returns, WITHOUT waiting for the subtask.
}
```

This **does not cause high Unacked**—it causes the opposite defect: messages are **acked prematurely**, before business work finishes. Never "cure" high Unacked by offloading work like this, or you risk losing data if the executor/process dies after ack.

Spring AMQP supports `@RabbitListener` methods returning `CompletableFuture<?>`/`Mono<?>` with async acknowledgement semantics. In versions supporting this, the container must use `AcknowledgeMode.MANUAL` (Spring AMQP may adjust this automatically when detecting async return types), and settlement must bind to **future completion**, including exceptional completion. Consult docs for your exact version; never assume any future-returning method behaves identically.

### 9.2. Batching and Intentional Delayed ACKs

Spring AMQP `SimpleMessageListenerContainer` has `batchSize` and `consumerBatchEnabled`; `DirectMessageListenerContainer` has `messagesPerAck` and `ackTimeout`. In some configurations, containers **defer sending acks** to process batches or cut network overhead.

Therefore, seeing ack rates arrive in **bursts** does not automatically mean missing acks. Check:

1. Listener container type: SMLC vs DMLC.
2. Effective `batchSize` / `messagesPerAck` / `ackTimeout` / `receiveTimeout`.
3. `channelTransacted` transactions and `tx.commit` timing.
4. Prefetch, which may automatically increase if batch size or messages-per-ack exceeds prefetch.

Do not rewrite manual ack code if the real behavior comes from configured batching. Evaluate latency budgets and crash impact between ack intervals.

### 9.3. Database Commit and Broker Ack Are Not Atomic by Default

A handler may commit to the DB and time out before acking; RabbitMQ redelivers and the message executes again. Even if Unacked drops after reconnect, that **is not proof of exact business correctness**. You need durable `eventId`/`operationId` values, unique constraints, and idempotent logic.

## 10. Delivery Acknowledgement Timeout Across RabbitMQ Versions

RabbitMQ enforces a **consumer delivery acknowledgement timeout** to prevent deliveries from being held indefinitely. Never assume identical behavior across all versions:

| Broker | Things to note |
|---|---|
| RabbitMQ **3.13 / 4.0 / 4.1** | Configured delivery ack timeout can close the channel with `PRECONDITION_FAILED` when overdue; unacked deliveries on that channel may be requeued |
| RabbitMQ **4.3+** | Current docs state delivery acknowledgement timeouts **only support quorum queues**; on AMQP 0-9-1 the broker may cancel the consumer if the client supports consumer-cancel notifications, otherwise it closes the channel |
| All versions | Inspect queue type, `consumer_timeout` policy, broker logs, and exact version before concluding root cause |

The commonly documented default is **30 minutes**, though you should verify your cluster's live configuration. In RabbitMQ 4.3+ with quorum queues, individual queues or consumers may have dedicated timeouts where supported. Never raise timeouts endlessly to mask hung handlers: holding unacked messages for too long harms recovery and storage.

Example clue in broker logs:

```text
PRECONDITION_FAILED - delivery acknowledgement on channel ... timed out
```

When seeing `PRECONDITION_FAILED`, distinguish **delivery acknowledgement timeout** from **unknown delivery tag** caused by double-acking or acking on the wrong channel; both are channel exceptions yet have different causes and fixes.

### 10.1. When Should You Raise the Timeout?

Only consider it when a **legitimate** job has a measured worst-case runtime exceeding the timeout, alongside heartbeat/progress monitoring, memory budgets, concurrency limits, and retry policies. For multi-hour jobs, prefer **splitting work into smaller steps with durable checkpoints** instead of holding one unacked delivery for hours.

## 11. Safe Recovery: Handling Each Root-Cause Group

| Root-cause group | Priority action | Strictly avoid |
|---|---|---|
| Handler too slow | Add DB/HTTP timeouts; optimize queries; trim payloads; tune pools and concurrency with measurements | Unlimited prefetch increases |
| Thread deadlock/starvation | Thread dumps, identify lock/executor, fix wait cycles or worker starvation | Blindly restarting without preserving evidence |
| MANUAL missing ack on a branch | Settle every code path; verify tag/channel; add integration tests | Switching to `NONE` to make Unacked vanish |
| Wrong channel / double ack | Bind ack to the delivery's `Channel`; ack only once | Sending `basicAck` on a new channel with an old tag |
| Batch/transaction delaying acks | Inspect `batchSize`/`messagesPerAck`/`tx.commit`; tune to latency SLO | Disabling batching without assessing throughput impact |
| Dependency temporarily unavailable | Bounded retries, backoff + jitter, DLQ/outbox | Tight `basicNack(requeue=true)` hot loops |
| Consumer shutting down | Graceful drain, deadlines, idempotency, redelivery handling | Mass-killing pods mid-DB-commit/ack |
| Broker consumer timeout | Check version/queue type, catch hung handlers; size timeout for valid jobs | Raising timeout as a "fix" for deadlocks |

### 11.1. Should You Restart Consumers/Pods to "Free Up Unacked"?

When a channel/connection closes, RabbitMQ normally **requeues unacknowledged deliveries** (AMQP 0-9-1 manual acknowledgement), moving them from Unacked back to Ready for redelivery to other workers. This does not fix the underlying defect; if new workers stall on the same DB lock, Unacked climbs right back.

If a restart is truly needed due to a deadlocked process:

1. Capture metric snapshots, consumer tags, thread dumps, and safe logs.
2. Stop accepting new work and perform a graceful stop within a measured timeout.
3. Verify DB/outbox/idempotency can tolerate redelivery of in-flight messages.
4. Perform a **controlled** rolling restart—avoid restarting all replicas simultaneously.
5. Monitor ack rate, business completion, redelivery/DLQ, and backlog after restart.

Never kill production connections merely to make Unacked graphs look cleaner. A delivery that already committed to the DB without acking will be redelivered and cause duplicate side effects if idempotency is missing.

### 11.2. Should You Purge or Delete the Queue?

**No.** Purge only affects **Ready** messages and does nothing to fix **Unacked** deliveries on stuck consumers. Deleting a queue destroys data and breaks topology contracts; it also never fixes an application deadlock.

Use purge/delete only in isolated tests with explicit approval and owned test data—never as a recovery command for Unacked on business queues.

## 12. Example Listener Instrumentation to Locate Stalls

Logs must never dump payloads, tokens, or personal data. Use validated random `eventId`s, stage markers, error codes, and durations:

```java
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class TimedPaymentListener {
    private static final Logger log =
            LoggerFactory.getLogger(TimedPaymentListener.class);
    private final TimedPaymentService service;

    public TimedPaymentListener(TimedPaymentService service) {
        this.service = service;
    }

    @RabbitListener(id = "timedPayments", queues = "payments.timed.q")
    public void onMessage(String encoded) {
        long start = System.nanoTime();
        String ref = "internal-correlation"; // Safe generated/mapped ID.
        log.info("event=amqp_handle_start ref={}", ref);
        try {
            service.processOnce(encoded);
            log.info("event=amqp_handle_complete ref={} duration_ms={}",
                    ref, TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start));
        } catch (RuntimeException ex) {
            log.warn("event=amqp_handle_failed ref={} error_code={} duration_ms={}",
                    ref, "PROCESSING_FAILED",
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - start));
            throw ex; // Let container handle retry/DLQ.
        }
    }
}

interface TimedPaymentService {
    void processOnce(String encoded);
}
```

This snippet demonstrates latency logging on a listener; it does not implement real correlation ID generation. In production apps, **never blindly log `message.getMessageId()` from untrusted senders** without validation—IDs can carry PII or tokens. Instrument DB, HTTP, and external storage timings in downstream components, and use histograms instead of putting IDs into high-cardinality metric tags.

### 12.1. Combining Logs with RabbitMQ Signals

| Evidence | If slow processing | If blocked thread | If missing MANUAL ack |
|---|---|---|---|
| Start/complete logs | Complete appears long after start | Start appears, complete never arrives | Complete appears promptly |
| Thread dump | Making progress across CPU/DB/HTTP | Same lock/future stack repeated across dumps | Listener thread may already be idle |
| Ack rate | Low, advancing alongside completions | Near 0, stalled | Near 0 despite business work finishing |
| DB state | Slow commits | No commits or holding locks | Already committed |
| Unacked trend | Approaches prefetch then Ready climbs | Approaches prefetch and stays frozen | Approaches prefetch even with fast handlers |

If handlers keep completing yet Unacked never drops, inspect `MANUAL`, ack exceptions, wrong channels/tags, and transaction/ack batching before adding workers.

## 13. Reproduce with Integration Tests Instead of Guessing

Spin up an isolated RabbitMQ via Testcontainers in tests; **never** intentionally wedge production workers. Write tests proving all three distinct scenarios:

### 13.1. Slow Listener + `prefetch=1`

1. Create a dedicated test queue with one `AUTO` listener, `concurrency=1`, `prefetch=1`.
2. Have the handler receive the first message and block on a `CountDownLatch` (with a test timeout).
3. Publish two messages with distinct `eventId`s.
4. While the first handler is held, the broker typically reports `Unacked≈1, Ready≈1`.
5. Release the latch so the handler finishes; verify both events complete and `Unacked` returns to 0.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SlowListenerFixture {
    final CountDownLatch started = new CountDownLatch(1);
    final CountDownLatch release = new CountDownLatch(1);

    @RabbitListener(
            id = "slowListenerFixture",
            queues = "it.unacked.fixture.q",
            concurrency = "1")
    public void onMessage(String body) throws InterruptedException {
        started.countDown();
        boolean wasReleased = release.await(10, TimeUnit.SECONDS);
        if (!wasReleased) {
            throw new IllegalStateException("TEST_WAIT_TIMEOUT");
        }
        // Normal return -> AUTO ack.
    }
}
```

In your test context, configure `prefetch=1` on a dedicated factory and ensure the queue exists before listener startup. Always release latches in `try/finally` even if assertions fail, stop the listener, and clean up test resources. `AmqpAdmin.getQueueProperties()` generally reports only **ready** counts, not Unacked; query Unacked via RabbitMQ Management/HTTP API or `rabbitmqctl` when exact Unacked assertions are needed.

### 13.2. `MANUAL` Listener Forgetting to Ack

On a dedicated test queue, create a MANUAL listener with an early `return` branch skipping `basicAck`/`basicNack`, and publish more messages than prefetch. Verify:

- `Unacked` hits the in-flight ceiling;
- `Ready` remains backed up;
- Ack rate stays near 0;
- After fixing the listener to settle **every branch** and restarting in the test, messages process safely.

### 13.3. Thread Starvation

In test/staging, use a small executor whose subtasks wait on the same executor; capture a thread dump and verify zero business completions. After fixing the executor/deadline design, the same batch must complete within a bounded timeout. Never introduce infinite deadlocks in shared CI suites—every latch/future needs timeouts and cleanup.

### 13.4. Reliable Assertions

| Wrong | Right |
|---|---|
| `Thread.sleep(1000)` then assert | Use Awaitility with deadlines for expected states/metrics |
| Assert only `listener invoked` | Assert DB commits and ack rate/Unacked after completion |
| Test on a shared queue | Dedicated queue/exchange/vhost and unique eventIds |
| Assert only that Unacked dropped after restart | Assert zero duplicate business side effects and proper retry/DLQ |
| Purge queues to clean up tests | Stop listeners and delete only test-created resources |

## 14. Runbook for Live Incidents

| Step | Safe action | What to record |
|---|---|---|
| **1. Confirm queue** | Select right vhost/queue and time window; compare `Ready/Unacked/Total` | Is Unacked climbing or fluctuating? Is Ready rising? |
| **2. Measure rates** | Compare deliver, ack, redeliver, oldest age | Is ack still progressing or near 0? |
| **3. Inspect consumers** | `list_consumers`, count, prefetch, channel unacked | Which consumers hold deliveries, and at what credit? |
| **4. Inspect app** | Handler duration, start/complete logs, thread dumps, DB/HTTP pools | Slow, blocked, or already finished? |
| **5. Inspect acks** | AUTO/MANUAL/NONE, acks on right channel, batch/tx | Missing ack, double ack, or delayed ack? |
| **6. Check broker logs** | `PRECONDITION_FAILED`, ack timeouts, connection/channel closes | Are reconnect/redelivery loops occurring? |
| **7. Pick minimal fix** | Fix timeout/lock, retry budget, ack path, or prefetch | Zero data deletion, documented rollback plan |
| **8. Verify** | Canary/idempotency, ack rate, Unacked trend, backlog drain, DLQ | Business completions recovered within SLO |

### 14.1. Sample Diagnostic Timeline

```text
09:00  Publish 100 msg/s, Ack 95 msg/s, Unacked ticks up slightly
09:05  DB pool pending rises, Ack drops to 20 msg/s
09:07  Unacked hits ~300 (3 consumers x prefetch 100)
09:08  Ready begins climbing fast, redelivery stays low
09:10  Thread dump: listeners waiting for JDBC connections
09:12  Found transaction holding connections too long
09:20  Optimized transaction / capped concurrency
09:25  Ack 130 msg/s > Publish 100 msg/s, Ready starts dropping
09:30  Business latency and outbox/DLQ reconciled
```

These are **illustrative numbers**, not live measurements. Evidence here points to **slow processing from DB pool exhaustion**, not forgotten `basicAck`.

### 14.2. What Does "Recovered" Mean?

Not merely `Unacked=0`—sometimes Unacked drops to 0 because consumers died and nobody is processing anymore. Recovery requires:

1. Expected active consumers match topology.
2. Ack rate and business processing throughput meet SLOs; Ready/backlog age is falling.
3. Unacked remains steady relative to prefetch and job latency, with no jobs stuck past thresholds.
4. No recurring `unknown delivery tag`, ack timeouts, or channel closures.
5. Redelivered messages produce zero duplicate side effects; DLQ and pending outbox are reconciled.
6. Business state (DB/artifacts/downstream events) accurately reflects test `eventId`s.

## 15. Common Pitfalls

| Pitfall | Consequence | Right practice |
|---|---|---|
| Treating any `Unacked > 0` as a bug | False alarms on busy yet healthy pipelines | Measure ack rate and processing age |
| Watching Ready while ignoring Unacked | Misses consumers holding pinned deliveries | Track ready/unacked/consumers/prefetch together |
| Raising prefetch when Unacked is high | Buffers more messages in JVM, risks OOM | Find the bottleneck and measure throughput |
| Switching `AUTO` to `NONE` to clear Unacked | Broker settles early, losing jobs on crash | Keep acks tied to durable completion |
| Using `MANUAL` with an early unacked return | Unacked hits prefetch and queue stalls | Settle exactly once on every branch |
| Calling `basicAck(tag,true)` during concurrent work | Accidentally acks unfinished messages | `multiple=false` and strict channel ownership |
| Acking on a different channel | `PRECONDITION_FAILED - unknown delivery tag` | Ack on the exact receiving channel |
| Checking only container `isRunning()` | Consumers can still be wedged | Inspect active consumers, logs, business metrics |
| Immediately restarting entire cluster on thread stalls | Redeliveries/duplicates; destroys evidence | Take thread dumps and perform controlled restarts |
| Purging queue to clear Unacked | Destroys Ready messages, doesn't fix listeners | Never purge production to "cure" Unacked |
| Immediately nack-requeueing every exception | Poison message hot loops | Bounded retries/backoff, DLQ |
| Ignoring retry/transaction batching | Bursty acks misread as missing acks | Check `batchSize`/`messagesPerAck`/tx |
| Raising consumer timeout infinitely | Masks locks/deadlocks, retains messages too long | Optimize jobs, checkpoint, size timeout by data |
| Declaring "Recovered" when connections turn green | Business stays slow / DLQ climbs | Reconcile end-to-end |

## 16. Operational Checklist

Before closing an incident or promoting a fix to production:

1. Confirmed exact `vhost`, queue type, consumer count, and live prefetch?
2. Captured trends for `Ready`, `Unacked`, deliver/ack/redeliver rates, and message age?
3. Compared Unacked against prefetch × consumers to see if it plateaued or kept climbing?
4. Have latency histograms from listener start through business commit?
5. Checked DB pools, slow SQL/locks, HTTP deadlines, executor queues, and heap/GC?
6. Captured thread dumps while consumers were stuck and correlated them with queues/channels?
7. Verified `AUTO/MANUAL/NONE` settings per container factory?
8. If `MANUAL`, verified every branch acks/nacks/rejects **right tag / right channel / exactly once**?
9. Checked for async listeners/futures or batching/transactions delaying acks?
10. Checked broker logs for consumer ack timeouts / unknown delivery tags per **broker version**?
11. Confirmed retry budgets, DLX/DLQ, and idempotency survive post-reconnect redelivery?
12. Avoided production purges/deletes and avoided `NONE` workarounds just to make metrics pretty?
13. Added staging repro, fix, and regression tests for the discovered root cause?
14. Defined business recovery criteria: completion SLO, backlog age, outbox/DLQ, and verified data?

## 17. Questions and Exercises

1. A queue has `Ready=1200`, `Unacked=300`, three consumers with `prefetch=100`. What is the most logical thing to inspect next, and why can't you conclude missing acks yet?
2. A queue has `Ready=0`, `Unacked=100`, and a steady ack rate of 100/s. Is this definitely an incident?
3. Contrast Spring AMQP `AcknowledgeMode.AUTO` and `NONE`. Which mode means the broker requires no client ack?
4. Why is `prefetch=0` dangerous when handlers are slow?
5. Write a `MANUAL` listener handling all three outcomes: success, permanent payload error, and transient error; describe the DLQ path.
6. Why can `Channel.basicAck(tag,true)` accidentally ack other deliveries during concurrent execution?
7. A listener logged `completed` and committed to the DB, yet Unacked didn't drop. What do you inspect before adding consumers?
8. A handler calls `CompletableFuture.runAsync(...)` and returns immediately under `AUTO`. Why might Unacked drop while data is still lost?
9. Thread dumps show multiple listeners stuck in `CompletableFuture.join()` with ack rate at 0. Design an investigation plan for deadlocks/executor starvation.
10. RabbitMQ logs `PRECONDITION_FAILED` after 30 minutes. How do you distinguish a delivery acknowledgement timeout from an unknown delivery tag, and what changes in RabbitMQ 4.3+?
11. After killing a consumer, Unacked drops from 300 to 0 and Ready rises by 300. Is this a successful recovery? What else must you verify?
12. Design an integration test with `prefetch=1`, one message held on a latch and one pending; state expected Ready/Unacked before and after release.
13. Even when retries and DLQs work properly, why is database-side idempotency still required?
14. Design a dashboard capable of distinguishing three failure modes: slow handlers, blocked threads, and missing manual acks.

## 18. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basicAck/basicNack/basicReject`, delivery tags, prefetch, and automatic requeue on channel close.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): acknowledgement modes, consumer capacity, and version-specific delivery acknowledgement timeouts.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): `messages_ready`, `messages_unacknowledged`, deliver/ack stats, and HTTP API.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_queues`, `list_channels`, and `list_consumers`.
- [RabbitMQ — Prometheus Plugin](https://www.rabbitmq.com/docs/prometheus): queue-level metrics for ready/unacked/acked/redelivered.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode`, `prefetchCount`, batching, transactions, and shutdown.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch and `@RabbitListener` behavior.
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): `CompletableFuture`/`Mono` and manual acknowledgement upon async completion.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): listener error paths, conversion, and nack/requeue.

**Remember:** `Unacked` measures **deliveries handed out without broker settlement**, not the number of jobs "actively executing in parallel." When it climbs, check **ack rate, prefetch/consumers, handler latency, and thread state** before deciding whether to fix a bottleneck or ACK logic. In Spring AMQP, `AUTO` acks after listener success; `MANUAL` requires settling the exact delivery on the exact channel; `NONE` never replaces reliability. Safe recovery demands bounded retries, idempotency, and proof of **business completion**, not merely driving Unacked to zero.
