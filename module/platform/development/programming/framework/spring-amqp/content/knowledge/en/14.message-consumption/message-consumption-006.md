# Event-Driven Consumption with Listener Containers

**Chapter:** Message Consumption

In a Spring AMQP application, producers typically send messages through `RabbitTemplate` to a RabbitMQ exchange, and the broker routes them into queues. On the receiving side, there are two approaches: the application actively polls the queue to ask whether a message is present, or it **registers a consumer and lets the broker push messages whenever data arrives**. The second approach is called **event-driven consumption with a message listener container**.

The listener container is the background infrastructure component that maintains connections/consumers, invokes business code upon delivery, coordinates ACK/NACK, handles errors, recovers consumers after connection loss, and manages concurrency. In Spring AMQP, the most familiar way to declare one is `@RabbitListener`; behind the annotation still sits an actual **listener container**.

This lesson belongs to the **SPRING_AMQP** module, where we integrate RabbitMQ using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings, while building reliable asynchronous systems with publisher confirms, consumer ACKs, retries, dead-lettering, transactions, and observability.

**Lesson objectives:**

1. Distinguish a **polling consumer** from an **event-driven consumer**, understanding the difference between RabbitMQ `basic.get` and `basic.consume`.
2. Understand the roles of `SimpleMessageListenerContainer` (SMLC), `DirectMessageListenerContainer` (DMLC), `RabbitListenerContainerFactory`, and `RabbitListenerEndpointRegistry`.
3. Write a complete producer and listener wired via queue/exchange/binding and inspect consumer status in RabbitMQ.
4. Configure concurrency, prefetch, acknowledgements, retries, DLQs, and container lifecycle.
5. Diagnose backlogs, redeliveries, format errors, missing queues, and connection failures without confusing publisher confirms with consumer ACKs.

> Examples use **Spring AMQP RabbitMQ AMQP 0.9.1** (`spring-rabbit`). Generic AMQP 1.0 uses different listener/client APIs; do not copy `@RabbitListener` configurations verbatim to `@AmqpListener`.

## 1. Why Is It Called "Event-Driven Consumption"?

### 1.1. Polling: the application asks the broker

With `RabbitTemplate.receive(...)`, the application calls an API to fetch a message:

```java
Message message = rabbitTemplate.receive("orders.process.q");
if (message != null) {
    // Manually process message and coordinate the next fetch.
}
```

At the RabbitMQ protocol level, this is the **`basic.get`** flow. The application decides when to fetch next, handles timeouts, schedules runs, manages worker counts, and coordinates most of the orchestration.

Polling is useful when:

- Running an admin task that pulls a controlled number of messages.
- A service only processes work on a specific schedule.
- Writing tests, inspecting a queue, or building a small utility.

However, if run continuously, a `while` + `receive()` loop causes heavy request traffic when the queue is empty and is easily written without proper retries, backpressure, or clean shutdown.

### 1.2. Event-driven: registering a long-lived consumer

With `@RabbitListener` or a `MessageListenerContainer`, Spring AMQP registers a **consumer via `basic.consume`**. RabbitMQ actively pushes deliveries whenever the queue has messages and the consumer has available credit/prefetch.

```mermaid
sequenceDiagram
    participant P as Producer (RabbitTemplate)
    participant X as Exchange (orders.events)
    participant Q as Queue (orders.process.q)
    participant LC as Spring listener container
    participant H as @RabbitListener handler
    LC->>Q: basic.consume (register consumer)
    P->>X: basic.publish(order.created)
    X->>Q: Route via binding
    Q-->>LC: basic.deliver (push)
    LC->>H: Convert + invoke(payload)
    H-->>LC: Processing succeeds
    LC-->>Q: basic.ack (AUTO mode)
```

**The listener method does not "loop polling the queue" itself.** The container receives deliveries, manages threads/channels, and then invokes the application method.

### 1.3. Quick comparison

| Criterion | `RabbitTemplate.receive()` | `@RabbitListener` / listener container |
| --- | --- | --- |
| Typical AMQP mechanism | `basic.get` (pull) | `basic.consume` (push) |
| Who initiates fetching deliveries? | Application calls API | Broker pushes to registered consumer |
| Receive lifecycle | Per individual call | Consumer lives as long as container runs |
| Concurrency management | Application implements it itself | Container provides consumer/thread config |
| Prefetch / backpressure | Lacks the same long-lived push model | Limits unacked deliveries via prefetch |
| ACK/reject | Depends on API and usage; must manage carefully | `AUTO`, `MANUAL`, `NONE`, and error handling |
| Recovery on connection loss | Caller handles retry/catch | Container has consumer restart recovery |
| Use case | Scripts, intentional polling | Microservices processing messages continuously |

**Terminology note:** SMLC uses an **in-JVM internal queue** between the RabbitMQ client thread and the thread invoking the listener. This is not RabbitMQ `basic.get` polling. From the broker's perspective, SMLC is still a **push consumer**.

## 2. Where Does the Listener Container Fit in Spring AMQP Architecture?

```mermaid
flowchart LR
    P[Producer<br/>RabbitTemplate]
    E{{orders.events<br/>DirectExchange}}
    Q[(orders.process.q)]
    LC[Listener container<br/>Connection + Channel<br/>ACK + retry + lifecycle]
    CV[MessageConverter]
    H["@RabbitListener<br/>Business handler"]
    DLX{{orders.dlx}}
    DLQ[(orders.failed.q)]
    P -->|order.created| E
    E -->|binding| Q
    Q -->|basic.deliver| LC
    LC --> CV --> H
    H -->|success| ACK[ACK]
    H -->|failed + reject without requeue| DLX
    DLX --> DLQ
```

Key components:

| Component | Responsibility |
| --- | --- |
| **`ConnectionFactory`** | Provides connections/channels to RabbitMQ; typically `CachingConnectionFactory` |
| **`RabbitListenerContainerFactory`** | **Creates and configures** containers for each `@RabbitListener` endpoint |
| **`MessageListenerContainer`** | **Runs consumers**; lifecycle, recovery, ACK, concurrency, prefetch |
| **`MessageListener` / `ChannelAwareMessageListener`** | Low-level callbacks receiving raw AMQP `Message`, and optionally `Channel` |
| **`@RabbitListener`** | Lets you write handlers as methods on a Spring bean |
| **`RabbitListenerEndpointRegistry`** | Stores and manages containers created for annotated endpoints |
| **`RabbitAdmin` / IaC** | Declares exchanges/queues/bindings; **not** the component invoking listeners |
| **`RabbitTemplate`** | Producer publishing; also has polling APIs, but does not replace listener containers |

