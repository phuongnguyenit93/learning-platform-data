# Stream queue and the replayable log model

## Lesson objectives

In **Spring AMQP**, many systems start with the **producer → exchange → queue → consumer** model: the producer sends messages via **RabbitTemplate**, the broker routes them via exchanges/bindings, and the consumer processes them through **@RabbitListener** and acknowledges them. This model fits background tasks such as sending emails or generating invoices. However, when **multiple subsystems must read the same event history**, or a consumer needs to **replay already-processed messages**, traditional queues show their limits.

A **RabbitMQ stream queue** is designed for those scenarios. It stores messages as an **append-only log** with read positions (**offsets**), retains records according to **retention** rules, and lets multiple consumers replay the same content. After this lesson, you will be able to:

1. Explain why a stream queue's **non-destructive consumption** differs from classic/quorum queues.
2. Distinguish between **starting read offset**, **processed offset**, **checkpoint**, and **retention**.
3. Declare a stream with **x-queue-type=stream**, configure storage limits, and bind routes from an exchange.
4. Integrate streams via **AMQP 0.9.1** or the **RabbitMQ Stream Protocol** in Spring AMQP.
5. Design replay, independent consumers, idempotency, retries, and observability when failures occur.

## 1. The problem: more than consuming a message once

Suppose **Order Service** emits the following events:

- **OrderCreated:** an order was created.
- **OrderPaid:** payment succeeded.
- **OrderShipped:** the order was handed over to the carrier.

Initially, only **Analytics Service** consumes the events to aggregate revenue. A month later, the team adds **Fraud Detection Service**, which needs to replay retained transaction data to build fraud detection rules.

With a **traditional work queue**, once a message is processed and ACKed, the broker typically removes it from the queue. Fraud Detection cannot ask that same queue to replay deleted messages. You could create a separate queue per consumer group upfront, but a brand-new queue **does not automatically contain history from before it was bound**.

With a **stream queue**, messages are stored in a log; consumers read messages without deleting them. Analytics and Fraud Detection can read the same stream from different positions, provided the required data is still within the retention window.

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer"] --> X{"Topic exchange<br/>orders.events"}
    X -->|"routing: order.*"| S[("Stream queue<br/>orders.event-log")]
    S -->|"independent offset"| A["Analytics Service"]
    S -->|"independent offset"| F["Fraud Detection"]
    S -->|"replay retained data"| R["New audit consumer"]
~~~

**Business value:** reduces the need to duplicate separate backlogs per subscriber, enables rebuilding reports, bootstraps new consumers from historical data, and handles large event backlogs. Streams **do not automatically turn a system into exactly-once**, nor do they replace the business database.

## 2. A stream queue is an append-only log

**Append-only** means the broker appends new records to the end of the log. Each message has an **offset** identifying its position in the stream. Consumers do not remove messages from the log; they only advance their own **read position**.

~~~text
Stream: orders.event-log

Offset:       100            101              102              103
Message:   OrderCreated → OrderPaid      → OrderCreated →    OrderShipped
                │             │                │                │
                └─────────────┴────────────────┴────────────────┘
                                     append-only log

Analytics processed up to:               103
Fraud Detection processed up to:         101
New consumer (replay from 100):          100 → 101 → 102 → 103
~~~

For instance, even though Analytics has processed up to offset **103**, Fraud Detection can still read offset **102** if the record has not been evicted by retention. Conversely, if the earliest remaining record is offset **101**, requesting to read from **100** cannot recover records already evicted from the stream.

### Three concepts not to conflate

| Concept | Question it answers | Key point to remember |
| --- | --- | --- |
| **Message offset** | Where is the message positioned in the log? | Assigned by the stream; do not treat it as a business order sequence number |
| **Consumer start position** | When subscribing, where should the consumer begin reading? | Can choose start of log, end of log, specific offset, or an appropriate timestamp |
| **Checkpoint / stored offset** | How far has the consumer recorded processing progress? | Managed by the client/application; can live on the broker or in external storage |

**Storing a checkpoint does not delete messages.** Nor is a checkpoint an atomic transaction with the application's database without additional design.

### Comparing traditional queue ACKs vs. streams

In classic/quorum queues, a successful consumer ACK generally causes the broker to remove the message from the queue. With a **native stream consumer**, the application tracks offsets; reading or saving a checkpoint **does not delete** records from the log. If using **AMQP 0.9.1 to consume a stream**, the consumer still uses protocol acknowledgements and QoS/prefetch, yet an ACK there **does not mean deleting stream data**.

