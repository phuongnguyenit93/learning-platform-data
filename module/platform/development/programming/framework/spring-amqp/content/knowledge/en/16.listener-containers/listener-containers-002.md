# SimpleMessageListenerContainer and Dedicated Consumer Processing Threads

When a `@RabbitListener` method receives a message from RabbitMQ, who actually invokes that method: the **RabbitMQ Java client I/O thread**, or a **Spring application thread**? With **`SimpleMessageListenerContainer` (SMLC)**, the key answer is: Spring AMQP passes message deliveries from the client through an internal queue, then uses a **task running on a `TaskExecutor`** to invoke the listener. Each SMLC consumer has a long-running processing task; these tasks can run concurrently on threads supplied by the executor.

This design decouples application work from the RabbitMQ client's delivery thread, but also introduces boundaries you must understand: **consumer count**, **executor thread count**, **prefetch**, **ACK/NACK**, message buffering, shutdown, and error handling. Increasing concurrency improperly can cause the broker to deliver many messages faster than the application can process them, or prevent the container from starting additional consumers because the executor runs out of threads.

This article belongs to the **Listener container** chapter of the **SPRING_AMQP** module. We will use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings for hands-on practice, then connect them to delivery acknowledgements, retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the role of `SimpleMessageListenerContainer` and the path of a message from the RabbitMQ client to `@RabbitListener`.
2. Distinguish between the **RabbitMQ client delivery-receiving thread** and the **listener processing thread provided by `TaskExecutor`**.
3. Explain the relationship between `concurrentConsumers`, `maxConcurrentConsumers`, executor threads, and `prefetchCount`.
4. Compare SMLC with `DirectMessageListenerContainer` (DMLC) at the threading-model and concurrency-configuration levels.
5. Configure SMLC in Spring Boot using `spring.rabbitmq.listener.simple.*` and a custom `SimpleRabbitListenerContainerFactory`.
6. Use logs, RabbitMQ Management, and `RabbitListenerEndpointRegistry` to identify which thread a consumer is running on.
7. Choose safer ACK, requeue, DLQ, retry, and shutdown settings for business-processing listeners.

## 2. What Is a Listener Container?

`@RabbitListener` is an **endpoint declaration**; a listener container is the component that actually creates consumers on the broker, receives messages, and orchestrates handler invocation. In Spring AMQP, two common container types are:

- **`SimpleMessageListenerContainer`**: receives deliveries from the RabbitMQ client into an internal queue, after which a **consumer task** on the executor pulls messages and invokes the listener.
- **`DirectMessageListenerContainer`**: invokes the listener more directly on the RabbitMQ client's dispatch thread; has a different concurrency and operational model.

The word "simple" **does not mean the container uses only a single thread**. SMLC can run multiple concurrent consumers, dynamically scale consumer counts within configured bounds, and support acknowledgements, error handling, converters, and many other Spring AMQP features.

### Participating Components

| Component | Responsibility | Key point to remember |
|---|---|---|
| `RabbitTemplate` | Producer sends publications to an exchange | Not a consumer; finishing send does not mean the listener has processed it |
| Exchange / binding / queue | RabbitMQ routes and stores messages awaiting consumption | SMLC does not alter the routing key of an already published message |
| RabbitMQ Java client | Manages AMQP connection/channel and callbacks when broker delivers messages | Client threads should not be tied up by slow business work |
| `SimpleMessageListenerContainer` | Creates/monitors consumers, dispatches work to handlers, handles ACK/reject and recovery | The container doing the operational work |
| `TaskExecutor` | Provides threads to execute **consumer tasks** | Must have enough capacity for the configured number of consumers |
| `MessageListener` / `@RabbitListener` | Converts body and invokes business code | Can run concurrently across multiple consumers |
| `RabbitListenerEndpointRegistry` | Manages containers created from annotations and their lifecycles | Look up by `@RabbitListener` `id` |

## 3. Why Does SMLC Have Dedicated Processing Threads?

### 3.1. Data Flow and Execution Flow

The RabbitMQ Java client reads AMQP data from the broker and invokes the delivery callback. With SMLC, that callback **does not directly execute the entire business handler**. The delivery is handed off via an **internal queue** to a Spring consumer task running on the `TaskExecutor`. That task retrieves the message, performs data conversion, invokes the listener, and handles ACK/reject according to the chosen mode.

~~~mermaid
flowchart LR
    subgraph B["RabbitMQ broker"]
        Q["Queue<br/>demo.container.orders"]
    end
    subgraph J["RabbitMQ Java client"]
        C["Client connection/channel<br/>delivery callback"]
    end
    subgraph S["SimpleMessageListenerContainer"]
        I["Internal queue<br/>for deliveries"]
        E["TaskExecutor"]
        T1["Consumer task 1<br/>application thread"]
        T2["Consumer task 2<br/>application thread"]
        L["@RabbitListener<br/>business code"]
        E --> T1
        E --> T2
        T1 --> L
        T2 --> L
    end
    Q -->|"basic.deliver"| C
    C --> I
    I --> T1
    I --> T2
