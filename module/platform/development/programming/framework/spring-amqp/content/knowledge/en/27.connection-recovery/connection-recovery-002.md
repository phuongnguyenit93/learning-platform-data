# Connection Loss vs. Single-Channel Closure Errors

> **Chapter:** Connection Recovery  
> **Module:** SPRING_AMQP — learn RabbitMQ integration with Spring AMQP using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practice message routing, delivery acknowledgments, retries, dead-lettering, transactions, and observability for reliable asynchronous processing.
>
> **Focus:** Distinguish **TCP/AMQP connection** loss from **channel-level exceptions**; observe impacts on consumers, publishers, acknowledgments, and topology; understand Spring AMQP's recovery role without masking configuration errors.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the relationship between RabbitMQ `Connection`, `Channel`, and the listeners/publishers running inside a Spring AMQP application.
2. Distinguish connection losses caused by network issues, broker restarts, or heartbeat timeouts from single-channel closures such as `404 NOT_FOUND`, `406 PRECONDITION_FAILED`, and `403 ACCESS_REFUSED`.
3. Identify which resources are affected in each failure scope; decide when to reconnect and when to fix topology, permissions, or application code.
4. Explain how `CachingConnectionFactory`, listener containers, and `RabbitAdmin` recover connections, channels, consumers, and AMQP declarations.
5. Analyze what happens to **unacked deliveries**, publisher confirms, in-flight publishes, and transactions when a connection or channel disappears.
6. Implement logging/metrics, controlled fault tests, and operational runbooks to separate transient outages from configuration errors requiring intervention.

### Real-World Scenario

A Spring Boot service has two consumers handling `PaymentConfirmed` and `OrderCreated`, while also using `RabbitTemplate` to emit `ShipmentRequested`. In a single day, two incidents occur:

- **Incident A:** A RabbitMQ node restarts. Every consumer on the connection to that node stops receiving messages; the publisher reports connection errors.
- **Incident B:** A module accidentally re-declares `orders.work.q` with a different TTL than the existing queue. The broker returns `406 PRECONDITION_FAILED` and closes the channel that issued the declaration. Other channels on the same connection may continue operating normally.

Treating both as "RabbitMQ disconnected, just retry" misses the root cause of B and creates a loop of repeatedly opening and closing channels. Fixing the issue properly starts by classifying the **failure scope**.

## 2. Connections and Channels: Parent–Child Relationship

AMQP 0-9-1 allows multiple logical channels to share a single TCP connection. A channel is the execution unit for most commands such as `basic.publish`, `basic.consume`, `basic.ack`, `queue.declare`, `exchange.declare`, and `queue.bind`.

```mermaid
flowchart TB
    APP["Spring Boot application"]
    CCF["CachingConnectionFactory"]
    CONN["AMQP Connection / TCP socket"]
    CH1["Channel #1<br/>Order listener"]
    CH2["Channel #2<br/>Payment listener"]
    CH3["Channel #3<br/>RabbitTemplate publisher"]
    BROKER["RabbitMQ broker"]
    APP --> CCF --> CONN
    CONN --> CH1
    CONN --> CH2
    CONN --> CH3
    CH1 --> BROKER
    CH2 --> BROKER
    CH3 --> BROKER
```

This diagram illustrates **one possible layout**. Spring AMQP may use a separate publisher connection, multiple connections depending on the cache mode, or multiple listener channels depending on configuration. The core rule remains: **a channel always belongs to a connection**.

| Property | Connection | Channel |
|---|---|---|
| Nature | AMQP connection over TCP/TLS between client and broker | Logical AMQP 0-9-1 session multiplexed inside a connection |
| Cost | Handshake, authentication, TCP/TLS, heartbeat; heavier than a channel | Lightweight; suited for isolating multiple consumers/publishers |
| Held resources | Can contain multiple channels | Can have its own consumers, delivery tags, publisher confirm sequences, and AMQP transactions |
| What happens if closed? | **All channels on that connection also close** | Only that channel is lost; the connection and remaining channels can stay alive |
| Recovery | Establish a new connection and recreate required channels/consumers | Open a new channel and re-initialize operations; underlying config errors must be fixed |
| Evidence | Socket/heartbeat/connection shutdown logs; broker connection disappears | `channel.close` logs, reply code/text, and channel shutdown reason |

### 2.1. When Only One Channel Closes

```mermaid
flowchart LR
    C["Connection stays open"]
    C --> A["Channel A: healthy"]
    C --> B["Channel B: 406 PRECONDITION_FAILED"]
    C --> D["Channel C: healthy"]
    B --> X["Channel B closes"]
    X --> Y["Fix queue argument then open new channel"]
```

A broker channel exception is typically a protocol error or invalid request on **one channel**. Spring can obtain or create another channel, but retrying the exact same invalid command will keep producing new errors.

### 2.2. When the Connection Closes

```mermaid
flowchart LR
    C["TCP Connection lost"]
    C --> A["Channel A closes"]
    C --> B["Channel B closes"]
    C --> D["Channel C closes"]
    A --> R["Spring AMQP Recovery"]
    B --> R
    D --> R
    R --> NC["New connection / new channels"]
    NC --> L["Consumers re-registered"]
```

