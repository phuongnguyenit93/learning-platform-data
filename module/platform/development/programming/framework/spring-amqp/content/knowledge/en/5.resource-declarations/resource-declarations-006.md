# Declarables and Organizing Related Resource Sets

## 1. Goal and Context

When integrating **RabbitMQ with Spring AMQP**, an application rarely needs just a single standalone queue. A business feature often needs an **exchange**, **queue**, **binding**, **dead-letter exchange**, and **dead-letter queue (DLQ)**. If declarations are scattered across multiple configuration classes, maintainers struggle to see how they form a single message route, making it easy to misname something or miss a binding when expanding features.

**`Declarables`** in Spring AMQP helps **group multiple AMQP 0-9-1 resource declaration objects into one logical set**. With a single `Declarables` bean, you can express the full topology of a feature; `RabbitAdmin` uses those declarations to interact with the broker when auto-declaration is enabled.

After this lesson, you will be able to:

- Distinguish `Declarable`, `Declarables`, `Queue`, `Exchange`, `Binding`, and `RabbitAdmin`.
- Use `@Bean Declarables` to manage the resources of a RabbitMQ feature.
- Organize topology by business group, including both the main message flow and dead-letter flow.
- Explain how automatic declaration operates on application startup and on reconnection.
- Know how to scope declarations when multiple connection factories or `RabbitAdmin` instances exist.
- Avoid confusing **infrastructure declaration** with **publish/consume/ack/retry**.
- Diagnose errors such as missing exchanges/queues, duplicate definitions, `PRECONDITION_FAILED`, and wrong vhosts.

This lesson belongs to the **Resource Declarations** chapter of the **SPRING_AMQP** module. The examples below use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings to build a foundation for asynchronous processing, then connect it to delivery confirmations, retries, dead-lettering, transactions, and system observability.

## 2. Core Concepts: What Makes Up a Topology?

In AMQP 0-9-1, a publisher sends a message to an **exchange** with a **routing key**. The exchange determines target queues via **bindings**. Consumers then receive messages from queues.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] -->|"publish: orders.created"| E["Direct Exchange<br/>orders.events"]
    E -->|"binding: orders.created"| Q["Durable Queue<br/>billing.orders"]
    Q --> C["Billing Service<br/>@RabbitListener"]
    Q -.->|"dead-letter when conditions met"| DLX["DLX<br/>orders.dlx"]
    DLX -->|"binding: orders.failed"| DLQ["DLQ<br/>billing.orders.dlq"]
