# Optimizing Channel Cache, Connections, and Executors

A service using **Spring AMQP** may publish thousands of messages with `RabbitTemplate` while running multiple `@RabbitListener`s consuming from RabbitMQ via exchanges, queues, and bindings. Under rising load, people often immediately raise `concurrency` or `channelCacheSize` expecting linear throughput gains. Yet if the system is constrained by **channel counts, delivery receiver threads, database connection pools, publisher confirm waits, or broker speed**, tuning the wrong parameter can raise latency, increase memory, cause timeouts, and trigger retries that add even more load.

This lesson belongs to the **Performance** chapter of the **SPRING_AMQP** module. We will distinguish **TCP connections**, **AMQP channels**, **channel caches**, and **executors** in Spring AMQP 0-9-1; optimize `CachingConnectionFactory`, choose between SMLC/DMLC, and configure them properly; and finally measure throughput, p95/p99 latency, backpressure, ACK/NACK, and the effects of retries, dead-lettering, transactions, and connection recovery.

**Core principle:** start from the workload and measured metrics; increase resources only after identifying the actual bottleneck. Channel cache is not "worker count", executor size is not "consumer count", and adding connections does not inherently make RabbitMQ serve faster.

## 1. Resource Map: Connections Differ from Channels, Threads Differ from Consumers

~~~mermaid
flowchart LR
    API["HTTP/API threads"] --> RT["RabbitTemplate"]
    RT --> CCF["CachingConnectionFactory"]
    CCF --> CON["TCP connection"]
    CON --> CH1["AMQP channel publish"]
    CON --> CH2["AMQP channel consumer A"]
    CON --> CH3["AMQP channel consumer B"]
    CH1 --> BR["RabbitMQ broker"]
    BR --> CH2
    BR --> CH3
    CH2 --> SMLC["SMLC: internal queue"]
    CH3 --> DMLC["DMLC: direct callback"]
    SMLC --> EX1["Listener TaskExecutor"]
    DMLC --> EX2["RabbitMQ client executor"]
    EX1 --> DB["Business logic / Database"]
    EX2 --> DB
~~~

The diagram illustrates **two different container types**, not a single consumer running in both SMLC and DMLC simultaneously. Key concepts:

| Resource | Role | Primary Cost | Common Mistake |
|---|---|---|---|
| **TCP connection** | Network connection between client JVM and broker | Sockets, heartbeats, I/O threads, broker memory | One connection per message |
| **AMQP channel** | Multiplexed logical stream on a connection, carrying publishes/deliveries/ACKs | Broker/client channel state, opening/closing channels | Treating channel cache as consumer count or connection count |
| **Channel cache** | Retains used channels for reuse, avoiding constant create/destroy | Memory, idle channels, and open channel count on broker | Raising indefinitely to "boost throughput" |
| **Consumer** | A subscription receiving deliveries from a queue | Long-lived channel, callbacks, and unacked deliveries | Setting more consumers than the DB can handle |
| **Client executor** | RabbitMQ Java client dispatches deliveries/callbacks | Threads and CPU | Thinking `SMLC.taskExecutor` also governs client callbacks |
| **Listener task executor** | In SMLC, runs receive loop and invokes listener; in DMLC, mainly monitoring | Threads, task queues, context switching | Raising DMLC's `taskExecutor` to spawn more listener threads |
| **Business executor** | If the listener offloads work to its own thread pool | Queues, memory, completion timing | ACKing right on task submit, before business work commits |

In classic Spring AMQP, `CachingConnectionFactory` normally shares **one connection** across many channels by default. `RabbitTemplate` can be shared across threads, which does not mean all threads publish on **the same channel**. Long-lived consumers also hold their own channels.

### 1.1. Pinpointing "Where Is the Bottleneck?"

Before changing parameters, gather:

- **On the producer:** publish rate, pending confirms, timeout/NACK/return rates, p95/p99 of `convertAndSend` or confirm wait time, blocked channel checkout counts.
- **On the consumer:** `messages_ready`/`messages_unacknowledged`, consumer count, delivery rate, redelivery rate, listener processing p95, queued task counts.
- **On the broker:** open connections/channels, channel churn, CPU, disk I/O, memory/disk alarms, flow control, and queue type.
- **In the application:** heap/GC, runnable/blocked threads, executor active count/queue depth/rejections, DB connection pool saturation.

For example, if the broker is idle while `HikariCP` is out of connections and listeners wait on SQL, raising `channelCacheSize` helps nothing. If queue backlog grows and each consumer stays continuously busy while CPU/DB still have spare headroom, tuning consumer concurrency may make sense.

## 2. CachingConnectionFactory: Caching Channels or Caching Connections?

`CachingConnectionFactory` from `spring-rabbit` is the standard choice for RabbitMQ AMQP 0-9-1. It supports two modes:

| Characteristic | `CacheMode.CHANNEL` | `CacheMode.CONNECTION` |
|---|---|---|
| Default? | **Yes** | No |
| Reused resource | One shared connection proxy; caches channels on it | Caches **idle connections**, each with its own channel cache |
| `channelCacheSize` | Idle channels retained, or hard cap when checkout timeout > 0 | Channel cache **per connection** |
| `connectionCacheSize` | Not a primary parameter | Idle connections retained |
| `connectionLimit` | Generally not used in this mode | Caps total connections when configured |
| When suitable | **Most Spring AMQP applications** | Need multiple real connections, e.g., via a load balancer or spreading across nodes |
| Cost | Fewer sockets and client executors | More sockets, client I/O threads, per-connection channel caches |
| Auto-declaration with `RabbitAdmin` | Supported in standard setups | **Automatic declaration is not supported** per Spring AMQP docs |

