# PooledChannelConnectionFactory and Correlated Publisher Confirm Limitations

In asynchronous systems, `RabbitTemplate` may emit many messages while `@RabbitListener`s consume messages at varying rates. For every publish, the application needs an **AMQP channel** to communicate with RabbitMQ. Repeatedly creating new TCP connections and channels wastes resources; therefore **Spring AMQP** provides multiple ways to manage connections and reuse channels, including `PooledChannelConnectionFactory`.

However, an option that excels at **borrowing and returning channels** is not necessarily suited for **correlated publisher confirms**. When the application needs to know **exactly which message** the broker confirmed, it must preserve correlation metadata until the asynchronous confirmation signal arrives. That is the core limitation to understand before choosing a connection factory.

This lesson belongs to the **Connections and Channels** chapter of the **SPRING_AMQP** module. We will explore the pooling model, compare it with `CachingConnectionFactory`, configure a producer with publisher confirms and returns, and connect it to exchanges, queues, bindings, consumer acknowledgments, retries, dead-lettering, transactions, and system observability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **TCP connections**, **AMQP channels**, **channel pools**, and **channel caches**.
2. Describe the channel borrow/return lifecycle of `PooledChannelConnectionFactory` and the risks of misusing shared channels.
3. Explain why **correlated publisher confirms** must bind the state of a publish call to a later asynchronous confirm.
4. Choose `CachingConnectionFactory` when `ConfirmType.CORRELATED` and `CorrelationData` are required.
5. Write a Spring Boot example that publishes messages, receives publisher confirms/returns, and distinguishes them from consumer acknowledgments.
6. Inspect metrics for connections, channels, pool contention, outstanding confirms, and backlog to diagnose system behavior.

## 2. How Do Connections Differ from Channels?

AMQP 0-9-1 uses a **connection** as the TCP transport link between the application and RabbitMQ. Inside one connection, the application can open **multiple channels** multiplexed over that connection. Most publish/consume/ack operations happen on a channel.

~~~mermaid
flowchart LR
    subgraph APP["Spring Boot Application"]
        T1["RabbitTemplate A"] --> F["Spring ConnectionFactory"]
        T2["RabbitTemplate B"] --> F
        L["@RabbitListener container"] --> F
    end
    F --> CONN["One AMQP TCP connection"]
    CONN --> CH1["Channel 1"]
    CONN --> CH2["Channel 2"]
    CONN --> CH3["Channel 3"]
    CH1 --> B["RabbitMQ broker"]
    CH2 --> B
    CH3 --> B
~~~

| Concept | Meaning | Cost / Risk |
|---|---|---|
| **Connection** | An AMQP connection over TCP with authentication, heartbeats, and network state | Expensive to recreate; connection disruption affects all channels inside it |
| **Channel** | A logical AMQP session within a connection, with its own identifier | Broker/client must track channel state; subject to count limits |
| **Channel pool** | A set of created channels that app code **borrows** when needed and **returns** when done | Pool exhaustion causes waiting or errors; returned channels must be controlled |
| **Channel cache** | Reuses logically closed channels via a caching mechanism | Requires configuring retained channel count and managing pending confirms |

**A channel is not safe for arbitrary concurrent use from multiple threads.** The RabbitMQ Java client discourages threads from sharing a single channel for concurrent publishing. Unsynchronized channel sharing can interleave frames, cause protocol errors, or complicate confirm correlation. `RabbitTemplate` paired with a connection factory manages borrowing and returning resources; application code should not retain raw channel references and hand them out arbitrarily across threads.

Beyond the channel pool, RabbitMQ also enforces limits like broker-negotiated `channel_max` and OS resources (sockets, file descriptors, memory). Increasing channel counts does not automatically guarantee higher throughput; observe before tuning.

## 3. What Does `PooledChannelConnectionFactory` Manage?