```

| Object | Role | Example | Spring AMQP |
| --- | --- | --- | --- |
| Exchange | Receives messages from publishers and routes them | `orders.events` | `DirectExchange`, `TopicExchange`, `FanoutExchange`... |
| Queue | Holds messages for consumers to receive | `billing.orders` | `Queue`, `QueueBuilder` |
| Binding | Connects a queue to an exchange by routing rule | `orders.created` | `Binding`, `BindingBuilder` |
| Dead-letter exchange (DLX) | Receives dead-lettered messages from source queues | `orders.dlx` | A normal exchange, e.g., `DirectExchange` |
| Dead-letter queue (DLQ) | Queue receiving messages through the DLX and matching binding | `billing.orders.dlq` | A normal `Queue`, bound to the DLX |

**DLX and DLQ are not two mandatory special Java object types.** They are regular exchanges/queues configured and used for dead-lettering purposes. The source queue must know the DLX via an appropriate policy/argument; the DLQ must have a binding accepting the routing key used by the DLX. Merely creating a queue named `*.dlq` without configuring the path will not make failed messages flow into it automatically.

## 3. How Do `Declarable`, `Declarables`, and `RabbitAdmin` Differ?

| Component | Where It Lives | Responsibility |
| --- | --- | --- |
| `org.springframework.amqp.core.Declarable` | Spring AMQP abstraction | Interface representing a resource that can be declared; supports metadata such as whether to declare, target admins, and error handling |
| `Queue`, `Exchange`, `Binding` | Spring AMQP core | Classes describing each concrete resource and its properties |
| `org.springframework.amqp.core.Declarables` | Spring AMQP core | **Wrapper holding a collection** of `Declarable`s, typically packaging related exchange, queue, and binding into one bean |
| `org.springframework.amqp.core.AmqpAdmin` | Spring AMQP abstraction | Administrative API to declare/delete exchanges, queues, bindings |
| `org.springframework.amqp.rabbit.core.RabbitAdmin` | Spring Rabbit | Common implementation of `AmqpAdmin` for RabbitMQ, capable of auto-declaring from the Spring context |
| `RabbitTemplate` | Spring Rabbit | API to **send/receive** messages; does not replace `RabbitAdmin`'s topology management role |
| `@RabbitListener` | Spring Rabbit | Defines a consumer; may require an existing queue or use another configured declaration mechanism |

In essence:

- **`Declarable` = one resource to declare.** For example, a `Queue` or a `Binding`.
- **`Declarables` = a set of resources described together.** This set is **not** a new queue/exchange type on RabbitMQ.
- **`RabbitAdmin` = the component executing declarations over an AMQP connection/channel.** Creating `Declarables` does not send commands to the broker without an active admin mechanism.

```mermaid
flowchart TD
    SC["Spring ApplicationContext"] --> DC["Declarables bean"]
    DC --> EX["DirectExchange"]
    DC --> QU["Queue"]
    DC --> BI["Binding"]
    SC --> RA["RabbitAdmin"]
    RA -->|"read valid declarations"| DC
    RA -->|"exchange.declare"| BE["RabbitMQ Broker"]
    RA -->|"queue.declare"| BE
    RA -->|"queue.bind"| BE
```

The Java class or method name for each resource does not have to match the actual broker name. The real name lives in properties such as `new DirectExchange("orders.events")` or `QueueBuilder.durable("billing.orders")`.

### Why use `Declarables` when `@Bean Queue` and `@Bean Exchange` already exist?

Spring AMQP can also auto-declare when these objects are individual beans:

```java
@Bean
DirectExchange ordersExchange() {
    return new DirectExchange("orders.events");
}

@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("billing.orders").build();
}

