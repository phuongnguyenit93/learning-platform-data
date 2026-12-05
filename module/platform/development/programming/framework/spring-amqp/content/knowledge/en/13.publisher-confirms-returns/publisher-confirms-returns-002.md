# SIMPLE and CORRELATED Publisher Confirms

**Chapter:** Confirms and Returns

In Spring AMQP, when `RabbitTemplate.convertAndSend(...)` returns, that **does not mean RabbitMQ has definitely received and persisted the message**, nor does it mean the message landed in the right queue or was processed by `@RabbitListener`. Sending messages over a network is asynchronous. The network can drop right after the broker receives the message, an exchange might have no matching binding, or the broker might encounter an error while accepting the publish.

RabbitMQ provides **publisher confirms** so the broker can report publish acceptance status back to the producer. Spring AMQP implements this mechanism through `CachingConnectionFactory.ConfirmType` with two notable options:

- **`SIMPLE`**: the producer **waits for confirmations for publishes within an operation scope**, typically using `RabbitTemplate.invoke(...)` with `waitForConfirms(...)` or `waitForConfirmsOrDie(...)`.
- **`CORRELATED`**: the producer **correlates confirmations with individual messages** via `CorrelationData`; handled asynchronously with `CompletableFuture` or `RabbitTemplate.ConfirmCallback`.

Both options use the **same RabbitMQ publisher confirms mechanism**; they differ in how Spring AMQP manages correlation, callbacks, and waiting for results.

This lesson belongs to the **SPRING_AMQP** module on RabbitMQ integration via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings. It connects publisher confirms with publisher returns, consumer ACKs, retries, dead-lettering, transactions/outbox, and observability to design reliable asynchronous processing.

**Objectives:**

1. Accurately explain **publisher** `basic.ack`/`basic.nack` and how it differs from **consumer** ACK.
2. Choose between `ConfirmType.SIMPLE` and `ConfirmType.CORRELATED` based on throughput, per-message tracking needs, and operational complexity.
3. Configure `RabbitTemplate` for each mode and handle confirms, timeouts, and exceptions.
4. Understand why a **successful ACK can still be accompanied by `basic.return`** when a message has no route to a queue.
5. Design publish state persistence/retry/idempotency and test scenarios involving connection loss, missing exchanges, or missing bindings.

> Primary scope: `spring-rabbit` using **RabbitMQ AMQP 0.9.1**. APIs for general AMQP 1.0 `spring-amqp-client` or RabbitMQ Streams differ from the `RabbitTemplate`/`CachingConnectionFactory` covered in this lesson.

## 1. Why Calling `convertAndSend` Alone Is Not Enough

Suppose `order-service` commits an order and then calls:

```java
rabbitTemplate.convertAndSend(
        "orders.events",
        "order.created",
        new OrderCreated("ORD-1024"));
```

That line expresses **intent to publish**. To draw safe conclusions, we must distinguish several milestones:

| Milestone | What happened? | Confirmed by whom? |
| --- | --- | --- |
| A | Application calls the send API | Application |
| B | Client writes frames to the socket | RabbitMQ Java client / OS |
| C | Broker receives and processes the publish | Broker |
| D | Broker confirms the publish (publisher confirm) | **RabbitMQ → producer** |
| E | Message is routed to matching queues | Exchange and bindings on the broker |
| F | Broker delivers the message to a consumer | RabbitMQ → consumer |
| G | Consumer processes successfully and ACKs | **Consumer → RabbitMQ** |
| H | Durable business side effects: DB write, email sent, etc. | Business system |

**Publisher confirms only address broker-side confirmation of the publish**. They do not prove that milestones E–H succeeded.

Two examples:

- **Network drops after C but before the producer receives D:** the broker **may have received the message**, while the producer only sees a timeout/error. Republishing can create duplicate messages.
- **The exchange exists, but there is no binding for the routing key:** the broker can still emit a publisher ACK (D), while the message reaches no queue (E failed); **publisher returns** are needed to detect this when publishing with `mandatory=true`.

```mermaid
sequenceDiagram
    participant P as Producer / RabbitTemplate
    participant X as RabbitMQ exchange
    participant Q as Queue
    participant C as @RabbitListener
    P->>X: basic.publish(exchange, routingKey)
    alt Matching binding exists
        X->>Q: Route message
        X-->>P: publisher basic.ack
        Q->>C: Deliver
        C-->>Q: consumer basic.ack after processing
    else No binding and mandatory=true
        X-->>P: basic.return (NO_ROUTE)
        X-->>P: publisher basic.ack
    end
```

This diagram illustrates the logical flow. On a real system, consumer delivery and publisher confirm timing can interleave; **publisher ACK and consumer ACK are completely independent**.

## 2. Publisher Confirms at the RabbitMQ Protocol Level

### 2.1. `confirm.select` and Sequence Numbers

In AMQP 0-9-1, a client enables publisher confirms on a **channel** using the `confirm.select` method. From that point on, publishes on that channel are numbered sequentially. The broker responds with:

- **`basic.ack`:** the broker has accepted responsibility for one or more publishes according to queue and message semantics.
- **`basic.nack`:** the broker could not successfully process the publish in an exceptional situation.

Responses include a **delivery tag/sequence number** and may carry a **`multiple`** flag, allowing a range of publishes to be ACKed/NACKed rather than just one.

**A publisher confirm delivery tag is not a consumer ACK delivery tag.** The two sets of numbers belong to separate streams and are both scoped per channel. Spring AMQP hides much of this detail at the `RabbitTemplate` level; with `CORRELATED`, you normally work with `CorrelationData` rather than managing sequence numbers manually.

### 2.2. What Does a Publisher ACK Actually Prove?

RabbitMQ confirms depending on the situation:

- **Unroutable message:** the broker may ACK once the exchange determines there are no destination queues; if `mandatory=true`, the broker sends `basic.return` **before** the publisher confirm.
- **Message routed to a queue:** the broker ACKs once the destination queues have accepted the message per their mechanics.
- **Persistent message to a durable queue:** the confirm is sent after the broker satisfies the applicable durability criteria (e.g., writing to disk).
- **Quorum queue:** confirmation depends on a quorum of replicas accepting via the replication protocol.
- **A publish fanned out to multiple queues:** confirmation conditions apply to the queues to which the message was routed, not just any single queue.

