# FanoutExchange and Broadcasting Messages to Multiple Queues

In RabbitMQ, a single business event may need to be processed independently by multiple components. For example, when an order is created, the **billing** service needs to prepare an invoice, the **notification** service needs to send an email, and the **analytics** service needs to update reports. The producer should not have to send three separate times to three queues in its own code. Instead, we can publish **one message to a fanout exchange** and let RabbitMQ distribute a copy of that message into every queue bound to that exchange.

This lesson belongs to the **Message Routing** chapter of the **SPRING_AMQP** module, focusing on how to declare `FanoutExchange`, `Queue`, and `Binding`, publish with `RabbitTemplate`, and consume with `@RabbitListener`. It also explains the boundaries of the broadcast model along with considerations for acknowledgements, retries, dead-lettering, durability, and observability when building reliable asynchronous processing.

## 1. How does a fanout exchange work?

A **fanout exchange** forwards a message to **every queue bound** to that exchange at the moment RabbitMQ routes the message. It **ignores the routing key**. Each matched queue receives an independent copy so consumers on different queues can process at their own pace.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] -->|"publish 1 message"| X{{"orders.events.fanout<br/>FanoutExchange"}}
    X -->|"binding"| Q1[("orders.billing")]
    X -->|"binding"| Q2[("orders.notification")]
    X -->|"binding"| Q3[("orders.analytics")]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Notification consumer"]
    Q3 --> C3["Analytics consumer"]
```

In the diagram above:

1. The producer emits an `orders.created` event to the `orders.events.fanout` exchange.
2. RabbitMQ inspects the **exchange's** bindings; because it is a fanout exchange, every linked queue is a destination.
3. The three queues `orders.billing`, `orders.notification`, and `orders.analytics` receive their respective copies.
4. Each consumer reads from **its own queue**. If the notification consumer goes offline temporarily, the other consumers can continue running.

Fanout fits the problem of **one event having multiple independent processing groups**. It is not a way to split one queue's workload across multiple consumers: multiple consumers reading from the **same queue** is normally the competing consumers pattern, where each delivery is handed to one consumer at a time.

### Components to distinguish

| Concept | Role | In this example |
| --- | --- | --- |
| **Producer** | Creates events and sends messages | Order Service |
| **Exchange** | Receives messages from producers and routes them to queues | `orders.events.fanout` |
| **Queue** | Stores messages waiting for consumers to process | `orders.billing`, `orders.notification`, `orders.analytics` |
| **Binding** | Links a queue to an exchange | Each queue has a binding to the fanout exchange |
| **Routing key** | Publish attribute that some exchanges use to choose destinations | **Ignored by a fanout exchange** |
| **Consumer** | Receives deliveries from a queue and runs business logic | The respective `@RabbitListener` handlers |

### How does fanout differ from direct and topic?

| Exchange type | Routing condition | When appropriate |
| --- | --- | --- |
| `FanoutExchange` | Sends to all bound queues; ignores routing key | Broadcasting events to multiple departments/services |
| `DirectExchange` | Compares message routing key and binding key by exact match | Selecting queues per task type |
| `TopicExchange` | Matches binding key patterns against routing key, such as `orders.*` and `orders.#` | Multiple event types requiring topic-based subscriptions |
| `HeadersExchange` | Routes based on header attributes specified in bindings | Header-driven routing conditions |

If the same exchange carries multiple event types like `orders.created` and `orders.cancelled` and each group needs different filtering **at the RabbitMQ level**, consider `TopicExchange`. Fanout will deliver **both** types to all bound queues. Consumers can filter in code, but messages will still enter the queues and create extra traffic.

## 2. Setting up the Spring Boot project

A Spring Boot application can use Spring AMQP through its starter, letting Spring Boot manage compatible library versions:

```xml
<!-- pom.xml: dependency in a project that already has Spring Boot parent/BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Suppose a local environment has RabbitMQ running at `localhost:5672`. Configure `src/main/resources/application-local.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

