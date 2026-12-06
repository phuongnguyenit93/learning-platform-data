# Where Do `requeue=true` and `requeue=false` Route Messages in RabbitMQ?

## 1. Objectives and Opening Scenario

In RabbitMQ, when a consumer receives a message from a queue using **manual acknowledgement**, the consumer must decide how to report the processing outcome to the broker. There are three basic response groups:

- **`basic.ack`:** Processed successfully; the broker may remove the delivery from the queue.
- **`basic.reject` or `basic.nack` with `requeue=true`:** Rejects this delivery; asks the broker to **put the message back into the source queue** so it has a chance to be redelivered.
- **`basic.reject` or `basic.nack` with `requeue=false`:** Rejects and **does not return to the source queue**; if a dead-letter exchange (DLX) and valid route exist, the broker forwards the message via dead-lettering; otherwise the message may be discarded.

This lesson belongs to the **Consumer Acknowledgements** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. It is core knowledge when building asynchronous messaging systems across exchanges, queues, bindings, routing, and Java/Spring AMQP; requeue decisions directly impact retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

**Scenario:** Order Service emits an `orders.created` event through exchange `orders.events` to queue `billing.orders.q`. Billing Service receives the message, but the invoice creation API fails. Should Billing return `requeue=true` or `requeue=false`? Where will the message go afterward?

After this lesson, you will be able to:

1. Explain the **Ready → Unacked → Acked / Requeued / Dead-lettered / Discarded** lifecycle.
2. Predict destinations when using `basic.reject` and `basic.nack` with each `requeue` value.
3. Distinguish **returning to the source queue**, **dead-lettering to an exchange**, **delayed retries**, and **automatic redelivery on connection/channel close**.
4. Determine the impact of DLX, bindings, routing keys, TTL, and quorum queue delivery limits.
5. Write RabbitMQ Java client and Spring AMQP examples that handle ACK/NACK properly.
6. Avoid infinite requeue loops, duplicate processing, wrong-channel ACKs, and message loss due to missing DLX.
7. Design error-classification policies, observability, and practical verification tests.

> **Protocol Scope:** Examples use RabbitMQ **AMQP 0-9-1**. APIs in AMQP 1.0, MQTT, STOMP, or RabbitMQ Streams do not necessarily have identical `basic.nack`/`basic.reject` parameters.

## 2. General Path Once a Message Is Delivered

First, the publisher sends to an **exchange**. The exchange uses bindings and routing keys to select queues; consumers do not receive directly from exchanges. When the broker delivers a message to a consumer in manual ack mode, the message becomes an **unacknowledged delivery** (`Unacked`). The consumer's decision leads to the following branches.

```mermaid
flowchart TD
    P["Publisher"] --> E["Exchange / Binding"]
    E --> Q["Source queue<br/>billing.orders.q"]
    Q --> R["Ready"]
    R -->|"basic.deliver / basic.get<br/>manual ack"| U["Unacked"]
    U -->|"basic.ack"| DONE["Processing done<br/>removed from queue"]
    U -->|"basic.nack / basic.reject<br/>requeue=true"| R
    U -->|"basic.nack / basic.reject<br/>requeue=false"| DL{"Does queue have DLX<br/>and valid target path?"}
    DL -->|"Yes"| X["Dead-letter exchange"]
    X --> DQ["Target queue<br/>e.g. billing.orders.dlq"]
    DL -->|"No"| DROP["Discard / no copy<br/>left in source queue"]
    U -->|"Channel / connection dies<br/>before ACK"| R
```

The diagram illustrates **the common paths**. With a quorum queue having a **delivery limit**, a message redelivered beyond its allowed count can be dead-lettered or discarded **even when the consumer requested requeue**. Furthermore, having a DLX alone is not enough to guarantee message retention: the DLX also needs a binding to a destination queue, proper permissions, and storage/availability conditions.

### Decision Table Before Diving Deeper

| What does the consumer send? | Typical destination | Kept in source queue? | When to use? |
| --- | --- | --- | --- |
| `basicAck(tag, false)` | Nowhere; delivery is confirmed | **No** | Business logic committed, or event verified already processed |
| `basicReject(tag, true)` | **Same source queue** | **Yes**, for redelivery | Transient failure, only when immediate redelivery is acceptable |
| `basicNack(tag, false, true)` | **Same source queue** | **Yes**, for redelivery | Similar to reject, while nack API supports multiple deliveries |
| `basicReject(tag, false)` | **DLX if configured; otherwise discard** | **No** | Permanent error or routing into a separate retry/DLQ flow |
| `basicNack(tag, false, false)` | **DLX if configured; otherwise discard** | **No** | Reject one delivery without requeue |
| Channel/connection dies before ACK | Broker **auto-requeues** unacked deliveries | Usually **yes** | Recovery scenario, not an explicit consumer command |
| `autoAck=true` | Broker considers delivery ACKed upon send | No Unacked delivery to nack | Only when message loss on client failure is acceptable |

**Note:** The word "retry" describes a **business goal**, not the name of a button that guarantees a delay. `requeue=true` **does not** automatically provide a wait interval or a safe retry counter.

## 3. Where Do `basic.reject` and `basic.nack` Differ?

The RabbitMQ Java client supports:

```java
// ACK: successfully processed one delivery.
channel.basicAck(deliveryTag, false);

// REJECT: rejects strictly one delivery.
channel.basicReject(deliveryTag, true);    // requeue
channel.basicReject(deliveryTag, false);   // do not requeue

// NACK: adds the multiple flag.
channel.basicNack(deliveryTag, false, true);
channel.basicNack(deliveryTag, false, false);
```

`basic.reject` is part of AMQP 0-9-1. `basic.nack` is an **extension** supported by RabbitMQ, adding the ability to reject multiple deliveries at once.

| API | Parameters | Scope of impact |
| --- | --- | --- |
| `basicAck(deliveryTag, multiple)` | `multiple=false` one delivery; `true` ACKs all unacked deliveries up to mark | Confirms success |
| `basicReject(deliveryTag, requeue)` | One delivery; `true` or `false` | Rejects one delivery |
| `basicNack(deliveryTag, multiple, requeue)` | `multiple=false`: one delivery; `true`: unacked deliveries up to tag | Rejects one or multiple deliveries |

### `multiple` and `requeue` Are Not the Same Flag