This provides an important foundation for producers with data-safety requirements. However, the exact durability guarantee still depends on **delivery mode**, queue type, broker configuration, and recovery environment. A publisher ACK does not confirm that a consumer finished processing.

### 2.3. Do Not Mix Publisher Confirms with AMQP Transactions on the Same Channel

In AMQP 0-9-1, a channel in confirm mode **cannot simultaneously be a transactional channel**. Spring AMQP provides separate transaction and listener container configurations, but you should not expect to use both `tx.select` and `confirm.select` on the same channel.

In systems requiring reliability:

- Publisher confirms are usually well suited for tracking publishes with lower overhead than AMQP transactions.
- If business data has already been committed to a database, publisher confirms **do not create an atomic transaction across the DB and broker**.
- Use a **transactional outbox** or an appropriate reconciliation strategy to avoid the "DB committed but message never published" gap.

### 2.4. Asynchronous Confirms and Response Ordering

The broker may confirm messages individually or in batches. Normally ACKs on a single channel arrive roughly in publish order, but **do not rely on callback order as business ordering**: confirmation timing also depends on queue type, persistence, and load. `CORRELATED` reliably links each callback to its publish regardless of response ordering.

## 3. `ConfirmType.NONE`, `SIMPLE`, and `CORRELATED`

`CachingConnectionFactory.ConfirmType` has three values:

| Criterion | `NONE` | `SIMPLE` | `CORRELATED` |
| --- | --- | --- | --- |
| Publisher confirms | Disabled | Enabled | Enabled |
| Typical way to observe result | No publisher ACK/NACK | `RabbitTemplate.invoke(...)` + `waitForConfirms(...)` | `CorrelationData.getFuture()` or `ConfirmCallback` |
| Track individual messages via `CorrelationData` | No | Not the primary goal | **Yes** |
| Execution style | No broker verification | Synchronous wait per scope/batch | **Asynchronous** with correlation |
| Best suited for | Environments not requiring publish confirmation | Small batches, admin/test ops, or paths that can block | Event-heavy systems needing per-event status and controlled retries |
| Impact on calling thread | Lightweight but lacks broker success signal | Waiting for ACK/NACK can block the thread | Can be non-blocking; requires managing in-flight futures |
| Publisher return | Separate mechanism, requires `publisherReturns` and `mandatory` | Can be enabled, but returns must be handled separately | Can combine returns with `CorrelationData` to know which message was unroutable |

**`NONE` is the enum's default in Spring AMQP**, yet you should not guess the runtime mode solely from the starter name. Spring Boot may auto-configure based on specific properties; always verify the resolved configuration.

**Quick selection rule:**

- Need to **wait until "the whole batch is confirmed by the broker"** without mapping individual confirms: evaluate `SIMPLE`.
- Need to **track each `eventId`/`messageId`**, callbacks, or futures to update an outbox and pick specific messages for reprocessing: prefer `CORRELATED`.
- Avoid `NONE` for business events where losing a publish causes significant impact.

## 4. Preparing the Shared Topology for Examples

We will model `order-service` publishing events to direct exchange `orders.events` with routing key `order.created`. Queue `orders.created.q` listens; routing key `order.missing` has **no binding** so we can practice publisher returns.

```mermaid
flowchart LR
    P[order-service<br/>RabbitTemplate]
    X{{Direct exchange<br/>orders.events}}
    Q[(Durable queue<br/>orders.created.q)]
    C[notification-service<br/>@RabbitListener]
    P -->|order.created| X
    X -->|Binding order.created| Q
    Q --> C
    P -.->|order.missing: no route| X
```

Spring AMQP configuration in a **local/test** environment when the application is allowed to declare resources:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("local")
class OrderTopology {

    static final String EXCHANGE = "orders.events";
    static final String QUEUE = "orders.created.q";
    static final String ROUTING_KEY = "order.created";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding ordersBinding(
            DirectExchange ordersExchange,
            Queue ordersQueue) {

        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange)
                .with(ROUTING_KEY);
    }
}
```

For this configuration to be created on the broker, `RabbitAdmin`/Spring Boot auto-configuration and an account with `configure` permissions are required. In staging/production, many teams choose **IaC/provisioning** instead of letting runtime producers/consumers declare queues/exchanges/bindings.

**Important:** verify bindings and listeners exist before testing confirms. An `ack=true` publish does not mean the queue was configured properly, because unroutable messages can still ACK.

## 5. Configuring `ConfirmType.SIMPLE`

### 5.1. Java Configuration

A minimal configuration:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory.ConfirmType;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("simple-confirms")
class SimpleConfirmConfiguration {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");

        factory.setPublisherConfirmType(ConfirmType.SIMPLE);
        return factory;
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            CachingConnectionFactory rabbitConnectionFactory) {

        return new RabbitTemplate(rabbitConnectionFactory);
    }
}
```

If Spring Boot already creates `CachingConnectionFactory` and `RabbitTemplate`, **do not copy the Java configuration above**. Pick only one configuration approach to avoid unintentionally creating extra connection factories or templates.

Corresponding Spring Boot YAML (with the RabbitMQ AMQP 0.9.1 starter appropriate for your Boot version):

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: simple
```

The enum constant is `SIMPLE`; Boot configuration properties typically use lowercase `simple`. This mode focuses on **waiting for confirms within a scope**; it does not automatically call `waitForConfirms` after every `convertAndSend`.

### 5.2. Sending a Batch with `invoke` and Waiting for Confirms

`RabbitTemplate` uses cached channels. If you publish several messages via independent template calls, each call is not guaranteed to use the exact same channel. `waitForConfirms(...)` needs to know **which channel holds those publishes**, so Spring AMQP provides `invoke(...)` to execute operations within a scope on the same channel.

```java
import java.util.List;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class SimpleConfirmedBatchPublisher {

    private final RabbitTemplate template;

    SimpleConfirmedBatchPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publishBatch(List<String> orderIds) {
        template.invoke(operations -> {
            for (String orderId : orderIds) {
                operations.convertAndSend(
                        OrderTopology.EXCHANGE,
                        OrderTopology.ROUTING_KEY,
                        orderId);
            }

            // Wait for the broker to ACK all publishes in scope;
            // may throw an exception on NACK or timeout.
            operations.waitForConfirmsOrDie(10_000L);
            return null;
        });
    }
}
```

**`waitForConfirmsOrDie(10_000L)` takes a timeout in milliseconds**. If any publish is NACKed or the wait expires, the operation fails; only on successful completion can you treat **all publishes in the scope as confirmed** under the contract. `invoke` ensures all calls share a dedicated channel during the scope.

A version using a boolean instead of an exception:

```java
boolean allConfirmed = template.invoke(operations -> {
    operations.convertAndSend(
            "orders.events", "order.created", "ORD-1024");

    return operations.waitForConfirms(10_000L);
});

