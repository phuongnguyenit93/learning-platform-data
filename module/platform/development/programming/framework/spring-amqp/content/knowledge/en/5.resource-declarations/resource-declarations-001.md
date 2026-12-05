# Queue, Exchange, Binding, and Spring AMQP Builders

In RabbitMQ, a producer typically **publishes messages to an exchange**. The exchange decides which queue(s) to route the message to via **bindings**, while consumers receive messages from queues. To integrate RabbitMQ with Spring AMQP reliably, we must describe the broker topology accurately from the start.

This lesson belongs to the **Resource Declarations** chapter of **SPRING_AMQP**, focusing on the three APIs `QueueBuilder`, `ExchangeBuilder`, and `BindingBuilder`, and how a Spring Boot application turns Java objects into actual resources on RabbitMQ. This knowledge lays the foundation for `RabbitTemplate`, `@RabbitListener`, delivery acknowledgements, retries, dead-lettering, transactions, and asynchronous system observability.

After this lesson, you will be able to:

- Distinguish between queue, exchange, binding, routing key, and consumer.
- Use builders to declare durable/temporary queues, direct/topic/fanout exchanges, and appropriate bindings.
- Recognize the roles of `RabbitAdmin`, `Declarables`, and `@QueueBinding` in the resource declaration process.
- Explain errors when redeclaring resources with inequivalent properties.
- Design a simple topology that can scale for multiple consumers, dead-lettering, and multi-service systems.

> Examples assume a Spring Boot project with the `org.springframework.boot:spring-boot-starter-amqp` dependency, RabbitMQ connection configuration, and an account with sufficient permissions in the virtual host. `Queue`, `Exchange`, `Binding`, and their builders reside in the `org.springframework.amqp.core` package.

## 1. What Does a RabbitMQ Topology Consist Of?

```mermaid
flowchart LR
    P[Producer: RabbitTemplate] -->|publish + routing key| X[Exchange: orders.events.x]
    X -->|binding: order.created| Q1[(billing.orders.q)]
    X -->|binding: order.*| Q2[(analytics.orders.q)]
    Q1 --> C1[Billing listener]
    Q2 --> C2[Analytics listener]
```

| Component | Responsibility | Example |
| --- | --- | --- |
| **Exchange** | Receives messages from producers and selects queues based on exchange type/bindings. | `orders.events.x` |
| **Queue** | Stores messages for consumers to receive and ACK/NACK according to configuration. | `billing.orders.q` |
| **Binding** | Links an exchange to a queue using a key, pattern, or arguments. | `orders.events.x` → `billing.orders.q`, key `order.created` |
| **Routing key** | String attached by the producer when publishing; some exchanges use it for routing. | `order.created` |
| **Consumer** | Receives messages from a queue; a queue can have multiple competing consumers. | `@RabbitListener(queues = "billing.orders.q")` |

Publish example:

```java
rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created", "O-42");
```

With the topic exchange in the diagram, the routing key `order.created` matches both bindings. **Each queue receives a copy of the message**, while multiple consumers on the same queue share the processing of that queue's messages.

**Distinguishing Java objects from broker resources:** `QueueBuilder`, `ExchangeBuilder`, and `BindingBuilder` only create configuration objects on the application side. A component like `RabbitAdmin` must send declaration commands over an AMQP connection for queues, exchanges, and bindings to actually exist on RabbitMQ.

## 2. Declaring a Queue with `QueueBuilder`

### 2.1. Durable queue