For instance, `basicNack(12, true, false)` means **reject unacked deliveries on the channel with tag not exceeding 12**, and **do not requeue those deliveries**; they may be dead-lettered in bulk if the queue has a DLX.

Never interpret `multiple=true` as "resend multiple times," or `requeue=true` as "send to multiple queues."

### Delivery Tag Belongs to the Channel, Not the Message ID

Each delivery received via `basic.consume` or `basic.get` has a **delivery tag meaningful only on the receiving channel**. The tag is not the `messageId` or `correlationId` from the publisher.

- ACK/NACK on the **exact channel** that received the delivery.
- Never ACK/NACK the same delivery twice.
- Never use an old tag after reconnecting or switching channels.
- If multiple business tasks finish **out of order**, avoid `multiple=true` so you do not accidentally ACK/NACK still-running tasks.

Violations can cause the broker to return `PRECONDITION_FAILED – unknown delivery tag` and close the channel. When the channel closes, unacked deliveries may be redelivered.

## 4. `requeue=true`: Returning to the **Source Queue**

Consider a message initially in `billing.orders.q`:

```mermaid
sequenceDiagram
    participant C as Billing Consumer A
    participant Q as billing.orders.q
    participant B as Billing Consumer B
    Q-->>C: delivery(tag=42, body=order-1001)
    Note over C,Q: Message is Unacked
    C->>Q: basic.nack(42, multiple=false, requeue=true)
    Note over Q: Broker puts message back in source queue
    alt Consumer B is ready
        Q-->>B: new delivery, new tag on channel B
    else A is available consumer
        Q-->>C: May redeliver on channel A
    end
```

The broker handles the request by **returning the message to the queue it came from**, making it a candidate for the next delivery. The message **does not automatically pass through a retry exchange** and **does not enter a DLQ** just because you set `requeue=true`.

### 4.1. Where Is the Message Placed?

RabbitMQ tries to restore a requeued message to its **original position** if possible; when multiple consumers are receiving and acking concurrently, its position can end up closer to the head of the queue. Do not rely on assuming "always at the tail of the queue" or "guaranteed to redeliver immediately next."

Factors affecting observed ordering include:

- Multiple consumers/connections fetching messages concurrently.
- Priority queues, queue policies, and queue types.
- Unacked messages with interleaved ACKs/NACKs.
- Quorum queues, delivery limits, and redelivery attempts.
- Another worker processing faster despite receiving a later message.

**Conclusion:** `requeue=true` does not guarantee **business FIFO**, does not guarantee the **same consumer** receives it again, does not guarantee **waiting long enough**, and does not guarantee the message was never previously processed.

### 4.2. Does `requeue=true` Always Mean Immediate Redelivery?

The message can be redelivered **very quickly**, especially when consumers still have prefetch credit and the queue has available consumers. However, there is no fixed promise like "after exactly X milliseconds"; redelivery also depends on load and broker state.

Example:

```text
billing.orders.q:
  Consumer A: nack(requeue=true)
  Consumer B: can receive the same message again
  Consumer C: also processing other messages

Does NOT provide:
  Delay = 5 seconds
  Retry count = 3 attempts
  Consumer affinity = A
```

### 4.3. What Does `redelivered` Indicate?

A redelivered message may have `Envelope.isRedeliver() == true` (Java client) or the `redelivered` property in Spring message properties.

- **`true`** means the broker marks that the delivery may have been delivered previously.
- **`false`** is not absolute proof regarding business state outside the broker.
- This flag **is not an attempt counter** and does not confirm a database transaction committed.
- Never use `redelivered` as an idempotency key; use a **stable eventId/messageId** in payload/properties and persist processing state.

### 4.4. Requeue Is Not a Backoff Retry Feature

If code is written like this:

```java
try {
    callUnavailablePaymentApi();
    channel.basicAck(tag, false);
} catch (Exception error) {
    channel.basicNack(tag, false, true);
}
```

while the Payment API remains down, the queue can loop:

```text
deliver → API error → nack(requeue=true)
        → redeliver → API error → nack(requeue=true)
        → redeliver → ...
```

This is a **requeue/redelivery loop**. It can spike CPU and network usage, increase load on a failing downstream, occupy prefetch slots, and delay other messages. Never use "nack and hope for luck" as a primary retry strategy.

### 4.5. Important Exception: Quorum Queue Delivery Limit

With **quorum queues**, RabbitMQ supports limiting delivery/redelivery attempts. If a message exceeds the configured **delivery limit**, it can be **dead-lettered** (when an appropriate DLX exists) or **discarded**. Therefore, saying "`requeue=true` always keeps the message in the source queue forever" is **false**.

Practical implications:

- `requeue=true` is a **request to put back**, not an infinite guarantee.
- Counters and delivery limits depend on RabbitMQ config/version; in RabbitMQ 4.x quorum queues have a default delivery limit per release docs.
- After multiple redeliveries, a message can leave the source queue **even though the consumer last passed requeue=true**.
- Always check the DLQ, `delivery-limit` policy, and observable headers when using quorum queues.

## 5. `requeue=false`: Leaves the Source Queue, Yet **Not Guaranteed to Enter the DLQ**

When a consumer calls:

```java
channel.basicReject(deliveryTag, false);
// or:
channel.basicNack(deliveryTag, false, false);
```

the broker **does not put the message back into the source queue**. What happens next depends on whether that queue has a **dead-letter exchange (DLX)** configured.

### 5.1. No DLX Configured: Message May Be Discarded

Suppose `billing.orders.q` has no `x-dead-letter-exchange`/DLX policy:

```mermaid
flowchart LR
    C["Billing Consumer"] -->|"basic.nack<br/>requeue=false"| Q["billing.orders.q"]
    Q -->|"no DLX"| LOST["Message discarded<br/>no longer in queue"]
```

There is no default RabbitMQ mechanism that automatically generates a queue named `billing.orders.dlq`. **`requeue=false` does not mean "always move to DLQ."** Without a designed dead-letter path, the message can be lost from processing.

This is a serious bug when writing:

```java
catch (Exception e) {
    channel.basicNack(tag, false, false);
}
```

and assuming "RabbitMQ will automatically save every failure for later handling."

### 5.2. DLX Exists, Yet Routes to No Queue: Still Can Be Lost

Suppose the source queue has DLX `billing.dead.exchange`, yet:

- The DLX does not exist when the broker needs to dead-letter.
- The DLX exists but **has no matching binding**.
- The message's routing key when dead-lettered does not match the target queue.
- The target queue was deleted, is unavailable, or hits storage issues.
- Permissions and infrastructure conditions fail to meet configuration/operational requirements.

In those cases **never assume** the message was safely saved. RabbitMQ may fail to route or drop the message during dead-lettering under current semantics/configuration.

**DLX durability does not turn dead-lettering into a guaranteed atomic queue-transfer transaction.** With quorum queues, RabbitMQ provides an at-least-once dead-lettering mechanism when configured and prerequisites are met; do not assume this implicitly for all queues.

### 5.3. DLX and Binding Properly Configured: Message Goes Through Exchange to DLQ

```mermaid
flowchart LR
    C["Billing Consumer"] -->|"nack(tag,false,false)"| Q["Source queue<br/>billing.orders.q"]
    Q -->|"dead-letter publish"| X["DLX: billing.dead.exchange<br/>direct"]
    X -->|"binding key=billing.failed"| DLQ["DLQ<br/>billing.orders.dlq"]
    DLQ --> OPS["Error handler / triage"]
```

Here:

1. The consumer **does not send directly** to `billing.orders.dlq`.
2. The broker removes the message from normal source-queue processing and **internally publishes to the DLX**.
3. The DLX routes using binding keys just like any other exchange.
4. The target queue receives the message if routing and storage conditions are valid.

**DLX is an exchange; DLQ is a queue.** One DLX can route to one or multiple queues depending on exchange type and bindings. A `*.dlq` name is merely a system convention, not an automatic name transformation by RabbitMQ.

## 6. How Do Dead-Letter Routing Keys and Metadata Change?

If the source queue has a DLX configured, the broker needs to know which **routing key** to use for the internal publish to the DLX.

### 6.1. With and Without `dead-letter-routing-key`

Suppose the publisher initially sent the message with:

```text
exchange = orders.events
routingKey = orders.created
queue = billing.orders.q
```

When the message is `nack(requeue=false)`:

| Source queue configuration | Which routing key is used to publish to DLX? |
| --- | --- |
| Only `x-dead-letter-exchange=billing.dead.exchange` | Usually preserves original routing key (`orders.created`) |
| Also `x-dead-letter-routing-key=billing.failed` | Uses the new routing key (`billing.failed`) |

Therefore, if the DLX is a **direct exchange** and the DLQ is only bound with `billing.failed`, you must set the corresponding dead-letter routing key (or adjust the binding to match the actual key). A typo in the routing key can cause dead-lettered messages to route to no queue.

With a **fanout DLX**, routing keys do not affect string-matching bindings, though documenting consistently helps operators understand the flow. With topic/direct DLXs, verify actual patterns and keys.

### 6.2. `x-death` Headers and Failure Trail

Dead-lettered messages can carry metadata added/updated by RabbitMQ, such as:

- `x-death`: dead-letter history with queue, reason, and related counts; RabbitMQ may aggregate entries per queue/reason.
- `x-first-death-exchange`, `x-first-death-queue`, `x-first-death-reason`.
- In some versions, additional fields describing the latest dead-letter event.

Common `reason` values include:

| Reason | Event triggering dead-letter |
| --- | --- |
| `rejected` | Consumer `basic.reject`/`basic.nack` with `requeue=false` |
| `expired` | Message TTL expired in queue |
| `maxlen` | Queue exceeded max-length limit |
| `delivery_limit` | Quorum queue reached delivery limit |

**`x-death` is not a "universal retryCount for every application."** It reflects dead-letter events; a message `requeue=true` via the normal path **does not necessarily add an `x-death` entry**. Attempt counts also depend on queue type, RabbitMQ version, retry policies, and application-performed republishes.

Never rely solely on headers to prove an external side effect succeeded or failed. Stable event IDs and idempotency in the business system are required.

### 6.3. Watch Out for Dead-Letter Loops

A misconfigured topology can create a cycle:

```text
billing.orders.q --DLX--> retry.q --DLX--> billing.orders.q
                       \______________________________/
```

This cycle can be an **intentional retry pattern** when `retry.q` applies a TTL before returning to the main queue, yet without limits and poison-message handling it can loop endlessly. RabbitMQ detects certain dead-letter cycles lacking valid rejections and may drop messages to break loops; never rely on that behavior as a controlled retry strategy.

**Retry queues need an attempt cap and a terminal DLQ**, not just two exchanges/queues wired in a circle hoping the broker decides when to stop.

## 7. How Does `requeue=true` Differ from Delayed Retry and DLQ?

| Mechanism | Where does the message go? | Delay? | When to use? |
| --- | --- | --- | --- |
| `nack(requeue=true)` | Back to **source queue** | **No automatic delay** | Very brief transient error, attempts controlled in application |
| `nack(requeue=false)` + DLX to **DLQ** | DLX → terminal error queue | Not required | Permanent failure, needing analysis/fix and manual replay |
| `nack(requeue=false)` + DLX to **retry queue** | DLX → retry queue | Delay only if TTL/scheduler/plugin designed | Transient failure, retry with backoff |
| Consumer republishes to retry exchange then ACKs source | Retry exchange → retry queue | Per retry strategy | When code needs full control over delay/attempts |
| Channel/connection lost while Unacked | Broker returns message to source queue | Not an intentional delay | Crash/network failure recovery |

### 7.1. A Retry Pattern Using Queue TTL

Conceptual example:

```mermaid
flowchart LR
    MAIN["billing.orders.q<br/>consumer"] -->|"nack false"| DX["billing.retry.exchange"]
    DX --> RQ["billing.retry.5s.q<br/>message TTL 5s"]
    RQ -->|"TTL expires, dead-letter"| BACK["orders.events"]
    BACK -->|"orders.created"| MAIN
    MAIN -->|"after max attempts<br/>route to DLQ"| DLQ["billing.orders.dlq"]
```

**This diagram is only a logical design:** to make it run, you must actually configure DLX/routing keys on each queue, exchange types, and bindings. No `requeue=false` flag creates "5s" by itself.

There is a major trade-off: **a consumer sending `nack(requeue=false)` cannot pass "this is attempt 1 or attempt 4" to the broker through the nack parameter alone**. To give different attempts different backoffs, you usually need multiple retry tiers, retry metadata in the application, or controlled republishing/scheduling.

### 7.2. ACKing Source After Republish Carries Duplicate Risk

