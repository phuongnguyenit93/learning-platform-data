# Enabling Confirm Mode and Tracking Publish Sequence Numbers

A Java publisher continuously sends 10,000 events to RabbitMQ. `basicPublish(...)` throws no exceptions, but right when the broker is under heavy load, the connection drops. **Which events were accepted by RabbitMQ, which ones must be resent, and how do you match an ACK/NACK to its corresponding publish attempt?** The answer is **publisher confirms** and **publish sequence numbers** — but they are only reliable when used within the proper **channel** scope, and when handling **`multiple`**, connection loss, and uncertain outcomes.

This lesson belongs to the **Publisher Confirms** chapter in the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module. After understanding how a publisher sends to an exchange, how the exchange routes via bindings to queues, and how consumers receive and ack, we dive into how to **enable confirm mode, read publish sequence numbers, track outstanding publishes, and process results** with the RabbitMQ Java Client and Spring AMQP. The lesson also connects to `mandatory`/returns, durable/quorum queues, retries, dead-lettering, idempotency, security, and broker monitoring.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why `basicPublish()` returning is **not** a broker confirmation of receipt.
2. Enable confirm mode using `Channel.confirmSelect()` **before publishing**.
3. Use `getNextPublishSeqNo()` to associate **sequence number → eventId / publish attempt**.
4. Explain `deliveryTag` and `multiple` in **publisher confirm ACK/NACK**.
5. Track `outstanding` using a thread-safe map and handle **single** or **cumulative** confirms.
6. Distinguish confirm ACK, NACK, timeout, channel loss, publisher return, and consumer acknowledgement.
7. Choose between **per-message**, **batch**, or **asynchronous** confirm strategies.
8. Write structured Java/Spring AMQP producers for observability and error handling without sacrificing safe retries.

## 2. Four Milestones of a Publish Attempt

An event can pass through several distinct stages:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish(exchange, routingKey, properties, body)
    Note over P: basicPublish() may return<br/>before any confirm arrives
    B->>Q: Exchange routes and broker processes publish
    B-->>P: Publisher confirm basic.ack (if enabled)
    Q->>C: basic.deliver
    C->>C: Business processing
    C->>B: Consumer basic.ack
~~~

| Stage | Who Observes It? | Valid Evidence | What It Does Not Prove |
| --- | --- | --- | --- |
| `basicPublish` returns | Java/Spring client | Client call had no synchronous error | Broker received and confirmed it |
| Broker **publisher confirm ACK** | Publisher | Confirm listener, wait method, or Spring `CorrelationData` | Consumer processed it; expected business queue received it |
| Message routed to a queue | Broker/queue | Bindings/topology, publisher returns, queue metrics, tests | Consumer committed DB |
| Consumer processes and ACKs | Consumer/broker | Business transaction, consumer acknowledgement | Zero duplicates ever occur if idempotency is missing |

**A publisher confirm is not a consumer ACK.** A confirm is a **broker → publisher** signal about a publish attempt; a consumer acknowledgement is a **consumer → broker** signal about a delivery.

In practice, consumer delivery, consumer ACK, and publisher confirm do not have to occur in the exact order shown in the diagram above. The diagram only illustrates the logical stages.

## 3. Where Is Confirm Mode Enabled?

The RabbitMQ Java Client provides:

~~~java
channel.confirmSelect();
~~~

This command enables **publisher confirm mode on a single AMQP channel**. It does not enable it globally for all connections or vhosts. If a publisher opens **two channels**, every channel that intends to use confirms must configure the mode individually.

~~~mermaid
flowchart TB
    P["Publisher process"] --> CONN["AMQP Connection"]
    CONN --> A["Channel A<br/>confirmSelect()"]
    CONN --> B["Channel B<br/>confirms not enabled"]
    A --> PA["Publish seq: 1, 2, 3, ...<br/>Receives publisher ACK/NACK"]
    B --> PB["No publisher confirms<br/>for normal publishes"]
~~~

### Proper Setup Order

1. Open a connection and create a publishing channel.
2. **Enable `channel.confirmSelect()`**.
3. If using async confirms, **register the confirm listener before sending messages**.
4. Immediately before each `basicPublish`, obtain `channel.getNextPublishSeqNo()`.
5. Record the `sequence → publish attempt` mapping in your tracking structure.
6. Publish, then track ACK/NACK/timeout according to the chosen strategy.

**Do not enable confirm mode after sending a batch of messages** and expect the broker to report past results. Prepare confirm mode before the first publish you need to track.

### Do Not Mix with AMQP Transactions

An AMQP channel has transaction mode `txSelect` and publisher confirm mode, but the two mechanisms serve different operational models and **cannot be combined on the same channel**. If you need consistency guarantees between a business database and RabbitMQ, a `transactional outbox` is usually a better design direction than expecting a RabbitMQ transaction to cover an external database.

## 4. What Is a Publish Sequence Number?

When a channel is in confirm mode, each publish gets an **incrementing sequence number scoped to that publishing channel**. The Java Client lets you read **the number that will be used for the next publish**:

~~~java
long sequence = channel.getNextPublishSeqNo();
channel.basicPublish(exchange, routingKey, properties, body);
~~~

