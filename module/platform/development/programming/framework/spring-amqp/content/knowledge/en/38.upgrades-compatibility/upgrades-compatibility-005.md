# Cross-Checking Delivery Limit, Priority, and Dead-Letter Across Queue Types

## 1. Why RabbitMQ Upgrades Require Checking Each Queue Type

In the **Upgrades and Compatibility** chapter of **SPRING_AMQP**, an application may use the same `RabbitTemplate` to publish, the same `@RabbitListener` to consume, and the same exchange–queue–binding topology for routing, yet **broker behavior depends on the queue type and RabbitMQ version**.

For example, an order system uses:

- `orders.classic.q`: a classic queue with priority for urgent tasks;
- `orders.quorum.q`: a quorum queue storing critical transactions, with retries and dead-lettering;
- `orders.audit.stream`: a stream storing events so multiple consumers can replay by offset.

If you upgrade RabbitMQ from **4.2 to 4.3** without running regression tests, a consumer calling `basic.nack(tag, false, true)` to return a job to the queue may no longer be capped by the quorum `delivery-limit` as before. At the same time, priority on quorum queues shifts from **two buckets** to **32 strict priority levels**, which can starve normal jobs when urgent jobs arrive continuously.

**Core question of this lesson:** How do **delivery limit**, **message priority**, and **dead-letter exchange (DLX)** behave across **classic**, **quorum**, and **stream**, how do they change across versions, and what must a Spring AMQP application verify before deploying?

After this lesson, you will be able to:

1. Use an accurate matrix by queue type and version to make design decisions.
2. Distinguish broker-level `delivery-limit` from Java/Spring Retry retries.
3. Recognize the semantic change of `basic.nack` and `basic.reject` on quorum queues starting in RabbitMQ 4.3.
4. Configure classic priority, quorum priority, and understand why streams lack priority queue semantics.
5. Design safe DLXs, especially `at-least-once` dead-lettering from quorum queues.
6. Plan topology migrations without changing queue types in place, test against a real broker, and reconcile messages after upgrades.

> **Version scope:** This lesson compares RabbitMQ **3.13, 4.0–4.2, and 4.3+**; strict priority and delivery counting sections follow RabbitMQ 4.3/4.4 documentation. Spring AMQP API names below use `spring-rabbit` on the **AMQP 0.9.1** path. Always cross-check your actual broker version, queue type, and client before applying configurations.

## 2. Distinguishing Three Frequently Confused Mechanisms

| Concept | Effect on Messages | Who Decides? | Operational Question |
|---|---|---|---|
| **Delivery limit** | When a delivery fails too many times, the broker can drop or dead-letter the message | For quorum: broker policy/queue argument; for classic: must add a separate retry policy | "How many times can a poison message loop?" |
| **Message priority** | Selects dispatch order among messages **currently sitting in the queue** | Queue type/queue arguments combined with publisher priority | "Can urgent work jump ahead of waiting normal work?" |
| **Dead-letter exchange** | Republishes a message to another exchange after reject, TTL, max-length, or delivery-limit | DLX policy/queue argument, target binding, and broker policy | "Where do unprocessable messages go, and can they be lost in transit?" |

The three mechanisms **do not replace each other**. A high-priority queue does not speed up work when all consumers are already busy; a queue with a DLX does not automatically cap retries; a finite delivery limit **without a DLX** can still drop messages.

```mermaid
flowchart TD
    P["RabbitTemplate: publish + priority"] --> E["Exchange / routing key"]
    E --> Q["Queue type: classic or quorum"]
    Q -->|"broker prioritizes waiting messages"| C["@RabbitListener"]
    C -->|"ACK after commit"| DONE["Processed successfully"]
    C -->|"NACK/REJECT/requeue"| Q
    Q -->|"Quorum exceeds delivery limit"| X{"Has DLX?"}
    C -->|"REJECT without requeue"| X
    Q -->|"TTL / max-length"| X
    X -->|"Yes, routed properly"| DL["Dead-letter exchange → DLQ"]
    X -->|"No or unsafe"| LOST["Risk of message drop/loss"]
```

**Note:** This diagram is simplified to show flow direction. Some dead-letter triggers are not "exhausted retries"; `basic.reject(requeue=false)` dead-letters immediately if a DLX exists, regardless of `delivery-limit`. When the DLX forwards a message, it can also fail if the target is unavailable or routing is misconfigured.

## 3. Overview Matrix by Queue Type

| Feature | **Classic queue** | **Quorum queue** | **Stream** |
|---|---|---|---|
| Model | Destructive consumption queue upon ack | Replicated queue based on Raft consensus; ack removes work | Append-only log, read by offset, replayable |
| Data replication | Classic queues have no mirroring starting in RabbitMQ 4.0 | Quorum-replicated | Replicated and retained by time/size |
| **Broker delivery limit** | **No** built-in poison-message delivery limit like quorum | **Yes**: defaults to **20 starting in RabbitMQ 4.0**; unlimited by default previously | **Not applicable** as a queue; uses offsets/retention, consumer handles errors |
| **Message priority** | **Yes when enabled** via `x-max-priority`; usually 2–4 suffices | **Yes**, 4.3+ strict 0–31; before 4.3 used two normal/high buckets | **Not supported** |
| Priority when unconfigured | No priority; missing priority treated as 0 | 4.3+ always 0–31; missing priority defaults to **4** | Unused |
| **DLX as source** | **Yes**, `at-most-once` | **Yes**, `at-most-once` default; `at-least-once` can be enabled | **Not supported** |
| Can be a DLX target? | Yes | Yes | Can act as a **destination receiving** dead-lettered messages via proper routing/binding; stream does not initiate DLX itself |
| Broker poison handling | No quorum-style delivery limit; app must manage retries | Has limit and optional delayed retry (4.3+) | App manages offsets, retries, quarantine, and retention |
| Best suited for | Simple/transient queues; classic-style priority needs | Critical jobs needing replication, poison control, and safer DLX | Event logs, replay, multi-consumer fan-out, large backlog retention |

