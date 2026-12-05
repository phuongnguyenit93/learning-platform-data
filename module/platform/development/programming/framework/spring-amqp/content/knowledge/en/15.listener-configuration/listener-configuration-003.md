# Declaring queues, queuesToDeclare, and bindings

When writing a Spring AMQP consumer, developers often start with `@RabbitListener(queues = "orders.q")`. However, this annotation **does not create the queue on RabbitMQ by default**. Spring AMQP also provides `queuesToDeclare` to describe queues to declare and `bindings` to describe a complete queue–exchange–binding setup directly on the listener. These three options have very different purposes, resource ownership, and deployment implications.

This lesson belongs to the **Declarative Listeners** chapter of the **SPRING_AMQP** module. Along the path of integrating RabbitMQ with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, choosing the right declaration approach helps consumers start reliably, receive the right messages, avoid creating incorrect resources, and establish the foundation for ACK, retry, dead-lettering, transactions, and reliable asynchronous system observability.

After this lesson, you will be able to:

- Accurately distinguish the three `@RabbitListener` attributes: `queues`, `queuesToDeclare`, and `bindings`.
- Choose the appropriate option when queues are provisioned by operations, owned by the listener, or require routing via a custom exchange.
- Declare `@Queue`, `@Exchange`, `@QueueBinding`, `@Argument`, and configure them via properties.
- Explain the role of `RabbitAdmin` and why a listener may still report a missing queue or mismatched properties.
- Design multiple listeners/queues without confusing work queues with publish–subscribe.
- Verify actual broker topology, handle declaration errors, and build routing tests.

> **Assumptions:** Examples use Java 17+, Spring Boot 3.x with `spring-boot-starter-amqp`, and RabbitMQ over AMQP 0-9-1. The annotations reside in `org.springframework.amqp.rabbit.annotation`, while Java object types `Queue`, `Exchange`, and `Binding` reside in `org.springframework.amqp.core`. Verify the API against your actual Spring AMQP version before using another release line.

## 1. A Listener Needs Two Things: A Message Source and Proper Topology

When a producer calls:

```java
rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created", "O-204");
```

RabbitMQ receives the message at the `orders.events.x` exchange, checks for bindings matching the `order.created` routing key, routes the message into a queue, and then delivers the message from that queue to the listener.

```mermaid
flowchart LR
    P[Producer<br/>RabbitTemplate] -->|publish order.created| X[Topic exchange<br/>orders.events.x]
    X -->|binding order.created| Q[(Queue<br/>billing.orders.q)]
    Q --> L[Spring container<br/>@RabbitListener]
```

For the listener to receive events, distinguish between:

1. **Consumer registration:** Spring creates the listener endpoint/container and registers a consumer reading from the queue.
2. **Resource declaration:** The queue, exchange, and binding exist on the broker with compatible names and attributes.

`@RabbitListener` is the entry point for the consumer, yet some of its attributes can also **request resource declarations**. Whether the broker actually creates those resources depends on `RabbitAdmin`, connectivity, permissions, declaration equivalence, and container configuration.

### 1.1. Quick Decision Table

| `@RabbitListener` Attribute | What It Tells Spring | Requests Resource Declaration? | When to Use |
| --- | --- | --- | --- |
| `queues` | Consume a **queue with a known name**. | **Does not automatically create a queue** just by naming it in `queues`. | Queue is pre-provisioned or declared via `@Bean`/elsewhere. |
| `queuesToDeclare` | Consume and describe **queues to declare** via `@Queue`. | **Yes**: queue declaration. | Listener owns the queue, published via the default exchange or separate bindings. |
| `bindings` | Consume and declare **queue + exchange + binding** via `@QueueBinding`. | **Yes**: corresponding topology. | Listener needs messages routed through a custom exchange with routing keys/patterns. |

**These three options are mutually exclusive ways to specify queues for a single listener.** Do not specify `queues`, `queuesToDeclare`, and `bindings` simultaneously on **the same `@RabbitListener`**. If you need to combine multiple declared objects, choose one fitting mechanism or move topology declarations to configuration beans.

## 2. `queues`: Specifying Queue Names to Consume

The simplest example:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PreProvisionedOrderListener {

    @RabbitListener(queues = "ops.orders.q")
    public void receive(String orderId) {
        System.out.println("Received order " + orderId);
    }
}
```

Here Spring creates a listener container to consume from `ops.orders.q`. However, the `queues` attribute itself **is just a queue name**; it does not instruct the broker to create the queue with `durable=true`, `exclusive=false`, or any bindings.

If the queue does not exist yet:

- The container may raise an error when checking/starting the consumer and retry or stop depending on `missingQueuesFatal`, recovery settings, and version.
- If `RabbitAdmin` has no corresponding resource bean to declare, waiting/retrying will not magically turn a queue name string into a valid queue.
- If external provisioning creates the queue later, the container may recover, but you must verify actual retry/auto-recovery behavior.

### 2.1. Who Creates the Queue for `queues`?

Three common scenarios:

1. **Platform/operations provisioning:** queues/exchanges/bindings are created via RabbitMQ Management UI, `rabbitmqadmin`, Terraform, or another management system.
2. **Application declares via `@Bean`:** the Spring context defines `org.springframework.amqp.core.Queue` beans and `RabbitAdmin` executes the declarations.
3. **Another application declares the shared topology:** workable, provided there is a consistent contract and clear ownership for changes.

Example where a queue is declared as a bean and referenced by name in the listener:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ExistingQueueConfig {
    @Bean
    Queue opsOrdersQueue() {
        return QueueBuilder.durable("ops.orders.q").build();
    }
}
```

