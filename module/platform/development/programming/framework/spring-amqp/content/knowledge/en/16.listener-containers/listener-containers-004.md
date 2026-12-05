# SimpleRabbitListenerContainerFactory and DirectRabbitListenerContainerFactory

In Spring AMQP, `@RabbitListener` only describes the **message-receiving endpoint**. For the endpoint to actually connect to RabbitMQ, register consumers, receive deliveries, convert payloads, invoke the handler method, and send ACK/NACK, Spring needs a **listener container**. Two common ways to create containers are `SimpleRabbitListenerContainerFactory` and `DirectRabbitListenerContainerFactory`. Both serve `@RabbitListener`, but they differ in their delivery-receiving model, thread management, and meaning of concurrency.

This article belongs to the **Listener container** chapter of the **SPRING_AMQP** module. We will combine `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, acknowledgements, retries, dead-lettering, connection management, and observability to understand which factory to choose when building a reliable asynchronous consumer.

## 1. Factory, Container, and Listener Are Not the Same Thing

| Component | Role |
|---|---|
| `@RabbitListener` | Declares the handler **method/class**, target queues, and endpoint options such as `id`, `containerFactory`, and `concurrency`. |
| `RabbitListenerContainerFactory<?>` | **Factory** used to create a container from endpoint metadata. |
| `SimpleRabbitListenerContainerFactory` | Creates a `SimpleMessageListenerContainer` (**SMLC**). |
| `DirectRabbitListenerContainerFactory` | Creates a `DirectMessageListenerContainer` (**DMLC**). |
| `RabbitListenerEndpointRegistry` | Manages containers created for annotation listeners, allowing lookup by `id` to start/stop and inspect them. |
| `ConnectionFactory` | Provides connections/channels to the broker; both listener container types require a Spring AMQP `ConnectionFactory`. |

An application can have **multiple listener container factories** with different policies: a factory for high-throughput work, a factory for listeners requiring limited concurrency, or a factory connecting to a different broker/vhost. When using multiple factories, do not rely on automatic bean selection; name them clearly and specify `containerFactory` on the endpoint.

```mermaid
flowchart TB
    APP["Spring ApplicationContext"] --> A["@RabbitListener(id, queues, containerFactory)"]
    A --> F{"Select listener factory"}
    F -->|"simpleListenerFactory"| SF["SimpleRabbitListenerContainerFactory"]
    F -->|"directListenerFactory"| DF["DirectRabbitListenerContainerFactory"]
    SF --> S["SimpleMessageListenerContainer"]
    DF --> D["DirectMessageListenerContainer"]
    S --> CF["Spring ConnectionFactory"]
    D --> CF
    CF --> MQ["RabbitMQ queue / broker"]
```

**Key takeaway:** `RabbitListenerContainerFactory` is a **configuration bean**, not where business logic executes directly. It creates a listener container per endpoint; the container itself manages consumers, channels, threads, ACK/NACK, and lifecycle.

## 2. Core Differences Between Simple and Direct

| Aspect | Simple (SMLC) | Direct (DMLC) |
|---|---|---|
| How deliveries reach the listener | Consumer receives messages from RabbitMQ client and **hands them off via Spring's internal queue** to container processing threads. | Listener is invoked **more directly from the RabbitMQ Java Client's delivery dispatch thread**, without the same handoff queue layer as SMLC. |
| Threading model | Container uses a `TaskExecutor` for consumer tasks; includes an internal message handoff layer. | Relies more directly on RabbitMQ client-managed threads for receiving callbacks, alongside container monitor tasks. |
| Primary concurrency settings | `concurrentConsumers` and `maxConcurrentConsumers`. | `consumersPerQueue`. |
| `@RabbitListener(concurrency=...)` | Accepts `"2"` or a range `"2-5"` to set min/max bounds. | Uses **a single integer** like `"2"`, meaning consumers **per queue**. |
| Dynamic concurrency adjustment | Has mechanisms to scale consumers up/down between min/max based on activity/idle intervals. | Lacks SMLC's min/max range auto-scaling mechanism. |
| Multiple queues on one endpoint | Each container consumer can consume from multiple configured queues. | Consumer count applies **per individual queue**. |
| ACK batching | Uses `batchSize` and related SMLC parameters; also check `prefetch` and transacted mode. | Provides `messagesPerAck` and `ackTimeout` parameters for corresponding ACK batching. |
| Queue manipulation | SMLC has its own consumer task and subscription management mechanism. | DMLC manages consumers per queue, which can be convenient when modifying the listened queue set. |
| When to choose? | Need min/max scaling, familiar SMLC settings, want to decouple processing from client callback threads. | Need explicit per-queue consumer management and fewer handoff layers, especially for one endpoint listening to many queues. |

Do not conclude "Direct is always faster than Simple." Actual performance depends on task duration, queue count, throughput, prefetch, ACKs, connections/channels, message size, retries, and CPU/I/O limits. Always **measure under representative workload** before switching container types.

### 2.1. Processing Flow of SimpleMessageListenerContainer

```mermaid
flowchart LR
    MQ["RabbitMQ"] --> CH["AMQP consumer / Channel"]
    CH --> X["Internal handoff queue<br/>in Spring"]
    X --> T["Consumer task<br/>TaskExecutor"]
    T --> L["@RabbitListener method"]
    L -->|"ACK/NACK via container"| CH
