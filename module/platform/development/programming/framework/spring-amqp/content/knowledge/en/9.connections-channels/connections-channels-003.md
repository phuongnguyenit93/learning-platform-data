# CacheMode.CHANNEL vs. CacheMode.CONNECTION

**Chapter:** Connections and Channels

**Scope:** Spring AMQP (`spring-rabbit`) connecting to RabbitMQ via `CachingConnectionFactory`.

When integrating RabbitMQ with Spring AMQP, an application may have multiple threads calling `RabbitTemplate` and multiple `@RabbitListener`s running concurrently. Opening a new TCP connection and AMQP channel for every operation costs extra connection setup time, broker resources, and I/O threads. `CachingConnectionFactory` helps reuse resources, but **it has two cache modes serving different needs**:

- **`CacheMode.CHANNEL`** (default): reuses **channels** over a **shared connection**.
- **`CacheMode.CONNECTION`**: reuses both **connections** and **each connection's own channels**.

This lesson explains the mechanics, selection criteria, configuration, impact on `RabbitAdmin`, system resources, publisher confirms, listeners, and practical operations. After this lesson, you can accurately interpret `channelCacheSize`, `connectionCacheSize`, `connectionLimit`, and `channelCheckoutTimeout`, and diagnose slowdowns caused by channel/connection exhaustion.

> These are the RabbitMQ/AMQP 0-9-1 APIs of `spring-rabbit`. Do not apply `CachingConnectionFactory`'s `CacheMode` verbatim to generic AMQP 1.0 clients.

## 1. Distinguishing Connections and Channels Before Examining Caching

RabbitMQ uses a **TCP connection** between the client and broker, then opens one or more **AMQP channels** inside the connection. A channel is a logical communication session enabling publish, consume, ACK, declare, and other AMQP operations.

| Object | Role | Characteristics |
| --- | --- | --- |
| **TCP/AMQP connection** | Network connection to a RabbitMQ node; handles authentication, heartbeat, socket management | More expensive to establish and maintain than a channel; losing the connection drops its channels |
| **AMQP channel** | Logical communication stream inside a connection | Lighter than a connection; a channel-level error can close just that channel without closing the entire connection |
| **Spring `ConnectionFactory`** | Creates/provides connection objects for `RabbitTemplate`, listeners, and admin | Multiple implementations exist; here we examine `CachingConnectionFactory` |
| **`CachingConnectionFactory`** | Manages lifecycle and caches connections/channels | `CacheMode` determines whether connections are pooled/cached or a single connection is shared |

A channel **must not be used concurrently by arbitrary threads**. The framework allocates and manages appropriate channels for each activity; if writing code that accesses the RabbitMQ Java Client directly, ensure channels are not shared unsafely across threads.

```mermaid
flowchart TD
    APP[Spring Application]
    CF[CachingConnectionFactory]
    C[Connection to RabbitMQ]
    H1[Channel 1: publish]
    H2[Channel 2: consume]
    H3[Channel 3: publish/ACK]
    MQ[(RabbitMQ)]
    APP --> CF --> C
    C --> H1 & H2 & H3
    H1 & H2 & H3 --> MQ
```

The diagram shows that **one connection can contain multiple channels**—each consumer/producer does not have to own a separate TCP connection.

## 2. Comparison Table of the Two `CacheMode`s

