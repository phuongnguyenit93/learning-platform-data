# DirectMessageListenerContainer and Execution on RabbitMQ Client Threads

In a **Spring AMQP** application using RabbitMQ, `@RabbitListener` enables asynchronous message handling without manually calling `basic.consume`, managing channels, or writing a message-polling loop. Behind this annotation lies a **listener container**: the component that creates consumers, receives deliveries, passes payloads to Java methods, and manages ACK/NACK, errors, and connection lifecycles.

Spring AMQP provides two common container types: `SimpleMessageListenerContainer` (**SMLC**) and `DirectMessageListenerContainer` (**DMLC**). The most important distinction of DMLC is that it **invokes the listener directly from the RabbitMQ Java client's dispatch thread**, instead of handing deliveries over through an internal queue to Spring-managed worker threads like SMLC does.

That difference affects **latency, consumer counts, thread allocation, blocking operations, retries, delivery acknowledgements, and observability**. This lesson belongs to the **Listener container** chapter, focusing on how DMLC works and when to choose it in a Spring AMQP system processing events via exchange–queue–binding with `RabbitTemplate` and `@RabbitListener`.

After this lesson, you will be able to:

- Describe the path of a delivery from the RabbitMQ client to the listener in DMLC.
- Compare DMLC with SMLC and select between them based on workload, processing characteristics, and thread resources.
- Configure `DirectRabbitListenerContainerFactory`, `consumersPerQueue`, `prefetch`, and ACK modes.
- Understand why long-blocking work should not run on the RabbitMQ client's receiving thread.
- Design error handling, retry/dead-lettering, start/stop lifecycle, and observability without confusing consumer ACK with publisher confirm.

## 1. Where Does the Listener Container Sit in AMQP Architecture?

A publisher sends a message to an **exchange** using `RabbitTemplate`. RabbitMQ matches the routing key against bindings, routes it to a queue, and delivers the message to a consumer registered on that queue.

```mermaid
flowchart LR
    PUB["Publisher<br/>RabbitTemplate"] -->|"exchange + routing key"| EX["Topic exchange<br/>orders.events"]
    EX -->|"binding: order.created"| Q["Queue<br/>orders.notifications"]
    Q --> CLIENT["RabbitMQ Java client<br/>connection / channel"]
    CLIENT --> CONTAINER["Spring listener container<br/>DMLC or SMLC"]
    CONTAINER --> METHOD["@RabbitListener<br/>business handler"]
```

The container bridges **AMQP-level deliveries** and **Java handler methods**. It is responsible for orchestrating:

- Registering consumers on queues and managing connection/channel state.
- Processing deliveries and converting messages via `MessageConverter`/listener adapters when needed.
- Issuing ACK/NACK according to `AcknowledgeMode`, or letting the application ACK itself when configured as MANUAL.
- Coordinating with error handlers, advice/retries, start/stop events, and connection-recovery policies.
- Throttling load via prefetch and consumer concurrency.

**Note:** The container can invoke the listener after the message has been delivered by the broker while it is **still unacknowledged**. At that time, the message sits in `messages_unacknowledged` on the queue. If processing fails or the channel closes before ACK, the message may be redelivered according to RabbitMQ semantics.

## 2. How Does DMLC Differ from SMLC in Execution Threading?

### 2.1. SimpleMessageListenerContainer: Has an Internal Handoff Layer

In SMLC, the RabbitMQ Java client receives a message and passes it through an internal queue to Spring-managed consumer threads; a thread from the container's `TaskExecutor` executes the listener.

```mermaid
flowchart LR
    MQ["RabbitMQ broker"] --> CLIENT["RabbitMQ client<br/>delivery thread"]
    CLIENT --> BUFFER["Internal queue<br/>inside SMLC"]
    BUFFER --> WORKER["Spring consumer thread<br/>TaskExecutor"]
    WORKER --> LISTENER["@RabbitListener"]
```

SMLC adds a handoff step between the client and the listener. In return, heavy or long-blocking business operations usually do not run directly on the RabbitMQ client's dispatch thread.

