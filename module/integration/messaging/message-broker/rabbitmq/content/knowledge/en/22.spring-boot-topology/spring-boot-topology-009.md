# Choosing Classic, Quorum, or Stream via QueueBuilder and Appropriate Arguments

## 1. Objectives and Context

In the **Spring Boot and topology** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, we combine Spring AMQP with exchange, queue, binding, and routing concepts to build asynchronous messaging systems. Beyond sending and receiving messages with Java or Spring AMQP, choosing the **queue type** directly affects data durability, fault tolerance, retry/dead-letter handling, load limits, and operational strategy.

After this lesson, you will be able to:

1. Distinguish RabbitMQ **classic queues**, **quorum queues**, and **streams** based on message-handling semantics.
2. Use `org.springframework.amqp.core.QueueBuilder` to declare the right `x-queue-type` and related `x-arguments` in Spring Boot.
3. Create `Exchange`, `Queue`, and `Binding` using Spring beans/`Declarables` and understand how `RabbitAdmin` declares topology to the broker.
4. Select `x-message-ttl`, `x-max-length`, `x-dead-letter-exchange`, `x-delivery-limit`, `x-max-age`, and `x-max-length-bytes` appropriate to the **queue type**.
5. Distinguish topology declarations from consumer configuration: prefetch, manual acknowledgements, consumer offsets, retries, and publisher confirms are separate decisions.
6. Handle `PRECONDITION_FAILED - inequivalent arg` when changing declarations, and plan queue-type migrations without data loss.
7. Build hands-on tests proving the three queue types exhibit different behaviors.

**Shared scenario:** An e-commerce system handles three data streams:

- Email/notification status alerts, where losing a few test notifications is tolerable → consider **classic**.
- Payment capture commands, requiring recovery on node failure, controlled retries, and dead-lettering → consider **quorum**.
- Audit event stream serving multiple systems, requiring historical retention and replay → consider **stream**.

All three streams can receive messages through exchanges and bindings, yet using the **same queue type** for all three usually fails to express their real requirements.

## 2. Which Queue Fits Which Requirement?

### 2.1. Semantic Comparison Table

| Criterion | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Design goal | Traditional queue with diverse features | Replicated queue prioritizing data safety and consistency | Append-only event log for high throughput, replay, and large backlogs |
| Consumer after ack | Message is removed from the queue per queue semantics | Message is logically removed from the queue per queue semantics | Ack/offset **does not immediately delete messages**; retention governs when old data is purged |
| Re-reading processed messages | Not directly possible; requires copies or external storage | Not directly possible after ack | Yes, as long as messages remain within retention |
| Cross-node replication | RabbitMQ 4.x classic queues are **not replicated** | Replicated via Raft quorum; requires majority of members to operate | Has leader/replicas; requires replica majority to keep operating |
| Durable | Can be durable; non-durable depends on version/broker policy | Must be durable | Must be durable |
| Exclusive / auto-delete for temp queues | Yes (per corresponding constraints) | Not suitable / unsupported | Not suitable / unsupported |
| Message priority | Supports `x-max-priority` | No classic-style message priority | Unsupported |
| TTL / DLX | Queue-style TTL and DLX | TTL and DLX; supports poison message handling | **Retention** replaces message TTL; streams do not support queue-style DLX |
| Failed processing limit | Must design retry limits yourself | Built-in quorum delivery limit | Must manage errors/offsets and separate handling flows |
| Spring `QueueBuilder` declaration | `durable(...).build()` or explicit `x-queue-type=classic` | `durable(...).quorum().build()` | `durable(...).stream().build()` |
| Typical use cases | Short-lived/simple jobs, non-critical alerts | Payment commands, critical work queues | Audit trails, analytics, multiple independent consumers, backfills |

**Version note:** Classic queues as of **RabbitMQ 4.0** are non-replicated. RabbitMQ 3.x previously had classic queue mirroring mechanisms that were removed in 4.x; do not design new systems around legacy mirroring behavior. Quorum queues and streams require properly configured cluster/replica topologies; on a single-node broker, successfully declaring a queue does not mean you have achieved high availability.

### 2.2. Choosing via Business Questions

```mermaid
flowchart TD
    A["What does the system need from messages?"] --> B{"Must re-read data already processed by consumers?"}
    B -- "Yes" --> S["Stream: append-only + retention + offset"]
    B -- "No" --> C{"Need node fault tolerance and data safety via replication?"}
    C -- "Yes" --> Q["Quorum: replicated work queue"]
    C -- "No" --> D{"Need priority, temp queues, or classic-only features?"}
    D -- "Yes" --> K["Classic"]
    D -- "No" --> E["Evaluate load, latency, operations, and SLA"]
    E --> K
    E --> Q
```