If RabbitMQ or the network has not recovered yet, attempts to open a new connection will keep failing. Listener containers usually have retry logic to restart consumers according to an interval/backoff; a producer calling `RabbitTemplate` directly can still receive an exception for the current call.

## 3. Classifying Failures by Observed Symptoms

### 3.1. Common Causes of Connection Loss

| Event | What Can Happen | Investigation Path |
|---|---|---|
| Broker restart, node crash, RabbitMQ container stopped | TCP connection drops; all client channels on that connection become unusable | Broker logs, node state, restart timestamp, cluster/queue availability |
| Network outage, firewall/NAT drops socket | Client detects via I/O exception or heartbeat timeout; connection closes | Network metrics, socket/timeouts, path to broker, idle timeouts |
| Heartbeat timeout | One side detects the peer did not respond within the negotiated heartbeat window | Negotiated heartbeat, CPU/GC pauses, network saturation, packet loss |
| Invalid authentication/vhost permissions | Handshake/`connection.open` fails or is rejected by the broker | Username, vhost, auth mechanism, TLS, permission policies |
| Severe connection-level protocol error | Broker closes the connection; all channels close as well | Reply code/text and broker logs; check client libraries |
| Broker `connection.blocked` due to memory/disk alarm | Publishers may be blocked or flow-controlled, yet **the connection may not be closed** | Check `blocked`/`unblocked` events, resource alarms, publish latency |

**Do not jump to conclusions:** a publisher timeout does not automatically mean the TCP connection is dead. RabbitMQ may be applying flow control or a resource alarm. Likewise, do not assume every network timeout means the broker never received the publish: the publish outcome may be **ambiguous**.

### 3.2. Errors That Usually Close Only One Channel

Under the AMQP 0-9-1 error model, common "soft" errors cause the broker to send `channel.close`:

| Reply Code | Example Cause | What Must Be Fixed |
|---|---|---|
| `404 NOT_FOUND` | Publishing to a non-existent exchange; binding to a missing queue/exchange; consuming a missing queue | Verify names, vhost, creation order, and topology lifecycle |
| `406 PRECONDITION_FAILED` | Declaring an existing queue with different `durable`, `autoDelete`, or `x-arguments`; acking an invalid delivery tag | Compare queue properties/arguments; fix code or manage migration; verify acks target the right channel |
| `403 ACCESS_REFUSED` | User lacks permission for the resource or operation | Fix vhost/resource permissions and roles; do not retry infinitely |
| `405 RESOURCE_LOCKED` | Accessing an exclusive queue owned by another connection | Check owner of the exclusive queue and the old connection's lifecycle |

These reply codes are **representative examples**, not an exhaustive list of AMQP errors. The broker sends `channel.close` asynchronously: the offending command might not throw immediately on that Java line. The exception may appear only on a subsequent operation or inside a listener shutdown callback.

**Critical note for `406`:** An existing queue cannot be re-declared with incompatible attributes. Opening a new channel and retrying the **same invalid declaration** does not fix the underlying condition; it can create a channel-churn loop and flood logs.

### 3.3. Not Every Business Error Closes a Channel

For example, `@RabbitListener` receives malformed JSON and throws an exception. Normally, the listener container rejects/nacks the delivery according to policy and keeps using the channel. A JSON parse error is **not automatically** an AMQP protocol exception. By contrast, if manual-ack code calls `basicAck` with a bad delivery tag, the broker can treat it as a `406 PRECONDITION_FAILED` protocol error and close the channel.

Therefore, distinguish clearly between:

- **Business error:** an exception during message processing; usually the application decides whether to retry, reject, or route to DLQ.
- **Channel protocol error:** the broker rejects an operation or precondition on a channel; the command, resource, or metadata must be fixed.
- **Connection failure:** infrastructure, handshake, transport, or connection-level failure; requires reconnecting and recreating channels/consumers.

## 4. Deliveries and Acknowledgments When a Connection or Channel Disappears

RabbitMQ assigns a `deliveryTag` scoped to the **receiving channel**. That tag is valid for ack/nack/reject **only on the specific channel** that owns the delivery.

Suppose a listener receives event `E-42`, commits a database update successfully, and the channel closes before the broker receives `basicAck`:

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C as Consumer / old channel
    participant D as Database
    participant N as Consumer / new channel
    Q->>C: Deliver E-42, tag=7
    C->>D: Commit business transaction
    Note over C,Q: Channel/connection fails before ack is recorded
    Q-->>Q: Requeue unacked delivery
    Q->>N: Redeliver E-42 with new delivery tag
    N->>D: Check eventId and current state
    D-->>N: Already processed, no duplicate side effect
    N->>Q: Ack using tag from the new channel
