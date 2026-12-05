# Heartbeat, Disconnection Detection, and Recovery Time

In a system using **RabbitMQ and Spring AMQP**, the connection between the application and the broker can drop at any time: broker restarts, brief network interruptions, network appliances silently dropping idle TCP connections, long JVM GC pauses, or an exhausted broker failing to respond promptly. An open socket on the application side **does not mean** the path to the broker is still working.

Operational reliability does not end at "can the application reconnect?" You need to know **when failures are detected, how long until retries begin, when consumers actually start receiving messages again, and what happened to messages that were in-flight or being processed**. These intervals and uncertainty windows determine end-to-end reliability.

This lesson belongs to the **Connection Recovery** chapter of the **SPRING_AMQP** module. It connects RabbitMQ's heartbeat mechanism with `CachingConnectionFactory`, `RabbitTemplate`, `@RabbitListener`, exchanges–queues–bindings, publisher confirms, acknowledgments, retries, dead-lettering, and system observability. The goal is to design measurable connection recovery while safely handling risks of **lost messages, duplicate publishes, and duplicate processing**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why TCP can enter a *half-open* state and how AMQP heartbeats help detect dead connections.
2. Distinguish **heartbeat timeout**, **connection timeout**, **reconnect retry delay**, **consumer recovery**, and **message retry**.
3. Configure heartbeats for RabbitMQ/Spring Boot; understand how both sides negotiate the heartbeat value.
4. State Spring AMQP's role in recovering connections, channels, listeners, and topology declarations; avoid configuring two overlapping recovery mechanisms.
5. Build a timeline to measure **end-to-end downtime**, without equating socket reopening time with processing recovery time.
6. Identify uncertain publish outcomes after connection loss and design publisher confirms/returns together with an outbox.
7. Explain why a consumer may receive a message again after DB commit but before ACK, and use idempotency to prevent duplicate side effects.
8. Test broker restarts, network blackholes, heartbeat false positives, and topology recovery with concrete metrics.

## 2. Scenario: The Connection Looks Healthy, Yet Messages Stop Flowing

Suppose the Order service has two components:

- `RabbitTemplate` publishes the `OrderPaid` event to `orders.events.exchange` with routing key `order.paid`.
- Inventory's `@RabbitListener` reads from `inventory.order-paid.queue` and updates stock.

A network appliance drops the path while no traffic is being exchanged. At that moment, neither the JVM nor the broker may immediately realize the other side is unreachable.

~~~mermaid
sequenceDiagram
    participant P as Spring AMQP application
    participant N as Network
    participant B as RabbitMQ
    P->>B: AMQP connection active
    Note over N: Path broken / half-open
    P--xB: TCP traffic cannot reach broker
    Note over P,B: Periodic heartbeat or other traffic
    Note over P,B: One side detects inactivity
    P->>P: Close broken connection/channel
    P->>B: Attempt to establish new connection
    B-->>P: New AMQP connection succeeds
    P->>P: Restore listeners and consumers
    B->>P: Delivery resumes
~~~

Without heartbeats, a half-open TCP connection can linger for quite a long time depending on the operating system and network equipment. **TCP keepalive** can help, but default OS intervals are rarely tuned for fast detection of dead application connections. AMQP heartbeats act as a complementary mechanism to detect when a connection is no longer exchanging frames.

**Note:** Not every failure waits for a heartbeat. Explicit socket errors, active broker connection closures, publish exceptions, or connection resets can be detected immediately. Heartbeats mainly catch silent outages where the application has received no close signal.

## 3. What Is an AMQP Heartbeat?

RabbitMQ supports **heartbeats** at the **AMQP connection** level. Once a connection is open, both peers can exchange heartbeat frames to prove the link is alive. Regular AMQP frames also count as connection activity; when traffic is continuous, separate heartbeat frames do not necessarily need to be sent every cycle.

Basic mental model:

- **Heartbeat timeout** is the negotiated inactivity detection interval, measured in seconds.
- Heartbeat frames are typically sent approximately **every half of the heartbeat timeout** when the connection has no other traffic.
- If two consecutive heartbeat cycles pass with no valid activity, the monitoring peer may conclude the other side is unresponsive and close the connection.
- Actual detection time depends on the timestamp of the last traffic, scheduler behavior, system load, and network conditions; it is **not an exact hard deadline**.

For example, if the negotiated heartbeat timeout is 30 seconds, heartbeats may be sent roughly every 15 seconds while idle. Do not interpret a setting of `30` as "a heartbeat is only sent once every 30 seconds" or "every failure is guaranteed to be detected in exactly 30 seconds."

