# Journey of a Message from Sending to Completion in RabbitMQ

## 1. The Big Picture

Suppose an e-commerce system has just created order `ORD-42`. Instead of directly calling the email service and the inventory update service, the order service emits an `OrderCreated` event via RabbitMQ. Interested services receive the event to process independently, without forcing the order creation flow to wait for all downstream tasks to finish.

RabbitMQ is a **message broker**: it receives messages from a **publisher (producer)**, routes them through an **exchange** to one or more **queues**, and delivers them to **consumers**. The basic path of a message is:

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"basic.publish<br/>exchange + routing key"| X{"Exchange"}
    X -->|"matching binding"| Q[("Queue")]
    Q -->|"basic.deliver"| C["Consumer<br/>Email Worker"]
    C -->|"Business processing succeeded"| D["Persist result / commit"]
    D -.->|"basic.ack"| Q
    B["Broker"] -.->|"Publisher confirm"| P
```

**Two distinct milestones of success** must be separated from the start:

- **Publisher confirm** tells the publisher that the broker has taken responsibility for the message under the confirm mechanism. It **does not** mean the consumer has finished processing.
- **Consumer acknowledgement** (`basic.ack`) tells the broker that the consumer has completed one delivery of the message so the broker can remove it from the queue. It **does not** replace committing business data.

A single successful send can result in multiple redeliveries if a consumer or connection fails. Therefore, for systems requiring high reliability, design around **at-least-once delivery** and **idempotent processing** (repeated processing still yields the correct result).

## 2. Components Appearing Along the Path

| Component | Role in the Journey | Key Point to Remember |
|---|---|---|
| Publisher | Builds payload, sets metadata, and sends message to an exchange. | Must handle uncertain publish outcomes, confirm broker receipt, and verify routing. |
| Connection / Channel | TCP connection and AMQP channel for publishing, consuming, and acking. | The delivery tag used for acking belongs to the **receiving channel**; do not use a tag on another channel. |
| Exchange | Decides which queue(s) a message enters based on exchange type, bindings, and routing key. | Publishers normally send to an exchange, not directly to a specific queue. |
| Binding | Rule connecting an exchange to a queue. | Having a binding does not mean every routing key matches. |
| Queue | Stores messages waiting to be delivered or awaiting confirmation. | The `ready` and `unacked` states indicate two different situations. |
| Consumer | Subscribes to receive messages, runs business logic, and responds with `ack`/`nack`/`reject`. | Only ack when the work requiring a guarantee has completed. |
| Dead-letter exchange / queue | Destination for expired messages or messages rejected without requeue, if configured. | Having a DLX is not enough: a proper binding and receiving queue must exist. |

### How Do Exchanges Route?

| Exchange Type | Rule | Example |
|---|---|---|
| `direct` | Routing key must match binding key exactly. | `orders.created` → queue processing new orders. |
| `topic` | Pattern matching: `*` is one word, `#` is zero or more words, separated by `.`. | `orders.*` matches `orders.created`; `orders.#` matches `orders.eu.created`. |
| `fanout` | Sends to every bound queue, ignoring routing key. | Broadcast configuration change notices to multiple services. |
| `headers` | Routes according to headers defined in the binding. | Select consumer by message attributes instead of routing key. |
| Default exchange (`""`) | Special direct exchange with implicit bindings by **queue name**. | Sending `routingKey="orders.created.q"` delivers into that queue if it exists. |

If an exchange routes the same message to two queues, **each queue has its own logical copy** to process. If two consumers read from **one queue**, they normally share deliveries among themselves (competing consumers); a single message is not simultaneously broadcast to both just because two consumers exist.

## 3. Stepping Through the `OrderCreated` Event

Suppose we configure the following:

```text
Exchange:    orders.events       (direct, durable)
Routing key: orders.created
Binding:     orders.events --[orders.created]--> orders.created.q
Queue:       orders.created.q    (durable)
Consumer:    Email Worker
```

Illustrative JSON payload:

```json
{
  "eventId": "evt-1001",
  "type": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "orderId": "ORD-42",
  "customerId": "CUS-8"
}
```

