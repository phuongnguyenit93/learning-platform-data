# Declaring queue types with QueueBuilder or matching arguments

RabbitMQ offers multiple **queue types** with different storage, replication, and message consumption semantics. In a **Spring AMQP** application, the same `RabbitTemplate` or `@RabbitListener` can interact with multiple queue types, yet that **does not mean** every queue type provides the same data guarantees, message replay, or scaling characteristics.

This lesson belongs to the **Queue Types** chapter of the **SPRING_AMQP** module. The focus is on declaring queues via `QueueBuilder` or the `x-queue-type` argument, choosing properly among **classic**, **quorum**, and **stream**, verifying the topology in RabbitMQ, and handling scenarios where a queue type must change. This knowledge helps you intentionally design asynchronous flows involving exchanges, queues, bindings, `RabbitTemplate`, `@RabbitListener`, acknowledgements, retries, dead-lettering, and system monitoring.

## 1. What is a queue type and why declare it explicitly?

In RabbitMQ, a queue receives messages routed from exchanges and delivers them to consumers. The **queue type** governs the storage engine and aspects of delivery mechanics, replication, durability, and how messages are consumed.

| Queue type | Typical purpose | Properties to remember |
| --- | --- | --- |
| **Classic** | General-purpose task queue, simple requirements, compatible with standard AMQP 0-9-1 patterns | Traditional queue mechanism; do not treat a classic queue as quorum-style HA replica synchronization |
| **Quorum** | Work queue needing node fault tolerance via consensus for critical data | Uses a Raft-based replica model; requires cluster planning and an available majority of replicas |
| **Stream** | Event stream with retention and replay; multiple consumers reading history by position | Messages are stored as a log with retention; reading does not mean deleting records like a regular task queue |

**You cannot infer a queue's type from its name**—for example, `orders.quorum` is just a name chosen by the author. The broker determines queue type from `x-queue-type` at declaration time or from the **default queue type** configured on RabbitMQ/virtual host when that argument is omitted.

Common argument when declaring a queue:

```text
x-queue-type = "classic" | "quorum" | "stream"
```

The value is a **case-sensitive string** understood by RabbitMQ, not an enum derived from a Spring class name. Do not confuse `x-queue-type` with `x-queue-mode` (an option related to classic queues in older RabbitMQ versions) or the `durable` attribute.

### Two independent decisions: queue name and queue type

For example, `orders.process` is the logical name known to producers and consumers. When creating the queue, the broker may create a `classic` or `quorum` queue depending on declaration settings. An existing queue already has a fixed type; editing a Java bean while keeping the same queue name **does not convert an existing queue to a new type**.

```mermaid
flowchart TD
    APP["Spring Boot / RabbitAdmin"] --> QD["Queue declaration: name, durable, arguments"]
    QD --> B{"Does the queue exist?"}
    B -->|"No"| N["RabbitMQ creates queue via x-queue-type or default queue type"]
    B -->|"Yes"| V["RabbitMQ checks if declaration is equivalent to existing queue"]
    V -->|"Incompatible"| E["PRECONDITION_FAILED error"]
    V -->|"Valid"| OK["Use existing queue"]
    N --> OK
```

## 2. Preparing the Spring AMQP application

With Maven and a Spring Boot project whose parent or BOM manages dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

The starter provides the components needed for `RabbitTemplate`, `@RabbitListener`, `Queue`, `Exchange`, and `Binding`. In Gradle, the corresponding dependency is:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-amqp'
```

Connecting to a test broker, for example `application-local.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app_local
    password: local-demo-only
    virtual-host: orders_local
```

These values assume a local broker already has the matching user, virtual host, and permissions; **this is not a production configuration**. Keep production secrets and endpoints out of source code. Verify that your RabbitMQ broker version supports the intended queue type and that the cluster has sufficient nodes/capacity for that type. The presence of the `QueueBuilder` API cannot substitute for features provided by the broker.

## 3. Declaring a classic queue with QueueBuilder

Example of a standard email-processing queue:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ClassicQueueConfig {

    @Bean
    public Queue emailClassicQueue() {
        return QueueBuilder
                .durable("email.jobs.classic")
                .withArgument("x-queue-type", "classic")
                .build();
    }
}
```