**Important:** `getNextPublishSeqNo()` returns the expected number for the **next publish call on that channel**, not a business message ID and not a receipt returned from the broker. To use it properly, reading the number and publishing must happen **in the same ordered flow**, without another thread interleaving a publish call on that channel in between.

### Example

~~~text
Channel A with confirmSelect()

getNextPublishSeqNo() -> 1
basicPublish(eventId=E-100)

getNextPublishSeqNo() -> 2
basicPublish(eventId=E-101)

getNextPublishSeqNo() -> 3
basicPublish(eventId=E-102)

outstanding:
  1 -> E-100
  2 -> E-101
  3 -> E-102
~~~

| Field | Scope | Who Creates It? | What Is It Used For? |
| --- | --- | --- | --- |
| **Publish sequence number** | **Publishing channel** with confirms enabled | Client/channel confirm mechanism | Correlate broker confirm with a publish attempt |
| **Confirm `deliveryTag`** | **Publishing channel** | Broker returns via `basic.ack/basic.nack` | References the publish sequence number |
| **Consumer `deliveryTag`** | **Consuming channel** | Broker assigns when delivering a message | Consumer `basicAck/basicNack` |
| **AMQP `messageId`** | Message properties | Publisher application (if set) | Message tracing |
| **`eventId`** | Business contract | Business application | Kept identical across retries for deduplication |
| **Spring `CorrelationData.id`** | Spring publish attempt | Application/Spring client | Correlate `RabbitTemplate` confirm/return results |

### Limits You Must Not Ignore

- **Each channel has its own number space**; it is completely normal for Channel A to have sequence 1 and Channel B to also have sequence 1.
- When creating a new channel after reconnect/recovery, **do not treat the new numbers as a continuation of the old channel**.
- **Never** use sequence numbers as idempotency keys in a database or as stable event IDs.
- Do not increment your own counter to "guess" what number the RabbitMQ Client will use; call `getNextPublishSeqNo()` on the target channel.
- A single confirm can reference **multiple** publishes via `multiple=true`; not every message is guaranteed to get its own individual callback.

## 5. Publisher Confirm ACK/NACK and the `multiple` Parameter

When the broker returns a publisher confirm, the Java Client callback receives two core fields:

~~~java
// Publisher confirm callback:
(long deliveryTag, boolean multiple) -> {
    // deliveryTag represents the publish sequence number (or high-water mark)
}
~~~

**Here `deliveryTag` is a publisher-confirm number**, not the delivery tag that a consumer uses to acknowledge a queue delivery.

- If **`multiple=false`**, the ACK/NACK applies to the publish with **sequence number equal to `deliveryTag`**.
- If **`multiple=true`**, the ACK/NACK applies to **all unconfirmed publishes with sequence number less than or equal to `deliveryTag`** on that channel.

### Hypothetical Matrix

Initially, the outstanding map contains `1→E1, 2→E2, 3→E3, 4→E4, 5→E5`. Each case below is **independent**:

| Confirm Sent by Broker | Confirmed Sequences | Remaining Outstanding |
| --- | --- | --- |
| ACK `deliveryTag=3, multiple=false` | 3 | 1, 2, 4, 5 |
| ACK `deliveryTag=3, multiple=true` | **1, 2, 3** | 4, 5 |
| NACK `deliveryTag=4, multiple=false` | 4 is NACKed | 1, 2, 3, 5 |
| NACK `deliveryTag=4, multiple=true` | **1, 2, 3, 4** are NACKed | 5 |
| ACK `deliveryTag=5, multiple=true` | **1, 2, 3, 4, 5** | None |

~~~mermaid
flowchart LR
    M1["1 → E1"] --> ACK["Confirm ACK tag=3<br/>multiple=true"]
    M2["2 → E2"] --> ACK
    M3["3 → E3"] --> ACK
    M4["4 → E4"] --> WAIT["Still awaiting confirm"]
    M5["5 → E5"] --> WAIT
~~~

**Common bug:** calling only `outstanding.remove(deliveryTag)` in every callback. If `multiple=true`, lower sequence numbers are left behind, causing the map to grow unbounded and events to remain stuck as `PENDING` even though the broker already confirmed them.

### ACK Order Must Not Be Used as Business Processing Order

Publisher confirms may arrive as individual ACKs or cumulative ACKs; confirm order can also differ from publish order when queue processing latencies vary. Never infer from `ACK seq=5` with `multiple=false` that `seq=1..4` have all been ACKed.

## 6. Three Ways to Wait for Confirms: Per-Message, Batch, Asynchronous

| Approach | Idea | Pros | Limitations |
| --- | --- | --- | --- |
| **Wait per message** | Publish one message then `waitForConfirmsOrDie(timeout)` | Easy to understand, easy to demo | Waiting a round-trip often limits throughput |
| **Wait by batch** | Publish a group then wait for the whole group's confirms | Fewer waits, simple balance | Hard to know exactly which message failed when getting an aggregate result |
| **Asynchronous confirms** | Send continuously and handle ACK/NACK via callbacks, matched against a sequence map | Higher throughput, per-publish tracking | Requires outstanding map, timeouts, shutdown handling, outbox, and proper concurrency |

### When to Choose Which?