### 2.2. DirectMessageListenerContainer: Direct Listener Invocation

DMLC skips this handoff queue: the message is dispatched from a **RabbitMQ client thread**, and the listener method is invoked directly on that dispatch path.

```mermaid
flowchart LR
    MQ["RabbitMQ broker"] --> CLIENT["RabbitMQ client<br/>consumer dispatch thread"]
    CLIENT --> DMLC["DirectMessageListenerContainer<br/>invoke listener directly"]
    DMLC --> LISTENER["@RabbitListener<br/>business handler"]
```

Consequences:

- **Fewer thread handoffs**, which can reduce overhead/latency when processing small messages.
- Listener execution duration directly affects **how busy the RabbitMQ client dispatch thread is**.
- The number of threads provided by the RabbitMQ client must be sufficient for total active consumers across containers sharing those resources.
- Configuring a `TaskExecutor` for SMLC **does not play the same role** of isolating business code from RabbitMQ client threads in DMLC.

This does **not** mean "DMLC has no concurrency," nor does it mean "every message gets a new thread." The RabbitMQ Java client has its own executor/dispatch mechanism, and DMLC maintains independent consumers and runs listeners on threads from that mechanism.

### 2.3. Comparison Table

| Aspect | SMLC | DMLC |
| --- | --- | --- |
| Where listener runs | Thread of the `TaskExecutor` used by the container/Spring | Thread on which the **RabbitMQ Java client dispatches** deliveries |
| Internal handoff queue from client thread? | Yes | No |
| Typical concurrency settings | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| Concurrency distribution | Consumer pool per configured container/queues | Number of consumers **per individual queue** |
| Adding/removing queues while running | May require adjusting or restarting consumers per container rules | Supports adding/removing queue consumers more flexibly |
| Long-blocking work in handler | Occupies a Spring consumer thread, less direct impact on RabbitMQ client dispatcher | Occupies a RabbitMQ client dispatcher thread, needs special care |
| ACK batching | `batchSize`/container settings depending on version | `messagesPerAck` and `ackTimeout` when using the corresponding mechanism |
| Selection goal | Balanced, suitable for many long-running tasks | Short processing paths needing direct dispatch/low latency with properly sized resources |

You cannot conclude that DMLC is **always faster** than SMLC. For consumers calling slow databases, gRPC, email services, or CPU-heavy tasks, processing time usually dominates internal handoff cost. Benchmark representative workloads to decide.

## 3. RabbitMQ Client Threads Are a Critical Resource in DMLC

### 3.1. How Does a Delivery Move Across Threads?

With DMLC, once RabbitMQ delivers a message to the connection/channel, the RabbitMQ Java client dispatches it to the consumer callback; the Spring-managed callback invokes the listener adapter, which calls the `@RabbitListener` method.

```mermaid
sequenceDiagram
    participant MQ as RabbitMQ
    participant CH as Channel / consumer
    participant THREAD as RabbitMQ client thread
    participant DMLC as DirectMessageListenerContainer
    participant APP as Business listener
    MQ->>CH: basic.deliver
    CH->>THREAD: Dispatch delivery
    THREAD->>DMLC: Invoke consumer callback
    DMLC->>APP: Invoke @RabbitListener
    APP-->>DMLC: Success or exception
    alt AUTO and processing succeeds
        DMLC->>CH: basic.ack
    else Failure per policy
        DMLC->>CH: Appropriate reject/nack/retry
    end
```

**While the listener is running, that dispatch thread is busy.** If the handler calls `sleep(30_000)`, makes a slow API call, or waits long on a database lock, that client thread cannot handle other callbacks concurrently. This can increase the delay between broker delivery and application processing/ACK, and affect consumers sharing the same dispatch thread pool.

Separate these three resources:

1. **RabbitMQ connection/channel:** AMQP communication unit; each consumer has delivery/ACK state tied to its channel.
2. **RabbitMQ client executor/threads:** where the client invokes consumer callbacks; DMLC executes handlers directly here.
3. **Business capacity:** DB connection count, HTTP client pool, CPU, processing duration, locks/contention.

