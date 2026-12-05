# Spring AMQP Recovery and RabbitMQ Java Client Automatic Recovery

## 1. The Problem: The Broker Is Back, but Is the Application Truly Healthy?

In an asynchronous processing application using **Spring AMQP**, `RabbitTemplate` sends messages to RabbitMQ and `@RabbitListener` receives messages from a queue. A TCP connection can drop when the broker restarts, a node fails, the network becomes unstable, a load balancer closes an idle connection, or heartbeats are missed.

After RabbitMQ comes back online, the system must handle several distinct concerns:

1. Re-establish the TCP/AMQP connection and usable channels.
2. Ensure listeners re-register consumers and resume receiving messages.
3. Restore required exchanges, queues, and bindings if they no longer exist.
4. Determine whether messages that were published, processed without ack, or awaiting confirmation might be lost or duplicated.
5. Distinguish transient network failures from configuration, permission, and protocol errors that cannot be fixed by reconnecting.

**Key takeaway:** Spring AMQP has its own **connection/channel/listener recovery** mechanism. Meanwhile, the underlying **RabbitMQ Java Client** (`com.rabbitmq.client`) library also provides **automatic connection recovery** and **automatic topology recovery**. The two mechanisms have different scopes and lifecycles; a typical Spring AMQP application should let **Spring AMQP** handle recovery.

After this lesson, you will be able to explain how each layer works, configure Spring Boot/Spring AMQP appropriately, spot cases where Java Client automatic recovery was enabled by mistake, test connection drops, and build a reliable delivery strategy instead of relying solely on reconnects.

## 2. Recovery Is a Sequence of Operations, Not a Single Switch

| Recovery Level | Scenario | Typical Component | What It Does Not Solve |
| --- | --- | --- | --- |
| **Connection** | TCP socket/AMQP connection is disconnected. | Spring `CachingConnectionFactory` or Java Client `AutorecoveringConnection`. | Does not prove that in-flight messages reached the broker. |
| **Channel** | Channel is lost with the connection or becomes unusable. | Spring connection factory creates a new channel; Java Client restores channels on connection recovery. | Does not fix invalid queue declaration arguments. |
| **Consumer** | `basic.consume` consumer is no longer active. | Spring listener container recreates consumers; Java Client topology recovery can re-register consumers. | Does not automatically complete business logic that was running when the connection dropped. |
| **Topology** | Exchanges, queues, or bindings are lost due to broker restart or auto-delete configuration. | Spring `RabbitAdmin` or Java Client topology recovery. | Cannot recreate lost messages in a non-durable queue. |
| **Delivery reliability** | Lost acks, lost confirms, or redelivery occurs. | Publisher confirms/returns, manual or container ack, idempotency, retry/outbox. | Cannot achieve exactly-once semantics through recovery alone. |

A reopened connection only confirms that the application can communicate with the broker **at that moment**. It is not enough to conclude that every send or receive operation during the outage was handled.

### Illustrative Timeline

```mermaid
sequenceDiagram
    participant P as RabbitTemplate / Producer
    participant C as Spring ConnectionFactory
    participant B as RabbitMQ
    participant L as Listener Container
    P->>C: Acquire channel and publish
    C->>B: AMQP publish
    B--xC: Connection lost / node restart
    Note over P,B: In-flight publish awaiting confirm has uncertain outcome
    L-->>L: Consumer interrupted, preparing recovery
    C->>B: Create new connection/channel when broker is ready
    B-->>C: Connection opened successfully
    C-->>B: RabbitAdmin re-declares topology if needed
    L->>B: Re-register consumer
    B-->>L: Deliver message (possibly a redelivery)
```

This diagram shows the conceptual flow for **Spring AMQP**, not Java Client automatic recovery running in parallel.

## 3. How Does Spring AMQP Recover Connections and Consumers?

### 3.1. `CachingConnectionFactory` Manages AMQP Resources