if (!allConfirmed) {
    // At least one publish was not ACKed successfully.
    // Do not assume which message failed.
}
```

Note that `waitForConfirms(...)` can still throw exceptions on timeout or channel failure. Handle both `false` **and** exceptions. Outside `invoke(...)`, do not call `template.waitForConfirms(...)` arbitrarily: this method is **only valid inside a dedicated scope**, because standalone calls may use different channels.

### 5.3. Limitations of `SIMPLE`

`SIMPLE` works when the producer asks "did the broker ACK the whole group of publishes?", but it has constraints:

- **You cannot tell which message in the batch was NACKed** from the aggregate boolean/exception alone.
- If the scope fails after the broker accepted part of the batch, **retrying the whole batch risks duplicates**.
- Waiting for confirms **blocks the calling thread**, increasing response latency if used in HTTP request handlers.
- Sending one message and waiting for its confirm before sending the next can drastically reduce throughput due to per-message network and persistence round-trips.
- `SIMPLE` does not automatically detect unroutable messages without a publisher return mechanism.
- Waiting for confirms does not replace consumer ACKs.

**Sensible optimization:** send **a bounded batch**, wait for confirms once, and have an idempotency/retry strategy for the batch; or choose `CORRELATED` when per-event status is required.

### 5.4. Using RabbitMQ Client-Level Callbacks Inside a Scoped Operation

Spring AMQP also provides an `invoke` overload accepting ACK/NACK callbacks from the RabbitMQ Java client:

```java
template.invoke(
        operations -> {
            operations.convertAndSend(
                    "orders.events", "order.created", "ORD-1024");
            operations.waitForConfirmsOrDie(10_000L);
            return null;
        },
        (deliveryTag, multiple) -> {
            System.out.println("publisher ACK tag=" + deliveryTag);
        },
        (deliveryTag, multiple) -> {
            System.out.println("publisher NACK tag=" + deliveryTag);
        });
```

These two callbacks are `com.rabbitmq.client.ConfirmCallback`, **not** `RabbitTemplate.ConfirmCallback` used with `CORRELATED`. Delivery tags are scoped to the channel and do not replace a business `eventId`. This snippet only demonstrates observation; it is unnecessary if you only need to know whether the batch succeeded.

## 6. Configuring `ConfirmType.CORRELATED`

`CORRELATED` is the better choice when you want to track **individual messages**, avoid blocking publishing threads, and update send statuses cleanly.

### 6.1. Java Configuration

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory.ConfirmType;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("correlated-confirms")
class CorrelatedConfirmConfiguration {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");

        factory.setPublisherConfirmType(ConfirmType.CORRELATED);
        factory.setPublisherReturns(true);

        return factory;
    }

    @Bean
    RabbitTemplate rabbitTemplate(
            CachingConnectionFactory rabbitConnectionFactory) {

        RabbitTemplate template =
                new RabbitTemplate(rabbitConnectionFactory);

        template.setMandatory(true); // To detect NO_ROUTE.
        return template;
    }
}
```

**`publisherReturns=true` and `mandatory=true` complement confirms**, rather than being two names for the same feature. This setup lets you observe both broker ACK/NACK and unroutable messages.

Corresponding Spring Boot YAML:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

In Spring Boot projects with multiple messaging starters, verify you are using the starter/auto-configuration for **RabbitMQ AMQP 0.9.1** and check the resolved Spring AMQP version. Do not mix settings from general AMQP 1.0 clients with `RabbitTemplate`.

### 6.2. Attaching `CorrelationData` to Each Publish

To track every event:

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class CorrelatedOrderPublisher {

    private final RabbitTemplate template;

    CorrelatedOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    String publishOrderCreated(String orderId) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(eventId);

        template.convertAndSend(
                "orders.events",
                "order.created",
                orderId,
                correlation);

        correlation.getFuture().whenComplete((confirm, failure) -> {
            if (failure != null) {
                recordUnknown(eventId, failure);
                return;
            }

            if (!confirm.isAck()) {
                recordNack(eventId, confirm.getReason());
                return;
            }

            if (correlation.getReturn() != null) {
                recordUnroutable(
                        eventId,
                        correlation.getReturn().getReplyText());
                return;
            }

            recordBrokerAccepted(eventId);
        });

        // Returning here only means the send call was issued;
        // confirms are still processed asynchronously.
        return eventId;
    }

    private void recordUnknown(String id, Throwable error) { /* ... */ }
    private void recordNack(String id, String reason) { /* ... */ }
    private void recordUnroutable(String id, String reason) { /* ... */ }
    private void recordBrokerAccepted(String id) { /* ... */ }
}
```

**Key points in this example:**

- `CorrelationData(eventId)` binds a confirm to an **application ID**.
- `CorrelationData#getFuture()` returns `CompletableFuture<CorrelationData.Confirm>`. The future completes when a confirm result arrives per the framework's lifecycle.
- `Confirm#isAck()` indicates ACK/NACK; `getReason()` may be `null`, especially for broker-generated NACKs.
- `CorrelationData#getReturn()` holds return details if the message was unroutable and publisher returns/mandatory are enabled.
- According to Spring AMQP, when **both confirms and returns are enabled**, the return is populated on `CorrelationData` **before the future completes with ACK**. Thus inside the future callback you can check `getReturn()` after `isAck()`.
- The ID returned immediately after `convertAndSend` **is not a confirmation of publish success**; the actual status is updated by the callback.

