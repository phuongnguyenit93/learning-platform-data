# Default Exchange and Routing by Queue Name

## 1. Problem: sending to a queue without declaring a custom exchange

In an application using **Spring AMQP** and RabbitMQ, producers normally send messages through `RabbitTemplate`, RabbitMQ uses **exchanges** and **bindings** to determine destination queues, and consumers process messages via `@RabbitListener`. For simple cases—such as a producer needing to send an invoice-processing command straight into `billing.invoice.q`—you can use the **default exchange** instead of declaring a custom direct exchange and binding.

The default exchange lets you send messages by **queue name**:

~~~java
rabbitTemplate.convertAndSend("billing.invoice.q", "INV-1001");
~~~

Under the default `RabbitTemplate` configuration, that statement publishes to the exchange with an empty name (`""`), using **`billing.invoice.q` as the routing key**. RabbitMQ routes the message into the queue of that name if the queue exists.

This is convenient when starting to learn routing, when sending directly to a known work queue, or when implementing certain request/reply patterns. However, it creates a direct coupling between the producer and the **queue name**; when an event must reach multiple consumer groups or requires flexible routing, an application-managed exchange is usually a better fit.

After this lesson, you will be able to:

1. Explain what the default exchange is, why its exchange name is empty, and what binding appears automatically.
2. Choose the right `RabbitTemplate.convertAndSend(...)` overload to route by queue name.
3. Distinguish between **publish**, **successful routing**, and **consumer processing/ACK**.
4. Detect missing queues with mandatory returns, and understand the role of publisher confirms.
5. Decide when to use the default exchange and when to switch to a direct, topic, or fanout exchange.

## 2. What is the default exchange really?

RabbitMQ provides a built-in **default direct exchange** for every virtual host. In the AMQP 0-9-1 protocol, this exchange has **an empty string name `""`**; some management UIs and APIs may display it as **`amq.default`**.

You do not need to declare this exchange in Spring or via the RabbitMQ Management UI. RabbitMQ provides it automatically as part of the virtual host's routing infrastructure.

### 2.1. Implicit binding by queue name

When RabbitMQ creates a queue, the broker **automatically sets up an implicit binding** from the default exchange to that queue with a **routing key equal to the queue name**. For example:

~~~text
Virtual host: /

Queue: billing.invoice.q
    ^ 
    | implicit binding with routing key = "billing.invoice.q"
    |
Default exchange: ""
~~~

If a producer publishes with:

~~~text
exchange   = ""
routingKey = "billing.invoice.q"
body       = "INV-1001"
~~~

RabbitMQ routes the message into `billing.invoice.q`, provided that queue exists and the producer has permission to publish.

**Do not create an explicit `Binding` to the default exchange:** the binding above is maintained automatically by RabbitMQ throughout the queue's lifecycle. The default exchange is not used like an application-managed exchange where you manually issue bind/unbind commands. Whenever your application needs custom routing key mappings, declare your own exchange and bindings.

### 2.2. Distinctions you must make

| Concept | What to understand |
| --- | --- |
| **Default exchange** | Direct exchange named `""`; pre-declared by RabbitMQ. |
| **Default queue** | RabbitMQ does **not** create a global catch-all queue for messages sent to the default exchange. The target queue must actually exist. |
| **Routing key** | String provided by the producer; for the default exchange, it must match **the exact queue name**. |
| **Implicit binding** | RabbitMQ automatically binds every queue to the default exchange using the queue name; no `Binding` bean is needed. |
| **Default `RabbitTemplate`** | Typically publishes to exchange `""` unless another default exchange has been configured on the template. |
| **`@RabbitListener`** | Consumes from a **queue**; it does not receive messages directly from an exchange. |

The default exchange still respects **virtual host** boundaries: a queue `billing.invoice.q` in vhost `/billing` is not the queue `billing.invoice.q` in vhost `/`. Producer and consumer must connect to the same vhost.

## 3. Routing flow when using queue names

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer / RabbitTemplate
    participant X as Default exchange ""
    participant Q as Queue billing.invoice.q
    participant C as @RabbitListener
    P->>X: basic.publish routingKey="billing.invoice.q"
    Note over X,Q: Implicit binding: key = queue name
    X->>Q: Enqueue message
    opt Publisher confirms enabled
        X-->>P: Broker confirms publish
    end
    Q->>C: Deliver message
    C->>C: Process business logic
    C-->>Q: Consumer acknowledgment after processing