**Do not switch to `CacheMode.CONNECTION` just to "get more channels".** One TCP connection can multiplex many channels. Switching modes requires a topology, network, flow-control, or connection-distribution reason, plus handling the fact that `RabbitAdmin` does not auto-declare as in CHANNEL mode.

### 2.1. Difference Between "Cache Size" and "Hard Limit"

Two scenarios that often cause confusion:

~~~text
Case A — channelCacheSize = 10, channelCheckoutTimeout = 0
  40 concurrent threads may use more than 10 channels.
  When channels are returned, at most 10 idle channels are cached.
  Excess channels may be closed.

Case B — channelCacheSize = 10, channelCheckoutTimeout = 2_000 ms
  Total channels on one connection are capped at 10.
  Additional threads wait for a free channel up to 2 seconds.
  On timeout: AmqpTimeoutException.
~~~

In **Case A**, the cache avoids repeated channel creation/destruction, but **imposes no hard limit** on active channels. During publish bursts, channel count can exceed cache size and excess channels close upon return.

In **Case B**, `channelCheckoutTimeout > 0` turns `channelCacheSize` into **a per-connection channel cap**, applying backpressure right at channel checkout. This protects the broker from channel explosions, but can block request threads or throw timeouts if set too low.

| Parameter | Exact Meaning | Consequence of Raising Excessively |
|---|---|---|
| `channelCacheSize` | Idle cache, or cap when checkout timeout is enabled | More channels held on broker, memory/FD overhead |
| `channelCheckoutTimeout` = 0 | Default: does not cap channels at cache size | Bursts can open many channels |
| `channelCheckoutTimeout` > 0 | Wait for a channel at the cap, then time out | Blocks requests, raises tail latency under channel scarcity |
| `connectionCacheSize` | Number of **idle connections** cached in CONNECTION mode | Many idle sockets/threads; not a connection limit |
| `connectionLimit` | Total connection cap in CONNECTION mode | Connection scarcity causes threads to wait/time out |

The long-standing default cache size of `CachingConnectionFactory` is **25 channels**; this is merely a library starting point, not a universal formula. Observe actual channel usage and **high-water marks** instead of bumping 25 → 200 by guesswork.

### 2.2. Transactional and Non-Transactional Channels Are Cached Separately

`CachingConnectionFactory` maintains separate caches for transactional and non-transactional channels. If a service both uses `channelTransacted=true` and publishes normally, monitor each channel group separately; never assume an idle non-transactional cache means no pressure in the transactional group.

Do not enable channel transactions just to make publishing more reliable. RabbitMQ transactions incur commit overhead and do not make database + broker an atomic transaction. For standalone publishes, generally evaluate **publisher confirms**; for durable DB + events, evaluate the **transactional outbox** pattern, and benchmark designs under identical load.

## 3. Tuning Cache by Traffic Type

### 3.1. Short-Lived Producer Publishes with RabbitTemplate

A brief publish checks out a channel, publishes, and returns the channel to the cache. Too small a cache causes **channel churn**: continuously issuing `channel.open`/`channel.close`, wasting round-trips and resource management. A larger cache reduces churn, with diminishing returns beyond a threshold.

Example strategy:

1. Start with the default cache or a moderate value.
2. Drive load matching production concurrency and burst patterns.
3. Measure idle-channel high-water mark, open channels on the broker, and publish p95/p99 latency.
4. Step up `channelCacheSize` when clear churn appears and the broker has headroom.
5. If you must bound resource spikes, set a positive `channelCheckoutTimeout` and **handle timeouts deliberately**, avoiding tight unbounded retries.

**Do not confuse thread-safe `RabbitTemplate`** with RabbitMQ native `Channel` thread safety. If you obtain `com.rabbitmq.client.Channel` directly and publish concurrently on the same channel, you must obey the Java client's synchronization rules. To avoid bugs, prefer Spring-managed templates and factories.

### 3.2. Long-Lived Consumer Channels

Each running consumer normally holds one channel for the lifetime of its subscription. For example, SMLC with `concurrentConsumers=8` typically requires at least **8 consumer channels**, before counting producers, `RabbitAdmin`, direct-reply-to, or other containers.

If you enable a channel cap and consumers consume the entire budget, `RabbitTemplate` may fail to acquire a channel to publish even when CPU is idle. Therefore, cap sizing must account for **every path sharing that connection factory**, not just HTTP request concurrency.

With DMLC, total consumers approximate `queue count × consumersPerQueue`, and **each consumer per queue holds its own channel**. With SMLC, each consumer uses one channel and can consume from multiple queues depending on container setup.

### 3.3. Request/Reply and Publisher Confirms

Request/reply—especially with many in-flight requests—can **hold channel/reply-consumer resources for the full wait for a response**. A channel cap sized solely on short publish rates may fall short. Publisher confirms must also be tracked through completion; never use a tiny cache and drop futures/callbacks or treat a timeout as proof the broker rejected the message.