Another retry approach:

1. Consumer keeps the original message Unacked.
2. Application publisher sends a **retry copy** to another exchange/queue.
3. Wait for publisher confirm and handle mandatory returns for the retry copy.
4. Once the retry copy is confirmed received per contract, ACK the original message.

If the application crashes **after publishing the retry but before ACKing the original**, the broker can redeliver the original → **two copies** exist. Idempotency by `eventId` is required. If you ACK the original **before** the retry publish is guaranteed, both can be lost. Thus, there is no fully atomic transfer across queues simply from ordering those two commands.

### 7.3. Choosing Strategies in Production

- **Very brief transient failure:** Can requeue, while applying circuit breakers/rate limits and capping re-processing attempts.
- **Transient failure needing wait time:** Prefer a delayed retry path/scheduler or appropriate consumer pause mechanism.
- **Permanent failure:** `requeue=false` to a verified DLQ, or persist the error durably in an audit store.
- **Widespread downstream outage:** Reduce concurrency/consumer count to create backpressure instead of immediately requeuing everything.
- **Uncertain whether business logic committed:** Use idempotency; never guess from redelivery.

## 8. Java Client: Self-Verifying Lab for Three Outcomes

The following lab creates **test-only** resources with random names, avoiding collisions with production queues. Within one connection and channel:

1. Publish a message to the source queue via the **default exchange**.
2. Fetch with `basicGet(..., false)` and call `basicReject(..., true)`: the message can be retrieved again from the source queue.
3. Fetch again, call `basicNack(..., false, false)`: the message routes via DLX to the DLQ.
4. Create another queue **without a DLX**, reject with `requeue=false`: the message is no longer in that queue.

This is an ACK/NACK experiment, not a recommendation to use `basic.get` in continuously running workers. For production workloads, prefer `basic.consume`/`@RabbitListener`.

### 8.1. Maven Dependency

In a Java 17+ project using the RabbitMQ Java client:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

The version above is illustrative; pick a version compatible with your project and dependency security policies.