Therefore, "received," "ACKed," "checkpointed," and "business transaction committed" are separate milestones to observe individually.

## 3. Comparing classic queues, quorum queues, and stream queues

| Criterion | Classic queue | Quorum queue | Stream queue |
| --- | --- | --- | --- |
| Common model | Task backlog, worker load sharing | Task backlog requiring high availability and durability | Event log, replay, multiple independent reader groups |
| After consumer ACK | Message is removed from the queue | Message is removed from the queue | Message **remains retained** according to retention |
| Replay processed messages | Not from a queue that deleted them | Not from a queue that deleted them | **Yes**, while data remains in the log |
| Read position | Typically the next ready message | Typically the next ready message | **Offset** chosen/tracked by the consumer |
| Durable | Can be durable or non-durable | Durable | **Always durable** |
| Exclusive/auto-delete | Configurable depending on use case | Not a temporary queue model | **Not supported** as a temporary queue |
| Message TTL | Yes | Has specific supported rules | No per-message TTL; uses **retention** |
| Dead-letter exchange (DLX) | Yes | Yes | **Does not support traditional queue DLX** |
| Message priority | Yes on supporting classic queues | Does not support message priority like classic | **Not supported** |
| Multiple consumers needing the same history | Usually create a separate queue per group | Usually create a separate queue per group | Multiple consumers read **the same stream** |
| Processing order | Can change with multiple workers, redeliveries | Can change with multiple workers, redeliveries | Order **preserved within a stream**, though applications must still control parallel processing |

**Do not pick streams just because they are "newer."** If your problem is a job queue needing retries, DLQ, TTL, and destructive ACK upon task completion, classic/quorum queues are usually better suited. If your problem demands **log replay, large fan-out, massive backlogs, and high throughput**, streams are a strong fit.

## 4. Declaring a stream queue and data retention policies

A RabbitMQ stream is declared as a queue with the argument **x-queue-type=stream**. This property is **immutable at creation time**; you cannot convert an existing classic/quorum queue into a stream via policy alone.

A stream must be **durable**, non-exclusive, and non-auto-delete. Once declared, a stream can be **bound to exchanges** just like other AMQP 0.9.1 queues.

### 4.1. Spring AMQP example via RabbitAdmin

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderStreamTopology {

    @Bean
    public TopicExchange ordersEventExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    public Queue ordersEventLog() {
        return QueueBuilder.durable("orders.event-log")
                .stream()
                .withArgument("x-max-age", "7D")
                .withArgument("x-max-length-bytes", 5_000_000_000L)
                .build();
    }

    @Bean
    public Binding ordersEventBinding(
            Queue ordersEventLog, TopicExchange ordersEventExchange) {
        return BindingBuilder.bind(ordersEventLog)
                .to(ordersEventExchange)
                .with("order.*");
    }
}
~~~

Prerequisites: the application uses **Spring AMQP**, has an AMQP 0.9.1 connection (typically port **5672**), has **RabbitAdmin** configured to declare queue/exchange/binding beans, and the user has permissions on the vhost.

In this example:

- **QueueBuilder.durable(...).stream()** sets the queue type to stream.
- **x-max-age=7D** sets the desired retention duration to seven days.
- **x-max-length-bytes=5_000_000_000** sets the log size threshold to roughly 5 decimal GB.
- **TopicExchange** routes events with two-part routing keys such as **order.created** and **order.paid** into the same stream.

**Note:** The binding key **order.*** matches only a single word after **order.**. It will not match **order.payment.completed**; if you want the entire multi-level branch, use **order.#**.

**RabbitAdmin only auto-declares when an AMQP connection is opened** per configuration. An application using **only** the native stream client without opening an AMQP connection should not rely on the `Queue` bean above being auto-declared. In that case, use **StreamAdmin**, the CLI, the Kubernetes operator, or provisioning tools.

### 4.2. Retention is not per-message TTL

RabbitMQ manages streams as **segments** on disk. Retention removes **old segments** when age or size thresholds are met, rather than deleting individual messages at the exact second they expire.

| Setting | Example | Meaning |
| --- | --- | --- |
| **x-max-age** | **7D**, **12h** | Age threshold for retaining old data |
| **x-max-length-bytes** | **5_000_000_000** | Log storage size threshold |
| **x-stream-max-segment-size-bytes** | **100_000_000** | Segment size, affecting the granularity at which retention cleans up data |