- **Labs or low-volume config messages:** waiting per message is sufficient.
- **Small bulk imports at moderate speed:** batch confirms can make sense.
- **Services continuously emitting events:** async confirms are usually more practical, provided outstanding resources and the number of in-flight publishes awaiting ACK are bounded.

Do not equate "sending faster" with "more guaranteed." All three approaches must distinguish ACK, NACK, and **missing confirm due to connection error/timeout**.

## 7. Java Client: Full Example Enabling Confirm Mode and Reading Sequence Numbers

The following example uses the **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) with Java 11+. Assume the broker runs on `localhost:5672`, vhost `confirm-lab` exists, and the user has permissions to declare and publish to test resources.

The program declares a **direct exchange** and a **durable queue**, creates a binding so messages have a destination queue, then publishes 3 persistent messages and waits for confirms **as a batch**:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public final class BatchConfirmDemo {
    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.orders.created.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("confirm-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Must enable confirm mode BEFORE sending.
            channel.confirmSelect();

            for (int i = 1; i <= 3; i++) {
                String eventId = "evt-confirm-" + i;
                long sequence = channel.getNextPublishSeqNo();

                String json = "{\"eventId\":\"" + eventId
                    + "\",\"eventType\":\"order.created\"}";
                AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .deliveryMode(2)
                        .build();

                System.out.printf(
                    "CLIENT publish seq=%d eventId=%s%n",
                    sequence, eventId);

                channel.basicPublish(
                    EXCHANGE, "order.created", true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            }

            // Wait for the broker to confirm pending publishes in the batch.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("BROKER confirmed all 3 publish attempts");
        }
    }
}
~~~

### Interpreting the Results

- The printed `seq` values are the **upcoming publish sequence numbers on the publishing channel**.
- `basicPublish` returns **before** any confirm evidence exists for that publish.
- `waitForConfirmsOrDie(5_000)` succeeds only when pending confirms are processed without a NACK. On timeout, do not conclude the message was definitely lost.
- Publisher confirm does **not** confirm that a consumer read/ACKed.
- `mandatory=true` requests returning unroutable messages; this example has a valid binding. A production publisher must also **handle returns**, not just wait for confirms.

Even when a publisher uses `deliveryMode=2` and a `durable=true` queue, persistence guarantees still depend on queue type, broker storage/replication, and whether the broker confirmed. Do not treat confirm as insurance against volume deletion or every cluster failure.

## 8. Java Client: Async Confirms with an Outstanding Map

This is the most important topic of the lesson. When sending many messages **without blocking for each ACK**, the application needs to remember:

~~~text
publish sequence number  ->  publish attempt / eventId
1                        ->  evt-confirm-101
2                        ->  evt-confirm-102
3                        ->  evt-confirm-103
...
~~~

The broker responds with **deliveryTag + multiple**, and the publisher looks up which eventIds were confirmed so it can transition their states accordingly.

### Data Structure

Java provides `ConcurrentSkipListMap<Long, String>`: it is **thread-safe** for callbacks and the publishing thread, and can retrieve **a range of keys ≤ deliveryTag** via `headMap(tag, true)`.

~~~java
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

ConcurrentNavigableMap<Long, String> outstanding =
    new ConcurrentSkipListMap<>();
~~~

**Do not use a plain `HashMap`** when the publishing thread and confirm callbacks access it concurrently, unless you have proper synchronization.

### Runnable Example with Callbacks

The program below sends three messages from **one publishing thread** on **one channel**, listening for ACK/NACK and publisher returns. One message intentionally matches no binding to demonstrate that **return differs from confirm ACK**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class AsyncConfirmDemo {
    private static final String EXCHANGE = "lab.orders.events";
    private static final String QUEUE = "lab.orders.created.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("confirm-lab");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Track publishes awaiting confirm on THIS exact channel.
            ConcurrentNavigableMap<Long, String> outstanding =
                new ConcurrentSkipListMap<>();
            CountDownLatch confirmations = new CountDownLatch(3);

            channel.confirmSelect();
            channel.addConfirmListener(
                (deliveryTag, multiple) ->
                    settle(outstanding, confirmations,
                           deliveryTag, multiple, true),
                (deliveryTag, multiple) ->
                    settle(outstanding, confirmations,
                           deliveryTag, multiple, false)
            );

            // Publisher return when a mandatory message cannot be routed.
            channel.addReturnListener(returned -> {
                System.err.printf(
                    "RETURN messageId=%s key=%s reason=%s%n",
                    returned.getProperties().getMessageId(),
                    returned.getRoutingKey(),
                    returned.getReplyText()
                );
            });

            publish(channel, outstanding, "evt-101", "order.created");
            publish(channel, outstanding, "evt-102", "order.unknown");
            publish(channel, outstanding, "evt-103", "order.created");

            if (!confirmations.await(10, TimeUnit.SECONDS)) {
                System.err.println(
                    "CONFIRM TIMEOUT; remaining=" + outstanding);
                // Production: publishes missing confirms are UNKNOWN,
                // keep source data for reconciliation/retry.
            } else {
                System.out.println("All 3 publishes got ACK or NACK");
            }
        }
    }

    private static void publish(
            Channel channel,
            ConcurrentNavigableMap<Long, String> outstanding,
            String eventId,
            String routingKey) throws Exception {
        // Only one publishing thread uses this channel.
        long sequence = channel.getNextPublishSeqNo();
        outstanding.put(sequence, eventId);

        String json = "{\"eventId\":\"" + eventId + "\"}";
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("application/json")
            .deliveryMode(2)
            .headers(Map.of("eventId", eventId))
            .build();

        // If this throws, publish outcome may be UNKNOWN.
        // Do not arbitrarily delete the event from a production outbox.
        channel.basicPublish(
            EXCHANGE, routingKey, true, props,
            json.getBytes(StandardCharsets.UTF_8));
        System.out.printf("SENT seq=%d eventId=%s%n", sequence, eventId);
    }

    private static void settle(
            ConcurrentNavigableMap<Long, String> outstanding,
            CountDownLatch confirmations,
            long tag,
            boolean multiple,
            boolean ack) {
        if (multiple) {
            // Snapshot to avoid mutating the view while removing entries.
            var entries = new ArrayList<>(
                outstanding.headMap(tag, true).entrySet());
            for (var entry : entries) {
                if (outstanding.remove(entry.getKey(), entry.getValue())) {
                    report(entry.getKey(), entry.getValue(), ack);
                    confirmations.countDown();
                }
            }
        } else {
            String eventId = outstanding.remove(tag);
            if (eventId != null) {
                report(tag, eventId, ack);
                confirmations.countDown();
            }
        }
    }

    private static void report(long seq, String eventId, boolean ack) {
        System.out.printf(
            "CONFIRM %s seq=%d eventId=%s%n",
            ack ? "ACK" : "NACK", seq, eventId);
        // Production: persist status durably, not just println.
    }
}
~~~

