# Dead-letter exchange, dead-letter queue, and routing key in Spring AMQP

A service receiving `order.created` events from RabbitMQ may encounter malformed messages, downstream system failures, expired messages, or queue limit overflows. If you simply use `@RabbitListener` and catch every exception with `try/catch`, the application can **lose messages, loop infinitely, or have no visibility into where failed data resides**.

RabbitMQ provides **dead-lettering**: moving a message out of a source queue to a **dead-letter exchange (DLX)** when a qualifying reason occurs. From the DLX, the broker uses **routing keys and bindings** to route the message to one or more target queues. A queue dedicated to storing and investigating failed messages is commonly called a **dead-letter queue (DLQ)**.

In the **Dead-letter and delayed messages** chapter, this lesson focuses on these three concepts and their relationships, combining Spring AMQP (`RabbitTemplate`, `@RabbitListener`, exchange–queue–binding), ACK/NACK, retry, TTL, business transactions, and observability to design reliable asynchronous processing.

After this lesson, you will be able to:

- Distinguish that a **DLX is an exchange**, a **DLQ is a queue**, and a **dead-letter routing key is a routing key**; do not treat them as the same resource.
- List the cases where RabbitMQ dead-letters a message and the cases where it **does not** automatically dead-letter.
- Configure `x-dead-letter-exchange` and `x-dead-letter-routing-key` using `QueueBuilder` or a RabbitMQ policy.
- Write a complete Spring AMQP example with a main queue, DLX, DLQ, bindings, publisher, and listener.
- Inspect messages in the DLQ, read `x-death` metadata, distinguish error isolation from delayed retry, and recognize data-delivery guarantees and limits during dead-lettering.

## 1. Understanding DLX, DLQ, and routing key

A normal event flow:

```mermaid
flowchart LR
    P["Order Publisher<br/>RabbitTemplate"] -->|"basic.publish<br/>key=order.created"| X["orders.events<br/>Topic exchange"]
    X -->|"binding=order.created"| Q["orders.processing<br/>Main queue"]
    Q --> C["Order Consumer<br/>@RabbitListener"]
```

When the consumer cannot process the message and the broker decides to dead-letter it:

```mermaid
flowchart LR
    Q["orders.processing<br/>Main queue"] -->|"reject/nack requeue=false<br/>or other reason"| X["orders.dlx<br/>Dead-letter exchange"]
    X -->|"routing key=order.failed<br/>binding=order.failed"| D["orders.processing.dlq<br/>Dead-letter queue"]
    D --> O["Operations / tooling<br/>investigation and replay"]
```

Three completely distinct roles:

| Component | RabbitMQ Nature | What does it do? | Example |
| --- | --- | --- | --- |
| **DLX** | Standard exchange: direct, topic, fanout, headers... | Receives messages dead-lettered by the broker from a source queue and performs **re-routing** | `orders.dlx`, type `direct` |
| **DLQ** | Standard queue, used as an error store | Holds messages for later processing, alerting, or investigation | `orders.processing.dlq` |
| **Dead-letter routing key** | Routing key attached when republishing from the source queue to the DLX | Evaluated by the DLX alongside bindings to select target queues | `order.failed` |
| **Binding** | Exchange → queue relationship | Defines which DLQs the DLX can route messages to | `orders.dlx --order.failed--> orders.processing.dlq` |
| **Dead-letter source** | Main queue | Sets a reference to the DLX and optionally overrides the routing key | `orders.processing` |

**There is no special exchange type called "dead-letter exchange."** A direct/topic exchange becomes a DLX because another queue declares it as its dead-letter target. Similarly, a DLQ is not a special protocol-level queue; it is a design role.

### 1.1. Do you need to follow DLX/DLQ naming conventions?

RabbitMQ does not require names to contain `dlx` or `dlq`. However, clear naming helps operations, for example:

```text
orders.events                # business exchange
orders.processing            # event consumption queue
orders.dlx                   # dead-letter exchange
orders.processing.dlq        # quarantine queue for orders.processing
order.created                # business routing key
order.failed                 # dead-letter routing key
```

Names and routing rules must be consistent within the **same virtual host**. An `orders.dlx` exchange in vhost `/` cannot be used directly by a queue in vhost `/orders`.

## 2. When does RabbitMQ dead-letter a message?

Dead-lettering is an action where **the broker removes a message from a queue and republishes it to the DLX** according to queue configuration. It is not an arbitrary action triggered by `RabbitTemplate` on the publisher side.

Typical reasons:

| Reason | Condition | Notes |
| --- | --- | --- |
| **Consumer reject** | `basic.reject(deliveryTag, requeue=false)` | The message is rejected and not put back on the original queue |
| **Consumer NACK** | `basic.nack(deliveryTag, multiple, requeue=false)` | Can apply to one or multiple deliveries depending on `multiple` |
| **Message TTL expired** | The message exceeds the queue TTL or per-message TTL | The broker dead-letters when processing expiration per queue rules |
| **Queue length limit exceeded** | Length/bytes limit and overflow policy result in dropping the message | Exact behavior depends on the overflow setting and queue type |
| **Quorum queue delivery limit exceeded** | Failed delivery count exceeds the quorum queue delivery limit | Depends on RabbitMQ configuration/version and delivery counting |

Not all overload rejection mechanisms produce dead-letters; for instance, the **reject-publish** overflow policy has different semantics from **drop-head**. Always check the actual queue type and policy.

### 2.1. Situations that do not automatically dead-letter

- Consumer sends `basic.ack`: the broker considers the delivery complete and **does not** send it to the DLX.
- Consumer sends `basic.nack(..., requeue=true)`: the message is requested back on the queue and **does not** go to the DLX for that NACK reason.
- Publisher sends to a non-existent exchange: the broker may return `404 NOT_FOUND` and close the channel; **there is no source queue to dead-letter from**.
- Publisher sends to a valid exchange with no matching binding: `basic.return` may occur if `mandatory=true`, which is **not** dead-lettering from a queue.
- Listener throws an exception while the container is retrying locally: the broker may not have received reject/NACK yet; the message may remain unacked.
- A failed message is caught by the application and **returns normally** in an AUTO listener: the container may ACK, causing the message **not to enter the DLQ**.

**Key takeaway:** A Java exception is only a signal to Spring. For the broker to dead-letter due to a consumer failure, there must ultimately be a **reject/NACK without requeue**, the source queue must have a valid DLX, and the DLX must have an appropriate route.

### 2.2. Illustrating the reject flow

```mermaid
sequenceDiagram
    participant B as RabbitMQ broker
    participant Q as orders.processing
    participant C as Spring @RabbitListener
    participant X as orders.dlx
    participant D as orders.processing.dlq
    B->>C: Deliver message, await ACK
    C-->>B: Reject/NACK requeue=false
    B->>Q: Remove from source queue per rules
    Q->>X: Dead-letter publish with routing key
    X->>D: Route via binding order.failed
    Note over B,D: Only works if DLX and binding match
```

The diagram above describes logical behavior. **The consumer does not directly call `RabbitTemplate.send(...)` to the DLQ**; the broker handles moving the message through the DLX. Having the application manually republish a message to another queue is a different pattern with its own failure windows and confirmation strategy.

## 3. Which routing key is used during dead-lettering?

This is the most commonly misconfigured part.

### 3.1. With x-dead-letter-routing-key: using the override key

The source queue can carry the following properties:

```text
x-dead-letter-exchange    = orders.dlx
x-dead-letter-routing-key = order.failed
```

When dead-lettering, the broker republishes to `orders.dlx` with routing key `order.failed` (overriding the original routing key for that dead-letter routing step).

If `orders.dlx` is a **direct exchange**, routing to the DLQ requires a binding:

```text
orders.dlx (direct)
  -- binding order.failed -->
orders.processing.dlq
```

Example:

```text
Original publish:
  exchange = orders.events
  routingKey = order.created
  -> orders.processing

Dead-letter:
  exchange = orders.dlx
  routingKey = order.failed         # overridden by source queue
  -> orders.processing.dlq
```

Setting `x-dead-letter-routing-key` on the **source queue** does not automatically create a binding on the DLX. You must declare or provision this binding separately.

### 3.2. Without x-dead-letter-routing-key: keeping the original routing key

If the queue only has:

```text
x-dead-letter-exchange = orders.dlx
# x-dead-letter-routing-key not set
```

RabbitMQ uses the message's **original routing key** when republishing to the DLX; if a message had multiple routing keys (for example via CC headers), the broker may use the relevant original routing keys.

Assuming the original message used `order.created`, for a **direct DLX** to route it, you must bind the DLQ with `order.created`, not `order.failed`:

```text
orders.dlx (direct)
  -- binding order.created -->
orders.processing.dlq
```

### 3.3. Routing via direct, topic, and fanout

