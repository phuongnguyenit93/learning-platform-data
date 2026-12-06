# Spring-Managed Connection Recovery and Avoiding Overlapping Recovery Mechanisms

> **Chapter:** Reliability in Spring  
> **Scope:** RabbitMQ AMQP 0-9-1, Spring AMQP/Spring Boot, `CachingConnectionFactory`, `RabbitAdmin`, `@RabbitListener`, and the RabbitMQ Java client.

## 1. Why Understanding Connection Recovery Matters

An order-processing application publishes `order.created` events to RabbitMQ and receives messages via `@RabbitListener`. When the broker restarts or the network between app and broker drops for 20 seconds, old TCP connections and channels become unusable. The application must:

1. Detect invalidated connections and channels.
2. Establish a valid connection and channels once the broker is back online.
3. Re-register consumers to resume reading from queues.
4. Restore exchanges, queues, and bindings **owned by the application**, if they actually disappeared and redeclaration is permitted.
5. Determine the fate of messages sent or received immediately before the outage.

Spring AMQP has its own recovery mechanism. The RabbitMQ Java client also provides `automaticRecoveryEnabled` and `topologyRecoveryEnabled`. Enabling both simultaneously without clear ownership causes two mechanisms to act on the same stale connection asynchronously, complicating diagnostics and lengthening recovery times.

**Learning Objectives:**

- Explain the distinct responsibilities of `CachingConnectionFactory`, listener containers, `RabbitAdmin`, and the RabbitMQ Java client.
- Explain why Spring normally **disables the Java client's automatic recovery** and when a separate connection factory is warranted.
- Configure `recoveryInterval` or `recoveryBackOff` sensibly without confusing them with message retries.
- Understand which topology objects `RabbitAdmin` redeclares and the limits of auto-delete/exclusive queues.
- Write Java/Spring Boot examples and verify consumer restarts, publisher confirms, redelivery, and idempotency.
- Distinguish transient outages (network drops, broker restarts) from configuration errors that reconnects cannot fix.

## 2. Four Layers Often Lumped Together as "Recovery"

| Layer | Managing Component | What Does It Recover? | What Does It NOT Automatically Guarantee? |
| --- | --- | --- | --- |
| Connection and channels | Spring AMQP `CachingConnectionFactory` | Opens/provides a new connection and valid channels once operational again | Does not reliably replay messages published right at disconnect time |
| Consumer lifecycle | `SimpleMessageListenerContainer` or `DirectMessageListenerContainer` | Recreates consumers, issues `basic.consume`, resumes listening | Does not know whether business work completed when an ACK was lost |
| Topology | `RabbitAdmin` | Declares queues/exchanges/bindings configured for that admin on new connections | Does not recreate **every** queue that ever existed or restore lost messages |
| Pure RabbitMQ Java client | `com.rabbitmq.client.ConnectionFactory` with automatic recovery | Monitors/reconnects connections, channels, and optionally topology/consumers per its own cache | Lacks full awareness of Spring bean and listener lifecycles |

Beyond these four layers sit **message retries**, **publisher confirms**, **consumer acknowledgements**, **dead-letter/requeue**, and **quorum queue replication**. Each serves a distinct purpose and must be chosen separately.

```mermaid
flowchart LR
    A["Spring Boot App"] --> B["RabbitTemplate / @RabbitListener"]
    B --> C["CachingConnectionFactory"]
    B --> D["Listener container"]
    E["RabbitAdmin"] -->|"ConnectionListener"| C
    C --> F["RabbitMQ Java client"]
    D --> C
    F --> G[("RabbitMQ broker")]

    G -. "TCP dropped" .-> F
    C -. "New connection/channel" .-> F
    D -. "Restart consumer" .-> G
    E -. "Redeclare eligible topology" .-> G
```

**Guiding rule:** If the application uses `RabbitTemplate`, `@RabbitListener`, and `RabbitAdmin`, let **Spring** own connection, consumer, and topology recovery. The Java client simply executes the AMQP operations Spring requests over new connections.

## 3. Sequence of Events When a Broker Drops and Returns

Suppose a container consumes `orders.created.queue` and `CachingConnectionFactory` runs in its default channel-caching mode:

```text
T0: Spring opens connection C1, channel CH1, registers consumer.
T1: Broker disconnects; C1/CH1 become unusable.
T2: Consumer receives shutdown/error; container cancels failing consumer.
T3: SimpleMessageListenerContainer waits per recovery interval/backoff.
T4: Container attempts to start consumer -> borrows connection/channel from Spring.
    If broker is still down, retries according to container config.
T5: Broker ready -> Spring creates connection C2 and new channels.
T6: RabbitAdmin's ConnectionListener may redeclare eligible
    Declarable beans over C2.
T7: Container issues basic.consume again.
T8: RabbitMQ resumes delivering messages remaining in the queue and
    may redeliver deliveries left unacked before disconnect.
```

Several points to understand precisely:

- `CachingConnectionFactory` provides a connection proxy and manages a channel cache. It is **not an off-broker queue** buffering messages a publisher tries to send while the broker is down.
- For listener containers, consumer recovery attempts create **reconnection opportunities**. For a `RabbitTemplate` publisher, calling `convertAndSend` during an outage can still throw `AmqpConnectException` or channel errors.
- A new connection may already be established before consumers resume, since consumers also depend on queue presence, permissions, concurrency settings, `prefetch`, and broker state.
- `RabbitAdmin` declares topology via a connection listener; redeclaring does not make the broker drop and recreate an existing durable queue.
- `RabbitMQ Management UI` will show a new connection/channel and a new consumer tag after recovery. This is normal; never rely on an old consumer tag as an immutable ID.

## 4. Avoiding Two Automatic Recovery Systems on the Same Connection

### 4.1. What Does the Java Client Do by Default?

Starting in version 4.0.0, the RabbitMQ Java client enables `automaticRecoveryEnabled` by default when used directly. On network loss, it can:

1. Reconnect to the broker.
2. Recover channels, listeners, QoS, and confirm/transaction modes.
3. If topology recovery is enabled, redeclare exchanges, queues, bindings, and consumers remembered in the client cache.

This fits **pure Java client** code that manages `com.rabbitmq.client.Connection`, `Channel`, `basicConsume`, and their lifecycles directly.

### 4.2. Why Does Spring Not Rely on It?

Spring AMQP manages its own:

- `CachingConnectionFactory` handling connections/channels;
- listener containers supervising and recreating consumers;
- `RabbitAdmin` controlling infrastructure redeclaration via Spring beans and admin settings.

Spring AMQP documentation recommends disabling `amqp-client` automatic recovery when using Spring. On Spring-initialized connection factories, **Spring normally sets `automaticRecoveryEnabled=false`**. This prevents the Java client from holding a connection in a timer-based recovery state while Spring wants to establish a fresh connection immediately.

Common symptoms when client recovery is forcibly re-enabled include errors such as `AutoRecoverConnectionNotCurrentlyOpenException` even though the broker is already accepting connections. Spring and the Java client may also perceive recovery timing differently, opening/closing extra channels and obscuring failover behavior across cluster nodes.

**Do not enable `automaticRecoveryEnabled=true` to "fix" disconnects in Spring Boot.** If the app simply injects `RabbitTemplate`/`@RabbitListener`, Spring's default configuration already covers reconnection.

### 4.3. When You Must Build `CachingConnectionFactory` Manually