### 3.1. Negotiated Heartbeat Value

Both the RabbitMQ server and the AMQP client propose a heartbeat value. Under RabbitMQ's standard negotiation rules:

- If **both values are non-zero**, the **smaller** value is chosen.
- If **one side is 0** and the other is non-zero, the non-zero value is used.
- If **both are 0**, heartbeats are disabled.

Thus, setting a 30-second client heartbeat **does not guarantee** the connection uses 30 seconds if the server proposes a smaller positive value. Always inspect the negotiated value on the live connection instead of reading config files alone.

| Client Proposed | Broker Proposed | Negotiated Heartbeat |
| ---: | ---: | ---: |
| 30 s | 60 s | 30 s |
| 60 s | 20 s | 20 s |
| 0 s | 60 s | 60 s |
| 0 s | 0 s | Disabled |

**Do not disable heartbeats** just to mask a timeout issue. When both sides set 0, half-open connections become harder to detect, greatly increasing recovery time.

### 3.2. Why Can Too Low a Heartbeat Backfire?

An overly short timeout can cause RabbitMQ or consumers to report connection loss when the network is merely experiencing brief latency. Common triggers include:

- Long JVM **stop-the-world GC** pauses or CPU-starved threads.
- Container **CPU throttling** preventing the application from being scheduled in time to process frames.
- Bursty network packet delays or loss.
- An overloaded broker, slow I/O, or uneven process scheduling.
- Temporary congestion or flow control, which must be distinguished from an actual connection drop.

Too low a heartbeat timeout easily triggers a **disconnect → reconnect → redeclare/consumer recovery → disconnect** cycle, making the incident worse. Very small values like 1–2 seconds carry a high risk of *false positives* in ordinary environments.

Conversely, an overly high timeout delays detection of silent link drops. Choose based on **network characteristics, GC pause durations, broker load, failover requirements, and practical recovery latency**. Values around 20–60 seconds are a pragmatic starting point for environment testing, not a universal guarantee.

### 3.3. Heartbeats Are Not Business Health Checks

Heartbeats only prove that **the connection can still exchange AMQP frames**. They do not prove that:

- Exchanges and bindings are correct.
- Messages are routed to the target queue.
- Listeners are processing fast enough.
- The target database is healthy.
- Every business message is getting ACKed.
- Queues have no backlog or DLQs are not growing.

Therefore, monitor heartbeat/connection metrics **alongside** publish confirms, consumer states, message lag, and business errors.

## 4. Distinguishing Recovery-Related Time Intervals

In operational docs, the word "timeout" is easily overloaded for very different mechanisms:

| Parameter/Mechanism | When Does It Start? | Primary Meaning |
| --- | --- | --- |
| **Heartbeat timeout** | On an established AMQP connection | Detects that the peer is no longer exchanging frames |
| **Connection timeout** | When the client attempts to open a TCP connection to the broker | Time limit for establishing a single new connection |
| **Connection retry/backoff** | After a failed connection or recovery attempt | Governs when to retry and optionally increases retry spacing |
| **Listener recovery interval** | When a listener container cannot continue consuming and needs recovery | Spacing between container recovery attempts, depending on container type |
| **Publisher confirm timeout** | After publishing while awaiting broker confirmation | How long the caller waits for publish confirmation; timeout does not prove the broker never received it |
| **Reply timeout** | With `convertSendAndReceive()` or request–reply | How long the client waits for a request reply |
| **Message retry backoff** | After a business handler fails to process a message | Pause before retrying message processing |

**Heartbeat/reconnect retries do not replace message retries.** For instance, if the connection is healthy while the target database is down, that is a **message processing error**; if a consumer cannot open a socket to the broker, that is a **connection error**. A business retry config like `RetryInterceptorBuilder` will not shorten network outage detection time.

## 5. Spring AMQP Architecture During Connection Loss

In a Spring Boot app using `spring-boot-starter-amqp`, the common components are:

- **`CachingConnectionFactory`**: manages RabbitMQ connections/channels and caches resources for reuse while valid.
- **`RabbitTemplate`**: acquires or uses an appropriate channel for publishing/request–reply.
- **`SimpleMessageListenerContainer`** or **`DirectMessageListenerContainer`**: creates consumers, manages deliveries, ACKs, and consumption recovery.
- **`RabbitAdmin`**: can re-declare managed exchange, queue, and binding beans when a new connection is created.
- **RabbitMQ Java client**: the protocol/socket layer used by Spring AMQP.

### 5.1. Who Owns Recovery?

The RabbitMQ Java client has its own **automatic connection/topology recovery** feature. Spring AMQP also has its own framework mechanisms for managing and recovering connections, consumers, and topology.