- `durable(name)`: declares the queue with `durable=true`, meaning queue metadata can survive a broker restart per RabbitMQ's supported mechanism.
- `withArgument("x-queue-type", "classic")`: **explicitly declares the queue type** so the application does not change behavior unexpectedly if a virtual host uses a different default queue type.
- `build()`: constructs the `org.springframework.amqp.core.Queue` object inside the application; **it does not yet open a RabbitMQ connection**.

If you omit `withArgument("x-queue-type", "classic")`, the broker decides based on the current default configuration. That can be acceptable if your project centrally governs default queue types, provided the decision is documented and verified in every environment.

### Durable vs. persistent message

Distinguish three concepts:

1. **Durable queue**: declares a queue capable of surviving restarts.
2. **Persistent message**: message delivery mode asking the broker to persist it according to the queue's mechanism.
3. **Publisher confirm**: the producer receives broker confirmation for the publish per confirm configuration and protocol semantics.

A durable queue is **not enough** to conclude every message is safe across power loss, node failure, or storage corruption. Evaluate queue type, replication, publisher confirms, and recovery design together.

For classic queues, a local scratch queue for temporary work can also be created with `QueueBuilder.nonDurable("scratch.jobs").build()`. However, **do not arbitrarily apply non-durable settings** to quorum or stream queues, as those types require durable declarations and impose their own constraints.

## 4. Declaring a quorum queue

A **quorum queue** targets applications that need queue data replicated across members using the Raft consensus algorithm. It suits critical tasks when the RabbitMQ infrastructure is a proper cluster. A quorum queue on a single node **provides no node-failure tolerance**; to achieve HA, replicas must reside on appropriate nodes with a majority of members available.

### 4.1. Explicit approach via x-queue-type

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class QuorumQueueConfig {

    @Bean
    public Queue paymentQuorumQueue() {
        return QueueBuilder.durable("payment.jobs.quorum")
                .withArgument("x-queue-type", "quorum")
                .build();
    }
}
```

This snippet relies on **AMQP queue declaration**: the broker sees `x-queue-type=quorum` and creates a quorum queue if the broker version, permissions, and cluster setup permit it.

Some Spring AMQP versions provide a convenience method:

```java
// Use only when your project's Spring AMQP version supports QueueBuilder.quorum().
Queue queue = QueueBuilder.durable("payment.jobs.quorum")
        .quorum()
        .build();
```

The `.quorum()` method makes declarations easier to read; semantically the goal is still **queue type quorum**. If your project's API lacks this method, use `.withArgument("x-queue-type", "quorum")` as in the first example. Avoid upgrading `spring-amqp`/RabbitMQ Java client independently just for a helper method.

### 4.2. Quorum operational notes

| Topic | Meaning |
| --- | --- |
| **Replication** | Requires enough nodes and proper replica placement; never assume HA just from `quorum` in the queue name |
| **Durability** | Quorum queues must be declared durable; retention and write guarantees depend on broker mechanics, ack/confirm, and cluster health |
| **Poison messages** | Repeated redeliveries can be capped by a delivery-limit policy depending on broker version; configure retry/DLQ intentionally |
| **Performance** | Consensus and replication costs differ from classic; benchmark against realistic workloads |
| **Supported features** | Do not assume classic-specific features such as message priority are available on quorum queues |

When using retry/requeue, verify your RabbitMQ version, `delivery-limit`, dead-letter route, and redelivery counts. A persistent business error must not cause a message to bounce back to the queue indefinitely.

## 5. Declaring a stream queue when event replay is needed

A **stream queue** stores messages in a log model with retention, letting multiple consumers read at different positions. When a consumer reads successfully, records are not deleted from the stream by default like jobs in a traditional work queue. This fits flows requiring **replay**, high-volume fan-out, or offset-based event consumption.

Declaring a stream queue from Spring AMQP:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class StreamQueueConfig {

    @Bean
    public Queue auditStreamQueue() {
        return QueueBuilder.durable("audit.events.stream")
                .withArgument("x-queue-type", "stream")
                .withArgument("x-max-age", "7D")
                .build();
    }
}
```

Here, `x-max-age` is an example of a **time-based retention limit** for the stream (7 days) using RabbitMQ-supported syntax; check broker version, time units, retention policies, and storage resources before deploying. Other stream arguments such as size caps or segment sizes should only be added when required and verified against your server version's docs.

**Two API layers to distinguish:**

