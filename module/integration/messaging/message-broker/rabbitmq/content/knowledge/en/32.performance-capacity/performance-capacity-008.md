# Batch Publishing, Batch Confirmations, and Latency Bounds

## Learning Objectives

In asynchronous RabbitMQ messaging systems, a producer may emit thousands of `OrderCreated`, `PaymentConfirmed`, or image-processing jobs per second. Sending one message and **waiting for its publisher confirm** before sending the next is simple to reason about yet easily throttled by network RTT and disk I/O. Conversely, grouping too many messages to publish or confirm at once can lift throughput while forcing the **first message in the batch to wait**, spiking p95/p99 latency and widening the blast radius if a connection drops.

This lesson belongs to the **Performance and Capacity** chapter of the RabbitMQ module, connecting exchanges, queues, bindings, routing, Java Client/Spring AMQP, publisher confirms, consumer ACKs, retries, DLX, quorum queues, backpressure, and observability. After this lesson, you will be able to:

1. Distinguish **pipelining multiple consecutive AMQP messages**, **waiting for publisher confirms in batches**, and **packing multiple payloads into one AMQP message**.
2. Compute the effects of `batchSize`, `maxBytes`, `maxWait`, and **in-flight** counts on throughput and latency.
3. Implement `Channel.confirmSelect()`, `waitForConfirmsOrDie()`, `addConfirmListener()`, and safely handle `multiple=true`.
4. Use `RabbitTemplate.invoke()`/`waitForConfirmsOrDie`, `CorrelationData`, and understand the limitations of `BatchingRabbitTemplate`.
5. Explain why publisher confirm ACK differs from consumer ACK, and why a timeout represents an **ambiguous/unknown state**.
6. Apply bounded in-flight windows, memory/backpressure, durable outboxes, idempotency, and error classification to prevent lost or duplicated events.
7. Set p95/p99 latency budgets, observe confirm latency, and design benchmarks/labs on classic and quorum queues.
8. Select strategies tailored for workloads prioritizing **high throughput**, **low latency**, or **high durability**.

> **Scope:** AMQP 0-9-1 via RabbitMQ Java Client and Spring AMQP. Thresholds, throughput multipliers, and latencies in example tables are **illustrative calculation scenarios**, not benchmark results of any learner system. Measure on your actual broker, disk, network, queue type, payload, and version before locking production configs.

## 1. Three Concepts All Called "Batching" That Differ Fundamentally

This is the most important distinction in the lesson.

| Approach | AMQP Messages Seen by Broker | How Publisher Confirms | Impact on Consumer |
| --- | --- | --- | --- |
| **A — Pipelined publishing:** call `basicPublish` repeatedly without waiting each time | Still **N independent messages** | Receives async confirms per sequence/tag | Consumer receives N independent deliveries |
| **B — Synchronous confirm batches:** publish N messages then call `waitForConfirmsOrDie` once | Still **N independent messages** | Waits for all confirms in the batch (on success) | Consumer receives N independent deliveries |
| **C — Payload batching:** pack N payloads into **one physical message** | **1 AMQP message** holding N records | One confirm for the combined physical message | Consumer must know how to de-batch records |

**Scale illustration:**

```text
A. Pipelined publishing:
   publish(E1), publish(E2), publish(E3)
   -> broker receives 3 AMQP messages
   <- confirm tag1 / tag2 / tag3 (possibly grouped)

B. Batch confirmation:
   publish(E1), publish(E2), publish(E3)
   waitForConfirmsOrDie(timeout)
   -> broker still receives 3 AMQP messages
   -> producer waits for the whole group to confirm

C. Payload batching:
   encodeBatch([E1,E2,E3]) -> publish(BATCH)
   -> broker receives 1 AMQP message
   -> 1 confirm for BATCH
   -> consumer must de-batch to process E1/E2/E3
```

**Never confuse** "RabbitMQ grouping publisher confirms with the `multiple=true` flag" with "RabbitMQ automatically merging multiple message payloads into one message". Grouped publisher confirms reduce protocol confirmation chatter; they **never** alter how many messages route into queues.

### A Business Example

If three `order.created` events belong to three independent orders, Approaches A and B preserve per-order routing, TTL, dead-lettering, and idempotency. Approach C forces consumers to parse a **shared envelope**, raising hard questions: if one record fails, do you ACK/NACK the whole batch or split per record? Therefore never choose payload batching solely for higher raw throughput.

## 2. Throughput, Latency, and Latency Budgets

### 2.1. Metrics That Are Not Interchangeable

| Metric | Unit | Meaning |
| --- | --- | --- |
| Producer throughput | messages/second | Messages emitted by the producer per second |
| Confirmed throughput | confirmed messages/second | Publishes confirmed by the broker per second |
| End-to-end throughput | business events completed/second | Business-completed events; often differs from confirmed throughput |
| Publish→confirm latency | milliseconds | Time from publish until producer knows ACK/NACK |
| Enqueue/batch wait | milliseconds | Time a payload waits in buffer prior to publishing |
| Consumer processing latency | milliseconds | Time from delivery to DB/business commit |
| End-to-end latency | milliseconds | From event generation to downstream business completion |
| p50, p95, p99 | milliseconds | Percentiles; p99 is the bound not exceeded by ~99% of observations |
| In-flight messages | count, bytes | Sent publishes awaiting confirms; governs memory/risk window |

**p99 matters:** raising mean throughput fails if the slowest 1% miss deadlines. Evaluate **p50/p95/p99 together**, never mean or messages/second alone.

### 2.2. End-to-End Latency Has Multiple Stages

\[
L_{\mathrm{e2e}} =
L_{\mathrm{buffer}}+
L_{\mathrm{send}}+
L_{\mathrm{broker/queue}}+
L_{\mathrm{queue\ wait}}+
L_{\mathrm{consumer}}+
L_{\mathrm{downstream}}
\]

This is an approximate budget model; stages are not always strictly sequential—publishing and consuming overlap, retries can occur, or delivery may begin before the publisher sees its confirm. Still, it shows **batch wait is not the only latency**.

Example SLO: events must complete within 500 ms at p95. If batching takes 50 ms, confirm/broker 100 ms, queue wait 50 ms, and consumer 200 ms, only **100 ms** remain for network jitter, DB variance, and overhead. Raising batch wait from 50 to 400 ms breaks the SLO even if producer throughput climbs.

```mermaid
flowchart LR
    A["Event created"] --> B["Buffer up to maxWait"]
    B --> C["basic.publish"]
    C --> D["Broker accept / replicate"]
    D --> E["Publisher confirm"]
    D --> Q[("Queue Ready")]
    Q --> F["Consumer process + ACK"]
    E -. "Does not mean consumer finished" .-> F
```

### 2.3. Throughput vs. Latency Trade-Off

Suppose app-to-broker RTT is 20 ms. If a producer **waits for confirm on every message** with only one publish outstanding, theoretical throughput from waiting alone is roughly capped at:

\[
T_{\text{one-at-a-time}}\ \lesssim\
\frac{1}{0.020\ \mathrm{s}}=50\ \mathrm{messages/s}
\]

This models **wait-time limitation alone**, omitting encoding, transfer, disk, Raft, and scheduling. Allowing 100 outstanding publishes lets pipelining overlap wait times and raise throughput significantly when the broker has capacity—though it does **not guarantee** 5,000 messages/s.

Little's Law for steady-state systems sizes the in-flight window:

\[
N_{\mathrm{inflight}}\approx
\lambda_{\mathrm{confirmed}}\times W_{\mathrm{confirm}}
\]

Where `lambda` is confirmed throughput (messages/s) and `W` is **mean confirm wait time** (seconds). At 2,000 messages/s and 0.04 s mean confirm latency, steady state holds ~**80 outstanding messages**. This is an approximation; never swap p99 for the mean and treat it as an identity.