`@Bean Queue` and `@RabbitListener(queues = "ops.orders.q")` represent **two separate responsibilities**. The bean describes the resource to declare; the listener annotation designates the consumption source. If auto-declaration is disabled or the admin lacks permissions, having the bean alone does not guarantee the queue has been created on the broker.

### 2.2. A Single Listener Can Read Multiple Queues

```java
@RabbitListener(queues = {"ops.orders.created.q", "ops.orders.cancelled.q"})
public void handleOrderMessage(String payload) {
    System.out.println(payload);
}
```

Spring creates a container consuming from **both queues**; this does not automatically create the queues or bindings. Since one method handles both, the two queues should share a compatible payload contract or the method should inspect headers/metadata to differentiate them.

If each queue needs different error handling, concurrency, or message converters, separate listeners/factories are usually clearer.

### 2.3. Queue Names Can Come from Configuration

```yaml
app:
  rabbit:
    ops-queue: ops.orders.q
```

```java
@RabbitListener(queues = "${app.rabbit.ops-queue}")
public void handleConfiguredQueue(String payload) {
    System.out.println(payload);
}
```

This is a property placeholder resolved by Spring when creating the endpoint. Changing the property makes the listener read from a **different queue name**; it does not automatically ensure the new queue exists or has valid bindings.

When the queue is already a Spring bean:

```java
@RabbitListener(queues = "#{@opsOrdersQueue.name}")
public void handleBeanQueue(String payload) {
    System.out.println(payload);
}
```

This example demonstrates resolving the queue name via Spring Expression Language (SpEL) and the `opsOrdersQueue` bean. **Do not register all three example listeners onto the same queue simultaneously in a lab** if your goal is for each listener to receive every message: consumers on the same queue compete for deliveries.

## 3. `queuesToDeclare`: Listener Requests Queue Declaration

When a listener owns its own queue, it can describe the queue directly on the annotation using `@Queue`:

```java
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class EmailCommandListener {
    @RabbitListener(
            queuesToDeclare = @Queue(
                    value = "emails.commands.q",
                    durable = "true"))
    public void sendEmail(String emailJobId) {
        System.out.println("Sending email for job " + emailJobId);
    }
}
```

The annotation above does two things:

- Requests declaration of a queue named `emails.commands.q` with the described attributes.
- Creates a consumer reading from `emails.commands.q` once the required infrastructure is ready.

**Important:** `queuesToDeclare` does not create a custom exchange + binding for that queue. RabbitMQ has a **default exchange** named `""` with an implicit binding from the default exchange to every queue using the queue name as the routing key. Thus a producer can send:

```java
rabbitTemplate.convertAndSend(
        "", "emails.commands.q", "EMAIL-001");
```

RabbitMQ routes to `emails.commands.q` via the default exchange. If the producer sends to `emails.commands.x` instead of `""`, **`queuesToDeclare` alone will not create a binding to that custom exchange**. You must declare a binding separately or use `bindings`.

### 3.1. Declaring Multiple Queues with `queuesToDeclare`

```java
@RabbitListener(queuesToDeclare = {
        @Queue(value = "emails.high.q", durable = "true"),
        @Queue(value = "emails.normal.q", durable = "true")
})
public void handleEmail(String jobId) {
    System.out.println("Received email job " + jobId);
}
```

The listener consumes from both queues. If multiple workers read `emails.high.q` concurrently, they share the work of processing messages in that queue; each worker does not receive a copy.

### 3.2. Named `@Queue` vs. Unnamed Temporary Queues

For queues with a stable name, specify lifecycle attributes explicitly:

```java
@RabbitListener(queuesToDeclare = @Queue(
        value = "notifications.work.q",
        durable = "true",
        exclusive = "false",
        autoDelete = "false"))
public void processNotification(String payload) {
    // Work that requires preserving the queue over time.
}
```

For temporary queues, an **unnamed** `@Queue` annotation results in an auto-generated queue name, typically non-durable, exclusive, and auto-delete:

```java
@RabbitListener(queuesToDeclare = @Queue)
public void consumeTemporarySubscription(String event) {
    System.out.println(event);
}
```

Auto-named queues suit temporary subscriptions, not backlogs that need recovery under a fixed name. **Do not assume a temporary queue will receive events from a custom exchange** without declaring a binding. For pub–sub, `bindings` with an anonymous `@Queue` and a fanout exchange is typically used.

### 3.3. Queue Arguments Directly in the Annotation

`@Queue` supports `arguments`, for instance when declaring the queue type:

```java
import org.springframework.amqp.rabbit.annotation.Argument;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.RabbitListener;

@RabbitListener(queuesToDeclare = @Queue(
        value = "payments.commands.q",
        durable = "true",
        arguments = @Argument(
                name = "x-queue-type",
                value = "quorum")))
public void handlePayment(String paymentId) {
    // Idempotent processing by paymentId.
}
```

`x-queue-type=quorum` is a structural property of the queue—**you cannot change the type of an existing queue with the same name** simply by editing the annotation and restarting. Queue type, durability, and arguments are checked by the broker during declaration; mismatches cause `PRECONDITION_FAILED`.

TTL or DLX can also be declared via `@Argument`, for example:

```java
@Argument(
        name = "x-message-ttl",
        value = "60000",
        type = "java.lang.Integer")
```

This is only **a single `@Argument` element**, not a complete listener annotation. For options like TTL, backlog limits, or DLX that may need runtime adjustments, consider **RabbitMQ policies** rather than hardcoding `x-*` arguments across multiple consumers: client-provided arguments take precedence or complicate modifying existing queues.

## 4. `bindings`: Declaring Queue, Exchange, and Routing Path

If the producer publishes to a **named exchange**, a queue alone is not enough: the broker needs a binding from the exchange to the queue. `@RabbitListener(bindings = ...)` lets you describe that entire relationship.

### 4.1. Example: Topic Exchange Receiving Two Routing Keys

```java
import org.springframework.amqp.core.ExchangeTypes;
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderEventListener {
    @RabbitListener(bindings = @QueueBinding(
            value = @Queue(
                    value = "billing.orders.q",
                    durable = "true"),
            exchange = @Exchange(
                    value = "orders.events.x",
                    type = ExchangeTypes.TOPIC,
                    durable = "true"),
            key = {"order.created", "order.cancelled"}))
    public void handle(String eventPayload) {
        System.out.println("Billing received " + eventPayload);
    }
}
```

The annotation requests declaration of:

1. Durable queue `billing.orders.q`.
2. Durable topic exchange `orders.events.x`.
3. Two bindings from the exchange to the queue, with keys `order.created` and `order.cancelled`.
4. The listener consumes from **queue `billing.orders.q`**, rather than "listening directly" to the exchange.

```mermaid
flowchart LR
    P[Order producer] -->|order.created| X[Topic: orders.events.x]
    P -->|order.cancelled| X
    X -->|two bindings| Q[(billing.orders.q)]
    Q --> C[Billing listener]
```

Producer:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events.x", "order.created", orderId);
    }

    public void publishCancelled(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events.x", "order.cancelled", orderId);
    }
}
```

Because this example sends `String`, learners do not need to add a JSON converter yet. When sending JSON objects, producer and consumer must agree on schema, content type, and converter; conversion failures can happen before the listener method body ever runs.

### 4.2. How Direct, Topic, and Fanout Differ in `@Exchange`

| Exchange Type | Declaration Example | Routing Rule | Needs `key` in `@QueueBinding`? |
| --- | --- | --- | --- |
| Direct | `type = ExchangeTypes.DIRECT` | Binding key matches routing key exactly. | Yes, when using specific keys. |
| Topic | `type = ExchangeTypes.TOPIC` | `*` matches one word; `#` matches zero or more words, dot-delimited (`.`). | Yes, typically a routing key/pattern. |
| Fanout | `type = ExchangeTypes.FANOUT` | Delivers to all bound queues, ignoring routing keys. | Not required. |
| Headers | `type = ExchangeTypes.HEADERS` | Based on binding headers/arguments. | Typically uses binding arguments instead of routing keys. |

Example topic pattern for a subscriber interested in all order events:

```java
@RabbitListener(bindings = @QueueBinding(
        value = @Queue(
                value = "analytics.orders.q",
                durable = "true"),
        exchange = @Exchange(
                value = "orders.events.x",
                type = ExchangeTypes.TOPIC,
                durable = "true"),
        key = "order.#"))
public void collectOrderEvent(String payload) {
    System.out.println("Analytics: " + payload);
}
```

In a multi-service system, Billing and Analytics can declare two separate queues bound to `orders.events.x`; **each queue** maintains an independent backlog. If both services share `billing.orders.q`, they become competing consumers and will **not** both receive every event.

### 4.3. Fanout Exchange with a Temporary Subscription Queue

A temporary subscriber can create an anonymous queue bound to a fanout exchange:

```java
@RabbitListener(bindings = @QueueBinding(
        value = @Queue,
        exchange = @Exchange(
                value = "system.broadcast.x",
                type = ExchangeTypes.FANOUT,
                durable = "true")))
public void onBroadcast(String message) {
    System.out.println("Received broadcast: " + message);
}
```

Anonymous queues are typically non-durable, exclusive, and auto-delete, suited for subscriptions tied to the application's lifecycle. They do **not** retain historical events published before the binding was created and are unsuitable when offline backlog recovery is required.

If multiple instances all need to receive broadcasts independently, each instance can have its own temporary queue. If a group of instances needs to **share workload** and retain backlogs across restarts, use **one fixedly named durable queue** for that consumer group.