The values above are **placeholder values for a practice broker**: the user and vhost must be created beforehand and granted permissions for the topology. When using another RabbitMQ instance, replace them with real settings. Do not commit production credentials to a repository; use environment variables or a secret manager. If the app runs inside another Docker container, `localhost` will not point to the RabbitMQ container.

## 3. Declaring the fanout exchange, queues, and bindings

This is the most important step: **create three separate queues** and bind all three to the **same** `FanoutExchange`. Example using Spring AMQP beans:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderFanoutTopology {
    public static final String EXCHANGE = "orders.events.fanout";
    public static final String BILLING_QUEUE = "orders.billing";
    public static final String NOTIFICATION_QUEUE = "orders.notification";
    public static final String ANALYTICS_QUEUE = "orders.analytics";

    @Bean
    public FanoutExchange orderFanoutExchange() {
        return new FanoutExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue billingQueue() {
        return QueueBuilder.durable(BILLING_QUEUE).build();
    }

    @Bean
    public Queue notificationQueue() {
        return QueueBuilder.durable(NOTIFICATION_QUEUE).build();
    }

    @Bean
    public Queue analyticsQueue() {
        return QueueBuilder.durable(ANALYTICS_QUEUE).build();
    }

    @Bean
    public Binding billingBinding(
            @Qualifier("billingQueue") Queue queue,
            @Qualifier("orderFanoutExchange") FanoutExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange);
    }

    @Bean
    public Binding notificationBinding(
            @Qualifier("notificationQueue") Queue queue,
            @Qualifier("orderFanoutExchange") FanoutExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange);
    }

    @Bean
    public Binding analyticsBinding(
            @Qualifier("analyticsQueue") Queue queue,
            @Qualifier("orderFanoutExchange") FanoutExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange);
    }
}
```

In this configuration:

- `new FanoutExchange(EXCHANGE, true, false)`: a **durable**, non-auto-delete exchange. Durable exchanges survive broker restarts according to the broker's metadata persistence mechanism.
- `QueueBuilder.durable(...)`: requests a durable queue. **A durable queue alone does not guarantee all messages survive restarts**; messages also depend on delivery mode, queue type, and broker storage mechanisms.
- `BindingBuilder.bind(queue).to(exchange)`: creates a binding to a fanout exchange, **without** `.with("routing.key")`. This differs from direct or topic exchanges.
- `@Qualifier`: explicitly specifies which queue to inject into each binding; without it, three `Queue` beans of the same type would cause ambiguous wiring.

When Spring Boot auto-configures `RabbitAdmin` and connects to the broker successfully, `Exchange`, `Queue`, and `Binding` beans can be declared on RabbitMQ. Actual declaration still depends on auto-configuration conditions and AMQP account permissions. In production, coordinate with infrastructure-managed topology to avoid declaration conflicts.

**Do not arbitrarily alter attributes of an existing queue.** For example, declaring a queue with the same name but different `durable`, queue type, or certain arguments can trigger `PRECONDITION_FAILED`; plan topology migrations properly.

## 4. Publisher: sending once with RabbitTemplate

The producer only needs to know the exchange name and event content. With a fanout exchange, the routing key parameter can be left as an empty string:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String eventJson) {
        rabbitTemplate.convertAndSend(
                OrderFanoutTopology.EXCHANGE,
                "", // FanoutExchange ignores routing key
                eventJson
        );
    }
}
```

Sample JSON payload for illustration:

```json
{
  "eventId": "ef681084-0645-4b6e-a355-1710f4c4c211",
  "type": "orders.created",
  "orderId": "ORD-1001",
  "occurredAt": "2026-01-15T10:15:30Z"
}
```

In the publisher code above, `eventJson` is a **JSON string**, so with common string-capable message converters, consumers can receive a `String`. If the application sends Java DTOs/records directly, configure a JSON message converter and agree on an explicit schema. Do not assume every converter turns POJOs into JSON automatically.