### 8.2. Complete Java Program

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public class NackRoutingLab {

    private static GetResponse waitForMessage(
            Channel channel, String queueName) throws Exception {

        // Bounded polling only, avoid infinite busy polling.
        for (int attempt = 0; attempt < 30; attempt++) {
            GetResponse response = channel.basicGet(queueName, false);
            if (response != null) {
                return response;
            }
            Thread.sleep(100);
        }
        throw new IllegalStateException(
                "No message within lab timeout on " + queueName);
    }

    private static byte[] bytes(String message) {
        return message.getBytes(StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Lab: guest/guest may work on loopback if broker permits.
        // Production: configure credentials, vhost, and secure TLS.

        try (Connection connection = factory.newConnection("nack-lab");
             Channel channel = connection.createChannel()) {

            String suffix = UUID.randomUUID().toString().replace("-", "");
            String dlx = "lab.nack.dlx." + suffix;

            // 1. Prepare DLX and DLQ before declaring source queue.
            channel.exchangeDeclare(
                    dlx, BuiltinExchangeType.DIRECT, false);

            String deadQueue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.queueBind(deadQueue, dlx, "dead");

            // 2. Source queue: nack(false) routes to this DLX.
            Map<String, Object> sourceArguments = new HashMap<>();
            sourceArguments.put("x-dead-letter-exchange", dlx);
            sourceArguments.put("x-dead-letter-routing-key", "dead");

            String sourceQueue = channel.queueDeclare(
                    "", false, true, false, sourceArguments).getQueue();

            channel.confirmSelect();

            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .messageId("evt-" + suffix)
                            .contentType("text/plain")
                            .build();

            // 3. Publish via default exchange: routing key = queue name.
            channel.basicPublish(
                    "", sourceQueue, true, props, bytes("order-1001"));
            channel.waitForConfirmsOrDie(5_000);

            // 4. Receive then REQUEUE: message returns to source queue.
            GetResponse first = waitForMessage(channel, sourceQueue);

            System.out.println("First delivery = "
                    + new String(first.getBody(), StandardCharsets.UTF_8));

            channel.basicReject(
                    first.getEnvelope().getDeliveryTag(), true);

            // Another get can retrieve this message again.
            GetResponse second = waitForMessage(channel, sourceQueue);

            System.out.println("Requeued delivery = "
                    + new String(second.getBody(), StandardCharsets.UTF_8));
            System.out.println("redelivered = "
                    + second.getEnvelope().isRedeliver());

            // 5. DO NOT REQUEUE: route message through DLX.
            channel.basicNack(
                    second.getEnvelope().getDeliveryTag(),
                    false, // multiple=false: single delivery
                    false  // requeue=false: dead-letter if DLX exists
            );

            GetResponse dead = waitForMessage(channel, deadQueue);
            System.out.println("DLQ received = "
                    + new String(dead.getBody(), StandardCharsets.UTF_8));

            Map<String, Object> headers = dead.getProps().getHeaders();
            if (headers != null) {
                System.out.println("x-death = " + headers.get("x-death"));
            }
            channel.basicAck(
                    dead.getEnvelope().getDeliveryTag(), false);

            // 6. Queue WITHOUT DLX, test requeue=false.
            String noDlxQueue = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            channel.basicPublish(
                    "", noDlxQueue, true, props, bytes("discard-demo"));
            channel.waitForConfirmsOrDie(5_000);

            GetResponse toDiscard =
                    waitForMessage(channel, noDlxQueue);

            channel.basicReject(
                    toDiscard.getEnvelope().getDeliveryTag(), false);

            System.out.println("No-DLX queue empty after reject? "
                    + (channel.basicGet(noDlxQueue, false) == null));

            // 7. Clean up only the resources created by the lab.
            channel.queueDelete(sourceQueue);
            channel.queueDelete(deadQueue);
            channel.queueDelete(noDlxQueue);
            channel.exchangeDelete(dlx);
        }
    }
}
```

**Expected output** (queue names and UUID vary; broker logs may lag):

```text
First delivery = order-1001
Requeued delivery = order-1001
redelivered = true
DLQ received = order-1001
x-death = ...
No-DLX queue empty after reject? true
```

**Why does the lab use exclusive, non-durable, server-named queues?** To avoid leaving demo data around after the connection closes. Never use this queue type for real order events needing durable persistence.

**Why include publisher confirm?** So the experiment knows the broker processed the initial publish before attempting to get. **Publisher confirm does not replace consumer ACK**, and with non-durable lab queues it does not make messages persistent either.

**Why use `basic.get`?** To illustrate each state step-by-step in a single process. RabbitMQ recommends `basic.consume` for continuous workers because `basic.get` requires a request–response round-trip per fetch; QoS prefetch also does not apply to `basic.get`.

### 8.3. If the Lab Does Not Yield the Expected Output

- If `get` returns `null`, verify connection/vhost, queue declaration, publish, and routing key; use bounded polling as in the sample.
- If the message is missing from the DLQ, check the **DLX name**, binding key `dead`, `requeue=false` flag, and whether the source has `x-dead-letter-exchange`/`x-dead-letter-routing-key`.
- If the broker reports `RESOURCE_LOCKED`, ensure you are not accessing an exclusive queue from a second connection.
- If the broker reports `PRECONDITION_FAILED`, you may have redeclared the same name with incompatible properties or ACKed the wrong tag/channel.
- If the redelivered message has an unexpected `redelivered` flag, check queue type, processing attempts, and get calls; never use the `redelivered` flag as business truth.
- If the lab stops before cleanup, exclusive queues are deleted when the owning connection terminates; exchange `lab.nack.dlx.<uuid>` may remain until deleted by an admin if the app crashed before `exchangeDelete`. Only delete **exact lab resource names** after verification.

## 9. Long-Running Java Consumer: Classify Errors Before Deciding ACK/NACK

In production, consumers usually use `basic.consume` instead of `basic.get`. The example below illustrates error classification:

- **Succeeded or already-processed duplicate** → ACK.
- **Permanent error** (invalid schema/unrecoverable business rule violation) → NACK `requeue=false`, with configured DLX/error queue.
- **Transient error** → depends on strategy: can briefly requeue once, or use delayed retry (usually more appropriate if errors persist).

### 9.1. Java Callback Example

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;

public class BillingConsumerExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection("billing-consumer");
        Channel channel = connection.createChannel();

        // Assume queue exists and owner already configured DLX/DLQ.
        channel.basicQos(10);

        channel.basicConsume(
                "billing.orders.q",
                false, // manual acknowledgement
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();

                    try {
                        String payload = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        // In practice: validate, idempotency, DB commit.
                        if (!payload.startsWith("order-")) {
                            throw new IllegalArgumentException("Bad payload");
                        }

                        System.out.println("Processed " + payload);
                        channel.basicAck(tag, false);

                    } catch (IllegalArgumentException permanent) {
                        // Assumes DLX is properly configured.
                        channel.basicNack(tag, false, false);

                    } catch (Exception temporaryOrUnknown) {
                        // Minimalist illustration only:
                        // immediate requeue can cause a redelivery loop.
                        channel.basicNack(tag, false, true);
                    }
                },
                consumerTag -> {
                    System.out.println("Consumer cancelled: " + consumerTag);
                }
        );

        System.out.println("Billing consumer started");
        // Production: manage lifecycle and graceful shutdown in service host.
    }
}
```

**Do not copy `catch(Exception) → requeue=true` verbatim into production**. Transient errors need a retry budget, backoff/circuit breaker, and observability; unknown errors can occur **after DB commit**, so idempotent handling is mandatory.

### 9.2. ACK After Commit, Not Just After Parse

```mermaid
sequenceDiagram
    participant R as RabbitMQ
    participant C as Billing Consumer
    participant DB as Database
    R-->>C: Deliver order.created (tag=31)
    C->>DB: Commit invoice + processed eventId
    DB-->>C: Succeeded
    C->>R: basic.ack(31)
    Note over C,R: If connection drops before ACK,<br/>broker may redeliver
```

If the consumer ACKs **before** DB commit and the DB subsequently fails, the message may already be lost from the queue. If the DB commits first and the ACK is lost on the network, the message may be redelivered. Hence **idempotency** with event IDs/unique constraints is a required design for critical business logic.

### 9.3. Do Not Use ACK/NACK `multiple=true` During Parallel Processing

Suppose a channel delivered tags 10, 11, and 12 to three business threads. Tag 12's task finishes first:

```text
basicAck(12, true)
    → may ACK 10, 11, and 12 even though 10 and 11 are not done.

basicNack(12, true, false)
    → may reject 10, 11, and 12 and dead-letter the whole batch.

basicAck(12, false)
    → ACKs only tag 12.
```

With multiple async workers, use **`multiple=false`** and ACK/NACK on the **exact receiving channel**, even when offloading processing to another executor. Manage channel lifetime and shutdown so tasks never ACK a new channel after reconnect.

## 10. Spring AMQP: Which Exceptions Produce `requeue=true/false`?

With Spring AMQP, many applications do not call `basicNack` directly. Instead, the listener throws an exception, and the **listener container** decides ACK/NACK based on `acknowledgeMode`, `defaultRequeueRejected`, retry interceptors, and exception type.

### 10.1. Spring's `AcknowledgeMode.AUTO` Is Not AMQP Auto-Ack

In Spring `AcknowledgeMode.AUTO`, the container normally:

1. Receives the message using an ACK-enabled mechanism.
2. Invokes the listener.
3. **ACKs when the listener succeeds** per configuration.
4. When the listener throws an exception, the container rejects the message with a requeue flag depending on config/exception type.

This differs from `AcknowledgeMode.NONE` (equivalent to broker noAck/automatic acknowledgements), where there is no Unacked delivery for the application to NACK.

### 10.2. Default Requeue Configuration on Error

Spring Boot example with `SimpleMessageListenerContainer`:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

With `default-requeue-rejected=false`, messages failing with a listener exception can be rejected/nacked by the container **without requeue**, routing to a DLX if configured. The typical default in Spring listener containers is **true**; thus if unchanged and a listener always throws, a message can be requeued continuously.

**Warning:** Boot settings differ between `simple` and `direct` containers. When using DMLC, place properties under `spring.rabbitmq.listener.direct` per your Boot version; never assume a `simple` setting affects all containers.

### 10.3. Forcing Behavior by Exception Type

Spring AMQP supports:

- `AmqpRejectAndDontRequeueException`: forces rejection **without requeue**, even when container defaults allow requeue.
- `ImmediateRequeueAmqpException`: forces **immediate requeue**, even when container defaults disable requeue.

Example:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.ImmediateRequeueAmqpException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(queues = "billing.orders.q")
    public void receive(String payload) {

        try {
            // Service method needs real validation, idempotency,
            // processing, and transaction commit.
            processBilling(payload);

        } catch (InvalidBusinessEventException permanent) {
            throw new AmqpRejectAndDontRequeueException(
                    "Cannot process event; send to DLX if configured",
                    permanent);

        } catch (TemporaryDownstreamException temporary) {
            // Illustrates immediate requeue only, no backoff.
            throw new ImmediateRequeueAmqpException(
                    "Downstream temporarily unavailable",
                    temporary);
        }
    }

    private void processBilling(String payload) {
        // Real business code.
    }

    private static class InvalidBusinessEventException
            extends RuntimeException { }

    private static class TemporaryDownstreamException
            extends RuntimeException { }
}
```

**This is an example of requeue control, not a production retry policy.** A repeated `ImmediateRequeueAmqpException` can cause a requeue loop. For real transient errors, consider bounded retry interceptors, recoverers, DLX retry queues, or schedulers.

### 10.4. Manual ACK in Spring

When you need to decide ACK/NACK directly from business results, configure `MANUAL`:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

public class BillingManualAckListener {

    @RabbitListener(
            queues = "billing.orders.q",
            ackMode = "MANUAL")
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            String payload = new String(
                    message.getBody(),
                    java.nio.charset.StandardCharsets.UTF_8);

            // Validate, idempotency, commit.
            System.out.println("Handled " + payload);

            channel.basicAck(tag, false);

        } catch (IllegalArgumentException permanent) {
            channel.basicNack(tag, false, false);

        } catch (Exception temporary) {
            // Example only: has no built-in delay/backoff.
            channel.basicNack(tag, false, true);
        }
    }
}
```