Spring AMQP's `PooledChannelConnectionFactory` provides a **pool of AMQP channels**, backed by **Apache Commons Pool 2**. It manages the connection serving the channels and separates pools for **transactional** vs. **non-transactional** operations. When `RabbitTemplate` needs to publish, the framework borrows an appropriate channel; when the operation finishes and the channel is logically closed, an eligible channel can be returned to the pool for reuse.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant T as RabbitTemplate
    participant F as PooledChannelConnectionFactory
    participant B as RabbitMQ
    P->>T: Send message
    T->>F: Borrow channel
    F-->>T: Channel from pool / newly created channel
    T->>B: basic.publish on channel
    T->>F: Finish operation and return channel
    F-->>T: Channel returns to pool when valid
    T-->>P: Client-side send call completes
    Note over P,B: Send call completion does not prove consumer processing
~~~

### 3.1. Strengths

- **Channel reuse:** reduces frequent channel creation/destruction overhead.
- **Intentional resource capping:** configure pool size, active channel limits, borrow wait time, and contention controls per your version's API.
- **Separates transactional and non-transactional channels:** prevents a channel carrying transaction state from being mistakenly used by normal flows.
- **Suited for short-lived tasks:** each invocation uses a channel within a clear scope and returns it.

### 3.2. What Does the Pool Not Do?

The pool does not make messages **durable**, decide which exchange/binding is used, or automatically handle **retries**, **dead-lettering**, **idempotency**, or database transactions. Nor does "channel pool" mean "opening a separate TCP connection per publish": channels are multiplexed onto an AMQP connection managed by the connection factory.

A pool sized too small under concurrent load can make threads wait for channels; sizing it too large increases open channels and broker overhead. The **in-use state in the channel pool** is not identical to channel counts seen in RabbitMQ Management: an idle channel sitting in the pool may still remain open on the broker.

## 4. Core Limitation: Correlated Publisher Confirms

### 4.1. What Do Publisher Confirms Verify?

RabbitMQ supports **publisher confirms** so the broker notifies the publisher of publication handling outcomes via the confirm protocol. Confirm signals are sent **asynchronously** on the channel that published the message. The broker uses a **channel-scoped delivery tag / sequence number** to identify the confirmed publication; it can confirm publications individually or in batches.

In Spring AMQP, **correlated publisher confirms** let the application attach a `CorrelationData` (often carrying an ID matching `eventId`) to a send call so it knows which business message the broker **acked** or **nacked**.

~~~mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant T as RabbitTemplate
    participant C as Channel with confirm
    participant B as RabbitMQ
    P->>T: publish(eventId=E-01, CorrelationData)
    T->>C: basic.publish + register correlation
    C->>B: Publish on channel + sequence number
    Note over P,B: Producer can proceed with other work
    B-->>C: basic.ack or basic.nack (sequence number)
    C-->>T: Match confirm to publication
    T-->>P: Complete E-01 callback/future
~~~

To match **E-01** to its confirm, the library must track the relationship between **channel, publish sequence number, and `CorrelationData`** until the broker responds. The immediate return from `convertAndSend` cannot substitute for the confirm arriving later.

### 4.2. Why Is Caution Needed with a Channel Pool?

**`PooledChannelConnectionFactory` is not the factory that supports Spring AMQP's correlated publisher confirms flow.** The "borrow channel → send → return to pool" lifecycle is optimized for short-term channel usage, whereas confirms may still be **pending** when the publish call returns. Reusing a channel prematurely complicates matching asynchronous confirms back to older calls.

Design constraint to apply: **if a producer requires `ConfirmType.CORRELATED`, `CorrelationData`, or callbacks/futures to track individual publications, use `CachingConnectionFactory`** with publisher confirms configured properly. Do not simply add `spring.rabbitmq.publisher-confirm-type: correlated` and assume a `PooledChannelConnectionFactory` bean automatically supports the same capability.