Increasing consumer counts helps only when all three layers still have headroom.

### 3.2. Do Not Use @Async void as a "Free Offload"

An easy mistake to make:

```java
// WARNING: anti-pattern illustration, not a reliable approach.
@RabbitListener(queues = "orders.notifications")
public void onMessage(String orderId) {
    backgroundExecutor.execute(() -> sendEmail(orderId));
    // Method returns immediately; AUTO ACK may be sent
    // before sendEmail() actually finishes.
}
```

If the container is in `AcknowledgeMode.AUTO`, it typically considers the listener **successful when the method returns normally**. Work performed by `backgroundExecutor` can fail later while the message is already ACKed, leaving the broker no reason to redeliver.

**To offload safely**, preserve the ACK boundary:

- Use an **asynchronous `@RabbitListener` return type** supported by your Spring AMQP version (such as `CompletableFuture`) and verify when the listener container ACKs on completion; apply the proper ACK mode configuration.
- Or persist the job to **durable storage** (DB/job queue) before the listener returns so the ACK boundary is meaningful, then let another worker process it.
- Or use MANUAL ACK with careful management of completion, channels, and threads; **never call the channel indiscriminately from arbitrary threads**, because channel and delivery-tag management becomes tricky.
- Or choose SMLC if you simply want to isolate synchronous handlers from RabbitMQ client threads, after evaluating latency and resource impact.

Never switch to `AcknowledgeMode.NONE` solely to reduce ACK overhead; when the broker does not wait for consumer ACKs, post-delivery failures can lose redelivery guarantees.

### 3.3. Sizing the RabbitMQ Java Client Executor

DMLC depends on the **RabbitMQ Java client's executor/threads**. If multiple containers share a connection factory, they can share client resources. Evaluate:

- Total `@RabbitListener` consumers, including listeners on other queues.
- Each container's `consumersPerQueue` and how many queues that container handles.
- Number of clients/factories/connections; other listeners may share the same executor.
- Callback execution duration on the dispatch thread and the rate of blocking callbacks.
- How the **RabbitMQ Java client / Spring connection factory** configures executors in your version.

For custom requirements, the RabbitMQ Java client provides an `ExecutorService` configuration for consumer dispatching. In Spring, executor configuration should be done on the **appropriate connection factory / client factory**, rather than assuming setting a `TaskExecutor` on DMLC alone isolates callbacks from client threads.

Avoid sizing a thread pool too small for the consumer count and callbacks; also avoid unbounded threads. Benchmark throughput, latency, thread dumps, and channel health before choosing thread counts.

## 4. Configuring DMLC with Spring Boot

With a Spring Boot version supporting the corresponding Spring Rabbit properties, you can select the **direct** container type:

```yaml
# application.yml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

Meaning:

| Property | Meaning |
| --- | --- |
| `listener.type: direct` | Selects the direct listener container factory in auto-configuration |
| `direct.consumers-per-queue: 2` | DMLC registers **two consumers per queue** for the listener |
| `direct.prefetch: 20` | Limits unacknowledged deliveries the broker can dispatch ahead per prefetch config |
| `direct.acknowledge-mode: auto` | Spring ACKs after successful processing; not protocol `autoAck=true` |
| `direct.default-requeue-rejected: false` | Per container policy, final rejected failures normally do not requeue; requires appropriate DLX to avoid losing failed messages |

Property paths can evolve across Boot versions; cross-check the **Spring Boot / Spring AMQP configuration in your project** before deploying. In particular, `listener.simple.*` and `listener.direct.*` are **separate** branches—do not use `simple.concurrency` to control DMLC.

With auto-configuration, a `@RabbitListener` without `containerFactory` usually references the default factory named `rabbitListenerContainerFactory`. Verify whether the actual factory created by Boot is `DirectRabbitListenerContainerFactory`; you can inspect the factory or container class in tests or Actuator.

### 4.1. Estimating Consumer Count from Configuration

Suppose you have two DMLC listener containers:

- Container A consumes one queue `orders.notifications` with `consumersPerQueue=3`.
- Container B consumes two queues `billing.created` and `billing.paid` with `consumersPerQueue=2`.

Total registered consumers per configuration:

```text
Container A: 1 queue  x 3 consumers/queue = 3 consumers
Container B: 2 queues x 2 consumers/queue = 4 consumers
Total:                                      7 consumers
```

This is the expected **topology-level AMQP consumer count**, not automatically a fixed 1:1 allocation of separate Java threads. The RabbitMQ Java client schedules its executor; enough threads must exist to serve callbacks as required. In addition, consumers hold channels and consume broker resources.

## 5. Configuring via DirectRabbitListenerContainerFactory

If you do not want `spring.rabbitmq.listener.type=direct` globally, you can define a **named factory** and reference it per listener.

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DirectListenerConfiguration {

    @Bean("orderDirectListenerFactory")
    public DirectRabbitListenerContainerFactory orderDirectListenerFactory(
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

Listener selecting the factory:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationListener {

    @RabbitListener(
            queues = "orders.notifications",
            containerFactory = "orderDirectListenerFactory")
    public void onOrderCreated(String orderId) {
        // Keep the handler simple in this example.
        System.out.println("Notify: " + orderId);
    }
}
```