Spring AMQP provides the `org.springframework.amqp.rabbit.connection.ConnectionFactory` interface. The commonly used implementation is `CachingConnectionFactory`, which wraps a RabbitMQ Java Client `com.rabbitmq.client.ConnectionFactory`.

Typically, when the broker disconnects:

- The old connection/channel becomes unusable; in-progress operations may throw `AmqpException` or a client-layer exception.
- `CachingConnectionFactory` detects that the resource is no longer valid and **creates a new connection/channel when the application or container needs one**. This is Spring AMQP's own logic and does not require enabling Java Client automatic recovery.
- `SimpleMessageListenerContainer` or `DirectMessageListenerContainer` manages consumer recovery according to the container type and its recovery policy.
- If `RabbitAdmin` auto-declaration is present and valid `Declarable` beans exist, the application's topology is checked and re-declared when the connection is established.

`CachingConnectionFactory` also caches channels to reduce the overhead of opening new ones frequently. **The channel cache is not a buffer for storing outbound messages during a network outage**; increasing `channelCacheSize` will not resolve publishes with unknown outcomes.

### 3.2. Listener Containers Have Their Own Recovery Schedule

With `SimpleMessageListenerContainer`, when a consumer cannot continue due to a recoverable failure, the container attempts to restart according to `recoveryInterval` or `recoveryBackOff`. Per Spring AMQP documentation, the default is typically **5 seconds between attempts** and can use `FixedBackOff` with unlimited attempts.

**Do not confuse different types of retry:**

| Retry Type | Recovery Target | Configuration Example |
| --- | --- | --- |
| **Connection/consumer recovery** | Return the consumer to listening on the queue after a broker/network interruption. | Listener container `recoveryBackOff`. |
| **Message processing retry** | Re-run the handler when processing a message throws an exception. | Retry interceptor, consumer `RetryTemplate`, retry queue. |
| **Publisher retry** | Re-attempt publishing when a send operation throws an exception. | `RabbitTemplate` retry, service retry, or outbox. |
| **Broker dead-letter/retry routing** | Route failed messages through a DLX, TTL/retry queue, and back. | Queue arguments/policy, DLX/binding. |

Increasing message processing retries does not help a listener recover its connection faster. Conversely, a successful reconnect does not automatically replay failed publish operations.

### 3.3. `RabbitAdmin` Restores Topology

`RabbitAdmin` can re-declare Spring beans representing **exchanges, queues, and bindings** when a new connection is established. Re-declaration is **idempotent when the declared attributes are compatible** with existing resources; it can fail with `PRECONDITION_FAILED - inequivalent arg` if a queue with the same name exists with a different type or arguments.

Key points to keep in mind:

- By default, auto-declaration applies to `Declarable` beans registered in the Spring context, such as `Queue`, `Exchange`, `Binding`, and elements inside `Declarables`. Ad-hoc topology created outside the Spring context is not automatically managed by `RabbitAdmin` for recovery.
- Auto-declaration via `RabbitAdmin` is tied to `CachingConnectionFactory` in **`CacheMode.CHANNEL`** (the default); do not assume the same behavior applies if you switch to `CacheMode.CONNECTION`.
- `durable` queues can survive a broker restart when appropriate persistence and cluster/quorum conditions are met; `exclusive`/`auto-delete` queues may be lost and must be recreated according to their lifecycle.
- If a queue is deleted manually while the Spring bean is still declared, the application can re-declare it; that does **not** restore lost **messages** that were in the queue.
- Auto-declaration does not replace `configure`, `read`, or `write` permissions on the vhost. Missing permissions require fixing ACLs, not increasing retry counts.

## 4. What Does RabbitMQ Java Client Automatic Recovery Do?

When using `com.rabbitmq.client.ConnectionFactory` directly (without Spring AMQP), the Java Client supports two features:

1. **Automatic connection recovery**: when an unexpected connection loss is detected, the client attempts to open a new connection and restore channels along with settings such as `basic.qos`, publisher confirm mode, transaction mode, and listeners.
2. **Automatic topology recovery**: uses topology information previously declared on that connection to re-declare exchanges, queues, and bindings, and to re-register consumers.

Since **RabbitMQ Java Client 4.0**, automatic connection recovery is **enabled** by default; topology recovery is also enabled by default when automatic recovery is enabled. The default network retry interval is **5 seconds**, which can be changed via `setNetworkRecoveryInterval(...)`. This is the default for the **plain Java Client**—it does not mean it is active by default when running Spring AMQP.

Example using the **Java Client directly**, solely to understand the mechanism:

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class RawRabbitMqClient {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);

        // Plain Java Client: explicitly enable both recovery types.
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(10_000); // 10 seconds

        // Initial connection can still throw if the broker is unavailable.
        Connection connection = factory.newConnection();
        try {
            var channel = connection.createChannel();
            channel.exchangeDeclare("demo.events", "direct", true);
            channel.queueDeclare("demo.jobs", true, false, false, null);
            channel.queueBind("demo.jobs", "demo.events", "jobs.created");

            // A real application would keep the connection/consumer long-lived.
            // Do not implement a second parallel consumer recreation loop.
        } finally {
            connection.close();
        }
    }
}
```

The code snippet above illustrates configuration and declaration APIs. It **does not create a long-running consumer**, and closes the connection after the demonstration. When building a real application directly with the Java Client, you must maintain the connection/consumer lifecycle; declarations that need recovery must reside in the connection's topology cache.

### Limitations of Java Client Automatic Recovery

- **Does not automatically retry the initial `newConnection()`** if the broker is not yet ready. The application still has to handle initial connection failures.
- **Does not trigger on channel-level protocol exceptions** (such as declaring a queue with mismatched arguments or publishing to a non-existent exchange, which causes the broker to close the channel). These are usually application errors that must be fixed.
- **Does not recover channels that were explicitly closed or closed due to a channel exception**.
- **Does not buffer publishes while the connection is down**: publishes attempted during an outage may be rejected or written to the socket without reaching the broker.
- **Does not guarantee that unacknowledged messages will not be redelivered**. After recovery, delivery tags on the new channel belong to a different space; the Java Client maps delivery tags during auto-recovery, but stale acks may be ignored, so consumers must tolerate redelivery.
- The topology cache is **per connection** and does not automatically observe changes made by other connections or administrators. Extra care is needed with `auto-delete` queues/exchanges or queue TTLs.

Automatic recovery is **not triggered for every connection closure**: an explicit `close()` call from the application intentionally ends the resource lifecycle.

## 5. Comparing the Two Mechanisms and Choosing Right with Spring AMQP

| Aspect | Spring AMQP Recovery | RabbitMQ Java Client Automatic Recovery |
| --- | --- | --- |
| Application API | `RabbitTemplate`, `@RabbitListener`, `CachingConnectionFactory`, `RabbitAdmin`. | `com.rabbitmq.client.ConnectionFactory`, `Connection`, `Channel`, `Consumer`. |
| Connection/channel | Spring manages resources and creates new ones when needed. | Client attempts to reconnect and restore channels after network errors. |
| Consumer | Listener container coordinates start/restart. | Topology recovery can re-register consumers previously declared on the connection. |
| Topology | `RabbitAdmin` declares Spring `Queue`/`Exchange`/`Binding`/`Declarables` beans. | Client uses the connection's topology cache. |
| Retry policy | `recoveryBackOff` or `recoveryInterval` on the container and connection factory logic. | Java Client `networkRecoveryInterval`/recovery delay handler. |
| Default in standard Spring AMQP | Spring owns recovery. | Spring **disables Java Client automatic recovery**. |
| Best suited for | Standard Spring Boot/Spring AMQP applications. | Applications using the Java Client directly and managing connections/consumers themselves. |

**Practical rule:** once you use Spring AMQP, configure recovery on the **Spring connection factory/listener container** and topology via **RabbitAdmin**. Do not additionally enable `setAutomaticRecoveryEnabled(true)` on the Java Client "for extra safety."

Since version 1.7.1, Spring AMQP disables `amqp-client` automatic recovery by default. When manually constructing a `com.rabbitmq.client.ConnectionFactory` and passing it to `CachingConnectionFactory`, developers should check and explicitly disable this property. According to Spring AMQP documentation, even if Java Client auto-recovery is enabled, Spring often closes the connection that the Java Client just recovered in order to use Spring's own recovery mechanism; this overlap can cause `AutoRecoverConnectionNotCurrentlyOpenException` and unpredictable recovery behavior.

### Why Shouldn't Two Layers Perform Recovery at Once?

Suppose the broker goes down for 10 seconds:

```text
                         Broker is down
                               |
             +-----------------+------------------+
             |                                    |
  Spring container tries to                Java Client waits to
  create new consumer/channel              recover the old connection
             |                                    |
             +--------> two recovery loops <------+
                               |
                Spring may close the connection
                just recovered by Java Client
                               |
                  errors during transition,
                  longer consumer interruption
