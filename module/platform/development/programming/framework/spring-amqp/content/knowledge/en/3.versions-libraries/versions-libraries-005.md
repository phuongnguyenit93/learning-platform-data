# `spring-rabbit-stream` and RabbitMQ Streams Support Scope

## Lesson Objectives

In the **Spring AMQP** ecosystem, the familiar approach is using **RabbitTemplate**, **@RabbitListener**, exchanges, queues, and bindings to build asynchronous tasks. However, some business workflows need to store large event histories, let multiple groups replay the same data, or process high throughput. **RabbitMQ Streams** addresses those needs by storing data as an ordered log; the **spring-rabbit-stream** library is Spring's integration layer for the RabbitMQ **Stream Java Client**.

After this lesson, you will be able to:

1. Distinguish a RabbitMQ stream queue, the RabbitMQ Stream Plugin, the Stream Java Client, and the **spring-rabbit-stream** module.
2. Choose the right dependency, protocol, connection port, and library version.
3. Configure **RabbitStreamTemplate** to publish, **StreamListenerContainer** and **StreamRabbitListenerContainerFactory** to consume; declare streams and position offsets.
4. State the exact **support scope** and which classic/quorum queue features cannot be applied as-is to streams.
5. Evaluate requirements for replay, retries, checkpointing, deduplication, observability, and super streams.

## 1. At Which Layer Does Spring AMQP Support RabbitMQ Streams?

Before selecting libraries, distinguish four layers:

| Component | Role | Keep in Mind |
| --- | --- | --- |
| **RabbitMQ stream queue** | A queue type storing data as an **append-only log**, supporting multiple reads from different offsets | Lives on the broker; declared with queue type **stream** |
| **RabbitMQ Stream Plugin** | Provides a dedicated binary protocol so applications can access streams efficiently | Enable the plugin on the broker; listens on TCP **5552** by default |
| **RabbitMQ Stream Java Client** | Native client using the stream protocol, providing **Environment**, producers, consumers, and offset tracking | Java package **com.rabbitmq.stream** |
| **spring-rabbit-stream** | **Spring AMQP** adapter built on top of the Stream Java Client | Provides **RabbitStreamTemplate**, **StreamListenerContainer**, **StreamRabbitListenerContainerFactory**, **StreamAdmin**, and observability support |

**`spring-rabbit-stream` is neither a message broker nor a Spring Cloud Stream binder.** It is a Spring AMQP module adding native communication with RabbitMQ Streams. It coexists alongside AMQP 0.9.1 components such as RabbitTemplate and traditional listener containers.

Two valid paths to interact with a stream queue:

~~~mermaid
flowchart TB
    A["Spring Application"]
    A --> R["RabbitTemplate / AMQP 0.9.1 listener"]
    A --> S["spring-rabbit-stream:<br/>RabbitStreamTemplate / StreamListenerContainer"]
    R -->|"AMQP 0.9.1 :5672<br/>exchange / binding"| Q[("RabbitMQ stream queue<br/>append-only log")]
    S -->|"Stream protocol :5552<br/>Stream Java Client"| Q
    Q --> O["Offset + retention + replay"]
~~~

Going over **AMQP 0.9.1** can still publish to and consume from a properly declared stream queue, but it does not provide the full specialized capabilities—such as offset management and throughput—of the native stream client. When you need true RabbitMQ Streams semantics, prefer the **spring-rabbit-stream → Stream Java Client → Stream Plugin** path.

## 2. Why Do Streams Differ from Regular Work Queues?

Consider an order service emitting **OrderCreated**, **OrderPaid**, and **OrderCancelled**. Analytics needs to read history to rebuild reports; an audit service needs the same events while maintaining its own progress.

With a **classic/quorum queue**, a consumer finishing and ACKing normally removes the message from the queue. With a **stream**, data is appended sequentially to a log; consumers read from an **offset**, and reading **does not delete messages**. Older data persists according to a **retention policy** (age or size limit), rather than indefinitely by business default.

~~~text
Stream: orders.events.stream
Offset     0               1               2               3
           | OrderCreated  | OrderPaid     | OrderCreated  | OrderCancelled
           ---------------------------------------------------------------->

