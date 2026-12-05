# Mass Message Redeliveries After a Consumer Restart

> **Chapter:** Troubleshooting. In the **SPRING_AMQP** module, producers publish via `RabbitTemplate` through exchanges, queues, and bindings; consumers process via `@RabbitListener`, ACKs, retries, dead-lettering, and transactions. This lesson diagnoses the symptom where **a large number of messages are redelivered right after a consumer restarts**, separates normal at-least-once behavior from configuration or design defects, and builds a recovery strategy **without duplicating business side effects**.

## 1. Symptom: "Restart One Pod, Hundreds of Orders Re-Run"

A system has queue `orders.paid.q` receiving `OrderPaid` events from exchange `orders.events` with routing key `paid`. Three inventory service replicas use `@RabbitListener`, each running 4 consumers with `prefetch=100`. During a rolling restart or when one replica is killed, logs show many `eventId`s reprocessing, redeliveries spike suddenly, and inventory risks being deducted twice.

Example observation:

```text
14:03:10 inventory-pod-2: received eventId=E101 redelivered=false
14:03:11 inventory-pod-2: DB COMMIT E101
14:03:11 inventory-pod-2: connection closed before broker observed ACK
14:03:12 inventory-pod-3: received eventId=E101 redelivered=true
14:03:12 inventory-pod-3: duplicate eventId=E101 -> skip business mutation
```

**Never automatically blame RabbitMQ for "sending duplicates due to a bug."** When the broker cannot confirm receipt of an ACK, redelivering is **the intended safeguard against losing messages** under ACK-based consumption. What you must investigate is **why so many messages were unacked**, **why the connection/channel closed**, and **whether consumers tolerate duplicates**.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> E["orders.events<br/>routing=paid"]
    E --> Q[("orders.paid.q")]
    Q -->|prefetch 100| C1["pod-2<br/>consumer/channel"]
    C1 --> DB[(Business DB)]
    C1 -. crash / channel close .-> Q
    Q -->|"Requeue unacked"| C2["pod-3<br/>consumer/channel"]
    C2 --> DB
    DB -. unique eventId .-> D[Deduplicate]
```

### Indicators to Capture Immediately

| Indicator | Initial interpretation |
| --- | --- |
| `messages_unacknowledged` drops sharply when connection drops | Broker is releasing unacked deliveries on the closed connection/channel |
| `messages_ready` jumps after a pod stops | Unacknowledged messages returned to ready state for delivery |
| `messages_redelivered_total` rises as another consumer runs | Broker is redelivering messages—potentially completely normal |
| `messages_unacknowledged` near `consumers × prefetch` | Many messages were dispatched to consumers without being ACKed yet |
| DB logs `COMMIT` and the same event arrives again | Likely hit the **DB commit succeeded before ACK reached broker** window |
| Logs show `PRECONDITION_FAILED` / `consumer_timeout` / `unknown delivery tag` | Channel errored or closed, triggering requeue of multiple deliveries |
| Redeliveries loop endlessly even without restarts | Likely a poison message, requeue loop, retry policy, or downstream outage |

Before touching data, **never purge the queue, disable ACKs, or raise delivery limits to infinity** just to clear red dashboards. Those shortcuts hide root causes or destroy messages.

## 2. Underlying Mechanism: ACKs Determine Whether Messages Return to the Queue

Under AMQP 0-9-1 **protocol-level manual acknowledgement**, RabbitMQ hands out a delivery with a **channel-scoped delivery tag**. The delivery stays unacked until the broker receives `basic.ack` (or `basic.nack`/`basic.reject`).

```mermaid
sequenceDiagram
    participant B as RabbitMQ broker
    participant C as Consumer / Channel A
    participant DB as Database
    participant R as Consumer / Channel B
    B->>C: Deliver E42 (deliveryTag=7)
    C->>DB: Apply E42 + commit
    Note over C,B: Pod crashes before ACK reaches broker
    C--xB: basic.ack(7) did not arrive
    Note over B: Channel/connection closed
    B->>B: Requeue E42
    B->>R: Redeliver E42 (new deliveryTag)
    R->>DB: Dedup E42 by eventId
    R->>B: ACK new delivery
```

**Core rules:**

1. If a consumer process or connection dies, RabbitMQ **automatically requeues every unacked delivery** belonging to the closed connection/channel; no explicit `basic.nack` is needed.
2. When another consumer receives the redelivery, the delivery tag is **new** and valid only on the **new channel**. Never store old delivery tags in a DB to ACK after a restart.
3. The `redelivered` flag is usually `true` when the broker knows it delivered that message before, yet it is **neither a unique ID nor complete proof of all duplicates**. Producers can also republish the same logical event as a brand-new physical message.
4. The consumer receiving the redelivery **may live on a different replica**; never expect a message to return to the same consumer instance.
5. An ACK may reach the broker or be lost if the connection closes right as it is sent. Callers do not get an atomic distributed transaction spanning **database commit** and **AMQP ACK** merely from DB `@Transactional`.

**Correctness boundary:** RabbitMQ intentionally provides **at-least-once** delivery when using ACKs and redelivery. That **permits duplicates**, rather than promising exactly-once side effects.

### 2.1. Three Easily Confused ACK Modes in Spring AMQP

| Spring `AcknowledgeMode` | Actual behavior in listener container | Consequence on process crash |
| --- | --- | --- |
| `AUTO` (common default) | Container sends **protocol ACK after listener completes normally**; NOT RabbitMQ auto-ack | Unacked messages may be requeued |
| `MANUAL` | Application calls `Channel.basicAck/basicNack/basicReject` explicitly | Forgetting ACK or wrong channel creates unacked and redelivery |
| `NONE` | RabbitMQ **auto-acks** immediately on dispatch without waiting for listener completion | Crashes can **lose delivered messages**; not a safe duplicate fix |

This distinction is vital: **Spring `AUTO` ≠ AMQP `autoAck=true`**. Switching to `NONE` to "stop redeliveries" trades duplicate handling for **silent data loss**.

### 2.2. The DB-Commit-Before-Broker-ACK Window

```text
T0  Listener receives message M
T1  Business code writes DB and COMMITs
T2  Spring container prepares basic.ack
T3  TCP/connection drops
T4  Broker never saw ACK => returns M to queue
T5  Another consumer reads M and reprocesses it
```

There is no "time-reversal" operation making DB commit and AMQP ACK happen in one atomic transaction. Hence **idempotency keys** and **recording the processed marker in the same DB transaction as side effects** form your primary defense.

## 3. Why Can One Restart Trigger a Surge of Redeliveries?

Calculate using the prefetch window. Suppose:

```text
replicas = 5
consumers_per_replica = 4
prefetch_per_consumer = 100

Theoretical unacked deliveries across deployment:
5 × 4 × 100 = 2,000 messages