Current RabbitMQ documentation confirms classic queues have no built-in poison-message handling like quorum queues, and streams have neither `message priority` nor `dead-letter exchange` as a source queue (see official references at the end).

### 3.1. Consumer Priority vs. Message Priority

**Message priority** is a per-message property (e.g., `priority=9`). **Consumer priority** is a priority ranking among consumers subscribed to the same queue, determining which consumer the broker selects when multiple can accept work. Classic and quorum queues support consumer priority; streams do not support it in the standard queue model. The two features are not interchangeable.

### 3.2. Never Assume a Queue Is Classic by Default

RabbitMQ supports a **default queue type (DQT)** per vhost or node. If a producer or `RabbitAdmin` declares a queue without specifying `x-queue-type`, the broker applies the active DQT. DQT only affects **newly created queues** and **does not change the type of existing queues**.

In projects undergoing upgrades, declare queue types explicitly in infrastructure code/definitions and inspect actual types on the broker. Never infer the type merely from the queue name or from `QueueBuilder.durable(...)`.

## 4. Difference Matrix by RabbitMQ Version

| Version | Quorum `delivery-limit` | Quorum Message Priority | Dead-Letter and Compatibility Notes |
|---|---|---|---|
| **3.13.x** | Unlimited by default | Legacy mechanism, not 32 strict levels | Classic mirroring still in migration phase; prepare before 4.0 |
| **4.0–4.2** | **20 by default**; requeues such as `basic.nack` can increment the counter used for the limit | Two internal buckets **normal/high**, ~2:1 dispatch ratio | Classic mirrored queues removed; quorum supports `at-least-once` DLX option |
| **4.3+** | **20 by default**, but `delivery-count` increments only on real failures; `basic.nack` returning a message does not increment the count | **32 strict levels 0–31**, always enabled, missing priority defaults to 4 | Quorum delayed retry added; do not rely on `basic.nack(requeue=true)` to hit delivery limit |

Two changes from **4.2 → 4.3** impact behavioral compatibility, not API syntax:

1. Poison messages previously requeued via `basic.nack` and dead-lettered once hitting the limit may **spin indefinitely** in 4.3+ without another retry budget.
2. Quorum queues that previously shared capacity between normal/high now enforce strict multi-level priority; if high-priority messages arrive continuously, low-priority messages can experience **starvation**.

Upgrade plans must test both changes and measure real queues under production-like load and consumer prefetch.

## 5. Delivery Limit: How Classic, Quorum, and Stream Differ

### 5.1. Classic Queue: No Built-In `x-delivery-limit` Poison Protection

Classic queues support `basic.ack`, `basic.reject`, `basic.nack`, requeue, and DLX as usual. However, RabbitMQ **does not provide a built-in poison-message delivery limit for classic queues** like quorum queues. If a client throws and requeues repeatedly, the message can loop forever:

```text
classic.q -> @RabbitListener throws -> requeue
          -> @RabbitListener throws -> requeue -> ...
```

Bound retries using Spring Retry/recoverers, TTL/backoff retry queues, or job state in a database. Once the budget is exhausted, reject **without requeuing** and send the message to a properly declared DLQ.

### 5.2. Quorum Queue: Failure-Based Limit

Quorum queues track delivery metadata and provide the `x-delivery-count` header upon redelivery. Starting in RabbitMQ **4.0**, unless overridden, the default limit is **20**. When a message exceeds the limit, the broker can dead-letter it if a DLX is configured; **without a DLX, the message may be dropped**. Do not treat this as a complete business retry policy.

Configuration fields:

- `delivery-limit` in a **policy**: can be applied/updated without redeclaring the queue.
- `x-delivery-limit` in **optional queue arguments**: locked at declaration time and hard to change; if both exist, check configuration precedence rules.
- `-1`: disables the limit for legacy compatibility; **not recommended** because poison messages can create hot loops.

**Risk window:** If many unacked deliveries return simultaneously because a consumer crashes, prefetched messages may all increment their failure counts and get dropped/dead-lettered even though the handler never actually ran on each one. Choose prefetch, retries, and graceful shutdown carefully.

### 5.3. RabbitMQ 4.3+: `x-delivery-count` vs. `x-acquired-count`

This is a critical change to audit during upgrades. RabbitMQ 4.3+ separates:

- `x-acquired-count`: how many times a message was handed to a consumer; **does not prove the handler ran**.
- `x-delivery-count`: how many times delivery was considered a **real failure**, used to evaluate quorum `delivery-limit`.

