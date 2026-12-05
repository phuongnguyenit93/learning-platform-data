# Consumer Recovery After a Broker or Node Restart

When RabbitMQ stops briefly for maintenance, a node restarts, or the network between Spring Boot and the broker drops, a `@RabbitListener` consumer can lose its connection, channel, and active subscription. Once RabbitMQ comes back online, the system must open a new connection, re-register consumers, and verify that queues still exist. Meanwhile, the application must handle the possibility that a message was already processed while its ACK was never recorded by the broker.

This lesson belongs to the **Connection Recovery** chapter of the **SPRING_AMQP** module. It brings together `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, consumer acknowledgments, retries, dead-lettering, and system observability to build reliable asynchronous flows.

**Key distinction:** *connection recovery* restores consumer consumption, *queue/message durability* determines whether data survives failures, and *idempotency* protects business state when messages are redelivered. None of these replaces the other two.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what happens to connections, channels, consumers, and unacked messages when the broker disconnects.
2. Distinguish the responsibilities of `CachingConnectionFactory`, listener containers, and `RabbitAdmin`.
3. Configure SMLC with `recoveryInterval` or `recoveryBackOff`; understand how this differs from DMLC's `monitorInterval`.
4. Separate broker unavailability from missing queues, bad permissions, or conflicting queue attributes.
5. Identify the roles of durable queues, persistent messages, publisher confirms, and quorum queues across node restarts.
6. Monitor consumer events, queue depth, consumer counts, and recovery times.
7. Test broker restarts, redelivery, and idempotent consumers without restarting the JVM.

## 2. Connection and Consumer Lifecycle

A typical Spring AMQP application involves the following layers:

```mermaid
flowchart LR
  APP["Spring Boot application"] --> CF["CachingConnectionFactory"]
  CF --> CONN["AMQP connection"]
  CONN --> CH["Channel"]
  CH --> L["SMLC or DMLC"]
  L --> LIST["@RabbitListener"]
  CH --> RMQ["RabbitMQ queue"]
  APP --> ADM["RabbitAdmin"]
  ADM --> TOPO["Exchange / queue / binding"]
  TOPO --> RMQ
```

| Component | Normal Operation | On Connection Loss |
| --- | --- | --- |
| `CachingConnectionFactory` | Provides/caches connections and channels. | Discards broken connections/channels; creates fresh resources when needed. |
| `SimpleMessageListenerContainer` (SMLC) | Manages consumers and invokes listeners on container threads. | Detects failed consumers and attempts to start new consumers per recovery policy. |
| `DirectMessageListenerContainer` (DMLC) | Manages per-queue consumers, dispatching on RabbitMQ client threads. | Detects failed consumers via periodic monitoring and re-registers them. |
| `RabbitAdmin` | Declares application-managed queues, exchanges, and bindings. | Can re-declare topology when a new connection is established. |
| RabbitMQ | Maintains topology, messages, and delivery state. | Recovers durably stored data per queue/message type and replication config. |
| Business listener | Executes business logic; completes or throws an exception. | May receive previously processed messages if an ACK was lost. |

There are three distinct tasks:

- **Connection recovery:** restoring the AMQP transport path to the broker.
- **Consumer recovery:** opening channels and registering new consumers to resume receiving messages.
- **Topology declaration:** ensuring required exchanges, queues, and bindings are present.

```mermaid
sequenceDiagram
  participant C as Spring consumer
  participant F as CachingConnectionFactory
  participant B as RabbitMQ
  participant A as RabbitAdmin
  C->>F: Request channel to consume
  F->>B: Open connection/channel
  B-->>C: Deliver E-101, unacked
  Note over B: Broker stops or network drops
  B--xF: Connection lost
  Note over C: Container detects consumer failure
  Note over B: Broker/node comes back up
  F->>B: Create new connection/channel
  A->>B: Re-declare managed objects
  C->>B: Register new consumer
  B-->>C: Deliveries resume, possibly E-101
  C->>B: ACK after safe processing