### Points You Must Understand Before Using

1. **`confirmSelect()` is called before registering/sending** so the channel has sequence numbers for publishes.
2. `getNextPublishSeqNo()`, `outstanding.put(...)`, and `basicPublish(...)` are all called by **a single publishing thread**, preventing other threads from interleaving and corrupting the mapping.
3. The callback handles `multiple=true` for sequences **≤ deliveryTag**, not just a single tag.
4. `remove(key,value)` deletes only if the entry still matches, helping avoid processing a replaced entry. For a valid channel and sequence, each publish should be settled once.
5. `CountDownLatch` is only for **a lab with exactly three publishes**. For continuous services, use an outbox, timeout tracker, metrics, and appropriate backpressure.
6. `evt-102` has no binding for `order.unknown`, so it may receive a **publisher return** while still receiving a **confirm ACK**. The return handler must record **unroutable** independently of ACK.
7. If ACK/NACK callbacks do not arrive before timeout or connection close, entries remain in the outstanding map; their status must be treated as **UNKNOWN**.
8. The program only logs output. For production reliability, you must **durably persist confirm/return outcomes** and support crash recovery.

### Why Not Resend Immediately Inside the Confirm Callback?

Confirm callbacks are invoked by the Java Client on its callback dispatch path. Republishing directly from a callback — especially on **the same channel** — can cause thread-safety and ordering issues. On NACK/timeout, **mark a retry request** and let a separate publish worker (or outbox relay) execute it with limits, backoff, and a stable business identifier.

## 9. Single Confirms, Cumulative Confirms, and Accurate Map Handling

Suppose we have:

~~~text
Outstanding:
  10 → evt-A
  11 → evt-B
  12 → evt-C
  13 → evt-D
~~~

The broker sends sequentially:

~~~text
ACK(deliveryTag=11, multiple=true)
NACK(deliveryTag=13, multiple=false)
ACK(deliveryTag=12, multiple=false)
~~~

Interpretation:

| Confirm | Action | Outstanding Afterward |
| --- | --- | --- |
| `ACK(11,true)` | Transition `evt-A`, `evt-B` to ACK | 12, 13 |
| `NACK(13,false)` | Transition `evt-D` to NACK | 12 |
| `ACK(12,false)` | Transition `evt-C` to ACK | Empty |

**Do not automatically treat a NACK as a reason to "delete the event from the data source."** A NACK is the result of a publish attempt; the business logic may need a retry after backoff or operational escalation, depending on severity and uncertainty.

### Is a Concurrent Map Alone Enough?

No. A thread-safe map only protects the map structure; **it does not make `Channel` safe for concurrent publishing from multiple threads**. Publishing, sequence mapping, and channel lifecycle must be coordinated consistently. If multiple publishing streams are needed:

- Use a single **publish owner/lane** per channel, or
- Design a channel pool where each channel is used in order by one publisher at a time, with each channel having **its own outstanding map**.

Do not use a single global map keyed only by `long sequence` if multiple channels can all have `sequence=1`; isolate by **channel identity/epoch** or own a separate map per channel.

## 10. `mandatory` and Publisher Returns: Confirm ACK Is Not Enough for Routing

A publisher sends to a valid exchange, but the routing key matches no binding. If `mandatory=false` and no suitable alternate exchange exists, the message may be dropped. Even then, the broker can still send a **publisher confirm ACK**.