### 2.1. Journey of a delivery

An `order.created` message typically passes through these steps:

1. Producer uses `RabbitTemplate` to publish to exchange `orders.events`.
2. RabbitMQ applies bindings/routing keys to place the message into `orders.process.q`.
3. The container has registered a consumer on the queue using a connection/channel from the factory.
4. The broker delivers the message within `prefetch` limits; the delivery carries `deliveryTag`, `redelivered`, and metadata.
5. The container optionally converts the body, then invokes the `@RabbitListener` method.
6. Business handler processes it and may commit a DB transaction or call downstream services.
7. Container ACKs/NACKs/rejects per `acknowledgeMode` and outcome.
8. The message leaves the queue when ACKed; if rejected without requeue and a valid DLX exists, the broker routes it per dead-letter rules.

If the container is not running yet or the broker has no consumers, **messages can wait in the queue** depending on durability/TTL/limit settings. Events arriving with no active listener do not mean any application method is being invoked.

### 2.2. Container manages infrastructure, application manages business logic

The container knows how to:

- Start/cancel RabbitMQ consumers.
- Maintain and recover connections/channels.
- Adjust consumer counts and prefetch.
- Invoke handlers and control ACK/NACK/requeue.
- Trigger retry advice/error handlers and emit lifecycle events.
- Execute shutdown according to configuration.

The container **does not know** whether an email sent successfully, whether a transfer posted, or what a DB write means in business terms. The application must guarantee idempotent processing, error classification, and reliable persistence.

## 3. Complete Example: Consuming Order Creation Events

### 3.1. Declaring topology in local/test

We use:

- Exchange: `orders.events` of type `direct`.
- Routing key: `order.created`.
- Processing queue: `orders.process.q`.
- Dead-letter exchange: `orders.dlx`.
- Dead-letter queue: `orders.failed.q`.
- DLQ binding: `orders.failed`.

```java
import org.springframework.amqp.core.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("local")
class LocalOrderTopology {

    @Bean
    Declarables orderResources() {
        DirectExchange events =
                new DirectExchange("orders.events", true, false);
        DirectExchange deadLetterExchange =
                new DirectExchange("orders.dlx", true, false);

        Queue work = QueueBuilder.durable("orders.process.q")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("orders.failed")
                .build();
        Queue dead = QueueBuilder.durable("orders.failed.q").build();

        Binding workBinding = BindingBuilder.bind(work)
                .to(events).with("order.created");
        Binding deadBinding = BindingBuilder.bind(dead)
                .to(deadLetterExchange).with("orders.failed");

        return new Declarables(
                events, deadLetterExchange,
                work, dead,
                workBinding, deadBinding);
    }
}
```

This is an **experimental configuration**. `Declarables` only describes resources; declaring them on the broker requires an appropriate `RabbitAdmin`, connection, and `configure` permissions. In production, ops teams typically provision exchanges, queues, bindings, and DLX/DLQs via IaC/policies before deployment. Never delete or redeclare a queue with a backlog just to change parameters.

### 3.2. Producer sending messages

To avoid noise from JSON converters in a lesson focused on listeners, we send a `String` payload first:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderCreatedPublisher {

    private final RabbitTemplate template;

    OrderCreatedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String orderId) {
        template.convertAndSend(
                "orders.events",
                "order.created",
                orderId);
    }
}
```

`RabbitTemplate.convertAndSend` applies the configured converter (which supports String by default), then publishes via exchange/routing key. It **does not call the handler directly**; RabbitMQ routes, stores, and pushes deliveries when consumers are active.

### 3.3. A listener with `AUTO` acknowledgement

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("auto-demo")
class OrderProjectionListener {

    private final OrderProjectionService projection;

    OrderProjectionListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @RabbitListener(
            id = "orders-projector",
            queues = "orders.process.q",
            concurrency = "2-6")
    public void onOrderCreated(String orderId) {
        projection.applyOnce(orderId);
        // Method succeeds -> container handles ACK in AUTO mode.
    }
}
```

`OrderProjectionService` is **a business service you implement**, not a Spring AMQP class:

```java
public interface OrderProjectionService {

    // Ensure idempotent apply by orderId/eventId with DB constraints.
    void applyOnce(String orderId);
}
```

**In this demo**, `onOrderCreated(String)` receives the exact String payload sent by the producer. With JSON DTOs, you must register an appropriate `MessageConverter` on both producer and listener; do not merely swap the `String` parameter for a `record` and assume the converter will guess the format automatically.

With `concurrency = "2-6"` on **SimpleMessageListenerContainer**, minimum consumers is 2 and maximum is 6 under load. If using **DirectMessageListenerContainer**, `"2-6"` is not valid; DMLC uses an integer `consumersPerQueue`.

### 3.4. Enabling `@RabbitListener` infrastructure

In Spring Framework/Spring AMQP without Spring Boot, enable annotation processing:

```java
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableRabbit
class RabbitListenerEnabled {
}
```

In Spring Boot with appropriate RabbitMQ infrastructure/auto-configuration, `@RabbitListener` is typically already supported when the starter is present. You do not manually create a container bean for each method.

**Check the starter for your Boot version**: modern versions distinguish the RabbitMQ AMQP 0.9.1 starter from generic AMQP 1.0. This lesson assumes `RabbitTemplate`/`@RabbitListener` from `spring-rabbit`.

## 4. `@RabbitListener` Works via a Container Factory

When Spring scans:

```java
@RabbitListener(queues = "orders.process.q")
public void handle(String data) {
    // ...
}
```

the framework creates an endpoint for the method and uses a `RabbitListenerContainerFactory` bean to **instantiate the container** executing that endpoint. By default, if no factory is specified, Spring looks up the bean named **`rabbitListenerContainerFactory`**.