Consumer Analytics: processed up to offset 3
Consumer Audit:     processed up to offset 1
New Consumer:       can restart from offset 0, if data has not been removed by retention
~~~

Core properties:

- **Append-only:** new messages are written at the end of the log; consumers do not delete records after reading.
- **Non-destructive consumption:** multiple independent consumers can read the same messages, even at different times.
- **Replay:** a consumer can start from the beginning, the end, a specified offset, or a stored position as supported by the client/broker; replay only covers data **still retained**.
- **Retention:** evicts older data by age or size on a segment basis; this is not per-message TTL.
- **Replication and persistence:** streams are designed for durable storage and replication; cluster quorum, disk capacity, and recovery still need operational management.

**Design implication:** streams fit event history, multi-group fan-out, analytics ingestion, and large backlogs. A job queue that simply needs "receive task → ACK → delete", DLQ, TTL, priorities, and traditional retries is usually a better fit for classic or quorum queues.

## 3. Compatible Versions and Dependencies

Spring AMQP introduced initial RabbitMQ Streams support in the **2.4** branch. Capabilities continued to expand across releases, so do not assume an example from newer documentation works verbatim on every 2.4/3.x release.

| Milestone or Component | Practical Significance |
| --- | --- |
| **Spring AMQP 2.4** | Introduced **spring-rabbit-stream**, RabbitStreamTemplate, and StreamListenerContainer |
| **Spring AMQP 2.4.5** | Added **adviceChain** and stateless retry support for stream listeners |
| **Spring AMQP 2.4.13** | Added **StreamAdmin** for declaring streams via the native client |
| **Spring AMQP 3.0.5** | Added Micrometer Observation support for the template and stream listener |
| **Spring AMQP 3.x/4.x branches** | Pick API docs and dependency sets matching your exact branch; re-verify Java, Spring Framework, and Spring Boot requirements |

### Maven

When the project uses **Spring Boot dependency management/BOM**, let the BOM manage the Spring AMQP version:

~~~xml
<!-- Keep the RabbitMQ starter matching the Spring Boot version in use. -->
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
~~~

If you **do not use a BOM**, specify a version from the same family that is compatible with your other Spring AMQP modules. For example, when using the **3.2.x** branch, the **spring-rabbit-stream** version must match your **spring-rabbit** and **spring-amqp** versions; do not arbitrarily mix 4.x and 3.x artifacts.

### Gradle

~~~groovy
dependencies {
    // Version comes from dependency management or platform/BOM.
    implementation 'org.springframework.amqp:spring-rabbit-stream'
}
~~~

**Note on starters:** In Spring Boot 3.x, the standard RabbitMQ AMQP 0.9.1 starter is **spring-boot-starter-amqp**. In current Spring Boot 4.x documentation, RabbitMQ AMQP 0.9.1 uses **spring-boot-starter-rabbitmq**, while **spring-boot-starter-amqp** targets generic AMQP 1.0. Always consult the documentation for your project's exact Spring Boot version instead of copying a starter name from a guide for another version.

**Do not confuse three artifacts/concepts:**

- **spring-rabbit**: Spring integration for the RabbitMQ AMQP 0.9.1 model (RabbitTemplate, traditional listener containers).
- **spring-rabbit-stream**: Spring integration for native RabbitMQ Streams.
- **Spring Cloud Stream Rabbit binder**: a separate binder abstraction layer with its own stream support scope and configuration rules. Adding `spring-rabbit-stream` does not automatically switch every Spring Cloud Stream binding to native streams.

## 4. Preparing RabbitMQ Streams

The RabbitMQ server must support the **stream** queue type and have **rabbitmq_stream** enabled for native connections. On the broker host:

~~~bash
rabbitmq-plugins enable rabbitmq_stream
~~~

Common ports in development environments:

| Port | Protocol/Tool | Used By |
| --- | --- | --- |
| **5672** | RabbitMQ AMQP 0.9.1 | RabbitTemplate, RabbitAdmin, traditional AMQP listeners |
| **5552** | RabbitMQ Stream Protocol, when the plugin is enabled | RabbitStreamTemplate, Stream Java Client, StreamListenerContainer |
| **15672** | RabbitMQ Management HTTP UI (when the management plugin is enabled) | Inspecting queues, connections, and administrative operations |