In a real application, the `record...` methods should not merely log. They should update an **outbox/attempt state** or durable tracking store. Make sure callbacks do not starve the executor and handle the case where a callback never arrives before an operational deadline.

### 6.3. `ConfirmCallback` on `RabbitTemplate`

Beyond futures, you can register a centralized callback:

```java
@Bean
RabbitTemplate correlatedTemplate(
        CachingConnectionFactory factory) {

    RabbitTemplate template = new RabbitTemplate(factory);
    template.setMandatory(true);

    template.setConfirmCallback((correlationData, ack, cause) -> {
        String eventId = correlationData != null
                ? correlationData.getId()
                : "<unknown>";

        if (ack) {
            System.out.println("Broker ACK for " + eventId);
        } else {
            System.out.println(
                    "Broker NACK for " + eventId + ": " + cause);
        }
    });

    template.setReturnsCallback(returned -> {
        System.out.println(
                "Returned: " + returned.getReplyText()
                + ", exchange=" + returned.getExchange()
                + ", routingKey=" + returned.getRoutingKey());
    });

    return template;
}
```

This is an **alternative configuration style** for `CORRELATED`. Do not register this bean alongside a default `RabbitTemplate` bean of the same name in production without deciding which one should be used.

A `RabbitTemplate` supports only **one `ConfirmCallback` and one `ReturnsCallback`**. If multiple components need to observe the same template, use **one internal dispatching callback** or per-publish `CorrelationData` futures.

**Do not confuse `CorrelationData` with the message property `correlationId`:** `CorrelationData` on the template tracks publisher confirms; `MessageProperties.correlationId` is typically used for request/reply or tracing. They can share an `eventId`, but they are two different concepts and data paths.

### 6.4. Callback or Future?

| Criterion | `ConfirmCallback` | `CorrelationData.getFuture()` |
| --- | --- | --- |
| Usage | One centralized callback on the template | Each publish attaches its own handler to its correlation |
| Message correlation | Receives `CorrelationData` if provided | Directly holds the publish's `CorrelationData` instance |
| Best suited for | Shared logging/metrics/status dispatching | Tying each `eventId` to outbox status or business futures |
| Risk | Heavy processing in callback blocks executor | Accumulating too many in-flight futures if unbounded |
| Combining with returns | Separate `ReturnsCallback` | Inspect `correlation.getReturn()` after confirm |

**Do not update outbox state twice** by registering both a centralized callback and a future that perform the same update. You can use both for distinct responsibilities (e.g., callback for metrics, future for event state) if the design is idempotent and clearly separated.

### 6.5. Do Not Block Callback Threads

Modern Spring AMQP versions invoke callbacks on the connection factory's executor rather than directly on the RabbitMQ I/O thread. Even so, callbacks should not perform heavy DB queries, wait indefinitely on network calls, or block on `join()` of another RabbitMQ operation.

Good practice:

1. The handler receives the confirm and writes a small status event or enqueues work onto a bounded internal work queue.
2. A dedicated worker handles DB/metric updates with its own retry logic.
3. Bound the number of in-flight publishes to avoid unbounded memory growth when the broker is slow to respond.
4. Run a reconciliation job scanning events stuck in `PENDING` too long if a callback is lost due to process crash.

## 7. Publisher Returns: Why `ack=true` Does Not Guarantee a Route

This distinction is very easy to miss when building reliable systems.

### 7.1. Message with No Matching Binding

Suppose exchange `orders.events` exists, but routing key `order.unknown` matches no bindings:

```java
CorrelationData cd = new CorrelationData("evt-no-route-001");

rabbitTemplate.convertAndSend(
        "orders.events",
        "order.unknown",
        "ORD-1024",
        cd);
```

If `mandatory=true`, RabbitMQ may return:

```text
basic.return:
  replyCode = 312
  replyText = NO_ROUTE
  exchange = orders.events
  routingKey = order.unknown

publisher basic.ack:
  ack = true
```

Why? The broker **processed the publish at the exchange**, determined there were no queues to route to, and emitted an ACK per the publisher confirms contract. **Return** signals that the message was not routed to any queue, while **ACK** states the broker processed the publish at the broker level. There is no contradiction.

If `mandatory=false` (the protocol default), an unroutable message is usually dropped **without `basic.return`**. If the exchange has an alternate exchange and the broker routes via it, the outcome depends on the full topology rather than only the initial exchange's direct bindings.

### 7.2. Three Conditions for Spring to Receive Returns

For an application to observe returns via `RabbitTemplate`:

1. `CachingConnectionFactory#setPublisherReturns(true)`.
2. `RabbitTemplate#setMandatory(true)` or a mandatory expression evaluating to `true` for that message.
3. A `RabbitTemplate.ReturnsCallback` for centralized handling, **or** with `CORRELATED` and `CorrelationData`, checking `getReturn()` after the future completes to know that specific message was returned.

Centralized return handler example:

```java
template.setReturnsCallback(returned -> {
    log.warn(
            "UNROUTABLE exchange={}, routingKey={}, code={}, reason={}",
            returned.getExchange(),
            returned.getRoutingKey(),
            returned.getReplyCode(),
            returned.getReplyText());
});
```

The `log` variable in this snippet represents an application logger (such as SLF4J). Do not log full payloads in production logs if they contain PII or secrets.

### 7.3. Non-Existent Exchange Is a Different Error

If you publish to an exchange that **does not exist**, the broker normally closes the **channel** with an error such as `NOT_FOUND`. This is **not `NO_ROUTE` from a valid exchange**, so there is no normal return.

The application may observe shutdown/channel exceptions or framework-synthesized NACKs/causes for pending confirms. You must monitor:

- Channel/connection shutdown events.
- `ConfirmCallback` or futures (if applicable).
- Exceptions thrown by publish/scoped operations and framework logs.
- Whether the broker actually has the expected exchange, bindings, and permissions.

**Do not treat the absence of a `ReturnedMessage` as proof of publish success**: missing exchanges, lack of permissions, dropped connections, timeouts, and other failures require separate observation paths.

### 7.4. Publish Outcome Table and Interpretation