```

This is a classic **at-least-once** scenario. An ack invoked on the client that fails to reach the broker can still lead to redelivery. If the consumer is not idempotent, the event can apply its effects twice.

| When Failure Occurs | Notable Consequence |
|---|---|
| A consumer's channel closes with unacked deliveries | Unacknowledged messages on that channel can be requeued by the broker; another consumer may receive them |
| The connection closes | **All** unacked deliveries across all channels of that connection can be requeued |
| Channel closes right after sending ack | The broker may or may not have received the ack; outcome cannot be inferred solely from client-side call logs |
| DB transaction committed before ack was lost | The DB does not roll back automatically; idempotency is needed to block duplicate side effects |
| Manual ack uses an old channel's tag after recovery | The old tag is invalid on the new channel; can trigger `unknown delivery tag` and close the channel |

### 4.1. Never Store and Reuse Delivery Tags Across Reconnects

An anti-pattern:

```java
// WRONG: do not hold onto a Channel/deliveryTag from an old delivery
// and call ack after the listener has moved to a new connection.
long oldDeliveryTag = 7L;
Channel newChannel = obtainNewChannelSomehow();
newChannel.basicAck(oldDeliveryTag, false);
```

This snippet is **pseudocode illustrating an error**, not a standalone compilable program. RabbitMQ delivery tags belong to a channel, not globally to a message. Let the Spring AMQP container manage acks in AUTO mode, or in MANUAL mode ack/nack the delivery on its owning channel while it is still valid.

### 4.2. Redelivery Is Different from Republishing

`redelivered=true` indicates the broker is redelivering a prior delivery; it is **not** an accurate retry counter. A producer or replay job may publish a **new** message containing the same `eventId` with `redelivered=false`. An idempotent consumer must rely on a stable business key such as `eventId`, not on the redelivery flag.

`x-death` headers are added by the broker when a message is dead-lettered; a channel close followed by requeue **does not automatically become a dead-letter**. Consequently, a message redelivered after a connection loss may not appear in a DLQ and will not increment `x-death.count`.

## 5. Publishers During Connection Loss vs. Single-Channel Loss

A publish goes through distinct stages:

```text
P0  Application calls RabbitTemplate.send()
P1  Client sends basic.publish on the channel
P2  Broker receives/routes the message
P3  Broker emits publisher confirm (or channel transaction commit)
P4  Application receives confirmation

Connection/channel can fail at any point.
```

If the connection fails between P1 and P4, the producer may **not know** whether the broker received the message. Resending blindly can create duplicates; not resending can drop messages. Publisher confirms help detect certain success/failure outcomes, but **timeouts or lost responses are an UNKNOWN state**, not proof that the broker never received the message.

### 5.1. Commonly Misinterpreted Situations

| Situation | Valid Conclusion | Invalid Conclusion |
|---|---|---|
| `RabbitTemplate.send` throws `AmqpIOException`/`AmqpException` due to network error | The current publish attempt failed and requires reconciliation | The message definitely never reached the broker |
| Publisher confirm ACK | Broker acknowledged the publish under confirm semantics | Consumer has completed business processing |
| Publisher confirm NACK | Broker did not confirm successful publish | Outcome is settled without system reconciliation |
| Mandatory return (`basic.return`) | Publish could not be routed to any queue under current exchanges/bindings | Confirm ACK alone guarantees routing |
| Confirm timeout | No result arrived before the deadline | Publish definitely failed and can be unconditionally replayed |
| `404 NOT_FOUND` when publishing to a missing exchange | Broker closed the channel due to a resource error | Every connection/consumer in the application went down |

If an exchange does not exist, that is a channel error rather than a broker connection outage. If the exchange exists without a matching binding, the broker can accept the publish and then drop/unroute it; use `mandatory`/returns when you need to detect this.

### 5.2. Publisher Confirms with Spring Boot

Example configuration for **Spring Boot 3.x / Spring AMQP 3.x**:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    requested-heartbeat: 20s
    connection-timeout: 5s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    cache:
      channel:
        size: 30
```

These heartbeat, timeout, and cache values are **illustrative for a test environment**; tune them for your actual broker, network, cluster, throughput, and thread pool. Heartbeats are negotiated with the broker, not purely an application-side timer. Channel cache size defaults to the **number of idle channels retained**, not necessarily a hard cap on open channels; a hard limit applies only with matching checkout timeout/cache settings.