The advertised hostname and port in the stream topology must be reachable from the application. When running in Docker, Kubernetes, or behind a proxy, *stream discovery/advertised host* errors can occur **even after connecting to the bootstrap endpoint**. Therefore, verify advertised host/port settings and networking across all involved nodes, not just port 5552 on the first node.

For real environments, create dedicated users, configure vhost permissions, consider TLS, set retention limits, and monitor disk usage. The default **guest/guest** account is only suitable for local examples under RabbitMQ's defaults.

### Declaring a Stream

A stream queue carries argument **x-queue-type=stream** and must be durable. If the application already uses Spring AMQP's `RabbitAdmin`, you can declare:

~~~java
@Bean
Queue orderStreamQueue() {
    return QueueBuilder.durable("orders.events.stream")
            .stream()
            .build();
}
~~~

**Easy-to-miss detail:** `RabbitAdmin` typically declares beans when an AMQP connection initializes. If an application only uses native stream components and has no AMQP connection triggering `RabbitAdmin`, the `Queue` bean above may **never actually be declared**. In that case, use **StreamAdmin** or external provisioning (CLI, operator, IaC).

For the example below, we use **StreamAdmin** to create the stream directly through the native `Environment` in use.

## 5. Example: Publishing and Consuming a Stream with Spring AMQP

The minimal example below uses a Spring application, a RabbitMQ instance with the Stream Plugin enabled at **localhost:5552**, and a `String` payload representing an event. If you use Spring Boot, you can leverage `Environment` auto-configuration; here beans are declared explicitly so each library's role is clear. The snippets assume the dependencies from Section 3 are in place.

### 5.1. Configuring Environment, StreamAdmin, RabbitStreamTemplate, and Listener Factory

~~~java
import com.rabbitmq.stream.Environment;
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
public class OrderStreamConfig {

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
            creator.stream("orders.events.stream")
                    .maxAge(Duration.ofDays(7))
                    .create();
        });
    }

    @Bean
    RabbitStreamTemplate orderStreamTemplate(Environment streamEnvironment) {
        return new RabbitStreamTemplate(streamEnvironment, "orders.events.stream");
    }

    @Bean
    RabbitListenerContainerFactory<StreamListenerContainer> orderStreamFactory(
            Environment streamEnvironment) {
        return new StreamRabbitListenerContainerFactory(streamEnvironment);
    }
}
~~~

In production applications, **host, port, credentials, and TLS** must come from environment configuration or a secrets manager. The **Environment** bean is the native stream connection; it is **not** Spring's **Environment** storing application properties. **StreamAdmin** handles provisioning, **RabbitStreamTemplate** is the producer, and **orderStreamFactory** creates stream consumers for **@RabbitListener**.

**Caution:** With a **7-day** retention, older data can be evicted by segment; a consumer that stays down too long risks being unable to replay lost offsets. Retention windows must match processing latency, replay expectations, and audit requirements.

### 5.2. Producer: Sending Data Asynchronously

~~~java
import java.util.concurrent.CompletableFuture;
import org.springframework.rabbit.stream.producer.RabbitStreamTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderStreamPublisher {
    private final RabbitStreamTemplate template;

    public OrderStreamPublisher(RabbitStreamTemplate template) {
        this.template = template;
    }

    public CompletableFuture<Boolean> publish(String eventJson) {
        return template.convertAndSend(eventJson);
    }
}
~~~

Example of a caller inspecting the publish outcome:

~~~java
publisher.publish("{\"type\":\"OrderCreated\",\"orderId\":\"order-42\"}")
        .whenComplete((confirmed, error) -> {
            if (error != null) {
                // Log + handle failure to retry safely.
                return;
            }
            if (!Boolean.TRUE.equals(confirmed)) {
                // Publish signal has not been confirmed as successful.
                return;
            }
            // Broker confirmed the publish; consumer may not have finished processing yet.
        });
~~~