If one replica is killed while its 4 consumers sit near full prefetch:
4 × 100 = 400 deliveries can be requeued upon channel closure.
```

This is an **upper-bound estimate**, not necessarily exactly 400 redeliveries every time. Actual counts depend on batch ACKs, processing speed, channel count, active consumers, and RabbitMQ queue type. Still, it explains why **one pod** dying can abruptly push **hundreds of events** back onto the queue even when only a handful of business methods were mid-execution.

### 3.1. Messages Can Sit in Three Locations

| Location | Broker metric | If channel/connection closes |
| --- | --- | --- |
| Undelivered, waiting in queue | `messages_ready` | Remains ready for other consumers; not necessarily a "redelivery" |
| Delivered by broker, sitting in client/prefetch buffer awaiting listener thread | `messages_unacknowledged` | **Requeued**; may be delivered to another consumer |
| Listener currently executing without ACK yet | `messages_unacknowledged` | **Requeued**; side effects may already have committed or be mid-flight |

This also explains why `messages_ready=0` before a restart **does not mean all events finished processing**. Large numbers may have been prefetched into consumers and still be unacked.

### 3.2. High Prefetch Magnifies Bursts Without Creating Duplicates on Its Own

Prefetch caps unacked deliveries permitted by RabbitMQ per consumer/channel QoS. Spring AMQP 2.0+ raised default prefetch to **250** for throughput; for large payloads, slow handlers, or strict fairness/ordering needs, consider lowering it.

| Workload | Suggested starting point for testing | Why |
| --- | --- | --- |
| Large payloads / slow side effects | `prefetch=1–10` | Bounds unacked counts and client RAM |
| Small events, fast processing | `prefetch=16–100` | Cuts fetch overhead; benchmark carefully |
| Strict ordering required | `prefetch=1`, `concurrency=1` for one stream | Reduces out-of-order dispatch; must still handle requeues/retries |
| Multiple replicas, rolling deploys | Moderate prefetch + graceful shutdown | Reduces bulk requeue of buffered messages |

These figures are **starting points for measurement**, not rigid rules; optimal throughput depends on payload bytes, consumer latency, network RTT, and broker queue type. If each replica runs 10 consumers, lowering prefetch from 250 to 20 dramatically cuts unacked redelivery bursts on pod crashes.

### 3.3. Batch ACKs Can Make an Entire Group Re-Run

Beyond prefetch, `SimpleMessageListenerContainer` can use `batchSize` or `messagesPerAck` to coalesce ACKs. When multiple business methods **already finished** yet ACKs were deferred for a batch/time window, closing the channel forces **every unacked message in that batch** to requeue.

Never use large batch ACKs on workloads with expensive, hard-to-deduplicate side effects just for a few percent benchmark gain. Measure `unacked` before shutdown and the gap between business commit and ACK; if batching is chosen, accept the larger repeat window and enforce idempotency.

## 4. Distinguish Controlled Restarts from Abrupt Crashes

Not every consumer stop produces the same redelivery surge.

| Scenario | Typical behavior | What to check |
| --- | --- | --- |
| `SIGTERM` + sufficient shutdown time | Container stops taking new work, drains some prefetched deliveries, and ACKs | Spring shutdown logs, `shutdownTimeout`, orchestrator grace period |
| `SIGKILL` / OOM kill / JVM crash | No final cleanup/ACK; connection drops | Unacked before kill, OOM/system logs, dead-connection detection time |
| `forceStop=true` | Stops after current record; remaining prefetched deliveries requeue | May be intentional configuration; do not treat burst as abnormal |
| `shutdownTimeout` expires -> force-close channel | Channel closes; all remaining unacked requeue | Slow shutdowns, hung business tasks, timeout settings |
| Network partition / heartbeat timeout | Broker detects dead connection and requeues pending deliveries | Connection logs, heartbeats, DNS, network |
| Consumer ACK timeout | Broker cancels consumer / closes channel per version/protocol, requeuing deliveries | Timeout logs, slow handlers, delivery timeout config |
| `basicAck` with wrong tag/channel | Broker closes channel on protocol error; sibling deliveries requeue too | `PRECONDITION_FAILED - unknown delivery tag` |
| Business exception + default requeue | Messages loop even without process restarts | Retry policies, `defaultRequeueRejected`, redelivery loops |

### 4.1. Spring Container Shutdown

Per Spring AMQP documentation:

- `shutdownTimeout` defaults to roughly **5 seconds** on the listener container. During stop, if consumers do not finish within this window, `forceCloseChannel=true` (default) closes channels, forcing unacked deliveries to requeue.
- `forceStop=false` (default in supported versions) lets the container **finish processing already-prefetched messages** after cancelling the consumer before stopping. `forceStop=true` stops immediately after the current record, returning remaining prefetched messages to the broker (available since Spring AMQP **2.4.14 / 3.0.6**).
- During shutdown, `basic.cancel` halts new dispatches, **not ACKing or requeueing already-delivered messages**. Those must finish and ACK or wait for channel closure to requeue.

**Do not raise `shutdownTimeout` infinitely.** Coordinate with Kubernetes/systemd `terminationGracePeriodSeconds` and your **p99** message/batch duration. If the platform SIGKILLs the JVM before draining finishes, a huge Spring timeout will not save you.

### 4.2. Consumer Acknowledgement Timeout Across RabbitMQ Versions

Holding a delivery unacked too long triggers **consumer delivery acknowledgement timeout**. On RabbitMQ **4.2 and earlier**, the broker closes the channel with `PRECONDITION_FAILED` and requeues unacked messages on that channel. Starting in **RabbitMQ 4.3**, current docs restrict consumer acknowledgement timeout support to **quorum queues**, with AMQP 0-9-1 cancelling the consumer or closing the channel depending on client capabilities.

Hence whenever `consumer_timeout` appears in logs, verify **RabbitMQ version + queue type + protocol** rather than applying a single generic runbook across all releases. Raising the timeout only makes sense for genuinely long, monitored workloads; better yet, move heavy work to proper background workflows, shorten delivery hold times, and tune worker capacity.

## 5. Evidence-Based Root Cause Classification, Not Guesswork

First, pick one representative **`eventId`** that repeated and trace every timestamp for that ID. Simultaneously compare broker connection/channel logs and queue metrics around the restart window.

```mermaid
flowchart TD
    A["Many events reappear after restart"] --> B{"Did broker record redelivery<br/>of old messages?"}
    B -->|Yes| C{"Did connection/channel close<br/>while unacked remained?"}
    B -->|No / unclear| D["Check producer retries<br/>and messageId/eventId"]
    C -->|Yes| E{"Controlled shutdown?"}
    C -->|No| F["Look for retry/requeue loops,<br/>ACK timeout, double ACK"]
    E -->|Yes| G["Check prefetch, forceStop,<br/>shutdownTimeout, grace period"]
    E -->|No| H["Check OOM, SIGKILL,<br/>network, broker restarts"]
    G --> I["Measure unacked before/during shutdown"]
    H --> I
    F --> J["Check exceptions + channel.close"]
    D --> K["Dedup eventId + check outbox"]
    I --> K
    J --> K
    K --> L["Prevent duplicate side effects,<br/>tune retry/shutdown"]
```

### 5.1. Symptom -> Hypothesis -> Evidence Table

| Symptom | Primary hypothesis | Verifying evidence | What NOT to do |
| --- | --- | --- | --- |
| Single redelivery burst right during deploy | Prefetched unacked messages requeued | `forceStop`, `shutdownTimeout`, pod termination logs | Disable consumer ACKs |
| Redeliveries spike across all pods simultaneously | Broker/network/cluster issue | Broker logs, connection churn, alarms | Restart all pods immediately |
| One message repeats every second | Poison message + `requeue=true` | Listener exceptions, message ID, redelivery rate | Infinite hot requeues |
| Many messages rerun though only 1 method failed | Channel close requeued all unacked on channel | `PRECONDITION_FAILED`, ACK timeout, prefetch | Only raise retries on failing method |
| DB shows commit yet listener reran | Crash between DB commit and protocol ACK | DB audit timestamps, app logs, broker channel close | Manually delete messages from queue |
| Event reappears with `redelivered=false` | Producer republished or routed via DLX/republish | EventId, message ID, publish logs, headers | Ignore because `redelivered=false` |
| After restart, some events "vanished" | Auto-ack, TTL, DLX/drop, quorum delivery limit, non-durable queue | Queue type/policy, `x-death`, DLQ, consumer ack mode | Assume they succeeded |
| Repeats on ~30-minute cycles | Consumer acknowledgement timeout (version-dependent) | Broker timeout logs, slow processing, queue type | Just raise prefetch |

**Key distinction:** the **same broker message being redelivered** differs from **two distinct physical messages sent by a producer retry**. Both can duplicate business actions, yet require different investigative paths.

### 5.2. Chronological Diagnosis

```text
At T-5m:       How many consumers/channels and unacked existed?
At T0:         SIGTERM, pod OOM, broker channel.close, or network drop?
T0..T+30s:     How many deliveries returned to ready? Did broker emit redelivered?
T+30s:         Did new consumers attach? How did ACK/s, retry/s, DLQ/s move?
T+1m:          Did any eventId commit to DB before T0 and get reprocessed?
T+5m:          Is backlog draining steadily or stuck in a requeue loop?
```

If an old consumer is killed at `unacked=250`, after channel closure `ready` jumps by ~250 and remaining consumers immediately pick them up. RabbitMQ may **redeliver so fast that `ready` barely blips on charts**, while `redelivery rate` spikes unmistakably.

## 6. Gathering Evidence from RabbitMQ Management, HTTP API, and Logs

### 6.1. Management UI: Look at Three Data Sets

Open **Queues and Streams -> `orders.paid.q`** and record:

- `messages_ready`: waiting for delivery.
- `messages_unacknowledged`: delivered without ACK yet.
- `consumers`: actual registered consumers, not configured replica counts.
- Message rates: deliver, ACK, redelivery; check bursts aligned with deployments.
- Queue type: classic/quorum; DLX, `delivery-limit`, and message TTL policies.

Under **Connections/Channels**, inspect which connections closed, which channels hold high unacked counts, `running`/`flow`/`blocked` states, user/vhost, and client properties. If all consumer channels close together as a pod drops, that strongly confirms mass requeue.

### 6.2. Read-Only HTTP API Calls Without Mutating Data

```bash
# Vhost "/" is URL-encoded as "%2F".
# -u monitoring-user prompts for password; never hardcode in scripts.
curl -fsS -u monitoring-user \
  'http://localhost:15672/api/queues/%2F/orders.paid.q' \
  | jq '{name, type, messages, messages_ready,
          messages_unacknowledged, consumers,
          message_stats, arguments}'

curl -fsS -u monitoring-user \
  'http://localhost:15672/api/connections' \
  | jq '.[] | {name, state, user, vhost, channels}'