```

This is the exact risk warned about in the Spring AMQP documentation. Do not write a manual reconnect loop or call `basicConsume(...)` yourself outside the listener container for the same consumer, as doing so can create unexpected duplicate consumers or consumer tag conflicts.

## 6. Sample Configuration for a Spring Boot Application Using Spring AMQP

To run the example, use `spring-boot-starter-amqp` together with a RabbitMQ broker. The resource names below are isolated for testing.

### 6.1. Declaring Exchanges, Queues, and Bindings as Beans

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RecoveryTopology {

    @Bean
    Declarables recoveryDeclarations() {
        DirectExchange exchange =
                new DirectExchange("recovery.events", true, false);
        Queue queue = QueueBuilder.durable("recovery.orders.q").build();

        return new Declarables(
                exchange,
                queue,
                BindingBuilder.bind(queue)
                        .to(exchange).with("orders.created")
        );
    }
}
```

When Spring Boot auto-creates `RabbitAdmin` (the common setup with Spring AMQP and auto-declaration enabled), `RabbitAdmin` manages these `Declarables`. Durable exchanges and queues improve survival across broker restarts; persisting messages also requires **persistent delivery mode** and suitable broker infrastructure. Durability does **not** replace publisher confirms.

### 6.2. Tuning Timeouts and Container Recovery

Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    connection-timeout: 5s
    requested-heartbeat: 20s
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        concurrency: 2
        missing-queues-fatal: false
```

Each parameter serves a distinct purpose:

- `connection-timeout`: timeout for a single connection establishment attempt, not how long the broker is allowed to be down.
- `requested-heartbeat`: negotiates the AMQP heartbeat to help detect dead connections. Network middleboxes, the broker, and schedulers can affect actual detection times.
- `acknowledge-mode: auto`: the container acks **after the listener succeeds**, and rejects/nacks on processing failure according to policy; this is **not** RabbitMQ auto-ack on delivery.
- `prefetch` and `concurrency`: control unacknowledged message count and parallelism; on redelivery, work may repeat, so idempotency is required.
- `missing-queues-fatal: false`: allows `SimpleMessageListenerContainer` to keep attempting recovery in certain cases where a queue is missing. **Do not enable this indiscriminately in production** because it can hide broken topology deployments.

If you need custom recovery backoff for a listener, use a named factory:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
public class RecoveryListenerConfig {

    @Bean("recoveryListenerContainerFactory")
    SimpleRabbitListenerContainerFactory recoveryListenerContainerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setRecoveryBackOff(
                new FixedBackOff(5_000L, FixedBackOff.UNLIMITED_ATTEMPTS));
        factory.setMissingQueuesFatal(false);
        factory.setPrefetchCount(20);
        factory.setConcurrentConsumers(2);
        return factory;
    }
}
```