In standard Spring AMQP usage, **let the framework manage recovery** instead of enabling a second independent auto-recovery layer and assuming both always coordinate cleanly. Spring AMQP typically disables the RabbitMQ Java client's automatic recovery when managing connections via `CachingConnectionFactory`. Verify exact behavior against your specific Spring AMQP and RabbitMQ Java client versions.

Practical consequences:

1. When a connection breaks, the connection factory must discard/avoid reusing broken connections and channels.
2. The listener container detects invalid consumers and attempts to reopen consumers/channels.
3. `RabbitTemplate` can create a new connection/channel for subsequent publishes once the broker is ready.
4. `RabbitAdmin` (when configured/enabled) can re-declare managed topology.
5. The application must handle **uncertain publish/ACK outcomes** and messages that may be redelivered.

**Recovery does not mean "resuming from the exact prior position."** A new channel has a fresh delivery tag sequence; unacked messages may be redelivered; confirms pending on an old channel cannot be assumed successful.

### 5.2. Example Configuration in Spring Boot

Example configuration for Spring Boot 3.x; verify exact property names against your framework version:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672

    # Duration. Client requests a 30-second heartbeat;
    # actual value is still negotiated with RabbitMQ.
    requested-heartbeat: 30s

    # Limit for a single TCP connection establishment attempt.
    connection-timeout: 5s

    # Used to detect uncertain publishes and routing failures.
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
        max-concurrency: 4
~~~

This snippet **omits** `listener.simple.retry.enabled` because message-processing retry is a separate decision. Listener connection recovery timing may need to be configured on the container factory if you want a custom retry schedule instead of the default.

If the application resolves broker addresses across multiple nodes, a load balancer, or a cluster service, verify the environment's DNS/routing behavior. Reconnecting to the same address does not prove the broker is ready to accept AMQP traffic or that a queue has an active leader.

### 5.3. Listener Factory with Explicit Recovery Interval

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitListenerRecoveryConfig {

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Interval between consumer/container recovery attempts,
        // NOT the heartbeat timeout.
        factory.setRecoveryInterval(5_000L);
        return factory;
    }
}
~~~

The example above uses the **Simple** listener container. With `DirectMessageListenerContainer`, consumer management strategies and recovery setters differ, so do not copy settings from Simple to Direct without checking the API.

**Important:** `recoveryInterval=5_000 ms` does not mean "if the network drops for 5 seconds, the consumer is back in 5 seconds." It only controls the recovery attempt schedule, while failure detection, socket setup, AMQP handshakes, topology checks, and broker readiness take additional time.

## 6. Breaking Down End-to-End Recovery Time

We can divide the outage duration—from the moment the link actually breaks until a new message is processed and committed successfully—into distinct segments:

~~~text
t0: Link fails
  |
  +-- T_detect ------> Application detects connection/channel is unusable
  |
  +-- T_backoff -----> Recovery attempt begins
  |
  +-- T_connect -----> TCP + TLS (if used) + AMQP handshake succeeds
  |
  +-- T_topology ----> Required exchanges/queues/bindings are ready
  |
  +-- T_consumer ----> Consumer registers and begins receiving deliveries
  |
  +-- T_process -----> Message is processed and DB commits
  v
t1: Business flow is operating again
~~~

For time budgeting, you can estimate:

\[
T_{\text{end-to-end}} \approx T_{\text{detect}} +
T_{\text{backoff}} + T_{\text{connect}} +
T_{\text{topology}} + T_{\text{consumer}} +
T_{\text{process}}
\]

This is a model for **analysis**, not an exact recovery-time guarantee. Phases may overlap, repeat, or span multiple retries. While the broker remains unavailable, `T_backoff + T_connect` can repeat for several cycles.

### 6.1. A Measurable Example

Suppose a system records the following during **one test run**:

| Milestone | Illustrative Value |
| --- | ---: |
| Network failure occurs | `t=0s` |
| Application detects failure | `t=24s` |
| Eligible recovery attempt starts | `t=27s` |
| New AMQP connection opens | `t=29s` |
| New consumer receives first delivery | `t=31s` |
| First post-recovery transaction commits | `t=32s` |

In this run, it took roughly **32 seconds** to restore the business processing pipeline. You cannot conclude from this that "heartbeat=30s always means 32s downtime"; these numbers belong to one scenario with its specific traffic and disconnect timing.

Track these separately:

- `time_to_detect_connection_failure`;
- `time_to_open_new_connection`;
- `time_to_first_consumer_delivery`;
- `time_to_first_successful_processing`;
- `oldest_queued_message_age` after recovery.