@Bean
Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
    return BindingBuilder.bind(ordersQueue)
            .to(ordersExchange)
            .with("orders.created");
}
```

This approach is **completely valid** for small topologies. `Declarables` is useful when a feature involves many related resources or needs to return multiple objects of the same type (such as multiple queues and multiple bindings) under **one configuration bean**. It lets readers see the feature's entire routing path without hunting across scattered beans.

With a `Declarables` bean, the `Queue`/`Exchange`/`Binding` objects inside are **elements of the set**; do not assume they also exist as individual Spring beans for direct autowiring by type. If other code needs to reference them, use explicit name constants, expose separate beans by design, or retrieve them intentionally from the collection.

## 4. Complete Example: Resource Group for Order Creation Events

A system has two capabilities:

1. When Order Service creates an order, the publisher sends `orderId` to exchange `orders.events` with routing key `orders.created`.
2. Billing Service receives from queue `billing.orders`. If a message cannot be processed and is rejected **without requeue**, the broker routes it to `orders.dlx`, then into `billing.orders.dlq` via routing key `orders.failed`.

### 4.1. Adding the library

In a Spring Boot application, use the AMQP starter (so Spring Boot manages compatible versions through its BOM):

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The examples below use standard Spring AMQP APIs and do not depend on a specific minor version. When applying them to a project, verify your Java baseline, Spring Boot/Spring AMQP versions, and any API changes across releases.

### 4.2. Declaring one `Declarables` bean for the whole topology

```java
package example.messaging;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersTopology {

    public static final String ORDERS_EXCHANGE = "orders.events";
    public static final String ORDERS_QUEUE = "billing.orders";
    public static final String CREATED_KEY = "orders.created";

    public static final String DLX = "orders.dlx";
    public static final String DLQ = "billing.orders.dlq";
    public static final String FAILED_KEY = "orders.failed";

    @Bean
    public Declarables orderDeclarables() {
        // Main flow: orders.events -> billing.orders
        DirectExchange ordersExchange =
                new DirectExchange(ORDERS_EXCHANGE, true, false);

        Queue billingQueue = QueueBuilder.durable(ORDERS_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(FAILED_KEY)
                .build();

        Binding createdBinding = BindingBuilder.bind(billingQueue)
                .to(ordersExchange)
                .with(CREATED_KEY);

        // Dead-letter flow: orders.dlx -> billing.orders.dlq
        DirectExchange deadLetterExchange =
                new DirectExchange(DLX, true, false);

        Queue deadLetterQueue = QueueBuilder.durable(DLQ).build();

        Binding deadLetterBinding = BindingBuilder.bind(deadLetterQueue)
                .to(deadLetterExchange)
                .with(FAILED_KEY);

        return new Declarables(
                ordersExchange,
                billingQueue,
                createdBinding,
                deadLetterExchange,
                deadLetterQueue,
                deadLetterBinding);
    }
}
```

Details to read carefully:

- `new DirectExchange(name, true, false)` marks the exchange **durable** and **non-auto-delete**.
- `QueueBuilder.durable(name)` creates a durable queue definition; the broker preserves the queue structure across restarts according to its storage mechanism.
- `deadLetterExchange(DLX)` and `deadLetterRoutingKey(FAILED_KEY)` set the corresponding arguments on **the source queue**. The DLX and DLQ still need to be declared separately.
- `BindingBuilder.bind(queue).to(exchange).with(key)` creates a binding; `Binding` itself does not store messages.
- `new Declarables(...)` bundles everything into **one bean** for the admin to see. It does not open a connection or publish messages at the `return` line.
- Queue `durable` **does not by itself guarantee** all messages survive every failure. For high reliability, also consider message persistence, publisher confirms, broker policies, and how consumers acknowledge.

A single business flow may require multiple bindings or multiple destination queues. Merely adding elements to `Declarables` is not enough if bindings/routing keys do not match requirements. Treat the declaration set as a **verified topology diagram**, not a list of resource names.

### 4.3. Spring Boot configuration for connection and listener

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

With standard Spring Boot configuration and automatic `RabbitAdmin` creation active, the admin detects `Declarables` beans in the context and declares resources on the broker once a suitable connection is established. Defaults may depend on version/auto-configuration conditions; verify that `RabbitAdmin` actually exists and has auto-startup/auto-declare enabled in the application.

In this example, `default-requeue-rejected: false` illustrates **letting exceptions from the listener be rejected without requeue under the matching container behavior**, giving dead-lettering via DLX a chance to run. If retry advice, recoverer, manual ack, or a custom error handler is enabled, re-verify the final behavior. Do not assume every exception automatically goes to the DLQ.

**Security:** use dedicated credentials per application/vhost when deploying. RabbitMQ's default `guest` account is usually restricted to localhost connections.

### 4.4. Publishing and consuming with shared resource names

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventsPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventsPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                OrdersTopology.ORDERS_EXCHANGE,
                OrdersTopology.CREATED_KEY,
                orderId);
    }
}
```

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingEventsConsumer {
    @RabbitListener(queues = OrdersTopology.ORDERS_QUEUE)
    public void handleOrderCreated(String orderId) {
        // Use event ID/unique constraint to prevent duplicate processing.
        // Execute business logic to create a payment request.
        System.out.println("Billing requested for order " + orderId);
    }
}
```

Publisher and listener share **name constants** to reduce typos, yet independently deployed applications still need a consistent way to manage their **topology contract**. If both services declare `billing.orders` with different arguments, the broker may reject the second declaration.

The listener example above uses Spring's `AUTO` acknowledge mode: when the handler method completes successfully, the container sends an ack per its policy. This is **not** the RabbitMQ Java client's `autoAck=true` flag. If code fails, reject/requeue behavior depends on the container, retries, and error handler.

## 5. Choosing How to Organize `Declarables` Sets

A large module may contain **orders**, **payment**, and **notification** business groups. Split topology along clear ownership boundaries rather than cramming the entire system into a single giant bean.

```mermaid
flowchart TD
    C["MessagingTopologyConfig"] --> O["ordersDeclarables()"]
    C --> P["paymentsDeclarables()"]
    C --> N["notificationsDeclarables()"]
    O --> OA["orders.events<br/>billing.orders<br/>orders.dlx<br/>billing.orders.dlq<br/>bindings"]
    P --> PA["payments.events<br/>payments.retry / payments.dlq<br/>bindings"]
    N --> NA["notifications.events<br/>notifications.email<br/>bindings"]
```

### 5.1. One bean per feature

```java
@Configuration
class MessagingResources {

    @Bean
    Declarables orderResources() {
        DirectExchange exchange = new DirectExchange("orders.events");
        Queue queue = QueueBuilder.durable("billing.orders").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange)
                .with("orders.created");
        return new Declarables(exchange, queue, binding);
    }

    @Bean
    Declarables paymentResources() {
        DirectExchange exchange = new DirectExchange("payments.events");
        Queue queue = QueueBuilder.durable("email.payment-receipts").build();
        Binding binding = BindingBuilder.bind(queue)
                .to(exchange)
                .with("payments.completed");
        return new Declarables(exchange, queue, binding);
    }
}
```

Benefits:

- When changing a feature, you can see all of its resources in one place.
- Multiple `Declarables` beans are valid in the same context; no need for a single monolithic bean.
- Each group's list of exchanges, queues, bindings, and DLX/DLQ can be inspected independently.
- Name beans after **business semantics**, not generic names like `declarables1`, `declarables2`.

### 5.2. Extract name constants and avoid "scattered strings"

Adopt a consistent convention, for instance:

| Type | Example | Suggestion |
| --- | --- | --- |
| Exchange | `orders.events` | Express domain and role |
| Consumer queue | `billing.orders` | Name the **consumer/processing group** and event source |
| Routing key | `orders.created` | Name the event or task |
| DLX | `orders.dlx` | Distinguish dead-letter exchange |
| DLQ | `billing.orders.dlq` | Tie to the source queue |
| Retry queue | `billing.orders.retry` | If explicitly implementing retries via a dedicated queue |

Maintain clear contracts for resource names and exchange types. Changing a queue's **name** usually causes the broker to create a new queue rather than "renaming" the old one; data sitting in the old queue is not automatically moved to the new queue. Changing the exchange type or arguments of an existing queue name may be rejected by the broker.

### 5.3. When should you use separate individual beans?

Use separate `@Bean Queue`, `@Bean Exchange`, and `@Bean Binding` when you need to autowire individual objects as dependencies elsewhere, when the topology is small and still readable, or when administrative configuration requires referencing individual beans.

Use `Declarables` when you want to describe **a logically connected group**, create many resources of the same kind, or generate them systematically via configuration. Both approaches are supported by `RabbitAdmin` under appropriate conditions. Avoid declaring **the same resource twice with conflicting properties** from an individual bean and an element inside `Declarables`.

## 6. Auto-Declaration Lifecycle: From Spring Context to RabbitMQ

**A Spring bean being created does not mean the resource is immediately present on the broker.** General cycle:

```mermaid
sequenceDiagram
    participant Boot as Spring Boot
    participant Admin as RabbitAdmin
    participant Conn as ConnectionFactory
    participant Broker as RabbitMQ
    Boot->>Boot: Initialize @Bean Declarables
    Boot->>Admin: Provide beans registered in context
    Note over Admin,Conn: When a connection exists and auto-declare applies
    Conn->>Broker: Create AMQP connection
    Admin->>Broker: exchange.declare (orders.events, orders.dlx)
    Broker-->>Admin: Exchange declaration result
    Admin->>Broker: queue.declare (billing.orders, billing.orders.dlq)
    Broker-->>Admin: Queue declaration result
    Admin->>Broker: queue.bind (2 bindings)
    Broker-->>Admin: Binding declaration result
    Note over Boot,Broker: Listener/publisher uses created topology
