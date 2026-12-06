# SimpleMessageListenerContainer and DirectMessageListenerContainer in Spring AMQP

## 1. Context and Lesson Objectives

In the **Messaging with Spring AMQP** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, Spring Boot applications communicate with RabbitMQ through exchanges, queues, bindings, and routing. To receive messages asynchronously, developers usually write `@RabbitListener`. Behind that annotation sits a **message listener container** responsible for creating consumers, managing channels, allocating threads, acknowledging messages, handling errors, recovering consumers, and shutting down the application.

Spring AMQP provides two common containers when working with **AMQP 0-9-1**:

- **`SimpleMessageListenerContainer` (SMLC)**: the listener is invoked on threads coordinated by the container, decoupled from the RabbitMQ Java Client's delivery dispatch threads.
- **`DirectMessageListenerContainer` (DMLC)**: the listener is invoked directly on the callback execution thread of the RabbitMQ Java Client.

Both containers serve the same message-receiving purpose, yet **how they organize consumers and concurrency differs**. Choosing the wrong one or misconfiguring it can stall throughput, starve thread pools, trigger excessive redeliveries, or disrupt multiple queues during topology changes.

After this lesson, you can:

1. Describe the flow of a message through SMLC and DMLC.
2. Distinguish `concurrentConsumers`/`maxConcurrentConsumers` from `consumersPerQueue`.
3. Configure both listener containers using Spring Boot and `@RabbitListener`.
4. Choose a container based on batching, concurrency scaling behavior, dynamic queue additions/removals, and thread budgets.
5. Configure `prefetchCount`, `AcknowledgeMode`, retries, dead-lettering, and safe container shutdown.
6. Observe consumer count, unacknowledged messages, latency, and thread usage to locate real bottlenecks.

> **Scope:** The APIs in this lesson belong to `spring-rabbit` over the AMQP 0-9-1 protocol, typically on port 5672. **`StreamListenerContainer`** using the RabbitMQ Stream protocol is a different container type with its own offset and consumer model; do not equate DMLC with a native stream listener.

## 2. What Does a Listener Container Do?

Suppose a publisher sends an `OrderCreated` event to queue `orders.work`. A simple listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @RabbitListener(queues = "orders.work")
    public void receive(String payload) {
        // Validate, apply business logic, and write to DB.
        System.out.println("Received " + payload);
    }
}
```

The application does not call `Channel.basicConsume(...)` directly because Spring AMQP creates consumers through the container. The container handles:

- Acquiring connections/channels from Spring's `ConnectionFactory`.
- Registering consumers for the specified queues.
- Receiving messages from the RabbitMQ Java Client, converting payloads, and invoking the `@RabbitListener` method.
- Based on `AcknowledgeMode`, acking after success or nacking/rejecting on listener errors.
- Coordinating concurrency, prefetch, retry/recovery, and `start()/stop()` lifecycle.

**Containers do not replace business responsibility.** If the database commits and the process crashes before the ack, the message can be redelivered; both SMLC and DMLC still require **idempotency by event ID**, publisher confirms, retries, and DLQs suited to the criticality of your data.

### 2.1. Component Relationships

```text
Producer / RabbitTemplate
         |
  Exchange -> Binding -> Queue
                          |
              RabbitMQ Java Client
                          |
          +---------------+----------------+
          |                                |
       SMLC                             DMLC
   Internal queue                  Direct callback
          |                                |
  Container consumer thread       RabbitMQ Client thread
          |                                |
   @RabbitListener                     @RabbitListener
          |                                |
       DB / API                          DB / API
```

`@RabbitListener` uses the same programming syntax for both types; the differences lie in threading, how consumers are opened, and container management attributes.

## 3. SimpleMessageListenerContainer (SMLC)

### 3.1. How It Works

SMLC uses an **internal queue** to hand off messages from the RabbitMQ Java Client to threads managed by the Spring container:

```text
RabbitMQ -> TCP Connection -> Channel -> RabbitMQ Client dispatcher
                                         |
                                   internal enqueue
                                         |
                            SMLC consumer thread
                                         |
                                   @RabbitListener
                                         |
                              DB / HTTP / business logic