Do not configure both `recoveryInterval` and `recoveryBackOff` at the same time, as they are mutually exclusive ways to specify the recovery schedule. The example uses a **fixed 5-second interval** for easy observation; it is not optimal for every system. In multi-instance deployments, consider backoff with jitter at layers that support it to avoid a thundering herd of reconnects against the broker after a widespread outage.

### 6.3. Business Listener

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RecoveryOrderListener {

    @RabbitListener(
        queues = "recovery.orders.q",
        containerFactory = "recoveryListenerContainerFactory"
    )
    public void handle(String eventId) {
        // Demo: a real application must persist eventId with a unique constraint
        // in the same transaction as data changes to tolerate redelivery.
        System.out.println("Received event: " + eventId);
    }
}
```

If the connection drops while the listener is processing, the broker may never receive the ack. When the consumer returns, a similar message may be delivered again. Therefore, the code above is only for **observing recovery**, not a complete idempotent business example.

### 6.4. When Providing Your Own RabbitMQ Java Client Factory

Spring Boot usually creates a suitable `CachingConnectionFactory`; you do not need the bean below unless you have special customization requirements. When **explicitly** creating a raw client factory, disable automatic recovery before passing it to Spring:

```java
import com.rabbitmq.client.ConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ExplicitRabbitConnectionConfig {

    @Bean
    CachingConnectionFactory connectionFactory() {
        ConnectionFactory raw = new ConnectionFactory();
        raw.setHost("localhost");
        raw.setPort(5672);

        // Spring AMQP will manage connection/channel recovery itself.
        raw.setAutomaticRecoveryEnabled(false);

        return new CachingConnectionFactory(raw);
    }
}
```

Only use this bean when you want to **replace** the auto-configured connection factory; you must fully configure user, password, vhost, TLS, addresses, and SSL/timeouts for your environment. Do not declare two beans with the same responsibility and assume the framework picks the right one. Do not switch `raw.setAutomaticRecoveryEnabled(true)` in this configuration.

## 7. Recovery Does Not Guarantee Sent Messages Succeeded

Suppose the producer calls:

```java
rabbitTemplate.convertAndSend(
        "recovery.events", "orders.created", "event-1001");
```

Right at the moment the connection drops:

- The message may **not have reached the broker** and the producer gets an exception.
- The broker may **have received it**, but the confirmation never reached the producer.
- The message may have reached the exchange but **could not be routed** to the intended queue.

**Reconnecting cannot distinguish among these three cases and does not automatically replay failed messages.** If the application retries blindly, the same event may be published twice.

To improve reliability, enable publisher confirms and returns:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

In a dedicated example that checks confirmations, we pass a `CorrelationData` tied to the event ID:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public void publishAndCheck(RabbitTemplate rabbitTemplate, String eventId)
        throws Exception {
    CorrelationData correlation = new CorrelationData(eventId);
    rabbitTemplate.convertAndSend(
            "recovery.events", "orders.created", eventId, correlation);

    // Demonstrates waiting synchronously for confirmation with a timeout.
    CorrelationData.Confirm confirm =
            correlation.getFuture().get(5, TimeUnit.SECONDS);

    if (!confirm.isAck() || correlation.getReturned() != null) {
        throw new IllegalStateException(
                "Broker did not confirm publish/route: " + eventId);
    }
}
```

This snippet assumes a Spring AMQP version supporting `CorrelationData.getFuture()` and `getReturned()`, along with the confirms/returns configuration above. A timeout or exception does not prove "the broker definitely did not receive it"; you must handle **unknown outcomes** using idempotent retries and a durable outbox. A publisher confirm verifies that the broker handled the publish according to its guarantee level—it does **not** mean a consumer has finished processing the business operation.

In systems with both a database and RabbitMQ, the **Transactional Outbox** pattern writes business data and the outbound publish record within a single DB transaction, after which a publisher retries sending with confirms. The consumer uses `eventId`/a unique key to avoid duplicate side effects when messages are redelivered or republished.