| Situation | Publisher confirm | Return | Interpretation |
| --- | --- | --- | --- |
| Exchange exists, routed to queue successfully | Usually `ACK=true` once queues accept | None | Broker accepted publish; **consumer processing not yet proven** |
| Exchange exists, no route, `mandatory=true` | May be `ACK=true` | **`NO_ROUTE` present** | **Must not be considered enqueued successfully** |
| Exchange exists, no route, `mandatory=false` | May be `ACK=true` | None | Broker processed it, but message may have been dropped |
| Exchange does not exist | Channel error; confirm result may be framework NACK or lost on shutdown | Usually none | Topology/configuration error |
| Broker sends `basic.nack` | **`ACK=false`** | May or may not occur depending on case | Broker declined responsibility for publish |
| Network lost during publish or awaiting confirm | **Unknown** whether broker received it | Inconclusive | **UNKNOWN** state; requires reconciliation/idempotent retry |
| Publish ACKed, consumer throws error | Publisher can still ACK | Not necessarily | Downstream failure; check consumer ACK/NACK/retry/DLQ |

The outcome flow in `CORRELATED` mode can be visualized as:

```mermaid
flowchart TD
    P[Publish with CorrelationData]
    W{Confirm received?}
    N[Timeout / connection error<br/>UNKNOWN state]
    C{ACK or NACK?}
    K[NACK: NOT_ACCEPTED]
    R{ReturnedMessage present?}
    U[ACK + RETURN: UNROUTABLE]
    A[ACK without return: BROKER_ACCEPTED]
    P --> W
    W -->|Not yet or uncertain| N
    W -->|Yes| C
    C -->|NACK| K
    C -->|ACK| R
    R -->|Yes| U
    R -->|No| A
```

Every branch requires logging/metrics and an appropriate recovery path; note that `BROKER_ACCEPTED` is still not **`BUSINESS_COMPLETED`**.

## 8. `SIMPLE` vs. `CORRELATED` from a Product Perspective

### 8.1. Why `SIMPLE` Is Convenient for Batches

A scheduled job needs to publish 100 reporting events. If, after sending all 100, the job only needs to know **the entire batch received publisher ACKs** before advancing to the next step, `SIMPLE` + `invoke`/`waitForConfirmsOrDie` is a relatively simple design.

Pros:

- Concise code without managing hundreds of `CorrelationData` objects in application memory.
- Can send multiple publishes over one channel and wait once, more efficient than waiting after each message.
- Integrates cleanly with the synchronous flow of a checkpointed batch job.

Limitations:

- A failure in a batch of 100 does not reveal which 1–2 messages were actually accepted.
- Retrying the entire batch can produce duplicates; downstream idempotency is required.
- If a batch is too large, confirm wait time and the blast radius of uncertain publishes grow.
- Looking only at `waitForConfirmsOrDie` can miss **returns** if the batch contains unroutable messages.

### 8.2. Why `CORRELATED` Fits Event-Driven Microservices

A service continuously emits `order.created`, `payment.authorized`, and `shipment.created` events. Each event has its own `eventId`, outbox state, and SLA.

`CORRELATED` enables:

- Attaching `eventId` to `CorrelationData`.
- Publishing many messages without synchronously waiting for each ACK.
- Updating **individual event** states as ACKs/NACKs/returns arrive.
- Selectively retrying returned or unconfirmed events according to policy.
- Measuring `publish_confirm_latency` and NACK/`NO_ROUTE` rates per exchange/routing key.

Trade-offs: the system must bound **in-flight publishes**, manage callback concurrency, persist send state, handle timeouts, and recover from late callbacks or process crashes between publish and confirm persistence.

### 8.3. Choosing by Specific Requirements

| Requirement | Recommendation |
| --- | --- |
| Small script/batch needing only "whole group ACKed" | `SIMPLE` + `invoke` + `waitForConfirmsOrDie` |
| Large batch wanting to know which specific item was NACKed/returned | `CORRELATED` with individual `eventId` |
| API needing a synchronous result after one publish at low volume | Either `SIMPLE` for a single publish or waiting on `CORRELATED` future with an explicit timeout |
| High-throughput system without blocking application threads | Asynchronous `CORRELATED`, bounded in-flight count, and backpressure |
| Detecting unroutable messages | **Publisher returns + mandatory**, independent of choosing SIMPLE/CORRELATED |
| Knowing the consumer finished business work | **Application-level acknowledgment/reply/status**, not publisher confirms |
| DB → event atomicity | **Transactional outbox**, not SIMPLE/CORRELATED alone |
| "Fire and forget without logging outcomes" | Unsuitable when event loss causes business harm |

## 9. Timeouts, Connection Loss, and Duplicate Risk

### 9.1. Timeout Does Not Confirm Publish Failure

Example:

1. Producer sends event `evt-1024`.
2. Broker accepts, persists, and sends ACK.
3. Network drops before the ACK reaches the producer.
4. Producer times out, assuming the event was never sent.
5. Producer retries the same event.

The broker can receive **two logically identical messages**. Therefore:

> **You cannot infer "no confirm seen" = "broker definitely does not have the message".**

For critical systems, the accurate state is `UNKNOWN`/`PENDING_CONFIRM` until reconciled or safely retried.

### 9.2. Consumer-Side Idempotency

`@RabbitListener` must be designed for **at-least-once delivery** whenever retries/redeliveries or producer republishes can occur. A typical pattern:

```java
@Component
class IdempotentOrderConsumer {

    private final ProcessedEventRepository repository;

    IdempotentOrderConsumer(ProcessedEventRepository repository) {
        this.repository = repository;
    }

    @RabbitListener(queues = "orders.created.q")
    public void consume(OrderCreatedEvent event) {
        // Illustrative logic; requires DB transaction and unique constraint
        // so check + insert + side effects remain consistent.
        if (repository.existsById(event.eventId())) {
            return;
        }

        // Record processed state with unique key(eventId),
        // perform business logic, and commit per policy.
        repository.saveProcessed(event.eventId());
    }
}
```

This illustrative snippet assumes an application-defined `OrderCreatedEvent` DTO and repository, not built-in Spring AMQP classes.

**Race condition warning:** a separate `existsById` followed by `saveProcessed` is **not enough** to prevent duplicates when multiple consumers run concurrently. Production requires a **unique constraint/atomic insert**, properly scoped transactions, and conflict handling. If there are non-DB external side effects (sending email, calling payment gateways), design idempotency for those external calls as well.