**RabbitStreamTemplate** returns **CompletableFuture&lt;Boolean&gt;**; the producer must inspect both the boolean result and any exception. When publishing fails or returns an ambiguous outcome, retrying can create duplicate messages if the earlier publish was actually persisted. For critical events, pair this with an **eventId**, outbox/deduplication, and an explicit publish-failure policy.

Unlike `RabbitTemplate` which takes exchange + routing key arguments, `RabbitStreamTemplate` in this example is initialized for **one `streamName`**. If you need native messages, use **send(com.rabbitmq.stream.Message)** and the client's builder; if you need multiple streams, create corresponding templates or a suitable abstraction.

### 5.3. Consumer: `@RabbitListener` Using a Stream Container

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderAuditConsumer {

    @RabbitListener(
            id = "order-audit-stream-listener",
            queues = "orders.events.stream",
            containerFactory = "orderStreamFactory")
    public void onEvent(String eventJson) {
        System.out.println("Audit received event: " + eventJson);
        // In practice: parse JSON, validate schema, deduplicate, and write to DB.
    }
}
~~~

**`containerFactory="orderStreamFactory"` is essential.** If you omit this attribute in an application whose default listener factory is a traditional AMQP factory, the method may run under the wrong consumption mechanism and lose native stream behavior.

When using **StreamRabbitListenerContainerFactory**, current Spring AMQP documentation directly supports only **id**, **queues**, **autoStartup**, and **containerFactory** on the annotation; attributes from traditional listeners such as **concurrency** can be ignored. **Each stream listener container consumes one stream name**, so do not pass multiple queue names expecting it to behave like `SimpleRabbitListenerContainer`.

### 5.4. Customizing Read Position and Tracking Offsets

Native consumers can configure where reading starts via **OffsetSpecification** and an offset tracking strategy. Below is an **advanced option** when you want control over replay and checkpointing; it replaces the default listener factory from Example 5.3 when practicing:

~~~java
@Bean
RabbitListenerContainerFactory<StreamListenerContainer> replayFactory(
        Environment streamEnvironment) {
    StreamRabbitListenerContainerFactory factory =
            new StreamRabbitListenerContainerFactory(streamEnvironment);
    factory.setNativeListener(true);
    factory.setConsumerCustomizer((id, builder) -> builder
            .name("audit-replay-consumer")
            .offset(OffsetSpecification.first())
            .manualTrackingStrategy());
    return factory;
}
~~~

~~~java
@RabbitListener(
        id = "audit-replay-listener",
        queues = "orders.events.stream",
        containerFactory = "replayFactory")
public void onNativeEvent(
        com.rabbitmq.stream.Message message,
        com.rabbitmq.stream.MessageHandler.Context context) {

    // Convert and process the message into the DB or application service.
    processAndCommit(message);
    context.storeOffset();  // Checkpoint only after processing succeeds.
}
~~~

In the snippet above, **processAndCommit(message)** is business logic you implement; it must complete its work before checkpointing. **setNativeListener(true)** exposes the native message and **Context**, including manual offset storage. **OffsetSpecification.first()** illustrates replaying from the earliest offset **still present**; when building a normal recovery consumer, specify how stored/initial offsets should work and verify exact client behavior for your configuration.

Offsets stored in the broker or separate storage **do not participate in** your database transaction. If the DB update commits and the process stops before **storeOffset()**, the event can be read again. Consumers must be **idempotent**; offsets alone cannot provide cross-system exactly-once guarantees.

### 5.5. Partial Auto-Configuration in Spring Boot

In a Spring Boot application with RabbitMQ Streams support and the right dependencies, you can configure the default template's stream name with a property:

~~~yaml
spring:
  rabbitmq:
    stream:
      name: orders.events.stream
~~~

Spring Boot can create/configure a **RabbitStreamTemplate** bean from this property and available converters/customizers; if you define your own bean for the same purpose, avoid duplicate definitions and check the auto-configuration conditions of **your exact Boot version**. This property **does not replace** the need for the stream queue to exist, broker permissions, or a native stream listener factory when required.

## 6. Support Scope: What Is Supported and What Is Not?