| DLX Type | How routing key is used | Best suited for |
| --- | --- | --- |
| **Direct** | Binding key must exactly match the routing key published to the DLX | A single specific error path; easy to understand |
| **Topic** | Uses `*` or `#` patterns matching the routing key | Multiple event types, multiple error groups/queues |
| **Fanout** | Ignores routing key; broadcasts to all bound queues | Multi-destination distribution; be careful of message duplication |
| **Headers** | Routes according to headers exchange binding arguments | Only when there is an explicit header-based routing contract |

If the DLX cannot route to any queue, the message **does not magically appear in a DLQ**. A `fanout` exchange can route to multiple queues; a dead-lettered message does not necessarily have only one destination.

### 3.4. Routing key fields are not interchangeable

| Key | Where is it set? | Effect |
| --- | --- | --- |
| Business routing key | `RabbitTemplate.send(exchange, routingKey, message)` argument | Routes from the original exchange to the source queue |
| `x-dead-letter-routing-key` | **Source queue** (argument or policy) | Chooses the routing key when the broker dead-letters to the DLX |
| DLQ binding key | Binding between **DLX and DLQ** | Determines whether the dead-lettered message reaches the DLQ |
| Received routing key | Delivery metadata at the listener | Observes the route on receipt; does not fix topology |

You cannot set an ordinary message header named `x-dead-letter-routing-key` and expect the broker to change a queue's DLX routing. This is a **queue** configuration, not an arbitrary application header.

## 4. Configuring DLX via queue arguments or RabbitMQ policy

RabbitMQ supports configuring the dead-letter exchange and dead-letter routing key on a queue via **optional arguments** (x-arguments) or a **policy**.

### 4.1. Queue arguments

Standard AMQP argument names in examples:

```text
x-dead-letter-exchange
x-dead-letter-routing-key
```

Set at queue declaration time. When a queue already exists with a different configuration, redeclaring the same name with non-equivalent arguments can cause `PRECONDITION_FAILED` and close the channel.

In Spring AMQP, `QueueBuilder` provides helper methods:

```java
Queue processingQueue = QueueBuilder.durable("orders.processing")
        .deadLetterExchange("orders.dlx")
        .deadLetterRoutingKey("order.failed")
        .build();
```

This is suitable for demonstrations or when the topology is owned by the application. However, in production where DLX policies may need to change over time, hard-coding x-arguments makes changes require more migration effort.

### 4.2. Policy: operational flexibility

RabbitMQ recommends using a policy for DLX when possible, because policies can generally be updated without redeclaring queues or modifying source code.

Example **in a POSIX shell** (only use when the broker has vhost `/orders` and the user has admin privileges):

```bash
rabbitmqctl set_policy -p /orders \
  --apply-to queues \
  orders-processing-dlx '^orders\.processing$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"order.failed"}'
```

Meaning:

- `orders-processing-dlx` is the **policy name**.
- `^orders\.processing$` is the regex selecting the `orders.processing` queue.
- `dead-letter-exchange` and `dead-letter-routing-key` in the JSON policy define the DLX/routing key.
- `--apply-to queues` scopes the policy to queues.

Before using this policy, make sure **no hard-coded x-dead-letter-* arguments** conflict with your intent on the target queue: when both x-arguments and a user policy are set, **client x-arguments take precedence over the policy**. You cannot assume changing a policy will override hard-coded queue arguments.

Additionally, a policy only sets the target; **it does not create `orders.dlx` or the DLQ queue/binding**; those resources still need to be provisioned.

### 4.3. Which option should you choose?

| Context | Recommendation |
| --- | --- |
| Lessons / small apps declaring full topology | Use `QueueBuilder` to make relationships explicit |
| Large systems operating many services | Use RabbitMQ policies when DLX needs flexible updates |
| Queue already holds data and hard-coded arguments must change | Plan a migration; do not delete queues arbitrarily |
| Multiple queues sharing an error group | Use a regex-matched policy and verify the actual scope |
| Both policy and x-arguments are present | Check precedence order to avoid duplicate/conflicting configuration |

## 5. End-to-end Spring AMQP example: routing errors to a DLQ

The example consists of a **business topic exchange**, a **source queue**, a **direct DLX**, a **DLQ**, and two bindings.

### 5.1. Concrete topology diagram

```mermaid
flowchart TB
    PUB["RabbitTemplate<br/>OrderPublisher"] -->|"order.created"| E["orders.events<br/>topic"]
    E -->|"binding=order.created"| Q["orders.processing<br/>durable"]
    Q --> L["@RabbitListener<br/>OrderConsumer"]
    L -->|"success, AUTO"| ACK["ACK"]
    L -->|"non-retryable error<br/>reject requeue=false"| DLX["orders.dlx<br/>direct"]
    DLX -->|"binding=order.failed"| DLQ["orders.processing.dlq<br/>durable"]
```