```

`RabbitAdmin` typically declares by resource type group: **exchanges → queues → bindings**, which helps avoid binding errors referencing non-existent resources. The diagram is logical; exact ordering, connection timing, and exception handling depend on version and configuration.

### 6.1. Conditions for auto-declaration to work

- `OrdersTopology` must be scanned/imported by Spring so its `@Bean` method executes.
- The Spring context must have a `RabbitAdmin` matching the `ConnectionFactory` with auto-declaration enabled.
- Broker host, port, virtual host, and credentials must be correct; the user must have **configure** permissions for the resources to be created.
- `Declarable` elements must be permitted to be declared by the active admin (e.g., `shouldDeclare` is not disabled, target admin matches).
- Resource names and properties must not conflict with existing resources on the broker.

If a missing-queue error occurs before a listener runs, check **whether auto-declaration actually ran**, instead of just increasing listener retries.

### 6.2. Reconnection and redeclaration

When a connection drops and is re-established, `RabbitAdmin` can perform appropriate redeclarations. This helps restore deleted/lost resources (such as resources auto-deleted after disconnect). However:

- Individual declare commands are **not** an atomic transaction across the whole `Declarables`.
- If the broker accepts the exchange declaration but rejects the queue due to invalid arguments, you may see a **partially applied topology**.
- Declaring with the same name and properties is generally idempotent; **different properties** can trigger `PRECONDITION_FAILED`.
- Redeclaration does not guarantee messages sent or processed before the disconnect.
- For `autoDelete` or `exclusive` resources, understand lifecycles tied to consumers/connections and queue name management; do not arbitrarily replace durable queues with exclusive queues.

### 6.3. Imperative declaration with `AmqpAdmin`

If not using auto-declaration or when creating dynamic topology at runtime, you can call the administrative API explicitly:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;

public void declareManually(AmqpAdmin admin) {
    DirectExchange exchange = new DirectExchange("reports.events");
    Queue queue = new Queue("analytics.reports", true);

    admin.declareExchange(exchange);
    admin.declareQueue(queue);
    admin.declareBinding(
            BindingBuilder.bind(queue).to(exchange).with("reports.ready"));
}
```