Both age and size limits can be combined. Broker **policies** can adjust retention without recreating the stream; for segment/bloom-filter arguments, there are restrictions on applying policies after a stream already exists. The broker generally preserves **at least the final segment containing messages**, so actual size or age can temporarily exceed the threshold.

**There is no "always-safe" retention value.** If consumers need 30 days of replay, keeping only 7 days is insufficient. If no retention is set, the log can grow until disk space runs out; never assume RabbitMQ automatically prunes an unbounded stream without a policy or limits.

### 4.3. Producers can still publish to a stream via RabbitTemplate

A stream queue still participates in the exchange/binding model. With the topology above declared, an AMQP producer can publish:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventJson) {
        rabbitTemplate.convertAndSend(
                "orders.events", "order.created", eventJson);
    }
}
~~~

On this path, the producer publishes to the **topic exchange** over **AMQP 0.9.1**, and the exchange routes into **orders.event-log**. Streams do not require every producer to use the native client. However, **RabbitTemplate does not expose all offset-management and publishing deduplication features of the native stream client**; that is a protocol-level difference.

## 5. Two ways to access a stream queue

~~~mermaid
flowchart TB
    APP["Spring Application"]
    APP --> A["RabbitTemplate / AMQP 0.9.1 listener"]
    APP --> B["RabbitStreamTemplate / StreamListenerContainer"]
    A -->|"AMQP 0.9.1<br/>TCP 5672"| EX["Exchange / Stream queue<br/>RabbitMQ core"]
    B -->|"RabbitMQ Stream Protocol<br/>TCP 5552"| PL["RabbitMQ Stream Plugin"]
    PL --> EX
    EX --> LOG[("Append-only log<br/>offset + retention")]
~~~

| Path | Dependency / Spring API | When to use |
| --- | --- | --- |
| **AMQP 0.9.1** | **spring-rabbit**, RabbitTemplate, AMQP listener container | Existing Spring AMQP apps wanting to route to a stream via exchanges or consume with consumer args |
| **Native Stream Protocol** | **spring-rabbit-stream**, RabbitStreamTemplate, StreamListenerContainer, Stream Java Client | Need replay/offset tracking, optimal stream throughput, publishing deduplication, and super streams |

For **AMQP 0.9.1**, stream queues are supported in RabbitMQ core under the **stream** queue type. To use the **native Stream Protocol**, you must **enable the rabbitmq_stream plugin** on the broker:

~~~bash
rabbitmq-plugins enable rabbitmq_stream
~~~

Default ports are typically **5672** for AMQP 0.9.1 and **5552** for the native Stream Protocol, though they can be customized. In a cluster or Docker/Kubernetes, the native stream client also needs connectivity to the **advertised host/port** of the nodes returned by the broker during discovery; opening only the bootstrap port may not suffice.

**spring-rabbit-stream** is an integration module of **Spring AMQP** (initially introduced in Spring AMQP 2.4), not a message broker and not the same as the **Spring Cloud Stream Rabbit binder**. Choose a dependency version compatible with your project's Spring/Spring Boot release.

### 5.1. Differences when consuming

An **AMQP 0.9.1** consumer can specify **x-stream-offset** at subscription time and must configure consumer ACK/QoS properly. Without an offset argument, it starts from **new messages appended after subscribing**. ACKs serve message delivery/credit flow control and **do not delete messages from the log**.

A **native Stream Protocol** consumer picks an **OffsetSpecification** and can persist progress via **server-side offset tracking** keyed by consumer name, or store offsets outside the broker. Native listeners do not share the classic-queue concept of ACK deleting a message.

## 6. Offset: reading from the beginning, end, specific position, or timestamp

To replay, the application must **specify where to start reading**. Common positions include:

| Position | Native Stream Java Client | Meaning |
| --- | --- | --- |
| **first** | **OffsetSpecification.first()** | Read from the earliest message **still retained** in the log |
| **last** | **OffsetSpecification.last()** | Start from the **last chunk** currently available; may receive multiple messages in that chunk |
| **next** | **OffsetSpecification.next()** | Receive only messages appended **after the time of subscription** |
| **offset(n)** | **OffsetSpecification.offset(n)** | Start from the specified offset if still present; the broker handles out-of-range offsets |
| **timestamp** | **OffsetSpecification.timestamp(...)** | Start near the time the broker wrote the data; granularity depends on chunks |