| Action on **Quorum Queue 4.3+** | `acquired-count` Increments? | `delivery-count` Increments? |
|---|---|---|
| AMQP 0.9.1 `basic.nack` returning message | Yes | **No** |
| AMQP 0.9.1 `basic.reject` returning message | Yes | **Yes** |
| AMQP 1.0 `released` | Yes | No |
| AMQP 1.0 `modified(delivery-failed=false)` | Yes | No |
| AMQP 1.0 `modified(delivery-failed=true)` | Yes | Yes |
| AMQP 1.0 `rejected` | Yes | Yes |
| Client crash/connection loss with unacked delivery | Yes | Yes |
| Certain requeues from network partitions/consumer timeouts | May increment acquired | **Does not necessarily** increment delivery per broker table |

**Dangerous scenario:** `channel.basicNack(tag, false, true)` in a `MANUAL` consumer can requeue indefinitely **without incrementing `delivery-count` in 4.3+**. In 4.2 and earlier, `basic.nack` requeues counted toward the limit. If your design relied on the quorum broker to stop poison messages, adjust your strategy: use `basic.reject(tag, true)` when you genuinely want it counted as a failure, or prioritize **budgeted retries, delays, and DLQs** at the application layer. Do not blindly replace every `basic.nack` with `basic.reject` without reviewing failure paths, since `basic.reject` only handles a **single** message whereas `basic.nack` supports `multiple`.

```mermaid
flowchart TD
    D["Delivery fails on quorum 4.3+"] --> A{"Consumer outcome"}
    A -->|"basic.nack(requeue=true)"| RET["Returned to queue; delivery-count unchanged"]
    A -->|"basic.reject(requeue=true)"| FAIL["Returned to queue; delivery-count increments"]
    A -->|"basic.reject(requeue=false)"| DL["Reject immediately → DLX if present"]
    RET --> D
    FAIL --> LIM{"Exceeded delivery-limit?"}
    LIM -->|"No"| D
    LIM -->|"Yes"| DL
```

The diagram assumes a single consumer trying to process the same message and simplifies numbering details. **Do not run tight `basic.reject(requeue=true)` loops in production**: even when bounded, they still generate expensive redelivery churn. Use backoff/delayed retries and monitor message age.

### 5.4. Spring Retry Is Not Equivalent to Broker Delivery Limit

Suppose a listener is wrapped by `RetryInterceptorBuilder.stateless().maxAttempts(3)`:

```text
Broker sends delivery M1 once
    Spring Retry calls handler attempt 1 -> fail
    Spring Retry calls handler attempt 2 -> fail
    Spring Retry calls handler attempt 3 -> fail
Recoverer returns terminal error -> broker receives reject/no-requeue
```

Three Java invocations on **the same delivery** do not mean broker `x-delivery-count` incremented three times. The broker counter and Spring's retry count live in **two different layers**. If transactional/stateful retries or requeues occur between attempts, behavior differs and must be measured in real tests.

### 5.5. Stream: Retention and Offsets, Not Delivery Limit

A stream is an append-only log: consumers can re-read the same event by offset without deleting it from the stream. There is no quorum-style poison-message `delivery-limit`, and no automatic dead-lettering after N reads. Applications must manage **checkpoint offsets**, bounded retries, quarantine/correction, and retention. Events expire according to retention policies (e.g., `max-age`, `max-length-bytes`), not because a listener rejected them N times.

## 6. Message Priority: Behavior Matrix Before and After RabbitMQ 4.3

### 6.1. Classic Priority Queues: Must Declare `x-max-priority` Up Front

Classic queues are normally FIFO and only become priority queues when declared with `x-max-priority`. The message `priority` property is an unsigned integer in the AMQP 0.9.1 range `0–255`; the broker clamps values higher than the declared max down to that max. Messages without a priority are treated as **0**.

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue classic = QueueBuilder
        .durable("upgrade.classic.priority.q")
        .maxPriority(4)  // Classic: x-max-priority = 4.
        .build();
```

With max=4, priorities span 0..4; for instance, publishers send `0`, `2`, `4`. **Do not pick 255 just because the API allows it**: every level adds memory, CPU, and scheduling overhead. RabbitMQ documentation typically recommends **2–4 levels** for most workloads.

You cannot enable or change an existing classic queue's max-priority via policy alone: `x-max-priority` is an optional classic queue argument fixed at declaration time. If a queue already exists with different arguments, redeclaring can fail with `PRECONDITION_FAILED`.

### 6.2. Quorum 4.0–4.2: Two Buckets, Not Strict Priority FIFO

Quorum queues supported message priority before 4.3, but the broker mapped values into **two internal buckets**—normal and high—with roughly a **2 high : 1 normal** dispatch ratio. It did not model priorities 1, 2, 3, and 4 as independent levels like classic queues.

This helped normal messages continue draining under heavy urgent traffic, though actual delivery order still depended on prefetch, competing consumers, and redeliveries.

### 6.3. Quorum 4.3+: Strict Priority 0–31 Always Enabled

Starting in RabbitMQ **4.3**, quorum queues provide **32 priority levels (0–31)** and **do not require `x-max-priority`**. Out-of-range values are clamped; messages without a priority field default to **4**, **unlike classic's default of 0**.

```text
On quorum 4.3+:
  priority=25 -> level 25
  priority=5  -> level 5
  priority=0  -> level 0
  no priority -> level 4
  priority=200 -> clamped to 31

On classic with x-max-priority=4:
  priority=25 -> clamped to 4
  no priority -> level 0
