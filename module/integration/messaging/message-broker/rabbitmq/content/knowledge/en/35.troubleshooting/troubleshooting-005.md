# Messages Disappearing Due to Wrong Binding, Expiration, or Auto Acknowledgement

## 1. One Incident with Three Completely Different Possibilities

The `Order Service` sends `OrderCreated` events through RabbitMQ for `Inventory Service` and `Billing Service` to process. The publisher logs `sent successfully`, yet operators open the RabbitMQ Management UI and see no messages in the queue, and the consumer's database has no corresponding records. The development team immediately concludes: **"RabbitMQ lost the messages."**

Before drawing conclusions, three paths must be distinguished:

1. **The message was never routed to the target queue:** the exchange received the publish, but the routing key, binding, or vhost is wrong; it may be dropped as unroutable if there is no fallback path.
2. **The message entered the queue but expired:** queue message TTL, per-message expiration, or a policy caused the broker to remove the message; depending on dead-letter configuration, the message may go to a DLQ or disappear from the observed flow.
3. **The message was delivered and considered ACKed too early:** with RabbitMQ Java Client `autoAck=true` (AMQP `noAck`), the broker does not wait for the consumer to finish processing; if the process dies after delivery, business processing may be incomplete while the message is no longer in the queue.

Beyond these three core causes, an empty queue can result from another consumer already taking the message, `AcknowledgeMode.AUTO` ACKing after a successful handler, queue purge/delete, max-length/overflow policy, DLX, retry, multi-layer TTL differences, or simply the application looking at the **wrong vhost/cluster/queue**.

This lesson belongs to the **Troubleshooting** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module: building asynchronous messaging systems with exchanges, queues, bindings, and routing via Java/Spring AMQP, along with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

**Learning Objectives:**

- Pinpoint where a message is lost along the **publish → route → enqueue → expire/dead-letter → deliver → ACK → business commit** boundary.
- Understand how a publisher confirm ACK **differs** from route success, consumer ACK, and DB commit.
- Inspect exchanges, bindings, routing keys, and vhosts using safe read-only observation commands.
- Explain queue-level TTL, per-message TTL, dead-lettering, message expiration, and queue length limits.
- Clearly distinguish AMQP `autoAck=true`, Spring `AcknowledgeMode.NONE`, Spring `AcknowledgeMode.AUTO`, and `MANUAL`.
- Build examples reproducing the failures and fixes using Java Client/Spring AMQP with publisher confirms, mandatory returns, idempotency, and DLQs.
- Design a test matrix and troubleshooting runbook **without purging or resetting production queues**.

## 2. Lifecycle Map of a Message: "Not Visible in Ready" Does Not Mean Lost

```mermaid
flowchart TD
    A["Publisher basic.publish"] --> B["Exchange receives and routes"]
    B --> C{"Matching binding for queue?"}
    C -->|No| D["Unroutable: return if mandatory, or drop/alternate exchange"]
    C -->|Yes| E["Queue receives message"]
    E --> F{"Message expired / queue limit reached?"}
    F -->|Yes| G["Expire/overflow: DLX if configured, or removed"]
    F -->|Not yet| H["Broker delivers to consumer"]
    H --> I{"ACK mode?"}
    I -->|"AMQP autoAck / noAck"| J["Broker treats delivery as ACKed"]
    I -->|"Manual/container-controlled"| K["Wait for consumer ACK/NACK/reject"]
    K --> L["ACK after processing => removed from queue"]
    K --> M["NACK/reject: requeue or dead-letter/drop"]
    J --> N["Process may crash before business commit"]
```

### 2.1. Common Observed States

| Observation | What Might It Mean? | What Does It Not Prove? |
| --- | --- | --- |
| `messages_ready=0` | No messages currently **waiting to be delivered** at the time of reading. | Does not prove the message never arrived or business processing succeeded. |
| `messages_unacknowledged > 0` | Deliveries have been sent to consumers and the broker is awaiting ACKs. | Does not mean the message has committed to the DB. |
| `messages_ready` drops suddenly | A consumer fetched it, TTL/overflow removed it, purge, move/retry, or topology changed. | Cause is unknown without logs, counters, DLQ, and audit trails. |
| Publisher receives **confirm ACK** | Broker processed the publish under the confirm conditions of the exchange/queue type. | Does not prove the target queue received it without checking returned/unroutable. |
| Publisher receives **basic.return** | A mandatory message was not routed to any final queue per applicable routing semantics. | Does not mean the broker sent a confirm NACK; a confirm ACK often accompanies it. |
| Consumer `@RabbitListener` logs "received" | Handler has started processing the delivery. | Does not prove DB commit or that an ACK reached the broker. |
| DLQ grows | Messages were dead-lettered for a reason such as rejected, expired, or maxlen. | Does not identify the reason without reading headers/queue policies. |
| DB has no record | Business side effect is not present yet, or is pending/rolled back. | Does not directly prove RabbitMQ dropped the message. |

### 2.2. Distinguishing Five Types of IDs for Investigation

- `messageId` or `eventId`: immutable logical identifier of the **same event**, preserved across retries.
- `correlationId`: links a request/workflow or RPC; multiple events in the same workflow can have different message IDs.
- `attemptId`/`CorrelationData.id`: identifies **each publisher send attempt**, distinguishing confirm ACK/NACK/timeout.
- `traceId`: links spans when trace context is propagated and sampled appropriately; does not replace a business deduplication key.
- `deliveryTag`: meaningful only on **a single AMQP channel**, not a global identifier to track a message.

**RabbitMQ does not automatically generate a unique `messageId` for all messages and does not automatically deduplicate by `messageId`.** The publisher must set IDs intentionally, and the consumer must enforce idempotency via a durable store if required by business logic.

## 3. Initial Incident Step: Define Scope Before Modifying Any Resource

Before investigating, lock down five pieces of information:

```text
Environment / cluster:  staging-rmq-a
Virtual host:           orders
Exchange:               orders.events.x
Routing key:            orders.created
Expected queue:         orders.created.q
Event/message ID:       evt-order-2026-0001
Correlation/workflow ID:order-flow-2026-123
Publish time (UTC):     2026-11-28T08:00:00Z (illustrative)
```

Do **not** use message IDs containing PII or secrets; the example above uses synthetic data.

With read-only permissions, take a snapshot:

```bash
# Illustrative commands for an existing vhost 'orders'.
# Always verify help/field names against your actual RabbitMQ version.
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmqctl cluster_status

rabbitmqctl list_queues -p orders \
  name type durable messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_policies -p orders
```

**Do not run `purge_queue`, `delete_queue`, `reset`, `force_reset`, or modify bindings immediately upon seeing `messages_ready=0`.** Deleting queues/messages or altering topology can destroy evidence and cause real data loss.

### 3.1. Start from the Publisher and Consumer Processes Themselves

For Spring Boot/Java, you need to know:

- Actual `spring.rabbitmq.addresses` or `host/port`, load balancer, and TLS settings.
- `virtual-host`, account, and `write`/`read`/`configure` permissions.
- The actual exchange and routing key **at publish time**, not just the values in current source code.
- Queue name of `@RabbitListener` (or `basicConsume`), and how many instances/consumers the container runs.
- `messageId`, `correlationId`, confirm/return outcomes, timestamps, and retry attempts.
- TTL/policies/queue arguments, DLX, and dead-letter queue.

An application log stating `convertAndSend returned` is not enough to prove the broker accepted the message. You must distinguish **send called**, **broker confirmed**, **routed**, **delivered**, and **business committed**.

## 4. First Cause: Wrong Exchange, Routing Key, Binding, or Vhost

### 4.1. An Exchange Receiving a Message Does Not Mean a Queue Received It

An AMQP publisher sends to an **exchange**, not directly to an arbitrary queue (except when using the default exchange with the queue name as the routing key). The exchange routes according to the **exchange type** and current bindings:

| Exchange Type | Routing Rule | Common Mistake |
| --- | --- | --- |
| `direct` | Routing key equals binding key. | Publishing `orders.created.v1` when the binding is `orders.created`. |
| `topic` | Uses patterns `*` (one word) and `#` (zero or more words), dot-separated. | Confusing `orders.*` with `orders.#`, or writing the wrong level pattern. |
| `fanout` | Sends a copy to every bound queue, ignoring the routing key. | Queue not bound or bound to a different exchange. |
| `headers` | Matches by header rules; does not rely on routing key. | Missing header or value/type mismatch. |
| Default exchange `""` | Direct exchange with implicit bindings to queues by queue name. | Using the default exchange while passing an event type instead of a queue name as routing key. |

Example with a direct exchange:

```mermaid
flowchart LR
    P["Publisher: orders.created.v2"] --> E["direct exchange: orders.events.x"]
    E --> B{"Binding key = orders.created.v1"}
    B -->|"No match"| U["Does not reach orders.created.q"]
    E -. "If binding orders.created.v2 existed" .-> Q["orders.created.q"]
```

An **unroutable** message can be dropped by the broker if the publisher does not use `mandatory` and there is no matching alternate exchange route. This is why a queue can be empty while the publisher still believes the send succeeded.

### 4.2. Publisher Confirm ACK Does Not Equal Routed

With AMQP 0-9-1:

1. The publisher enables confirm mode and sends a message.
2. The broker processes the publish to the exchange.
3. If the message is not routed and `mandatory=false`, the broker can drop the message while still sending a **confirm ACK**.
4. If `mandatory=true` and the message is not routed after relevant routing/alternate-exchange semantics, the broker emits **`basic.return`**; the publisher can still receive a **confirm ACK** for that publish attempt.

Therefore, labeling `publish_success=true` solely upon seeing a confirm ACK without handling returns is an **incorrect measurement of delivery to the required queue**.

| Outcome | Correct Meaning | Do Not Conclude |
| --- | --- | --- |
| Send call returns | Client executed the send operation without synchronous error. | Broker persisted or routed the message. |
| Confirm ACK + no return observed | Broker confirmed publish; no return observed under mandatory/returns settings. | Business committed, or reached the intended queue if topology violates the contract. |
| Confirm ACK + returned | Broker handled the publish, but mandatory publish did not route to a matching queue. | Consumer received it. |
| Confirm NACK | Broker did not confirm publish success. | Safe to retry infinitely without risk of duplicates. |
| Timeout/connection closed before confirm | **Unknown outcome:** broker may have received/written it, but confirm did not reach client. | Definitely not published. |

### 4.3. Inspect Bindings in the Right Vhost

```bash
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_queues -p orders name type messages_ready consumers
```

Compare all three sets:

```text
Producer (actual):  exchange=orders.events.x, routingKey=orders.created
Broker:             source=orders.events.x, destination=orders.created.q
                    binding_key=orders.created
Consumer:           queue=orders.created.q, vhost=orders
```

If producer and consumer use different `vhost`s (e.g., `/` and `orders`), **two queues with the same name are still two independent resources**. Check DNS/cluster/virtual host and effective configuration rather than relying solely on resource names in a Management UI screenshot.