### 4.4. Multiple `@QueueBinding` Entries on the Same Listener

A listener can register multiple binding declarations:

```java
@RabbitListener(bindings = {
        @QueueBinding(
                value = @Queue(
                        value = "auditing.events.q",
                        durable = "true"),
                exchange = @Exchange(
                        value = "orders.events.x",
                        type = ExchangeTypes.TOPIC,
                        durable = "true"),
                key = "order.#"),
        @QueueBinding(
                value = @Queue(
                        value = "auditing.events.q",
                        durable = "true"),
                exchange = @Exchange(
                        value = "payments.events.x",
                        type = ExchangeTypes.TOPIC,
                        durable = "true"),
                key = "payment.#")
})
public void audit(String payload) {
    System.out.println(payload);
}
```

Both `@QueueBinding` entries reference the same queue `auditing.events.q` with **equivalent** properties, allowing this queue to receive messages from two exchanges. Keep payload schemas aligned: a single `audit(String)` method receiving both order and payment events will need to inspect message type/routing key or use a shared envelope during business processing.

Do not copy this pattern into multiple declarations with **the same queue name but different durable, exclusive, auto-delete, or arguments**; the broker will reject non-equivalent declarations.

### 4.5. Queue Arguments and Binding Arguments

`@QueueBinding` contains three metadata groups:

- `value = @Queue(...)`: target queue attributes and queue arguments.
- `exchange = @Exchange(...)`: exchange name/type/durability.
- `key` and `arguments` (if required by the binding type): conditions linking the exchange to the queue.

Example declaring a queue configured for dead-lettering:

```java
@RabbitListener(bindings = @QueueBinding(
        value = @Queue(
                value = "invoices.commands.q",
                durable = "true",
                arguments = {
                        @Argument(
                                name = "x-dead-letter-exchange",
                                value = "invoices.dlx"),
                        @Argument(
                                name = "x-dead-letter-routing-key",
                                value = "invoice.failed")
                }),
        exchange = @Exchange(
                value = "invoices.commands.x",
                type = ExchangeTypes.DIRECT,
                durable = "true"),
        key = "invoice.generate"))
public void generateInvoice(String invoiceId) {
    // Example focuses on declaration and does not detail retry handling.
}
```

Declaring `x-dead-letter-exchange` **does not** create the `invoices.dlx` exchange, DLQ, or destination dead-letter binding. Those resources must be provisioned separately. Furthermore, a listener exception does not automatically send messages to the DLQ: dead-lettering depends on the container's and broker's reject/requeue/retry policies.

**Production option:** If operations need to change DLX/TTL frequently, prefer RabbitMQ policies when the queue type supports them. Hardcoding `x-*` arguments in listeners makes redeclaration and policy changes more rigid.

## 5. What Does `RabbitAdmin` Do with Annotation Declarations?

`queuesToDeclare` and `bindings` create **resource declaration requests** from the listener configuration. For them to exist on RabbitMQ, Spring AMQP requires infrastructure such as `RabbitAdmin` and a connection with appropriate permissions.

```mermaid
sequenceDiagram
    participant S as Spring application context
    participant A as RabbitAdmin
    participant R as RabbitMQ broker
    participant L as Listener container
    S->>S: Scan @RabbitListener and register endpoint
    S->>A: Resource declarations from @Queue / @QueueBinding
    A->>R: exchange.declare / queue.declare / queue.bind
    R-->>A: Success or AMQP error
    L->>R: basic.consume(queue)
    R-->>L: Message deliveries
```

This is a logical diagram, not a guarantee of exact internal callback ordering across all Spring versions. A `@RabbitListener` bean successfully scanned by Spring **does not prove** the broker already has the exchange, queue, and bindings.

### 5.1. Conditions for Successful Declaration

1. The application connects to the **right RabbitMQ virtual host**.
2. `RabbitAdmin` or the corresponding auto-declaration mechanism is enabled and uses the right connection factory.
3. The user account has **configure** permissions on the resources to declare, plus appropriate read/write permissions for consuming/publishing and binding.
4. If resources already exist, their types/attributes/arguments do not conflict.
5. Declarations for the target exchange, queue, and binding actually succeed without channel errors like `PRECONDITION_FAILED` or `ACCESS_REFUSED`.

Spring Boot with the AMQP starter usually auto-configures `RabbitAdmin` when auto-configuration conditions are satisfied. In applications with multiple connection factories, multiple admins, or disabled auto-declaration, specify the responsible infrastructure explicitly; do not assume annotations create resources on **every broker**.

### 5.2. Idempotency and Declaration Conflicts

RabbitMQ allows redeclaring an existing queue/exchange when attributes are **equivalent**. That is why restarting an application with unchanged configuration is normally safe.

If `billing.orders.q` was originally a durable classic queue, but new code declares the same name as a quorum queue, RabbitMQ returns:

```text
PRECONDITION_FAILED - inequivalent arg 'x-queue-type'
```

This is **not** a request for the broker to upgrade the queue automatically. Never delete a production queue just to bypass the error: doing so can lose backlogged messages and disrupt consumers. Plan to create a new queue, migrate routing, drain old data, and only remove the old resource after verification.