**Note:** When using `MANUAL`, the application is responsible for ACKing/NACKing exactly once and preventing unhandled exceptions from escaping after an ACK/NACK in ways that cause unintended container behavior. Transaction and listener error-handler interactions must be explicitly designed and tested.

### 10.5. Spring Retry, Recoverer, and Poison Messages

A more practical pattern for transient errors is:

1. Spring retry interceptor retries within **bounded limits** (optionally with backoff).
2. If still failing, a **recoverer** records the failure or throws an appropriate exception.
3. The container rejects with `requeue=false` so the message enters DLX/DLQ when configured.
4. The system alerts, triages, and replays once resolved.

Concepts like `stateless`/`stateful retry`, transactions, and recoverers affect the outcome; consult the matching Spring AMQP docs and run integration tests before adopting. Never assume any `retry.enabled=true` config creates a DLQ automatically.

## 11. Configuring DLX/DLQ: Requires **Exchange, Queue, and Binding**

### 11.1. Sample Billing Topology

```text
Source exchange:
  orders.events                (topic)

Business queue:
  billing.orders.q             (durable)
  binding: orders.events + orders.created

Dead-letter exchange:
  billing.dead.exchange        (direct)

Dead-letter queue:
  billing.orders.dlq           (durable)
  binding: billing.dead.exchange + billing.failed

Source queue:
  DLX = billing.dead.exchange
  dead-letter-routing-key = billing.failed
```

Creation steps in RabbitMQ Java client (snippet on an open `channel`):

```java
channel.exchangeDeclare(
        "orders.events", "topic", true);
channel.exchangeDeclare(
        "billing.dead.exchange", "direct", true);

channel.queueDeclare(
        "billing.orders.dlq", true, false, false, null);
channel.queueBind(
        "billing.orders.dlq",
        "billing.dead.exchange",
        "billing.failed");

channel.queueDeclare(
        "billing.orders.q", true, false, false, null);
channel.queueBind(
        "billing.orders.q",
        "orders.events",
        "orders.created");
```

**Not enough yet:** those calls only create queues/routes. You still need to attach the **DLX to the source queue**; prefer using a policy if your organization permits.

### 11.2. Prefer Policy for DLX When Appropriate

RabbitMQ recommends configuring DLX via **policy** to avoid hardcoding `x-arguments` in every application's code. Example run by an admin account (with DLX/DLQ/binding already created):

```bash
rabbitmqctl set_policy -p / \
  BILLING_DLX '^billing\.orders\.q$' \
  '{"dead-letter-exchange":"billing.dead.exchange","dead-letter-routing-key":"billing.failed"}' \
  --apply-to queues
```

**Distinguish configuration keys:**

- In **queue declaration arguments**: `x-dead-letter-exchange` and `x-dead-letter-routing-key`.
- In **policy definition**: `dead-letter-exchange` and `dead-letter-routing-key`.

When a client explicitly passes `x-arguments` for the same purpose, they usually take precedence over user policies; choose **one source of truth** and verify which policy is actually active.

If needing direct declaration in Java (e.g., lab):

```java
Map<String, Object> args = new HashMap<>();
args.put("x-dead-letter-exchange", "billing.dead.exchange");
args.put("x-dead-letter-routing-key", "billing.failed");

channel.queueDeclare(
        "billing.orders.q", true, false, false, args);
```

This snippet is **not an ALTER command** to modify an existing queue declared with incompatible arguments; RabbitMQ can return `PRECONDITION_FAILED` on redeclare. In production, apply controlled policies/migrations rather than changing arguments ad hoc.

### 11.3. Access Permissions When Declaring DLX

When declaring a queue with a DLX, RabbitMQ checks corresponding permissions, including **read on the source queue** and **write on the DLX** at declaration time, in addition to configure permission needed for the queue. Thus a topology-provisioning account may need broader rights than a **runtime consumer that only reads the queue**.

Do not grant `configure=.*` to every consumer just to handle `requeue=false`. Separate the topology provisioner from the runtime user where appropriate.

## 12. Quorum Queues: Delivery Limit and At-Least-Once Dead-Lettering

In RabbitMQ, **quorum queues** replicate data via quorum consensus and have different characteristics from classic queues. Regarding requeue:

1. Repeated deliveries/redeliveries can cause a message to hit the **delivery limit**.
2. A message exceeding the limit can be **dead-lettered or discarded** per configuration, even if the consumer previously requested requeue.
3. Quorum queues support an **at-least-once dead-lettering** mechanism per dedicated configuration, improving reliability when moving messages to the destination queue.
4. At-least-once mode carries prerequisites regarding dead-letter strategy, overflow behavior, features/versions, and resources; it is **not enabled by default** simply by choosing quorum queue type.
5. If the DLX target queue is unavailable, holding/moving messages depends on strategy and can affect load limits and resources.

