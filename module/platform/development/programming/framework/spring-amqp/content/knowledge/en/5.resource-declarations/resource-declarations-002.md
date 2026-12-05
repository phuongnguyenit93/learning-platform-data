# QueueBuilder, ExchangeBuilder, and BindingBuilder in Spring AMQP

When integrating **RabbitMQ with Spring AMQP**, sending messages with `RabbitTemplate` and receiving them with `@RabbitListener` depends on how the broker is configured: a message must go to an **exchange**, be routed via **bindings**, and finally land in a **queue**. The three builders `ExchangeBuilder`, `QueueBuilder`, and `BindingBuilder` let you describe that topology in Java instead of manually instantiating verbose configuration objects.

In the **Resource Declarations** chapter, this lesson focuses on how to design, register, and inspect queues, exchanges, and bindings for asynchronous processing flows; from there, it builds the foundation for delivery acknowledgements, retries, dead-lettering, transactions, and RabbitMQ observability.

After this lesson, you will be able to:

- Distinguish **creating Java objects** with `build()` from **declaring actual resources on the broker**.
- Choose suitable exchange types and queue properties.
- Use the three builders in Spring `@Configuration`, declared by `RabbitAdmin`.
- Create a complete event topology and a dead-letter route.
- Diagnose errors related to names, permissions, virtual hosts, routing keys, and mismatched resource properties.

## 1. What Do the Three Builders Solve?

```mermaid
flowchart LR
    P["OrderService<br/>RabbitTemplate"] -->|"basic.publish<br/>order.created"| E["Topic exchange<br/>orders.events"]
    E -->|"Binding<br/>order.created"| Q["Queue<br/>orders.created"]
    Q -->|"basic.deliver"| C["NotificationService<br/>@RabbitListener"]
```

| Resource | Builder | Returned Object | Role |
| --- | --- | --- | --- |
| **Exchange** | `ExchangeBuilder` | `TopicExchange`, `DirectExchange`, `FanoutExchange`, ... | Routes messages to queues |
| **Queue** | `QueueBuilder` | `Queue` | Stores messages for consumers to receive |
| **Binding** | `BindingBuilder` | `Binding` | Rule connecting an exchange to a queue |

All three builders reside in the `org.springframework.amqp.core` package. The key point is that **`build()` only creates resource descriptor objects in the JVM**; these objects must be registered/declared by `RabbitAdmin` or an administrative tool to appear on the broker.

In principle, each connection operates within a specific **virtual host**. A queue with the same name in two vhosts represents two separate resources.

## 2. QueueBuilder: Building Queue Definitions

### 2.1. Durable queue

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue ordersQueue = QueueBuilder
        .durable("orders.created")
        .build();
```

`durable("orders.created")` asks RabbitMQ to preserve the **queue definition** across restarts. This is usually the right configuration for long-lived business queues.

**Do not infer that a durable queue automatically guarantees all messages are durable.** You must still consider message properties, publisher confirms, queue type, broker policies, and error-handling mechanisms.

### 2.2. Temporary queue

```java
Queue sessionQueue = QueueBuilder
        .nonDurable("demo.session.reply")
        .exclusive()
        .autoDelete()
        .build();