The decision is not just the queue name. Lock down **data retention quotas**, **whether data loss is acceptable**, **retry duplication tolerance**, **latency/throughput**, **node count**, **backup policy**, and **consumer consumption patterns**.

### 2.3. One Exchange, Multiple Queue Types

```text
                 RabbitTemplate
                      |
                exchange: shop.events (topic)
                      |
            +---------+---------+
            |         |         |
  notification.#   payment.#   audit.#
            |         |         |
         Classic    Quorum    Stream
         queue      queue     queue
            |         |         |
     Email worker   Payment   Analytics + Audit
                    worker      (multiple readers,
                                 can replay)
```

Exchanges route based on routing keys and bindings; the queue type is a **property of the storage destination**. Publishers do not select the queue type via `RabbitTemplate.convertAndSend(...)`. Publishers send to an exchange, and the broker routes messages to bound queues.

## 3. What Does `QueueBuilder` Create?

`QueueBuilder` is a fluent **Spring AMQP** API that builds a `Queue` object containing:

- Queue name.
- `durable`, `exclusive`, `autoDelete`.
- An arguments map, e.g., `x-queue-type`, `x-message-ttl`, `x-dead-letter-exchange`.

It **does not automatically create the resource on RabbitMQ** simply because you called `.build()`. Once the `Queue` Spring bean is discovered by `RabbitAdmin` or an equivalent provisioner, the admin sends the AMQP `queue.declare` command to the broker.

### 3.1. Minimal Declarations

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;

Queue classic = QueueBuilder.durable("sample.classic")
    .withArgument("x-queue-type", "classic")
    .build();

Queue quorum = QueueBuilder.durable("sample.quorum")
    .quorum()
    .build();

Queue stream = QueueBuilder.durable("sample.stream")
    .stream()
    .build();
```

`QueueBuilder.quorum()` sets `x-queue-type=quorum`. `QueueBuilder.stream()` sets `x-queue-type=stream`. For classic, you can write `QueueBuilder.durable("sample.classic").build()`; however, **if the vhost configures a different default queue type**, an untyped declaration may be created under that vhost default instead. To explicitly guarantee classic when creating a new queue, set `x-queue-type=classic` as shown.

`QueueBuilder.quorum()` was introduced in Spring AMQP **2.2.2** and `QueueBuilder.stream()` in **2.4**. Apps on older Spring AMQP releases should upgrade accordingly or use `withArgument("x-queue-type", "...")` if supported by the broker.

### 3.2. Helper Methods vs. Raw Arguments

| `QueueBuilder` | Queue argument set | Semantics |
| --- | --- | --- |
| `.quorum()` | `x-queue-type = quorum` | Selects quorum |
| `.stream()` | `x-queue-type = stream` | Selects stream |
| `.withArgument("x-queue-type", "classic")` | `x-queue-type = classic` | Explicitly selects classic |
| `.ttl(60_000)` | `x-message-ttl = 60000` | Message TTL (milliseconds) for supporting queues |
| `.maxLength(50_000L)` | `x-max-length = 50000` | Queue-style message count limit, **not stream retention** |
| `.maxPriority(5)` | `x-max-priority = 5` | Priority for **classic**, not supported on quorum/stream |
| `.deadLetterExchange("shop.dlx")` | `x-dead-letter-exchange` | Dead-letter exchange for classic/quorum |
| `.deadLetterRoutingKey("payment.failed")` | `x-dead-letter-routing-key` | Routing key when dead-lettering |
| `.deliveryLimit(10)` | `x-delivery-limit = 10` | Delivery failure limit for **quorum** |
| `.withArgument("x-max-age", "7D")` | `x-max-age = 7D` | Stream time-based retention |
| `.withArgument("x-max-length-bytes", 2_000_000_000L)` | `x-max-length-bytes = 2GB` | For streams: byte-based retention applied per segment |
| `.withArgument("x-stream-max-segment-size-bytes", 100_000_000)` | Stream segment size | Configure only when storage tuning is genuinely needed |

`withArgument(...)` accepts `Object`; supply the **exact data type** the broker expects (integer, long, string). For example, `"60000"` as a `String` differs from `60000` as a number when the broker checks argument equivalence.

**Warning:** Helper methods do not validate every feature combination against the queue type. `QueueBuilder.stream().ttl(60000)` produces a semantically contradictory declaration; do not assume Spring automatically converts TTL into stream retention.

## 4. Spring Boot Example: Declaring All Three Types and Their Bindings

### 4.1. Dependencies and Connection Configuration

In a Spring Boot app, add the starter:

```xml
<!-- pom.xml: Spring AMQP version managed by Spring Boot BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application.yml` for dev:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    # username/password should come from secrets or environment variables.
    # When spring.rabbitmq.dynamic is enabled, Boot can configure RabbitAdmin.
```