If a large backlog builds up during the outage, the time to **drain the backlog** will exceed the time to first delivery.

### 6.2. Downtime and Backlog Catch-Up Time

Suppose during the outage, producers continue publishing to the broker at 100 messages/s while consumers are down for 30 seconds. The queue accumulates roughly:

\[
B = 100 \times 30 = 3{,}000\ \text{messages}
\]

Once consumers recover and process at 150 messages/s while producers keep sending 100 messages/s, the net drain rate is only 50 messages/s. Ideal time to drain the backlog:

\[
T_{\text{drain}} \approx \frac{3{,}000}{150 - 100}
= 60\ \text{seconds}
\]

Hence, **fast detection and reconnection** do not immediately return message latency to normal. You must account for backlog size, throughput, DB processing time, and consumer scaling capacity.

## 7. What Happens to In-Flight Publishes When a Connection Dies?

This is the most critical uncertainty window on the producer side:

~~~text
Application sends PUBLISH(eventId=E42)
               |
               +---- Broker may already have received and routed it
               |
       Connection drops before application receives publisher confirm
               |
       Caller cannot be sure of the outcome
~~~

Both extreme responses are dangerous:

- **Assuming success** without evidence: can lose the event if the broker never received it.
- **Sending a brand-new event with a different eventId**: can cause two business effects because the first publish actually succeeded.

The right path is to preserve **one stable eventId**, use **publisher confirms** to learn broker ACK/NACK outcomes, use **publisher returns** to catch unroutable messages, and persist the source event durably so retries are safe.

### 7.1. Publisher Confirms vs. Consumer ACKs

- **Publisher confirm**: the broker confirms it processed the publish under broker/queue durability guarantees.
- **Publisher return**: with `mandatory=true` and returns enabled, the publisher is notified when a message cannot be routed to any queue under applicable rules.
- **Consumer ACK**: the broker learns that a delivery was acknowledged as processed by the consumer.
- **Business commit**: business state changes are recorded by the DB or target system.

An exchange can accept a publish and emit a confirm ACK even while the message is **unroutable** due to no matching binding. With `mandatory` enabled, publisher returns provide the missing signal. A confirm ACK **does not replace** a business commit.

### 7.2. Example Using CorrelationData When Publishing

~~~java
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public final class ReliablePublisher {

    private final RabbitTemplate rabbitTemplate;

    public ReliablePublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void send(OrderEvent event) throws Exception {
        // eventId must stay stable when retrying the same event.
        String id = event.eventId().toString();
        var correlation = new CorrelationData(id);

        rabbitTemplate.convertAndSend(
                "orders.events.exchange",
                "order.paid",
                event,
                message -> {
                    message.getMessageProperties().setMessageId(id);
                    message.getMessageProperties().setDeliveryMode(
                            MessageDeliveryMode.PERSISTENT);
                    return message;
                },
                correlation);

        var confirm = correlation.getFuture()
                .get(5, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + confirm.getReason());
        }

        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Publish could not be routed to any queue");
        }
    }

    public record OrderEvent(
            java.util.UUID eventId,
            String orderId,
            String status) {}
}
~~~

This example requires `RabbitTemplate` configured with an appropriate DTO converter, `publisher-confirm-type: correlated`, `publisher-returns: true`, and `template.mandatory: true` as shown earlier. It demonstrates how to **inspect publish results**, not a complete outbox.

**Important:** a timeout on `correlation.getFuture().get(...)` produces an **unknown outcome**. When the connection drops after publishing, never assume the event failed to reach the queue. If the event carries business significance requiring redelivery, keep a durable record with the same `eventId`, such as a transactional outbox.

### 7.3. Transactional Outbox When Events Cannot Be Lost

If the application updates an order in the database and then emits an event, it must guard against this window:

~~~text
COMMIT orders.status='PAID'
        ↓ application crashes
PUBLISH OrderPaid never happened
~~~

A **transactional outbox** stores `orders` and `outbox_events` **within the same DB transaction**. A relay reads events from the outbox and publishes them, marking an event published only upon a valid publish outcome. If the relay crashes after broker confirmation but before marking the row, the event may be published again; consumers must be idempotent.

Diagram:

~~~mermaid
sequenceDiagram
    participant O as Order service
    participant DB as Orders DB + Outbox
    participant R as Outbox relay
    participant B as RabbitMQ
    O->>DB: BEGIN / update order / insert eventId=E42 / COMMIT
    R->>DB: Read unpublished E42
    R->>B: Publish E42 with CorrelationData
    Note over R,B: Connection lost or confirm never arrives
    R->>DB: Keep E42 for retry
    R->>B: Republish SAME E42
    B-->>R: Confirm + valid routing
    R->>DB: Mark published