## 8. Message Delivered but Not Acked: Redelivery After Recovery

In `AcknowledgeMode.AUTO`, Spring AMQP handles the ack after the listener completes normally; in `MANUAL`, the application calls `basicAck`/`basicNack` on the current channel's delivery tag. When the connection is lost:

1. The broker may not have received the ack from the consumer, even though the DB business transaction already committed.
2. Deliveries on the old channel can no longer be safely acked after that channel is lost.
3. RabbitMQ may redeliver the message to the consumer after recovery or to another consumer, with the `redelivered` flag set when appropriate.
4. Consumers must tolerate **at-least-once delivery** and handle duplicates.

Example protection using a unique event ID in PostgreSQL:

```sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(64) NOT NULL,
    event_id      VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentOrderService {
    private final JdbcTemplate jdbc;

    public IdempotentOrderService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void process(String eventId) {
        int claimed = jdbc.update("""
            INSERT INTO consumed_events(consumer_name, event_id)
            VALUES ('order-recovery', ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """, eventId);

        if (claimed == 0) {
            return; // Processing for this event was already committed in an earlier delivery.
        }

        // Place actual business updates here, within the same DB transaction.
        // If SQL operations throw a RuntimeException, the marker rolls back too.
    }
}
```

In a real listener, call `idempotentOrderService.process(eventId)` and let exceptions propagate on DB failure; the container only acks after the transactional service returns successfully. **Do not** manually ack before the DB commits. If there are side effects outside the DB (payments, email), use an idempotency key or a dedicated outbox/workflow because a DB transaction cannot roll back work already completed in an external system.

`redelivered=true` and delivery tags are **not** deduplication keys. A producer may republish a message with a new delivery tag and `redelivered=false`; it is still the same logical event.

## 9. Connection Errors, Channel Errors, and Topology Errors Are Not the Same

| Symptom | Possible Cause | Investigation/Resolution |
| --- | --- | --- |
| `AmqpConnectException`, connection refused, socket reset. | Broker/node unavailable, DNS, firewall, LB, TCP. | Check network/port/endpoint and recovery logs; container retries per policy. |
| Heartbeat timeout, connection drops while broker is still running. | Unstable network, GC pause, heartbeat settings, or middlebox. | Inspect client/broker metrics, GC pause times, network, and negotiated heartbeat. |
| `AutoRecoverConnectionNotCurrentlyOpenException` with Spring AMQP. | Raw Java Client automatic recovery was enabled; app/`RabbitTemplate` interacts with a recovering connection. | Check custom raw factory; let Spring AMQP manage recovery and disable `automaticRecoveryEnabled`. |
| `PRECONDITION_FAILED - inequivalent arg`. | Queue/exchange already exists with different attributes. | Fix topology or run a planned migration; reconnecting cannot alter incompatible attributes. |
| `ACCESS_REFUSED` or authentication failure. | Invalid user/password/vhost/permissions. | Fix credentials/permissions; retrying forever will not solve it. |
| Queue does not exist, consumer does not start. | Not declared, wrong vhost, `RabbitAdmin` unconfigured, or queue deleted. | Check Spring `Declarable` beans, `RabbitAdmin`, `missingQueuesFatal`, and broker UI. |
| Consumer stays down even though connection shows "connected". | Container stopped on fatal error, missing queue, or cancelled. | Inspect listener container state, consumer count, exception logs; check topology/permissions. |
| Publish call succeeds but no message appears. | Wrong exchange/routing/binding or publish not confirmed. | Enable correlated confirms and returns/mandatory; check routing and queues. |
| After restart, message is processed twice. | Old ack lost despite DB commit, or producer retried after lost confirm. | Idempotent consumer, outbox, and logging by event ID. |

**Do not turn every error into an infinite retry loop.** Transient network errors usually recover; misconfigured topology, permissions, queue arguments, or schemas require configuration fixes.

