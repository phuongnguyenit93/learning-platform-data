# Single Active Consumer in RabbitMQ Super Streams

## 1. Why Is Single Active Consumer Needed When Using Super Streams?

In **SPRING_AMQP**, applications commonly send messages with `RabbitTemplate` or `RabbitStreamTemplate` and receive them with `@RabbitListener` or a listener container. For asynchronous workloads requiring history retention, replay, and high throughput, RabbitMQ provides **Streams**: messages stay in a durable log, and consumers read by **offset** rather than removing messages upon ACK like traditional queues.

A **super stream** splits one logical stream into multiple **partition streams** to increase throughput and scalability. This introduces two simultaneous requirements:

1. Parallel processing **across** partitions.
2. Preventing multiple replicas of the same application from processing the **same partition** concurrently during horizontal scaling or failover.

The **Single Active Consumer (SAC)** feature of the RabbitMQ Stream protocol addresses the second requirement. When consumers share the **same consumer group name**, the broker allows **only one active consumer per partition stream**; the remaining consumers wait on standby to take over if the active consumer stops.

> **Key point:** On a super stream with three partitions, SAC can allow **three active consumers within one group**—one per partition. It **does not** restrict the entire super stream to a single active consumer, nor does it guarantee global ordering across partitions.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish streams, super streams, partitions, composite consumers, and Single Active Consumer groups.
- Explain **consumer names**, active/standby roles, failover, rebalancing, offset tracking, and per-partition message ordering.
- Create a super stream, publish events routed by `orderId`, and implement SAC using both the **RabbitMQ Stream Java Client** and **Spring AMQP `StreamListenerContainer`**.
- Identify limits around concurrency, checkpointing, redeliveries, error handling, and differences from classic/quorum `@RabbitListener` queues.
- Design observability and practical tests for scaling instances up/down or dropping connections.

Running example throughout: an `orders-projection` application consumes order events from a 3-partition super stream `orders.super`. Multiple application replicas run concurrently, yet only one consumer per partition in the `orders-projection-v1` group is allowed to be active.

## 2. How Do Super Streams and Partitions Work?

A **RabbitMQ stream** is an append-only log: messages can be read repeatedly while within retention, and consumer processing does not directly delete messages from the log. A **super stream** is a logical entity spanning multiple constituent streams, wired via an exchange, partition streams, and bindings.

Example creating `orders.super` with 3 partitions:

```text
orders.super (logical super stream)
  |
  +-- orders.super-0   (partition stream)
  +-- orders.super-1   (partition stream)
  +-- orders.super-2   (partition stream)
```

The producer picks a **routing key** (such as `orderId`). Under configured consistent hash routing, messages sharing the same key route to the same partition, allowing ordering **within that partition** for events belonging to a single order.

```mermaid
flowchart LR
    P["Order publisher"] -->|"routing key: orderId"| X["Super stream<br/>orders.super"]
    X -->|"hash/orderId"| S0["orders.super-0"]
    X -->|"hash/orderId"| S1["orders.super-1"]
    X -->|"hash/orderId"| S2["orders.super-2"]
    S0 --> C0["SAC active: partition 0"]
    S1 --> C1["SAC active: partition 1"]
    S2 --> C2["SAC active: partition 2"]
```

Distinguish these properties clearly:

| Property | Scope |
| --- | --- |
| **Write/read offset order** | Within **one** partition stream. |
| **Ordering by `orderId`** | Preserved per partition if producers always apply the same routing key/strategy and consumer logic does not reorder internally. |
| **Order across the entire super stream** | **No** total global order exists across partitions. |
| **Offset** | A value **specific to each partition**, not a shared counter across the super stream. |
| **Retention** | Governed by stream policies; storage does not wait for consumer ACKs to remove messages. |
| **SAC** | Designates one active consumer **per partition per consumer name/group**. |

Picking the wrong partition key—such as a random UUID per event instead of `orderId`—scatters one order's events across multiple partitions, breaking business-order guarantees. Changing partition counts or routing algorithms can also relocate existing keys; plan migrations and ordering guards when scaling topology.

## 3. What Exactly Does SAC on a Super Stream Mean?

### 3.1. Consumer Groups Are Identified by `name`

In the RabbitMQ **Stream Java Client**, two calls are essential:

```java
environment.consumerBuilder()
        .superStream("orders.super")
        .name("orders-projection-v1")
        .singleActiveConsumer()
        // ...
        .build();
```