### 9.3. Transactional Outbox and Send States

Suppose a DB commit succeeds, but the JVM crashes right before `RabbitTemplate` publishes. Publisher confirms cannot rescue an event that **was never sent**. The outbox pattern closes that gap:

```mermaid
flowchart LR
    API[order-service API]
    DB[(Order DB)]
    OB[(Outbox table)]
    JOB[Outbox dispatcher]
    MQ[(RabbitMQ)]
    C[@RabbitListener]
    API -->|DB transaction| DB
    API -->|Same DB transaction| OB
    OB --> JOB
    JOB -->|Publish + CorrelationData| MQ
    MQ -->|ACK/Return| JOB
    MQ --> C
```

A simple publish state machine:

| Outbox state | Meaning | Handling |
| --- | --- | --- |
| `NEW` | Event saved to DB, not yet dispatched | Dispatcher picks up and sends |
| `PENDING_CONFIRM` | Send issued, awaiting ACK/NACK | Apply timeout/reconciliation |
| `BROKER_ACCEPTED` | Confirm ACK, no return on return-monitored path | Mark publish complete |
| `UNROUTABLE` | Broker returned message, no matching queue | Fix routing/topology and resend |
| `NACKED` | Broker declined responsibility | Retry with backoff after inspecting error |
| `UNKNOWN` | Connection/timeout left outcome uncertain | Safe retry or reconcile by `eventId` |
| `DEAD`/`FAILED_PERMANENT` | Retries exhausted or non-recoverable error | Alert/investigate; do not retry infinitely |

**Never mark an outbox record `BROKER_ACCEPTED` merely because `convertAndSend` returned normally.** Wait for the confirm and check returns when `mandatory`/`publisherReturns` are enabled.

With `CORRELATED`, a practical approach is persisting the event before publishing, reusing the same `eventId` across retries, and updating state in confirm handlers. Callbacks can be lost if the process crashes; the dispatcher must sweep items stuck in `PENDING_CONFIRM`.

## 10. Relationship to Consumer ACK, Retry, DLQ, and Transactions

Publisher confirms and consumer ACKs share the word ACK, yet represent **two independent directions**:

```text
Producer ---basic.publish---> RabbitMQ ---basic.deliver---> Consumer
Producer <--publisher ack---- RabbitMQ <---consumer ack---- Consumer
```

- Publisher ACK: the broker confirms the **publish** under its rules.
- Consumer ACK: the consumer informs the broker that the **delivery was processed** per the listener's ACK mode.
- If the consumer NACKs/requeues, the earlier publisher ACK is **not reversed**.
- If a message lands in a DLQ after exceeding retries, the original publish's publisher confirm still succeeded.
- If a consumer updates the DB and crashes before ACKing, RabbitMQ can redeliver; idempotency is required.
- If a producer retries due to a missing confirm, duplicates can also happen; these are **two separate sources of duplicates**.

### 10.1. Dead-Letter Queues Do Not Fix Producer Routing Errors

DLX/DLQ applies to messages **already inside a queue** that are rejected, expired, overflowed, or handled per broker policy. If a message has no matching binding and triggers a **publisher return**, it never entered the target queue; **that queue's DLX cannot "rescue" an unroutable message**.

Do not assume "having a DLQ configured" protects against publishing with the wrong routing key. Enable returns and handle `NO_ROUTE` separately.

### 10.2. Publisher Confirms Are Not Exactly-Once

Even with publisher confirms, persistent messages, durable/quorum queues, and consumer ACKs:

- A lost ACK on the producer side can lead to **republishing**.
- A lost ACK on the consumer side can lead to **redelivery**.
- Business side effects can succeed before the app records processing completion.

Therefore, practical architecture is **at-least-once with idempotency**, `eventId` tracking, and reconciliation; never treat `CORRELATED` as an exactly-once guarantee.

### 10.3. Should You Use AMQP Transactions Instead of Confirms?

Transactions carry much higher overhead and do not merge with database transactions. RabbitMQ recommends confirms for efficient publish tracking; choose AMQP transactions only with a very specific reason and full understanding of their limits.

Never configure a channel to be both transactional and in confirm mode, and never assume `@Transactional` on a service makes DB + broker updates atomic.

## 11. Performance and Resource Management

### 11.1. Why Waiting Per Message Is Usually Slow

If a producer publishes sequentially:

```text
publish msg-1 -> wait confirm
publish msg-2 -> wait confirm
publish msg-3 -> wait confirm
...
```

Each turn incurs a network round-trip and potentially broker disk persistence. For persistent messages, RabbitMQ can batch storage writes, so **waiting individually before sending the next** usually yields much lower throughput than sending multiple publishes and processing confirms asynchronously or in batches.

Strategy comparison:

| Sending approach | Pros | Trade-offs |
| --- | --- | --- |
| Publish one item and wait per confirm | Easy to understand, simple | Slow at high volume |
| `SIMPLE` send batch then wait once | Fewer wait round-trips | Hard to tell which item failed |
| `CORRELATED` multiple in-flight + futures | High throughput and per-item tracking | Must cap in-flight, handle timeouts, persist state |

### 11.2. Bounding In-Flight Publishes with `CORRELATED`

Do not spawn unbounded `CorrelationData` instances and callbacks when the broker is busy. For example, at 20,000 events/s, a 5-second confirm delay creates roughly **100,000 unconfirmed in-flight publishes** if the producer is uncapped (approx. 20,000 × 5).

You should:

- Cap in-flight publishes according to RAM, broker capacity, and target throughput.
- Keep an outbox/dispatcher queue to defer publishing instead of holding every future in memory.
- Alert when `oldest_unconfirmed_age` crosses a threshold.
- Avoid immediately republishing all items when the broker is overloaded; use backoff with jitter.
- Measure `confirm_latency`, NACK rate, returns, and connection/channel counts.

A limit like 1,000 in-flight publishes is only a **hypothetical starting point**; benchmark against your actual workload. Do not confuse in-flight publisher confirms with **consumer** `unacked` counts in the RabbitMQ Management UI.

### 11.3. Channel Cache and Callback Lifetime