A work queue needs a stable name and to survive broker restarts:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class EmailQueueConfig {
    @Bean
    Queue emailJobsQueue() {
        return QueueBuilder.durable("jobs.email.q").build();
    }
}
```

`durable=true` ensures the **queue definition** persists across broker restarts according to RabbitMQ's storage capabilities. It does not guarantee that every message is durable: you must also consider message delivery mode, publisher confirms, queue type, replication, and broker storage health.

### 2.2. Queue properties

| Property | Meaning | Scenario |
| --- | --- | --- |
| `durable` | The broker persists the queue definition durably. | Job/order queues. |
| `exclusive` | Queue is restricted to the declaring connection; deleted when that connection closes. | Temporary reply queues or private subscriptions. |
| `autoDelete` | Queue deletes itself when the last consumer leaves after having had at least one consumer. | Queues for short-lived subscribers. |
| `arguments` | Extended broker parameters, typically `x-*` keys. | TTL, dead-letter, queue type. |

Example of a short-lived queue used by only one connection:

```java
@Bean
Queue temporaryResultsQueue() {
    return QueueBuilder.nonDurable("temp.results.q")
            .exclusive()
            .autoDelete()
            .build();
}
```

Do not use the same `exclusive` queue name across multiple application instances: other instances do not have permission to use the queue belonging to the connection that declared it. For a subscription that exists only during the lifetime of a single instance, you can choose `AnonymousQueue`:

```java
import org.springframework.amqp.core.AnonymousQueue;

@Bean
Queue temporarySubscription() {
    return new AnonymousQueue();
}
```

`AnonymousQueue` has a generated unique name and is non-durable, exclusive, and auto-delete by default. Its name is not stable across application lifecycles; therefore, do not use it for queues that need to retain a long-term backlog under a fixed name.

### 2.3. Queue arguments and queue type

Example of creating a **quorum queue**:

```java
@Bean
Queue paymentCommandsQueue() {
    return QueueBuilder.durable("payments.commands.q")
            .withArgument("x-queue-type", "quorum")
            .build();
}
```

Quorum queues fit certain fault-tolerance and replication needs; they have different operational, resource, and feature requirements compared to classic queues. Queue type is an architectural decision, **not an arbitrary property to change on an existing queue**.

Example of TTL for messages in a queue:

```java
@Bean
Queue shortLivedQueue() {
    return QueueBuilder.durable("events.short-lived.q")
            .ttl(60_000)
            .build();
}
```

`ttl(60_000)` sets `x-message-ttl` to 60 seconds. This is the time-to-live of messages in the queue, which differs from the expiration time of the **queue itself** (typically `x-expires`). Expired messages may be discarded or dead-lettered depending on broker configuration.

**Operational note:** Many parameters such as TTL or dead-lettering can also be set via **RabbitMQ policies**. For properties that may need to change without deleting/redeclaring the queue, consider using a policy when the feature supports it. `x-*` arguments set directly during declaration usually take precedence over regular policies; operator policies have their own precedence/limit mechanisms.

## 3. Declaring an Exchange with `ExchangeBuilder`

Each exchange type selects queues according to different rules:

| Exchange Type | Routing Mechanism | Example |
| --- | --- | --- |
| **Direct** | Binding key must match the routing key exactly. | `email.send`, `invoice.generate` |
| **Topic** | Matches routing key against patterns of dot-separated words. | `order.created`, `payment.failed` |
| **Fanout** | Sends to all bound queues, ignoring the routing key. | Broadcasting notifications to multiple systems. |
| **Headers** | Matches message headers against binding arguments. | Conditions based on multiple header attributes. |

### 3.1. Direct exchange

```java
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;

@Bean
DirectExchange jobsExchange() {
    return ExchangeBuilder.directExchange("jobs.commands.x")
            .durable(true)
            .build();
}
```

A binding key `email.send` only matches the routing key `email.send`. Symbols `*` or `#` **have no wildcard meaning in a direct exchange**.

### 3.2. Topic exchange

```java
import org.springframework.amqp.core.TopicExchange;

@Bean
TopicExchange orderEventsExchange() {
    return ExchangeBuilder.topicExchange("orders.events.x")
            .durable(true)
            .build();
}
```

Pattern rules for a topic exchange:

| Binding pattern | Routing key | Match? | Explanation |
| --- | --- | --- | --- |
| `order.*` | `order.created` | Yes | `*` matches one word. |
| `order.*` | `order.created.eu` | No | Has an extra word. |
| `order.#` | `order.created.eu` | Yes | `#` matches zero or more words. |
| `order.#` | `order` | Yes | `#` can match zero words. |
| `*.failed` | `payment.failed` | Yes | First part is any single word. |
| `*.failed` | `payment.retry.failed` | No | Pattern consists of only two words. |

### 3.3. Fanout exchange

```java
import org.springframework.amqp.core.FanoutExchange;

@Bean
FanoutExchange systemBroadcastExchange() {
    return ExchangeBuilder.fanoutExchange("system.broadcast.x")
            .durable(true)
            .build();
}
```

A fanout exchange does not need a routing key. If three queues are bound, each queue receives a copy of the message. If no queue/binding exists at publish time, a subscriber created later **will not automatically receive** messages published previously.

### 3.4. Default exchange with an empty name

RabbitMQ has a built-in direct **default exchange** named `""`. Every queue created has an implicit binding to this exchange with a routing key equal to the **queue name**:

```java
rabbitTemplate.convertAndSend(
        "", "jobs.email.q", "email-job-42");
```

No separate exchange or binding bean is needed for this sending approach; nor should you redeclare the default exchange. This approach is useful for demos and sending directly to a queue. For flexible event routing or scaling subscribers, create dedicated exchanges.

## 4. Declaring a Binding with `BindingBuilder`

Declaring an exchange and a queue only creates two resources. A **Binding** tells the exchange the destination queue and the routing condition.

### 4.1. Direct binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.beans.factory.annotation.Qualifier;

@Bean
Binding emailJobBinding(
        @Qualifier("emailJobsQueue") Queue queue,
        @Qualifier("jobsExchange") DirectExchange exchange) {
    return BindingBuilder.bind(queue)
            .to(exchange)
            .with("email.send");
}
```

`@Qualifier` selects the right bean when the context has multiple queues or exchanges of the same type. The bean name is a Spring wiring detail; the broker only sees the queue/exchange names and the binding key.

### 4.2. Topic binding

```java
@Bean
Binding orderBillingBinding(
        @Qualifier("billingOrdersQueue") Queue queue,
        @Qualifier("orderEventsExchange") TopicExchange exchange) {
    return BindingBuilder.bind(queue)
            .to(exchange)
            .with("order.*");
}
```

A topic binding `order.*` receives messages with routing key `order.created` or `order.cancelled`, but not `order.created.eu`. When interested in only one event type, use a specific binding key like `order.created`.

### 4.3. Fanout binding

```java
@Bean
Binding notificationsBroadcastBinding(
        @Qualifier("notificationsQueue") Queue queue,
        @Qualifier("systemBroadcastExchange") FanoutExchange exchange) {
    return BindingBuilder.bind(queue).to(exchange);
}
```

No `with(routingKey)` is needed because fanout ignores routing keys. A queue can have multiple bindings and receive messages from multiple exchanges; an exchange can also route to multiple queues.

## 5. Complete Example: Two Independent Subscribers

Suppose the Order service emits `order.created`, while Billing and Analytics receive the event through **two separate queues**:

```mermaid
flowchart LR
    P[Order service] -->|order.created| X[Topic: orders.events.x]
    X -->|order.created| QB[(billing.orders.q)]
    X -->|order.*| QA[(analytics.orders.q)]
    QB --> B[Billing consumer]
    QA --> A[Analytics consumer]
```

Full declaration of exchange, queues, and bindings using Spring configuration:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderTopologyConfig {
    @Bean
    TopicExchange orderEventsExchange() {
        return ExchangeBuilder.topicExchange("orders.events.x")
                .durable(true)
                .build();
    }

    @Bean
    Queue billingOrdersQueue() {
        return QueueBuilder.durable("billing.orders.q").build();
    }

    @Bean
    Queue analyticsOrdersQueue() {
        return QueueBuilder.durable("analytics.orders.q").build();
    }

    @Bean
    Binding billingOrdersBinding(
            @Qualifier("billingOrdersQueue") Queue queue,
            @Qualifier("orderEventsExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.created");
    }

    @Bean
    Binding analyticsOrdersBinding(
            @Qualifier("analyticsOrdersQueue") Queue queue,
            @Qualifier("orderEventsExchange") TopicExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("order.*");
    }
}
```