```

`message_stats` or `*_details.rate` may be absent before traffic starts or depending on stats config. Never interpret an absent field as proof of zero deliveries.

**Never call `POST /api/queues/.../get` with poorly understood ACK/requeue flags just to inspect production payloads**: "get message" consumes from the queue, alters delivery states, and distorts forensic timelines. Prefer structured logs with `eventId` and queue metrics; if payload inspection is unavoidable, follow safe procedures on an isolated queue.

### 6.3. Log Phrases to Search For

```text
Spring / Java:
  Connection reset / Shutdown Signal
  Channel shutdown / consumer cancelled
  ListenerContainerConsumerFailedEvent
  failed to declare queue / missing queues
  ListenerExecutionFailedException
  AmqpRejectAndDontRequeueException
  PRECONDITION_FAILED - unknown delivery tag
  delivery acknowledgement timed out

RabbitMQ:
  client unexpectedly closed TCP connection
  consumer acknowledgement timeout
  channel exception: precondition_failed
  memory / disk alarm, connection blocked
  queue leader/replica instability (quorum)
```

**Channel-close events** often connect "one minor protocol error" to "an entire batch of messages redelivered." For instance, ACKing a delivery tag **twice**, or ACKing on a **different channel** than the receiving channel, closes the channel with `PRECONDITION_FAILED - unknown delivery tag`—requeueing every other unacked delivery on that channel.

## 7. Reading Redelivery Metadata Inside `@RabbitListener`

To see which messages redeliver, log a **stable business ID** alongside available transport fields:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class PaidMessageDiagnostics {
    private static final Logger log =
        LoggerFactory.getLogger(PaidMessageDiagnostics.class);

    private final PaidEventProcessor processor;

    PaidMessageDiagnostics(PaidEventProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        id = "ordersPaidDiagnostics",
        queues = "orders.paid.q")
    public void onMessage(Message message) throws Exception {
        MessageProperties properties = message.getMessageProperties();
        String messageId = properties.getMessageId();
        Object deliveryCount =
            properties.getHeaders().get("x-delivery-count");
        Object acquiredCount =
            properties.getHeaders().get("x-acquired-count");

        log.info(
            "queue={} messageId={} redelivered={} deliveryTag={} " +
            "deliveryCount={} acquiredCount={} consumerTag={}",
            properties.getConsumerQueue(),
            messageId,
            properties.isRedelivered(),
            properties.getDeliveryTag(),
            deliveryCount,
            acquiredCount,
            properties.getConsumerTag());

        // Parser/processor inspects eventId inside payload;
        // transport messageId may be absent or not a business ID.
        processor.apply(message.getBody());
    }
}
```

`PaidEventProcessor` is the application service shown in Section 10. This snippet serves **diagnostics and metadata illustration**—never add it as an extra listener onto a queue already served by another listener, as two consumers would **compete for messages** and alter behavior. In live code, add logging to your existing listener or use a controlled interceptor/advice.

**Never log full payloads** for events holding customer data, payments, or tokens. Put envelope `eventId` (or `messageId` only when guaranteed to be a unique business ID) and correlation/tracing IDs in logs without placing high-cardinality IDs into Prometheus labels.

### 7.1. Fields That Commonly Mislead

| Field | How to use it | What NOT to infer |
| --- | --- | --- |
| `MessageProperties.isRedelivered()` | Broker flag indicating prior delivery; handy for triage | `false` does not prove the business event was never processed |
| `x-delivery-count` | Quorum queue count of failed deliveries per broker/version semantics | Not total Java method invocations in all cases |
| `x-acquired-count` | RabbitMQ **4.3+** on quorum queues: tracks how many times a consumer acquired the message | Does not prove consumer executed business logic each time |
| `x-death` | Metadata added when **dead-lettered** | Not a counter of `basic.nack(requeue=true)` loops on the same queue |
| `deliveryTag` | ACKs one delivery on the **current channel** | Not an `eventId` and does not survive restarts |

An application republishing a message to an exchange creates a **brand-new publish**, likely carrying `redelivered=false` even with the exact same `eventId`. Always **deduplicate by business ID**, never by `redelivered` or `x-delivery-count`.

## 8. Configuring Listeners to Reduce Bursts Without Losing Data