- `superStream("orders.super")`: instructs the library to consume all partitions of the logical stream.
- `name("orders-projection-v1")`: the **application group** name; **required** for SAC and also serves as the offset-tracking key.
- `singleActiveConsumer()`: enables SAC across each partition's consumers.

**Every replica processing the same projection must use the exact same `name`.** If instance A uses `orders-projection-v1` and instance B uses `orders-projection-v2`, RabbitMQ treats them as **two separate groups**, giving each group its own active consumer per partition and **delivering events to both**. That works when a separate analytics app wants independent fan-out, but is a bug if your goal is HA/scaling for one business workload.

### 3.2. Composite Consumers and Per-Partition Active Consumers

A super stream consumer is a **composite consumer**: the client discovers the partition list and creates internal consumers for each partition.

Suppose 3 JVMs (A, B, C) each create one composite consumer with the same `name`:

```text
                           Group "orders-projection-v1"
Partition              JVM A          JVM B          JVM C
orders.super-0       ACTIVE         standby        standby
orders.super-1       standby        ACTIVE         standby
orders.super-2       standby        standby        ACTIVE
```

This is only **one possible assignment**. The broker may distribute them differently, and a single JVM may hold active status on multiple partitions. Each JVM opens three internal consumers (9 total), yet in this group **at most 3 consumers are active**—one per partition.

| Partitions | JVMs in the same group | Internal consumers potentially created | Max active consumers in group |
| --- | --- | --- | --- |
| 3 | 1 | 3 | 3 |
| 3 | 2 | 6 | 3 |
| 3 | 3 | 9 | 3 |
| 3 | 5 | 15 | 3 |

These numbers assume each JVM creates **one** composite consumer; if a framework creates multiple composite consumers per JVM, internal consumer counts change, while the rule of **one active per partition per group** stays invariant.

### 3.3. What Happens When an Active Consumer Disconnects?

1. Instance A is active on `orders.super-0`.
2. A stops, crashes, or drops its connection and the broker detects the consumer is gone.
3. The broker selects a standby consumer **with the same name** registered on partition 0—say instance B.
4. B becomes active and resumes from the **stored offset / appropriate resume point**.
5. Other partitions keep their own active consumers and continue processing undisturbed.

```mermaid
sequenceDiagram
    participant A as JVM A / active p0
    participant B as JVM B / standby p0
    participant R as RabbitMQ partition 0
    R->>A: Deliver offsets 100, 101, 102
    A->>R: Store tracked offset (e.g., 100)
    A--xR: JVM A stops or loses connection
    R->>B: Promote B to active
    B->>R: Resume from valid tracked point
    R->>B: May redeliver 101, 102...
    Note over B,R: Idempotency handles redeliveries safely
```

**SAC provides active/standby failover and continuity—it does not turn processing into exactly-once.** If the checkpoint lags behind actual processing, B may re-read events A already processed; if the app checkpoints **before the DB transaction commits**, unapplied effects risk being skipped.

## 4. SAC Is Not Standard Queue Single Active Consumer

RabbitMQ offers **Single Active Consumer** on classic/quorum queues over AMQP 0-9-1, configured via the `x-single-active-consumer=true` queue argument. Despite sharing a name, **the Stream API and consumption model are different**.

| Question | Classic/quorum queue SAC | Stream protocol SAC / super stream |
| --- | --- | --- |
| Enabling SAC | `x-single-active-consumer=true` argument at declaration | `ConsumerBuilder.singleActiveConsumer()` with `name`, or Spring stream container API |
| Scope | One active consumer for the **queue** | One active consumer **per partition** in the **group** sharing a name |
| Read position | Message deliveries, ACK/NACK, requeue | **Offsets** on an append-only log; replayable |
| Message after handling | Normally removed from queue after ACK | Remains in stream until retention deletes it |
| When consumer fails | UnACKed deliveries can be requeued/redelivered | Another consumer takes over from offset/tracking |
| `@RabbitListener` integration | `SimpleMessageListenerContainer`/`DirectMessageListenerContainer` | `StreamListenerContainer` or `StreamRabbitListenerContainerFactory` |

**Do not** attach `x-single-active-consumer=true` to individual stream partitions assuming that configures **stream-protocol group SAC**. In this lesson, use the SAC API of the **RabbitMQ Stream Java Client**.