If using `PooledChannelConnectionFactory`, the default pool has its own limits; request/reply flows can block for long periods when the pool empties. `PooledChannelConnectionFactory` is not recommended for long-lived consumers, and it **does not support correlated publisher confirms** like `CachingConnectionFactory`. Switch factories only after understanding the exact capabilities you rely on.

## 4. Connections: When Is One Enough, and When Should You Split?

One connection can multiplex many channels, so many services only need `CacheMode.CHANNEL`. However, when **producer and consumer share a connection**, broker resources or flow control can create awkward coupling.

### 4.1. Separating Publisher and Consumer to Reduce Adverse Coupling

RabbitMQ triggers **connection.blocked** when the broker hits memory/disk alarms. If producer and consumer share one blocked connection, the application can get stuck where the producer cannot publish while the consumer also lacks a healthy path to drain pressure. Spring AMQP supports `RabbitTemplate.setUsePublisherConnection(true)` to publish via the main connection factory's **separate publisher connection factory** when possible.

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PublisherConnectionConfiguration {
    @Bean("outboundRabbitTemplate")
    RabbitTemplate outboundRabbitTemplate(
            CachingConnectionFactory connectionFactory) {

        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setUsePublisherConnection(true);
        return template;
    }
}
~~~

This example uses a **distinct bean name**; if Spring Boot already created a `RabbitTemplate`, decide which bean is injected via `@Qualifier` to prevent ambiguity. The publisher connection can have its own cache settings; measure both publish and consume connections.

**Limitation:** when a publisher participates in a **consumer's transaction**, splitting connections can break expected transaction binding. Spring AMQP also avoids using the separate publisher connection when sharing the consumer's channel/transaction is required. If DB state and events must stay synchronized, evaluate transactional outbox instead of abusing connection-level tricks.

### 4.2. CacheMode.CONNECTION Requires Accounting for Threads and RabbitAdmin

`CacheMode.CONNECTION` can help when spreading connections across different broker nodes, e.g., behind a load balancer. However:

- `connectionCacheSize` is the number of **idle connections** kept in cache, **not a cap** on open connections.
- `setConnectionLimit(n)` (when set) caps total connections; exhaustion waits up to `channelCheckoutTimeout` and may throw `AmqpTimeoutException`.
- Each connection may spin up its own RabbitMQ Java client executor unless a shared executor is configured; more connections can multiply threads.
- **Spring AMQP does not support automatic declaration of exchanges/queues/bindings in CONNECTION cache mode** per the documentation. You may need a separate `RabbitAdmin`/connection factory or external topology management.

Without a clear operational need, avoid switching to this mode merely because a queue has a backlog. Changing cache mode affects connection count, channel caching, lifecycle, and topology declaration rights.

### 4.3. Connection Management Beyond Caching

Other factory types worth knowing:

- **`PooledChannelConnectionFactory`:** bounded channel pool that waits when exhausted; does not support correlated confirms and does not fit long-lived listener channels as the primary factory. Using it requires understanding Apache Commons Pool2 and pool limits.
- **`ThreadChannelConnectionFactory`:** pins channels per thread for publish-ordering use cases. Risks holding resources if many short-lived threads are used; must release via `closeThreadChannel()` cleanly.
- **`CachingConnectionFactory`:** operationally straightforward default for combined producers/consumers supporting most Spring AMQP features, making it the right starting point for tuning.

No single factory automatically solves **ordering, confirms, transactions, and backpressure**. Choose based on business semantics first, then benchmark.

## 5. Three Executor Layers: Where Does the Listener Actually Run?

A frequent source of bad tuning is assuming **growing the listener pool** always speeds up consumption. Consider the container type:

| Execution Path | SMLC | DMLC |
|---|---|---|
| RabbitMQ Java client receives delivery from broker | Client executor handles callback, enqueues message into container's internal queue | Client executor invokes listener directly |
| `container.taskExecutor` | **Runs listener invokers**; needs enough threads for concurrent consumers | Mainly for monitor/consumer management tasks, **not** primary listener execution |
| `CachingConnectionFactory.setExecutor` | Supplies executor for RabbitMQ client delivery dispatch before SMLC handoff | **Governs thread resources executing listeners** on the client side |
| Concurrency | `concurrentConsumers` and `maxConcurrentConsumers` | `consumersPerQueue` per queue |
| Architecture | Hand-off through an internal queue | No SMLC-style listener handoff step |
| Risk when pool lacks threads | Consumer invocations fail to start or scale | Client callbacks stall; all listeners sharing the factory suffer |

### 5.1. SMLC: Listener TaskExecutor Tied to Concurrency

SMLC draws threads from `TaskExecutor` to run `MessageListener`. Each long-lived consumer occupies a thread; if `maxConcurrentConsumers=8` while the executor only allows **4 active threads**, raising max concurrency helps nothing. Depending on executor settings, tasks may queue or be rejected.

Spring AMQP defaults to `SimpleAsyncTaskExecutor` if you do not supply one. That is not a traditional fixed-size thread pool. For explicit resource control in production, use `ThreadPoolTaskExecutor` and **name threads clearly** so logs and thread dumps stay easy to read.

### 5.2. DMLC: Listeners Run Directly on Client Dispatch Threads

DMLC invokes listeners **on RabbitMQ Java client threads**, whereas DMLC's `taskExecutor` is mainly for monitor tasks. Creating a 64-thread `listenerTaskExecutor` pool and attaching it to DMLC **does not mean 64 threads will run your business listener**.