**Important note:** `convertAndSend(...)` completing does not mean all three queues received the message, nor does it prove all three consumers finished processing business logic. Configure publisher confirms/returns and inspect the broker if you want to verify publish/routing outcomes.

## 5. Consumer: each group reads its own queue

For three systems to process the same event, each group uses **its own queue**, even if they run within one demo application:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(BillingOrderListener.class);

    @RabbitListener(queues = OrderFanoutTopology.BILLING_QUEUE)
    public void onEvent(String message) {
        log.info("Billing received event: {}", message);
        // Create invoice data, ensuring duplicate processing is safe.
    }
}
```

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(NotificationOrderListener.class);

    @RabbitListener(queues = OrderFanoutTopology.NOTIFICATION_QUEUE)
    public void onEvent(String message) {
        log.info("Notification received event: {}", message);
        // Send notification according to business logic.
    }
}
```

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AnalyticsOrderListener {
    private static final Logger log =
            LoggerFactory.getLogger(AnalyticsOrderListener.class);

    @RabbitListener(queues = OrderFanoutTopology.ANALYTICS_QUEUE)
    public void onEvent(String message) {
        log.info("Analytics received event: {}", message);
        // Update reporting data.
    }
}
```

These are three **independent** classes; in a microservices system, each service typically packages only the listener and configuration for its own queue. Exchange/queue/binding resources can be managed centrally or declared by applications under a consistent convention.

When an event is published, each queue receives a corresponding message; each listener processes deliveries from its own queue. If `BillingOrderListener` fails, that **does not automatically roll back** the messages in `orders.notification` or `orders.analytics`.

## 6. Hands-on broadcast verification

### 6.1. Sending a test message in the local profile

To reproduce this with the code above without adding Spring Web, you can create an `ApplicationRunner` restricted to the `local` profile:

```java
import java.util.UUID;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("local")
public class FanoutDemoRunner implements ApplicationRunner {
    private final OrderEventPublisher publisher;