Producer:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String orderId) {
        rabbitTemplate.convertAndSend(
                "orders.events.x", "order.created", orderId);
    }
}
```

Two listeners for testing:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class BillingOrderListener {
    @RabbitListener(queues = "billing.orders.q")
    public void onOrderCreated(String orderId) {
        System.out.println("Billing received order " + orderId);
    }
}

@Component
class AnalyticsOrderListener {
    @RabbitListener(queues = "analytics.orders.q")
    public void onOrderEvent(String orderId) {
        System.out.println("Analytics received event " + orderId);
    }
}
```

In a microservices system, listeners usually belong to **different applications**. Each service owns its own queue, while the event exchange is agreed upon in the communication contract. If multiple applications declare the same shared exchange, they must use **equivalent** properties and clearly define who is responsible for managing topology changes.

This example uses a `String` payload to focus on routing; when sending objects or JSON, you need to align on schema, content type, converter, and message readability across application versions.

## 6. `RabbitAdmin`: Turning Java Beans into Broker Resources

Spring Boot with Spring AMQP can usually auto-configure `RabbitAdmin`. When auto-declaration is active and a connection to the broker is established, the admin looks for beans of type `Queue`, `Exchange`, `Binding`, and `Declarables` to perform `declare`.

```mermaid
sequenceDiagram
    participant S as Spring Context
    participant A as RabbitAdmin
    participant R as RabbitMQ
    S->>S: Initialize Exchange, Queue, Binding beans
    S->>A: Provide declarable beans
    A->>R: exchange.declare
    A->>R: queue.declare
    A->>R: queue.bind
    R-->>A: Success or AMQP channel exception
```

Having a `Queue` bean present in the context **does not prove** the queue has been created on the broker. Declaration still depends on connectivity, permissions, auto-declaration mode, resource type, and whether the broker accepts the properties.

### 6.1. Grouping declarations with `Declarables`

```java
import org.springframework.amqp.core.Declarables;

@Bean
Declarables invoiceDeclarables() {
    DirectExchange exchange = ExchangeBuilder
            .directExchange("invoices.commands.x")
            .durable(true)
            .build();

    Queue queue = QueueBuilder
            .durable("invoices.generate.q")
            .build();

    Binding binding = BindingBuilder.bind(queue)
            .to(exchange)
            .with("invoice.generate");

    return new Declarables(exchange, queue, binding);
}
```

`Declarables` groups multiple resources into a single bean for the admin to declare. The objects inside the group do not automatically become standalone injectable beans; if you need to reference them elsewhere, you can keep resource names in constants or organize dedicated configuration. Avoid declaring the same resource through multiple paths without a clear reason.

### 6.2. Direct declaration via `AmqpAdmin`

In administrative tools or controlled provisioning:

```java
import org.springframework.amqp.core.AmqpAdmin;

public void createMaintenanceQueue(AmqpAdmin admin) {
    admin.declareQueue(
            QueueBuilder.durable("ops.maintenance.q").build());
}
```

The command above sends the declaration directly to the broker. You should not create arbitrary queues for **every message**; this increases resource count and complicates monitoring, permissions, and cleanup.

## 7. Declaring Topology Directly at `@RabbitListener`

In addition to `@Bean`, Spring AMQP allows using `@QueueBinding`, `@Queue`, and `@Exchange` on a listener:

```java
import org.springframework.amqp.core.ExchangeTypes;
import org.springframework.amqp.rabbit.annotation.Exchange;
import org.springframework.amqp.rabbit.annotation.Queue;
import org.springframework.amqp.rabbit.annotation.QueueBinding;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class NotificationOrderListener {
    @RabbitListener(bindings = @QueueBinding(
            value = @Queue(
                    value = "notifications.order-created.q",
                    durable = "true"),
            exchange = @Exchange(
                    value = "orders.events.x",
                    type = ExchangeTypes.TOPIC,
                    durable = "true"),
            key = "order.created"))
    public void handle(String orderId) {
        System.out.println("Notify order " + orderId);
    }
}
```

When a suitable `RabbitAdmin` is present with sufficient permissions, the resources described by this annotation can be declared on the broker. Conversely, `@RabbitListener(queues = "billing.orders.q")` only tells the listener **the queue name to consume from**; the `queues` attribute itself **does not automatically create** the queue.

| Declaration Approach | When to Use | Points to Watch |
| --- | --- | --- |
| `@Bean Queue/Exchange/Binding` | Want an explicit topology and reusable declaration objects. | Requires accurate bean wiring. |
| `Declarables` | Group resources belonging to a single use case. | Elements do not automatically become standalone injectable beans. |
| `@RabbitListener(bindings=...)` | Listener owns its dedicated queue/binding. | Can be hard to observe when topology grows complex or declarations repeat. |
| Direct `AmqpAdmin` | Provisioning or controlled dynamic operations. | Sends declarations immediately; may fail due to permissions/broker properties. |

## 8. Declaring Dead-letter Exchange and Dead-letter Queue

A queue can declare a **dead-letter exchange (DLX)** to route dead-lettered messages, such as when rejected with `requeue=false`, when a message's TTL expires, or when hitting limit conditions defined by RabbitMQ.

```mermaid
flowchart LR
    P[Publisher] --> X[Main exchange]
    X --> Q[(payments.commands.q)]
    Q -->|reject / TTL / limit| DLX[payments.dlx]
    DLX -->|payments.dead| DLQ[(payments.dead.q)]
    DLQ --> O[Monitoring and error handling]
```

Example of a queue with a DLX and binding to a DLQ:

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
class PaymentDeadLetterConfig {
    @Bean
    DirectExchange paymentsDeadLetterExchange() {
        return new DirectExchange("payments.dlx");
    }

    @Bean
    Queue paymentsCommandsQueue() {
        return QueueBuilder.durable("payments.commands.q")
                .deadLetterExchange("payments.dlx")
                .deadLetterRoutingKey("payments.dead")
                .build();
    }

    @Bean
    Queue paymentsDeadLetterQueue() {
        return QueueBuilder.durable("payments.dead.q").build();
    }

