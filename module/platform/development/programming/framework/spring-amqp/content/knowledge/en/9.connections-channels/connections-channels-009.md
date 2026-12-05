# Executors, Heartbeats, Timeouts, and Connection Naming in Spring AMQP

An application can declare exchanges, queues, and bindings properly yet still suffer slow `RabbitTemplate` sends, `@RabbitListener`s stopping message consumption, or dozens of indistinguishable connections showing up in the RabbitMQ Management UI. Sometimes the root cause is not routing or payload at all, but **how the application manages connections, channels, threads, heartbeats, and timeouts**. These settings must be understood before troubleshooting connection drops or scaling up consumers.

This lesson belongs to the **Connections and Channels** chapter in the **SPRING_AMQP** module: learning RabbitMQ integration with `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practicing routing, delivery confirmations, retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing. This lesson focuses on four factors—**executors**, **heartbeats**, **timeouts**, and **connection names**—and their practical impact.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish TCP/AMQP **connections** from **channels** and explain why Spring AMQP commonly uses `CachingConnectionFactory`.
2. Identify thread groups: RabbitMQ client dispatch executor, listener container task executor, and I/O threads; distinguish the behavior of `SimpleMessageListenerContainer` vs. `DirectMessageListenerContainer`.
3. Explain how RabbitMQ and the client negotiate heartbeats, detect dead connections, and what causes false positives.
4. Choose the right timeout for TCP connect errors, channel RPCs, channel cache checkouts, or waiting for application responses.
5. Assign observable connection names using `ConnectionNameStrategy`, and correlate those names in the RabbitMQ Management UI and logs.
6. Practice verifying disconnects, slow consumers, timeout errors, and executor saturation without confusing them with routing or business retry errors.

## 2. Connections and Channels: Two Resources with Different Lifecycles

AMQP 0-9-1 uses a **connection** (typically a long-lived TCP connection) to carry multiple logical **channels**. Channels allow publish/consume flows to operate independently on the same connection without opening a new socket for every message.

~~~mermaid
flowchart LR
    A["Spring application"] --> F["CachingConnectionFactory"]
    F --> C["AMQP connection<br/>TCP/TLS socket"]
    C --> CH1["Channel 1<br/>RabbitTemplate publish"]
    C --> CH2["Channel 2<br/>Listener A"]
    C --> CH3["Channel 3<br/>Listener B"]
    CH1 --> R["RabbitMQ broker"]
    CH2 --> R
    CH3 --> R
~~~

| Component | Nature | Typical Lifecycle | On Failure |
|---|---|---|---|
| **Connection** | Network connection and AMQP session to the broker | Long-lived, usually reused | Losing a connection affects all channels running over it |
| **Channel** | Logical session multiplexed on a connection | Can be cached and reused | A channel-level AMQP error can close just that channel |
| **RabbitTemplate** | High-level API for sending/receiving messages | Shared singleton bean | Borrows and returns channels through the connection factory per operation |
| **@RabbitListener container** | Manages consumers, channels, and delivery handling | Active while the application runs | Has consumer/channel recovery mechanisms depending on config |
| **CachingConnectionFactory** | Spring AMQP's connection manager and channel cache | Typically an application bean | Reconnects and grants new channels when appropriate |

The common default of `CachingConnectionFactory` is **caching channels over a shared connection** (`CacheMode.CHANNEL`). `channelCacheSize` is **the number of idle channels that can be retained in the cache**, not inherently a limit on active channels in use. When a positive `channelCheckoutTimeout` is enabled, cache size can become the per-connection channel limit; callers must wait for an available channel or time out.

A channel closed due to `404 NOT_FOUND` when declaring/consuming a non-existent resource **does not necessarily close the entire TCP connection**. Conversely, losing the socket/connection affects every channel on that connection. Read the actual cause in logs rather than calling every error a "RabbitMQ disconnect".

### Do Not Open a New Connection Per Message

Creating a connection costs handshakes, authentication, socket resources, and threads. Opening a connection for every `convertAndSend` is expensive and causes connection churn. Normally, use a managed `RabbitTemplate` bean and `ConnectionFactory`, avoiding opening/closing connections manually on every HTTP request.

If an application has heavy publishing, many consumers, or broker resource alarms/flow control, consider **separate connections for publishers and consumers** to reduce mutual interference. However, splitting connections alone does not solve channel exhaustion or insufficient consumer capacity.

## 3. Executors: Identifying Which Thread Actually Runs the Work

The word "executor" in Spring AMQP usually refers to **two different layers**. Misconfiguring an executor or allocating too few threads can slow down listeners, stall callbacks, and even make connection failures harder to diagnose.

| Executor / Thread | Who Manages It? | Primary Responsibility | What to Observe |
|---|---|---|---|
| **RabbitMQ Java client executor** | Client or `CachingConnectionFactory.setExecutor(...)` | Dispatches consumer deliveries/callbacks from client to container | Thread count, task queue, callback delays |
| **Listener container TaskExecutor** | `SimpleMessageListenerContainer` / `DirectMessageListenerContainer` | For SMLC, runs listener invokers; for DMLC, serves supporting/monitoring tasks | Required consumer count, business logic execution time |
| **Client socket/I/O threads** | RabbitMQ Java client and its thread factory | Reads/writes network frames, handles protocol | Socket errors, CPU, network, and I/O failures |
| **Application business executor** | Application by design | Async work handed off by listeners | Timeouts/cancellation, idempotency, and ACK timing |

### 3.1. SimpleMessageListenerContainer (SMLC)

With `SimpleMessageListenerContainer`, threads from the **RabbitMQ client executor** receive/dispatch deliveries into the container machinery; SMLC's **`TaskExecutor`** runs the listener invokers and invokes `@RabbitListener` logic. If you configure `concurrentConsumers = 4` and give SMLC a non-scalable thread pool of only 2 threads, invokers can starve for threads.

~~~mermaid
flowchart LR
    NET["RabbitMQ client<br/>receives delivery"] --> CLIENT["Client dispatch executor"]
    CLIENT --> BRIDGE["SimpleMessageListenerContainer"]
    BRIDGE --> APP["Container TaskExecutor"]
    APP --> L["@RabbitListener<br/>business processing"]
~~~

Therefore, **raising concurrency without increasing suitable execution capacity** can lower throughput or create unintended queuing. Consumer count must be balanced against CPU, database connection pools, downstream APIs, and prefetch—not just thread counts.

### 3.2. DirectMessageListenerContainer (DMLC)

With `DirectMessageListenerContainer`, `@RabbitListener` callbacks execute **directly on the RabbitMQ client's dispatch thread**. DMLC's `TaskExecutor` primarily handles container monitoring tasks. If a listener blocks for long or the client executor runs short on threads, other consumers can be impacted. Thus, when using DMLC, pay close attention so the **client executor** can serve total consumers across the connection factory.

~~~mermaid
flowchart LR
    NET["RabbitMQ client<br/>delivery"] --> EXEC["Client dispatch executor"]
    EXEC --> DMLC["DirectMessageListenerContainer"]
    DMLC --> L["@RabbitListener<br/>invoked directly"]
    MON["Container TaskExecutor"] -.->|"monitor tasks"| DMLC
~~~

You cannot fix a DMLC stalled on callbacks merely by raising the listener's `taskExecutor` using SMLC reasoning. Before tuning thread pools, verify `spring.rabbitmq.listener.type` or the actual container type.

### 3.3. Signs of Thread Starvation and How to Choose a Pool

Common symptoms include rising queue depth, registered consumers with low throughput, thread dumps showing many waiting callbacks, or constantly full executor queues. Distinguish clearly:

- Shortage of client dispatch threads: deliveries/callbacks reaching containers are delayed.
- Shortage of SMLC invoker threads: listener logic lacks enough workers to execute.
- Long-blocking business logic: threads are active but waiting on DB/APIs or locks.
- Broker flow control or network/connection issues: enlarging executors will not cure the root cause.

If multiple connections exist, the client by default may create a separate executor per connection, driving up thread counts sharply. Using a **shared executor** is an option when total load is understood and enough threads are provisioned. Do not pick an overly tiny pool to "save threads" and choke every consumer.

Pool sizes in the examples below are for hands-on practice only; measure load, connection count, total consumers, blocking, and queuing to decide real values.

## 4. Configuring Executors in Spring AMQP

### 4.1. Client Executor on CachingConnectionFactory

For applications that **own their connection factory configuration**, you can pass a Spring `ThreadPoolTaskExecutor` to `CachingConnectionFactory.setExecutor`. The example below shows wiring the beans; host, credentials, and TLS settings must match your real environment.

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class RabbitConnectionConfiguration {

    @Bean
    ThreadPoolTaskExecutor rabbitClientExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(24);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("rabbit-client-");
        return executor;
    }

    @Bean
    CachingConnectionFactory rabbitConnectionFactory(
            Environment environment,
            ThreadPoolTaskExecutor rabbitClientExecutor) {

        String host = environment.getRequiredProperty("spring.rabbitmq.host");
        String username =
                environment.getRequiredProperty("spring.rabbitmq.username");
        String password =
                environment.getRequiredProperty("spring.rabbitmq.password");

        CachingConnectionFactory factory =
                new CachingConnectionFactory(host);
        factory.setUsername(username);
        factory.setPassword(password);
        factory.setRequestedHeartBeat(20); // Seconds; still subject to negotiation.
        factory.setConnectionTimeout(5_000); // Milliseconds.
        factory.setExecutor(rabbitClientExecutor);
        factory.setChannelCacheSize(25);
        factory.setConnectionNameStrategy(
                connectionFactory -> "orders-service:consumer"
        );
        return factory;
    }
}
~~~

**Important:** A manually defined `CachingConnectionFactory` bean replaces or changes how Spring Boot auto-configures the factory. The snippet above **does not automatically retain** other Boot settings such as TLS, cluster addresses, credentials providers, or publisher confirms. Do not copy it into a running app assuming all Boot properties still transfer to the manual bean. If you only need heartbeat/timeout and connection naming, prefer **built-in Spring Boot properties and a `ConnectionNameStrategy` bean** as shown later.

Spring AMQP supports `setExecutor(Executor)` on `AbstractConnectionFactory`; you can pass an appropriate `ExecutorService` or `ThreadPoolTaskExecutor`. With a `ThreadPoolTaskExecutor` declared as a `@Bean`, Spring invokes initialization via the bean lifecycle, so the example does not need a manual `initialize()` call. When managing an executor manually, the application must also manage its **shutdown lifecycle**. For Spring-managed `ThreadPoolTaskExecutor` beans, configure shutdown and monitor the pool according to application stop behavior.

### 4.2. TaskExecutor for SimpleRabbitListenerContainerFactory

If the goal is tuning threads that **execute SMLC listener logic**, configure a dedicated listener factory:

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class OrderListenerConfiguration {

    @Bean
    ThreadPoolTaskExecutor orderListenerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("orders-listener-");
        return executor;
    }

    @Bean
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory,
            ThreadPoolTaskExecutor orderListenerExecutor) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setTaskExecutor(orderListenerExecutor);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(8);
        return factory;
    }
}
~~~

Use that factory on the listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @RabbitListener(
        queues = "orders.created.q",
        containerFactory = "ordersListenerFactory"
    )
    public void handle(String payload) {
        // Business processing; check idempotency in case of redelivery.
        System.out.println(payload);
    }
}
~~~

For `orders.created.q` to actually receive messages, an exchange/binding and a producer sending to the right route must still exist. Enlarging the executor does not create queues/bindings or fix message converter errors.

**Note:** Defining a custom listener container factory may bypass some Spring Boot auto-configuration customizations (such as retries, converters, observations, ack mode) if you do not use the corresponding configurer. In Boot apps, consider using `SimpleRabbitListenerContainerFactoryConfigurer` for your **exact Boot version** and overriding only the needed task executor/concurrency.

## 5. Heartbeat: Detecting an Unresponsive Peer

Heartbeats in AMQP 0-9-1 are a **protocol-level mechanism for detecting dead network connections**, not a business health check of `@RabbitListener`.

Suppose client and broker established a connection with **heartbeat timeout = 20 seconds**:

~~~mermaid
sequenceDiagram
    participant C as Spring / RabbitMQ client
    participant B as RabbitMQ broker
    Note over C,B: Negotiated heartbeat timeout = 20 seconds
    C->>B: AMQP frame / heartbeat when connection is idle
    B-->>C: AMQP frame / heartbeat
    Note over C,B: Heartbeat interval is typically ~10 seconds
    B--xC: Packet loss / network drop
    Note over C: No valid traffic within deadline
    C->>C: Mark connection unresponsive
    C->>B: Attempt new connection (per recovery mechanism)
~~~

Several key rules:

- **The configured value is the heartbeat timeout**, typically in **seconds**, not "how often to send a frame". Heartbeat frames are normally sent at roughly **half** the timeout when traffic is absent.
- **Valid AMQP traffic also counts as a heartbeat**; you will not necessarily see separate heartbeat frames on a connection continuously publishing/consuming.
- The timeout is **negotiated between client and server** when opening the connection. Do not interpret `requestedHeartbeat=20` as meaning the broker always accepts 20 regardless of server settings.
- Client and broker can close the connection upon detecting an unresponsive peer; Spring AMQP then runs connection/consumer recovery if conditions allow.
- Heartbeats do not guarantee messages were persisted by the broker or processed by consumers; that requires publisher confirms, consumer acknowledgements, and duplicate handling.

### 5.1. Negotiation Mechanism

With the RabbitMQ Java client's algorithm, if **both values are non-zero**, the resulting timeout is the **smaller** value. If **one side is 0**, the result is the **larger** value. Therefore, to **disable heartbeats** with 0, **both sides** must agree on 0; disabling is discouraged in normal systems.

| Broker Proposed | Client Requested | Negotiated Timeout |
|---|---|---|
| 60 seconds | 20 seconds | **20 seconds** |
| 30 seconds | 60 seconds | **30 seconds** |
| 60 seconds | 0 seconds | **60 seconds** |
| 0 seconds | 0 seconds | **0 seconds (disabled)** |

RabbitMQ commonly proposes a default of 60 seconds, yet **you must verify the actual negotiated value for each connection** on your broker. A value that is too low (especially below a few seconds) easily causes false positives during CPU spikes, network congestion, or temporary flow control. RabbitMQ documentation recommends avoiding very low settings and often considers roughly 5–20 seconds reasonable for many environments; choose values based on real measurement.

### 5.2. Heartbeats Do Not Replace TCP Keepalive or Health Checks

| Mechanism | What Does It Detect? | What Does It Not Solve? |
|---|---|---|
| AMQP heartbeat | Connection peer stopped exchanging frames within the deadline | Listener business deadlocks, bad payloads, backlog |
| TCP keepalive | Idle socket/network peer unresponsive per OS settings | Successful publish or consumer ack |
| Application health/metrics | Service health as defined by the app | Does not by default replace protocol dead-connection detection |
| Publisher confirms | Broker confirms handling a publish per confirm protocol | Consumer completed business transaction |

Heartbeats generate small periodic traffic, which can also help prevent proxies/load balancers from closing idle connections prematurely. Even so, cross-check timeouts on **load balancers, firewalls, NATs, and RabbitMQ itself**. If a network layer severs the socket sooner than the heartbeat interval, the connection can still drop.

A listener stuck on a database query **does not necessarily** cause heartbeats to fail immediately: network/client heartbeats run separately from business threads. Monitor `messages_unacknowledged`, listener duration, thread dumps, and network status independently.

## 6. Timeouts: Similar Names, Different Clocks

When encountering `TimeoutException` or `AmqpTimeoutException`, do not raise every timeout at once. Identify **which operation is waiting**, **what condition it waits for**, and **which layer owns the configuration**.

| Timeout Type | Scope | Typical Property / API | Symptom When Expired |
|---|---|---|---|
| **TCP connect timeout** | Establishing the socket to RabbitMQ | `spring.rabbitmq.connection-timeout` / `setConnectionTimeout(...)` | Cannot open connection to host/port |
| **AMQP handshake timeout** | Completing protocol handshake after socket opens | RabbitMQ Java client `setHandshakeTimeout(...)`; broker `handshake_timeout` | TCP connected, but AMQP session fails to form |
| **Channel RPC continuation timeout** | Waiting for reply to a synchronous AMQP command on a channel | `spring.rabbitmq.channel-rpc-timeout` if Boot version supports it | Declare/operation awaiting reply fails to finish in time |
| **Channel checkout timeout** | Waiting for an available channel from `CachingConnectionFactory` | `spring.rabbitmq.cache.channel.checkout-timeout` / `setChannelCheckoutTimeout(...)` | Wait expires when active channel limit is reached |
| **RabbitTemplate reply timeout** | Waiting for response in request/reply pattern | `spring.rabbitmq.template.reply-timeout` | Request sent but no application response arrived in time |
| **RabbitTemplate receive timeout** | Waiting when actively polling via `receive(...)` | `spring.rabbitmq.template.receive-timeout` | Polling failed to retrieve a message before deadline |
| **Listener receive timeout** | Waiting for delivery/batch in listener container | `spring.rabbitmq.listener.simple.receive-timeout` per version | No message arrived in wait window; does not prove connection loss |
| **Heartbeat timeout** | Waiting for AMQP traffic from peer | `spring.rabbitmq.requested-heartbeat` + broker setting | Connection may be considered unresponsive |

**Do not confuse socket connect timeout with total connection retry duration.** An operation may try multiple addresses, apply retries/backoff, or spend extra time on DNS/TLS/handshake depending on configuration. A single step's timeout does not guarantee the entire workflow finishes within one single bound.

**Do not confuse reply timeout with publisher confirms.** Request/reply timeout is about another application failing to reply in time; publisher confirm is about the broker handling the publish. A successfully confirmed publish can still fail to receive a business reply.

### 6.1. Spring Boot AMQP 0-9-1 Example

For **Spring Boot 3.x** versions with the corresponding `spring.rabbitmq.*` properties:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: app
    password: CHANGE_ME
    virtual-host: /
    connection-timeout: 5s
    requested-heartbeat: 20s
    channel-rpc-timeout: 10s
    cache:
      channel:
        size: 25
        checkout-timeout: 2s
    template:
      reply-timeout: 3s
~~~

The example uses **placeholder** credentials; in real apps retrieve secrets from a secret manager and never commit passwords to repositories. Values 5s/20s/10s/2s/3s **illustrate different settings and scopes**, not optimal settings or verbatim production recommendations.

Setting a non-zero `checkout-timeout = 2s` can turn `cache.channel.size` into a **limit on concurrently used channels** in the applicable cache mode. With many listeners holding long-lived channels, setting size too low can make publishers wait for channels and time out. If you do not need a hard limit, understand cache defaults and broker `channel_max` before enabling checkout timeout.

**Version note:** Spring Boot may change starters, namespaces, or auto-configuration mechanisms across newer generations. When using Spring AMQP with RabbitMQ AMQP 0-9-1, verify the **exact Spring Boot/Spring AMQP version in use**, consulting matching docs rather than copying properties from a "latest" page. Some names in the table above may not exist in older branches.

### 6.2. Java Client Example When Managing the Factory Directly

~~~java
import com.rabbitmq.client.ConnectionFactory;

public class RabbitClientOptions {

    public static ConnectionFactory create() {
        ConnectionFactory clientFactory = new ConnectionFactory();
        clientFactory.setHost("localhost");
        clientFactory.setPort(5672);
        clientFactory.setRequestedHeartbeat(20); // Seconds.
        clientFactory.setConnectionTimeout(5_000); // Milliseconds.
        clientFactory.setHandshakeTimeout(10_000); // Milliseconds.
        return clientFactory;
    }
}
~~~

This is the **underlying RabbitMQ Java client factory**, distinct from `org.springframework.amqp.rabbit.connection.ConnectionFactory`. In Spring Boot apps, you usually do not need to instantiate it manually; do so only when tuning APIs that Boot/Spring AMQP do not map. If using this factory to build `CachingConnectionFactory`, you must manage credentials, TLS, recovery, connection names, and all other parameters.

## 7. Connection Names: Turning an Opaque Connection into Operational Insight

In the RabbitMQ Management UI, a connection can appear with IP/port, user, virtual host, protocol, channel count, and **client-provided name**. Connection names help distinguish instances, roles, or environments when many applications connect to the broker.

Example naming convention:

~~~text
orders-service/staging/instance-2/consumer
orders-service/staging/instance-2/publisher
billing-service/production/instance-7/consumer
~~~

Names help operators answer "which service owns this connection?" without guessing from container IPs. However, **a connection name is a human-readable label, not a mandatory unique ID**. Two connections can share the same name; never use that name as a unique key for RabbitMQ HTTP API calls or to pinpoint an exact TCP socket.

### 7.1. ConnectionNameStrategy with Spring Boot Auto-Configuration

In Spring Boot RabbitMQ AMQP 0-9-1 generations supporting this integration, a `ConnectionNameStrategy` bean can be auto-detected by Spring Boot and attached to the auto-configured `CachingConnectionFactory`:

~~~java
import org.springframework.amqp.rabbit.connection.ConnectionNameStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class RabbitConnectionNameConfiguration {

    @Bean
    ConnectionNameStrategy connectionNameStrategy(Environment environment) {
        String application = environment.getProperty(
                "spring.application.name", "spring-amqp-service"
        );
        String profile = environment.getProperty(
                "app.environment", "local"
        );
        String instance = environment.getProperty(
                "app.instance-id", "instance-unknown"
        );

        return connectionFactory ->
                application + "/" + profile + "/" + instance;
    }
}
~~~

When using this snippet, populate `app.environment` and `app.instance-id` from your deployment metadata if you need to distinguish instances. For example, on Kubernetes, you can map the pod name into a property via environment variables and proper config binding; avoid putting passwords, tokens, full connection URIs, or personal data into connection names.

In Spring AMQP, `setConnectionNameStrategy(...)` also works if you instantiate `CachingConnectionFactory` directly. When using a separate publisher connection via Spring AMQP's mechanism, the publisher connection may receive a suffix such as `.publisher` depending on framework configuration. Check **actual** connection names on the broker, since configuration and versions can vary.

### 7.2. Do Not Mix Up Connection Name with Consumer Tag

| Value | Attached To | Purpose |
|---|---|---|
| **connection name** | AMQP connection | Identify application/instance/role in operations |
| **broker connection identity** | Specific connection | Uniquely distinguish and act on a real connection |
| **channel number** | Channel within a connection | Logical channel identifier, meaningful only within that connection |
| **consumer tag** | Consumer subscription on a channel | Identify consumer registration |
| **messageId/correlationId** | Message/workflow | Track publish/consume and business correlation |

Connection names **do not replace** message IDs for deduplication, consumer tags for subscription management, or channel numbers for delivery ACKs.

## 8. Combining Executors, Heartbeats, Timeouts, and Naming in One System

Suppose an order-processing service has **4 consumers**, a `RabbitTemplate` publishing downstream events, and a RabbitMQ broker behind a load balancer:

~~~mermaid
flowchart TD
    APP["orders-service<br/>instance-2"]
    APP --> CF["CachingConnectionFactory<br/>name: orders-service/staging/instance-2"]
    CF --> CLIENT["Client executor<br/>dispatch callbacks"]
    CF --> CON["AMQP connection<br/>heartbeat negotiated"]
    CON --> CH["Channels<br/>publish / consumers"]
    CLIENT --> SMLC["SimpleMessageListenerContainer"]
    SMLC --> TASK["Listener TaskExecutor<br/>4–8 workers"]
    TASK --> WORK["@RabbitListener<br/>business handler"]
    CH --> BROKER["RabbitMQ cluster"]
    BROKER --> METRICS["Connections / Channels / Queue metrics"]
~~~

A configuration might include:

- **Connection name** to identify the right instance in Management UI.
- **Heartbeat** matched to network characteristics to detect dead sockets.
- **Connection timeout** to avoid waiting excessively when the broker is unreachable.
- **Channel RPC timeout** to avoid waiting indefinitely on operations expecting responses.
- **Client executor** sized to dispatch callbacks across total connections/consumers.
- **SMLC task executor** sized to handle listener invokers, while still bounding concurrency to database/downstream capacity.
- **Publisher confirms and consumer acknowledgements** for reliability requirements; they are not automatically created by changing timeouts.

These settings interact with each other, yet **you cannot derive one value from another**. For example, a 20-second heartbeat does not mean `RabbitTemplate.convertAndSend` must always finish within 20 seconds or that a consumer finishes processing within 20 seconds.

## 9. Connection Loss and Recovery: What Gets Recovered?

When the broker restarts, the network drops, or a proxy closes the socket, the application may have to:

1. Detect the failed connection via network/heartbeat/exceptions.
2. Close or discard invalid channel/connection resources.
3. Open a new connection and restore channels and consumer registrations.
4. Re-declare application-owned topology if `RabbitAdmin` is configured.
5. Resume receiving messages, handle redeliveries, and reconcile unconfirmed publishes.

Spring AMQP has its own connection/channel recovery mechanism, and by default typically **disables RabbitMQ Java client automatic recovery** so two recovery layers do not interfere with each other. Do not manually enable both assuming "two recovery layers are safer". If you need to alter recovery behavior, consult docs for your exact version and test broker restarts/network partitions.

### Recovery Does Not Mean Exactly-Once

During a disconnect window, a producer may have written bytes yet **not received a confirm**. After reconnecting, the producer cannot be certain whether the old message was accepted by the broker. Resending may cause duplicates; not resending may drop the event.

For consumers, messages delivered but not acked before the connection broke may be redelivered. **Delivery tags are channel-scoped** and must not be used as stable business event IDs across reconnects. A reliable design needs:

- Publisher confirms and state tracking/outbox when needed.
- Stable idempotency keys on events and duplicate handling at consumers.
- Bounded retries/backoff; dead-lettering for failed messages by design.
- Observability over connection state, unacked counts, DLQs, and business outcomes.

### Connection Blocked Differs from Connection Disconnected

RabbitMQ can signal **connection.blocked** when the broker faces resource pressure, such as memory/disk alarms. The TCP connection can remain open and heartbeats continue as a separate concern, yet publishing may be paused/throttled. Spring AMQP emits events such as `ConnectionBlockedEvent` and `ConnectionUnblockedEvent` in supported versions.

If publishers and consumers share the same blocked connection, the application can suffer cascading disruption; consider separating publish/consume connections per framework guidance and transaction semantics. Do not treat every publish delay as "heartbeat too high" and lower timeouts trying to cure a broker memory alarm.

## 10. Common Error Diagnostic Table

| Symptom | Primary Hypothesis | How to Verify |
|---|---|---|
| `Connection refused` or connect timeout | Wrong host/port, broker down, blocked network/firewall | Check endpoint, DNS, port, broker logs, and connection timeout |
| Socket connects yet handshake fails | TLS/AMQP handshake, authentication, virtual host, timeout | Compare broker/client logs, TLS config, permissions/vhost, and handshake |
| Connections frequently close due to missed heartbeat | Unstable network, timeout too low, CPU/I/O stall, proxy | Read logs on both sides, negotiated heartbeat, network metrics |
| Consumers remain registered yet process slowly | Executor starved of threads, listener blocking, prefetch, slow downstream | Thread dumps, executor metrics, queue ready/unacked |
| `AmqpTimeoutException` acquiring channel | Checkout timeout enabled yet channel cache/limit insufficient | Check in-use/idle channels, checkout timeout, concurrency |
| Channel RPC timeout | Broker failed to reply in time to an operation needing a response | Check pending operation, broker load, and client timeout |
| Request/reply timeout | Consumer/RPC responder failed to reply in time | Cross-check replyTo/correlationId, consumer logs, and reply timeout |
| `404 NOT_FOUND`, channel closed | Exchange/queue does not exist for operation | Check resource name, vhost, topology declarations; do not raise heartbeat |
| `406 PRECONDITION_FAILED` | Queue/exchange declared with incompatible properties | Compare actual durable/type/arguments; plan migration |
| Management UI makes it hard to tell which service owns a connection | Missing connection name strategy or poor naming | Set readable connection names; verify names after reconnect |
| Enlarged thread pool yet queue depth does not drop | Bottleneck is DB, downstream, broker flow control, or logic | Measure end-to-end throughput, ack latency, and resources |

A log error like "Consumer raised exception" also requires checking **message body, converter, business exception, and ack/requeue policy**; it is not an executor or heartbeat failure just because the listener stopped processing messages.

### A Repeatable Diagnostic Sequence

1. Inspect application and RabbitMQ logs over **the same time window**, looking for connection/channel errors, blocked/unblocked events, and listener exceptions.
2. In Management UI for the right virtual host, check connection names, negotiated heartbeat, channel count, and consumers.
3. Confirm the exact **container type** (simple/direct), concurrency, active executor, and thread states.
4. Pinpoint **which timeout fired**: connect, handshake, channel RPC, checkout, or reply; identify where the operation waited.
5. Correlate queue ready/unacked counts, publisher confirms, retries/DLQ, broker alarms, and network proxies.
6. Change one setting at a time in a test environment and measure before/after; avoid changing heartbeats, executors, and all timeouts at once because you will not know which factor mattered.

## 11. Hands-on Lab A — Reading Connections and Channels in RabbitMQ

**Goal:** demonstrate that multiple channels can share one connection and that connection names identify services.

1. Create a Spring AMQP application with a `RabbitTemplate` and at least one `@RabbitListener` on a declared test queue.
2. Configure `ConnectionNameStrategy` so connections carry labels like `orders-service/lab/instance-1`.
3. Publish a few messages and open the RabbitMQ Management UI in the matching vhost.
4. Observe **Connections** and **Channels** counts. Identify publisher/consumer channels where broker/UI displays sufficient detail.
5. Compare results against the false assumption: "every message send creates a new connection".

**Expected result:** the app uses a cached connection by design, while operations create/reuse channels. Connection names help identify services, though they are not unique socket IDs.

## 12. Hands-on Lab B — Observing Heartbeats and Reconnects

**Goal:** understand when connection loss is detected and distinguish it from message processing failures.

1. Use RabbitMQ and the application in a test environment; enable appropriate connection/recovery logging.
2. Set a suitable requested heartbeat, such as `20s`, then verify the **actual negotiated value** on the broker.
3. Ensure the listener consumes from a durable queue and send messages with clear messageIds.
4. Simulate a **network outage or broker restart** in a recoverable environment; record timestamps for connection lost logs, reconnect, and listener becoming active again.
5. Send a message while disconnected and inspect confirm/publish status; do not infer `convertAndSend` "succeeded" just because no immediate exception appeared.
6. Observe whether unacked messages redeliver; verify idempotent handling.

**Note:** never trigger outages on production or unauthorized shared brokers. Heartbeats help detect connection failures, but do not guarantee the app automatically replays every business operation.

## 13. Hands-on Lab C — Identifying Executors and Timeout Types

### 13.1. Executors

Create a `SimpleRabbitListenerContainerFactory` with concurrency 4 and executor `orders-listener-`. Log `Thread.currentThread().getName()` inside the listener to confirm which thread runs the logic. Switch to DMLC in a test environment and observe different thread names; at that point inspect the **client dispatch executor**, rather than assuming the SMLC pool still drives callbacks the same way.

Do not judge throughput solely from thread names: measure task queues, active threads, message latency, and downstream wait times.

### 13.2. Timeouts

| Test | Expected Effect | What to Observe |
|---|---|---|
| Wrong host/port only | Cannot establish connection; connect timeout/refused | Connection error, **not** reply timeout |
| Small channel checkout timeout, overly low channel limit | Callers may wait for channels and expire | `AmqpTimeoutException`/cache metrics and concurrency |
| RPC responder intentionally slower than `reply-timeout` | Request/reply caller may time out | Business reply missing even though publish may be confirmed |
| Consumer processes very slowly | Queue/unacked rises while listener stays running | Thread dumps, business latency; do not assume connection died |
| Block test network path | Heartbeat/network detects dead peer | Reconnect logs and negotiated heartbeat |

Run each experiment independently, changing only the condition being observed. For application timeouts, restore appropriate settings immediately after testing.

## 14. Self-Check Exercises

### Exercise 1 — Cache and Channels

`channelCacheSize=10` while `channelCheckoutTimeout=0`. Does the system **never** create more than 10 concurrent channels?

**Answer:** No. In the common channel cache mode, size is the number of channels **retained for reuse**, not a hard cap when checkout timeout is 0. Inspect broker `channel_max` and factory settings.

### Exercise 2 — SMLC and DMLC

You switch a listener from SMLC to DMLC. The listener processes slowly despite enlarging the container's `taskExecutor`. Which executor should you check first?

**Answer:** The RabbitMQ client executor serving delivery callbacks, because DMLC invokes the listener directly on client threads. Also check business blocking and concurrency.

### Exercise 3 — Heartbeat Negotiation

Broker proposes 60 seconds, client requests 20 seconds. Which value is used? If the client requests 0, does that disable heartbeats?

**Answer:** Usually 20 seconds is negotiated when both are non-zero; requesting 0 while the broker proposes 60 does **not** disable heartbeats. To disable, both sides must set 0, which is discouraged in normal operations.

### Exercise 4 — Distinguishing Timeouts

`RabbitTemplate.convertSendAndReceive(...)` publishes the request, yet the peer does not reply within 3 seconds. Should you inspect `connection-timeout` or `reply-timeout`?

**Answer:** `reply-timeout` reflects waiting for the business response. Connection timeout only applies when opening the socket; a successful publish does not guarantee a reply arrives.

### Exercise 5 — Are Connection Names Unique?

Two replicas both set `connection_name=orders-service`. Can this string be used as a key to close one exact connection via the RabbitMQ HTTP API?

**Answer:** No. It is a display label, not a unique connection identifier; use the proper broker/API identifier, and include instance/role for clearer observability.

### Exercise 6 — Connection Loss While Waiting for Confirm

A producer sends a message and the connection drops right before receiving the publisher confirm. After reconnecting, can it resend immediately and be sure no duplicate occurs?

**Answer:** You cannot be sure. The broker may have accepted the message while the confirm never reached the producer. Outbox/publish state and consumer idempotency are required to handle uncertain outcomes.

### Exercise 7 — Starved Thread Pool or Slow Broker?

Queue backlog grows, yet RabbitMQ Management UI shows healthy connections and normal heartbeats. Name at least three possibilities.

**Hint:** listener blocking on DB/APIs; executor starved of threads; unsuitable prefetch/concurrency; broker flow control; message processing errors and requeues. Healthy heartbeats do not prove business processing is healthy.

## 15. Pre-Deployment Checklist

- [ ] Verify exact Spring Boot/Spring AMQP/RabbitMQ Java client versions and listener container type.
- [ ] Use long-lived connections via the connection factory; avoid opening a connection per publish.
- [ ] Monitor connection/channel counts, channel cache, and broker channel limits.
- [ ] Distinguish RabbitMQ **client executor** from **listener task executor**; allocate enough threads for concurrency and SMLC/DMLC model.
- [ ] Use readable thread names to correlate logs and thread dumps.
- [ ] Choose heartbeats matching network conditions and verify actual negotiated values; avoid ultra-low values or disabling arbitrarily.
- [ ] Check load balancers, proxies, NATs, and TCP keepalive if idle connections drop.
- [ ] Distinguish connect timeout, handshake timeout, channel RPC timeout, channel checkout timeout, and reply timeout.
- [ ] If enabling channel checkout timeout, understand how it turns cache size into an active usage limit.
- [ ] Provide `ConnectionNameStrategy` with application/environment/instance/role, excluding secrets and never treating it as a unique ID.
- [ ] Monitor broker blocked/unblocked events, listener latency, queue ready/unacked, and connection recovery.
- [ ] Test broker restarts/network drops, unconfirmed publishes, and consumer redeliveries; ensure proper retry and idempotency mechanisms.
- [ ] If creating `CachingConnectionFactory` manually, verify TLS, credentials, cluster addresses, confirms/returns, and executor shutdown.

## 16. Official References

The following resources are helpful when configuring; select the exact branch/version your application uses:

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): connection factory, channel cache, connection naming, and recovery.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): roles of client executor and listener task executor.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): concurrency, task executor, timeouts, and container attributes.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/3.4/reference/messaging/amqp.html): auto-configuration and `spring.rabbitmq.*` on Boot 3.4.
- [Spring Boot 3.4 — Application Properties](https://docs.spring.io/spring-boot/3.4/appendix/application-properties/index.html): property names and meanings.
- [RabbitMQ — Heartbeats](https://www.rabbitmq.com/docs/heartbeats): negotiated timeouts, frame intervals, and network failures.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): connection/channel lifecycle, threading, and recovery.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): broker-side timeouts and limits.

**Remember:** **Executors** determine which threads run callbacks and listeners; **heartbeats** detect unresponsive connection peers; **timeouts** bound waiting for specific operations; **connection names** help operations identify connections. These four elements complement one another, but do not replace routing, publisher confirms, consumer acknowledgements, or idempotent processing. Understanding these boundaries helps you diagnose Spring AMQP incidents faster and operate RabbitMQ systems safely and observably.