### 4.1. Configuring SMLC in Java

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ListenerFactoryConfig {

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        return factory;
    }
}
```

These settings apply by default to `@RabbitListener` endpoints using that factory. If an endpoint explicitly sets `concurrency`, the endpoint attribute overrides the factory's concurrency setting.

If Spring Boot already auto-configured a default factory, declaring your own bean like above **replaces the default configuration with your custom one**. Verify whether you need to preserve customizers, message converters, observations, or retry settings previously configured by Boot. Avoid setting conflicting YAML and Java configurations without checking precedence.

### 4.2. Configuring with `application.yml` in Spring Boot

Example for RabbitMQ AMQP 0.9.1 configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 10
        acknowledge-mode: auto
        auto-startup: true
```

In the `@RabbitListener(concurrency="2-6")` example, the endpoint's concurrency range is 2–6 just like the YAML. For clarity in labs, **pick one primary configuration source**: either factory/YAML config, or intentional overrides on the annotation.

### 4.3. Configuring DMLC when needed

```java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class DirectListenerFactoryConfig {

    @Bean("directOrderFactory")
    DirectRabbitListenerContainerFactory directOrderFactory(
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConsumersPerQueue(3);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

An endpoint can reference a dedicated factory:

```java
@RabbitListener(
        id = "orders-direct",
        queues = "orders.process.q",
        containerFactory = "directOrderFactory",
        concurrency = "3")
public void handleDirect(String orderId) {
    // Process event.
}
```

**This is an alternative option**, not a second listener to enable alongside `orders-projector` in the example. If both listen to `orders.process.q`, RabbitMQ treats them as **competing consumers**; each delivery goes to one consumer rather than being copied to both methods.

## 5. Comparing the Two Container Types: SMLC vs. DMLC

Spring AMQP provides two primary containers for `spring-rabbit`:

- **`SimpleMessageListenerContainer` (SMLC)**: the traditional model with an internal buffer queue and container-managed consumer threads.
- **`DirectMessageListenerContainer` (DMLC)**: the RabbitMQ Java client thread invokes the listener more directly, reducing thread handoff.

| Criterion | SMLC | DMLC |
| --- | --- | --- |
| Delivery pipeline | RabbitMQ client thread → internal queue → consumer thread → handler | RabbitMQ client dispatch thread → handler |
| Consumer count config | `concurrentConsumers`, `maxConcurrentConsumers`, `concurrency="m-n"` | `consumersPerQueue`, `concurrency="n"` |
| Auto-scaling consumers under load | Scales dynamically between min/max | No equivalent auto-scale; consumers/queue can be adjusted programmatically |
| Multiple queues in one container | Each consumer can receive from all configured queues on the same channel | Each consumer binds to one queue; total consumers scale with queue count |
| Consumer-side batching | Supports `consumerBatchEnabled` / `batchSize` per feature | Does not support the same SMLC consumer-side batching |
| Reducing ACK count | `batchSize` can coordinate ACKs/transactions | `messagesPerAck` with different constraints |
| Dynamic add/remove queues | May restart/cancel container consumers | Only affects consumers for the changed queue |
| Thread sizing | Needs a `TaskExecutor` sized for consumer counts | Needs RabbitMQ client executor with enough threads for listeners |
| Strengths | Flexible concurrency, batching, dedicated worker model | Fewer thread hops, easier dynamic queue changes |
| Good default choice? | Often the easiest starting point | Choose when its specific traits are needed and benchmarked |

### 5.1. SMLC does not guarantee sequential processing

With `concurrentConsumers = 3`, the container opens three consumers. They can receive and process messages **in parallel** from the same queue. When consumers run at different speeds, **completion order** does not necessarily match broker delivery order.

If strict ordering is needed for an event stream, evaluate:

- Only one active consumer or partitioning by business key.
- `prefetch=1` when reducing in-flight deliveries buffered in the client.
- Not running multiple service instances consuming the same queue without ordering control.
- Avoiding retries/requeues that let an older event arrive after a newer one.

### 5.2. DMLC is not "always faster"

DMLC avoids a context switch, but listeners execute on threads from the RabbitMQ client executor. If business handlers call slow APIs/DBs or block for long periods, you must size the connection factory's thread pool across **all DMLCs sharing that factory**, not just one container.

SMLC uses dedicated consumer threads from a `TaskExecutor`, which can be convenient for blocking work. Both should be benchmarked on throughput, latency, concurrency, and unacked counts.

### 5.3. How multiple queues change concurrency differently

Suppose one container listens to three queues `q1`, `q2`, `q3`:

- **SMLC `concurrentConsumers=2`**: creates **two consumers**, each using one channel to consume across the container's queues.
- **DMLC `consumersPerQueue=2`**: typically creates **two consumers per queue**, totaling **six consumers/channels** across the three queues.

If you copy the number 2 between modes without considering queue count, actual consumer and channel counts can differ dramatically.

## 6. Prefetch, Concurrency, and Backpressure

### 6.1. Prefetch limits messages awaiting ACK

`prefetchCount` controls how many **unacknowledged** deliveries the broker allows to be dispatched to each consumer under RabbitMQ QoS.

Suppose:

```text
Queue: orders.process.q
Container: SMLC
Concurrent consumers: 4
Prefetch: 10
Acknowledge mode: AUTO
```

Roughly speaking, the broker can hold up to **4 × 10 = 40 outstanding deliveries** across this consumer group (assuming no other QoS/scope settings). These are messages that have **left ready state** and are awaiting processing/ACK, not 40 completed messages.

**Since Spring AMQP 2.0, the listener container default prefetch is 250** to keep consumers busy and boost throughput. This is **not** ideal for every workload:

- Large messages/slow consumers: 250 outstanding per consumer can spike RAM and latency.
- Strict ordering needs: start testing `prefetch=1` with matching concurrency.
- Many consumers under low load: lower prefetch helps distribute work evenly.
- Lightweight processing, high load: higher prefetch can improve throughput if downstream keeps up.

### 6.2. The resource multiplication problem

If a service runs 5 instances, each with 6 consumers and prefetch 100:

```text
instances  = 5
consumers/instance = 6
prefetch/consumer  = 100