```

This default shift **can allow messages without a priority to jump ahead of messages explicitly tagged `priority=0`** on quorum 4.3+. When multiple producers share a queue, agree on priority conventions instead of assuming "unset" is always lowest.

**Starvation:** Quorum strict priority continuously picks higher priorities ahead of waiting lower priorities, so low-priority work can wait indefinitely if urgent traffic stays high enough. Classic queues rotate across subqueues when draining, mitigating starvation differently. If every tier requires guaranteed minimum throughput, consider **separate queues for high/normal/low with dedicated worker budgets**.

### 6.4. Prefetch, Returned Messages, and Actual Ordering

Priority only applies when the broker **selects a message for dispatch**. If a consumer already prefetched 100 low-priority messages, a newly arriving high-priority message **cannot jump ahead of messages already sitting in the client buffer**.

Quorum 4.3+ also maintains a **returns queue** for messages returned via `reject`/`nack`/`modify`; those returned messages may be delivered in **return order**, not original priority order. Therefore, never test under the assumption that "every delivery across the system strictly follows descending priority".

```mermaid
flowchart LR
    X["New priority arrives at broker"] --> Q["Broker selects waiting delivery"]
    Q -->|"High before low if still waiting"| C["Consumer prefetch buffer"]
    C --> H["Current handler"]
    R["Message requeued"] --> RET["Returns queue: return order"]
    RET --> C
```

When benchmarking priority, publish all messages **before starting the consumer**, configure `prefetch=1`, and use a single consumer to observe baseline dispatch order. Afterward, be sure to add tests for concurrency, requeuing, timeouts, and backpressure.

### 6.5. Stream: No Message Priority Support

Streams target offset-based log reads and retention. They lack `x-max-priority`, priority-based dispatch, consumer priority, and classic/quorum-style DLX. If urgent events have strict SLAs, design **separate streams/partitions or pipelines** with matching consumer capacity instead of attaching `priority` and expecting the broker to reorder the log.

## 7. Dead-Lettering: Shared Causes and Safety Differences

Dead-lettering occurs on the **source queue** when RabbitMQ republishes a message to a **dead-letter exchange**. Common triggers:

1. Consumer `basic.reject` or `basic.nack` with `requeue=false`.
2. Per-message TTL expires.
3. Queue exceeds length limits under a dead-lettering overflow strategy.
4. **Quorum queue** exceeds broker `delivery-limit`.

**A queue expiring via queue TTL and being deleted does not dead-letter all its messages.** A DLX is not an automatic "backup queue"—it is an exchange that must exist, have bindings to target queues/streams, proper permissions, and operational policies.

### 7.1. Classic: At-Most-Once DLX

Classic queues support dead-letter exchanges but **do not support quorum-style at-least-once dead-lettering**. By default, the source can remove the message immediately after publishing to the DLX **without waiting for internal publisher confirms**. If the target is unavailable or routing fails, messages can be lost in transit.

Making the target DLQ a quorum queue **is not enough** to make classic-originated DLX at-least-once: that guarantee must be implemented by the **source quorum queue**.

### 7.2. Quorum: At-Most-Once Default, At-Least-Once Opt-In

Quorum queues also default to **`at-most-once` dead-letter-strategy**. To protect DLX transfers with `at-least-once`, the quorum source uses an internal consumer that retains messages awaiting dead-lettering on the source queue, publishes to targets using publisher confirms, and only marks them complete once targets confirm.

Key conditions:

| Policy Property | Required Value | Reason |
|---|---|---|
| `dead-letter-exchange` | Existing exchange name | Republish target |
| `dead-letter-routing-key` | Key matching binding (optional, recommended explicit) | Avoids unroutable drops |
| `dead-letter-strategy` | **`at-least-once`** | Enables confirmed DLX transfer |
| `overflow` | **`reject-publish`** | Cannot enable at-least-once with `drop-head` |
| `max-length` / `max-length-bytes` | Sized to capacity | Caps source backlog if target cannot accept |

Documentation for older releases also mentions requiring the `stream_queue` feature flag enabled; in newer releases it may be enabled by default, so inspect live cluster feature flags rather than toggling flags blindly.

**Trade-off:** While the DLQ is down, messages awaiting transfer stay on the source quorum queue and **count against its capacity limit**. The source can fill up and reject new publishes. Switching the policy from `at-least-once` back to `at-most-once` or changing overflow to `drop-head` can **delete unconfirmed dead letters**. That is a high-risk change—never perform it during an incident without reconciliation.

**DLQ durability:** A quorum source writes messages to disk, but when dead-lettered to a target, the message can preserve its **original delivery mode**. For messages to survive a broker restart in the target queue, the target must be durable and initial publishes should use `PERSISTENT`.

### 7.3. Streams Can Serve as DLQ Storage, Not as a DLX Source

A stream can receive messages **dead-lettered** from classic/quorum queues via an exchange/binding, making it suitable for retained error logs in some architectures. However, a **stream itself does not dead-letter failed offsets** like classic/quorum queues, and has no delivery limit or priority.

If a stream consumer hits a poisoned event, build application-level quarantine/DLQ by publishing a safe diagnostic event to another queue/stream, recording the checkpoint or failure state by `eventId`, and then deciding whether to advance the offset. **Never assume "acking" on a stream deletes the event from the log.**

### 7.4. Dead-Letter Metadata to Understand

AMQP 0.9.1 dead-lettered messages typically carry `x-death`: a broker-managed array containing queue, reason, count, and related metadata; common reasons are `rejected`, `expired`, `maxlen`, and `delivery_limit`.

Do not use `x-death.count` as a Java retry count or substitute for `x-delivery-count`. `x-death` tracks **dead-letter events**, while `x-delivery-count` is the quorum failure/redelivery counter. Client-supplied headers on publish are untrusted unless sanitized; rely only on real broker behavior and test verification.

## 8. Spring AMQP: Declaring Queues with the Right Capabilities

### 8.1. Three Queue Types via `QueueBuilder`

The example below uses **distinct names**, without attempting to alter queue type via redeclaration:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class UpgradeQueues {
    @Bean
    Queue classicPriorityQueue() {
        return QueueBuilder.durable("upgrade.classic.priority.q")
                .maxPriority(4)
                .build();
    }

    @Bean
    Queue quorumOrdersQueue() {
        return QueueBuilder.durable("upgrade.quorum.orders.q")
                .quorum()
                // Do not declare maxPriority: quorum 4.3+ natively has 0..31.
                // delivery-limit/DLX should be managed via operational policies.
                .build();
    }

    @Bean
    Queue auditStream() {
        return QueueBuilder.durable("upgrade.audit.stream")
                .stream()
                .build();
    }
}
```