~~~mermaid
flowchart TD
    P["Publisher: order.unknown"] --> E{"orders.events<br/>Direct exchange"}
    E -->|"No matching binding"| U["Unroutable"]
    U --> M{"mandatory=true?"}
    M -->|"Yes, no routable AE"| R["basic.return to publisher"]
    M -->|"No"| D["May be dropped"]
    E -.->|"Publish may still confirm ACK"| P
~~~

### Outcome Matrix

| Scenario | Confirm | Return when `mandatory=true` | Conclusion |
| --- | --- | --- | --- |
| Key matches destination queue | Usually ACK if broker processes successfully | No unroutable return | Broker confirms a routed publish |
| Key mismatches, **no AE** | Can still ACK | Receives `basic.return` when no destination queue | Did not enter intended queue |
| Key mismatches on primary exchange, **AE routes** to fallback queue | Can ACK | No unroutable return | Entered fallback queue, not necessarily business queue |
| Publish to **non-existent** exchange | May fail channel with `NOT_FOUND` | Not a normal return case | Topology or vhost error |

**Publisher return and confirm are two separate signals.** For an unroutable mandatory message, RabbitMQ sends `basic.return` before the corresponding publisher confirm. However, application callbacks may execute asynchronously. You must track **both**, especially when the application determines an API response or updates an outbox.

### No Return Does Not Prove the Right Queue

If an alternate exchange delivered the message to a fallback queue, the broker **routed to a queue** and thus usually sends no return, yet the target business consumer knows nothing about it. To prove each business queue received the expected event, you need **topology tests, queue metrics, and consumer processing checks**.

## 11. Timeout or Connection Lost: The UNKNOWN State

One of the trickiest failures is when **the broker accepted the message, but the publisher did not receive the confirm**.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as Broker
    participant Q as Durable Queue
    P->>B: Publish eventId=E1, seq=20
    B->>Q: Accept E1
    B--xP: Confirm ACK lost due to connection drop
    Note over P: seq=20 has no confirm<br/>Status UNKNOWN
    P->>B: Retry E1 on new channel
    B->>Q: May have another copy of E1
~~~

**Not receiving a confirm before timeout does not prove the broker did not accept it.** Nor does `basicPublish` throwing an error after partial network I/O automatically prove the broker did not receive it. Mark as **UNKNOWN**, preserve the event source, and coordinate controlled retries.

### After Reconnect, Do Sequence Numbers Continue?

Never use sequence numbers from an old channel to match confirms on a new channel. They belong to **two different scopes**:

~~~text
Channel A:
  seq=18 → eventId=E1
  seq=19 → eventId=E2
  connection lost -> E1/E2 remain UNKNOWN if unconfirmed

Channel B (new):
  seq=1 → retry eventId=E1
  seq=2 → retry eventId=E2
~~~

The new sequence can start back at 1. A production application should track **channel generation/epoch**, or simply create a new tracker **per channel** and correlate every publish attempt using an **immutable eventId**.

### Automatic Recovery Is Not Publish Recovery

The RabbitMQ Java Client may automatically recover connections/channels/topology as supported, but it **does not automatically guarantee safe replay of all in-flight publish messages**. The application must manage unconfirmed events, backoff, retries, and idempotency itself.

## 12. Outbox and Idempotency: Tying an Event to Multiple Publish Attempts

A business event may have multiple **publish attempts**, but must preserve one **consistent eventId**:

~~~text
eventId=E1
  attempt=1, channel=A, sequence=20 -> UNKNOWN
  attempt=2, channel=B, sequence=1  -> CONFIRMED_ACK

Do not conclude attempt=1 definitely failed.
Consumer may receive two copies of E1; must be idempotent.
~~~

**Transactional outbox** pattern:

1. Write the business change and **outbox record** in the same database transaction.
2. The outbox worker reads `PENDING` records and publishes with an established `eventId` and `messageId`.
3. Track the publish sequence number **of the current attempt**.
4. Receive ACK, NACK, return, or timeout and persist the outcome **durably**.
5. Mark publish success per contract only after accounting for both **confirm and routing**; do not mark just because `basicPublish` returned.
6. For NACK/UNKNOWN, retry with caps, backoff, and duplicate controls.
7. The consumer checks `eventId` inside its business transaction to avoid duplicate side effects.

Example metadata:

~~~json
{
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-2",
  "publishingChannelGeneration": "conn-3/ch-1",
  "publishSequence": 1,
  "exchange": "orders.events",
  "routingKey": "order.created",
  "result": "BROKER_CONFIRMED",
  "returnState": "NOT_RETURNED"
}
~~~

This is an **illustrative application schema**, not a structure RabbitMQ automatically writes for the publisher. `returnState=NOT_RETURNED` does not by itself prove every consumer received or processed the message.

## 13. Spring AMQP: `CorrelationData` Instead of Manual Sequence Management

In Spring Boot, `RabbitTemplate` with Spring AMQP provides confirm correlation via **`CorrelationData`**. Applications typically **do not need to call `Channel.getNextPublishSeqNo()` themselves** when using publisher confirms through the template: Spring manages the underlying mechanism.

### Minimal Configuration

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: confirm-lab
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Use environment variables or a secret manager; do not hardcode credentials in the repository.