~~~

Step-by-step walkthrough:

1. The producer builds a payload, such as invoice ID `INV-1001`.
2. `RabbitTemplate` publishes to exchange `""` with routing key `billing.invoice.q`.
3. The broker checks the default exchange's implicit bindings, finds the queue with the matching name, and enqueues the message.
4. RabbitMQ delivers the message to a consumer on that queue when delivery conditions allow. If no consumer is attached yet, the message can sit in the **ready** state.
5. The listener processes the message and sends an acknowledgment according to the container's acknowledgment mode. In Spring listener container's `AUTO` mode, the container sends the ACK after the method returns normally.

The diagram illustrates the happy path. If the queue does not exist, there is **no target binding** to route to; if the listener fails, the message may be rejected, requeued, or dead-lettered according to configuration. Receiving a publisher confirm **does not prove** the listener finished processing.

### 3.1. How is the routing key matched?

The default exchange routes directly by queue name, **without wildcards**:

| Existing queue | Routing key sent to default exchange | Result |
| --- | --- | --- |
| `billing.invoice.q` | `billing.invoice.q` | Routed into the queue. |
| `billing.invoice.q` | `billing.*.q` | No wildcard matching; not routed to that queue. |
| `billing.invoice.q` | `Billing.invoice.q` | No match due to letter casing difference. |
| `billing.invoice.q` | `billing.invoice` | No match; different name. |
| `billing.invoice.q` and `audit.events.q` | `audit.events.q` | Routed into `audit.events.q`. |

Publishing to the default exchange with a specific queue name as the routing key **never broadcasts** to other queues. If you want the same event to reach both an invoice queue and an audit queue, use an exchange with appropriate bindings.

## 4. Implementing with Spring Boot and Spring AMQP

This example uses standard **RabbitMQ AMQP 0-9-1** APIs: `RabbitTemplate`, `Queue`, and `@RabbitListener`. With Spring Boot 3.x, the standard dependency is `spring-boot-starter-amqp`; if using another Boot generation, choose the RabbitMQ 0-9-1 starter documented for your project version.

### 4.1. Dependency and connection

With Gradle and Spring Boot 3.x:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
}
~~~

In `application.yml`:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
~~~

This configuration is for local experiments with RabbitMQ; the default `guest` account usually allows loopback connections only. In real deployments, use dedicated accounts/vhosts/permissions and protect credentials with a secret management mechanism.

### 4.2. Declare only the queue, no exchange or binding

~~~java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class InvoiceQueueConfiguration {
    public static final String INVOICE_QUEUE = "billing.invoice.q";

    @Bean
    Queue invoiceQueue() {
        return QueueBuilder.durable(INVOICE_QUEUE).build();
    }
}
~~~

`QueueBuilder.durable(...)` creates a queue bean with `durable=true`, `exclusive=false`, and `autoDelete=false`; the queue is not deleted just because listeners pause. In a properly configured Spring Boot setup, `RabbitAdmin` declares this `Queue` bean on RabbitMQ when connecting. **The implicit binding to the default exchange is created by RabbitMQ**, so you do not need:

~~~java
// NOT NEEDED for the default exchange:
// @Bean Binding bindingToDefaultExchange() { ... }
~~~

To ensure the queue exists before sending, verify admin/permission settings and declaration results. If the queue has not been created yet when the producer sends, passing the queue name as the routing key **will not create the queue automatically**.

### 4.3. Producer: two equivalent publish calls under default settings

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class InvoicePublisher {
    private final RabbitTemplate rabbitTemplate;

    public InvoicePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishInvoice(String invoiceId) {
        // Option 1: pass only routing key and payload.
        // Works when RabbitTemplate's default exchange is "".
        rabbitTemplate.convertAndSend(
                InvoiceQueueConfiguration.INVOICE_QUEUE,
                invoiceId
        );
    }

    public void publishInvoiceExplicitly(String invoiceId) {
        // Option 2: explicitly pass empty exchange to always select the default exchange.
        rabbitTemplate.convertAndSend(
                "",
                InvoiceQueueConfiguration.INVOICE_QUEUE,
                invoiceId
        );
    }
}
~~~