### 4.4. Alternate Exchange and Default Exchange

When an **alternate exchange** is configured, messages unroutable on the primary exchange can be forwarded to the alternate exchange and into a fallback queue. When investigating `mandatory` returns, evaluate the entire routing chain rather than assuming every message that misses the first binding is immediately returned.

If using the default exchange `""`, the routing key is normally the **queue name**:

```java
// Correct for default exchange if queue 'orders.created.q' exists
// and the producer has appropriate publish permissions.
rabbitTemplate.convertAndSend("", "orders.created.q", body);
```

Do **not** confuse this style with a custom direct exchange `orders.events.x`, where the routing key is matched against binding keys configured by the application/topology owner.

## 5. Preventing Silent Unroutables: Mandatory Returns, Confirms, and Topology Ownership

### 5.1. Spring Boot Configuration

Example for Java 17+, Spring Boot 3.x, and Spring AMQP 3.x:

```yaml
spring:
  application:
    name: order-publisher
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

`publisher-confirm-type: correlated` lets you track each publish attempt with `CorrelationData`. `publisher-returns: true` and `mandatory: true` enable receiving returned messages when unroutable; check the callback/future API for your exact version. Vhost, exchange, bindings, and permissions must actually exist on the broker.

### 5.2. Lab Topology: Exact Direct Exchange and Binding

```java
package example.troubleshooting;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class LabTopology {
    public static final String EXCHANGE = "diag.orders.events.x";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "diag.orders.created.q";
    public static final String DLX = "diag.orders.dlx";
    public static final String DLQ = "diag.orders.failed.q";

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    DirectExchange ordersDlx() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ordersFailedQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ordersFailedBinding(
            DirectExchange ordersDlx, Queue ordersFailedQueue) {
        return BindingBuilder.bind(ordersFailedQueue)
                .to(ordersDlx).with("failed");
    }

    @Bean
    Binding ordersBinding(DirectExchange ordersExchange, Queue ordersQueue) {
        return BindingBuilder.bind(ordersQueue)
                .to(ordersExchange).with(ROUTING_KEY);
    }
}
```

The code above declares the topology only under the `local` profile, including a DLX/terminal DLQ to observe rejected messages (`requeue=false`). `RabbitAdmin` can auto-declare resources when auto-declaration is enabled and the account has `configure` permission. In production, clear **topology ownership/IaC** is needed; runtime publishers should not be granted admin permissions just to self-fix binding errors. Resources with the same name but different arguments can cause `PRECONDITION_FAILED` and must not be "deleted and recreated" because that loses messages.

### 5.3. CorrelationData and Returned/Confirm Outcomes per Publish Attempt

Example `src/main/java/example/troubleshooting/ObservedPublisher.java`:

```java
package example.troubleshooting;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObservedPublisher {
    private static final Logger log = LoggerFactory.getLogger(ObservedPublisher.class);

    private final RabbitTemplate template;

    public ObservedPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public record SendOutcome(
            String eventId, String attemptId, String status) {}

    public CompletableFuture<SendOutcome> send(
            String eventId, String workflowId, String routingKey) {
        String attemptId = UUID.randomUUID().toString();
        CorrelationData cd = new CorrelationData(attemptId);
        CompletableFuture<SendOutcome> result = new CompletableFuture<>();
        long startedNanos = System.nanoTime();

        cd.getFuture().whenComplete((confirm, error) -> {
            String status;
            if (error != null || confirm == null) {
                status = "UNKNOWN";
            } else if (!confirm.isAck()) {
                status = "NACK";
            } else if (cd.getReturned() != null) {
                status = "RETURNED";
            } else {
                status = "ACK_NO_RETURN";
            }
            result.complete(new SendOutcome(eventId, attemptId, status));
            log.info("publish result eventId={} attemptId={} status={} durationMs={}",
                    eventId, attemptId, status,
                    TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNanos));
        });

        try {
            template.convertAndSend(
                    LabTopology.EXCHANGE,
                    routingKey,
                    "{\"eventType\":\"OrderCreated\",\"schemaVersion\":1}",
                    message -> {
                        var props = message.getMessageProperties();
                        props.setMessageId(eventId);
                        props.setCorrelationId(workflowId);
                        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        props.setContentType("application/json");
                        return message;
                    },
                    cd);
            log.info("send API returned eventId={} attemptId={} routingKey={}",
                    eventId, attemptId, routingKey);
        } catch (AmqpException error) {
            // Do not assume the broker definitely did not see the message.
            result.complete(new SendOutcome(eventId, attemptId, "UNKNOWN"));
            log.warn("send API failed eventId={} attemptId={} errorType={}",
                    eventId, attemptId, error.getClass().getSimpleName());
        }
        return result;
    }
}
```

**How to read this example:**

- `eventId` stays unchanged if you must resend the **same logical event**; `attemptId` is new for every send attempt.
- `ACK_NO_RETURN` only indicates confirm ACK and no returned message observed under the corresponding mandatory/returns configuration; it does not confirm business processing.
- `RETURNED` is an outcome requiring routing investigation, even when confirmed ACK. It must not be counted toward `delivered_success_total`.
- Returning from `convertAndSend` does **not** prove the broker routed the message; you must check the callback/future.
- The callback may run on another thread; do not place heavy DB/HTTP I/O inside the callback. In this example, logging and completing the future are lightweight operations.
- The `CompletableFuture` here lacks its own **timeout**, pending limit, durable outbox, or reconnect strategy. In production, handle deadlines and unknown outcomes; a timeout is not proof that the broker did not receive the message.
- `CorrelationData.getReturned()` is only meaningful when publisher returns/mandatory are properly configured and the Spring AMQP version correlates results as expected; verify on your actual version.

### 5.4. Two Calls to Reproduce Correct and Incorrect Bindings

```java
String eventId1 = UUID.randomUUID().toString();
String eventId2 = UUID.randomUUID().toString();

// Correct binding (direct exchange).
publisher.send(eventId1, "flow-lab-1", "orders.created");

// Wrong key => does not match binding "orders.created".
publisher.send(eventId2, "flow-lab-2", "orders.created.v2");
```

This is a snippet requiring `publisher` and imports in the calling class. With `mandatory=true`, the second send **should produce a returned message** if no alternate exchange or other binding routes it. Do not test a wrong routing key on a production exchange that has an alternate exchange or a `#` binding covering all keys, because the behavior will differ from the lab.

### 5.5. Why Confirmation Is Insufficient When the Topology Definition Is Wrong

Even a publish with confirm ACK + no return can arrive in **a different queue than the expected business queue** if the exchange is bound incorrectly. The broker does not know which queue is "correct per business requirements"; it simply evaluates the current definition.

Therefore:

1. Maintain an IaC/version-controlled **topology contract** with ownership and review for binding changes.
2. In integration tests, declare the exchange/queue/binding per contract and publish a test event ID.
3. Have the consumer verify the event ID arrives in the intended queue and business state commits.
4. Enable publisher confirms and mandatory returns; use DLQs/alternate exchanges as required.
5. Monitor `messages_ready`/`unacknowledged`/consumers on the queue in the right **vhost**.

Do **not** "fix" bindings by adding `#` to a production topic exchange if doing so fans out sensitive data to queues not authorized to process it.

## 6. Second Cause: TTL Causing Messages to Expire Before Consumer Delivery

RabbitMQ has multiple types of "expiration" that must be distinguished:

| Mechanism | Applies To | Core Behavior | Common Confusion |
| --- | --- | --- | --- |
| **Per-message TTL / expiration** | Individual message when enqueued. | The message is not kept in the queue longer than the specified validity period; may expire/dead-letter. | Thinking this property is a timeout for `@RabbitListener`. |
| **Queue-level message TTL** (`x-message-ttl` / policy `message-ttl`) | Messages in the queue governed by the argument/policy. | Caps maximum age of messages waiting in the queue. | Failing to check policies applied implicitly to the queue. |
| **Queue expiration** (`x-expires` / policy `expires`) | **The queue itself** after a period of disuse per RabbitMQ semantics. | The queue may be automatically deleted along with its messages. | Confusing `expires` with message TTL. |
| **Max-length / max-length-bytes** | Queue capacity. | Queue overflow can drop messages or reject publishes depending on strategy. | Blaming "TTL" when the queue actually hit a capacity limit. |
| **Consumer application deadline** | Application request/processing logic. | The app stops waiting or handles timeout in code. | Assuming a Java deadline automatically acts as broker message TTL. |

RabbitMQ message TTL is typically expressed in **milliseconds** in queue arguments/policies; per-message `expiration` is represented as a **string containing milliseconds** in AMQP basic properties. Verify version/client semantics and actual values—do not send a `Duration` object or `"5s"` string into AMQP expiration assuming the broker interprets it like Spring properties.

### 6.1. Where Does TTL Start?

When a message is routed into a queue:

1. The producer publishes the message.
2. The exchange routes it to one or more queues.
3. Each queued copy is governed by the **receiving queue's** TTL/retention policy and per-message expiration if set.
4. If the message ages past its limit without being delivered, the broker can drop or dead-letter it according to configuration.

This is separate from a **consumer transaction deadline**. Once a message is delivered and sits in `unacknowledged`, changing queue TTL is not a reliable way to cancel an in-flight handler. The broker does not automatically roll back a consumer's DB transaction when TTL passes.

### 6.2. Example: Backlog Making Messages "Disappear"

```text
T0:             Producer publishes evt-101 to orders.created.q
Queue TTL:      3,000 ms
Consumer:       Down / no worker for 6 seconds
T0 + 3 s:       evt-101 becomes expired
T0 + 6 s:       Consumer starts, queue no longer has evt-101 in ready
```

If the queue **lacks an appropriate DLX**, the expired message can be dropped. If a DLX/DLQ is properly configured, it can reside in the dead-letter queue instead of the main queue. If DLX/routing is misconfigured, the message may also fail to appear in the expected DLQ.

### 6.3. Queue TTL and Per-Message TTL Coexisting

If a queue caps message TTL at `10,000 ms` while a specific message sets expiration to `3,000 ms`, the effective lifetime is usually the **stricter limit**, around 3 seconds here. Conversely, if per-message expiration is 60 seconds but the queue caps TTL at 10 seconds, queue-level TTL can still expire the message after around 10 seconds.

**Do not use TTL as a substitute for idempotency or business deadlines:** a message expiring on the broker does not undo a side effect already started by an earlier consumer.

### 6.4. Broker Removal of Expired Messages May Not Be Instantaneous

When a message becomes **eligible for expiry** and when it is physically removed from the queue/metrics do not always match to the millisecond. Depending on queue type and backlog state, checks and removals happen at specific points—for example, when messages reach the head of the queue or upon relevant queue events.

Therefore:

- Do not write an integration test asserting: "after exactly `3,000 ms` the message is definitely gone from `messages_ready`."
- Use polling with a deadline and verify the message moved to the DLQ or was removed per queue type/version semantics.
- With multiple messages having different TTLs, do not assume removal order strictly follows expiration timestamps in all cases.
- When changing a TTL policy on a queue with existing backlog, evaluate its effect on **already enqueued messages** for your RabbitMQ version and policy behavior rather than assuming only new messages are affected.