The factory creates containers, while the container actually manages the endpoint's consumers. If you configure multiple factories in one project, track **which listener uses which factory**. Do not assume `factory.setConsumersPerQueue(2)` applies to every `@RabbitListener` if an endpoint points to another factory.

**Injection note:** If you also use `RabbitTemplate` to publish, Spring Boot can supply the template from the active `ConnectionFactory`. Adding a named listener factory does not automatically alter the publisher bean.

## 6. End-to-End Example: Producer, Exchange, Queue, DMLC Listener

### 6.1. Declaring Topology

A topic exchange `orders.events` routes `order.created` to queue `orders.notifications`:

```mermaid
flowchart LR
    PUB["OrderPublisher"] -->|"order.created"| EX["orders.events<br/>topic exchange"]
    EX -->|"binding order.created"| Q["orders.notifications"]
    Q --> D["DMLC<br/>2 consumersPerQueue"]
    D --> L["@RabbitListener<br/>onOrderCreated"]
```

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
public class OrderTopology {

    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.notifications";
    public static final String KEY = "order.created";

    @Bean
    public TopicExchange orderEventsExchange() {
        return ExchangeBuilder.topicExchange(EXCHANGE)
                .durable(true)
                .build();
    }

    @Bean
    public Queue notificationsQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    public Binding notificationsBinding(
            Queue notificationsQueue,
            TopicExchange orderEventsExchange) {
        return BindingBuilder.bind(notificationsQueue)
                .to(orderEventsExchange)
                .with(KEY);
    }
}
```

Spring can declare these beans on the broker via `RabbitAdmin` when configured appropriately. Queues/exchanges/bindings live inside the **connection's virtual host** and do not automatically appear in a different vhost.

### 6.2. Publisher Sending Events

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void created(String orderId) {
        rabbitTemplate.convertAndSend(
                OrderTopology.EXCHANGE,
                OrderTopology.KEY,
                orderId);
    }
}
```

The publisher **does not need to know** how many consumers DMLC is running. RabbitMQ delivers messages from the queue to competing consumers. Increasing `consumersPerQueue` does not duplicate events for each consumer; it only increases consumption capacity for **that single** queue.

### 6.3. Listener Logging Execution Thread for Verification

Replace the `NotificationListener` method in section 5 with a version that logs threads (do not register two competing handlers on the same queue unintentionally):

```java
import java.time.Instant;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class NotificationListener {

    @RabbitListener(
            queues = OrderTopology.QUEUE,
            containerFactory = "orderDirectListenerFactory")
    public void onOrderCreated(String orderId) {
        System.out.printf(
                "%s thread=%s event=%s%n",
                Instant.now(),
                Thread.currentThread().getName(),
                orderId);

        // Production: validate, check event ID,
        // then perform business logic before returning successfully.
    }
}
```

