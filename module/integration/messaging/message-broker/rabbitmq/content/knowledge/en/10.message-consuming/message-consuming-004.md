# Delivery Metadata: Exchange, Routing Key, Delivery Tag, Redelivered

When a consumer receives a message from RabbitMQ, it receives more than just the **payload**. The broker also provides a **delivery envelope** — metadata describing the context of the *current message delivery*. Four critical fields in AMQP 0-9-1 are **`exchange`**, **`routing key`**, **`delivery tag`**, and **`redelivered`**. Misunderstanding them causes applications to acknowledge the wrong message, process business operations twice, or misdiagnose events routed through retry/dead-letter paths.

This lesson belongs to the **Message Consuming** chapter of module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Its goal is to read delivery metadata accurately and use it when consuming via the **RabbitMQ Java Client** or **Spring AMQP**, safely combining consumer acknowledgements, publisher confirms, retry/DLQ, quorum queues, load control, and broker operations. The lesson's scope is the **AMQP 0-9-1** protocol, which should not be conflated with AMQP 1.0 or RabbitMQ Streams.

## 1. From Publisher to a Specific Delivery

Consider `Order Service` sending an `order.created` event to a topic exchange, and `Notification Service` receiving it via its own queue.

~~~mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"exchange=orders.events<br/>routingKey=order.created"| E{"orders.events<br/>Topic exchange"}
    E -->|"binding: order.*"| Q[("orders.notification.q")]
    Q -->|"basic.deliver + envelope<br/>properties + body"| C["Notification Consumer"]
    C -.->|"basic.ack(deliveryTag)"| B["RabbitMQ broker"]
~~~

Receiving a message involves **three distinct parts**:

| Part | Where does it come from? | What does it contain? |
| --- | --- | --- |
| **Delivery envelope** | Sent by the broker in the delivery context | `exchange`, `routingKey`, `deliveryTag`, `redeliver` |
| **Message properties / application headers** | Properties set by the publisher; broker may add or adjust certain metadata on dead-lettering | `messageId`, `correlationId`, `contentType`, `deliveryMode`, `headers`, etc. |
| **Body** | Sent by the publisher, or converted by the application | Business data, e.g., JSON `{"orderId":"ORD-1001"}` |

**The delivery envelope is not part of the JSON body** and is not the entirety of `BasicProperties`. It describes the broker's **current** delivery of the message, whereas the payload/properties generally serve the event contract.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish("orders.events", "order.created", props, body)
    B->>Q: Exchange routes via binding
    B->>C: basic.deliver(envelope) + props + body
    Note over C: exchange=orders.events<br/>routingKey=order.created<br/>deliveryTag=1<br/>redelivered=false
    C->>B: basic.ack(deliveryTag=1)
~~~

The diagram uses hypothetical values for a delivery on a fresh channel. **`deliveryTag=1` is just an example**, not a global event ID. Publisher confirm, if enabled, is a **separate** confirmation flow from consumer `basic.ack`.

## 2. The Four Fields of the Delivery Envelope

| Field | Java API type | Practical meaning | Pitfall to avoid |
| --- | --- | --- | --- |
| `exchange` | `String` | Exchange name associated with routing the message to the queue | Do not treat it as the queue name or publisher name |
| `routingKey` | `String` | Routing key from the publish/routing path that led to this delivery | Do not assume it always equals the queue name or `eventType` |
| `deliveryTag` | `long` | Identifier for the **delivery on the consuming channel**, used for `ack/nack/reject` | Do not use as `messageId` or idempotency key |
| `redeliver` / `redelivered` | `boolean` | Broker flag indicating the delivery may have been delivered before and is being redelivered | Do not interpret as a retry count or proof that business logic ran |

In the **RabbitMQ Java Client**, `com.rabbitmq.client.Envelope` provides:

~~~java
Envelope envelope = delivery.getEnvelope();
String exchange = envelope.getExchange();
String routingKey = envelope.getRoutingKey();
long deliveryTag = envelope.getDeliveryTag();
boolean redelivered = envelope.isRedeliver();
~~~

In **Spring AMQP**, corresponding values are typically mapped onto the received message's `MessageProperties`, such as `getReceivedExchange()`, `getReceivedRoutingKey()`, `getDeliveryTag()`, and `isRedelivered()`.

### Why Does Java's `isRedeliver()` Differ in Name from `redelivered`?

In delivery envelope discussions, the protocol flag is commonly called **`redelivered`**. The RabbitMQ Java Client exposes it via **`isRedeliver()`**. Spring AMQP uses `isRedelivered()` on `MessageProperties`. This naming difference does not change the semantics of the flag.

## 3. `exchange`: Which Exchange Did the Message Come From?

Publishers send messages to an **exchange**, not directly to consumers. Exchanges route messages to queues via bindings. When reading the delivery envelope, `exchange` is the exchange name reported by the broker for that delivery.