If you have a valid reason to supply a custom **low-level client factory** to Spring, disable client recovery **before** passing it into `CachingConnectionFactory`:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualRabbitConnectionConfig {
    @Bean
    CachingConnectionFactory connectionFactory() {
        com.rabbitmq.client.ConnectionFactory client =
                new com.rabbitmq.client.ConnectionFactory();

        client.setHost("localhost");
        client.setPort(5672);
        client.setUsername("guest"); // Local use only
        client.setPassword("guest"); // Local use only
        client.setRequestedHeartbeat(30);

        client.setAutomaticRecoveryEnabled(false);
        client.setTopologyRecoveryEnabled(false);

        return new CachingConnectionFactory(client);
    }
}
```

This **replaces** auto-configuration and is unnecessary when Spring Boot already builds your connection factory. Defining a custom `ConnectionFactory` bean backs off portions of Spring Boot auto-configuration so it **no longer automatically picks up** all `spring.rabbitmq.*` properties; you must wire addresses, credentials, TLS, timeouts, metrics, publisher confirms, and related settings yourself.

If the same application also contains **direct Java client** code, give that code its own **separate low-level connection factory and connection**, managing its own recovery independently. Never borrow a Spring-cached channel/connection to register a long-lived raw consumer and expect either Spring or the Java client to track its lifecycle cleanly.

## 5. Minimal Spring Boot Configuration for Resilience

In Spring Boot with the RabbitMQ AMQP 0-9-1 starter matching your version, you normally **do not need to write a manual reconnect loop**. Example configuration:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
    connection-timeout: 5s
    requested-heartbeat: 30s

    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 10
        # Enable only if deliberately allowing queues to be created after app startup:
        # missing-queues-fatal: false

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Distinguishing settings:

| Setting | What It Controls / Bounds | Do Not Confuse With |
| --- | --- | --- |
| `connection-timeout` | Timeout for **establishing a single TCP connection** | Wait interval between recovery attempts |
| `requested-heartbeat` | Heartbeat **negotiated** with broker to detect unresponsive peers | Consumer retries or publish completion time |
| `listener.simple.concurrency` | Number of concurrent consumers | Number of Spring reconnect attempts |
| `listener.simple.prefetch` | Unacked deliveries allowed per consumer | Total message storage cap on the broker |
| `publisher-confirm-type: correlated` | Enables tracking broker confirms per publish | Consumer ACK or DB commit guarantee |
| `publisher-returns` + `mandatory` | Detects published messages unroutable to any queue | Connection loss before publishing |

These numbers are **lab baselines**; tune them to network latency, load, connection-balancing behavior, and system limits. Avoid tiny heartbeats or rapid reconnect intervals that cause hundreds of instances to stampede the broker after an outage.

**Dependency:** Spring Boot 3.x/4.0/4.1 typically uses `spring-boot-starter-amqp` for RabbitMQ AMQP 0-9-1; for Spring Boot 4.2+, check `spring-boot-starter-rabbitmq`. Verify against your exact BOM and reference docs.

## 6. Topology Declared via Spring Beans for Self-Recovery

Spring AMQP lets you declare `Queue`, `Exchange`, and `Binding` as beans; `RabbitAdmin` can declare and redeclare them whenever a connection is established.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RecoveryTopology {
    public static final String EXCHANGE = "recovery.events";
    public static final String QUEUE = "recovery.jobs";
    public static final String ROUTING_KEY = "job.created";

    @Bean
    DirectExchange recoveryExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue recoveryQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding recoveryBinding(
            Queue recoveryQueue,
            DirectExchange recoveryExchange) {
        return BindingBuilder.bind(recoveryQueue)
                .to(recoveryExchange)
                .with(ROUTING_KEY);
    }
}
```

In a Spring Boot application with standard AMQP auto-configuration, `RabbitAdmin` is created when eligible and declares topology upon opening a connection. After a disconnect and new connection, the admin can re-run declarations for eligible `Declarable` beans.

**Critical prerequisite:** `RabbitAdmin` auto-declaration is designed for `CachingConnectionFactory.CacheMode.CHANNEL` (the default). Switching to `CacheMode.CONNECTION` makes this automatic redeclaration **unsupported** per Spring AMQP docs. Never switch cache modes thinking multiple connections recover faster without accounting for topology, connection count, channel count, and threads.

### 6.1. Which Objects Get Redeclared?

| How Topology Was Created | Automatically Redeclared by `RabbitAdmin` on New Connection? |
| --- | --- |
| `Queue`, `Exchange`, `Binding`, `Declarables` beans in `ApplicationContext` within admin scope | **Yes**, per auto-declaration policy |
| Calling `admin.declareQueue(...)` programmatically at runtime | **Not by default** |
| Created manually via RabbitMQ Management UI | **Not automatically owned** by Spring |
| Broker-generated random-named queues managed differently | Depends on naming mechanism and listener config |
| Queue intentionally deleted or altered with conflicting attributes | Reconnect does not silently override broker state as desired |

Starting in Spring AMQP 2.4, `RabbitAdmin` offers `setRedeclareManualDeclarations(true)` so the admin remembers objects declared via its own manual declaration methods. Enable only when explicitly intended; avoid automatically resurrecting dynamic resources that were deliberately deleted.

### 6.2. Durable Queues Do Not Make Messages "Immortal"