A reasonable starting configuration for consumers performing side effects:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class PaidListenerConfiguration {

    @Bean("safePaidListenerFactory")
    SimpleRabbitListenerContainerFactory safePaidListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(16);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Non-retriable errors leave the request queue;
        // safe ONLY when a proper DLX/DLQ is configured.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

This is a **starting point for practice**, not universally optimal for every project. `prefetch=16` bounds unacked messages per consumer; with 4 consumers per replica, at most roughly **64 unacked deliveries** exist if all saturate. That **shrinks the burst radius** when a replica dies without eliminating duplicates.

**Coordinate shutdown:** on the listener container, size `shutdownTimeout` to cover active messages/batches; `forceStop=false` works well when draining prefetched messages before stopping. If adequate grace periods cannot be guaranteed, lower prefetch and rely on idempotency. Never blindly disable `forceCloseChannel`: if shutdown hangs, blocking channel closure can stall deployments indefinitely.

### 8.1. Equivalent Spring Boot 3.x Configuration

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 16
        default-requeue-rejected: false
```

These properties target **Spring Boot 3.x, AMQP 0-9-1**. For Spring Boot 4.x, check the RabbitMQ starter, property namespaces, and container settings supported by your version. Never mix a custom factory bean with Boot YAML properties without knowing which bean `@RabbitListener(containerFactory=...)` actually uses.

### 8.2. Why `defaultRequeueRejected=false` Alone Is Insufficient

When a listener **throws an exception**, `defaultRequeueRejected=true` returns the message immediately for redelivery; `false` **rejects without requeueing**, routing to a DLX if configured. However, that setting **does not stop automatic broker requeue on connection/channel closure**. A pod dying between DB commit and ACK still triggers redelivery even with `defaultRequeueRejected=false`.

Therefore combine two **parallel** defenses:

1. Bounded retry/DLQ for **business processing errors** caught by the container.
2. Idempotency for **duplicate deliveries from restarts, lost ACKs, and producer retries**, regardless of listener error policies.

### 8.3. Do Not Overlook Transactional and Async States

- With `AcknowledgeMode.AUTO` and synchronous handlers, the container sends ACK after the listener returns. When a `@Transactional` service bean is invoked synchronously through its Spring proxy, its DB commit finishes before the listener returns.
- If a listener calls `executor.execute(...)` and returns `void`, the container ACKs **before the background task completes**, risking silent data loss even though redeliveries drop.
- If `@RabbitListener` returns `CompletableFuture`/`Mono`, configure async acknowledgement properly to **ACK/NACK upon async completion**, not future creation. Spring AMQP docs recommend `AcknowledgeMode.MANUAL` for async return types.
- With `channelTransacted=true` or combined DB transaction managers, understand commit ordering, RabbitMQ channel transactions, rollbacks, and post-recovery duplicates. Never assume DB and RabbitMQ share an atomic XA transaction automatically.

## 9. Idempotent Consumers: Mandatory Defense for Side Effects

**Goal:** receiving event `E42` once, twice, or ten times applies its **business mutation exactly once** for that consumer. For example, if `OrderPaid` decrements reserved inventory, running it twice could drive stock negative.

### 9.1. IDs Must Be Created and Preserved by the Producer

An event envelope should include an immutable `eventId`:

```json
{
  "eventId": "b52f6624-c117-4cb3-9ad8-7c2031bbf208",
  "eventType": "OrderPaid",
  "orderId": "ORDER-2026-00142",
  "sku": "SKU-RED-XL",
  "quantity": 2,
  "occurredAt": "2026-11-26T03:00:00Z"
}
```

The producer stores the event with `eventId` in its outbox/DB and **preserves that exact ID across publish retries**. Never generate a fresh UUID inside the listener on arrival: every redelivery would get a different ID and defeat deduplication.

**Deduplication scope:** when multiple independent business consumers receive one event, each may apply its own logic. Key the inbox table by `(consumer_name, event_id)` rather than `event_id` alone when sharing one table.

### 9.2. Inbox Table with a Unique Key

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(120) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

-- Illustrative business table; seed SKU rows before testing.
CREATE TABLE inventory (
    sku      VARCHAR(80) PRIMARY KEY,
    reserved INTEGER NOT NULL CHECK (reserved >= 0)
);
```

Inside one DB transaction:

1. `INSERT` the processed marker via a **unique key**—never check-then-insert.
2. If the insert succeeds, apply the business side effect.
3. If the event already exists, **skip the side effect** and return normally so the container ACKs the duplicate delivery.
4. If the side effect fails, **roll back the inbox insert too**, allowing retry/DLQ handling.
5. Once the transaction commits, the listener returns and the Spring container ACKs under `AUTO` mode.

```mermaid
flowchart TD
    M["Receive OrderPaid / eventId"] --> B["BEGIN DB TRANSACTION"]
    B --> I{"INSERT processed_events<br/>ON CONFLICT DO NOTHING"}
    I -->|Already exists| SKIP["Duplicate -> skip side effect"]
    I -->|Inserted| WORK["UPDATE inventory"]
    WORK -->|Success| COMMIT["COMMIT inbox + inventory"]
    WORK -->|Exception| ROLLBACK["ROLLBACK all"]
    SKIP --> ACK["Listener returns -> broker ACK"]
    COMMIT --> ACK
    ROLLBACK --> FAIL["Listener throws -> retry/DLQ"]
```

### 9.3. Java: Spring JDBC + `@Transactional`

Java 17+ example; parser and business service are separate beans so Spring's transaction proxy applies cleanly:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

record OrderPaidEvent(
    String eventId,
    String orderId,
    String sku,
    int quantity) {
}

@Component
class OrderPaidListener {
    private final ObjectMapper mapper;
    private final PaidEventProcessor processor;

    OrderPaidListener(ObjectMapper mapper, PaidEventProcessor processor) {
        this.mapper = mapper;
        this.processor = processor;
    }

    @RabbitListener(
        id = "paidInboxConsumer",
        queues = "orders.paid.q",
        containerFactory = "safePaidListenerFactory")
    public void handle(Message message) throws IOException {
        OrderPaidEvent event;
        try {
            event = mapper.readValue(
                message.getBody(), OrderPaidEvent.class);
        } catch (IOException malformedPayload) {
            // Poison event: do not requeue infinitely.
            throw new AmqpRejectAndDontRequeueException(
                "Malformed OrderPaid payload", malformedPayload);
        }

        if (event.eventId() == null || event.eventId().isBlank()
                || event.sku() == null || event.sku().isBlank()
                || event.quantity() <= 0) {
            throw new AmqpRejectAndDontRequeueException(
                "OrderPaid missing event identity or invalid quantity");
        }

        processor.apply(event); // Commit DB before returning.
    }
}
```

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaidEventProcessor {
    private static final String CONSUMER = "inventory-order-paid";
    private final JdbcTemplate jdbc;

    PaidEventProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderPaidEvent event) {
        int inserted = jdbc.update(
            "INSERT INTO processed_events (consumer_name, event_id) " +
            "VALUES (?, ?) ON CONFLICT DO NOTHING",
            CONSUMER, event.eventId());

        if (inserted == 0) {
            // This event already committed in an earlier transaction.
            return;
        }

        int updated = jdbc.update(
            "UPDATE inventory SET reserved = reserved - ? " +
            "WHERE sku = ? AND reserved >= ?",
            event.quantity(), event.sku(), event.quantity());

        if (updated != 1) {
            // Exception rolls back BOTH inbox insert and business UPDATE.
            throw new IllegalStateException(
                "Insufficient reserved stock for " + event.sku());
        }
    }
}
```

**Conditions for exact semantics:**

- `JdbcTemplate` and `@Transactional` must share the **same DataSource and transaction manager**; schema must be provisioned and SKU rows seeded.
- `processor.apply(event)` is called across a **separate bean**, avoiding self-invocation bypassing Spring AOP transaction proxies.
- `IllegalStateException` is unchecked, so it rolls back the DB transaction by default. If using checked business exceptions, configure `rollbackFor`.
- No external HTTP/payment gateway calls happen inside this DB transaction. For external side effects, add downstream idempotency keys, outbox/saga patterns, or reconciliation; DB transactions cannot make network calls atomic.
- Never reuse the same `eventId` for **two distinct business events**; include schema/version checks and validate event types.

### 9.4. Four Failure Windows Combining DB + ACK

| Crash point | DB transaction | Broker ACK | Outcome after restart |
| --- | --- | --- | --- |
| Before inbox insert | Uncommitted | Not ACKed | Reprocesses normally |
| After insert, before DB commit | Rolled back when DB connection drops | Not ACKed | Reprocesses normally |
| **After DB commit, before broker ACK** | Committed | Did not reach broker | **Redelivery -> inbox duplicate -> skip side effect -> ACK** |
| After broker ACK arrives | Committed | Recorded by broker | Message not requeued for this crash |

This achieves **effectively-once side effects within the same DB and business key**, **not exactly-once RabbitMQ delivery**. Logs may still show `received E42` multiple times; what matters is that the business mutation committed once.

## 10. Bounded Retries and Dead Letter Queues: Separate Poison Messages from Restart Bursts

**Two different problems:**

- **Restart burst:** a batch of *unacked deliveries* returns because channels/connections closed. Primary defenses: graceful shutdown, reasonable prefetch, and **idempotency**.
- **Poison message loop:** the same payload consistently throws inside the listener. Solution: **bounded retries**, error classification, backoff, and **DLX/DLQ**—never tight hot requeues.

### 10.1. DLX/DLQ Topology for `orders.paid.q`

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class PaidQueueTopology {

    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events");
    }

    @Bean
    DirectExchange ordersDeadLetters() {
        return new DirectExchange("orders.dlx");
    }

    @Bean
    Queue paidQueue() {
        return QueueBuilder.durable("orders.paid.q")
            .deadLetterExchange("orders.dlx")
            .deadLetterRoutingKey("orders.paid.failed")
            .build();
    }

    @Bean
    Queue paidFailedQueue() {
        return QueueBuilder.durable("orders.paid.failed.q").build();
    }

    @Bean
    Binding paidBinding(Queue paidQueue, DirectExchange ordersEvents) {
        return BindingBuilder.bind(paidQueue)
            .to(ordersEvents).with("paid");
    }

    @Bean
    Binding failedBinding(Queue paidFailedQueue,
                          DirectExchange ordersDeadLetters) {
        return BindingBuilder.bind(paidFailedQueue)
            .to(ordersDeadLetters).with("orders.paid.failed");
    }
}
```

**Declaration note:** this uses a **classic durable queue** by default unless overridden by vhost policies/DQT. In production, prefer managed RabbitMQ policies for DLX so settings can evolve without redeclaring queue arguments; `QueueBuilder.deadLetterExchange(...)` is used here so the lab runs self-contained. **Never redeclare an existing live queue with different `x-arguments`**: the broker will reject with `PRECONDITION_FAILED inequivalent arg`.

### 10.2. Using a Spring Retry Interceptor with Bounded Attempts

To handle **brief** transient failures within one listener invocation:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.context.annotation.Bean;

@Bean("retryingPaidListenerFactory")
SimpleRabbitListenerContainerFactory retryingPaidListenerFactory(
        org.springframework.amqp.rabbit.connection.ConnectionFactory factory) {
    SimpleRabbitListenerContainerFactory listener =
        new SimpleRabbitListenerContainerFactory();
    listener.setConnectionFactory(factory);
    listener.setPrefetchCount(16);
    listener.setConcurrentConsumers(2);

    listener.setDefaultRequeueRejected(false);
    listener.setAdviceChain(
        RetryInterceptorBuilder.stateless()
            .maxRetries(2)
            .backOffOptions(500L, 2.0, 2_000L)
            .recoverer(new RejectAndDontRequeueRecoverer())
            .build());
    return listener;
}
```

`maxRetries(2)` means one initial attempt plus up to **two retries** in Spring Retry configuration; afterward the recoverer throws `AmqpRejectAndDontRequeueException` so the broker dead-letters when DLX is declared. Ensure a compatible `spring-retry` dependency is on the classpath and check builder methods for your Spring AMQP version.

**Do not run both listener factories concurrently** on the same queue in lab exercises unintentionally. `retryingPaidListenerFactory` is an **alternative** to `safePaidListenerFactory` in Section 8; switch `containerFactory` on `@RabbitListener` when testing retries.

**Note:** stateless retry executes multiple times **within one physical delivery**, so broker `redelivered` can **stay `false`** across inner interceptor invocations. Never use broker redelivery counts to count Spring stateless retries. If failures need minute-long waits, avoid blocking a consumer thread in long backoffs; use delayed retry queues/DLXs or dedicated workflows.

### 10.3. Do Not Pick a Recoverer with the Wrong Semantics

| Recoverer / behavior | Effect on broker | Appropriate when |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Throws so broker rejects without requeue; routes to DLX if configured | Routing poison messages to broker DLQ |
| `RepublishMessageRecoverer` | Publishes copy to error exchange; if recoverer returns normally, input is ACKed | Need failure envelope/stack trace with publisher confirms |
| `ImmediateRequeueMessageRecoverer` | Requests immediate requeue | Only with backoff/limits elsewhere; risks hot loops |
| No recoverer, just log and return | Container ACKs input | **Dangerous** unless failed payload is durably saved/quarantined |

With `RepublishMessageRecoverer`, **a republish call does not automatically guarantee durability**—use confirm-enabled variants if the original message will be ACKed once the recoverer returns. Never assume an error queue received data solely from a "republish" log line.

### 10.4. A DLQ Is Not an Automatic Replay Mechanism

`orders.paid.failed.q` holds events awaiting investigation. To replay:

1. Identify the **failure reason** and fix consumer, schema, or dependency first.
2. Confirm the **original `eventId`** and check whether business side effects already occurred.
3. Republish with the **same `eventId`**, preserving needed metadata, under rate limits.
4. Watch confirms/returns on the replay publish; **never delete DLQ messages before safe republishing**.
5. When replayed to the main queue and picked up by listeners, **inbox dedup** prevents repeating side effects.

Uncontrolled "Move all from DLQ to source" scripts turn small glitches into retry storms. Production replays require a runbook, auditing, and quotas.

## 11. Quorum Queues: `x-delivery-count`, Delivery Limits, and RabbitMQ 4.3 Changes

Quorum queues protect against **poison messages** via delivery limits. **RabbitMQ 4.0+** defaults to `delivery-limit=20`, dropping or dead-lettering (when DLX is configured) messages exceeding failed deliveries.

**Crucial during mass restarts:** with `prefetch=250`, if unacked deliveries bounce back repeatedly across multiple crashes, **ordinary healthy messages** can hit the delivery limit even though their payloads are valid. Without a DLX, those messages can be **dropped**. Thus quorum queues need dead-letter routing for limit-exceeded messages and a formal recovery plan.

### 11.1. Three Version Milestones to Distinguish

| RabbitMQ version | Related defaults / semantics |
| --- | --- |
| RabbitMQ **3.13** and earlier | Quorum queues did not enforce a default delivery limit of 20 |
| RabbitMQ **4.0–4.2** | Default delivery limit **20**; requeues/nacks counted under the `acquired-count` mechanism |
| RabbitMQ **4.3+** | Delivery limit tracks **`delivery-count`** for real delivery failures; `basic.nack(requeue=true)` **no longer** increments delivery-count as before, while `basic.reject` and connection/channel failures can increment it |

RabbitMQ 4.3 introduced `x-acquired-count` to count total times a message was handed to a consumer, while `x-delivery-count` reflects **failed deliveries** under the updated semantics. Copying monitoring assumptions written for RabbitMQ 4.1 onto a 4.3 cluster can completely break your assumptions.

### 11.2. Behavior Table on RabbitMQ 4.3+

| Event | `x-acquired-count` increments? | `x-delivery-count` increments? |
| --- | --- | --- |
| `basic.nack(requeue=true)` | Yes | **No** |
| `basic.reject(requeue=true)` | Yes | **Yes** |
| Client crash / connection drop with unacked | Yes | **Yes** |
| Consumer ACK timeout / consumer cancelled | Possibly | Per protocol/queue rules; do not assume business failure |
| Cluster network partition | Possibly | Not necessarily |

**Consequence:** if an app uses `basic.nack(requeue=true)` to retry forever, **RabbitMQ 4.3's delivery limit will not automatically break the loop** the way older setups did. Enforce app-level retry budgets, bounded delayed retries, or `basic.reject`/DLX per error class.

### 11.3. Configuring Delivery Limits Safely

In a lab, declare a quorum queue with optional arguments via Spring AMQP:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;

@Bean
Queue quorumPaidQueue() {
    return QueueBuilder.durable("orders.paid.quorum.q")
        .quorum()
        .deliveryLimit(10)
        .deadLetterExchange("orders.dlx")
        .deadLetterRoutingKey("orders.paid.failed")
        .build();
}
```

**Note:** this is a **brand-new separate queue** for the lab; never apply it to the existing classic `orders.paid.q` from Section 10. A classic queue cannot be converted to quorum simply by editing code and redeclaring. In production, prefer **`delivery-limit` policies** and DLX managed via operator workflows.

```bash
# Lab policy example for quorum queues prefixed with "orders.paid.".
# Verify matching names and admin privileges before running.
rabbitmqctl set_policy paid-quorum-limit '^orders\.paid\.' \
  '{"delivery-limit":10}' \
  --apply-to quorum_queues
```

**Never mechanically set `delivery-limit=-1` just to silence alerts**: that enables infinite loops if poison messages or crashing consumers exist. If disabling it for compatibility, enforce alternate retry budgets/quarantine with explicit operational sign-off.

### 11.4. Mass Messages Hitting the DLQ After Crashes

When a quorum queue has 100 unacked deliveries and the process crashes repeatedly, it is not only the single "crash-inducing" message hitting the limit. **Prefetched deliveries that never even ran business code** accrue failures across connection drops and eventually hit the limit. Therefore:

- Lower prefetch when payloads are large, handlers are slow, or restarts are frequent.
- Avoid rolling-restarting all consumer replicas simultaneously.
- Distinguish `x-acquired-count` vs `x-delivery-count` per your broker version.
- Configure DLX/DLQ to prevent silent drops; watch DLQ depth and dead-letter publishing health.
- Process completely before ACKing, and keep consumers idempotent by `eventId`.

## 12. Manual Acknowledgement: Double ACKs and `multiple=true` Trigger Cascading Requeues

`AcknowledgeMode.MANUAL` suits workflows needing explicit ACK/requeue control, yet opens protocol traps. Minimal example:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class ManualPaidConsumer {

    private final PaidEventProcessor processor;
    private final PaidEventParser parser;

    ManualPaidConsumer(PaidEventProcessor processor,
                       PaidEventParser parser) {
        this.processor = processor;
        this.parser = parser;
    }

    @RabbitListener(
        id = "manualPaid",
        queues = "orders.paid.q",
        containerFactory = "manualPaidListenerFactory")
    public void receive(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        try {
            OrderPaidEvent event = parser.parse(message.getBody());
            processor.apply(event);

            // ACK only this delivery, on the exact receiving channel.
            channel.basicAck(tag, false);
        } catch (IllegalArgumentException invalidPayload) {
            // Unrecoverable payload: dead-letter if DLX exists.
            channel.basicReject(tag, false);
        } catch (Exception transientFailure) {
            // Immediate requeue only when protected against retry storms.
            channel.basicNack(tag, false, true);
        }
    }
}
```

`PaidEventParser` is an application parser (e.g., wrapping JSON validation into `IllegalArgumentException`). When using this example, define a **`manualPaidListenerFactory` with `AcknowledgeMode.MANUAL`** and avoid running an `AUTO` consumer on the same queue in isolated tests. `basicNack(requeue=true)` illustrates the API here and is **not recommended verbatim in production** if transient errors can persist; use delayed retry queues/backoff or explicit attempt tracking.

### 12.1. Safe Manual ACKs Must Satisfy Five Rules

1. ACK/NACK using the exact **delivery tag from `MessageProperties`**, on the **channel that received that message**.
2. Never ACK twice, and never let both listener and container ACK; avoid `AcknowledgeMode.AUTO` when code ACKs manually.
3. Never use `basicAck(tag, true)` unless you strictly guarantee **every lower delivery tag on that channel** already succeeded.
4. When offloading async work to another thread, never pass a shared `Channel` casually across threads; use Spring AMQP's async return/container ACK support.
5. If DB commit succeeded yet `basicAck` failed because the channel closed, **never retry ACKing the old tag on a new channel**. Let the broker requeue and let inbox deduplication handle it.

### 12.2. Why Is `multiple=true` Dangerous?

`basicAck(tag, true)` acknowledges **every outstanding delivery with `deliveryTag <= tag`** on that channel, not just the current message. With concurrent/out-of-order execution, ACKing a higher tag before lower tags finish accidentally settles unfinished work and **forfeits redelivery** on crash.

`basicNack(tag, true, true)` likewise returns **multiple outstanding deliveries** to the queue; one failure on the last message of a batch can burst-requeue sibling messages. Spring containers sometimes issue batch/cumulative nacks to avoid double settlement, so check Spring version and queue type before blaming RabbitMQ.

### 12.3. Never "ACK in `finally`"

```java
// ANTI-PATTERN: ACKs the message even when the business DB throws.
try {
    businessService.apply(event);
} finally {
    channel.basicAck(tag, false);
}
```

If `apply` fails, `finally` still ACKs, deleting the message from the broker without a DB commit. The right design is **ACK only after success**, or NACK/reject per error policy with durable failure tracking.

## 13. Producers Can Create Duplicates Independently of Consumer Restarts

A duplicate `eventId` log after a restart **is not always a broker redelivery**. Producers may call `RabbitTemplate.convertAndSend(...)` again after timeouts/resets, or an outbox relay may republish when **a broker confirm arrived yet the DB failed to record `PUBLISHED`**.

```mermaid
sequenceDiagram
    participant O as Outbox Relay
    participant B as RabbitMQ
    participant C as Consumer
    O->>B: Publish E42 / physical message #1
    B-->>O: Confirm ACK (relay drops connection right after)
    B->>C: Deliver E42
    C->>C: Commit and ACK
    Note over O: Outbox still marked UNCERTAIN
    O->>B: Republish E42 / physical #2
    B->>C: Deliver E42 again (redelivered may be false)
    C->>C: Inbox dedup eventId E42
```

