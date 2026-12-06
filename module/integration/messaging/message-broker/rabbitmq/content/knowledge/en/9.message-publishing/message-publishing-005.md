# The `mandatory` Flag and Receiving `basic.return` in RabbitMQ

## 1. Context: publisher sends successfully, yet the message does not enter a queue

Suppose Order Service needs to send a `ReserveInventory` command through RabbitMQ. The application calls `basicPublish(...)` without throwing an exception, and then the publisher confirm returns **ACK**. However, Inventory Service sees no message.

One possibility is that **the exchange exists, yet no binding routes the message to a queue**:

~~~text
Publisher:
  exchange   = inventory.commands
  routingKey = inventory.reserve.v2

RabbitMQ:
  direct exchange inventory.commands
  queue inventory.work has binding key inventory.reserve

Result:
  inventory.reserve.v2 != inventory.reserve
  => No queue receives the message from this publish
~~~

When unroutable message detection is not enabled, a publisher may assume everything completed. In AMQP 0-9-1, the **`mandatory` flag** and **`basic.return`** response help detect this case.

This lesson belongs to the **Message Publishing** chapter in the RabbitMQ module, within the flow of building asynchronous messaging systems using the Java Client or Spring AMQP. After studying it, you will be able to:

1. Explain what `mandatory=true` and `mandatory=false` do during routing.
2. Identify when the broker emits `basic.return`, its returned payload structure, and the common `312 NO_ROUTE` code.
3. Distinguish **publisher return**, **publisher confirm ACK/NACK**, and **consumer acknowledgement**.
4. Implement callbacks to handle returned messages using the RabbitMQ Java Client and Spring AMQP.
5. Design correlation, retries, idempotency, and outbox handling when a message finds no queue.
6. Analyze the effects of **alternate exchanges**, full queues, wrong routing, DLX, and clusters.
7. Test, observe, and troubleshoot in a RabbitMQ lab environment.

> **Core rule:** `mandatory=true` detects a class of **routing** errors; it **does not** turn publishing into an end-to-end business transaction and **does not** replace publisher confirms, consumer acks, or idempotency.

## 2. Recalling where `mandatory` sits in the message path

An AMQP publish includes the **exchange name**, **routing key**, publish flags, and message content. The exchange uses its exchange type and bindings to decide destination queues.

~~~mermaid
flowchart TB
    P["Publisher<br/>basic.publish mandatory=true"] --> X["RabbitMQ exchange"]
    X --> R{"At least one destination queue<br/>per routing?"}
    R -->|"Yes"| Q["Route to matching queue(s)"]
    Q --> C["Consumer receives delivery"]
    C --> ACK["Consumer processes and ACKs/NACKs"]
    R -->|"No"| RET["basic.return<br/>unroutable notification"]
    Q --> PC["Publisher confirm<br/>ACK/NACK per broker outcome"]
    RET --> PC
~~~

The diagram assumes **no alternate exchange** and omits other errors. `basic.return` occurs **within the publisher processing path**, whereas consumer ACK/NACK only appears **after a queue delivers the message to a consumer**.

### 2.1. Structure of the Java Client call

~~~java
channel.basicPublish(
    "orders.events",         // Exchange name
    "order.created",         // Routing key
    true,                    // mandatory
    properties,              // AMQP.BasicProperties
    body                     // byte[] payload
);
~~~

The `mandatory` flag is a **separate parameter** of the publish command, not a custom header and not the message's `deliveryMode` field.

If you use the overload without the mandatory parameter:

~~~java
channel.basicPublish(
    "orders.events",
    "order.created",
    properties,
    body
);
~~~

The library normally sends `mandatory=false` with that overload. Thus, the same exchange/routing key can result in different **unroutable** behavior between the two calls.

### 2.2. Three layers to distinguish

| Layer | Question | Mechanism |
| --- | --- | --- |
| **Routing** | Did any queue receive this publish? | Exchange + bindings + `mandatory`/`basic.return` |
| **Broker acceptance** | Did the broker confirm the publish? | **Publisher confirms** (`basic.ack`/`basic.nack` on publisher channel) |
| **Business consumption** | Did a consumer process the message properly? | Consumer ACK/NACK, transactions, idempotency, and app observability |

No single callback can prove all three at once.

## 3. `mandatory=false`: what happens when there is no destination queue?

Suppose direct exchange `lab.orders.direct` has binding:

~~~text
lab.orders.direct --[order.created]--> lab.orders.created
~~~

If the publisher sends `routingKey=order.unknown`:

1. The exchange looks for queues bound with key equal to `order.unknown`.
2. It finds no matching queue.
3. With no alternate exchange and `mandatory=false`, the broker may **drop the message as unroutable**.
4. The publisher **receives no `basic.return`** for this case.
5. If publisher confirms are enabled, the broker **can still confirm ACK** the unrouted publish: that ACK is not proof the message entered a queue.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant X as RabbitMQ Exchange
    P->>X: basic.publish mandatory=false<br/>routingKey=order.unknown
    Note over X: No matching binding
    Note over X: Message not placed in queue
    X-->>P: basic.ack publisher confirm (if enabled)
    Note over P: No basic.return
~~~

**When is this acceptable?** For instance, an optional notification event where having no subscribers is a valid system state. Even then, the application should decide **whether to alert when subscribers are absent** rather than relying blindly on the default.

## 4. `mandatory=true`: requesting return of unroutable messages

With `mandatory=true`, if the message cannot be routed to any queue per applicable rules and no alternate routing mechanism alters the result, RabbitMQ **returns the message to the publisher** using the AMQP `basic.return` method.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant X as RabbitMQ Exchange
    P->>X: basic.publish mandatory=true<br/>routingKey=order.unknown
    Note over X: No queue matches binding
    X-->>P: basic.return replyCode=312 NO_ROUTE<br/>exchange, routingKey, properties, body
    X-->>P: basic.ack publisher confirm (if enabled)
    Note over P: Publish was ACKed yet message was RETURNED
~~~

### 4.1. Meaning of `basic.return`

A returned message indicates **the broker could not deliver that publish to a destination queue along the routing path** under the corresponding response conditions.

It is **not**:

- A synchronous exception from calling `basicPublish`.
- A publisher confirm NACK.
- A consumer calling `basicReject`/`basicNack`.
- A message sent to a dead-letter queue.
- Proof the publisher cannot connect to the broker.
- An automatic retry or message-buffering mechanism.

`basic.return` is an **asynchronous response** sent back **on the publisher channel**. The application must register a suitable callback to receive, record, alert, or decide the next action.

### 4.2. Brief comparison

| Publish outcome | `mandatory=false` | `mandatory=true` |
| --- | --- | --- |
| Exchange has matching queue | Broker routes per binding | Broker routes per binding |
| No matching queue, no alternate exchange | Message may be dropped; **no return** | Broker sends **`basic.return`** |
| Does the queue have consumers? | Does not affect the "routed" condition | Does not affect the "routed" condition |
| Publisher confirm ACK | Can happen in both | Can happen **even when returned** |
| Consumer ACK | Requires a consumer and separate delivery | Completely independent of `mandatory` |

Therefore, a queue that exists with a matching binding yet **has no consumers** still counts as **routed to a queue**. The publisher will not receive `basic.return` merely because no consumer is online.

## 5. Structure of a `basic.return` message

In AMQP 0-9-1, `basic.return` provides the return reason and message content:

| Field | Example | Meaning |
| --- | --- | --- |
| `reply-code` | `312` | Reply code, commonly `NO_ROUTE` |
| `reply-text` | `NO_ROUTE` | Reason description |
| `exchange` | `lab.orders.direct` | Exchange published to |
| `routing-key` | `order.unknown` | Publish routing key |
| Content properties | `message_id`, `content_type`, `headers` | Properties of the returned message |
| Body | JSON or binary byte array | Payload of the returned message |

**Illustrative** log example:

~~~text
PUBLISH exchange=lab.orders.direct routingKey=order.unknown
RETURN  replyCode=312 replyText=NO_ROUTE
        exchange=lab.orders.direct routingKey=order.unknown
        messageId=evt-2026-0109 bodyBytes=68
CONFIRM ack=true messageId=evt-2026-0109
~~~

**`312 NO_ROUTE`** is the common code when RabbitMQ returns an unroutable message. Do not rely on **a single descriptive string** in logs to handle all errors; use the code, signal type, and publish context.

### 5.1. Does `basic.return` carry an ID to match publisher confirms?

The return message carries the **message's properties/body**, but **does not contain the publisher confirm sequence number** as a generic correlation field automatically added by RabbitMQ.

If a publisher sends multiple messages concurrently on a channel, do not assume the first return corresponds to the first publish awaiting confirmation. Applications typically need:

- An application-generated `message_id` or correlation ID.
- A tracking ledger for outstanding publications awaiting confirms.
- Correlation mechanisms matching the Java Client/Spring AMQP API.
- Handling for uncertain state if the connection drops.

RabbitMQ **does not automatically populate a unique `message_id`** for every message if the publisher omits it.

### 5.2. Do not log the entire returned body

The broker returns the **full message payload** along with metadata; for large messages, the return callback must also handle large data. Avoid dumping full JSON, tokens, files, or personal data into logs.

Prefer structured logging: exchange, routing key, reason, message ID, timestamp, byte count, producer instance, and retry count, then route necessary details to a controlled monitoring system.

## 6. Distinguishing `basic.return` from easily confused signals

| Signal | Direction | Purpose | Typical error/condition |
| --- | --- | --- | --- |
| `basic.return` | **Broker → publisher** | Returns unroutable mandatory publish | No destination queue, usually `312 NO_ROUTE` |
| Publisher `basic.ack` | **Broker → publisher** | Confirms publish on channel with confirms | Publish confirmed by broker |
| Publisher `basic.nack` | **Broker → publisher** | Broker cannot confirm publish | Internal error, queue overflow/rejection where supported |
| Consumer `basic.ack` | **Consumer → broker** | Confirms delivery processed | Consumer finished work |
| Consumer `basic.nack` | **Consumer → broker** | Rejects delivery, with requeue flag | Business error, possible retry/DLX |
| Broker-initiated `channel.close` | **Broker → client** | Closes channel on protocol/permission/resource error | Publishing to non-existent exchange, e.g., `404 NOT_FOUND` |
| Publisher timeout/connection loss | Application or socket | Uncertain publish state | Network drop, broker restart, blocked connection |

A **publisher confirm ACK and a `basic.return` can both occur for the same publish**. This makes complete sense: the broker received and processed the publish, yet found no destination queue.

Conversely, **NACK does not mean NO_ROUTE**; NACK relates to the broker failing to confirm the publication under the publisher confirms mechanism.

## 7. What conditions trigger `basic.return`?

### 7.1. Basic scenarios

| Broker state at publish time | Return when `mandatory=true`? | Explanation |
| --- | --- | --- |
| Direct exchange has matching queue binding | **No** by routing criteria | Valid destination exists |
| Topic exchange has no matching pattern | **Yes**, if no alternate route exists | Unroutable message |
| Fanout exchange has bound queues | **No** by routing criteria | Message is distributed to queues |
| Fanout exchange has no bound queues | **Yes**, if no alternate route exists | No destination |
| Headers exchange has no matching binding args | **Yes**, if no alternate route exists | Routing depends on headers |
| Queue is bound yet has no consumers | **No** | Message still routes to the queue |
| Exchange does not exist | **Not a normal return** | `404 NOT_FOUND` usually closes the channel |
| Queue exists yet is over limit/overflowed | **Cannot rely only on return** | Routing matched; broker may NACK/reject per policy |
| Routing goes through an alternate exchange | **Depends on alternate topology** | Return is no longer a sufficient indicator of business target |

In every case, consider the **exchange type** and topology state on the broker rather than looking solely at the routing key.

### 7.2. Topic exchange example

~~~text
Exchange: billing.events (type=topic)
Bindings:
  billing.audit  <- order.#
  billing.errors <- #.failed

Publish key = order.created
  => billing.audit; no return

Publish key = payment.failed
  => billing.errors; no return

Publish key = inventory.stock.changed
  => No matching queue => return if mandatory=true
~~~

### 7.3. The default exchange follows the same rule

The default exchange is named `""`, a special direct exchange; every queue has a default binding matching its **queue name**.