Durable queues survive broker restarts, yet minimizing message loss also requires persistent publishes, broker publisher confirms, queue/cluster durability settings, and disk/replication monitoring. `RabbitAdmin` only **declares topology objects**; it cannot recreate messages lost from the broker.

For exclusive/auto-delete queues, the broker deletes the queue when the last connection/consumer leaves; upon reconnect, Spring can redeclare it if beans and admin qualify. That **does not recover messages that were in the deleted queue**. Broker-named queues (`""`) behave differently from Spring-managed `AnonymousQueue`s. Across multiple instances, never share a fixed-name exclusive queue expecting all instances to consume from it.

### 6.3. Do Not Mask Topology Mismatch Errors

If `recovery.jobs` already exists yet the app declares it with a different `durable` flag, `x-queue-type`, TTL, or conflicting arguments, the broker can close the channel with `PRECONDITION_FAILED`. This is a **configuration/topology error**, not a transient disconnect; reconnecting endlessly will never fix it.

Compare application config against the broker, align queue types, arguments, policies, and permissions, and perform structural changes via proper migration procedures.

## 7. Listener Containers Actively Recreate Consumers

`@RabbitListener` does not hold a raw immutable `Channel`. It registers endpoints through a **listener container**, which manages consumer registration and monitors connection/channel errors.

Two container families use different strategies:

| Type | How It Recovers | Parameters to Understand |
| --- | --- | --- |
| `SimpleMessageListenerContainer` (SMLC) | Schedules consumer restarts on non-fatal errors | `recoveryInterval` or `recoveryBackOff` |
| `DirectMessageListenerContainer` (DMLC) | Monitors consumers periodically and recreates broken ones | `monitorInterval` and related restart parameters |

SMLC defaults typically to **5 seconds between recovery attempts**, retrying when the broker is unavailable. `recoveryInterval` and `recoveryBackOff` are **mutually exclusive**; use `BackOff` when you need custom intervals or attempt caps.

### 7.1. Configuring a Listener with Recovery Backoff

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.util.backoff.FixedBackOff;

@Configuration(proxyBeanMethods = false)
public class RecoveryListenerConfig {
    @Bean("recoveryListenerFactory")
    SimpleRabbitListenerContainerFactory recoveryListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setConcurrentConsumers(2);

        // Wait 5 seconds between consumer recovery attempts.
        factory.setRecoveryBackOff(new FixedBackOff(
                5_000L, FixedBackOff.UNLIMITED_ATTEMPTS));

        // Keep fatal default when expected queues must exist.
        factory.setMissingQueuesFatal(true);
        return factory;
    }
}
```

Example listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RecoveryJobListener {
    @RabbitListener(
            queues = RecoveryTopology.QUEUE,
            containerFactory = "recoveryListenerFactory"
    )
    public void handle(String payload) {
        if (!payload.startsWith("job:")) {
            throw new IllegalArgumentException("Unexpected payload");
        }
        // Execute idempotent business logic keyed by eventId.
        System.out.println("Handled " + payload);
    }
}
```

This configures **consumer restart on infrastructure failure**, not retrying `handle` when `IllegalArgumentException` occurs. If the method throws a business error, Spring handles it via acknowledgement/error handler/requeue or retry advice.

**Note:** `FixedBackOff.UNLIMITED_ATTEMPTS` suits environments where the broker may temporarily disconnect and return later. If you supply a `BackOff` with capped attempts, the container can **stop** once attempts exhaust; ensure operations monitors that state so consumers do not silently stop reading. Likewise, wrong credentials, missing vhosts, or misconfigured missing queues must be fixed instead of expecting infinite retries to cure them.

### 7.2. Missing Queues and Authentication Failures

When the broker is up yet a target queue does not exist yet, `missingQueuesFatal` determines whether the app/container halts or enters a recovery loop. Spring Boot exposes `spring.rabbitmq.listener.simple.missing-queues-fatal`. Set `false` only if topology **is expected to appear late** and monitoring exists; when a required queue disappears unexpectedly, failing fast surfaces the problem sooner.

Similarly, authentication/authorization failures may be treated as **fatal** depending on container type and `possibleAuthenticationFailureFatal`. Never lump `ACCESS_REFUSED` into transient network outages; reconnecting cannot make a bad password valid.

## 8. Distinguishing Connection Recovery from Three Common Types of Retry

The word "retry" in a RabbitMQ/Spring setup can refer to three distinct activities:

| Mechanism | Trigger | Unit Retried | Risk to Manage |
| --- | --- | --- | --- |
| Consumer connection recovery | TCP/channel/consumer error, broker unavailable | Rebuilding consumer/connection | Prolonged waits, missing queues, misconfiguration |
| Listener method retry | Message handler throws exception | Re-running **business logic** on a message | Duplicate side effects, poison messages, infinite requeueing |
| Publisher operation retry | `RabbitTemplate` send fails or times out | Re-executing publish | Message may have already reached broker unknown to publisher |

**Contrast examples:**

```text
(1) Broker down:
    SMLC cannot register consumer
    -> waits recoveryBackOff -> recreates consumer.

(2) Broker online, database times out:
    @RabbitListener throws exception
    -> retry advice or reject/requeue/DLQ
    -> no need to rebuild TCP connection.

(3) Producer publishes, confirm ACK lost due to TCP drop:
    publish outcome is uncertain
    -> never infer the broker definitely missed the message
    -> needs confirms + eventId + controlled retry/outbox.
```

Enabling `spring.rabbitmq.listener.simple.retry.enabled=true` (and your Boot version's retry limits) affects only **listener invocation retries**; it does not replace connection recovery. Likewise, `spring.rabbitmq.template.retry.enabled` controls **retrying publish calls**, not restarting stopped consumers.

For transient data errors, use bounded retries/backoff and then route to a DLQ. For poison messages, reject without requeue per policy. For broker disconnects, rely on the Spring listener container rather than writing `Thread.sleep` loops inside `@RabbitListener`.

## 9. Disconnects During Publishing: Recovery Does Not Guarantee Resends

Suppose a producer sends event `evt-700`:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant C as Consumer
    P->>B: basic.publish(evt-700)
    B--xP: publisher confirm ACK lost due to TCP drop
    Note over P: Publisher unsure if broker received it
    Note over B: Queue may already hold evt-700
    P->>B: reconnect and republish evt-700
    B->>C: delivers one or more copies of evt-700
    Note over C: Needs idempotency by eventId
```

When `convertAndSend` returns without immediately throwing, you still cannot assume the broker confirmed the publish, the exchange routed to a queue, or a consumer processed it. Combine:

- **Publisher confirms** (`publisher-confirm-type: correlated`) to learn whether the broker accepted the publish.
- **Publisher returns + mandatory** to catch messages unroutable to any queue.
- **Stable event ID** so consumers detect duplicate retries.
- **Transactional outbox** when zero event loss is required across separate database transactions and publishes.
- **Bounded/durable retries** for failed or ambiguous publish states; never generate a new message ID when retrying the same event.

Example passing correlation ID on publish:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReliableJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReliableJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String jobId) {
        rabbitTemplate.convertAndSend(
                RecoveryTopology.EXCHANGE,
                RecoveryTopology.ROUTING_KEY,
                "job:" + eventId + ":" + jobId,
                new CorrelationData(eventId)
        );
        // CorrelationData matches incoming publisher confirms later;
        // returning from this method does NOT mean ACK arrived from broker.
    }
}
```

If the publisher must wait for confirmation, use the confirm/future API matching **your Spring AMQP version**, handling timeouts, nacks, and returned messages. On a shared `RabbitTemplate`, never attach a new callback per request overwriting another component's callback.

**Connection recovery only enables future publishes.** It does not replace a persistent outbox, does not tell you how many times the broker received a message before TCP severed, and does not provide exactly-once semantics.

## 10. Disconnects During Consumer Processing: Redelivery and ACK

```text
T0: RabbitMQ delivers event E to consumer over channel CH1.
T1: Consumer commits DB transaction successfully.
T2: TCP drops before broker receives basic.ack.
T3: Spring opens new consumer on CH2.
T4: RabbitMQ may redeliver E because prior delivery was unacked.
```

Hence even clean recovery yields **at-least-once delivery**, exposing duplicates unless business logic is idempotent.

Recommendations:

1. Attach an immutable `eventId` at the publisher.
2. Insert `processed_event(event_id)` with a unique constraint **in the same transaction** as business updates.
3. On receiving an already-processed event, return normally so the container ACKs without repeating side effects.
4. Never enable `AcknowledgeMode.NONE` for operations needing redelivery guarantees.
5. With `AcknowledgeMode.MANUAL`, always use the **current** channel and delivery tag after reconnect; tags are channel-scoped, not global IDs, and cannot carry over from a dead channel to a new one.

Example processing pattern:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class IdempotentJobListener {
    private final JobService jobService;

    public IdempotentJobListener(JobService jobService) {
        this.jobService = jobService;
    }

    @RabbitListener(
            queues = RecoveryTopology.QUEUE,
            containerFactory = "recoveryListenerFactory"
    )
    public void onJob(String payload) {
        // Example payload: job:evt-700:job-42
        String[] parts = payload.split(":", 3);
        if (parts.length != 3 || !"job".equals(parts[0])) {
            throw new IllegalArgumentException("Invalid job event");
        }
        jobService.processOnce(parts[1], parts[2]);
    }
}
```

`JobService.processOnce` is a hypothetical business contract: it must commit DB changes and the `eventId` marker in a single transaction. **Do not enable `RecoveryJobListener` and `IdempotentJobListener` simultaneously on the same queue** in this demo because both will compete for messages; activate only one per test.

If the broker restarts mid-processing, unacked messages can be redelivered depending on queue durability, message persistence, quorum/classic configuration, disk flush timing, and surviving nodes. Never deduce message loss or duplication from a single client exception alone; reconcile confirms, queues, and business state.

## 11. `RabbitAdmin`, Topology Recovery, and Resource Ownership

When an app uses operator-managed policies alongside Spring `Queue` beans, agree clearly on **who owns the broker schema**.

### 11.1. Simple Setup — Application Owns Its Own Topology

- Define queues/exchanges/bindings as `Declarable` beans.
- Wire a `RabbitAdmin` to the appropriate `ConnectionFactory`; leave auto-declaration enabled if the environment permits it.
- Keep `CacheMode.CHANNEL`.
- Grant accurate `configure`, `write`, `read` permissions on the vhost; missing permissions cannot be fixed by reconnecting.
- When using `Declarables`, specify queue type (`classic`, `quorum`), arguments, and bindings correctly from day one.

### 11.2. External Infrastructure Owns Topology

If Helm/Terraform/policies or a central provisioning service creates the topology, the application can simply publish/consume existing resources. In that case, disable automatic declaration or limit declaration to an intentional subset. If multiple `RabbitAdmin` beans coexist in one `ApplicationContext`, use `explicitDeclarationsOnly` and `setAdminsThatShouldDeclare` to bind each `Declarable` to the exact admin responsible.

Never rely on reconnects to force conflicting argument updates onto existing queues. Redeclaring a different `x-queue-type` triggers a channel error rather than migrating classic to quorum automatically.

### 11.3. Handling Ephemeral Resources

An `AnonymousQueue` receives a stable Spring-generated name across the bean's lifetime and is typically exclusive/auto-delete; after reconnect, the admin can redeclare the queue/binding. Still, if the temporary queue was deleted, prior messages are gone. Broker-named queues (`""`) can receive a brand-new name on redeclaration; use Spring's binding mechanisms so listeners track the updated name rather than hardcoding the old one.

## 12. Recovery Across Multi-Node RabbitMQ Clusters

In a cluster, Spring can be configured with multiple broker addresses so it has alternate targets if one node fails:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-a.example.internal:5672,rabbit-b.example.internal:5672,rabbit-c.example.internal:5672"
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    requested-heartbeat: 30s
    connection-timeout: 5s
```

These are **illustrative placeholder hostnames**; substitute real cluster endpoints. When `addresses` is set, it controls connection targets instead of a single `host/port`. Consider an appropriate load balancer or DNS setup where suitable instead of static node lists.

Distinguish these concepts:

- **Connecting to another node:** the client gets a new network path to the broker; does not guarantee queue leaders have finished electing.
- **Quorum queue leader failover:** the broker uses its own Raft/quorum consensus; Spring does not elect broker leaders.
- **Message availability:** depends on queue type, surviving replicas, publish confirms, and storage state.
- **Topology mismatch:** reconnecting to another node in the same cluster does not alter an existing queue's schema.
- **Network partition / cluster unavailability:** can trigger reconnect storms or timeouts; rely on metrics and runbooks rather than treating every reconnect as healthy.

Multi-node RabbitMQ clusters and Spring connection recovery complement each other, yet solve problems at **two different layers**.

## 13. Observing Recovery via Events, Logs, and Metrics

Spring AMQP publishes `ListenerContainerConsumerFailedEvent` whenever a consumer breaks, including reason, `fatal` flag, and exception. Log and alert on it:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitRecoveryObservability {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitRecoveryObservability.class);

    @EventListener
    public void onConsumerFailed(ListenerContainerConsumerFailedEvent event) {
        log.warn(
                "Rabbit consumer failure: fatal={}, reason={}",
                event.isFatal(),
                event.getReason(),
                event.getThrowable()
        );
    }
}
```

This observes the **consumer lifecycle**. If one connection backs multiple consumers, a single outage can emit multiple events; do not count events as unique broker outages.

Related events include `AsyncConsumerStartedEvent`, `AsyncConsumerRestartedEvent`, `AsyncConsumerStoppedEvent`, `MissingQueueEvent`, and `ConsumeOkEvent`. To monitor connections, `CachingConnectionFactory` supports `ConnectionListener` (`onCreate`, `onClose`, `onShutDown`); keep listeners purely observational and avoid nesting manual reconnect logic inside callbacks.

| Signal | Practical Meaning |
| --- | --- |
| Current connection/channel counts | Did a new connection open post-outage; are channels leaking/churning? |
| Consumer count on queue | Did listeners re-register and actually start consuming? |
| `messages_ready` | Messages awaiting consumers; is backlog growing? |
| `messages_unacknowledged` | Deliveries in progress; are ACKs stuck? |
| `redelivered`, DLQ, delivery limit | Are duplicates or poison messages spiking post-recovery? |
| Publisher confirm `ack/nack` and returns | Do publishers know whether the broker accepted and routed messages? |
| Connection, auth, or declaration exceptions | Transient network outage or permanent config error? |
| End-to-end latency from publish to processing | How fast did **business service** actually recover after an outage? |

A newly opened connection alone does not prove the full publish → route → consume → commit → ACK pipeline is healthy again. For strict SLOs, run an end-to-end synthetic probe using a dedicated correlation ID.

## 14. Anti-Patterns That Prolong Incidents

| Anti-Pattern | Why It Causes Trouble | Fix |
| --- | --- | --- |
| Enabling `automaticRecoveryEnabled=true` on the Java client inside Spring `CachingConnectionFactory` | Two recovery layers manage the same connection/channel out of sync | Let Spring manage recovery and disable client recovery |
| Creating `new ConnectionFactory()` and a new connection per `convertAndSend` | Exhausts connections, breaks pooling/channel reuse, skips Spring lifecycle | Use `RabbitTemplate` backed by `CachingConnectionFactory` |
| Writing manual reconnect/sleep loops inside `@RabbitListener` | Blocks consumer threads, delays ACKs, masks fatal errors | Let the listener container restart consumers |
| Raising `listener.retry.max-*` to fix TCP drops | Business retries and connection recovery operate at different layers | Tune recovery interval/backoff and connection timeouts |
| Calling `RabbitAdmin.declareQueue()` at runtime and expecting auto-redeclaration | Manual calls are not remembered across recovery by default | Declare via beans or enable `redeclareManualDeclarations` if needed |
| Switching to `CacheMode.CONNECTION` "for better HA" | Disables auto-declaration support and alters connection management | Keep `CHANNEL` unless specifically designed otherwise |
| Assuming pre-outage publishes definitely failed after reconnect | Broker may have received the message while confirm was lost | Publisher confirms + event ID + outbox/idempotency |
| Assuming pre-outage deliveries finished after reconnect | ACK may have been lost; message may redeliver | Idempotent consumers and post-commit ACK |
| Sharing one exclusive queue across multiple instances | Only one connection can own an exclusive queue | Use durable shared queues or per-instance anonymous queues |
| Treating auth failures or queue mismatches as network blips | Infinite retries never fix bad credentials, permissions, or arguments | Detect fatal errors, alert, and fix configuration |

## 15. Hands-On Lab: Broker Restart and What Spring Actually Recovers

### 15.1. Preparation

Run local RabbitMQ with Management UI:

```bash
docker run -d --name rabbit-recovery-demo \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