## 3. What Are Publisher Confirms and How Far Do They Guarantee?

In RabbitMQ AMQP 0-9-1, publisher confirms are enabled **per channel**:

```java
Channel channel = connection.createChannel();
channel.confirmSelect();
// Then publish and await/handle broker basic.ack/basic.nack.
```

When a publish routes to a durable queue, confirmation depends on message/queue durability and required disk operations; on **quorum queues**, confirm means acceptance by majority replicas per queue semantics. The broker emits confirms **asynchronously**, with no fixed delay or strict publish-order guarantee. Persistent/durable messages in particular incur latency from disk flushing or Raft replication.

**Publisher confirm ACK does NOT mean:**

- Consumers received delivery or ACKed.
- Consumers wrote to a database or finished API calls.
- Database + RabbitMQ work formed an atomic transaction.
- The message definitely routed to the **intended** queue unless mandatory returns were checked.
- Data survives **every conceivable catastrophe**, such as permanent loss of an entire majority.

### Mandatory Returns Must Accompany Confirms

A publish to an existing exchange whose routing key **matches no queue** can still receive `basic.ack` (the broker processed the publish even with zero destination queues). To detect this, set `mandatory=true` and handle `basic.return`, which normally arrives before the confirm ACK.

```text
publish(E42, mandatory=true)
    | destination queue exists? -> broker accept -> confirm ACK/NACK
    | no destination queue?     -> basic.return(NO_ROUTE) -> confirm ACK

ACK + basic.return => UNROUTABLE, NOT delivered to any business queue.
```

For a **non-existent** exchange, the broker closes the channel with a protocol error rather than sending a normal `basic.return`. Applications must distinguish configuration/routing errors from transient network errors.

## 4. Group Confirm Mechanics: Sequence Numbers and `multiple`

Once a channel enters confirm mode, the client tracks a publish sequence number incremented on each publish on that channel. The broker sends:

- `basic.ack(deliveryTag, multiple=false)`: confirms only the publish with sequence `deliveryTag`.
- `basic.ack(deliveryTag, multiple=true)`: confirms **all unsettled publishes with sequence ≤ deliveryTag**.
- `basic.nack(deliveryTag, multiple=...)`: identical selection rule, rejecting the matching group.

Example:

```text
Published: #1 #2 #3 #4 #5 #6
Pending:   {1,2,3,4,5,6}

Broker: basic.ack(tag=4, multiple=true)
=> Mark ACK: 1,2,3,4
=> Pending: {5,6}

Broker: basic.nack(tag=6, multiple=false)
=> Mark NACK: 6
=> Pending: {5}

Broker: basic.ack(tag=5, multiple=false)
=> Pending: {}
```

**Never** assume a confirm callback represents exactly one message. Nor should you confuse publisher confirm sequence numbers on a **publisher** channel with consumer delivery tags on a **consumer** channel: the two namespaces are independent and reset on every new channel.

## 5. Strategy 1 — Confirm Per Message: Easy to Reason About, Wait-Heavy

Java Client illustration:

```java
package com.example.rabbitmq.performance;

import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;

public final class OneByOnePublisher {
    public static void send(
            Channel channel, String exchange,
            String routingKey, Iterable<String> payloads)
            throws Exception {

        channel.confirmSelect(); // Call once on a new channel.

        for (String payload : payloads) {
            channel.basicPublish(
                    exchange, routingKey, true, null,
                    payload.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);
        }
    }
}
```

This snippet **only demonstrates mechanics**; it lacks `basic.return` callbacks, outbox persistence, and delivery properties. Production requires setting `contentType=application/json`, persistent delivery mode when needed, and return handling.

**Pros:** trivial to track which message is waiting; max in-flight ≈ 1. **Cons:** against remote brokers, every message stalls for at least one full confirm round trip before the next sends, underutilizing bandwidth and broker batch disk/replication writes.

## 6. Strategy 2 — Publish N Messages, Then Wait Together for Confirms

With confirm batching, messages remain separate AMQP deliveries; the producer simply **waits once for the whole batch**. RabbitMQ Java Client provides `Channel.waitForConfirmsOrDie(timeout)`.

### 6.1. Synchronous Batch Confirm in Java Client

```java
package com.example.rabbitmq.performance;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class FixedBatchConfirmPublisher {
    private static final int BATCH_SIZE = 100;
    private static final long CONFIRM_TIMEOUT_MS = 5_000;

    public record Event(String eventId, String jsonBody) {}

    public void publish(
            Channel channel,
            String exchange,
            String routingKey,
            List<Event> events) throws Exception {

        // Example: uses a fresh channel managed by the caller.
        channel.confirmSelect();

        int pendingCount = 0;
        for (Event event : events) {
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId(event.eventId())
                            .contentType("application/json")
                            .deliveryMode(2)
                            .build();

            channel.basicPublish(
                    exchange, routingKey, true, props,
                    event.jsonBody().getBytes(StandardCharsets.UTF_8));

            pendingCount++;
            if (pendingCount == BATCH_SIZE) {
                channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
                pendingCount = 0;
            }
        }

        // Must flush the trailing batch if total count is not a multiple.
        if (pendingCount > 0) {
            channel.waitForConfirmsOrDie(CONFIRM_TIMEOUT_MS);
        }
    }
}
```

**How it works:** the publisher invokes `basicPublish` 100 times consecutively, then awaits confirms for all 100 messages. If all ACK within timeout, it proceeds to the next batch. On NACK or timeout, the method throws—using this helper alone, the producer **does not know exactly** which subset succeeded on the broker.

> **Example limitations:** omits a `ReturnListener`; `mandatory=true` emits a return when unroutable, which does **not** cause `waitForConfirmsOrDie` to fail by default. The snippet also lacks retries: production needs a durable outbox tracking `eventId` per attempt and must not mark an event routed if `basic.return` fired.

### 6.2. Why a Batch Timeout Does Not Mean All N Messages Are Lost

Suppose a batch holds `E1..E100`, and the connection drops after the broker confirmed 95 publishes, committed 3 whose confirms were still in transit, and never received 2. Without per-sequence confirm tracking, the producer knows only **batch incomplete / UNKNOWN**.

**Wrong:** "All 100 messages definitely failed to publish; re-sending everything cannot cause duplicates."

**Right:** "Exact per-message state is unknown; keep durable event state and retry cleanly. Some events may produce **duplicate physical deliveries**, so consumers must be idempotent."

### 6.3. Combine Count Caps with Byte Caps

A fixed 100-message batch varies wildly in size:

| Payload per Message | 100 Messages | Implication |
| ---: | ---: | --- |
| 0.5 KiB | ~50 KiB body | Fine for small tests |
| 10 KiB | ~1 MiB body | Significant bandwidth and buffer rise |
| 1 MiB | ~100 MiB body | Excessive for most pipelines; overload risk |

Never rely on `BATCH_SIZE` alone. Any producer buffering batches needs **three limits**: record count, total bytes, and wait duration, plus an overall cap on **unconfirmed** messages/bytes. A single message exceeding `maxBytes` must be **rejected per contract** rather than silently inflating a batch.

## 7. Strategy 3 — Asynchronous Publisher Confirms with Bounded In-Flight Window

Publishers do not need to wait on each `basic.ack` before sending the next message. Java Client provides async listeners:

```java
channel.confirmSelect();
channel.addConfirmListener(
        (sequenceNumber, multiple) -> onAck(sequenceNumber, multiple),
        (sequenceNumber, multiple) -> onNack(sequenceNumber, multiple));
```

In **pipelined publishing**, the producer sends continuously within a **maximum allowed window**, maintaining a `publishSeqNo → eventId/attemptId` map. When ACK/NACK callbacks arrive:

1. Resolve all sequences covered by `multiple`.
2. Push outcomes to a fast **completion queue** or state machine.
3. Release slots so the publisher can emit subsequent events.
4. Perform persistence/retry work outside the I/O callback thread.

```mermaid
sequenceDiagram
    autonumber
    participant O as Durable Outbox
    participant P as Publisher Thread
    participant B as RabbitMQ
    participant K as Confirm Callback
    participant S as Settlement Worker
    P->>O: Read unconfirmed eventIds E1..E4
    P->>B: basic.publish(E1..E4), without waiting per ACK
    Note over P: Bounded in-flight = 4
    B-->>K: basic.ack(tag=3, multiple=true)
    K->>S: ACK E1,E2,E3
    K-->>P: Release 3 slots
    S->>O: Mark confirmed if routing succeeded
    B-->>K: basic.nack(tag=4, multiple=false)
    K->>S: NACK E4
    S->>O: Retain E4, retry with backoff
```

**Critical rule:** confirm listeners can run on internal client I/O threads; never call `basicPublish` or blocking RabbitMQ operations directly inside the I/O callback. Never run slow JDBC transactions inside the callback; hand results off to another worker.

### 7.1. Java Client — Bounded Window and Confirm Map

The example below assumes **one publishing thread** owns the channel. An application-level `OutboxWorker` must drain and persist settlements; this is not a complete production framework.

```java
package com.example.rabbitmq.performance;

import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.Semaphore;

public final class BoundedAsyncConfirmPublisher {
    private static final int MAX_IN_FLIGHT = 500;

    public enum Status { ACK, NACK, UNKNOWN }
    public record Settlement(String eventId, Status status) {}

    private final Semaphore slots = new Semaphore(MAX_IN_FLIGHT);
    private final ConcurrentNavigableMap<Long, String> pending =
            new ConcurrentSkipListMap<>();
    private final ConcurrentLinkedQueue<Settlement> completed =
            new ConcurrentLinkedQueue<>();

    public void enableOnNewChannel(Channel channel) throws Exception {
        channel.confirmSelect();

        channel.addConfirmListener(
                (tag, multiple) -> settle(tag, multiple, Status.ACK),
                (tag, multiple) -> settle(tag, multiple, Status.NACK));
    }

    // Only one thread may call this method on the same channel.
    public void publish(
            Channel channel, String exchange,
            String routingKey, String eventId, String json)
            throws Exception {

        // Backpressure when prior publishes lack confirmations.
        slots.acquire();
        long seq = channel.getNextPublishSeqNo();
        pending.put(seq, eventId);

        var properties = new AMQP.BasicProperties.Builder()
                .messageId(eventId)
                .contentType("application/json")
                .deliveryMode(2)
                .build();

        try {
            channel.basicPublish(
                    exchange, routingKey, true, properties,
                    json.getBytes(StandardCharsets.UTF_8));
        }
        catch (Exception ex) {
            // Publish may have been partially sent: outcome is uncertain.
            if (pending.remove(seq) != null) {
                completed.add(new Settlement(eventId, Status.UNKNOWN));
                slots.release();
            }
            throw ex;
        }
    }

    private void settle(long tag, boolean multiple, Status status) {
        if (multiple) {
            var snapshot = new ArrayList<>(
                    pending.headMap(tag, true).entrySet());
            for (Map.Entry<Long, String> item : snapshot) {
                if (pending.remove(item.getKey(), item.getValue())) {
                    completed.add(
                            new Settlement(item.getValue(), status));
                    slots.release();
                }
            }
        }
        else {
            String eventId = pending.remove(tag);
            if (eventId != null) {
                completed.add(new Settlement(eventId, status));
                slots.release();
            }
        }
    }

    // Poll continuously from a DIFFERENT worker, not the confirm callback thread.
    public Settlement pollCompleted() {
        return completed.poll();
    }
}
```

**Production hardening required:**

- This is a **mechanism demo**: on connection/channel close, settle all remaining `pending` entries as `UNKNOWN`, release slots, open a fresh channel, and start a fresh sequence map. Never reuse old sequences on a new channel.
- `ConcurrentLinkedQueue` grows unbounded if the settlement worker stalls; production needs a **bounded completion queue** or durable reconciliation when full. Never drop completion signals and delete outbox rows.
- Conditional `pending.remove` avoids double-releasing permits if callbacks overlap. On a real channel, the broker settles each sequence once via ACK or NACK.
- In-memory `eventId` maps recover after crashes only when backed by a **durable outbox**.
- `mandatory=true` requires a dedicated **ReturnListener**. `ACK` implies **CONFIRMED/ROUTED** only when **no** corresponding return arrived. Correlate returns via `messageId`/attempt metadata or higher-level correlation—not sequence callback alone.
- Callbacks must never sleep, hold long locks, call `basicPublish`, or run blocking DB writes. Delegate retries to a sender worker.
- This pattern assumes **one publisher thread per channel**; sharing a `Channel` across concurrent publishing threads without strict synchronization corrupts wire framing.

### 7.2. Bounded In-Flight Differs from Batch Size

`BATCH_SIZE=100` bounds a wait group or payload envelope; `MAX_IN_FLIGHT=500` bounds **sent yet unsettled** messages on the channel/worker. They are independent:

```text
Batch flush: max 100 records or 20ms or 256KiB
Confirm window: max 500 AMQP messages
Outstanding: 480

If publisher wants to send 100 more messages:
  only 20 slots remain -> must await confirms or
  apply backpressure rather than buffering 100 unboundedly in RAM.
```

In production, also bound **outstanding bytes**, since 500 1-KiB messages differ drastically from 500 1-MiB messages. Pair a message-count semaphore/cap with a byte budget when payload sizes vary.

## 8. Designing Batches by Count, Byte Size, and Wait Timeout

A batcher should enforce at least three flush triggers:

\[
\operatorname{flush}\iff
(count\geq N_{\max})
\lor(bytes\geq B_{\max})
\lor(elapsed\geq W_{\max})
\]

Example configuration **to study, not a production default**:

```yaml
publisher:
  batch:
    max-messages: 100
    max-bytes: 262144      # 256 KiB payload
    max-wait-ms: 20
  confirms:
    timeout-ms: 5000
    max-in-flight-messages: 500
    max-in-flight-bytes: 8388608  # 8 MiB
```

### 8.1. Is a Larger Batch Size Always Better?

No. At low traffic, a producer without `maxWait` **stalls waiting to accumulate N messages**. At steady arrival rate `lambda` events/s, ideal fill time for a batch of N is:

\[
W_{\mathrm{fill}}\approx\frac{N-1}{\lambda}
\]

At 20 events/s with `N=100`, waiting for 100 events takes nearly **4.95 seconds**—unacceptable for a 200 ms API/event deadline. `maxWait=20ms` flushes partial batches promptly, though at low volume batching yields minimal throughput gain.

For full batches of N under uniform arrivals, mean buffer wait across events in the batch is roughly:

\[
E[W_{\mathrm{buffer}}]\approx\frac{N-1}{2\lambda}
\]

Both formulas assume **uniform** arrivals and zero timer jitter; bursty/Poisson traffic, heavy tails, and backpressure shift real values. Measure p95/p99 directly to validate settings.

### 8.2. Byte Limits Matter More Than Item Counts When Sizes Vary

Never assemble a 100-message batch if one outlier record already weighs 10 MiB. A batcher should:

1. Validate `body.length <= perMessageLimit` before accepting.
2. If appending a message would exceed `maxBytes`, flush the current batch first.
3. If the message itself exceeds `perMessageLimit`, reject/quarantine per contract instead of packing an oversized batch.
4. When `maxWait` expires with just 1–2 messages, flush the partial batch.
5. Before publishing, check **in-flight count + byte budgets** rather than aggregating locally and overwhelming the broker.

### 8.3. `maxWait` Timer Is Not Confirm Deadline

Distinguish these clocks:

| Clock | Starts | Ends / Timeout |
| --- | --- | --- |
| `maxWait` | Event enters batch buffer | Batch flushes to transport |
| `confirmTimeout` | Publish attempt sent to broker | Confirm ACK/NACK arrives or deadline expires |
| `businessDeadline` | Event or business request created | Consumer side effect commits |
| `retryBackoff` | Attempt NACKed/UNKNOWN | Next attempt dispatches, with jitter |

If end-to-end SLO is 300 ms while `confirmTimeout=5s`, the app must still respect business deadlines first; confirm timeouts do not enforce latency SLOs. **A timeout does not prove the broker failed to store the message**, so never automatically "re-emit with a new event ID".

### 8.4. Tail Latency and Head-of-Line Blocking

With synchronous confirm batching, 99 ACKed messages can stall on the producer thread waiting at `waitForConfirmsOrDie` for the 100th message. That is **head-of-line blocking** at batch boundaries. Large batches lift average throughput while hurting p99 whenever a few messages hit slow disks, routing, or quorum paths.

Async per-sequence confirms advance each ACKed event immediately without waiting for the "slowest message in the batch", at the cost of more complex correlation, retry, and window-bounding logic.

## 9. Spring AMQP: Two Distinct Batching and Confirm Mechanisms

In Spring, separate these two APIs:

1. **`RabbitTemplate.invoke()` + `waitForConfirmsOrDie()`**: sends multiple **independent** AMQP messages on one scoped channel, then awaits confirms for the group.
2. **`BatchingRabbitTemplate` + `SimpleBatchingStrategy`**: packs **multiple app payloads into one physical AMQP message** using a batch wire format that receivers must de-batch.

They affect retries, DLQs, and broker queue depth completely differently. **Never** pick `BatchingRabbitTemplate` simply because you want batched publisher confirms.

### 9.1. Dependencies

For Spring Boot 3.x / 4.0–4.1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

For Spring Boot 4.2+ with AMQP 0-9-1:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-rabbitmq</artifactId>
</dependency>
```

Use only the starter matching your Spring Boot line, letting the BOM manage Spring AMQP/Java Client versions. The examples below illustrate API usage; running them requires an existing `orders.events` exchange, `orders.created` routing key, and queue/binding.

### 9.2. Spring `RabbitTemplate.invoke` — Confirm Batch

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: simple
    publisher-returns: true
    template:
      mandatory: true
```

`publisher-confirm-type=simple` fits scoped operations/waits; to reconcile **individual messages** via `CorrelationData`, use `correlated` as in the next section and never mix both strategies on the same attempt.

```java
package com.example.orders.publisher;

import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringConfirmBatchSender {
    private final RabbitTemplate rabbit;

    public record Event(String eventId, String json) {}

    public SpringConfirmBatchSender(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publishBatch(List<Event> events) {
        rabbit.invoke(template -> {
            for (Event event : events) {
                var p = new MessageProperties();
                p.setMessageId(event.eventId());
                p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

                template.send(
                        "orders.events", "orders.created",
                        new Message(event.json().getBytes(
                                StandardCharsets.UTF_8), p));
            }

            // Wait for all outstanding publisher confirms on this
            // invoke() scoped channel; never call outside invoke().
            template.waitForConfirmsOrDie(5_000);
            return null;
        });
    }
}
```

`RabbitTemplate.waitForConfirmsOrDie` is valid **only inside `invoke()`**, because Spring caches/pools channels and requires a dedicated channel for that scope. Code must still handle returned/unroutable errors and exceptions/timeouts using an outbox. Never enable `@Transactional` channel transactions to "make confirms safer": AMQP transactions and publisher confirms **cannot share the same channel**, and AMQP transactions do not turn DB + RabbitMQ into XA.

### 9.3. Spring `RabbitTemplate` Correlated — Per-`eventId` Confirm

To avoid blocking publisher threads, configure:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Sending one attempt and handling the future:

```java
package com.example.orders.publisher;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class CorrelatedPublisher {
    private final RabbitTemplate rabbit;
    private final PublishSettlementSink sink;

    public CorrelatedPublisher(
            RabbitTemplate rabbit, PublishSettlementSink sink) {
        this.rabbit = rabbit;
        this.sink = sink;
    }

    public void sendAttempt(
            String eventId, String json) {
        String attemptId = eventId + ":" + UUID.randomUUID();
        var correlation = new CorrelationData(attemptId);

        rabbit.convertAndSend(
                "orders.events", "orders.created",
                json, correlation);

        correlation.getFuture().orTimeout(
                5, TimeUnit.SECONDS).whenComplete((confirm, error) -> {

            if (error != null) {
                sink.enqueueUnknown(eventId, attemptId);
                return;
            }
            if (!confirm.isAck()) {
                sink.enqueueNack(eventId, attemptId);
                return;
            }
            if (correlation.getReturn() != null) {
                sink.enqueueUnroutable(eventId, attemptId);
                return;
            }
            sink.enqueueConfirmed(eventId, attemptId);
        });
    }
}
```

`PublishSettlementSink` is an app-implemented interface with `enqueueUnknown`, `enqueueNack`, `enqueueUnroutable`, and `enqueueConfirmed`. **Never** treat the completion callback as a safe DB transaction: hand outcomes off to a durable outbox worker. `orTimeout` completes the future exceptionally on deadline; if a late confirm arrives afterward, outbox reconciliation handles the ambiguity. Keep **business `eventId` constant**, generating a fresh `attemptId` per send.

**Note:** `RabbitTemplate.convertAndSend(String json, ...)` sets content type per the configured converter—it does not guarantee `application/json` by default. For standard JSON interoperability, configure a JSON converter or `MessagePostProcessor` and set `messageId`/`contentType` explicitly rather than relying on variable names.

### 9.4. Spring `BatchingRabbitTemplate`: One Physical AMQP Envelope

Spring AMQP provides:

- `BatchingRabbitTemplate`.
- `SimpleBatchingStrategy(batchSize, bufferLimit, timeout)`.
- `TaskScheduler` to flush batches on timeout.

Wiring example for apps **deliberately opting into a batched wire format**:

```java
package com.example.orders.config;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.BatchingRabbitTemplate;
import org.springframework.amqp.rabbit.batch.SimpleBatchingStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.TaskScheduler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Configuration(proxyBeanMethods = false)
public class PhysicalBatchConfiguration {

    @Bean
    ThreadPoolTaskScheduler publisherBatchScheduler() {
        var scheduler = new ThreadPoolTaskScheduler();
        scheduler.setPoolSize(1);
        scheduler.setThreadNamePrefix("rabbit-batch-");
        return scheduler;
    }

    @Bean
    BatchingRabbitTemplate physicalBatchTemplate(
            ConnectionFactory connectionFactory,
            TaskScheduler publisherBatchScheduler) {

        var strategy = new SimpleBatchingStrategy(
                100, 256 * 1024, 20);

        return new BatchingRabbitTemplate(
                connectionFactory, strategy, publisherBatchScheduler);
    }
}
```

The batcher dispatches a physical message upon hitting count, byte limit, or timeout; `SimpleBatchingStrategy` prepends a **4-byte length prefix** before each sub-message and sets `springBatchFormat=lengthHeader4`. Spring AMQP listener containers normally **de-batch by default**. This is an explicit wire contract, **not** the broker natively understanding JSON arrays.

**Latency-bound caveat:** Spring docs describe `SimpleBatchingStrategy`'s `timeout` as the inactivity delay to flush a partial batch **when no new messages arrive**; do not assume it enforces a hard cap on how long the **first** event sits buffered under steady trickling traffic. If SLOs require strict `oldest-buffered-age <= maxWait`, track the first buffered event's age explicitly or build a custom batching strategy and test it. `bufferLimit` also **does not cap a single oversized message** by itself, so apps must validate individual sizes pre-send.