**Be careful with last:** it **does not mean "fetch only the single last message."** RabbitMQ uses chunks as its storage/transfer unit; **last** can replay all messages in the final chunk. If you only want **new messages from now on**, use **next**.

**first does not mean eternal history.** Once retention cleans up old segments, first points to the earliest record still remaining. Similarly, reading from a timestamp can start at a chunk boundary and deliver some messages written slightly earlier than the chosen timestamp.

### 6.1. Offset thought exercise

A stream currently holds offsets **200–209** (offsets 0–199 have expired). A consumer subscribes with:

- **first**: can read starting at offset **200**.
- **next**: waits for record **210** and subsequent records.
- **last**: starts from the **last chunk** containing the most recent records; not guaranteed to receive only 209.
- **offset(205)**: receives messages from **205** onward while retained in the log.
- **offset(0)**: cannot recover offsets 0–199 merely by resetting the start position.

## 7. Native stream example with Spring AMQP

This section uses **spring-rabbit-stream** to both publish and consume by offset. For illustration, we use a fixed stream **orders.event-log**. This stream can be pre-created via operational tools; the example below declares it using **StreamAdmin** without relying on AMQP 0.9.1's `RabbitAdmin`.

### 7.1. Dependency

In a project with a Spring AMQP BOM, declare the dependency without pinning a separate version:

~~~xml
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
~~~

Without dependency management, provide a **spring-rabbit-stream** version compatible with your other Spring AMQP modules alongside a RabbitMQ version with a compatible Stream Plugin. Do not mix arbitrary release branches just because classes share names.

### 7.2. Connection, stream declaration, and listener factory

~~~java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.time.Duration;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;
import org.springframework.amqp.rabbit.listener.RabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.config.StreamRabbitListenerContainerFactory;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.rabbit.stream.support.StreamAdmin;

@Configuration
@EnableRabbit
public class NativeStreamConfig {

    @Bean(destroyMethod = "close")
    Environment streamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .username("guest")
                .password("guest")
                .build();
    }

    @Bean
    StreamAdmin streamAdmin(Environment streamEnvironment) {
        return new StreamAdmin(streamEnvironment, creator -> {
            creator.stream("orders.event-log")
                    .maxAge(Duration.ofDays(7))
                    .create();
        });
    }

    @Bean
    RabbitStreamTemplate orderStreamTemplate(Environment streamEnvironment) {
        return new RabbitStreamTemplate(streamEnvironment, "orders.event-log");
    }

    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer> replayFactory(
            Environment streamEnvironment) {
        StreamRabbitListenerContainerFactory factory =
                new StreamRabbitListenerContainerFactory(streamEnvironment);
        factory.setNativeListener(true);
        factory.setConsumerCustomizer((id, builder) -> builder
                .name("orders-analytics")
                .offset(OffsetSpecification.first())
                .manualTrackingStrategy());
        return factory;
    }
}
~~~

To run locally, RabbitMQ must have the plugin enabled and allow the user to connect over native port 5552. The **guest/guest** credentials are only for learning against a local broker; in real environments load connection settings from configuration/secrets, use dedicated users, and enable TLS as needed.

Beans in this example:

- **Environment** is the environment from the **RabbitMQ Stream Java Client**, distinct from **org.springframework.core.env.Environment**.
- **StreamAdmin** creates the stream via the native client, usable for stream-only applications.
- **RabbitStreamTemplate** publishes directly to the named stream.
- **StreamRabbitListenerContainerFactory** creates native stream listeners; **setNativeListener(true)** gives access to the Stream Java Client message and context.
- **ConsumerCustomizer** assigns the consumer name **orders-analytics**, initial offset, and manual checkpoint tracking strategy.

### 7.3. Publishing to a native stream

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
public class NativeOrderPublisher {
    private final RabbitStreamTemplate template;

    public NativeOrderPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publish(String eventJson) {
        return template.convertAndSend(eventJson);
    }
}
~~~

Usage example:

~~~java
publisher.publish("{\"eventId\":\"e-101\",\"type\":\"OrderCreated\"}")
        .whenComplete((confirmed, failure) -> {
            if (failure != null || !Boolean.TRUE.equals(confirmed)) {
                // Log, alert, and schedule handling for failed publish.
                return;
            }
            // Broker confirmed the publish; does not mean Analytics finished processing.
        });