| Criterion | `CacheMode.CHANNEL` | `CacheMode.CONNECTION` |
| --- | --- | --- |
| Typical physical connection | One connection shared via the factory proxy; exceptions may apply when using a separate publishing connection | Multiple connections created on demand and eligible for reuse |
| Cached resources | Channels, cached separately for transactional and non-transactional | Idle connections **and** per-connection channels |
| `createConnection()` | Typically returns a proxy pointing to the shared connection | Grants an idle connection or creates a new one when needed |
| `connection.close()` | Does not mean closing the shared TCP connection | Returns the connection to the cache if space permits; closes it if over cache size or non-reusable |
| `channel.close()` | Returns channel to cache if valid and space permits; may physically close if cache is full | Similar, belonging to the corresponding connection's cache |
| `channelCacheSize` | Max idle channels retained; can become a checkout limit | Max idle channels **per connection**; can also act as a checkout limit |
| `connectionCacheSize` | Not a knob to tune shared connection count | Max **idle** connections retained; not max total connections |
| `connectionLimit` | Not intended to cap connections in shared mode | Caps total connections when configured |
| Topology auto-declaration via `RabbitAdmin` | Supports Spring's automatic declaration and re-declaration | **Does not support automatic topology declaration** via `RabbitAdmin` |
| Broker/client cost | Fewer sockets/TCP connections, generally economical | More connections, more heartbeats, sockets, and I/O resources |
| When to use | Most applications doing standard publish/consume | Dedicated connection needs, e.g. attempting to distribute connections across cluster nodes/via load balancer |

**Decision point:** increasing `channelCacheSize` in `CHANNEL` mode does not mean "opening more TCP connections"; and increasing `connectionCacheSize` in `CONNECTION` mode does not mean "capping maximum connections".

## 3. How Does `CacheMode.CHANNEL` Work?

This is the **default mode** of `CachingConnectionFactory` and the right starting point for most Spring AMQP applications.

### 3.1. Lifecycle of a Channel

1. `RabbitTemplate` or a listener needs a channel.
2. The factory looks for an idle channel in the corresponding cache; if none exists, it creates a new channel on the shared connection.
3. During processing, the channel is used for publish, consume, ACK, or the corresponding operation.
4. When the operation finishes and the framework "closes" the channel, the cache decides whether to retain it for reuse or physically close it if no slots remain.
5. Next time, the cached channel is handed out again, avoiding the overhead of creating a new channel.

```mermaid
sequenceDiagram
    participant App as RabbitTemplate
    participant CF as CachingConnectionFactory
    participant CC as Channel cache
    participant Rabbit as RabbitMQ
    App->>CF: Request channel
    alt Idle channel available
        CF->>CC: Fetch cached channel
        CC-->>CF: Channel
    else No idle channel available
        CF->>Rabbit: Open channel on shared connection
        Rabbit-->>CF: New channel
    end
    CF-->>App: Channel
    App->>Rabbit: basic.publish
    App->>CF: Return channel (logical close)
    CF->>CC: Retain if room available
```

`RabbitTemplate` returns resources according to the framework lifecycle; avoid retaining a channel to reuse arbitrarily across threads.

### 3.2. Two Separate Channel Caches

Spring AMQP distinguishes channels:

- **Non-transactional**: used for most publishes/consumes without an open AMQP transaction.
- **Transactional**: used with AMQP transaction mechanisms when requested by the application.

Cache statistics reflect these two groups via `idleChannelsNotTx`, `idleChannelsTx`, and their high-water values. Do not sum those numbers assuming all channels form one shared pool; each kind has its own usage path.

### 3.3. `channelCacheSize` Is Not Inherently a Limit on Open Channels

According to Spring AMQP documentation, the default value of `channelCacheSize` in modern releases is **25**. Its basic meaning is the **maximum number of idle channels retained for reuse**.

Suppose:

```text
CacheMode.CHANNEL
channelCacheSize      = 10
channelCheckoutTimeout = 0 (default)
30 concurrent publish requests need 30 channels.
```