~~~

This approach targets **at-least-once publishing**, not exactly-once. Outbox rows must be retained appropriately, stuck rows must trigger alerts, and persistent publish failures need an operational handling path.

## 8. What Happens to Consumed Messages When a Connection Dies?

Losing a connection invalidates the channel holding the delivery. Messages already delivered but **not yet ACKed by the broker** can generally be returned to ready state by the broker and redelivered to a consumer after recovery, provided the queue/message was not dropped by other policies.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant DB as Business DB

    B->>C: Delivery E42
    C->>DB: BEGIN / update / COMMIT
    Note over B,C: Connection drops before ACK reaches broker
    Note over B: E42 remains unacked
    B->>C: After recovery: redelivery E42
    C->>DB: Check eventId E42
    DB-->>C: Already processed; skip side effect
    C-->>B: ACK
~~~

There are three basic failure windows:

| Failure Timing | Possible Business State | Proper Handling |
| --- | --- | --- |
| Before DB commit and before ACK | Transaction may roll back; delivery remains unacked | Redelivery reprocesses it |
| After DB commit but before broker receives ACK | Side effect occurred; message may be redelivered | Deduplicate by `eventId`; never apply twice |
| ACK sent **before** DB commit | Broker may discard message even if database rolls back | **Avoid early ACK**; commit before ACK |

Therefore, successful connection recovery **does not** guarantee "each message runs only once." Design for duplicate deliveries while protecting business effects.

### 8.1. Distinguishing Spring AMQP ACK Modes

| Mode | Timing/Unit of ACK | Notes |
| --- | --- | --- |
| `AcknowledgeMode.AUTO` | Listener container ACKs after listener completes successfully per container rules | Not RabbitMQ Java client's unconditional auto-ack |
| `AcknowledgeMode.MANUAL` | Application code explicitly calls `basicAck`, `basicNack`, or `basicReject` | Easy to ACK early or forget ACK if exception handling is incomplete |
| `AcknowledgeMode.NONE` | Broker treats delivery as ACKed immediately upon dispatch (auto-ack) | Unsuitable when redelivery is needed if consumer fails mid-processing |

Example synchronous listener receiving an event and invoking a transactional service:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryListener {

    private final InventoryService inventoryService;

    public InventoryListener(InventoryService inventoryService) {
        this.inventoryService = inventoryService;
    }

    @RabbitListener(
            queues = "inventory.order-paid.queue",
            containerFactory = "rabbitListenerContainerFactory")
    public void onOrderPaid(OrderEvent event) {
        // Wait for the service transaction to finish before returning.
        inventoryService.applyOnce(event);
    }
}
~~~

Here `InventoryService.applyOnce()` should use a single database transaction to both update business data and insert a processing marker keyed by `(consumerName, eventId)` with a unique constraint. If the marker already exists, the service returns without repeating side effects. The listener **returns only after the service commits**, so the `AUTO` container ACKs afterward.

If a listener calls `executor.submit(...)` and returns immediately, the ACK can fire before background work finishes—an especially dangerous bug on unstable networks.

### 8.2. ACKs on an Old Channel Cannot Be Arbitrarily Resent

A delivery tag is meaningful **only on the channel on which RabbitMQ delivered that message**. Once that channel closes and a new one is opened, you cannot use the old delivery tag to ACK on the new channel. In `AcknowledgeMode.AUTO`, the container manages channels/tags; in `MANUAL` mode, code must handle channel lifecycles and ACK exceptions very carefully.

A lost ACK is not a reason to "craft a new ACK using a remembered tag." Let the broker redeliver and let an idempotent handler verify whether the event was already processed.

## 9. Do Exchanges, Queues, and Bindings Recover Automatically?

Connection recovery is only one step. Producers still need exchanges/routing, and consumers still need queues and subscribe permissions.

Spring AMQP provides `RabbitAdmin` to declare exchanges, queues, and bindings from application beans when conditions permit; this typically runs when a connection is established and can re-declare topology on new connections. Do not treat `RabbitAdmin` as a magic fixer for every topology mismatch:

- **Durable queues/exchanges** usually survive broker restarts and do not need recreation on every reconnect.
- **Exclusive/auto-delete queues** have special lifecycles; after disconnect they may be deleted and recreated, and old messages are not automatically preserved.
- **Incompatible queue arguments** (queue type, DLX, quorum arguments, etc.) cause redeclaration to fail with a protocol error. Repeated recovery will not resolve configuration conflicts.
- **Wrong routing key bindings** can cause publisher returns or messages missing the queue even when the connection is healthy.
- **Wrong permissions, virtual host, credentials, or TLS** will keep failing recovery until fixed.
- If a queue was deleted due to an operational mistake, re-declaring it will not recover lost messages that were inside it.