```

- `nonDurable(...)`: does not ask to keep the queue definition across a broker restart.
- `exclusive()`: ties the queue to the declaring connection so other connections cannot use it as a normal queue; the broker deletes the queue when the owning connection closes.
- `autoDelete()`: the queue can be deleted after it has had at least one consumer and the last consumer unsubscribes.

Temporary queues can be useful for sessions or testing. When multiple instances share a queue, **you should not use a fixed name with `exclusive`** because connections may conflict. Temporary reply queue mechanisms in real applications typically use auto-generated names or connection-lifecycle solutions.

### 2.3. Important options

| Builder | Meaning | Notes |
| --- | --- | --- |
| `durable(name)` | Queue has a durable definition | Commonly used in production |
| `nonDurable(name)` | Non-durable queue | Temporary data, testing |
| `exclusive()` | Scoped to the declaring connection | Not suitable for shared queues |
| `autoDelete()` | Self-deletes based on consumer lifecycle | Understand when deletion occurs |
| `ttl(milliseconds)` | Sets default message TTL | May lead to dead-lettering or discarding |
| `maxLength(limit)` | Limits backlog size | Check overflow policy as well |
| `deadLetterExchange(name)` | Selects DLX for dead-lettered messages | Must declare the DLX and its binding |
| `deadLetterRoutingKey(key)` | Routing key when dead-lettering | Depends on bindings on the DLX |
| `quorum()` | Requests quorum queue type when supported | Cannot arbitrarily change type of an existing queue |

Example of a main queue with limit and DLX configuration:

```java
Queue processingQueue = QueueBuilder
        .durable("orders.processing")
        .ttl(120_000)                 // 120 seconds
        .maxLength(10_000)
        .deadLetterExchange("orders.dlx")
        .deadLetterRoutingKey("orders.failed")
        .build();
```

Options such as TTL, dead-lettering, and queue type are translated into **queue arguments** at declaration time. Exact capabilities depend on the Spring AMQP and RabbitMQ versions. For operational settings that need frequent adjustment, **RabbitMQ policies** may be better suited than hardcoding arguments, since a new definition can conflict with an existing queue.

## 3. ExchangeBuilder: Building Exchanges

Publishers send messages to an **exchange**, and then RabbitMQ uses the exchange type and bindings to route them. An exchange can exist without any queues bound to it.

### 3.1. Direct exchange

```java
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;

DirectExchange commands = ExchangeBuilder
        .directExchange("orders.commands")
        .durable(true)
        .build();
```

A direct exchange routes by **exact routing key match**. Binding key `order.create` will not match `order.created`.

### 3.2. Topic exchange

```java
import org.springframework.amqp.core.TopicExchange;

TopicExchange events = ExchangeBuilder
        .topicExchange("orders.events")
        .durable(true)
        .build();
```

Topic exchanges support pattern-based routing:

| Binding key | Matches | Does not match |
| --- | --- | --- |
| `order.created` | `order.created` | `order.cancelled` |
| `order.*` | `order.created` | `order.payment.completed` |
| `order.#` | `order.created`, `order.payment.completed` | `inventory.updated` |

The `*` character matches **exactly one component** separated by dots; `#` matches **zero or more components**. This is binding key syntax, not a search inside message content.

### 3.3. Fanout exchange

```java
import org.springframework.amqp.core.FanoutExchange;

FanoutExchange broadcast = ExchangeBuilder
        .fanoutExchange("orders.broadcast")
        .durable(true)
        .build();
```

A fanout exchange sends messages to **every bound queue**, ignoring the routing key. It fits when the same event needs to be delivered to multiple independent services.

Spring AMQP also supports `ExchangeBuilder.headersExchange(name)` to create a headers exchange, routing based on message headers and binding conditions rather than routing keys.

### 3.4. Exchange properties

| Property | Meaning |
| --- | --- |
| `durable(true)` | Preserves exchange definition across restarts, does not guarantee message durability by itself |
| `durable(false)` | Non-durable exchange |
| `autoDelete()` | Exchange may be deleted when no bindings remain per RabbitMQ semantics |
| Name and type | Must match any existing exchange of the same name in the vhost |

RabbitMQ also has the **default exchange** with the empty name `""` and automatic bindings to every queue by queue name. That is not an exchange you need to recreate with `ExchangeBuilder`.

## 4. BindingBuilder: Creating Paths from Exchange to Queue

Merely creating an exchange and a queue **does not create a route** to pass messages between them. A binding connects the two resources with an explicit rule.

### 4.1. Direct and topic bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;

Binding created = BindingBuilder
        .bind(ordersQueue)
        .to(events)
        .with("order.created");