`5672` is the standard **AMQP 0-9-1** port. The native RabbitMQ Stream Protocol typically uses port **5552** and requires the Stream client/`Environment`; `QueueBuilder.stream()` specifies the topology type and does not automatically switch `RabbitTemplate` to the 5552 protocol.

### 4.2. Complete `Declarables` Configuration Class

The example below uses illustrative values to contrast the three queue types. Tune TTL, max length, DLX, and retention to match SLAs, capacity, and operations before going to production.

```java
package example.topology;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ShopRabbitTopology {

    @Bean
    public Declarables shopTopology() {

        // Publishers only need to send to one primary exchange.
        TopicExchange events = new TopicExchange(
            "shop.events", true, false);

        DirectExchange dlx = new DirectExchange(
            "shop.dlx", true, false);

        // 1. Classic: notifications with TTL, routed to DLX on expiration/failure.
        Queue notification = QueueBuilder.durable("shop.notification.classic")
            .withArgument("x-queue-type", "classic")
            .ttl(60_000)              // message TTL = 60 seconds
            .maxLength(50_000L)
            .deadLetterExchange("shop.dlx")
            .deadLetterRoutingKey("notification.failed")
            .build();

        // 2. Quorum: payment processing, with delivery limit and dead-lettering.
        Queue payment = QueueBuilder.durable("shop.payment.quorum")
            .quorum()
            .deliveryLimit(10)        // limit behavior depends on broker version
            .deadLetterExchange("shop.dlx")
            .deadLetterRoutingKey("payment.failed")
            .build();

        // 3. Stream: audit log with replay, time/byte-based retention.
        Queue audit = QueueBuilder.durable("shop.audit.stream")
            .stream()
            .withArgument("x-max-age", "7D")
            .withArgument("x-max-length-bytes", 2_000_000_000L)
            .build();

        // Separate DLQs so notification and payment failures do not mix.
        Queue notificationDlq =
            QueueBuilder.durable("shop.notification.dlq").quorum().build();

        Queue paymentDlq =
            QueueBuilder.durable("shop.payment.dlq").quorum().build();

        return new Declarables(
            events,
            dlx,
            notification,
            payment,
            audit,
            notificationDlq,
            paymentDlq,

            BindingBuilder.bind(notification)
                .to(events).with("notification.#"),

            BindingBuilder.bind(payment)
                .to(events).with("payment.#"),

            BindingBuilder.bind(audit)
                .to(events).with("audit.#"),

            BindingBuilder.bind(notificationDlq)
                .to(dlx).with("notification.failed"),

            BindingBuilder.bind(paymentDlq)
                .to(dlx).with("payment.failed")
        );
    }
}
```

How it operates:

1. Spring instantiates the `Declarables` bean with three main queues, two DLQs, two exchanges, and the bindings.
2. The configured `RabbitAdmin` declares the topology when opening an AMQP connection per Spring AMQP's lifecycle.
3. The broker creates each queue with its `x-queue-type` and arguments, or checks equivalence if they already exist.
4. When a producer sends `routingKey="payment.authorized"` to `shop.events`, the message goes to `shop.payment.quorum`.
5. If payment processing rejects without requeue or exhausts retry rules as configured, the broker can dead-letter via `shop.dlx` with key `payment.failed` to `shop.payment.dlq`.
6. Messages with `audit.order-created` route to `shop.audit.stream` and can be re-read by multiple stream readers within the retention window.

**Demo limitation:** Declaring a DLX does not automatically turn every error into a dead-lettered message. Consumers must perform appropriate `ack/nack/reject`; the broker needs valid configuration and permissions to publish dead letters to the target. If `shop.dlx`, its binding, or the DLQ does not exist or cannot route, message loss can occur. For high-reliability dead-lettering from quorum queues, see Section 6.3.

### 4.3. Publishing by Routing Key

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ShopEventPublisher {

    private final RabbitTemplate rabbit;

    public ShopEventPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void sendNotification(String payload) {
        rabbit.convertAndSend("shop.events", "notification.email", payload);
    }

    public void requestPayment(String payload) {
        rabbit.convertAndSend("shop.events", "payment.authorized", payload);
    }

    public void writeAudit(String payload) {
        rabbit.convertAndSend("shop.events", "audit.order-created", payload);
    }
}
```

`RabbitTemplate` sends messages to the exchange over AMQP 0-9-1. For stronger delivery assurance, add **publisher confirms** (and returned messages/`mandatory` as needed) for critical events. A durable queue alone does not make a publish operation exactly-once or turn a message that never reached the broker into durable data.

### 4.4. Listeners for Classic and Quorum

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShopWorkers {

    @RabbitListener(queues = "shop.notification.classic")
    public void notifyCustomer(String payload) {
        // Send notification or record delivery outcome.
        // Throw an exception if unfinished per container policy.
    }

    @RabbitListener(queues = "shop.payment.quorum")
    public void handlePayment(String payload) {
        // Execute idempotent business logic inside a transaction.
        // Consider retry + DLQ on failure.
    }
}
```