This does not mean every application must use correlated confirms. They are needed when the system must know **which** publication the broker confirmed, supporting controlled retries, outbox marking, and per-event observability. For producers without that requirement, pooled channels can be evaluated under real load.

### 4.3. Signals That Must Not Be Equated

| Signal | Origin | What It Tells You | What It Does **Not** Automatically Guarantee |
|---|---|---|---|
| `RabbitTemplate.convertAndSend(...)` returns | Producer client | Client-side send call finished without throwing a synchronous exception | Broker persisted safely, a queue received it, or a listener finished processing |
| **Publisher confirm ACK** | RabbitMQ broker | Broker confirmed the publication under the confirm protocol | Message routed to the intended queue or processed successfully by a consumer |
| **Publisher confirm NACK** | RabbitMQ broker | Publication was not successfully confirmed by the broker | Cannot automatically deduce final business state |
| **Publisher return** | Broker when unroutable and mandatory is appropriately enabled | Message had no matching destination queue to enter | Some consumer processed it successfully |
| **Consumer acknowledgment** | Consumer / listener container | Delivery acknowledgment on the consuming side per ack mode | External transactions, side effects, or related business logic succeeded |
| **Business outcome** | Application / DB | Work succeeded/failed per business contract | Not identical to publisher confirm or consumer ack |

An **unroutable** message can simultaneously receive a **publication ACK** from the broker and be **returned** if `mandatory` and publisher returns are enabled. **A publisher confirm ACK does not prove the target queue received the message.** That is why reliable producers consider confirms, returns, routing, and business-level confirmations together.

## 5. Comparing `PooledChannelConnectionFactory` and `CachingConnectionFactory`

| Criterion | `PooledChannelConnectionFactory` | `CachingConnectionFactory` |
|---|---|---|
| Channel reuse mechanism | Apache Commons Pool 2; borrow/return to pool | Caches previously used channels for reuse |
| Channel group management | Separate transactional and non-transactional pools | Separate transactional and non-transactional channel caches |
| Connection | Manages connections serving pooled channels | Usually one shared connection in `CHANNEL` mode; supports connection caching mode too |
| Channel count limits | Depends on pool settings; monitor borrow/return demand | `channelCacheSize` is cache capacity; becomes a meaningful borrow limit only with an appropriate checkout timeout |
| **Correlated publisher confirms** | **Do not choose for this requirement** | **Supported via `ConfirmType.CORRELATED`** |
| Publisher returns | Do not rely on this factory as the solution for the correlated confirm/return flow | Configurable via `publisherReturns`, `mandatory`, and callbacks |
| Best fit | Reusing channels in short-lived tasks when correlated confirms are not needed | Producers needing per-message ACK/NACK tracking with `CorrelationData` |

In Spring Boot, `CachingConnectionFactory` is normally auto-configured when using `spring-boot-starter-amqp` and no custom connection factory bean is defined. **Do not declare two competing factories for the same purpose without explicitly specifying which bean `RabbitTemplate` and listener containers use.** If defining a custom pooled factory bean, do not assume Boot caching properties automatically enable correlated confirms on the pooled factory.

## 6. Example 1 — Using Pooled Channels When Correlated Confirms Are Not Required

A Spring Boot application can declare `PooledChannelConnectionFactory` when Apache Commons Pool 2 is on the classpath. With Maven:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-pool2</artifactId>
    </dependency>
</dependencies>
~~~

Example connection factory configuration **instead of** the caching configuration in the next section:

~~~java
import org.springframework.amqp.rabbit.connection.PooledChannelConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitPooledFactoryConfig {

    @Bean
    PooledChannelConnectionFactory rabbitConnectionFactory() {
        com.rabbitmq.client.ConnectionFactory client =
                new com.rabbitmq.client.ConnectionFactory();
        client.setHost("localhost");
        client.setPort(5672);
        client.setUsername("lab");
        client.setPassword("lab123456");

        return new PooledChannelConnectionFactory(client);
    }
}
~~~