For DMLC, configure the **RabbitMQ client executor** via `CachingConnectionFactory.setExecutor(...)` large enough for the combined concurrency of all containers sharing the factory. The default client has an internal thread pool; Spring documentation notes its size at the time of writing is typically based on `availableProcessors() * 2` **per connection**. That is version-specific behavior, not an immutable constant across all RabbitMQ Java clients.

If listener work takes significant time or blocks on DB/API, DMLC holds client callback threads longer. For such workloads, SMLC can isolate business listener thread pools more cleanly. Never pick DMLC just because "direct" sounds faster; benchmark and inspect thread dumps to verify real benefits.

### 5.3. The Third Executor: Application-Managed Business Pools

Suppose a listener receives a message, calls `executor.submit(() -> chargeOrder(...))`, and returns immediately. With `AUTO` ACK, the container may ACK the delivery **before the task writes to the database**; if the task fails later, the message is already gone from the queue. That is a reliability bug, not a performance optimization.

If async execution is needed, use Spring AMQP-supported async listener styles (such as `CompletableFuture` or Reactor `Mono` in compatible versions) ensuring the adapter ties ACK/exception handling to completion; or persist work into a durable database/outbox before ACKing. **Never raise concurrency by detaching tasks and breaking ACK semantics.**

## 6. Spring Boot Example: Start with a Measurable Configuration

The following example is an **experimental baseline**, not a universal production recommendation:

~~~yaml
spring:
  rabbitmq:
    addresses: rabbitmq-1.internal:5672,rabbitmq-2.internal:5672
    connection-timeout: 5s
    cache:
      connection:
        mode: channel
      channel:
        size: 64
        checkout-timeout: 2s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 4
        max-concurrency: 8
        prefetch: 32
        acknowledge-mode: auto
~~~

**Detailed breakdown:**

| Property | Meaning | Why Not Raise Blindly |
|---|---|---|
| `cache.connection.mode: channel` | One shared connection proxy, reusing channels | CONNECTION mode adds sockets/client threads and limits auto-declaration |
| `cache.channel.size: 64` | Cache size; because timeout > 0, also acts as channel cap | Must cover consumer channels, concurrent publishers, and other templates |
| `cache.channel.checkout-timeout: 2s` | Wait up to 2 seconds to acquire a channel | Waiting adds tail latency; timeouts must be caught properly |
| `listener.simple.concurrency: 4` | SMLC keeps at least 4 consumers | Each consumer holds a channel and thread |
| `listener.simple.max-concurrency: 8` | Dynamic consumer scaling ceiling | Do not exceed DB/CPU capacity |
| `listener.simple.prefetch: 32` | Unacknowledged deliveries allowed per consumer per broker semantics | Too large holds payloads on client and hurts fairness |
| `publisher-confirm-type: correlated` | Tracks publish outcomes via correlation data | Does not mean the consumer has ACKed |
| `publisher-returns: true` + `mandatory` | Detects unroutable messages | Must handle return callbacks/results rather than ignoring |

When using `spring.rabbitmq.addresses`, separate `host/port` properties typically stop taking effect depending on client configuration; check exact Spring Boot property rules for your version. If TLS is required, switch to AMQPS and configure trust/hostname verification rather than just changing ports and bypassing certificate checks.

**Effect of configuration changes:** changing the channel cap on an active `CachingConnectionFactory` does not necessarily take effect immediately on the current connection. Per the Javadoc, changing `channelCacheSize` on a bounded cache may require opening a **new connection** for the limit to apply. Perform tuning via controlled rollouts/restarts instead of assuming a runtime setter updates every live channel.

## 7. Java Configuration: Separating Client Executor from SMLC Executor

Example declaring explicit beans for a test setup or Spring app without full Boot auto-config. If your project **already has** a Spring Boot auto-configured `CachingConnectionFactory`, customize the existing bean consistently rather than **declaring a duplicate factory** and accidentally creating two connection pools.

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class RabbitPerformanceConfiguration {

    @Bean("rabbitClientExecutor")
    ThreadPoolTaskExecutor rabbitClientExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("rabbit-client-");
        executor.setCorePoolSize(16);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(1_000);
        return executor;
    }

    @Bean
    CachingConnectionFactory connectionFactory(
            @Qualifier("rabbitClientExecutor") ThreadPoolTaskExecutor rabbitClientExecutor) {

        var factory = new CachingConnectionFactory("localhost");
        // Host/credentials here are for illustration only; use production secrets/TLS.
        factory.setChannelCacheSize(64);
        factory.setChannelCheckoutTimeout(2_000L);
        factory.setExecutor(rabbitClientExecutor);
        factory.setConnectionNameStrategy(cf -> "orders-service");
        return factory;
    }

    @Bean("smlcExecutor")
    ThreadPoolTaskExecutor smlcExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("orders-listener-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(0);
        return executor;
    }

    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            CachingConnectionFactory connectionFactory,
            @Qualifier("smlcExecutor") ThreadPoolTaskExecutor smlcExecutor) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setTaskExecutor(smlcExecutor);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(32);
        return factory;
    }
}
~~~