In standard `@RabbitListener` usage, the listener container normally manages acks in `AcknowledgeMode.AUTO` (Spring's `AUTO` is not the Java Client's `autoAck=true`; Spring still acks after the method finishes). When exact ack/nack control is required, configure `AcknowledgeMode.MANUAL` and use the `Channel` passed to the listener.

**Do not** expect calling `.quorum()` alone to give a Spring listener idempotency, proper prefetch, delayed retries, error handlers, or a working DLQ. Topology and processing logic are separate responsibilities.

## 5. Classic Queues: TTL, Priority, and Load Limits

Classic queues fit traditional queuing needs where data loss on storage-node failure is acceptable or where classic-only features are required.

### 5.1. Priority Queue Example

```java
Queue priorityClassic = QueueBuilder.durable("shop.email.priority")
    .withArgument("x-queue-type", "classic")
    .maxPriority(5)
    .build();
```

Producers can set `priority` in AMQP message properties. Even when a queue supports priorities, **strict priority ordering is not guaranteed**: previously delivered messages, prefetch, consumer speed, and queue backlog all affect observed order.

Do not pass `.maxPriority(5)` to quorum or stream queues; RabbitMQ does not support classic-style message priorities on those two types.

### 5.2. Distinguishing TTL, Queue Expiry, and Max Length

| Concept | Argument | When it takes effect | Outcome |
| --- | --- | --- | --- |
| Message TTL | `x-message-ttl` / `.ttl(ms)` | How long a message may remain in the queue | Expired → dead-lettered if DLX exists, otherwise discarded |
| Queue expiry | `x-expires` / `.expires(ms)` | Queue remains unused for the specified duration | **The entire queue** can be deleted; do not use for event retention |
| Max message count | `x-max-length` / `.maxLength(...)` | Queue reaches message count threshold | Per overflow policy: drop-head or reject-publish |
| Max byte count | `x-max-length-bytes` | Queue reaches body byte threshold | Depends on overflow policy |
| Priority | `x-max-priority` | Classic delivery prioritization | Does not create strict business-versioned processing lanes |

Default queue length overflow behavior may **drop from the head of the queue** (`drop-head`), causing unexpected data loss if you set a limit without configuring overflow. For workloads that must protect messages, consider `x-overflow=reject-publish` together with publisher confirms, watching negative confirms and handling producer retry/buffering. Resource-limiting thresholds are best managed via **policies** to avoid hardcoding values that are hard to adjust later.

### 5.3. Durable Does Not Mean Replicated

`QueueBuilder.durable("...")` asks the queue to survive broker restarts within the limits of its queue type. For classic queues in RabbitMQ 4.x, durable **does not replicate** the queue to other nodes; if the node hosting a classic queue suffers an unrecoverable failure, the queue/data may have no copy elsewhere.

Quorum is better suited when a problem demands **quorum replicated data safety**. Either way, publishers must verify send outcomes and consumers must acknowledge at the right boundary.

## 6. Quorum Queues: Durability, Retries, and Dead-Lettering

### 6.1. Declaration Rules

```java
Queue payment = QueueBuilder.durable("shop.payment.quorum")
    .quorum()
    .deliveryLimit(10)
    .deadLetterExchange("shop.dlx")
    .deadLetterRoutingKey("payment.failed")
    .build();
```

Key facts:

- Quorum queues are **durable** and have Raft replicas; they require a majority (quorum) of members to continue operating.
- Do not configure `exclusive()`, `autoDelete()`, or `nonDurable()` on quorum queues.
- Quorum queues suit work queues holding critical data; they generally carry higher write/consensus overhead than classic queues.
- A quorum queue supports competing consumers; redeliveries after crashes can lead to **at-least-once** delivery, so handlers still must be idempotent.
- By default, replica groups typically consist of up to 3 members depending on available nodes and broker config. Three Spring Boot instances do **not** create 3 replicas; replication is a **broker cluster** feature.

### 6.2. `x-delivery-limit`: Check Your RabbitMQ Version

`QueueBuilder.deliveryLimit(10)` sets `x-delivery-limit=10` on the quorum queue. This limit prevents a failing message from being redelivered endlessly; once reached, it can be dead-lettered or dropped depending on topology.

**Important version differences:**

- RabbitMQ **4.0+** sets a default delivery limit of **20** on quorum queues unless configured otherwise. Earlier RabbitMQ 3.x releases generally had no default limit.
- Starting in RabbitMQ **4.3**, `basic.nack(requeue=true)` does not increment the **delivery-count** used for evaluating the delivery limit; `basic.reject` and certain genuine delivery failures do increment it. In 4.2 and earlier, `basic.nack` behaved differently.
- If retry logic relies on `nack(requeue=true)` always exhausting the retry limit, **re-evaluate it before upgrading to RabbitMQ 4.3+**. When you need a deterministic business retry count, use an explicit counted retry mechanism or the right rejection method and DLX per your broker version's documentation.