### 5.3. Waiting for Confirm and Checking Returns for One Message

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ReliableEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public ReliableEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String jsonBody) throws Exception {
        MessageProperties props = new MessageProperties();
        props.setMessageId(UUID.randomUUID().toString());
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader("event-id", eventId);
        Message message = new Message(
            jsonBody.getBytes(StandardCharsets.UTF_8), props
        );

        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        rabbitTemplate.send(
            "orders.events.x",
            "order.created",
            message,
            correlation
        );

        CorrelationData.Confirm confirm =
            correlation.getFuture().get(10, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                "Broker NACK: " + confirm.getReason()
            );
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                "Unroutable: " +
                correlation.getReturned().getReplyText()
            );
        }
    }
}
```

This assumes the `orders.events.x` exchange and `order.created` binding are already declared. With correlated publisher confirms and returns enabled properly, Spring AMQP attaches any returned message to `CorrelationData` before completing the confirm future.

**Caution:** The snippet above only proves broker-level publish verification. If `send()` or `getFuture().get()` throws an error or times out, the application must mark the outcome as **UNKNOWN/FAILED according to the evidence** and apply bounded retries, idempotency, and auditing. This method does not turn message publishing into exactly-once. When event emission is tied to a DB transaction, consider a **transactional outbox** so publishing intent is never lost after DB commit.

## 6. What Does Spring AMQP Recover?

Spring AMQP supports resilient connections and message consumption across three layers:

1. **`CachingConnectionFactory`** manages connections and channels; when a connection dies, it provides a new connection on subsequent use and cleans up invalidated channel caches.
2. **Listener container** (`SimpleMessageListenerContainer` or `DirectMessageListenerContainer`) monitors consumers; on non-fatal failures, the container attempts to restart consumers according to its recovery interval/backoff or monitor interval.
3. **`RabbitAdmin`** re-declares Spring-managed `Exchange`, `Queue`, and `Binding` beans when a connection is re-established, under the appropriate cache mode and conditions.

These three layers address **connectivity and topology**. They cannot automatically fix wrong queue arguments, missing permissions, malformed JSON, incompatible schema changes, or a DB commit that occurred before an ack was lost.

### 6.1. `CachingConnectionFactory` and the Channel Cache

`CachingConnectionFactory` uses `CacheMode.CHANNEL` by default: typically there is **one shared connection proxy** and multiple cached channels as needed. Transactional and non-transactional channels maintain separate caches. Therefore, within an application, closing one channel does not automatically bring down the shared connection.

Interpreting configuration properties accurately:

| Property | Effect | Common Misconception |
|---|---|---|
| `spring.rabbitmq.cache.channel.size` | Number of idle channels cached | Not a hard cap on active channels unless a checkout timeout is configured |
| `channelCheckoutTimeout` > 0 | When set, limits active channels to cache size and caps wait time for acquiring a channel | Traffic spikes can cause `AmqpTimeoutException` from channel exhaustion, not TCP loss |
| `CacheMode.CHANNEL` | Caches channels on a shared connection by default | Compatible with `RabbitAdmin` automatic topology declarations |
| `CacheMode.CONNECTION` | Can cache multiple connections | Does not support RabbitAdmin automatic declarations via the documented channel-cache mechanism; requires separate topology management |
| Dedicated publisher connection | Separates publish pressure from the consume path | Inspect the actual connection factory instead of guessing from a single connection in Management UI |

RabbitMQ recommends using separate connections for publishers and consumers when isolating producers from flow control. If publishing is blocked by a resource alarm, a shared connection can stall other operations as well. Splitting connections reduces blast radius, though it cannot cure an under-resourced broker.

### 6.2. Spring AMQP vs. RabbitMQ Java Client Automatic Recovery

The RabbitMQ Java client has its own **automatic connection/topology recovery** mechanism. Spring AMQP also has its own recovery for connections/channels, consumers, and topology declarations. To avoid two recovery layers competing with each other, Spring AMQP **disables RabbitMQ Java client automatic recovery by default** when managing the underlying connection factory in standard setups.

Accordingly, in a Spring Boot application using Spring AMQP, **do not arbitrarily enable** `automaticRecoveryEnabled=true` on `com.rabbitmq.client.ConnectionFactory` to "fix" issues. If a project builds its own raw client factory or uses the raw RabbitMQ Java client alongside Spring, clearly define which layer owns connection/channel lifecycles. In the raw Java client, a channel closed by a channel-level exception is **not automatically recovered** by automatic connection recovery; the application must fix the error and open a new channel.

### 6.3. Listener Container Recovery: Transient vs. Fatal Errors

With `SimpleMessageListenerContainer`:

- When the broker or network is unavailable, consumers hit non-fatal failures and the container can attempt restarts according to `recoveryInterval` or `recoveryBackoff`.
- If queues do not exist at startup, behavior depends on `missingQueuesFatal`, declaration attempts, and container settings. SMLC defaults to treating all queues missing at startup as fatal; set it to false only when delayed queue creation is genuinely acceptable.
- Permission errors, topology mismatches, or misconfigurations must be fixed directly. Connection retries cannot turn a `406 PRECONDITION_FAILED` into valid configuration.
- `DirectMessageListenerContainer` uses a different monitor/restart mechanism than SMLC; do not assume identical intervals across container types.

**Do not set `missingQueuesFatal=false` unconditionally in production.** Depending on requirements, the application should **fail fast** when essential queues are missing. Setting it to false can help when infrastructure provisions queues dynamically or the broker initializes late, provided you alert if queues remain missing past a reasonable deadline.

### 6.4. What Topology Does RabbitAdmin Recover?

When a connection is re-established, `RabbitAdmin` can re-declare exchanges, queues, and bindings registered as **Spring declarable beans** (along with framework-managed declarations per configuration). It is not a tool that discovers and repairs arbitrary queues on the broker.

Limitations:

- Existing durable queues still present on the broker do not need recreation; re-declaring must use **compatible arguments**.
- Auto-delete/exclusive queues have lifecycles tied to consumers/connections; when a connection drops, they may be deleted and require recreation under proper conditions.
- Queues/bindings created manually with external tools or runtime commands outside framework management are **not guaranteed to be recreated by RabbitAdmin**.
- Spring AMQP documentation notes that automatic declarations with `RabbitAdmin` rely on `CacheMode.CHANNEL` and are not enabled by default in `CacheMode.CONNECTION`.
- RabbitAdmin does not migrate messages between queues or change incompatible arguments on a queue holding data.

## 7. Spring Boot 3.x Configuration and Examples

The examples target Spring Boot 3.x, Spring AMQP RabbitMQ AMQP 0-9-1, and Java 17+. Use `spring-boot-starter-amqp`; set up a test RabbitMQ broker, queues, and exchanges in a vhost with appropriate permissions.

### 7.1. Full Topology for Recovery Testing

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

final class RecoveryAmqp {
    static final String WORK_X = "orders.events.x";
    static final String WORK_Q = "orders.work.q";
    static final String ROUTE = "order.created";
    static final String DLX = "orders.dead.x";
    static final String DLQ = "orders.dead.q";
    static final String DEAD_ROUTE = "order.failed";
    private RecoveryAmqp() {}
}

@Configuration
public class RecoveryTopology {
    @Bean
    Declarables recoveryDeclarations() {
        DirectExchange work = new DirectExchange(
            RecoveryAmqp.WORK_X, true, false
        );
        DirectExchange dead = new DirectExchange(
            RecoveryAmqp.DLX, true, false
        );
        Queue workQueue = QueueBuilder.durable(RecoveryAmqp.WORK_Q)
            .deadLetterExchange(RecoveryAmqp.DLX)
            .deadLetterRoutingKey(RecoveryAmqp.DEAD_ROUTE)
            .build();
        Queue deadQueue = QueueBuilder.durable(RecoveryAmqp.DLQ).build();

        return new Declarables(
            work, dead, workQueue, deadQueue,
            BindingBuilder.bind(workQueue)
                .to(work).with(RecoveryAmqp.ROUTE),
            BindingBuilder.bind(deadQueue)
                .to(dead).with(RecoveryAmqp.DEAD_ROUTE)
        );
    }
}
```