- You can **declare** a stream queue via `org.springframework.amqp.core.Queue` and AMQP queue declaration as shown.
- To **consume with full stream semantics**, track offsets, replay history, and utilize stream features, evaluate the **RabbitMQ Stream Java client** or the **Spring Rabbit Stream** integration (`spring-rabbit-stream`). A standard `@RabbitListener` backed by a regular AMQP listener container does not automatically become a consumer with full stream capabilities.

Depending on the client/consumer mechanism used, initial offset selection, offset persistence, and duplicate record handling must be explicitly configured. **Do not treat a stream like a work queue assuming each ack deletes the record.**

### When should you avoid streams?

If your goal is simply to dispatch a job to one consumer and discard the message after ack, with no replay requirement, classic or quorum queues are usually simpler to operate. Streams carry offset, retention, and disk-management costs; choosing a stream because the name sounds "newer" adds no reliability to business logic.

## 6. Combined configuration sample with one exchange and three queue types

The snippet below creates three test queues with distinct names. It uses a `DirectExchange` and three routing keys so each queue type receives its own stream of events, making verification with `RabbitTemplate` straightforward. Production apps **do not need** to create all three queue types together.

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
public class QueueTypesDemoTopology {
    public static final String EXCHANGE = "orders.queue-types.demo";
    public static final String CLASSIC = "orders.classic.demo";
    public static final String QUORUM = "orders.quorum.demo";
    public static final String STREAM = "orders.stream.demo";

    @Bean
    public DirectExchange typeDemoExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    public Queue classicQueue() {
        return QueueBuilder.durable(CLASSIC)
                .withArgument("x-queue-type", "classic")
                .build();
    }

    @Bean
    public Queue quorumQueue() {
        return QueueBuilder.durable(QUORUM)
                .withArgument("x-queue-type", "quorum")
                .build();
    }

    @Bean
    public Queue streamQueue() {
        return QueueBuilder.durable(STREAM)
                .withArgument("x-queue-type", "stream")
                .withArgument("x-max-age", "7D")
                .build();
    }