In this situation, the factory can create up to **30 concurrently active channels** (within RabbitMQ's limits); when returned, the cache retains around **10 idle channels**, and the excess is physically closed. Therefore `channelCacheSize=10` **does not inherently cap throughput/concurrency at 10**.

If `channelCheckoutTimeout > 0` is set alongside `channelCacheSize=10`, the factory switches to capping how many channels can be checked out **per connection**. Once 10 channels are in use, new requests must wait for a channel to be returned; timing out raises `AmqpTimeoutException`.

Note: introducing a small cap in an environment with many listeners holding long-lived channels can starve slots needed by publishers.

## 4. How Does `CacheMode.CONNECTION` Work?

In this mode, each call to `createConnection()` can take an idle connection from the cache or open a new one. Channels created from that connection have their own cache. When a connection is returned, it is kept in the cache if valid and space permits.

```mermaid
flowchart TB
    APP[Spring Application]
    CF[CachingConnectionFactory<br/>CacheMode.CONNECTION]
    C1[Connection A]
    C2[Connection B]
    C3[Connection C]
    A1[Channel cache A]
    B1[Channel cache B]
    C31[Channel cache C]
    R[(RabbitMQ cluster / LB)]
    APP --> CF
    CF --> C1 & C2 & C3
    C1 --> A1 --> R
    C2 --> B1 --> R
    C3 --> C31 --> R
```

### 4.1. `connectionCacheSize`: Max *Idle* Connections Retained?

Suppose:

```text
CacheMode.CONNECTION
connectionCacheSize = 3
connectionLimit     = no finite limit configured
6 concurrent tasks each need a connection.
```

The factory can hand out **6 connections** if needed and permitted by the system. When they are returned, the cache retains at most **3 idle connections**; excess connections may be closed. This is **cache** behavior, not a concurrency cap.

This explains why the RabbitMQ dashboard can report more connections than `connectionCacheSize`, even when the application is working properly.

### 4.2. `connectionLimit` Is What Caps Total Connections

To cap total resources, set `connectionLimit` on the factory:

```text
CacheMode.CONNECTION
connectionCacheSize    = 3
connectionLimit        = 5
channelCheckoutTimeout = 2000 ms
```

When **5 connections** are checked out and none are free, a new request must wait for a connection to be returned. If none becomes available within the timeout, the factory can throw `AmqpTimeoutException`.

`channelCheckoutTimeout` is named after channels, yet it **is also used as the connection wait timeout** when `connectionLimit` is enabled in `CONNECTION` mode. Read this behavior accurately; do not guess solely from the property name.

### 4.3. Why Might Multiple Connections Be Needed?

Scenarios to consider:

- **Connecting to a cluster through a load balancer**: different connections *may* land on different nodes, helping isolate partial failures or distribute load, depending on address resolution and LB configuration.
- **An application with genuine independent connection needs**: e.g., components leasing connections per unit of work instead of sharing one physical connection.
- **Tracking/capping connection usage**: `connectionLimit` and idle caching can be applied according to load levels.

Switching to `CONNECTION` **does not guarantee** even balancing across nodes. If all connections target a single fixed address, or the LB pins sessions to one node, connections may still hit the same target. Inspect nodes and connections in the RabbitMQ Management UI.

### 4.4. Associated Costs

Each new connection brings a TCP socket, authentication, heartbeat, broker state, and client-side I/O resources. With many connections, the RabbitMQ Java client may spawn many threads to manage I/O; consider configuring a shared executor when appropriate.

An application publishing only a few hundred messages/second does not necessarily need multiple TCP connections. Adding connections prematurely can **increase** monitoring complexity, resource consumption, and startup risks.

## 5. Configuring in Java

### 5.1. Shared `CHANNEL` Configuration

The example below illustrates the relevant properties, assuming queues/exchanges/bindings are declared via `RabbitAdmin` or appropriate infrastructure:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory.CacheMode;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitChannelCacheConfig {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory cf =
                new CachingConnectionFactory("localhost");

        cf.setPort(5672);
        cf.setUsername("app");
        cf.setPassword("use-a-secret-manager");
        cf.setCacheMode(CacheMode.CHANNEL); // Default
        cf.setChannelCacheSize(50);

        // Limit channel checkouts if backpressure is truly needed:
        // cf.setChannelCheckoutTimeout(2_000L);

        return cf;
    }
}
```

**This is a configuration example for reading the API**—never commit real passwords to source code. With Spring Boot, letting Boot supply the factory and configuring via `application.yml` is usually more convenient; avoid creating manual beans without reason.

### 5.2. `CONNECTION` Configuration and Resource Limits

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory.CacheMode;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class RabbitConnectionCacheConfig {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory cf =
                new CachingConnectionFactory("localhost");

        cf.setPort(5672);
        cf.setUsername("app");
        cf.setPassword("use-a-secret-manager");

        cf.setCacheMode(CacheMode.CONNECTION);
        cf.setConnectionCacheSize(3); // Max 3 idle connections
        cf.setConnectionLimit(5);     // Max 5 open connections
        cf.setChannelCacheSize(25);   // Channel cache per connection
        cf.setChannelCheckoutTimeout(2_000L); // Wait when limit is reached

        return cf;
    }
}
```

