# DirectExchange and Exact Routing Key Matching

In an asynchronous processing system, producers send messages with business meanings such as `order.created`, `order.cancelled`, or `payment.completed`. The broker needs to know which messages belong to which queues. With RabbitMQ, an explicit way to route messages is a **direct exchange**: a message is delivered only to queues whose **binding key exactly matches the message's routing key**.

This lesson belongs to the **Message Routing** chapter of the **SPRING_AMQP** module. The hands-on content combines RabbitMQ and Spring AMQP through `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; it also places routing rules in the context of reliable processing with publisher confirms, consumer acknowledgements, retries, dead-lettering, and observability.

After studying this lesson, you will be able to:

- Distinguish between an exchange, queue, routing key, and binding key.
- Predict accurately which message goes to which queue when using `DirectExchange`.
- Explain what happens when multiple queues share the same binding key or when a single queue has multiple consumers.
- Declare a direct exchange, queues, and bindings with Spring AMQP; send messages with `RabbitTemplate` and receive them with `@RabbitListener`.
- Inspect unroutable messages and understand the boundaries of publisher confirms, publisher returns, and ACK/NACK.
- Spot common routing mistakes before configuring retries or dead-lettering.

## 1. What problem does a direct exchange solve?

Suppose an e-commerce system emits three types of events: order creation, order cancellation, and refund. The inventory service handles new orders; the customer support service handles cancelled orders; the accounting service handles refunds.

If a producer sends directly to queue names, the producer must know how each department organizes its queues. When adding a new consumer or renaming a queue, the producer may also have to change. Exchanges allow the producer to only know the **message meaning via the routing key**, while the broker handles the relationship from keys to queues.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] -->|"routingKey = order.created"| X{"orders.direct<br/>DirectExchange"}
    X -->|"bindingKey = order.created"| Q1[("inventory.created.q")]
    X -->|"bindingKey = order.created"| Q2[("email.created.q")]
    X -->|"bindingKey = order.cancelled"| Q3[("support.cancelled.q")]
    Q1 --> C1["Inventory Listener"]
    Q2 --> C2["Email Listener"]
    Q3 --> C3["Support Listener"]
```

For a message with routing key `order.created`, the broker delivers **one copy to each queue** that has binding key `order.created`. The `support.cancelled.q` queue does not receive that message because its binding key is different.

Note: the diagram shows **the declared bindings**, which does not mean a single message automatically follows every branch. On each publish, the broker selects branches based on that specific message's routing key.

## 2. Four concepts you must distinguish

| Concept | Definition | Example |
|---|---|---|
| **Exchange** | Receives messages from producers and decides target queues based on the exchange type and bindings | `orders.direct` |
| **Queue** | Stores routed messages for consumers to receive and process | `inventory.created.q` |
| **Routing key** | String attached by the producer when publishing to an exchange | `order.created` |
| **Binding key** | String declared on the link between an exchange and a queue; used for matching | `order.created` |

Basic flow:

```text
RabbitTemplate.convertAndSend(exchange, routingKey, payload)
                           │
                           ▼
                    [DirectExchange]
                           │
                 compare routingKey
                 with each bindingKey
                           │
              match ──────┴────── no match
                │                     │
                ▼                     ▼
          Bound queue          Not routed to queue
                │
                ▼
         @RabbitListener
```

A queue can bind to multiple exchanges, and an exchange can bind to multiple queues. **A binding is an independent relationship**, not a fixed property belonging solely to the queue or solely to the exchange.

### 2.1. Exact matching rule

For a direct exchange, the core rule is:

> A message is routed to a queue if **the message's routing key equals the exact binding key** on a binding connecting the direct exchange to that queue.

This can be expressed as a condition:

```text
deliver(exchange, message, queue)
  when exchange.type == "direct"
  and there exists binding(exchange -> queue)
  such that message.routingKey == binding.bindingKey
```

Matching is based on string value, and is case-sensitive and character-sensitive. A direct exchange does not interpret dots, asterisks, or hash signs as wildcards.