Names used consistently in the code:

```text
Business exchange : orders.events
Business key      : order.created
Main queue        : orders.processing

Dead-letter exchange  : orders.dlx
Dead-letter key       : order.failed
Dead-letter queue     : orders.processing.dlq
```

### 5.2. Declaring exchanges, queues, and bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderDlqTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String ROUTING_KEY = "order.created";
    public static final String MAIN_QUEUE = "orders.processing";
    public static final String DLX = "orders.dlx";
    public static final String DEAD_LETTER_KEY = "order.failed";
    public static final String DLQ = "orders.processing.dlq";

    @Bean
    public TopicExchange ordersExchange() {
        return ExchangeBuilder.topicExchange(EXCHANGE)
                .durable(true).build();
    }

    @Bean
    public DirectExchange ordersDeadLetterExchange() {
        return ExchangeBuilder.directExchange(DLX)
                .durable(true).build();
    }

    @Bean
    public Queue ordersProcessingQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DEAD_LETTER_KEY)
                .build();
    }

    @Bean
    public Queue ordersDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    public Binding ordersBinding(
            @Qualifier("ordersProcessingQueue") Queue queue,
            @Qualifier("ordersExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(ROUTING_KEY);
    }

    @Bean
    public Binding ordersDeadLetterBinding(
            @Qualifier("ordersDeadLetterQueue") Queue queue,
            @Qualifier("ordersDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with(DEAD_LETTER_KEY);
    }
}
```

Points to read carefully:

1. `ordersProcessingQueue()` is the **source queue**; the two `deadLetter...` methods set **arguments on the source queue**.
2. `ordersDeadLetterExchange()` only creates the exchange; it does not know which queue to route to by itself.
3. `ordersDeadLetterQueue()` creates a standard queue dedicated to errors.
4. `ordersDeadLetterBinding()` connects the DLX to the DLQ with key `order.failed`.
5. The `@Bean` definitions only describe the topology in Java; they are declared on RabbitMQ when `RabbitAdmin` or an appropriate provisioning system runs on the **right virtual host** with sufficient permissions.

**Do not simultaneously deploy the policy in section 4.2 alongside the hard-coded queue arguments in this example unless you understand precedence.** Treat them as two alternative configuration approaches.

### 5.3. Spring Boot RabbitMQ configuration

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        default-requeue-rejected: false
```

The `/orders` vhost must be created beforehand and the user must have appropriate permissions. In production, manage credentials using secrets/env variables—never commit real passwords to the repository.

### 5.4. Publisher sending normal messages

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventId, String orderId) {
        Message message = MessageBuilder
                .withBody(orderId.getBytes(StandardCharsets.UTF_8))
                .setMessageId(eventId)
                .setType("order.created")
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setContentEncoding("UTF-8")
                .setDeliveryMode(MessageDeliveryMode.PERSISTENT)
                .build();

        rabbitTemplate.send(
                OrderDlqTopology.EXCHANGE,
                OrderDlqTopology.ROUTING_KEY,
                message);
    }
}
```

The publisher specifies the **business routing key** `order.created`. It **does not send to the DLX** and does not set a dead-letter key on the message. Only when the consumer rejects a message from the source queue does RabbitMQ use `order.failed` per the queue configuration.

`RabbitTemplate.send(...)` completing without throwing an exception **does not prove** that the publisher received a confirm or that the consumer processed the message. For critical business flows, handle publisher confirms/returns separately; DLX does not replace sender-side signals.

### 5.5. @RabbitListener failing so the container rejects

This listener example receives a `Message` and simulates a rule requiring valid orders to start with `ORD-`.

```java
import java.nio.charset.StandardCharsets;