**How to tell them apart:**

| Signal | Broker redelivery of same message | Producer republish of same logical event |
| --- | --- | --- |
| Broker `redelivered` | Usually `true` | Can be `false` on both physical publishes |
| Producer publish attempt logs | Typically 1 publish | Typically >1 attempt for the same `eventId` |
| `x-death` | Not necessarily present | May differ if routed through retry/DLX |
| Broker queue counters | Requeued delivery is not a new publish | Publish rate/count climbs |
| Side-effect protection | Inbox dedup | **Same inbox dedup** |

**A publisher confirm proves broker acceptance of that publish**, not consumer completion. Never change `eventId` on a republish attempt; give each publish attempt a distinct `CorrelationData.id` while keeping **the business `eventId` fixed**.

Never filter on `MessageProperties.isRedelivered() == true` to "process only when false": that skips messages that never committed. Conversely, never assume `false` means no duplicate exists.

## 14. Rolling Deployments: Minimize Bursts Upfront

A controlled shutdown sequence should:

1. **Stop accepting new upstream work** when the pod begins terminating (readiness / pause in-process producers).
2. **Stop registering new consumers** and trigger listener container stop via Spring lifecycle.
3. **Drain already-prefetched deliveries** within budget, letting DB transactions finish.
4. **ACK completed deliveries** on the still-open channel.
5. Only then close RabbitMQ connections and exit the process.
6. Beyond the deadline, accept **requeueing remaining unacked messages** and rely on idempotent replacement consumers.

### 14.1. Timeouts Must Align

```text
terminationGracePeriodSeconds (Kubernetes/systemd)
    >= Spring context shutdown time
    >= listener shutdownTimeout / required drain time
    >= p99 business task / batch ACK (with headroom)
```

This is a **design relationship**, not a rigid formula for every lifecycle. Stopping HTTP servers, schedulers, outbox relays, and consumers concurrently shares the same grace period. If handlers take up to 60 seconds while pods get a 10-second termination grace period, mass redeliveries during rollouts are completely predictable.

### 14.2. Manually Stopping a Listener in Tests/Administration

Spring AMQP registers `@RabbitListener` containers via `RabbitListenerEndpointRegistry`:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
class PaidListenerControl {
    private final RabbitListenerEndpointRegistry registry;

    PaidListenerControl(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    void stopPaidConsumerForMaintenance() {
        MessageListenerContainer container =
            registry.getListenerContainer("paidInboxConsumer");

        if (container == null) {
            throw new IllegalStateException(
                "Listener ID not registered: paidInboxConsumer");
        }
        container.stop();
    }
}
```

This code **illustrates authorized administrative stopping**, never a public HTTP endpoint letting arbitrary users stop consumers. How fast `stop()` returns depends on container and callback lifecycles; watch logs/metrics until consumers truly cease receiving messages. Never treat `stop()` alone as proof "all business transactions committed" without evidence.

### 14.3. Should You Enable `forceStop`?

| Goal | `forceStop=false` | `forceStop=true` |
| --- | --- | --- |
| Avoid redelivery of prefetched deliveries on normal shutdown | Usually better given enough drain time | Requeues remaining prefetched immediately |
| Stop fast so another consumer takes over | May wait long to drain | Fits exclusive / single-active consumers needing fast failover |
| Slow handlers + short pod grace period | May still hit `forceCloseChannel` | Stops after current record, accepting burst requeue |
| Guarantees zero duplicates | **No guarantee** | **No guarantee** |

Choose according to SLOs and idempotency. Raising `shutdownTimeout` and lowering prefetch shrinks rolling-deploy bursts yet **never eliminates** crashes/OOMs or lost ACKs over flaky networks. Never build business correctness solely on graceful shutdown.

## 15. Observability and Alerting: Measure Both Redeliveries and Real Duplicates

Never use **a single redelivery metric** to infer how many business actions repeated. Connect three telemetry layers:

1. **RabbitMQ:** delivered/redelivered, ready, unacked, consumer count, channel/connection churn.
2. **Spring AMQP:** listener invocations, exceptions, retries, container restarts, processing duration.
3. **Business DB:** unique `eventId`s committed, duplicates skipped by inbox, transaction commits/rollbacks, accurate side effects.

### 15.1. Metrics to Plot Side by Side

| Metric | Source | Question answered |
| --- | --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | RabbitMQ Prometheus | How many messages await delivery? |
| `rabbitmq_detailed_queue_messages_unacked` | RabbitMQ Prometheus | How many deliveries remain unacked? |
| `rabbitmq_detailed_queue_consumers` | RabbitMQ Prometheus | Were consumers lost or replaced? |
| `rabbitmq_detailed_queue_messages_redelivered_total` | RabbitMQ Prometheus | How many redeliveries did the broker perform? |
| `rabbitmq_detailed_queue_messages_acked_total` | RabbitMQ Prometheus | How many deliveries did consumers ACK? |
| `rabbitmq_detailed_connections_closed_total` | RabbitMQ Prometheus | Did connections close aligned with deployment? |
| `app.consumer.invocations_total{outcome}` | Custom app metric | How many handler executions succeeded/failed? |
| `app.consumer.inbox_duplicate_total` | Custom app metric | How many duplicates were blocked from repeating side effects? |
| `app.consumer.business_commit_total` | Custom app metric | How many fresh business transactions committed? |
| `app.consumer.processing_duration_seconds` | Custom app metric / Observation | Does p95/p99 exceed shutdown or ACK timeouts? |

**`app.*` names are suggestions**, not Spring AMQP built-ins. Define counters and timers in Micrometer with low-cardinality tags such as `queue`, `consumer_group`, and `outcome`; **never put `eventId`/`orderId` into metric labels**.

### 15.2. PromQL Queries to Spot Bursts

When Prometheus scrapes `/metrics/detailed` with `family=queue_delivery_metrics`, `queue_coarse_metrics`, and `queue_consumer_count`:

```promql
# Redeliveries per second on the critical queue.
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="orders.paid.q"
  }[5m])
)
```

```promql
# ACK/s: compare against redelivery and producer publish rate.
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="orders.paid.q"
  }[5m])
)
```

```promql
# Total redeliveries over a 15-minute rollout window.
sum by (vhost, queue) (
  increase(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="orders.paid.q"
  }[15m])
)
```

```promql
# Current unacked deliveries — inspect before stopping replicas.
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="orders.paid.q"
}
```

```promql
# Are any consumers registered?
rabbitmq_detailed_queue_consumers{
  vhost="/", queue="orders.paid.q"
}
```

**Aggregation caution:** RabbitMQ Prometheus metrics are node-local; across clusters/quorums with multiple scrape targets, verify `node`/`instance` labels, queue leader/replicas, and duplicate scraping before calling `sum`. `rabbitmq_detailed_*` series exist only when the matching metric families are enabled; verify your actual `/metrics` endpoint before copying queries.

A 30-second redelivery spike during a rollout followed by steady ACK rates and accurate business deduplication is often **expected recovery behavior**. Conversely, elevated redeliveries lasting hours alongside retry errors and rising DLQs indicate an **ongoing incident**.

### 15.3. Impact-Based Alerts

| Alert | Suggested condition | Action needed |
| --- | --- | --- |
| Consumer unavailable | `consumers=0`, queue ready > 0, sustained | Check deployment, credentials, and queue name |
| Redelivery storm | Redeliver rate multiples above baseline outside rollout windows | Check pod churn, error loops, ACK timeouts |
| Excessive unacked | Unacked sits near `prefetch × consumers` persistently | Check DB/HTTP latency, thread dumps, ack logic |
| Inbox duplicate surge | Unique conflict counter spikes after deploy | Verify side effects didn't duplicate; review prefetch/shutdown |
| Quorum DLQ growth | Failed queue receives bursts of messages | Check `delivery-limit`, broker version, poison/crashes |
| Repeated channel errors | `PRECONDITION_FAILED` spikes or constant channel churn | Fix double ACKs / wrong tags / timeouts |
| Business side-effect duplication | Unique business operation committed >1 time | **Top priority:** halt mutation source and reconcile data |

Do not page merely because `redelivered > 0` during a single restart: alert on **SLOs, duration, business impact**, and expected rollout windows. At the same time, **never ignore** redelivery spikes if database duplicate guards are unproven.

## 16. Fault-Injection Testing Against Real RabbitMQ

The goal of this lab is NOT to "make RabbitMQ stop redelivering messages." The real goals are:

- Prove **unacked deliveries requeue** when connections/channels drop.
- Observe how many messages redeliver relative to prefetch.
- Prove **DB side effects never duplicate** thanks to the inbox.
- Compare graceful draining vs abrupt crashes.
- Verify retries, DLX, and quorum `delivery-limit` on your exact broker version.

### 16.1. Lab Topology and Test Data

Set up an **isolated test RabbitMQ** (container or Testcontainers) with:

```text
Exchange: orders.events             (direct)
Request queue: orders.paid.q        (durable classic, with DLX)
DLX: orders.dlx                     (direct)
DLQ: orders.paid.failed.q           (durable)
Routing key: paid