`eventId` is a stable business identifier to recognize the event on redelivery; `schemaVersion` helps consumers evolve schemas cleanly. `messageId`, `contentType`, and `deliveryMode` can also be placed in **AMQP properties**. RabbitMQ does not automatically deduplicate based on `eventId` or `messageId`: the application must implement it if needed.

### Step 1 — Publisher Creates and Sends the Message

The publisher prepares the data and calls `basic.publish`, specifying `exchange`, `routingKey`, payload, properties, and the `mandatory` flag if detecting unroutable cases is desired. For example:

```text
basic.publish(
  exchange   = "orders.events",
  routingKey = "orders.created",
  mandatory  = true,
  properties = { contentType: "application/json", deliveryMode: 2,
                 messageId: "evt-1001" },
  body       = JSON bytes
)
```

`deliveryMode: 2` requests storing the message as **persistent**. To be recoverable across a broker restart, combine the appropriate message mode with a **durable queue** and publisher confirms; setting just one of these properties does not form an end-to-end guarantee. With quorum queues, replication and confirmation rely on writing across the quorum; even that does not mean the consumer has completed business processing.

A publish call sent over a channel can return on the application side before the broker finishes handling it. Therefore, logging `sent` immediately after calling publish **is not** proof the broker received it successfully.

### Step 2 — Broker Looks Up Exchange and Applies Bindings

The broker locates `orders.events`, receives `orders.created`, checks bindings, and places the message into `orders.created.q`.

If the publisher uses a non-existent exchange, the broker closes the channel with a protocol error; there is no automatic exchange creation merely from publishing. If the exchange exists but no queue matches:

- With `mandatory=true`, the broker sends `basic.return` back to the publisher when the message is not routed to any queue (after also checking any configured alternate route).
- With `mandatory=false`, an unrouted message may be dropped according to exchange mechanics, even though the publisher still receives a publisher confirm `ack`.
- An **alternate exchange** can be configured to attempt forwarding unrouted messages to another exchange.

In particular, **a publisher confirm `ack` does not prove the message reached the intended business queue**. For applications that need to detect a wrong routing key, handle both publisher confirms and `basic.return` (`mandatory=true`).

### Step 3 — Queue Receives and Retains the Message

Once routed into a queue, the broker holds the message until it is delivered to a consumer and acknowledged, expires, is evicted by a queue policy, or enters another handling branch. In the RabbitMQ management console, two very useful counters are:

| State | Meaning When Observed |
|---|---|
| `messages_ready` | Messages sitting in the queue, ready for delivery to consumers. Rises when no consumers exist or consumers cannot keep up. |
| `messages_unacknowledged` | Messages delivered to consumers in manual ack mode for which the broker has not yet received confirmation. Rises when processing is slow, prefetch is large, or consumers are stuck. |

A delivered but unacked message is no longer counted in `ready`, **but is not yet considered finished by the broker**. If a consumer's channel/connection closes before acking, RabbitMQ normally puts unacked deliveries back for redelivery.

### Step 4 — Broker Confirms to the Publisher

When the publisher enables **publisher confirms**, the broker returns `basic.ack` or `basic.nack` on the **publish channel** by publish sequence number. The broker can confirm multiple publishes at once using the `multiple` flag.

In a simple flow, the publisher waits for the confirm and updates send status. In high-throughput systems, confirms should be handled asynchronously, properly mapping publish sequence numbers to pending events. When a publish is routed to multiple queues, the confirm reflects the broker taking responsibility across the involved queues, depending on queue type and persistence settings.

If the connection drops or times out before a confirm arrives, the outcome may be **indeterminate**: the broker may have received the message while the confirm was lost. Retrying avoids silent drops, though it can create **duplicates**. Reuse the same `eventId` and design idempotent consumers.

### Step 5 — Consumer Subscribes and Broker Delivers

The consumer uses `basic.consume` to subscribe to the queue. In business-processing environments, common settings are:

- `autoAck=false`: consumer explicitly confirms after processing.
- `basic.qos(prefetchCount=N)`: caps how many unacked deliveries the broker may push to the consumer (how RabbitMQ scopes prefetch per consumer depends on the `global` flag).
- Moderate consumer/concurrency count: helps share load, but must match downstream database or API capacity.

For example, with `prefetch=10`, a consumer will normally not be given more than 10 unacked messages at a time; the broker can push more as earlier ones are acked. Prefetch does not limit the total number of messages sitting in the queue, nor does it automatically turn a consumer into a parallel processor.

### Step 6 — Consumer Executes Business Logic

The consumer receives `basic.deliver`, decodes JSON, validates the schema, extracts `eventId`, and performs the task: for instance, creating an `email_delivery` record or sending a notification. For operations that mutate data, a safe pattern is typically:

1. Begin a transaction in the application database.
2. Record `eventId` with a **unique constraint** (inbox/idempotency key), checking whether the event was already processed.
3. Apply the required business changes; commit the transaction.
4. **After committing**, send `basic.ack` to RabbitMQ.

If `eventId` was already processed, the consumer can skip business side effects and ack the redelivery. For external side effects (such as sending emails), design corresponding idempotency at the execution target or persist job state durably; a local database transaction alone does not automatically make external APIs idempotent.

### Step 7 — Consumer Responds with Ack, Nack, or Reject

| Signal | Meaning | Typical Consequence |
|---|---|---|
| `basic.ack(deliveryTag, false)` | Finished processing one delivery. | Broker drops tracking responsibility for that delivery from the queue. |
| `basic.nack(deliveryTag, false, true)` | Processing incomplete; request requeuing. | May be redelivered immediately, creating a loop if the error persists. |
| `basic.nack(deliveryTag, false, false)` | Cannot process this delivery; do not requeue. | Dead-lettered if an appropriate DLX is configured; otherwise, the message may be dropped. |
| `basic.reject(deliveryTag, false)` | Reject one delivery without requeuing. | Similar to the no-requeue reject branch; `basic.reject` does not support `multiple`. |

`deliveryTag` identifies **a delivery on a channel**, not `eventId` or `messageId`. With `multiple=true`, `basic.ack`/`basic.nack` can affect all earlier unconfirmed deliveries on the same channel; use it only when the application carefully tracks those deliveries.

**Successful end of the journey:** business work has committed, the consumer sends `basic.ack`, the broker receives the ack, and the message is no longer pending on that queue. If the publisher routed the event into multiple queues, each queue has its own processing progress and acknowledgement lifecycle.

## 4. Timeline Diagram: Two Independent Confirmation Paths

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant B as RabbitMQ Broker
    participant Q as orders.created.q
    participant C as Consumer
    participant DB as Business DB
    P->>B: basic.publish(exchange, routingKey, payload)
    B->>Q: Apply binding, enqueue into queue
    B-->>P: Publisher confirm (basic.ack)
    Q-->>C: basic.deliver (autoAck=false)
    C->>DB: Write result / check eventId
    DB-->>C: Transaction commit
    C-->>B: Consumer basic.ack(deliveryTag)
    B->>Q: Complete delivery and remove from queue