| Call | First argument | Effect |
| --- | --- | --- |
| `convertAndSend(queueName, body)` | **Routing key** | Uses the exchange configured as *`RabbitTemplate`'s default exchange*; initially defaults to `""`. |
| `convertAndSend("", queueName, body)` | **Exchange name** | Explicitly targets RabbitMQ's default exchange; the next argument is routing key = queue name. |
| `convertAndSend("orders.events", "order.created", body)` | **Exchange name** | Sends through an application-declared exchange, then RabbitMQ applies configured bindings. |

**Refactoring trap:** if the application later calls `rabbitTemplate.setExchange("orders.events")` or sets `spring.rabbitmq.template.exchange`, the **two-argument** overload will send to `orders.events` instead of the default exchange. Therefore, if routing by queue name is intentional, the **three-argument call with `""`** makes the intent explicit and less fragile to external configuration.

### 4.4. Consumer listening to the queue

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InvoiceListener {

    @RabbitListener(queues = InvoiceQueueConfiguration.INVOICE_QUEUE)
    public void handleInvoice(String invoiceId) {
        // Minimal example: production requires idempotency and error handling.
        System.out.println("Processing invoice: " + invoiceId);
    }
}
~~~

The listener does not care whether the producer used the default exchange or a direct/topic exchange: it simply reads messages **that landed in `billing.invoice.q`**. Use an HTTP endpoint or an `ApplicationRunner` to call:

~~~java
invoicePublisher.publishInvoiceExplicitly("INV-1001");
~~~

The snippet above is an illustrative call **inside a method that holds an `invoicePublisher` variable of type `InvoicePublisher`**. If the queue is declared and the consumer is running, the listener log will print `INV-1001`.

## 5. What happens if the queue does not exist?

This is the most commonly misunderstood aspect of routing by queue name.

Suppose the producer calls:

~~~java
rabbitTemplate.convertAndSend("", "billing.queue.does.not.exist", "INV-404");
~~~

The routing key looks like a queue name, but RabbitMQ **does not auto-create queues** from routing keys. When no corresponding queue/binding exists, the message is **unroutable**.

### 5.1. Default behavior: the message may be dropped

In AMQP 0-9-1, when publishing to an existing exchange with no matching destination queue:

- When `mandatory=false` and no alternative routing configuration applies, the broker may **drop** the message without sending `basic.return` to the producer.
- When `mandatory=true`, the broker uses **`basic.return`** to send unroutable messages back to the publisher; the application can capture this signal via `RabbitTemplate.ReturnsCallback`.
- A publisher confirm ACK, if enabled, can confirm that the broker processed the publish **even when the message is returned**. Thus, **confirm ACK differs from confirming a destination queue existed**.

Never conclude a message is inside a queue solely because `convertAndSend(...)` finished without throwing.

### 5.2. Enabling publisher returns and publisher confirms

Example `application.yml` (add to the same `spring.rabbitmq` block shown earlier):

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

This is an **additional illustrative snippet**; when copying into your app, merge these keys under the existing `spring.rabbitmq.host/port/...` block instead of duplicating top-level `spring` blocks in the same YAML file.

With these properties:

1. The producer publishes with `mandatory=true`.
2. If no queue matches the routing key, RabbitMQ sends a **returned message** containing reply code, reply text, exchange, and routing key.
3. If correlated publisher confirms are enabled, the broker also sends confirm ACK/NACK according to the publisher confirm flow.
4. The application must monitor **both returns and confirms**, because the two signals answer different questions.

Register callbacks during Spring startup:

~~~java
import jakarta.annotation.PostConstruct;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class RoutingReturnsObserver {
    private final RabbitTemplate rabbitTemplate;

    public RoutingReturnsObserver(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostConstruct
    void registerCallbacks() {
        rabbitTemplate.setReturnsCallback(returned -> {
            System.err.printf(
                "UNROUTABLE exchange='%s', routingKey='%s', reply=%d %s%n",
                returned.getExchange(),
                returned.getRoutingKey(),
                returned.getReplyCode(),
                returned.getReplyText()
            );
        });

        rabbitTemplate.setConfirmCallback((correlation, ack, cause) -> {
            System.out.printf(
                "PUBLISH_CONFIRM correlation=%s, ack=%s, cause=%s%n",
                correlation != null ? correlation.getId() : null,
                ack,
                cause
            );
        });
    }
}
~~~

`ReturnsCallback` and `ConfirmCallback` attach to the `RabbitTemplate` instance and should be registered **centrally**, since re-registering overwrites callbacks set elsewhere. The snippet uses `System.out/err` for visibility; production systems should use structured logging with `eventId` or `correlationId`, metrics, and proper error handling.

When you need to correlate a publisher confirm with a specific request, attach `CorrelationData`:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;

CorrelationData data = new CorrelationData("invoice-event-1001");
rabbitTemplate.convertAndSend(
        "",
        InvoiceQueueConfiguration.INVOICE_QUEUE,
        "INV-1001",
        data
);

data.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        // Did not receive expected confirmation result: reconciliation needed.
        return;
    }
    if (!confirm.isAck()) {
        // Broker NACK: record reason and decide how to handle.
    }
    // ACK here does NOT prove that the listener finished processing.
});
~~~

This snippet illustrates code **inside a method that already has a `rabbitTemplate` reference**. With mandatory returns and correlated confirms, you can inspect returned message info attached to `CorrelationData` per your Spring AMQP version's API. In production, account for timeouts, dropped connections, and lost confirms. Uncontrolled publish retries can cause duplicates; use a stable event ID.

### 5.3. Distinguishing unroutable errors from queues without consumers

| State | Does the queue exist? | Can the default exchange route? | What you observe |
| --- | --- | --- | --- |
| Exact queue name, listener running | Yes | Yes | Message is usually delivered and processed quickly. |
| Exact queue name, listener stopped | Yes | **Yes** | Message can sit in **ready** state waiting for a consumer. |
| Queue not yet declared | No | **No** | A returned message may arrive when `mandatory=true`. |
| Queue exists in a **different vhost** | Not in producer's vhost | **No** in producer's vhost | Check vhost and permissions; a same-named queue elsewhere does not help routing. |
| Queue recreated after deletion | Recreated | Yes after redeclaration | The new queue may not contain messages from before deletion. |

A message not being consumed immediately **does not mean** routing failed. Check queue ready counts, consumer count, and returned messages before jumping to conclusions.

## 6. Default exchange vs. custom exchange: choosing by goal

With a **custom direct exchange**, the producer publishes using a *business routing key* such as `invoice.created`, while the queue has an independent name `billing.invoice.q`:

~~~text
Producer
  exchange = "billing.events"
  routingKey = "invoice.created"
        |
        v
Custom direct exchange "billing.events"
        |
        | bindingKey = "invoice.created"
        v
Queue "billing.invoice.q"
~~~

Whereas with the **default exchange**:

~~~text
Producer
  exchange = ""
  routingKey = "billing.invoice.q"
        |
        v
Default direct exchange ""
        |
        | implicit binding by queue name
        v
Queue "billing.invoice.q"
~~~

| Criterion | Default exchange | Custom direct/topic/fanout exchange |
| --- | --- | --- |
| Must declare exchange? | No, built into the broker. | Usually yes; managed by application or infra. |
| Must declare binding? | No; broker creates implicit binding by queue name. | Yes; application chooses keys/patterns or fanout. |
| Routing key | **Exact queue name**. | Business key or pattern depending on exchange type. |
| Must producer know queue name? | **Yes**. | Not necessarily; producer may only know event/routing key. |
| Deliver same message to multiple queues | Not its design purpose; each routing key targets the identically named queue. | Possible via multiple bindings, topic patterns, or fanout. |
| Rename queue without changing producer | Hard; requires changing producer's routing key. | Possible by updating bindings/topology while keeping the routing key. |
| Best suited for | Direct sends to a known queue, simple tasks, reply queues. | Event-driven, pub/sub, multi-service consumers, flexible topologies. |

### 6.1. Example: routing one event to multiple systems

The `invoice.created` event needs to be received by both the **email service** and the **analytics service**. If the producer publishes to the default exchange with routing key `email.invoice.q`, only that named queue is the direct target; `analytics.invoice.q` will not receive the message just because it "also cares about invoices."