    public FanoutDemoRunner(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Override
    public void run(ApplicationArguments args) {
        String eventId = UUID.randomUUID().toString();
        String json = "{\"eventId\":\"" + eventId
                + "\",\"type\":\"orders.created\",\"orderId\":\"ORD-1001\"}";
        publisher.publishCreated(json);
    }
}
```

Start the application with the `local` Spring profile. The runner sends one message after the context initializes; listeners receive the message once the broker connection and queues are ready. If the network or RabbitMQ is not ready yet, the runner's publish may fail; that is useful for catching errors in a demo, but you should not use such a runner to publish business events upon production restarts.

### 6.2. Observing the results

In the RabbitMQ Management UI, open the configured virtual host and inspect the `orders.events.fanout` exchange and the three queues. Verify:

1. The exchange has **type = fanout** and has bindings to all three queues.
2. All three listeners are connected to their respective queues; the logs `Billing received event`, `Notification received event`, and `Analytics received event` share the same `eventId`.
3. With running listeners, messages can be consumed quickly so **Ready** returns to 0 almost immediately. Do not infer "unrouted" simply because the queue looks empty.
4. Try **stopping only the notification consumer**, then publish another event: `orders.notification` can accumulate messages while the other two groups keep processing. When the notification consumer starts again, it reads the backlog according to queue/consumer settings.
5. Inspect `Ready`, `Unacked`, total consumer count, and publish/deliver rates in the Management UI; when testing ACK/retry, intentionally raise an error in one listener to observe the isolated impact on that queue.

**Routing key experiment:** change `""` in the publish call to `"orders.created"` or `"unknown.key"`. With the same fanout exchange and bindings, the fanout result **does not change**, because the exchange does not use the routing key.

### 6.3. When no bindings exist

If no queue is bound at publish time, the fanout exchange has **no destination to route to**. Under default configuration, the message reaches no queue and may be dropped; if `mandatory`/publisher returns or a suitable alternate exchange is enabled, you can observe or handle unroutable messages.

**Fanout does not store history to replay to queues created later.** When a new service is deployed, it receives only messages routed **after its queue binding exists**, unless the system has a separately designed replay mechanism.

## 7. Distinguishing broadcast across queues vs. scaling consumers

Two configurations look similar but have very different meanings:

| Pattern | Queue count | Typical behavior | Purpose |
| --- | --- | --- | --- |
| One fanout exchange bound to **three queues** | 3 | Each queue receives a copy of the message | Three business groups processing independently |
| One queue with **three consumers** | 1 | Each message from the queue is handed to one of the competing consumers at a time | Increasing throughput for a single processing group |
| One fanout exchange bound to three queues, **each queue having multiple consumers** | 3 | Each group receives its own copy; instances within a group share load internally | Pub/sub and horizontal scale-out together |

Suppose three replicas of the `billing` service all need to share load: have all three read from the **same** `orders.billing` queue. If each replica creates its own separate queue and binds it to the fanout exchange, every event will be received by all three replicas, easily causing duplicate invoices.

Conversely, if `billing` and `notification` read from the same queue, a message will normally be delivered to only one of them, breaking the requirement that "both business domains must receive the event." Therefore, design the number of queues based on **the number of independent processing groups**, not the number of instances.

## 8. Reliable design: fanout does not guarantee successful processing

### 8.1. Durability and queue existence

`durable` exchanges and queues help topology survive broker restarts according to broker support mechanisms. To improve message durability, you must also consider **message delivery mode**, queue type (such as quorum queues when HA is required), storage mechanisms, and publish confirmations.

Fanout only routes to **queues already bound at publish time**. If a service is stopped while its queue still exists, the queue can retain the backlog; if the queue was deleted or never created, there is nowhere to receive its copy.

### 8.2. Publisher confirms and returns

Spring AMQP/RabbitMQ provides publisher confirms and returns, but they answer **different questions**:

- **Publisher confirm:** RabbitMQ confirms broker-level processing of the publish according to the configured mode and resource type; it **does not mean** all consumers succeeded.
- **Publisher return:** When `mandatory` is enabled and an unroutable message is returned, the producer can learn that the message reached no queue under the active routing rules. It **does not alert** that "one of the three expected queues was missing" as long as the message still routed to the other queues.
- **Consumer ACK:** Each queue/delivery has its own consumer acknowledgement. An ACK from `billing` is not an ACK from `notification` or `analytics`.

If the business requires **all three groups to always receive the event**, validating topology and expected binding counts must be part of deployment/monitoring procedures. A single publisher confirm is not a certificate that every group received the fanout.

### 8.3. Per-queue retries and dead-lettering

A failing listener can be retried, requeued, or dead-lettered depending on acknowledgement mode and error handler. On infinite errors, **continuous requeuing** drives up CPU and broker load while blocking subsequent messages.

A common design is:

```text
orders.events.fanout
  ├── orders.billing       -> billing failure       -> billing DLQ
  ├── orders.notification  -> notification failure  -> notification DLQ
  └── orders.analytics     -> analytics failure     -> analytics DLQ
```

Each queue can have its own retry policy, DLX/DLQ, and error-handling workflow. Use bounded retries, distinguish transient errors from invalid payloads, and alert on DLQ depth. Dead-letter exchanges and dead-letter routing keys are configured on the queue/policy; **the upstream `FanoutExchange` does not create or trigger DLQs on its own**.

In practice, prefer planning DLX and TTL via RabbitMQ policies where appropriate for easier operations. If you use fixed arguments at queue declaration time, changing the policy later may require a migration; do not casually redeclare an existing queue name with incompatible arguments.

### 8.4. Idempotency and transaction boundaries

Message delivery characteristics generally require designing for **possible redelivery**. For example, `billing` wrote data to the database and crashed before ACKing; the broker may redeliver the `orders.created` event. If the listener blindly inserts a new invoice every time, data gets duplicated.

The typical solution is using `eventId` or a suitable business key to make processing **idempotent** (repeating it produces no unintended side effects). If the producer must write to a DB and publish an event as one consistent business action, evaluate the transactional outbox pattern instead of assuming a RabbitMQ transaction and a database transaction automatically form a distributed transaction.

Note: the three queues process **independently and not in a single transaction**. There is no built-in mechanism ensuring that either all three groups commit or all three roll back if one group fails.

## 9. Common pitfalls

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Only one listener receives messages | All three listeners read the same queue, or only one queue is bound | Check topology and queue names in each `@RabbitListener` |
| No messages visible in queues | Consumers consumed immediately, or exchange has no bindings | Check bindings, logs, deliver rate, and publish/return callbacks |
| Changing routing key still delivers to all queues | **Expected fanout behavior** | Use direct/topic when key-based filtering is needed |
| Application startup fails with `NOT_FOUND` | Exchange/queue not created or declared in wrong vhost | Check permissions, vhost, and topology declaration status |
| `PRECONDITION_FAILED` when declaring queue | Queue name already exists with different durable/type/arguments | Compare existing broker resources and perform proper migration |
| After scaling replicas, business logic runs multiple times | Each replica declares its own queue and binds to fanout | Share one queue per processing group; apply idempotency |
| One group missed events published before deployment | The group's queue did not exist or was unbound at publish time | Provision topology first; add a replay mechanism if required by business |
| One queue has many `Unacked` messages | Consumer is slow, failing, or prefetch is misconfigured | Inspect logs, processing time, prefetch, concurrency, retries, and ACKs |
| One group fails and backlog grows while the other two look normal | Queues have independent processing progress | Monitor and handle queues/DLQs individually per group |

## 10. Usage checklist and extension exercises

When you finish the hands-on lab, verify for yourself:

- [ ] Created a `FanoutExchange` and at least **two differently named queues**, each with its own binding.
- [ ] Sent a message using `RabbitTemplate.convertAndSend(exchange, "", payload)`; each listener on a different queue received the event with the same `eventId`.
- [ ] Confirmed that changing the routing key does not alter fanout results.
- [ ] Understand why multiple instances reading **one queue** differs from multiple queues bound to **one exchange**.
- [ ] Inspected the exchange, bindings, consumer counts, `Ready`/`Unacked` messages, and delivery rates in the RabbitMQ Management UI.
- [ ] Understand the boundaries of publisher confirms/returns, consumer acknowledgements, retries, and dead-lettering; never equate one publish with successful processing across all groups.
- [ ] Know how to make consumer duplicate handling safe, and do not confuse a durable queue with a guarantee that every message persists forever.

**Exercise 1 – Add an independent group:** Add `orders.search-index` to the same fanout exchange and a listener that builds a search index. Publish a new event; observe all four groups receiving the same `eventId` without changing producer code.

**Exercise 2 – Load-balance one group:** Start two consumer instances reading `orders.billing`, send multiple events with different `eventId` values, and observe delivery distribution within a single queue. Then compare that with creating two queues `orders.billing-a` and `orders.billing-b` bound to the same fanout exchange.

**Exercise 3 – Isolate failures:** Have only the notification listener throw an exception in a test environment; configure bounded retries and a DLQ for notification. Verify that billing/analytics continue processing normally and failed messages appear in the notification DLQ.

**Takeaway:** `FanoutExchange` performs **broadcast from a single publish to every bound queue**, **ignoring the routing key**. To let multiple business groups receive independently, use **one queue per group**; to increase throughput within a group, use **multiple consumers on the same queue**. Successful routing is only the beginning: a reliable Spring AMQP system still requires publish confirmations, ACK management, retries, dead-lettering, idempotency, and per-stream monitoring.