## 7. Configuring TTL and DLX in a Lab Environment

To observe expired messages without losing track of them, configure a **dead-letter exchange (DLX)** and a diagnostic queue. Spring AMQP example:

```java
package example.troubleshooting;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class TtlLabTopology {
    public static final String MAIN_X = "diag.ttl.x";
    public static final String MAIN_Q = "diag.ttl.q";
    public static final String DLX = "diag.ttl.dlx";
    public static final String DLQ = "diag.ttl.failed.q";

    @Bean
    DirectExchange ttlExchange() {
        return new DirectExchange(MAIN_X, true, false);
    }

    @Bean
    DirectExchange ttlDeadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue ttlMainQueue() {
        return QueueBuilder.durable(MAIN_Q)
                .ttl(3_000)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("expired")
                .build();
    }

    @Bean
    Queue ttlDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ttlMainBinding(
            Queue ttlMainQueue, DirectExchange ttlExchange) {
        return BindingBuilder.bind(ttlMainQueue)
                .to(ttlExchange).with("orders.created");
    }

    @Bean
    Binding ttlDeadLetterBinding(
            Queue ttlDeadLetterQueue,
            DirectExchange ttlDeadLetterExchange) {
        return BindingBuilder.bind(ttlDeadLetterQueue)
                .to(ttlDeadLetterExchange).with("expired");
    }
}
```

In this example:

- The main queue is durable with a 3,000 ms queue-level message TTL.
- When a message expires, the broker attempts to dead-letter it to `diag.ttl.dlx` with routing key `expired`.
- The binding from DLX to DLQ must exist and publisher/queue configuration must be valid; **merely declaring a DLX does not guarantee every expired message is safely stored in the DLQ** across all failure modes.
- The example sets queue arguments in code for easy lab visibility. In production, RabbitMQ typically recommends **policies** for TTL/DLX so operations can adjust them without redeclaring queues with changed `x-arguments`. Policy changes require change approval and controlled rollout.
- Do not put a 3-second TTL on a real business queue just to reproduce an incident.

### 7.1. Sending a Message with Per-Message Expiration

```java
import org.springframework.amqp.core.MessageDeliveryMode;

rabbitTemplate.convertAndSend(
        TtlLabTopology.MAIN_X,
        "orders.created",
        "{\"eventType\":\"OrderCreated\",\"schemaVersion\":1}",
        message -> {
            var props = message.getMessageProperties();
            props.setMessageId("evt-ttl-test-101");
            props.setExpiration("1000"); // 1,000 ms, shorter than queue TTL 3,000 ms
            props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            props.setContentType("application/json");
            return message;
        });
```

This snippet integrates with an existing `RabbitTemplate`; it does not wait for a publisher confirm. For testing, measure confirms/returns separately and **do not start the main queue consumer** before the message expires. If an active consumer grabs it immediately, the message may be delivered before expiry; that does **not** disprove TTL.

### 7.2. Checking Effective Policies and Arguments

```bash
# Read-only commands.
rabbitmqctl list_queues -p orders name arguments policy \
  messages_ready messages_unacknowledged
rabbitmqctl list_policies -p orders
```

The `policy` and `arguments` fields depend on `list_queues` support in your version; check `rabbitmqctl help list_queues`. A previously declared queue might already have a TTL policy applied in Management even though current Java source code no longer mentions TTL.

Example TTL/DLX policy strictly for a **lab** queue (the command below **mutates broker state**):

```bash
# LAB ONLY: do not run in production.
# Check rabbitmqctl help set_policy syntax for your version.
rabbitmqctl set_policy -p orders lab-ttl '^diag[.]ttl[.]q$' \
  '{"message-ttl":3000,"dead-letter-exchange":"diag.ttl.dlx","dead-letter-routing-key":"expired"}' \
  --apply-to queues
```

When both `x-arguments` and a policy are present, precedence/application rules must be checked against your RabbitMQ version docs (typically client-set optional arguments can take precedence over regular user policies, whereas operator policies enforce separate caps). Never hardcode one TTL in code and set a different value in a policy assuming the policy always wins.

## 8. Reading Traces of Expired Messages and Dead-Letter Reasons

### 8.1. Why Is the Message Gone from the Main Queue While the DLQ Has Data?

Dead-lettering is the mechanism where the broker republishes a message to a dead-letter exchange when qualifying conditions occur, such as:

- Consumer `basic.reject` or `basic.nack` with `requeue=false`.
- Message expiration due to TTL.
- Queue exceeding length/byte limits under the corresponding overflow strategy.
- Specific quorum queue limits/policies depending on RabbitMQ version.

A dead-letter exchange is still an **exchange**: it needs proper bindings and routing to the DLQ. If the DLX name is wrong, no binding matches, permissions fail in the relevant context, or the destination is unavailable, there is **no guarantee the message will always land in the DLQ**.

### 8.2. `x-death` Identifies Origin, but Must Be Read Correctly

RabbitMQ typically writes `x-death` metadata into headers when dead-lettering a message. That metadata can contain:

| Field | Common Meaning | Notes |
| --- | --- | --- |
| `reason` | Dead-letter reason, e.g., `expired`, `rejected`, `maxlen`. | Do not assume every DLQ message came from an exception handler. |
| `queue` | Queue where the dead-lettering event occurred. | Multiple queues may appear across a retry/DLQ chain. |
| `exchange` | Exchange prior to dead-lettering. | Cross-check against the routing chain/vhost. |
| `routing-keys` | Routing keys attached to the message prior to dead-lettering. | Can be overwritten by a dead-letter routing key. |
| `count` | Death count aggregated by certain header attributes. | **Not** equal to Spring Retry invocation count. |
| `time` / `first-time` / `last-time` | Timestamps on supported versions/protocols. | Do not assume identical formatting across all RabbitMQ versions. |

**Illustrative** example, not a guaranteed verbatim RabbitMQ JSON format:

```json
{
  "messageId": "evt-ttl-test-101",
  "queue": "diag.ttl.failed.q",
  "headers": {
    "x-first-death-queue": "diag.ttl.q",
    "x-first-death-reason": "expired",
    "x-death": [
      {
        "queue": "diag.ttl.q",
        "reason": "expired",
        "count": 1
      }
    ]
  }
}
```

In Java AMQP, headers are AMQP values with native types; do not look at a JSON example and assume `MessageProperties.getHeaders().get("x-death")` is already a JSON string. Use a controlled serializer/logging converter and emit only non-sensitive metadata. RabbitMQ may include `x-first-death-*`, `x-last-death-*`, or change representations by version/protocol.

### 8.3. Do Not "Peek" Production Queues by Consuming Live Data

RabbitMQ Management UI/API provides a message retrieval feature, but **fetching a message is a broker delivery operation**, not a completely side-effect-free database read. Depending on `ackmode` and protocol, it can ACK, requeue, alter state, or break ordering.

In production:

- Prefer reading **metadata**, metrics, queue policies, redacted header logs, and controlled DLQ observations.
- If you truly must inspect a payload from a DLQ, use an approved quarantine tool, appropriately scoped read-only accounts (remembering AMQP "read" can still consume), non-destructive/requeue modes as appropriate, and a clear restore/ordering plan.
- Do not casually click "Get messages" and choose **ack** when your goal is only observation.
- Do not blindly republish poison messages from a DLQ back into the main queue indefinitely; identify the root cause, fix the schema/handler, and run a bounded/idempotent replay.

### 8.4. TTL, Dead-Lettering, and Durability Are Not Always Absolute

Normally the broker handles DLX forwarding on dead-letter, but **the delivery guarantee from source queue to DLQ** depends on queue type, version, dead-letter strategy, and destination state. In particular, in some modes internal republishing may not guarantee at-least-once delivery if the destination queue is unavailable; quorum queues support an at-least-once dead-lettering mode under corresponding configuration conditions.

For messages that must never be lost:

1. Choose a queue type and dead-letter strategy with suitable guarantees.
2. Verify DLX, queue, bindings, and permissions before deployment.
3. Monitor dead-letter failures, DLQ capacity, and queue overflow.
4. Use outbox/replay and reconciliation if your RPO cannot tolerate silent loss.
5. Exercise "DLX target unavailable" scenarios in the **lab**, rather than extrapolating from passing happy-path tests.

## 9. Third Cause: Consumer Auto Acknowledgement Too Early

In RabbitMQ, there are **two distinct contexts using the word "auto"** that are frequently confused:

| Mechanism | API Name | Does the Broker Wait for Processing Before ACKing? | When Handler Crashes After Delivery |
| --- | --- | --- | --- |
| **AMQP automatic acknowledgement** | Java Client `basicConsume(queue, true, ...)`; `autoAck=true`/`noAck=true`. | **No.** The delivery is treated as confirmed the moment the broker sends it. | The message is normally **not** requeued merely because the handler crashed. |
| **Spring AMQP NONE** | `AcknowledgeMode.NONE`; `acknowledge-mode: none`. | **No.** Corresponds to RabbitMQ automatic/noAck. | Risk of losing messages if consumer processing has not finished. |
| **Spring AMQP AUTO** | `AcknowledgeMode.AUTO`; `acknowledge-mode: auto`. | **Container-managed ACK after the listener succeeds**; not broker noAck. | On exception, the container can reject/nack/requeue per config/recoverer; not treated as done. |
| **Spring AMQP MANUAL** | `AcknowledgeMode.MANUAL`; `acknowledge-mode: manual`. | The application explicitly calls `basicAck/basicNack/basicReject`. | If unACKed and connection/channel closes, the delivery can be redelivered. |

**This is the most important takeaway in this lesson:** `@RabbitListener(acknowledge-mode=AUTO)` in Spring is **not** equivalent to Java Client `autoAck=true`. Their semantics differ, so concluding "messages were lost due to auto ACK" must be backed by the **actual effective configuration**.

### 9.1. Lifecycle Comparison Diagram

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant J as Java Client autoAck=true
    participant S as Spring AUTO container
    participant D as Business DB
    B->>J: Deliver evt-101 (noAck)
    Note over B,J: Broker treats delivery as ACKed
    J->>D: DB write (may fail/crash)
    Note over J: Broker does not wait for business outcome
    B->>S: Deliver evt-102 (awaits ACK)
    S->>D: Invoke handler/service
    D-->>S: Transaction commit
    S-->>B: Container handles ACK upon listener success
```

The Spring diagram illustrates normal successful processing. When combined with external transactions, retry interceptors, or async listeners, exact ACK timing depends on configuration and API contracts; do not assume container ACK forms an atomic transaction with the database without corresponding transaction/idempotency design.

### 9.2. Java Client `autoAck=true`: A Pattern Prone to Silent Loss

Illustrative snippet:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

Channel channel = connection.createChannel();
DeliverCallback callback = (consumerTag, delivery) -> {
    String payload = new String(delivery.getBody(), StandardCharsets.UTF_8);
    // Even before the DB transaction below commits, the broker already considers the delivery ACKed.
    businessService.saveOrder(payload);
};
channel.basicConsume("diag.orders.created.q", true, callback, consumerTag -> {});
```