This illustrates `QueueBuilder` syntax, not a recommendation to declare all three queue types for one business flow. `QueueBuilder.deliveryLimit(5)` sets the `x-delivery-limit` queue argument, which **applies only to quorum queues**; fine for isolated demos, whereas production should prefer policies so config is not locked at declaration time.

**Caution with streams:** `QueueBuilder.stream()` only declares the queue type; it does not turn a classic `@RabbitListener` into a full stream offset consumer. Use Spring Rabbit Stream / stream containers and proper offset/checkpoint APIs when implementing replay workflows.

### 8.2. Sending Messages with Priority via RabbitTemplate

```java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PriorityJobPublisher {
    private final RabbitTemplate template;

    public PriorityJobPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String exchange, String key,
                        String payload, int priority) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(exchange, key, payload, message -> {
            var properties = message.getMessageProperties();
            properties.setPriority(priority);
            properties.setMessageId(eventId);
            properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            return message;
        });
    }
}
```

**Important:**

- On classic `x-max-priority=4`, values above 4 are clamped to 4.
- On quorum 4.3+, `priority=25` stays level 25; 200 is clamped to 31.
- Never call `publish` with out-of-contract priorities expecting every queue type to interpret them identically.
- `RabbitTemplate.convertAndSend` returning normally **does not** prove the message entered the right queue. For critical paths, configure publisher confirms **and returns/mandatory**, and use a stable `eventId` across retries/outbox (never generate a new ID per attempt).

### 8.3. Manage DLX and delivery-limit via Policies

Illustrative example **for test/staging environments only** with proper permissions, after `upgrade.quorum.orders.q`, exchange `upgrade.orders.dlx`, and target bindings already exist:

```bash
# Example: policy for quorum queue, delivery-limit=5,
# at-least-once DLX, and capacity limit when target cannot receive.
rabbitmqctl set_policy upgrade-qq \
  "^upgrade\\.quorum\\.orders\\.q$" \
  '{"delivery-limit":5,"dead-letter-exchange":"upgrade.orders.dlx","dead-letter-routing-key":"failed","dead-letter-strategy":"at-least-once","overflow":"reject-publish","max-length":10000}' \
  --apply-to quorum_queues \
  --priority 50
```

**Understand the full consequences:** This policy makes the source retain unconfirmed dead letters and may reject new publishes once full; the DLX path needs bindings to target queues/streams and valid permissions. Never copy commands to production without a capacity plan and policy-change procedure.

For classic priority `x-max-priority=4`, do not expect a policy to change an already-declared max priority. You can set `dead-letter-exchange` via policy for classic/quorum, though hardcoded `x-dead-letter-exchange` on the queue can take precedence over policy values. Inspect `effective_policy_definition` and actual queue arguments via the Management API.

## 9. Spring @RabbitListener: How Retries Differ from Broker Poison Handling

### 9.1. Standard `AUTO` Acknowledgement

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuorumOrderListener {
    private final OrderProcessor processor;

    public QuorumOrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(queues = "upgrade.quorum.orders.q")
    public void onMessage(String payload) {
        try {
            processor.applyOnce(payload); // DB transaction/idempotency.
        } catch (InvalidOrderEventException invalid) {
            // Permanent: reject without requeue; DLX if configured.
            throw new AmqpRejectAndDontRequeueException("BAD_SCHEMA");
        }
        // Transient errors: governed by retry policy/container.
    }
}

interface OrderProcessor {
    void applyOnce(String payload);
}

