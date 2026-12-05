# Classic queue and usage characteristics

When building an asynchronous system with RabbitMQ and Spring AMQP, the queue type is an architectural decision. The same `RabbitTemplate.convertAndSend(...)` or `@RabbitListener` code can work with multiple queue types, but **how data is stored, fault tolerance when a node stops, message delivery policies, and operational costs** can differ significantly. A **classic queue** is RabbitMQ's traditional queue type, suitable when you want a simple work queue model and accept the availability limitations of a single-node queue.

This lesson belongs to the **Queue Types** chapter of the **SPRING_AMQP** module. The focus is on understanding classic queues, how to declare them from Spring AMQP, and the trade-offs when designing reliable messaging flows across `RabbitTemplate`, `@RabbitListener`, exchanges, bindings, ACKs, retries, dead-lettering, transactions, and observability.

After completing this lesson, you will be able to:

- Explain how a classic queue stores and delivers messages; distinguish between a durable queue and a persistent message.
- Recognize the limitations of a classic queue when the node hosting the queue fails and when the system requires high availability.
- Explicitly declare `x-queue-type=classic` and queue properties using Spring AMQP.
- Build producers, consumers, exchanges, and bindings using classic queues, along with appropriate delivery acknowledgements.
- Use TTL, dead-lettering, priority, and single active consumer in the right scenarios.
- Compare classic queues with quorum queues and streams to choose a design based on practical requirements.

> The examples use Spring Boot with `spring-boot-starter-amqp` and a RabbitMQ version supporting the `classic` queue type. Specific features and limits vary by broker version; in particular, **classic queue mirroring and classic queue v1** are legacy technologies removed in the RabbitMQ 4.x generation. Verify your actual RabbitMQ version before applying operational guidance.

## 1. Classic queue in the AMQP messaging flow

A classic queue is a queue on the RabbitMQ broker that receives messages after an exchange successfully routes them and delivers them to consumers. From a Spring AMQP application's perspective, usage is similar to other queue types.

```mermaid
flowchart LR
    P[Spring producer<br/>RabbitTemplate] -->|publish image.resize| X[Direct exchange<br/>jobs.work.x]
    X -->|binding image.resize| Q[(Classic queue<br/>jobs.images.classic.q)]
    Q --> C1[Worker A<br/>@RabbitListener]
    Q --> C2[Worker B<br/>@RabbitListener]
```

In this topology:

1. The producer publishes a message to `jobs.work.x` with the routing key `image.resize`.
2. The direct exchange finds the matching binding key and forwards the message into `jobs.images.classic.q`.
3. The broker delivers the queue's message to a worker that is currently able to receive it.
4. The worker processes it and sends an ACK (via the listener container or manually, depending on the acknowledge mode).
5. If a delivery has not been ACKed and the connection/channel fails, the message may be requeued for redelivery.

If both Worker A and Worker B consume from **the same queue**, they **compete for processing** rather than each receiving a copy. If you want two independent systems to receive the same event, each system needs its own queue and an appropriate binding.

**Key distinguishing characteristic:** A typical classic queue stores its data on **a single RabbitMQ node**, with no mechanism to replicate queue data across nodes like a quorum queue. Running RabbitMQ in a cluster **does not automatically replicate messages in a classic queue**.

## 2. Messages entering, residing in, and leaving a classic queue

### 2.1. Ready and unacknowledged states

Two metrics commonly seen in the RabbitMQ Management UI:

| State | Explanation | What to monitor |
| --- | --- | --- |
| **Ready** | Messages waiting to be delivered to a consumer. | A growing backlog indicates consumption rate is lower than publish rate, or consumers are disrupted. |
| **Unacked** | Messages delivered to a consumer but not yet ACKed. | Can grow when prefetch is high, processing is slow, or a consumer hangs. |
| **Total** | Sum of ready and unacked at the moment of observation. | Does not equal the number of incomplete tasks across the entire system if external operations remain. |

For example, if the broker reports 100 ready messages and 20 unacked messages: 100 messages have not yet been delivered; 20 messages are currently held by consumers without the broker having received processing confirmation. If a consumer is executing an external operation (such as calling a payment service), the success of that operation is not necessarily persisted to RabbitMQ before the ACK.

### 2.2. ACK, NACK, and redelivery