Simplified upper bound on unacked deliveries:
5 × 6 × 100 = 3000
```

If each payload is around 1 MiB, just the body bytes of outstanding deliveries hit a theoretical maximum near **3 GiB**, excluding object overhead, buffers, and copies. **This example only illustrates the risk**, not an exact memory measurement; clients and brokers maintain various additional buffers and state.

Therefore, concurrency and prefetch must be sized alongside:

- Average/p95/p99 processing time.
- Capacity of DB, downstream HTTP services, and thread pools.
- Message size, queue type, and broker memory.
- Number of service instances/replicas.
- Tolerance for redelivery, out-of-order execution, and SLAs.

### 6.3. Quick throughput sanity-check formula

If a handler averages 200 ms to finish one message, one sequential consumer has an approximate capacity of:

```text
1 / 0.2 s ≈ 5 messages/s
4 consumers ≈ 20 messages/s (ideal estimate)
```

Actual numbers are bounded by contention, broker, prefetch, network, DB transactions, locks, and thread counts. Never crank consumers up to 100 when your database only sustains 30 requests/s.

### 6.4. Two worker groups on one queue

If two applications both declare `@RabbitListener(queues = "orders.process.q")`, the broker dispatches deliveries as **competing consumers**. That scales **one job**, rather than delivering each event to both applications.

If email-service and audit-service **both need every event**, use **two independent queues** bound to the exchange, such as `orders.email.q` and `orders.audit.q`. Never try to achieve fan-out by putting two listeners on the same queue.

## 7. ACK Modes: `AUTO`, `MANUAL`, and `NONE`

In Spring AMQP, `AcknowledgeMode` has three values:

| Mode | Who ACKs? | When to Use? | Risks |
| --- | --- | --- | --- |
| **`AUTO`** (container default) | Container ACKs when listener finishes normally; rejects/nacks on failure | Most synchronous business handlers | Must understand retry/requeue/error handlers |
| **`MANUAL`** | Application explicitly calls `Channel.basicAck/basicNack/basicReject` | Need manual control or specialized async workflows | Forgetting ACK creates unacked backlog; double ACK closes channel |
| **`NONE`** | Broker **auto-acks** immediately on delivery without waiting for consumer ACK | Only when message loss is acceptable | If handler crashes, broker will not redeliver because delivery is already settled |

Spring's **`AUTO`** name is **not equivalent** to RabbitMQ `autoAck=true`. On the wire:

- Spring `AUTO`: the application **does send ACK**, dispatched by the container on behalf of the handler.
- Spring `NONE`: RabbitMQ **autoAck/noAck**; the broker considers delivery complete immediately upon dispatch.

### 7.1. `AUTO`: simple, yet requires proper exception handling

```java
@RabbitListener(queues = "orders.process.q")
public void handle(String orderId) {
    projection.applyOnce(orderId);
    // Returns normally: container ACKs.
    // Throws exception: container handles error per config.
}
```

If `applyOnce` throws an exception, Spring handles it via the listener container and error handler. By default, some business exceptions may cause messages to **be requeued and redelivered**, creating a loop if the root cause is unrecoverable. Never wrap everything in a `try/catch` that swallows all exceptions and returns normally, because the container will then **ACK a message that failed processing**.

### 7.2. `MANUAL`: demonstrating explicit ACK/NACK

This is an **alternative** to the `auto-demo` listener; do not enable both listeners on the same queue in the lab if you want a clean comparison.

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.context.annotation.Profile;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
@Profile("manual-demo")
class ManualOrderListener {

    private final OrderProjectionService projection;

    ManualOrderListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @RabbitListener(
            id = "orders-manual",
            queues = "orders.process.q",
            ackMode = "MANUAL")
    public void onOrder(
            String orderId,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

        try {
            projection.applyOnce(orderId);
            channel.basicAck(tag, false);
        } catch (IllegalArgumentException permanentError) {
            // Invalid data: do not requeue; broker uses DLX if present.
            channel.basicReject(tag, false);
        } catch (RuntimeException transientError) {
            // Illustrates transient error; avoid infinite requeue loops.
            channel.basicNack(tag, false, true);
        }
    }
}
```

Meaning of parameters:

- `basicAck(tag, false)`: ACKs **one** delivery tag.
- `basicReject(tag, false)`: rejects one delivery, **without requeue**.
- `basicNack(tag, false, true)`: negatively ACKs one delivery, **allowing requeue**.
- `false` as the second argument of `basicAck/basicNack` is `multiple=false`, avoiding accidentally acknowledging multiple outstanding messages on the channel.

**Production warning:** `basicNack(..., requeue=true)` can send the exact same message back **immediately**, causing a hot loop if an external dependency stays down. Design retry delays, attempt limits, DLQs, or broker delivery limits per queue type. If sending an ACK fails because the channel closes after the DB already committed, the broker may redeliver; business handlers still need idempotency.

### 7.3. Truly asynchronous handlers

`@RabbitListener` can return `CompletableFuture<?>` or `Mono<?>` for asynchronous processing/replies. In that case, the ACK must be tied to **the future's completion outcome**, rather than ACKing immediately when the method returns the future object.

Modern Spring AMQP supports adjusting ACK behavior when detecting async return types, but you must **verify listener configuration and future completion handling for your exact version**. Never spawn `new Thread(...).start()` and return `void`: under `AUTO`, the container may ACK before the background work finishes.

### 7.4. ACK does not mean business outcomes are saved

A handler might call an external service, get HTTP 200, and ACK, while the downstream API processes asynchronously and eventually fails. RabbitMQ only knows the consumer confirmed the delivery, not that end-to-end business processing succeeded.

To guarantee side effects:

- Commit the transaction storing business state before ACKing.
- Persist `eventId` with a unique constraint/idempotency record.
- Use an outbox for downstream events if publishing after DB commit.
- Monitor **publisher confirms**, **consumer ACKs**, and **business completion** separately.

## 8. Error Handling, Retries, and DLQs in Listener Containers

### 8.1. Three distinct error categories

| Error Category | Examples | Response |
| --- | --- | --- |
| **Invalid data** | Malformed JSON, missing schema fields, unsupported event version | Do not retry blindly; quarantine/DLQ and trace producer root cause |
| **Transient dependency failure** | DB timeout, HTTP 503, rate limit | Bounded retries with backoff, ultimately DLQ |
| **Infrastructure/connection error** | Broker restart, socket disconnect | Container recovery, monitor consumer state and reconnect attempts |

A parse error can occur **before the `@RabbitListener` method is called**. A `try/catch` inside the handler will not catch these. Spring AMQP includes `ConditionalRejectingErrorHandler`, which treats certain fatal errors specially by default, so verify your actual configuration to know whether messages are discarded, requeued, or dead-lettered.