| Routing key on message | Queue's binding key | Matches? | Reason |
|---|---|---|---|
| `order.created` | `order.created` | Yes | Identical strings |
| `order.created` | `order.cancelled` | No | Different last word |
| `order.created` | `Order.created` | No | Different letter case |
| `order.created` | `order.created.v2` | No | Different number of segments |
| `order.created` | `order.*` | No | `*` is a literal character for direct exchanges |
| `order.created` | `order.#` | No | `#` also has no wildcard meaning in direct exchanges |
| `order.created` | `order.created ` | No | Trailing whitespace differs |

The `order.created` convention is just a readable naming style; to a direct exchange, the dot has no special meaning. Wildcards `*` (one segment) and `#` (zero or more segments) are features of a **topic exchange**, not a direct exchange.

### 2.2. An exchange is not a queue

Producers normally **publish to an exchange** with a routing key, rather than publishing directly to a queue name. The broker uses bindings to decide which queues receive the message. Occasionally, examples send with an empty exchange, looking like a direct send to a queue: that is RabbitMQ's special **default exchange**, which is explained later.

## 3. Analyzing a practical routing table

Suppose the `orders.direct` exchange is declared with the following bindings:

| Queue | Binding key | Purpose |
|---|---|---|
| `inventory.created.q` | `order.created` | Deduct or reserve stock per business workflow |
| `email.created.q` | `order.created` | Prepare new order notification |
| `support.cancelled.q` | `order.cancelled` | Handle cancelled orders |
| `analytics.all-orders.q` | `order.created` | Collect new order events |
| `analytics.all-orders.q` | `order.cancelled` | Collect cancelled order events |

The same queue `analytics.all-orders.q` has two binding keys. That is completely valid: the queue receives both event types.

Results when publishing:

| Exchange | Routing key | Receiving queues |
|---|---|---|
| `orders.direct` | `order.created` | `inventory.created.q`, `email.created.q`, `analytics.all-orders.q` |
| `orders.direct` | `order.cancelled` | `support.cancelled.q`, `analytics.all-orders.q` |
| `orders.direct` | `order.refunded` | No queues in this topology |
| `orders.direct` | `order.*` | No queues in this topology |

**One message, multiple queues:** if multiple queues have the same binding key, each queue receives its own copy. A consumer ACKing the copy in `inventory.created.q` does not automatically delete the copy in `email.created.q`.

**Multiple consumers, one queue:** if two instances listen to `inventory.created.q`, they are competing consumers. Each message delivery is handed to one consumer at a time; if a consumer fails, the message may be redelivered. This differs from fanning out to multiple queues.

**One queue, multiple bindings:** the same queue can receive multiple event types. If multiple bindings match a single message to the same queue, RabbitMQ does not intentionally duplicate the message into multiple copies just because duplicate matching bindings point to the same queue.

## 4. Hands-on: routing with Spring AMQP

This hands-on section creates two queues, one for `order.created` and one for `order.cancelled`. After running the app, you can test matching and non-matching routing keys and observe the message paths.

### 4.1. Preparing RabbitMQ

This example uses Docker with RabbitMQ Management. The credentials are for local learning only:

```bash
docker run -d --rm --name rabbitmq-direct-lab -p 5672:5672 -p 15672:15672 -e RABBITMQ_DEFAULT_USER=demo -e RABBITMQ_DEFAULT_PASS=demo-local-only rabbitmq:4-management
```

RabbitMQ accepts AMQP connections on port `5672`. The management UI uses port `15672` at `http://localhost:15672`, with username `demo` and password `demo-local-only`.

If another container or broker is already using these ports on your machine, use the existing broker or change the ports. Do not use demonstration credentials in production.

### 4.2. Adding dependencies

In your Spring Boot application, declare:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

The AMQP starter provides RabbitMQ integration; the Web starter is only for creating test HTTP endpoints. If your application already has another way to trigger the publisher, Web is not strictly required.

Connection configuration in `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: demo
    password: demo-local-only
    virtual-host: /
```

Spring Boot typically auto-configures `ConnectionFactory`, `RabbitTemplate`, `RabbitAdmin`, and listener container factories conditionally. Connection settings **do not automatically create your business topology**; we still need to declare exchanges, queues, and bindings.

### 4.3. Declaring DirectExchange, Queue, and Binding