```

Each SMLC consumer has its own processing thread from the container's `TaskExecutor`. If an SMLC registers **multiple queues**, each container consumer can receive messages from **all of those queues** over the same channel. This differs from DMLC, which creates separate consumers per queue.

Useful characteristics:

- Well-suited for listeners performing long-running business logic because dedicated container threads execute the callbacks.
- Supports **consumer batching** (`consumerBatchEnabled`) and the `batchSize` property.
- Supports **automatic consumer scaling** between `concurrentConsumers` and `maxConcurrentConsumers` based on active/idle intervals.
- Is the default container type configured by Spring Boot for `@RabbitListener` when no other type is specified.

### 3.2. SMLC Concurrency

```java
factory.setConcurrentConsumers(2);
factory.setMaxConcurrentConsumers(6);
```

Meaning:

- Starts with **2 consumers** for the listener container.
- Given enough active cycles and enough elapsed time since the previous scale-up, SMLC can gradually scale up to a **maximum of 6 consumers**.
- When consumers remain idle long enough, it can scale back down to a **minimum of 2 consumers**.
- This concurrency applies **to the entire container**, not "2 consumers per queue."

Spring AMQP uses throttling properties to control scale-up/scale-down:

| SMLC Property | Effect | When to Tune |
| --- | --- | --- |
| `concurrentConsumers` | Minimum/initial consumer count | Baseline steady-state processing demand |
| `maxConcurrentConsumers` | Maximum consumer count under load | Capping DB/downstream resource consumption |
| `consecutiveActiveTrigger` | Consecutive active cycles before considering adding a consumer | Avoid scaling up too aggressively |
| `startConsumerMinInterval` | Minimum interval between adding consumers | Curb overly rapid ramp-up |
| `consecutiveIdleTrigger` | Consecutive idle cycles before considering removing a consumer | Avoid scaling down during brief lulls |
| `stopConsumerMinInterval` | Minimum interval between removing consumers | Stabilize consumer count |
| `receiveTimeout` | Wait time for each internal receive attempt | Affects idle detection and batching |
| `taskExecutor` | Thread pool where SMLC runs listeners | Must have enough threads for expected consumer count |

**SMLC does not immediately spawn consumers every time queue depth spikes.** Scaling relies on consecutive active/idle checks and configured time intervals. Setting `maxConcurrentConsumers` to 100 does not mean the container will instantly run 100 consumers.

### 3.3. Multi-Queue Example

A listener container registers:

```java
@RabbitListener(
    queues = {"orders.work", "orders.retry.ready"},
    containerFactory = "simpleListenerFactory"
)
public void consume(String event) {
    // One listener processing messages from two queues.
}
```

With `concurrentConsumers=3`, SMLC creates **3 container consumers**, each capable of receiving from both queues. Total consumer registrations visible on the broker across queues can exceed 3 because each SMLC consumer subscribes to both queues, yet there are **only 3 dedicated container worker threads**. When adding or removing a queue at runtime, SMLC must **recreate the container's consumers**, which can briefly interrupt consumption on the active queues.

A key distinction is separating **worker thread count** from **AMQP consumer registrations on the broker**: when a single container listens to multiple queues, those two numbers need not match.

## 4. DirectMessageListenerContainer (DMLC)

### 4.1. How It Works

DMLC eliminates the SMLC handoff through an internal queue:

```text
RabbitMQ -> TCP Connection -> Channel
                             |
                   RabbitMQ Client dispatcher thread
                             |
                        @RabbitListener
                             |
                        DB / HTTP / business logic