Example durable topology:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEventsTopology {

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange("orders.events.exchange", true, false);
    }

    @Bean
    Queue inventoryOrderPaidQueue() {
        return QueueBuilder.durable("inventory.order-paid.queue")
                .build();
    }

    @Bean
    Binding inventoryOrderPaidBinding() {
        return BindingBuilder.bind(inventoryOrderPaidQueue())
                .to(ordersEventsExchange())
                .with("order.paid");
    }
}
~~~

In production systems with DLX/DLQ, declare the error queue and its binding as well; if a listener rejects a message without requeuing, it needs a clear inspection path. **A DLX cannot fix missing connections**: dead-lettering only occurs when the broker already holds the message and a dead-letter event triggers.

## 10. Combining Heartbeats with Loss and Duplicate Prevention

A reliable recovery architecture consists of multiple layers:

| Layer | Tool | Problem Solved |
| --- | --- | --- |
| Link failure detection | AMQP heartbeat, TCP/socket errors | Recognizes when a connection is no longer usable |
| Reconnection | Spring AMQP connection factory + listener container | Reopens connections, channels, and consumers |
| Routing restoration | Managed `RabbitAdmin`/topology | Ensures exchanges, queues, and bindings exist |
| Publish verification | Publisher confirms + mandatory returns | Distinguishes broker acceptance from unroutable publishes |
| Source event persistence | Transactional outbox | Prevents losing events after DB commit and before publish |
| Delivery durability | Durable queues, persistent messages, consumer ACK | Allows unprocessed messages to redeliver within queue guarantees |
| Duplicate handling | Inbox/unique constraint + idempotent handler | Ensures redeliveries or republishes never apply side effects twice |
| Business error handling | Retry budget, DLX, and terminal DLQ | Prevents infinite poison-message loops |
| Observability & reconciliation | Metrics, logs, traces, reconciliation | Confirms true recovery and detects data drift |

**Do not lump everything under the word "recovery."** Opening a new connection only restores communication. Protecting in-flight publishes, pending ACKs, and committed business state requires separate mechanisms.

## 11. Monitoring: How to Measure Disconnection and Recovery

Measure at least **three perspectives**: AMQP connections, consumers, and business progress.

### 11.1. Connection and Channel Indicators

| Metric/Event | Purpose |
| --- | --- |
| Connection open/close and reason | Shows whether recovery actually started |
| Channel shutdown / protocol exceptions | Separates socket errors from channel/topology errors |
| Heartbeat timeouts / missed heartbeats | Identifies genuine failures or false positives |
| Connection attempts, failures, successes | Tracks retry/backoff cycles |
| Negotiated heartbeat and connection lifetime | Verifies effective runtime configuration |
| Broker connection count, channel count, churn | Detects reconnect storms |
| Resource alarms, disk/memory pressure, network latency | Avoids misdiagnosing overload as a simple heartbeat failure |

### 11.2. Producer and Consumer Indicators

| Metric | What It Detects |
| --- | --- |
| `publish_confirm_ack`, `publish_confirm_nack`, `confirm_timeout` | Successful publishes or uncertain outcomes |
| `publisher_return_count` by exchange/routing key | Invalid bindings or routing |
| `consumer_count` and listener state | Whether consumers re-registered after reconnect |
| `messages_ready`, `messages_unacknowledged` | Queue backlog and unacked deliveries |
| Redelivery rate | Crashes, lost ACKs, or repeated requeues |
| Time to first delivery/commit | Actual recovery latency at the business layer |
| Outbox pending age | Source events waiting to be published |
| DLQ size/oldest age | Ongoing business failures after recovery |
| Deduplication hits | Number of duplicate messages safely blocked |

Exact metric names depend on Micrometer, the RabbitMQ management/Prometheus exporter, and application instrumentation; the names listed here represent **concepts to measure**, not guaranteed built-in Spring Boot metric names.

### 11.3. Timestamped Timeline Logging

Record meaningful timestamps:

~~~text
2026-11-26T10:00:00.000+07:00 connection_unreachable broker=rabbit-1
2026-11-26T10:00:24.200+07:00 connection_closed cause=heartbeat_timeout
2026-11-26T10:00:27.200+07:00 reconnect_attempt attempt=1
2026-11-26T10:00:29.000+07:00 connection_open broker=rabbit-2
2026-11-26T10:00:30.100+07:00 consumer_registered queue=inventory.order-paid.queue
2026-11-26T10:00:31.700+07:00 first_event_committed eventId=E42
~~~