```

Here, `ordersQueue` is the `Queue` object and `events` is the `TopicExchange` from the previous section. Messages published to exchange `orders.events` with routing key `order.created` will have a route to queue `orders.created`.

To receive all events matching `order.*`, you can use `.with("order.*")` if the exchange is a **topic** exchange. If the exchange is **direct**, `*` is just an ordinary character in the binding key, not a wildcard.

### 4.2. Fanout binding

```java
Binding broadcastBinding = BindingBuilder
        .bind(ordersQueue)
        .to(broadcast);
```

No `with(routingKey)` is needed because fanout ignores routing keys.

| Exchange | Illustrative Builder | Semantics |
| --- | --- | --- |
| Direct | `bind(queue).to(direct).with("order.created")` | Exact key match |
| Topic | `bind(queue).to(topic).with("order.*")` | Routing key pattern match |
| Fanout | `bind(queue).to(fanout)` | Ignores routing key |

A queue can have multiple bindings; an exchange can route to multiple queues. If a message matches multiple bindings pointing to the **same queue**, RabbitMQ does not create duplicate copies in that same queue just because multiple routes matched.

**Bindings do not have their own durable flag.** A binding's lifecycle is governed by the resources at both ends and broker semantics.

## 5. Complete Example in Spring `@Configuration`

Here is a simple configuration using all three builders. The project needs the Spring AMQP dependency for AMQP 0-9-1 matching the Spring Boot version and connection configuration to RabbitMQ.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopologyConfig {

    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created";
    public static final String ROUTING_KEY = "order.created";

    @Bean
    public TopicExchange ordersExchange() {
        return ExchangeBuilder.topicExchange(EXCHANGE)
                .durable(true)
                .build();
    }

    @Bean
    public Queue ordersCreatedQueue() {
        return QueueBuilder.durable(QUEUE)
                .build();
    }

    @Bean
    public Binding ordersCreatedBinding(
            Queue ordersCreatedQueue,
            TopicExchange ordersExchange) {
        return BindingBuilder.bind(ordersCreatedQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

Parameters of the `@Bean` method are injected by Spring from registered beans. In this example there is only one `Queue` and one `TopicExchange`, so type-based resolution is sufficient. In a system with multiple beans of the same type, use `@Qualifier` or explicit dependency injection configuration to avoid ambiguity.

The logical sequence of the configuration is:

1. `ExchangeBuilder` creates a `TopicExchange` object named `orders.events`.
2. `QueueBuilder` creates a `Queue` object named `orders.created`.
3. `BindingBuilder` creates a `Binding` object with key `order.created`.
4. When `RabbitAdmin` declares them, RabbitMQ receives the declaration commands over the current connection in the connected vhost.

### 5.1. Connecting to RabbitMQ

```yaml
# application.yml - use corresponding environment variables or secrets
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
```

The `/orders` vhost must exist and the user must have appropriate permissions to declare, publish, and consume. Exchanges, queues, and bindings are created **within the connection's vhost** and do not automatically propagate to other vhosts.

### 5.2. Sending and receiving messages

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
                OrderTopologyConfig.EXCHANGE,
                OrderTopologyConfig.ROUTING_KEY,
                orderId);
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {

    @RabbitListener(queues = OrderTopologyConfig.QUEUE)
    public void onOrderCreated(String orderId) {
        System.out.println("Received order " + orderId);
    }
}
```

`RabbitTemplate` sends the message to `orders.events` with key `order.created`, the binding routes it into the `orders.created` queue, and then `@RabbitListener` receives the message. The example uses `String` to focus on topology. For JSON or complex events, you need a message converter and a schema/contract between services.

**Do not equate successful publishing with successful processing.** Publisher confirms, returns, consumer acknowledgements, and retries are complementary mechanisms that must be designed separately.

## 6. From Java Beans to Actual Resources on RabbitMQ

`ExchangeBuilder`, `QueueBuilder`, and `BindingBuilder` do not call the broker themselves. Spring AMQP uses `RabbitAdmin` / `AmqpAdmin` to declare exchanges, queues, and bindings over the connection. In typical Spring Boot setups, the admin can be auto-configured and perform declarations once a connection is established.