import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(queues = OrderDlqTopology.MAIN_QUEUE)
    public void onMessage(Message message) {
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);
        String eventId = message.getMessageProperties().getMessageId();

        if (eventId == null || eventId.isBlank()
                || orderId.isBlank()
                || !orderId.startsWith("ORD-")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order event; reject without requeue");
        }

        // In practice: check if eventId was already processed,
        // apply business logic, and commit before completing the listener.
        System.out.printf(
                "Processed eventId=%s orderId=%s%n",
                eventId, orderId);
    }
}
```

Assuming the listener container uses Spring's `AcknowledgeMode.AUTO`:

- When the handler finishes normally, the container sends a consumer ACK → does not go to the DLQ.
- When the handler throws `AmqpRejectAndDontRequeueException`, the container instructs a reject without requeue → RabbitMQ dead-letters if the queue has a matching DLX/binding.
- When the listener returns normally after **swallowing an exception**, the container may ACK even though the business logic actually failed.
- When an error handler, advice/retry, or ACK mode is configured differently, verify behavior against the actual listener factory.

In this example, `default-requeue-rejected: false` is set, so other terminal errors may also be rejected without requeue. This is suitable for testing, **not a substitute for retry design on transient errors** in production.

### 5.6. Reading from the DLQ to investigate, without infinite auto-replay

You can create a separate listener on the DLQ to inspect metadata and record status; however, if you do not want to lose messages needed for investigation, **do not register an AUTO `@RabbitListener` on the DLQ that merely logs and returns**. It would ACK and remove the messages from the DLQ.

In test environments, you can use the Management UI or admin tools to inspect queued messages. In production, establish an operations-controlled quarantine, retention, and replay workflow.

To read `x-death` from a dead-lettered message, metadata inspection code can look like:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;

public final class DeadLetterMetadata {

    public static void inspect(Message message) {
        MessageProperties props = message.getMessageProperties();

        System.out.println("messageId=" + props.getMessageId());
        System.out.println("receivedExchange=" + props.getReceivedExchange());
        System.out.println("receivedKey=" + props.getReceivedRoutingKey());
        System.out.println("x-death=" + props.getHeaders().get("x-death"));
    }
}
```

The snippet above **does not declare a listener** and does not ACK messages. It simply illustrates the fields to inspect. When using `@RabbitListener` on a DLQ, clearly define **when to ACK** and where failed messages are persisted.

## 6. x-death and dead-letter traces

RabbitMQ can add headers describing dead-letter history when moving a message from a source queue. The most notable header is **`x-death`**.

### 6.1. What data can appear?

Depending on broker semantics and version, `x-death` entries may include:

| Field | Meaning |
| --- | --- |
| `queue` | Name of the queue where the message was dead-lettered |
| `reason` | Cause such as `rejected`, `expired`, `maxlen`, `delivery_limit` |
| `count` | Number of times dead-lettered, grouped by the corresponding queue and reason |
| `exchange` | Exchange involved when the message entered the queue prior to dead-lettering |
| `routing-keys` | Routing keys associated with the message |
| `time` / timestamp history | Timing metadata depending on version/format |

Fields like `x-first-death-exchange`, `x-first-death-queue`, `x-first-death-reason`, or latest dead-letter details can aid tracing in supporting versions.

**Illustrative** structure example (not mandatory output for every RabbitMQ version):

```text
headers:
  x-first-death-queue: orders.processing
  x-first-death-reason: rejected
  x-death:
    - queue: orders.processing
      reason: rejected
      count: 1
      exchange: orders.events
      routing-keys:
        - order.created
```

`x-death` may be **aggregated/updated** rather than adding a separate entry each time a message passes through a retry loop. When a program **creates a new message and republishes it manually**, this history may not fully reflect all business retry attempts.

### 6.2. What you should not infer from x-death

- Do not use `x-death.count` as the **single source of truth** for a retry budget if the pipeline includes manual republishes, migrations, or multiple queues.
- Do not assume client-sent headers can be blindly trusted; application metadata and broker metadata must be evaluated within their proper trust boundaries.
- Do not treat `reason=expired` as proof that the listener ran and failed: a message can expire **before ever being consumed**.
- Do not use `receivedRoutingKey` as a substitute for the **original routing key** without checking whether a DLX override occurred.
- Do not treat a message sitting in a DLQ as "fixed"; it has only been **moved for management**.

A good observability practice combines a **stable event ID**, source queue, reason, timestamp, routing key, application retry count, and business processing state.

## 7. How does dead-lettering differ from delayed retry?

A **DLQ** is typically for messages needing investigation or manual replay. A **retry queue** is typically for messages expected to **return for processing after a waiting period**. Both can use a DLX, but their purposes and lifecycles differ.

| Property | DLQ for error isolation | Retry queue for delay |
| --- | --- | --- |
| Purpose | Hold failed messages for investigation/remediation | Hold messages temporarily before the next attempt |
| Automatically returns to source queue? | No, unless a replay flow is designed | Yes, via TTL + DLX and bindings |
| What does TTL expiration mean? | Possibly a retention policy or deletion/forwarding | Triggers dead-lettering back to the processing exchange |
| Primary observability focus | Error count, reason, age, backlog | Delay, attempt, throughput, loops |
| Risks | Unbounded DLQ growth; accidental read-and-ACK | Infinite loops, retry storms, head-of-line blocking |