This is an illustrative local configuration. In real deployments, load host, credentials, TLS, and pool limits from centralized configuration; never hardcode real passwords in source code. Apache Commons Pool 2 must be present at runtime; configure pool limits via the `PoolConfigurer` API of your Spring AMQP version and measure before scaling up.

Assuming the exchange/queue are declared accordingly, the producer can publish with `RabbitTemplate` as usual:

~~~java
@Service
public class AuditPublisher {
    private final RabbitTemplate rabbitTemplate;

    public AuditPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String auditEvent) {
        rabbitTemplate.convertAndSend(
                "audit.events", "audit.logged", auditEvent);
    }
}
~~~

These snippets belong to **the same application**; when splitting into real Java files, import `RabbitTemplate` and `Service` in `AuditPublisher`. The pooled configuration does not create the `audit.events` exchange or queues/bindings automatically: declare them separately or use pre-existing topology.

**Limitation of this example:** the returning call is not a receipt confirming a specific message was handled by the broker. If business logic requires retrying individual events based on ACK/NACK, this option does not satisfy correlated confirm requirements.

## 7. Example 2 — Configuring Correlated Publisher Confirms with Caching

### 7.1. Spring Boot Configuration

For producers needing broker confirmation of **each publish**, use `CachingConnectionFactory`. When using Spring Boot auto-configuration, do not declare the `PooledChannelConnectionFactory` bean from section 6 in the same sample.

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: lab
    password: lab123456
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 25
~~~

| Property | Meaning |
|---|---|
| `publisher-confirm-type: correlated` | Enables publisher confirms correlated with `CorrelationData` |
| `publisher-returns: true` | Enables receiving returned messages when unroutable |
| `template.mandatory: true` | Requests the broker to return unroutable messages in applicable situations |
| `cache.channel.size` | Desired number of channels kept in cache, **not inherently a limit on active channels** |

If **not using Spring Boot auto-configuration**, you can create `CachingConnectionFactory` directly and call `setPublisherConfirmType(CachingConnectionFactory.ConfirmType.CORRELATED)` and `setPublisherReturns(true)`; then configure `RabbitTemplate` with `mandatory` and handle results. This is an **alternative approach**—do not mix both in the same application.

### 7.2. Minimal Topology: Exchange, Queue, Binding

So the producer has an actual target queue, declare a direct exchange and queue:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEventTopology {

    @Bean
    DirectExchange orderEventsExchange() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue orderEventsQueue() {
        return QueueBuilder.durable("orders.created").build();
    }

    @Bean
    Binding orderCreatedBinding(Queue orderEventsQueue,
                                DirectExchange orderEventsExchange) {
        return BindingBuilder.bind(orderEventsQueue)
                .to(orderEventsExchange)
                .with("order.created");
    }
}
~~~

### 7.3. Publishing with `CorrelationData` and Tracking the Future

The example below uses the `CorrelationData.getFuture()` API from modern Spring AMQP releases. `eventId` serves as the tracking key on the producer and is added to AMQP headers so consumers can log the same identifier:

~~~java
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(OrderEventPublisher.class);

    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public String publishCreated(String orderId) {
        String eventId = UUID.randomUUID().toString();
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                "orders.events",
                "order.created",
                orderId,
                message -> {
                    message.getMessageProperties()
                            .setHeader("eventId", eventId);
                    return message;
                },
                correlation);

        correlation.getFuture().whenComplete((confirm, error) -> {
            if (error != null) {
                log.error("Publish confirmation failed, eventId={}",
                        eventId, error);
                return;
            }

            if (!confirm.isAck()) {
                log.warn("Broker NACK eventId={}, reason={}",
                        eventId, confirm.getReason());
                return;
            }

            if (correlation.getReturned() != null) {
                log.warn("Broker ACK but unroutable, eventId={}, reply={}",
                        eventId, correlation.getReturned().getReplyText());
                return;
            }

            log.info("Broker confirmed publication, eventId={}", eventId);
        });

        return eventId;
    }
}
~~~