```

In DMLC, the listener executes directly on the thread used by the RabbitMQ Java Client to invoke callbacks. DMLC thus avoids one handoff between the dispatcher thread and an SMLC worker thread. **Do not** assume DMLC is always faster: actual performance depends on listener logic, queue count, prefetch, client thread pool sizing, DB, and broker.

Practical differences:

- Concurrency is controlled by **`consumersPerQueue`**; there is no `maxConcurrentConsumers` auto-scaling like SMLC.
- Each consumer for a queue uses its **own channel**.
- Runtime changes to the queue list are generally less disruptive: consumers for an added or removed queue are adjusted without tearing down consumers on unrelated queues.
- DMLC supports `messagesPerAck` and `ackTimeout` to group acknowledgements in eligible modes; it **lacks** SMLC's `batchSize`/`consumerBatchEnabled`.
- You must ensure the RabbitMQ Java Client dispatcher thread pool can sustain concurrent running callbacks.

### 4.2. DMLC Concurrency

```java
factory.setConsumersPerQueue(2);
```

For a listener container subscribed to 3 queues, DMLC requests **2 consumers per queue**, totaling **6 consumer registrations**, each essentially with its own channel. Having 2 consumers per queue still follows RabbitMQ's competing-consumer distribution across the **same queue**; a single message is not copied to both consumers.

`consumersPerQueue` can be **changed programmatically while the container is running**, adjusting the consumer count; however, DMLC **has no built-in active/idle autoscaling** like SMLC.

### 4.3. Where Does DMLC's Thread Pool Live?

In SMLC, the container's `taskExecutor` actually executes the listener. In DMLC, callbacks are invoked by the **RabbitMQ Java Client's executor**, configured via the connection factory. Setting a `taskExecutor` on DMLC is mainly for container monitoring/management tasks and **does not make it the listener execution pool**.

Operational consequences:

- If a DMLC listener blocks for long periods in DB/API calls, client dispatcher threads are tied up.
- If multiple DMLCs share a connection factory, concurrent callbacks can exceed the available client threads.
- Increasing `consumersPerQueue` without expanding executor/DB capacity can **worsen** latency.
- When needing a custom thread pool, consult Spring AMQP's **Threading and Asynchronous Consumers** documentation and configure the executor on `CachingConnectionFactory`/RabbitMQ Java Client for your version.

**DMLC does not mean running synchronously on an HTTP request thread or main thread.** It still receives messages asynchronously; "Direct" simply means callbacks execute directly on the RabbitMQ client's delivery thread.

## 5. Comparing SMLC and DMLC Across Technical Criteria

| Criterion | SMLC | DMLC |
| --- | --- | --- |
| Message path | Java Client → internal queue → container consumer thread | Java Client → callback thread → listener |
| Thread running listener | Container `TaskExecutor` thread | RabbitMQ Java Client executor thread |
| Primary concurrency config | `concurrentConsumers` and `maxConcurrentConsumers` | `consumersPerQueue` |
| Auto-scales consumers by activity | **Yes**, within min/max bounds | **No**; adjust count via config/API |
| One container listening to 2 queues | Each container worker consumes from both | Separate consumers per queue |
| Adding/removing queues at runtime | Typically recycles all container consumers | Only affects consumers of the changed queue |
| Consumer-side batching | Supports `consumerBatchEnabled`/`batchSize` | Does not support SMLC consumer-side batching |
| Grouped acks | `batchSize` in applicable modes | `messagesPerAck` + `ackTimeout` |
| Transactions combined with grouped acks | Supports batched transactions via `batchSize` | `messagesPerAck` cannot be used with transacted channels |
| Ordering across multiple consumers | No global ordering guarantee | No global ordering guarantee |
| Manual ack | Supported | Supported |
| Consumer management & Spring lifecycle | Yes | Yes |
| Ideal use cases | Variable load, needing autoscale/batching, decoupled worker threads | Many dynamic queues, minimizing handoffs, explicit per-queue consumer control |
| Spring Boot default | Usually auto-configured by default | Chosen via property or dedicated factory |

Do not pick DMLC simply for the word "Direct," nor SMLC simply for the word "Simple." Both containers work with classic queues and quorum queues over AMQP 0-9-1; choosing a container is orthogonal to choosing the **queue type**.

## 6. Implementing with Spring Boot: Configuration-Ready Examples

### 6.1. Minimal Dependencies and Topology

Use `spring-boot-starter-amqp` with Java 17+ (or a Java version compatible with your Spring Boot release). Spring Boot manages the Spring AMQP version via dependency management.

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

`application.yml` in a dev environment:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # Supply username/password via secrets or environment variables.
```

Create two sample queues below. The goal of this lesson is containers, not complex queue types:

```java
package example.messaging;

import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class WorkQueues {

    @Bean
    public Queue ordersQueue() {
        return QueueBuilder.durable("orders.work").build();
    }

    @Bean
    public Queue alertsQueue() {
        return QueueBuilder.durable("alerts.work").build();
    }
}
```

Spring Boot can create a `RabbitAdmin` and declare these `Queue` beans when the AMQP connection opens, depending on admin settings. In environments with dedicated IaC/provisioning, align on topology ownership to avoid conflicting with existing queues. If the vhost has a non-classic default queue type, `durable(...).build()` does not force classic.

### 6.2. Declaring Two Separate Container Factories

Both factories share the same **Spring `ConnectionFactory`**, but define independent concurrency settings.