A common design mistake is treating a stream like a classic/quorum queue with replay added. In reality, streams have **different semantics**, and the Spring module only maps a subset of traditional AMQP APIs onto streams.

| Capability | Classic/Quorum Queue + Spring AMQP (AMQP 0.9.1) | RabbitMQ Streams + `spring-rabbit-stream` |
| --- | --- | --- |
| **Sending messages** | `RabbitTemplate` with exchange/routing key | `RabbitStreamTemplate` publishes to a stream via native protocol |
| **Receiving messages** | Simple/Direct listener container, `@RabbitListener` | `StreamListenerContainer` or `StreamRabbitListenerContainerFactory`, `@RabbitListener` with specific limits |
| **Data after consumption** | ACK typically removes the message from the queue | Reading is **non-destructive**; data stays until retention eviction |
| **Choosing read position** | Normally delivers unacked/queued messages | Can pick an **offset** and replay retained data |
| **Multiple consumers reading the same data** | Usually requires separate queues so each group gets a copy | Independent consumers read the same stream at their own pace |
| **Message TTL** | Available on compatible queue types | **No per-message TTL**; uses stream-level retention |
| **Message/consumer priority** | Supported in certain queue models | **Not supported** under stream semantics |
| **Dead-letter exchange (DLX)** | Available on compatible queue types | **Stream queues do not support traditional queue-style DLX** |
| **Traditional Ack/Nack/requeue** | Controls redelivery/removal in the queue | Native streams use **offsets/checkpoints**, with no 1:1 mapping |
| **Listener retry** | Standard AMQP retry interceptors and recoverers | Supports **stateless retry** via `StreamListenerContainer`; **no container stateful retry** |
| **Super stream** | Not a traditional queue topology | Supported for partitioned topology and consumption via native stream client |
| **Micrometer Observation** | AMQP observation hooks available | Supported on `RabbitStreamTemplate`/stream listeners from the corresponding release |

**Limitations to verify specifically:**

1. **Do not rely on traditional queue DLQ:** If an event cannot be processed, the application should route it to a dedicated **error stream/queue**, record failure state, or run recovery workflows. Do not simply set **x-dead-letter-exchange** on a stream expecting the broker to dead-letter like a classic/quorum queue.
2. **Do not use TTL/priority as business policy:** Streams operate via retention and sequential log consumption. Delays, deadlines, delayed retries, or prioritization generally belong elsewhere.
3. **Do not copy traditional listener attributes blindly:** **concurrency** on `@RabbitListener` and several AMQP container options can be ignored by the stream factory. Use a **consumer customizer**, partitions/super streams, and proper `Environment` configuration.
4. **Do not confuse checkpoints with destructive ACKs:** An offset only marks read progress; the message remains in the log until removed by retention.
5. **Do not rely on traditional AMQP transactions:** Do not assume setting **channelTransacted** or `RabbitTemplate` transactions creates an atomic transaction across a native stream, a database, and external services. Duplicate deliveries/writes remain possible, so outbox and idempotency are still needed.

With an **AMQP 0.9.1 client connecting to a stream queue**, acknowledgments exist for flow-control credit, but they do not turn the stream into a classic queue. During design, explicitly choose either a **native stream consumer** or an **AMQP consumer on a stream queue**, and avoid conflating ACK with `storeOffset`.

## 7. Super Streams: When Do You Need Partitioning?

A single stream suffices for many workloads. When throughput or consumer count outgrows one stream, a **super stream** splits a logical stream into multiple **partition streams**. Producers route messages by routing key; consumer groups read the partitions and can still preserve ordering **within each partition**.

~~~mermaid
flowchart LR
    P["Order Event Producer"] --> H{"Route by orderId"}
    H --> P0[("orders-0")]
    H --> P1[("orders-1")]
    H --> P2[("orders-2")]
    P0 --> C0["Partition 0 Consumer"]
    P1 --> C1["Partition 1 Consumer"]
    P2 --> C2["Partition 2 Consumer"]
~~~

For example, events for **orderId=42** always route to the same partition so consumers observe that order's state transitions in sequence. **Cross-partition ordering is not guaranteed**, and changing partition counts or routing functions can alter key placement. Design schemas, partitioning keys, and idempotency before production rollout.