```

SMLC receives a delivery, passes it through the internal handoff layer, and a consumer task invokes the listener. This structure creates a boundary between the RabbitMQ Java Client's callback thread and the thread running business logic. SMLC provides settings such as `receiveTimeout`, `batchSize`, `concurrentConsumers`, `maxConcurrentConsumers`, and consumer scale-up/scale-down intervals.

### 2.2. Processing Flow of DirectMessageListenerContainer

```mermaid
flowchart LR
    MQ["RabbitMQ"] --> CH["AMQP consumer / Channel"]
    CH --> T["RabbitMQ client dispatch thread"]
    T --> L["@RabbitListener method"]
    L -->|"ACK/NACK via container"| CH
```

DMLC invokes the listener closer to the direct callback path, eliminating an internal queue and thread handoff layer. Because callback execution can consume RabbitMQ client executor resources, **avoid blocking for long periods or doing heavy work directly in the callback without a proper design**. For long-running CPU/IO work, verify thread/consumer counts, downstream limits, and processing policies; do not mistake direct delivery dispatch for fully asynchronous processing.

## 3. Concurrency: The Difference Most Easily Misconfigured

Suppose a listener endpoint is configured to consume from **two queues**, `orders.fast.q` and `orders.slow.q`.

| Configuration | Simple container | Direct container |
|---|---|---|
| `concurrency="1"` | 1 container consumer; the consumer can subscribe to both queues. | 1 consumer **per queue** → roughly 2 consumers total. |
| `concurrency="3"` | 3 container consumers; each can subscribe to the configured queues. | 3 consumers **per queue** → roughly 6 consumers total. |
| `concurrency="2-5"` | Can dynamically scale from 2 to 5 **container** consumers. | **Range syntax not supported**; Direct uses a single integer. |

Actual consumer counts may temporarily differ from expected values during connection interruptions, missing queues, or container startup/recovery. The table describes configuration semantics during normal operation.

```mermaid
flowchart TB
    subgraph SIMPLE["SMLC: concurrency=2, queues=qA + qB"]
        S1["Consumer task 1"] --> QA["qA"]
        S1 --> QB["qB"]
        S2["Consumer task 2"] --> QA
        S2 --> QB
    end
    subgraph DIRECT["DMLC: consumersPerQueue=2, queues=qA + qB"]
        D1["2 consumers for qA"] --> DA["qA"]
        D2["2 consumers for qB"] --> DB["qB"]
    end