```java
package example.messaging;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitListenerFactories {

    @Bean("simpleListenerFactory")
    public SimpleRabbitListenerContainerFactory simpleListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Example: when listener throws an exception, do not requeue infinitely.
        // To retain failed messages, configure a DLX/DLQ first.
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("directListenerFactory")
    public DirectRabbitListenerContainerFactory directListenerFactory(
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConsumersPerQueue(2);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

This illustrates constructing factories directly. In a real Spring Boot app, if you want to retain **all Boot-applied defaults for the default factory**—such as message converters, observation, or retry interceptors—consider using `SimpleRabbitListenerContainerFactoryConfigurer` and `DirectRabbitListenerContainerFactoryConfigurer` to initialize additional factories and override only the desired properties.

Note that `setDefaultRequeueRejected(false)` applies when the container handles exceptions and decides reject/nack under the matching policy. **Without a DLX/DLQ**, messages rejected without requeue may be lost. To retry before dead-lettering, configure retry advice/recovery or bounded retry topology rather than toggling a single flag.

### 6.3. Using Both Factories in Listeners

```java
package example.messaging;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class WorkListeners {

    @RabbitListener(
        id = "order-processing",
        queues = "orders.work",
        containerFactory = "simpleListenerFactory"
    )
    public void handleOrder(String payload) {
        validateAndApply(payload); // completes before returning
    }

    @RabbitListener(
        id = "alert-processing",
        queues = "alerts.work",
        containerFactory = "directListenerFactory"
    )
    public void handleAlert(String payload) {
        sendAlert(payload); // business handling with timeout
    }

    private void validateAndApply(String payload) {
        System.out.printf("Order [%s] thread=%s%n",
                payload, Thread.currentThread().getName());
    }

    private void sendAlert(String payload) {
        System.out.printf("Alert [%s] thread=%s%n",
                payload, Thread.currentThread().getName());
    }
}
```

In both methods, Spring invokes the listener via asynchronous callback when messages arrive. Thread differences show up in `Thread.currentThread().getName()`, though exact thread names are not an API contract; examine them alongside bean/container IDs and queue names.

The `containerFactory` parameter must match the declared **bean name** exactly. If an app defines custom factories without a default `rabbitListenerContainerFactory` bean, listeners omitting `containerFactory` may fail to resolve a factory. In the example, each listener specifies its factory explicitly to avoid ambiguity.

### 6.4. Quick Configuration via Spring Boot Properties

If you only want to **change the default container type** for all listeners using the auto-configured factory:

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 20
        acknowledge-mode: auto
```

Or to use SMLC:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 6
        prefetch: 20
        acknowledge-mode: auto
```

`spring.rabbitmq.listener.type` selects **Boot's default factory type** if the application relies on Boot to auto-configure that factory. It **does not automatically replace** custom `simpleListenerFactory`/`directListenerFactory` beans explicitly named on `@RabbitListener`.

## 7. Overriding Concurrency Directly on `@RabbitListener`

Spring AMQP supports the `concurrency` attribute on the annotation. Its meaning depends on the container:

```java
// SMLC: from 2 up to 5 consumers max (auto-scales within range).
@RabbitListener(
    queues = "orders.work",
    containerFactory = "simpleListenerFactory",
    concurrency = "2-5"
)
public void processOrder(String payload) {
    // ...
}