### 5.3. Who Owns the Topology?

| Model | Typically Preferred Option | Reason |
| --- | --- | --- |
| Queue/exchange provisioned by platform | `queues` | Listener does not attempt to alter attributes of externally owned resources. |
| Internal work queue for a single service | `queuesToDeclare` or `@Bean Queue` | Service manages queue name and lifecycle. |
| Consumer owns queue and binding to domain event exchange | `bindings` | Complete subscriber routing is described near the listener. |
| Topology shared across multiple listeners/services | `Queue`/`Exchange`/`Binding` beans or centralized provisioning | Reduces duplication, simplifies migration reviews, and controls permissions. |
| Temporary subscription for fanout broadcast | `bindings` with anonymous queue | Each instance gets its own queue, receiving broadcasts during connection lifetime. |

Do not let a producer and multiple independent consumers declare the same exchange with different `type` values (direct/topic/fanout) or different durability. Even if matching declarations succeed, **who approves topology changes** must remain clear.

## 6. Property Placeholders, SpEL, and Environment-Specific Configuration

Hardcoding `dev.orders.q` or `prod.orders.q` in code easily leads to environment mix-ups. Resource names and routing keys can be placed in Spring configuration:

```yaml
app:
  rabbit:
    billing-queue: billing.orders.q
    order-exchange: orders.events.x
    created-key: order.created

spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
```

In annotations, metadata strings can reference Spring property placeholders:

```java
@RabbitListener(
        id = "billingOrdersListener",
        bindings = @QueueBinding(
                value = @Queue(
                        value = "${app.rabbit.billing-queue}",
                        durable = "true"),
                exchange = @Exchange(
                        value = "${app.rabbit.order-exchange}",
                        type = ExchangeTypes.TOPIC,
                        durable = "true"),
                key = "${app.rabbit.created-key}"))
public void consumeConfiguredEvent(String orderId) {
    System.out.println("Order: " + orderId);
}
```

This is **an alternative** to the Billing listener in Section 4.1: registering both on the same queue makes them competing consumers. In practice, exchange, queue, and routing key names must be aligned between producer and consumer, not treated merely as local property values.

Placeholders can also be used with `queues` or `queuesToDeclare`:

```java
@RabbitListener(queues = "${app.rabbit.billing-queue}")
public void consumeExisting(String orderId) {
    // Queue must be created elsewhere.
}

@RabbitListener(queuesToDeclare = @Queue(
        value = "${app.rabbit.billing-queue}",
        durable = "true"))
public void consumeDeclaringQueue(String orderId) {
    // Only declares the queue; does not create a binding to orders.events.x.
}
```

**These snippets are independent alternatives**, not recommended to be active together. Property placeholders and SpEL are resolved when Spring registers the endpoint/declaration; modifying external config does not automatically make a running listener switch queues immediately. If changing a queue name, verify lifecycle, bindings, and backlog, and restart/reconfigure endpoints cleanly.

### 6.1. Using SpEL to Reference a Bean

With `queues`, you can pull the name from an application-context `Queue` bean:

```java
@RabbitListener(queues = "#{@opsOrdersQueue.name}")
public void consumeQueueBean(String payload) {
    System.out.println(payload);
}
```

`@opsOrdersQueue` in SpEL refers to the **Spring bean** named `opsOrdersQueue`, not directly to a broker queue. Spring resolves the bean to read its name; `RabbitAdmin` still needs to declare it if the queue does not exist yet and the application owns the topology.

### 6.2. Do Not Use Annotations to Create Per-Message Dynamic Queues

`@RabbitListener` is processed when Spring registers containers, not on every incoming event. Calling a send API **does not re-run** `@QueueBinding` to create new queues. If a problem requires dynamic queues per customer or request, that is a separate provisioning/lifecycle problem requiring quotas, permissions, TTL, queue limits, and resource cleanup.

## 7. `@RabbitListener` and Listener Container Configuration

The three attributes covered here determine **which queues are listened to and what to declare**; they do not replace operational listener container settings.

```java
@RabbitListener(
        id = "emailJobsConsumer",
        queues = "emails.commands.q",
        concurrency = "2-4",
        autoStartup = "true")
public void consumeEmailJob(String jobId) {
    // Process job, ensuring idempotency on duplicate deliveries.
}
```

`concurrency = "2-4"` illustrates min–max consumers for **`SimpleRabbitListenerContainerFactory`**; direct listener container settings may differ. You can specify `containerFactory` to pick a dedicated factory with custom retry, converter, ACK, concurrency, or other characteristics.