~~~

The diagram above is conceptual: **each consumer has its own delivery path, its own AMQP channel, and its corresponding processing task**; do not interpret it as all consumers sharing literally one single internal queue. SMLC maintains buffering and handoff mechanisms from the client callback to each consumer's task.

### 3.2. One Long-Running Processing Task per Consumer

Typically, SMLC creates **one consumer task for each started consumer**. The task runs continuously, takes the next delivery, invokes the listener, and handles acknowledgement. `TaskExecutor` supplies the thread to run that task.

Example:

~~~text
SMLC: concurrentConsumers=2, maxConcurrentConsumers=4

Initially:
  Consumer A -> Task A -> thread "smlc-orders-1" -> listener
  Consumer B -> Task B -> thread "smlc-orders-2" -> listener

When SMLC scales up to 4 consumers:
  Consumer C -> Task C -> thread "smlc-orders-3" -> listener
  Consumer D -> Task D -> thread "smlc-orders-4" -> listener
~~~

This illustrates **one long-running task per active consumer**, not a guarantee of permanent thread names or mappings across reconnects/restarts. When a consumer fails and is recreated, the thread or consumer tag may change. If an executor is shared across multiple containers, all consumer tasks can compete for thread capacity from the same executor.

**Do not interpret "one thread per consumer" as "a new thread per message."** A consumer task normally processes **many messages sequentially**; the number of threads needed depends on concurrent consumer count, not directly on the number of messages in the queue.

### 3.3. What Thread Separation Gives You and What It Costs

**Benefits:**

- The RabbitMQ client's dispatch thread does not directly run every slow database call, HTTP call, or business operation.
- The application controls listener resources through a dedicated `TaskExecutor`.
- A consumer group can scale concurrency up or down per SMLC's strategy without spawning a new thread per message.
- Executor threads can be named to track logs and distinguish processing groups.

**Trade-offs:**

- There is a handoff step through an internal queue, requiring memory and coordination overhead.
- Deliveries can sit buffered or in-progress while **unacknowledged (unacked)**.
- An under-provisioned executor can bottleneck consumer startup or scaling.
- When doing asynchronous work outside the listener, the timing of method return and ACK must be explicitly designed; **never assume `AUTO` will wait for a background job you spawned yourself**.

## 4. Distinguishing SMLC from DirectMessageListenerContainer

`DirectMessageListenerContainer` (DMLC) is an alternative choice. The main architectural difference lies in **the path from the client callback to the listener**.

| Aspect | `SimpleMessageListenerContainer` | `DirectMessageListenerContainer` |
|---|---|---|
| Thread invoking listener | Consumer task on Spring's `TaskExecutor` | Listener is invoked on the RabbitMQ Java client's dispatch thread |
| Message handoff | Via an internal queue before the handler runs | No SMLC-style handoff step to the handler |
| Typical concurrency unit | `concurrentConsumers` and `maxConcurrentConsumers` | `consumersPerQueue` (consumers per queue) |
| Dynamic consumer scaling by load | Has scaling mechanisms within configured bounds | Does not use the same `concurrentConsumers` scaling algorithm as SMLC |
| Executor threads | Needs enough threads for running consumer tasks | Requires understanding and sizing the RabbitMQ client's thread capacity |
| When to consider | Need isolation between client dispatch and business code; want SMLC dynamic consumer scaling | Want a direct invocation model reducing handoff; measured and understand client concurrency |

**DMLC is not automatically faster in every application**, nor is SMLC automatically better. If business processing mainly waits on databases or HTTP, you must consider DB connection counts, latency, `prefetch`, backpressure strategies, and broker limits. Do not decide based solely on the container name or a benchmark that does not reflect real workload.

In Spring Boot, the property `spring.rabbitmq.listener.type=simple` or `direct` determines the default container factory type. Both types have **distinct property groups**; for instance, `spring.rabbitmq.listener.simple.concurrency` is not how you configure `consumersPerQueue` on a direct container.

## 5. Three Limits That Determine Throughput: Consumers, Threads, Prefetch

### 5.1. Active Consumer Count

SMLC supports:

- `concurrentConsumers`: baseline number of consumers to run.
- `maxConcurrentConsumers`: maximum scaling limit when dynamic concurrency scaling is enabled.

In Java:

~~~java
factory.setConcurrentConsumers(2);
factory.setMaxConcurrentConsumers(4);
~~~

When consumer count can scale dynamically, SMLC bases it on **consumer activity over message-receiving intervals**, subject to consecutive-interval thresholds and minimum intervals between changes. This is **not instant autoscaling based on queue depth**. If a listener only runs for a few seconds or traffic spikes briefly, the actual consumer count may remain at the baseline.