This snippet requires `connection` and `businessService` from an application. The second parameter `true` enables **autoAck** in the RabbitMQ Java Client. If `saveOrder(...)` throws an exception or the process crashes after receiving the delivery, the broker **will not redeliver the message based on that failure** because there is no outstanding manual ACK.

This model can fit **loss-tolerant** data (best-effort telemetry, reconstructible notifications), but is dangerous for payments, order placement, inventory deduction, or loss-intolerant events.

### 9.3. Raw Java Client with Manual ACK

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import java.nio.charset.StandardCharsets;

Channel channel = connection.createChannel();
channel.basicQos(10);

DeliverCallback callback = (consumerTag, delivery) -> {
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    String payload = new String(delivery.getBody(), StandardCharsets.UTF_8);

    try {
        businessService.commitIdempotently(payload);
        channel.basicAck(deliveryTag, false);
    } catch (InvalidBusinessEventException terminalError) {
        // If the queue has a DLX, the broker can dead-letter; otherwise the message is dropped.
        channel.basicReject(deliveryTag, false);
    } catch (Exception transientOrUnknownError) {
        // Demo avoids immediate requeue to prevent a hot loop.
        // Production: bounded retry, DLQ, and error classification must be designed.
        channel.basicNack(deliveryTag, false, false);
    }
};

channel.basicConsume("diag.orders.created.q", false, callback, consumerTag -> {});
```

This is illustrative logic; `businessService` and `InvalidBusinessEventException` must be provided by the project. Here `basicConsume(..., false, ...)` requires **explicit ACK**. `basicQos(10)` limits unacknowledged deliveries within the applicable QoS scope; you must size concurrency and prefetch for real consumers.

**Safety Points:**

- Call `basicAck(deliveryTag, false)` on the exact **channel that received the delivery** after durable business completion.
- Never use `deliveryTag` as a global event ID or ACK an already-ACKed tag.
- `basicNack(..., false, true)` immediate requeue can trigger a high-CPU loop on poison messages; the example passes `false` to route terminal failures to a DLQ if present.
- `basicReject(..., false)` requires a DLX if you want to retain messages for investigation; without a DLX they may be dropped.
- A RabbitMQ Java `Channel` is not thread-safe for arbitrary concurrent use; if dispatching deliveries to worker threads, manage ACK/channel lifecycle properly rather than sharing one channel uncoordinated across threads.
- `basicAck` is a client-to-broker frame with **no publisher-confirm-style response ACK**. If the connection drops right around the ACK, redelivery can still occur; idempotency is mandatory when duplicate side effects must be prevented.

### 9.4. Spring Boot: `acknowledge-mode` Expresses Semantics

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        default-requeue-rejected: false
```

Meaning:

- `acknowledge-mode: auto`: The Spring listener container manages ACKs upon method success; **this is not AMQP noAck**.
- `default-requeue-rejected: false`: Exceptions routed through the container/error-handler rejection path typically do not requeue infinitely and can dead-letter via DLX. It does not replace bounded retries/exception classification; failures in conversion, error handlers, or recoverers require separate testing.
- `prefetch: 20`: Each consumer can hold multiple unACKed messages; queue `messages_ready` can drop once messages are **delivered** even while `messages_unacknowledged` remains elevated.

Conversely, this configuration:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: none
```

typically maps to RabbitMQ **noAck/autoAck**; if the handler fails after delivery, the broker does not automatically requeue on handler failure. This is the Spring setting analogous to Java Client `basicConsume(..., true, ...)`.

### 9.5. Spring `@RabbitListener` and Business Commit

```java
package example.troubleshooting;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("auto-consumer")
public class OrderListener {
    private static final Logger log = LoggerFactory.getLogger(OrderListener.class);
    private final OrderProcessor processor;

    public OrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(queues = LabTopology.QUEUE)
    public void onOrderCreated(Message message) {
        String eventId = message.getMessageProperties().getMessageId();
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing eventId");
        }

        log.info("consume.received eventId={} redelivered={}",
                eventId, message.getMessageProperties().isRedelivered());