## 10. Repeatable Recovery Test Scenarios

Prepare a local RabbitMQ or integration environment **with no production data**; run the application with the `recovery.events` → `recovery.orders.q` topology and the listener from section 6.

### Test A: Broker Stopped and Restarted

1. Start RabbitMQ and the application; verify `recovery.orders.q` exists and consumers are connected.
2. Send `event-1001` from `RabbitTemplate`; confirm the listener receives the message.
3. Stop the broker using the appropriate tool for your environment (Docker Compose, service manager, or shut down the test RabbitMQ node).
4. Observe Spring AMQP logs: consumer/channel interrupted, connection creation fails, and the container continues recovery attempts according to `recoveryBackOff`.
5. Restart the broker; watch `RabbitAdmin` re-declare topology (if needed) and the container re-register consumers.
6. Send `event-1002` once the broker is stable; the listener must resume working **without calling `basicConsume()` manually**.

Valid conclusion: Spring's recovery mechanism restores message consumption. **Do not conclude** that every message sent while the broker was down is automatically recovered.

### Test B: Publishing While the Broker Is Down

1. Send a message while the broker is unreachable; catch and log the exception from `RabbitTemplate`.
2. With publisher confirms enabled, simulate a connection drop right after publishing and before the confirm returns. The outcome may be **unknown**, as the message may have reached the broker.
3. Persist the unknown-outcome message in the application's durable outbox/retry queue and resend with the same `eventId` once the broker is healthy.
4. Verify the consumer applies business changes only once even if it receives two copies.

### Test C: Connection Loss After DB Commit Before Ack

1. The listener starts a DB transaction and commits processing for `event-1003`.
2. Use fault injection in an integration test to drop the channel/connection before the broker receives the ack.
3. After the consumer returns, the message may be redelivered; verify that the unique constraint prevents duplicate updates.
4. Inspect the `consumed_events` table and business effect counts rather than checking only for a "received" log line.

### Test D: Deleted Queue / Misconfiguration

1. In a test environment, delete a re-declarable queue and observe `RabbitAdmin` re-declaring it.
2. Try creating a queue with the same name but different attributes, or use a user lacking permissions: observe the channel/authorization error and verify that **recovery cannot fix it automatically**.
3. Check the effect of `missingQueuesFatal`; in production, raise clear alerts whenever an essential queue does not exist.

## 11. Observability to Verify Recovery Truly Completed

Useful telemetry sources:

- **Spring logs/events:** errors from `CachingConnectionFactory`, listener container, `RabbitAdmin`; consumer failed/restarted/idle events (depending on container and configuration).
- **RabbitMQ Management UI:** connections, channels, consumer count, queue depth, ready/unacked messages, publish/ack/nack rates.
- **Publisher confirms/returns:** counts of confirm ack/nack, timeouts, unroutable messages, unknown outcomes, and retries.
- **Application metrics:** outbox queue depth, duplicate rate, retry count, publish-to-consume latency, broker-disconnected duration, recovery count.
- **`CachingConnectionFactory.getCacheProperties()`:** channel cache and connection details useful for investigating resource usage.

Logs should include `eventId`/`correlationId` along with queue name, consumer, and broker endpoint for tracing. Do not use `eventId` as a metric label if it causes high cardinality.

Monitor **complete recovery criteria**: a new connection can be opened, required topology is present, consumer counts match expectations, test publishes receive confirms, and consumers can process messages. Seeing a single "connected" line is not enough to declare the system ready for traffic.

## 12. Misconceptions to Avoid