~~~java
channel.basicPublish(
    "",                 // Default exchange
    "orders.commands",  // Queue name is also the routing key
    true,               // mandatory
    properties,
    body
);
~~~

If queue `orders.commands` exists, the broker routes to it. If the queue does not exist, the message has no target via the default exchange and can be returned when `mandatory=true`.

**Do not confuse:** `mandatory` does not check whether the queue has consumers or whether they process quickly or slowly. It only concerns routing the publish.

## 8. Alternate exchange: why no return even when primary bindings do not match?

RabbitMQ supports **alternate exchanges (AE)**: if the main exchange cannot route a message, the broker can try sending it via another configured exchange.

~~~mermaid
flowchart TD
    P["Publisher<br/>mandatory=true"] --> MAIN["Primary exchange<br/>commerce.events"]
    MAIN --> D{"Primary binding matches?"}
    D -->|"Yes"| Q["Business queue"]
    D -->|"No"| AE["Alternate exchange<br/>commerce.unrouted"]
    AE --> U["Monitoring queue<br/>commerce.unrouted.q"]
    U --> MON["Monitor / investigate"]
~~~

In this topology, a publisher sending key `inventory.unknown` may **receive no `basic.return`** because the broker forwarded the message to the **alternate exchange**, where the monitoring queue received it.

**Important conclusion:** `mandatory=true` is not proof the message **reached the right business queue**. When an AE exists, a message missing a binding on the primary exchange may have fallen into the **fallback queue**. Monitor the AE/monitoring queue separately.

### 8.1. Configuring AE with Java Client

~~~java
Map<String, Object> args = new HashMap<>();
args.put("alternate-exchange", "commerce.unrouted");

channel.exchangeDeclare(
    "commerce.unrouted",
    BuiltinExchangeType.FANOUT,
    true
);
channel.queueDeclare(
    "commerce.unrouted.q", true, false, false, null
);
channel.queueBind(
    "commerce.unrouted.q",
    "commerce.unrouted",
    ""
);
channel.exchangeDeclare(
    "commerce.events",
    BuiltinExchangeType.TOPIC,
    true,
    false,
    args
);
~~~

The snippet requires importing `java.util.Map`, `java.util.HashMap`, and `com.rabbitmq.client.BuiltinExchangeType`. If the exchange already exists with different arguments/type, `PRECONDITION_FAILED` may occur; in real systems, prefer managing AE via policy where appropriate and verify topology before rollout.

An AE does not auto-fix wrong routing keys or business contracts: it creates an **alternate retention/observation path**. From there, the system can alert and reprocess per defined workflow.

### 8.2. AE vs. DLX

| Alternate exchange | Dead-letter exchange |
| --- | --- |
| Typically used when **initial publish cannot be routed** from main exchange | Used when a **message already in a queue** is dead-lettered under applicable conditions |
| Configured on the exchange | Configured on the queue via arguments/policy |
| Can receive messages before any consumer processes them | Occurs after conditions like reject, TTL, delivery limit, max-length |
| Useful for capturing unroutable messages | Useful for retries, quarantine, DLQ, and error analysis |
| Does not guarantee consumer processing succeeds | Does not guarantee reprocessing succeeds |

## 9. Publisher confirms and return-before-confirm ordering

When a publisher enables confirm mode, RabbitMQ can send **`basic.return` before `basic.ack`** for an unroutable mandatory message. This behavior is critical so applications do not mistake a confirm ACK for "successfully routed."

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    P->>B: confirm.select
    B-->>P: confirm.select-ok
    P->>B: basic.publish(mandatory=true, key=missing)
    B-->>P: basic.return(NO_ROUTE, content)
    B-->>P: basic.ack(publisher confirm)
    Note over P: RETURNED + CONFIRMED<br/>not CONSUMED
~~~

**Distinguish wire ordering from callbacks in your program:** Java/Spring callbacks are dispatched asynchronously and may require synchronization/state persistence before the application concludes return processing is done. Never put an arbitrary `sleep(100)` and assume the result is completely certain.

### 9.1. Modeling state per message

A useful state machine for a publisher:

~~~text
CREATED
  -> SUBMITTED
      -> RETURNED_UNROUTABLE
      -> CONFIRMED_ACK
      -> CONFIRMED_NACK
      -> UNKNOWN_CONNECTION_LOST
~~~

**States are not mutually exclusive like a single flat enum**: a message can be both **RETURNED** and **CONFIRMED_ACK**. Store at least two dimensions:

- **brokerOutcome**: `ACK`, `NACK`, or `UNKNOWN`.
- **routingOutcome**: `RETURNED`, `NOT_RETURNED_YET`, or `EXPECTED_ROUTED` based on available evidence.

When an AE exists, a "no return" status still does not prove it reached the **business queue**. To verify the business destination, use application/queue metrics or a higher-level business acknowledgement.

## 10. Java Client: complete example capturing `basic.return`

The example below uses the RabbitMQ Java Client via Maven artifact `com.rabbitmq:amqp-client`, a lab broker at `localhost:5672`, and an account with declare/bind/publish permissions in the vhost. Configure user/password via `RABBITMQ_USER` and `RABBITMQ_PASSWORD` environment variables.

### 10.1. Test scenario

- Direct exchange `lab.mandatory.events`.
- Durable queue `lab.mandatory.orders`.
- Binding key `order.created`.
- First message published with routing key `order.created` ⇒ **routed**.
- Second message published with routing key `order.unknown` ⇒ **returned**.
- Both can receive a broker **publisher confirm ACK**; returning does not turn ACK into NACK.