~~~

**RabbitStreamTemplate** publishes asynchronously and returns a **CompletableFuture<Boolean>**. Confirmation on the broker side does not guarantee a consumer transaction has committed; if no clear confirmation arrives, retrying can cause duplicate events. Important events should include an **eventId** and a reliable publishing policy.

### 7.4. Consuming, processing, and storing the offset

~~~java
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.MessageHandler.Context;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class AnalyticsStreamListener {

    @RabbitListener(
            id = "analytics-order-events",
            queues = "orders.event-log",
            containerFactory = "replayFactory")
    public void handle(Message message, Context context) {
        String eventJson = new String(
                message.getBodyAsBinary(), StandardCharsets.UTF_8);

        // Illustrative example: replace with real business processing and commit.
        System.out.println("Analytics processed: " + eventJson);

        // Store checkpoint only after required work has succeeded.
        context.storeOffset();
    }
}
~~~

**Important:** in this illustrative snippet, printing to the console stands in for completing the work. In production applications, place **context.storeOffset()** after the database write or business operation has been committed. Never store the checkpoint unconditionally inside a **finally** block, as that can skip past an unprocessed message.

With a native stream factory, **@RabbitListener** supports only a subset of annotation attributes: key attributes are **id**, **queues** (a single stream), **autoStartup**, and **containerFactory**. Traditional listener attributes like **concurrency** do not automatically behave the same way as an AMQP queue listener.

### 7.5. Restarting and performing a replay

With consumer name **orders-analytics** and manual tracking, the Stream Java Client can store offsets **on the broker**. When a consumer with the same name reconnects, **the stored offset can take precedence over OffsetSpecification.first()**. This allows the consumer to resume where it left off, though it can surprise learners who switch code to `first()` and do not see a full replay.

To perform an intentional replay from the start:

1. Verify the target data is still within retention.
2. Use a **new** consumer name—for example **orders-replay-demo-01**—that has no stored checkpoint on the broker, and set **OffsetSpecification.first()**.
3. Observe historical messages reappearing. If running the same logic that mutates a database, deduplicate by **eventId**.
4. In production systems, establish a **dedicated replay workflow**, potentially writing results to a staging table or shadow target before applying to production state.

Never casually delete checkpoints or rename consumers in production "just to re-read to be safe": unintended replays can duplicate emails, invoices, or transactions.

## 8. Offset tracking and duplicate processing

### Example: consumer crashes between commit and checkpoint

~~~text
T0  Consumer receives OrderPaid (offset 511)
T1  Consumer writes transaction to database and COMMITs successfully
T2  Process crashes abruptly before storeOffset(511)
T3  Consumer restarts from the previous checkpoint
T4  OrderPaid (offset 511) is read again
~~~

If at T4 the consumer increments revenue a second time, the state becomes corrupt. This is why **storing offsets does not create exactly-once semantics across database and broker**.

A reliable design:

- **Producer:** generate a stable **eventId** for each business event; use a **transactional outbox** if events must be consistent with source database changes.
- **Consumer:** record the **processed eventId** inside the same transaction as the business effect; add a unique constraint so redelivered messages have no additional effect.
- **Checkpoint:** execute after the effect commits (or once safely recognized as a duplicate).
- **External systems:** when calling payment/email APIs, use an idempotency key or dedicated workflow; a local database transaction cannot span remote APIs.

When using server-side tracking, assign a **stable consumer name across restarts** and do not let multiple independent consumers share the same tracking name arbitrarily. If multiple instances under the same name store offsets without coordination, stored positions can overwrite or interleave. Use super streams/single-active-consumer or proper partition ownership when scaling checkpointed workloads.

### Difference between replay and retry

**Replay:** deliberately re-reading a slice of history by offset to rebuild a view, audit, or fix past bugs. Often run as a separate job and usually requires managing high volume.

**Retry:** re-attempting a failed message. On native streams, do not assume **nack/requeue/DLX** operations behave like classic/quorum queues. Define retry limits, backoff, and a way to **quarantine failing events** (an error queue/stream or error table) so the consumer can move forward. Avoid infinite retries that wedge the consumer at one offset.

Spring AMQP native stream listeners support **stateless retry interceptors** in versions providing that feature; traditional listener container **stateful retry** is not supported identically. You can use **StreamMessageRecoverer** to handle messages after retries are exhausted. Configuration must match your exact **spring-rabbit-stream** version.