Spring AMQP supports declaring a **SuperStream** topology (such as a **`new SuperStream("orders", 3)`** bean when `RabbitAdmin` is active), and **RabbitStreamTemplate** provides routing support for super streams. A native **StreamListenerContainer** can consume super streams with **single active consumer** semantics per consumer group name. To control actual concurrency, besides super stream concurrency settings you must also consider **Environment** configuration; do not substitute traditional `@RabbitListener` `concurrency` attributes.

Move to super streams only after measuring single-stream throughput, key distribution, and latency. Partitioning adds operational complexity around administration, consumer coordination, lag monitoring, and partition changes.

## 8. Retries, Offset Storage, and Reliable Error Handling

Spring AMQP Streams participates in asynchronous architectures just like traditional `RabbitTemplate`/`@RabbitListener`, but requires a recovery strategy **grounded in logs and checkpoints**:

| Scenario | Risk | Appropriate Handling |
| --- | --- | --- |
| DB commits before producer publishes event | Lost event despite business success | **Transactional outbox**: persist business data and an outbox row in the same DB transaction, then publish asynchronously |
| Producer publishes but misses confirm | Risk of duplicates on retry | **eventId/publishingId**, deduplication where appropriate, bounded retries; never assume confirm timeout means broker did not persist |
| Consumer updates DB but crashes before storing offset | Event may be re-read on restart | Checkpoint after commit, idempotent handlers keyed by `eventId`, or safe external side-effect design |
| Consumer hits transient errors | Risk of stalling at one offset or skipping bad data silently | Bounded **stateless retry** with backoff and timeouts; beyond threshold, record failure or route to a controlled recovery channel |
| Malformed schema or unprocessable message | Infinite retries stall progress | Isolate poison events into a separate **error queue/stream**, keep metadata and failure reason, enable manual replay |
| Consumer stays offline longer than retention | Older offsets may no longer exist | Size retention properly, monitor consumer lag, snapshot/bootstrap from source of truth if needed |

Spring's **stateless retry** is an interceptor mechanism that retries inside listener invocation on error; it is not a broker feature that dead-letters native streams automatically. Spring AMQP documentation highlights **StreamRetryOperationsInterceptorFactoryBean** and **StreamMessageRecoverer** for handling native messages; **stateful retry** is not supported on stream listener containers.

For sensitive operations (charging funds, confirming payments, issuing invoices), always treat **at-least-once delivery and replay** as potential duplicate triggers. Choose a stable **eventId**, track outcomes by `eventId`, and enforce unique constraints or idempotency keys in downstream systems. Storing offsets alone cannot make these operations exactly-once.

## 9. Observing and Operating Streams

In a native stream pipeline, beyond business outcomes, monitor:

- **Publish rate/confirms/failures:** how fast producers publish, how the broker confirms, and whether repeated failures occur.
- **Stream length, retention, and disk usage:** log size, growth rate, when old segments are evicted, and disk saturation risk.
- **Consumer offsets and lag:** how far each group has progressed relative to the latest retained offset. Zero lag does not guarantee downstream side effects outside the broker succeeded.
- **Retries and poison events:** error counts, records routed to error streams/queues, recovery duration, and detected duplicate rates.
- **Topology and connections:** port 5552, TLS, advertised host, stream leader/replicas, partition count, and single active consumer status.

Since Spring AMQP **3.0.5**, **RabbitStreamTemplate** and stream listeners support **Micrometer Observation**. You can enable **observationEnabled** on the template, container, or listener factory to emit observations; when observations are enabled, older container timers are superseded by observations and may be disabled to avoid double counting. Combine logs containing **correlationId/eventId**, metrics, and traces to isolate producer, connection, consumer, and business failures.

Monitoring stream length **differs** from monitoring queue depth: streams retain data according to retention rules, so a large stream does not automatically mean consumers are stuck. **Consumer lag and offset progression rate** usually reflect processing health much better.

## 10. Choosing the Right Technology for the Problem