| Claim | Accurate Assessment |
| --- | --- |
| "Java Client auto-recovery is on by default, so Spring AMQP uses it too." | No. Spring AMQP actively manages recovery and typically disables Java Client auto-recovery. |
| "Enabling both Spring recovery and Java auto-recovery makes recovery faster." | Not guaranteed; it can create conflicts and exceptions during recovery. |
| "Once the listener reconnects, every message sent during the outage is re-sent." | False. Publishers need confirms, durable retry/outbox, and unknown-outcome handling. |
| "RabbitAdmin can restore all data in a deleted queue." | False. RabbitAdmin declares resources; it cannot recreate lost messages. |
| "Any connection drop triggers Java Client automatic recovery." | Not for initial connection failures, channel-level exceptions, or explicit connection closes. |
| "Incompatible queue argument errors can be fixed by retry reconnects." | No. You must fix the topology or perform a migration. |
| "After recovery, old delivery tags can still be safely acked." | Do not rely on this. Delivery tags belong to a channel, and consumers must tolerate redelivery. |
| "Publisher confirms mean the consumer has finished processing." | No. Confirms reflect broker handling of the publish; consumer ack is a separate step. |

## 13. Self-Check Questions

1. Why does a Spring Boot application using `@RabbitListener` normally **not need** `com.rabbitmq.client.ConnectionFactory.setAutomaticRecoveryEnabled(true)` enabled?
2. How do `RabbitAdmin` and the listener container recover **different resources**?
3. The broker stops right after a producer calls `convertAndSend(...)` but before confirmation. Why can't the publish outcome be determined reliably from reconnect alone?
4. Does Java Client automatic recovery automatically retry a failed initial `newConnection()`? Does it fix `PRECONDITION_FAILED` caused by mismatched queue arguments?
5. A message succeeds in the DB, then the connection drops before ack. How do you prevent duplicate side effects after recovery?
6. Why shouldn't a message-processing `RetryTemplate` be used as a substitute for container `recoveryBackOff`?
7. Why can an `auto-delete` queue disappear after a broker/consumer disconnect and need to be re-declared?

**Suggested answers:**

- (1) Spring has its own recovery mechanism via `CachingConnectionFactory` and the listener container; running both mechanisms can conflict.
- (2) `RabbitAdmin` declares exchanges/queues/bindings; the container restarts consumer activity.
- (3) The message might have been received by the broker without the confirm returning, or it might never have reached the broker.
- (4) No; initial connection failures and channel protocol errors are not automatically resolved by Java Client automatic recovery.
- (5) Use an `eventId`/unique constraint within a DB transaction, and accept at-least-once redelivery.
- (6) Message retry handles business/processing errors, whereas `recoveryBackOff` restarts the consumer after operational/connection errors.
- (7) An `auto-delete` queue can be deleted by the broker when its last consumer is cancelled or disconnected; `Declarable` beans and `RabbitAdmin` can help re-declare it when properly configured.

## 14. Summary

**Spring AMQP recovery** covers connection/channel recovery, consumer restarts via the listener container, and topology re-declaration via `RabbitAdmin`. **RabbitMQ Java Client automatic recovery** is a separate mechanism—useful when managing `Connection`/`Channel`/`Consumer` directly, but it should not be layered on top of standard Spring AMQP.

Connection recovery is only one part of **end-to-end reliability**. When network errors occur, producers need publisher confirms/returns and durable persistence of outbound requests; consumers must ack after processing and tolerate redelivery through idempotency, transactions, and appropriate DLQ/retry strategies. A system is only truly recovered when topology, consumers, and the message pipeline are all running stably again.

## References

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory` and the **RabbitMQ Automatic Connection/Topology Recovery** section explaining why Spring disables Java Client auto-recovery.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): reconnecting, `RabbitAdmin`, and re-declaration behavior.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `recoveryBackOff`, `recoveryInterval`, `missingQueuesFatal`, ack, prefetch.
- [Spring AMQP — AmqpTemplate: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms/returns with `RabbitTemplate`.
- [RabbitMQ — Java Client API Guide: Automatic Recovery from Network Failures](https://www.rabbitmq.com/client-libraries/java-api-guide#automatic-recovery-from-network-failures): connection/topology recovery, limitations, and manual acknowledgment.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): differences between consumer ack and publisher confirm, redelivery, and reliability.