class InvalidOrderEventException extends RuntimeException {}
```

Spring AMQP's `AcknowledgeMode.AUTO` means **the container ACKs after the method succeeds**, not broker auto-ack upon delivery. With `MANUAL`, application code must settle each delivery on the receiving channel.

`AmqpRejectAndDontRequeueException` handles **terminal errors** without requeuing; it does not imply `delivery-limit` was exhausted. Without a DLX, rejected messages may be lost. For transient errors, use bounded retries, backoff, and a clear recoverer/dead-letter path.

### 9.2. Do Not Depend on Which Settlement Command the Framework Happens to Call

RabbitMQ 4.3 distinguishes `basic.nack` from `basic.reject` when counting `delivery-count`. Spring AMQP exception handling can pass through containers, retry advice, requeue flags, stateful/stateless retries, and recoverers. **Never assume how much a broker counter increments solely because a listener threw an exception.**

To verify the contract on upgrade:

1. Identify effective `acknowledge-mode`, `defaultRequeueRejected`, and retry advice/recoverers.
2. Run a test sending a single unique event ID and force the handler to fail.
3. Observe handler invocation counts, the `redelivered` flag, `x-delivery-count`, and `x-acquired-count` per broker version.
4. Verify why the message entered the DLQ (if any), not just the Java exception.
5. If `MANUAL` code uses `basic.nack(requeue=true)`, add an application-level retry budget or update settlement intentionally.

### 9.3. Protecting Idempotency

A message whose DB transaction committed before the connection dropped prior to ACK can be redelivered. Delivery limits do not stop duplicate side effects before the limit is hit. Use a stable `eventId`, unique constraints, transactions, and an `applyOnce` handler. For external non-DB side effects, use destination-supported idempotency keys or an outbox/reconciliation ledger.

## 10. Migration: Changing Queue Types Is Not a Single Redeclare

Queue types are **immutable once created**. Switching `classic → quorum` or `classic/quorum → stream` cannot be done by changing `QueueBuilder.quorum()` and running `RabbitAdmin` against the same queue name. RabbitMQ will close the channel with `PRECONDITION_FAILED` due to inequivalent arguments.

### 10.1. Two Different Operations

| Task | Approach |
|---|---|
| **Upgrade broker version**, keep queue type | Run regression tests for delivery count, priority, DLX, and consumer behavior; check definitions/policies |
| **Switch queue type** | Provision a **new queue** with target name/type, migrate routing/producers/consumers and data per migration plan |

**Never delete a production queue to "recreate it with the right type"** before reconciling Ready, Unacked, DLQ, and outbox messages; doing so destroys data.

### 10.2. Recommended Blue–Green Plan

1. **Inventory:** export definitions and document queue types, quorum membership, policies, `x-arguments`, bindings, vhosts, DLX, and retry queues.
2. **Choose target semantics:** compare `delivery-limit`, priority defaults, dead-letter guarantees, and SLOs—not just replica counts.
3. **Provision:** create new queues, exchanges/bindings, DLQs, and policies for the target type; verify permissions.
4. **Controlled dual-write/bridge:** switch producers or use a relay to copy messages, preserving `eventId`/idempotency and checkpoints.
5. **Drain or migrate backlog:** monitor Ready/Unacked and verify each event was processed or transferred; never assume changing a binding moves existing queue contents.
6. **Canary consumers:** shift partial load and compare dead-letter reasons, priority latency, retry rates, and business outcomes.
7. **Cutover:** switch primary routing, retain a rollback plan, and decide how late-arriving messages on the old queue are handled.
8. **Retire:** delete old queues only after auditing remaining messages, DLQs, outboxes, retention, and downstream contracts.

If you change a vhost's **DQT**, only **newly created** queues take the new type. Existing queues keep their original type, and clients still passing old `x-queue-type` arguments may hit equivalence checks. RabbitMQ offers options to relax type checks in certain migration paths, but that is not an in-place data/type converter.

### 10.3. Remember Classic Mirroring Removal and Version 4.3

RabbitMQ **4.0 removed classic mirrored queues**: applications needing replicated queues should migrate to quorum/stream via a dedicated migration. RabbitMQ **4.3** also introduces changes for non-durable/non-exclusive classic queues and global QoS; even though this lesson focuses on delivery-limit/priority/DLX, review release notes and feature flags for whole-cluster upgrades.

## 11. Regression Testing: Which Checks Must Hit a Real Broker?

You cannot use Mockito to verify `RabbitTemplate.convertAndSend` and conclude the broker applied priority or dead-lettering accurately. Run integration tests with **RabbitMQ Testcontainers** or an isolated staging environment for **every version you must support**.

### 11.1. Recommended Test Matrix

| Test ID | Queue/Version | Scenario | Pass Evidence |
|---|---|---|---|
| C-01 | Classic, priority enabled | Publish priority 0/2/4 before subscribing | Dispatched in configured priority order under suitable prefetch |
| C-02 | Classic, priority disabled | Publish varying priorities | No strict priority expected; FIFO without requeue |
| C-03 | Classic + DLX | `basic.reject(requeue=false)` | Message enters DLQ; `x-death.reason=rejected` recorded |
| C-04 | Classic + transient error | Requeue multiple times | Stops only via app retry policy; do not expect broker delivery limit |
| Q-01 | Quorum 3.13 vs. 4.0+ | Repeat same poison message | Catches new default limit 20 in 4.0+ |
| Q-02 | Quorum 4.2 vs. 4.3+ | `basic.nack(requeue=true)` | 4.3+ does not increment `delivery-count` like before |
| Q-03 | Quorum 4.3+ | `basic.reject(requeue=true)` | Count increments; enters DLQ once limit exceeded if configured |
| Q-04 | Quorum 4.3+ | priority unset/0/5/25 | Unset defaults to 4; strict 0–31 before prefetch |
| Q-05 | Quorum at-most-once | Make DLX target unavailable | Identifies message loss risk |
| Q-06 | Quorum at-least-once | Stop target DLQ then recover | Source holds message awaiting confirm, then delivers to target |
| S-01 | Stream | Publish events and read by offset | Replay works; no broker DLX/priority/delivery-limit expected |
| M-01 | Migration | Redeclare same name with different type | Catches equivalence failure before production |

**Priority measurement note:** If the consumer subscribes before all three messages reach the queue, the broker may dispatch a lower-priority message first, and a later high-priority arrival **will not preempt an already-sent delivery**. Tests must assert the precondition "messages are already enqueued" and use bounded deadlines rather than fixed `Thread.sleep` calls.

### 11.2. Fault-Injection Example for Delivery Limit

```text
Given:
  RabbitMQ 4.3+, quorum queue q.it.limit with policy delivery-limit=3
  DLX q.it.dlx -> q.it.dlq exists and is properly bound
  One manual-ack consumer, prefetch=1