This code provides `Declarables` so Spring can auto-declare them via `RabbitAdmin` when configured properly. After connection loss and recovery, consumers and publishers still require the topology to exist on the broker; managed durable queues and bindings ensure recreation when needed. In production, consider using RabbitMQ policies for DLX instead of hardcoding queue arguments if configuration may evolve later.

### 7.2. Connection, Channel, and Listener Recovery

```yaml
# application.yml — illustrative values suited for testing, not a universal SLA
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /
    requested-heartbeat: 20s
    connection-timeout: 5s
    cache:
      channel:
        size: 30
    listener:
      type: simple
      simple:
        concurrency: 2
        prefetch: 5
        default-requeue-rejected: false
        missing-queues-fatal: true
```

In Boot 3.x applications, these properties belong to AMQP 0-9-1 configuration. Change `missing-queues-fatal` to false **only** when your operational design expects queues to become available later; always alert on missing queues. Multiple unacked messages due to prefetch can be redelivered after connection loss; increasing prefetch does not increase durability.

If you need a custom recovery interval for SMLC, configure it on the version-appropriate container or factory, such as a directly constructed container:

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.listener.SimpleMessageListenerContainer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class DedicatedRecoveryContainer {
    // Only use this style when a dedicated MessageListener bean is defined.
    // If using @RabbitListener, configure the corresponding factory instead of
    // creating an extra container reading from the same queue unintentionally.
    // The snippet below demonstrates the setRecoveryInterval API directly.
    static SimpleMessageListenerContainer example(
        ConnectionFactory factory
    ) {
        SimpleMessageListenerContainer container =
            new SimpleMessageListenerContainer(factory);
        container.setQueueNames(RecoveryAmqp.WORK_Q);
        container.setRecoveryInterval(5_000L);
        container.setMissingQueuesFatal(true);
        return container;
    }
}
```

The `example` method only illustrates setters; **it does not register a listener or start the container**. Applications using `@RabbitListener` should configure a `SimpleRabbitListenerContainerFactory` rather than creating a second container competing on the same queue.

### 7.3. Idempotent Consumer to Tolerate Redelivery

Example consumer calling a service with a database transaction and deduplication key. Assume the following tables exist:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(64) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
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
    public void apply(String eventId, String orderId) {
        int inserted = jdbc.update(
            """
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "order-projection", eventId
        );

        if (inserted == 0) {
            return; // Already processed; redelivery causes no duplicate side effects.
        }

        jdbc.update(
            """
            INSERT INTO order_projection(order_id, status)
            VALUES (?, ?)
            ON CONFLICT (order_id)
              DO UPDATE SET status = EXCLUDED.status
            """,
            orderId, "CREATED"
        );
    }
}
```

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

record OrderCreated(String eventId, String orderId) {}

@Component
public class OrderCreatedListener {
    private final ObjectMapper mapper;
    private final OrderProjectionService service;