This is an **example log**, not a format emitted automatically by Spring AMQP. The `cause` field must come from actual exceptions/diagnostics; do not label every disconnect as a heartbeat timeout.

When logging individual events, include `eventId`, queue, routing key, correlation ID, and publish/receive/commit timestamps. Do not dump full payloads containing sensitive data solely to debug connection issues.

## 12. Liveness, Readiness, and When to Serve Traffic

In Kubernetes or other orchestrators, separate two distinct questions:

- **Liveness**: is the process alive and still capable of recovering on its own?
- **Readiness**: is the instance currently able to serve its expected business traffic?

Do not make **a single RabbitMQ disconnect fail liveness and restart every pod**. While Spring AMQP is recovering normally, constant restarts can extend downtime, trigger fresh connection cycles, and cause reconnect storms.

For HTTP endpoints that strictly depend on synchronous RabbitMQ publishing, readiness may reflect broker unavailability. For a pure queue worker with no load-balanced HTTP traffic, design readiness around your actual orchestration needs; pinging a connection independently still does not prove listeners are actively consuming messages.

Readiness checks should reflect product needs: valid connection, registered listeners, expected queues, bounded backlog, and responsive dependencies. Liveness checks should detect deadlocked or unrecoverable processes rather than turning every brief network blip into a restart loop.

## 13. Recovery Test Scenarios

Run these in a test environment with real RabbitMQ and Spring Boot instances. Use the same `eventId` from producer to consumer to trace outcomes. Measure **T_detect**, **T_connect**, **T_first_delivery**, and **T_first_commit** separately.

### Scenario A — Controlled Broker Restart

1. Create the exchange, durable queue, and binding as in section 9.
2. Start the producer/consumer, send a test event, and confirm it commits.
3. Restart the RabbitMQ broker in the test environment.
4. Observe connection/channel closures, listener recovery attempts, and consumer re-registration.
5. Publish a new event once the broker is ready; verify processing succeeds.

**Expected:** the application reconnects automatically and receives new deliveries. Measured downtime includes broker startup and readiness time, not just the recovery interval.

### Scenario B — Blackhole Network (Half-Open)

1. Run the connection normally under low traffic.
2. In the test environment, drop network traffic without sending TCP FIN/RST.
3. Observe how long it takes the client/broker to detect the dead connection.
4. Restore connectivity and measure how long it takes the consumer to receive and commit a new message.

**Expected:** heartbeats detect silent dead connections. Detection timing can differ noticeably from an immediate `connection refused` error.

### Scenario C — Heartbeat Too Low Under Load

1. Measure the currently negotiated heartbeat.
2. In the test environment, configure an abnormally short heartbeat.
3. Induce controlled CPU/GC load or network latency.
4. Observe false-positive disconnects, reconnect rates, and backlog growth.
5. Restore a validated heartbeat value.

**Expected:** observe the trade-off between detection speed and stability; never pick a tiny heartbeat just to make failover charts look fast.

### Scenario D — Publish Succeeds but Confirm Is Lost

1. Save event `E42` in the outbox.
2. Have the relay publish `E42`; simulate connection loss before the confirm arrives.
3. Restart/resume the relay and let it retry the **same E42**.
4. Observe that the event may appear more than once.
5. Verify the idempotent consumer applies side effects only once.

**Expected:** no lost events from unknown outcomes; no duplicate business effects.

### Scenario E — Missing Route After Recovery

1. In the test environment, intentionally remove the `order.paid` binding.
2. Publish with `mandatory`/returns enabled.
3. Verify publisher returns or monitoring flags the routing failure even though the connection and broker remain healthy.
4. Restore the binding and retry.

**Expected:** clearly separate connection recovery from topology correctness.

### Scenario F — Consumer Crash After DB Commit, Before ACK

1. Consumer receives `E43` and writes the inbox marker plus side effects in one transaction.
2. Simulate a crash after commit but before the ACK reaches the broker.
3. Let the container or another instance recover and redeliver `E43`.
4. Verify the unique constraint blocks a second side effect.

**Expected:** duplicate delivery can happen without duplicate business effects.

### Scenario G — Broker Unavailable Across Multiple Recovery Cycles

1. Stop the broker long enough for the listener to retry multiple times.
2. Track attempt counts, backoff intervals, and log volume.
3. Start the broker back up.
4. Verify listeners recover without restarting the application.

**Expected:** steady retry behavior with clear warnings, without busy loops or uncontrolled reconnect storms.

### Scenario H — Incompatible Queue Arguments