Example:

~~~text
Publisher:
  exchange   = "orders.events"
  routingKey = "order.created"

Binding:
  orders.events --[order.*]--> orders.notification.q

Consumer receives:
  exchange   = "orders.events"
  routingKey = "order.created"
~~~

This is useful when a queue is bound to multiple exchanges:

~~~mermaid
flowchart LR
    E1{"orders.events"} -->|"order.created"| Q[("audit.q")]
    E2{"billing.events"} -->|"invoice.paid"| Q
    Q --> C["Audit Consumer"]
~~~

The audit consumer can log `exchange` to know which routing path produced a delivery. However, **an exchange name alone is not enough to identify the business producer**, as multiple publishers can send to the same exchange.

### Default Exchange: Empty String Is Valid

RabbitMQ has a **default exchange** named with the empty string `""`. When a publisher sends:

~~~java
channel.basicPublish(
    "",
    "orders.notification.q",
    properties,
    bodyBytes
);
~~~

the broker uses the default exchange's implicit binding to the queue named `orders.notification.q`. When a consumer receives a delivery via this path, `exchange` can be an **empty string**. That is **not** evidence of corrupted metadata. Never write `if (exchange.isBlank()) throw...` if your application might use the default exchange.

### Crossing a DLX, Retry Exchange, or Republish

If a message is dead-lettered and routed through a **dead-letter exchange (DLX)** to another queue, or the application manually **republishes** a new copy, the delivery metadata at the downstream queue reflects **that respective routing hop**. Therefore, **a single `exchange` field should not be treated as the full history of every exchange a message ever traversed**.

To trace the processing chain, consider:

- Setting `eventId`/business ID and `traceparent` per the application contract.
- Preserving origin metadata like `sourceService`, `originalExchange`, and `originalRoutingKey` when truly needed, keeping in mind these are **custom headers** not automatically guaranteed by the broker on every hop.
- When using broker-performed dead-lettering, checking `x-death` and dead-letter metadata per version/mechanism; do not assume `x-death` appears for every kind of application-level retry.

## 4. `routingKey`: Routing Key Is Not the Queue Name

When a publisher sends a message, it provides a **routing key**. The exchange interprets this key depending on its type:

| Exchange | How does the routing key apply? |
| --- | --- |
| **Direct** | Exact match with binding key |
| **Topic** | Matches binding patterns such as `order.*`, `order.#` |
| **Fanout** | Does not use routing key to select queues |
| **Headers** | Primarily uses application headers and binding arguments; routing key does not determine queue |
| **Default exchange** | Routing key usually equals the **target queue name** |

Topic exchange example:

~~~text
Exchange orders.events (topic)
  binding order.* --> notification.q

Publisher routingKey = order.created
Consumer routingKey  = order.created
Queue name           = notification.q
~~~

**Do not infer `routingKey == queueName`**, except in the corresponding default-exchange pattern. One message can be routed to **multiple queues** while keeping the same routing key. Conversely, one queue can receive many different routing keys.

### Routing Key Does Not Necessarily Match `eventType`

An application may adopt the convention `routingKey="order.created"` with JSON containing `eventType="order.created"`. However, that is an **application convention**, not an automatic RabbitMQ constraint.

~~~json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "orderId": "ORD-1001"
}
~~~

Consumers should validate the schema or `eventType` if a queue carries multiple event types. Guessing body structure solely from the routing key can break when topology changes, messages are republished, or events go through retry paths.

## 5. `deliveryTag`: A Number Valid Only Within the Consuming Channel

A **delivery tag** is a non-negative integer assigned by RabbitMQ per **receiving channel** to identify the delivery the consumer wants to ack or nack. Under normal operation, tags increment on the same channel; however, they are **not global IDs**, do not survive channel lifecycles, and can repeat on other channels.

~~~mermaid
flowchart TB
    Q[("orders.notification.q")]
    Q -->|"deliveryTag=1"| C1["Consumer A / Channel A"]
    Q -->|"deliveryTag=1"| C2["Consumer B / Channel B"]
    C1 -->|"basicAck(1,false) on Channel A"| B["Broker"]
    C2 -->|"basicAck(1,false) on Channel B"| B
~~~

**The same number `1` can appear on two different channels and refer to two completely different deliveries.** Therefore:

- `basicAck(tag, false)` must be called on the **exact channel that received the delivery**.
- `deliveryTag` does not replace `messageId`, `eventId`, or database business keys.
- When opening a new channel after reconnecting, tags on the new channel have **no ID relationship** to tags used earlier.
- Never store a tag to "ack after the application restarts". The old delivery belonged to a closed channel; the broker can redeliver the message with a new tag.

### How Do `basicAck`, `basicNack`, and `basicReject` Use the Tag?

~~~java
long tag = envelope.getDeliveryTag();