Advanced parameters on the container such as active/idle cycles, `startConsumerMinInterval`, `stopConsumerMinInterval`, and `receiveTimeout` affect this behavior. Tune them only after observing workload and understanding lifecycle; do not shorten every interval just to see consumers scale quickly in a demo.

### 5.2. TaskExecutor Capacity

If SMLC can run **4 consumers** but the executor only has **2 threads available to sustain tasks**, the container may be unable to run the intended number of consumers; delayed thread acquisition or task rejections produce confusing symptoms.

A practical rule: **ensure the executor has enough capacity for the maximum consumers across all sharing containers**, and leave headroom for auxiliary tasks if the executor is shared elsewhere. If you assign a dedicated executor to a listener factory, sum the concurrency of **every container using that factory**, not just one listener.

`ThreadPoolTaskExecutor` has `corePoolSize`, `maxPoolSize`, and `queueCapacity`. In particular, an executor with a **large task queue** can make consumer tasks wait in the queue instead of getting threads immediately, causing `maxConcurrentConsumers` not to reflect actual concurrency. For **long-running** consumer tasks, avoid using an executor configuration meant for very short tasks without evaluating it first.

### 5.3. Prefetch and Unacknowledged Message Count

`prefetchCount` limits how many deliveries the broker can send to a consumer before receiving an ACK, according to the applied QoS. Example:

~~~text
4 active consumers × prefetch=5
  → up to roughly 20 messages can be in-flight/unacknowledged
    for that consumer group (absent other limits).
~~~

This is a **potential in-flight limit**, not meaning exactly 20 messages are concurrently executing on CPU. Unacknowledged deliveries may be buffered or waiting for the consumer task to process them. `prefetch=5` **does not create 5 extra threads per consumer**.

| Adjustment | Common effect | Risk when set too high |
|---|---|---|
| Increase `concurrentConsumers` | Adds consumer tasks/threads and AMQP channels | CPU, DB connection, lock, and channel contention |
| Increase `maxConcurrentConsumers` | Allows SMLC to scale consumers when conditions are met | Executor thread exhaustion; sudden background load spikes |
| Increase `prefetchCount` | Each consumer can buffer more deliveries ahead | Many Unacked messages, unfair distribution, higher memory usage |
| Increase executor threads | Provides capacity to run more consumer tasks | Too many threads, context switching, memory overhead |

**Do not use the formula `concurrency × prefetch` as the number of orders committing in the database.** A listener normally processes one callback sequentially per consumer task; actual transaction concurrency depends on business code.

## 6. Spring Boot: Simple SMLC Configuration

### 6.1. Preparing RabbitMQ

In a local environment you can launch a broker with the management UI:

~~~bash
docker run -d --name rabbitmq-smlc-lab -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 -e RABBITMQ_DEFAULT_USER=lab -e RABBITMQ_DEFAULT_PASS=lab123456 rabbitmq:4-management
~~~

RabbitMQ Management is typically at `http://localhost:15672`. The `lab/lab123456` credentials are for local personal testing only; never hardcode real credentials into production source code, never expose the management port publicly, and use TLS with least-privilege vhost permissions when deploying.

### 6.2. Dependencies

In a Spring Boot project with an appropriate parent or BOM, add:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~

The examples below use Java 17+ and common Spring Boot 3.x / Spring AMQP 3.x APIs. Do not pin starter versions manually in a project already managed by dependency management; choose compatible versions.

### 6.3. `application.yml` for a Simple Listener

~~~yaml
server:
  port: 8080

spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
        acknowledge-mode: auto
        default-requeue-rejected: false
~~~

Key meanings:

| Property | Meaning |
|---|---|
| `listener.type: simple` | Selects `SimpleRabbitListenerContainerFactory` for default listeners |
| `listener.simple.concurrency: 2` | Initializes the baseline number of consumers for the container |
| `listener.simple.max-concurrency: 4` | Allows scaling up to 4 consumers when conditions are met |
| `listener.simple.prefetch: 5` | Limits unacknowledged deliveries per corresponding QoS, not thread count |
| `listener.simple.acknowledge-mode: auto` | Spring container ACKs when the handler succeeds |
| `listener.simple.default-requeue-rejected: false` | For processing errors leading to normal rejection, do not requeue by default |

**Warning:** `default-requeue-rejected: false` in this lab helps avoid bad-data loops, but for transient database/network errors, you need bounded retries with backoff or an appropriate DLQ strategy before using this setting in production.

If no custom factory is declared, Spring Boot typically auto-creates `rabbitListenerContainerFactory` for `@RabbitListener` with `listener.simple.*` properties. The next section builds a **custom factory** so learners can observe executor threads. In an application with multiple listeners, do not assume every listener will use this custom factory: you must specify the right `containerFactory` bean.