**Warning:** `CacheMode.CONNECTION` is incompatible with `RabbitAdmin`'s **automatic declaration** of queues/exchanges/bindings. If switching modes in an environment with `@RabbitListener` and `Queue`/`Exchange`/`Binding` beans, you must provision topology **beforehand** via IaC or a separate supported admin mechanism. Do not just change the cache mode and assume queues will appear when the service starts.

## 6. Configuring with Spring Boot

In Spring Boot versions that configure RabbitMQ via `spring.rabbitmq.*`, common usage looks like:

### 6.1. Default `CHANNEL`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    cache:
      connection:
        mode: channel
      channel:
        size: 50
        checkout-timeout: 0s
```

Here `checkout-timeout: 0s` preserves the behavior of **not capping total channels by cache size**. The `size` value only controls how many idle channels are cached.

If checkout limiting is needed, you can set `checkout-timeout: 2s` after measuring concurrency and the number of long-lived channels held by listeners.

### 6.2. Enabling `CONNECTION`

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    cache:
      connection:
        mode: connection
        size: 3
      channel:
        size: 25
        checkout-timeout: 2s
    dynamic: false
```

`spring.rabbitmq.cache.connection.size=3` here is **not a hard limit**. If you need a hard limit, use `CachingConnectionFactory#setConnectionLimit(int)` or an appropriate customization for your Boot version; do not assume Boot exposes a `spring.rabbitmq.cache.connection.limit` property without checking your version's metadata.

`spring.rabbitmq.dynamic=false` prevents Spring Boot from auto-creating `AmqpAdmin` in Boot branches supporting the property; **it does not automatically disable a `RabbitAdmin` bean declared manually by the application**. With `CONNECTION`, check manual admin beans too.

> This YAML sample illustrates the `spring-rabbit` flow with AMQP 0-9-1. In Spring Boot versions with multiple AMQP/RabbitMQ starters, verify the actual starter and dependency version; the name "AMQP" alone is not enough to conclude whether it is generic AMQP 1.0 or classic RabbitMQ.

## 7. Impact on `RabbitTemplate`, `@RabbitListener`, and `RabbitAdmin`

### 7.1. Producer: `RabbitTemplate`

`RabbitTemplate` borrows a channel from the connection factory when publishing and returns it via Spring's mechanism afterwards. `CHANNEL` is usually sufficient because a single connection can host many channels.

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class OrderEventPublisher {

    private final RabbitTemplate template;

    OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    void publish(String orderId) {
        template.convertAndSend(
                "orders.events",
                "order.confirmed",
                orderId);
    }
}
```

Cache mode **does not change routing**: messages still need the right exchange, binding, queue, and publish permissions. `convertAndSend()` completing does not mean the consumer has processed the message. If reliability is required, enable publisher confirms/returns appropriately and monitor callbacks.

**Note:** Spring AMQP also allows configuring a **separate publisher connection** to prevent publishers from being impacted by certain connection-blocked scenarios from consumers/shared traffic. That is a decision to **separate connection purpose**, distinct from merely switching to `CacheMode.CONNECTION`.

### 7.2. Consumer: `@RabbitListener`

A listener holds its consumer channel active throughout the subscription lifecycle, rather than returning the channel to the cache after every message like short-lived publish operations:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedConsumer {

    @RabbitListener(queues = "orders.confirmed.q")
    void consume(String orderId) {
        // Idempotent processing. ACK/requeue is orchestrated by the listener container.
    }
}
```