`RabbitTemplate` borrows channels from `CachingConnectionFactory`. In modern Spring AMQP releases, the framework avoids returning a channel to the cache while confirms remain outstanding, preventing another operation from closing the channel and losing confirms.

If the channel cache is too small, channels are churned constantly; callback/confirm tracking and latency can consume extra resources. Inspect `CachingConnectionFactory#getCacheProperties()` and the RabbitMQ Management UI rather than guessing cache sizes.

Using a dedicated publisher connection can isolate publishing traffic from certain consumer-connection issues, but that is **separate** from enabling publisher confirms and does not replace bounding in-flight publishes.

## 12. Logging, Metrics, and Alerts

Recommended metrics (illustrative names, **not claiming Spring AMQP exports all of these out of the box**):

| Metric / log | Meaning | When to alert? |
| --- | --- | --- |
| `publisher_confirm_ack_total` | Publishes ACKed by broker | Compare against attempt count |
| `publisher_confirm_nack_total` | NACK count | Any abnormal spike |
| `publisher_return_total{reason}` | Returned messages, e.g., `NO_ROUTE` | > 0 in critical production flows |
| `publisher_confirm_latency_ms` | Latency from publish to confirm | p95/p99 exceeds SLO |
| `publisher_confirm_timeout_total` | Confirm wait timeouts | Spikes during broker/network issues |
| `publisher_inflight_count` | Publishes awaiting confirm | Steadily climbing or hitting cap |
| `publisher_oldest_unconfirmed_age` | Oldest unconfirmed event age | Exceeds operational threshold |
| `outbox_pending_count` | Events not yet confirmed published | Growing or not draining after incident |
| `queue_ready`, `queue_unacked`, `dlq_count` | Downstream/consumer path | Backlog, redelivery, poison messages |
| Channel close / `NOT_FOUND` / `ACCESS_REFUSED` | Topology/permission errors | Treat as configuration incident |

Logs might look like:

```text
eventId=evt-123
messageId=msg-123
exchange=orders.events
routingKey=order.created
confirmMode=CORRELATED
publishAttempt=3
confirmStatus=BROKER_ACCEPTED
confirmLatencyMs=45
```

Do not log raw sensitive payloads or use `eventId` as a metric label (unbounded cardinality). Trace messages by `eventId`/`traceId` in structured logs and appropriately sampled tracing.

## 13. Verifiable Hands-On Exercises

**Prerequisites:** Local/test RabbitMQ, Spring Boot with the right `spring-rabbit` starter version, exchange `orders.events`, and queue `orders.created.q` with binding `order.created` from section 4. If your Spring Boot project has multiple AMQP starters, inspect the dependency tree to confirm `RabbitTemplate` belongs to RabbitMQ AMQP 0.9.1.

### Exercise A — `SIMPLE` and Batch Confirms

1. Configure `spring.rabbitmq.publisher-confirm-type=simple`.
2. Use `template.invoke(...)` to publish 10 `order.created` messages within the same scope.
3. Call `waitForConfirmsOrDie(10_000L)` at the end of the scope.
4. Record start and end times, and observe broker receives/queue depth.
5. In the lab, try calling `waitForConfirmsOrDie` **outside** `invoke` to see why it is invalid; then fix it.
6. Simulate a channel/connection error in the test environment to observe exception/timeout behavior.
7. Compare latency between waiting after each message and waiting once per batch.

**Success criteria:** distinguish **whole-batch** results from **per-message** status; do not assume consumers have processed the messages.

### Exercise B — `CORRELATED` Per-Event Confirms

1. Switch `publisher-confirm-type` to `correlated`; enable `publisher-returns=true` and `template.mandatory=true`.
2. Publish 10 messages, each with a unique `CorrelationData(eventId)`.
3. Attach `getFuture().whenComplete(...)` and log `eventId`, ACK/NACK, and latency.
4. Verify each `eventId` pairs with its own confirm even if callbacks arrive out of expected publish order.
5. Drop the connection in the test environment to observe uncertain/exception states; do not mark a publish successful without a confirm.
6. Enforce an in-flight cap and measure the impact during continuous publishing.

**Success criteria:** track individual events via `CorrelationData` and handle ACK, NACK, exceptions, and timeouts.

### Exercise C — Distinguishing Publisher Returns from Confirms

1. Keep exchange `orders.events` and its queue/binding intact.
2. Publish with routing key `order.created`; expect `ACK=true` and no return.
3. Publish with routing key `order.missing` (**no binding**); with mandatory enabled, expect a `basic.return`/`ReturnedMessage` with `NO_ROUTE`, **potentially alongside `ACK=true`**.
4. Disable mandatory, repeat, and compare unroutable detection.
5. Publish to a non-existent exchange **only in a test environment**; verify the channel exception rather than expecting `NO_ROUTE`.
6. Summarize why `if (ack) success` is wrong without checking returns.

**Success criteria:** distinguish **BROKER_ACCEPTED**, **UNROUTABLE**, and **UNKNOWN** in the publish state model.

### Exercise D — Lost ACKs and Safe Duplicates

1. Include a stable `eventId` in the payload; build a consumer storing processed `eventId`s with a unique constraint.
2. Publish events with `CORRELATED` and track outbox state.
3. Simulate producer connection loss right after publishing or while awaiting a confirm.
4. Mark the attempt `UNKNOWN`, then retry with the same `eventId` using backoff.
5. Verify the consumer does not execute business side effects twice, even when RabbitMQ holds two messages.
6. Have the consumer finish processing and crash before ACKing; observe redelivery and the same idempotency guard.

**Success criteria:** explain why publisher confirms do not prevent duplicates on their own, even when both broker and producer follow the protocol properly.

### Exercise E — DLQ, ACK, and Business Completion

1. Make `@RabbitListener` throw an exception for a specific `eventId`.
2. Configure bounded retries, NACK/reject strategy, and DLX/DLQ.
3. Confirm the publisher confirm **can still be ACK** before the consumer fails.
4. Observe the message arriving in the DLQ and metrics like `queue_unacked`/redeliveries.
5. Present the three independent states: publish accepted, consumer processing failed, dead-lettered.

**Success criteria:** never use publisher confirms to report business completion.

## 14. Common Misunderstandings