    public OrderCreatedListener(
        ObjectMapper mapper,
        OrderProjectionService service
    ) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(queues = RecoveryAmqp.WORK_Q)
    public void onMessage(Message raw) {
        OrderCreated event;
        try {
            event = mapper.readValue(raw.getBody(), OrderCreated.class);
        } catch (Exception invalidJson) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid OrderCreated JSON", invalidJson
            );
        }

        if (event.eventId() == null || event.eventId().isBlank()
            || event.orderId() == null || event.orderId().isBlank()) {
            throw new AmqpRejectAndDontRequeueException(
                "Missing eventId/orderId"
            );
        }

        System.out.printf(
            "eventId=%s redelivered=%s%n",
            event.eventId(), raw.getMessageProperties().isRedelivered()
        );
        service.apply(event.eventId(), event.orderId());
    }
}
```

In the listener container's auto-ack mode, once `service.apply` completes normally, the container sends the ack according to configuration. If the database commits and the channel drops before the ack reaches the broker, RabbitMQ may redeliver the message; the `(consumer_name,event_id)` key prevents duplicate updates.

This example intentionally keeps all side effects **within the same database**. If the listener calls a payment service or sends an email, the database marker does not cover external side effects; you need an idempotency key on the target service or an outbox/inbox/reconciliation design.

If a consumer throws a business exception, `default-requeue-rejected=false` avoids hot requeue loops and can route the message to the configured DLQ. **Do not** treat a network error that kills a channel as a JSON error; connection/channel failures require separate diagnosis.

## 8. Observing Recovery via Application Events

Spring AMQP publishes events when a listener container encounters errors. `ListenerContainerConsumerFailedEvent` provides the reason, `fatal` flag, and exception. This single event is **not sufficient** on its own to definitively distinguish "connection lost" from "single channel closed"; cross-check broker/client logs, affected channel/connection counts, and the shutdown reason.

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitConsumerFailureLogger {
    private static final Logger log =
        LoggerFactory.getLogger(RabbitConsumerFailureLogger.class);

    @EventListener
    public void onConsumerFailed(ListenerContainerConsumerFailedEvent event) {
        log.warn(
            "Rabbit listener failed: fatal={} reason={} cause={}",
            event.isFatal(),
            event.getReason(),
            event.getThrowable() == null
                ? "<none>"
                : event.getThrowable().getClass().getName()
        );
    }
}
```

Depending on the Spring AMQP version, listener containers also publish events for consumer start/restart, missing queues, or idle state. A single connection failure can trigger **multiple events across multiple consumers**, so never equate failed event counts with the number of physical connections lost.

### 8.1. Collecting Evidence from Both Sides

| Source | Information to Capture | Decision Supported |
|---|---|---|
| Application logs | Root cause exception, shutdown signal, channel number, connection name, listener ID, correlationId | Determine channel protocol error vs. socket/connection loss |
| RabbitMQ logs | `channel.close` reply code/text, connection closed, authentication/heartbeat failure | Verify which scope the broker closed and why |
| Management UI | Connections, channels per connection, consumers per queue, connection state/blocked | Assess blast radius |
| Queue metrics | `messages_ready`, `messages_unacknowledged`, redeliver, ack/nack, DLQ depth | Assess backlog and duplicates after recovery |
| Publisher audit | `eventId`, publish attempts, confirm ACK/NACK/timeout, return, retry ID | Reconcile uncertain event publication states |
| Database/inbox | Committed `eventId`s, business version, rejected duplicate count | Verify side effects happened only the expected number of times |

In the Management UI, if **a connection disappears**, all of its channels disappear too; if only **one channel** disappears while the connection still appears with other channels, suspect a channel exception. However, in systems with connection pools, dedicated publisher connections, or multiple replicas, match the **exact connection name/client instance** rather than guessing from cluster-wide totals.

### 8.2. Connection Blocked State Does Not Mean Shutdown

When RabbitMQ hits a memory/disk alarm or flow control, publishes may slow down or stall. The connection can enter a `blocked` state while remaining open. Whether consumers/acks are affected depends on how operations share connections. Respond by checking broker resource alarms, queue depths, and producer rates; do not open unbounded extra connections to bypass protection mechanisms.

### 8.3. Signs You Are Retrying the Wrong Thing

- `406 PRECONDITION_FAILED` logs repeating every few seconds: usually a persistent topology mismatch.
- `404 NOT_FOUND` logs repeating on listener startup: queue/exchange missing or wrong vhost; verify whether RabbitAdmin is declaring properly.
- Publisher confirm timeouts rising while the TCP connection remains open: check resource alarms, routing/confirm pipeline, and broker load.
- Consumers restarting continuously while DLQ stays flat: likely connection/channel failures rather than business messages being dead-lettered.
- Redelivery spike after broker restart: unacked deliveries are being resent, requiring idempotency.

## 9. Investigation Workflow: Connection or Channel?

```mermaid
flowchart TD
    A["Publish/consume error"]
    A --> B{"Broker log: connection closed?"}
    B -->|Yes| C["Check network, heartbeat, broker/node, auth"]
    C --> D["Monitor reconnect + consumer restore"]
    B -->|Unclear / No| E{"Any channel.close reply code?"}
    E -->|404 / 403 / 405 / 406| F["Check resource, vhost, permissions, queue arguments, ack tag"]
    F --> G["Fix root cause; open new channel; re-verify"]
    E -->|No| H["Check blocked/flow control, app threads, timeouts, metrics"]
    D --> I["Reconcile unacked redeliveries and UNKNOWN publishes"]
    G --> I
    H --> I
```

### Step 1 — Determine the Scope

From a specific error, capture the exact connection name, channel number, queue, consumer tag, and timestamp. How many channels closed together? Was there a lost TCP socket or connection-level `ShutdownSignalException`, or did only one channel receive `channel.close`?

### Step 2 — Distinguish Transient from Persistent

- **Transient:** broker restart, network partition, node not ready. Use recovery/backoff and monitor infrastructure health.
- **Persistent configuration:** incompatible queue arguments, missing permissions, wrong vhost, wrong exchange name. Fix configuration/topology before retrying.
- **Uncertain publish outcome:** network dropped between publish and confirm/commit. Reconcile by `eventId` and limit duplicate emission.
- **Message business failure:** bad payload/logic. Use bounded retries and reject/DLQ; do not "fix" by opening new connections.