This code is an **illustrative configuration**, not a benchmark recommendation. `rabbitClientExecutor` has a bounded queue; if delivery callbacks arrive while both queue and max threads are full, the executor can reject tasks and cause disruptions. Monitor executor metrics and size pools/queues for real load; **never treat a 1,000-slot queue as durable storage for RabbitMQ messages**. On the SMLC side, `smlcExecutor` is sized with spare threads above `maxConcurrentConsumers=8` to avoid starving the container; `queueCapacity=0` prefers direct handoff and rejects tasks if pool max is exceeded.

Listener:

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrdersConsumer {
    private final OrdersService service;

    OrdersConsumer(OrdersService service) {
        this.service = service;
    }

    @RabbitListener(
            queues = "orders.created.q",
            containerFactory = "ordersListenerFactory")
    public void onMessage(OrderCreated event) {
        service.applyIdempotently(event); // Write to DB, then return.
    }
}
~~~

`OrdersService`, `OrderCreated`, and the message converter are application components you supply. If the consumer handles JSON objects, configure an appropriate converter; never assume listeners magically convert `byte[]` into POJOs without serialization setup.

## 8. Java Configuration: DMLC Does Not Use Listener Executor the Same Way

With DMLC, focus on measuring **client executor** capacity and consumers per queue:

~~~java
import org.springframework.amqp.rabbit.config.DirectRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;

@Bean("directOrdersFactory")
DirectRabbitListenerContainerFactory directOrdersFactory(
        CachingConnectionFactory connectionFactory) {

    var factory = new DirectRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setConsumersPerQueue(2);
    factory.setPrefetchCount(32);
    return factory;
}
~~~

Here, `CachingConnectionFactory` must have a **client executor large enough to run callbacks for every DMLC listener sharing it**. If DMLC listens on 4 queues, `consumersPerQueue=2` means **8 distinct consumer registrations/channels**, excluding other containers. `setTaskExecutor` on DMLC is not the primary lever for spawning listener threads.

On `@RabbitListener`, the `concurrency` attribute behaves differently by container:

~~~java
// SMLC: min - max consumers, scaling dynamically with workload.
@RabbitListener(queues = "orders.created.q",
                containerFactory = "ordersListenerFactory",
                concurrency = "4-8")
public void receiveSimple(OrderCreated event) { /* ... */ }

// DMLC: takes a single integer, meaning consumersPerQueue.
@RabbitListener(queues = "orders.audit.q",
                containerFactory = "directOrdersFactory",
                concurrency = "2")
public void receiveDirect(OrderCreated event) { /* ... */ }
~~~

**Do not pass `concurrency="4-8"` to DMLC** as with SMLC. On DMLC, `concurrency` is a single integer for `consumersPerQueue`. This annotation also overrides factory concurrency settings, so when debugging, inspect **both the annotation and the factory**, not just `application.yml`.

## 9. Tuning Prefetch, Concurrency, and Backpressure Together

Caches and executors are **client-side resources**. Actual speed also depends on how long consumers take and how many unacknowledged deliveries the broker may dispatch.

### 9.1. Prefetch Is Unacknowledged Deliveries, Not Thread Count

RabbitMQ can deliver multiple messages to a consumer before receiving ACKs up to `prefetchCount`. In modern Spring AMQP, the documented default since 2.0 is **250**; however, this is **not** optimal for every system, especially with large payloads or slow processing.

| Workload | Experimental Starting Point | Risks to Monitor |
|---|---|---|
| Small payloads, fast listener, ample downstream | Medium to high prefetch, raised in steps | Rising unacked, reduced consumer fairness |
| Large payloads (several MB) | Low prefetch | Heap and GC pressure from client-buffered messages |
| Slow API calls or small DB pool | Low–medium prefetch, concurrency matched to downstream | Threads blocked on I/O, DB pool exhaustion, retry storms |
| Strict ordering with one active consumer | Try `prefetch=1` and one synchronous consumer | Lower throughput; requeues/retries still need care |
| Many consumers, low traffic | Small prefetch for fairer distribution | Trades off extra round-trips |

A simple estimate of **unacknowledged deliveries potentially held** when the broker grants full credit:

~~~text
Approximate unacked upper bound
  active consumers × prefetch

Example:
  12 consumers × prefetch 64
  ≈ 768 deliveries potentially unacked concurrently.
~~~

This is a **design estimate**, not a guaranteed steady unacked count. RabbitMQ enforces prefetch per its QoS semantics; listener containers, transactions, multiple consumers, and queue types also affect reality. Combined with payload size and object conversion, 768 buffered deliveries can consume substantial heap.

### 9.2. Estimating Concurrency from Processing Time

Little's Law gives a minimum estimate for a stable processing stage:

\[
\text{Mean concurrent tasks} \approx
\text{Target throughput (message/s)} \times
\text{Mean processing time (s/message)}
\]

For example, targeting 100 messages/second with a 0.15-second mean processing time requires around **15 concurrent tasks** *assuming sufficient resources*. This does not guarantee 15 consumers will satisfy p99 latency, because service times vary alongside queueing overhead, redeliveries, and database contention.

Check **consumer concurrency** against:

- CPU cores and task profile (CPU-bound vs. I/O-bound).
- Database connection pool and transaction duration.
- Rate limits of downstream HTTP services.
- Memory and `prefetch × payload size`.
- Maximum channels allowed by cache cap and broker.
- Overhead from publisher confirms, retries, and dead-lettering.