Consumer A: 1 instance / concurrency=1 / prefetch=20
Consumer B: 1 instance / concurrency=1 / prefetch=20
DB: Dedicated test PostgreSQL with processed_events + inventory

Input: 50 events with distinct eventIds E001..E050
Expected: 50 unique events business-committed exactly once
```

To test quorum queues, create a **differently named quorum queue** with DLX enabled; never redeclare the existing queue type. For tests inspecting `x-delivery-count`, use a recent enough RabbitMQ release and check its version semantics.

**Never run SIGKILL, OOM stress, lowered disk watermarks, or purges on shared/production brokers.** Confine destructive chaos tests to disposable labs with synthetic data.

### 16.2. Test A — Baseline Without Restarts

1. Publish 50 events with unique `eventId`s using `RabbitTemplate` and publisher confirms.
2. Consumers process via `@Transactional PaidEventProcessor.apply` and `AcknowledgeMode.AUTO`.
3. Wait via Awaitility or bounded polling for `COUNT(DISTINCT event_id)=50` in `processed_events`.
4. Assert inventory decremented by the exact total quantity, ready/unacked match expected steady state, and DLQ is empty.
5. Record ACK/s, processing p95, consumer count, and redelivery baseline.

Assert **actual side effects**, not just `received` log counts. Never assert strict ordering `E001..E050` across multiple consumers unless ordering is explicitly designed and required.

### 16.3. Test B — Kill Consumer While Prefetch Is Full

1. Add a test-only slowdown (e.g., bounded blocking DB query or latch inside the listener).
2. Use `prefetch=20`, concurrency 1, and publish 50 events.
3. Wait until Management UI shows Consumer A holding close to **20 unacked**.
4. Abruptly kill Consumer A (**consumer** process/container only—never kill the broker or DB).
5. Watch the broker detect the closed connection: A's unacked drops, ready/redelivery climbs, and Consumer B picks up messages.
6. Wait for backlog drain. Assert **50 unique `eventId`s** and exact inventory totals, even if listener invocations exceeded 50.

**Expected observation:** redeliveries need not equal exactly 20, since some deliveries may have ACKed right before the kill or redelivered rapidly. The real proof is **zero lost events and zero duplicate side effects**, not one rigid redelivery count.

### 16.4. Test C — DB Commits, ACK Intentionally Withheld

This is the strongest proof of idempotency. Use a test-only **`MANUAL`** listener with a `CountDownLatch` placed **after** `PaidEventProcessor.apply(event)` commits and **before** `basicAck`:

```java
// Test listener pseudocode (NEVER deploy to production):
OrderPaidEvent event = parser.parse(message.getBody());
processor.apply(event);     // DB COMMIT completes
afterCommitLatch.countDown();
allowAckLatch.await();      // Test pauses thread here.
channel.basicAck(deliveryTag, false);
```

Steps:

1. Send `eventId=E900` to the manual listener.
2. Test waits on `afterCommitLatch` confirming the DB committed.
3. **Kill the consumer process** before releasing `allowAckLatch`.
4. Broker requeues unacked `E900`; Consumer B reprocesses it.
5. Query the DB: exactly **one row `(consumer_name, E900)`** and business side effect applied once.
6. Inspect logs/metadata: `redelivered` may be `true` with a new `deliveryTag`.

This deliberately breaks the ACK path **strictly in a lab**. Never run ACK-blocking hooks on production queues; clean up test consumers and data afterward.

### 16.5. Test D — Comparing Large vs Small Prefetch

| Run | Prefetch | Concurrency | Stop method | What to compare |
| --- | ---: | ---: | --- | --- |
| D1 | 250 | 2 | Abrupt kill | Unacked before kill, redelivery burst, and client memory |
| D2 | 20 | 2 | Abrupt kill | How much burst shrinks, how throughput shifts |
| D3 | 20 | 2 | Graceful stop/drain | Unacked at exit, total shutdown duration |
| D4 | 20 | 2 | `forceStop=true` | How much sooner prefetched messages requeue |

Keep payload size, queue type, broker version, and processing latency constant. Measure not only `messages_ready` after restart, but also redelivery counts, business duplicate skips, and total drain duration.

### 16.6. Test E — Poison Messages and DLQ

1. Send malformed payload `BAD-E901` with a stable event ID.
2. Listener throws `AmqpRejectAndDontRequeueException` or exhausts bounded retries then rejects without requeue.
3. Verify the message lands in `orders.paid.failed.q` via DLX/binding.
4. Verify no hot loop forms on the main queue and subsequent valid events process normally.
5. After fixing, republish per runbook preserving the original `eventId`, without purging data.

To test quorum `x-delivery-count`, use a dedicated quorum queue with an **intentional redelivery sequence**, checking `basic.nack`/`basic.reject` behavior on **RabbitMQ 4.3+**. Never treat a direct listener `reject` landing in DLQ as proof that delivery limits fired.

### 16.7. Test F — Producer Republish After Lost Confirm

1. Producer sends `eventId=E777`.
2. Simulate the outbox relay missing the confirm even though the broker accepted the message.
3. Producer retries with the **same `eventId=E777`**, creating a second physical publish.
4. Consumer observes two logical deliveries, possibly with `redelivered=false` on the second publish.
5. Assert the DB records **one business side effect** thanks to the unique inbox key.

This proves the **exact same idempotency mechanism protects against both broker redeliveries and producer duplicates**.

## 17. Production Incident Runbook

A good runbook **blocks duplicate side effects, preserves data, and restores throughput**. If a redelivery burst is merely a symptom of crashing pods, reflexively "restarting more pods" makes things worse.

### 17.1. Phase 1 — Scope the Impact

Record in the incident timeline:

- **Queue name, vhost, queue type, broker version**, and Spring AMQP version.
- Deployment/restart timestamps, replica counts, `@RabbitListener` IDs, `prefetch`, `concurrency`.
- `messages_ready`, `messages_unacknowledged`, consumer count, redelivery rates before/after restart.
- Number of **unique event IDs** committed vs total listener invocations.
- Whether business data loss, double charges, double stock deductions, or only duplicate processing logs occurred.
- Whether DLQs grew or quorum delivery-limits dropped messages.

If **dangerous double charges or side effects** are confirmed, halt the mutation path via a controlled circuit breaker/feature flag while keeping events, outboxes, and DLQs intact for reconciliation. Never purge messages to "end the incident": queued messages may be your recovery source.

### 17.2. Phase 2 — Pinpoint Why Channels Closed

| If you observe... | Check next | Remediation |
| --- | --- | --- |
| `SIGKILL`/OOM during deploy | JVM heap/direct memory, container events, pod grace period | Relieve pressure, size memory, idempotency, graceful shutdown |
| `shutdownTimeout` expired | Handler p99, blocking DB/HTTP, prefetched counts | Tune grace/shutdown budgets, prefetch, downstream timeouts |
| `forceStop=true` | Who set it? Is single-active fast takeover intended? | Consider draining if shutdown latency permits |
| `PRECONDITION_FAILED - unknown delivery tag` | Manual ACK tag/channel, double ACK, `multiple=true` | Fix protocol bugs before scaling throughput |
| ACK timeout | Handlers holding unacked too long; broker version/queue type | Offload async cleanly or size timeout to SLO |
| Network/heartbeat disconnect | DNS, packet loss, LB timeouts, broker restarts | Fix network/infra; reconnect with backoff + jitter |
| Redeliveries unrelated to restarts | Default requeue, poison payloads, retry advice | Bounded retries, DLX, break hot loops |
| Duplicate events with `redelivered=false` | Publisher retries/outbox relay, message IDs | Correlate publish attempts and stable event IDs |

**Temporary load shedding**—throttling producer ingress or slowing outbox relays—helps consumers drain backlogs while investigating. Never blindly scale concurrency when the database is overloaded or deadlocked.

### 17.3. Phase 3 — Verify Data Integrity

```sql
-- Example count of committed unique events.
SELECT consumer_name, COUNT(*) AS unique_processed
FROM processed_events
GROUP BY consumer_name;