Avoid claiming "quorum guarantees retrying exactly 10 times." Delivery limit is a **broker-level poison message safeguard**, not a substitute for delayed retry strategies, transient vs. permanent error classification, and dead-letter monitoring.

### 6.3. At-Least-Once Dead-Lettering Is Not Enabled by `deadLetterExchange(...)` Alone

Quorum queues support safer dead-lettering under certain configurations, yet **at-least-once dead-lettering requires additional setup**, typically via broker policy:

- `dead-letter-strategy = at-least-once`.
- `overflow = reject-publish`.
- Valid `dead-letter-exchange`, existing destination binding, and sufficient target capacity.
- Appropriate broker version/features and any other conditions documented by RabbitMQ.

If overflow remains `drop-head`, dead-lettering can fall back to `at-most-once`. Messages waiting to move to the DLX continue occupying source quorum queue resources; when the target DLQ fails, source queue throughput can be affected. Monitor DLQs, source backlogs, and disk/memory accordingly.

**Why didn't Section 4 enable at-least-once DLX immediately?** It only demonstrates `QueueBuilder`; dead-letter guarantees are a **full-topology operational decision** requiring policies, monitoring, and thorough testing. Never assume Spring's builder helper configures that for you.

## 7. Streams: Retention and Replay Instead of Queue TTL

### 7.1. Declaring a Stream with `QueueBuilder`

```java
Queue audit = QueueBuilder.durable("shop.audit.stream")
    .stream()
    .withArgument("x-max-age", "7D")
    .withArgument("x-max-length-bytes", 2_000_000_000L)
    .withArgument("x-stream-max-segment-size-bytes", 100_000_000)
    .build();
```

**Notable arguments:**

| Argument | Role | Important note |
| --- | --- | --- |
| `x-queue-type = stream` | Creates a stream queue | Queue type cannot change after creation |
| `x-max-age = 7D` | Retains messages by segment age, ~7 days | Not equivalent to exact per-message TTL |
| `x-max-length-bytes = 2_000_000_000` | Caps stream storage size | Old data is deleted per **segment**, not per ack |
| `x-stream-max-segment-size-bytes` | Configures on-disk segment size | Workload-dependent; restricted after creation |
| `x-stream-filter-size-bytes` | Bloom filter size for stream filtering | Use only when filtering is required and supported by broker version |

Streams can still bind to exchanges and receive messages via AMQP 0-9-1. However, **consumption semantics** differ from classic/quorum:

- Each consumer tracks a read **offset** and can replay data still within retention.
- Acks do not delete messages immediately; data is pruned per retention rules.
- Streams do not support queue-style **message priority, message TTL, DLX, exclusive, or autoDelete**.
- When reading a stream over AMQP 0-9-1, consumers need **manual acknowledgement** and **QoS/prefetch**, configuring the starting position via consumer argument `x-stream-offset` such as `first`, `last`, `next`, a numeric offset, or a timestamp.
- If no offset is configured, new consumers usually start at `next` and may miss historical data.

### 7.2. Mistakenly Applying Classic Parameters to Streams

```java
// SEMANTICALLY WRONG: A stream is not a traditional TTL + DLX queue.
Queue wrongStream = QueueBuilder.durable("shop.audit.stream")
    .stream()
    .ttl(60_000)
    .deadLetterExchange("shop.dlx")
    .maxPriority(5)
    .build();
```

Do not use the snippet above. For streams, express "retain events for 7 days" with `x-max-age=7D`, and handle "failed messages" with **retry logic, checkpoints, and a dedicated DLQ/quarantine at the processing layer**, rather than relying on traditional queue DLX mechanics.

### 7.3. Two Ways Spring AMQP Supports Streams

**Option A — Stream queue over AMQP 0-9-1:** `QueueBuilder.stream()` declares the topology and `RabbitAdmin` can create the stream. `RabbitTemplate` can also publish through exchanges. When consuming a stream over AMQP, you must configure offsets and acks per RabbitMQ Streams rules; relying on a default `@RabbitListener` alone may fail historical replay expectations.

**Option B — Native stream protocol:** add the `org.springframework.amqp:spring-rabbit-stream` dependency matching your Spring AMQP version. Use `RabbitStreamTemplate`, `StreamListenerContainer`, or `StreamRabbitListenerContainerFactory` with `com.rabbitmq.stream.Environment`. This path fits native offset tracking, high throughput, and advanced stream features.

Example **standalone** topology when an application uses only the native stream client (avoid declaring the same stream concurrently with both `RabbitAdmin` and `StreamAdmin`):