// Acknowledge a single delivery.
channel.basicAck(tag, false);

// Reject a single delivery, asking broker to return it to the queue if applicable.
channel.basicNack(tag, false, true);

// Reject a single delivery without returning it to the current queue;
// can dead-letter if the queue has an appropriate DLX configured.
channel.basicNack(tag, false, false);

// Reject a single delivery (no multiple parameter).
channel.basicReject(tag, false);
~~~

These are **mutually exclusive alternatives**—**never call them sequentially on the same delivery**. Once `basicAck` is called, do not call `basicNack` or `basicReject` a second time for that tag.

| API | Notable parameter | Outcome to understand |
| --- | --- | --- |
| `basicAck(tag, false)` | `multiple=false` | Acks only the delivery with that tag |
| `basicAck(tag, true)` | `multiple=true` | Acks all unacked deliveries with tags **up to and including** the given tag on the **same channel** |
| `basicNack(tag, false, true)` | `requeue=true` | Requests requeueing one delivery |
| `basicNack(tag, false, false)` | `requeue=false` | Do not requeue; may send to DLX if configured |
| `basicReject(tag, false)` | Single delivery only | Reject without requeue; does not support `multiple` |

### Wrong Channel or Duplicate Ack Can Close the Channel

If a consumer acks a tag that is **no longer valid**, double-acks, or uses channel A's tag on channel B, the broker can return a protocol error such as `PRECONDITION_FAILED - unknown delivery tag` and **close** the affected channel. When a channel is lost, unacked deliveries on that channel can be requeued and redelivered by the broker.

Be especially cautious with `multiple=true` when one channel processes multiple tasks concurrently: acking up to the highest tag can **acknowledge deliveries that have not actually finished processing** if ordering is not managed. The simple, safe pattern for labs is `basicAck(tag, false)` after each successful processing step.

## 6. `redelivered`: Flag Hinting at a Prior Delivery

**`redelivered`** (RabbitMQ Java Client: `isRedeliver()`) is a **boolean in the delivery envelope**, set by the broker. When `true`, it indicates the message is being delivered **again**, for instance after:

- A consumer received the message, then its **connection/channel closed before ack**.
- A consumer explicitly called `basicNack(tag, false, true)` or `basicReject(tag, true)` to requeue.
- The broker had to redeliver an unacknowledged delivery following a failure or recovery.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant A as Consumer A
    participant C as Consumer B
    B->>A: Delivery E1, tag=7, redelivered=false
    A->>A: May have processed business logic
    Note over A,B: Connection A closes before ack
    B->>C: Delivery E1, tag=2, redelivered=true
    C->>C: Check idempotency via eventId
    C->>B: basicAck(tag=2)
~~~

**`redelivered=true` does not prove business logic succeeded previously.** Consumer A might not have started processing, might have stopped halfway, or might have committed to the database without getting the ack out in time.

Conversely, **`redelivered=false` does not mean this is a unique business event**: a publisher may have published the same `eventId` twice (e.g., retrying after a confirm timeout), and each new message copy can be delivered for the first time with `redelivered=false`.

| Situation | Typical `redelivered` | Correct conclusion |
| --- | --- | --- |
| Message just arrived in queue and delivered first time | `false` | Broker does not mark this as a redelivery |
| Message delivered, unacked, channel closed, then redelivered | `true` | Prior delivery occurred; business outcome unknown |
| Consumer nacks `requeue=true`, broker redelivers | `true` | Redelivery occurred, but does not tell how many times |
| Publisher publishes **two new messages** with same `eventId` | Can be `false` on **both** | Business duplicate is not represented by the flag |
| App republishes to retry exchange then to new queue | Can be `false` on first delivery of **new message** | This may be a new attempt, not necessarily redelivery of the same delivery |
| Message goes through broker dead-lettering to another queue | Must inspect actual delivery path | Do not use a single flag to infer full retry/DLX history |

### `redelivered` Is Not a Retry Counter

The flag holds only **true/false**, not an `attemptCount` integer. Never write:

~~~java
if (envelope.isRedeliver()) {
    // Wrong: cannot deduce the message was already retried 3 times!
    sendToPermanentFailureQueue();
}
~~~

If the system needs bounded retries, design explicit **retry state** in the application or use supported dead-letter metadata/queue features, such as `x-death` in a DLX flow or quorum queue delivery limits per configuration/version. Do not mistake `x-death` for a universal counter across **every** style of application republish.

## 7. Comparing Delivery Envelope with `messageId`, `correlationId`, and `x-death`