-- Reconcile a specific event ID:
SELECT consumer_name, event_id, processed_at
FROM processed_events
WHERE event_id = 'E900';
```

If an inbox table was not built beforehand, reconcile business audit/outbox/transaction logs before replaying anything. **Never assume two "processed" log lines mean two DB commits.** Conversely, never treat one inbox row as proof external systems (payment gateways, emails, APIs) weren't called twice unless protected downstream.

### 17.4. Phase 4 — Controlled Recovery

1. Fix the root cause of crashes, ACK timeouts, or requeue loops.
2. Verify listeners are **idempotent** with duplicate and DLQ metrics active.
3. Start a small number of replicas, watching ready/unacked/redeliveries and DB health.
4. Scale consumer concurrency gradually per measured throughput without exhausting downstream connection pools.
5. Keep publisher/ingress rates bounded so backlog drains steadily.
6. Replay DLQs under quotas with publisher confirms **only after** verifying payloads and code.
7. Close the incident when **unique business state**, queue backlogs, DLQs, and SLOs stabilize—not merely when `redelivery/s` hits zero.

### 17.5. Phase 5 — Prevent Recurrence

- Add a CI integration test for "DB commits then consumer crashes before ACK."
- Enforce immutable `eventId`s and unique inbox constraints, auditing duplicate skips.
- Size prefetch to payload/latency and align container shutdown timeouts with pod grace periods.
- Separate retriable vs non-retriable exceptions with retry budgets and DLQs.
- On quorum queues, configure dead-lettering before relying on delivery limits to stop poison messages.
- Alert on channel-close bursts, broker ACK timeouts, and duplicate business side effects.
- Document exact broker/Spring versions in runbooks because `x-delivery-count` and timeout semantics shift across releases.

## 18. Anti-Patterns That Make It Worse

| Anti-pattern | Problem | Alternative |
| --- | --- | --- |
| Switching `AcknowledgeMode.AUTO` to `NONE` to stop redeliveries | Risks **losing messages** on crashes | Keep ACKs + idempotency |
| Generating a fresh `messageId` in the listener for dedup | Every delivery gets a new ID; never deduplicates | Immutable event ID from producer |
| Deduplicating via the `redelivered` flag | Misses producer republishes and edge cases | Unique business `eventId` |
| Deduplicating by `deliveryTag` | Tags are scoped only to the current channel | `(consumer_name, event_id)` in DB |
| Writing `processed=true` first then running external side effects | Crash marks processed without completing business work | Inbox insert + DB side effect in one transaction |
| Using Redis `SETNX` then DB side effects without reconciliation | Non-atomic across Redis and DB; risks loss or duplicates | Single DB transaction or orchestration/reconciliation |
| Calling `basicAck(tag, true)` with concurrent out-of-order handlers | Accidentally ACKs unfinished deliveries | ACK individually or strictly by contiguous completed tags |
| ACKing in `finally` | Deletes message even when DB failed | ACK only on success, or reject/retry per policy |
| Infinite `basicNack(requeue=true)` retries | Poison hot loops; RabbitMQ 4.3 ignores nacks in delivery-limit | Bounded delayed retry / reject + DLX |
| Setting huge `prefetch` to drive ready to 0 | Bloats unacked and crash redelivery bursts | Benchmark throughput and bound per-consumer |
| Stopping all consumer replicas simultaneously | Triggers mass simultaneous requeues | Rolling updates, graceful drain, and capacity headroom |
| Setting quorum `delivery-limit=-1` to avoid DLQs | Poison messages can loop forever | DLX + retry budget + fix root cause |
| Quorum `delivery-limit` with **no DLX** | Messages drop after repeated failures | Configure dead-lettering and monitor |
| Reading and ACKing queue messages via Management API "to peek" | Mutates message states and breaks timelines | Use read-only metrics/logs or isolated queues |
| Asserting only `received_count == N` in tests | Redeliveries can hit N even with missing unique events | Assert unique IDs and business DB state |
| Treating broker ACK as proof of async business commit | Premature ACK before async work risks data loss | ACK post-completion, transactions, and tests |

## 19. Pre-Production Handoff Checklist

| Item | Completion criteria |
| --- | --- |
| Topic understanding | Team recognizes **redelivery after consumer restart** is normal at-least-once behavior? |
| Message identity | Producer assigns immutable IDs and preserves `eventId` across retries? |
| Business dedup | Unique key and inbox insert share the same DB transaction as business mutations? |
| External side effects | Downstream payment/HTTP calls enforce idempotency keys or reconciliation? |
| Listener ACK | `AUTO`/`MANUAL`/`NONE` chosen intentionally? |
| Manual ACK | Zero double ACKs, zero wrong-channel ACKs, no reckless `multiple=true`? |
| Prefetch | Benchmarked against payload size/latency and acceptable crash burst size? |
| Shutdown | `shutdownTimeout`, `forceStop`, Kubernetes grace periods, and p99 latencies aligned? |
| Retries | Transient vs permanent errors classified with bounded attempts, backoff, and DLQ? |
| Quorum queues | Default `delivery-limit` of 20 (4.0+), 4.3 semantics, and DLX verified? |
| DLQ | Metrics, alerts, and replay runbooks exist without deleting events prematurely? |
| Broker metrics | Tracking ready, unacked, redeliveries, ACKs, consumers, and channel churn? |
| App metrics | Tracking duplicate skips, business commits, handler durations, and listener errors? |
| Fault injection | Tested process kills, commit-before-ack, poison messages, and producer duplicates? |
| Recovery | Runbook avoids automatic queue purges or mass simultaneous restarts? |
| Versions | Documented exact Spring AMQP, RabbitMQ, protocol, queue type, and policies? |

## 20. Self-Check Questions

1. Why can a consumer with `prefetch=250` cause hundreds of redeliveries when killed even though only one business method was running?
2. Does `messages_ready=0` before a restart mean all messages finished? Explain the role of `messages_unacknowledged`.
3. How does Spring `AcknowledgeMode.AUTO` differ from RabbitMQ `autoAck=true`?
4. How does the broker handle unacked deliveries when a channel or connection closes?
5. At which point in the timeline can a DB-committed message get redelivered, and how do you protect against it?
6. Why can't a new `deliveryTag` after a restart serve as a business deduplication key?
7. How do `forceStop=true` and `forceStop=false` differ for prefetched deliveries during container shutdown?
8. Why can `shutdownTimeout=5s` be too short for a listener with a 30-second p99 processing time?
9. When does `PRECONDITION_FAILED - unknown delivery tag` requeue multiple messages, and how do you fix the ACK code?
10. Does `redelivered=false` rule out a duplicate business event? Why or why not?
11. Do `x-death`, `x-delivery-count`, and `x-acquired-count` mean the same thing?
12. How did RabbitMQ 4.3 change delivery-limit counting for `basic.nack(requeue=true)`?
13. Why shouldn't you disable quorum delivery limits without an alternative retry strategy?
14. An event was processed twice after a DB-commit-before-ACK crash. Explain how a unique inbox constraint keeps side effects accurate.
15. When a handler calls an external HTTP API outside the DB, why aren't `@Transactional` + a PostgreSQL inbox alone enough for downstream exactly-once?
16. Does `defaultRequeueRejected=false` stop automatic requeues caused by process crashes?
17. Why can stateless retry advice invoke a business method multiple times even while broker `redelivered=false`?
18. A DLQ grows after three quorum queue restarts. What evidence distinguishes poison messages from prefetched deliveries hitting the delivery limit?
19. When ACK/s looks high yet inventory still decrements twice, should you investigate broker ACKs or business deduplication first?
20. Design a test that kills a consumer right after DB commit and before ACK, and list the assertions required.

## 21. Official References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual acknowledgement, automatic requeue on channel/connection closure, `redelivered` flag, delivery tags, and prefetch.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): prefetch, consumer cancellation, acknowledgement timeouts, and broker version differences.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel lifecycle, invalid tag/channel ACKs, channel closure, and unacked deliveries.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison message handling, delivery limits, `x-delivery-count`, `x-acquired-count`, and changes in **4.3**.
- [RabbitMQ — Quorum Queues 4.2](https://www.rabbitmq.com/docs/4.2/quorum-queues): legacy delivery-limit behavior for comparison when upgrading to 4.3.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, DLX policies, and routing failure behavior.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): `queue_coarse_metrics`, `queue_delivery_metrics`, queue labels, and metric cardinality.
- [RabbitMQ — HTTP API](https://www.rabbitmq.com/docs/http-api-reference): `/api/queues/{vhost}/{name}`, connection/channel endpoints.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, `acknowledgeMode`, `shutdownTimeout`, `forceCloseChannel`, `forceStop`, `batchSize`, and `messagesPerAck`.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): default prefetch and sizing by payload/ordering.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry` and graceful stop.
- [Spring AMQP — Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, Spring Retry, recoverers, and broker delivery limits.
- [Spring AMQP — Asynchronous Listener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): awaiting async completion before ACK/NACK.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, rollbacks, and proxy boundaries.

**Remember:** After a consumer restart, RabbitMQ **can redeliver every unacked delivery**, including messages that already committed to the DB before the broker observed the ACK, or prefetched messages Java code hadn't even started yet. Prefetch, `shutdownTimeout`, `forceStop`, and channel errors govern **burst size**; retries/DLX and quorum delivery limits govern persistent failures. **The reliable solution is not eliminating redelivery**, but **timely ACKs, aligned graceful shutdowns, bounded retries, controlled dead-lettering, and an idempotent inbox tied to business side effects**.