### 12.1. Distinguishing Path Guarantees

| Component | What it guarantees or does not guarantee |
| --- | --- |
| Durable source queue | Preserves queue definition; message durability also depends on queue type, persistence, and broker |
| `requeue=true` | Requests returning message to **source queue**, not infinite retention |
| `requeue=false` + DLX | Requests dead-lettering per config, **does not guarantee** destination succeeded in receiving |
| Quorum delivery limit | Can stop infinite redelivery loops via dead-letter/discard |
| Quorum at-least-once dead-lettering (when properly configured) | Raises transfer reliability; requires resources and operational conditions |
| Consumer ACK | Confirms one delivery was processed; does not confirm publisher or other downstream systems |
| Publisher confirms | Confirms publish under confirm mechanics; does not replace consumer ACK |

Never take defaults from one specific RabbitMQ version and extrapolate to all others. In production, inspect policies on the broker and test directly against your running version.

## 13. Observing Where Messages Go After ACK/NACK

### 13.1. Useful Metrics

| Metric | When requeue=true | When requeue=false |
| --- | --- | --- |
| Source `messages_ready` | May rise as message is placed back | May drop as message leaves source |
| Source `messages_unacknowledged` | Drops as broker handles NACK, then may rise on redelivery | Drops for the rejected delivery |
| Redelivery rate | May rise as message is redelivered | Does not necessarily rise on source queue |
| Dead-letter rate / DLQ Ready | Usually does not rise just from requeue true | May rise if DLX routes to DLQ |
| Consumer count | Unchanged simply from ACK/NACK | Unchanged simply from ACK/NACK |
| `x-death` on DLQ message | Does not necessarily change | May contain reason `rejected` |
| Business success/error | Cannot be inferred from queue state | Application must record separate logs/metrics |

Metrics can change very rapidly; seeing `messages_ready` rise and immediately drop does not mean the broker "lost" the message. Another consumer may have picked up the requeued delivery.

### 13.2. CLI Checks in the Lab

With broker administrative permissions:

```bash
# Inspect source queue and DLQ.
rabbitmqctl list_queues -p / \
  name type durable messages_ready messages_unacknowledged consumers

# Inspect exchanges/bindings serving dead-lettering.
rabbitmqctl list_exchanges -p / name type durable
rabbitmqctl list_bindings -p / \
  source_name destination_name destination_kind routing_key

# View active policies in vhost.
rabbitmqctl list_policies -p /
```

In RabbitMQ Management UI, inspect **Queues and Streams**, **Exchanges**, **Bindings**, **Policies**, and corresponding rates. Depending on version, CLI/metric fields may vary; if a command reports a missing field, check help for the deployed broker.

### 13.3. What Should Logs and Traces Record?

When a consumer rejects a message, emit structured logs:

```text
eventId=evt-1001
queue=billing.orders.q
decision=NACK
requeue=false
errorClass=PermanentSchemaError
consumerInstance=billing-2
deliveryTag=53     # diagnostic within current channel only
redelivered=true
dlxExpected=billing.dead.exchange
```

Avoid logging full payloads containing PII/secrets. Logging the **expected** dead-letter target does not prove the DLQ received it; verify via queue metrics/traces/consumers at the target.

## 14. Diagnostic Procedure When a Message "Disappears"

When a message was NACKed by a consumer and is no longer visible in the source queue, ask in order:

1. Did the consumer send `basicAck`, `basicReject`, or `basicNack`? What were the `multiple` and `requeue` flags?
2. Was the message received with **manual ack** or `autoAck=true`? Was there a wrong-tag/channel ACK/NACK?
3. If `requeue=true`, could another consumer have picked up the message immediately? What do Ready/Unacked and redelivery metrics show?
4. If the source is a quorum queue, could `delivery-limit` have moved the message to DLX or discarded it?
5. If `requeue=false`, **does the queue have an effective DLX**?
6. Does the DLX exist, in the right vhost, with the right exchange type and routing key?
7. Does the DLQ have a matching binding and is it healthy? Is there TTL/max-length or a consumer draining the DLQ?
8. Is a retry queue/TTL moving the message onward?
9. Did a policy change, queue rename, or new deployment cause topology drift?
10. Did a network error/failover trigger automatic redelivery and processing on another instance?

### Common Errors

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| `nack(requeue=true)` yet queue Ready stays 0 | Message immediately handed to another consumer, or moved to Unacked | Check redelivery, Unacked, consumer rates |
| Consumer receives same message repeatedly | Requeue loop, unclassified processing error | Backoff/retry budget, circuit breaker, DLQ |
| `nack(requeue=false)` yet DLQ has no message | No DLX configured, DLX unroutable, target queue error | Check policy, DLX, binding/routing key |
| `x-death` does not increment after each `requeue=true` | Regular requeue is not dead-lettering | Do not use x-death as a general retry counter |
| Consumer set requeue true yet message moved to DLQ | Quorum delivery limit or another flow acted | Check queue type, delivery-limit, x-death reason |
| `PRECONDITION_FAILED: unknown delivery tag` | Wrong-channel ACK/NACK, stale tag, or duplicate | Keep delivery's owning channel, settle once only |
| Auto-ack listener fails yet no requeue seen | Consumer used automatic acknowledgement | Use manual ack/Spring AUTO when needed |
| Spring listener fails and requeues forever | `defaultRequeueRejected=true` or ImmediateRequeue exception | Configure deliberately, bounded retries |
| DLQ holds messages without known root cause | Missing event ID/observability, headers altered on republish | Log reason, event ID, and trace; inspect x-death |
| Fixed binding yet messages still misroute | Stale policy/queue arguments, wrong vhost | Compare actual topology against desired state |
| Requeue true spikes CPU and network | Consumer hot-looping failures; replicas all failing | Lower concurrency, pause, backoff, and fix downstream |
| DLX queue backlog exhausts broker disk | Missing capacity/retention or DLQ processing | Monitoring, quotas, owner, and drain process |

## 15. Scenario Exercises with Answers

**Q1.** Billing receives a message from `billing.orders.q` and calls `basicNack(tag, false, true)`. There is no DLX. Where does the message go?