| Field | Belongs to | Typically supplied by | Purpose |
| --- | --- | --- | --- |
| `exchange` | Delivery envelope | Broker | Routing context of delivery |
| `routingKey` | Delivery envelope | Broker forwarded from publish/routing context | Routing key used |
| `deliveryTag` | Delivery envelope | Broker per consuming channel | Ack/nack delivery |
| `redelivered` | Delivery envelope | Broker | Redelivery indicator |
| `messageId` | AMQP BasicProperties | Publisher/application | Message identifier per contract |
| `correlationId` | AMQP BasicProperties | Publisher/application | Request/reply pairing or correlating messages |
| `eventId` | Application header or body | Application | Identifying the same event across attempts |
| `traceparent` | Application header | SDK/instrumentation/application | Linking distributed traces |
| `x-death` | Application headers updated by broker during certain dead-letterings | RabbitMQ dead-letter mechanism | Information about dead-letter events |
| `consumerTag` | Callback / consumer metadata | Broker/client consumer registration | Identifying consumer subscription |

If logs show `deliveryTag=12` for two events, you cannot conclude they are duplicates. If logs show `eventId=E-1001` for two deliveries, the consumer has a basis to apply idempotency per business contract—even if both deliveries have `redelivered=false`.

**Separate the concepts of "message identity" and "delivery identity".** `messageId`/`eventId` can remain stable across retries; `deliveryTag` is generated per consuming channel for each delivery.

## 8. Scenario: Two Queues, Two Consumers, Same Event

An event can be routed by an exchange into multiple queues:

~~~mermaid
flowchart LR
    P["Publisher<br/>eventId=E-1001"] --> E{"orders.events"}
    E -->|"order.created"| Q1[("notification.q")]
    E -->|"order.*"| Q2[("analytics.q")]
    Q1 --> C1["Consumer A<br/>channel A: tag=1"]
    Q2 --> C2["Consumer B<br/>channel B: tag=1"]
~~~

Both consumers see the **same `eventId`**, yet **`deliveryTag` must not be used to correlate them**, even if both happen to be `1`. Each queue maintains its own backlog and acknowledgement state. Consumer A acking successfully does not mean Consumer B has processed its copy.

### Multiple Consumers on One Queue

If `notification.q` has three consumer instances, the broker normally distributes deliveries across instances (competing consumers). A message is not automatically sent to all three instances. If instance A disconnects before acking, the broker can redeliver to instance B with a **deliveryTag belonging to B's channel**.

This matters when scaling concurrency and `prefetch`: use `eventId` to prevent duplicate processing, `deliveryTag` to ack the right delivery, and queue metrics to track progress.

## 9. Java Client: Reading the Full Delivery Envelope and Acking on the Right Channel

The following example uses the **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) and Java 11+. It assumes RabbitMQ runs at `localhost:5672`, vhost `orders-dev` exists, and the account has permissions to declare topology and consume. The program creates a direct exchange, queue, and binding, then registers a consumer.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.Envelope;
import java.nio.charset.StandardCharsets;

public final class DeliveryEnvelopeConsumer {
    private static final String EXCHANGE = "orders.events.demo";
    private static final String QUEUE = "orders.delivery.demo.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EXCHANGE, "direct", true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");
            channel.basicQos(5); // Allow up to 5 unacked deliveries/consumer per RabbitMQ config.

            DeliverCallback deliveries = (consumerTag, delivery) -> {
                Envelope env = delivery.getEnvelope();
                AMQP.BasicProperties props = delivery.getProperties();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                long tag = env.getDeliveryTag();

                System.out.printf(
                    "consumer=%s exchange=%s key=%s tag=%d redelivered=%s "
                    + "messageId=%s body=%s%n",
                    consumerTag,
                    env.getExchange(),
                    env.getRoutingKey(),
                    tag,
                    env.isRedeliver(),
                    props.getMessageId(),
                    body
                );

                try {
                    processBusiness(body); // May throw exception.
                } catch (Exception businessError) {
                    System.err.println(
                        "Business error: " + businessError.getMessage());
                    // Do not requeue infinitely. With proper DLX, message can enter DLQ.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // Ack only after business processing finishes.
                channel.basicAck(tag, false);
            };

            CancelCallback cancelled = consumerTag ->
                System.err.println("Consumer cancelled: " + consumerTag);

            channel.basicConsume(QUEUE, false, deliveries, cancelled);
            System.out.println("Consuming; press Enter to exit...");
            System.in.read(); // Keep connection/channel open for the lab.
        }
    }

    private static void processBusiness(String body) throws Exception {
        // Lab: replace with idempotent processing inside business transaction.
        if (body.isBlank()) {
            throw new IllegalArgumentException("Empty message body");
        }
        System.out.println("Processed: " + body);
    }
}
~~~

### Key Points