## 5. Preparing the Environment

### 5.1. Version and Plugin Requirements

- RabbitMQ **3.11 or newer** for super streams and Stream Java Client Single Active Consumer.
- RabbitMQ Stream plugin enabled and stream protocol endpoint (default port **5552**) reachable; AMQP 0-9-1 typically uses port **5672**.
- Java 17+ is a sound baseline; match `spring-rabbit-stream` to your `spring-amqp`/`spring-rabbit` and Stream Java Client versions.
- A dedicated test broker or cluster—never delete/re-create production super streams during exercises.

Example with RabbitMQ CLI and admin permissions:

```bash
rabbitmq-plugins enable rabbitmq_stream rabbitmq_stream_management
rabbitmq-streams add_super_stream orders.super --partitions 3
```

The second command creates the logical super stream along with its partition streams and bindings. Where topology already exists, **do not recreate it on every application startup**. You can alternatively provision via the Stream Java Client's `Environment.streamCreator()` or Spring's `SuperStream` bean with `RabbitAdmin`—pick **one** topology owner.

### 5.2. Maven Dependencies

In a Spring Boot app managing dependency versions:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.amqp</groupId>
    <artifactId>spring-rabbit-stream</artifactId>
</dependency>
```

If running the **pure Java Client** without Spring's stream integration, depend directly on `com.rabbitmq:stream-client`. Never mix mismatched versions of `spring-rabbit`, `spring-rabbit-stream`, and the RabbitMQ Stream Java Client on the classpath.

### 5.3. Initializing `Environment`

`Environment` belongs to the **RabbitMQ Stream Java Client** (distinct from `org.springframework.core.env.Environment`). It manages stream protocol connections, producers/consumers, and client resources.

```java
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamConnectionConfig {
    @Bean(destroyMethod = "close")
    Environment rabbitStreamEnvironment() {
        return Environment.builder()
                .host("localhost")
                .port(5552)
                .username("guest")
                .password("guest")
                // Allows stream container concurrency to scale as intended
                // per Spring AMQP documentation.
                .maxConsumersByConnection(1)
                .build();
    }
}
```

The snippet above is strictly for local testing: RabbitMQ blocks remote logins for `guest` by default. In production, use dedicated credentials, TLS, vhosts, and permitted endpoints. `maxConsumersByConnection(1)` increases connection counts when running multiple consumers; balance it against connection limits, resources, and throughput.

## 6. Example 1: Pure RabbitMQ Stream Java Client

This lets you see the full API and SAC mechanics on a super stream directly.

### 6.1. Producer Selecting Partition by `orderId`

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.Message;
import com.rabbitmq.stream.Producer;
import java.nio.charset.StandardCharsets;

// Environment has already been initialized by the application.
Producer producer = environment.producerBuilder()
        .superStream("orders.super")
        .routing(message -> message.getApplicationProperties()
                .get("orderId").toString())
        .producerBuilder()
        .build();

String orderId = "ORDER-1001";
String payload = "ORDER-1001|EVT-0001";

Message message = producer.messageBuilder()
        .applicationProperties()
            .entry("orderId", orderId)
        .messageBuilder()
        .addData(payload.getBytes(StandardCharsets.UTF_8))
        .build();

producer.send(message, confirmation -> {
    if (confirmation.isConfirmed()) {
        System.out.println("Broker confirmed publish: " + payload);
    } else {
        System.err.println("Publish not confirmed: " + payload);
    }
});

// In real applications, close the producer when no longer needed.
```

Key observations:

- `superStream("orders.super")` uses the Stream Java Client's partition routing.
- Pass the same `orderId` consistently as the routing key so events for one aggregate land in the same partition under the current topology.
- `Producer#send` reports publish status via an **asynchronous confirmation** callback. Do not close the producer right after `send` without waiting for or coordinating confirmations.
- When confirmations drop, outcomes can be unknown; combine an outbox, appropriate publisher deduplication, and consumer idempotency.

In the Stream Java Client, **producer deduplication** uses **producer name + publishing ID** with strict ordering requirements on publishing IDs. This is separate from **consumer SAC**; SAC does not replace producer-side deduplication.

### 6.2. Consumer Registering for SAC

Run the following across **multiple processes/JVMs** sharing the exact same `consumer name`:

```java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;

Consumer consumer = environment.consumerBuilder()
        .superStream("orders.super")
        .name("orders-projection-v1")
        .singleActiveConsumer()
        .offset(OffsetSpecification.first())
        .messageHandler((context, message) -> {
            String payload = new String(
                    message.getBodyAsBinary(), StandardCharsets.UTF_8);

            // Demo processes synchronously; production calls an idempotent service.
            System.out.printf(
                    "partition=%s offset=%d payload=%s%n",
                    context.stream(), context.offset(), payload);
        })
        .build();

// Consumer lives for the application's lifetime.
// On shutdown: consumer.close(); environment.close() (if app-owned).
```

In this configuration:

- `name("orders-projection-v1")` must match across every JVM in the group.
- `singleActiveConsumer()` ensures the broker keeps only one active consumer **per partition** in the group.
- `offset(OffsetSpecification.first())` sets the start position when **no tracked offset exists yet**. Once the name has a stored offset on the broker, the client prioritizes resuming from that stored offset.
- **Automatic offset tracking** is enabled by default for named consumers. Ensure handler work completes properly before letting offsets advance.

This snippet only prints output; it does **not** automatically guarantee business transactions or once-only event execution. Because streams retain logs after reading, replaying later is possible with a fresh consumer and appropriate offset policy (paying attention to distinct group names and resume points).

## 7. Example 2: Spring AMQP `StreamListenerContainer`

Spring AMQP supports the RabbitMQ Stream plugin via `spring-rabbit-stream`. For super streams, call **`StreamListenerContainer.superStream(...)`** to enable SAC. This fits cleanly when using Spring Boot, dependency injection, `RabbitTemplate`/`RabbitStreamTemplate`, and business services.

### 7.1. Container Bean Listening to a Super Stream

```java
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import java.nio.charset.StandardCharsets;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.rabbit.stream.listener.StreamListenerContainer;

@Configuration
public class OrderStreamListenerConfig {

    @Bean
    StreamListenerContainer ordersSuperStreamListener(
            Environment rabbitStreamEnvironment,
            OrderProjectionService service) {

        StreamListenerContainer container =
                new StreamListenerContainer(rabbitStreamEnvironment);

        // logical super stream, consumer group name, concurrency
        container.superStream(
                "orders.super", "orders-projection-v1", 3);

        container.setupMessageListener(message -> {
            String payload = new String(
                    message.getBody(), StandardCharsets.UTF_8);

            // Synchronous call to a Spring-injected transactional service.
            service.applyIdempotently(payload);
        });

        // Initial position when the group has no stored offset yet.
        container.setConsumerCustomizer((id, builder) ->
                builder.offset(OffsetSpecification.first()));
        return container;
    }
}
```

`OrderProjectionService` is your business service (shown in section 9); this assumes the bean is present in the Spring context. The listener container implements `SmartLifecycle`, so Spring starts and stops it alongside the application context when configured properly.

### 7.2. Meaning of the `concurrency` Parameter

`container.superStream("orders.super", "orders-projection-v1", 3)` lets the framework create composite consumers for the super stream with concurrency set to 3. **Container concurrency is not a global count of active consumers**:

- The broker assigns active/standby roles **per partition** across all consumers sharing the same name.
- The partition count caps the maximum **useful active consumers** in a group.
- Per Spring AMQP documentation, when `concurrency > 1`, effective parallelism also depends on `Environment.maxConsumersByConnection`. To achieve full concurrency, the docs advise setting `maxConsumersByConnection(1)`.
- One process may own multiple active partitions or zero active partitions depending on broker assignment.

**Never** look at classic-queue `@RabbitListener(concurrency = "3")` and assume Spring stream containers interpret that annotation attribute identically. Spring stream listeners only support a limited set of annotation attributes; configure super streams and concurrency **on the stream container**.

### 7.3. Declaring Topology via Spring or CLI

In addition to the CLI command in section 5, Spring AMQP offers a `SuperStream` abstraction:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.rabbit.stream.config.SuperStream;