| Misconception / symptom | Accurate interpretation |
| --- | --- |
| "`convertAndSend` didn't throw, so the broker definitely persisted the message" | Sending is asynchronous; publisher confirms and error handling are required |
| "`SIMPLE` means a simpler, weaker publisher ACK" | The broker protocol is the same; only Spring's waiting/correlation API differs |
| "`CORRELATED` guarantees exactly-once" | It only correlates confirms; retries can still duplicate |
| "`waitForConfirms` can be called anywhere after `convertAndSend`" | With `RabbitTemplate`, it must run inside a scoped `invoke` |
| "`SIMPLE` automatically waits after every publish" | You must explicitly call wait within a scope |
| "`ack=true` guarantees a queue received the message" | An unroutable mandatory message can emit `basic.return` before ACK |
| "Enabling `publisherReturns=true` is enough to get returns" | `mandatory=true` or an appropriate mandatory expression is also required |
| "Seeing no return means the publish definitely succeeded" | Missing exchanges, network/channel errors, or callback/config issues may exist |
| "A confirm ACK is `@RabbitListener`'s ACK" | Two independent ACK mechanisms in opposite directions |
| "Callbacks arrive in send order so `eventId` isn't needed" | Confirms are asynchronous and may reorder; use correlation |
| "A timeout means the broker never received the message" | The broker may have persisted it while the ACK was lost in transit |
| "A DLQ catches every message published with the wrong routing key" | DLQ applies to messages already enqueued; `NO_ROUTE` needs publisher returns |
| "With publisher confirms enabled, transactional outbox is unnecessary" | Outbox solves crashes between DB commit and publishing |
| "Doing heavy work in callbacks guarantees status persistence" | Heavy callbacks block the executor; use durable state/jobs and separate retries |

## 15. Production Checklist

Before deploying publisher confirms for a critical event flow:

1. Have you verified the Spring AMQP/RabbitMQ versions and whether `publisher-confirm-type` is actually `SIMPLE` or `CORRELATED`?
2. If `SIMPLE`: is `waitForConfirmsOrDie` inside `invoke`? Are batch size and timeout tuned for throughput?
3. If `CORRELATED`: does every event have a stable `eventId`, unique `CorrelationData`, and handlers for ACK/NACK/exceptions/timeouts?
4. Are `publisherReturns` and `mandatory` enabled when routing mismatches must be detected? Do you check `getReturn()` even when confirm is ACK?
5. Are exchanges, queues, bindings, vhosts, and permissions provisioned, tested in staging, and change-managed?
6. Does the producer bound in-flight publishes, apply backoff, and reconcile expired `PENDING_CONFIRM` events?
7. If publishing retries on timeout, does the consumer enforce idempotency via unique keys/transactions/reconciliation?
8. Are publisher confirms, returns, consumer ACK/retry/DLQ, and business outcomes measured **separately**?
9. Is there a plan for slow broker confirms or elevated persistent/quorum queue latency?
10. For DB-backed events, have you evaluated a transactional outbox to prevent losing events between commit and publish?

## 16. Self-Check Questions

1. How does a publisher `basic.ack` differ from a consumer `basic.ack` in timing and direction?
2. If `RabbitTemplate.convertAndSend(...)` returns, can you conclude the broker persisted the message?
3. When would you choose `ConfirmType.SIMPLE` over `CORRELATED`?
4. Why must `RabbitTemplate.waitForConfirmsOrDie(...)` be called inside `invoke(...)`?
5. What is `CorrelationData` used for? Is it the same as AMQP `MessageProperties.correlationId`?
6. Why can `ack=true` still accompany `NO_ROUTE`?
7. Why are both `publisherReturns` and `mandatory` needed to handle publisher returns?
8. How does publishing to a non-existent exchange differ from publishing with an unmatched routing key?
9. If a confirm future times out after the broker already persisted the message, what scenario can a retry cause?
10. Why do publisher confirms not replace DLQs, consumer ACKs, or a transactional outbox?
11. In a batch of 100 publishes with `SIMPLE`, how does a NACK on one message affect your retry strategy?
12. When publishing continuously with `CORRELATED`, which resources must be bounded to prevent performance degradation?

## 17. Summary

Publisher confirms are the mechanism by which **the broker confirms to the producer** that it processed a publish according to AMQP/RabbitMQ semantics:

- **`ConfirmType.SIMPLE`**: suited for **scoped synchronous waits** via `RabbitTemplate.invoke(...)` and `waitForConfirms(...)`/`waitForConfirmsOrDie(...)`; simple, but does not correlate individual messages.
- **`ConfirmType.CORRELATED`**: uses `CorrelationData` with `CompletableFuture` or `ConfirmCallback` to **track individual publishes asynchronously**; ideal for outboxes and many in-flight events.
- **Publisher returns**: requires `mandatory` + `publisherReturns` to detect `NO_ROUTE`; **`ACK=true` does not prove a message entered a queue**.
- **Consumer ACK**: completely independent; a publisher confirm never confirms that `@RabbitListener` finished processing.

A reliable Spring AMQP system combines **correct exchanges/queues/bindings**, publisher confirms + returns, persistent/durable configuration, bounded retry/backoff, idempotency, DLQs, an outbox when needed, and end-to-end observability. The ultimate goal is not "getting an ACK", but **knowing which stage a message is in and having a safe recovery path when any signal is lost**.

### Official References

- [Spring AMQP 4.1 — AmqpTemplate: Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/4.1/amqp/template.html): `RabbitTemplate.ConfirmCallback`, `ReturnsCallback`, `CorrelationData.getFuture()`, and `getReturn()`.
- [Spring AMQP — AmqpTemplate: Scoped Operations](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `invoke`, `waitForConfirms`, `waitForConfirmsOrDie`, and `SIMPLE`.
- [Spring AMQP — CachingConnectionFactory.ConfirmType API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/rabbit/connection/CachingConnectionFactory.ConfirmType.html): `NONE`, `SIMPLE`, `CORRELATED` values.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): publisher confirms/returns configuration and channel cache.
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html): `convertAndSend`/`send` overloads with `CorrelationData`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, sequence numbers, durability, and differences from consumer ACK.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirm strategies, mandatory returns, exchange errors, and handling uncertainty.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering/retries for messages that entered a queue.