```

This diagram illustrates the responsibilities involved; exact timing varies depending on the listener container, `RabbitAdmin`, broker state, and queue type. A listener resuming operation does not prove every message was preserved.

## 3. How Does Spring AMQP Recover Connections?

The RabbitMQ Java client has its own `automaticRecoveryEnabled` and topology recovery features. However, Spring AMQP has its own connection/channel/consumer recovery mechanisms. When using `CachingConnectionFactory`, Spring AMQP typically **disables the client's automatic recovery** so two layers do not compete to recover the same connections and channels.

```text
Spring AMQP:
  CachingConnectionFactory -> manages connections and channels
  SMLC or DMLC           -> manages consumers and restarts
  RabbitAdmin              -> re-declares topology it manages
```

Therefore, you do not need to enable recovery on `com.rabbitmq.client.ConnectionFactory` to recover `@RabbitListener`. Overlapping recovery configs can cause unpredictable behavior and will not fix missing queues or malformed payloads.

**Never keep old channels or deliveryTags:** once a connection closes, old channels are unusable. A `deliveryTag` is valid only on the channel that received that delivery. Calling ACK with an old tag on a new channel can trigger an `unknown delivery tag` protocol error.

### Asynchronous Listeners vs. Synchronous RabbitTemplate

When a consumer loses its connection, the listener container generally attempts to re-register if the error is **non-fatal**. By contrast, a `RabbitTemplate.convertAndSend(...)` call executed while the broker is down can throw `AmqpException`. The framework does not silently buffer and resend failed publishes once the connection returns. Producers must implement explicit retry, unknown-outcome handling, and publisher confirms.

Business errors while a listener is connected (such as invalid JSON or a DB constraint rejection) are **message processing failures**, not connection recovery incidents. Handle those with bounded retries, rejection, DLX/DLQ, or quarantine.

## 4. SMLC: recoveryInterval and recoveryBackOff

**`SimpleMessageListenerContainer`** attempts to recreate consumers after connection loss or non-fatal startup failures. Key properties:

| Property | Meaning |
| --- | --- |
| `recoveryInterval` | Pause between consumer recovery attempts in ms; default is typically **5,000 ms**. |
| `recoveryBackOff` | Backoff policy for attempts; default is usually unlimited `FixedBackOff` at ~5 seconds. |
| `missingQueuesFatal` | Whether all listener queues missing is treated as fatal; SMLC defaults to **true**. |
| `possibleAuthenticationFailureFatal` | Controls behavior on certain startup authentication errors; SMLC defaults to **true**. |
| `autoStartup` | Determines whether the container starts automatically with `ApplicationContext` or manually. |

**`recoveryInterval` and `recoveryBackOff` are mutually exclusive alternatives** and should not both be configured.

If the broker is not yet running when the application starts, SMLC can keep trying to connect under non-fatal recovery. Once the broker starts, it registers consumers without restarting the application. However, if the broker is up while the queue **does not exist**, behavior depends on `missingQueuesFatal`.

### 4.1 Illustrative SMLC Factory

Assuming Spring Boot already provides a `ConnectionFactory` alongside `spring-boot-starter-amqp`:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ResilientSimpleConfig {

    @Bean
    SimpleRabbitListenerContainerFactory resilientSimpleFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // On non-fatal consumer errors, retry roughly every 5 seconds.
        factory.setRecoveryInterval(5_000L);

        // Choose false only if queues are provisioned late
        // and the system intentionally waits for them to appear.
        factory.setMissingQueuesFatal(false);

        // Message processing errors: reject without requeue by default.
        // Dead-letter topology must be declared to retain failed messages.
        factory.setDefaultRequeueRejected(false);

        return factory;
    }
}
```

Key notes:

- `setRecoveryInterval(5_000L)` is neither a maximum reconnect timeout nor a guarantee that consumers return in 5 seconds. It only governs retry pacing.
- `setMissingQueuesFatal(false)` does **not create queues automatically**. You need `RabbitAdmin` or external provisioning for the exact queue names.
- `setDefaultRequeueRejected(false)` applies to **listener processing errors**; it **does not stop** the broker from redelivering unacked deliveries if the connection drops unexpectedly.
- If transient business errors occur, configure a separate retry policy with backoff and an attempt cap before dead-lettering instead of rejecting immediately.

### 4.2 Using Exponential Backoff

You can replace `setRecoveryInterval(...)` with a `BackOff`:

```java
import org.springframework.util.backoff.ExponentialBackOff;

ExponentialBackOff backOff = new ExponentialBackOff();
backOff.setInitialInterval(1_000L);
backOff.setMultiplier(2.0);
backOff.setMaxInterval(30_000L);

// Call instead of setRecoveryInterval:
factory.setRecoveryBackOff(backOff);
```