// DMLC: 3 consumers PER QUEUE, not min-max.
@RabbitListener(
    queues = "alerts.work",
    containerFactory = "directListenerFactory",
    concurrency = "3"
)
public void processAlert(String payload) {
    // ...
}
```

The methods above are **illustrative variants**; do not register them alongside the Section 6 listeners on the same queues unless competing consumers are intentional. The annotation value **overrides** the corresponding concurrency setting on that listener's factory.

The `"2-5"` syntax is valid for **SMLC**, but **invalid for DMLC**: DMLC requires a single integer representing `consumersPerQueue`.

### 7.1. Multi-Queue Math: Counting Consumers Correctly

Suppose a container listens to `orders.work` and `alerts.work`:

| Configuration | Logical Workers / Consumers | Broker Consumer Registrations | Consequence |
| --- | --- | --- | --- |
| SMLC `concurrentConsumers=3` | 3 SMLC consumer threads; each receives from both queues | Typically **3 registrations/queue**, 6 total | One SMLC worker can process messages from both queues |
| DMLC `consumersPerQueue=3` | 3 dedicated consumers per queue | **3 registrations/queue**, 6 total | Queues have separate consumer management |

Both configurations can show 6 consumer registrations on the broker while **differing in how threads and channels are used**. When inspecting the Management UI, do not just count total consumers and assume identical architectures.

## 8. Prefetch, Acknowledgements, Errors, and Retries

### 8.1. Prefetch Sets a Cap on In-Flight Work

`setPrefetchCount(20)` generally makes the broker allow up to roughly **20 unacknowledged deliveries per consumer** (depending on QoS). Estimating in-flight capacity:

```text
2 consumers x prefetch 20 = up to ~40 unacknowledged
6 consumers x prefetch 20 = up to ~120 unacknowledged
```

This is an application-level approximation for one queue, one listener, with no global QoS or other constraints. In an SMLC listening to multiple queues, each consumer uses its own channel and QoS limits relate to how the broker applies QoS across that consumer's registrations; verify empirically if you need an exact sum.

**Increasing prefetch** can boost throughput for fast handlers, at the cost of higher memory use and more unacked messages held locally. For large payloads, slow processing, or strict ordering needs, try `prefetch=1` or a small value alongside tuned consumer counts.

### 8.2. Three Spring AMQP Acknowledgement Modes

| `AcknowledgeMode` | Who Acknowledges? | When to Use | What to Avoid |
| --- | --- | --- | --- |
| `AUTO` (default) | Container acks after listener succeeds; failures follow error/requeue policy | Most synchronous `@RabbitListener` methods | Confusing it with RabbitMQ `autoAck=true` |
| `MANUAL` | Application calls `Channel.basicAck` / `basicNack` / `basicReject` | When deciding after a transaction or custom handling | Acking wrong channel, double acking, forgetting to ack |
| `NONE` | No consumer acks sent; corresponds to RabbitMQ auto-ack | Only when crash-induced processing loss is acceptable | Using for critical payment/inventory work |

With `AUTO`, Spring **does not** magically turn a DB + RabbitMQ operation into an exactly-once transaction. If the DB commits and the network drops before the ack, the message can redeliver. Use `eventId` keys, idempotent transactions, or the inbox pattern to prevent duplicate processing.

### 8.3. Manual Ack Example with DMLC

This is an **independent** variant using a manual-ack factory; avoid running two listeners on the same queue during lab exercises. Create a dedicated factory:

```java
@Bean("directManualFactory")
DirectRabbitListenerContainerFactory directManualFactory(
        ConnectionFactory connectionFactory) {
    DirectRabbitListenerContainerFactory f =
            new DirectRabbitListenerContainerFactory();
    f.setConnectionFactory(connectionFactory);
    f.setConsumersPerQueue(1);
    f.setPrefetchCount(10);
    f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    return f;
}
```

Listener:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentManualListener {

    @RabbitListener(
        queues = "payments.work",
        containerFactory = "directManualFactory"
    )
    public void consume(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();

        try {
            processPaymentIdempotently(message.getBody());
        } catch (InvalidPaymentException permanent) {
            // Requires DLX + DLQ to preserve failed messages instead of dropping them.
            channel.basicReject(tag, false);
            return;
        } catch (RuntimeException transientFailure) {
            // Demo: immediate requeue; production requires bounded retry/backoff.
            channel.basicNack(tag, false, true);
            return;
        }

        // Use the exact channel that received the delivery; ack each tag once.
        channel.basicAck(tag, false);
    }

    private void processPaymentIdempotently(byte[] body) {
        // Simulate synchronous handling, waiting for DB commit before returning.
    }

    private static final class InvalidPaymentException
            extends RuntimeException { }
}
```

**Important:** If `basicAck` fails due to a connection drop, **do not** blindly send `basicNack` for the same tag inside a broad catch block. Each delivery must end according to its own channel lifecycle; rely on redelivery and idempotency when uncertain whether the ack reached the broker.

This sample demonstrates manual ack principles and omits full production retry, DLX, DB transaction, and security components.

### 8.4. Errors Inside a Listener

When a listener throws an exception in `AUTO` mode, the container invokes its error handler and decides reject/requeue per policy. Key settings include:

- `defaultRequeueRejected=true` (the default) can cause infinite loops if a message persistently fails.
- `defaultRequeueRejected=false` can route messages to a DLQ via DLX if topology is configured, or drop them if no dead-letter path exists.
- `AmqpRejectAndDontRequeueException` explicitly prevents requeuing in appropriate error paths.
- Retry interceptors retry with limits/backoff before rejecting/dead-lettering; align them with broker-level retry/delivery limits, especially with quorum queues.
- Payload conversion failures may be deemed fatal by `ConditionalRejectingErrorHandler`; check logs and current policies.

**Neither SMLC nor DMLC enforces "3 retries then DLQ" solely by container type.** That comes from separate retry configuration, topology, and consumer error handling.

## 9. Batching and Key Limitations

### 9.1. SMLC `batchSize`