When:
  Publish eventId=evt-test-001
  Consumer intentionally calls basic.reject(tag, true) repeatedly

Then:
  x-delivery-count increments per failure
  Message eventually enters DLQ with reason=delivery_limit
  Consumer does not process indefinitely

Compare:
  Replace basic.reject(tag, true) with basic.nack(tag, false, true)
  RabbitMQ 4.3+ does not increment delivery-count as before
  Test must stop via fixture deadline/attempt cap, never spinning in an infinite hot loop
```

This is a **test plan**, not executed code. Never perform fault injection on production queues or a shared multi-suite broker. When done, stop the consumer, confirm zero in-flight messages, and clean up test-owned queues/DLQs/definitions.

### 11.3. Example Reading Headers in Spring AMQP

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeliveryMetadataObserver {
    @RabbitListener(queues = "upgrade.quorum.orders.q")
    public void observe(Message message) {
        Object failures =
                message.getMessageProperties().getHeaders()
                        .get("x-delivery-count");
        Object acquisitions =
                message.getMessageProperties().getHeaders()
                        .get("x-acquired-count");
        Object deaths =
                message.getMessageProperties().getHeaders()
                        .get("x-death");

        // Record safe metrics/events in tests; do not dump raw headers,
        // bodies, or tokens into production logs.
        // Specific fields present depend on queue type and broker version.
        handleMetadataSafely(failures, acquisitions, deaths);
    }

    private void handleMetadataSafely(
            Object failures, Object acquisitions, Object deaths) {
        // Implement type-checked assertions/metrics.
    }
}
```

Do not let this observer **compete on the same queue as a business listener** in the same test: it can steal messages. Use a separate test queue/context or add assertions inside the fixture listener. `x-death`/`x-delivery-count` may be absent on the first delivery, on classic queues, or over other protocol paths.

## 12. Post-Upgrade Monitoring and Runbook

### 12.1. Metrics to Co-Locate on One Dashboard

| Group | Metric/Detail | Symptom |
|---|---|---|
| Quorum delivery | Redeliveries, `x-delivery-count`, `x-acquired-count`, delayed retry | `nack` no longer hits limit; poison loop |
| DLX | Dead-letter rate by reason, DLQ ready/age, transfer failures | Missing target; source pending DLX growing |
| At-least-once DLX | Source quota, retained dead letters, reject-publish | Target down filling up source |
| Priority | Ready per level, p95 wait for high/normal/low | Strict priority starving low tier |
| Consumer | Ack/nack/reject rates, prefetch, unacked, channel closes | Crashes/timeouts increasing failed deliveries |
| Producer | Confirm ack/nack, mandatory returns | Misrouting during cutover |
| Business | Unique event IDs completed, duplicates, outbox backlog | Broker green while business side effects missing/duplicated |

### 12.2. Quick Diagnostic Runbook

| Symptom | What to Check | What Not to Do Hastily |
|---|---|---|
| Failed messages vanish after 4.0 upgrade | Quorum default limit=20; is a proper DLX attached? | Disable limit cluster-wide with `-1` |
| Poison messages never stop after 4.3 upgrade | Does consumer use `basic.nack(requeue=true)`? Where is the retry budget? | Restart all workers to "reset" |
| Normal jobs slow down after 4.3 | Quorum strict priority and prefetch; default priority 4 | Raise high priorities even higher |
| DLQ empty even though listener rejected | Does source queue have DLX, binding, permissions, strategy? | Assume an empty DLQ means everything succeeded |
| Source quorum full even though consumer rejected | At-least-once dead-letters waiting for target confirm | Switch `overflow=drop-head` to "free space", risking data loss |
| Redeclare fails during deploy | Do queue type/arguments differ from existing queue? | Delete a queue holding messages |
| Stream events never enter DLQ | Streams do not support DLX as a source | Add `x-dead-letter-exchange` to a stream expecting it to work |

### 12.3. Defining Recovery by Business Outcomes

An upgrade truly succeeds only when:

- Producers and consumers use valid topology with no unexpected `PRECONDITION_FAILED` or unroutable publishes.
- No jobs disappear due to a default delivery limit without a DLX.
- Retries are budgeted, poison hot loops are gone, and DLQ/delayed messages are reconciled.
- Low-priority work still finishes within acceptable SLOs without starvation from strict priority.
- At-least-once dead-lettering (if enabled) transfers failed messages to the target without filling up the source indefinitely.
- Redeliveries after restarts do not repeat side effects thanks to idempotency, and completed event IDs match business state.