| Setting | Meaning |
| --- | --- |
| `publisher-confirm-type: correlated` | Enables correlated publisher confirms per message/publish attempt in Spring |
| `publisher-returns: true` | Allows the application to handle publisher returns |
| `template.mandatory: true` | Instructs the broker to return messages that cannot be routed to a queue |

### Example Publisher: Waiting for Confirm and Checking Return

~~~java
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class SpringConfirmPublisher {
    private final RabbitTemplate rabbitTemplate;

    public SpringConfirmPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendAndCheck(String eventId, String json)
            throws Exception {
        // CorrelationData.id: unique ID of THIS PUBLISH ATTEMPT,
        // not a publish sequence number or consumer deliveryTag.
        CorrelationData attempt =
            new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.convertAndSend(
            "lab.orders.events",
            "order.created",
            json,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(eventId);
                p.setContentType("application/json");
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setHeader("eventId", eventId);
                return message;
            },
            attempt
        );

        // Synchronous illustration; high throughput should process asynchronously.
        CorrelationData.Confirm confirm =
            attempt.getFuture().get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason());
        }

        if (attempt.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: " +
                attempt.getReturned().getReplyText());
        }

        System.out.println(
            "Broker confirmed publish attempt, no return observed");
        // Consumer business processing is a separate stage.
    }
}
~~~

`CorrelationData.getFuture()` and `getReturned()` exist in Spring AMQP versions supporting the respective APIs. When integrating into your project, verify your Spring Boot/Spring AMQP version and `RabbitTemplate` callback policy.

### Assigning IDs According to Purpose

- **`eventId`**: stable across retries of the same business event; used for consumer idempotency.
- **`CorrelationData.id`**: should be unique for **each publish attempt** to correlate confirms; can change on retry.
- **Java Client `getNextPublishSeqNo()`**: channel-managed number, used when working directly with `Channel`.
- **Consumer delivery tag**: appears when the broker delivers a message to a consumer; not used on the publisher.

**Never claim "Spring CorrelationData = publish sequence number."** Spring uses the underlying confirm mechanism, while the `CorrelationData` API is an abstraction layer for the application to correlate results.

### Centralized Callback Handling

For continuously active publishers, you can configure centralized `RabbitTemplate.ConfirmCallback` and `ReturnsCallback`, or attach continuations onto each `CorrelationData`'s future. Do not let multiple services arbitrarily call `setConfirmCallback` on **the same template** and overwrite each other's callbacks. Inside callbacks, avoid long blocking operations and offload state persistence/retries to a separate workflow.

## 14. Lab 1: Printing Sequence Numbers and Batch Confirmation

**Environment:** lab RabbitMQ with vhost `confirm-lab` created, user has permissions to declare exchanges/queues/bindings; run **`BatchConfirmDemo`** from Section 7.

### Step 1 — Verify Topology

Must have:

| Resource | Properties |
| --- | --- |
| Exchange `lab.orders.events` | Direct, durable |
| Queue `lab.orders.created.q` | Durable |
| Binding | Key `order.created` from exchange to queue |

### Step 2 — Run the Java Demo

Expected console output similar to:

~~~text
CLIENT publish seq=1 eventId=evt-confirm-1
CLIENT publish seq=2 eventId=evt-confirm-2
CLIENT publish seq=3 eventId=evt-confirm-3
BROKER confirmed all 3 publish attempts
~~~

**Illustrative sequence numbers** assume a fresh channel with no prior publishes on that channel. Do not write hard assertions that sequences will **always start at 1 across every channel lifetime**.

### Step 3 — Observe the Queue

If the queue was empty before the lab and no other consumer is running, you should see three ready messages in `lab.orders.created.q`. If a consumer is running, ready may be 0 because messages are processed quickly; check consumer logs and delivered/acked metrics.

### Step 4 — Repeat and Distinguish IDs

Run the demo one more time:

- Each newly created channel gets a fresh sequence scope.
- Strings like `evt-confirm-1` in the demo are **reused** across runs; production must ensure `eventId` is properly assigned per business event.
- The queue may accumulate additional messages: confirm ACK does not automatically deduplicate identical eventIds.

## 15. Lab 2: ACK/NACK Callbacks, `multiple`, and Return

Run `AsyncConfirmDemo` from Section 8. A run sends:

| Event | Routing key | Expected Destination Queue | Return When Mandatory |
| --- | --- | --- | --- |
| `evt-101` | `order.created` | `lab.orders.created.q` | No |
| `evt-102` | `order.unknown` | No queue in this topology | **May receive `basic.return`** |
| `evt-103` | `order.created` | `lab.orders.created.q` | No |

Example output (callback order must not be assumed):

~~~text
SENT seq=1 eventId=evt-101
SENT seq=2 eventId=evt-102
SENT seq=3 eventId=evt-103
RETURN messageId=evt-102 key=order.unknown reason=NO_ROUTE
CONFIRM ACK seq=1 eventId=evt-101
CONFIRM ACK seq=2 eventId=evt-102
CONFIRM ACK seq=3 eventId=evt-103
All 3 publishes got ACK or NACK
~~~

Callbacks may batch with `multiple=true`, causing `settle` to report multiple eventIds at once. If a NACK occurs, inspect the corresponding status rather than assuming the entire batch succeeded. **The return of `evt-102` does not contradict its confirm ACK**, because they answer two different questions.