The snippet above demonstrates API usage. Avoid both declaring at runtime and having another `Declarables` manage the same names with different properties. When running multiple application instances, every instance has the ability to declare, so agree on ownership and topology-change policies.

**Creating a `Declarables` bean after the context has finished initializing** does not guarantee `RabbitAdmin` will immediately detect/declare the new resources. For truly dynamic resources, call `AmqpAdmin` or design an explicit registration/sync lifecycle.

## 7. When Multiple Brokers, Vhosts, or RabbitAdmins Exist

In a simple system, one `ConnectionFactory` and one `RabbitAdmin` are usually enough. However, a system might have:

- One RabbitMQ broker/vhost serving order workflows.
- Another broker/vhost serving notifications or testing.
- One admin with topology-creation rights; message-handling clients having only minimal read/write permissions.
- Multiple application instances sharing a broker while owning distinct resources.

Putting **two RabbitAdmins** in the context without scoping can cause both to attempt declaring each other's resources (depending on default settings). `Declarable` objects support selecting **which admins should declare them** via metadata, and `RabbitAdmin` has an **explicit declarations only** option to work strictly with explicitly assigned declarations.

### 7.1. Scoping configuration principles

- Create a connection factory targeting the right vhost/broker for each admin.
- Attach each `Queue`, `Exchange`, and `Binding` to its target admin using `setAdminsThatShouldDeclare(...)` when needed.
- If using a `Declarables` bean, configure the target admin on **the elements inside**; do not assume naming the group alone is enough.
- When you want to prevent accidentally auto-declaring another admin's resources, consider `explicitDeclarationsOnly` mode per your API and deployment version.
- Verify `configure`/`write`/`read` permissions on the right vhost; **the same resource name in different vhosts represents separate entities**.

Conceptual example when a `RabbitAdmin` named `ordersAdmin` **already exists**:

```java
@Bean
Declarables ordersResourcesForAdmin(
        @org.springframework.beans.factory.annotation.Qualifier("ordersAdmin")
        org.springframework.amqp.rabbit.core.RabbitAdmin ordersAdmin) {
    DirectExchange exchange = new DirectExchange("orders.events");
    Queue queue = QueueBuilder.durable("billing.orders").build();
    org.springframework.amqp.core.Binding binding =
            BindingBuilder.bind(queue).to(exchange).with("orders.created");

    exchange.setAdminsThatShouldDeclare(ordersAdmin);
    queue.setAdminsThatShouldDeclare(ordersAdmin);
    binding.setAdminsThatShouldDeclare(ordersAdmin);

    return new Declarables(exchange, queue, binding);
}
```

This is **an alternative example** to the topology configuration in section 4, not an extra configuration to enable simultaneously for those same resources. In a real application, admins/connection factories and auto-declaration policies must be registered consistently; specific APIs and declaration modes may vary by Spring AMQP version. With multiple brokers, verify in practice that no admin accidentally creates topology in the wrong place.

## 8. How Does Declarables Relate to Retry, DLQ, Confirms, and Transactions?

`Declarables` is a **topology definition**, so it sets the stage for reliability mechanisms, yet **does not automatically enable** all of those mechanisms.

| Capability | What `Declarables` Can Define | What Still Must Be Configured |
| --- | --- | --- |
| Routing | Exchange, queue, binding with routing key | Publisher sending to the right exchange/routing key; check mandatory/returns when needed |
| Consumer ack | Destination queue | `@RabbitListener` container, `AUTO`/`MANUAL` ack, error-handling mechanism |
| Publisher confirm | Not a property of exchange/queue/binding | Connection factory, `RabbitTemplate` callbacks/correlation data |
| Listener retry | Can provide retry queue, DLX, bindings if using queue-based retry | Retry interceptor/advice, backoff, recoverer, or reject/requeue |
| Dead-letter | Source queue with DLX argument, DLX, DLQ, binding | Dead-letter triggers and proper reject/TTL/length/delivery-limit policies |
| Transaction | Can create resources that transactions operate on | Transaction/channel/`RabbitTemplate`/listener config; no transaction spans the declaration set |
| Observability | Consistent resource names for attaching metrics/alerts | RabbitMQ Management, metrics, logs, tracing, and business indicators |

### 8.1. Why is declaring a DLQ not enough?

The error path typically looks like:

```mermaid
flowchart TD
    Q["billing.orders"] --> L["@RabbitListener"]
    L --> R{"Processed successfully?"}
    R -->|Yes| ACK["Consumer ack"]
    R -->|No| DEC{"Container policy?"}
    DEC -->|"requeue=true"| Q
    DEC -->|"reject/nack, requeue=false"| DLX["orders.dlx"]
    DLX -->|"binding: orders.failed"| DLQ["billing.orders.dlq"]
```

When a listener fails, a message only moves to the DLQ **if** the broker decides to dead-letter it under matching conditions and routes it through the DLX successfully. If the container continuously requeues, the message can loop endlessly on the source queue. If the DLX/binding is wrong, the message may never reach the intended DLQ. You need a DLQ handling workflow: monitoring, error investigation, data correction, and controlled redrive.

Prefer managing DLX and TTL/retry via **broker policies** when flexible changes are needed without redeploying/altering queue arguments; settings baked into hardcoded `x-arguments` can be difficult to change once a queue exists. Do not declare conflicting policies simultaneously and assume the broker will reconcile them automatically.

### 8.2. Publisher confirms and returns are two distinct signals

Even when `Declarables` has created every exchange, queue, and binding, the publisher must account for:

- **Confirm**: the broker confirms handling the publish at the AMQP 0-9-1 protocol level; it does not mean the consumer has finished processing.
- **Return**: when mandatory is enabled and returns are supported, it can report messages that could not be routed to any matching queue.
- **Idempotency**: if the connection drops while waiting for a confirm, the publisher may be unsure whether the message reached the broker; retrying can produce duplicate messages. Consumers must deduplicate when redelivery is possible.