```

The ordering of `confirm` and delivery to the consumer **can interleave** in practice; the sequence diagram merely illustrates two distinct channels of responsibility. The consumer may receive and process very quickly before the publisher observes the confirm. Confirm does not wait for the business transaction, and consumer ack does not report back to the publisher unless the application builds its own result mechanism.

## 5. Java RabbitMQ Client Example: Sending and Receiving an Event

The illustrative example uses Java and the `com.rabbitmq:amqp-client` library (RabbitMQ Java Client). Assume RabbitMQ is running on `localhost:5672` and the user has permissions to declare exchanges/queues/bindings and publish/consume. Two separate programs run independently. In real systems, topology should be managed consistently via deployment configuration or infrastructure governance.

### 5.1. Publisher: Routing, Checking Returns, and Waiting for Confirms

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public class PublishOrder {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare("orders.events", BuiltinExchangeType.DIRECT, true);
            channel.exchangeDeclare("orders.dlx", BuiltinExchangeType.DIRECT, true);

            channel.queueDeclare("orders.created.dlq", true, false, false, null);
            channel.queueBind("orders.created.dlq", "orders.dlx", "orders.created.dead");

            Map<String, Object> queueArgs = Map.of(
                "x-dead-letter-exchange", "orders.dlx",
                "x-dead-letter-routing-key", "orders.created.dead"
            );
            channel.queueDeclare("orders.created.q", true, false, false, queueArgs);
            channel.queueBind("orders.created.q", "orders.events", "orders.created");

            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(message -> {
                returned.set(true);
                System.err.println("Unroutable: " + message.getReplyText());
            });

            String payload = """
                {"eventId":"evt-1001","type":"OrderCreated",
                 "schemaVersion":1,"orderId":"ORD-42"}
                """;
            AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
                .messageId("evt-1001")
                .contentType("application/json")
                .deliveryMode(2) // persistent
                .build();

            channel.basicPublish(
                "orders.events", "orders.created", true,
                properties, payload.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5000);
            if (returned.get()) {
                throw new IllegalStateException("Message has no receiving queue");
            }
            System.out.println("Broker confirmed publish evt-1001");
        }
    }
}
```

In this example, `mandatory=true` and `addReturnListener` handle unroutable messages; `waitForConfirmsOrDie` only waits for broker confirmation. The code uses RabbitMQ Java Client 5.x callback APIs and a Java version supporting text blocks; manage project versions accordingly. This snippet publishes one message sequentially to make each step easy to follow, not as a throughput-optimized pattern.

Queue `orders.created.q` has a dead-letter exchange pointing to `orders.dlx`; when `nack(requeue=false)` is called, the message can enter `orders.created.dlq`. In production environments, RabbitMQ **policies** are often more flexible than hard-coding `x-dead-letter-*` at queue declaration time. If a queue already exists with different arguments, redeclaring it with non-matching `queueDeclare` arguments will be rejected by RabbitMQ; identical topology definitions must be used.