### Inspecting with CLI

In a broker admin environment, you can run:

~~~bash
rabbitmqctl list_exchanges -p confirm-lab name type durable
rabbitmqctl list_bindings -p confirm-lab
rabbitmqctl list_queues -p confirm-lab name messages_ready messages_unacknowledged consumers
~~~

When the broker runs in Docker/Kubernetes, run via authorized instance/container/pod admin tools. You do not need to delete queues to verify; use a separate queue if you want counts isolated from older data.

## 16. Lab 3: Timeout and Channel Recovery

**Objective:** observe the `UNKNOWN` state of outstanding publishes, not intentionally lose production data.

1. In the lab vhost, start publishing many messages with publisher confirms.
2. Simulate a controlled connection error or stop the publisher before all confirmations arrive; timing alone cannot guarantee which frames reached the broker.
3. Inspect the outstanding map/outbox records: sequences without ACK/NACK **must not be marked definitively FAILED**.
4. Create a new channel: record the **new channel generation** and new sequences. Never match ACKs from the new channel against sequences from the old channel.
5. Retry remaining UNKNOWN eventIds with limits in a separate workflow.
6. Have the consumer check idempotency to detect duplicate publishes if the broker accepted both attempts.

### Possible Outcomes

| Observed Publisher Phenomenon | Interpretation |
| --- | --- |
| Confirm ACK received | Broker confirmed publish per queue/topology semantics |
| Confirm NACK received | Publish attempt was not confirmed successfully by broker; handle accordingly |
| Timeout with no confirm | **UNKNOWN**: broker may have accepted it while ACK was lost |
| Channel closed because exchange does not exist | Declare/topology error; fix configuration rather than hot-retrying |
| Received `basic.return` | Mandatory message has no final queue under current routing |
| Confirm ACK but fallback queue grew | AE may have routed to fallback; does not prove business queue received it |

**Never test fault injection on a production broker.** Under network failures or restarts, exact numbers depend on timing, queue type, storage, version, and system load.

## 17. Common Mistakes with Sequence Tracking

| Anti-pattern | Risk | Correct Approach |
| --- | --- | --- |
| Calling `getNextPublishSeqNo()` before `confirmSelect()` | Tracking is not properly set up for confirmed publishes | Enable confirm mode before publishing |
| Two threads calling `getNextPublishSeqNo()` and publishing on the same channel | `sequence → eventId` mapping can break | One publish owner/lane per channel |
| Sharing one `Map<Long,...>` across multiple channels | Sequence collisions between channels | Separate map per channel/epoch |
| Removing only `deliveryTag` even when `multiple=true` | Older outstanding entries are not cleared, tracking backlog grows | Remove all outstanding keys ≤ tag |
| Treating `ACK(tag,false)` as ACKing all lower seqs | False success marking | When `multiple=false`, settle only that tag |
| Using consumer delivery tag to look up publisher confirm | Two separate tag spaces | Use publish sequence number |
| Marking message successful just because `basicPublish` returned | May not have reached broker | Wait for/handle publisher confirms |
| Missing confirm means message definitely lost | ACK may have been lost after broker commit | Use `UNKNOWN`, retry + idempotency |
| Receiving ACK and claiming consumer completed | Confirm is not consumer acknowledgement | Track consumer/business outcomes |
| Ignoring publisher returns because confirm ACK arrived | Publish may be unroutable | Combine `mandatory`/returns or AE |
| Republishing directly inside confirm callback | Complex thread/channel safety and retry loops | Separate queue/outbox for retry worker |
| Unbounded outstanding map | Memory can grow without bound when broker slows | Backpressure, timeouts, alerts |
| Ignoring shutdown while outstanding entries remain | Pending publishes lost from memory | Persist state, drain/shutdown with deadline |

## 18. Performance, Backpressure, and Monitoring

Confirm mode lets the publisher **know publish outcomes**, but does not automatically cap the number of publishes awaiting the broker. Under high throughput:

- **Limit in-flight publishes** by unconfirmed count or byte size.
- Monitor `outstanding.size()` and **confirm latency** (time from publish attempt to ACK/NACK).
- Record **ACK, NACK, returned, timeout, channel closed**, distinct from `basicPublish` call counts.
- Maintain a **publish owner** so concurrent threads do not corrupt sequence mapping.
- Do not grow channels/connections indefinitely; check CPU, RAM, flow control, and memory/disk alarms.
- With **durable/quorum queues**, confirm latency can reflect persistence/replication cost; evaluate against SLA targets and fault tolerance.
- Apply backoff when the broker is overloaded, avoiding retry storms that worsen the incident.

### Example Log Schema

~~~json
{
  "service": "order-service",
  "eventId": "evt-order-1001",
  "publishAttemptId": "attempt-3",
  "channelGeneration": "connection-8/channel-2",
  "publishSequence": 42,
  "exchange": "orders.events",
  "routingKey": "order.created",
  "confirmResult": "ACK",
  "returnResult": "NOT_RETURNED",
  "confirmLatencyMs": 18,
  "consumerResult": "NOT_OBSERVED"
}
~~~