### 8.2. Why does `defaultRequeueRejected=false` need a DLX?

If a listener throws an exception and is configured to reject without requeue:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        default-requeue-rejected: false
```

The broker can dead-letter the message per `x-dead-letter-exchange` or a matching queue policy. If **no DLX/target binding exists**, the message may be discarded. Always provision DLQ topology **before** changing reject behavior, and verify failed messages actually arrive in `orders.failed.q`.

An `@RabbitListener` method can also explicitly throw `AmqpRejectAndDontRequeueException` to request rejection without requeue for a specific case, independent of the listener container's default setting.

### 8.3. Retry is a bounded attempt limit, not an infinite requeue loop

In Spring Boot with `simple` RabbitMQ listeners, you can configure retry advice using the properties supported by your version:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        prefetch: 10
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          max-retries: 2
          initial-interval: 1s
          multiplier: 2.0
          max-interval: 10s
```

Illustrative **in-listener-pipeline retry**: in Spring Boot 4.1, `max-retries: 2` allows up to two retries after the initial attempt (three attempts total). When all attempts fail, the recoverer/reject policy decides between ACK, requeue, DLQ, or custom handling. Verify exact property names and semantics for your **Boot version** before deploying to production.

**Important:** Spring listener retry does not mean broker-side delay. In-memory retry/backoff holds consumer resources during waits. For long delays or heavy load, consider TTL/DLX retry queues or delayed message plugins; distinguish this from `basicNack` with `requeue=true`, which typically redelivers immediately.

### 8.4. Advice chain example for bounded retries

When you need explicit recovery wiring, Spring AMQP provides `RetryInterceptorBuilder`:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Bean
RetryOperationsInterceptor orderListenerRetry() {
    return RetryInterceptorBuilder.stateless()
            .maxAttempts(3)
            .backOffOptions(1000, 2.0, 10000)
            .recoverer(new RejectAndDontRequeueRecoverer())
            .build();
}
```

Then attach the interceptor to the **factory used by your listener**, e.g.:

```java
factory.setAdviceChain(orderListenerRetry);
```

This is an **alternative** to YAML auto-configured retry; do not enable both without understanding the resulting advice chain. `RejectAndDontRequeueRecoverer` signals reject-without-requeue once retries exhaust, letting the broker dead-letter if the queue has a DLX. By contrast, some default or custom recoverers may **consume/ACK the failed message**, in which case the broker will not dead-letter it automatically.

### 8.5. Idempotency and transactions

Suppose a handler commits to the DB and the JVM crashes before ACK. When the connection drops, the broker can redeliver the message to another consumer. If the handler updates a balance again without an `eventId`/idempotency check, business state becomes corrupted even though the container behaved correctly.

Requirements:

1. Producer generates a stable `eventId` that stays unchanged across retries/replays.
2. Consumer writes an idempotency record with a unique constraint **in the same transaction as the business update** whenever possible.
3. Only ACK after the durable transaction commits.
4. When external side effects lie outside the DB transaction, use idempotency keys on the external system or an orchestration workflow.
5. If publishing subsequent events after DB commit, consider a transactional outbox.

Spring's `@Transactional` on a handler does not create an **atomic distributed transaction** across DB and RabbitMQ. Separate AMQP transactions (`channelTransacted`) also do not replace an outbox for DB+broker atomicity.

## 9. Lifecycle of a Listener Container

A listener container typically implements Spring's `SmartLifecycle`:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Starting: ApplicationContext starts
    Starting --> Running: Consumer registered
    Running --> Recovering: Connection lost / consumer canceled
    Recovering --> Running: Reconnect and consume
    Running --> Stopping: Application shutdown / stop
    Stopping --> Stopped: Drain or forceStop policy
    Stopped --> Starting: Manual start
    Stopped --> [*]
```

In production, you usually want containers to **start automatically**; occasionally you must wait for database migrations, tokens/secrets, broker setup, or a business dependency to become ready before consuming.

### 9.1. Controlling via `RabbitListenerEndpointRegistry`

Containers created for `@RabbitListener` are managed inside `RabbitListenerEndpointRegistry` and are **not necessarily standalone beans** you autowire by name.

```java
import org.springframework.amqp.core.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
class ListenerLifecycleControl {

    private final RabbitListenerEndpointRegistry registry;

    ListenerLifecycleControl(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    void pauseOrders() {
        MessageListenerContainer container =
                registry.getListenerContainer("orders-projector");
        if (container != null) {
            container.stop();
        }
    }

    void resumeOrders() {
        MessageListenerContainer container =
                registry.getListenerContainer("orders-projector");
        if (container != null) {
            container.start();
        }
    }
}
```

These methods **illustrate the API only**. Never expose `pauseOrders/resumeOrders` as unauthenticated public HTTP endpoints. Production needs authorization, auditing, and rules for when pausing consumption is permitted and how backlogs recover.

If `autoStartup=false` is set, the container can be started once dependencies are ready. With multiple listeners, use `getListenerContainerIds()`/`getListenerContainers()` to inspect running endpoints.

### 9.2. Normal shutdown and `forceStop`

When stopping a container, by default the framework tries to finish processing **prefetched** messages before shutting down, subject to timeout/shutdown settings. When `forceStop=true` is set in supporting versions, the container may stop after the current message and allow remaining prefetched deliveries to be **requeued**, enabling faster handover at the cost of higher redelivery likelihood.

Coordinate:

- Container graceful shutdown timeout.
- Handler p99 processing time.
- Pod/container termination grace period on the deployment platform.
- Idempotency when a consumer stops after committing DB work but before ACK.
- Unacked volume when prefetch is large.

### 9.3. Deleted/missing queues or broker-canceled consumers

Containers can check queues via **passive declaration**, attempt to register consumers, and retry when connections or queues are temporarily unavailable. Whether missing queues are **fatal or trigger recovery** depends on `missingQueuesFatal`, container type, and version.

If a queue is deleted on the broker while the app is running:

- The listener may receive a consumer cancellation.
- The container attempts recovery per configuration.
- If a queue was intentionally deleted permanently, update the container's subscribed queue list; otherwise it may keep attempting to subscribe.
- Never solve `PRECONDITION_FAILED` caused by mismatched queue arguments by turning on infinite retries.