A custom exchange supports this requirement:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class InvoiceEventTopology {
    @Bean
    DirectExchange invoiceEvents() {
        return new DirectExchange("invoice.events", true, false);
    }

    @Bean
    Queue invoiceEmailQueue() {
        return new Queue("email.invoice.q", true);
    }

    @Bean
    Queue invoiceAnalyticsQueue() {
        return new Queue("analytics.invoice.q", true);
    }

    @Bean
    Binding emailInvoiceBinding(Queue invoiceEmailQueue, DirectExchange invoiceEvents) {
        return BindingBuilder.bind(invoiceEmailQueue)
                .to(invoiceEvents)
                .with("invoice.created");
    }

    @Bean
    Binding analyticsInvoiceBinding(
            Queue invoiceAnalyticsQueue,
            DirectExchange invoiceEvents) {
        return BindingBuilder.bind(invoiceAnalyticsQueue)
                .to(invoiceEvents)
                .with("invoice.created");
    }
}
~~~

Now the producer sends:

~~~java
rabbitTemplate.convertAndSend(
        "invoice.events",
        "invoice.created",
        "INV-1001"
);
~~~

A single publish can route to **both queues** because both share the binding key `invoice.created`. This demonstrates the boundary of the default exchange; there is no need to replace the default exchange with a custom exchange if your problem strictly requires direct delivery to one queue.

## 7. Common misconceptions

### "Not declaring an exchange means the producer sends straight to the queue?"

Under AMQP 0-9-1, producers always **publish to an exchange**: here it is the empty-named exchange `""`. That exchange routes via the implicit binding RabbitMQ created for the queue.

### "No need to declare the queue because the default exchange exists automatically?"

False. **The exchange exists automatically**; **the queue must exist**, created by the application, admin tools, or provisioning scripts. Using the queue name as a routing key does not create a new queue.

### "Can I pass key `invoice.created` and expect RabbitMQ to find `billing.invoice.q`?"

No. With the default exchange, the key `invoice.created` matches only a queue **whose exact name is `invoice.created`**. To map an event key to a differently named queue, use a custom exchange and binding.

### "Do all `RabbitTemplate.convertAndSend(queue, body)` calls use the default exchange?"

Not necessarily. The two-argument overload uses whichever exchange is configured as the default **on that `RabbitTemplate` instance**. Whenever you want to be certain you are targeting RabbitMQ's default exchange, pass `""` explicitly as the exchange argument.

### "Does a publisher confirm ACK mean the listener finished processing?"

No. Confirms reflect broker handling of the **publish**; consumer ACK reflects confirmation of **delivery**; business logic also needs idempotency in case messages are redelivered.

### "Is enabling durable queues enough to guarantee zero message loss?"

No. Queue durability, message persistence, publisher confirms, queue type, replication settings, and broker policies are distinct pieces. Moreover, messages can still miss queues due to wrong routing keys or fail in consumer processing.

## 8. Hands-on verification of the message path

Prepare RabbitMQ with the Management UI and a Spring Boot app containing the classes from Section 4. When practicing, use dedicated test queues to avoid affecting production data.

| Step | Action | Expected result |
| --- | --- | --- |
| 1 | Start the app containing the `Queue("billing.invoice.q", ...)` bean. | RabbitMQ has `billing.invoice.q` and its implicit binding to the default exchange. |
| 2 | Call `publishInvoiceExplicitly("INV-1001")`. | `@RabbitListener` prints the invoice ID; the queue does not hold the message after successful processing and ACK. |
| 3 | Stop the consumer while keeping the queue intact, then publish `INV-1002`. | The message sits in **ready** state; once the consumer restarts, the message is delivered. |
| 4 | Enable mandatory returns and publish to non-existent `missing.invoice.q`. | `ReturnsCallback` receives the unroutable notification; if confirms are enabled, confirm results must be inspected separately. |
| 5 | Keep `billing.invoice.q`, but publish with key `billing.*.q`. | Not routed to the queue; the default exchange does not support wildcards. |
| 6 | Configure `RabbitTemplate` with a different default exchange, then try both the two-arg overload and three-arg overload with `""`. | Observe the difference between the template's default exchange and RabbitMQ's default exchange. |
| 7 | Create two queues and bindings to the custom exchange in Section 6.1 and publish one event. | Two independent consumer queues receive the same event when bindings share the key. |

### 8.1. Metrics and signals to observe