## 9. Storage and ordering limitations

### 9.1. A stream queue is not permanent archive storage

Retention can delete segments even if a slow consumer has not read them yet. If an application is offline for 10 days while the stream retains 7 days, it **risks losing the ability to replay** older data. Determine:

- Maximum acceptable consumer offline duration.
- Required historical retention for business or compliance needs.
- Estimated disk capacity = publish rate × message size × retention period, plus overhead/replication.
- A fallback plan such as **snapshots**, resynchronizing from the source database, or archiving if a consumer misses retention.

### 9.2. Order is preserved in the log, yet processing can be parallel

A stream preserves offset order within **one** log. That does not guarantee ordered application processing if:

- Consumers execute work concurrently and finish out of order.
- Multiple upstream producers emit events simultaneously without a global business order.
- A failed message is reprocessed after newer messages.
- The system uses **super streams** with multiple partitions.

For an order state machine, include **orderId**, **eventVersion**, or an aggregate version number; define how to handle late, duplicate, or out-of-order events.

### 9.3. A stream is not a temporary queue

Streams are always durable and replicated. Do not declare **exclusive**, **auto-delete**, or **non-durable** streams like `AnonymousQueue`. Features such as **per-message TTL, message priority, consumer priority, and DLX** from classic/quorum queues are not supported stream semantics. If you need delayed jobs and automatic dead-lettering, consider traditional queue topologies or a dedicated error channel.

## 10. Super streams: when one log needs to split across partitions

A single stream has bounded ordering and throughput. For very high volume, a **super stream** organizes a logical stream into multiple partition streams, typically backed by an exchange that routes messages by routing key.

~~~mermaid
flowchart LR
    P["Order producer"] --> R{"Partition by orderId"}
    R --> S0[("orders-0")]
    R --> S1[("orders-1")]
    R --> S2[("orders-2")]
    S0 --> C0["Consumer partition 0"]
    S1 --> C1["Consumer partition 1"]
    S2 --> C2["Consumer partition 2"]
~~~

Events sharing the same **orderId** should land in the same partition to preserve per-order sequencing. **There is no global offset order across partitions.** Increasing partition counts or changing hashing keys can alter data distribution; plan carefully before applying in production.

Both the native **RabbitMQ Stream Java Client** and **spring-rabbit-stream** support super streams; consumer distribution/single-active-consumer, offsets, and parallelism must be configured according to the topology rather than merely raising **@RabbitListener(concurrency=...)** like a regular queue.

## 11. System observability: don't watch queue length alone

In classic/quorum queues, continuously rising **ready messages** usually signals a backlog. With a stream, the log is **intentionally retained**, so a "long queue" or "large byte size" does not necessarily mean consumers are stuck.

| Metric | Question | Action when abnormal |
| --- | --- | --- |
| **Publish rate and publisher confirms** | Are new events arriving and being confirmed by the broker? | Inspect connectivity, flow control, confirm errors, and publisher retries |
| **Consumer offset** | How far has the consumer processed? | Track checkpoints per consumer name/partition |
| **Latest offset and consumer lag** | How far is the consumer behind the tail of the stream? | Analyze processing speed, scaling, and downstream bottlenecks |
| **Oldest retained offset** | Is data needed for replay still retained? | Increase retention or rely on snapshots/archives |
| **Stream disk usage, segments, and replicas** | Are the log and replication healthy? | Tune retention, disk capacity, and broker cluster |
| **Retries, error stream, and duplicate events** | Are failing messages blocking progress or duplicating work? | Improve validation, backoff, DLQ/application error flow, and idempotency |

Log and trace **eventId**, **correlationId**, **consumer name**, **stream name**, **offset**, and **processing duration**, while avoiding unnecessary sensitive data. Spring AMQP supports **Micrometer Observation** for `RabbitStreamTemplate` and stream listeners in supporting release lines; enable observation hooks on the proper components.

## 12. When should you choose a stream?