### 10.2. Java program

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class MandatoryReturnLab {

    private static final String EXCHANGE = "lab.mandatory.events";
    private static final String QUEUE = "lab.mandatory.orders";

    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("mandatory-return-lab");
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");

            // Broker does not report return via basicPublish's
            // return value; a callback is required.
            CountDownLatch returnedUnknown = new CountDownLatch(1);

            channel.addReturnListener(returned -> {
                String messageId =
                    returned.getProperties().getMessageId();

                System.out.println(
                    "RETURN code=" + returned.getReplyCode()
                    + " reason=" + returned.getReplyText()
                    + " exchange=" + returned.getExchange()
                    + " routingKey=" + returned.getRoutingKey()
                    + " messageId=" + messageId
                    + " bodyBytes=" + returned.getBody().length
                );

                if ("evt-unknown".equals(messageId)) {
                    returnedUnknown.countDown();
                }
            });

            channel.confirmSelect();

            publish(channel, "order.created", "evt-good");
            publish(channel, "order.unknown", "evt-unknown");

            // Confirm ACK does not prove routing succeeded.
            channel.waitForConfirmsOrDie(5_000);

            // Only this lab KNOWS upfront one return is expected.
            // Do not poll/await per message like this in a
            // high-throughput publisher.
            boolean observed =
                returnedUnknown.await(5, TimeUnit.SECONDS);

            if (!observed) {
                throw new IllegalStateException(
                    "Expected basic.return for order.unknown");
            }

            System.out.println(
                "Confirm completed; mandatory return was observed");
        }
    }

    private static void publish(
            Channel channel, String key, String messageId)
            throws Exception {

        byte[] body =
            ("{\"eventId\":\"" + messageId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        AMQP.BasicProperties properties =
            new AMQP.BasicProperties.Builder()
                .contentType("application/json")
                .contentEncoding("utf-8")
                .messageId(messageId)
                .deliveryMode(2)
                .build();

        channel.basicPublish(
            EXCHANGE,
            key,
            true,  // mandatory
            properties,
            body
        );
    }
}
~~~

**Result explanation:**

- Message `evt-good` has binding `order.created`, so it enters the queue; no return occurs due to lack of consumers.
- Message `evt-unknown` matches no binding in the lab topology ⇒ normally receives `basic.return` with `replyCode=312`, `replyText=NO_ROUTE`.
- `waitForConfirmsOrDie` can succeed for both publishes; the program still knows one message was **RETURNED** thanks to the separate callback.
- `CountDownLatch` is used **only because the lab knows upfront to observe one return**. Production must not await a return for every successful publish; most messages will not return.
- The code uses one channel sequentially; avoid letting multiple Java threads call `basicPublish` concurrently on the same `Channel`.
- If the queue already has messages, rerunning the program increases the backlog of `evt-good`; the lab does not auto-purge or delete the queue.

### 10.3. When expectations diverge

If you do not see the return in the lab, check:

1. Does another binding route `order.unknown` to a queue?
2. Is exchange `lab.mandatory.events` configured with an AE?
3. Is the publisher connected to the right virtual host?
4. Was the return listener registered **before** publishing?
5. Is the callback throwing an exception or getting blocked?
6. Are the exchange/queue types and names configured as intended?

Do not jump to concluding RabbitMQ "does not support mandatory" when a lab uses a different topology than expected.

## 11. Receiving returns asynchronously in a multi-message publisher

The console example sends only two messages and waits. In production applications, publishers may emit thousands of events/second and keep many confirms outstanding.

### 11.1. The correlation problem

A `basic.return` has:

~~~text
replyCode, replyText,
exchange, routingKey,
properties, body
~~~

A publisher confirm has a **delivery tag/sequence number on the publisher channel**. Returns do not inherently carry the same confirm sequence number. When using both together, design correlation carefully:

- Set a stable `message_id` or correlation header in properties.
- Track publishes awaiting confirm via sequence number per the Java Client mechanism.
- Record **returns** by message ID, routing, and reason.
- Record **confirms** by confirm sequence number and link to the corresponding publish record.
- Transition record state on ACK/NACK/RETURN/timeout/connection loss.
- Use an outbox or persistent journal when recovery across restarts is needed.

**Never assume** "the next return corresponds to the next confirm" when multiple publishes are in flight, across multiple channels, or across callback threads.

### 11.2. Do not run heavy business logic directly in the callback

The return callback can run on the client's dispatch thread. Avoid:

- Calling slow network APIs or long database transactions directly inside the callback.
- Running infinite retry loops directly on the channel callback.
- Logging multi-MiB full payloads of returned messages.
- Calling `basicPublish` repeatedly in an infinite loop with the same wrong exchange/key.

It is usually better for the callback to **record the event/correlation** and hand off to a bounded internal worker/queue. If returned messages must not be lost on process crash, keep a **durable source of the original publish** such as a transactional outbox; an in-RAM callback alone provides no durability.

### 11.3. Using channels properly

The RabbitMQ Java Client does not recommend sharing one `Channel` instance across concurrent publishing threads. For multiple publishers:

- Use per-thread channels or an exclusive pool.
- Each channel tracks its own confirms.
- Attach the return callback to the channel the publisher uses.
- Ensure the channel/connection stays alive long enough to receive callbacks and confirms.
- On shutdown, stop accepting new publishes, await confirms, and handle uncertain states.

## 12. Spring Boot: enabling publisher returns and confirms

In Spring AMQP, applications usually publish via `RabbitTemplate`. To receive returned messages, configure **both the broker connection factory and the template** appropriately.

Example `application.yml` for a lab environment:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: labpass-change-me

    # Broker can return unroutable mandatory messages.
    publisher-returns: true

    # Track broker ACK/NACK for publishes.
    publisher-confirm-type: correlated

    template:
      mandatory: true
~~~

**Each setting plays a different role:**

| Setting | Effect |
| --- | --- |
| `spring.rabbitmq.publisher-returns=true` | Enables publisher returns support on the Spring connection factory |
| `spring.rabbitmq.template.mandatory=true` | Sends publishes with the mandatory flag |
| `spring.rabbitmq.publisher-confirm-type=correlated` | Enables publisher confirms with correlation data |
| `RabbitTemplate.ReturnsCallback` | **Receives** returned messages and decides how to handle them |
| `RabbitTemplate.ConfirmCallback` or `CorrelationData` | **Receives** publisher confirms and tracks publish outcomes |

**Enabling properties alone does not create retry or alerting logic.** If you do not register/read callbacks, the application may still miss returned-message signals at the business layer.

For production credentials, use environment variables, a secret manager, or a secure configuration mechanism; never commit real passwords to Git.

### 12.1. Spring `AUTO` acknowledgement is unrelated to returns

`publisher-returns` applies to the **publisher**. `@RabbitListener` and `acknowledge-mode=AUTO` on the listener container relate to **consumer ACKs**. Do not confuse them just because both sit under `spring.rabbitmq`.

## 13. Spring AMQP: registering `ReturnsCallback` and `ConfirmCallback`