**Exact interpretation:**

- `convertAndSend(...)` executes the send call; `CorrelationData` ties the publish to the **asynchronous** confirmation outcome arriving later.
- `confirm.isAck()` means the broker ACKed the publication per the publisher confirm protocol. ACK is **not** confirmation that a listener ran successfully.
- `correlation.getReturned()` indicates the associated publication was returned as unroutable in configurations supporting publisher returns and `mandatory`. Spring AMQP arranges to populate the returned message details before completing the confirm future under this supported flow.
- `confirm.getReason()` can be useful for NACKs, though not every scenario carries the full cause in a human-readable string.
- The `eventId` header is set explicitly by the application for **business tracing**; the ID inside `CorrelationData` is for matching publisher confirms and should not be assumed to be a broker-injected header.

The example above only **logs** the outcome. In a real system, tie it to bounded **outbox/retry state**, control the number of unconfirmed in-flight publications, handle timeouts, and shut down safely. An asynchronous callback may run after `publishCreated` has already returned.

### 7.4. Consumer to Distinguish ACKs on Both Sides

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private static final Logger log =
            LoggerFactory.getLogger(OrderCreatedListener.class);

    @RabbitListener(queues = "orders.created")
    public void onCreated(String orderId,
                          @Header("eventId") String eventId) {
        log.info("Consumer processed eventId={}, orderId={}",
                eventId, orderId);
        // Persist business data, check eventId/idempotency if needed.
    }
}
~~~

With Spring AMQP listener container's `AUTO` mode, the consumer typically ACKs the message after the method returns normally. **Consumer ack** is completely different from **publisher confirm**: the broker can confirm a message before a consumer even starts processing it. Business guarantees must be evaluated at data persistence time, transaction boundaries, and listener error handling.

## 8. Practical Limits of Correlated Confirms

Switching to `CachingConnectionFactory` provides the **mechanism** for correlated confirms, but does not mean publishing guarantees zero data loss:

### 8.1. Confirms Arrive Later, Can Be Delayed, or Never Arrive in Time

Broker, network, connection/channel, and system load affect response times. Set an **application-level confirmation deadline**, cap in-flight unconfirmed publishes, and mark `UNKNOWN` state on timeout. A timeout **does not prove the broker never received the message**: the publication may have been accepted while the confirm was lost during a connection drop.

### 8.2. Never Retry Unconditionally When Outcome Is Unknown

If the producer resends the same work after a timeout, the consumer can receive **two copies**. Design consumer **idempotency** by `eventId` or business key to avoid double charging, double inventory reservation, or duplicate notifications. Confirms do not turn delivery into exactly-once.

### 8.3. ACK and Return Answer Two Different Questions

A message can be ACKed by the broker yet match no **binding**. `mandatory` and publisher returns help detect unroutable conditions; checking `confirm.isAck()` alone is insufficient when business logic requires the message to enter a specific queue.

### 8.4. Callbacks and Futures Must Be Bounded

Every `CorrelationData` awaiting confirmation consumes tracking resources. Under high publish rates, control **outstanding confirms**, ACK/NACK latency, wait times, queue depth, and memory. Do not accumulate unbounded futures in a collection or block a thread per future without proper backpressure.

### 8.5. Correlated Confirms Do Not Form an Atomic Transaction with a Database

For example, `Order Service` commits an order and then publishes an event; crashing between the two steps can leave a **missing event**. For critical business data, use the **transactional outbox** (writing business data and the outbox event in the same DB transaction) combined with publishing, confirms, retries, and idempotency to raise reliability. Track outbox state from event creation through broker confirmation.

## 9. Tuning Pooling, Caching, and Concurrency

### With `PooledChannelConnectionFactory`