## 7. Lab Topology: Exchange, Queue, Binding, and DLQ

We use a direct exchange `demo.container.events`, routing key `order.created`, and queue `demo.container.orders`. For messages rejected without requeue, the queue is configured to dead-letter to `demo.container.dlx` and then to `demo.container.dlq`.

~~~mermaid
flowchart LR
    P["RabbitTemplate"] --> X["demo.container.events<br/>direct exchange"]
    X -->|"order.created"| Q["demo.container.orders"]
    Q --> S["SimpleMessageListenerContainer<br/>@RabbitListener"]
    Q -.->|"reject / nack, requeue=false"| DX["demo.container.dlx"]
    DX -.->|"order.dead"| D["demo.container.dlq"]
~~~

Java configuration:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ContainerLabTopology {

    @Bean
    DirectExchange containerEvents() {
        return new DirectExchange("demo.container.events", true, false);
    }

    @Bean
    DirectExchange containerDlx() {
        return new DirectExchange("demo.container.dlx", true, false);
    }

    @Bean
    Queue containerOrders() {
        return QueueBuilder.durable("demo.container.orders")
                .deadLetterExchange("demo.container.dlx")
                .deadLetterRoutingKey("order.dead")
                .build();
    }

    @Bean
    Queue containerDlq() {
        return QueueBuilder.durable("demo.container.dlq").build();
    }

    @Bean
    Binding ordersBinding(Queue containerOrders,
                          DirectExchange containerEvents) {
        return BindingBuilder.bind(containerOrders)
                .to(containerEvents)
                .with("order.created");
    }

    @Bean
    Binding dlqBinding(Queue containerDlq,
                       DirectExchange containerDlx) {
        return BindingBuilder.bind(containerDlq)
                .to(containerDlx)
                .with("order.dead");
    }
}
~~~

When Spring Boot has an appropriately auto-configured `RabbitAdmin`, the `Queue`, `DirectExchange`, and `Binding` beans are typically declared on the broker upon connection. If a queue already exists with different arguments, the broker can return `PRECONDITION_FAILED - inequivalent arg`; never delete a queue holding data to "fix" it without a migration plan.

## 8. Custom Factory: Actively Provisioning Threads for Consumer Tasks

To make logs clearly reflect the threading model, create a `ThreadPoolTaskExecutor` with the prefix `smlc-orders-`, then attach it to a `SimpleRabbitListenerContainerFactory`.

In Spring Boot 3.x, `SimpleRabbitListenerContainerFactoryConfigurer` helps **inherit Boot settings** before overriding specific properties for the lab:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ContainerLabListenerConfig {

    @Bean("ordersListenerExecutor")
    ThreadPoolTaskExecutor ordersListenerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("smlc-orders-");
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(0);
        return executor;
    }

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            @Qualifier("ordersListenerExecutor") TaskExecutor executor) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Apply Boot settings before intentional overrides.
        configurer.configure(factory, connectionFactory);
        factory.setTaskExecutor(executor);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(5);
        return factory;
    }
}
~~~

**Explanation:**

1. `ordersListenerExecutor` supplies threads to execute consumer tasks, named for easy identification in logs.
2. `setCorePoolSize(4)` and `setMaxPoolSize(8)` allocate headroom for **one listener container** with up to 4 consumers in the lab; it does not mean 8 consumers appear automatically.
3. `queueCapacity=0` avoids long-lived consumer tasks sitting queued in the executor instead of receiving a thread; if max threads are exceeded, the executor can still reject tasks. Re-check sizing when adding other listeners sharing the executor.
4. `configurer.configure(...)` ensures the factory receives appropriate Spring Boot settings. Do not just `new` a factory and set `ConnectionFactory` if you rely on Boot converters, retries, timeouts, and other properties.
5. `ordersListenerFactory` **does not replace** the default `rabbitListenerContainerFactory`. Listeners wanting to use it must explicitly specify `containerFactory = "ordersListenerFactory"`.

**If multiple listener containers share the same factory/executor**, total maximum consumer tasks can exceed 4. You must then sum **total concurrency** and check thread, RabbitMQ channel, and DB connection limits; the demo numbers will no longer suffice.

### Creating SMLC Directly Without Annotations

Spring AMQP also lets developers create a `SimpleMessageListenerContainer` as a bean and attach a `MessageListener` directly:

~~~java
// Condensed example: use in an ALTERNATIVE configuration, do not run concurrently
// with @RabbitListener on the same queue when testing each approach separately.
SimpleMessageListenerContainer container =
        new SimpleMessageListenerContainer(connectionFactory);
container.setQueueNames("demo.container.orders");
container.setConcurrentConsumers(2);
container.setMaxConcurrentConsumers(4);
container.setPrefetchCount(5);
container.setTaskExecutor(ordersExecutor);
container.setMessageListener(message -> {
    // This is a listener using raw AMQP Message.
    System.out.println("Received message, thread="
            + Thread.currentThread().getName());
});
~~~