```java
import java.time.Duration;
import org.springframework.rabbit.stream.support.StreamAdmin;
import com.rabbitmq.stream.Environment;
import org.springframework.context.annotation.Bean;

// Standalone illustrative example; configure Environment for the stream protocol.
@Bean
StreamAdmin streamAdmin(Environment environment) {
    return new StreamAdmin(environment, creator -> {
        creator.stream("shop.audit.stream")
            .maxAge(Duration.ofDays(7))
            .create();
    });
}
```

Per Spring AMQP documentation, `RabbitAdmin` declares `Queue`/`Declarables` beans when an AMQP connection is opened. **Apps running only native stream components** might not trigger AMQP admin, so use `StreamAdmin` or external provisioning. Avoid having two sources declare the same stream name with **different arguments/retention**, as that easily triggers declaration mismatches.

## 8. Policies, Operator Policies, and Hardcoded Declarations: Choosing Where to Manage Settings

### 8.1. Which Parameters Belong in Code vs. on the Broker?

| Setting | Recommendation | Reason |
| --- | --- | --- |
| Exchange/queue/binding names | Code/IaC or versioned provisioning | They form the system contract |
| `x-queue-type` | Set when declaring a new queue (or controlled vhost DQT) | **Immutable**; cannot be changed via policy |
| Priority `x-max-priority` | Set when declaring a classic queue | Configuration determined at queue creation |
| Message TTL, queue length, DLX | Prefer **user policies** when operations need frequent updates | Can be adjusted without redeploying apps |
| Stream `max-age`, `max-length-bytes` | Prefer policies where applicable | Easy to tune retention against disk and SLA |
| Stream segment size / filter size | Set at creation or via proper migration process | Certain settings do not retroactively apply to existing streams |
| Organization-wide hard caps | Operator policy | Enforces resource guardrails at the broker level |

For parameters configurable via policy, RabbitMQ usually prioritizes **client-declared x-arguments** over user policies for the same key. **Operator policies** serve as guardrails and take higher precedence; for several numeric limits, the lower value wins. Consequently, if code hardcodes `x-max-age` or `x-message-ttl`, updating a user policy may **not take effect as expected**.

**In the lesson examples**, arguments are written directly so learners see each field's role. In production, consider having code declare only `x-queue-type` and the topology contract, while moving TTL/retention/overflow/DLX limits into operations-managed policies as suited to your organization.

### 8.2. Per-Vhost Default Queue Type (DQT)

RabbitMQ supports a **default queue type** at the virtual host level and possibly at the node level. If a client omits `x-queue-type`, the broker picks the default type when creating a new queue. This can cause the exact same code:

```java
Queue queue = QueueBuilder.durable("shop.orders").build();
```

to create a classic queue in one vhost and a quorum queue in another, depending on DQT. For predictable topology, use `.quorum()`, `.stream()`, or explicitly set `x-queue-type=classic`. **Never infer queue type from name alone**, and inspect actual broker state.

## 9. Changing Queue Type: Why In-Place Modification Fails

Suppose an earlier version created `shop.payment` as **classic**, and a developer later changes it to:

```java
// Old version
Queue oldQueue = QueueBuilder.durable("shop.payment")
    .withArgument("x-queue-type", "classic")
    .build();

// New version — cannot turn an existing classic queue into quorum!
Queue newQueue = QueueBuilder.durable("shop.payment")
    .quorum()
    .build();
```

When `RabbitAdmin` resends `queue.declare` for `shop.payment` with arguments that are not equivalent to the existing queue, the broker can return:

```text
PRECONDITION_FAILED - inequivalent arg 'x-queue-type'
for queue 'shop.payment' in vhost '/':
received 'quorum' but current is 'classic'
```

This is a **topology conflict**, not a bug in `QueueBuilder`. `x-queue-type` is **immutable**; editing code does not alter the existing queue. The error can close the declaring channel and cause the listener/admin startup to fail.

### 9.1. Safer Migration Workflow

1. Inventory existing queues, queue types, DLX, TTL, bindings, Ready/Unacked counts, and active consumers.
2. Choose a **new queue name**, such as `shop.payment.v2.quorum`, rather than redeclaring the old name.
3. Create the new queue and new bindings via versioned topology. Verify replicas and access permissions.
4. Redirect publishers by updating bindings/routing, or dual-publish in a controlled manner if the plan requires it.
5. Continue processing the **old queue's backlog** until drained; if data must be moved, build a copy/re-publish tool with publisher confirms and deduplication.
6. Verify data reconciliation, DLQ, duplicates, and alerts; then retire the old consumers.
7. Only delete the old queue after operational sign-off and proper backups. Deleting a queue just to clear a declaration error can **wipe out every message inside it**.

During migration, duplicates can appear across the two paths, so event IDs/idempotency are an essential safeguard. Do not assume DLX will automatically migrate waiting backlogs from the old queue to the new one.