    @Bean
    public Binding classicBinding(
            @Qualifier("classicQueue") Queue queue,
            @Qualifier("typeDemoExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("orders.classic");
    }

    @Bean
    public Binding quorumBinding(
            @Qualifier("quorumQueue") Queue queue,
            @Qualifier("typeDemoExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("orders.quorum");
    }

    @Bean
    public Binding streamBinding(
            @Qualifier("streamQueue") Queue queue,
            @Qualifier("typeDemoExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with("orders.stream");
    }
}
```

Key point: **The Exchange and Binding decide which queue receives a message; `x-queue-type` decides how that queue operates.** Switching `DirectExchange` to `TopicExchange` or `FanoutExchange` does not automatically change the queue type.

```mermaid
flowchart LR
    P["RabbitTemplate"] --> E{{"DirectExchange<br/>orders.queue-types.demo"}}
    E -->|"orders.classic"| C[("classic queue")]
    E -->|"orders.quorum"| Q[("quorum queue")]
    E -->|"orders.stream"| S[("stream queue")]
    C --> WC["Simple task consumer"]
    Q --> WQ["Critical task consumer"]
    S --> WS["Offset/replay-capable consumer"]
```

If using a local broker or a server version that does not support one of the queue types, **declare only the queue types you are practicing** so a failure on one declaration does not block the rest. On a RabbitMQ cluster, stream capabilities and limits must be enabled/supported per actual configuration.

## 7. Publishing and consuming: what does the queue type change?

A producer sends a message using an exchange and routing key:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class QueueTypesDemoPublisher {
    private final RabbitTemplate rabbitTemplate;

    public QueueTypesDemoPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishQuorumJob(String json) {
        rabbitTemplate.convertAndSend(
                QueueTypesDemoTopology.EXCHANGE,
                "orders.quorum",
                json);
    }
}
```

A listener consuming from the quorum queue:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class QuorumJobConsumer {

    @RabbitListener(queues = QueueTypesDemoTopology.QUORUM)
    public void handle(String json) {
        // Validate payload, run business logic, and record processed eventId.
        process(json);
    }

    private void process(String json) {
        // Implement actual business processing.
    }
}
```

This `@RabbitListener` code uses standard Spring AMQP listener mechanics. Under the appropriate default acknowledgement mode, the container acks after the listener finishes normally; on errors, check your retry/requeue and error-handler policy to see how the broker handles deliveries. For both classic and quorum queues, developers still must design **idempotency** because messages can be redelivered.

A normal return from `RabbitTemplate.convertAndSend(...)` alone **does not prove** the message reached the queue or was processed by a consumer. For reliable delivery, configure publisher confirms, publisher returns when tracking unroutable messages, and appropriate consumer acknowledgements.

### Why didn't the example reuse the same listener for the stream?

A stream queue is not merely a different storage option: consumers often need to specify a starting **offset**, manage read position, and explicitly replay. If your goal is to practice stream semantics, use the RabbitMQ Streams client/integration along with guidance for your exact Spring Rabbit/Broker version. Pointing a standard `@RabbitListener` at a stream without considering consumer semantics can cause misunderstandings around message deletion, replay, offsets, and processing guarantees.

## 8. Verifying the actual queue type in RabbitMQ

### 8.1. Using RabbitMQ Management

In the RabbitMQ Management UI, select the target virtual host, open the **Queues** tab, and inspect the **Type** column or queue details. With the sample configuration, you should see:

| Queue | Expected type | Durable | Notes |
| --- | --- | --- | --- |
| `orders.classic.demo` | `classic` | Yes | Simple work queue |
| `orders.quorum.demo` | `quorum` | Yes | Also inspect replicas/leader when using a cluster |
| `orders.stream.demo` | `stream` | Yes | Inspect retention and consumer behavior |

Also verify the `orders.queue-types.demo` exchange, binding keys, and user permissions on the vhost. If a queue was not created, check Spring Boot logs and broker logs before concluding a queue type is unsupported.

### 8.2. Using the RabbitMQ CLI

On a host/container with `rabbitmqctl`, run an equivalent command:

```bash
rabbitmqctl list_queues -p orders_local name type durable arguments messages_ready messages_unacknowledged consumers
```

If RabbitMQ runs in a container named `spring-amqp-local`:

```bash
docker exec spring-amqp-local rabbitmqctl list_queues -p orders_local name type durable arguments messages_ready messages_unacknowledged consumers
```

Available CLI columns can vary by RabbitMQ version; if a column is reported as unsupported, check `rabbitmqctl help list_queues` or the broker's Management UI. Ensure the vhost name in the command matches the vhost your application connects to.

### 8.3. Verifying that declaration actually occurred

Spring Boot can auto-configure `RabbitAdmin` to declare `Queue`, `Exchange`, and `Binding` beans when connected and conditions apply. However, **creating a Java Queue bean does not prove the queue exists on RabbitMQ**:

1. Confirm connectivity to the right host, port, credentials, and virtual host.
2. Verify `RabbitAdmin`/auto-declaration is enabled and executed.
3. Check that the user has configure permissions on the target queue/exchange.
4. Inspect the actual queue type/arguments in the Management UI.
5. Publish a test message with a matching routing key and verify via metrics/consumer tests.

Do not collapse "connection succeeded," "queue declared," and "message processed" into a single check; those are three distinct verification layers.

## 9. When changing queue type causes PRECONDITION_FAILED

This is the most common error when managing queue types in code. Suppose RabbitMQ previously had:

```text
queue name = payment.jobs
queue type = classic
```

Then the development team updates the Spring configuration:

```java
QueueBuilder.durable("payment.jobs")
        .withArgument("x-queue-type", "quorum")
        .build();
```

When the application redeclares the same queue name with a mismatched type, RabbitMQ typically returns `PRECONDITION_FAILED` because queue type **cannot be converted in place by redeclaring**. Certain broker versions/configurations have special rules around default queue types and declaration equivalence checks; do not rely on exceptions to change a queue's type.

### Safer process for migrating from classic to quorum

1. **Inventory the old queue**: message count, consumers, bindings, TTL/DLX/policies, producers, and ordering requirements.
2. **Create a new queue with a new name**, e.g., `payment.jobs.v2`, with `x-queue-type=quorum`; verify the cluster has proper quorum replicas.
3. **Plan the publish transition**: update bindings/routing and consumers, intentionally handling any overlap window where both old and new queues receive messages or require backfill.
4. **Drain the backlog** of the old queue per plan; verify tasks finish and idempotency guards against duplicates during transition.
5. **Monitor outcomes** via confirms, acks, pending counts, DLQs, lag, and metrics on both queues.
6. **Delete the old queue only after verifying** no data or consumers still depend on it. Deleting a queue can discard unconsumed messages.

In production, migrations need a rollback plan, event-source replay capability if available, and an observation window before removing legacy resources. **Never delete a queue holding data just to silence a startup error.**

## 10. Selecting a queue type based on reliability and operational needs

| Requirement | Starting suggestion | Conditions to evaluate |
| --- | --- | --- |
| Simple task processing, low operational overhead | **Classic** | Single broker vs. cluster, backups, and required fault tolerance |
| Critical command queue needing multi-node replication | **Quorum** | Replicas, majority, failover, publisher confirms, throughput, and redelivery limits |
| Event log needing history retention and replay | **Stream** | Retention, disk sizing, offsets, appropriate client, and consumer recovery |
| One event broadcast to multiple business groups | **Exchange + multiple queues** | Fanout/direct/topic handles routing; queue type governs each group's storage/consumption |
| Unprocessable errors must be isolated | **Retry + DLX/DLQ** on an appropriate queue type | Poison messages, delivery limits, dead-letter strategy, and operational policy |

**Quorum does not mean "exactly once."** A consumer can finish writing to the DB and crash before acking, so the broker may redeliver. **Stream does not mean "never loses messages."** Retention can evict records by policy, and clients still must track offsets and processed data. **Classic does not mean "unreliable."** Durability/persistence/confirms improve durability within scope; base your choice on risk, recoverability, and deployment reality.

### Ties to ack, retry, transactions, and monitoring

- **Publisher confirms** reflect a broker confirmation milestone after publishing; they do not replace consumer acknowledgement of business completion.
- **Consumer ack/nack/requeue** follows the active queue/consumer model; unbounded retries can create tight loops and grow backlogs. On quorum queues, also review delivery limits and DLQ setup.
- **Dead-lettering** requires configuring the target exchange, queue, and policies/bindings; it is not created automatically merely by calling `QueueBuilder.durable(...).quorum()`.
- **RabbitMQ transactions** do not automatically include database transactions. Use idempotency, and consider an outbox when consistency between DB writes and publishing is required.
- **Observability** should track type/arguments, ready/unacked counts, publish/consume rates, DLQs, disk/memory, and for quorum/stream, replica/leader health as exposed by the broker.

## 11. Practice labs and self-check questions

### Lab A — Verify queue types on the broker

1. Start a test broker supporting classic/quorum/stream; use a dedicated vhost so real data is untouched.
2. Declare each queue using `QueueBuilder.durable(...).withArgument("x-queue-type", ...)`.
3. Start the Spring Boot app and verify all three queues appear in the Management UI.
4. Use the CLI or UI to inspect **Type** rather than trusting queue name suffixes.
5. Publish to classic/quorum via the defined routing keys; observe `Ready`, `Unacked`, and consumers.

### Lab B — Recognize type mismatch errors

1. In a **test** environment, create `demo.mismatch` as a classic queue.
2. Change the Java definition for the **same name** to quorum, then attempt to redeclare.
3. Read the exception and broker logs, identifying `PRECONDITION_FAILED` or inequivalent declaration messages.
4. Restore valid settings, then create `demo.mismatch.v2` as a quorum queue to practice migrating with a **new name**.

### Lab C — Compare task messages with stream replay

1. Send several messages with distinct `eventId` values to a quorum queue and consume/ack them with an idempotent consumer.
2. Send events to a stream queue, use an offset-capable tool/client, and replay from an earlier position.
3. Observe: work-queue acks tie to delivery status; stream retention and offsets govern message history under a different model.
4. Note the differences in application complexity, storage footprint, and replay capability.

### Self-check

- Why does `QueueBuilder.durable("orders.q")` not clearly specify whether the created queue is classic or quorum?
- When is `x-queue-type` decided? Why does redeclaring the same name with a different type fail?
- Can a quorum queue hosted on a single-node broker tolerate a node failure?
- Why do stream queues emphasize offsets and retention while classic/quorum work queues focus on acks?
- When multiple independent consumer groups are needed, how do exchange type and queue count differ in role from queue type?
- When upgrading a queue type, how do you avoid losing backlog or duplicate processing during transition?

**Key takeaway:** In Spring AMQP, use `QueueBuilder` to set properties and `withArgument("x-queue-type", "quorum")` (or `classic`, `stream` as needed) to express the **intended queue type**, then verify the **actual queue type on RabbitMQ**. Choose classic for simple needs, quorum when consensus-based replication is required, and stream when historical retention and replay are needed. Queue type is only one part of the design: reliable asynchronous processing also requires verifying routing, publisher confirms, acknowledgements, retry/DLQ, idempotency, transaction boundaries, and operational monitoring.