Create `DirectRoutingConfiguration.java` inside a package scanned by Spring Boot:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DirectRoutingConfiguration {
    public static final String EXCHANGE = "orders.direct";
    public static final String CREATED_QUEUE = "orders.created.q";
    public static final String CANCELLED_QUEUE = "orders.cancelled.q";
    public static final String CREATED_KEY = "order.created";
    public static final String CANCELLED_KEY = "order.cancelled";

    @Bean
    DirectExchange ordersDirectExchange() {
        // durable=true, autoDelete=false
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue createdQueue() {
        return QueueBuilder.durable(CREATED_QUEUE).build();
    }

    @Bean
    Queue cancelledQueue() {
        return QueueBuilder.durable(CANCELLED_QUEUE).build();
    }

    @Bean
    Binding createdBinding(
            @Qualifier("createdQueue") Queue queue,
            DirectExchange ordersDirectExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersDirectExchange)
                .with(CREATED_KEY);
    }

    @Bean
    Binding cancelledBinding(
            @Qualifier("cancelledQueue") Queue queue,
            DirectExchange ordersDirectExchange) {
        return BindingBuilder.bind(queue)
                .to(ordersDirectExchange)
                .with(CANCELLED_KEY);
    }
}
```

Note three details:

1. `new DirectExchange(EXCHANGE, true, false)` declares an exchange named `orders.direct` that is durable and not auto-deleted; the exchange type is `direct`.
2. The two `Queue` beans are two distinct message destinations; durable queues are one condition for topology persistence, **not a guarantee for the entire processing pipeline**.
3. The two bindings connect each queue to the exchange using **two exact strings**. `@Qualifier` helps Spring select the right queue because there are multiple beans of type `Queue`.

In standard Spring Boot AMQP setups, `RabbitAdmin` can declare these topology beans on RabbitMQ once a connection is established. If a queue already exists with conflicting properties, the broker may reject the declaration. Do not assume that changing a Java bean will automatically modify an existing queue in production.

### 4.4. Sending messages with RabbitTemplate

Create `OrderEventPublisher.java`:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String routingKey, String orderId) {
        rabbitTemplate.convertAndSend(
                DirectRoutingConfiguration.EXCHANGE,
                routingKey,
                orderId
        );
    }
}
```

Meaning of the parameters:

```java
rabbitTemplate.convertAndSend(
    "orders.direct", // target exchange
    "order.created", // routing key on message
    "order-1001"     // payload (String)
);
```

This call does not mention `orders.created.q`. The producer only knows the exchange and routing key; the bindings present in the broker determine the destination queue.

For a `String` payload, this example uses the default message conversion configuration suitable for strings. For JSON objects, producer and consumer must agree on a message converter and schema; that is independent of how a direct exchange matches routing keys.

### 4.5. Receiving messages via @RabbitListener