Consequences:

- Listener `concurrency` and `prefetch` settings strongly affect active channel/consumer counts and unacked message volume.
- Do not count listener-reserved channels as "idle and freely borrowable" when configuring `channelCheckoutTimeout`.
- `connectionCacheSize` is not a way to increase consumer count; to raise throughput, examine consumer count, business logic, downstream databases/APIs, prefetch, and broker limits.
- Long-running listener processing delays ACKs; cache mode does not solve retry, DLQ, or idempotency logic.

### 7.3. Auto-declaration: The Most Error-Prone Difference

`RabbitAdmin` can create and re-declare exchanges/queues/bindings when a new connection is created or recovered, following Spring AMQP's mechanism.

- **`CHANNEL`:** compatible with `RabbitAdmin`'s auto-declaration and recovery mechanism.
- **`CONNECTION`:** **does not support `RabbitAdmin` auto-declaration** per official documentation. Applications switching modes need an active topology provisioning process and appropriate startup checks.
- When production environments use IaC to manage the broker, keep runtime apps restricted to publish/consume permissions and explicitly verify topology exists before starting listeners.

Do not read "auto-declaration not supported" as "RabbitMQ forbids creating queues in CONNECTION mode". The broker still supports administrative operations; this limitation belongs to the **automatic declaration mechanism tied to the factory/admin lifecycle**, not an AMQP routing feature.

## 8. Cache Mode Does Not Replace Message Reliability

The goal of caching is to reduce resource overhead, **not to add delivery guarantees**.

| Requirement | Appropriate Mechanism | Relationship to Cache Mode |
| --- | --- | --- |
| Message reaches the right queue | Exchange + binding + routing key, publisher returns where applicable | Does not change automatically when switching `CHANNEL`/`CONNECTION` |
| Producer knows broker confirmed publish | Publisher confirms, e.g. `ConfirmType.CORRELATED` | Requires proper confirm callback configuration; cache mode does not confirm automatically |
| Consumer ACKs only after finishing processing | Listener container/manual acknowledgment | Does not depend directly on cache mode |
| Mitigate duplicate processing | Idempotency via eventId/unique key | Connection loss can cause redelivery in both modes |
| Transient/permanent failures | Bounded retries, dead-letter routing/DLQ | Cannot be replaced by repeatedly retrying connection/channel checkouts |
| Consistent DB commit and message emission | Transactional outbox or proper reconciliation | AMQP transactions do not automatically merge with database transactions |
| Observe end-to-end latency | Metrics, traceId, publisher confirms/returns, queue age | Cache metrics explain only one part of performance |

If a shared connection is lost in `CHANNEL`, many channels on it are affected together. `CONNECTION` can reduce the blast radius of certain connection-level failures if activities are spread across connections; however, broker failure, shared network issues, or missing idempotency still pose risks in both modes.

**Transaction note:** `CachingConnectionFactory` maintains separate transactional/non-transactional channel caches; enabling `channelTransacted` or Spring transactions must be designed consistently with business logic. Channel caching only affects physical lifecycle—it does not turn a database commit and a RabbitMQ publish into an atomic cross-system transaction.

## 9. How to Size Based on Real Data

There is no ideal cache size for every system. Start from the workload.

### 9.1. `CHANNEL` Example with 40 Concurrent Publishes

Suppose up to **40 threads** publish concurrently in a short burst, each using one channel (simplified model).