- Size the pool according to **concurrent tasks genuinely needing to borrow channels**, instead of arbitrarily picking a huge number.
- Monitor channel borrow wait times, waiting requests, pool exhaustion, open channels, and connection errors. Apache Commons Pool 2 provides settings like `maxTotal`, `maxIdle`, and borrow-on-exhaustion behavior; how configuration is passed to the factory depends on your version's API.
- Keep transactional and non-transactional operations clearly separated; do not assume AMQP transactions equal database transactions.
- Do not hold a channel across a long-running async task and return it to the pool at an arbitrary time. Let `RabbitTemplate` and the connection factory manage resources.

### With `CachingConnectionFactory`

- `channelCacheSize` refers to how many channels can be **retained**, not by default a hard cap on open channels. When configuring a positive checkout timeout to cap checkouts, understand the relationship between active channels, cache size, and wait time.
- Enable `ConfirmType.CORRELATED` when producers need per-publish ACK/NACK visibility; enable returns and `mandatory` when unroutable detection is required.
- Separate publisher/consumer load when needed through appropriate connection factory configuration. Always verify actual behavior when swapping in a custom connection factory.
- Measure before increasing cache size or concurrency; adding parallelism can increase broker pressure, channel count, and backlog.

**Do not confuse `prefetch` with channel pool size.** Prefetch controls how many unacked messages a consumer is dispatched; the channel pool/cache controls how the application borrows and reuses channels. The two settings address different bottlenecks.

## 10. Observing in RabbitMQ Management

RabbitMQ Management (typically at `http://localhost:15672` if the plugin is enabled) helps inspect:

| Area / Metric | What to Observe | What Can Be Inferred |
|---|---|---|
| **Connections** | Connection count and state | Whether the app holds open TCP/AMQP connections; abnormal reconnects |
| **Channels** | Channel count, parent connection, publish/confirm/ack activity | Open channel count, excessive churn, or error-closed channels |
| **Exchanges** | Exchange type, routing/bindings | Which queues messages can reach |
| **Queues and Streams** | Ready, Unacked, Consumers, message rates | Whether consumers keep up or messages are piling up |
| **Producer logs/metrics** | `eventId`, publish timestamp, confirm ACK/NACK, return, latency | How specific publications were confirmed by the broker |
| **Application metrics** | Pool active/idle/waiters, cache utilization, outstanding confirmations | Whether pool/cache contention or pending confirm backlogs exist |

Management shows **broker-side channel counts**, which generally do not directly reflect **idle** entries inside the application's pool; to know whether the pool is starving, instrument the pool/client and inspect logs. Management also does not automatically display a table of `CorrelationData` per publish: the application must log or emit appropriate metrics.

### Exercise A — Observing Pooled Channels

1. Run RabbitMQ and the app using `PooledChannelConnectionFactory` from section 6, with a valid exchange/binding configured for `audit.events`.
2. Send a small batch of messages via the producer and inspect connection/channel counts in Management.
3. Repeat under controlled higher concurrent load, tracking publish latency and channel borrow wait states in the app.
4. Note cases where the pool is undersized, then tune pool parameters appropriately and compare. Do not assume channels must close completely after each publish, since they can be retained for reuse.

### Exercise B — Correlated Confirm with a Target Queue

1. Use the `CachingConnectionFactory` app configured as in section 7.
2. Publish `ORD-1001` to `orders.events` with routing key `order.created`.
3. Observe the `eventId` and `Broker confirmed publication` logs when the broker returns ACK.
4. Observe the consumer receiving the matching `eventId` if the listener is running. Compare timestamps of the publisher confirm and consumer log, recognizing they are two distinct signals.

### Exercise C — ACK Yet Unroutable

1. Keep `publisher-returns: true` and `template.mandatory: true` enabled.
2. Publish to the **existing exchange** `orders.events` but use routing key `order.unknown`, which has no matching binding.
3. Verify the returned message result for `eventId`; the publisher confirm may still ACK the publication.
4. Verify the `orders.created` queue does not grow due to the unmatched routing key. Never assume ACK means the message reached a queue.