        // Must commit durable side effect / deduplicate before returning.
        processor.commitOnce(eventId, message.getBody());
        log.info("consume.business_committed eventId={}", eventId);
        // When the listener returns without error, the AUTO container handles ACK.
    }
}
```

`OrderProcessor` is an application-implemented service, such as a `@Transactional commitOnce(...)` method inserting a unique-keyed processed-event row and updating inventory in the same DB transaction. This snippet is **not yet a standalone compilable project** because the service/DB are omitted, but it illustrates the proper order: business commit before listener return.

If `commitOnce` throws an exception, Spring AUTO does not simply ACK and move on; the container applies retry/nack/requeue/recoverer behavior according to config. **Do not catch exceptions and merely log them** without rethrowing or making an explicit ACK/terminal failure decision:

```java
// ANTI-PATTERN when using Spring AcknowledgeMode.AUTO:
try {
    processor.commitOnce(eventId, payload);
} catch (Exception error) {
    log.error("DB failed but swallowed: {}", error.toString());
}
// Method returns "successfully" => container may ACK even though DB did not commit.
```

This is a form of **application-level premature ACK** even without RabbitMQ `autoAck=true`. Distinguish a `NONE` configuration mistake from code **swallowing exceptions** under `AUTO`.

## 10. Spring MANUAL: ACK After Business Commit and Handling Terminal Failures

`AcknowledgeMode.MANUAL` is suitable when the listener must explicitly decide ACK/NACK. Spring Boot 3.x example:

```java
package example.troubleshooting;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ManualListenerConfiguration {
    @Bean
    SimpleRabbitListenerContainerFactory manualRabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

And an illustrative listener:

```java
package example.troubleshooting;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("manual-consumer")
public class ManualOrderListener {
    private static final Logger log = LoggerFactory.getLogger(ManualOrderListener.class);
    private final OrderProcessor processor;

    public ManualOrderListener(OrderProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
            queues = LabTopology.QUEUE,
            containerFactory = "manualRabbitListenerContainerFactory")
    public void consume(Message message, Channel channel) throws IOException {
        var props = message.getMessageProperties();
        long tag = props.getDeliveryTag();
        String eventId = props.getMessageId();

        try {
            if (eventId == null || eventId.isBlank()) {
                throw new InvalidBusinessEventException("eventId required");
            }
            processor.commitOnce(eventId, message.getBody());
        } catch (InvalidBusinessEventException poison) {
            channel.basicReject(tag, false); // DLX if configured.
            log.warn("consume.rejected eventId={} errorType={}",
                    eventId, poison.getClass().getSimpleName());
            return;
        } catch (Exception error) {
            // Demo terminal reject. Production: bounded retry, backoff, and DLQ.
            channel.basicNack(tag, false, false);
            log.error("consume.nacked eventId={} errorType={}",
                    eventId, error.getClass().getSimpleName());
            return;
        }

        // Separate ACK from the business-processing try block:
        // if basicAck itself throws IOException, do not try to NACK on a channel
        // that may be closing; connection recovery/redelivery handles the uncertainty.
        channel.basicAck(tag, false);
        log.info("consume.ack_requested eventId={}", eventId);
    }
}
```

These snippets are integration examples requiring `OrderProcessor`, `InvalidBusinessEventException`, and other beans. **In particular, when `basicAck/basicReject/basicNack` throws an `IOException` or the connection drops, never assume the broker definitely recorded the settlement.** Redelivery after commit can happen; consumers must be idempotent.

### 10.1. Business Guarantee Ordering

```text
Valid message:
  Validate schema/event ID
  -> Transaction BEGIN
  -> INSERT processed_event(eventId) [unique]
  -> Apply business state change
  -> Transaction COMMIT
  -> Channel.basicAck(deliveryTag, false)

Crash before DB COMMIT:
  -> transaction rolls back
  -> broker can redeliver if unACKed

Crash after DB COMMIT but before broker processes ACK:
  -> broker can redeliver
  -> unique(eventId) blocks duplicate side effect
  -> ACK the new delivery with its new deliveryTag
```

There is **no default shared ACID transaction** spanning a RabbitMQ consumer ACK and a database commit. Therefore, `acknowledge-mode: manual` alone cannot guarantee exactly-once side effects; durable deduplication/transactions and retry handling are required.

### 10.2. Idempotency with a Unique Constraint

Illustrative relational DB schema:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Processing flow:

1. Start DB transaction.
2. Attempt `INSERT` for key `(consumer_name, event_id)`.
3. If the key **already exists (committed)**: do not repeat the side effect; return an "already processed" status so the new delivery can be ACKed.
4. If the insert succeeds: update database/ledger tables in the **same transaction**.
5. Commit the transaction, then ACK the broker.

If the database raises a duplicate key error inside a transaction marked rollback-only, handle DB/ORM semantics properly (for example, using an atomic insert-if-absent and checking the affected row count) instead of trying to commit a broken transaction. For external side effects outside the DB—such as calling a payment gateway—use an idempotency key on the external system, a saga, or an outbox; an internal DB unique constraint **does not protect** an HTTP side effect that already executed.

### 10.3. Terminal Failures Must Not Be Swallowed

If the payload schema is invalid, the consumer should record the error classification, routing/headers, and event ID, and move the message to a monitored DLQ/quarantine; an always-failing message must not be immediately requeued infinitely.

For transient errors like DB timeouts, use bounded retry/backoff and a terminal DLQ, or a delayed retry pipeline guarded against loops. Do **not** treat every `Exception` as "poison" and drop it immediately; establish a retry matrix by error type.

### 10.4. `messages_unacknowledged` Does Not Self-Clear via TTL

Once a delivery is sent to a consumer and awaits an ACK, queue `messages_ready` can hit 0 while `messages_unacknowledged` rises. Queue message TTL is **not a mechanism to cancel consumer work** or enforce a hard handler time limit.

When a consumer hangs with its connection open, messages can remain unacknowledged; RabbitMQ provides a consumer delivery acknowledgement timeout depending on version/configuration, but you should not rely on it in place of **client application timeouts, bounded concurrency, and unacked-age monitoring**. If the timeout closes the channel, unACKed deliveries may be requeued/redelivered.

## 11. Other Reasons Messages Are "Not Seen in the Main Queue"

### 11.1. A Competing Consumer Already Took It

A queue with multiple competing consumers sends **each delivery to one consumer at a time** per broker scheduling. If `Billing Service` accidentally subscribes to Inventory's `orders.created.q`, it can receive and ACK events meant for Inventory. When multiple applications each need **their own copy**, bind **separate queues** to the exchange instead of sharing one queue for broadcast.

```mermaid
flowchart LR
    P["Publisher OrderCreated"] --> E["fanout/topic exchange"]
    E --> IQ["inventory.orders.q"]
    E --> BQ["billing.orders.q"]
    IQ --> IC["Inventory consumers: competing on same queue"]
    BQ --> BC["Billing consumers: competing on same queue"]
```

If two services accidentally consume from the same queue, `messages_ready=0` may simply mean the other service ACKed the message. Check consumer registrations, connection/user/client properties, delivery logs, and side effects rather than jumping to TTL.

### 11.2. Queue Deleted, Auto-Deleted, or Expired

- An `auto-delete` queue has its lifecycle tied to consumers per RabbitMQ semantics; when the queue is deleted, its messages are lost too.
- An `exclusive` queue is usable only by its owning connection and typically short-lived; when that connection closes, the queue can be deleted.
- `x-expires`/`expires` is **queue expiration**, distinct from message TTL.
- Operator- or automation-triggered `purge` and `delete` are **data-mutating operations** requiring audit logs.
- `RabbitAdmin`/topology provisioning might declare queues with mismatched parameters; never delete a queue to "fix" `PRECONDITION_FAILED` if it holds data.

When a queue is missing, inspect **audit logs/definitions/IaC, app startup hooks, queue flags, and version**; do not assume messages expired.

### 11.3. Queue Max-Length / Overflow Policy

If a queue defines limits:

```text
x-max-length
x-max-length-bytes
overflow = drop-head / reject-publish / reject-publish-dlx (if supported by version)
```

messages may be dropped or publishers rejected according to the strategy. Overflow dead-lettering also requires proper DLX/routing. Inspect policies and queue arguments, publisher NACKs/returns (if applicable), and version-specific `drop`/`dead-letter` metrics. Do not rely on queue `messages_ready` as your sole evidence.

### 11.4. A DLX Chain or Retry Queue Is Holding the Message

Messages may have moved from the main queue to a retry queue or DLQ via rejection, TTL, or an application republisher. `messageId`/`correlationId` may remain intact while the **queue name/routing key** changed. When searching, follow **all related queues** across the routing/DLX topology:

```text
orders.main.q
  -> orders.retry.q (TTL delay)
  -> orders.main.q (bounded retry)
  -> orders.failed.q (terminal DLQ)
```

**Warning:** Do not design an infinite TTL/DLX loop to "guarantee retries"—it can cause a hot loop, huge backlogs, and never reach terminal failure. Enforce an attempt budget, idempotency, backoff, and monitoring.

### 11.5. Non-Persistent Messages, Classic Queue / Cluster Failover

A `transient` message published to a classic queue may not survive a broker restart/crash under durability semantics. A `durable` queue only persists queue metadata across restarts; **it does not automatically turn transient messages into persistent ones**. Quorum queues have different durability and replication semantics from classic queues; benchmarks and troubleshooting must state the exact queue type and version.

If you suspect message loss after a restart, correlate publisher confirmations, delivery mode, queue type, replica majority, storage/volumes, and logs. Do not confuse this with wrong bindings or `autoAck`.

## 12. An Investigation Timeline That Covers Every Boundary

```text
T0  API/DB creates logical eventId=evt-101
T1  Outbox row persisted (if the app uses an outbox)
T2  Publisher publish attemptId=pub-1, exchange + routingKey
T3  Broker publish outcome: ACK/NACK/returned/unknown
T4  Did the queue receive the message? [evidence from routing/topology]
T5  Queue retention: TTL/max-length/DLX or still present?
T6  Consumer delivery: queue/consumer/autoAck/manual ACK mode
T7  Business DB commit: processed_event(eventId)?
T8  Consumer ACK/NACK/requeue, or connection loss
T9  Retry/DLQ/redeliveries [if any]
```

At every step, separate **observed facts** from **guesses**. A `send_success` log does not fabricate proof for T3–T8. A queue depth=0 snapshot at T10 does not reconstruct the full history either.

### 12.1. Minimum Logging Contract

| Log Event | Recommended Fields | Never Infer From This Alone |
| --- | --- | --- |
| `rabbit.publish.attempt` | `eventId`, `attemptId`, vhost, exchange, key, type. | Broker accepted. |
| `rabbit.publish.confirm_ack` | `eventId`, `attemptId`, return outcome, latency. | Consumer processed. |
| `rabbit.publish.returned` | `eventId`, exchange, key, replyCode/replyText. | NACK always occurred. |
| `rabbit.consume.received` | `eventId`, correlationId, queue, redelivered, deliveryTag (channel-scoped). | DB committed. |
| `rabbit.consume.failed` | eventId, errorClass, retryAttempt, queue. | Broker nacked/requeued. |
| `business.transaction.committed` | `eventId`, state change ID, transaction outcome. | Broker ACK confirmed. |
| `rabbit.consume.ack_requested` | eventId, queue, channel-scoped deliveryTag. | ACK definitely reached broker. |
| `rabbit.dlq.observed` | eventId, origin queue, death reason, policy/version. | All failed events remain in DLQ. |

**Never log** passwords, tokens, private keys, raw order/payment payloads, AMQP URIs containing credentials, or PII in headers. Searchable IDs should not contain personal data.

### 12.2. Tracing Does Not Replace Event IDs

Micrometer Observation/OpenTelemetry can propagate W3C `traceparent` from publisher through message headers to listener. However, traces can be sampled out, hit retention limits, or break when messages are republished across a bridge. Use `eventId`/`correlationId` to reconcile history, and `traceId` to inspect spans when available.

## 13. Decision Tree: When a Queue Is Empty, What to Ask First

```mermaid
flowchart TD
    A["Event not visible in target queue"] --> B{"Right broker cluster/vhost/queue?"}
    B -->|No| C["Fix scope using effective application config"]
    B -->|Yes| D{"Publish attempt + confirm evidence present?"}
    D -->|No| E["Check outbox/publisher logs, connection, errors, pending confirms"]
    D -->|Yes| F{"Any basic.return / unroutable?"}
    F -->|Yes| G["Check exchange, routing key, binding, alternate exchange"]
    F -->|No| H{"Queue ready > 0?"}
    H -->|Yes| I["Messages waiting; check consumers/capacity"]
    H -->|No| J{"Unacknowledged > 0?"}
    J -->|Yes| K["Delivered; check ACK mode, consumer, transaction, prefetch"]
    J -->|No| L{"Event ID in DLQ/retry queue?"}
    L -->|Yes| M["Inspect x-death, TTL, reject, overflow, retry"]
    L -->|No| N["Reconcile commits/ACKs, TTL without DLX, purge/delete, queue policy"]
```

This diagram gives only the **initial investigation direction**. An event can traverse multiple queues/republishes while other messages shift `ready/unacked`. **Never infer the state of a specific ID from aggregate counters**; combine outbox records, publisher logs, per-event consumer logs, and business state.

### 13.1. Four Priority Questions Before Expanding Scope

1. **Is the scope right?** Verify actual application endpoint/cluster, `virtual-host`, exchange, key, queue, and tenant/environment. Staging/prod may share identical queue names with different data.
2. **What did the broker do with the publish?** Distinguish send call, correlated confirm ACK/NACK/unknown, and mandatory returns; locate `attemptId`.
3. **What did the queue do with the message?** Check bindings, TTL/overflow policies, DLX chain, queue type, `x-death`, and definition changes.
4. **What did the consumer do?** Check competing consumer counts, ACK mode, redeliveries, DB transaction logs, ACK timing, and retries.

### 13.2. Quick Decision Matrix

| Evidence | Top Hypothesis | Next Verification | Strictly Avoid |
| --- | --- | --- | --- |
| `basic.return` with `NO_ROUTE` or equivalent | Wrong routing key/binding/vhost/alternate exchange. | `list_bindings`, exchange type, right vhost account. | Adding wildcard `#` binding hastily to "stop errors." |
| Confirm ACK, no return, main queue empty | Routed elsewhere, consumed/expired/overflowed, or mandatory returns disabled. | Topology contract + consumers + TTL/DLX. | Concluding business processing succeeded. |
| `ready=0`, `unacked>0` | Consumers holding deliveries awaiting ACK. | Prefetch/concurrency, DB latency, listener logs. | Purging the queue to reduce unacked. |
| `ready=0`, `unacked=0`, DLQ rising | Dead-lettered via expire/reject/maxlen. | Read `x-death`/policy/headers, DLQ binding. | Replaying the entire DLQ before fixing the root cause. |
| Queue TTL policy 3s, consumer down 30s | Expired before delivery. | Correlate enqueue/expiry timestamps, DLQ, and metrics. | Raising consumer HTTP timeout to fix broker TTL. |
| `autoAck=true`, handler crashed | Premature ACK/no redelivery. | Java `basicConsume` boolean, Spring `NONE`, worker exceptions. | Assuming Spring retry will redeliver from broker. |
| Spring `AUTO`, method swallows DB exception | Container ACKs on normal return. | Logs/transaction/exception handling. | Switching to `MANUAL` without fixing code/transactions. |
| Consumer logs "success", no DB row | Rollback/async commit, premature log, wrong DB/env. | Transaction boundaries, idempotency ledger, DB. | Relying solely on "received" log lines. |
| Same event ID appears twice after retry | Unknown publish outcome or consumer redelivery. | Outbox attempts, confirm/ACK logs, dedup constraints. | Changing event ID per retry and causing duplicate side effects. |
| Queue vanishes after restart | `auto-delete`, `exclusive`, `x-expires`, deletion, ephemeral topology. | Queue arguments, audit/IaC/cluster state. | Redeclaring an empty queue and claiming recovery. |
| N=3 queue lacks majority | Cluster/queue availability issue. | Queue member status, partitions, storage alarms. | Running `force_reset` or discarding replicas arbitrarily. |
| Active `max-length` policy | Drop-head/reject-publish policy triggered. | Queue arguments/policy, overflow outcomes, and DLQ. | Blaming everything on TTL. |

### 13.3. Do Not Cause New Failures While Gathering Evidence

High-risk actions in production:

- Running `rabbitmqctl purge_queue` or deleting queues, which destroys pending messages.
- Using `rabbitmqadmin get`/Management "Get messages" with inappropriate ACK/auto-delete modes; this is a **consume** that alters state.
- Turning on `autoAck=true` to "clear backlog": removes redelivery safety if consumers crash.
- Disabling TTL/DLX/queue limits globally without evaluating disk/memory risk.
- Enabling infinite immediate requeue while a poison message remains unfixed.
- Forgetting the vhost flag when listing queues and accidentally acting on the default `/` vhost.

**Safe investigation pattern:** take read-only topology/policy/metric snapshots → search logs by event ID → inspect DLQ/retry chain and business state → reproduce in lab → approve fix → monitor outcome. There is never a reason to purge data solely to see the root cause.

## 14. Distinguishing TTL/ACK Issues from Broker Failover Bugs

An empty queue after a rolling restart can involve several factors combined:

| Step | Scenario | Investigation |
| --- | --- | --- |
| T0 | Persistent event published; confirm never reached client. | Unknown outcome; do not assume broker never received it. |
| T1 | Queue leader changes; client reconnects. | Quorum majority/leader, logs, publisher retries. |
| T2 | Consumer receives delivery under `autoAck=true`. | Broker no longer waits for consumer ACK; work can be lost if consumer dies post-delivery. |
| T3 | Another event waits past TTL while consumers are down. | Check DLQ/expired metrics and queue TTL policies. |
| T4 | Publisher retries on timeout, producing a duplicate event. | Keep logical event ID stable; rely on consumer idempotency. |

**A single incident can simultaneously involve unroutable publishes, TTL expiry, and autoAck.** Do not force everything onto one cause and miss another source of data loss.

### 14.1. Quorum Queues Cannot Fix Application Oversights

Quorum queues provide a replicated log, majority consensus, and version-specific reliability features, yet:

- If a publish fails to route into the queue, replication has nothing to protect.
- If a valid TTL expires a message, having multiple replicas **does not stop** expiration.
- If a consumer uses `noAck`/`autoAck=true`, a quorum queue still treats delivery as requiring no business ACK.
- If the producer ignores confirms/returns, the application still faces unknown/unroutable outcomes.
- If the consumer is not idempotent, redelivery after a crash can still create duplicate side effects.

There is no option to "just use quorum queues and skip confirmations, retries, and idempotency."

### 14.2. Topology Change Audits Are Critical Evidence

Between T0 and T1, a deployment or automation run may have changed:

- Binding keys, exchange types, or alternate exchanges.
- Queue `x-arguments`/policies for TTL, DLX, max-length, or overflow.
- `@RabbitListener` queue names, vhost, acknowledgement mode, or concurrency.
- User write/read permissions.
- Queue declarations using `auto-delete`/`exclusive`.

Record change IDs, config/IaC versions, policy application timestamps, and application image digests. When performing RCA, compare **the state at the time of the incident** against the current state; a post-rollback screenshot does not prove bindings were identical at publish time.

## 15. The Right Metrics to Detect "Disappearing Messages"

| Signal Group | Meaning | Role in Investigation |
| --- | --- | --- |
| Publisher attempted/s | Rate of application publish calls. | Observation baseline; may include duplicate retries. |
| Correlated valid confirm ACK/s | Broker confirmed publish without return per contract. | Broker confirmation milestone; does not equal business completed. |
| Publisher NACK/returned/unknown/s | Identifies unroutable or reliability errors. | Catches wrong bindings or network/failover failures. |
| Queue publish/incoming, deliver/ack rates | Messages entering, delivered from, and ACKed per queue. | Separates misrouted messages from delivered and ACKed ones. |
| `messages_ready` / `unacknowledged` | Current counts waiting for delivery vs awaiting ACK. | Does not directly identify an individual event ID. |
| Expired/dead-lettered/dropped counters | Broker discarding/rerouting messages by reason. | Verifies TTL, overflow, and DLQ pipelines. |
| Consumer processed/failed, DB committed/s | Actual handler and DB outcomes. | Separates premature autoAck from real business completion. |
| DLQ ready + oldest age | Failed messages waiting for handling and their freshness. | Surfaces expiry, rejections, and retry loops. |
| Queue max-length, disk/memory alarms | Capacity bounds and flow control. | Prevents confusing overflow with TTL/ACK. |
| Idempotency duplicate detection | Events previously committed. | Proves retries/redeliveries caused no duplicate side effects. |

Exact metric names depend on the RabbitMQ Prometheus plugin, Spring AMQP/Micrometer, and queue type/version; do not assume identical counter names across every deployment. Aggregate metrics must be paired with **logs containing `eventId`** to trace a specific event.

### 15.1. Avoid High-Cardinality Metric Labels

`eventId`, `messageId`, `correlationId`, or `traceId` must not be used as labels on every Prometheus counter because each event creates a new time series, straining storage and RAM.

```text
# Good: bounded dimensions (illustrative example, not a built-in metric).
messaging_publish_outcome_total{
  service="order-publisher",
  exchange="orders.events.x",
  outcome="returned",
  environment="staging"
}

# Avoid using per-event IDs:
messaging_publish_outcome_total{eventId="evt-each-message-uuid"}
```

### 15.2. Alerts Beyond Queue Depth Alone

Additional alert patterns:

1. Abnormal `publisher_returned_rate > 0` after a topology rollout.
2. Rise in expired/dead-lettered message rate over baseline.
3. `consumer DB commit rate` drops without a matching drop in queue ACK rate—suggesting premature ACKs, swallowed errors, or events skipped by contract.
4. `messages_unacknowledged` rising while consumer processing duration p99 degrades.
5. `DLQ oldest age` exceeding threshold, meaning failed messages are not being triaged.
6. Outbox pending age growing even though publisher logs show "send success."
7. Unusual change in active consumer count or an unexpected user/app consuming a queue.

**Baseline and business context matter:** a queue using `autoAck` for best-effort telemetry should not alert identically to a payments queue requiring zero event loss. Alerts must reflect the real contract.

## 16. Lab: Reproducing All Three Causes of Message Loss

**Scope:** Isolated lab RabbitMQ instance with test vhost `orders`; never use production. The following steps can use Java 17+, Spring Boot 3.x/Spring AMQP 3.x, and a RabbitMQ broker with the Management plugin for easy inspection; verify CLI names/options on other versions.

### 16.1. Preparing an Isolated Broker

Example Compose file binding ports strictly to host loopback with credentials passed via environment/secrets:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rmq-diagnostics-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    volumes:
      - rabbitmq-diagnostics-data:/var/lib/rabbitmq

volumes:
  rabbitmq-diagnostics-data:
```

This is a single-node lab configuration with **no** quorum redundancy or TLS. Production requires pinning a tested RabbitMQ image version/digest, dedicated storage, TLS, access control, monitoring, and a replica strategy. In Docker Compose, the service name `rabbitmq` resolves from containers on the same Compose network; Java apps running on the host connect to `127.0.0.1:5672` in this example.

**Data volume note:** `RABBITMQ_DEFAULT_USER/PASS/VHOST` normally apply only during initial bootstrap and do not overwrite existing users/vhosts on a persisted volume. Do not assume auth is broken just because changing environment variables on a second run has no effect. Clean up lab volumes only as directed by the environment owner once confirmed no needed data remains.

### 16.2. Dependencies and Spring Boot Configuration

With Maven using the Spring Boot parent/BOM to manage versions:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Run `LabTopology` and `TtlLabTopology` under the `local` profile, ensuring the lab account has permission to declare topology:

```yaml
# application-local.yml — uses the same broker properties from Section 5.
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
```

**Selecting consumers via profiles:** `OrderListener` uses `@Profile("auto-consumer")` and `ManualOrderListener` uses `@Profile("manual-consumer")`. In each experiment, activate **only one** listener profile—or none at all. Enabling both causes them to compete on the same main queue and skew test metrics.

Example when observing TTL and bindings **without any main-queue consumer**:

```text
spring.profiles.active=local
```

When using the Spring AUTO consumer:

```text
spring.profiles.active=local,auto-consumer
```

When using the manual listener:

```text
spring.profiles.active=local,manual-consumer
```

These listener examples require an `OrderProcessor` bean/DB fixture implemented to contract. Without the processor, the Spring app will fail startup—do not claim these standalone class snippets form a complete runnable project.

### 16.3. Testing Wrong Binding with No Consumer

1. Verify direct exchange `diag.orders.events.x` with binding key `orders.created` to `diag.orders.created.q` in vhost `orders`.
2. Run the publisher under profile `local` with no consumer active.
3. Send `evt-route-ok-1` with key `orders.created` and `evt-route-bad-1` with key `orders.created.v2`.
4. Observe the `CorrelationData` future, returned outcome, and queue ready count.
5. Compare routing logs against `rabbitmqctl list_bindings -p orders`.

Expected:

| Event | Routing Key | Confirm | Return | Main Queue |
| --- | --- | --- | --- | --- |
| `evt-route-ok-1` | `orders.created` | Normally ACK when broker is healthy. | Not returned. | Message sits in ready if no consumer/TTL applies. |
| `evt-route-bad-1` | `orders.created.v2` | Can still ACK. | **Returned** with mandatory if no alternate exchange/other binding matches. | Does not receive the message. |

**Conclusion:** Confirm ACK does not prove an event reached the target queue; mandatory returns and binding tests isolate routing failures.

### 16.4. Testing TTL and DLQ with No Consumer

1. Use `TtlLabTopology` to create main queue `diag.ttl.q` with 3,000 ms TTL and DLX `diag.ttl.dlx`.
2. Do not attach any listener to `diag.ttl.q` in the lab.
3. Publish message `evt-ttl-test-101` with per-message `expiration="1000"`.
4. Poll metrics/queue status over a reasonable window (e.g., up to 15–30 seconds in lab); do not assert strictly at 1,000 ms.
5. Inspect **redacted headers** of the message in the DLQ with a safe test consumer and verify `x-death` reason `expired`.

Expected: the message leaves the main queue under the stricter TTL and should appear in the terminal DLQ when DLX/bindings and broker are functioning properly. If absent from the DLQ, check DLX, routing, queue readiness, and dead-letter failures; **do not assume it was never published**.

### 16.5. Testing Java Client `autoAck=true`

1. Use a separate test queue (not shared with running listeners).
2. Send event `evt-autoack-loss-1` and verify publisher confirm.
3. Start a raw Java consumer with `basicConsume(queue, true, ...)`.
4. In the test callback, deliberately make the business handler throw an exception **after delivery** inside an isolated lab process.
5. Observe queue `ready/unacked` counts and the processed-event ledger.

Expected: the broker does not wait for an explicit ACK; a post-delivery business error can leave the event **absent from the queue**, uncommitted in the DB, and not requeued by the broker on handler exception alone.

**Never use real payment/order events for this test.** In a demo program, calling `System.exit` or killing the broker is unnecessary; simply throwing a controlled exception from the handler suffices. Avoid running an `autoAck` test alongside a manual consumer on the same queue.

### 16.6. Testing Spring `AUTO`, `NONE`, and `MANUAL`

| Configuration / Action | Expected Behavior |
| --- | --- |
| Spring `NONE`, handler fails after delivery. | No broker-side pending ACK; risk of silent loss. |
| Spring `AUTO`, handler succeeds after DB commit. | Container ACKs upon listener success per lifecycle. |
| Spring `AUTO`, handler throws exception. | Retry/error-handler/requeue/reject per config; **does not** implicitly ACK success. |
| Spring `AUTO`, handler swallows DB exception and returns. | Container may ACK despite uncommitted DB—application code bug. |
| Spring `MANUAL`, `basicAck` after commit. | Explicit ACK path; still needs deduplication for crashes before broker receives ACK. |
| Spring `MANUAL`, `basicNack(requeue=false)`. | Can dead-letter if queue has matching DLX/route; otherwise dropped. |
| Spring `MANUAL`, continuous `basicNack(requeue=true)`. | Can trigger a hot retry loop; use backoff/attempt budget instead of infinite requeue. |

With Spring AUTO, also inspect `default-requeue-rejected`, retry interceptor/recoverer, error handler, listener type (`simple`/`direct`), and transaction context. Two apps both using `AcknowledgeMode.AUTO` with different error handling can behave differently.

### 16.7. Testing a Committed Message Whose ACK Never Arrives

1. The manual-ACK lab consumer writes `processed_event(eventId)` and business state in a single transaction.
2. Inject a controlled test fault at the boundary **after DB commit, before the broker records the ACK**.
3. Once connection/channel recovers, the message can be redelivered with a new delivery tag.
4. The consumer finds `eventId` already processed, skips repeating the side effect, and ACKs the new delivery.

This is **proof of idempotency**, not a claim that "at-least-once guarantees zero duplicates." Without a durable deduplication store, double charges or double inventory deductions are real business risks.

## 17. Regression Test Matrix: Which Failures Must CI/Staging Block?

Run all tests below against an isolated test broker/namespace. When using RabbitMQ Testcontainers, verify matching container image and Spring AMQP versions, topology fixtures, and bounded polling deadlines.

| ID | Case | Passing Evidence |
| --- | --- | --- |
| **T01** | Direct exchange/key/binding match. | Confirm ACK + no return, event reaches target queue. |
| **T02** | Wrong direct exchange key. | Mandatory `basic.return`, not marked delivered. |
| **T03** | Topic exchange `orders.*` vs `orders.#`. | Routing respects exact wildcard semantics. |
| **T04** | Fanout exchange missing binding. | Unbound queue receives nothing; caught by binding fixture. |
| **T05** | Producer and consumer on different vhosts. | Test fails on mismatch rather than auto-creating prod queues. |
| **T06** | Default exchange `""` with queue-name key. | Reaches named queue; event-type key does not route. |
| **T07** | `mandatory=false` on unroutable message. | Confirm ACK may arrive while queue receives nothing; app avoids false success. |
| **T08** | `mandatory=true` and publisher returns. | Returned event logged with attempt ID; ACK not treated as success. |
| **T09** | Alternate exchange fallback route. | Event lands in fallback queue when routable; unexpected return not asserted. |
| **T10** | Queue-level TTL 3,000 ms, no consumer. | Message expires per version semantics, moves to DLQ if configured. |
| **T11** | Per-message TTL 1,000 ms. | Avoids invalid `"1s"` format; expiry verified with test deadline. |
| **T12** | Queue TTL 10,000 ms + per-message TTL 3,000 ms. | Stricter limit takes effect per queue type/version. |
| **T13** | TTL policy applied to existing queue. | Reads actual policy/arguments; app detects config drift. |
| **T14** | Misconfigured DLX binding. | DLQ misses message as expected, caught by monitor/routing test. |
| **T15** | DLQ shows `x-death` reason `expired`. | Distinguishes `expired` from `rejected` in logs/quarantine. |
| **T16** | Queue max-length/overflow. | Distinguishes overflow/reject/drop from TTL. |
| **T17** | Queue `x-expires`/auto-delete/exclusive lifecycle. | Distinguishes queue deletion from message TTL; banned in production. |
| **T18** | Java `basicConsume(..., true, ...)`, handler fails. | Demonstrates risk of no redelivery despite failed business commit. |
| **T19** | Spring `acknowledge-mode: none`. | Distinguishes broker autoAck from Spring AUTO. |
| **T20** | Spring `acknowledge-mode: auto`, handler succeeds. | Container-controlled ACK after handler, DB committed properly. |
| **T21** | Spring AUTO, handler throws/retries. | Reject/requeue/DLQ per config; no premature ACK. |
| **T22** | Spring AUTO, handler swallows exception. | Test catches uncommitted DB despite message ACK. |
| **T23** | Spring MANUAL, ACK after commit. | Manual ACK on right channel/deliveryTag with idempotency. |
| **T24** | Manual NACK `requeue=false` with DLX. | Message enters terminal DLQ as designed. |
| **T25** | Crash after DB commit before ACK. | Redelivery creates zero duplicate side effects. |
| **T26** | Two consumers mistakenly share one queue. | Only one consumer receives each delivery; test catches broken fanout contract. |
| **T27** | High prefetch, `messages_ready=0`, `unacked>0`. | Runbook avoids false "lost" claim; measures consumer ACK/commit. |
| **T28** | Unknown confirm after connection drop. | Retries same logical event ID with new attempt ID; consumer deduplicates. |
| **T29** | DLQ replay after schema fix. | Bounded/idempotent replay with no infinite loop. |
| **T30** | Quorum queue leader failover. | Separates quorum availability, consumer redelivery, and TTL/routing. |

### 17.1. Wait for Real Conditions, Not Just `Thread.sleep`

For async tests, use Awaitility, controlled polling APIs, or bounded DB/metric assertions. Pseudocode test example:

```java
String eventId = UUID.randomUUID().toString();
publisher.send(eventId, "flow-test-1", "orders.created");

await().atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertThat(processedEventRepository.existsByEventId(eventId)).isTrue());
```

This is an **integration snippet** requiring imports, Awaitility/AssertJ, and a real test repository/consumer. The DB assertion only proves the application logic saved the outcome; proving routing and confirms requires **separate assertions** on publish outcomes, returned callbacks, and queue status.

### 17.2. Evaluating Failures Even When Snapshot Metrics Look Normal

A message can be published, delivered, and ACKed within milliseconds. When an SRE opens the Management UI a minute later, both `ready` and `unacknowledged` read 0. That could represent a **healthy flow**, not an incident.

Conversely, an event dropped after `autoAck` and a failed DB write produces an **identical** snapshot. Only **per-event logs/ledgers** and verifying the exact ACK mode and transaction boundaries can tell the two apart.

## 18. Production Runbook: Three Branches, Three Remediation Paths

Every incident needs an **incident ID**, owner, observation timestamp (UTC), affected scope, and verified evidence. Never modify production queues, bindings, or policies before analyzing the impact on messages still queued.

### 18.1. Branch A — Evidence of `basic.return` or Misrouting

**Symptoms:** Publisher has an event ID and confirm ACK, yet `CorrelationData.getReturned()` holds a returned message, or existing bindings mismatch the producer routing key.

**Procedure:**

1. Capture publish metadata: vhost, exchange, routing key, event ID, attempt ID, return code/reason, timestamps.
2. Run `list_exchanges` and `list_bindings` in the exact vhost; check exchange type, binding key/pattern, alternate exchange, and target queue.
3. Check deployment history: did the producer change event naming? Did the topology owner change bindings? Was the queue deleted/expired? Is the client pointing at the wrong cluster?
4. Scope affected messages from the outbox/event ledger—never estimate loss from current queue depth.
5. Prepare a **narrow** fix: correct the producer routing key or exact binding per contract; do not slap on a broad wildcard.
6. In staging, send a synthetic event with mandatory returns and confirms enabled; verify the intended queue's consumer receives and commits it.
7. Apply the approved fix and continue monitoring returns, queue ingress, DLQ, and consumer throughput.
8. If earlier events were dropped and source data remains, **replay from outbox/source of truth** with stable logical event IDs and idempotent consumers.

**Closure criteria:** returned/unroutable rate returns to baseline, end-to-end test passes, and affected unprocessed events are reconciled/replayed or unrecoverable gaps are explicitly documented.

### 18.2. Branch B — Evidence of TTL / Overflow / Dead-Lettering

**Symptoms:** Messages routed to the queue timed out past TTL, DLQ shows `x-death.reason=expired`, or broker metrics show rising expired/dead-letter rates.

**Procedure:**

1. Snapshot queue arguments, effective policies, operator policies, and queue type/version.
2. Check TTL from **both sources**: per-message `expiration` and queue-level `message-ttl`. Also inspect `x-expires`, max-length, and overflow behavior.
3. Review consumer count, throughput, prefetch, DB latency, and backlog state during the incident. A TTL tuned for healthy consumers may be far too short during a downstream outage.
4. Trace the DLX routing chain: does the DLX exist, does a binding reach the DLQ, does the DLQ have capacity/permissions, and is anything unexpectedly consuming the DLQ?
5. Inspect redacted `x-death` metadata to separate `expired`, `rejected`, and `maxlen`; never rely solely on an empty queue screenshot.
6. Review **business event lifetime** with the product owner: is an event still valid after 3 seconds or 10 minutes? Should TTL increase, move to a separate retry queue, or be removed for must-process events?
7. Test policy/topology changes in staging across both existing and new messages; verify DLQ retention and capacity.
8. Roll out production policy changes only after approval; monitor expiry rate, DLQ depth, oldest event age, disk usage, and backlog.
9. Replay eligible expired events from source/outbox in a bounded, idempotent manner consistent with current business state.

**Never** extend TTL infinitely if disk capacity cannot absorb a backlog, and never requeue all DLQ events while the consumer is still broken. If a message carries a business deadline (such as an expired price quote), evaluate **whether it is still valid**, not just whether the payload still exists.

### 18.3. Branch C — Evidence of Premature ACK or Faulty Spring Handler Return

**Symptoms:** Messages were delivered and `messages_ready`/`unacknowledged` dropped to 0, yet the consumer DB has no committed rows; listener logs show post-delivery errors or code uses `autoAck=true`.

**Procedure:**

1. Identify the client framework and **effective ACK mode**:
   - Java Client: `basicConsume(queue, true/false, ...)`.
   - Spring `AcknowledgeMode.NONE`: RabbitMQ noAck.
   - Spring `AcknowledgeMode.AUTO`: container ACK based on method outcome.
   - Spring `MANUAL`: application calls ACK/NACK directly.
2. Inspect handler and error paths: does it catch exceptions and return normally? Does it call `basicAck` before DB commit or downstream publish?
3. Verify DB transaction boundaries, async tasks, retry interceptors, listener error handlers, and `default-requeue-rejected`.
4. Check competing consumer registrations: who is actually consuming the messages? Are two services accidentally sharing one queue under conflicting contracts?
5. Correlate logs by event ID across delivery, commit, ACK request, and connection failures; separate `unacked` from `ready`.
6. Reproduce in the lab: fail the handler post-delivery and compare `NONE`/`AUTO`/`MANUAL` instead of assuming Spring AUTO behaves like noAck.
7. Fix by ACKing only after durable processing, preserving clear exception propagation/terminal handling, and adding idempotency plus bounded retry/DLQ.
8. Replay uncommitted events from outbox/source if available, respecting current business state.

**Never** change `acknowledge-mode` from `none` to `manual` and deploy without adding `basicAck` calls to the listener; messages will pile up in `unacknowledged`, eventually trigger timeouts/connection closes for redelivery, and stall the system.

### 18.4. Recovery Must Not Create Further Loss

| Data Category | Possible Recovery Source | Checks Before Replay |
| --- | --- | --- |
| Unroutable event, publisher has outbox | Outbox events not marked fully confirmed. | Event ID, workflow state, duplicate side effects, target routing. |
| Expired message inside DLQ | DLQ/quarantine with death-reason metadata. | Payload still valid? Consumer fixed? DLQ routing intact? |
| Expired message dropped without DLQ | Source transaction log/outbox or business ledger. | Enough data to reconstruct event? Ordering risk? |
| Consumer `autoAck` with failed DB write | Outbox/source of truth or manual business reconciliation. | Broker has no copy left to redeliver; must use an independent source. |
| Unknown publish outcome | Durable outbox or retry ledger. | Preserve logical event ID; require idempotent consumer. |
| DB committed, ACK lost | Unique processed-event ledger. | On redelivery, skip duplicate side effect and ACK the new delivery. |

If the source event is gone and the broker already dropped or ACKed the message, **never promise "queue recovery."** Document potential data loss, impact scope, reconciliation/compensation steps, and true RPO.

### 18.5. Post-Fix Verification Steps

```text
1. New event ID is created/persisted at source per contract.
2. Publish ACK is confirmed by broker; zero unexpected returns.
3. Exact binding/queue receives the message (vhost verified).
4. TTL/retention budget exceeds expected processing latency.
5. Consumer actually receives event and commits business transaction.
6. Consumer ACKs after processing; no swallowed exceptions.
7. No abnormal DLQ/expiry spike, no duplicate side effects.
8. Pending outbox, backlog, and oldest event age return within SLO.
9. Incident-window events are reconciled/replayed or clearly accounted for.
```

**A successful fix is never just "`queue ready = 0`."** You must prove the right events arrived and target business state committed cleanly.

## 19. Checklist to Prevent Production Recurrence

### Publisher and Routing

- [ ] Publisher sets explicit `messageId`/`eventId` and workflow `correlationId`; event ID stays stable across retries.
- [ ] Correlated publisher confirms track every attempt and handle NACK/timeout/unknown.
- [ ] `mandatory`/publisher returns enabled to catch unroutables, or an observable alternate exchange is designed.
- [ ] Direct/topic/fanout/headers/default exchanges and binding keys are tested.
- [ ] Topology owner/IaC governs exchange/queue/binding changes; no ad-hoc broad wildcard routing in production.
- [ ] Vhost, cluster, exchange, and routing key come from monitored effective configuration.
- [ ] Outbox events are never marked "business completed" merely because the send call returned.

### TTL, Queue Limits, and Dead-Lettering

- [ ] Queue/message TTLs and the business rationale for choosing them are documented.
- [ ] Message TTL, queue `x-expires`, and consumer application deadlines are kept distinct.
- [ ] Both queue arguments and policies/operator policies are inspected rather than inferred from Java code.
- [ ] Every DLX/DLQ has tested exchanges, bindings, routing, permissions, and capacity.
- [ ] `x-death` reasons (`expired`/`rejected`/`maxlen`) are distinguished; `count` is not treated as Spring Retry attempts.
- [ ] Backlog and oldest event age alert before mass TTL expiration begins.
- [ ] Queue max-length/overflow policies have intentionally chosen behavior.
- [ ] No infinite TTL/DLX retry loops exist; terminal DLQ and replay runbooks are in place.
- [ ] If at-least-once dead-lettering is required, appropriate queue type/strategy/version has been verified.

### Consumer ACK and Idempotency

- [ ] Raw AMQP `autoAck=true`/Spring `NONE` is avoided for lossless business events unless an accepted compensating mechanism exists.
- [ ] Spring `AUTO` is understood as container-controlled ACK, not confused with `noAck`.
- [ ] Listeners never swallow exceptions that trick the container into ACKing failure as success.
- [ ] Under `MANUAL`, ACK/NACK executes on the right channel/deliveryTag and after business commit.
- [ ] Business transactions enforce unique event/consumer constraints or an equivalent idempotency strategy.
- [ ] Redelivery after a crash **between DB commit and broker ACK** is tested.
- [ ] Poison and transient errors are classified with bounded retry/backoff and DLQ.
- [ ] Prefetch/concurrency matches DB throughput without building huge unacked backlogs.
- [ ] Consumer registrations match queue ownership; queues are not shared when each service needs its own copy.

### Observability and Operations

- [ ] Logs include `eventId`, `attemptId`, `correlationId`, queue/vhost, exchange/key, outcome, and UTC timestamps.
- [ ] Monitoring tracks valid confirms, returned/unroutable, expired/dead-lettered, ready/unacked, DLQ, and consumer commits.
- [ ] Metric tags exclude unbounded event IDs.
- [ ] Reconciliation bridges outbox, broker state, consumer ledger, and business state.
- [ ] Incident runbooks start with **read-only** commands; no ad-hoc purge/reset/delete.
- [ ] Integration tests cover wrong bindings, short TTL, autoAck crash, Spring swallowed exceptions, and redelivery.
- [ ] Ownership and approval are required for changes to policies, TTL, routing, and ACK modes.
- [ ] Post-release checks monitor business SLOs and DLQ/tracing, not only broker CPU or queue depth.

## 20. Exercises and Self-Check Questions

### Exercise A — Wrong Binding with Confirm ACK

A producer publishes `OrderCreated` to a direct exchange with key `orders.created.v2`, while the queue is only bound with `orders.created.v1`. The publisher receives a confirm ACK with `mandatory` disabled. Explain why the event never reaches the queue and propose at least **three changes** to catch this before production.

### Exercise B — TTL Shorter Than an Outage

A queue has `message-ttl=5,000 ms`; the consumer goes down for 30 seconds. One message also carries per-message expiration `2,000 ms`. State which limit governs, what conditions influence when the broker actually removes the message, and how to configure a DLX to investigate rather than lose trace.

### Exercise C — Two Kinds of "Auto"

Compare two applications:

```text
App A (Java Client): basicConsume(queue, true, callback)
App B (Spring):      acknowledge-mode: auto
```

If handlers in both throw an exception before DB commit, in which case can the broker redeliver? What configuration does it depend on? Why can App B still lose events if the code catches the exception and returns normally?

### Exercise D — Empty Queue, High Unacked

Management UI shows `messages_ready=0` and `messages_unacknowledged=180`, while consumer prefetch is 200 and the DB is slow. Can you claim the messages are lost? Design three measurements to distinguish slow consumers, failed ACKs, and already-committed events.

### Exercise E — Crash After DB Commit

A consumer updates the DB, then loses its connection before the ACK reaches the broker. RabbitMQ redelivers the same `eventId`. Write transaction/idempotency pseudocode to avoid double charging and then ACK the new delivery. Why is `deliveryTag` not a deduplication key?

### Exercise F — Recovery from Three Sources

An incident involves 2,000 unroutable events, 500 expired events in the DLQ, and 50 messages lost after `autoAck` and handler failure. Build a reconciliation table using outbox, DLQ, and processed-event ledger; identify the replay source for each group, business checkpoints, and a circuit-breaker threshold to halt replay if duplicate side effects appear.

### 20.1. Self-Assessment Questions

1. Does a publisher send to an exchange or a queue? How does the default exchange differ?
2. How does a direct exchange evaluate routing keys? How do topic `*` and `#` differ?
3. Why does a publisher confirm ACK not prove a message entered the right queue?
4. Which scenario do `mandatory` and `basic.return` help detect?
5. Why can a message simultaneously be returned and receive a publisher confirm ACK?
6. How can an alternate exchange alter reasoning about "unroutable" messages?
7. What evidence separates a wrong binding from a wrong virtual host?
8. Why is `messages_ready=0` insufficient to conclude RabbitMQ lost messages?
9. What does high `messages_unacknowledged` tell you about consumers?
10. How does message TTL differ from queue expiration (`x-expires`) and HTTP timeouts?
11. What unit and data type represent AMQP per-message `expiration`?
12. If queue TTL is 10 seconds and per-message TTL is 3 seconds, which limit governs?
13. Why does message expiry not guarantee disappearance from metrics at the exact millisecond?
14. When a message expires without a DLX, what can happen?
15. What values can `x-death.reason` hold, and why must they be distinguished?
16. Does `x-death.count` equal the number of times Spring Retry invoked the method?
17. How can queue max-length/overflow mimic TTL-based disappearance?
18. Why shouldn't Management "Get messages" be used casually just to inspect production data?
19. At what point does Java Client `basicConsume(..., true, ...)` consider a message ACKed?
20. Is Spring `AcknowledgeMode.NONE` close to Java `autoAck=true`?
21. Is Spring `AcknowledgeMode.AUTO` equivalent to RabbitMQ `noAck`? Explain.
22. Why can catching and swallowing a DB exception in Spring AUTO cause message loss?
23. With `AcknowledgeMode.MANUAL`, why should ACK happen after DB commit?
24. If `basicAck` fails to reach the broker after DB commit, what mechanism does the consumer need?
25. Is using `deliveryTag` as an idempotency key valid? Why or why not?
26. What problem can repeated `basicNack(..., requeue=true)` cause?
27. When two consumer services listen to the same queue, do both receive a copy of every message?
28. Why can quorum queues still not protect an unroutable publish or a `noAck` consumer?
29. Whenever retrying a publish after a timeout, why must the logical event ID remain unchanged?
30. Is an incident considered resolved when the queue empties, or when events and business state are reconciled?

## 21. References for Your Running Version

RabbitMQ behavior differs across queue types and versions; before changing policies, dead-letter behavior, or ACK strategies, consult documentation for your exact deployed version:

- RabbitMQ **Exchanges**: https://www.rabbitmq.com/docs/exchanges
- RabbitMQ **Publishers / routing, mandatory flag and confirms**: https://www.rabbitmq.com/docs/publishers
- RabbitMQ **Consumer Acknowledgements and Publisher Confirms**: https://www.rabbitmq.com/docs/confirms
- RabbitMQ **Time-to-Live and Expiration**: https://www.rabbitmq.com/docs/ttl
- RabbitMQ **Dead Letter Exchanges**: https://www.rabbitmq.com/docs/dlx
- RabbitMQ **Consumers**: https://www.rabbitmq.com/docs/consumers
- RabbitMQ **Queues**: https://www.rabbitmq.com/docs/queues
- RabbitMQ **Quorum Queues**: https://www.rabbitmq.com/docs/quorum-queues
- Spring AMQP **Reference Documentation**: https://docs.spring.io/spring-amqp/reference/

These links are provided so learners can verify capabilities and syntax for their **exact RabbitMQ, Java Client, and Spring AMQP versions**, not as authorization to alter production without approval.

**Completion criteria:** learners do not stop at reading `messages_ready=0`, but reconstruct the full publish → routing → enqueue → TTL/DLX → delivery → ACK → commit lifecycle; use mandatory returns and correlated confirms to detect binding mismatches; correctly interpret queue-level/per-message TTL, `x-death`, and policies; distinguish Java `autoAck=true`/Spring `NONE` from Spring `AUTO`/`MANUAL`; handle exceptions, retry/DLQ, and idempotency to prevent premature ACKs; and supply per-event/outbox/DB evidence when reconciling an incident. **No single metric or purge command can substitute for proving events were routed and business state committed correctly.**