@Bean
SuperStream ordersSuperStream() {
    return new SuperStream("orders.super", 3);
}
```

`RabbitAdmin` can pick up a `SuperStream` bean to declare the logical exchange and partition streams. However, `RabbitAdmin` uses an **AMQP 0-9-1 connection**, whereas `StreamListenerContainer` uses the **stream protocol**. If your application contains only stream components and opens no AMQP connection, do not assume `RabbitAdmin` will run automatically: use standalone/CLI provisioning or configure declarations explicitly. **Pick only one provisioning method** in the lab.

`SuperStream` lives in Spring AMQP's `org.springframework.rabbit.stream.config` package. Exact declaration APIs and topology management depend on your `spring-rabbit-stream`/`spring-rabbit` version; check the docs matching your project's BOM.

## 8. Offset Tracking Is Essential to Failover

Unlike classic queues, Stream protocol consumers **do not ACK to delete messages**. Consumers record progress via **offset tracking**, stored either on the broker or in an external store owned by the application.

### 8.1. Automatic Offset Tracking

When a consumer has a `name`, the Java Client enables **automatic tracking** by default:

```java
Consumer consumer = environment.consumerBuilder()
        .superStream("orders.super")
        .name("orders-projection-v1")
        .singleActiveConsumer()
        .autoTrackingStrategy()
            .messageCountBeforeStorage(30_000)
            .flushInterval(java.time.Duration.ofSeconds(10))
        .builder()
        .messageHandler((context, message) -> {
            processSynchronously(message); // must finish before returning
        })
        .build();
```

This configuration is **illustrative**. On a super stream, the Java Client scales `messageCountBeforeStorage` across partitions: `30,000` on a 3-partition super stream corresponds to roughly 10,000 messages per partition before triggering a store. The flush interval guarantees periodic saves; tune values from measurements and replay requirements rather than hardcoding across all workloads.

In a SAC flow, when a consumer becomes active, the client fetches the stored offset to resume; when losing active status, it attempts to flush its latest progress. Even so, the stored offset can **lag behind** the last processed message, meaning failover can redeliver a trailing slice.

```text
Partition p0:
offset:        100  101  102  103  104
DB committed:   ✓    ✓    ✓
stored offset:          100
Disconnect --> new active consumer may re-read 101, 102
```

**Design for idempotency**, such as a unique `eventId` and a DB transaction committing both the processed marker and the projection update.

### 8.2. Manual Tracking for Explicit Progress Control

The Java Client supports `manualTrackingStrategy()` and `MessageHandler.Context.storeOffset()`:

```java
Consumer consumer = environment.consumerBuilder()
        .superStream("orders.super")
        .name("orders-projection-v1")
        .singleActiveConsumer()
        .manualTrackingStrategy()
        .builder()
        .messageHandler((context, message) -> {
            // Only call storeOffset after business/DB commit succeeds.
            processSynchronouslyAndCommit(message);
            context.storeOffset();
        })
        .build();