| Scenario | Typical behavior |
| --- | --- |
| Listener returns normally in Spring `AUTO` mode | The listener container sends an ACK after processing completes. |
| Listener throws an exception | The container applies its error handler, retry/requeue/reject according to configuration. |
| Consumer loses connection while holding unacked messages | The broker can return unacked messages to the queue for delivery to another consumer. |
| Consumer uses `MANUAL` | Application code must explicitly ACK/NACK/REJECT with the correct delivery tag and channel. |
| Consumer uses `NONE` | The broker uses auto-ack; messages can be lost after delivery if the consumer crashes before finishing processing. |

**Do not confuse Spring's `AUTO` with the broker's auto-ack:** with `AcknowledgeMode.AUTO`, the Spring listener container still manages manual ACKs at the AMQP level. With `AcknowledgeMode.NONE`, the consumer operates in broker auto-ack mode.

A classic queue can redeliver messages, leading to **duplicate processing**. That is why a system needs idempotency keyed by message ID or business identifier, especially when an action such as sending an email, charging money, or updating data cannot be automatically undone.

### 2.3. Message ordering

RabbitMQ generally enqueues messages in the order received and attempts to deliver them in queue order, but **completion order is not guaranteed** when there are multiple consumers, prefetch, message priority, requeue, retry, or failover.

For example: message A is delivered to Worker 1, which takes a long time, while B is delivered to Worker 2, which finishes quickly. B may complete before A even though A entered the queue earlier. If business rules require per-entity ordering, you must control concurrency, partition data, or use an explicit ordering strategy.

## 3. Durable queue and persistent message are two different concepts

`Durable` is a property of the **queue**, whereas `deliveryMode=PERSISTENT` is a property of the **message**.

| Queue | Message | Meaning |
| --- | --- | --- |
| Non-durable | Transient | Suitable for temporary data that may be lost on broker restart. |
| Durable | Transient | The queue definition can survive a restart; transient messages do not have equivalent durability guarantees. |
| Durable | Persistent | The appropriate choice when messages need to survive restarts, though disk writes, publisher confirms, and system failures still must be considered. |
| Non-durable | Persistent | Marking a message persistent does not turn a non-durable queue into a durable one. |

Durability does not mean a classic queue suddenly has replicas across multiple nodes. If the node hosting a classic queue suffers a severe failure, the queue may be unavailable while that node is offline. If the node's disk data is lost, the messages stored on that node can also be lost.

**Rule of thumb:** If your requirements demand that a queue remain available when a RabbitMQ node goes down, evaluate **quorum queues** instead of assuming that setting `durable=true` on a classic queue in a cluster is enough.

## 4. Declaring a classic queue with `QueueBuilder`

### 4.1. Explicitly specifying the queue type