### Step 3 — Check Consumers and Backlog

After reconnecting, did consumers re-register? Does consumer count match expected concurrency? Are queue ready/unacked counts abnormal? Is there a redelivery spike? During a broker outage, zero consumers on a queue is expected; once the broker has recovered and consumers are still missing, investigate container/topology/permission errors.

### Step 4 — Reconcile Business Effects

A publisher missing a confirm does not prove the broker never received the message. A consumer that committed to the DB before losing an ack may receive the message again. Therefore, declare full recovery only after expected events are reconciled across producer audits, broker queues, and the consumer database—not merely because the connection reports open.

## 10. Controlled Fault Testing

Tests should run against a **dedicated RabbitMQ instance or test vhost/queues**. Never stop a production broker or alter production queue arguments for demonstration.

| Test | Fault Injection | Expected Outcome |
|---|---|---|
| **T1 — Full connection loss** | Restart the test RabbitMQ broker/container, or close the specific test connection in Management UI | All channels on the old connection drop; Spring creates a new connection/channels and restarts consumers per policy |
| **T2 — Channel 404** | Use a test channel to publish to a non-existent exchange | Broker closes that channel with `404 NOT_FOUND`; the connection and other channels can keep working |
| **T3 — Channel 406** | Create a durable test queue first, then re-declare **the same name** with a different `x-message-ttl` | Broker closes the channel issuing the redeclaration; retrying the same invalid arguments keeps failing |
| **T4 — Insufficient permissions** | Use a test account/vhost lacking resource permissions | Receives `ACCESS_REFUSED`/auth failure depending on the check point; fix permissions instead of infinite reconnects |
| **T5 — Acking wrong delivery tag** | On a raw test channel, ack a delivery tag belonging to another channel or already acked | Can receive `406 PRECONDITION_FAILED` and channel closure; other unacked messages may redeliver |
| **T6 — Connection loss with unacked consumer deliveries** | Hold a handler mid-processing and close the test connection | Unacked deliveries may redeliver after recovery; idempotency blocks duplicate side effects |
| **T7 — Connection loss while producer awaits confirm** | Cut the test connection between send and confirm receipt | Publish outcome may be UNKNOWN; do not conclude the broker never received it |
| **T8 — Auto-delete queue** | Declare an auto-delete queue via Spring beans, then drop the connection | Verify whether RabbitAdmin re-declares it after recovery and consumers re-register |
| **T9 — JSON processing error** | Send a malformed payload to a listener configured with reject/DLQ | Message is handled per policy; connection does not necessarily close |
| **T10 — Resource blocked** | Simulate a controlled broker resource alarm | Verify blocked/flow control differs from connection shutdown; measure publish latency and recovery |

### 10.1. Example Creating a `404` Channel Error in a Test Environment

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

// Standalone demonstration without Spring; run ONLY against a test broker/vhost.
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
try (Connection connection = factory.newConnection();
     Channel channel = connection.createChannel()) {
    channel.basicPublish(
        "missing.exchange.only.for.test",
        "some.key",
        null,
        "test".getBytes(StandardCharsets.UTF_8)
    );
    // The broker may send channel.close asynchronously after this call.
    // A subsequent call or ShutdownListener will observe the 404 error.
}
```

In a real test, **capture the shutdown reason/exception** and check whether the channel remains open after the broker responds; `basicPublish` not throwing immediately does not mean the broker accepted the publish. You can open **another channel on the same connection** and verify the connection still works.

### 10.2. Example Creating a `406` Channel Error in a Test Environment

```java
// Java client pseudocode; use an ISOLATED queue name in a test vhost.
channel.queueDeclare("demo.channel.406.q", true, false, false, null);