### 9.2. Why `ignoreDeclarationExceptions` Alone Is Not Enough

Certain Spring settings allow ignoring declaration exceptions, yet if the app continues running against a queue of a **different type/arguments** than expected, runtime behavior can still be wrong. Only use it when you understand and accept the difference; it is much better to fix the topology or execute a clear migration.

## 10. Common Errors

| Symptom | Causes worth checking | Resolution |
| --- | --- | --- |
| `PRECONDITION_FAILED - inequivalent arg 'x-queue-type'` | Existing queue has a different type | Check queue type, use a v2 name/migration; do not try to edit in place |
| `PRECONDITION_FAILED - inequivalent arg 'x-message-ttl'` | Code and existing queue have different TTLs | Check arguments and policies; align topology owner |
| Stream queue not created in a native-stream-only app | `RabbitAdmin` has no AMQP connection to declare | Use `StreamAdmin` or external provisioning |
| Declaring quorum/stream with `exclusive()` | Queue type does not support temporary/exclusive queues | Switch to an appropriate classic queue or drop the exclusive requirement |
| Stream keeps messages after consumer ack | This is **non-destructive read** | Check retention, offsets, and disk usage; do not expect ack to delete |
| Stream listener misses historical data | Starts from `next` or no offset set | Configure `x-stream-offset` or native `OffsetSpecification` |
| Quorum messages dropped after multiple failures | Incompatible delivery limit and DLX setup | Check version, headers, DLQ, and retry policy |
| `basicNack(requeue=true)` does not trigger delivery limit as expected | RabbitMQ 4.3+ changed delivery-count semantics | Use a counted retry policy or reject in the proper cases |
| TTL/overflow expires messages without appearing in DLQ | Missing exchange/binding or wrong route | Declare DLX and DLQ; verify routing and permissions |
| Scaling Spring Boot instances adds no quorum replicas | Replicas are managed by the broker cluster | Inspect cluster membership/leader on the broker |
| Priority has no effect on quorum/stream | Feature unsupported | Use a classic priority queue or design separate queues per priority |
| DQT changes and creates the wrong queue type | Client omitted `x-queue-type` | Declare explicit type and verify vhost DQT |
| User policy updates TTL without effect | Client x-argument already set the same key | Consolidate config into one source; check precedence |
| `RabbitTemplate.convertAndSend` succeeds yet listener gets no messages | Binding/routing key mismatch or queue declaration failed | Check exchanges, bindings, unroutable returns, and confirms |

## 11. Hands-On Topology Verification

### 11.1. Preparation

- RabbitMQ with Management UI; testing fault tolerance requires a multi-node cluster.
- Spring Boot with `spring-boot-starter-amqp` and an active `RabbitAdmin`.
- If testing native streams, add the compatible `spring-rabbit-stream` dependency and configure the stream plugin/`Environment`.
- Ensure `shop.*` queue names have not already been declared with conflicting arguments or verify consistency beforehand.
- Use a dedicated test environment since some steps intentionally trigger declaration errors.

### 11.2. Step-by-Step Scenarios

**Step 1 — Launch topology:** run `ShopRabbitTopology` from Section 4. In the UI, verify `shop.notification.classic` is classic, `shop.payment.quorum` is quorum, and `shop.audit.stream` is stream. Inspect durability, arguments, and bindings to `shop.events`.

**Step 2 — Test routing:** use `RabbitTemplate.convertAndSend` to publish three messages with routing keys `notification.email`, `payment.authorized`, and `audit.order-created`. Confirm each lands in the right queue. An unmatched routing key enters no queue; inspect returned messages/`mandatory` and publisher confirms when verifying delivery.

**Step 3 — Test classic TTL:** pause the notification consumer, publish a message, and wait out the 60-second TTL. Verify the message moves to `shop.notification.dlq` via the DLX when routing is configured properly. Check overflow behavior when pushing backlog near the limit.

**Step 4 — Test quorum failure:** consume a payment event and simulate failure; implement bounded retries and observe redelivery and the DLQ. On RabbitMQ 4.3+, specifically test `basic.reject` vs. `basic.nack` behavior against delivery limits; do not extrapolate from 4.2 docs.

**Step 5 — Test stream replay:** publish multiple audit events, then start a new consumer from `first` and confirm it reads the stored events. A second consumer can read them again; the first consumer's ack does not delete events from the stream. Observe age/size retention.

**Step 6 — Test type mismatch:** in a test environment, intentionally redeclare `shop.notification.classic` with `.quorum()` using the same name. Read the `PRECONDITION_FAILED` error and identify the cause. Restore the old declaration, then practice migrating to a new name `shop.notification.v2.quorum`.

**Step 7 — Test policy precedence:** configure TTL or retention via a user policy on a queue without competing client x-arguments; observe the effect. Compare against a queue that hardcodes the same x-argument key.

### 11.3. Passing Criteria