In a system with multiple queue types, avoid implicitly relying on the vhost/broker **default queue type (DQT)**. The queue type name is set via the `x-queue-type` argument when declaring:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ClassicQueueConfig {
    @Bean
    Queue imageJobsQueue() {
        return QueueBuilder.durable("jobs.images.classic.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }
}
```

Here:

- `durable(...)` creates a queue definition with `durable=true`.
- `withArgument("x-queue-type", "classic")` instructs the broker to declare a classic queue.
- `build()` finishes constructing the Java object; it **does not immediately send a command** to RabbitMQ.

When a Spring Boot application connects and `RabbitAdmin` is active, the admin typically auto-declares the `Queue`, `Exchange`, and `Binding` beans on the broker. Declaration succeeds only if the names/arguments are valid and the account has the required permissions.

> If a queue with the same name already exists with different arguments, the broker may reject the declaration with `PRECONDITION_FAILED`. `x-queue-type` is a core queue property; you cannot convert an existing classic queue into a quorum queue simply by changing the code and restarting.

### 4.2. Properties to consider

```java
@Bean
Queue temporaryClassicQueue() {
    return QueueBuilder.nonDurable("demo.temp.classic.q")
            .withArgument("x-queue-type", "classic")
            .autoDelete()
            .build();
}
```

| Property | Meaning | Recommendation |
| --- | --- | --- |
| `durable` | Preserves the queue definition across broker restarts. | Work queues usually use `true`. |
| `exclusive` | Only the declaring connection can use the queue; deleted when the connection closes. | Good for per-connection temporary queues, not for multi-instance worker pools. |
| `autoDelete` | Deleted after the last consumer leaves a queue that previously had at least one consumer. | Use only when the backlog does not need to be retained long-term. |
| `x-queue-type` | `classic`, `quorum`, or another type depending on the broker. | Explicitly declare when consistent semantics are needed. |
| `x-message-ttl` | Maximum time a message can live in the queue (ms). | Use when messages lose value after a deadline. |
| `x-max-length` / `x-max-length-bytes` | Bounds backlog by message count or total bytes. | Prevents unbounded accumulation; requires understanding the overflow policy. |
| `x-dead-letter-exchange` | Exchange to route dead-lettered messages to. | Use with DLQs and error-handling workflows. |
| `x-max-priority` | Enables message priority levels for classic priority queues. | Weigh CPU/memory overhead and fairness. |
| `x-single-active-consumer` | Only one active consumer receives deliveries at a time. | Use when you need to reduce concurrent processing on the same queue. |

Some parameters such as TTL, DLX, and max length can be configured via a **RabbitMQ policy** rather than hardcoded in the queue declaration. This provides more operational flexibility when policies need to change. `x-*` arguments specified directly in the declaration generally take precedence over regular policies; check operator policies and your specific broker's behavior.

### 4.3. Classic queues in modern RabbitMQ

Do not confuse "classic queue" with a deprecated or removed feature. **Classic queue remains a supported queue type** in modern RabbitMQ. However:

- **Classic queue mirroring** (the legacy HA policy for classic queues) was removed in RabbitMQ 4.x; use quorum queues when replicated queues are required.
- **Classic queue v1** was the legacy storage engine and was removed in RabbitMQ 4.x; modern systems use the classic queue v2 storage engine.
- The historical "lazy queue" option should not be used as a new storage planning approach; classic queue v2 changed the storage engine, so refer to the documentation for your exact broker version.

If you are following older blog posts that use `ha-mode=all`, `ha-sync-mode`, or `x-queue-mode=lazy`, do not copy those examples verbatim into modern RabbitMQ. Check the release notes and migration guides first.

## 5. Complete example: direct exchange and classic work queue

Let us design a thumbnail generation task pipeline:

```mermaid
flowchart LR
    API[Upload API] -->|resize.image| X[Direct exchange<br/>jobs.work.x]
    X -->|binding resize.image| Q[(jobs.images.classic.q)]
    Q --> W1[Thumbnail worker 1]
    Q --> W2[Thumbnail worker 2]
```

Declare the three resources in a single Spring configuration class:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.ExchangeBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ThumbnailMessagingConfig {

    @Bean
    DirectExchange jobsWorkExchange() {
        return ExchangeBuilder.directExchange("jobs.work.x")
                .durable(true)
                .build();
    }

    @Bean
    Queue imageJobsQueue() {
        return QueueBuilder.durable("jobs.images.classic.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Binding imageJobsBinding(
            @Qualifier("imageJobsQueue") Queue queue,
            @Qualifier("jobsWorkExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("resize.image");
    }
}
```

**Example scope note:** Do not declare a second `imageJobsQueue` bean if you are already using `ThumbnailMessagingConfig`. Standalone code snippets in this lesson illustrate various setups; when assembling a working application, keep only **one canonical configuration** per queue/exchange name.

The producer sends the job ID instead of stuffing the entire image file into the message:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ThumbnailJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ThumbnailJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void enqueue(String imageId) {
        rabbitTemplate.convertAndSend(
                "jobs.work.x", "resize.image", imageId,
                message -> {
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
    }
}
```

Consumer:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ThumbnailWorker {
    @RabbitListener(
            queues = "jobs.images.classic.q",
            concurrency = "2-4")
    public void generateThumbnail(String imageId) {
        // Look up the image object by imageId, generate the thumbnail,
        // check idempotency, then update the job result.
        System.out.println("Processing thumbnail for " + imageId);
    }
}
```

`concurrency = "2-4"` illustrates dynamic consumer scaling for a **simple listener container**. If you use a direct listener container or another container configuration, the meaning and values of concurrency must be adjusted according to that container type's mechanics. Multiple application instances can also listen to this queue simultaneously.

The example uses `String`, so no JSON converter is required yet. In production, include a message ID, payload schema, and tracing metadata; avoid placing sensitive data or large files directly inside a message when a reference is sufficient.

## 6. Delivery acknowledgements and reliability limits

A classic queue can be used in a reliable system if the architecture properly handles failure modes. However, you must distinguish between **the broker receiving a publish**, **the message entering the queue**, **the consumer ACKing**, and **the business operation actually completing**.

### 6.1. Publisher confirms and returns

Producers can enable publisher confirms to learn whether the broker has processed the publish up to RabbitMQ's confirmation point. For messages that cannot be routed to any queue, consider `mandatory` and publisher returns; **a successful publisher confirm does not mean the message reached the intended queue**.

Example Spring Boot configuration (property names apply to Spring Boot versions that support them):

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

`publisher-confirm-type: correlated` lets you correlate confirms with publishes using correlation data and the appropriate callback/future. `publisher-returns: true` combined with `mandatory: true` helps detect messages that were not routed to any queue. **Enabling the properties alone is not enough to handle outcomes**: the application must register callbacks, track confirms/returns, and implement an error-reporting/retry strategy.

Example registering callbacks in an application that has **a single owner** managing callbacks on `RabbitTemplate`:

```java
import jakarta.annotation.PostConstruct;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class PublishDiagnostics {
    private final RabbitTemplate rabbitTemplate;

    PublishDiagnostics(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    @PostConstruct
    void registerCallbacks() {
        rabbitTemplate.setConfirmCallback((correlationData, ack, cause) -> {
            if (!ack) {
                System.err.println("Broker NACK publish: " + cause);
            }
        });

        rabbitTemplate.setReturnsCallback(returned -> {
            System.err.println(
                    "Unrouted message: " +
                    returned.getReplyText());
        });
    }
}
```

In real projects, integrate callbacks into structured metrics, tracing, and failure handling. If multiple components call `setConfirmCallback` or `setReturnsCallback` on the same template, later registrations can overwrite earlier ones; establish a clear callback ownership convention. Note also that `jakarta.annotation.PostConstruct` belongs to the Jakarta ecosystem used in modern Spring Boot releases; legacy applications may use a different namespace.

### 6.2. Listener ACK is not a business transaction

With `acknowledge-mode: auto`:

- Listener completes without throwing an exception → the listener container ACKs to the broker.
- Listener throws an error → the container applies its error handling; it may retry, reject, requeue, or route to a DLX depending on configuration.
- If the process crashes **after committing to the database but before sending the ACK**, the broker can redeliver the message; the database operation risks running twice.

Therefore, design for **idempotency**: attach a unique ID to each job, persist processed state in the database, and only perform side effects when needed. You can use a unique constraint or database transaction to guard against duplicate execution.

Example:

```text
1. Consumer receives message jobId = IMG-184.
2. Consumer checks the processed_job table by jobId.
3. If already completed: skip side effects and return success.
4. If not: process and persist both the result and status in the same DB transaction (when appropriate).
5. Listener returns; the container then sends the ACK.
6. If the ACK is lost, the message may be redelivered, but jobId is already recorded.
```

**Note:** A RabbitMQ channel transaction and a database transaction **do not automatically form an atomic distributed transaction across both systems**. When you need to publish an event alongside updating a database, consider the transactional outbox pattern or an appropriate data consistency strategy.

## 7. TTL, dead-letter, and retry on classic queues

Classic queues support common RabbitMQ features such as message TTL, backlog limits, and dead-letter exchanges. These mechanisms serve different purposes:

| Mechanism | Purpose | Limitations to understand |
| --- | --- | --- |
| TTL | Lets messages expire once they are no longer valuable. | Expired messages may be dropped or dead-lettered; not a strictly exact scheduler. |
| Dead-letter exchange | Routes dead-lettered messages according to broker rules. | Target exchange/binding must exist; requires monitoring failures and processing cycles. |
| Retry | Retries transient errors with bounded attempts and backoff. | Unbounded retries can cause tight loops and amplify load. |
| Max length | Bounds the backlog to protect resources. | Messages exceeding the limit may be dropped or publishes rejected depending on overflow policy. |

### 7.1. Declaring a queue with a dead-letter exchange

This example shows **a different topology** from `ThumbnailMessagingConfig` in section 5: reusing the same queue name while adding a DLX after the queue already exists can trigger an inequivalent declaration error. For a clean environment, use the following declaration:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ImageJobsWithDlxConfig {
    @Bean
    Queue imageJobsQueue() {
        return QueueBuilder.durable("jobs.images.classic.q")
                .withArgument("x-queue-type", "classic")
                .deadLetterExchange("jobs.dead.x")
                .deadLetterRoutingKey("image.failed")
                .build();
    }
}
```

Then declare the DLX, DLQ, and binding:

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
class ImageDlxConfig {
    @Bean
    DirectExchange imageDeadLetterExchange() {
        return new DirectExchange("jobs.dead.x");
    }

    @Bean
    Queue imageDeadLetterQueue() {
        return QueueBuilder.durable("jobs.images.dead.q")
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    Binding imageDeadLetterBinding(
            @Qualifier("imageDeadLetterQueue") Queue queue,
            @Qualifier("imageDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange)
                .with("image.failed");
    }
}
```

Processing flow:

```mermaid
flowchart LR
    X[Main exchange] --> Q[(Classic queue)]
    Q --> W[Worker]
    W -->|Success + ACK| OK[Done]
    W -->|Reject, requeue=false| DLX[DLX: jobs.dead.x]
    DLX -->|image.failed| DQ[(DLQ: jobs.images.dead.q)]
    DQ --> OPS[Investigation / controlled replay]
```

If a listener fails and the container keeps **requeue=true**, the message will not be dead-lettered. You must coordinate listener retry settings, exception handling, reject/requeue behavior, and DLX; merely declaring a DLX **does not constitute a complete retry system**.

### 7.2. Choosing a retry policy

In general, distinguish between:

1. **Transient errors:** downstream service timeouts, brief connection drops; retry with bounded attempts and backoff.
2. **Data errors:** invalid payload, missing required fields; can be sent directly to the DLQ.
3. **Prolonged system outages:** stop continuous retry growth, raise alerts, and allow controlled reprocessing once the root cause is resolved.

When delayed retries are needed, you can use a dedicated retry topology (for example, a queue with TTL + DLX or a broker-supported delayed message mechanism); do not confuse **queue-level TTL** with exact per-message scheduling. Check for infinite loops when chaining multiple DLXs.

**Availability warning:** Dead-lettering is itself a routing operation on the broker. Data can be at risk if the target DLX/queue does not exist, lacks permissions, runs out of resources, or encounters a system failure. Never assume that configuring a DLX provides an absolute guarantee.

## 8. Priority queues and Single Active Consumer

### 8.1. Classic queue priority queues

One common reason to choose a classic queue is **message priorities**. Configure the maximum priority level on the queue at declaration time:

```java
@Bean
Queue prioritizedEmailQueue() {
    return QueueBuilder.durable("jobs.email-priority.classic.q")
            .withArgument("x-queue-type", "classic")
            .maxPriority(5)
            .build();
}
```

When publishing, the producer can set the message priority:

```java
rabbitTemplate.convertAndSend(
        "emails.commands.x", "email.send", "job-important",
        message -> {
            message.getMessageProperties().setPriority(5);
            return message;
        });
```

**Note:** The publish example requires the `emails.commands.x` exchange, a binding to `jobs.email-priority.classic.q`, and those resources to be declared already. The snippet focuses solely on the priority property.

Higher priority affects the selection order of messages **waiting in the queue**; it **does not preempt** messages already delivered to a consumer. If a consumer is holding a large backlog due to prefetch, newly arrived high-priority messages may still have to wait. Many priority levels increase resource overhead; generally use only a few business-meaningful levels. Do not treat a priority queue as a hard SLA guarantee or assume low-priority messages will never starve.

### 8.2. Single Active Consumer

When multiple consumers connect but you want only **one active consumer** receiving messages from the queue at a time, consider Single Active Consumer:

```java
@Bean
Queue orderedClassicQueue() {
    return QueueBuilder.durable("jobs.serial.classic.q")
            .withArgument("x-queue-type", "classic")
            .withArgument("x-single-active-consumer", true)
            .build();
}
```

If the active consumer stops, the broker can promote a standby consumer. This mechanism reduces parallel processing and supports designs requiring ordering relationships between messages, but it **does not guarantee exactly-once processing**, nor does it solve all ordering issues when requeue, retry, or asynchronous worker tasks are involved.

If strict sequential processing is required, evaluate prefetch, concurrent tasks inside the worker, side effects, and failure-handling policies as well.

## 9. Availability and scalability limits of classic queues

### 9.1. A classic queue operates on a single node

A RabbitMQ cluster can span multiple nodes, but a classic queue **does not automatically replicate messages to other nodes**. The queue lives and persists its data on the node that owns that queue.

```mermaid
flowchart TB
    P[Producer] --> N1
    subgraph CL[RabbitMQ cluster]
        N1[Node A: classic queue Q1]
        N2[Node B: classic queue Q2]
        N3[Node C: holds no replica of Q1]
    end
    N1 --> W1[Consumer Q1]
    N2 --> W2[Consumer Q2]
```

The diagram emphasizes that Q1 and Q2 are **two different queues**. Node B does not hold a replica of Q1 merely by belonging to the same cluster. When Node A goes down, Q1's data may be inaccessible until Node A recovers; if disk data on Node A is lost, the system may be unable to recover all of Q1's messages.

For workloads that must survive node failures and maintain a replicated queue, **quorum queues** are designed for that purpose. They use a replica model, quorum consensus, and trade-offs around disk I/O, resource usage, and latency.

### 9.2. Adding consumers does not mean infinite throughput

Factors limiting throughput:

- **One queue on one node:** CPU, RAM, disk, and I/O capacity of the node hosting the queue.
- **Message size:** large messages increase I/O and bandwidth; consider sending a reference to external storage instead.
- **Ready/unacked messages:** prefetch and consumer count affect distribution and resource consumption.
- **Downstream capacity:** a consumer calling a rate-limited API or an overloaded database will not scale merely by adding threads.
- **Publisher/consumer flow control:** RabbitMQ can trigger memory/disk alarms and apply throttling.

If a single queue becomes a bottleneck, consider **sharding the workload across multiple queues**, routing keys/shards, and corresponding consumer pools. Measure before and after increasing concurrency rather than assuming more threads always mean higher speed.

### 9.3. Comparing classic, quorum, and stream

| Criterion | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Model | Traditional AMQP queue, queue data on a single node. | Queue replicated across quorum nodes. | Append-only log supporting offset-based replay. |
| Purpose | Simple work queues, lower overhead, specific features like priority. | Jobs/commands needing HA and safety under node failure with proper quorum setup. | High-volume events, long retention, and multiple consumers reading history. |
| On consumer ACK | Delivery is confirmed; the message can be removed from the queue. | Also a queue model with ACKs. | Consumers track read position/offset per stream semantics. |
| Historical replay | Not the goal of a regular queue. | Not intended to retain events after consumption. | Core capability. |
| Data replication | No modern classic queue data replication. | Quorum-based replication. | Configurable replication under the stream model. |
| Operational cost | Depends on workload and hosting node; usually simpler than quorum. | Uses additional resources and requires monitoring quorum/replication. | Requires managing retention, offsets, and storage footprint. |

**Quick selection guide:**

- Choose a **classic queue** when the single-node limit per queue is acceptable, or when you need traditional AMQP queue semantics or queue features well supported on classic queues in your broker version.
- Choose a **quorum queue** when messages are valuable and node fault tolerance at the queue layer is a top priority.
- Choose a **stream** when you need to retain an event log over time, let multiple consumer groups read by offset, and replay published data.

A single application can use multiple queue types simultaneously depending on each business flow; there is no need to force a single type across an entire RabbitMQ cluster.

## 10. Observing classic queues in operations

A classic queue can accumulate a backlog, especially when processing heavy tasks or when consumers are failing. Monitor the broker, the application, and downstream systems together.

| Metric | Practical meaning | What to check when abnormal |
| --- | --- | --- |
| `messages_ready` | Number of messages waiting to be delivered. | Offline consumers, slow processing, routing generating unexpected load. |
| `messages_unacknowledged` | Messages delivered but not yet ACKed. | High prefetch, hung workers, slow downstream services, missing timeouts. |
| Publish rate | Rate at which producers send messages to the broker. | Traffic spikes, repeated publisher retries. |
| Deliver/ACK rates | Rate at which the broker delivers and receives ACKs. | Sustained divergence from the publish rate. |
| Consumer count | Number of consumers connected to the queue. | Consumers lost after restart, misconfigured scaling, or permission errors. |
| Redelivery rate | Frequency of message redeliveries. | Consumer exceptions, infinite retry/requeue, dropped connections. |
| Node disk/memory alarms | Broker is under resource pressure. | Slow I/O, excessive backlog, low disk space. |
| Publisher confirm/return failures | Producer publishes not meeting expectations. | Broker connectivity, routing, permissions, missing queue/exchange. |
| Business latency | Time from request receipt to job completion. | Queue wait time, processing duration, downstream speed. |

A good dashboard must separate **queue backlog** from **business processing time**. If `messages_ready` is near 0 while `messages_unacknowledged` is high and processing time is long, adding publishers or changing queue types will not fix the processing bottleneck.

### 10.1. Tuning prefetch and concurrency

Example:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        max-concurrency: 4
```

- **Low prefetch** generally distributes work more fairly when jobs are heavy or vary widely in duration, though it can reduce throughput over high-latency networks.
- **High prefetch** reduces how often the broker waits for ACKs before sending more messages, but keeps more messages in the unacked state and lets a single consumer hoard more work than it can promptly handle.
- **High concurrency** helps when workers can truly execute in parallel; if the bottleneck is a database or a rate-limited API, higher concurrency may simply increase contention.

Benchmark several settings against realistic workloads and choose based on throughput, latency, ACK behavior, and recovery behavior after a worker stops. **There is no universally optimal prefetch or concurrency value for every classic queue.**

### 10.2. Protecting queues from unbounded backlogs

If a message loses business value after a deadline, set a TTL; if you need to bound memory/disk usage, consider max length/bytes:

```java
@Bean
Queue boundedClassicQueue() {
    return QueueBuilder.durable("jobs.bounded.classic.q")
            .withArgument("x-queue-type", "classic")
            .ttl(300_000)
            .maxLength(10_000)
            .build();
}
```

This example sets a 5-minute TTL and a 10,000-message cap. When limits are exceeded, messages may be dropped or publishes rejected depending on the overflow configuration; **never enable limits without deciding what data is acceptable to lose**. For critical queues, consider policies, DLXs, early alerting, and consumer scaling so the backlog stays below the threshold.

## 11. Queue lifecycle and change planning

Queue declaration is idempotent when the resource **already exists with equivalent properties**. Changing immutable attributes or differing on `x-queue-type` can trigger `PRECONDITION_FAILED` on application startup.

### 11.1. Migrating from classic queue to quorum queue

Suppose `jobs.images.classic.q` is handling jobs, but new requirements demand node fault tolerance. Do not change `"classic"` to `"quorum"` on that same queue and expect RabbitMQ to convert the data automatically.

A safer migration plan:

1. Create a new queue `jobs.images.quorum.q` with `x-queue-type=quorum` in staging and test all supported properties.
2. Create bindings for the new queue; decide how producers will transition routing to the new queue **without losing or uncontrollably duplicating messages**.
3. Deploy consumers supporting the active payload and processing logic; verify ACK, redelivery, retry, DLX, and node failure recovery.
4. Shift traffic according to plan; drain or finish processing the remaining backlog in the classic queue.
5. Monitor `ready/unacked` counts and in-flight business tasks; retire the old queue only after confirming it is safe.
6. Delete the legacy resources only after an explicit operational sign-off.

If dual-publishing is needed during transition, every message must carry an ID for idempotency; never assume publishing to two queues will automatically execute only once.

### 11.2. Changes likely to cause `PRECONDITION_FAILED`

| Change | Risk |
| --- | --- |
| `durable=true` to `durable=false` | The broker rejects redeclaring the same name due to non-equivalence. |
| Adding or changing `x-queue-type` | An existing queue's type cannot be changed this way. |
| Modifying key queue arguments | Can fail because arguments are locked at queue creation time. |
| Two services declaring a shared queue differently | One service may start while the other fails on startup. |
| Mismatched broker policy and client arguments | Leads to unexpected behavior that is hard to change and debug. |

**Do not blindly delete production queues to "fix" equivalence errors:** deleting a queue can discard unprocessed messages and cause consumer downtime. Always inspect current broker attributes and follow a controlled migration when a queue change is unavoidable.

## 12. Common troubleshooting

| Symptom | Causes to check | Verification steps |
| --- | --- | --- |
| `PRECONDITION_FAILED - inequivalent arg 'x-queue-type'` | Queue already exists with a different type. | Check the queue type on the broker; use a new name for migration. |
| `NOT_FOUND - no queue` | Queue not declared yet, wrong virtual host, or typo in name. | Check `RabbitAdmin` logs, bindings, and permissions. |
| Publish confirm ACKs but listener receives nothing | Wrong routing key/binding, returns disabled, queue has no consumers. | Check routing, returns, `messages_ready`, and consumer count. |
| Consumer receives the same message repeatedly | Exception + requeue, dropped connection, ACK never reaches broker. | Check retry policy, error handler, ACK handling, redelivered flag, and idempotency. |
| Messages lost when classic queue node fails | Classic queues have no replication. | Review HA requirements; evaluate quorum queues for critical data. |
| High-priority messages still slow | Low-priority jobs already delivered, high prefetch, or busy workers. | Inspect `x-max-priority`, prefetch, and queue backlog. |
| DLQ stays empty despite consumer errors | Container requeues, wrong DLX routing key, or missing binding. | Check reject/requeue behavior and DLX arguments/policies. |
| Queue disappears when connection closes | `exclusive`, `autoDelete`, or queue expiration. | Inspect declaration settings and connection/consumer lifecycle. |
| Backlog grows despite adding consumers | Single-node/disk bottleneck, downstream system, or prefetch distribution. | Compare publish/ack rates, CPU/I/O, latency, and unacked counts. |

## 13. Hands-on classic queue verification

### Exercise 1 — Create a queue and verify the queue type

Create `jobs.images.classic.q` with `x-queue-type=classic`, direct exchange `jobs.work.x`, and binding `resize.image` as shown in section 5. Connect to a practice broker and use the RabbitMQ Management UI or CLI to verify:

- Queue type is `classic`, `durable=true`, and the queue name/virtual host are correct.
- The exchange is direct and the binding key `resize.image` is accurate.
- Publishing a job increases `ready` count when no consumer is running; when a consumer processes and ACKs it, the backlog decreases.

### Exercise 2 — Two competing consumers

Run two `ThumbnailWorker` instances and send 20 jobs with distinct IDs. Observe the total jobs processed and distribution ratio. Each worker does not need to receive exactly 10 jobs; distribution depends on prefetch and processing speed. If one worker dies before ACKing, some messages may be redelivered, so verify duplicate execution is prevented.

### Exercise 3 — Prefetch and processing throughput

Have a worker simulate processing time per job (for example, logging without calling a real service). Compare `prefetch=1` and `prefetch=10`, recording `ready`, `unacked`, completion latency, and load balance. Explain why a large prefetch can be unsuitable for workloads with highly variable execution times.

### Exercise 4 — Priority queue

Create `jobs.email-priority.classic.q` with `x-max-priority=5`. Keep consumers paused to build up a backlog containing priority 1 and priority 5 messages; start the consumer and observe delivery order. Repeat with an active consumer and a large prefetch to observe that priority messages cannot "overtake" messages already delivered to the worker.

### Exercise 5 — Dead-lettering on message rejection

Declare the `jobs.dead.x` and `jobs.images.dead.q` topology. Configure a test listener to reject a message with `requeue=false` after exhausting the configured error policy. Observe the message arriving in the DLQ. Document how merely throwing an exception while the container requeues produces a different outcome.

### Exercise 6 — Handling declaration errors without deleting data

In a separate test environment, create a classic queue `demo.type.classic.q`, then attempt to redeclare the same name with `x-queue-type=quorum`. Record the broker error. Design a migration plan to `demo.type.quorum.q`, detailing how to drain the backlog and enforce deduplication IDs.

### Exercise 7 — Selecting a queue type for each requirement

Evaluate three business scenarios:

1. Generating thumbnails that can be recreated from original images, where pausing while the queue's node is offline is acceptable.
2. Processing payout commands, requiring replicated queues and high availability.
3. Collecting clickstream events that must be retained for days and replayed across multiple analytics groups.

Explain why you would choose classic, quorum, or stream respectively based on recovery requirements, tolerance for job loss, retention, and replay. Do not base your choice on speed alone.

### Review questions

1. Is a classic queue with `durable=true` automatically replicated to other nodes in a cluster?
2. What is the difference between `ready` and `unacked` states?
3. Why is `PERSISTENT` message delivery mode insufficient on its own to guarantee a business task runs only once?
4. How does `x-max-priority` behave when many messages have already been delivered to a consumer?
5. How does Spring's `acknowledge-mode: auto` differ from the broker's `autoAck=true`?
6. When a producer receives a confirm but the consumer receives no message, why should you inspect publisher returns and bindings?
7. Why does upgrading a classic queue to a quorum queue require a migration plan?
8. When the node hosting a classic queue becomes unavailable, will adding more consumers on other nodes make that queue immediately operational?

## 14. Official documentation

- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): how classic queues work and their characteristics across broker versions.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replication, quorum, and limitations of queues built for high reliability.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): retention, offsets, and event log replay.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durable, exclusive, auto-delete, and queue declaration.
- [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority): characteristics and overhead of message priorities.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): distinguishing consumer ACKs from publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing dead-lettered messages.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `QueueBuilder`, exchanges, bindings, and admin.
- [Spring AMQP — Receiving Messages](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener containers and message reception mechanics.

**Key takeaway:** Classic queues are a practical choice for traditional AMQP work queues once you understand their single-node storage boundary. Combine `durable` queues with persistent messages, publisher confirms, consumer ACKs, retries, DLXs, monitoring, and idempotency to reduce the risk of message loss or duplicate processing. When the primary requirement is **replication and continued availability after node failure**, evaluate quorum queues; when you need **retention and replay**, consider streams.