**Auto-recovery is not auto-provisioning:** declaring exchanges/queues/bindings still requires an authorized `RabbitAdmin` or infrastructure pipeline. IaC-managed production environments should not rely on every listener recreating topology on its own.

## 10. Creating Containers Directly Without `@RabbitListener`

Annotations fit most apps, yet you can also create container beans for a `MessageListener` or `ChannelAwareMessageListener` callback.

Example listener receiving **raw bytes**:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.MessageListener;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("raw-demo")
class RawListenerConfig {

    @Bean
    SimpleMessageListenerContainer rawContainer(
            ConnectionFactory connectionFactory) {

        SimpleMessageListenerContainer container =
                new SimpleMessageListenerContainer(connectionFactory);

        container.setQueueNames("orders.raw.q");
        container.setAcknowledgeMode(AcknowledgeMode.AUTO);
        container.setConcurrentConsumers(1);
        container.setPrefetchCount(5);

        container.setMessageListener((MessageListener) message -> {
            String payload = new String(
                    message.getBody(), StandardCharsets.UTF_8);
            System.out.println("RAW received: " + payload);
        });

        return container;
    }
}
```

**`orders.raw.q` must be provisioned before enabling the profile.** This container bean has its own lifecycle in the ApplicationContext, separate from annotated endpoints registered in `RabbitListenerEndpointRegistry`.

When using raw `MessageListener`:

- You decide how to deserialize, inspect metadata, and validate.
- If an exception is thrown, the container still handles ACK/requeue per `AcknowledgeMode` and error settings.
- With `ChannelAwareMessageListener`, the callback also receives `Channel` for manual ACK/NACK when needed.
- Do not mix a raw listener and an annotated listener on the same queue in a lab and then be surprised when messages split across both handlers.

## 11. Message Conversion and Event Contracts

When using `@RabbitListener`, the framework must turn `byte[]` from RabbitMQ into Java parameters.

```mermaid
flowchart LR
    B[AMQP body bytes + properties]
    C[Spring AMQP MessageConverter]
    M[Java payload]
    A[Method argument converter]
    H["@RabbitListener(String / DTO)"]
    B --> C --> M --> A --> H
```

Example receiving a JSON DTO:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId) {
}

@Component
class JsonOrderListener {

    @RabbitListener(
            queues = "orders.json.q",
            messageConverter = "jsonConverter")
    void handle(OrderCreatedEvent event) {
        // Validate schema, eventId, and idempotency.
    }
}
```

This example assumes `jsonConverter` is a message converter bean matching your Spring AMQP/Jackson version (Spring AMQP 4.x uses the `JacksonJsonMessageConverter` family). Queue `orders.json.q` must also exist and be bound properly. Setting `contentType=application/json` on the producer does not guarantee a valid schema; verify JSON, type mapping, and event versions.

**Conversion errors can happen before the handler runs.** Check error handlers, reject policies, and DLQs instead of placing all error handling inside the annotated listener method.

### 11.1. One class with multiple event types

Spring AMQP supports class-level `@RabbitListener` combined with `@RabbitHandler` on multiple methods, selecting the handler by converted payload type. This helps when one queue carries multiple message types sharing a contract.

However, distinct events with separate SLAs, retry/DLQ rules, and priorities should usually use separate queues because:

- One poison event can slow down the entire queue.
- Multiple class-level handlers share one container and concurrency pool.
- Adding or removing an event type can impact other consumers.
- Handler selection relies on converted payloads, requiring trustworthy type headers/schemas.

Do not confuse multiple `@RabbitHandler` methods with multiple RabbitMQ consumers: a class-level listener endpoint is managed by the container as a single subscription.

## 12. Ensuring Reliable Processing: Three Confirmation Layers

Beginners often assume that `@RabbitListener` returning normally means the message is "completely safe." Distinguish three milestones:

| Layer | Confirming Component | Meaning | Does Not Guarantee |
| --- | --- | --- | --- |
| **Publisher confirm** | RabbitMQ → `RabbitTemplate` | Broker processed the publish per confirm rules | Does not confirm the consumer ran |
| **Consumer ACK** | Listener/container → RabbitMQ | Consumer accepted the delivery | Does not confirm final downstream systems completed |
| **Business completion** | DB/workflow/domain service | Business side effects reached the desired state | Not necessarily 1:1 with deliveries when retries occur |

Typical flow:

```text
1. Producer commits order.
2. Producer publishes event.
3. RabbitMQ publisher-confirm ACK.
4. Queue stores message.
5. Listener container receives delivery.
6. Handler commits DB projection.
7. Listener container basic.ack.
```

Every gap between these steps carries crash risk:

- **Between steps 1 and 2:** use a transactional outbox to avoid losing events.
- **Between steps 2 and 3:** producer may not know whether the broker received it; retries can create duplicates.
- **Between steps 6 and 7:** broker may redeliver an already-processed event; requires idempotency.
- **After reject:** may need DLX/DLQ so failures are not silently lost.

`order.created` events processed with **at-least-once** semantics always need idempotency; never claim "exactly once" solely because of a listener container.

## 13. Observing Listener Containers in Production

To know whether consumers work properly, do not count published messages alone. At minimum, monitor:

| Signal | Typical Source | Question Answered |
| --- | --- | --- |
| Consumer count per queue | RabbitMQ Management UI / metrics | Is the listener actually registered? |
| Queue ready | Broker | Is an undelivered backlog building up? |
| Queue unacked | Broker | Are delivered-but-unACKed messages growing? |
| Publish rate / deliver rate / ACK rate | Broker | Is the producer faster than completion rate? |
| p95/p99 handler latency | Micrometer/Observation or app metrics | Which handler is slow? |
| Retry/redelivery/DLQ count | Broker + app logs | Poison messages or downstream failures? |
| Consumer startup/recovery events | Spring events/logs | Dropped connections, missing queues, or consumer cancellations? |
| Active consumers/concurrency | Container state + broker | How far has the system scaled? |
| Connection/channel count, resource alarms | Broker | Channel exhaustion, RAM, file descriptors, or disk pressure? |
| Processing success by eventType | App domain metrics | Is business work actually succeeding? |

### 13.1. Analyzing backlogs with Little's Law, not just adding consumers