- **Exchange**: did the publisher actually use exchange `""` or another exchange?
- **Routing key**: does it match the queue name verbatim in the right virtual host?
- **Queue**: does it exist, auto-declared by `RabbitAdmin` or provisioned externally?
- **Messages ready/unacknowledged**: are messages waiting for consumers or delivered without ACK yet?
- **Consumer count**: is a listener connected and reading the right queue?
- **Publisher returns/confirms**: was the message returned as unroutable or confirmed by the broker?
- **Retry/dead-letter**: does a failing listener requeue infinitely or follow an error policy?

If a queue has `ready > 0` with zero consumers, start or inspect the listener; that is not a default exchange bug. If a queue does not exist and a message is returned, check queue declaration, queue name, vhost, and permissions before increasing retries.

## 9. Using the default exchange in reliable systems

The default exchange **simplifies routing**, but does not replace architectural decisions around delivery reliability:

| Risk | Mitigation |
| --- | --- |
| Publishing before the queue is declared | Provision topology first, verify readiness; monitor mandatory returns and publish results. |
| Producer and consumer use different queue names | Share queue names via configuration/contracts; check vhost; avoid scattered string literals. |
| Queue rename breaks producer targeting | Plan migrations or switch to a custom exchange to decouple routing keys from queue names. |
| Broker receives publish but producer disconnects before confirm | Persist event IDs, reconcile uncertain states, consider controlled retries. |
| Listener updates DB then disconnects before consumer ACK | Broker may redeliver the message; consumers must be **idempotent**. |
| Listener fails continuously | Bounded retries with backoff, dead-letter exchange/queue, and DLQ monitoring. |
| DB commit succeeds but publish never happens | When atomicity between both is needed, consider **transactional outbox**. |

For instance, a payment service receives commands from `payments.capture.q` via the default exchange. If the database write succeeds but the consumer ACK is lost, RabbitMQ may redeliver the same message. Even with perfect routing, the service must still use an **event ID / payment request ID** so it does not charge twice.

**Summary of guarantees:** the default exchange answers **"which named queue will the message enter?"**. Publisher confirms answer how the broker handled the publish; consumer ACKs answer whether delivery was acknowledged. No single mechanism by itself guarantees that business side effects happen exactly once.

## 10. Self-check questions

**Question 1.** A producer calls `rabbitTemplate.convertAndSend("", "report.jobs.q", payload)`. The current vhost only has queue `report.jobs.q`. Where does the message go?

**Answer:** The default exchange uses routing key `report.jobs.q`, matching the implicit binding of the queue with that name; the message is routed into `report.jobs.q`.

**Question 2.** If the broker does not yet have queue `report.jobs.q`, does publishing create it automatically?

**Answer:** No. Queues must be declared independently; enable mandatory returns to receive unroutable notifications.

**Question 3.** Why does `convertAndSend("report.jobs.q", payload)` sometimes fail to send to the default exchange?

**Answer:** Because the `RabbitTemplate` instance may have been configured with a different default exchange. The two-argument overload uses the template's configured exchange.

**Question 4.** If a producer wants to emit event `report.generated` to both `email.report.q` and `audit.report.q`, should it use the default exchange?

**Answer:** You should declare a custom exchange with appropriate bindings. The default exchange requires the routing key to equal the exact queue name, so one event key cannot automatically fan out to multiple differently named queues.

**Question 5.** The producer receives a publisher confirm ACK, yet the listener logs nothing. What should you check?

**Answer:** Check for returned messages, whether the queue exists, whether exchange/routing key/vhost match, ready/unacknowledged counts, consumer count, and listener errors. Confirm ACK does not mean the listener processed the message.

## 11. References

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): default exchange, implicit queue-name bindings, and exchange types.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue declaration, virtual hosts, durability, and queue lifecycles.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between publisher confirms and consumer ACKs.
- [Spring AMQP Reference — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): publishing via template, routing keys, exchanges, and callbacks.
- [Spring AMQP Reference — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declaring queues, exchanges, and bindings with Spring.

**Key takeaway:** In RabbitMQ AMQP 0-9-1, **the default exchange is the empty-named exchange `""`**, and RabbitMQ automatically creates an implicit binding for every queue by **queue name**. `RabbitTemplate.convertAndSend("", queueName, payload)` sends straight to an existing queue in the vhost. Whenever a system needs event-based routing, multi-queue distribution, or topology evolution independent of producers, use custom exchanges and bindings while maintaining publisher confirms, consumer acknowledgments, retries/dead-lettering, and idempotency for reliable asynchronous processing.