| Requirement | Preferred Choice | Reason |
| --- | --- | --- |
| Sending emails, running jobs, orchestrating retries with DLX/TTL | **Classic/quorum queue + `RabbitTemplate`/`@RabbitListener`** | Easy work-queue semantics, message deletion on ACK, DLX, and queue-level retry rules |
| Storing event history for replay across multiple consumer groups | **RabbitMQ Streams + `spring-rabbit-stream`** | Append-only log, multiple independent consumers, offset management |
| High-throughput events exceeding a single stream | **Super streams** | Partitions throughput and consumers while preserving per-partition ordering |
| Already using Spring Cloud Stream binder and exploring streams | **Verify binder version and supported properties** | The binder is a separate abstraction with version-specific stream support |
| Requiring immediate synchronous responses | **REST/gRPC or suitable synchronous communication** | Native streams do not turn an asynchronous workflow into a synchronous RPC transaction |

**Practical example:** An e-commerce system can use a quorum queue for the **SendConfirmationEmail** command while storing **OrderPaid** events in a stream so Analytics, Audit, and Fraud Detection each read the same history with independent offsets. Both models can coexist cleanly in one RabbitMQ cluster as long as topology, retention, and connectivity are managed consistently.

## 11. Hands-On Practice Exercises

1. **Initialize a stream:** Enable **rabbitmq_stream**, verify port 5552, and declare **orders.events.stream** with 7-day retention via `StreamAdmin`. Inspect the stream in RabbitMQ Management.
2. **Publish:** Call **`RabbitStreamTemplate.convertAndSend`** multiple times; inspect the **`CompletableFuture&lt;Boolean&gt;`** results and log successful vs. failed publishes.
3. **Consume and replay:** Create a listener using **StreamRabbitListenerContainerFactory**. Run once from the earliest offset and record output; change the offset specification, launch another consumer, and compare the records read.
4. **Verify boundaries:** Try configuring a traditional AMQP container attribute on `@RabbitListener` such as **concurrency**, and check the documentation for why it does not apply identically to `StreamListenerContainer`. Analyze why classic-queue DLX/TTL should not be relied upon here.
5. **Idempotency:** Simulate a consumer finishing a DB write and crashing before **storeOffset()**. Restart it and add a table holding **eventId** with a unique constraint to ensure no duplicate records are created.
6. **System design:** Partition events by **orderId** across three partitions of a super stream; explain when ordering is preserved, when it is not, and how to monitor per-partition consumer lag.

### Self-Check Questions

- How does **RabbitStreamTemplate** differ from **RabbitTemplate** in transport and capabilities? Why is adding the dependency alone not enough for native connectivity?
- Why can consumer B still read an event from a stream after consumer A has already processed it?
- If a stream retains data for 7 days but a consumer is offline for 10 days, what can happen?
- When is **StreamAdmin** needed instead of declaring **`QueueBuilder.stream()`** alone?
- Why can you not copy classic-queue **dead-letter exchange, message TTL, and stateful retry** configurations directly onto a stream?
- Does a successful publisher confirm plus a successful consumer `storeOffset` mean the database transaction ran exactly once?

## Official References

- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): Spring components, stream declaration, publishing, listeners, super streams, retries, and observation.
- [Spring AMQP — Stream listener container attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): listener container attributes by type.
- [Spring Boot — RabbitMQ AMQP and stream template](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starters and auto-configuration per Boot version.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): semantics, retention, offsets, and supported/unsupported features.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): plugin setup, native protocol, TCP listeners, TLS, advertised host, and connection configuration.
- [Spring Cloud Stream RabbitMQ binder](https://docs.spring.io/spring-cloud-stream/reference/rabbit/rabbit_overview/rabbitmq-stream-consumer.html): stream support scope when using the binder, a separate abstraction.

---

**Key takeaways:** **spring-rabbit-stream** integrates Spring with **native RabbitMQ Streams**, using **RabbitStreamTemplate** to publish and **StreamListenerContainer/@RabbitListener** with a matching factory to consume. **A stream is an append-only log** supporting replay, retention, and offsets; it lacks classic/quorum queue semantics such as **per-message TTL, priorities, DLX, destructive ACKs, and stateful retries**. Match versions within the same family, design for idempotency, and store offsets at the right point for reliable asynchronous processing.