1. `delivery.getEnvelope()` returns metadata **of the current delivery**, not the body.
2. `delivery.getProperties()` contains `messageId`, `correlationId`, and application headers; `messageId` can be `null` if the publisher omitted it.
3. `channel.basicConsume(QUEUE, false, ...)` selects **manual acknowledgement** with `autoAck=false`.
4. `channel.basicAck(tag, false)` is invoked on the **channel that received** the delivery.
5. In the business error branch, the example uses `basicNack(tag, false, false)`. If the queue lacks an appropriate DLX, the message may be dropped; production needs retry/DLQ policies and error-state persistence.
6. `basicQos(5)` limits unacked deliveries so one consumer does not hold too many messages. RabbitMQ interprets prefetch per consumer under standard `basicQos` usage; other QoS options can alter scope.
7. The code executes business logic directly inside the callback. If offloading to a thread pool, **do not share the channel for concurrent acks across threads** or use unsynchronized `multiple=true`; design safe channel/ack coordination.

This example is a lab demonstration; it omits DB transactions, error-specific retries, metrics, reconnects, and production shutdown signals. If `basicAck` fails after business work committed, **never blindly call `basicNack`**; the delivery may redeliver upon connection recovery, so idempotency must be your defense.

## 10. Java Client: `basicGet` Also Provides an Envelope

Not every consumer uses `basicConsume`. For tests reading a single message, `basicGet` returns a **`GetResponse`**, which contains the envelope, properties, and body:

~~~java
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.Envelope;

// Assume Channel channel is open and the queue exists.
GetResponse response = channel.basicGet(
    "orders.delivery.demo.q", false); // manual ack

if (response != null) {
    Envelope env = response.getEnvelope();
    System.out.printf(
        "exchange=%s key=%s tag=%d redelivered=%s%n",
        env.getExchange(),
        env.getRoutingKey(),
        env.getDeliveryTag(),
        env.isRedeliver()
    );
    // Ack only after successfully processing response.getBody().
    channel.basicAck(env.getDeliveryTag(), false);
}
~~~

`basicGet` is useful for labs and inspection tools; **do not poll continuously at high frequency instead of using an asynchronous consumer** when throughput is needed. Both `basicGet` and `basicConsume` produce delivery tags that must be acked on the right channel when manual acknowledgement is enabled.

## 11. Spring AMQP: Reading `receivedExchange`, `receivedRoutingKey`, `deliveryTag`, `redelivered`

In Spring Boot with `spring-boot-starter-amqp`, `MessageProperties` on a **received** message exposes the corresponding fields:

~~~java
var p = message.getMessageProperties();

String exchange = p.getReceivedExchange();
String routingKey = p.getReceivedRoutingKey();
long deliveryTag = p.getDeliveryTag();
boolean redelivered = p.isRedelivered();
~~~

The word **`received`** in `getReceivedExchange()` and `getReceivedRoutingKey()` emphasizes that this is metadata from **receiving** a delivery. Do not confuse them with routing arguments your application sets when **sending** via `RabbitTemplate`.

### Illustrative Spring Boot Configuration

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        prefetch: 5
        acknowledge-mode: manual
~~~

Provide username/password via environment variables or a secret store; never commit real credentials to a repository.