| Configuration Group | Examples | Impact |
| --- | --- | --- |
| Consumption source | `queues`, `queuesToDeclare`, `bindings` | Queues and topology. |
| Listener lifecycle | `id`, `autoStartup` | Identification and when consumer containers start/stop. |
| Processing capacity | `concurrency`, prefetch via factory/Boot properties | Consumer count and unacked message count. |
| Data conversion | Factory's `MessageConverter` | AMQP body to Java DTO; can fail before reaching handler. |
| Delivery acknowledgement | `AcknowledgeMode.AUTO/MANUAL/NONE` | When broker receives ACK/NACK; distinct from queue declaration. |
| Errors, retry, DLQ | Error handler, retry advice, reject/requeue, DLX | Behavior when conversion or business processing fails. |
| Transactions | Appropriate transaction config | Affects commit/ACK timing; does not create distributed DB–broker transactions. |

Example Spring Boot configuration for a simple listener container:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
```

`AcknowledgeMode.AUTO` means **the Spring container actively ACKs when the listener succeeds according to policy**, not AMQP broker auto-ack. If the listener throws an exception, the container can reject/requeue/retry depending on configuration; **declaring a queue with a DLX does not guarantee every exception automatically goes to the DLQ**.

### 7.1. Managing Containers by Listener ID

You can use `RabbitListenerEndpointRegistry` to look up/start/stop containers:

```java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
class ListenerOperations {
    private final RabbitListenerEndpointRegistry registry;