In SMLC, `batchSize` adjusts how many messages are received/acknowledged as a group under `AcknowledgeMode.AUTO`, or the transaction scope with transacted channels. Combined with `consumerBatchEnabled=true`, it also enables **consumer-side batching**: collecting individually published messages into a batch for listener execution.

Conceptual example:

```java
factory.setBatchSize(20);
factory.setConsumerBatchEnabled(true);
```

To receive batches in a listener, configure a compatible listener adapter/signature (e.g., `List<Message>`), debatching, transactions, and whole-batch error handling. When one message in a batch fails, understand how the container rejects and the risk of redelivering the entire batch. **Do not** copy this configuration to DMLC.

### 9.2. DMLC `messagesPerAck` and `ackTimeout`

DMLC can group multiple acks to reduce acknowledgement traffic:

```java
// Only for eligible AUTO ack configs, NOT MANUAL.
factory.setMessagesPerAck(20);
factory.setAckTimeout(1_000L);
```

`messagesPerAck = 20` means the container aims to send an ack after a group of messages; `ackTimeout` is an approximate time threshold to flush pending acks, checked during activity/monitoring ticks. On errors, pending acks may be flushed before rejecting the failing message.

Consequences:

- Can **increase redeliveries** after a crash because multiple processed messages have not yet been acked.
- `messagesPerAck` **cannot be used with transacted channels**.
- SMLC `batchSize` and DMLC `messagesPerAck` **do not automatically mean** the API passes a `List<Message>` to the listener.
- If `prefetchCount` is smaller than the target group size, the container may adjust prefetch accordingly.
- When using manual ack, do not enable grouped auto-ack without checking exact semantics in your Spring AMQP version.

Choose batching levels by testing throughput, redelivery on failure, batch latency, and payload sizes—not solely by counting reduced ack frames.

## 10. Dynamic Queue Management, Recovery, and Lifecycle

### 10.1. Adding or Removing Queues at Runtime

Both containers allow modifying the queue list at runtime. Differences:

- **SMLC:** when adding/removing queues, container consumers are generally canceled and recreated after prefetched deliveries finish, because each consumer listens to the shared queue set.
- **DMLC:** adds or cancels consumers only for the modified queue, minimally impacting consumers on other queues.

When a system frequently subscribes/unsubscribes tenant-specific or job-specific queues, DMLC's behavior reduces disruption. However, **more queues mean more channels/consumers**, so account for broker and executor resource limits.

Note: runtime add/remove queue is not a queue-type migration, does not create new bindings, and does not update `QueueBuilder`; topology must still be managed independently.

### 10.2. Connection Loss and Consumer Recovery

Containers manage consumer lifecycle, including attempting reconnection on recoverable errors. SMLC and DMLC have different recovery settings: SMLC offers `recoveryInterval`/`recoveryBackOff`; DMLC offers `monitorInterval`, and both support consumer monitoring.

Do not write manual loops calling `basicConsume` inside `@RabbitListener` when the container already manages consumers. Nor should you assume all errors are recoverable: authentication failures, missing queues, mismatched queue declarations, or permission errors require fixing the root cause.

### 10.3. Stopping the Application in Order

When the Spring context stops, listener containers participate via Spring lifecycle hooks. The application still must:

1. Stop accepting new inbound requests and stop scheduling new work.
2. Instruct listener containers to stop receiving messages; wait for running handlers up to configured timeouts.
3. Finish transactions, valid acks/nacks, and publisher confirms for dependent publishing flows.
4. Close related business resources according to the Spring lifecycle.

`shutdownTimeout` is how long SMLC waits for in-flight work during stop; DMLC has its own lifecycle settings. Do not treat `shutdownTimeout` as a cure for an infinitely hanging DB operation. Configure DB/API timeouts and ensure your container runtime's graceful termination window is long enough; on forced kills, unacked deliveries can still redeliver.

## 11. Choosing a Container for Real-World Scenarios

### 11.1. Scenario A: Order Processing with Variable Load

**Requirement:** 100 msg/s during daytime, 1,000 msg/s at peak, 20–80 ms processing time per message, database has a connection limit.

Starting choice: **SMLC** with `concurrentConsumers=2`, `maxConcurrentConsumers=8`, and `prefetchCount=20`. Monitor active ratios, thread counts, and DB query times before raising the max.

Rationale: SMLC autoscaling adapts consumer counts within the configured bounds. However, if the DB is already saturated, adding consumers simply turns queue backlog into DB connection contention.

### 11.2. Scenario B: Dozens of Dynamically Changing Tenant Queues