```mermaid
sequenceDiagram
    participant S as Spring Context
    participant A as RabbitAdmin
    participant R as RabbitMQ
    S->>S: Create Queue / Exchange / Binding beans
    S->>A: Topology to declare
    A->>R: exchange.declare
    A->>R: queue.declare
    A->>R: queue.bind
    R-->>A: Declaration result
```

| Broker State | Possible Outcome |
| --- | --- |
| Resource does not exist yet; user has sufficient permissions | Broker creates the resource |
| Resource already exists with compatible properties | Repeated declaration usually succeeds |
| Same name but incompatible properties | `PRECONDITION_FAILED` and the channel is closed |
| Missing configure or binding permissions | `ACCESS_REFUSED` |
| Wrong virtual host | Resource appears in another vhost or connection is rejected |

**Do not treat editing a builder as an automatic migration.** For example, if the queue `orders.created` already exists as classic and durable, changing Java to `.quorum()` and redeploying does not mean the broker converts the queue while preserving data. You need a migration plan or an appropriate new queue name.

If you explicitly declare using the admin API, you can use:

```java
// Assuming AmqpAdmin admin and the objects from above are available:
admin.declareExchange(events);
admin.declareQueue(ordersQueue);
admin.declareBinding(created);
```

There is no need to declare manually again when `RabbitAdmin` already auto-declares that same topology.

### 6.1. Using Declarables when topology has many resources

Spring AMQP supports `Declarables` to group objects that need declaration:

```java
import org.springframework.amqp.core.Declarables;

@Bean
public Declarables orderDeclarables() {
    TopicExchange exchange = ExchangeBuilder
            .topicExchange("orders.events").durable(true).build();
    Queue queue = QueueBuilder.durable("orders.created").build();
    Binding binding = BindingBuilder
            .bind(queue).to(exchange).with("order.created");

    return new Declarables(exchange, queue, binding);
}
```

This is **an alternative registration approach** to the three separate `@Bean` methods in section 5. Within one application, choose a consistent organization style to avoid duplicate configurations that are hard to manage.

## 7. Dead-letter Topology Example Using Builders

An order-processing queue can forward dead-lettered messages to a dedicated exchange, from which they are routed to an error-tracking queue:

```mermaid
flowchart LR
    E["orders.events"] -->|"order.created"| Q["orders.created"]
    Q -->|"dead-letter"| D["orders.dlx"]
    D -->|"orders.failed"| F["orders.failed"]
```