The application uses `RecoveryTopology`, `RecoveryListenerConfig`, `RecoveryJobListener`, and `ReliableJobPublisher`. In dev, use `guest/guest`; production needs proper credentials, vhost, and TLS. Execute stop/restart tests strictly on a **test** broker, never on shared environments.

### 15.2. Scenario A — Consumer Recovers After Broker Restart

1. Start the application and verify in Management UI: exchange `recovery.events`, queue `recovery.jobs`, binding `job.created`, and at least one consumer.
2. Publish `job:evt-a:job-1`; confirm the listener logs it.
3. Stop the broker:
   ```bash
   docker stop rabbit-recovery-demo
   ```
4. Inspect logs: the container detects disconnect, emits consumer-failed events (potentially one per consumer), and begins backoff recovery.
5. Start the broker:
   ```bash
   docker start rabbit-recovery-demo
   ```
6. Verify a new connection, channel, and consumer appear, then send `job:evt-b:job-2`. Confirm the listener processes it **without restarting the application**.

**Passing criteria:** Consumers resume after reconnect; topology exists or is redeclared with proper permissions; no manual reconnect loops exist inside listeners.

### 15.3. Scenario B — Publishing While Broker Is Down

1. Stop the test broker.
2. Call `ReliableJobPublisher.publish("evt-c", "job-3")`; observe the exception or uncertain publish state.
3. Start the broker; send a new event and verify confirm/routing.
4. Explain why Spring does not buffer and automatically guarantee delivery of `evt-c`. When durability is required, use an outbox and publisher worker replaying with a stable `eventId`.