**Answer:** It is requested to **requeue back into `billing.orders.q` itself**. No DLX is needed for this branch; the message can be redelivered to the same or another consumer when the broker is able.

**Q2.** Billing calls `basicNack(tag, false, false)` and the queue has no DLX. Does a queue named `billing.orders.dlq` appear automatically?

**Answer:** **No.** Without a DLX, a message rejected without requeue may be discarded; RabbitMQ does not auto-create DLQs.

**Q3.** Queue has DLX `billing.dead.exchange` (direct), DLQ is bound with `billing.failed`, yet the dead-letter publish keeps the original routing key `orders.created`. Will the DLQ definitely receive it?

**Answer:** No. Direct exchanges perform exact matching; you need a binding for `orders.created` or configure `dead-letter-routing-key=billing.failed`.

**Q4.** Two consumers A and B consume the same queue. A nacks with requeue true. Is A guaranteed to receive the message back before B?

**Answer:** No. The broker can redeliver to any consumer with available credit/capacity, including B.

**Q5.** A worker processes an invalid payload and calls `nack(requeue=true)`, immediately receives it again, and fails again. Consequence?

**Answer:** A requeue/redelivery loop. Classify permanent errors and route to DLQ or persist error state, never hot-retry infinitely.

**Q6.** Do `basicReject(tag, false)` and `basicNack(tag, false, false)` differ in basic destination?

**Answer:** No, for a **single delivery** both reject without requeue. `basicNack` additionally offers `multiple` to handle multiple deliveries.

**Q7.** A consumer uses `autoAck=true` yet on JSON parse error calls `basicNack` with the received delivery tag. Is this a valid recovery method?

**Answer:** No. Automatic acknowledgement does not keep deliveries Unacked like manual ack; NACKing an invalid tag can trigger a channel error. Use manual ack or an appropriate Spring listener ack mode.

**Q8.** Consumer NACKs `requeue=false`. DLX routes to a retry queue with a 5-second TTL, and the message returns to the source queue. Did NACK itself wait 5 seconds?

**Answer:** No. The delay comes from the designed retry queue/TTL and dead-letter topology; `requeue=false` only instructs not to return directly to the source queue immediately.

**Q9.** A quorum queue has a delivery limit. The consumer repeatedly NACKs with requeue true. Does the message stay in the queue forever?

**Answer:** Not necessarily. Upon hitting the delivery limit, RabbitMQ can dead-letter/discard per quorum queue configuration.

**Q10.** Consumer commits DB successfully yet network drops before ACK. Can the broker redeliver the message?

**Answer:** Yes. Unacked deliveries on connection/channel loss can be requeued; the application must be idempotent.

**Q11.** Worker processes tags 21, 22, 23 in parallel. Tag 23 has a permanent error while 21 and 22 are still running. Should it call `basicNack(23, true, false)`?

**Answer:** No. `multiple=true` can reject 21, 22, and 23 even though the other two tasks are unfinished. Only NACK tag 23 with `multiple=false`.

**Q12.** A message moved from source queue to DLQ with `x-death reason=rejected`. Can you conclude the publisher never received a confirm?

**Answer:** No. Publisher confirm acknowledges the initial publish; `rejected` relates to later delivery processing at the queue.

**Q13.** You see `messages_ready=0` right after NACK requeue true. Is the message definitely discarded?

**Answer:** No. The message may already be Unacked at another consumer because the broker redelivered very quickly.

**Q14.** An app wants to retry downstream errors after 30 seconds, up to three times, then send to DLQ. Should it use only `nack(requeue=true)`?

**Answer:** No. Design bounded delayed retries using a retry queue/scheduler/appropriate policy tracking attempts and a terminal DLQ; `requeue=true` provides neither delay nor retry budgets.

## 16. Safe ACK/NACK Operations Checklist

- **Have you verified** whether you are using AMQP manual ack, Spring AUTO, or broker autoAck?
- **Have you classified errors** into success, duplicate, transient, and permanent before choosing requeue?
- **ACK after commit** and enforce idempotency by event ID/business key?
- **NACK on the right channel/tag**, avoiding `multiple=true` in parallel processing?
- **Is `requeue=true` bounded** without creating requeue loops during extended downstream outages?
- **Does `requeue=false` have a configured DLX** and valid target binding if message loss is unacceptable?
- **Distinguished DLX from DLQ**; avoiding assuming NACK sends straight to an error queue?
- **Verified DLX routing key** and that the target queue actually exists in the right vhost?
- **Implemented real delayed retries** when backoff is needed, never using NACK as a timer?
- **Assigned owners for DLQ, retry, and alerting**, with a policy for handling backlogged failed messages?
- **Set load limits/retention/quorum health** for both source and error queues?
- **Understood quorum delivery limit**, avoiding promising infinite requeues?
- **Monitored Unacked, redelivery, and dead-letter rates**, with apps logging event ID/decision reason?
- **Tested connection loss, failover, poison messages**, and idempotency correctness?
- **Configured appropriate permissions** for runtime consumers and provisioners, securing DLQ payloads?
- **Established a controlled replay procedure**, avoiding bulk replays before fixing the root cause?

## 17. Summary

**`requeue=true` and `requeue=false` are decisions made when a consumer rejects a delivery; they are not two ways of saying "retry now" and "retry later."**

- With **`requeue=true`**, the broker tries to return the message to the **source queue** for redelivery; **there is no automatic delay**, no guarantee of the same consumer, strict ordering, or unlimited attempts.
- With **`requeue=false`**, the broker **does not return the message to the source queue**. The message is sent through the **DLX if appropriately configured**, and only reaches a **DLQ when the DLX actually routes to that queue**; otherwise, it may be discarded.
- **Channel/connection loss before ACK** can trigger automatic broker requeue regardless of whether the consumer explicitly intended `requeue=true`.
- **Quorum delivery limit** can terminate redelivery loops via dead-lettering or discarding.
- Reliable retries require **backoff, bounded attempts, DLQ, observability, and idempotent processing**; moving messages across paths also requires durability policies, publisher confirms/returns if republishing, and resource controls.

When deploying RabbitMQ in production, connect the full chain **publisher → exchange → binding → queue → consumer → ACK/NACK → requeue or DLX**, while clearly separating publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, and cluster operations.

### References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues and Delivery Limit](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide](https://rabbitmq.github.io/rabbitmq-java-client/api/current/)
- [Spring AMQP — Message Listener Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies)