### 7.1. Example of delaying with queue TTL and DLX

One way to build a **30-second retry** is to create a queue `orders.retry.30s` with a TTL, using `orders.events` as its DLX to send the message back to the source queue after expiration.

```mermaid
flowchart LR
    MAIN["orders.processing"] -->|"classified<br/>transient error"| RETRY["orders.retry.30s<br/>TTL = 30000ms"]
    RETRY -->|"expired -> DLX orders.events<br/>routingKey=order.created"| MAIN
    MAIN -->|"retry budget exhausted"| FINAL["orders.processing.dlq"]
```

Retry queue example:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

// Just the retry resource within a complete configuration;
// does not replace the queue/DLX/DLQ in section 5.
Queue delayedRetryQueue = QueueBuilder.durable("orders.retry.30s")
        .ttl(30_000)
        .deadLetterExchange("orders.events")
        .deadLetterRoutingKey("order.created")
        .build();
```

**Important point:** Creating this queue alone **is not enough**. You still need a route to send transient-error messages from the consumer/main queue **to the retry queue**, plus a mechanism to track the **attempt count**. If the main queue always dead-letters straight to `orders.dlx` and the final DLQ as in section 5, messages will **not automatically jump to `orders.retry.30s`**. Retry topology must be designed consistently from the start.

Common retry strategies include classifying errors in the consumer, using tiered delay retry exchanges/queues, or persisting durable job state for a scheduled worker to replay. Each approach has different confirm/ACK boundaries.

### 7.2. TTL is not a per-message precision timer

RabbitMQ may only detect or remove an expired message according to queue/head-of-queue processing mechanics. In designs mixing different TTLs on the same queue, short-TTL messages can be **blocked behind long-TTL messages**, causing dead-lettering to happen later than expected.

Therefore:

- Do not use TTL + DLX as a *millisecond-accurate* timer guarantee.
- If you need stable tiered delays, consider separate retry queues per time bucket.
- If you require precise scheduling or high-volume timers, evaluate a dedicated scheduler solution.
- For retries, always enforce an **attempt limit** to avoid an infinite loop from the DLX back to the main queue.

### 7.3. Do not confuse dead-lettering with publisher retry

Publisher retry is a **new send attempt** after a publish/confirm error. Dead-lettering is the broker **moving a message already in a queue** to another exchange. Broker redelivery from a consumer NACK with requeue or lost ACK is yet another behavior.

```text
Publisher resend      -> another basic.publish from the producer
Consumer local retry  -> re-invoking the handler (usually same delivery)
Consumer requeue      -> broker redelivers the message on the queue
Dead-letter           -> broker republishes from source queue to DLX
DLQ manual replay     -> new publish operation per operational workflow
```

Distinguishing these flows helps you set event IDs and retry counters accurately, avoiding unexpected side-effect duplication.

## 8. Reliability risks when dead-lettering

### 8.1. Non-existent DLX or unrouted messages

A source queue can declare a DLX name, but if that exchange **does not exist at the moment the broker dead-letters**, RabbitMQ cannot route the message to the DLX as expected. Likewise, an existing DLX with no matching binding can cause messages to go to no queue.

Therefore, you should:

1. Declare the DLX and DLQ before processing messages that need protection.
2. Verify bindings from the DLX to the DLQ.
3. Configure required read/write/configure permissions; when declaring a queue with a DLX, RabbitMQ may check permissions on both the source queue and the DLX.
4. Test broker restart/failover scenarios, auto-delete exchanges, or policy changes.
5. Monitor dead-letter counts and queue depth rather than only checking that the main queue is empty.

**An empty main queue does not prove every message was processed successfully.** They may have been ACKed, dead-lettered, expired by TTL, or dropped due to misconfiguration.

### 8.2. Default dead-lettering is not an end-to-end transaction

In many RabbitMQ configurations, dead-lettering from a source queue to a DLX **does not provide internal publish confirmation guarantees equivalent to end-to-end publisher confirms**. Failures during message transfer can lead to message loss depending on the queue type and dead-letter strategy.

For **quorum queues**, RabbitMQ provides **at-least-once dead-lettering** in supported versions/configurations; you must configure appropriate conditions such as the dead-letter strategy, overflow behavior, and target queue characteristics per broker documentation. Do not assume simply switching from classic to quorum makes all dead-lettering safely confirmed.

Trade-offs to understand:

- More reliable dead-lettering can require extra internal resources/metadata and hold source messages until confirmed.
- If the DLX/destination is unavailable, retained messages can build up a backlog on the source queue.
- No single setting turns publish, DLX, consumer side effects, and DB writes into an **atomic transaction**.

For critical business flows, combine **publisher confirms**, **consumer ACKs**, **idempotency**, and durable state persistence; monitor both the DLQ and the source queue.

### 8.3. Dead-letter cycles and hot retry loops

Misconfiguration can create a cycle:

```text
orders.processing -> orders.retry -> orders.processing -> ...
```

If failures persist, messages loop continuously; latency rises, and broker and downstream resources are consumed. RabbitMQ has certain cycle-detection mechanisms under specific conditions, but they cannot replace an application-designed **retry budget and final DLQ path**.

Do not assume the broker automatically caps every message at exactly N attempts across all queue types. If a quorum delivery limit is configured, understand that it is a separate mechanism from your retry topology's attempt count.

### 8.4. Replaying from the DLQ can create duplicates

When an operational tool reads the DLQ and republishes to `orders.events`:

- The publisher confirm may be lost after the broker already received the message.
- The original message in the DLQ may be ACKed too early.
- The event may have already produced a business side effect before failing previously.
- A duplicate may have already been replayed in another run.

Hence you need a **stable event ID**, replay history, attempt limits, and consumer idempotency. If code republishes from the DLQ itself, confirm the new copy was accepted/routed by the broker before deleting or ACKing the old one; even then, a duplicate window still exists when outcomes are uncertain.

## 9. End-to-end verification practice

Use RabbitMQ in the `/orders` test vhost with the topology from section 5. Never intentionally drop messages or delete queues in production.

### 9.1. Inspecting topology

On a RabbitMQ host with admin privileges:

```bash
rabbitmqctl list_exchanges -p /orders name type durable
rabbitmqctl list_queues -p /orders name durable messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
```

Expected results:

- Exchanges `orders.events` (topic) and `orders.dlx` (direct) exist.
- Queues `orders.processing` and `orders.processing.dlq` exist.
- Exchange `orders.events` has binding `order.created` to `orders.processing`.
- Exchange `orders.dlx` has binding `order.failed` to `orders.processing.dlq`.
- Queue `orders.processing` has the proper dead-letter arguments; verify via Management UI or official API as needed.

### 9.2. Behavior-by-behavior test suite

| Test | Action | Expected result |
| --- | --- | --- |
| **Valid message** | Send a new event ID, order ID `ORD-1001` | Listener processes and ACKs; DLQ does not grow |
| **Contract-invalid payload** | Send a new event ID, order ID `INVALID` | Listener rejects without requeue; broker routes to DLX/DLQ |
| **Missing event ID** | Send a message omitting `messageId` | Listener rejects; if queue is valid, DLQ receives it |
| **Changed DLQ binding** | In test env, change binding `order.failed` to another key | Message cannot route from the direct DLX to the intended DLQ |
| **Omitted x-dead-letter-routing-key** | Use a new test queue declaring only DLX | DLX receives the original routing key; binding must match that key |
| **NACK requeue=true** | A MANUAL test listener issues NACK with requeue | Message is redelivered, does not go to DLX for this NACK |
| **TTL expiration** | Put a message in a TTL-enabled queue, pause consumer | Message can dead-letter with reason `expired` |
| **No DLX** | Test queue with no dead-letter configuration | Rejected message without requeue has no automatic DLQ route |
| **DLQ replay** | Read and republish after fixing the root issue | New publish attempt occurs; preserves event ID and deduplicates |

Tests that modify arguments on an existing queue should use a **separate test queue**. Never redeclare a production queue with different arguments to force RabbitMQ to alter configuration.

### 9.3. Reading x-death and metrics

An actually dead-lettered message can carry the `x-death` header. When inspecting payloads, use the Management UI safely, avoiding `get messages` with ACK mode enabled and accidentally discarding messages under investigation.

Monitor:

| Metric | Why it helps |
| --- | --- |
| `messages_ready` of main queue | Number of messages waiting to be processed |
| `messages_unacknowledged` | Deliveries sent to consumers but not yet ACKed |
| DLQ depth and oldest message age | Detects accumulating, unhandled failures |
| Consumer reject/NACK/redelivery | Distinguishes consumer errors from retry loops |
| Dead-letter rate / reasons | Identifies error sources and possible DLX misconfiguration |
| Publisher confirm ACK/NACK, returns | Checks original publishing separately from dead-lettering |
| Event ID, queue, routing key, `x-death` | Traces an event across multiple queues |

Metrics can vary by queue type and broker version; do not assume all metric labels share identical names across every exporter.

## 10. Common issues and diagnostics

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Listener throws exception but DLQ stays empty | Container still retries/requeues, already ACKed, or no DLX | ACK mode, error handler, `defaultRequeueRejected`, and queue arguments |
| Message does not enter DLQ despite DLX | Binding key does not match dead-letter routing key | Check `x-dead-letter-routing-key` and `list_bindings` |
| Message arrives in an unexpected queue | Topic/fanout DLX has multiple bindings or routing key wasn't overridden | Check exchange type, key, and bindings |
| Main queue empty, failed messages not in DLQ either | Missing DLX, wrong route, or rejected without DLX | Topology, permissions, broker logs, retention |
| DLQ continually receives `expired` messages | Queue/message TTL too short or heavy backlog | Check TTL, consumer throughput, expiration timing |
| DLQ contains many `rejected` messages | Listener contract or business error; reject without requeue | Event ID, exceptions, schema, and retry policy |
| DLQ does not shrink even though someone viewed it | No consumer ACKing the DLQ; UI is only inspecting | Check get/ACK mode and investigation workflow |
| Messages loop back to main queue infinitely | Unbounded retry DLX/TTL cycle | Topology diagram, retry count, final DLQ |
| Queue declare fails with `PRECONDITION_FAILED` | X-arguments differ from existing queue configuration | Compare queue properties, plan migration |
| Policy changed but dead-letter still uses old route | Hard-coded x-arguments override policy | Check config sources and policy priority |
| Replay causes duplicate processing | Unstable event ID or non-idempotent consumer | Outbox/replay log, unique constraints, business keys |
| DLX exists on broker but queue still errors | Wrong vhost or missing configure/read/write permissions | Compare connection vhost and RabbitMQ permissions |

## 11. DLX/DLQ/routing key design checklist

- [ ] Identify all three resources: **source queue**, **DLX**, and **DLQ**, along with routing keys/bindings.
- [ ] Choose exchange names and keys consistent with message contracts; do not confuse business routing keys with dead-letter keys.
- [ ] Decide whether to set `x-dead-letter-routing-key` or keep the original routing key; declare DLQ bindings accordingly.
- [ ] Choose an appropriate direct/topic/fanout DLX and verify which queues will actually receive messages.
- [ ] Choose **queue arguments or policy**; understand x-arguments precedence and update plans.
- [ ] Ensure DLX/DLQ/bindings exist in the right vhost, have permissions, and are provisioned before dead-lettering is needed.
- [ ] Verify AUTO/MANUAL listener behavior, retry/error handlers, and when reject/NACK `requeue=false` happens.
- [ ] Avoid assuming `throw Exception` or `defaultRequeueRejected=false` automatically creates a DLQ.
- [ ] Design the DLQ for permanent errors and retry queues for transient errors with **finite delays and attempt limits**.
- [ ] Understand TTL, queue limits, quorum delivery limits, and their corresponding dead-letter reasons.
- [ ] When using dead-lettering for critical data, evaluate forwarding guarantees by queue type and RabbitMQ strategy.
- [ ] Monitor `x-death`, event IDs, DLQ depth, reject rates, expirations, and backlogs.
- [ ] Maintain an investigation/replay procedure that avoids ACKing/deleting DLQ messages prematurely.
- [ ] For replay, use publisher confirms/returns, stable event IDs, and consumer idempotency.
- [ ] Test overridden routing keys, original routing keys, TTL, NACK, and missing DLX in an isolated environment.

**Remember:** **DLX** is the exchange that receives messages dead-lettered from a source queue; **DLQ** is the queue that receives messages from the DLX via a **binding**; **dead-letter routing key** determines the route when the broker republishes. A DLX configuration missing a binding does not guarantee messages will appear in a DLQ. Reliable asynchronous processing in Spring AMQP requires combining accurate topology, ACK/NACK, retry classification, TTL/dead-lettering, publisher confirms, idempotency, and end-to-end observability from publisher to consumer.

### References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Time-to-Live](https://www.rabbitmq.com/docs/ttl)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [Spring AMQP — Broker Configuration](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Handling Listener Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP API — QueueBuilder](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/QueueBuilder.html)
- [Spring AMQP API — RabbitTemplate](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html)