The example below uses a Spring Boot-managed `RabbitTemplate`. Callbacks are registered **once upon bean initialization**, not per HTTP request.

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublisherFeedbackCallbacks {

    public PublisherFeedbackCallbacks(RabbitTemplate rabbitTemplate) {
        rabbitTemplate.setReturnsCallback(returned -> {
            String messageId =
                returned.getMessage()
                    .getMessageProperties()
                    .getMessageId();

            System.err.println(
                "RETURN messageId=" + messageId
                + ", code=" + returned.getReplyCode()
                + ", text=" + returned.getReplyText()
                + ", exchange=" + returned.getExchange()
                + ", routingKey=" + returned.getRoutingKey()
            );

            // Production: record RETURN by messageId,
            // do not retry infinitely inside the callback.
        });

        rabbitTemplate.setConfirmCallback(
            (correlationData, ack, cause) -> {
                String correlationId = correlationData == null
                    ? "unknown"
                    : correlationData.getId();

                if (ack) {
                    System.out.println(
                        "CONFIRM ACK correlationId=" + correlationId);
                } else {
                    System.err.println(
                        "CONFIRM NACK correlationId=" + correlationId
                        + ", cause=" + cause);
                }

                // ACK here is publisher ACK, not consumer ACK.
            }
        );
    }
}
~~~

**API limitation:** A single `RabbitTemplate` only supports one returns callback and one confirms callback via direct setter registration; if multiple components call the setter, later ones overwrite earlier ones. In real systems, centralize publish feedback recording in a single component.

Spring AMQP integrates with `CorrelationData` to hold return/confirm state per message. When designing high-reliability systems, prefer `CorrelationData` futures and returned message tracking per the **exact Spring AMQP version deployed**, rather than relying solely on `System.out.println`.

### 13.1. Publishing a message with a stable ID

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class OrderEventPublisher {

    private final RabbitTemplate rabbit;

    public OrderEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publishCreated(String eventId, String json) {
        MessageProperties props = new MessageProperties();
        props.setMessageId(eventId);
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        Message message = new Message(
            json.getBytes(StandardCharsets.UTF_8),
            props
        );

        rabbit.send(
            "lab.mandatory.events",
            "order.created",
            message,
            new CorrelationData(eventId)
        );
    }
}
~~~

Here:

- `eventId` is the **logical event** ID and should remain unchanged across retries of the same event.
- `MessageProperties.messageId` helps identify returned messages.
- `CorrelationData(eventId)` tracks the corresponding publisher confirm in Spring.
- `rabbit.send(...)` sends the message, which does not mean a consumer handler has processed it.

For the code to work, the exchange/queue/binding must be declared or managed by `RabbitAdmin`. Publishing to an exchange that does not exist can cause a channel exception instead of `basic.return`.

### 13.2. What does Spring's `ReturnedMessage` contain?

The `returned` parameter in `ReturnsCallback` provides:

- `returned.getReplyCode()`.
- `returned.getReplyText()`.
- `returned.getExchange()`.
- `returned.getRoutingKey()`.
- `returned.getMessage()` — including body and Spring `MessageProperties`.

This lets the application record event ID, routing key, schema version, or reason for alerting and reconciliation. Avoid parsing untrusted payloads or logging raw full bodies everywhere just because bytes are available in the callback.

## 14. Spring AMQP: declaring topology and testing both cases

Create a direct exchange with the valid `order.created` binding:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MandatoryLabTopology {

    @Bean
    DirectExchange mandatoryEventsExchange() {
        return new DirectExchange(
            "lab.mandatory.events", true, false);
    }

    @Bean
    Queue mandatoryOrdersQueue() {
        return new Queue("lab.mandatory.orders", true);
    }

    @Bean
    Binding mandatoryOrdersBinding(
            Queue mandatoryOrdersQueue,
            DirectExchange mandatoryEventsExchange) {
        return BindingBuilder.bind(mandatoryOrdersQueue)
            .to(mandatoryEventsExchange)
            .with("order.created");
    }
}
~~~

Then test two calls:

~~~java
publisher.publishCreated(
    "evt-good",
    "{\"eventId\":\"evt-good\"}"
);

// Use RabbitTemplate with an unbound routing key.
rabbitTemplate.convertAndSend(
    "lab.mandatory.events",
    "order.unknown",
    "{\"eventId\":\"evt-unknown\"}"
);
~~~

**Expectations:**

- First call: message routes to `lab.mandatory.orders`, no return for missing binding.
- Second call: return callback fires if `mandatory=true`, publisher returns are enabled, and the topology has no other binding/AE matching this key.
- Both calls can still receive confirm ACKs if the broker confirms the publish.
- In the simple `convertAndSend` call, without setting `messageId`/`CorrelationData`, callbacks may **lack the desired application ID**. Production should attach IDs to every logical event.

Spring `RabbitAdmin` usually auto-declares topology beans in Spring Boot when appropriately configured and permitted. If queues do not appear, check permissions, vhost, `RabbitAdmin`, and connection timing.

## 15. Return callback: how should you retry?

A returned message usually indicates a **routing/configuration error or contract mismatch**, not merely "slow network for a moment." Retrying the exact same exchange + routing key when no binding exists typically creates an unproductive loop.

### 15.1. Classifying causes

| Situation | Assessment | Recommended action |
| --- | --- | --- |
| Typo in routing key | Publisher contract bug | Fix code/config, alert, retain original publish |
| New queue not yet deployed/bound | Out-of-order rollout | Complete topology first, then controlled retry |
| Subscriber stopped and auto-delete queue vanished | Wrong lifecycle for business needing backlog | Review queue durability/ownership |
| Exchange has an alternate exchange | Message may be in monitoring queue | Check AE, do not auto-retry infinitely |
| Optional event has no subscriber | May be valid state | Accept per policy; reduce false alerts |
| Queue full and rejects publish | Not necessarily a return | Handle NACK/backpressure, scale consumption, or adjust policy |
| Connection lost before receiving feedback | Outcome undetermined | Safe retry using event ID and outbox |
| Published to non-existent exchange | Channel exception | Create/verify exchange, do not wait for return |

### 15.2. Safe retry rules