When downstream is saturated, adding consumers usually just increases **wait queues, transaction locks, and timeouts**. At that point, apply **backpressure**, cap concurrency, and use backoff error handling.

### 9.3. Batching and ACKs Raise Throughput While Shifting Failure Boundaries

In SMLC, `batchSize` can govern ACK/transaction batching where applicable; DMLC supports `messagesPerAck` and `ackTimeout` to cut individual ACK traffic. However, ACK optimization must evaluate **latency, redelivery blast radius, retries, and idempotency**. A single failing message can force multiple related deliveries to be reprocessed depending on the model.

Batching publishes or ACKs reduces overhead under heavy load, yet does not turn delivery into exactly-once. For critical business flows, preserve a stable `eventId`, ACK after DB commit, and use inbox/outbox or unique keys so business effects are never duplicated.

## 10. Observing the Channel Cache Properly

`CachingConnectionFactory` exposes `getCacheProperties()` for runtime statistics. With `CacheMode.CHANNEL`, useful fields include:

| Property | How to Read It | Decisions It Informs |
|---|---|---|
| `channelCacheSize` | Current cache setting | Verify actual runtime value, not just YAML |
| `idleChannelsNotTx` | Idle non-transactional channels | Possible over-allocation if consistently high under low load |
| `idleChannelsNotTxHighWater` | Peak recorded idle non-TX channels | Hitting cache size may warrant investigating churn |
| `idleChannelsTx` | Idle transactional channels | Separate TX path from non-TX path |
| `idleChannelsTxHighWater` | High-water mark for TX group | Do not infer from non-TX high-water |
| `connectionName` / `localPort` | Correlates client connection with broker Management UI | Tracing connection/channel churn |

With `CacheMode.CONNECTION`, properties also include `openConnections`, `idleConnections`, `idleConnectionsHighWater`, and per-connection/port channel properties.

Application logging example:

~~~java
import java.util.Properties;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;

public void logCacheSnapshot(CachingConnectionFactory factory) {
    Properties p = factory.getCacheProperties();
    // In production, export metrics/gauges with stable labels or use rate-limited logging.
    System.out.println("cacheMode=" + p.getProperty("cacheMode"));
    System.out.println("channelCacheSize=" + p.getProperty("channelCacheSize"));
    System.out.println("idleChannelsNotTx=" + p.getProperty("idleChannelsNotTx"));
    System.out.println(
            "idleChannelsNotTxHighWater=" +
            p.getProperty("idleChannelsNotTxHighWater"));
}
~~~

This is a diagnostic **snapshot**; never log it on every message. Do not conclude "high-water mark equals cache size" alone proves you need a bigger cache: it might be sized just right while the broker is disk-bound or listeners are waiting on the DB. Combine it with **channel open/close rates**, active channels, checkout timeouts, and publish latency.

### 10.1. Metrics to Correlate

| Source | Metrics to Inspect | Meaning |
|---|---|---|
| RabbitMQ Management/Prometheus | Connections/channels per connection; channel open/close churn | Diagnose undersized cache or channel leaks |
| Spring `CachingConnectionFactory` | Cache properties/high-water marks | Understand actual cache utilization |
| Micrometer/Actuator or custom metrics | Executor active threads, pool size, queued tasks, rejections | Spot thread starvation in client callback or SMLC executor |
| RabbitMQ queue | `messages_ready`, `messages_unacknowledged`, consumer count, redeliver rate | Spot backlogs and slow ACKs |
| Producer | Confirm latency, NACKs, returns, in-flight attempts | Spot broker/routing/publisher bottlenecks |
| Business layer | DB pool wait time, SQL p99, external API timeouts | Spot downstream bottlenecks outside RabbitMQ |
| JVM | CPU, GC pauses, heap, blocked threads | Find systemic causes slowing all callbacks |

Never expose RabbitMQ Management or metrics endpoints to the public Internet just to scrape metrics; restrict them to monitoring networks with proper TLS and role-based access.

## 11. Symptom – Cause – Action Matrix

| Symptom | Common Cause | How to Verify | Action to Test |
|---|---|---|---|
| Channel count rises/drops constantly | Cache too small for bursts or channels closing abnormally | Broker channel churn, cache high-water, logs | Raise cache with measurements; inspect exceptions closing channels |
| `AmqpTimeoutException` on publish | Hard channel cap exhausted | Checkout timeout > 0, active consumer/channel counts | Separate publisher connection or raise cap appropriately; bound producer concurrency |
| Broker channel limit hit | Too many total channels or channel leak | Channel count per connection, broker limit | Reduce concurrency, close manual channels properly |
| `AmqpResourceNotAvailableException` | Cannot open channel, e.g., broker `channel_max` | Broker limits and Spring logs | Bounded backoff/retry, adjust resources |
| SMLC throughput flat despite high max concurrency | SMLC executor starved of threads or DB overloaded | Thread pool, consumer count, DB pool waits | Provision enough executor threads; cap down to DB limit |
| DMLC listener slow despite larger `taskExecutor` | DMLC runs callbacks on Rabbit client threads | Client executor threads, blocked stack traces | Tune client executor or switch to SMLC |
| Too many unnecessary connections/threads | Using `CacheMode.CONNECTION` | `openConnections`, thread dumps, broker metrics | Return to CHANNEL if multiple connections aren't needed |
| Publish p99 climbs with confirms on | Waiting sequentially per confirm, high broker I/O | Outstanding confirms and latency | Bounded confirm pipelining/batching; do not drop ACKs |
| Queue backlog grows while channels stay steady | Slow listener/DB/API | Processing p95, DB waits, redeliveries | Optimize business logic, scale consumers to capacity |
| Unacked climbs, high heap/GC | Prefetch too high for heavy payloads | `Unacked × payload`, heap profile | Lower prefetch, reduce concurrency, split heavy-payload queues |
| Both publisher and consumer stall when broker blocks | Sharing one connection under flow control | `ConnectionBlockedEvent`, broker alarms | Relieve broker pressure; consider separate publisher connection |
| Messages processed twice after reconnect | ACK lost before broker or confirm lost | Event IDs, redelivered logs, outbox state | Idempotency and backoff retries, not just cache tuning |