| Scenario | Reasonable choice | Reason |
| --- | --- | --- |
| Send individual email notifications; worker ACKs and removes job from queue | **Classic/quorum queue** | Straightforward retry, DLX, TTL, and load sharing |
| Analytics needs to replay weekend events to rebuild reports | **Stream queue** | Replay from retained offsets |
| Audit and Fraud both need transaction history at independent paces | **Stream queue** | Independent consumers, non-destructive reads |
| Single stream hits throughput ceiling, needs partitioning by business key | **Super streams** | Horizontal scaling via partitions |
| Retain 10 years of history with arbitrary ad-hoc queries | **Database/data lake/archive** paired with stream | Streams do not replace long-term archival stores or query engines |
| Synchronous result required immediately within the HTTP request | **HTTP/gRPC/direct transaction** when appropriate | Streams are asynchronous mechanisms, not synchronous RPC transactions |

**Combined example:** Order Service publishes **OrderPaid** to a stream for Audit/Analytics replay while also sending a **SendInvoiceEmail** command to a quorum queue for email workers with a DLQ on failure. Both resource types can coexist on RabbitMQ.

## 13. Hands-on exercises

### Exercise 1 — Create a stream and inspect the log

Declare **orders.event-log** via **QueueBuilder.durable(...).stream()** or **StreamAdmin** with a 7-day retention. Publish five events using **RabbitStreamTemplate**. Open RabbitMQ Management to verify the queue type, publish rate, and stream metrics.

### Exercise 2 — Distinguish first, last, and next

Publish five messages **before** starting any consumer. Run three consumers sequentially with distinct tracking names:

- Consumer A starts with **first()**.
- Consumer B starts with **next()**.
- Consumer C starts with **last()**.

Record which messages each consumer sees, then publish two more messages. Explain why **last** can receive more than one record from the final chunk.

### Exercise 3 — Replay and checkpointing

Use the native listener from section 7, storing the offset after processing. Stop and restart using the **same consumer name**, noting the resume position. Next, use a **new consumer name** with **first()** to trigger an intentional replay. Be careful not to execute non-idempotent business side effects while testing.

### Exercise 4 — Simulating a crash between commit and storeOffset

Suppose eventId **e-101** increments the paid-orders counter in a database. The consumer commits but crashes before checkpointing; upon restart, the event is read again. Design a **processed_events(event_id unique)** table so replaying does not increment the counter twice.

### Exercise 5 — Calculating retention

A system receives an average of **2,000 messages/second**, each about **1 KB**, and must allow replay for at least **72 hours**. Estimate the raw log storage before overhead and replication:

\[
2{,}000 \times 1{,}000 \times 72 \times 3{,}600
= 518{,}400{,}000{,}000\ \text{bytes}
\]

That is roughly **518.4 GB of raw data**. In real capacity planning, add segment overhead, replication copies, burst growth, and safety headroom. Explain why combining **x-max-age=3D** and **x-max-length-bytes=100 GB** can evict data by size **before 72 hours elapse**.

### Self-assessment questions

1. Why does a consumer successfully reading a message from a stream not cause that message to disappear?
2. How do **first**, **last**, and **next** differ? Why is `last` not strictly just the single latest message?
3. Under what scenario can storing offsets after a database commit result in duplicate reads?
4. Can `RabbitTemplate` publish to a stream queue? When do you need to enable the Stream Plugin and use `RabbitStreamTemplate`?
5. Why does retention not guarantee keeping each individual message until its exact expiration second?
6. Should an email-sending worker needing a DLX use a **quorum queue** or a **stream queue**? Why?
7. Does ordering within a single stream mean global ordering across super stream partitions?

## 14. Official references

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): append-only semantics, offsets, retention, queue arguments, feature matrix, and super streams.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): enabling the native plugin, TCP/TLS listeners, flow control, and advertised host/port.
- [RabbitMQ — Stream Core vs Stream Plugin](https://www.rabbitmq.com/docs/stream-core-plugin-comparison): AMQP 0.9.1 vs. native stream protocol, tracking, and specialized features.
- [RabbitMQ Stream Java Client — Reference](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): OffsetSpecification, consumer names, tracking strategies, and replay.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): RabbitStreamTemplate, StreamAdmin, StreamListenerContainer, native @RabbitListener, and super streams.

---

**Key takeaway:** **A stream queue is a durable, replicated append-only log** enabling multiple consumers to replay the same messages by **offset**. Reading, ACKing, or checkpointing **does not delete** records; **retention** determines what history remains. Spring AMQP supports publishing via **RabbitTemplate/AMQP 0.9.1** or using native **spring-rabbit-stream** for offset tracking and replay. Always design for **idempotency, checkpointing after successful processing, adequate retention, and consumer lag monitoring** to keep asynchronous systems reliable.