Create two separate listener classes:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CreatedOrderListener {
    @RabbitListener(queues = DirectRoutingConfiguration.CREATED_QUEUE)
    public void handle(String orderId) {
        System.out.println("[CREATED] " + orderId);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CancelledOrderListener {
    @RabbitListener(queues = DirectRoutingConfiguration.CANCELLED_QUEUE)
    public void handle(String orderId) {
        System.out.println("[CANCELLED] " + orderId);
    }
}
```

A listener attaches to a **queue**, not directly to an exchange or routing key. The exchange only decides where the message is placed; the listener container pulls messages from the selected queue.

In Spring Boot AMQP integration, the listener container invokes the handler and performs acknowledgement according to its configuration. With Spring's standard `AcknowledgeMode.AUTO`, the ACK is sent after the listener completes successfully. Do not confuse this mode with the broker's *auto-ack* mode (where no consumer ACK is required).

### 4.6. Creating an HTTP endpoint to test routing keys

Create `DirectRoutingDemoController.java`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/routing")
public class DirectRoutingDemoController {
    private final OrderEventPublisher publisher;

    public DirectRoutingDemoController(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping("/{routingKey}")
    public ResponseEntity<Void> publish(
            @PathVariable String routingKey,
            @RequestBody String orderId) {
        publisher.publish(routingKey, orderId);
        return ResponseEntity.accepted().build();
    }
}
```

This endpoint lets learners actively vary the routing key to compare behaviors. In production APIs, you should not allow external callers to freely choose business routing keys; validate allowed event types and authorization.

Place the four components—`DirectRoutingConfiguration`, `OrderEventPublisher`, the two listeners, and the controller—into corresponding files within the Spring Boot application package; run the application with `@SpringBootApplication`.

### 4.7. Sending matching and non-matching routing keys

Send two matching cases:

```bash
curl -X POST http://localhost:8080/demo/routing/order.created -H "Content-Type: text/plain" -d "order-1001"

curl -X POST http://localhost:8080/demo/routing/order.cancelled -H "Content-Type: text/plain" -d "order-1002"
```

Expected output in the listener console:

```text
[CREATED] order-1001
[CANCELLED] order-1002
```

Next, test messages without an exact binding:

```bash
curl -X POST http://localhost:8080/demo/routing/order.unknown -H "Content-Type: text/plain" -d "order-1003"

curl -X POST http://localhost:8080/demo/routing/order.x -H "Content-Type: text/plain" -d "order-1004"
```

No new listener logs appear for these two messages because there is no binding key `order.unknown` or `order.x`. That **does not mean the HTTP endpoint automatically knows routing failed**: `convertAndSend(...)` does not synchronously wait for a consumer and usually does not immediately report that a message was unrouted.

Open the RabbitMQ Management UI to inspect the `orders.direct` exchange, the two queues, the binding list, and publish/deliver rates. If listeners are running fast, queues may frequently show `Ready = 0` because messages have already been consumed, not because publishing failed.

## 5. How are unroutable messages handled?

When a producer publishes a message to an **existing exchange** but the exchange finds no matching binding, the message is called **unroutable**. Typical behavior depends on publish and exchange configuration:

- Without an alternate exchange and with `mandatory=false`: the broker may drop messages that reach no queue.
- With `mandatory=true` and publisher returns enabled: the broker can return unrouted messages via the `basic.return` mechanism.
- With an **alternate exchange** configured: messages matching no binding on the primary exchange can be forwarded to the alternate exchange; in that case, you also need to check the alternate exchange's topology.

**Different case:** publishing to a **non-existent** exchange is an AMQP channel-level error (for example `NOT_FOUND`), not a case of a routing key failing to match a binding. Do not conflate these two failures.

### 5.1. Enabling publisher returns to detect unroutable messages

In `application.yml`, you can enable:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Three distinct purposes:

| Setting | Meaning |
|---|---|
| `publisher-confirm-type: correlated` | Enables publisher confirms with correlation in supported configurations |
| `publisher-returns: true` | Allows the application to receive notifications about broker-returned messages |
| `template.mandatory: true` | Requests the broker to return unrouted messages when applicable under AMQP conditions |

You can add a callback to record unrouted messages. For example, inside a `@Configuration` class:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PublisherReturnDiagnostics {
    @Bean
    ApplicationRunner logReturnedMessages(RabbitTemplate rabbitTemplate) {
        return args -> rabbitTemplate.setReturnsCallback(returned -> {
            System.err.printf(
                "UNROUTABLE exchange=%s routingKey=%s replyCode=%d reason=%s%n",
                returned.getExchange(),
                returned.getRoutingKey(),
                returned.getReplyCode(),
                returned.getReplyText()
            );
        });
    }
}
```

Re-run the test with routing key `order.unknown`. If there is no destination queue, no alternate exchange, and returns configuration is active, the callback will receive the returned details. This serves as a signal to log, route to an appropriate error-handling flow, or alert, rather than silently dropping important messages.

**Important:** this callback only illustrates diagnostics. Real applications must handle this asynchronously, manage correlation of published data, and decide whether to retry or raise a business error. Also, avoid having multiple places overwrite `ReturnsCallback` on the same template without coordination.

### 5.2. Publisher confirms do not replace publisher returns

A common misconception is: "The broker confirmed the publish succeeded, so a queue must have received the message." In RabbitMQ, a publisher confirm can confirm that the broker processed the publish, even if the message **was not routed to any queue** as expected. To monitor both publish acceptance and routing, you must consider **confirms and returns** together.

On the other hand, even after a message enters a queue, the producer still does not know whether a consumer processed it successfully. Consumer ACK answers a different question.

```mermaid
sequenceDiagram
    participant P as RabbitTemplate
    participant X as DirectExchange / Broker
    participant Q as Queue
    participant C as Consumer
    P->>X: Publish(exchange, routingKey, payload)
    alt Matching binding exists
        X->>Q: Route message
        X-->>P: Publisher confirm
        Q->>C: Deliver message
        C-->>Q: ACK on successful processing
    else No matching binding / target queue
        X-->>P: Return if mandatory is enabled
        X-->>P: Publisher confirm per broker processing
    end
```

Do not confuse "message has no destination queue" with "consumer failed to process": the first is a **routing** issue, while the second happens **after delivery**.

## 6. Configuring common binding patterns

### 6.1. Two queues receiving the same event type

If you want both the Email Service and the Inventory Service to handle `order.created`, declare two queues bound to the direct exchange with `order.created`:

```java
@Bean
Binding emailCreatedBinding(
        @Qualifier("emailQueue") Queue emailQueue,
        DirectExchange ordersDirectExchange) {
    return BindingBuilder.bind(emailQueue)
            .to(ordersDirectExchange)
            .with("order.created");
}

@Bean
Binding inventoryCreatedBinding(
        @Qualifier("inventoryQueue") Queue inventoryQueue,
        DirectExchange ordersDirectExchange) {
    return BindingBuilder.bind(inventoryQueue)
            .to(ordersDirectExchange)
            .with("order.created");
}
```

The snippet above is an illustrative addition: to apply it, you must **declare two Queue beans** corresponding to `emailQueue` and `inventoryQueue`. Each queue gets its own copy of the message; each service manages processing time, retries, and ACKs independently.

This differs from running two listeners reading from **one queue**. With one queue, listeners compete for individual deliveries; they do not each receive a copy of every event.

### 6.2. One queue receiving multiple routing keys

If the same consumer needs to read both `order.created` and `order.cancelled`, create two bindings to the same queue:

```java
@Bean
Binding createdToAudit(
        @Qualifier("auditQueue") Queue auditQueue,
        DirectExchange ordersDirectExchange) {
    return BindingBuilder.bind(auditQueue)
            .to(ordersDirectExchange)
            .with("order.created");
}

@Bean
Binding cancelledToAudit(
        @Qualifier("auditQueue") Queue auditQueue,
        DirectExchange ordersDirectExchange) {
    return BindingBuilder.bind(auditQueue)
            .to(ordersDirectExchange)
            .with("order.cancelled");
}
```

Similarly, this example requires a separate `auditQueue` bean declaration. Two bindings allow the queue to receive **two distinct key strings**, not a wildcard pattern.

If the consumer needs to distinguish event types when payloads look similar, it can read message metadata or include an `eventType` field in the payload. Avoid relying solely on the text structure of `orderId` to guess business intent.

### 6.3. When should you switch to TopicExchange?

If you need "all events in the `order` group," a direct exchange forces you to declare every binding key such as `order.created`, `order.cancelled`, `order.shipped`. A topic exchange supports patterns for broader matching, such as `order.*` or `order.#`.

| Requirement | Appropriate Exchange |
|---|---|
| Route only when equal to `order.created` | `DirectExchange` |
| Route only when equal to `order.cancelled` | `DirectExchange` |
| Route any key matching `order.<single segment>` | `TopicExchange` with `order.*` |
| Route any routing key starting with `order.` across segments | `TopicExchange` with `order.#` |
| Ignore routing key and broadcast to all bound queues | `FanoutExchange` |

**Do not use `order.*` on a direct exchange expecting wildcard matching.** On a direct exchange, it is a literal binding key: only messages whose actual routing key is `order.*` will match.

## 7. Direct exchange and RabbitMQ's default exchange

RabbitMQ provides a pre-declared **default exchange** whose **name is the empty string** (`""`). It is a special direct exchange: queues are typically automatically bound to the default exchange with a binding key **equal to the queue name**.

Example:

```java
rabbitTemplate.convertAndSend(
        "",
        "orders.created.q",
        "order-1005"
);
```

In this example, the routing key is the queue name `orders.created.q`. When the queue exists and its automatic binding to the default exchange is active, the message can go straight to that queue.

Conversely:

```java
rabbitTemplate.convertAndSend(
        "orders.direct",
        "order.created",
        "order-1005"
);
```

The second call goes through the direct exchange declared by the application and uses the binding key `order.created`.

| Characteristic | Default exchange | Application-named direct exchange |
|---|---|---|
| Name | `""` | e.g., `orders.direct` |
| Who creates it? | Provided built-in by RabbitMQ | Declared by the application or deployment process |
| Typical routing | Based on queue name via default binding | Based on binding keys chosen by the application |
| Decoupling producer from queue name? | Low, because producer usually knows the queue name | Better, because producer relies on business routing keys |
| Best suited for | Direct point-to-point sends to a specific queue | Business routing by event or task type |

You **do not need and should not try to redeclare** the default exchange as a new exchange. In event-driven designs with multiple event consumers, named exchanges and business bindings make the system easier to scale and evolve.

## 8. DirectExchange in reliable processing design

A direct exchange answers **"which queue is the message routed to?"**. It does not by itself answer **"has the message been processed accurately and durably?"**.

### 8.1. Durable queues, persistent messages, and confirms

Durable queues help queue definitions survive broker restarts under applicable conditions. Persistent messages and appropriate queue design help increase message durability. Publisher confirms provide a signal from the broker about publish receipt/processing.

These three factors must be designed together alongside broker topology and operations. You cannot infer "guaranteed zero message loss" from a single `durable=true` flag alone.

### 8.2. Consumer acknowledgements and duplicate handling

If a consumer writes data to a database and the AMQP connection drops before the broker receives the ACK, RabbitMQ may redeliver the same message. Therefore, consumers need to be **idempotent**: reprocessing the same event must not cause unwanted duplicate side effects.

For instance, business messages should carry a stable `eventId`; the consumer records processed events within the same database transaction as the data update whenever possible. A direct exchange does not deduplicate messages or guarantee exactly-once database updates.

### 8.3. Retries and dead-lettering still require clear routing

When a listener throws an exception, retry policies, reject/NACK, and requeue settings determine the next delivery. With uncontrolled requeuing, a failing message can cause an infinite processing loop.

A dead-letter exchange (DLX) also uses **an exchange** to route dead-lettered messages. A DLX can be of type direct. For example:

```text
Main Queue: orders.created.q
   │ unrecoverable error / reject (requeue=false)
   ▼
Dead-Letter Exchange: orders.dlx (direct)
   │ dead-letter routing key: order.created.dead
   ▼
Dead-Letter Queue: orders.created.dlq
```

For this flow to work, you must configure dead-letter settings on the source queue, declare the DLX/DLQ, and add a binding matching `order.created.dead`. If a matching DLX binding is missing, dead-lettered messages may also fail to reach the DLQ; you cannot assume enabling retries automatically creates a dead-letter queue. In production, consider RabbitMQ policies for DLX configuration to avoid altering arguments on active queues.

### 8.4. Transactions and the outbox pattern

Creating an order in the database and then publishing `order.created` are two operations across two different systems. If the database commit succeeds but publishing fails, the event may be lost even if the routing key is correct. **Transactional outbox** writes the order data and an event record in the same database transaction; a worker reads the outbox and publishes with confirm checks. Consumers still need idempotency because publishing may be retried.

Spring AMQP/RabbitMQ has its own messaging-level transaction mechanism, but you should not assume an AMQP transaction makes the database and broker commit atomically as one operation.

### 8.5. Observing the right layer

| Signal | Helps verify |
|---|---|
| Exchange publish rate and routing/returns | Is the producer publishing? Are messages failing to find a queue? |
| Queue ready/unacknowledged | Are messages waiting or delivered but not yet ACKed? |
| Consumer count and deliver/ack rate | Are listeners attached and processing? |
| Redelivery/retry, DLQ depth | Are messages failing business logic, looping, or entering error paths? |
| Event ID, correlation ID, trace ID | Can a message be traced across producer, broker, and consumer? |

RabbitMQ Management UI, Spring Boot logs, Micrometer/Actuator, and distributed tracing are complementary tools. They help separate **unroutable** incidents from **routed properly, but consumer falling behind** incidents.

## 9. Common mistakes when using DirectExchange

| Symptom | Possible cause | How to check |
|---|---|---|
| Publish throws no exception, but listener receives nothing | Routing key does not match binding key | Inspect bindings on the exchange and enable mandatory returns |
| Binding uses `order.*`, yet `order.created` never arrives | Confusing direct exchange with topic exchange | Direct matches literal strings; use topic if wildcards are needed |
| Only one of Email or Inventory receives the message | Both consumers share a single queue | Create separate queues per service and bind with the same routing key |
| Messages go to the wrong consumer | Listener attached to wrong queue or unintended binding exists | Check queue names, bindings, and `@RabbitListener` annotations |
| Queue declared in code is missing on the broker | `RabbitAdmin` did not declare it, missing permissions, or wrong vhost | Check admin bean, connection, configure permissions, broker UI |
| Publishing to `orders.direct` causes a channel error | Exchange does not exist or name is misspelled | Check exchanges on the broker, logs, and deployment order |
| Queue depth is always 0 | Listener consumes quickly or messages are not routed | Check publish/deliver/ack rates and publisher returns |
| Messages are redelivered repeatedly | Listener throws errors, ACK fails, retry/requeue | Inspect exceptions, acknowledgement mode, and idempotency |
| Adding a binding still misses older messages | Earlier unroutable messages were dropped | Check publisher returns, replay procedures, and outbox |

**Systematic diagnosis order:** confirm exchange exists → verify exact binding key → inspect destination queue → check consumer/listener → check ACK, retry, and DLQ. This avoids confusing topology issues with business logic failures.

## 10. Practice exercises and self-check questions

### Exercise 1 — Trace the path

The exchange `payments.direct` has three bindings:

- `payment.succeeded` → `receipt.q`.
- `payment.succeeded` → `analytics.q`.
- `payment.failed` → `alert.q`.

Determine which queues receive messages when publishing `payment.succeeded`, `payment.failed`, and `payment.refunded`. For `payment.refunded`, state the mechanism that lets the producer know there is no destination queue.

### Exercise 2 — Distinguish direct and topic

Bind queue `audit.q` to `orders.direct` with key `order.*`, then publish `order.created` and `order.*` in turn. Which message enters the queue? If you replace the exchange with a `TopicExchange` using the same binding key, how does the result change?

### Exercise 3 — One message, two systems

Extend the topology from Section 4: add `email.created.q` with the same binding key `order.created`. Create a new listener for email and publish once. Observe each queue receiving an independent message; stop the email listener and test again to inspect backlog buildup in the email queue.

### Exercise 4 — Catching unrouted messages

Enable publisher confirms, returns, and mandatory; attach a returns callback. Send `order.unknown`. Describe what you observe in the returns callback, exchange, and listener. Compare this with intentionally publishing to a non-existent exchange name.

### Exercise 5 — Controlling retries and duplicates

Suppose a message in `orders.created.q` was processed in the database by a consumer, but the connection dropped before ACK. Explain the possibility of redelivery, how to design idempotency using `eventId`, and why a DLQ cannot undo side effects that have already occurred.

### Exercise 6 — Choosing the right exchange

Given the requirement "every message prefixed with `order.` must go to the audit queue, including event types added in the future," choose between a direct or topic exchange and explain why. If a direct exchange is mandatory, how must bindings be managed when new event types are introduced?

## 11. Key takeaways

- **DirectExchange routes by exact match:** `routingKey == bindingKey`, case-sensitive and without wildcards.
- **An exchange is not a queue:** `RabbitTemplate` publishes to an exchange, bindings determine the queues, and `@RabbitListener` reads from queues.
- **Multiple queues with the same binding key** receive independent message copies; **multiple consumers on the same queue** compete to process deliveries.
- **Unroutable messages** must be detected using publisher returns/mandatory and related settings; publisher confirms do not mean a consumer has processed the message.
- Routing is only one layer of an asynchronous system: you still need ACKs, bounded retries, DLQs, idempotency, transactions/outbox, and observability to achieve the desired reliability.

Understanding the exact relationship between `DirectExchange`, routing keys, and binding keys helps you design RabbitMQ routing paths that are clear, testable, and easy to troubleshoot when integrating applications with Spring AMQP.