### Exercise D — Lost Confirms and Retries

In an isolated test environment, simulate a connection failure around publish/confirm time and record events in an unknown state. Design bounded retries and a duplicate-resistant consumer; never close connections or delete queues on a broker shared by other services. Verify that the system does not mark an event `DELIVERED` solely because `convertAndSend` returned.

## 11. Common Errors

| Symptom | Causes to Check | Resolution |
|---|---|---|
| Configured correlated confirms yet callbacks never fire | App is using a pooled factory or confirm was not enabled on the right bean | Check which connection factory is actually injected; use caching with `CORRELATED` |
| `convertAndSend` throws no error yet message never enters queue | Wrong exchange, routing key, binding, vhost; or consumer processed it immediately | Inspect Management, enable mandatory/returns, check queue and logs |
| Confirm ACKed yet no consumer log appears | Unroutable message, stopped consumer, backlog, listener error | Check returns, Ready/Unacked, Consumers, and listener logs |
| Many open channels yet pool appears busy | Channels retained for reuse; tasks not returning channels; pool sizing | Measure active/idle/waiters in app and channel count on broker |
| Sending threads wait a long time | Pool exhausted or channel checkout limited | Measure borrow wait time, check concurrency, cap load sensibly |
| Slow confirms and rising producer memory | Too many in-flight publications / futures | Cap outstanding confirms, set timeouts, and apply backpressure |
| Retries cause duplicate processing | Producer unsure whether previous publish was received | Use event IDs, outbox, and idempotent consumers |
| Queue has messages yet none are processed | No consumers, listener errors, unusual prefetch/ack | Check Ready, Unacked, Consumers, retry/DLQ |

## 12. Self-Check Questions

**Question 1.** Are a channel pool and a TCP connection pool the same thing?

No. `PooledChannelConnectionFactory` focuses on reusing **AMQP channels**, which can coexist on a single TCP connection. Connection costs and limits differ from channels.

**Question 2.** Why is `convertAndSend` returning not enough to mark an event "confirmed by the broker"?

Because the client-side send call and the **asynchronous publisher confirm** are two different milestones. You must await/receive ACK/NACK and manage timeouts.

**Question 3.** If you must match ACK/NACK per `eventId`, which factory should you use?

Use `CachingConnectionFactory` supporting `ConfirmType.CORRELATED` and pass `CorrelationData`. Do not rely on `PooledChannelConnectionFactory` for the correlated confirm flow.

**Question 4.** Does a broker publisher confirm ACK mean a `@RabbitListener` succeeded?

No. The confirm only covers publication; consumer ack and business outcome are separate signals.

**Question 5.** When a message has a wrong routing key, why can a publisher confirm still ACK?

The broker can confirm it accepted the publication even when no binding matches the message. `mandatory` and publisher returns are needed to detect unroutable messages.

**Question 6.** Why do producers and consumers still need idempotency even with correlated publisher confirms?

Because confirms can be lost or delayed, producer retries can send a message multiple times. Consumers must detect already-processed `eventId`s to avoid repeating side effects.

## 13. Takeaways

- **`PooledChannelConnectionFactory`** uses Apache Commons Pool 2 to reuse AMQP channels; suitable when pooling benefits are proven under real load and **correlated publisher confirms are not required**.
- **`CachingConnectionFactory` + `ConfirmType.CORRELATED` + `CorrelationData`** is the right choice when producers must match broker ACKs/NACKs to individual publications.
- **Publisher confirms, publisher returns, consumer acks, and business outcomes are independent milestones.** Never substitute one signal for the others.
- Reliable operation also requires **correct bindings, bounding outstanding confirms, bounded retries, DLQs, idempotency, transactional outbox, and observing connections/channels/queues**.