    ListenerOperations(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void pauseEmailConsumer() {
        var container = registry.getListenerContainer("emailJobsConsumer");
        if (container != null) {
            container.stop();
        }
    }

    public void resumeEmailConsumer() {
        var container = registry.getListenerContainer("emailJobsConsumer");
        if (container != null) {
            container.start();
        }
    }
}
```

Stopping a listener **does not delete durable queues on the broker**. Messages continue accumulating if producers keep publishing and the queue/binding remains active. Stopping/starting a consumer is also not equivalent to switching `queues` to a new queue.

### 7.2. An Existing Queue Does Not Mean a Healthy Listener

Distinguish three states: **queue exists**, **consumer is registered**, and **business processing succeeds**. Management UI may show the queue intact while `consumer count = 0` when the app fails or the container is stopped. Conversely, a consumer may be running while endlessly requeuing schema-invalid messages. Monitor topology, containers, and business outcomes together.

## 8. Declaration Lifecycle: Startup, Restart, and Multi-Instance Deployment

A typical sequence:

1. Spring initializes the context, scans `@RabbitListener`, resolves placeholders/SpEL, and builds endpoint definitions.
2. Infrastructure prepares listener containers and `RabbitAdmin` according to configuration.
3. Once the connection is used, resources needing declaration are sent to the broker.
4. Listener containers begin consuming queues; the broker delivers messages and listeners process them.
5. After restarts or connection recovery, the framework may re-run declarations/consumer registrations per its recovery mechanism.

If the broker is offline, successfully scanning annotations does not guarantee declaration and consumption succeed at startup. Some listener containers offer retry/recovery mechanisms, with behavior depending on Spring AMQP/Boot versions.

### 8.1. Is It Safe for Multiple Instances to Declare Together?

**Yes**, if all instances issue **equivalent** declarations and are permitted to use the queue. For example, four Billing instances share the same `@RabbitListener(bindings=...)` for durable queue `billing.orders.q`. The broker maintains one queue, while multiple consumers share message processing.

**Unsafe** if:

- A new instance declares the queue as quorum while older instances still declare it as classic with the same name.
- One instance uses `durable=true` while another uses `durable=false`.
- Instances declare exchanges of different types or non-equivalent queue arguments.
- One version changes routing keys/TTL without coordinating with producers or other consumer groups.

During rolling deployments, maintain compatible topology contracts. When changing immutable attributes, create a new queue/exchange and build a migration plan; do not expect the broker to mutate existing queues automatically.

### 8.2. Work Queue or Publish–Subscribe?

| Requirement | Appropriate Design |
| --- | --- |
| Multiple identical workers sharing tasks | Multiple consumers reading **one durable queue**. |
| Billing and Analytics each receive every event | **One queue per service**; each bound to the event exchange. |
| Each instance receives broadcasts while online | Each instance owns a temporary/anonymous queue bound to fanout. |
| Offline subscriber still needs backlog upon returning | Fixed-name durable queue, not an auto-delete temporary queue. |

`@RabbitListener(queues = {"a.q", "b.q"})` does not copy messages from `a.q` to `b.q`. Similarly, registering two listeners with `queues = "a.q"` does not create pub–sub: both listeners compete for messages from a single queue.

## 9. Common Configuration Errors

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| Listener has `queues="x.q"`, but broker has no queue | `queues` does not auto-declare. | Provision the queue or use `queuesToDeclare`/`@Bean Queue`; check admin logs. |
| Published to exchange, but `queuesToDeclare` receives nothing | Created queue only, missing binding to custom exchange. | Switch to `bindings` or declare a `Binding` bean. |
| `PRECONDITION_FAILED - inequivalent arg` | Queue/exchange already exists with different attributes. | Compare queue type, durability, arguments; migrate instead of deleting production queues. |
| `NOT_FOUND - no queue` on container startup | Wrong name, vhost, or declaration failed. | Check `RabbitAdmin`, permissions, vhost, and missing-queue retry policy. |
| `ACCESS_REFUSED` when declaring/binding | User lacks configure/read/write permissions. | Check permissions on the vhost and resource owner. |
| Consumer count = 0 even though queue exists | Container not started, stopped, or disconnected. | Check registry ID, startup logs, connection, and health. |
| Publish confirmed, but queue shows no message | Unexpected routing, or message was already consumed. | Check bindings, publisher returns, ready/unacked counts, and consumer logs. |
| One service misses some events | Two services reading the same queue. | Create separate queues per subscriber group and bind to the same exchange. |
| Failed messages do not reach DLQ | Listener requeues, wrong target DLX/binding, or not provisioned. | Check error handler, ACK/NACK, policy, and dead-letter routing. |
| Anonymous queue disappears | Exclusive/auto-delete lifecycle when connection closes. | Use a fixedly named durable queue if backlog persistence is needed. |
| Changed queue name property, but listener still reads old name | Annotation resolved during endpoint registration. | Restart/reconfigure endpoint safely and update routing. |
| Payloads on two queues have different schemas | One method listens to both with an incompatible converter. | Split listeners or use a clear envelope/message type. |

### 9.1. Minimum Broker Permissions

On RabbitMQ, users generally need **configure** permissions on resources to declare, **read** to consume queues, and **write** to publish/bind per broker permission rules. Bindings also verify permissions on the appropriate source and destination.

If the platform pre-provisions topology:

- Consumers may be granted only **read** permission on their queues.
- Switching from `queues` to `queuesToDeclare` or `bindings` may require additional **configure/write** permissions.
- Do not grant broad admin rights just to bypass declaration errors. Pick the right topology owner or let the platform provision resources.

## 10. Hands-On Practice with RabbitMQ and Spring Boot

Run these examples on a test RabbitMQ instance or dedicated vhost; do not use queues holding business backlogs. This lab covers three independent scenarios to highlight differences between each attribute.

### 10.1. Exercise 1 — `queues` and an Unprovisioned Queue

1. Create `@RabbitListener(queues = "lab.existing.q")` with a method taking `String`.
2. **Do not create** `lab.existing.q` on RabbitMQ yet. Run the app and inspect logs: the listener cannot successfully consume a non-existent queue.
3. Provision the queue via RabbitMQ Management UI or a matching `@Bean Queue` with active auto-declaration.
4. Publish through the default exchange: `convertAndSend("", "lab.existing.q", "hello")`.
5. Observe the listener receiving the message. Explain why `queues` is not a queue declaration.

**Items to capture:** container/admin logs while the queue was missing, vhost name, queue properties, consumer count, and ready/unacked counts.

### 10.2. Exercise 2 — `queuesToDeclare` Automatically Declares the Queue

In a separate lab app or configuration:

```java
@RabbitListener(queuesToDeclare = @Queue(
        value = "lab.email.q",
        durable = "true"))
public void receiveLabEmail(String payload) {
    System.out.println("Email job: " + payload);
}
```

Start the application and verify `lab.email.q` appears on the broker. Send:

```java
rabbitTemplate.convertAndSend("", "lab.email.q", "EMAIL-42");
```

Verify the consumer receives the message; then try publishing to `lab.email.x` (an **uncreated** exchange) and record the resulting error. This proves `queuesToDeclare` does not implicitly create a custom exchange or binding.

### 10.3. Exercise 3 — `bindings` Creates Topology Automatically

Use the following listener in an isolated lab:

```java
@RabbitListener(bindings = @QueueBinding(
        value = @Queue(
                value = "lab.billing.q",
                durable = "true"),
        exchange = @Exchange(
                value = "lab.orders.events.x",
                type = ExchangeTypes.TOPIC,
                durable = "true"),
        key = "order.*"))
public void receiveLabOrder(String payload) {
    System.out.println("Billing received " + payload);
}
```

Publish each routing key:

| Routing Key | Expected to Route to `lab.billing.q`? | Reason |
| --- | --- | --- |
| `order.created` | Yes | `*` matches one word. |
| `order.cancelled` | Yes | `*` matches one word. |
| `order.created.eu` | No | Pattern allows only one word after `order.`. |
| `payment.failed` | No | Prefix does not match. |

Use Management UI to confirm the exchange type is **topic**, the queue is **durable**, and the binding key is `order.*`. If the listener is running and processing immediately, ready messages may stay at 0; inspect listener logs and delivery metrics instead of relying solely on queue depth.

### 10.4. Exercise 4 — Publish–Subscribe with Separate Queues

Create two subscribers:

- `lab.billing.q` bound to `order.created`.
- `lab.analytics.q` bound to `order.#`.

Publish an `order.created` event. Both queues receive separate copies of the event and ACK independently. Next, run **two Billing instances reading `lab.billing.q`**: verify each Billing message is normally delivered to only one instance rather than copied to every instance.

### 10.5. Exercise 5 — Non-Equivalent Declaration Error

In a test vhost:

1. Declare `lab.migration.q` as a durable classic queue.
2. Change the declaration **with the same name** to a quorum queue.
3. Observe the `PRECONDITION_FAILED` error and explain why this is not a queue-type upgrade.
4. Plan creating `lab.migration.v2.q`, updating bindings and consumers, and draining the old backlog before retiring the original queue.

Do not delete real queues to silence startup errors; deletion can lose unprocessed messages.

### 10.6. Exercise 6 — Failures Before and After the Listener Method

Declare valid `bindings`, but configure the listener to accept a DTO incompatible with the published JSON. Observe how converter errors can occur **before the method is invoked**. Then fix the DTO/converter, process normally, and verify ACKs.

Next, intentionally throw an exception from the listener method to test retry, requeue, and DLX (if configured). Note the distinction between:

- **Listener configuration:** which queue/exchange/binding is declared and consumed?
- **Message conversion:** can body/headers be converted into Java parameters?
- **Processing reliability:** on processing errors, what policy does the container apply for ACK/NACK/requeue?

These are three separate layers to test independently; never mistake a successful declaration for reliable consumer processing.

## 11. Testing Topology: What Should Be Verified?

A unit test directly calling a Java method **does not verify** that RabbitMQ has the queue, exchange, and binding. Integration tests against a real broker or equivalent RabbitMQ environment are recommended.

| Scenario | Evidence to Verify |
| --- | --- |
| `queues` points to existing queue | Queue exists and listener consumer is registered. |
| `queues` points to missing queue | Container logs/recovery behavior match config instead of silently appearing ready. |
| `queuesToDeclare` | Queue is declared with exact name and durability/arguments. |
| `bindings` | Exchange has expected type/durability, queue exists, binding has right key. |
| Topic key match/mismatch | Messages arrive only at intended queues across test cases. |
| Two independent subscribers | Each service has its own queue and receives expected events. |
| Two consumers on the same queue | Messages are load-shared, not duplicated to every instance. |
| Broker restart | Declarations and consumer registration/recovery behave as designed. |
| Queue name from placeholder | Targets the right environment/vhost, never pointing to production by mistake. |
| Inequivalent declaration | Test fails explicitly and does not destroy queues containing data. |
| Consumer failure | ACK/requeue/retry/DLQ follow config, independent of declaration. |

Example test verifying queue existence with `AmqpAdmin` (assuming a broker and Spring context):

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class RabbitTopologyTest {
    @Autowired
    AmqpAdmin admin;

    @Test
    void listenerQueueWasDeclared() {
        assertNotNull(admin.getQueueProperties("lab.billing.q"));
    }
}
```

This test only checks that **the queue exists**; it does not verify the exchange type or bindings. You need the Management API, a topology verification tool, or a publish-and-receive test on a test queue **with no competing listener** to verify routing. Using the same queue as an active listener can let the consumer grab the message before the test manually calls `receive`.

## 12. Review Questions

1. Does `@RabbitListener(queues = "orders.q")` automatically create the `orders.q` queue? Why or why not?
2. What is the practical difference between `queuesToDeclare` and `bindings`?
3. With `queuesToDeclare = @Queue(value = "emails.q", durable = "true")`, through which exchange does the producer send without declaring a separate binding?
4. A producer sends to `orders.events.x`, but the listener only uses `queuesToDeclare`: what component is missing?
5. Which components of RabbitMQ topology does `@QueueBinding` describe?
6. Does a fanout exchange require a binding routing key? Is an anonymous queue appropriate when a subscriber goes offline for long periods?
7. Is it always an error for multiple instances to declare the same durable queue name?
8. If two services both need every `order.created` event, why should there be two queues?
9. If an existing queue is classic, does changing `x-queue-type=quorum` in the annotation migrate its data automatically?
10. What role does `RabbitAdmin` play, and why is successfully scanning `@RabbitListener` not enough?
11. Does Spring `AcknowledgeMode.AUTO` mean the same thing as RabbitMQ broker auto-ack?
12. Does setting a queue name from a property placeholder automatically update a running listener when the property is edited externally?
13. Why is a unit test calling the Java listener method directly insufficient for testing bindings?
14. If a listener method never runs, how do you distinguish an undeclared queue, a converter error, and an unstarted container?

## 13. References

- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, `queues`, `queuesToDeclare`, `bindings`, and `@QueueBinding`.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `Queue`, `Exchange`, `Binding`, `Declarables`, and `RabbitAdmin`.
- [Spring AMQP — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): container lifecycle, concurrency, prefetch, and recovery.
- [Spring AMQP — Listener Endpoint Registry](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): managing listener containers by ID.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration of template, container, connection factory, and application properties.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue properties, lifecycle, and inequivalent declaration errors.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): direct, topic, fanout, default exchange, and bindings.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing message reception/ACK from publish confirmation.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter topology and conditions for routing failed messages.

**Key takeaway:** `queues` only tells the listener **which queue to read**; `queuesToDeclare` adds **queue declaration**; and `bindings` describes **queue + exchange + binding** so the consumer receives routed messages. Choose exactly one approach per `@RabbitListener`, manage resources via `RabbitAdmin` or proper provisioning, and always verify actual broker topology. Successful declaration is only the first prerequisite; message conversion, ACK/NACK, retry, dead-lettering, transactions, and observability still must be designed and tested independently.