### 8.3. Transactions do not wrap `Declarables`

An AMQP message transaction has its own semantics at the channel and application levels; it **does not** turn the sequence `exchange.declare`, `queue.declare`, and `queue.bind` into an atomic topology operation. Do not confuse "grouping resources in one bean" with "an administrative transaction committed together".

## 9. Common Errors and How to Diagnose Them

| Symptom | Common Cause | Check and Resolution |
| --- | --- | --- |
| `Declarables` bean exists, yet broker has no queue | `@Configuration` not scanned; missing/disabled `RabbitAdmin`; no connection opened yet; wrong vhost or permissions | Check Spring bean registry, connection, RabbitAdmin auto-declare, and configure permissions |
| `PRECONDITION_FAILED` (typically `406`) on queue declaration | Queue with same name already exists with different durable, exclusive, auto-delete, or arguments | Compare broker properties with code/policies; perform an intentional migration instead of infinite retries |
| `NOT_FOUND` or bind error | Exchange/queue does not exist in selected vhost, wrong name, or missing declaration | Verify correct vhost, resource name, creation order, permissions, and actual bindings |
| Published message has no consumer receiving it | Binding does not match routing key; consumer points to another queue; listener not running | Inspect exchange bindings, queue depth, consumer count, returns, and application logs |
| Failed messages do not enter DLQ | Container requeues, missing DLX/DLQ binding, wrong routing key, or wrong policy | Observe reject/nack, `x-dead-letter-*`, retries, queue arguments/policies, and DLX bindings |
| Both admins declare resources onto unintended brokers | Multiple RabbitAdmins are not scoped | Assign target admins per `Declarable`, check explicit declarations only |
| Multiple instances declare topology at startup | Identical resources generally redeclare fine; differing arguments cause errors | Maintain a single topology contract, manage migrations and startup rollouts |
| Listener fails to start due to missing queue | Auto-declaration has not succeeded yet or listener checks queue before it exists | Check RabbitAdmin and startup logs before increasing retry counts |
| Same error reappears after reconnect | Admin redeclares, yet configuration is incompatible with broker | Fix topology/permission mismatch; reconnecting will not fix an invalid declaration |

**Do not use deleting a queue in production as a "quick fix" for `PRECONDITION_FAILED`.** Deleting a queue can cause loss of messages, consumers, or processing state. To change queue arguments or the type of an existing resource, you need a migration plan (new queue, switch producers/consumers, drain remaining messages, and rollback plan).

### 9.1. Verifying via Management UI or CLI

In a local/test environment, open the RabbitMQ Management UI and confirm:

1. `orders.events` and `orders.dlx` exist and are both direct exchanges.
2. `billing.orders` and `billing.orders.dlq` exist with the right durable property.
3. `billing.orders` has dead-letter exchange/routing key or equivalent policy.
4. Binding from `orders.events` to `billing.orders` uses `orders.created`.
5. Binding from `orders.dlx` to `billing.orders.dlq` uses `orders.failed`.
6. The consumer queue has an active listener, and unacked/ready message counts match reality.

If you have permission to use the RabbitMQ CLI:

```bash
rabbitmqctl -p / list_exchanges name type durable
rabbitmqctl -p / list_queues name durable arguments messages_ready messages_unacknowledged consumers
rabbitmqctl -p / list_bindings source_name destination_name routing_key
```

Depending on the RabbitMQ version, column names or option syntax may vary; consult `rabbitmqctl help` on the actual broker. The example uses vhost `/`; substitute your project's vhost if different. You do not need production edit permissions merely to observe if your organization provides appropriate read permissions.

## 10. Hands-On Lab: Extending a Resource Group

Start from `OrdersTopology` in section 4 and run on a local/test RabbitMQ instance.

### Part A — Adding a second consumer type

Requirement: when `orders.created` arrives, besides Billing, Inventory must receive the message independently. Instead of two consumers reading from **one queue** (competing for deliveries), create **a separate queue** and separate binding:

```java
Queue inventoryQueue = QueueBuilder.durable("inventory.orders").build();

Binding inventoryBinding = BindingBuilder.bind(inventoryQueue)
        .to(ordersExchange)
        .with(CREATED_KEY);

// Add inventoryQueue and inventoryBinding
// to new Declarables(...) of the same topology group.
```

This snippet goes **inside** `orderDeclarables()` from the previous example, where the `ordersExchange` variable is available. Using separate queues ensures each consumer group receives a copy routed to its own queue when the exchange has matching bindings.

### Part B — Observing the DLQ along the actual path

Create a test message that the listener intentionally rejects **without requeue** (only in a lab environment). Confirm the source queue decreases and the DLQ increases; inspect `x-death` or dead-letter metadata per broker/client when investigating the cause. If the message keeps returning to the source queue, check requeue/retry before editing `Declarables`.

### Part C — Testing redeclaration

Restart the application while the topology still exists on the broker. Verify the broker does not accidentally create duplicates just because beans are re-initialized. Next, in a test environment, alter an argument on an existing queue to observe `PRECONDITION_FAILED` and take away the lesson: **redeclaring resources is not schema migration**. Restore the test state after the experiment.

### Part D — Answering with a diagram

Draw the message path for three cases:

- `orders.created` to `billing.orders`.
- `orders.created` to `inventory.orders`.
- Message from `billing.orders` rejected without requeue to `billing.orders.dlq`.

Mark exchanges, queues, bindings, routing keys, ack/nack points, and where to observe `ready/unacked` message counts.

## 11. Design Principles to Maintain

1. **One `Declarables` group for one clear responsibility**; keep name constants consistent across publisher, binding, and listener.
2. **Distinguish declaration sets from actual infrastructure**: `Declarables` is a Spring description; `RabbitAdmin` and the broker determine whether declaration succeeds.
3. **Declare the full route**: creating a queue alone does not replace exchanges and bindings; declaring a DLQ alone does not guarantee dead-lettering works.
4. **Treat topology as a contract between services**; the same resource name must agree on type/arguments and must not be changed arbitrarily during rollouts.
5. **Configure admin/vhost explicitly** when multiple brokers or applications own different resources.
6. **Do not expect atomicity** from a `Declarables` group. Watch for partial topology creation errors and use safe migrations for incompatible changes.
7. **Monitor both infrastructure and message processing**: presence of exchanges/queues/bindings, queue depth, consumer count, unacked count, returns/confirms, retry/DLQ, and business errors.
8. **Verify against a real broker** in integration tests; unit tests that only check a `Declarables` bean contains the right objects do not prove routing/retry/ack work correctly.

## 12. Self-Assessment Questions

1. Why is `Declarables` not an exchange or queue type? Who actually sends `queue.declare` commands to RabbitMQ?
2. If `@Bean Declarables` contains two queues and three bindings, can you be sure those `Queue`s automatically become two independent Spring beans for autowiring? Why?
3. A `DirectExchange` already exists but is redeclared with the same name and a different exchange type. What can happen, and why might restarting the application fail to solve it?
4. Why do you need one queue for Billing and a separate queue for Inventory when both must process the same `orders.created` event?
5. `billing.orders.dlq` exists, yet failed messages still do not arrive in it. What will you check before changing the DLQ configuration?
6. In a system with two `RabbitAdmin`s pointing to two vhosts, how do you prevent one admin from accidentally declaring the other admin's resources?
7. `Declarables` has created all resources, yet the publisher still does not know whether an event reached the broker. What mechanism is needed, and how does it differ from consumer ack?
8. Does using one `Declarables` bean for exchanges, queues, and bindings turn topology updates into an atomic transaction? Explain.

**Remember:** `Declarables` organizes **sets of related RabbitMQ resources** in Spring AMQP, while `RabbitAdmin` executes declarations on the broker. Grouping by feature helps manage exchanges, queues, bindings, and DLQs consistently; system reliability still depends on proper routing, publisher confirms, acknowledgements, retry/dead-lettering, idempotency, suitable transactions, and operational observability.