The configuration below is **an independent example**; do not register this topology simultaneously with section 5 using the same names if they specify different queue arguments:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderDeadLetterTopology {

    @Bean
    public Declarables orderResources() {
        TopicExchange events = ExchangeBuilder
                .topicExchange("orders.events").durable(true).build();

        Queue mainQueue = QueueBuilder.durable("orders.created")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();

        Binding mainBinding = BindingBuilder
                .bind(mainQueue).to(events).with("order.created");

        DirectExchange dlx = ExchangeBuilder
                .directExchange("orders.dlx").durable(true).build();

        Queue failedQueue = QueueBuilder.durable("orders.failed").build();

        Binding failedBinding = BindingBuilder
                .bind(failedQueue).to(dlx).with("orders.failed");

        return new Declarables(
                events, mainQueue, mainBinding,
                dlx, failedQueue, failedBinding);
    }
}
```

**Explanation:** The main queue declares the DLX name and routing key to use when dead-lettering; `orders.dlx` and `orders.failed` still have to be created and bound separately. A message can be dead-lettered when a consumer rejects/nacks without requeue, TTL expires, queue limits are exceeded, or a delivery limit applies. A listener throwing an exception **does not necessarily** send the message straight to the DLQ, as Spring may retry or requeue depending on configuration.

For production environments, verify dead-lettering behavior per queue type, avoid DLX loops, and consider configuring DLX via policies to manage operational changes.

## 8. Common Declaration Errors

| Symptom | Possibilities to Check | Resolution Direction |
| --- | --- | --- |
| `PRECONDITION_FAILED - inequivalent arg` | Queue/exchange has the same name but differs in durability, type, or arguments | Compare definition against broker; perform safe migration if changes are needed |
| `ACCESS_REFUSED` | User lacks configure/write/read permissions on the current vhost | Verify permissions by resource name and vhost |
| `NOT_FOUND` when listener consumes | Queue is not declared or application connected to the wrong vhost | Check admin, queue name, and vhost |
| Publisher cannot get messages to the queue | Missing binding, wrong exchange type, or wrong routing key | Trace the route from exchange to queue |
| Multiple instances cannot share a temporary queue | `exclusive` queue with a fixed name | Change temporary queue design or use a shared queue |
| DLQ does not receive failed messages | DLX not bound, queue lacks DLX, container is requeuing | Check DLX arguments and error-handling policy |
| Queue disappears after restart | `nonDurable` or inappropriate configuration | Check durability and recovery capability |
| UI does not show exchange/queue | Wrong virtual host selected or admin did not declare | Select the right vhost, check connection and admin logs |

Having the same queue name does not mean you can freely change `durable`, queue type, `exclusive`, or arguments at any time. For a queue that already holds data, **do not delete it to fix a declaration error** without a plan to preserve messages and migrate the topology.

## 9. Hands-On Topology Verification

Assuming the application uses vhost `/orders` and a user with permissions, after the application establishes a connection you can inspect it with the RabbitMQ Management UI or CLI:

```bash
# Verify exchanges and routing types
rabbitmqctl list_exchanges -p /orders name type durable

# Verify queues, durability, and arguments
rabbitmqctl list_queues -p /orders name durable auto_delete arguments

# Verify exchange -> queue and routing key
rabbitmqctl list_bindings -p /orders source_name destination_name routing_key
```

Suggested verification sequence:

1. Check that `orders.events` exists and has a binding with key `order.created` to `orders.created`.
2. Call `OrderPublisher.publishCreated("ORD-1001")`; observe listener logs receiving `ORD-1001`.
3. Send a non-matching routing key, such as `order.cancelled` when only the `order.created` binding exists; verify the message does not enter this queue.
4. For the DLX model, configure the consumer to reject/nack without requeue in a test environment; observe the message moving from the main queue to `orders.failed`.
5. Check another vhost to confirm that topologies with the same name **are not shared** across vhosts.

If a message does not arrive, distinguish a **topology error** from a **delivery error**. Builders and bindings tell you whether a route exists; publisher confirms, publisher returns, consumer acknowledgements, and retry policies explain to what extent sending or processing succeeded.

## 10. Design Principles When Declaring Resources

- Name exchanges, queues, and routing keys to clearly reflect their purpose, e.g., `orders.events`, `orders.created`, and `order.created`.
- Choose **direct** for exact-key routing, **topic** when event patterns are needed, and **fanout** for broadcasting to multiple queues.
- Use durable queues for workloads that must survive restarts; avoid `exclusive`/`autoDelete` for long-lived shared queues.
- Design the declaration lifecycle: whether Spring `RabbitAdmin` self-declares or infrastructure tooling manages topology; avoid two conflicting configuration sources.
- Determine vhost, user permissions, DLX, TTL, and operational policies before deployment.
- Inspect actual broker resources and plan migrations when existing definitions differ from code.

**Remember:** `QueueBuilder` creates objects describing where messages are stored, `ExchangeBuilder` creates objects describing where routing happens, and `BindingBuilder` connects the two resources by a rule. Only when those objects are declared on RabbitMQ in the **right virtual host** do `RabbitTemplate` and `@RabbitListener` have a topology to exchange messages. Asynchronous processing reliability still requires publisher confirms, acknowledgements, retries, dead-lettering, idempotency, and proper observability.

### References

- [Spring AMQP Reference — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP Reference — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