1. Create a queue with one set of arguments.
2. Change the queue bean with the same name to incompatible arguments.
3. Trigger application reconnect/redeclare.
4. Observe channel/precondition failure errors and verify the consumer cannot become ready.
5. Restore valid topology via a proper migration plan.

**Expected:** never equate "AMQP connection open" with "valid topology."

### Scenario I — Backlog After Outage

1. Stop consumers while keeping producers publishing into a durable queue.
2. Measure backlog growth over time.
3. Recover consumers; measure time to first delivery and time to drain the backlog.
4. Compare against the event's latency SLO.

**Expected:** evaluate recovery at both protocol and business layers.

## 14. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "The socket is open, so RabbitMQ must still be connected fine." | A half-open TCP link may go undetected; heartbeats provide an liveness signal |
| "Heartbeat 30s guarantees reconnecting finishes in 30s." | Heartbeats mainly detect link loss; backoff, handshake, topology, consumers, and DB still take time |
| "The lowest heartbeat is always best." | Too short a timeout causes false positives and reconnect storms |
| "On network loss, RabbitTemplate automatically resends all unconfirmed publishes." | Publish outcomes can be unknown; apps need outbox/confirms/retries |
| "A publisher confirm ACK means the consumer processed the event." | Publish confirms and consumer ACKs are two independent boundaries |
| "Reconnected means every queue and binding is valid." | Topology can be wrong, deleted, or failing redeclaration |
| "Spring AMQP AUTO ACK is like autoAck=true in the RabbitMQ client." | Listener container AUTO mode ACKs after the listener finishes successfully |
| "Once E42 is processed, E42 can never arrive again." | A DB commit before ACK can lead to redelivery on connection loss |
| "Business message retries help reopen the connection faster." | Handler retries and connection retries are completely separate mechanisms |
| "Restarting the pod is best whenever the broker flickers." | Restarts disrupt self-recovery cycles and increase infrastructure load |
| "An empty queue means no messages were lost." | Publishes may never have routed or consumers may have ACKed prematurely |
| "Connection recovered equals SLO recovered." | Measure first committed event and backlog drain time |

## 15. Implementation Checklist

- [ ] Know which RabbitMQ and Spring Boot versions are running and which recovery layers own connections, listeners, and topology.
- [ ] Choose `requested-heartbeat` based on GC/network behavior and verify the **negotiated value**, not just YAML settings.
- [ ] Configure `connection-timeout`, listener recovery interval/backoff, and sufficient logging to trace attempts.
- [ ] Do not enable two overlapping auto-recovery mechanisms without understanding their interaction.
- [ ] Verify exchanges, queues, bindings, vhost, credentials, TLS, and queue arguments after restarts.
- [ ] Configure queue/message durability appropriately; enable publisher confirms, returns, and `mandatory` when needed.
- [ ] Use a transactional outbox (or equivalent) for events emitted after DB commits so none are lost in the pre-publish window.
- [ ] On publish timeouts/connection resets, keep `eventId` and handle **unknown outcomes** safely.
- [ ] Consumer ACKs occur after business transactions; use an inbox/dedup unique constraint to survive redelivery.
- [ ] Bound business retries; monitor DLX/DLQ without creating loops.
- [ ] Measure `T_detect`, `T_connect`, `T_first_delivery`, `T_first_commit`, and `T_drain_backlog` separately.
- [ ] Align readiness/liveness with application lifecycle; brief broker outages should not trigger restart loops.
- [ ] Alert on reconnect storms, publisher returns, outbox backlog, redeliveries, and message age.
- [ ] Test broker restarts, network blackholes, missed confirms, lost ACKs, and topology errors.

## 16. Summary

**Heartbeats** help RabbitMQ and clients detect AMQP connections that are no longer exchanging frames, especially when TCP goes silent. However, total recovery time spans multiple phases: **failure detection → retry wait → new connection → valid topology → consumer registration → message processing/commit → backlog catch-up**. Operational targets must therefore be grounded in **when business processing resumes**, not just a "connected" log entry.

In **SPRING_AMQP**, `CachingConnectionFactory` and listener containers recover connections and consumers, while `RabbitAdmin` supports topology management. Yet connection-level recovery **cannot resolve uncertain publish outcomes or lost ACKs**. Reliable asynchronous processing still requires combining **publisher confirms/returns, transactional outbox, consumer idempotency, post-commit ACKs, retry/DLQ, and end-to-end observability**.

Only when you can answer three questions—*how long to detect? how long until message processing resumes? and how are in-flight messages protected?*—does your system have a connection recovery strategy clear enough to test, measure, and operate.