### Listener Using Manual Acknowledgement

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeliveryMetadataListener {

    @RabbitListener(queues = "orders.delivery.demo.q")
    public void handle(Message message, Channel channel)
            throws IOException {
        var p = message.getMessageProperties();
        long tag = p.getDeliveryTag();
        String exchange = p.getReceivedExchange();
        String routingKey = p.getReceivedRoutingKey();
        boolean redelivered = p.isRedelivered();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
            "exchange=%s key=%s tag=%d redelivered=%s messageId=%s%n",
            exchange, routingKey, tag, redelivered, p.getMessageId());

        try {
            // Business logic illustration. Production: idempotent processing.
            if (body.isBlank()) {
                throw new IllegalArgumentException("Empty body");
            }
            System.out.println("Processed: " + body);
        } catch (RuntimeException businessError) {
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
~~~

The example uses `acknowledge-mode: manual` so the application acks explicitly. Production systems should configure clear error policies, DLX/DLQ, bounded retries, logging, and idempotency. If `channel.basicAck` hits a transport error, let connection recovery and broker redelivery handle the uncertain state; do not assume business work failed.

**Do not accidentally mix ack modes:** with Spring AMQP `AUTO`, the container usually acks after the listener finishes and handles exceptions per config. If the application **also calls `basicAck` manually** while the container acks too, **double-ack / unknown delivery tag** errors can occur. Choose manual when you want direct delivery-tag control; choose auto when you want the framework to manage acks.

### Using `@Header` Annotations When Needed

Spring AMQP provides header mapping constants such as `AmqpHeaders.RECEIVED_EXCHANGE`, `AmqpHeaders.RECEIVED_ROUTING_KEY`, `AmqpHeaders.DELIVERY_TAG`, and `AmqpHeaders.REDELIVERED` to extract metadata in suitable listener signatures. However, when you need **manual ack and full envelope inspection**, accepting `Message` and `Channel` as above is often easier to follow.

## 12. Lab 1: Observing First Delivery, Closed Channel, and Redelivery

The goal of this lab is to **observe firsthand that `deliveryTag` belongs to a channel** and that `redelivered` changes upon redelivery. Run only on a test vhost/queue **with no other consumers**.

### Step 1 — Declare a Lab Queue

In a Java Client program connected to `orders-dev`:

~~~java
String queue = "delivery.redelivery.lab.q";
channel.queueDeclare(queue, true, false, false, null);
~~~

The queue should start **empty** so results do not mix with older messages. You can use a fresh queue name per lab run if permitted.

### Step 2 — Publish a Message

~~~java
String eventId = "evt-redelivery-1001";
var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .messageId(eventId)
    .contentType("text/plain")
    .deliveryMode(2)
    .build();

channel.confirmSelect();
channel.basicPublish(
    "", queue, props,
    "Hello delivery".getBytes(java.nio.charset.StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5_000);
~~~

Because it uses the default exchange, the routing key equals the queue name. Publisher confirm proves the broker confirmed the publish per its semantics; it is **not a consumer acknowledgement**.

### Step 3 — Fetch Message Without Acking

~~~java
com.rabbitmq.client.Channel first =
    connection.createChannel();
com.rabbitmq.client.GetResponse r1 =
    first.basicGet(queue, false); // autoAck=false

if (r1 == null) {
    throw new IllegalStateException("Lab queue is empty");
}
System.out.printf(
    "FIRST channel=%d tag=%d redelivered=%s key=%s%n",
    first.getChannelNumber(),
    r1.getEnvelope().getDeliveryTag(),
    r1.getEnvelope().isRedeliver(),
    r1.getEnvelope().getRoutingKey());

// DO NOT call basicAck for r1. Closing the channel makes the
// unacked delivery eligible to be returned by the broker.
first.close();
~~~

### Step 4 — Receive Again on a New Channel

~~~java
try (com.rabbitmq.client.Channel second =
         connection.createChannel()) {
    com.rabbitmq.client.GetResponse r2 =
        second.basicGet(queue, false);

    if (r2 == null) {
        throw new IllegalStateException(
            "Redelivery not seen yet; check other consumers and wait for broker");
    }

    System.out.printf(
        "SECOND channel=%d tag=%d redelivered=%s key=%s%n",
        second.getChannelNumber(),
        r2.getEnvelope().getDeliveryTag(),
        r2.getEnvelope().isRedeliver(),
        r2.getEnvelope().getRoutingKey());

    // ACK on the exact channel that received the second delivery.
    second.basicAck(r2.getEnvelope().getDeliveryTag(), false);
}
~~~

These lab snippets are **meant to be placed inside a program that already opened `Connection connection` and `Channel channel`**, not three standalone programs. After creating and closing the first receiving channel, the broker may take a brief moment to return the unacked message to the queue; if `basicGet` returns null right away, verify state and retry a bounded number of times rather than writing an infinite polling loop.

### Expectations and Interpretation

| Observation | Explanation |
| --- | --- |
| FIRST `redelivered=false` | Message delivered for the first time in the lab |
| FIRST has a `deliveryTag` | Must use that tag if acking on channel FIRST |
| FIRST closed before ack | Broker can return message to queue for redelivery |
| SECOND `redelivered=true` | This is a redelivered delivery; **does not tell if business logic ran** |
| SECOND has same or different tag as FIRST | Both remain **channel-scoped** tags, not event IDs |
| SECOND acks on right channel | Message acknowledged; lab queue can return to 0 ready |

Never try using FIRST's tag to ack on SECOND, even if both numbers happen to match: an operation may only acknowledge the **delivery that channel SECOND actually received**.

## 13. Lab 2: Publisher Sends a Duplicate Yet `redelivered=false`

The previous lab caused **redelivery** via an unacked delivery. Now try a different scenario: the publisher sends **two new messages sharing the same `eventId`**.

~~~java
String eventId = "evt-business-1002";
for (int attempt = 1; attempt <= 2; attempt++) {
    var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
        .messageId("pub-attempt-" + attempt)
        .headers(java.util.Map.of("eventId", eventId))
        .deliveryMode(2)
        .build();

    channel.basicPublish(
        "", "delivery.redelivery.lab.q",
        props,
        ("eventId=" + eventId)
            .getBytes(java.nio.charset.StandardCharsets.UTF_8));
}
~~~

A consumer reading each message in the queue for the first time will see **both deliveries with `redelivered=false`**, because each publish is being delivered by the broker for the first time despite representing the same business event. This commonly happens when a publisher **retries after missing a publisher confirm**: the broker may have stored the first copy and also accepted the second.

**Conclusion:** the `redelivered` flag **is insufficient as a deduplication mechanism**. Consumers must rely on an event ID or stable business key, placing idempotency checks inside the data-modifying transaction where appropriate.

## 14. Ack and Nack: Decision Table for Business Errors

| Consumer state | Appropriate action | Notes |
| --- | --- | --- |
| Processing succeeded, transaction committed | `basicAck(tag, false)` | Ack only on receiving channel |
| Transient failure, clear retry policy | Retry with backoff or `nack`/DLX per design | Avoid infinite hot requeues |
| Permanent data error | `basicNack(tag, false, false)` or `basicReject(tag, false)` | Needs DLX/DLQ to quarantine if avoiding data loss |
| DB committed yet RabbitMQ connection lost before ack | Cannot conclude delivery was acked | Broker can redeliver; idempotency mandatory |
| Processing state uncertain | Do not ack assuming success | Build logging, transactions, and recovery |
| Worker shuts down with unacked deliveries | Let broker handle upon channel/connection close | Redelivery may occur |

### Why Not Just `nack(requeue=true)` Forever?

A permanently invalid message returns to the queue, consumes prefetch, burns CPU, and creates a **requeue/redelivery loop**. With multiple consumers reading, the loop can bounce messages around and degrade throughput across the system. Use bounded retries, appropriate delay/backoff, or DLX/DLQ to isolate poison messages.

**Especially with quorum queues**, RabbitMQ tracks delivery counts and enforces a delivery limit per policy/version. Verify actual queue semantics and DLX behavior rather than relying on `redelivered` alone to guess how many times a message was attempted.

## 15. Proper Logging and Tracing of Deliveries

A structured message log should separate delivery metadata, business IDs, and processing results:

~~~json
{
  "service": "notification-service",
  "consumerQueue": "orders.notification.q",
  "consumerTag": "consumer-1",
  "exchange": "orders.events",
  "routingKey": "order.created",
  "deliveryTag": 18,
  "redelivered": true,
  "eventId": "evt-1001",
  "messageId": "msg-6781",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "processingResult": "DUPLICATE_SKIPPED",
  "ackResult": "ACK_REQUESTED"
}
~~~

This is an **illustrative application JSON log**, not a format generated automatically by RabbitMQ. `ackResult=ACK_REQUESTED` only records that code requested an ack; it does not prove the broker received the ack if the connection dropped.

### What Should Be Logged at a Minimum?

| Group | Useful fields |
| --- | --- |
| **Inbound path** | Vhost, consumer queue, received exchange, received routing key |
| **Delivery** | Channel/consumer ID when available, deliveryTag, redelivered |
| **Business** | eventId, messageId, event type, schemaVersion, aggregateId |
| **Tracing** | traceId/spanId/traceparent per security conventions |
| **Outcome** | Processing duration, application-tracked retry count, ack/nack/reject, error |

**Never use `deliveryTag`, `eventId`, or `messageId` as labels in Prometheus time series**: high cardinality causes label explosion. Keep those IDs in logs/traces, and aggregate metrics by service, queue, error type, or `redelivered`.

### When a Queue Receives from Multiple Exchanges

Logging `exchange` and `routingKey` helps investigate why a consumer received an unexpected message. Never trust routing metadata to skip schema validation or publisher authorization checks, however. The broker verifies permissions per vhost/user, while the consumer still needs to validate business data and payload size limits.

## 16. Common Mistakes When Reading Delivery Metadata

| Symptom | Common misconception | Resolution |
| --- | --- | --- |
| `exchange=""` | Thinking metadata is missing | Check if publisher used the default exchange |
| `routingKey` differs from queue name | Thinking message routed wrongly | Compare bindings and exchange type |
| Two consumers both have `deliveryTag=1` | Thinking they are the same delivery | Tags only have meaning within each consumer's channel |
| `PRECONDITION_FAILED: unknown delivery tag` | Ack on wrong channel, duplicate ack, or invalid tag | Check channel lifecycle, auto/manual ack, and `multiple` |
| `redelivered=true` | Thinking business logic already succeeded earlier | Check transaction/idempotency and `eventId` logs |
| Duplicate `eventId` yet `redelivered=false` | Thinking broker cannot have duplicates | Check publisher retries/republishes and outbox |
| DLQ receives message with different `exchange` than origin | Thinking content was randomly altered | Inspect DLX/retry topology and appropriate history headers |
| Consumer acked yet DB was not updated | Acked too early or swallowed exception | Ack after commit, monitor errors and transactions |
| `messages_ready=0` yet processing not seen | Delivery may be `unacknowledged` or already acked | Check ready/unacked, consumer count, and logs |
| Continuous requeue, rising CPU | Unbounded `basicNack(..., true)` | Backoff, retry budget, DLQ, and alerting |

If using Spring AMQP, inspect `acknowledge-mode`, listener container concurrency, error handlers, and whether the framework auto-acks or rejects. If using the Java Client, track channels, connection recovery, and where acks are issued.

## 17. Prefetch, Multiple Threads, and Ack Safety

**Prefetch** limits how many **unacked** messages the broker can deliver at once, aiding load control. For example, `basicQos(5)` or Spring `prefetch: 5` lets a consumer process/buffer multiple deliveries concurrently per config.

~~~mermaid
flowchart LR
    Q[("Queue: 100 ready")] -->|"prefetch=5"| C["Consumer A<br/>up to 5 unacked"]
    Q -->|"prefetch=5"| D["Consumer B<br/>up to 5 unacked"]
    C -.->|"basic.ack"| B["RabbitMQ broker"]
    D -.->|"basic.ack"| B
~~~

The diagram depicts a logical limit; `ack` is a signal sent by the consumer to the broker, **not** the message returning to the queue.

With multithreaded processing:

1. Never carry a `deliveryTag` from channel A to channel B to ack.
2. Never ack before the corresponding message's business transaction finishes.
3. Never use `multiple=true` to ack a tag range if lower-tagged messages have not finished processing.
4. Avoid concurrent operations on the same Java Client `Channel` without coordination—especially with multi-ack, callbacks, and connection recovery.
5. If scaling concurrency, consider adding proper consumers/channels, capping prefetch, and watching `messages_unacknowledged`, latency, and throughput.

**The delivery envelope describes a delivery; it does not control load.** Prefetch, queue limits, quorum/clustering, and storage policies are separate settings that work alongside it.

## 18. Security and Reliability in Operations

When logging deliveries:

- **Never log full payloads** if messages contain tokens, passwords, PII, or sensitive payment data; mask/redact per policy.
- Consumers need **read** permission on queues to consume; configure user/vhost permissions accurately. Grant minimal permissions to consume-only apps, separating `configure` rights where deployment processes permit.
- Enable **TLS** when traversing networks requiring encryption; store credentials in a secret manager or protected environment variables.
- Monitor **queue backlog, unacknowledged count, redelivery rate, consumer count**, processing time, and DLQ.
- For classic/quorum queues, choose the right queue type, durability/persistence, and replication. **Redelivery occurs at the message delivery layer** and is not eliminated simply by switching from classic to quorum.
- Watch memory/disk alarms, flow control, and reconnection behavior during outages; these affect delivery flow without turning `deliveryTag` into a stable ID.

**Do not skip a message based solely on the `redelivered` flag**. If the consumer committed before acking, it is safe to skip as a duplicate after verifying the ID in the database; if the consumer never processed it, skipping causes lost business work.

## 19. Self-Assessment Questions and Exercises

1. What is a **delivery envelope**, and how does it differ from `BasicProperties`/body?
2. When a publisher sends via the default exchange, why is `exchange=""` a valid value at the consumer?
3. In a topic exchange, does `routingKey="order.created"` require the queue to be named `order.created`?
4. Why can `deliveryTag=7` on channel A not be used to ack a delivery on channel B?
5. How can `basicAck(tag, true)` be dangerous if multiple tasks on a channel finish out of order?
6. What does `redelivered=true` indicate? Does it prove a database transaction committed?
7. Can two messages share the same `eventId` while both have `redelivered=false`? Describe a publisher confirm timeout scenario.
8. After a consumer loses its connection before acking, what can the broker do with the message and its tag on the next delivery?
9. When using a DLX or republishing to a retry exchange, why are `exchange` and `routingKey` on the new delivery insufficient to know the full history?
10. Construct a structured log containing queue, exchange, routingKey, deliveryTag, redelivered, eventId, traceId, and processingResult. Which fields belong in metrics, and which should stay in logs?
11. In Spring `acknowledge-mode=AUTO`, why should you not manually ack without changing the mode?
12. If a consumer hits an unrecoverable data error, what problems does endless `nack(requeue=true)` cause? Propose a retry budget and DLQ.

## 20. References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, acknowledgements, and redelivery.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer tags, deliveries, QoS, and callbacks.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle and consuming messages.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue, and multiple.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering and metadata.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum queues and delivery limits.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Delivery`, `Envelope`, `GetResponse`, `Channel`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `MessageProperties`, `@RabbitListener`, listener acknowledgements, and prefetch.

### Takeaway

**The delivery envelope describes a single broker delivery of a message to a consumer**: `exchange` and `routingKey` give routing context; `deliveryTag` is used to **ack/nack on the exact consuming channel**; `redelivered` signals a potential redelivery, **not a retry count and not proof that business logic succeeded previously**. To trace across publishers, exchanges, queues, retries, and consumers, combine `eventId`/`messageId`, trace metadata, and structured logs. For reliable operations, combine proper manual/auto acks, publisher confirms, bounded retry/DLQ, idempotency, appropriate queue selection, load control, security, and broker monitoring.