```

This pattern expresses **operation ordering**, not a full production setup. When combining manual tracking with SAC, the application must handle **active/inactive state transitions**—especially via `consumerUpdateListener`—to resolve the resume offset and save the final offset when losing active ownership. Never assume the library knows “the last successfully processed offset” if your handler dispatches work to another thread.

With super streams, always call **`context.storeOffset()`** so the client knows which partition you are checkpointing. Never call a super-stream-wide `Consumer.store(long)`: numeric offsets have no partition-independent meaning. Server-side stored offsets are tracked per consumer name and stream/partition.

### 8.3. External Offset Store

When recovery must stay strictly consistent with a database, store `(group_name, partition_stream, last_processed_offset)` in the DB **in the same transaction as the business update**. When a partition promotes to active, `consumerUpdateListener` reads that row and returns `OffsetSpecification.offset(lastProcessed + 1)` (or `first()`/`next()` per bootstrap policy if none exists).

Key rules:

- With an external store, set `noTrackingStrategy()` to disable server-side automatic tracking if you want **a single source of truth**.
- The consumer **still needs a `name`** to participate in the SAC group, even when offsets live outside the broker.
- Per-partition offset storage must be **atomic** with the protected side effect; updating the offset before DB commit risks losing work.
- Offsets may **not be contiguous** because logs contain non-message entries; never rely on `offset % N` to count exact business messages.

### 8.4. Comparing the Three Strategies

| Strategy | Benefits | Limitations / work required |
| --- | --- | --- |
| **Automatic tracking** | Easy to configure; client handles resume and SAC handoff. | May replay a recent window; requires synchronous completion before checkpointing and idempotency. |
| **Manual server-side tracking** | Application explicitly controls when offsets store. | Must handle active/inactive transitions, per-partition offsets, and store errors. |
| **External tracking** | Can commit offsets inside the DB transaction. | Requires per-partition storage, `noTrackingStrategy`, and `consumerUpdateListener` to resume. |

## 9. Business Reliability: SAC Is Not Exactly-Once

SAC only solves **one active consumer per partition per group at a time**—it does not automatically solve every reliability concern.

Suppose a listener processes `EVT-0001`, updates PostgreSQL, and crashes before saving the new offset. The standby consumer becomes active and can receive `EVT-0001` again.

### 9.1. Idempotency via DB Transactions

```sql
CREATE TABLE consumed_stream_events (
    group_name VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (group_name, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    event_count INTEGER NOT NULL DEFAULT 0
);

INSERT INTO order_projection(order_id, event_count)
VALUES ('ORDER-1001', 0);
```

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyIdempotently(String payload) {
        // Demo format: orderId|eventId.
        String[] values = payload.split("\\|", -1);
        if (values.length != 2 || values[0].isBlank()
                || values[1].isBlank()) {
            throw new IllegalArgumentException("Invalid event");
        }

        String orderId = values[0];
        String eventId = values[1];

        int claimed = jdbc.update("""
            INSERT INTO consumed_stream_events(group_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (group_name, event_id) DO NOTHING
            """, "orders-projection-v1", eventId);

        if (claimed == 0) {
            return; // Duplicate already committed in a prior run.
        }

        int rows = jdbc.update("""
            UPDATE order_projection
               SET event_count = event_count + 1
             WHERE order_id = ?
            """, orderId);

        if (rows != 1) {
            throw new IllegalStateException(
                    "Missing projection row for " + orderId);
        }
    }
}
```

The `consumed_stream_events` marker and `order_projection` update live **inside one transaction**. If updating the order fails, the marker rolls back; on replay after a DB commit, the duplicate insert returns 0 and skips incrementing the counter again. This works regardless of which JVM is currently active.

**Important:** never treat a unique key as a complete solution for business ordering. If the same `orderId` has events `v1, v2` emitted out of order by producers or processed asynchronously inside your app, add `aggregateVersion`/state-machine guards as well.

### 9.2. Do Not Use Queue-Style `nack/requeue` on Native Streams

In classic/quorum queue listeners, `basicAck`, `basicNack`, DLX, and `AmqpRejectAndDontRequeueException` are standard tools. With the **Stream protocol**:

- Reading does not delete messages from the stream; progress is tracked by **offset**.
- Business errors do not automatically route messages to a DLX just because a handler throws an exception.
- You must explicitly decide whether to **retry in the application**, halt/park the partition, log/persist failure state, or **publish to a dedicated failure stream/DLQ** via a producer for investigation.
- During replay, ensure messages neither repeat side effects nor stall the pipeline forever on one poison event.

Spring AMQP includes a retry interceptor for `StreamListenerContainer`/native stream messages in supporting versions, though **stateful retry** is not supported as on some traditional listener containers. Review the matching retry and recoverer mechanisms instead of copying classic-queue configs.

### 9.3. Processing Order Does Not Depend on the Broker Alone

An active consumer may receive messages strictly by offset, yet your application can still introduce race conditions if the handler does this:

```java
// Anti-pattern: dispatch to a thread pool and return immediately.
messageHandler((context, message) -> {
    executor.submit(() -> updateDatabase(message));
    // Callback returns before the DB commit happens.
});
```

Here, a higher offset can finish before a lower offset; checkpointing based on “dispatched” can skip past unfinished events. When per-aggregate ordering is needed:

- Process **sequentially per partition** or use an executor providing **per-key sequencing**.
- Advance checkpoints only along **contiguous completed offsets**, never skipping over failing offsets.
- Parallelize across partitions, not unboundedly within a **single** partition.
- Bound in-flight work, latency, and backpressure to protect resources.

## 10. Scaling, Failover, and Limits to Measure

### 10.1. More JVMs Do Not Always Raise Throughput

With 3 partitions, a group has at most 3 active consumers. Scaling from 3 to 10 JVMs adds standby consumers—it **does not** raise active parallelism past 3 partitions. To scale further, examine **partition topology** and business partitioning, bearing in mind that changing partition counts shifts routing-key mappings and requires migration.

### 10.2. One Instance Holding Multiple Active Partitions

The broker does not promise a strict 1-to-1 partition mapping even when instance count equals partition count. Assignment comes from registration/selection; observe real placement instead of relying on diagrams. When one JVM holds several active partitions, ensure sufficient worker threads and resources; `maxConsumersByConnection` influences client concurrency.

### 10.3. Failover Can Trigger Replay

Active-consumer handoff is not a distributed transaction between offsets and your DB. If the server-side stored offset lags behind DB commits, the newly promoted consumer will replay that trailing slice—making idempotency standard practice. If offsets race ahead of DB commits due to async handling or bad checkpointing, unfinished events can be skipped during normal operation.

### 10.4. Retention and Replay

Streams retain messages until retention deletes them by policy. If a consumer group stays offline longer than retention and its stored offset falls behind the earliest retained offset, expired history **cannot be recovered by SAC alone**. Monitor consumer lag, retention windows, disk space, and target recovery times.

### 10.5. Multiple Independent Groups

Groups `orders-projection-v1` and `fraud-analysis-v1` reading `orders.super` each get **one active consumer per partition per group**. That is intentional history fan-out; never name consumers after hostnames or pod IDs when multiple replicas should belong to the **same** logical group.

## 11. End-to-End Hands-On Lab

Set up the 3-partition `orders.super` from section 5, the producer from 6.1, and either the Java Client consumer or the Spring AMQP container from section 7. Run only one consumer implementation per process during testing to avoid accidental extra consumers.

### 11.1. Single-Instance Check

1. Start one consumer with name `orders-projection-v1`.
2. Send several events interleaving `ORDER-1001`, `ORDER-2001`, and `ORDER-3001`.
3. Log `context.stream()`, `context.offset()`, and `orderId`.
4. Verify events sharing an `orderId` land in the same partition and preserve broker publish order within that partition.

### 11.2. Multi-Instance Check with the Same Name

1. Start three JVMs A, B, and C sequentially, each configured with `name("orders-projection-v1")` and `singleActiveConsumer()`.
2. Observe the consumer group: each partition has **only one active**, with the rest on standby.
3. Publish more messages; every partition continues to be served.
4. If A, B, and C all process the exact same messages, check whether group names differ or `singleActiveConsumer()` was omitted.

### 11.3. Failover and Replay Check

1. Note a partition currently active on JVM A.
2. Abruptly stop A in the test environment.
3. Wait for the broker to detect the lost consumer and promote a standby on a surviving JVM.
4. Log offsets before and after handoff: you may see redelivered messages processed earlier whose offsets had not been stored yet.
5. Verify `consumed_stream_events` blocks duplicate side effects; if using manual tracking, inspect offset-saving rules and active/inactive callbacks.

### 11.4. Comparing Two Groups

Run a second group named `audit-v1` alongside `orders-projection-v1`. Both groups **independently read** all partitions, each maintaining its own active consumers. When scaling a single workload, all replicas of that workload must share the **same name**.

### 11.5. Checking Spring Container Concurrency

With `superStream("orders.super", "orders-projection-v1", 3)`:

- Measure active consumer distribution and throughput with `maxConsumersByConnection` properly configured.
- Try raising concurrency above the partition count; confirm there is still at most one active consumer per partition per group.
- Monitor connection count, CPU, throughput, and latency; higher concurrency consumes extra resources without raising throughput once bottlenecked by partition count.

### 11.6. Business Errors and Retention Check

Make the service intentionally throw an exception on a test payload and verify your actual strategy: does it retry, route to a failure stream, or get swallowed by the handler? Then restart a consumer from an earlier offset (within retention) and verify idempotency. Never delete real production data streams during testing.

## 12. Observability and Diagnostics

Recommended metrics and logs:

| Observability area | What to inspect |
| --- | --- |
| **Topology** | Logical super stream, partition count, leader/replicas, retention. |
| **SAC group** | Consumer name, active/standby status **per partition**, active failover count. |
| **Offsets** | Current read offset, processed/stored offset, lag gap, and per-partition progress. |
| **Business logic** | Processing latency, DB/HTTP errors, duplicate detections, retry counts, failure stream depth. |
| **Producer** | Publish confirms, timeouts, retries, routing key/partition distribution. |
| **Resources** | Connection count, consumer count, throughput, CPU, disk/retention, network. |

Logs should include `consumerName`, `partitionStream`, `offset`, `eventId`, and correlation ID. Avoid putting `eventId` in high-cardinality metric tags; restrict tags to bounded values such as partition and outcome.

### Common Issues

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| Multiple replicas process every event on one partition | Omitted `singleActiveConsumer()` or used **different consumer names** | Use the exact same name and enable SAC across all replicas in the group |
| Only one process receives all partitions | Broker may assign multiple active partitions to one instance | Inspect actual assignments; do not assume 1-to-1 instance/partition |
| Adding replicas does not raise throughput | Already at active cap = partition count, or DB/CPU bottleneck | Profile bottleneck; revisit partitioning/routing instead of blindly adding instances |
| Spring container concurrency lower than expected | `Environment.maxConsumersByConnection` caps connections/consumers | Check `Environment` config and actual open connections |
| Old events appear after failover | Stored offset lags behind committed DB writes | Use idempotency, checkpoint after results, and tune tracking |
| Events skipped after async handler | Offset saved on dispatch before work actually finished | Checkpoint only after ordered completion/commit |
| Events for one order processed out of order | Routing key changed, concurrent producers reordered, or downstream ran in parallel | Route consistently by `orderId` and serialize per partition/aggregate |
| New consumer misses history | Name already has stored offset or uses `next`/`last` | Inspect offsets/groups and set an explicit bootstrap policy |
| Group offline too long loses history | Offset fell outside the retention window | Size retention to SLAs, alert on lag, plan snapshots/rebuilds |
| Using `basicNack`/DLX with native stream handler has no DLQ | Confusing Stream protocol API with AMQP queue consumers | Build application-level retries, parking, or failure streams |

## 13. Self-Check Questions

1. A super stream has 6 partitions and 10 JVMs sharing the same `name` with SAC enabled: how many consumers can be **active in the group** at most?
2. If JVMs A/B use `name("projection-v1")` and JVM C uses `name("projection-v2")`, how many independent processing groups exist?
3. Does SAC on a super stream guarantee events in partition 0 are processed before events in partition 1?
4. Why must you route by `orderId` to preserve event ordering for a single order?
5. After DB commit, the process crashes before saving the offset. Can the new active consumer receive the message again, and how do you protect against it?
6. With manual offset tracking on a super stream, why is `context.storeOffset()` preferable to a generic `consumer.store(long)`?
7. How does `StreamListenerContainer.superStream(..., concurrency)` differ from standard queue `@RabbitListener(concurrency = "...")`?
8. If a consumer group stays down longer than retention, can SAC recover purged events?
9. Why doesn't scaling from 3 to 9 JVMs on a 3-partition super stream triple throughput?

**Suggested answers:** (1) at most 6 active (one per partition); (2) two groups, each reading independently; (3) no; (4) a stable key lands the same aggregate in the same partition; (5) yes—protect with idempotency + DB transactions; (6) each partition has its own offset; (7) the stream container configures concurrency via the super stream and SAC APIs; (8) no; (9) partition count, I/O overhead, and downstream resources still cap throughput.

## 14. Summary

**Single Active Consumer in RabbitMQ super streams** coordinates instances sharing a **consumer name** so that **one consumer is active per partition**, while standbys take over if the active one stops. It combines **parallelism across partitions**, **ordering within a partition**, and **consumer failover**. In Spring AMQP, use `StreamListenerContainer.superStream(name, consumerName, concurrency)` or the Stream Java Client directly via `.superStream(...).name(...).singleActiveConsumer()`.

For truly reliable asynchronous systems, pair SAC with stable routing keys, per-partition offset tracking, idempotent consumers, DB transactions, retry/failure policies, publisher confirmations, and monitoring for latency, lag, retention, and failover. **One active consumer per partition does not mean end-to-end exactly-once or global ordering.**

## References

- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): stream/super-stream architecture, partitions, and Single Active Consumer.
- [RabbitMQ Stream Java Client — Reference Guide](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `superStream`, `singleActiveConsumer`, consumer names, automatic/manual offset tracking, handoff, routing, and publisher confirms.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `spring-rabbit-stream`, `StreamListenerContainer`, `SuperStream`, `RabbitStreamTemplate`, and `superStream(..., concurrency)`.
- [Spring AMQP — StreamListenerContainer Javadoc](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/rabbit/stream/listener/StreamListenerContainer.html): `superStream` API, `setConsumerCustomizer`, and lifecycle.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): stream protocol configuration, ports, stream clients, and plugin setup.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between queue acknowledgments and publisher confirms.