If the broker receives 100 messages/s while consumers finish 70 messages/s, the backlog grows by roughly **30 messages/s** over that window. In 10 minutes, it grows by nearly 18,000 messages if load holds and no TTL/limit applies.

Raising `concurrency` can help if the bottleneck is CPU/threads; however, if the limit is a database or API rate limit, adding consumers can cause more requests to fail, increasing retries and DLQs.

Observe signals together:

- `ready` rising while `unacked` is low: consumers are not pulling fast enough, missing consumers, or disconnected.
- `unacked` high, ACK rate low: slow handlers, overly high prefetch, or blocked on dependencies.
- Consumer count = 0: no registered consumers; listener may have failed startup or queue/broker errored.
- Many redeliveries for the same `eventId`: inspect retry policies, data errors, and idempotency.
- DLQ growing after a rollout: likely schema/converter regression or bad routing config.

### 13.2. Useful structured logging

Example:

```text
service=order-projection
listenerId=orders-projector
queue=orders.process.q
eventId=evt-1005
orderId=ORD-1024
redelivered=true
processingMs=83
outcome=ALREADY_APPLIED
```

Do not log full sensitive payloads. Never use `eventId` as a high-cardinality metric label. Keep `eventId`/`traceId` in structured logs and tracing for per-transaction lookup, while metrics use bounded labels like `listenerId`, `queue`, `eventType`, and `outcome`.

## 14. Common Configuration Pitfalls

| Symptom | Likely Cause | Check and Fix |
| --- | --- | --- |
| `@RabbitListener` never invoked | Annotation infrastructure disabled, class not a Spring bean, wrong queue, or container stopped | Verify `@Component`, starter/`@EnableRabbit`, registry, and consumer count |
| Queue has messages yet consumer count = 0 | Container failed to connect or start | Check broker/vhost, credentials, queue existence, and logs |
| Messages go to the "other" listener | Two listeners on the same queue are competing consumers | Split into separate queues via exchange/binding if both need copies |
| No messages received despite publisher ACK | Exchange lacks matching binding | Check routing keys/bindings and enable publisher returns/mandatory |
| Messages processed repeatedly in a loop | Handler throws, default requeue, infinite retry | Classify permanent/transient errors, bound retries, and add DLQ |
| Messages "disappear" when listener throws | `NONE` auto-ack or reject without requeue and no DLX | Inspect ACK mode, DLX/bindings, and broker logs |
| Queue unacked grows without ACKs | Blocked handler, forgotten manual ACK, or excessive prefetch | Thread dumps, slow downstream calls, ACK paths, prefetch |
| Duplicate processing after restart | DB committed but ACK never reached broker | Idempotency keys, unique constraints, and transactions |
| Does not scale under load | DMLC uses `consumersPerQueue`, lacking SMLC max concurrent auto-scale | Check container type and `concurrency` |
| Raising `concurrency` overloads DB | More consumers than downstream capacity | Measure throughput/latency/connection pools and lower concurrency |
| `PRECONDITION_FAILED` on startup | Queue already exists with different arguments/type | Compare topology against broker; migrate properly instead of mutating beans/deleting queues |
| DMLCs block en masse | RabbitMQ client thread pool too small or blocking handlers | Size executor appropriately or consider SMLC |
| SMLC starts listeners slowly | TaskExecutor lacks threads or startup awaits queue/broker | Check executor, startup recovery, and queue availability |
| Container stops yet messages redeliver | `forceStop` shutdown or connection closed with unacked messages | Design idempotency and graceful shutdown |
| JSON reaches handler as wrong type | Missing converter/type mapper, wrong contentType/schema | Configure converter and validation; handle pre-handler errors |

## 15. Targeted Practice Exercises and Criteria

**Setup:** Local/test RabbitMQ, Spring Boot app using `spring-rabbit`, a test vhost, and permissions to declare topology. In production-like IaC environments, provision exchanges/queues/bindings/DLX upfront instead of enabling arbitrary auto-declare. For the examples above, run profile `local,auto-demo` for AUTO; switch to `local,manual-demo` when testing MANUAL.

### Exercise A — Comparing polling and event-driven consumption

1. Create queue `orders.process.q` via the lab topology.
2. Send 10 messages using `RabbitTemplate`.
3. Temporarily **disable listeners** and pull each message with `RabbitTemplate.receive(...)` in a test.
4. Record empty receive calls and what the application had to coordinate manually.
5. Enable `@RabbitListener` and publish 10 more messages.
6. Observe RabbitMQ **consumer count** and logs as the handler is invoked without app-side polling.

**Criteria:** explain `basic.get` vs. `basic.consume`; SMLC uses an internal queue yet remains broker push.

### Exercise B — Concurrency and prefetch

1. Set SMLC `concurrency=1`, `prefetch=1`, and simulate 200 ms handler work.
2. Publish 100 messages; record total completion time, queue ready, and unacked counts.
3. Increase `concurrency=4` keeping prefetch 1 and repeat.
4. Increase prefetch to 20; observe unacked counts and message distribution.
5. Test SMLC `concurrency="2-6"` under sufficient load; watch consumer count scale.
6. Test DMLC `consumersPerQueue=3` on an equivalent queue, without running both endpoints on the same queue during measurement.

**Criteria:** know why higher prefetch does not raise throughput when the DB is the bottleneck; distinguish SMLC vs. DMLC consumer counts.

### Exercise C — AUTO, MANUAL, and NONE

1. Run the `AUTO` listener; process successfully and observe ACK rate.
2. Make the handler throw an error and observe requeue/retry behavior per configuration.
3. Switch to `manual-demo`; call `basicAck(tag,false)` exactly once on success.
4. Deliberately omit ACK in a **test environment**, watch `unacked` accumulate, and observe redelivery when the consumer/channel closes.
5. Try `basicReject(tag,false)` to observe routing to `orders.failed.q`.
6. Try `NONE` on a dedicated test queue; kill the handler mid-flight to see why reliable redelivery does not occur.

**Criteria:** understand Spring AUTO vs. RabbitMQ autoAck and recognize missed-ACK/double-ACK risks.

### Exercise D — Retry and DLQ