| Configuration | What Can Happen |
| --- | --- |
| `channelCacheSize=10`, timeout = 0 | Factory may create more than 10 channels; when returned, only ~10 idle are kept; many channels created/closed under repeated bursts |
| `channelCacheSize=50`, timeout = 0 | Can keep more channels for reuse, reducing churn during recurring high load |
| `channelCacheSize=10`, timeout = 2 seconds | At most 10 channels checked out concurrently on the connection; 30 other requests wait or time out |
| `channelCacheSize=50`, timeout = 2 seconds | Allows higher checkout concurrency, but must consider broker channel limits and active listeners |

**Calculations are illustrative only:** actual channel needs depend on `RabbitTemplate`, listeners, publisher callbacks, additional connection factories, transaction types, and concurrency levels. Use high-water mark metrics to tune.

### 9.2. `CONNECTION` Example with 8 Tasks Holding Connections

```text
connectionCacheSize = 3
connectionLimit     = 5
checkoutTimeout     = 2s

8 tasks simultaneously want to hold their own connection.
- At most 5 connections are allowed open.
- The remaining 3 tasks wait for a connection to be returned.
- If no connection becomes free within 2 seconds: timeout may occur.
- When load subsides, at most 3 idle connections are retained.
```

When a connection is returned, it may still keep channels in its own cache. Setting `channelCacheSize=25` does not mean the whole system retains at most 25 channels; in `CONNECTION` mode, idle channels can be spread across multiple connections.

### 9.3. When Should Cache Size Be Increased?

Useful signals:

- Frequent continuous channel creation/closure under rising load, with increasing publish latency.
- `idleChannelsNotTxHighWater` or `idleChannelsTxHighWater` frequently hitting the configured cache cap.
- Channel/connection exhaustion errors or `AmqpTimeoutException` occurring when checkout timeout/connection limit is enabled.
- Connection churn, heartbeat, and socket overhead climbing in `CONNECTION` mode.
- Backlog grows while channels are not the bottleneck: re-identify bottlenecks in consumers, DB, or broker before increasing cache size.

**Do not increase cache size merely because queue backlog is large:** the issue may lie in consumer throughput, downstream dependencies, retry design, or broker resource alarms.

## 10. Observing via `getCacheProperties()` and RabbitMQ Management UI

`CachingConnectionFactory#getCacheProperties()` returns useful runtime statistics:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.stereotype.Component;

@Component
class RabbitCacheDiagnostics {

    private final CachingConnectionFactory factory;

    RabbitCacheDiagnostics(CachingConnectionFactory factory) {
        this.factory = factory;
    }