Enable traffic and inspect logs/thread dumps. Exact thread names depend on the RabbitMQ Java client, thread factory, and executor configuration; do not write assertions depending on a hardcoded thread name prefix.

For a fair comparison with SMLC, you can run **an alternative configuration variant** using `SimpleRabbitListenerContainerFactory`, keeping the same publisher, topology, and payload. Measure delivery-to-handler-start latency, throughput, consumer count, CPU, thread count, unacked count, and error recovery.

## 7. Concurrency, Prefetch, and Channel Count

### 7.1. consumersPerQueue Is Not Prefetch

The two parameters control different things:

| Parameter | Controls | If set too high |
| --- | --- | --- |
| `consumersPerQueue` | Number of AMQP consumers registered **per queue** | Increases callbacks/threads/channels, DB pressure, and broker load |
| `prefetchCount` | Number of unacked deliveries broker can push ahead per config | Increases `messages_unacknowledged` and client-side buffered data |
| Client executor thread count | Capacity to dispatch active callbacks | Too few threads delays dispatch; too many adds overhead |
| Connection/channel cache | Capacity to maintain and dispense AMQP resources | Too low causes bottlenecks; too high wastes broker memory/sockets/channels |

For a queue with **3 consumers** and prefetch **20**, total delivered-but-unacked messages can reach around **60** when all consumers are saturated and no other limit applies. This is a **per-consumer estimate**, not a throughput formula. RabbitMQ has specific prefetch/limit and distribution rules to verify for your version.

With large payloads, high prefetch can increase client RAM usage significantly. For ordered processing, adding multiple consumers can also make **business completion order** differ from publish order.

### 7.2. Do Not Tune All Three Without Measuring

If a consumer builds a backlog:

1. Check **ready/unacked message counts** on the queue.
2. Measure per-message processing time, CPU, and database/network call duration.
3. Check whether RabbitMQ client threads are blocked by handlers.
4. Increase `consumersPerQueue` cautiously while ensuring sufficient executor/channel capacity.
5. Adjust `prefetch` only after understanding message size and ACK timing.
6. Assess the broker (CPU, memory, disk), connections/channels, and DLQ.

If the database is already out of connections or an external API is slow, adding consumers only adds pressure and can trigger cascading timeouts.

## 8. ACK, Retry, and Dead-Lettering in DMLC

DMLC does not alter **AMQP ACK semantics**. It changes where callbacks run and how consumers are managed; the broker still needs to know how each delivery was handled.

### 8.1. AcknowledgeMode.AUTO

Examples in previous sections used `AcknowledgeMode.AUTO`. In this mode:

- Listener succeeds → container sends ACK per its policy.
- Listener throws an exception → container applies error handler, advice, and reject/requeue policy.
- Consumer/channel dies before ACK → broker can redeliver the delivery.

**Spring's AUTO is not RabbitMQ's `autoAck=true`**: Spring still manages ACK/NACK on behalf of the application.

If `defaultRequeueRejected=false` is configured without a dead-letter exchange/queue, finally rejected messages may be **discarded**. Declare a DLX/DLQ whenever failed messages must be retained for investigation or replay.

### 8.2. AcknowledgeMode.MANUAL

In some workflows, the application needs to decide the exact moment of ACK, such as after writing results to the DB. Create a **separate** factory for manual ACK:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualDirectConfiguration {

    @Bean("manualDirectFactory")
    public DirectRabbitListenerContainerFactory manualDirectFactory(
            ConnectionFactory connectionFactory) {

        DirectRabbitListenerContainerFactory factory =
                new DirectRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConsumersPerQueue(1);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return factory;
    }
}
```

Example listener that ACKs manually upon completion:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrderListener {

    @RabbitListener(
            queues = OrderTopology.QUEUE,
            containerFactory = "manualDirectFactory")
    public void handle(Message message, Channel channel) throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();

        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        if (orderId.isBlank()) {
            // Permanent data error: do not requeue; DLX if configured.
            channel.basicReject(tag, false);
            return;
        }

        try {
            // Production: write idempotent state / commit DB before ACK.
            processOrder(orderId);
            channel.basicAck(tag, false);
        } catch (Exception ex) {
            // Demo: remove from main queue (route to DLX if queue is configured).
            // In production, classify transient/permanent and use bounded retries.
            channel.basicNack(tag, false, false);
        }
    }

    private void processOrder(String orderId) {
        System.out.println("Processing: " + orderId);
    }
}
```