**Every change must be followed by measurement.** A configuration that eliminates channel churn while worsening p99 latency due to checkout blocking is not a successful optimization.

## 12. Designing Reproducible Benchmarks

To verify whether enlarging the channel cache or executor actually helps, keep comparison conditions consistent. Never benchmark "config A with 3 consumers and 1 KB payloads" against "config B with 16 consumers and 64 KB payloads".

### 12.1. Define Measurement Targets

Example targets for an order creation system:

| Target Metric | How to Measure | Why It Is Needed |
|---|---|---|
| Publish throughput (message/s) | Valid broker-confirmed publishes per second | Counting send return without confirms overstates real throughput |
| End-to-end throughput (event/s) | Business events committed successfully by consumers per second | Reflects real capacity, not just enqueue speed |
| p50/p95/p99 publish latency | From publish start to confirm or policy outcome | Catches tail latency when channel checkout blocks |
| p95/p99 listener processing time | From listener entry to business transaction completion | Separates broker wait from DB/API wait |
| Queue lag | Ready message count and waiting message age | Measures backlog when load exceeds capacity |
| Memory/CPU/GC | JVM and RabbitMQ node metrics | Weighs resource cost of more threads/prefetch |
| Errors/retries | Channel timeouts, NACKs, returns, redeliveries, DLQ | Prevents optimizing throughput by losing messages |

**Never sacrifice correctness during benchmarks:** reconcile unique `eventId`s created, received by the broker, committed by consumers to the DB, and deduplicated. High rates achieved by ACKing before processing are meaningless.

### 12.2. Single-Variable Test Matrix

| Run | `channelCacheSize` | `checkoutTimeout` | SMLC Concurrency | Prefetch | Objective |
|---|---:|---|---:|---:|---|
| A – baseline | 25 | 0 | 4 | 32 | Baseline state, channel churn, p99 |
| B – larger cache | 64 | 0 | 4 | 32 | Evaluate channel reuse benefit |
| C – bounded cache | 64 | 2s | 4 | 32 | Observe backpressure / checkout timeouts |
| D – more consumers | 64 | 2s | 8 | 32 | Test DB and executor headroom |
| E – lower prefetch | 64 | 2s | 8 | 8 | Measure heap, fairness, unacked, and throughput |
| F – controlled overload | 64 | 2s | 8 | 32 | Evaluate timeouts, retries, broker blocked, recovery |

These numbers are for **illustrative experiments only**. If Run A already satisfies SLOs, there is no need to apply every change just because it "might" raise raw rates.

### 12.3. Benchmark Procedure

1. Pin **RabbitMQ, Erlang, Spring AMQP, Java Client, JDK** versions, queue type (classic/quorum), replica count, TLS, publisher confirms, and message durability.
2. Keep payload sizes/types, schema conversion, exchange/binding paths, and business code identical.
3. Separate **warm-up** from measurement so caches/connections initialize; run long enough to observe steady state.
4. Repeat runs and compare median/p95/p99 at identical loads; align CPU, memory, GC, and DB metrics on the same timestamps.
5. Verify consumer commit counts, duplicates, and lost-event flags; never ignore retries/DLQ.
6. Change **one primary variable** per run, except in dedicated interaction runs.
7. Ramp load until saturation appears: throughput plateaus while latency/errors/backlog climb.
8. Test recovery when stopping/restarting clients or the broker; a config fast in steady state may catch up very slowly.

A complete test report must state **"which config performs better against which SLO, under what load, and at what cost and risk"**, not merely "TPS +20%".

## 13. Testing Resource Exhaustion and Connection Failures

Performance tuning must never weaken guarantees around publisher confirms, ACKs, retries, dead-lettering, and transactions.

| Test | How to Simulate | What to Verify |
|---|---|---|
| Insufficient channel cache | Lower cache size, raise publisher concurrency | Visible churn; no dropped messages from swallowed exceptions |
| Hard channel cap | `checkoutTimeout > 0`, exceed cap concurrently | Requests wait then fail gracefully on timeout; metrics/circuit breaker/backoff active |
| Channels held too long | Slow request/reply or long-running listener | Clear thread stacks; zero channel leaks; business deadlines enforced |
| SMLC executor starved | Set max pool below desired consumers in staging | Consumers fail to scale or tasks reject; alert fires |
| DMLC client executor saturated | Add queues/consumers or inject slow callbacks | Lag/active threads climb; monitor `taskExecutor` confirmed not to fix it |
| DB pool congested | Cap DB connections, raise listener concurrency | Throughput plateaus, DB waits grow; backpressure protects DB |
| Excessive prefetch | Heavy payloads and slow consumers | Heap/unacked/GC climb; lowering prefetch recovers |
| Publisher connection blocked | Trigger broker resource alarm in isolated lab | `blocked/unblocked` events observed; producer avoids needlessly stalling consumer |
| Connection lost mid-publish | Drop network before confirm arrives | Outcomes may be unknown; outbox retains event; retry reuses `eventId` |
| Consumer ACK lost | Kill consumer after DB commit, before broker ACK | Redelivery occurs; idempotent consumer avoids double writes |
| Broker restart/canary upgrade | Restart node per test plan | Connections/channels re-established, topology intact, producer/consumer recover |
| Rapid DLQ growth | Validation-failing payloads + retry policy | Bad messages quarantined, zero infinite retry loops |