**Requirement:** Tenant queues are added/removed as configuration changes; remaining queues must experience minimal disruption during subscription changes.

Starting choice: **DMLC** with `consumersPerQueue=1` or 2; check total consumers/channels and the RabbitMQ Client executor. Add controlled management around tenant queue list changes.

Rationale: DMLC manages consumers per queue, avoiding recycling unrelated consumers when the queue list changes. The trade-off is consumer/channel count scaling with queue count.

### 11.3. Scenario C: Collecting Messages for Batch Processing

**Requirement:** Group discrete events into batches for bulk transactions or aggregated transformations.

Starting choice: **SMLC** with `consumerBatchEnabled` and `batchSize`, after verifying batch listener signatures, partial-batch timeouts, and batch error handling. DMLC lacks equivalent consumer-side batching.

### 11.4. Scenario D: Low Latency, Short Callbacks, Stable Queues

**Requirement:** Each message performs a fast cache/metric update with fixed consumer count, aiming to minimize thread handoffs.

Candidate choice: **DMLC**. Measure actual end-to-end latency and worker saturation against SMLC; avoid assuming DMLC wins under every workload.

### 11.5. When Per-Entity Ordering Is Required

For either SMLC or DMLC, putting 5 competing consumers on a queue **does not guarantee callbacks complete in publish order**. If events for the same account/order need strict ordering, consider:

- One consumer with low prefetch, accepting bounded throughput; or
- Partitioning messages by entity key and processing sequentially per partition/shard; or
- Using entity versions, idempotency, and optimistic locking to protect the DB.

`Single Active Consumer` is a RabbitMQ queue/consumer-group feature; it is completely different from **SMLC** ("Simple Message Listener Container"). Do not confuse the two acronyms.

## 12. Direct Comparison Test Plan

Set up two queues and send 1,000 messages with `eventId` to each. Run an SMLC listener and a DMLC listener separately to avoid cross-contamination. Have each listener log:

```text
timestamp | containerId | queue | threadName | eventId | processingMs | redelivered
```

Run the verification suite:

| Test | Variable | What to Compare |
| --- | --- | --- |
| T1 — 1 consumer | SMLC min=max=1, DMLC consumersPerQueue=1 | Both process messages; thread names and latency differ |
| T2 — Load ramp | SMLC min=2/max=6, DMLC consumersPerQueue=2 | SMLC can scale up; DMLC stays at configured consumer count |
| T3 — Two queues | Each container subscribes to two queues | Actual registrations, channels, and threads |
| T4 — Runtime add queue | Add a third queue while running | SMLC recycles multiple consumers; DMLC mainly updates the new queue's consumers |
| T5 — Slow DB | Introduce controlled listener sleep/DB delay | Queue Ready/Unacked, latency, thread pool saturation |
| T6 — Prefetch | Compare prefetch 1, 20, 100 | Throughput, memory, unacked count, fairness |
| T7 — Listener throw | Simulate processing errors | Ack/requeue/DLQ per error policy, no infinite loop |
| T8 — Kill after DB commit | Terminate process before ack | Duplicates prevented via `eventId` |
| T9 — Batch | Enable SMLC consumer-side batching | Batch counts, partial batches, errors, redeliveries |
| T10 — Shutdown | SIGTERM with in-flight messages | Container stop, drain duration, redelivery count |

**Never run two test listeners on the same queue and benchmark them as independent systems**: they act as competing consumers sharing messages and skew measurements. Use separate queues or run sequentially with reproducible inputs.

### 12.1. Metrics Worth Monitoring

- RabbitMQ `messages_ready`, `messages_unacknowledged`, consumer count, delivery rate, and ack rate per queue.
- Listener execution thread count, pool usage, and callback duration; for DMLC, monitor the RabbitMQ Client executor specifically.
- DB/API execution duration, exception rate, retries, redeliveries, and DLQ depth.
- Actual consumer counts (min/max), SMLC scale-up/scale-down timing, and total channels per connection.
- Total events processed successfully by `eventId` and duplicate events detected.
- Consumer start/stop/recovery events and consumption pauses when queues are added/removed.

### 12.2. Common Configuration Pitfalls