1. Persist the **original publish** or a durable reference if the event cannot be lost.
2. Keep `eventId/messageId` stable across retries of the same logical event.
3. Distinguish **transiently recoverable** failures (topology about to deploy) from **permanent configuration** errors (key violates contract).
4. Retry only upon evidence that topology was fixed, or with explicit backoff/limits.
5. Enforce consumer idempotency, as retries after timeouts can produce duplicates.
6. Measure returned message counts and escalate recurring failures to operators.
7. For critical commands, prefer an **outbox** rather than holding data solely in callback memory.

**Do not** send every return straight to a DLQ assuming RabbitMQ will auto dead-letter them. Messages not routed to a queue have **no consumer delivery** to NACK; queue DLX does not automatically apply. To preserve unrouted messages, use an AE or an application-managed store/outbox.

## 16. When is `mandatory` not enough?

### 16.1. Destination queue exists, yet consumers are inactive

~~~text
Publisher -> Exchange -> Queue A (binding matched)
                              |
                              +-- consumers = 0
~~~

The publish routed into Queue A, so there is no `basic.return` merely for lack of consumers. Messages can sit waiting for a long time. Monitor `messages_ready`, consumer count, message age, and processing latency.

### 16.2. Consumer fails and NACKs

The message entered the queue and was delivered, after which the consumer threw an exception and sent `basic.nack`. That is a **consumer-side** error; the publisher does not receive a `basic.return` back for the same message because the consumer failed.

### 16.3. Message entered the queue, yet is not durable

A non-persistent message in a non-durable queue can be lost on broker restart. `mandatory=true` does not guarantee durable storage. Design appropriate queue types, durable queues, persistent delivery, publisher confirms, and HA.

### 16.4. Quorum queues still need monitoring

A message can be routed into a quorum queue, yet replication/leader issues or resource limits affect publisher confirm latency, NACKs, and availability. `mandatory` does not verify healthy replica counts, does not replace quorum reliability, and does not guarantee exactly-once.

### 16.5. Queue full or publisher blocked

RabbitMQ has memory/disk alarms and queue overflow policies. When a queue is full, the broker may respond with a **publisher NACK** or block the publisher from sending further depending on the situation. Return is not a catch-all signal for every queue rejection.

If the broker is in block/flow state, publishers may slow down or timeout before confirms arrive; applications need backpressure, timeouts, and bounded retries.

### 16.6. Connection lost between publish and callback

If the connection drops after sending `basic.publish` yet before receiving a return/confirm, the application cannot infer from silence whether the publish succeeded or failed. The outcome is **UNKNOWN**, not routed by default.

## 17. Role of `mandatory` in multi-queue systems

When an exchange routes a message to **multiple queues**, `mandatory` only flags the case where **no destination receives it under routing rules** (under applicable conditions).

Example:

~~~text
Publisher: routingKey=order.payment.failed

Topic exchange:
  Queue billing.events <- order.payment.*
  Queue audit.events   <- order.#
  Queue alerts.events  <- #.failed
~~~

All three queues match, so there is no return just because one queue has no consumer or one service's downstream failed. These are **three independent delivery/ack streams**.

### 17.1. When one queue overflows

Suppose `billing.events` is full with `overflow=reject-publish`, while the other two queues accept the message. The broker may emit a publisher NACK when one queue rejects the publish, even though other queues may have accepted copies.

**Never treat NACK as proof that no queue received the message**; retrying without idempotency can cause duplicate processing on queues that already accepted it. Nor does `mandatory` replace **per-queue** monitoring.

### 17.2. One publish, multiple consumers

Two consumers reading the **same queue** are typically competing consumers; how many consumers a queue has does not change the exchange's routing condition. Conversely, when each service has its own queue, one publish can enter multiple queues.

Understand the actual topology to determine publish reliability guarantees and possible failure modes.

## 18. Correlation with dead-lettering and retries

### 18.1. `basic.return` is not dead-lettering

~~~mermaid
flowchart LR
    P["Publisher"] --> E["Exchange"]
    E -->|"No destination queue,<br/>mandatory=true"| R["basic.return to publisher"]
    E -->|"Has destination queue"| Q["Work Queue"]
    Q --> C["Consumer"]
    C -->|"ACK"| OK["Completed"]
    C -->|"NACK requeue=false"| DLX["Dead-letter exchange<br/>if configured"]
    DLX --> DQ["DLQ"]
~~~

Two separate processing paths:

- **Return:** happens at the **publish/routing step**, before any queue consumer exists.
- **Dead-letter:** happens when **a message inside a queue** meets a dead-letter condition, such as rejection, TTL expiry, exceeding delivery limit, or max-length per the corresponding mechanism.

To capture events missing subscribers, an AE can be used; to handle messages consumers fail to process, use DLX/DLQ. Both may be necessary.

### 18.2. Retries can change the routing key

A message dead-lettered from a work queue to a DLX may retain its original routing key or use an overridden key via `x-dead-letter-routing-key`. When topology changes, check bindings at every hop.

`mandatory` on the **initial publish** cannot guarantee that subsequent internal dead-letter/republish hops will reach the intended queue. Monitor DLQs and retry routes separately.

### 18.3. Consumer idempotency remains required where needed

If a publisher sees a return, fixes topology, and resends, a consumer may receive the same logical event after system recovery. If a publisher misses a confirm due to network drop, resending can create duplicates even **without a return**. Therefore, use a stable event ID and consumer transactions/idempotency whenever side effects must not repeat.

## 19. Observing `basic.return` in operations

### 19.1. Application-side tracking

A reasonable set of logs/metrics:

| Metric | Meaning |
| --- | --- |
| `publisher_returns_total` by exchange/key/reason | Rate of unroutable messages |
| `publisher_confirms_ack_total` | Broker-confirmed publishes |
| `publisher_confirms_nack_total` | Broker-rejected confirms |
| `publisher_confirm_latency_ms` | Confirmation latency |
| `outstanding_publications` | Publishes awaiting feedback |
| `routing_unknown_total` | Undetermined outcomes due to disconnect/timeout |
| `consumer_ack_total`, `consumer_error_total` | Consumer-side verification |
| `queue_messages_ready`, `queue_messages_unacked` | Backlog and in-flight |
| `alternate_queue_depth` | Messages diverted to AE/monitoring queue |