1. Keep the DLX/DLQ topology from Section 3.
2. Configure bounded retries and have a handler fail intentionally for a specific `eventId`.
3. Observe attempt counts per policy, followed by reject without requeue.
4. Verify the message lands in the DLQ with expected metadata and body.
5. Fix the business bug and replay from the DLQ in a bounded manner.
6. Trigger a parse/conversion error to see why the handler method may not even be invoked.
7. Confirm you never enable infinite `basicNack(requeue=true)` for permanent errors.

**Criteria:** never confuse in-memory retries, broker requeue, and dead-lettering; have a poison-message workflow.

### Exercise E — Recovery and graceful shutdown

1. Run a steady consumer and send a backlog with `eventId`s.
2. Briefly stop RabbitMQ in tests; observe container recovery logs and consumer counts.
3. Restart the broker; verify the container resubscribes and drains the backlog.
4. Use `RabbitListenerEndpointRegistry` to stop/start the listener by id.
5. Test shutdown while unacked and prefetched messages exist; evaluate `forceStop` behavior for your version.
6. Verify no duplicate side effects occur after restart thanks to idempotency records.

**Criteria:** clearly understand container lifecycle, recovery, and the limits of "automatic reconnect."

### Exercise F — Observing a simulated production scenario

1. Increase producer rate to 100 messages/s while consumers handle ~70 messages/s.
2. Plot queue ready/unacked/ACK rates over time.
3. Monitor p95 handler latency and downstream errors.
4. Try increasing concurrency; explain when it helps vs. when it merely overloads the DB.
5. Split a heavy event type into a separate queue via binding to isolate SLAs.
6. Write a runbook covering checks for routing, connectivity, ACKs, retry/DLQ, consumer restarts, and DB health.

**Criteria:** diagnose backlog root causes from **measured metrics**, rather than blindly adding threads.

## 16. Pre-Deployment Checklist

- **Topology:** Are exchanges, queues, bindings, and DLX/DLQ created and verified for the right vhost/type/permissions?
- **Container:** SMLC or DMLC? Do concurrency and thread pools fit queue counts, instance counts, and workload?
- **Prefetch:** Does the current value suit message size, processing duration, memory, and ordering requirements?
- **ACK:** AUTO, MANUAL, or NONE? Could any exception branch cause wrong ACKs or missed ACKs?
- **Retry:** Have permanent/transient error classification, attempt limits, backoff, DLQ, and replay been tested?
- **Idempotency:** Does `eventId` have a unique constraint/atomic guard inside the transaction and external idempotency keys where needed?
- **Shutdown:** Are graceful drain, reasonable timeouts, stop/start, and broker-restart recovery tested?
- **Schema:** Are content type, converters, versions, and validation compatible with producers?
- **Observability:** Are consumer counts, queue ready/unacked, redeliveries, DLQs, processing latency, and business completion tracked?
- **Release:** Can you roll back the consumer or adjust topology without losing queued messages?

## 17. Self-Check Questions

1. Why is `@RabbitListener` a push mechanism even though `SimpleMessageListenerContainer` has an internal queue?
2. Trace a message's path from `RabbitTemplate` through exchange/binding/queue to the handler and consumer ACK.
3. How does `RabbitListenerContainerFactory` differ from `MessageListenerContainer` and `RabbitListenerEndpointRegistry`?
4. When choosing SMLC over DMLC, what do `concurrentConsumers` and `maxConcurrentConsumers` give you?
5. If a DMLC listens to 4 queues with `consumersPerQueue=3`, how many total consumers are expected?
6. Why might `prefetch=250` be inappropriate for large messages or very slow consumers?
7. How does Spring `AcknowledgeMode.AUTO` differ from `AcknowledgeMode.NONE`?
8. In MANUAL mode, why can `basicAck(tag,true)` be dangerous when multiple deliveries are outstanding?
9. Why can a DB commit followed by a crash before consumer ACK still cause duplicate processing?
10. Why can a message conversion exception occur before the `@RabbitListener` method?
11. When retries exhaust without a DLX, what can `defaultRequeueRejected=false` cause?
12. How can stopping a container with `forceStop=true` affect prefetch and redelivery?
13. Does a publisher confirm ACK prove the handler succeeded? What must you observe to confirm business completion?
14. If queue backlog grows rapidly while consumer unacked stays low, what should you check first?
15. Why should two services that both need an event have two queues instead of two competing listeners on one queue?

## 18. Summary

**The listener container is the component running event-driven consumers in Spring AMQP.** It registers `basic.consume`, receives deliveries pushed by RabbitMQ, converts payloads, invokes `@RabbitListener` or `MessageListener` callbacks, and coordinates ACK/NACK, concurrency, recovery, and shutdown. `@RabbitListener` is a concise declaration; **an actual container sits behind it owning the infrastructure**.

- **SMLC:** convenient for most applications, supports min/max concurrency scaling and consumer batching features.
- **DMLC:** runs listeners more directly on RabbitMQ client threads with `consumersPerQueue` as the main concurrency setting; fits when you understand threading and dynamic queue changes.
- **Prefetch:** bounds unacked deliveries; size alongside message size, consumer count, and downstream capacity.
- **AUTO/MANUAL/NONE:** govern ACK behavior, not three levels of exactly-once guarantees.
- **Retry/DLQ/idempotency:** handle errors and redeliveries properly in business terms; publisher confirms and consumer ACKs are independent.

A reliable asynchronous service needs more than an `@RabbitListener` method being called. It needs **correct topology, properly configured containers, well-timed ACKs, recovery capability, bounded retries, and end-to-end observability**.

### Official References

- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages.html): polling consumers and asynchronous consumers.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): `MessageListener`, `MessageListenerAdapter`, container lifecycle, and prefetch.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, queue/binding declarations, and endpoints.
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@EnableRabbit`, factories, concurrency, and ACK modes.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC/DMLC, threading, batching, and trade-offs.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): SMLC scaling and DMLC `consumersPerQueue`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, `acknowledgeMode`, `defaultRequeueRejected`, and lifecycle.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry` and `forceStop`.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): worker threads, RabbitMQ client executor, and pool sizing.
- [Spring AMQP — Resilience and Error Recovery](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry interceptors, recoverers, and dead-lettering.
- [Spring Boot — AMQP Messaging](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): Boot auto-configuration for `@RabbitListener` and container factories.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK semantics, prefetch, and confirmation layers.