```

If you switch an endpoint from SMLC to DMLC while keeping the same `concurrency` value, **consumer/channel counts can change drastically when listening to multiple queues**. Adding consumers does not always improve throughput: prefetch, database pools, downstream APIs, or broker resources may become the new bottleneck.

### 3.1. With Multiple Application Replicas

`concurrency=1` only limits consumers for the **endpoint/container within one process**—it does not lock the queue system-wide. If three replicas listen to the same queue with SMLC `concurrency=2`, roughly six consumers compete for messages from that queue. With DMLC `consumersPerQueue=2` on one queue, three replicas also yield roughly six consumers.

To process sequentially with one active consumer across the entire broker, look at **Single Active Consumer** (SAC) compatible with your queue type or an alternative design; merely setting concurrency to 1 per replica does not provide global exclusivity.

## 4. Preparing Spring Boot and Two Test Queues

To study both container types without **competing consumers between the two examples**, we create two independent queues sharing one direct exchange:

- `training.simple.q` for `SimpleMessageListenerContainer`.
- `training.direct.q` for `DirectMessageListenerContainer`.

The publisher sends with the corresponding routing key; the broker routes only to the queue with a matching binding. This is a minimal structural example, not a rule that SMLC/DMLC must consume from separate queues in real systems.

### 4.1. Dependencies and Connection

In a **Spring Boot 3.x** application, the standard Maven dependency is:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

In **Spring Boot 4.x**, use that version's RabbitMQ AMQP 0-9-1 starter (`spring-boot-starter-rabbitmq`). Note the distinction from the AMQP 1.0 starter so you do not pick the wrong protocol in a lesson about `RabbitTemplate` and `@RabbitListener`.

```yaml
# application.yml — broker configuration for learning environment
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    virtual-host: /
```

By default, RabbitMQ restricts the `guest` account to loopback connections; real environments must use properly permissioned accounts, secrets, and TLS where required.

### 4.2. Declaring the Exchange, Queues, and Bindings

```java
package com.example.training;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TrainingTopology {
    public static final String EXCHANGE = "training.events";
    public static final String SIMPLE_QUEUE = "training.simple.q";
    public static final String DIRECT_QUEUE = "training.direct.q";
    public static final String SIMPLE_KEY = "job.simple";
    public static final String DIRECT_KEY = "job.direct";

    @Bean
    public DirectExchange trainingExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue simpleJobQueue() {
        return new Queue(SIMPLE_QUEUE, true);
    }

    @Bean
    public Queue directJobQueue() {
        return new Queue(DIRECT_QUEUE, true);
    }

    @Bean
    public Binding simpleJobBinding(
            @Qualifier("simpleJobQueue") Queue queue,
            DirectExchange trainingExchange) {
        return BindingBuilder.bind(queue).to(trainingExchange)
                .with(SIMPLE_KEY);
    }

    @Bean
    public Binding directJobBinding(
            @Qualifier("directJobQueue") Queue queue,
            DirectExchange trainingExchange) {
        return BindingBuilder.bind(queue).to(trainingExchange)
                .with(DIRECT_KEY);
    }
}
```

Both `Queue` beans share the same type, so use `@Qualifier` when injecting them into `Binding` factory methods. `RabbitAdmin` can automatically declare these beans when the app connects to the broker, but **creating Java beans does not prove the broker already has the topology**. If an exchange or queue with the same name already exists with different attributes, RabbitMQ may close the channel with `PRECONDITION_FAILED`. Practice only on an isolated namespace/vhost or non-critical data.

## 5. Configuring SimpleRabbitListenerContainerFactory

`SimpleRabbitListenerContainerFactory` creates `SimpleMessageListenerContainer`. We set initial consumers to 2, max to 4, prefetch to 20, and automatic ACK at the **Spring container level**:

```java
package com.example.training;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SimpleListenerConfig {

    @Bean("simpleListenerFactory")
    public SimpleRabbitListenerContainerFactory simpleListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

**Configuration breakdown:**

| Call | Meaning |
|---|---|
| `setConcurrentConsumers(2)` | Initializes baseline consumer count to 2. |
| `setMaxConcurrentConsumers(4)` | Allows SMLC to scale up to 4 when activity meets scaling criteria. |
| `setPrefetchCount(20)` | Requests the broker to push up to roughly 20 unacked deliveries ahead per consumer (subject to config, batching, and broker semantics). |
| `setAcknowledgeMode(AUTO)` | Spring container ACKs when the listener finishes normally, or handles reject/NACK on error. **Not** broker `autoAck=true`. |
| `setDefaultRequeueRejected(false)` | For errors rejected along the container's default path, do not ask the broker to requeue; if the queue has a DLX, the message can be dead-lettered. |

SMLC can scale consumers up/down when activity persists over active/idle intervals governed by parameters such as `consecutiveActiveTrigger`, `consecutiveIdleTrigger`, `startConsumerMinInterval`, and `stopConsumerMinInterval`. Thus, **there is no guarantee** of immediately having 4 consumers simply because a backlog appears. Trigger tuning should be measurement-driven, because overly sensitive settings can cause consumer counts to oscillate constantly.

### 5.1. @RabbitListener Selecting the Simple Factory

```java
package com.example.training;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SimpleJobConsumer {

    @RabbitListener(
            id = "simpleJobs",
            queues = TrainingTopology.SIMPLE_QUEUE,
            containerFactory = "simpleListenerFactory",
            concurrency = "2-4")
    public void consume(String payload) {
        System.out.printf(
                "[SIMPLE] thread=%s payload=%s%n",
                Thread.currentThread().getName(), payload);
        // Example: execute business logic, returning only after successful commit.
    }
}
```

`concurrency="2-4"` on the endpoint is an **override configuration** matching the min/max levels from the factory in this example. If `concurrency` is omitted, the endpoint inherits defaults from `simpleListenerFactory`. Each endpoint created from a factory has its own container, so changing one endpoint's concurrency **does not automatically change** other endpoints.

## 6. Configuring DirectRabbitListenerContainerFactory

`DirectRabbitListenerContainerFactory` creates `DirectMessageListenerContainer`. Instead of `concurrentConsumers` and `maxConcurrentConsumers`, it uses `consumersPerQueue`:

```java
package com.example.training;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DirectListenerConfig {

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

In this example, `setConsumersPerQueue(2)` means each queue listened to by the endpoint gets **2 consumers** when steady. If the endpoint listens to three queues, total consumers will be around six, **not just two**. DMLC does not support SMLC's `"2-4"` min–max auto-scaling string.

### 6.1. @RabbitListener Selecting the Direct Factory

```java
package com.example.training;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DirectJobConsumer {

    @RabbitListener(
            id = "directJobs",
            queues = TrainingTopology.DIRECT_QUEUE,
            containerFactory = "directListenerFactory",
            concurrency = "2")
    public void consume(String payload) {
        System.out.printf(
                "[DIRECT] thread=%s payload=%s%n",
                Thread.currentThread().getName(), payload);
    }
}
```

With a Direct container, `concurrency="2"` configures **2 consumers for this queue**. Adding queues to the same endpoint multiplies the consumer count by the number of queues. Do not pass `concurrency="2-4"` to Direct: min–max range strings belong to Simple container syntax.

### 6.2. Shared Publisher Using RabbitTemplate

`RabbitTemplate` **does not need to know** whether the consumer uses a Simple or Direct container. It publishes to an exchange with a routing key; the broker routes the message into the matching queue, and the listener container receives it:

```java
package com.example.training;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class TrainingPublisher {
    private final RabbitTemplate rabbitTemplate;

    public TrainingPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendToSimple(String payload) {
        rabbitTemplate.convertAndSend(
                TrainingTopology.EXCHANGE,
                TrainingTopology.SIMPLE_KEY,
                payload);
    }

    public void sendToDirect(String payload) {
        rabbitTemplate.convertAndSend(
                TrainingTopology.EXCHANGE,
                TrainingTopology.DIRECT_KEY,
                payload);
    }
}
```

Actual flow when running both listeners:

```mermaid
flowchart TB
    P["RabbitTemplate"] --> EX["Direct exchange: training.events"]
    EX -->|"job.simple"| QS["training.simple.q"]
    EX -->|"job.direct"| QD["training.direct.q"]
    QS --> S["SMLC endpoint simpleJobs<br/>2–4 consumers"]
    QD --> D["DMLC endpoint directJobs<br/>2 consumers/queue"]
    S --> B1["Business logic"]
    D --> B2["Business logic"]
```

Two distinct queues make it easy to observe that **there is no competition for messages between the two examples**. If both annotations listened to the same queue, the broker would distribute deliveries across both consumer groups—not an independent comparison of the two container types.

## 7. Selecting the Default Container via Spring Boot Properties

If an application does not need to register **both factories** as in the prior example, Spring Boot lets you select the default listener container type via properties. With this approach, `@RabbitListener` can **omit** `containerFactory`, provided the application uses the Boot-created default factory.

### 7.1. Configuring Simple as the Default

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

In most familiar Spring Boot setups, Simple is the default listener container type. `type: simple` is written explicitly so learners do not rely on implicit defaults. `concurrency: 2` and `max-concurrency: 4` define SMLC's scaling bounds, not two ACK levels.

### 7.2. Configuring Direct as the Default

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 2
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false
```

With Direct, `consumers-per-queue: 2` means **two consumers per queue** listened to by an endpoint. A listener declaring three queues can create six consumers. Do not copy Simple's `max-concurrency` property to Direct expecting Direct to auto-scale across a range.

**Rule for choosing configuration style:** an application using **only one container type** can prefer Boot properties. When different listeners need different strategies, register **named factories** as in sections 5–6 and attach `containerFactory` to each endpoint. The `spring.rabbitmq.listener.simple.*` / `direct.*` properties do not automatically apply to **every manually constructed factory**; for manual beans, set the corresponding parameters or use the appropriate Boot configurer for your version.

## 8. Prefetch, ACK, and Batching: More Important Than the Container Name

Both container types use RabbitMQ **consumer acknowledgements**. Choosing Simple or Direct **does not automatically enable** retry, dead-lettering, or exactly-once processing. Every delivery still depends on ACK mode, prefetch, error handlers, and queue type.

### 8.1. Prefetch and Unacknowledged Messages

`prefetchCount` limits how many unacknowledged deliveries the broker can dispatch ahead to a consumer (under how RabbitMQ applies per-consumer QoS). For instance, a consumer with prefetch 20 can receive up to around 20 messages awaiting processing/ACK; this helps throughput utilization, but also increases how many messages are held by the consumer.

| Relative value | Benefit | Trade-off |
|---|---|---|
| Low prefetch (e.g., 1) | Fewer unacked messages; easier control when processing is slow or reducing requeue blast radius. | May underutilize throughput when processing is fast or network latency is high. |
| Moderate prefetch (e.g., 10–50) | Better pipelining for many workloads. | Can increase unacked count; requires balancing concurrency and memory. |
| Very high prefetch | Increases how many deliveries can be sent ahead. | Risk of hoarding messages on one consumer, unfairness across consumers, and memory pressure. |

**There is no single optimal prefetch value for every system.** If a handler takes several seconds to call an external API, raising prefetch from 20 to 500 will not make the API faster; it only increases unacked backlog and recovery handoff times on failure.

### 8.2. AUTO, MANUAL, and NONE

| `AcknowledgeMode` | Meaning in listener container |
|---|---|
| `AUTO` | **Spring container** ACKs when the listener succeeds; on error, the container handles reject/NACK per config. This is **not** RabbitMQ autoAck/noAck. |
| `MANUAL` | Handler code explicitly calls `Channel.basicAck(...)` or `basicNack(...)`/`basicReject(...)` on the **receiving channel**. |
| `NONE` | Mode that does not wait for consumer ACK (broker auto-ack); messages are considered acknowledged on delivery, risking loss if the consumer fails mid-processing. |

With `AcknowledgeMode.AUTO`, unhandled exceptions can make the container **requeue messages** under default policy. If a permanent error repeats, this can create a heavy receive → fail → requeue loop. `setDefaultRequeueRejected(false)` makes the container reject **without requeue** on the corresponding path; messages go to a DLQ only if the queue has matching dead-letter exchange/binding configuration, otherwise they may be dropped.

### 8.3. ACK Batching and Batch Processing Are Not Identical

With Simple, parameters like `batchSize` can affect how many messages are processed/grouped before ACK (in supported modes), while consumer-side batching options can collect multiple deliveries into a list passed to a batch listener when explicitly configured.

With Direct, parameters like `messagesPerAck` and `ackTimeout` provide ACK batching by message count or time in supported configurations. They **do not** implicitly convert a `@RabbitListener(String)` signature into a batch listener receiving `List<String>`.

**Do not conflate three distinct concepts:** (1) how many deliveries the broker prefetches, (2) how many ACKs the container batches, (3) whether the handler method receives payloads as a batch. Each has distinct APIs, conditions, and risks; transacted channels and manual ACK change behavior. If business logic requires ACKing after each DB transaction, prioritize clarity over ACK-batching optimization.

### 8.4. Manual ACK Works with Both Container Types

The example below is an **alternative** to the `directJobs` listener in section 6; do not register both simultaneously on `training.direct.q` if you want to test independently:

```java
package com.example.training;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class ManualDirectConsumer {

    @RabbitListener(
            id = "manualDirectJobs",
            queues = TrainingTopology.DIRECT_QUEUE,
            containerFactory = "directListenerFactory",
            ackMode = "MANUAL")
    public void consume(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag)
            throws IOException {
        try {
            validateAndCommit(payload);
        } catch (IllegalArgumentException permanentFailure) {
            // Unprocessable data error: do not requeue.
            channel.basicReject(deliveryTag, false);
            return;
        }

        // After business processing/commit succeeds.
        channel.basicAck(deliveryTag, false);
    }

    private void validateAndCommit(String payload) {
        if (payload.isBlank()) {
            throw new IllegalArgumentException("Empty payload");
        }
        // Real applications perform DB transactions/idempotency here.
    }
}
```

In this example, `ackMode="MANUAL"` on the annotation tells the endpoint to use manual ACK even when the factory defaults to AUTO. `basicAck(deliveryTag, false)` acknowledges **one delivery on this exact channel**. `deliveryTag` is not a system-wide message ID; never persist tags in a DB to ACK after a restart.

The snippet only classifies simple data errors and is **not** a complete production error handler. Transient errors, I/O errors during ACK, exceptions before entering the method, or connection drops need dedicated policies. If the DB committed but the ACK was lost, the broker can redeliver the message; that is why consumers need **idempotency** keyed by `eventId`.

## 9. Retry and Dead-Lettering: Containers Do Not Create Reliability by Themselves

Suppose a handler processing `order.created` fails due to a database timeout. Both container types can apply listener error handlers, retry interceptors, ACK/NACK, requeue, or dead-lettering depending on configuration. **The Simple/Direct name does not automatically decide** whether errors retry or go to a DLQ.

```mermaid
flowchart TB
    MQ["Work queue"] --> C["SMLC or DMLC"]
    C --> L["Business handler"]
    L -->|"Success"| ACK["ACK"]
    L -->|"Transient error"| R["Bounded retry / backoff"]
    R -->|"Recovered"| ACK
    R -->|"Retries exhausted"| N["NACK/Reject requeue=false"]
    L -->|"Permanent data error"| N
    N --> DLX["DLX if configured"]
    DLX --> DLQ["Dead-letter queue"]
```

Questions to answer in each application:

1. Does retry happen **within a single delivery** (interceptor/local retry), or does the broker **requeue/delay and redeliver**?
2. How many attempts, what backoff intervals, and how are errors classified?
3. Once retries are exhausted, should it reject with `requeue=false`, emit an alert, or route to which DLQ?
4. Do redelivered messages have a stable business ID to prevent double commits?
5. If a connection drops mid-processing, how do queue type, ACK mode, and recovery behave?

With a durable queue and consumer ACK, **setting `setDefaultRequeueRejected(false)` without configuring a DLX is not a strategy for retaining failed messages**; the broker may drop them. Any design intended to preserve failures for investigation must include DLX/DLQ topology or a dedicated error store.

## 10. Lifecycle Management, Connections, and Queue Changes

When the application starts, Spring creates listener containers from `@RabbitListener` and their factories. Containers register consumers on queues, create channels via Spring's `ConnectionFactory`, and begin receiving deliveries. When the broker restarts, the network glitches, or a queue is restored, containers must recover, re-register consumers, and handle possible redeliveries.

### 10.1. Managing via RabbitListenerEndpointRegistry

With `id="simpleJobs"` or `id="directJobs"` in the examples, you can retrieve containers by ID:

```java
package com.example.training;

import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
public class ListenerControl {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerControl(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stop(String listenerId) {
        MessageListenerContainer container =
                registry.getListenerContainer(listenerId);
        if (container != null && container.isRunning()) {
            container.stop();
        }
    }

    public void start(String listenerId) {
        MessageListenerContainer container =
                registry.getListenerContainer(listenerId);
        if (container != null && !container.isRunning()) {
            container.start();
        }
    }
}
```

For example, call `stop("simpleJobs")` to stop the Simple endpoint, or `start("directJobs")` to start the Direct endpoint. This is an operational action affecting message processing; in production it requires authorization, multi-replica coordination, and a plan for in-flight deliveries.

**Stopping a container does not delete the queue.** The queue persists according to broker policies (durable, auto-delete, exclusive, queue type, etc.), and unconsumed messages can accumulate while no consumers exist. Upon restart, deliveries unacknowledged before the prior disconnect may be redelivered by the broker.

### 10.2. Recovery During Broker or Connection Interruptions

Both SMLC and DMLC are managed by Spring AMQP and have mechanisms to recover consumers on connection issues. However, **restart timing, monitoring behavior, and re-registration details can differ**. Settings such as consumer recovery/backoff, monitor intervals, and missing-queue policies must fit your environment.

- If a queue does not exist yet, listeners may fail to initialize or require retry/recovery depending on the container and settings like `missingQueuesFatal`. Do not treat every missing-queue error as a transient glitch to wait on forever.
- If the broker may restart, ensure `RabbitAdmin` or provisioning tooling recreates required topology. With multiple admins/brokers/vhosts, bind to the right connection factory and admin.
- If the connection drops after business logic commits to the DB but before ACK, messages can redeliver when consumers recover. Neither Simple nor Direct **automatically eliminates** this risk.
- Do not enable native RabbitMQ Java Client automatic recovery inside `CachingConnectionFactory` when Spring owns recovery, to avoid overlapping recovery layers.

### 10.3. Changing Queues at Runtime

Both containers expose APIs to update the list of listened queues, but they operate differently. DMLC manages consumers per queue, which can be convenient when dynamically adding/removing queues without reorganizing the whole consumer group; SMLC uses consumers reading from the container's queue set and may need to cancel/recreate consumers when changing the queue list.

For static topologies provisioned via migrations, **do not** pick a container type solely for runtime queue modification. For multi-tenant systems creating queues continuously, also consider broker limits (queue/channel/connection counts), queue lifecycle policies, permissions, and placing many queues on one endpoint.

## 11. Choosing Simple or Direct Based on Real Requirements

There is no single "best" container for every problem. Start from required behavior, then benchmark:

| Context | Sensible starting choice | Reason |
|---|---|---|
| Small Spring Boot app, a few queues, stability focus | **Simple** | Common configuration, min/max auto-scaling, and easily observable threading model. |
| One queue, heavy message work needing bounded consumer scaling | **Simple** with `concurrency="m-n"`, measure CPU/DB/IO | Scales consumers within bounds while still requiring downstream load limits. |
| One endpoint listening to many queues, needing **explicit per-queue** consumer counts | **Direct** | `consumersPerQueue` maps directly to consumers per queue. |
| Wanting to cut delivery handoff layer between RabbitMQ client and listener | **Direct** | More direct listener invocation, though client executor/thread impact must be weighed. |
| Needing batch payload reception | **Evaluate specifically** Simple/Direct with message converter and batch listener | Cannot choose by factory name alone; batch-size/ACK and listener signatures have distinct requirements. |
| Wanting dynamic queue list changes on the same endpoint | **Consider Direct** | Per-queue consumer management can help, but verify with your version and topology. |
| Wanting one event processed by multiple independent groups | **Not solved by container choice** | Requires **multiple queues** and appropriate bindings/fanout/topic; two consumers on one queue compete for deliveries. |
| Needing one cluster-wide active consumer with standby | **Not solved by concurrency alone** | Requires Single Active Consumer compatible with queue type or custom coordination. |
| Needing business-level exactly-once | **No container provides it alone** | Requires event IDs, transactions, idempotency, confirms, and retry/DLQ. |

**Practical starting point:** when uncertain, start with **Simple** using conservative prefetch/concurrency, then measure load and failures. Choose **Direct** when per-queue consumer management, threading model, or benchmarks demonstrate a clear advantage. Never switch to Direct purely on the assumption that "Direct is always faster."

## 12. Observing Metrics and Evaluating Performance

To compare the two factories fairly, keep **payloads, queue type, broker, prefetch, downstream database/APIs, acknowledgement settings, and network conditions identical**. When testing, never look only at messages/sec while ignoring latency, redeliveries, or lost messages.

| Metric | Question to answer |
|---|---|
| `consumer_count` per queue | Does it match the expected count from Simple/Direct configuration? |
| `messages_ready` | Are queued messages waiting for delivery growing faster than processing? |
| `messages_unacknowledged` | How many deliveries are in-flight without ACK? Is prefetch/concurrency holding too many? |
| Deliver/ack/nack/redelivery rates | Are consumers processing steadily and succeeding, or stuck in retry loops? |
| Processing duration and end-to-end latency | Driven by business logic, DB/API, or container overhead? |
| Thread count and thread utilization | Does Simple have enough workers? Does Direct block client dispatch threads too long? |
| Channels/connections and broker memory | Are too many channels open across queues × consumers × replicas? |
| DLQ depth, conversion errors, exceptions | Are failed messages safely preserved for investigation? |

In the RabbitMQ Management UI, inspect **Queues → Consumers**, **Ready / Unacked**, and **Connections / Channels** on the right virtual host. You can also run administrative commands in environments with access:

```bash
rabbitmqctl -p / list_queues name consumers messages_ready messages_unacknowledged
rabbitmqctl -p / list_consumers
```

CLI fields and formatting may vary by RabbitMQ version; check `--help` on the admin host if a column is missing. When consumers ACK very quickly, `messages_ready=0` does not prove a queue receives no messages; combine delivery/ack rates with processing logs.

### 12.1. Controlled Throughput Experiment

For a simple experiment, use small messages with a handler that only records processed counts rather than logging every payload (logging itself can become a bottleneck). Run **only one listener type** at a time against one queue, keeping prefetch and business logic identical, and compare:

1. Throughput with one consumer.
2. Throughput scaling to two and four consumers.
3. P95/P99 latency from publish to processing completion.
4. Unacked count, redeliveries, and threads under load.
5. Behavior during broker restart or consumer disconnect.

Repeat benchmarks multiple times in an isolated environment; never treat a single run or `System.out.println` logging as proof of production performance.

## 13. Troubleshooting: Common Configuration Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| `No bean named 'directListenerFactory'` or endpoint fails to start | `@RabbitListener(containerFactory=...)` points to a nonexistent or misspelled bean. | Fix bean name, ensure `@Configuration` is component-scanned and Spring has a `ConnectionFactory`. |
| `concurrency="2-4"` works on Simple but fails on Direct | Direct does not support Simple's min–max range syntax. | For Direct, use `concurrency="2"` or `setConsumersPerQueue(2)`. |
| Consumer count doubles when switching Simple → Direct | One endpoint listens to two queues; Direct spawns 2 consumers **per queue**, Simple spawns 2 container consumers. | Calculate queues × consumers/queue × replicas; tune based on broker and downstream pressure. |
| Simple does not scale up to `maxConcurrentConsumers` despite backlog | Scaling relies on active/idle triggers and intervals, not merely `messages_ready > 0`. | Observe sustained load, active/idle behavior, prefetch, and scaling thresholds; do not force arbitrarily. |
| Messages go to only one of two `@RabbitListener`s | Both endpoints read the same queue, acting as competing consumers. | For broadcast, create two queues with matching bindings; changing container type will not fix this. |
| Listener receives nothing due to missing queue | Queue/binding not created, wrong vhost, or insufficient broker permissions. | Inspect `RabbitAdmin`, queue name, exchange/binding, virtual host, and permissions. |
| `messages_unacknowledged` climbs continuously | Manual ACK missing completion path, slow handler, excessive prefetch, or stalled consumer. | Inspect processing/ACK paths, threads, and transactions; reduce prefetch or concurrency if needed. |
| Failing messages loop endlessly, high CPU | Exception causes container requeue without retry limit or DLQ. | Classify errors, configure bounded retries, reject/NACK, and DLX properly. |
| `defaultRequeueRejected(false)` set, yet failed messages "vanish" | Queue lacks DLX/DLQ; broker drops non-requeued messages. | Provision DLX/DLQ and bindings, or persist failures to a reliable error store. |
| Direct has low throughput or stalled threads | Handler blocks long on client dispatch path; executor/downstream lacks capacity. | Measure threads/executor, DB pool, and latency; bound tasks or offload safely when needed. |
| Simple has many threads but throughput plateaus | External DB/API is the bottleneck, or messages/ACKs are too heavy. | Measure downstream endpoints, transactions, prefetch, queue type; raise consumers only after locating limits. |
| Stopping/restarting consumer causes reprocessing | Delivered but unacked messages are redelivered by broker. | Use stable `eventId`s, unique constraints, and idempotency. |
| Topology declaration fails with `PRECONDITION_FAILED` | Existing topology has different durable/type/arguments attributes. | Perform controlled migration; never delete production queues arbitrarily. |
| Publisher confirm ACKed, yet no listener receives | Message may be unroutable or consumers are down. | Inspect bindings, mandatory/returns, ready/unacked counts, and consumer count. |

An effective investigation sequence: **(1) was the message routed into the queue? → (2) did the container register consumers? → (3) did the delivery reach the handler? → (4) how did handler/ACK/DLQ behave?** Do not switch from Simple to Direct just to "fix" a wrong routing key or missing queue.

## 14. Practice Exercises

**Exercise 1 — Two factories on two separate queues.** Run `TrainingTopology`, `SimpleListenerConfig`, `DirectListenerConfig`, and both consumers. Send five messages to `job.simple` and five messages to `job.direct` via `TrainingPublisher`. Verify Simple only processes `training.simple.q` and Direct only processes `training.direct.q`.

**Exercise 2 — Comparing concurrency on one queue.** Keep Simple `concurrency="2-4"` and Direct `concurrency="2"`. Inspect RabbitMQ Management UI → Consumers for both queues. Observe how Simple can adjust consumer counts under load within bounds, while Direct stays at `consumersPerQueue`. Record behavior when there is no backlog.

**Exercise 3 — One endpoint listening to two queues.** Create an **alternative** endpoint with `queues={"training.simple.q", "training.direct.q"}`, testing Simple and Direct sequentially, running **only one endpoint** at a time to avoid competing consumers. Set concurrency to 2 and compare consumers attached to each queue. Explain why total Direct consumers scale with queue count.

**Exercise 4 — Using Boot properties instead of manual factories.** In a minimal test app, try `spring.rabbitmq.listener.type=simple` with `simple.concurrency=2`, then switch to `type=direct` with `direct.consumers-per-queue=2`. Ensure custom factories from earlier examples do not shadow the default Boot configuration; inspect which bean the endpoint uses.

**Exercise 5 — Prefetch and unacked.** Have the handler simulate bounded slow work (e.g., calling a test service). Test prefetch values of 1 and 20 while holding other variables constant. Observe `messages_unacknowledged`, latency, and throughput; do not assume higher prefetch is automatically better.

**Exercise 6 — Manual ACK and redelivery.** Run only `ManualDirectConsumer` instead of `DirectJobConsumer`, sending valid and invalid messages. Observe ACK/reject. In a test broker, simulate a connection drop after the service writes to the DB but before ACK, and verify that the message can redeliver and requires idempotency.

**Exercise 7 — DLQ for permanent errors.** Add a dead-letter exchange, DLQ, and binding in the test environment. Set `defaultRequeueRejected(false)`, make the listener throw an unrecoverable data error, and observe the message arriving in the DLQ. Repeat without a DLX to explain why not requeueing does not guarantee safe retention.

**Exercise 8 — Lifecycle.** Set `autoStartup="false"` on a test listener with its own `id`, and use `RabbitListenerEndpointRegistry` to start/stop it. Observe consumer count and backlog. Distinguish stopping a container from deleting a queue.

**Exercise 9 — Controlled benchmark.** Using the same message count, payload, processing logic, and prefetch, run Simple and Direct sequentially **on a single queue** in separate test sessions. Record throughput, P95/P99 latency, threads, channel count, unacked count, and error count; explain results from data rather than the name "Direct."

## 15. Self-Assessment

1. **Which container does `SimpleRabbitListenerContainerFactory` create?** `SimpleMessageListenerContainer`, abbreviated SMLC.
2. **Which container does `DirectRabbitListenerContainerFactory` create?** `DirectMessageListenerContainer`, abbreviated DMLC.
3. **Does `@RabbitListener` open connections/consumers itself without a factory?** No. The annotation is processed by infrastructure to create a container from a `RabbitListenerContainerFactory`.
4. **What does Simple `concurrency="2-5"` mean?** SMLC maintains between 2 and at most 5 container consumers, scaling via its scaling mechanism when conditions are met.
5. **What does Direct `concurrency="2"` mean if the endpoint listens to three queues?** Two consumers per queue, totaling roughly six consumers during normal operation.
6. **Does Direct support `concurrency="2-5"` like Simple?** Not with min–max semantics; use a single integer for `consumersPerQueue`.
7. **Is Spring's AUTO ACK the same as RabbitMQ's no-ack?** No. The Spring container ACKs after successful processing; `NONE` is broker no-ack.
8. **Does higher prefetch always make handlers process faster?** No. It limits how many unacked deliveries are sent ahead and can increase memory/unacked pressure.
9. **Does setting `defaultRequeueRejected(false)` automatically create a DLQ?** No. The queue requires matching DLX/DLQ topology to retain rejected messages.
10. **Does an endpoint listening to two queues have the same consumer count on SMLC and DMLC when both set concurrency=2?** Not necessarily. Simple configures consumers for the container; Direct configures consumers per queue.
11. **Can listeners be managed by ID?** Yes. Use `RabbitListenerEndpointRegistry` and the `@RabbitListener` ID.
12. **Does Simple or Direct guarantee business-level exactly-once processing?** No. You need publisher confirms, consumer ACKs, retry/DLQ, and idempotent processing.
13. **Do two listeners on the same queue both receive a copy of every message?** No. They are competing consumers; to notify two groups independently, use two queues/bindings.
14. **Why shouldn't you choose Direct solely because of its name?** Because thread trade-offs, per-queue consumer count, prefetch, and downstream load matter more; benchmark against your workload.

**Key takeaway:** `SimpleRabbitListenerContainerFactory` creates **SMLC**, suited when you want consumer tasks and scaling within `concurrentConsumers`–`maxConcurrentConsumers`. `DirectRabbitListenerContainerFactory` creates **DMLC**, receiving deliveries more directly via RabbitMQ client callbacks and configuring `consumersPerQueue`. Whichever type you pick, **exchange/binding/queue** determines routing, **prefetch + ACK** determines reception behavior, and **retry/DLQ + idempotency + observability** determines operational reliability.

### References

- Spring AMQP Reference — [Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html).
- Spring AMQP Reference — [Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html).
- Spring AMQP Reference — [Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html).
- Spring AMQP Reference — [Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html).
- Spring Boot Reference — [RabbitMQ / AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html).
- RabbitMQ — [Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch).
- RabbitMQ — [Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms).