**Consequences to evaluate before enabling:**

1. N sub-messages travel as **one AMQP message** → one broker delivery tag for the envelope, so broker ACKs cannot settle sub-messages individually.
2. If one record fails de-batching/processing, **the entire physical batch may be rejected**. Engineer poison handling, DLQ, and idempotency accordingly.
3. Buffered payloads sit **in RAM prior to flush**; crashing pre-flush loses unpersisted events unless backed by an outbox or replayable source.
4. Exchange/routing keys under `SimpleBatchingStrategy` must be compatible within a batch; never mix events needing different routes. Envelope properties are taken from the first message; do not batch records needing distinct content types, TTLs, or headers if receivers rely on them.
5. `BatchingRabbitTemplate` `send(..., CorrelationData)` overloads may **bypass batching** (check your version's Javadoc). Never assume every sub-event gets an independent correlated confirm.
6. Unsuitable when individual events require per-message TTL, DLX, retries, priority, or broker-level error isolation.
7. Validate `batchSize`, `bufferLimit`, and `timeout` **by bytes and p99**, not event count alone.

**Recommendation:** if your goal is solely higher publish throughput while keeping messages independent, prefer **publisher confirm batching** or **async pipelined confirms** before changing wire format with `BatchingRabbitTemplate`.

## 10. RabbitMQ Broker Can Still Bottleneck Even with Good Producer Batching

Throughput is not governed solely by batch size. The broker must route, enqueue, possibly fsync or Raft-replicate, and consumers must keep pace.

| Factor | Typical Impact | What to Watch |
| --- | --- | --- |
| Queue type: classic vs. quorum | Quorum requires replica majority and replication work; classic has different semantics | Publisher confirm latency, queue type, Raft members |
| Persistent messages + durable queue | Durable storage path; disk I/O governs confirms | Disk latency/throughput, alarms, confirm p99 |
| Matched queue count on exchange | Fanout/multi-binding creates multiple queue copies | Route fanout, queue ingress, broker CPU |
| Message body size | RAM, socket, serialization, disk bandwidth | Message bytes/s and body-size histograms |
| Network RTT/loss/jitter | Raises confirm latency, retries, unknown outcomes | RTT/p99, connections, packet retransmits |
| Memory / disk alarms | Can block publisher connections | Blocked connections, disk free, memory watermark |
| Broker flow control | Throttles publishers when queues/broker lag | Connection state `flow`, publish rate |
| Queue backlog | Raises memory/disk and end-to-end latency | Ready/Unacked/Total, oldest age |
| Consumer ACK/prefetch | Under-provisioned consumers build backlog | Ack rate, unacked, prefetch, processing p95 |
| Channel / connection churn | Burns CPU/handshakes/GC; drops in-flight confirms | Channels created/sec, client reconnects |

RabbitMQ applies **connection flow control** and **memory/disk alarms** to protect against producer overload. When alarms fire, publisher connections block, raising send/confirm latency and timeouts. Raising batch size or `maxInFlight` during flow control simply **piles data up in the client**, never speeding up the broker.

### 10.1. Confirms on Durable/Quorum Queues

Publisher confirms report **broker acceptance**, not consumer ACKs. Timing depends on queue type, persistence, and replication state:

- For persistent messages routed to durable queues, the broker confirms once queue durability conditions are met; batched disk flushes can make individual confirms take **tens to hundreds of milliseconds** under load.
- For quorum queues, the message must be accepted by the Raft majority; a slow follower, network partition, or saturated disk pushes confirm tail latency up.
- For publishes routed to multiple queues, the broker waits per all matching destinations before confirming—never extrapolate from the fastest queue.
- Unroutable messages can still confirm ACK; `mandatory=true` and returns verify routing separately.

Never try to "fix" confirm p99 using consumer `autoAck=true`: consumer acknowledgement and publisher confirmation are **independent mechanisms**.

### 10.2. Transactions Are Not a Better "Batch Confirms"

AMQP `tx.select/tx.commit/tx.rollback` creates channel transactions that add heavy round trips and overhead—unsuitable for throughput tuning. **Publisher confirms and channel transactions cannot run simultaneously on the same channel.** For reliable high-volume publishing, use confirms + a durable outbox rather than `txCommit()` to "safely batch messages".

## 11. Mid-Batch Failures: Managing UNKNOWN, NACK, and UNROUTABLE

Under async publishing, every event attempt should follow an explicit state machine:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Outbox insert + DB commit
    PENDING --> INFLIGHT: basic.publish attempt
    INFLIGHT --> CONFIRMED: ACK, no return
    INFLIGHT --> UNROUTABLE: basic.return
    INFLIGHT --> NACKED: Publisher NACK
    INFLIGHT --> UNKNOWN: Timeout / connection closed
    UNKNOWN --> INFLIGHT: Retry same eventId, new attemptId
    NACKED --> INFLIGHT: Retry with backoff
    UNROUTABLE --> PENDING: Fix route/topology before retry
    CONFIRMED --> [*]: Mark outbox complete
```

**Never assume UNKNOWN means FAILED.** Confirm responses can vanish after broker acceptance. Retrying with a **new event ID** prevents consumers from deduplicating by event ID. Maintain:

- Immutable `eventId`: identifies the **business event**.
- Per-attempt `attemptId`: identifies each send attempt.
- `CorrelationData` or sequence number: maps an attempt/channel.
- `outbox_status`: `PENDING`, `IN_FLIGHT`, `CONFIRMED`, `NACKED`, `UNKNOWN`, `UNROUTABLE`.
- Consumer `inbox(eventId)` or unique business constraints ensuring **idempotent side effects**.

### Publisher Batching Failure Matrix

| Situation | What the Producer Knows | How to Handle |
| --- | --- | --- |
| All 100 messages in batch ACKed | Broker accepted every publish per confirms | Mark events confirmed if routing succeeded |
| One publish NACKed | Exact sequence rejected when using async listener | Retry that event with backoff/idempotency |
| `waitForConfirmsOrDie` throws for batch | One or more publishes uncertain or NACKed | Do not assume whole batch lost; keep outbox, reconcile |
| Timeout before confirm | Message may have committed | Mark UNKNOWN, retry with same `eventId` |
| Sudden connection drop | In-memory pending confirm map lost | Reconnect, reconcile outbox, retry safely |
| `basic.return(NO_ROUTE)` then ACK | Broker handled publish, zero matching queues | Mark UNROUTABLE, inspect bindings/keys |
| Exchange does not exist | Channel exception | Fix topology/config; do not hot-retry |
| Broker memory/disk alarm | Publishers blocked, confirm latency climbs | Apply backpressure, alert, fix capacity |
| Producer crashes before flushing RAM batch | Batch never left RAM | Recover from durable outbox |
| Consumer ACK lost post-DB commit | Delivery may redeliver | Inbox/idempotency, ACK after commit |
| DLX/TTL/overflow removes message | Broker source queue shrinks while business missed it | DLQ/return/expiry observability, data reconciliation |

### Multiple Retries Do Not Equal Exactly-Once

**At-least-once delivery** comes from publisher confirms/outbox plus consumer acknowledgements. Lost confirms or ACKs cause redeliveries. Achieving *exactly-once* **database side effects** requires idempotent transactions/unique constraints. Never document that `batching + publisher confirms` automatically delivers cross-DB/broker exactly-once.

## 12. Latency Bounds: Choosing Batch/Window by Business SLO

Tune from latency targets and traffic characteristics, not an arbitrary `batchSize=1000`.

| Workload | Priority | Strategy to Test | Avoid |
| --- | --- | --- | --- |
| Critical payments/orders | Data safety, low p99, clear event IDs | Pipelined async confirms + bounded window; small confirm batches if simple | Holding events in RAM for seconds waiting for full batches |
| High-volume clickstream/telemetry | Throughput/CPU/network efficiency | Larger batches/windows, byte caps, tuned `maxWait`, source replay | Ignoring byte rates or broker alarms |
| Image-processing jobs | Throughput and per-task fault isolation | N independent AMQP messages, confirm batches, idempotent consumers | Physical batches where one bad job fails the whole batch |
| Historical backfill | Total duration, bounded load | Chunking + per-chunk confirms, outbox/checkpointing | Unbounded bursts blocking the broker |
| Sync API needing fast response | End-to-end tail latency | Minimal buffer wait, async workflows, clear ack contracts | Promising confirm p99 equals business completion p99 |
| Tiny/low-rate events | Latency | Short timeout flush or no batching | Waiting for 100/1000 messages |

### 12.1. Exploration Configuration Matrix

| Scenario | Batch Count to Test | `maxWait` to Test | In-Flight Window to Test | Decision Metrics |
| --- | ---: | ---: | ---: | --- |
| Critical events, tight p99 SLO | 1–20 | 0–5 ms | 50–200 | Confirm p99, E2E p99, outbox age |
| Typical transactional events | 20–100 | 5–20 ms | 100–500 | Confirm p95/p99, redelivery rate |
| High-throughput ingest | 100–500 | 10–50 ms | 500–2,000 | Broker CPU/disk, bytes/s, memory |
| Offline backfill | 100–1,000 | Per chunk scheduler | Bounded by RAM/capacity | Completion duration, flow/alarms |

**These values are lab starting points only.** A quorum queue with 100 KiB payloads needs a totally different config from a classic queue with 100 B payloads. Enforce per-message size limits and in-flight **byte budgets** before scaling to thousands of messages.

### 12.2. Sample Deadline Budget

Suppose end-to-end p99 must stay ≤ **250 ms**:

| Component | Illustrative Target Budget |
| --- | ---: |
| Batch wait | ≤ 10 ms |
| Publish/network/confirm | ≤ 65 ms |
| Queue wait | ≤ 25 ms |
| Consumer transaction | ≤ 100 ms |
| Margin for variance/other ops | ≤ 50 ms |
| **Total budget** | **250 ms** |

This is a **design budget**—do not add individual stage p99s and treat the sum as an exact end-to-end p99 (latency distributions correlate in complex ways). Measure **end-to-end p99 directly** via timestamps/event IDs alongside per-stage diagnostics.

### 12.3. Adaptive Batching Needs Clear Rules

A sensible adaptive controller:

1. Start with small `maxWait` and moderate `batchCount`.
2. If confirm p99 is low, broker has no flow/blocked state, outbox lag is low, and SLO has margin: test raising window/batch.
3. If confirm p95/p99 climbs, memory/queue backlogs grow, or broker throttles flow: slow publishing/in-flight; **never raise batch size automatically** to mask flow control.
4. At low traffic: flush on timeout to protect latency.
5. During bursts: cap `maxCount`/`maxBytes` and outstanding batches.
6. Under overload: backpressure the producer, fail fast/throttle per policy, and hold events in a durable outbox rather than unbounded RAM.

Adjust **one parameter at a time** with a rollback plan. Undamped adaptive controllers can oscillate, degrading both throughput and latency.

## 13. Observability: Measure the Pipeline at Every Boundary

A dashboard showing only `publish_rate` cannot prove batching helped. Monitor at least these metric groups:

### 13.1. Producer Metrics

| Metric | Unit | Meaning |
| --- | --- | --- |
| `app_publish_attempts_total` | counter | Total app publish attempts |
| `app_publish_confirmed_total` | counter | Attempts receiving ACK without return |
| `app_publish_nacked_total` | counter | NACKed attempts |
| `app_publish_unroutable_total` | counter | Attempts returned via mandatory return |
| `app_publish_unknown_total` | counter | Timeouts/disconnects prior to settlement |
| `app_publish_confirm_latency_seconds` | histogram | Publish to confirm ACK/NACK duration |
| `app_batch_wait_seconds` | histogram | Time events wait inside batch buffer |
| `app_batch_size_messages` | histogram | Events per flush |
| `app_batch_payload_bytes` | histogram | Bytes per flush |
| `app_publish_inflight_messages` | gauge | Current pending confirms |
| `app_publish_inflight_bytes` | gauge | Current in-flight byte budget used |
| `app_outbox_oldest_pending_age_seconds` | gauge | Source backlog SLO |

`app_*` names are **suggested application metrics**, not built-in RabbitMQ metrics. Restrict labels to low-cardinality tags like `service`, `exchange`, and `result`; **never label by `eventId`/`attemptId`/`orderId`**.

### 13.2. Broker Metrics

Monitor:

- RabbitMQ `messages_ready`, `messages_unacknowledged`, `messages` per queue.
- Publish/deliver/ack/redelivery rates and publisher return/unroutable metrics.
- Connections in `flow` or `blocked` state, channel churn, and TCP errors.
- Memory, disk free, disk alarms, CPU, network saturation, queue leaders, and Raft quorum.
- Consumer processing p95/p99, prefetch, concurrency, DLQ size, and retries.

With the RabbitMQ Prometheus Plugin, start from aggregated `/metrics` and selective `/metrics/detailed` families; avoid per-object scraping across tens of thousands of queues unless truly required.

### 13.3. Correlation IDs and Logs/Traces

Every event carries an immutable `eventId` and every publish attempt carries a distinct `attemptId`. Structured logs can capture:

```json
{
  "service": "orders-publisher",
  "eventId": "evt-1001",
  "attemptId": "evt-1001:attempt-3",
  "exchange": "orders.events",
  "routingKey": "orders.created",
  "batchSize": 100,
  "confirmOutcome": "UNKNOWN",
  "confirmElapsedMs": 5020
}
```

This log example excludes sensitive data. Never log raw payloads/PII; guard label cardinality in **metrics**. Trace by event ID when needed, verifying AMQP context propagation and appropriate sampling.

## 14. Controlled Benchmarks: Measure Before Optimizing

### 14.1. Prepare a Representative Environment

1. Use the exact target RabbitMQ **version branch** and queue type (classic/quorum).
2. Provision exchanges/queues/bindings, durability, TTL/DLX/policies matching production test setup.
3. Configure representative **payload size distributions** (P50/P95/P99), not just `"hello"`.
4. Place producers/consumers on **realistic network paths**; never benchmark localhost and extrapolate to WAN.
5. Record CPU/RAM/disk/IOPS/RTT on broker, app, and storage.
6. Verify via event IDs that zero records were dropped or unexpectedly double-applied.
7. Run warm-up long enough for JVM/caches; measure steady-state plus bursts and recovery.
8. Never alter message types, queue replicas, consumer counts, and batch sizes simultaneously when isolating causes.

### 14.2. Scenarios to Compare

| Test ID | Strategy | Batch Size | MaxWait | In-Flight | Objective |
| --- | --- | ---: | ---: | ---: | --- |
| A | Confirm per publish | 1 | 0 | 1 | Simple baseline |
| B | Sync batch confirms | 10 | By record count | 10 | Cut round-trip wait |
| C | Sync batch confirms | 100 | External deadline / tail flush | 100 | Throughput vs. latency |
| D | Async confirms | No payload batching | 0 | 100 | Pipelining, per-message outcome |
| E | Async confirms | No payload batching | 0 | 500 | Bounded window scaling |
| F | Physical payload batching | 100 | 20 ms | Bounded | Only when contract permits de-batching |
| G | Async under flow-control | Same as D/E | 0 | Bounded | Safe overload behavior |
| H | Connection drop mid-batch | B/C/D | Per test | Bounded | UNKNOWN/retry/idempotency |

### 14.3. Blank Results Table to Populate During Measurement

| Test | Confirmed msg/s | Confirm p95 | Confirm p99 | E2E p99 | Broker CPU | Outbox Pending |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | Fill after test | ... | ... | ... | ... | ... |
| B | Fill after test | ... | ... | ... | ... | ... |
| C | Fill after test | ... | ... | ... | ... | ... |
| D | Fill after test | ... | ... | ... | ... | ... |
| E | Fill after test | ... | ... | ... | ... | ... |
| F | Fill after test | ... | ... | ... | ... | ... |

**Pick configurations meeting SLOs and data safety**, not blindly the row with peak msg/s.

### 14.4. Benchmark Tooling

RabbitMQ provides **PerfTest** as its official tool for producer/consumer throughput and latency benchmarks. Check flags on **your exact PerfTest version** via `--help` rather than assuming flags from old guides still exist. The uber JAR runs as shown below. For callback logic unit/integration checks, JUnit/Testcontainers against a test broker works well; for serious performance tests, use dedicated clusters, hardware, and networks.

```bash
# Run in a lab environment where perf-test.jar has been downloaded:
java -jar perf-test.jar --help
```

PerfTest measures broker-level behavior, yet **does not replace** business-latency tests where consumers parse JSON, run DB transactions, and make HTTP calls.

## 15. Testing Flush Rules and Trailing Batch Confirmation

Count/bytes/timeout flush logic is **application logic** that should be unit-tested independently of RabbitMQ. This reduces the risk of tiny batches stalling indefinitely in RAM when traffic drops suddenly.

### 15.1. Three-Threshold Policy Record

```java
package com.example.rabbitmq.performance;

public record FlushPolicy(
        int maxMessages,
        long maxBytes,
        long maxWaitNanos) {

    public FlushPolicy {
        if (maxMessages <= 0 || maxBytes <= 0 || maxWaitNanos <= 0) {
            throw new IllegalArgumentException(
                    "All flush limits must be positive");
        }
    }

    // count/bytes/elapsed reflect the current batch AFTER adding
    // the new item. The coordinator must reject oversized messages.
    public boolean shouldFlush(
            int count, long bytes, long elapsedNanos) {
        if (count <= 0) return false;
        return count >= maxMessages
                || bytes >= maxBytes
                || elapsedNanos >= maxWaitNanos;
    }
}
```

This is a **decision rule**. A real batcher must manage timers, thread-safe flushes, trailing flushes on shutdown, and outbox replay after crashes. If appending an item would exceed `maxBytes`, flush the prior batch before appending so no batch violates `maxBytes`.

### 15.2. JUnit 5 Tests

```java
package com.example.rabbitmq.performance;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class FlushPolicyTest {
    private final FlushPolicy policy = new FlushPolicy(
            100, 256 * 1024,
            TimeUnit.MILLISECONDS.toNanos(20));

    @Test
    void flushesOnCount() {
        assertFalse(policy.shouldFlush(99, 20_000, 1_000));
        assertTrue(policy.shouldFlush(100, 20_000, 1_000));
    }

    @Test
    void flushesOnBytesBeforeCountLimit() {
        assertTrue(policy.shouldFlush(
                10, 256L * 1024L, 1_000));
    }

    @Test
    void flushesOnMaxWaitEvenAtLowTraffic() {
        assertTrue(policy.shouldFlush(
                1, 120, TimeUnit.MILLISECONDS.toNanos(20)));
    }

    @Test
    void emptyBatchMustNotBePublished() {
        assertFalse(policy.shouldFlush(
                0, 0, TimeUnit.SECONDS.toNanos(5)));
    }
}
```

**Missing from this unit test:** if 99 messages sit buffered when the process receives SIGTERM, it must flush the tail **without** deleting outbox records before confirms arrive; crashing mid-flush must lose zero events. Proving that requires integration tests with a real outbox rather than `FlushPolicyTest` alone.

## 16. Progressive Practical Exercises

### Exercise 1 — Comparing Three Batching Types

Diagram publishing 10 events via (A) 10 AMQP messages + async confirms, (B) 10 AMQP messages + shared wait, and (C) 1 physical batch envelope. State `basic.publish` counts, routed broker message counts, consumer ACK patterns, and how poison messages are rejected.

### Exercise 2 — Per-Message Confirm Baseline

Using Java Client on a lab broker, publish 1,000 messages to a durable queue confirming every message. Measure confirmed throughput, p95/p99 confirm latency, and connection/channel counts. Never copy RabbitMQ tutorial numbers as fixed benchmarks.

### Exercise 3 — Batch Sizes 10 / 50 / 100

Vary `BATCH_SIZE` across 10 → 50 → 100 in `FixedBatchConfirmPublisher`, holding payload, queue type, and topology steady. Measure throughput, confirm latency, and total wall time. Explain why larger batches raise the first event's latency.

### Exercise 4 — Flushing the Remainder

Send 247 events with batch count 100. Verify three groups (100, 100, 47) are published and confirmed. Removing the trailing `if (pendingCount > 0)` leaves the final batch unawaited—a lifecycle bug to avoid.

### Exercise 5 — One NACK and Ambiguous Batch State

In an isolated test, inject an error or mock wrapper so one publish receives a NACK. Compare synchronous batch waits (cannot identify which message failed without per-sequence tracking) against async confirms (explicit sequence-to-event map).

### Exercise 6 — Handling the `multiple` Flag

Given a pending map holding sequences 1..6, feed synthetic callbacks `basic.ack(tag=4, multiple=true)`, then `nack(tag=6, multiple=false)`, then `ack(tag=5, multiple=false)`. Verify pending becomes `{5,6}`, `{5}`, and `{}` respectively, releasing semaphore permits **once per sequence**.

### Exercise 7 — Never Retry on the Callback Thread

Wire a simulated callback and completion queue where the callback only enqueues settlements and releases slots, while a separate worker updates outbox state and retries. Prove the callback stays fast even when the database responds slowly.

### Exercise 8 — `maxWait` Bounds Under Low Traffic

Emit 5 events/second with `maxMessages=100` and `maxWait=20ms`. Observe timer-driven partial batch flushes without stalling for 100 items. Measure buffer wait p99 and end-to-end latency.

### Exercise 9 — Byte-Bounded Batching

Mix 200 B, 10 KiB, and 200 KiB messages with `maxBytes=256 KiB` and `maxMessages=100`. Explain why count-only batching could build a 100 MiB buffer with large payloads. Feed one message > `maxBytes`: verify contract rejection rather than silent oversize dispatch.

### Exercise 10 — Classic vs. Quorum Queues

Create two test queues with matching routes, payloads, and producers: one durable classic, one 3-member quorum (on a 3-node lab cluster). Measure confirm latency/throughput, network/disk, and leader health. Never claim quorum is universally faster or slower across all workloads from a single run.

### Exercise 11 — Mandatory Returns

Publish with `mandatory=true` to an exchange using a routing key with no bound queue. Observe `basic.return(NO_ROUTE)` followed by publisher confirm ACK. Explain why ACK cannot automatically be mapped to "event entered a queue".

### Exercise 12 — Confirm Timeout and Outbox

Intentionally sever the producer↔broker link mid-flight in the **lab**. Mark unconfirmed attempts `UNKNOWN`, retry with the same `eventId` after reconnecting, and verify the consumer inbox prevents duplicate side effects.

### Exercise 13 — Flow Control and Backpressure

On a lab broker with approved resource bounds, drive enough load to observe flow control/throttling (never lower production memory watermarks just to test). Measure send rate, pending confirms, outbox lag, and broker memory/disk. Verify bounded windows stop unbounded app RAM growth.

### Exercise 14 — Spring `invoke` vs. Physical Batching

Send 10 AMQP messages via `RabbitTemplate.invoke()` and confirm the consumer receives 10 independent deliveries. Send 10 records via `BatchingRabbitTemplate` on the same route, observe **one physical envelope** and Spring listener de-batching; inject one invalid subrecord to observe batch-level rejection semantics.

### Exercise 15 — Enforcing a p99 SLO

Set an end-to-end p99 SLO ≤ 250 ms; sweep `maxWait=0/5/20/100 ms` and confirm windows 50/100/500. Pick the configuration meeting throughput within p99 even when traffic drops or broker disks experience jitter.

### Expected Outcome Matrix

| Action / Condition | Expected Effect | Metrics to Verify |
| --- | --- | --- |
| Switch wait-per-message → batch wait | Fewer producer stalls | Confirmed msg/s, wall time |
| Increase batch count | Higher potential throughput, higher wait | Buffer p95/p99, confirm p99 |
| Increase async window | Deeper pipelining | In-flight, memory, confirms/s |
| Broker flow control | Sender throttled | Connection state, outbox age |
| Slow consumer | Ready/Unacked climb | Queue gauges, ACK rate, processing p99 |
| Lost confirm | Attempt marked UNKNOWN | Outbox, retries, duplicate events |
| NACK / mandatory return | Per-attempt / routing remediation needed | NACK/return counters, event IDs |
| Physical batch has bad subrecord | Whole envelope may reject | DLQ/de-batch errors, idempotency |
| Low traffic with large batch count | Partial flushes via `maxWait` | Buffer wait, trailing batch flush |

## 17. Troubleshooting and Common Mistakes

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Low throughput despite idle broker CPU | Producer waits for confirm per message | Test confirm batching or async pipelining |
| Raising batch size hurts p99 | `maxWait`, head-of-line wait, or disk jitter | Shrink batch/`maxWait`, check percentiles |
| Trailing batch never sends | Flushes only on full count; missing shutdown flush | Add timer/tail flush and durable outbox |
| App RAM climbs continuously | Unbounded in-flight counts/bytes; stalled completion queue | Add backpressure and bounded queues |
| Many timeouts yet messages arrive in queue | Confirm response lost, producer retried | Mark UNKNOWN, keep `eventId`, inbox idempotency |
| App marks confirmed despite empty queue | ACK alongside `basic.return` (unroutable) | Handle mandatory returns + validate bindings |
| Channel closes on publish error | Missing exchange, permissions, or protocol error | Fix topology/ACLs, recreate channel |
| Slow confirm callbacks, connection errors | JDBC/publish/sleep inside confirm I/O callback | Move work to settlement worker |
| Concurrent publishes on one channel | Unsynchronized shared `Channel` corrupts frames | One owner thread/channel or proper synchronization |
| `multiple=true` removes only one map entry | Broken `multiple` flag handling | Clear all pending `≤ tag`, release exact permits |
| Batch NACK causes duplicate retries | Sync wait cannot tell which sequence failed | Keep outbox; use per-sequence async confirms |
| `BatchingRabbitTemplate` stops batching | Calling `send(..., CorrelationData)` or mixing routes | Check API semantics, route contracts, metrics |
| Poison subrecord sends whole batch to DLQ | Physical envelope carries multiple records | Isolate errors/de-batch or publish individual messages |
| Slow quorum confirms | Raft replica/disk/network latency | Check quorum status, disk IOPS, RTT |
| Broker connection `blocked` | Memory/disk alarms | Throttle ingress, resolve resource pressure |
| Queue count=0 yet business lost events | Unroutable, TTL/overflow, auto-ack crash | Check returns, DLQ, source outbox/inbox audit |

## 18. Production Deployment Checklist

- [ ] Distinguished confirm batching from **payload batching** and consumer batch ACKs.
- [ ] Tuned batch/window sizes against both throughput **and** p95/p99 latency SLOs.
- [ ] Enforced `maxCount`, `maxBytes`, `maxWait`, and **max in-flight count/bytes**.
- [ ] Handled partial batch flushes on timer expiry, shutdown, and low traffic.
- [ ] Never kept unsent events only in RAM; backed by a durable outbox/replayable source.
- [ ] Enabled publisher confirms on the right channels/connection factories.
- [ ] Handled `basic.ack`/`basic.nack` `multiple` flags and per-channel sequence tracking accurately.
- [ ] Enabled `mandatory=true` and handled publisher returns for routing mismatches.
- [ ] Treated pre-confirm timeouts/disconnects as **UNKNOWN**, never definite non-delivery.
- [ ] Retries preserve business `eventId`, use fresh `attemptId`, apply backoff/jitter, and pair with idempotent consumers.
- [ ] Never invoked Rabbit publish or blocking DB calls inside I/O confirm callbacks.
- [ ] Never published concurrently across threads on one `Channel` without strict ownership/synchronization.
- [ ] Never mixed AMQP transactions and publisher confirms on the same channel.
- [ ] Did not assume physical batching is safe when per-event TTL, DLX, or poison isolation is needed.
- [ ] Monitored queue types (classic/quorum), persistence, publisher confirms, and broker flow control.
- [ ] Monitored broker memory/disk alarms, `flow/blocked` connections, and queue Ready/Unacked/Total.
- [ ] Measured sender throughput, confirmed throughput, consumer business throughput, confirm p95/p99, and E2E p99.
- [ ] Benchmarked representative payload sizes, WAN RTT, steady-state/bursts, and fault injection in lab.
- [ ] Prepared reconciliation procedures for outbox/inbox, DLQs, and data loss/duplicates after network failures.
- [ ] Tested batch tails, partial failures, no-route, timeouts, and consumer redeliveries prior to rollout.

## Self-Check Questions

1. How does publishing 100 AMQP messages followed by one `waitForConfirmsOrDie` differ from packing 100 payloads into one AMQP message?
2. Why does waiting for publisher confirms **per message** over a 20 ms RTT throttle a synchronous channel's throughput?
3. How does a `Publisher confirm ACK` differ from a consumer `basicAck`?
4. What does `basic.ack(tag=10, multiple=true)` mean for outstanding publish sequences?
5. Why must a client call `getNextPublishSeqNo()` before `basicPublish()` when managing confirm correlation manually?
6. Does `waitForConfirmsOrDie` throwing after a 100-message batch mean all 100 failed?
7. Why are `maxWait` and `confirmTimeout` two distinct clocks?
8. At `lambda=20 messages/s` and `batchSize=100` with no timer, roughly how long does a batch take to fill?
9. What problem does `maxBytes` solve that `maxCount` misses?
10. Why can batching raise throughput while worsening p99 latency?
11. Why must you cap **in-flight bytes** alongside outstanding message counts?
12. Why must publisher confirm callbacks never invoke blocking JDBC or `basicPublish` directly?
13. How should a publish receiving ACK alongside `basic.return(NO_ROUTE)` be classified?
14. When a connection drops before confirm, why must retries keep the original `eventId`?
15. What does `RabbitTemplate.invoke()` provide for scoped publisher confirms?
16. Does `BatchingRabbitTemplate` change the number of AMQP messages the broker receives?
17. How can one poison sub-message inside a physical batch affect the other records?
18. If the broker triggers memory/disk alarms, will enlarging batches/windows make the broker faster?
19. When are async pipelined confirms preferable to synchronous batch confirms?
20. Is higher confirmed msg/s sufficient to claim improved end-to-end SLOs?

## References

- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ Tutorial 7 (Java) — Reliable Publishing with Publisher Confirms](https://www.rabbitmq.com/tutorials/tutorial-seven-java)
- [RabbitMQ — Publishers, Streaming Confirms and Batch Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — PerfTest: Installation, Confirm Windows and Load Testing](https://perftest.rabbitmq.com/)
- [RabbitMQ — Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus)
- [RabbitMQ — Message TTL and Queue Length Limits](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Sending Messages: BatchingRabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — RabbitTemplate and Scoped Confirm Operations](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Message Listener Batch Processing](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/batch.html)
- [Spring Boot — RabbitMQ AMQP 0-9-1 Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)