This is an **illustrative configuration**, where `connectionFactory` and `ordersExecutor` are objects supplied from beans/DI. If you register the container in the Spring context as a lifecycle-managed bean, Spring will start/stop it according to the appropriate lifecycle. Never create an unreferenced SMLC and forget to register/manage its lifecycle, and do not run a direct SMLC alongside a `@RabbitListener` on the same queue if you want all messages routed through a single handler.

## 9. Listener Logging Thread, Consumer Tag, and Delivery Tag

When the annotation specifies `ordersListenerFactory`, Spring AMQP uses that factory to create an SMLC for the endpoint:

~~~java
import java.nio.charset.StandardCharsets;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersContainerListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrdersContainerListener.class);

    @RabbitListener(
            id = "ordersContainerListener",
            queues = "demo.container.orders",
            containerFactory = "ordersListenerFactory")
    public void receive(Message message) throws InterruptedException {
        MessageProperties p = message.getMessageProperties();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        log.info(
                "START orderId={} msgId={} thread={} consumerTag={} "
                        + "deliveryTag={} redelivered={}",
                orderId,
                p.getMessageId(),
                Thread.currentThread().getName(),
                p.getConsumerTag(),
                p.getDeliveryTag(),
                p.isRedelivered());

        // Only for observing concurrency in the lab.
        Thread.sleep(350);

        if (orderId.startsWith("BAD-")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid order data: " + orderId);
        }

        // Production: commit idempotent business work before ACK.
        log.info("DONE orderId={} thread={}",
                orderId, Thread.currentThread().getName());
    }
}
~~~

With the listener container's `AcknowledgeMode.AUTO`, when the method finishes normally the container ACKs the corresponding delivery. If it throws `AmqpRejectAndDontRequeueException`, the container takes the **reject/nack without requeue** path and, with the declared lab topology, the message can be routed to the DLQ.

`Thread.sleep(350)` **only simulates slow work** for observation purposes, not a performance optimization technique or production pattern. If the thread is interrupted during shutdown, the listener may fail; shutdown/retry behavior must be handled by design. In real systems, replace it with business logic featuring validation, timeouts, transactions, and idempotency.

With multiple consumers, logs will show interleaved messages on threads named `smlc-orders-...`. **There is no guarantee that one order will always go to the same consumer/thread**, especially across reconnects or scaling. `consumerTag` identifies the subscription, and `deliveryTag` only identifies a delivery on its AMQP channel; **never use either field as an event ID**.

## 10. Producer Generating Load with RabbitTemplate

To observe multiple consumers processing concurrently, create an HTTP endpoint that publishes order events. The example caps the batch size to prevent accidentally flooding the queue:

~~~java
import java.util.Map;
import java.util.UUID;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/orders")
public class ContainerLabPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ContainerLabPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostMapping("/batch")
    public ResponseEntity<Map<String, Object>> batch(
            @RequestParam(defaultValue = "12") int count,
            @RequestParam(defaultValue = "false") boolean includeBad) {

        if (count < 1 || count > 50) {
            return ResponseEntity.badRequest()
                    .body(Map.of("error", "count must be between 1 and 50"));
        }

        for (int i = 0; i < count; i++) {
            String orderId = (includeBad && i == 0 ? "BAD-" : "ORD-")
                    + UUID.randomUUID();
            String eventId = UUID.randomUUID().toString();

            rabbitTemplate.convertAndSend(
                    "demo.container.events",
                    "order.created",
                    orderId,
                    message -> {
                        message.getMessageProperties().setMessageId(eventId);
                        message.getMessageProperties()
                                .setHeader("eventId", eventId);
                        message.getMessageProperties()
                                .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    });
        }

        return ResponseEntity.accepted().body(
                Map.of("submitted", count, "includeBad", includeBad));
    }
}
~~~

`202 Accepted` in the demo only indicates that the HTTP handler invoked the publish calls without encountering a synchronous error. It **does not confirm** that the broker ACKed all publications or that listeners have finished processing them. When business logic needs to know which messages the broker accepted, use **correlated publisher confirms**, and **publisher returns** when unroutable publications must be detected.

If the `demo.container.events` exchange does not exist, or the binding is wrong, publishing may fail or messages may not reach the intended queue. Always inspect topology in RabbitMQ Management rather than looking only at the HTTP response.

## 11. Running Tests and Observing Dedicated Consumer Threads

### 11.1. Sending Valid Load

Start RabbitMQ and Spring Boot with the declared beans, then send:

~~~bash
curl -X POST "http://localhost:8080/demo/orders/batch?count=20"
~~~

On Windows PowerShell, use `curl.exe` if `curl` is an alias that does not accept the syntax above.