    void report() {
        factory.getCacheProperties().forEach((key, value) ->
                System.out.println(key + " = " + value));
    }
}
```

**Note:** the example assumes the context contains a `CachingConnectionFactory` bean to inject; if the application uses an interface or another factory type, adjust injection accordingly. Avoid printing metrics at high frequency or exposing sensitive connection details in production logs.

### 10.1. Fields to Inspect in `CHANNEL`

| Field | Meaning |
| --- | --- |
| `cacheMode` | Current mode |
| `connectionName`, `localPort` | Used to correlate JVM data with connections shown on RabbitMQ |
| `channelCacheSize` | Maximum idle channels retained |
| `idleChannelsNotTx`, `idleChannelsTx` | Current idle channel counts, by transaction type |
| `idleChannelsNotTxHighWater`, `idleChannelsTxHighWater` | Historical peak of idle channels in the cache |

The high-water mark is the **peak of idle cached channels**, not directly messages/second or consumer count. Cross-reference with actual channel statistics on the broker to understand load accurately.

### 10.2. Additional Fields in `CONNECTION`

| Field | Meaning |
| --- | --- |
| `openConnections` | Number of connection objects representing connections to the broker |
| `connectionCacheSize` | Maximum idle connections to retain |
| `idleConnections`, `idleConnectionsHighWater` | Current and peak idle connections |
| `idleChannelsTx:<localPort>`, `idleChannelsNotTx:<localPort>` | Idle channels per connection |
| `connectionName:<localPort>` | Helps identify individual connections on RabbitMQ |

The RabbitMQ Management UI shows actual connection/channel counts, nodes, states, channel open/close rates, and load. Correlate via `localPort` and connection name whenever possible.

### 10.3. Minimum Metrics Set for Asynchronous Systems

Beyond cache metrics, monitor:

- Publisher confirmations, returned messages, publish failures, and publish latency.
- Queue ready/unacked counts, publish/ACK rates, and message wait time.
- Consumer count, prefetch, concurrency, retries, and DLQ.
- Closed connections, broker `channel_max`/connection limits, sockets/file descriptors, and memory/disk alarms.
- Error processing rates and end-to-end latency per business workflow.

Cache mode can affect footprint and performance, yet only business metrics tell you whether the system meets its SLA.

## 11. Common Misconceptions

| Misconception or Symptom | Correct Understanding / Fix |
| --- | --- |
| "`channelCacheSize=10` means there are always 10 channels" | The cache grows on demand, not pre-created to 10; if checkout timeout = 0, active channels can exceed 10 |
| "`connectionCacheSize=3` caps TCP connections at 3" | Only caps idle connections; to cap total connections use `connectionLimit` |
| "Enabling `CONNECTION` always yields higher throughput" | Many TCP connections consume resources; beneficial only when the workload genuinely requires it |
| "Switched to `CONNECTION` yet `RabbitAdmin` still auto-declares queues" | Auto-declaration is unsupported in this mode; provision topology proactively |
| "`channelCheckoutTimeout` only affects channels" | When using `CONNECTION` + `connectionLimit`, the timeout also applies when waiting for an idle connection |
| "`connection.close()` always closes the socket immediately" | `CachingConnectionFactory` may return the proxy/connection to the cache; `destroy()`/shutdown is a separate lifecycle |
| "Every `@RabbitListener` needs its own connection" | Multiple listeners can use separate channels over one connection in `CHANNEL` |
| "High channel count means broker routing is broken" | Routing, publisher confirms, TTL, and DLQ are orthogonal to channel count |
| "Adding connections makes message retries reliable" | Retries, ACKs, DLQs, idempotency, and outbox must be designed explicitly |
| "With caching, you don't need to close channels when using native APIs" | Manually borrowed channels must be returned per lifecycle (logical close) so the cache can reuse them |

## 12. Hands-on Lab Comparing the Two Modes

**Prerequisites:** a Spring Boot app with `spring-rabbit`, RabbitMQ running locally/test, an `orders.events` exchange, and an `orders.confirmed.q` queue bound with routing key `order.confirmed`. You can use a local profile and `RabbitAdmin` to create topology under `CHANNEL`, or pre-provision via management/IaC to compare both modes.

### Lab A — Observing `CHANNEL`

1. Set `mode: channel`, `channel.size: 5`, and `checkout-timeout: 0s`.
2. Create a `RabbitTemplate` producer sending batches of messages through `orders.events`.
3. Inspect `getCacheProperties()` before/after load bursts and the Connections/Channels tabs in RabbitMQ Management UI.
4. Issue more than 5 concurrent publish requests; record peak active channels and cached idle channels.
5. Increase `channel.size` to 20, repeat, and compare channel churn/latency.

**Expected:** one shared connection in default mode; active channel count can grow with load even though the cache keeps at most 5 idle channels.

### Lab B — Channel Checkout Limiting

1. Keep `CHANNEL`, `channel.size: 5`.
2. Set `checkout-timeout: 500ms` and generate load needing more than 5 concurrent channels.
3. Observe tasks waiting and potential `AmqpTimeoutException` when no channel is returned in time.
4. Increase timeout or adjust cache size based on measured concurrency.
5. Ensure the test has no channel leaks from unclosed native API usage.

**Expected:** `channelCacheSize` with a positive timeout becomes a checkout cap, so setting it too small can trigger backpressure or errors.

### Lab C — Observing `CONNECTION`

1. Pre-provision topology and disable `RabbitAdmin` auto-declaration.
2. Set `mode: connection`, `connection.size: 2`.
3. Write a test task that calls `createConnection()`, holds the connection briefly, and calls `close()`.
4. Run multiple tasks in parallel; inspect `openConnections` and `idleConnections`.
5. Set `connectionLimit=3` via Java customization and `channelCheckoutTimeout=500ms`, then raise concurrency to observe waits/timeouts.
6. Compare connection overhead and thread counts between `CONNECTION` and `CHANNEL`.

**Expected:** `connection.size=2` controls only the idle cache; `connectionLimit=3` caps total connections. Do not manually open connections in business code just for this—this is a measurement/drill exercise.

### Lab D — Testing Broker Failure and Reliability

1. With producer and `@RabbitListener` active, temporarily disconnect the broker in a test environment.
2. Observe connection/channel listener events, reconnection, and retries.
3. Check pending/ACK messages, publisher confirms/returns, and redelivery after recovery.
4. Run the same scenario in both modes, ensuring topology is pre-created in `CONNECTION`.
5. Reconcile successfully published messages, completed side effects, and DLQ messages.
6. Conclude which mode fits your measured load and SLA—do not base decisions on a single trial.

**Completion criteria:** accurately explain each cache-size/timeout/limit setting; identify why auto-declare fails in `CONNECTION`; monitor real connections/channels; avoid confusing cache performance with message-processing guarantees.

## 13. Production Configuration Decision Checklist

Before changing cache mode in production, answer:

1. How many concurrent publishers and consumers are in the workload? Are long-lived channels held by listeners or RPC?
2. How many connections/channels is the broker currently handling; which nodes carry load; are server limits close?
3. Are cache high-water and channel/connection churn measured bottlenecks?
4. Are queues/exchanges/bindings managed by `RabbitAdmin` or IaC? If auto-declaring, is the reason to switch to `CONNECTION` strong enough to redesign provisioning?
5. Are publisher confirms/returns, retries, DLQs, and idempotency/outbox mechanisms in place?
6. With `channelCheckoutTimeout`/`connectionLimit` enabled, how will the service handle timeouts? Are retries/backoff and alerts sensible?
7. Have rollback plans, post-rollout monitoring, and startup/recovery impacts been rehearsed?

## 14. Conclusion

`CacheMode.CHANNEL` and `CacheMode.CONNECTION` are two ways of **reusing connection resources**, not two queue types or routing strategies:

- **Choose `CHANNEL` as the default** for most Spring AMQP applications: one shared connection, cached channels, compatible with `RabbitAdmin` auto-declaration/recovery.
- **Choose `CONNECTION` only with a clear multi-connection requirement**: multiple connections created on demand, caching idle connections and per-connection channels, optionally enforcing `connectionLimit`; requires proactive topology management since `RabbitAdmin` auto-declaration is unsupported.

Keep decisions around `RabbitTemplate`/`@RabbitListener`, exchanges, queues, bindings, ACKs, publisher confirms, retries, dead-lettering, transactions, and monitoring distinct. Caching reduces overhead, **not the need for reliable message-processing design**.

### References

- [Spring AMQP Reference — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): cache modes, channel/connection limits, cache statistics, auto-declaration, and recovery.
- [Spring AMQP API — CachingConnectionFactory](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/connection/CachingConnectionFactory.html): `CacheMode`, `setChannelCacheSize`, `setConnectionCacheSize`, `setConnectionLimit`, `setChannelCheckoutTimeout`.
- [Spring AMQP Reference — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin` and declaring exchanges/queues/bindings.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/4.1/appendix/application-properties/index.html): `spring.rabbitmq.cache.channel.*` and `spring.rabbitmq.cache.connection.*`.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection management, resources, and lifecycle.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): distinguishing channels/connections, lifecycle, and thread-sharing risks.