This snippet belongs inside factory configuration. `ExponentialBackOff` does not add **jitter** automatically. When many pods attempt to reconnect after an outage, consider jittered retries or system-level rate limits to reduce synchronized connection bursts.

## 5. DMLC: monitorInterval Differs from recoveryInterval

**`DirectMessageListenerContainer`** manages consumers per queue and uses a monitoring task to detect and re-register failed consumers. Its primary option is `monitorInterval`, typically **10 seconds** by default (adjustable via configuration).

| Factor | SMLC | DMLC |
| --- | --- | --- |
| Consumer check mechanism | Restart loop driven by `recoveryInterval`/`recoveryBackOff`. | Consumer monitor task scheduled every `monitorInterval`. |
| Consumer sizing | `concurrentConsumers` and optional `maxConcurrentConsumers`. | `consumersPerQueue` per queue. |
| Default `missingQueuesFatal` | **true**. | **false**. |
| Thread invoking listener | SMLC container threads. | RabbitMQ Java client dispatch threads. |
| Restart event | Emits `AsyncConsumerRestartedEvent`. | Emits consumer failure/consume OK events; does not use SMLC's restart event. |

An **alternative** DMLC factory to the one in section 4:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ResilientDirectConfig {

    @Bean
    DirectRabbitListenerContainerFactory resilientDirectFactory(
            ConnectionFactory connectionFactory) {

        var factory = new DirectRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConsumersPerQueue(2);
        factory.setMonitorInterval(10_000L);
        factory.setPrefetchCount(10);
        factory.setMissingQueuesFatal(false);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

When testing, enable only one listener on the queue to compare the two containers cleanly. DMLC also depends on the **RabbitMQ client's dispatch executor**; even after consumers re-register, too few threads or slow downstream calls can still bottleneck throughput.

**Do not apply SMLC patterns directly to DMLC:** DMLC does not scale min/max concurrent consumers based on active/idle load, nor does it use `recoveryInterval` as its primary monitoring mechanism like SMLC.

## 6. RabbitAdmin: Re-Declaring Exchanges, Queues, and Bindings

A restarted listener cannot read from a queue that does not exist on the broker. `RabbitAdmin` declares AMQP objects managed as Spring beans. Declarations typically run lazily when a connection is established; managed declarables can be re-declared after connection failures.

Example topology declaration with DLX:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.rabbit.annotation.EnableRabbit;

@Configuration
@EnableRabbit
public class InventoryTopology {
    public static final String WORK_X = "inventory.events.x";
    public static final String WORK_Q = "inventory.reserve.q";
    public static final String WORK_KEY = "inventory.reserve";
    public static final String DEAD_X = "inventory.dead.x";
    public static final String DEAD_Q = "inventory.dead.q";
    public static final String DEAD_KEY = "inventory.failed";

    @Bean
    DirectExchange workExchange() {
        return new DirectExchange(WORK_X);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DEAD_X);
    }

    @Bean
    Queue workQueue() {
        return QueueBuilder.durable(WORK_Q)
                .deadLetterExchange(DEAD_X)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    Queue deadQueue() {
        return QueueBuilder.durable(DEAD_Q).build();
    }

    @Bean
    Binding workBinding(
            @Qualifier("workQueue") Queue queue,
            @Qualifier("workExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(WORK_KEY);
    }

    @Bean
    Binding deadBinding(
            @Qualifier("deadQueue") Queue queue,
            @Qualifier("deadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(DEAD_KEY);
    }
}
```

With Spring Boot AMQP auto-configuration, a `RabbitAdmin` bean is usually already created to auto-declare these beans. In manual Spring configurations, you may need:

```java
// Declare only if the application does not already have a suitable RabbitAdmin.
@Bean
RabbitAdmin rabbitAdmin(ConnectionFactory connectionFactory) {
    return new RabbitAdmin(connectionFactory);
}
```

This assumes imports for `org.springframework.amqp.rabbit.core.RabbitAdmin`, `org.springframework.amqp.rabbit.connection.ConnectionFactory`, and `@Bean`.

### Limitations of Auto-Declaration

- By default, admin only manages **objects declared as beans/declarables** under its policy. Queues created via ad-hoc runtime calls are not automatically guaranteed to be re-declared.
- `RabbitAdmin` auto-declaration by default relies on `CachingConnectionFactory` in **cache mode CHANNEL**; do not assume identical behavior if you switch to `CONNECTION`.
- With multiple admins and conditional declarations, ensure each admin is wired to the right queues, exchanges, and bindings.
- If the broker already holds a queue with the same name but different settings such as `durable`, `x-queue-type`, or immutable arguments, declaration fails with `PRECONDITION_FAILED`. Reconnect retries will not resolve that mismatch.
- Deleting and re-declaring a queue creates a **brand-new empty queue**; `RabbitAdmin` **cannot recover lost messages** from the deleted queue.

## 7. Preserving Messages Across Restarts: Durable, Persistent, Confirms, and Quorum

A system with flawless consumer reconnects can still lose messages if queues or deliveries are not configured durably.

| Feature | What Is Protected? | Limitation |
| --- | --- | --- |
| **Durable queue** | Queue metadata survives node restarts per storage design. | Transient messages can still be lost. |
| **Persistent message** | Instructs the broker to persist the message per delivery mode. | Persistent messages on a durable queue alone do not close all loss windows without tracking confirms. |
| **Publisher confirms** | Signals to the producer that the broker assumed responsibility for the publish per queue guarantees. | Confirms can be lost in transit; resending can create duplicates. |
| **Quorum queue** | Replicated across multiple replicas with leader election. | Requires active quorum/replicas; does not survive total cluster loss automatically. |
| **Consumer ACK** | Tells the broker the consumer accepted processing responsibility. | ACK and DB COMMIT are not atomic; lost ACKs can cause redelivery. |

Publishing persistent messages with `RabbitTemplate`:

```java
import org.springframework.amqp.core.MessageDeliveryMode;

// rabbitTemplate is configured by Spring Boot/Spring AMQP.
rabbitTemplate.convertAndSend(
    InventoryTopology.WORK_X,
    InventoryTopology.WORK_KEY,
    jsonPayload,
    message -> {
        message.getMessageProperties()
            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        return message;
    }
);
```

**Note:** default converters/templates may already set persistent delivery mode, but the example sets it explicitly to highlight the requirement. Publishers should enable confirms, inspect unroutable returns where needed, and apply a retry strategy for uncertain outcomes. When retrying **the same logical event**, keep `eventId` stable so consumers can deduplicate.

### Restarting a Single Node in a Cluster

Distinguish two scenarios:

1. **Client connected directly to the stopped node:** the TCP connection drops. Spring must reconnect to another live endpoint, requiring a proper list of broker addresses or load balancer.
2. **Client connected to a healthy node while a quorum queue's leader on another node dies:** RabbitMQ can elect a new leader and briefly pause deliveries. If the client's connection remains intact, consumers **do not necessarily** need to reconnect; the broker resumes delivery once the quorum queue recovers.

Classic queues are not replicated as quorum queues merely because a cluster has multiple nodes. Exclusive queues are bound to their owning connection and disappear when that connection drops. Non-durable queues are not guaranteed to survive node restarts; `auto-delete` queues disappear when deletion conditions are met. These queues may be recreated, but lost messages do not return automatically.

## 8. Unacked Messages Can Be Redelivered

When a channel or connection closes unexpectedly, RabbitMQ can requeue **unacked** deliveries. After consumer recovery, an older event can arrive again:

```text
t1 broker -> consumer: E-101 (unacked)
t2 consumer: UPDATE database; COMMIT succeeds
t3 connection lost before ACK reaches broker
t4 broker recovers; Spring re-registers consumer
t5 broker -> consumer: E-101 again
t6 if business logic is not idempotent: database gets UPDATED a second time
```

| Failure Point | DB Committed? | Broker Received ACK? | Safe Behavior |
| --- | --- | --- | --- |
| Before processing | No | No | Redelivered and processed as new. |
| Mid-processing before DB commit | No | No | Transaction rolls back; reprocessed on redelivery. |
| **After COMMIT, before ACK** | **Yes** | **No** | Redelivered, but idempotency prevents applying changes twice. |
| After broker receives ACK | Yes | Yes | Broker does not redeliver that delivery; producer retries may still emit duplicates. |

The `redelivered=true` flag only indicates the broker previously attempted delivery; it does not prove whether business effects occurred. `deliveryTag` is channel-scoped, cannot serve as a business ID, and cannot be reused on a new channel.

With `AcknowledgeMode.NONE`, the broker treats a message as ACKed immediately upon dispatch (auto-ack); if the process dies before saving data, messages can be lost. With `AcknowledgeMode.AUTO`, the container ACKs after the listener completes normally, while exceptions follow error-handler and requeue/reject policies. With `MANUAL`, the application must ACK/NACK on the exact channel and delivery tag of the current delivery.

## 9. Idempotent Listeners for Safety Across Reconnects

Example ensuring each `eventId` is processed at most once in PostgreSQL. A single transaction must both record the marker and apply the business update; never commit the marker before the business update.

Schema:

```sql
CREATE TABLE inventory (
    sku            TEXT PRIMARY KEY,
    reserved_units BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id      TEXT NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

INSERT INTO inventory(sku, reserved_units)
VALUES ('SKU-42', 0);
```

Payload:

```json
{
  "eventId": "E-101",
  "sku": "SKU-42",
  "units": 3
}
```

Business service:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ReservationEvent(String eventId, String sku, long units) {}

@Service
public class InventoryService {
    private static final String CONSUMER = "inventory-reserver";
    private final JdbcTemplate jdbc;

    public InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(ReservationEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.sku() == null || event.sku().isBlank()
                || event.units() <= 0) {
            throw new IllegalArgumentException("Invalid event");
        }

        int claimed = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, event.eventId()
        );

        if (claimed == 0) {
            return; // Already processed this event ID; skip incrementing a second time.
        }

        int rows = jdbc.update(
            """
            UPDATE inventory
            SET reserved_units = reserved_units + ?
            WHERE sku = ?
            """,
            event.units(), event.sku()
        );
        if (rows != 1) {
            // Entire transaction rolls back, including the inserted marker.
            throw new IllegalStateException(
                "Unknown SKU: " + event.sku());
        }
    }
}
```

Listener using `resilientSimpleFactory` from section 4:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class InventoryListener {
    private final ObjectMapper mapper;
    private final InventoryService service;

    public InventoryListener(ObjectMapper mapper, InventoryService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
        queues = InventoryTopology.WORK_Q,
        containerFactory = "resilientSimpleFactory")
    public void onEvent(Message message) throws Exception {
        ReservationEvent event = mapper.readValue(
            message.getBody(), ReservationEvent.class
        );
        service.applyOnce(event);
        // AUTO ACK fires after listener exits normally,
        // by which point the service's DB transaction has committed.
    }
}
```

This is an illustrative example; the application requires `spring-boot-starter-jdbc`, the PostgreSQL driver, Jackson, and the declared RabbitMQ topology. The `ReservationEvent` record can reside in the same package as the service/listener or in its own Java file in a full project.

**If DB commits and ACK is lost**, the broker can redeliver event E-101; the unique constraint makes `claimed=0` and prevents adding `reserved_units` a second time. If the DB update fails before COMMIT, the transaction rolls back the marker so redelivery still gets processed.

This example only deduplicates by event ID without checking for identical IDs carrying different payloads. In production, store a fingerprint/immutable fields and treat collisions as data errors. For side effects outside the DB (HTTP calls, payments, publishing messages), use target-side idempotency keys, an outbox, or appropriate recovery protocols.

## 10. When the Broker Connects but Consumers Still Fail

| Error or Symptom | Possible Explanation | What to Check |
| --- | --- | --- |
| `Connection refused`, handshake timeout | Broker/port/DNS/TLS not ready. | Endpoint, listener recovery, network, firewall. |
| `ACCESS_REFUSED` | Wrong password, vhost, or permissions. | User/vhost config and configure/read/write permissions. |
| `NOT_FOUND - no queue` | Queue not provisioned or deleted. | Queue name, `RabbitAdmin`, `missingQueuesFatal`, auto-delete lifecycle. |
| `PRECONDITION_FAILED` | Queue exists with different arguments/durability/type. | Topology migration and policies; retries cannot fix mismatches. |
| `RESOURCE_LOCKED` | Competing for an exclusive queue owned by another connection. | Exclusive queue design, replica count. |
| Queue has backlog but consumer count = 0 | Container failed to start or hit a fatal error. | Spring consumer events, logs, startup status. |
| Consumer count > 0 but business throughput = 0 | Prefetch/unacked saturation, slow downstream, or handler errors. | Queue ready/unacked counts, DB pool, listener latency. |

### Missing Queues Fatal vs. Broker Downtime

SMLC defaults `missingQueuesFatal=true` when all configured queues are missing. In DMLC, the default is typically `false`. Setting it to false can make sense when queues are provisioned late, but never use it to hide misspelled queue names. An application can look healthy at the JVM level while **zero consumers are receiving messages**.

`mismatchedQueuesFatal` checks for mismatched queue attributes and is not identical to missing queues. When `RabbitAdmin` lacks declaration permissions or a queue's arguments changed externally, fix the config/operations—increasing reconnect frequency will not resolve it.

## 11. Tracking Recovery via Spring Events

Spring AMQP publishes application events for consumer lifecycles. You can log the reason, `fatal` flag, and restart occurrences:

```java
import org.springframework.amqp.rabbit.listener.AsyncConsumerRestartedEvent;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ConsumerRecoveryEvents {

    @EventListener
    public void onConsumerFailed(ListenerContainerConsumerFailedEvent event) {
        System.err.printf(
            "consumer failure: reason=%s, fatal=%s, cause=%s%n",
            event.getReason(),
            event.isFatal(),
            event.getThrowable()
        );
    }

    @EventListener
    public void onConsumerRestarted(AsyncConsumerRestartedEvent event) {
        // Consumer restart event emitted by SMLC.
        System.out.println("SMLC consumer restarted");
    }
}
```

Beyond `ListenerContainerConsumerFailedEvent`, you can observe:

| Event | Meaning |
| --- | --- |
| `AsyncConsumerStartedEvent` | A new consumer started. |
| `AsyncConsumerRestartedEvent` | SMLC restarted a consumer after failure. |
| `ConsumeOkEvent` | Broker confirmed consumer registration, including queue and consumer tag. |
| `MissingQueueEvent` | A missing queue was detected. |
| `ListenerContainerIdleEvent` | Listener stayed idle past threshold; does not prove broker failure. |

If a container runs multiple consumers, a single broad connection failure can emit multiple failure events. **Do not** count failure events as the number of broker restarts.

Metrics to monitor: connection count, consumer count per queue, ready/unacked messages, redeliveries, NACK/DLQ counts, committed business throughput, time from failure to next consumed message, duplicates blocked by idempotency, publisher confirms/returns, and fatal error counts.

### Liveness and Readiness

Liveness should answer whether the JVM application is still alive. Readiness should answer whether the instance can serve RabbitMQ-backed workloads. Never let a brief broker blip cause orchestrators to repeatedly kill and restart JVMs, amplifying connection load while the broker recovers. A health check inspecting only an HTTP port does not verify `@RabbitListener` is subscribed to its queue. For background consumer services, set dedicated alerts when the broker is healthy yet critical queues show consumer count = 0.

Heartbeats and connection timeouts help detect dead TCP connections; they do not replace consumer recovery. Choose parameters matching your actual network to avoid false timeouts or sluggish outage detection.

## 12. Hands-On: Stop/Start RabbitMQ and Verify Self-Recovery

Test against a dedicated broker or virtual host—never restart production. Keep RabbitMQ's data volume if you want to test persistent messages across restarts.

### Step 1. Normal Operation

- Start the broker and application.
- Verify `inventory.reserve.q` exists, has the expected binding, and has active consumers.
- Publish E-101; check `reserved_units=3` and one marker row in `processed_events`.
- Note queue ready/unacked counts and consumer counts before injecting failure.

### Step 2. Stop the Broker

If using Docker Compose with a service named `rabbitmq`:

```bash
docker compose ps rabbitmq
docker compose stop rabbitmq
```

While the broker is down, Spring emits failure events and retries consumer recovery. Synchronous `RabbitTemplate` calls may throw `AmqpException`. Do not assume messages sent during this window reached the broker without matching confirms.

### Step 3. Restart and Observe

```bash
docker compose start rabbitmq
```

Confirm the broker is ready, the connection returns, `RabbitAdmin` declares required objects, and consumer counts recover. Publish another event E-102 and confirm the listener processes it **without restarting the Spring Boot JVM**.

### Step 4. Simulate a Lost ACK

In a dedicated test harness, configure manual ACK and intentionally close the connection **after DB COMMIT but before ACK**. After recovery, the broker may redeliver E-101. Verify `reserved_units` does **not** increment again because the `eventId` marker already exists.

| Crash Timing | Expected Outcome |
| --- | --- |
| Before transaction COMMIT | Data rolls back; message may be redelivered for processing. |
| After COMMIT, before ACK | Message may be redelivered, but idempotency protects DB from double updates. |
| After broker receives ACK | Broker does not redeliver that delivery; duplicate events can still arrive from producer retries. |
| Transient queue wiped by restart | Old messages are not guaranteed; use durable/persistent configs if durability is required. |

Never leave deliberate ACK-dropping code in a real application.

### Step 5. Compare SMLC vs. DMLC

Run the same listener while swapping container factories:

- SMLC: `recoveryInterval=5_000ms`, observe failure/restarted events.
- DMLC: `monitorInterval=10_000ms`, observe failure/consume OK events.
- Compare timestamps for broker readiness, queue availability, and first successful message processing.

**Do not conclude** that recovery always takes exactly 5 or 10 seconds. Retry pacing, TCP connections, declarations, and thread scheduling all contribute.

### Step 6. Test a Multi-Node Cluster

If you have a test cluster with quorum queues, stop a single node:

- For clients connected directly to the stopped node, Spring must reconnect to another healthy endpoint; therefore provide a broker address list or health-checked load balancer.
- For clients connected to a healthy node when a quorum leader dies, RabbitMQ elects a new leader and pauses delivery briefly; clients do not necessarily disconnect.
- Check replica counts, quorum status, queue types, and confirms; a multi-node cluster does not automatically make every queue replicated.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling RabbitMQ Java client auto-recovery alongside Spring and treating it as the sole fix. | Easily creates two overlapping recovery layers. | Rely on Spring AMQP's recovery lifecycle. |
| Holding old channels/delivery tags to ACK after reconnect. | Closes channel or triggers unknown delivery tag. | ACK on the current channel/tag; prefer AUTO when suitable. |
| Increasing `recoveryInterval` to fix a misspelled queue name. | Queue remains missing. | Fix topology and admin declarations. |
| Setting `missingQueuesFatal=false` with no alerting. | JVM runs while consumers never subscribe. | Monitor consumer counts and queue readiness. |
| Declaring a durable queue and assuming messages can never be lost. | Transient messages, missing confirms, or non-replicated queues still carry risk. | Use persistent delivery, confirms, and proper replication. |
| Using exclusive/auto-delete queues to retain long-lived data. | Queues vanish when connections drop. | Use durable, non-exclusive queues with proper contracts. |
| Confusing business errors with broker failures. | Infinitely retries a permanently bad message. | Separate consumer reconnect from business retry/DLQ. |
| No deduplication after DB COMMIT. | Redeliveries repeat side effects. | Use stable eventIds, unique constraints/inbox, and transactions. |
| Checking only Actuator HTTP health. | Fails to notice stopped listeners or consumer count = 0. | Monitor consumer-level health. |
| Broker is up, but client endpoint points only to the dead node. | Cannot reconnect across the cluster. | Use multiple addresses or health-checked load balancers. |

## 14. Key Takeaways

- **Spring AMQP** manages connection/channel and consumer recovery; `RabbitAdmin` manages declared topology.
- **SMLC** uses `recoveryInterval` or `recoveryBackOff`, while **DMLC** monitors consumers via `monitorInterval`; they do not run the same algorithm.
- **Broker downtime, missing queues, and permission/topology errors** are distinct failure classes. Never use retries to mask misconfiguration.
- **Durable queues, persistent messages, publisher confirms, and quorum queues** govern data protection; consumer reconnects alone never recover lost messages.
- **Unacked messages can be redelivered after reconnect**. Handle them with idempotency and well-timed ACKs.
- Always **verify consumers are processing messages again**, rather than just spotting a new connection in logs.

## References

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, automatic recovery, and auto-declaration.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): listener restarts, synchronous publish failures, and `RabbitAdmin`.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `recoveryInterval`, `recoveryBackOff`, `monitorInterval`, `missingQueuesFatal`.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): failure/restart/consume events.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): declaring queues, exchanges, bindings, and `RabbitAdmin`.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network/node failures, HA, data safety, and redelivery.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACKs, producer confirms, and confirmation loss windows.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): durability, exclusive queues, and queue types.