Logs may look similar to:

~~~text
smlc-orders-1 START orderId=ORD-... consumerTag=amq.ctag-... deliveryTag=1
smlc-orders-2 START orderId=ORD-... consumerTag=amq.ctag-... deliveryTag=1
smlc-orders-1 DONE  orderId=ORD-...
smlc-orders-2 DONE  orderId=ORD-...
smlc-orders-1 START orderId=ORD-... consumerTag=amq.ctag-... deliveryTag=2
~~~

The `deliveryTag` values and consumer names here are **examples only**. Having `deliveryTag=1` on two channels is valid because each channel maintains its own tag sequence. Consumer count can scale up or down depending on runtime conditions; do not conclude the configuration is broken merely because a short batch does not immediately scale from 2 to 4.

### 11.2. Producing a Failing Message and Observing the DLQ

~~~bash
curl -X POST "http://localhost:8080/demo/orders/batch?count=3&includeBad=true"
~~~

The message whose body starts with `BAD-` will cause the listener to throw `AmqpRejectAndDontRequeueException`. With an active DLX and binding, the failing message can move from `demo.container.orders` to `demo.container.dlq`. The remaining two valid messages can be processed and ACKed.

**Note:** a listener throwing an error **does not** directly trigger a publisher return. Publisher returns belong to the **producer failing to route to a queue**; the DLQ belongs to the path where a message **entered a queue and was later dead-lettered** due to rejection, TTL, queue limits, or corresponding policies.

### 11.3. Using Management to Distinguish States

In RabbitMQ Management, open **Queues and Streams** (or **Queues** depending on the UI) and select `demo.container.orders`:

| Metric | Meaning | How to use |
|---|---|---|
| `Consumers` | Number of consumers registered on the queue | Observe actual scale-up/scale-down count |
| `Ready` | Messages waiting to be delivered | Increases when producer outpaces delivery/consumption rate |
| `Unacked` | Messages delivered by broker but not yet acknowledged | Can rise up to concurrency × prefetch |
| Deliver / Ack rate | Delivery and acknowledgement throughput | Compare before and after changing concurrency |
| Connections / Channels | AMQP connections/channels | Check how many consumers/channels are open |
| `demo.container.dlq` | Dead-lettered messages | Inspect non-requeued rejections and failure reasons |

**Management does not show the exact application thread pool.** To see which thread executes the listener, check thread names in logs, executor thread dumps/metrics, and `RabbitListenerEndpointRegistry`. An existing channel on the broker does not mean there is always exactly one Java thread permanently dedicated to it.

### 11.4. Checking Container Status with the Registry

For a listener with `id="ordersContainerListener"`, you can inspect it from a Spring bean:

~~~java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.stereotype.Component;

@Component
public class OrdersContainerInspector {
    private final RabbitListenerEndpointRegistry registry;