These are **suggested application metric names**, not necessarily default RabbitMQ or Prometheus exporter names. Map them to your actual observability stack per environment.

### 19.2. Finding wrong topology in the Management UI

If the RabbitMQ Management Plugin is running at `http://localhost:15672`:

1. Open **Exchanges**, identify the exchange the publisher actually uses.
2. Check **Type**: direct, topic, fanout, headers.
3. Inspect **Bindings** to see which queues they target and their binding keys/arguments.
4. Check if the exchange has an **alternate exchange**.
5. Open **Queues and Streams**, verify destination queues exist and inspect Ready/Unacked/consumer counts.
6. Publish a test message in **lab**, set the exact routing key, and observe the queue outcome.
7. Cross-check app logs: returns, confirms, channel closes, vhost, and app instances.

The Management UI does not replace registering return callbacks in real publishers. If testing from the UI, verify the publish/mandatory options of your **exact UI/API version** rather than assuming it behaves identically to the Java Client.

### 19.3. Inspecting via CLI

With Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_exchanges name type durable
docker compose exec rabbitmq rabbitmqctl list_bindings source_name destination_name routing_key
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

If the application uses a virtual host other than `/`, pass the appropriate vhost when inspecting topology. These commands only observe config/state; they **do not trigger return callbacks on their own**. A real publisher must actually send a mandatory message to a route without destination queues.

## 20. Troubleshooting checklist for "publisher sees no messages"

An investigation sequence for incidents:

| Step | Question | Check |
| --- | --- | --- |
| 1 | Is the publisher connecting to the right broker/vhost? | Host, port, username, virtual host, TLS |
| 2 | Does the exchange exist? | Exchange name/type, `404 NOT_FOUND` channel errors |
| 3 | Does the routing key match the contract? | Case, dots, segment count, typos |
| 4 | Does the binding key/pattern match? | Direct exact, topic `*`/`#`, headers |
| 5 | Is there an alternate exchange? | AE and monitoring queue |
| 6 | Is `mandatory` actually enabled on publish? | Java overload or Spring template setting |
| 7 | Was a return callback registered before sending? | Java `addReturnListener`, Spring `ReturnsCallback` |
| 8 | Are publisher confirms enabled and ACK/NACK states checked? | Confirm listener/future, timeouts |
| 9 | Did the queue receive it and a consumer take it right away? | Ready, Unacked, consumer count, ACK rate |
| 10 | Does the queue have TTL, overflow, DLX, or resource alarms? | Policies, broker logs, queue metrics |
| 11 | Were duplicate messages created on retry? | Event ID, outbox, processed-event records |
| 12 | Did reconfiguration or restart invalidate callbacks? | Connection/channel lifecycle and framework recovery |

Do not conclude that "no return" on a publisher means the message reached its business target. It could be due to **`mandatory` being off**, **an AE catching it**, **missing callback registration**, or **a dropped connection**.

## 21. Controlled hands-on lab

The goal is to create three distinct cases—**routable**, **unroutable mandatory**, and **unroutable non-mandatory**—on a lab broker.

### 21.1. Preparation

- RabbitMQ running via Docker/Compose with AMQP port `5672` and Management UI `15672`.
- Java Client or Spring Boot connecting with a lab user having declare/bind/publish permissions.
- Exchange `lab.mandatory.events` of type **direct**.
- Durable queue `lab.mandatory.orders`.
- Binding `lab.mandatory.events --[order.created]--> lab.mandatory.orders`.
- Verify **no AE** and **no `order.unknown` binding** on the lab exchange.

### 21.2. Experiment table

| Case | Routing key | `mandatory` | Prediction | Publisher confirm |
| --- | --- | :---: | --- | --- |
| A | `order.created` | `true` | Message enters queue, **no return** | May ACK |
| B | `order.unknown` | `true` | Message **returns**, usually `312 NO_ROUTE` | Can still ACK |
| C | `order.unknown` | `false` | Not routed, **no return** | Can still ACK |
| D | `order.created` | `false` | Message enters queue | May ACK |

Predictions assume a stable broker, no resource errors, queue/binding present, confirm mode enabled, and no AE. If NACKs or exceptions appear, investigate their separate cause.

### 21.3. Steps

1. Run `MandatoryReturnLab`; record event IDs, return codes, and confirm feedback.
2. Inspect `lab.mandatory.orders`: message `evt-good` enters the queue; message `evt-unknown` does not enter this queue.
3. Change the publish call for `order.unknown` to `mandatory=false`; rerun in the lab and verify the callback receives no return for that publish.
4. Add an `order.unknown` binding to **another lab queue**; rerun with `mandatory=true` and confirm no return occurs once a path exists.
5. Use another topic exchange and pattern `order.#`; verify key `order.unknown` matches if the same exchange has this binding.
6. Add an alternate exchange and monitoring queue in the lab environment; observe returned messages change and messages entering the alternate queue.
7. Stop the consumer while keeping queue/binding intact: confirm publishes **do not return just because no consumer is active**.
8. Inspect metrics/CLI; record the differences among return, confirm, and consumer ACK.

**Do not test message loss, purge, queue deletion, or binding edits on a production broker.** When testing durability, use a dedicated lab vhost/queue under controlled conditions.

### 21.4. Observation sheet

| Test | Exchange | Routing key | Mandatory | Return code | Confirm | Receiving queue |
| --- | --- | --- | :---: | --- | --- | --- |
| A | `lab.mandatory.events` | `order.created` | true | … | … | … |
| B | `lab.mandatory.events` | `order.unknown` | true | … | … | … |
| C | `lab.mandatory.events` | `order.unknown` | false | … | … | … |
| D | `lab.mandatory.events` | `order.created` | false | … | … | … |

Record **actual results**, especially if an AE or other bindings cause outcomes to differ from predictions.

## 22. Real-world design scenarios

### Scenario A — Critical command must not "vanish"

Order Service emits `inventory.reserve` and Inventory Worker must receive it. If the publisher uses `mandatory=false`, a binding error can prevent the message from reaching the queue.

**Recommended design:** durable queue with pre-declared topology, `mandatory=true`, publisher returns, confirms, outbox, and consumer idempotency. Return errors/alerts or move the task into a needs-attention state on `NO_ROUTE`; do not retry infinitely with the same wrong key.