## 13. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "`delivery-limit` applies to every queue" | Only quorum queues have this broker-level poison limit |
| "Upgrading 3.13 to 4.0 leaves retries unchanged" | Quorum default shifts from unlimited to 20 |
| "`basic.nack` and `basic.reject` behave identically on requeue" | Quorum **4.3+** does not increment `delivery-count` for `basic.nack` |
| "Having a DLX guarantees messages reach the DLQ" | DLX is also a publish; missing exchange/binding/target can drop or retain depending on strategy |
| "Quorum uses `x-max-priority` just like classic" | Quorum 4.3+ always enables 0–31; `x-max-priority` does not govern it |
| "Omitting priority means priority 0 on every queue" | Quorum 4.3+ defaults to **4**, classic defaults to **0** |
| "High priority always executes before every low-priority message" | Already-prefetched deliveries are not preempted; returned messages follow their own rules |
| "Streams automatically dead-letter on processing errors" | Streams use offsets/retention and have no source DLX |
| "Changing `QueueBuilder.quorum()` converts the old queue's data" | Queue types are immutable; migrate separately |
| "Spring Retry attempting 3 times equals broker redelivery count=3" | Spring Retry can repeat invocations on **one** delivery |
| "At-least-once DLX guarantees exactly-once business processing" | Duplicates can still occur—keep consumers idempotent; also depends on target capacity |
| "Java unit tests alone are enough to approve an upgrade" | You need broker-version-specific integration and fault tests |

## 14. Checklist Before Changing Versions or Queue Types

1. Recorded current/target RabbitMQ versions and the queue type of every queue?
2. Identified any 3.13 or 4.0–4.2 quorum queues relying on legacy requeue behavior?
3. On 4.3+, checked which consumers use `basic.nack(requeue=true)` expecting `delivery-limit` to stop loops?
4. Do quorum queues have an appropriate `delivery-limit` policy, and a DLX/retention plan when exhausted?
5. Do classic priority queues declare `x-max-priority` from creation without ad-hoc policy/redeclare changes?
6. Tested quorum 4.3+ priority default **4**, strict 0–31, starvation, and prefetch interaction?
7. Aligned priority semantics across all services publishing to the same queue?
8. Verified DLX policies, exchanges, bindings, permissions, and target queue types?
9. For quorum at-least-once DLX: configured `reject-publish`, max-length budgets, and target-down scenarios?
10. Verified DLQ durability, access controls for sensitive payloads, and a replay runbook?
11. Planned type changes via new topology/blue–green rather than redeclaring old queues?
12. Tested against real brokers for every supported version covering NACK/REJECT, priority, and dead-lettering?
13. Tracked canary event IDs across DB, outbox, DLQ, and duplicate business effects?
14. Prepared rollback/cutover plans, per-queue-type capacity plans, and post-release alert dashboards?

## 15. Exercises and Review Questions

1. Why can a classic queue with a DLX still allow a poison message to requeue forever?
2. How do RabbitMQ 3.13 and 4.0 differ in default quorum `delivery-limit`? What happens if no DLX is configured?
3. On RabbitMQ 4.3, how do `basicNack(tag,false,true)` and `basicReject(tag,true)` affect `x-delivery-count` differently?
4. How does `x-acquired-count` differ from `x-delivery-count`? Does an acquisition always mean the handler ran?
5. Spring Retry invokes a listener three times on a single delivery. Does the broker necessarily increment `delivery-count` three times?
6. On a classic queue declared with `x-max-priority=4`, at what level is a message with `priority=25` handled?
7. On quorum 4.3+, what priority is assigned to a message with no priority set? Why can this cause differences on upgrade?
8. How does quorum 4.2 normal/high distribution differ from quorum 4.3 strict priority? Propose how to protect SLAs for low-priority jobs.
9. Why does at-least-once dead-lettering on quorum queues require `overflow=reject-publish`? What happens when the DLQ stays down for a long time?
10. Does a classic source dead-lettering into a quorum target automatically achieve at-least-once dead-lettering? Explain.
11. Why do streams not use `x-max-priority` or act as a DLX source? Can a stream still store error records?
12. A `RabbitAdmin` redeclares an old queue name with `quorum()` and hits `PRECONDITION_FAILED`. Outline a zero-data-loss migration plan.
13. Design a real-broker test across 4.2 and 4.3 demonstrating the `basic.nack(requeue=true)` change.
14. With a priority queue and `prefetch=100`, why can the assertion "priority 31 always arrives before priority 0" fail?
15. If the broker is green yet business completions drop, outbox pending grows, and DLQ stays flat, can you declare the upgrade successful?

## 16. References

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery-limit`, `x-delivery-count`/`x-acquired-count`, 4.3+ priority, `at-least-once` DLX, delayed retry.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): classic `x-max-priority`, quorum strict 0–31, default priority, and starvation.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter triggers, policy config, at-most/at-least-once, `x-death`.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic features, poison-handling limits, classic mirroring removal.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): retention/offsets, feature matrix, and priority/DLX limits.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): default queue type, type immutability, property equivalence.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`/`basic.nack`/`basic.reject` semantics and requeuing.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, availability, and quorum-critical nodes.
- [Spring AMQP — QueueBuilder Javadoc](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/QueueBuilder.html): `quorum()`, `stream()`, `maxPriority()`, `deliveryLimit()`.
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, queues/exchanges/bindings, and declarables.

**Remember:** **Queue type dictates semantics.** Classic queues support priority when `x-max-priority` is enabled and DLX, but lack quorum-style delivery limits; quorum queues have a delivery limit (default 20 since 4.0), **32 strict priority levels since 4.3**, and opt-in `at-least-once` DLX; streams use offsets/retention instead of destructive acks and **have neither message priority nor source DLX**. When upgrading—especially from **4.2 to 4.3**—re-test **`basic.nack`/`basic.reject`, default message priority, retry budgets, and DLQs**, and confirm success using **`eventId` and business outcomes**, not merely a running broker.