| Symptom | Potential Cause to Check | Fix |
| --- | --- | --- |
| `concurrency="2-6"` fails on DMLC | DMLC only accepts an integer for consumersPerQueue | Use `"2"` or `"3"` for DMLC |
| Setting `maxConcurrentConsumers` doesn't scale DMLC | Property applies only to SMLC | Switch to SMLC or use external metric-driven autoscaling |
| Adding a queue restarts other queues' consumers | SMLC recycles consumers when queue list changes | Use DMLC if workload requires dynamic queue changes |
| Increasing `consumersPerQueue` doesn't lift throughput | Client dispatcher pool or DB is saturated | Measure threads/DB, tune executor and prefetch |
| `AUTO` mistaken for Rabbit autoAck | Spring AUTO acks after listener completes | Distinguish from `NONE` |
| Manual ack leaves messages unacked | Wrong tag, wrong channel, missing ack/nack branch | Log delivery tag/channel and cover all error paths |
| Business error loops forever | Default requeue or unbounded retry | Bounded retry with backoff/max attempts, DLQ |
| Enabling `messagesPerAck` with transactions | DMLC does not support this combination | Use another design or SMLC `batchSize` |
| Container receives nothing though app runs | Queue missing, missing permission/binding, consumer startup error | Check container logs + Management UI |
| Many messages reprocessed after crash | Batched acks, high prefetch, or DB commit before ack | Reduce batch/adjust prefetch, enforce idempotency |
| Two messages for same order processed out of order | Multiple consumers / async processing | Reduce concurrency or partition by key/version |
| App shutdown hangs | DB/API handler lacks timeout or drain budget is too short | Configure timeouts and graceful shutdown |

## 13. Self-Check Questions

1. **Where do SMLC and DMLC fundamentally differ?** — SMLC hands messages off via an internal queue to container threads; DMLC invokes listeners on RabbitMQ Java Client threads.
2. **Can DMLC use `maxConcurrentConsumers` to auto-scale?** — No. Use `consumersPerQueue` and adjust consumer counts when needed.
3. **Does SMLC with `concurrentConsumers=2`, `maxConcurrentConsumers=6` always run 6 consumers?** — No. It starts at 2 and scales up/down within the range based on activity and intervals.
4. **How many consumer registrations does a DMLC listening to 4 queues with `consumersPerQueue=3` create?** — 12 once all queues/consumers are registered.
5. **In Spring AMQP, does `AcknowledgeMode.AUTO` mean broker autoAck?** — No. The container generally acks after the listener finishes; `NONE` corresponds to RabbitMQ autoAck.
6. **Which container supports `consumerBatchEnabled`?** — SMLC.
7. **Does DMLC have an ack-reduction mechanism?** — Yes, `messagesPerAck` and `ackTimeout` under applicable conditions, though grouped acks do not support transactions.
8. **When removing a queue at runtime, which container disrupts remaining queues less?** — Typically DMLC.
9. **Does increasing prefetch from 20 to 200 guarantee higher throughput?** — No. It can also raise unacked counts, memory usage, and redelivery risk.
10. **Which thread executes a DMLC listener?** — The dispatcher thread used by the RabbitMQ Java Client; DMLC's `taskExecutor` does not execute listener callbacks.
11. **Why do both require idempotency?** — The DB can commit before the ack reaches the broker, causing redelivery after connection errors.
12. **How do you enforce strict per-account ordering with multiple consumers?** — Partition by key or restrict concurrency/enforce version checks, rather than merely swapping container types.

## 14. Takeaway

- **SMLC**: dedicated container consumer threads, internal handoff, `concurrentConsumers`/`maxConcurrentConsumers`, autoscaling, and consumer-side batching.
- **DMLC**: directly on RabbitMQ Client callback threads, `consumersPerQueue`, queue changes minimally affect other queues, no built-in active/idle autoscaling.
- **`@RabbitListener` keeps a common syntax**; select the type via `containerFactory`, `spring.rabbitmq.listener.type`, or direct container configuration.
- **Ack, prefetch, retry, and idempotency apply to both**; they are not exclusive to one container.
- **Count consumers per queue, count threads per container model**, and always verify via metrics rather than guessing from config.
- Base your choice on load patterns, queue count, batching needs, latency goals, executor capacity, transactions, and operability.

## References

- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC/DMLC architecture and trade-offs.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): tuning concurrency for both containers.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): container threads, RabbitMQ Client executor, and sizing notes.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): attributes, acknowledge modes, QoS, batching, recovery, and lifecycle.
- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): `@RabbitListener`, `concurrency`, and container factories.
- [Spring AMQP — Listener Container Queues](https://docs.spring.io/spring-amqp/reference/amqp/listener-queues.html): adding/removing queues on a running container.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): `spring.rabbitmq.listener.type` and auto-configured factories.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack/reject semantics, redelivery, and publisher confirms.