### Scenario B — Notification event with no subscribers

An event `catalog.viewed` may have no subscribed service in some test environments.

**Recommended design:** clarify that having no subscribers is valid; mandatory return may not be required for every event, or it can be captured via AE depending on observability needs. Do not treat every `NO_ROUTE` as severe an incident as losing a payment command.

### Scenario C — Service just migrated topology

The publisher switched from `order.created` to `order.v2.created`, but the new binding has not been deployed yet. New messages are returned.

**Recommended design:** deploy **consumers and new bindings first**, switch publishers in a controlled way, and keep old paths until legacy producers/retries drain. Monitor returned message counts right after rollout and prepare a rollback.

### Scenario D — Quorum queue is full

Events route validly to a quorum queue, yet the queue is overloaded or hitting length limits.

**Recommended design:** watch publisher NACKs, queue overflow, disk/memory alarms, and confirm latency. `mandatory` does not indicate all replicas/consumers are healthy and does not replace capacity planning.

### Scenario E — Message failing consumer is dead-lettered

The consumer receives `order.payment.failed` and NACKs with `requeue=false`. The message moves to the DLX/error queue if configured.

**Recommended design:** monitor the DLQ, retry limits, and consumer idempotency. Do not expect the publisher to receive `basic.return` for business errors that occurred after delivery.

## 23. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "`mandatory=true` guarantees the consumer processes the message." | Only assists in detecting unroutable publishes |
| "`basic.return` is an exception thrown by `basicPublish`." | Usually an **asynchronous callback** |
| "If a message returns, the publisher confirm must NACK." | The broker can still send **ACK** for a returned publish |
| "No return guarantees it reached the right queue." | There may be an AE, missing callback, lost connection, or routing to another queue |
| "A queue with 0 consumers causes a return." | The queue is still a valid routing destination |
| "Publishing to a non-existent exchange returns `312 NO_ROUTE`." | Usually a `404 NOT_FOUND` channel error |
| "`basic.return` is a consumer NACK." | Two mechanisms on completely opposite sides |
| "Returns automatically put messages into a DLQ." | Queue DLX does not automatically apply to unroutable publishes |
| "Turning on `publisher-returns` in Spring is enough." | Also requires mandatory and proper callback/handling |
| "Publisher confirm ACK means no need to track returns." | ACK can accompany a return |
| "Immediately retrying every return is safe." | Wrong keys/topology rarely self-heal; easily creates loops |
| "Quorum queue replication makes mandatory unnecessary." | Routing and queue durability are two distinct concerns |
| "NACK always means no queue received it." | With fanout/overflow, some queues may have received it |
| "Returns include the confirm sequence number." | Returns do not directly carry the publisher confirm sequence number |
| "Logging the full body in return callback is harmless." | Risks PII/secret exposure, memory/log overhead, and large payloads |

## 24. Self-check questions and checklist

### 24.1. Questions

1. Does `mandatory` belong to `AMQP.BasicProperties` or is it a parameter of `basic.publish`?
2. When does RabbitMQ send `basic.return`? Why is an offline consumer not a return condition?
3. Why can a message receive **RETURNED** and **publisher confirm ACK** at the same time?
4. How does `312 NO_ROUTE` differ from `404 NOT_FOUND`?
5. If an exchange has an alternate exchange, why does no return not prove the message entered the business queue?
6. On a direct exchange with key `order.created` and binding `order.*`, is that treated as a wildcard match?
7. In Spring Boot, which settings must be enabled to receive publisher returns?
8. With multiple in-flight messages, how do you correlate returns with publish records and confirms?
9. If a publisher times out after sending, can you confirm the message was not routed?
10. Why do returns not automatically enter a consumer's dead-letter queue?
11. How can `reject-publish` queue overflow affect confirms differently from returns?
12. If a critical command returns repeatedly, what should the system do besides retrying?
13. When rolling out a routing key change, what should the deployment order be across publisher, binding, and consumer?
14. Why should metadata from returned messages be logged selectively?

### 24.2. Production checklist

- [ ] Classified which events/commands require **unroutable detection**.
- [ ] Exchanges, queues, bindings, and virtual hosts are declared consistently.
- [ ] For publishes requiring route checks, `mandatory=true` is enabled.
- [ ] Java Client or Spring AMQP has registered a **return callback** before sending.
- [ ] Publisher confirms are enabled when broker acceptance outcomes are needed.
- [ ] Stable **`messageId`/`correlationId`** exists per logical event.
- [ ] Separate state tracking exists for **returned**, **confirmed**, and **unknown**.
- [ ] Accounted for **alternate exchanges** and monitoring queues.
- [ ] **Distinct** handling policies exist for `NO_ROUTE`, NACK, and timeouts.
- [ ] Publisher never triggers infinite retry loops inside callbacks.
- [ ] Consumers have ACK/NACK, idempotency, and appropriate DLQ/retries.
- [ ] Tested **no-consumer**, queue overflow, and broker alarm scenarios.
- [ ] Metrics exist for returns/confirm latency/queue backlog/consumer failures.
- [ ] No secrets or PII payloads are logged.
- [ ] Tested routing success, `NO_ROUTE`, AE, and interrupted connections in a lab.
- [ ] Rollback path exists if binding/routing key changes spike returns.

## 25. Conclusion

In RabbitMQ AMQP 0-9-1:

- **`mandatory=false`**: unroutable messages may be dropped by the broker without the publisher receiving a returned message.
- **`mandatory=true`**: the broker can return messages **with no destination queue** via **`basic.return`**, typically with code `312 NO_ROUTE`.
- **`basic.return`** is a **routing** signal to the publisher, distinct from publisher confirms and consumer acknowledgements.
- **Publisher confirm ACK** can still accompany a return; observe both.
- **Alternate exchanges** can capture messages the primary exchange fails to route, so absence of a return **does not prove** arrival at the right business queue.
- **Full queues, consumer failures, DLX, quorum replication, and connection drops** are separate concerns requiring dedicated monitoring and recovery mechanisms.

A reliable publisher system coordinates **mandatory returns, publisher confirms, accurate topology, correlation, outbox/idempotency, and observability**. Whether using the Java Client or Spring AMQP, the key is not just flipping a flag, but understanding **what a response proves and what it does not**.

### References

- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