### 5.2. Consumer: Manual Ack After Processing

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class ConsumeOrder {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();

        try {
            channel.basicQos(10); // max 10 unacked deliveries per consumer
            channel.basicConsume("orders.created.q", false, (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                try {
                    String json = new String(delivery.getBody(), StandardCharsets.UTF_8);
                    // DEMO: replace with eventId check, transaction, and idempotent processing.
                    System.out.println("Received: " + json);
                    channel.basicAck(deliveryTag, false);
                } catch (Exception error) {
                    System.err.println("Unable to process: " + error.getMessage());
                    channel.basicNack(deliveryTag, false, false); // to configured DLQ
                }
            }, consumerTag -> { });

            new CountDownLatch(1).await(); // keep demo program consuming
        } finally {
            channel.close();
            connection.close();
        }
    }
}
```

The consumer example simply prints the message to illustrate **where to call ack**. Printing to the console is not a durable business transaction. When replacing it with real processing, call `basicAck` only after the transaction or guaranteed task completes; failures must be classified into transient errors, data errors, or unrecoverable errors. `basicNack(..., requeue=false)` in the example uses the DLX declared in the topology and is not suitable for every transient error. Avoid arbitrarily sharing one `Channel` across parallel processing threads; acking must match the corresponding channel and delivery tag.

In Spring AMQP, the same ideas appear via `RabbitTemplate.convertAndSend(...)`, publisher confirm/return callbacks, `@RabbitListener`, and `AcknowledgeMode.MANUAL` when manual acking is needed. The mental model of exchange → queue → consumer and two confirmation types remains the same, even though the framework hides many low-level AMQP calls.

## 6. Where Failures Occur and What Happens to the Message

| When the Failure Happens | What Can Happen | How the Application Should Handle It |
|---|---|---|
| Before the publisher sends | Message never reaches the broker. | Persist events to be emitted durably if business rules require, e.g., transactional outbox. |
| Network drops after `basic.publish`, before publisher confirm | Unknown whether the broker received it. | Reconnect, resend with the same `eventId`, and let the consumer deduplicate. |
| Routing key matches no binding | Message does not enter the expected queue. | `mandatory=true`, monitor `basic.return`, verify exchange/binding/routing key. |
| Broker restarts | Messages not durably persisted may be lost. | Durable topology, persistent messages, publisher confirms; consider quorum queues for HA requirements. |
| Consumer crashes before acking | `unacked` deliveries are normally requeued once the channel/connection closes. | Accept redelivery; idempotency based on `eventId`. |
| Consumer commits DB, crashes before acking | Redelivered even though business work already ran. | Unique event ID / inbox so subsequent runs do not create duplicate side effects. |
| Consumer acks before committing, then crashes | Broker considers it done while business state may not be saved. | Always commit before acking; do not use auto-ack for work requiring reliable processing. |
| Unprocessable invalid content | Continuous nack with requeue can create a hot loop. | Classify errors, bound retries, and route to a DLQ for investigation. |
| Consumer processes slowly | `messages_ready` or `messages_unacknowledged` grows, latency rises. | Monitor throughput/latency, tune prefetch, concurrency, and downstream capacity. |

### Three Often-Overlooked Loss/Duplication Windows

**(1) Database created the order, publisher failed to emit the event.** If you simply call publish after committing data and the process dies right then, the order exists while the email service knows nothing. The **transactional outbox** pattern writes the order and the pending event record within *the same DB transaction*; a separate process sends outbox records to RabbitMQ, marks them sent after receiving confirms, and retries when needed. Outbox can still publish duplicates, because lost confirms are a real-world scenario.

**(2) Broker received it, publisher missed the confirm.** The publisher cannot safely conclude that publishing failed simply because of a timeout. Retrying is reasonable to prevent event loss, but consumers must handle duplicates. Publisher confirm protects the **publisher → broker** leg; it does not provide end-to-end exactly-once for the entire system.

**(3) Consumer committed business state, ack was lost.** RabbitMQ may redeliver because it never received the ack. `eventId` stored in an inbox with a unique constraint lets the consumer detect that the event was already applied, and ack without repeating side effects. If the task sends notifications, additionally handle the possibility of having sent successfully without recording the sent status.

## 7. Retries, Dead Letters, and Delivery Limits

`basic.nack(requeue=true)` only tells the broker that the consumer wants the message put back on the queue. It **is not a delayed or bounded retry mechanism**; if the consumer keeps failing, the message can be pulled and fail repeatedly, burning CPU and clogging the system.

A common design:

```mermaid
flowchart LR
    Main[("orders.created.q")] --> Consumer["Consumer"]
    Consumer -->|"Success: ack"| Done["Processed"]
    Consumer -->|"Transient error:<br/>bounded retry"| Retry[("Retry queue<br/>TTL / delay")]
    Retry -->|"Wait expired,<br/>DLX back to main queue"| Main
    Consumer -->|"Data error / retries exhausted:<br/>nack without requeue"| DLX{"Dead-letter exchange"}
    DLX --> DLQ[("Dead-letter queue")]