This is an **illustrative application log**, not data RabbitMQ automatically emits per event. Do not put `eventId`, `messageId`, or `publishSequence` into Prometheus metric labels per event (high cardinality); keep them in logs/traces while aggregating metrics by service, exchange, vhost, and outcome type.

### Cluster Operations and Security

Publishers still need authentication on the **right vhost**, with `write` permission to the exchange. Topology bootstrap accounts may need `configure`, but runtime accounts do not necessarily need it once exchanges/queues exist. Use TLS across networks requiring encryption, manage secrets outside code, and avoid logging sensitive payloads.

**Quorum queues** provide node fault tolerance via quorum replication, but do not tell you whether consumers completed business logic and do not prevent duplicates caused by publisher retries after timeout. Combine publisher confirms, durability, outbox, consumer acknowledgements, and idempotency.

## 19. Publisher Confirms Implementation Checklist

- [ ] `confirmSelect()` runs before tracked publishes on every Java Client channel.
- [ ] `getNextPublishSeqNo()` is read **immediately before publishing** with a single publish owner per channel.
- [ ] Per-channel **sequence → eventId/publish attempt** map exists; tags are never used as business IDs.
- [ ] Confirm callbacks correctly handle `multiple=false` and `multiple=true` for both ACK **and** NACK.
- [ ] Outbox records are never deleted or marked complete merely because `basicPublish` returned.
- [ ] Publisher return/`mandatory` or appropriate AE handling detects routing failures.
- [ ] Timeout deadlines and `UNKNOWN` state exist; timeout is never treated as definitive failure.
- [ ] On reconnect, a new channel generation tracker is created; old sequences are never matched to the new channel.
- [ ] Durable `eventId`, capped/backed-off retries, and idempotent consumers are in place.
- [ ] Durable queues, message persistence, and quorum/replication match required fault tolerance.
- [ ] Outstanding/in-flight limits, confirm latency metrics, and NACK/return/timeout alerts are configured.
- [ ] In Spring AMQP, `publisher-confirm-type=correlated` is configured and `CorrelationData` is managed per attempt.
- [ ] Publisher confirms, routing, consumer acknowledgements, and business outcomes are clearly separated.
- [ ] Connection loss/timeout scenarios are tested in a lab, never by inducing risky faults in production.
- [ ] Per-vhost ACLs, appropriate TLS, and protection of sensitive credentials/metadata are enforced.

## 20. Self-Assessment Questions

1. Why does `basicPublish()` returning normally not prove RabbitMQ received the message?
2. Does `channel.confirmSelect()` enable confirms for all channels on the same connection?
3. Which publish does `getNextPublishSeqNo()` return a number for, and why must it be read close to `basicPublish()`?
4. Channels A and B both have sequence 1. Why must they not share a `Map<Long,eventId>` keyed only by the number?
5. Outstanding holds sequences 1, 2, 3, 4. What does `ACK(deliveryTag=3,multiple=true)` confirm? What about `ACK(3,false)`?
6. Why must a confirm ACK with `multiple=true` process **every** unsettled entry up to the tag?
7. A callback receives `NACK(5,true)`. Should eventIds ≤ 5 be marked **ACK**?
8. Why can a publisher confirm `deliveryTag` not be used for `consumer.basicAck`?
9. A message has no matching binding, yet the publisher receives a confirm ACK. When does `basic.return` appear?
10. If the connection drops before receiving confirm for seq 20, why can a retry produce a duplicate?
11. After reconnect, can sequence 20 from the old channel be used to match an ACK for a new publish?
12. Compare waiting per confirm, batch confirms, and asynchronous confirms in terms of throughput and complexity.
13. In Spring, how does `CorrelationData` correlate a publish? Is it a publish sequence number or an `eventId`?
14. Design an outbox worker that preserves `eventId` across two attempts and distinguishes `ACK`, `NACK`, `RETURNED`, and `UNKNOWN`.
15. Why does a confirm ACK not guarantee the consumer updated the database? What else must be observed?

## 21. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, confirm mode, `deliveryTag`, `multiple`, and ACK/NACK.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): how to publish, mandatory, publisher returns, and unroutable scenarios.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): connection errors, redelivery, and uncertain outcomes.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchanges, bindings, routing keys, and unroutable messages.
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): fallback paths when an exchange finds no queue.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): durability and quorum replication.
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel.confirmSelect`, `getNextPublishSeqNo`, `addConfirmListener`, and `waitForConfirmsOrDie`.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, `CorrelationData`, and publisher confirms/returns configuration.

### Key Takeaways

**Publisher confirm mode is enabled per channel via `confirmSelect()`.** When using the Java Client, `getNextPublishSeqNo()` associates **the next publish's sequence number on that channel** with an `eventId`/publish attempt. The broker responds with ACK/NACK using **`deliveryTag`** and **`multiple`**: if `multiple=true`, you must settle **every outstanding sequence ≤ tag**, not just the final tag. A confirm ACK is **not** a consumer acknowledgement and **does not automatically guarantee routing to the intended queue**. When a confirm does not arrive due to timeout or connection loss, the outcome is **UNKNOWN**, requiring an outbox, capped retries, and an idempotent consumer. For high-load systems, async confirms combined with per-channel maps, backpressure, publisher returns, and broker monitoring form the foundation of a reliable producer.