- Explain why one queue has `x-queue-type=stream` and another has `x-queue-type=quorum` while bound to the same `shop.events` exchange.
- Accurately explain why `.stream().ttl(...)` is not retention, `.quorum().maxPriority(...)` is not a priority queue, and `.durable(...)` does not mean replicated.
- Identify when `RabbitAdmin` actually sends declarations to the broker and why stream-only apps may require `StreamAdmin`.
- Know how to inspect arguments in the Management UI and handle type mismatches on existing queues.
- Distinguish acks, publisher confirms, DLX, retries, delivery limits, and retention; never treat a single setting as guaranteeing exactly-once processing.

## 12. Self-Check Questions

1. **A business requirement needs to replay events from 5 days ago for a new analytics system. Which type should you pick?** Stream with sufficiently long retention; read by offset/timestamp.
2. **A queue holding payment commands needs replication across broker nodes, retries, and a DLQ. Which type should you pick?** Quorum, paired with confirms, manual ack/idempotency, retry/DLX, and a suitable broker cluster.
3. **When is classic a natural choice?** When traditional queue semantics or features like priority or temporary queues are needed and RabbitMQ 4.x's non-replicated nature is acceptable.
4. **Does calling `QueueBuilder.durable("q").quorum().build()` immediately create the queue on the broker?** No. It creates a `Queue` bean; an admin or provisioner must perform the declaration.
5. **Does renaming the bean method or changing `x-queue-type` on an existing queue convert classic to quorum?** No. Queue type is immutable; a migration plan and new queue name are required.
6. **Why is using `x-message-ttl` on a stream the wrong approach?** Streams retain data by retention arguments such as `x-max-age` and `x-max-length-bytes`, not classic/quorum message TTL.
7. **Does `x-delivery-limit` behave identically with `basic.nack` across all RabbitMQ versions?** No; RabbitMQ 4.3 changed delivery-count semantics.
8. **If `deadLetterExchange(...)` is configured, does a quorum queue automatically have at-least-once dead-lettering?** No; additional settings for dead-letter strategy, overflow, topology, and broker conditions are required.
9. **Why might updating a user policy fail to change a queue's TTL?** A client may have hardcoded `x-message-ttl` with the same key, which takes precedence over user policies.
10. **When `RabbitTemplate` publishes to an exchange, where is the queue type decided?** When declaring the queue or via broker DQT, not by the routing key or `RabbitTemplate`.
11. **Can a native stream consumer omit offset configuration?** Yes, but you must understand the default starting position and risk skipping backlog; replay requirements must set an explicit offset.
12. **Does a quorum queue with `durable=true` running on a single broker node tolerate node failure?** No. High availability requires a cluster with sufficient members/majority and proper replica configuration.

## 13. Key Takeaways

- **Classic** fits traditional queues supporting priority/TTL/temporary queues; in RabbitMQ 4.x it is **non-replicated**.
- **Quorum** fits critical business commands and replicated work queues; design retries, DLQs, publisher confirms, acknowledgements, and idempotency together.
- **Stream** fits event logs, multiple consumers, and replay; configure `x-max-age`/`x-max-length-bytes` instead of traditional queue TTL and DLX.
- `QueueBuilder` creates **definitions**, while `RabbitAdmin`, `StreamAdmin`, or IaC/provisioners create the resources on the broker.
- `x-queue-type` is **immutable**; never attempt to switch classic to quorum/stream by redeclaring the old name.
- Use **policies** to manage operational parameters that change frequently and avoid hardcoded x-arguments masking user policies.
- Always check RabbitMQ/Spring AMQP versions, especially **RabbitMQ 4.3+ delivery limits** and native stream client features.

## References

- [Spring AMQP — QueueBuilder API](https://docs.spring.io/spring-amqp/docs/3.1.x/api/org/springframework/amqp/core/QueueBuilder.html): `quorum()`, `stream()`, `withArgument(...)`, TTL, DLX, delivery limit.
- [Spring AMQP — Using the RabbitMQ Stream Plugin](https://docs.spring.io/spring-amqp/reference/stream.html): `QueueBuilder.stream()`, `RabbitAdmin`, `StreamAdmin`, `RabbitStreamTemplate`, and stream listeners.
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, declarations, and listener containers.
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues): classic queue characteristics and replication limits.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, delivery limit, dead-lettering, poison messages, and RabbitMQ 4.3 changes.
- [RabbitMQ — Streams and Superstreams](https://www.rabbitmq.com/docs/streams): queue arguments, retention, offsets, and feature matrix.
- [RabbitMQ — Queue and Policy Configuration](https://www.rabbitmq.com/docs/queues): `x-queue-type`, policy precedence, and parameter declarations.
- [RabbitMQ — Default Queue Type / Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): DQT and vhost settings.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): overflow, drop-head, and reject-publish.