**This is an alternative configuration example**, not a recommendation to run a MANUAL listener concurrently alongside an AUTO listener on the same queue. Registering both causes them to compete for messages and makes verifying each factory's semantics difficult.

Points to remember:

- `deliveryTag` is **channel-scoped**; you must ACK on the **exact channel** that received the delivery.
- `basicAck(tag, false)` ACKs only one delivery; never accidentally pass `multiple=true` when multiple deliveries are processed concurrently.
- `basicNack(tag, false, false)` rejects without requeue, reaching a DLX only if validly configured.
- Never ACK before business side effects actually complete.
- If an exception occurs before the application can ACK/NACK, the broker can redeliver when the channel closes; MANUAL handlers must be tested for failure paths.
- DMLC runs callbacks on RabbitMQ client threads, so this MANUAL code still needs to **execute quickly and avoid long blocks**.

### 8.3. Batch Acknowledgements in DMLC

DMLC supports **batching ACKs** via settings such as `messagesPerAck` and `ackTimeout` to reduce the number of ACK frames sent to the broker. This concerns **delivery acknowledgement frequency**, not turning one listener invocation into a Java batch of messages.

Trade-offs:

| When reducing ACK frequency | Benefit | Risk |
| --- | --- | --- |
| ACK in message groups | Reduces ACK command overhead | Increases unacked deliveries and messages redelivered on consumer/channel failure |
| Waiting up to `ackTimeout` before full batch | Avoids holding ACKs too long during low traffic | ACK may not fire to the exact millisecond due to monitor loop timing |
| Combining with prefetch | Can boost throughput on certain workloads | Unbalanced prefetch/ACK batch can cause stalls and higher memory use |

Verify compatibility of `messagesPerAck` with transaction/ack modes and your Spring AMQP version; **do not arbitrarily combine with transacted channels**. If per-message confirmation or exact failure reconciliation is required, prefer simple defaults and benchmark before enabling batch ACK.

### 8.4. Retry and DLX Are Not Automatically Declared by DMLC

When handling exceptions, the **listener container** uses configured error handlers and advice/interceptors; **RabbitMQ** uses queue arguments/policies to dead-letter upon reject/nack without requeue. DMLC does not auto-create a DLQ just because a listener throws an exception.

You must have all of:

1. **Error classification policy:** transient errors retried with backoff/limits; permanently bad data rejected.
2. **DLX/DLQ queues:** exchanges, bindings, queues, and permissions declared in the right vhost.
3. **Idempotency:** the same event ID can be processed multiple times due to publisher retries or broker redeliveries.
4. **Observability:** metrics for callback failures, retry counts, redeliveries, ready/unacked queue depth, and DLQ depth.

Avoid `defaultRequeueRejected=true` for permanently failing messages without a retry limit, as it can cause an endless redelivery loop.

## 9. Lifecycle Management and Resilience

DMLC manages consumers per queue and has mechanisms to monitor/recreate consumers when needed. Properties such as `monitorInterval`, initialization retry attempts, and missing-queue policies should be reviewed for your Spring AMQP version.

### 9.1. Dynamic Queue Addition/Removal

One advantage of DMLC is being able to **adjust consumers on queues** more flexibly without having to stop/restart the entire group like some SMLC paths. Still, dynamic topology changes require:

- Exchange/queue/binding existing prior to consumption.
- Controlling new concurrency and RabbitMQ client thread resources.
- Not dropping or losing ACKs for in-flight deliveries.
- Verifying old consumers stopped, new consumers registered, and no misrouting occurred.

If a queue name changes during a classic → quorum migration, coordinate both publisher routing and consumers rather than only changing `@RabbitListener(queues = "...")`.