These tests require **real RabbitMQ** (e.g., Testcontainers or a staging broker). Mocking `RabbitTemplate` only tests method invocations and cannot reproduce broker memory alarms, channel limits, network resets, or redeliveries.

## 14. Common False Assumptions

| Claim | Reality |
|---|---|
| "`channelCacheSize=25` means at most 25 channels are created" | By default it caches **idle channels**, unless `checkoutTimeout > 0` |
| "`connectionCacheSize=10` means at most 10 connections" | That is the **idle connection retention** count; use `connectionLimit` to cap total |
| "Every consumer needs its own TCP connection" | One connection multiplexes many channels; consumers normally hold separate channels |
| "Switching to CONNECTION mode is a general throughput boost" | Adds sockets/threads; may not improve rates and impacts auto-declaration |
| "SMLC and DMLC use `taskExecutor` the same way" | SMLC runs listeners on `taskExecutor`; DMLC runs directly on RabbitMQ client threads |
| "Increasing DMLC `taskExecutor` adds listener callback threads" | DMLC `taskExecutor` is mainly for monitors; tune the client executor |
| "Having 32 threads always processes 32 messages concurrently" | Concurrency is also bounded by consumers, channels, DB pool, I/O, and prefetch |
| "High prefetch is always faster" | Heavy payloads cause heap pressure, unacked backlogs, and consumer imbalance |
| "Publisher confirm ACK means the consumer finished" | Confirm verifies publish acceptance, not business completion |
| "Spawning an async task and returning is a safe optimization" | May ACK before DB commit; preserve proper lifecycle/settlement |
| "`getCacheProperties` high-water equal to cache size always means raise cache" | Evaluate channel churn, latency, and broker load together |
| "Caches, executors, and queue depth guarantee exactly-once" | Must handle redeliveries, duplicates, and idempotent business effects |

## 15. Pre-Production Configuration Checklist

1. **Define workload:** messages/second, payload sizes, bursts, latency SLAs, durability, queue type, and processing duration.
2. **Choose cache mode:** prefer `CHANNEL` unless there is an explicit need for multiple TCP connections.
3. **Understand channel caps:** with `checkoutTimeout = 0`, cache size is not a hard limit; with positive timeout, budget channels across all producers and consumers.
4. **Inspect the cache:** read cache properties and broker channel open/close churn before raising sizes.
5. **Evaluate a separate publisher connection:** especially when publishing and consuming in the same service risk broker blocks; check transaction exceptions.
6. **SMLC:** size executor for `maxConcurrentConsumers`, monitor active threads/rejections; avoid opening more consumers than the DB supports.
7. **DMLC:** size the RabbitMQ client executor for real callbacks; do not waste effort tuning the monitor executor.
8. **Prefetch:** choose by payload, consumer count, memory, and ordering; monitor unacked alongside heap/GC.
9. **Reliability:** publisher confirms/returns, post-commit ACKs, backoff retries, DLQ, idempotency, and outbox where required.
10. **Backpressure:** bound resources and handle `AmqpTimeoutException`; avoid hot retries that amplify load.
11. **Thread safety:** use `RabbitTemplate` properly, avoid ad-hoc concurrent sharing of native channels, and name executors clearly.
12. **Benchmark:** compare p95/p99, throughput, and error rates under identical conditions; measure both steady state and recovery.
13. **Operations:** alert on channel churn, broker alarms, unacked/ready, executor queue/rejections, DB waits, and redeliveries.
14. **Rollout:** canary configuration changes, test restart/recovery, keep rollback ready, and verify new channel caps actually take effect.

### Official Documentation

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): CachingConnectionFactory, channel cache, cache modes, connection limits, and cache statistics.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): client executor vs. SMLC/DMLC taskExecutor.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): SMLC/DMLC characteristics.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): concurrency, dynamic scaling, `consumersPerQueue`.
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch and listener containers.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.cache.*` and `spring.rabbitmq.listener.*` settings.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): separate publisher connection, scoped operations, and publish ordering.

**Conclusion:** Spring AMQP performance optimization must target the right layers: **connections** for sockets/I/O, **channel caches** for reusing publish/consume resources, **executors** for callbacks and listener invocations, and **consumer concurrency + prefetch** to pace work entering downstream systems. In particular, remember that default `channelCacheSize` is not a hard cap, and SMLC and DMLC use executors differently. By basing settings on high-water marks, broker metrics, p95/p99 latency, DB capacity, and overload testing, you can increase throughput while keeping publisher confirms, ACK/NACK, retries, dead-lettering, and idempotency intact.