Map<String, Object> conflictingArgs = Map.of(
    "x-message-ttl", 60000
);
// Same queue name but different x-arguments => PRECONDITION_FAILED.
channel.queueDeclare(
    "demo.channel.406.q", true, false, false, conflictingArgs
);
```

The second call can trigger `406` and cause the broker to close the channel. Afterward, a new channel must be opened to continue. **Never** run this against a production queue holding data. Note that `Map` requires importing `java.util.Map` when turning this pseudocode into a Java program.

### 10.3. Post-Recovery Verification

1. A new connection appears on the broker; channel and consumer counts return to expected levels.
2. Required queues/exchanges/bindings are present, with no recurring `404/406` errors after reconnect.
3. Listeners actively receive and ack both **new** and redelivered messages, with idempotency verified.
4. Publishers resume operating; confirm ACKs/returns stabilize and UNKNOWN events are reconciled.
5. DLQ/retry backlogs are processed according to policy without uncontrolled bursts.
6. p95/p99 latency, connection/channel creation rate, and broker CPU/memory return to normal.

## 11. Reliable Systems Need More Than Auto-Reconnect

| Risk | Does Reconnect Solve It? | Additional Mechanism |
|---|---|---|
| Broker outage stops consumer delivery | **Yes, potentially**, once broker/network recover and configuration is valid | Backoff, readiness/monitoring, queue durability |
| Channel 406 from wrong queue arguments | **No** | Fix topology, migration, or policy alignment |
| Channel 404 from missing exchange/queue | **Not automatically**, unless topology is validly re-declared | RabbitAdmin, infrastructure-as-code, declare permissions |
| Producer does not know if broker received message | **No** | Publisher confirms, mandatory returns, eventId/audit, outbox |
| Consumer commits DB but loses ack | **No** | Idempotent consumer/inbox, short transactions |
| Message with business error retried repeatedly | **No** | Bounded retries, DLQ, and controlled replay |
| Broker flow control/resource alarm | **Not by opening more connections** | Shed/throttle load, drain backlog, add resource capacity |
| Message routed to wrong exchange/binding | **No** | Topology checks, publisher returns, end-to-end testing |

### 11.1. Transactions and the Uncertainty Window

If a service both updates a database and publishes to AMQP, a network outage can happen after the DB commits but before AMQP commits/confirms. Although Spring AMQP supports coordinating transactions via `channelTransacted=true`, that remains a **best-effort one-phase commit**, not a distributed atomic transaction.

For critical workflows, use a **transactional outbox**: write the business row and event intent in the **same DB transaction**, have a dispatcher publish with confirms/returns and retries, and make consumers idempotent. The dispatcher can still publish duplicates after a timeout, so an outbox does not remove the need for deduplication.

### 11.2. Limits and Backoff

A newly recovered broker can suddenly receive simultaneous consumer starts, publisher retries, and requeued messages. Do not let instances retry continuously every few milliseconds: use exponential backoff with jitter where supported, cap connections, concurrency, and replay rates, and monitor consumer capacity before draining backlogs.

Do not apply `@Retryable` or a retry template without classifying exceptions: configuration errors like `404/406/403` should not be retried repeatedly, whereas network-induced `AmqpIOException` failures can be retried after a delay. For listeners, distinguish **consumer recovery interval** from **business-message retry**—they are two separate handling layers.

## 12. Scenario Practice and Self-Check Questions

**Scenario:** A Spring Boot application uses `CachingConnectionFactory` with two listeners and one `RabbitTemplate`. At 10:00, the dashboard reports:

- Listener A loses connection and listener B stops too; broker logs report TCP connection lost.
- At 10:01, a new connection appears and both consumers re-register.
- At 10:03, the publisher starts reporting `406 PRECONDITION_FAILED - inequivalent arg 'x-message-ttl'`.
- Several orders were written to the DB, yet fewer events were recorded downstream.

**Tasks:**

1. Classify the three groups of symptoms into **connection failure**, **channel protocol error**, and **publish outcomes requiring reconciliation**.
2. Explain why both listeners stopped at 10:00, whereas at 10:03 the publisher may have only closed a single channel.
3. Identify the configurations to inspect: `RabbitAdmin`, queue arguments, `CachingConnectionFactory`, listener recovery, publisher confirms/returns.
4. Design an `eventId` reconciliation table between the DB and consumer audit, accepting that events whose confirm was lost might already have reached the broker.
5. Propose long-term fixes: topology deployment alignment, separating publisher connections if needed, outbox, and idempotency.

### Self-Check Questions

1. If the broker closes **one channel** due to `406`, do other channels on the same TCP connection close immediately?
2. When a TCP connection closes, what happens to its channels and unacked deliveries?
3. Can `Channel.basicAck(deliveryTag)` be called on a new channel using an old tag? Why or why not?
4. Why can `RabbitAdmin` help when an auto-delete queue disappears after connection loss, yet cannot fix incompatible `x-arguments`?
5. If `RabbitTemplate.send` times out before confirm, can you conclude the broker never received the message?
6. Why does Spring AMQP normally avoid using RabbitMQ Java client automatic recovery as its primary recovery layer?
7. Why can `missingQueuesFatal=false` be useful for delayed queue creation yet dangerous if it hides misconfiguration in production?
8. Why is "reconnected" status insufficient proof that asynchronous processing has fully recovered?

## 13. Key Takeaways

**A connection is the foundation holding multiple channels; a channel is the logical session for AMQP operations.** When a connection drops, every channel on it is affected; when the broker sends `channel.close` for errors such as `404` or `406`, the connection can remain alive and other channels continue working.

Spring AMQP handles connection/channel recovery via `CachingConnectionFactory`, consumer restarts via listener containers, and topology re-declaration via `RabbitAdmin`. However, **reconnecting cannot fix configuration errors**, confirm the outcome of unacknowledged publishes, or prevent duplicate side effects after redelivery. Always inspect shutdown reasons, separate transient failures from persistent errors, manage retries/DLQs carefully, and build idempotency alongside end-to-end reconciliation.

**Official References:**

- RabbitMQ — Channels (lifecycle, channel exceptions, delivery tag): https://www.rabbitmq.com/docs/channels
- RabbitMQ — Connections (heartbeat, flow control, blocked connections): https://www.rabbitmq.com/docs/connections
- RabbitMQ — Java Client API Guide (automatic recovery, channel errors): https://www.rabbitmq.com/client-libraries/java-api-guide
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- Spring AMQP — Connection and Resource Management: https://docs.spring.io/spring-amqp/reference/amqp/connections.html
- Spring AMQP — Resilience: Recovering from Errors and Broker Failures: https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html
- Spring AMQP — Message Listener Container Configuration: https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring AMQP — Consumer Events: https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html
- Spring Boot — RabbitMQ/AMQP Configuration: https://docs.spring.io/spring-boot/reference/messaging/amqp.html