```

You can use retry queues with TTL + DLX, delay mechanisms suited to your infrastructure, or an application-level retry coordinator. Track attempt counts and design against infinite loops; do not assume every RabbitMQ installation has the delayed-message plugin available. With **quorum queues**, `delivery-limit` can cap redeliveries and dead-letter once exceeded, depending on policy/version/configuration. Events can also be dead-lettered due to TTL expiration or exceeding queue length limits, aside from consumer reject/nack without requeue.

**A DLQ does not fix messages by itself.** Operations teams must inspect root causes, avoid exposing sensitive data in payloads/logs, and have procedures to review, repair data, or replay safely. Replays must retain stable identifiers if it still represents the same business event.

## 8. Processing Order, Load, and Recoverability

RabbitMQ provides queue ordering in many typical scenarios, yet **business completion order** can change with multiple consumers, large prefetch, retries, or redeliveries. For instance, `evt-2` may be finished by consumer B before `evt-1`, which is waiting on a slow API at consumer A. If business rules require strict ordering per `orderId`, design serialization/partitioning mechanisms, check event versions, or enforce conditional updates at the DB; do not infer commit order from publish order alone.

Several operational decisions affect the journey:

- **Small prefetch** reduces `unacked` messages but may lower throughput; overly large prefetch makes consumers hold too much work and increases recovery time if one dies.
- **Multiple consumers** share load on a queue, yet also increase resource contention; adding infinite workers cannot fix a bottlenecked downstream database or API.
- **Backpressure and publisher throttling** require attention when queues grow rapidly; limit publish rates, use appropriate queue length/TTL limits, and monitor broker memory and disk alarms.
- **Classic queues and quorum queues** differ in storage, replication, performance, and recovery characteristics. Quorum queues suit many high-availability scenarios, but node count, capacity, replication policy, and workload profile must be weighed.
- **Connections and channels** should be reused properly instead of opening a TCP connection per message; handle reconnects, topology recovery, and indeterminate publish outcomes.

Message reliability is a chain of consecutive decisions: durability at the publisher, exchange/queue configuration, broker confirmations, consumer availability, business transactions, and acks. No single configuration flag guarantees every step succeeds exactly once.

## 9. Observing the Journey in Production

Open the RabbitMQ Management UI (if enabled) to inspect exchanges, bindings, queues, consumers, and publish/deliver/ack/return rates. On an administrative host with the proper tools and permissions, you can quickly check:

```bash
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
```

| Symptom | Initial Interpretation |
|---|---|
| `messages_ready` grows steadily | Ingress exceeds receiving/processing capacity or no suitable consumer is connected. |
| `messages_unacknowledged` stays high | Consumers hold many deliveries, run slowly, stall, or prefetch/concurrency is misconfigured. |
| Rising `redeliver` | Possibly consumer restarts, dropped connections, nack requeues, or retries. Check logs by `eventId`. |
| `basic.return` occurs | Publisher is sending unroutable messages; inspect exchange, bindings, and routing keys. |
| DLQ grows | Messages are being rejected, expiring, or hitting policy limits; verify specific root causes. |
| Delayed publisher confirms | Broker/queue/disk/network may be under load; correlate metrics and queue type. |

Emit structured logs with `eventId`, `messageId`, `routingKey`, `queue`, `consumer`, publish timestamp, receipt timestamp, attempt count, and final outcome. Log only enough data for tracing; avoid logging verbatim payloads containing customer PII or secrets. Never use the default `guest` account for remote connections; use least-privilege accounts, dedicated vhosts where sensible, and TLS for connections needing protection.

## 10. Important Misconceptions to Avoid

| Common Misconception | Correct Understanding |
|---|---|
| "Calling `basic.publish` without error means the consumer received it." | Publish call, publisher confirm, consumer delivery, and business commit are distinct milestones. |
| "Publisher confirm `ack` proves the routing key is right." | The broker can still confirm an unrouted publish; combine `mandatory` and `basic.return` to detect it. |
| "A durable queue means all messages are safe." | You must design publisher confirms, persistence/queue type, and recovery per requirements; always account for failures and system limits. |
| "Once a consumer receives a message, RabbitMQ deletes it immediately." | With manual ack, the broker waits for ack; if the consumer drops before acking, it may redeliver. |
| "Ack early for speed, then process later." | If the consumer crashes, the message may be lost while business logic never completed. |
| "Message redelivery is a RabbitMQ bug." | Redeliveries and duplicates can validly occur under an at-least-once guarantee strategy. |
| "Nack requeue automatically waits a few seconds." | Requeue can happen immediately; a retry mechanism with explicit delay and limits is required. |
| "Multiple consumers guarantee processing in exact send order." | Concurrency and retries can alter **completion** order; business ordering must be designed in the application. |

**The journey is considered complete on a queue** when the message has arrived in the right queue, the consumer has processed it or safely recorded business state, the consumer sends a valid acknowledgement, and the broker receives that acknowledgement. To achieve a reliable journey in practice, combine publisher confirms, unroutable detection, appropriate queues, manual ack, idempotency, retries/DLQ, and end-to-end observability.