**Passing criteria:** Distinguish a successful reconnect from a successful publish, and show why retrying publishes can create duplicates when confirms are lost.

### 15.4. Scenario C — Consumer Retry vs. Connection Recovery

1. Keep the broker running steadily.
2. Publish a payload not starting with `job:`, making the listener throw `IllegalArgumentException`.
3. Observe exceptions: the TCP connection **does not** reset; the message follows the listener's ACK/requeue policy.
4. Configure a DLX or bounded retries in the test setup to keep broken messages from looping endlessly.

**Passing criteria:** Explain why a business method exception does not signal a broken TCP connection.

### 15.5. Scenario D — Testing Configuration Errors

1. On a test vhost, pre-declare `recovery.jobs` with arguments mismatching the application bean, or use credentials lacking `configure` permission.
2. Start the app and observe `PRECONDITION_FAILED` or `ACCESS_REFUSED` logs accordingly.
3. Fix topology/permissions through proper procedures without recklessly deleting queues; retest.
4. Compare reconnect attempts against actual consumer and broker state.

**Passing criteria:** Recognize that configuration errors cannot be solved by increasing `recoveryInterval` or enabling Java client automatic recovery.

## 16. Self-Assessment Questions

1. After RabbitMQ restarts, which component rebuilds the connection, which re-registers consumers, and which redeclares exchanges/queues/bindings?
2. Since the RabbitMQ Java client supports automatic recovery, why does Spring AMQP disable it by default?
3. What is the difference between a listener container's `recoveryBackOff` and `spring.rabbitmq.listener.simple.retry`?
4. Should you instantiate a `new ConnectionFactory()` per `convertAndSend` call to simplify reconnection? Why or why not?
5. Is a `Queue` created at runtime via `RabbitAdmin.declareQueue()` guaranteed to redeclare automatically after reconnect? What extra setting is needed?
6. Why can switching `CachingConnectionFactory` to `CacheMode.CONNECTION` affect automatic topology redeclaration?
7. If a client publishes a message and loses connection before receiving a publisher confirm, what state is the message in from the publisher's viewpoint?
8. If a consumer commits to the database and loses connection before ACK, what can happen once the container recovers?
9. When the broker is online yet the listener repeatedly fails with `PRECONDITION_FAILED`, why inspect topology rather than increasing retry counts?
10. In a multi-node cluster, does reconnecting to another node guarantee every quorum queue is immediately ready?
11. Which metrics/events distinguish "a new connection opened" from "end-to-end business processing recovered"?
12. When should you use a separate client connection factory instead of mixing Java client auto-recovery into Spring's connection?

## References

- [Spring AMQP — Connection and Resource Management; RabbitMQ Automatic Connection/Topology recovery](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Configuring the Broker; Recovering Auto-Delete Declarations](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html)
- [Spring Boot — AMQP Support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [RabbitMQ — Java Client API Guide: Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