### 9.2. When RabbitMQ Restarts or Connections Drop

On connection loss, DMLC can recover consumers after Spring recreates the connection/channel via container management. Recovery time depends on retry/recovery settings, schedulers, and network/broker conditions.

Never assume **an in-flight listener will certainly succeed in ACKing**. If the broker disconnects before ACK, the message may be redelivered; consumers should be idempotent and side effects committed along appropriate boundaries.

Furthermore, because listeners run directly on client threads and can delay when ACKs are sent, any potentially long-blocking call needs explicit timeouts and measurement.

## 10. Observing DMLC on RabbitMQ in Practice

### 10.1. Verifying Topology and Consumers

After starting the application with `consumersPerQueue=2` and a listener on `orders.notifications`, target the right vhost (e.g., `/orders`) and check:

```bash
# View queues and consumer counts
rabbitmqctl list_queues -p /orders \
  name messages_ready messages_unacknowledged consumers

# View channels, consumer counts, and unacked messages
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged

# Inspect exchanges/bindings to distinguish routing errors from consumption errors
rabbitmqctl list_exchanges -p /orders name type
rabbitmqctl list_bindings -p /orders \
  source_name destination_name routing_key
```

When the container starts successfully, queue `orders.notifications` typically shows **two consumers** for a DMLC listener with `consumersPerQueue=2`. If consumer count differs from expectations, check for multiple app instances, other listener factories, missing queues, connection failures, or active scaling.

### 10.2. Experimental Comparison of the Two Container Types

Keep the **publisher, exchange, queue, payload, and processing work** identical, and run DMLC and SMLC sequentially (do not run them concurrently if comparing one isolated consumer group).

| Experiment | How to run | What to observe |
| --- | --- | --- |
| Small messages, fast handler | Publish a few thousand string events at moderate throughput | Delivery latency, CPU, thread count, ACK count |
| Listener blocks 500 ms | Simulate slow API call in handler | Busy client threads, throughput drop, ready/unacked |
| Increase `consumersPerQueue` | From 1 to 2/4 on DMLC | Consumers, channels, throughput, and DB load |
| Lower prefetch | From 20 down to 5 | Unacked, memory, throughput, and fairness |
| Consumer throws exception | With clear retry/DLX | Requeue/retry, messages entering DLQ when appropriate |
| RabbitMQ restart | Restart test broker | Reconnect, consumer re-registration, redelivery |
| Duplicate handling | Let handler succeed but drop ACK | Event ID/idempotency preventing duplicate side effects |
| Shutdown with unacked | Stop instance while handler is running | Message redelivery, controlled shutdown |

Never run intentional blocking or restart experiments on production queues containing real data.

### 10.3. Metrics to Monitor

- **Client:** RabbitMQ client dispatch thread count, thread dumps, CPU, listener duration, blocked threads, exceptions.
- **Container:** active consumer count, subscribed queues, reconnect/restart attempts, processing duration, retry/error handlers.
- **Broker:** connection/channel count, consumer count, `messages_ready`, `messages_unacknowledged`, delivery/ack rates, redeliveries, DLQ depth.
- **Publisher:** `RabbitTemplate` publish latency, confirm ACK/NACK and returns; do not confuse these with consumer ACKs.
- **Business:** processed event count, deduplicated events, DB commit duration, end-to-end SLA.

Metric and event names depend on Spring AMQP version, Micrometer/Actuator setup, and observability tooling; do not assume all metrics above are exported under identical names by default.