    public OrdersContainerInspector(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public boolean isRunning() {
        MessageListenerContainer container =
                registry.getListenerContainer("ordersContainerListener");
        return container != null && container.isRunning();
    }
}
~~~

`RabbitListenerEndpointRegistry` manages containers created via annotations. When a container is declared directly as a `@Bean` instead of created from `@RabbitListener`, lifecycle and lookup behave differently; do not assume every container bean lives in the same registry.

## 12. ACK, NACK, and Error Paths Do Not Depend on Thread Names

A consumer task on a custom executor must still honor the acknowledgement contract. **Dedicated threads do not replace ACK**, nor do they make processing automatically exactly-once.

### ACK Modes

| Mode | Behavior | Risk / usage |
|---|---|---|
| Spring `AUTO` | Container ACKs after listener succeeds; failures follow error handler/reject/requeue | Usually fits synchronous processing inside the method |
| Spring `MANUAL` | Application code ACKs/NACKs the delivery on the right `Channel` | Used when explicit control over ACK timing is needed |
| Spring `NONE` | RabbitMQ auto-acks on delivery; broker does not wait for listener result | Risks message loss if consumer dies mid-processing |

Spring's `AcknowledgeMode.AUTO` is **different** from RabbitMQ client `autoAck=true`; it aligns with container-managed consumer acknowledgements.

### Alternative Example: Manual ACK on SMLC

If you want manual ACK, **replace the listener in section 9** with an equivalent listener below instead of running both on the same queue:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;

import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrdersListener {

    @RabbitListener(
            queues = "demo.container.orders",
            containerFactory = "ordersListenerFactory",
            ackMode = "MANUAL")
    public void receive(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties().getDeliveryTag();
        String orderId = new String(
                message.getBody(), StandardCharsets.UTF_8);

        if (orderId.isBlank()) {
            channel.basicReject(tag, false); // Do not requeue.
            return;
        }

        // Production: perform idempotent work and commit appropriately before ACK.
        channel.basicAck(tag, false);
    }
}
~~~

**Only ACK/NACK on that specific delivery's channel.** `deliveryTag` is scoped to a channel; never pass a tag to another channel to acknowledge. Double-ACKing or ACKing on the wrong channel can cause RabbitMQ to close the channel with `unknown delivery tag`. Especially avoid uncontrolled use of `multiple=true` when multiple unacked deliveries exist.

For listeners using `AUTO`, **do not manually call `basicAck`** for the same delivery; otherwise, the container may ACK again and trigger an error. If a listener launches a background task and returns immediately, `AUTO` may ACK **before the background task completes**. For proper asynchronous handling, use an async listener mechanism supported by your Spring AMQP version or carefully manage manual ACK lifecycles, timeouts, and errors; do not merely call `CompletableFuture.runAsync(...)` and return.

### Retry and Dead-Lettering

- **Permanent data errors:** typically reject without requeue and route to a DLQ for investigation; avoid hot loops.
- **Transient errors:** retry with backoff, bounded attempt counts, logs/metrics, and a DLQ fallback when limits are exceeded.
- **Connection lost before ACK:** the broker may redeliver; business code requires **idempotency**.
- **Publisher received confirm ACK:** does not mean the consumer has finished processing; publisher confirms and consumer acknowledgements belong to separate stages.

SMLC manages channels and threads for listeners, but **does not** automatically create an atomic transaction between RabbitMQ and a database. When business logic both writes to a DB and emits events, consider a transactional outbox on the producer, idempotent consumers, and sound recovery mechanisms.

## 13. Shutdown, Recovery, and In-Flight Messages

### 13.1. Stopping a Container Is More Than Stopping a Thread

SMLC manages active consumers, channels, executor tasks, and unacknowledged deliveries. When stopping, the container attempts to close consumers cleanly and allow in-flight work to finish per shutdown configuration. If the **timeout expires**, channels/connections may be closed and unacknowledged deliveries will be redelivered by the broker.

Spring AMQP provides settings related to graceful shutdown (such as `shutdownTimeout` and force-close handling). Exact semantics depend on version and configuration. Do not assume `stop()` waits indefinitely until every DB transaction completes.

**Operational rule:** handle interruptions safely, preserve business IDs for deduplication, track in-flight tasks, and monitor `Ready/Unacked` after restarts. Never kill threads arbitrarily or close channels abruptly while business transactions are in an unknown state.

### 13.2. Recovery When RabbitMQ or Consumers Fail

When the broker briefly disconnects or a consumer is cancelled, the listener container typically attempts to **recover the consumer** via Spring AMQP's management mechanism. Consumer tags, channels, and threads may change after recovery. Already delivered but unacknowledged messages may be redelivered.

`redelivered=true` is a diagnostic signal, **not a retry counter** and not proof of whether business side effects occurred. Conversely, `redelivered=false` does not guarantee the producer never sent the event twice. Use stable `eventId`s and durable idempotency checks.

### 13.3. Backpressure Does Not Live Only in the Queue

SMLC can experience pressure at multiple layers:

~~~text
Producer publishes quickly
    ↓
RabbitMQ queue Ready grows
    ↓
Broker delivers to consumer (prefetch)
    ↓
Unacked / SMLC internal consumer buffer grows
    ↓
TaskExecutor processes business logic
    ↓
Slow database, HTTP, or external service
~~~

Adding consumers may **shift the bottleneck** to the database or downstream service rather than eliminating it. If the DB only has 5 usable connections, spinning up 20 concurrent consumers will not necessarily help. Measure end-to-end latency, error rates, and capacity, not just thread counts.

## 14. Common Issues and How to Diagnose Them

| Symptom | Causes to check | Resolution |
|---|---|---|
| `@RabbitListener` receives no messages | Wrong queue/exchange/binding/vhost; consumer not registered | Inspect topology, Consumers count, logs, and listener registry |
| Configured `max-concurrency=4` but only 2 consumers appear | SMLC dynamic scaling conditions not met; load burst too short | Observe under sustained load; check active/idle triggers and executor |
| Threads show default names without `smlc-orders-` | Listener uses another factory or custom executor was not attached | Verify `containerFactory="ordersListenerFactory"` and actual beans |
| Executor reports rejected tasks / container fails to start enough consumers | Thread pool too small, shared executor, or shutting down | Sum total consumer tasks, adjust capacity, isolate workloads |
| High `Unacked` but low CPU | Large prefetch; listener waiting on DB/I/O or deliveries buffered | Check thread dumps, downstream latency, prefetch |
| `Ready` grows continuously | Producer faster than consumer or consumers not running | Check ACK/deliver rate, DB, and concurrency |
| Messages processed repeatedly after restart | Unacked deliveries redelivered or producer sent duplicates | Idempotency via `eventId` and business transactions |
| Channel closed with `unknown delivery tag` | Double ACK, wrong channel ACK, mixing `AUTO` and `MANUAL` | Fix ACK semantics, use matching tag and channel |
| Failing messages redelivered continuously | Default requeue or unbounded retry | Add backoff, bounded retries, DLQ, error classification |
| Messages go straight to DLQ on transient network glitch | Reject without requeue applied to every exception | Design separate transient retry, inspect error handler |
| Listener thread slow or hung | Blocking I/O without timeout, locks, deadlock | Configure timeouts, inspect thread dumps, avoid long locks |
| `listener.simple.*` settings have no effect | Listener uses custom factory bypassing configurer, or direct container is active | Identify active container/factory type, apply matching properties |

## 15. Self-Practice Exercises

**Exercise A — Identify dedicated threads.** Run the lab and publish 20 valid orders. Group logs by `consumerTag` and `thread`. Explain why `smlc-orders-*` threads belong to the application's executor while messages physically arrive from the broker via the RabbitMQ client.

**Exercise B — Compare consumer counts.** Configure `concurrency=1` then `concurrency=2`, keeping `prefetch=5` and identical load. Measure processing time, Consumers count, and Unacked level. Do not assume throughput will double if processing is bottlenecked by DB/I/O.

**Exercise C — Vary prefetch.** Run the same workload with `prefetch=1` and `prefetch=20`. Compare Ready/Unacked depth, message distribution across consumers, and memory usage; explain why prefetch does not spawn extra threads.

**Exercise D — Undersized executor.** In an isolated lab environment, limit the executor to fewer threads than max consumers and simulate sustained load. Record container/consumer status, task rejection logs, or thread contention (if triggered), then restore a safe configuration. Never test this against a production RabbitMQ instance.

**Exercise E — Failing messages and DLQ.** Call the endpoint with `includeBad=true`; inspect `demo.container.dlq`. Explain the difference between a **consumer reject** and a **publisher return** when a routing key is wrong.

**Exercise F — Designing a switch to DMLC.** Without rewriting the entire lab: list the parameters you would revisit if switching to `spring.rabbitmq.listener.type=direct`, especially `consumersPerQueue` and the client dispatch threading model, then propose a benchmark with identical load and ACK guarantees.

## 16. Self-Check Questions

**Question 1.** Does `SimpleMessageListenerContainer` invoke `@RabbitListener` directly on the RabbitMQ client delivery thread?

**Answer:** In the SMLC model, deliveries are handed off through an internal queue and the listener is invoked by a **consumer task running on a `TaskExecutor`**. This is a key difference from DMLC.

**Question 2.** Does `concurrentConsumers=4` mean SMLC creates a new thread for each message?

**Answer:** No. Typically there is **one long-running consumer task per consumer**; the task processes many deliveries sequentially on a thread supplied by the executor.

**Question 3.** If `prefetch=20` is set, are 20 threads processing concurrently for one consumer?

**Answer:** No. Prefetch controls the number of deliveries that may remain unacknowledged per consumer/QoS, not the number of listener threads.

**Question 4.** Why can an executor prevent SMLC from reaching its configured concurrency?

**Answer:** Consumer tasks need threads to run; if the executor lacks threads or queues tasks, the actual number of running consumers may fall short of the target count.

**Question 5.** Does Spring `AUTO` wait for a listener-created `CompletableFuture.runAsync(...)` to complete?

**Answer:** You should not assume so. If the listener returns normally before the background work finishes, the container may ACK too early; you need a framework-supported async acknowledgement mechanism or a safe manual ACK design.

**Question 6.** Does SMLC guarantee exactly-once processing when a consumer loses its connection?

**Answer:** No. Unacknowledged deliveries can be redelivered; idempotency and business transactions are still required.

**Question 7.** If a consumer receives a message and rejects it without requeue, did the producer just receive a `basic.return`?

**Answer:** No. Reject/NACK is a **consumer action on a delivery already in a queue**. Publisher return happens **during publishing** when a message cannot be routed to any queue and `mandatory` is appropriately set.

## 17. Key Takeaways

- **SMLC separates RabbitMQ client threads from listener-execution threads** by handing deliveries through an internal queue to **consumer tasks on a `TaskExecutor`**.
- **One consumer typically has one long-running task**, not one new thread per message. Active consumer count depends on dynamic concurrency and executor capacity.
- **`prefetch` limits in-flight deliveries, not thread count**; monitor Ready, Unacked, consumer count, latency, and downstream resources together.
- **SMLC differs from DMLC in its threading model**. Choose container type and settings based on actual workload, not an assumption that "direct is always faster."
- **Dedicated processing threads do not replace reliability**: you still need proper exchanges/queues/bindings, consumer ACKs, publisher confirms/returns, bounded retries, DLQs, idempotency, transactions/outbox, and system monitoring.