    @Bean
    Binding paymentsDeadLetterBinding(
            @Qualifier("paymentsDeadLetterQueue") Queue queue,
            @Qualifier("paymentsDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("payments.dead");
    }
}
```

For the example to be a complete running flow, you still need a **main exchange and binding** to route messages into `payments.commands.q`. The snippet only focuses on the dead-letter portion.

In production, consider configuring dead-lettering via a **broker policy** if you need to change the DLX destination later without altering fixed queue arguments. Also verify exchange access permissions, routing, and queue properties. Do not assume every dead-letter scenario guarantees the message is stored successfully.

In particular, **declaring a DLX does not automatically route every exception to the DLQ**. The listener container might requeue on error; you need to coordinate ACK/NACK acknowledgement, retry policy, attempt limits, and dead-lettering.

## 9. Redeclaring Resources: Equivalent Succeeds, Different Fails

RabbitMQ declare commands can be safely repeated if the resource already exists with the **same name, type, and equivalent properties**. This allows applications to restart without having to create new queue names.

Now consider this scenario:

1. The first version creates `orders.q` with `QueueBuilder.durable("orders.q")`.
2. A later version changes it to `QueueBuilder.nonDurable("orders.q")`.
3. The application starts up and automatically redeclares it.
4. The broker may reject it with `PRECONDITION_FAILED` (AMQP reply code is usually `406`) due to differing `durable` property.

Similarly, changing `exclusive`, `autoDelete`, `x-queue-type`, or certain other arguments on an existing queue can cause a declaration error. Changing an exchange's type or durability can also be inequivalent to the existing exchange.

**Do not automatically delete production queues to bypass `PRECONDITION_FAILED`.** Deleting a queue can cause backlog loss and disrupt consumers. When you must change the queue type or properties that cannot be modified in-place, plan a topology migration.

| Change | Considerations |
| --- | --- |
| Adding a new queue | Add binding and consumer; ensure the backlog has somewhere to be processed. |
| Adding a binding to an existing queue | The queue may receive **additional message types**, which consumers must handle. |
| Renaming a queue | Messages remaining in the old queue do not automatically move to the new queue. |
| Switching from classic queue to quorum queue | Requires creating a new queue and a traffic cutover plan. |
| Changing DLX or TTL as client arguments | May require a suitable policy or migration instead of redeclaration. |
| Changing exchange type or durability | Check equivalence; consider a new exchange and updating publishers/bindings. |

A safe migration path typically includes: creating the new resources; verifying permissions and bindings; updating producers/consumers in the appropriate order; processing or moving the backlog in a controlled manner; monitoring `ready/unacked` message counts; and removing old resources only after confirming no dependent flows remain.

## 10. Naming and Defining Topology Ownership

In a multi-service system, clear conventions help avoid conflicts:

| Resource | Illustrative Name | Meaning |
| --- | --- | --- |
| Topic exchange | `orders.events.x` | Where order events are published. |
| Direct exchange | `emails.commands.x` | Where email job execution requests are sent. |
| Consumer queue | `billing.order-created.q` | Billing's dedicated backlog. |
| Dead-letter exchange | `payments.dlx` | Dead-letter routing target. |
| Dead-letter queue | `payments.dead.q` | Where failed messages are received. |
| Routing key | `order.created` | Event type, not a queue name. |

Some principles:

1. **Queues belong to subscribers:** If both Billing and Analytics need every `order.created` event, each gets its own queue. Instances of the same service can consume from a shared queue to distribute load.
2. **Exchanges and routing keys are the communication contract:** Producers and subscribers agree on exchange names, types, keys, and message schemas. Do not change them silently between deployments.
3. **Clear permissions:** Agree on whether applications self-declare resources or the platform/operations team provisions them beforehand; grant appropriate configure/read/write permissions.
4. **Avoid uncontrolled duplicate declarations:** Multiple applications declaring the same exchange can be valid if all properties are equivalent, but ownership over topology changes must be clear.
5. **Separate environments:** Use consistent virtual hosts, accounts, or naming conventions; prevent test applications from publishing into production queues.
6. **Control queue counts:** Do not create a new queue per user request without quotas and cleanup mechanisms; queues are real operational resources.

## 11. Common Declaration and Routing Errors

| Symptom | Cause to Check | Verification Direction |
| --- | --- | --- |
| `PRECONDITION_FAILED - inequivalent arg` | Queue/exchange already exists, but properties differ from the new declaration. | Compare `durable`, `autoDelete`, `exclusive`, queue type, and arguments. |
| `NOT_FOUND - no queue ...` | Listener points to a non-existent queue or admin declaration failed. | Check vhost, queue name, and `RabbitAdmin` logs. |
| `ACCESS_REFUSED` during declare/bind | Account lacks corresponding configure/read/write permissions. | Check user/vhost permissions. |
| Published successfully, but queue has no messages | Wrong exchange, binding, routing key, or consumer already picked it up immediately. | Check bindings, `ready`, `unacked`, and consumer logs. |
| Confirm succeeded, but message did not reach intended queue | Broker confirmed publish, but the message might be unroutable. | Check routing, `mandatory` + publisher returns, or alternate exchange. |
| Queue disappears unexpectedly | `exclusive`, `autoDelete`, `x-expires`, or policy. | Check properties and consumer/connection lifecycle. |
| Two services split events instead of both receiving them | Both are consuming from **one queue**. | Create a separate queue per subscriber group, bound to the same exchange. |
| Failed messages do not enter DLQ | Continuous requeue, missing DLX, or wrong binding/routing key. | Check listener ACK/NACK, retry, and dead-letter config. |
| Only broke after an application version update | Topology bean changed properties, converter, or listener config changed. | Compare before/after configs, dependency graph, and broker logs. |

**Three confirmation layers do not replace one another:** publisher confirm is feedback from the broker about publishing; consumer ACK confirms a delivery to the broker; and processing success status is business information. You cannot use a publisher confirm to conclude that a consumer has finished its work.

## 12. Practice and Self-Verification

### Exercise 1 — Direct exchange and exact routing

Create `jobs.commands.x`, `jobs.email.q`, and binding key `email.send`. Send two messages with routing keys `email.send` and `email.unknown` using `RabbitTemplate`. Observe which message enters the queue. Investigate what happens to unrouted messages when `mandatory` or an alternate exchange is not configured.

### Exercise 2 — Topic exchange with two subscribers

Create topic exchange `orders.events.x` and two queues: one bound to `order.created`, the other bound to `order.*`. Publish `order.created`, `order.cancelled`, and `payment.failed`. Build a table of which queues receive each message and explain why two consumers sharing one queue is not publish–subscribe.

### Exercise 3 — Queue properties and declaration errors

In a practice environment where you can intentionally delete data, create `demo.queue.q` with `durable=true`. Then change the code to `durable=false` and restart. Read the declaration error and describe a plan to migrate to a new queue instead of deleting a queue that already has a backlog in a real system.

### Exercise 4 — Configuring DLX

Starting from `PaymentDeadLetterConfig` in section 8, add a main exchange and binding for `payments.commands.q`. Create a controlled consumer to reject test messages with `requeue=false`. Verify that messages are routed to `payments.dead.q` and inspect the dead-letter-related headers when present.

### Exercise 5 — Observing actual broker state

After each exercise, open the RabbitMQ Management UI or an appropriate CLI to verify **resources on the broker**. Record exchange names, types, durability, queue names, auto-delete/exclusive flags, arguments, binding source/destination/key, and `ready/unacked` message counts. Compare actual results with Java beans and startup logs.

### Self-Check Questions

1. Is `QueueBuilder.durable(...)` enough to guarantee zero message loss under all broker failures? Why?
2. With a direct exchange, does binding key `order.*` receive `order.created`? What about a topic exchange?
3. Does `@RabbitListener(queues = "new.q")` automatically create `new.q` if it does not exist on the broker yet?
4. What role does `RabbitAdmin` play compared to `QueueBuilder`?
5. Why can changing `x-queue-type` in code not be treated as a migration from a classic queue to a quorum queue?
6. When a producer receives a successful publisher confirm but the consumer does not receive the message, what will you check?
7. Why should you not automatically delete a production queue when the broker reports `PRECONDITION_FAILED`?

## 13. References

- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): queues, exchanges, bindings, `RabbitAdmin`, and `Declarables`.
- [Spring AMQP – Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener` and annotation bindings.
- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, routing, and the default exchange.
- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): queue properties, durability, exclusive, and auto-delete.
- [RabbitMQ – Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and policies.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): two independent confirmation mechanisms.

**Key Takeaway:** `QueueBuilder`, `ExchangeBuilder`, and `BindingBuilder` describe the topology on the Spring side; `RabbitAdmin` or an equivalent declaration mechanism sends declarations to RabbitMQ. Only when exchanges, queues, and bindings are properly designed can `RabbitTemplate` publish along the right routes and `@RabbitListener` consume the right tasks. ACK, confirms, retries, dead-lettering, transactions, and monitoring build additional layers of guarantees on top of this topology.