## 11. Common Issues and How to Handle Them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| DMLC listener slows down when a few handlers block | RabbitMQ client dispatch threads tied up | Thread dumps, callback duration, external calls/DB pool |
| Raising `consumersPerQueue` does not increase throughput | Downstream DB/API or client executor is the bottleneck | CPU/threads, connection pools, broker prefetch and ACKs |
| `simple.concurrency` does not change consumer count | Application is using a direct container | Check `listener.type`/container factory and `consumersPerQueue` |
| Queue accumulates `messages_unacknowledged` | Slow handler, high prefetch, or batch ACK | Listener latency, prefetch, `messagesPerAck` |
| Failing messages redelivered repeatedly | Requeue enabled without retry limit | Error handler, `defaultRequeueRejected`, retry/DLX |
| Messages missing from DLQ after exceptions | Queue lacks DLX/binding or messages keep requeueing | Queue arguments/policies, error logs, ACK/NACK |
| `@Async void` handler returns fast while background work fails | AUTO ACK already issued before side effects | Avoid reckless offloading; ACK on completion or persist state durably |
| MANUAL listener ACKs wrong delivery | Wrong delivery tag/channel or double ACK | Check channel shutdowns, delivery tags, and ACK code |
| Consumers vanish unexpectedly | Connection/channel error, missing queue, or permissions | Broker/server logs, DMLC recovery logs, vhost |
| Confirm ACK received but consumer hasn't processed | Confirm reflects broker publish, not listener | Monitor queue/consumer ACKs and business outcomes |
| Listener receives duplicate messages | Publisher retry or broker redelivery | Event ID, idempotency, processing state, and logs |

## 12. When to Choose DirectMessageListenerContainer?

**DMLC fits** when message-processing business logic is short and relatively predictable, you want to reduce internal handoffs and can manage/observe RabbitMQ client thread resources, or the system needs flexible per-queue consumer adjustment.

**SMLC remains a solid choice** when listener code is synchronous, frequently calls external services, or needs a Spring-side thread pool isolated from client dispatching—especially if your ops team already has stable concurrency, retry, and monitoring baselines with SMLC.

A sensible selection sequence:

1. Define **max latency**, throughput, per-message processing time, and queue count.
2. Benchmark SMLC as a baseline, then test DMLC with the **same workload** and downstream dependencies.
3. With DMLC, measure **how long RabbitMQ client threads stay occupied** and provision the executor accordingly.
4. Tune `consumersPerQueue` and prefetch carefully; verify impact on channels, broker, and DB.
5. Validate ACK/retry/DLX, idempotency, and reconnect/shutdown via fault-injection tests.
6. Use DMLC only for flows that genuinely benefit from the direct model, rather than assuming "direct is always faster."

### Implementation Checklist

- [ ] Confirm the actual listener factory is `DirectRabbitListenerContainerFactory`, not SMLC.
- [ ] Configure `consumersPerQueue` **per queue**; budget total consumers, channels, and RabbitMQ client threads.
- [ ] Audit blocking APIs, long transactions, `sleep`, or `@Async void` in handlers.
- [ ] Distinguish `prefetch` from consumer count and `messagesPerAck` from messages in a single callback.
- [ ] Pick AUTO or MANUAL ACK based on business needs, without confusing Spring's AUTO with protocol autoAck.
- [ ] Design bounded retries, DLX/DLQ, and avoid infinite requeues for permanent errors.
- [ ] Use event IDs and consumer idempotency when messages can be redelivered.
- [ ] Verify exchange–queue–binding on the right vhost, grant needed permissions, and declare topology before publishing.
- [ ] Monitor ready/unacked queues, consumer counts, thread dumps, publisher confirms/returns, and business latency.
- [ ] Test load spikes, network faults, broker restarts, and shutdown with unacked messages before production rollout.

**Key takeaway:** `DirectMessageListenerContainer` executes `@RabbitListener` callbacks **on the RabbitMQ Java client's dispatch thread**, bypassing the internal handoff queue and Spring consumer threads used by `SimpleMessageListenerContainer`. This can lower overhead, but makes **keeping callbacks short, sizing executors, managing consumer concurrency, and controlling ACK timing** especially critical. Choose a container based on workload measurements and resilience, and pair it with accurate routing, publisher confirms, consumer ACKs, retry/dead-lettering, idempotency, proper business transactions, and system observability.

### References

- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP API — DirectMessageListenerContainer](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/listener/DirectMessageListenerContainer.html)
- [Spring AMQP API — DirectRabbitListenerContainerFactory](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/config/DirectRabbitListenerContainerFactory.html)
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
