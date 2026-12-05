# Channel Exhaustion, Executor Starvation, or Broker-Blocked Publishers

When a Spring AMQP application suddenly publishes slowly, `@RabbitListener` stops receiving messages, API calls time out, or queue backlogs climb, three distinct root causes are frequently conflated: **AMQP channel exhaustion**, **executor starvation**, and **RabbitMQ blocking the publishing connection**. They produce similar symptoms yet require opposite remedies: adding threads against an out-of-RAM broker makes things worse, while restarting the app only temporarily masks a channel leak.

This lesson belongs to the **Troubleshooting** chapter of the **SPRING_AMQP** module. We use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, ACK/NACK, retries, dead-lettering, publisher confirms, and observability signals to pinpoint the root cause, reduce message loss/duplication risks, and restore service.

> **Scope:** RabbitMQ AMQP **0-9-1**, Spring AMQP **3.2.x** / Spring Boot **3.5.x**, Java 17+. Generic AMQP 1.0 clients and RabbitMQ Streams use distinct protocols and resources; do not extrapolate AMQP 0-9-1 channel conclusions blindly to them.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **connection**, **channel**, **channel cache/pool**, **listener executor**, **RabbitMQ Java Client dispatch executor**, and **connection blocked**.
2. Use logs, exceptions, RabbitMQ Management, CLI, and JVM thread dumps to take the right investigation branch.
3. Understand that `channelCacheSize` is **not** a hard channel limit by default, yet becomes one when `channelCheckoutTimeout > 0`.
4. Diagnose channel leaks, churn, `channel_max`, and `channel_max_per_node` limits.
5. Diagnose SMLC worker starvation vs DMLC client dispatch thread starvation.
6. Explain RabbitMQ memory/disk alarms, `connection.blocked`, and deadlocks when publishers and consumers share a connection.
7. Properly configure `CachingConnectionFactory`, listener factories, executors, and separate publisher connections.
8. Design publish recovery with correlated confirms, returns, outboxes, and idempotency when broker state is uncertain.
9. Execute runbooks, load/failure tests, and cause-specific alerts.

## 2. Three Bottleneck Points in One Message Flow

```mermaid
flowchart LR
    API["API / job"] --> PUB["RabbitTemplate"]
    PUB --> CCF["CachingConnectionFactory"]
    CCF --> TCP["AMQP connection"]
    TCP --> EX["RabbitMQ exchange"]
    EX --> Q["Work queue"]
    Q --> CONT["SMLC / DMLC"]
    CONT --> THREAD["Executor / dispatch threads"]
    THREAD --> DB["Business / DB"]

    CCF -. "Channel checkout / channel_max" .-> A["A. Channel exhaustion"]
    THREAD -. "Pool full / task rejected" .-> B["B. Executor starvation"]
    TCP -. "Broker resource alarm" .-> C["C. Connection blocked"]
```

One root cause can trigger **symptoms of the other two**. For example, a broker disk alarm -> publishers block waiting on confirms -> listeners publishing replies hold threads -> executor fills -> ACKs slow down -> `messages_unacknowledged` climbs. Therefore, **never stop at the last symptom**.

### 2.1 Quick Decision Table

| Signal | Channel exhaustion | Executor starvation | Broker blocking publisher |
| --- | --- | --- | --- |
| Logs | `AmqpTimeoutException` on checkout; `AmqpResourceNotAvailableException`; `channel_max` | `TaskRejectedException`/`RejectedExecutionException`, slow consumer startup | `ConnectionBlockedEvent`, `connection.blocked`, hung publish/confirm |
| RabbitMQ connections | Running, or closed for exceeding `channel_max` | Usually running | **blocked** or **blocking** |
| Open channels | Near cap, climbing steadily, or high churn | Often normal | Not necessarily rising |
| JVM | Threads waiting for channels | **active=max**, large task queue; thread dumps waiting on DB/HTTP | Threads waiting on socket/write/confirm, cascading |
| Broker alarms | Not required | Not required | **memory/disk resource alarm** |
| Priority fix | Leaks, limits, concurrency | Right executor + downstream | Relieve RAM/disk pressure, separate publisher/consumer |
| Avoid | Raising channels infinitely | Raising concurrency while DB is bottlenecked | Disabling watermarks to keep publishing |

**Never conclude from a single row.** Gather time-aligned evidence across both the app and the broker.

## 3. Runbook: What to Check in the First 10 Minutes

### 3.1 Collect Broker State Before Restarting

Using a privileged admin account in an authorized environment:

```bash
# List cluster resource alarms:
rabbitmq-diagnostics -q alarms

# Node/broker status:
rabbitmq-diagnostics -q status

# Connection names, states, and channel counts:
rabbitmqctl list_connections name state channels

# Which connection owns each channel, consumer count, and unacked count:
rabbitmqctl list_channels connection consumer_count messages_unacknowledged

# Queue backlog and consumer count:
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers
```

Exact fields vary by version; check `rabbitmqctl help list_connections` and `list_channels`. These commands are **read-only** and do not purge or delete messages.

In a RabbitMQ **cluster**, check which node raised the alarm; a memory/disk alarm on one node can block publishing connections across the whole cluster, not just the node your service connects to.

### 3.2 Collect JVM State and Business Metrics

```bash
# Capture several consecutive thread dumps to locate where threads block:
jcmd <java-pid> Thread.print -l
```

In containers/Kubernetes you need appropriate permissions and JDK tools; do not assume `jcmd` exists in every runtime image. Do not leave app-wide DEBUG logging on during an incident because log volume can worsen disk alarms.

Collect simultaneously:

- P95/p99 `RabbitTemplate.convertAndSend` duration and confirm wait latency.
- CCF `getCacheProperties()`, channel cache size, and checkout timeout.
- Connection states `running`, `blocked`, or `blocking`, plus open channel counts.
- `ThreadPoolTaskExecutor.activeCount`, pool size, task queue size, and rejected tasks.
- RabbitMQ memory, free disk, ready/unacked messages, and publish/ACK rates.
- DB pool active/waiters, in-flight HTTP calls, and downstream timeouts.
- Completed business events, pending outbox items, and retry/DLQ backlogs.

### 3.3 Decision Tree

```mermaid
flowchart TD
    START["Slow publish / stalled consumer?"] --> ALARM{"Memory/disk alarm active?"}
    ALARM -- "Yes" --> BC["C: Publisher blocked by broker?<br/>Check blocked events"]
    ALARM -- "No" --> CAP{"Checkout timeout<br/>or channel_max?"}
    CAP -- "Yes" --> CH["A: Channel cache / limit / leak"]
    CAP -- "No" --> EX{"Executor active=max<br/>or missing consumer threads?"}
    EX -- "Yes" --> TH["B: SMLC/DMLC, downstream I/O"]
    EX -- "No" --> OTH["Check topology, TLS, network,<br/>permissions, consumer cancellation"]
```

If multiple answers are "Yes," trace the **triggering root cause** before scaling resources.

---

## 4. Branch A: What Does Channel Exhaustion Actually Mean?

In AMQP 0-9-1, one TCP connection multiplexes multiple logical **channels**. Each consumer typically holds a channel for the lifetime of its subscription; publishers borrow channels to send, run transactions, or perform request–reply.

RabbitMQ bounds channels to protect broker resources:

| Mechanism | Control | Meaning |
| --- | --- | --- |
| Broker per-connection max | `max_channels_per_connection` (alias `channel_max`) | Max channels on **one** connection; negotiated with client. |
| Broker per-node max | `channel_max_per_node` | Total channels on a broker node across all connections. |
| Client requested max | `spring.rabbitmq.requested-channel-max` / client `setRequestedChannelMax` | Client-proposed limit; the lower of client and broker applies. |
| CCF channel cache | `spring.rabbitmq.cache.channel.size` | **By default bounds only retained idle channels**, not total open channels. |
| CCF checkout timeout | `spring.rabbitmq.cache.channel.checkout-timeout` | When **> 0**, channel cache size becomes a hard cap on allocated channels per connection. |

### 4.1 Biggest Trap: Cache Size Is Not a Hard Cap by Default

In Spring AMQP 3.2, `CachingConnectionFactory` defaults to `channelCacheSize=25` and `channelCheckoutTimeout=0`.

Suppose:

```text
channelCacheSize = 10
channelCheckoutTimeout = 0

80 concurrent threads need a channel:
  -> More than 10 channels can open if the broker permits.
When returned:
  -> At most 10 idle channels remain cached.
  -> Excess channels are physically closed.
```

Now change to:

```text
channelCacheSize = 10
channelCheckoutTimeout = 2000 ms

10 channels are busy:
  -> The 11th request waits for a channel to be returned.
  -> If none frees within 2 seconds -> AmqpTimeoutException.
```

**Do not call the second case "the broker ran out of channels"** when the broker still has headroom. That is an application-configured **local CCF checkout cap**.

### 4.2 Broker `channel_max` Differs from CCF Checkout Timeout

If the broker enforces negotiated `channel_max=32` and the app opens a 33rd channel, the broker rejects it and may close the **connection** with an error like:

```text
not_allowed: number of channels opened (...)
has reached the negotiated channel_max (...)
```

This is a protocol limit, not a Spring checkout timeout. If the broker per-node limit is hit, multiple connections can impact each other even before any single connection hits its per-connection max.

**Never raise broker limits indefinitely to hide a channel leak.** Every open channel consumes broker memory and scheduling overhead.

### 4.3 Causes of Excessive Channels

1. Application code calls `createChannel()` directly and forgets `close()`.
2. `@RabbitListener` concurrency is too high, or too many containers/replicas run.
3. Many concurrent `RabbitTemplate.convertSendAndReceive(...)` calls hold channels while waiting for replies.
4. Using `ThreadChannelConnectionFactory` while forgetting `closeThreadChannel()` when threads finish.
5. Using `PooledChannelConnectionFactory` for consumers, where long-lived listeners pin pooled channels until exhausted.
6. Cache size is small relative to concurrency, causing continuous channel creation/closing (**churn**) even without leaks.
7. Channels repeatedly close due to `404 NOT_FOUND`, `PRECONDITION_FAILED`, exclusive consumers, or permissions; the app keeps recreating them, driving churn.
8. Failing to count publisher, admin, and RPC channels when sizing a checkout cap.

### 4.4 Which Exception Proves What?

| Symptom | Analysis |
| --- | --- |
| `AmqpTimeoutException` borrowing a channel | Local checkout cap is likely full and no channel returned before the deadline. |
| `AmqpResourceNotAvailableException` | Unable to open a channel, e.g., `channelMax` or resource limit reached. |
| `ShutdownSignalException ... NOT_ALLOWED` | Broker rejected a protocol/channel limit; may close the connection. |
| `PRECONDITION_FAILED inequivalent arg` | Queue/exchange declaration mismatch—**not** channel capacity, even though the channel closes. |
| `404 NOT_FOUND - no queue/exchange` | Topology/vhost bug; raising channel cache will not fix it. |
| `channel is already closed` | Find the earlier root cause before closure, such as recovery or protocol exceptions. |

Read the **full stack trace + broker logs** at matching timestamps, not just searching for the word `channel`.

## 5. Measuring, Configuring, and Fixing Channel Exhaustion

### 5.1 Reading CCF Cache Properties

Spring AMQP exposes `getCacheProperties()` for cache inspection:

```java
import java.util.Properties;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.stereotype.Component;

@Component
public class RabbitCacheInspector {
    private static final Logger log =
        LoggerFactory.getLogger(RabbitCacheInspector.class);

    private final CachingConnectionFactory factory;

    public RabbitCacheInspector(CachingConnectionFactory factory) {
        this.factory = factory;
    }

    // Invoke from a protected admin endpoint or capture during an incident.
    public void snapshot() {
        Properties stats = factory.getCacheProperties();
        log.info("Rabbit channel cache snapshot: {}", stats);
    }
}
```

Key properties:

- `channelCacheSize`: configured idle cache size.
- `idleChannelsTx` and `idleChannelsNotTx`: **idle cached channels** split by transactional vs non-transactional.
- `idleChannelsTxHighWater` and `idleChannelsNotTxHighWater`: high-water marks of **idle cached channels**.
- `connectionName` and `localPort`: correlates the connection with RabbitMQ Management.

**Do not assume `idleChannelsNotTx=0` means all broker channels are exhausted.** It only shows zero idle channels sitting in the cache at snapshot time. Cross-check broker open channels, in-flight requests, limits, and checkout wait counts.

When using a separate publisher connection sub-factory, also inspect `getPublisherConnectionFactoryCacheProperties()` and the corresponding connection names.

### 5.2 Boot Configuration with Bounded Limits

```yaml
spring:
  rabbitmq:
    requested-channel-max: 128
    cache:
      connection:
        mode: channel
      channel:
        size: 64
        checkout-timeout: 2s
    listener:
      type: simple
      simple:
        concurrency: 4
        max-concurrency: 8
        prefetch: 20
```

In this example:

- `size=64` plus `checkout-timeout=2s` enforces a **CCF channel cap of 64 per connection** per factory semantics.
- `requested-channel-max=128` is the client's proposed limit; if the broker's is lower, the lower value wins.
- SMLC runs 4–8 consumers, each holding a channel.
- `prefetch=20` caps unacked deliveries per consumer, **not channel count**.

These numbers are sizing examples. A cap of 64 channels is too small if real load needs 80 concurrent in-flight RPCs plus 16 consumers. Conversely, raising the cap to 1024 risks broker pressure if headroom is lacking.

**Changing the cap after a connection already opened** may not update the live connection's semaphore; CCF docs note connections may need recreation to apply updated limits. Never call `destroy()` mid-production traffic without planning for redeliveries and deployment impact.

### 5.3 Native Channels Must Be Closed

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.connection.Connection;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;

public final class NativeChannelUsage {
    public void declareForTest(ConnectionFactory factory) throws Exception {
        Connection connection = factory.createConnection();
        Channel channel = null;
        try {
            channel = connection.createChannel(false);
            if (channel == null) {
                throw new IllegalStateException("Cannot create channel");
            }
            channel.queueDeclare("ops.audit.q", true, false, false, null);
        }
        finally {
            if (channel != null) {
                channel.close();
            }
            connection.close();
        }
    }
}
```

With CCF, `channel.close()` returns the channel to the cache if space remains; `connection.close()` on the shared proxy does not necessarily close the underlying physical TCP connection. Using `RabbitAdmin` for declarations and `RabbitTemplate` for publishing is usually safer and simpler than opening raw channels per request.

**Never share a single native `com.rabbitmq.client.Channel` across multiple threads for arbitrary concurrent publishing.** Let the framework manage channel lifecycles and synchronization.

### 5.4 Estimating a Channel Budget

```text
8 SMLC work consumers            ->  8 channels
2 DLQ consumers                  ->  2 channels
20 concurrent publishers (peak) -> 20 channel leases
10 concurrent RPC                -> 10 channel leases
Admin + margin                   ->  4 channels
------------------------------------------------
Estimated concurrent demand      -> 44 channels
```

If the local cap is 32, timeouts happen even when broker per-connection max is 128. When publishers use a separate connection, budget **per connection** rather than summing across connections. This is an illustrative sizing model: measure open channels, churn, and real peak concurrency.

### 5.5 `PooledChannelConnectionFactory` and `ThreadChannelConnectionFactory`

- `CachingConnectionFactory` suits most Spring AMQP workloads; the framework automatically returns channels for `RabbitTemplate`/container operations.
- `PooledChannelConnectionFactory` uses Apache Commons Pool2 with a bounded pool (Pool2 defaults can be as small as 8 channels/pool) and can **block indefinitely** when exhausted. **Never use it for long-lived consumers**, because listeners hold channels open continuously.
- `ThreadChannelConnectionFactory` binds channels to threads; when using short-lived threads, always call `closeThreadChannel()` to prevent leaks.

A hung publisher might be blocked waiting on a **channel pool** (not a blocked broker). Always verify **which connection factory bean is actually injected**, especially in apps with multiple factories or routing connection factories.

---

## 6. Branch B: Executor Starvation — SMLC vs DMLC Listener Execution

Spring AMQP involves several thread pools:

1. **RabbitMQ Java Client** threads for connections, dispatching, and callbacks.
2. **SimpleMessageListenerContainer (SMLC) `taskExecutor`** threads running consumers and business listeners.
3. **DirectMessageListenerContainer (DMLC) `taskExecutor`** threads, primarily for consumer monitoring/scheduling.
4. HTTP server threads, schedulers, custom business executors, Spring Retry, and downstream clients.

A log entry saying "executor saturated" does not identify **which pool** ran out of threads.

### 6.1 SMLC: Consumer Workers Come from the Container `taskExecutor`

SMLC buffers deliveries in an internal handoff queue between the RabbitMQ Java Client and worker threads. Workers from the container `taskExecutor` invoke `@RabbitListener`; if the method blocks on DB/HTTP calls, the worker thread stays pinned, ACKs stall, and the broker accumulates `messages_unacknowledged`.

```mermaid
flowchart LR
    R["RabbitMQ broker"] --> DISPATCH["RabbitMQ Client dispatch"]
    DISPATCH --> BUFFER["SMLC internal handoff queue"]
    BUFFER --> EX["SMLC taskExecutor<br/>consumer worker"]
    EX --> LISTENER["@RabbitListener"]
    LISTENER --> DB["DB / HTTP / CPU"]
```

By default, if unconfigured, SMLC uses `SimpleAsyncTaskExecutor`. Once you supply a bounded `ThreadPoolTaskExecutor`, it must have enough workers for **all listener containers sharing that executor**.

Signs of SMLC worker starvation:

- `ThreadPoolTaskExecutor.activeCount ≈ maxPoolSize`, queue depth climbs, or tasks are rejected.
- Listener configured with `concurrency=8` fails to start all 8 consumer tasks.
- Broker shows zero alarms and normal channel counts, yet consumer count or ACK rate stays low.
- Thread dumps show consumer workers blocked in `HikariPool.getConnection()`, locks, socket reads, or `Future.get()`.

### 6.2 Configuring a Bounded `ThreadPoolTaskExecutor` for SMLC

Example for an app using Spring AMQP 3.2:

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ListenerThreadConfig {

    @Bean("rabbitListenerExecutor")
    ThreadPoolTaskExecutor rabbitListenerExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("rabbit-worker-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(0);
        executor.setKeepAliveSeconds(30);
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(15);
        return executor; // Spring initializes the bean lifecycle.
    }

    @Bean("boundedListenerFactory")
    SimpleRabbitListenerContainerFactory boundedListenerFactory(
            ConnectionFactory connectionFactory,
            ThreadPoolTaskExecutor rabbitListenerExecutor) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setTaskExecutor(rabbitListenerExecutor);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(20);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Listener pointing to the **right factory**:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderWorker {
    private final OrderService orders;

    public OrderWorker(OrderService orders) {
        this.orders = orders;
    }

    @RabbitListener(
        id = "order-worker",
        queues = "orders.work.q",
        containerFactory = "boundedListenerFactory")
    public void consume(String payload) {
        orders.processIdempotently(payload);
    }
}
```

`OrderService` is a hypothetical business bean. Concurrency 4–8 and executor size 8–12 illustrate **headroom**; account for every container sharing the pool and actual downstream DB/HTTP capacity.

**Why `queueCapacity=0`?** This example avoids holding a long backlog of queued tasks so excess consumer tasks fail fast and visibly. A small bounded queue can also make sense with justification. Never use an unbounded queue for latency-sensitive tasks without measuring queue depth and latency.

**Danger point:** if the executor has only 2 threads while SMLC tries to launch 8 consumer tasks, remaining consumer tasks fail to schedule. Raising `prefetch` does not create additional workers.

### 6.3 DMLC: Business Listeners Run on RabbitMQ Client Dispatch Threads

DMLC behaves differently:

- `@RabbitListener` runs **directly on RabbitMQ Java Client threads**.
- `taskExecutor` on DMLC is used primarily for consumer monitoring/scheduling tasks.
- `consumersPerQueue` scales consumers **per queue**, not a shared SMLC-style worker pool.
- If the handler performs slow synchronous HTTP/database calls, it blocks the **dispatch thread**, starving other deliveries sharing that client executor.

Therefore **increasing DMLC's `taskExecutor` does not add business listener dispatch threads**.

| Observation | SMLC | DMLC |
| --- | --- | --- |
| Thread executing business listener | Container `taskExecutor` worker | RabbitMQ Client dispatch |
| Container `taskExecutor` | Directly critical for handlers | Primarily monitoring |
| Concurrency | `concurrentConsumers/maxConcurrentConsumers` | `consumersPerQueue` |
| If DB query is slow | Pins SMLC worker | Pins client dispatch thread |
| Where to inspect on thread exhaustion | SMLC pool and downstream | RabbitMQ Client connection executor and downstream |
| Scaling the wrong pool | Listener still starved of workers | Monitoring threads grow while dispatch stays unchanged |

### 6.4 Executor on `CachingConnectionFactory`

Spring exposes `CachingConnectionFactory.setExecutor(Executor)` for the RabbitMQ Java Client to use when opening connections. Spring AMQP documentation notes the default internal client executor sizes threads based on `Runtime.availableProcessors() × 2` at time of writing; exact sizing can vary across client versions.

Example in **plain Spring configuration** (avoid duplicating Boot's auto-configured factory):

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ClientDispatchConfig {

    @Bean(destroyMethod = "shutdown")
    ExecutorService rabbitClientExecutor() {
        // Illustrative: production should use a bounded pool
        // with explicit thread names, metrics, and shutdown policy.
        return Executors.newCachedThreadPool();
    }

    @Bean
    CachingConnectionFactory rabbitConnectionFactory(
            ExecutorService rabbitClientExecutor) {

        var nativeFactory =
            new com.rabbitmq.client.ConnectionFactory();
        nativeFactory.setHost("localhost");

        var springFactory = new CachingConnectionFactory(nativeFactory);
        springFactory.setExecutor(rabbitClientExecutor);
        return springFactory;
    }
}
```

**Never use an unbounded `newCachedThreadPool()` under heavy load without capacity planning.** The snippet solely illustrates *which executor layer* applies. If the app already uses Boot's CCF bean, customize it cleanly rather than registering a second competing factory bean.

**Never share a small pool between client callbacks/dispatch and blocking business jobs.** Callback starvation delays ACKs, consumer recovery, and publisher confirm delivery.

### 6.5 Thread Dumps Point to Different Root Causes

| Stack/state | Investigation direction |
| --- | --- |
| `HikariPool.getConnection` | DB pool exhausted, long transactions, or connection leaks. |
| `SocketInputStream.socketRead` / HTTP client wait | Slow partner, missing timeouts, circuit breaker/bulkhead needed. |
| `CompletableFuture.join` / `Future.get` | Task awaiting callbacks scheduled on the **same** full pool. |
| `ReentrantLock.lock` / `Object.wait` | Lock contention/deadlock, dependency cycle. |
| `CachingConnectionFactory.createChannel` | Channel cap/leak; WAITING thread symptom caused by **Branch A**. |
| `RabbitTemplate.convertAndSend` / confirm wait | May be broker-blocked; inspect **Branch C**. |
| `ThreadPoolExecutor.getTask` | Worker is idle—not proof of pool exhaustion. |

**If 16 workers are blocked waiting on a 4-connection DB pool, scaling workers to 64 usually makes things worse.** Fix downstream concurrency, SQL, timeouts, and transactions first.

---

## 7. Branch C: Broker Actively Blocking Publishers

RabbitMQ enforces a **memory high watermark** and **disk free limit** to protect nodes from OOM crashes or disk exhaustion. When either alarm triggers, RabbitMQ **pauses reading from publishing AMQP connections** (TCP backpressure).

Clients supporting the protocol extension receive `connection.blocked`; once **all** resource alarms clear, clients receive `connection.unblocked`. The TCP socket stays open, yet publishers time out or stall indefinitely awaiting confirms.

### 7.1 Distinguish `blocked`, `blocking`, and `running`

| Connection state | Operational meaning |
| --- | --- |
| **blocked** | Connection published traffic and was paused by the broker due to an alarm. |
| **blocking** | Connection has not published yet while an alarm is active; consume-only traffic can still proceed. |
| **running** | Normal state at the moment of inspection; does not guarantee business health. |

**Never conclude `blocking` means all consumers stopped.** Per RabbitMQ, consume-only connections continue receiving and ACKing messages to help drain pressure. However, sharing **one connection** between publisher and consumer risks cascading lockups.

Also note: **transient flow control** when the broker ingests slower than publishers send does not necessarily trigger a resource alarm or `ConnectionBlockedEvent`; distinguish it using broker metrics.

### 7.2 Cluster-Wide Resource Alarms

If Node 3 reports low disk while your app connects to Node 1, publishing on Node 1 is still blocked by the **cluster-wide alarm**. Therefore:

1. Run `rabbitmq-diagnostics -q alarms`.
2. Check memory and free disk on every RabbitMQ node.
3. Inspect `list_connections` and connection states on the node the app connects to.
4. Check queue replication, quorum queues, disk I/O, and backlogs.
5. Never conclude "my connected node has plenty of RAM, so there can't be a broker alarm."

**Never disable watermarks just to keep publishing.** Watermarks are broker survival mechanisms; disabling them risks full disks, OOM crashes, and data loss.

### 7.3 Spring AMQP Emits `ConnectionBlockedEvent` / `ConnectionUnblockedEvent`

Since Spring AMQP 2.0, `AbstractConnectionFactory` emits:

- `org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent`.
- `org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent`.

Simple listener logger:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionBlockedEvent;
import org.springframework.amqp.rabbit.connection.ConnectionUnblockedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitBlockMonitor {
    private static final Logger log =
        LoggerFactory.getLogger(RabbitBlockMonitor.class);

    private final AtomicBoolean publisherBlocked = new AtomicBoolean();

    @EventListener
    public void blocked(ConnectionBlockedEvent event) {
        publisherBlocked.set(true);
        log.error("RabbitMQ connection BLOCKED: {}",
                  event.getConnection());
    }

    @EventListener
    public void unblocked(ConnectionUnblockedEvent event) {
        publisherBlocked.set(false);
        log.info("RabbitMQ connection UNBLOCKED: {}",
                 event.getConnection());
    }

    public boolean isPublisherBlocked() {
        return publisherBlocked.get();
    }
}
```

This is a **minimal single-connection example**. With multiple connections, a single `AtomicBoolean` misreports global status: track state per connection identity and node alongside broker alarm metrics.

**Never publish new messages or perform blocking I/O inside a blocked event callback.** Keep callbacks fast—update logs, metrics, or circuit-breaker flags without stalling notification dispatch.

### 7.4 Deadlock When a Listener Must Also Publish

Suppose `@RabbitListener`:

```text
Receive order
  -> DB commit or business check
  -> RabbitTemplate.convertAndSend("processed-event")
  -> return
  -> AUTO ACK original message
```

When the **same `CachingConnectionFactory`/connection** serves both consumer and publisher, RabbitMQ can block publishing under a resource alarm:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Shared connection
    participant L as @RabbitListener
    participant T as RabbitTemplate
    B->>C: connection.blocked
    L->>T: Publish processed event
    T->>C: basic.publish / wait confirm
    Note over T,C: Publish makes zero progress
    Note over L: Listener never returns -> ACK stalls
    Note over B: Resource pressure persists
```

Spring AMQP warns about this deadlock risk on a shared CCF. **Using a separate publisher connection** resolves this whenever the publisher does not strictly need to share the consumer's AMQP transactional channel.

### 7.5 Separating the Publisher Connection via `RabbitTemplate`

You can configure `RabbitTemplate.setUsePublisherConnection(true)` (available since Spring AMQP 2.0.2):

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PublisherConnectionConfig {

    @Bean
    RabbitTemplate rabbitTemplate(
            CachingConnectionFactory connectionFactory) {
        var template = new RabbitTemplate(connectionFactory);
        template.setUsePublisherConnection(true);
        return template;
    }
}
```

With Spring Boot, declaring such a bean replaces Boot's auto-configured template; ensure **message converters, confirms/returns, `mandatory`, observation, and post-processors** remain properly configured. Customizing Boot's existing `RabbitTemplate` before traffic starts is often cleaner than replacing it.

**Exception:** when a publisher participates in a **consumer's transactional channel**, it cannot split onto a separate publisher connection and stay in the same AMQP transaction. If business semantics require near-atomic "DB commit, publish, and ACK," prefer a **transactional outbox + idempotency** instead of assuming a separate connection joins the transaction.

**Separating connections does not cure disk/memory alarms**; it simply lets consumers keep draining and relieving broker pressure without getting wedged behind blocked publishers.

### 7.6 Resolving Resource Alarms

| Alarm/pressure | What to check | Remediation |
| --- | --- | --- |
| **Memory high watermark** | Memory breakdown, queue backlogs, message sizes, connections/channels. | Throttle ingress, drain backlogs, limit publishers, scale capacity systematically. |
| **Disk free limit** | RabbitMQ data directory, PVC quotas, logs, replication/queue storage. | Expand storage, throttle ingress, clean up per **approved** retention—never purge blindly. |
| **Transient flow control** | Publish rate vs disk I/O, quorum replication latency, broker saturation. | Backpressure, rate limiting, load balancing/architecture tuning. |
| **Connection/file descriptor limit** | OS fd limits, connection churn, connect failures. | Reduce churn, tune limits properly; do not confuse with `connection.blocked`. |

In clusters, memory/disk pressure propagates; inspect **the entire cluster**, never just a single node.

### 7.7 Publisher Confirm Timeout Means *Uncertain* Outcome

During a blocked connection or network failure:

- The broker may have received the message while the publisher **never received the confirm**.
- Or the broker may never have read the message.
- `RabbitTemplate.convertAndSend(...)` returning normally does not prove durable broker confirmation, depending on workflow.
- A confirm timeout never proves the message **was not sent**.

If the client retries with a **brand-new event ID** on every timeout, duplicate business processing occurs. The reliable pattern combines publisher confirms + mandatory returns, a **durable outbox storing unconfirmed events**, retries reusing the stable event ID, and idempotent/inbox consumers.

---

## 8. Spring Boot Properties: Tuning the Right Layer

Reference example on Spring Boot 3.5:

```yaml
spring:
  application:
    name: order-worker
  rabbitmq:
    requested-channel-max: 128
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
        prefetch: 20
        default-requeue-rejected: false

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

**Never copy values to production without measuring:** 64 channels, 8 consumers, and prefetch 20 can be excessive or insufficient depending on throughput, message sizes, replica counts, and downstream capacity.

| Property/API | What it affects | What it does NOT do |
| --- | --- | --- |
| `cache.channel.size` | Idle cache; becomes cap when checkout timeout > 0. | Does not change broker `channel_max`. |
| `cache.channel.checkout-timeout` | Wait deadline when channel cap applies. | Does not bound publisher confirm waits. |
| `requested-channel-max` | Client-requested per-connection limit. | Does not change broker per-node limits. |
| `listener.simple.concurrency` | Minimum SMLC consumer workers. | Does not add DMLC client dispatch threads. |
| `listener.direct.consumers-per-queue` | DMLC consumers per queue. | Does not enlarge SMLC worker pools. |
| `listener.simple.prefetch` | Max unacked deliveries per consumer. | Not a channel budget. |
| `template.mandatory` | Surfaces returned unroutable messages when returns are enabled. | Does not clear disk/memory alarms. |
| `publisher-confirm-type=correlated` | Tracks broker confirms by correlation. | Does not confirm business DB COMMIT. |
| `setUsePublisherConnection(true)` | Separates publish connection where supported. | Does not grant more broker RAM or disk. |

### 8.1 Which Timeout Matches Which Symptom?

| Timeout | Meaning | What it is NOT |
| --- | --- | --- |
| `channel.checkout-timeout` | Wait to borrow a channel under local cap. | Publisher confirm timeout. |
| `connection-timeout` | Wait to establish TCP connection. | Deadline when broker blocks a live connection. |
| `requested-heartbeat` | AMQP health/peer liveness check. | Business event processing timeout. |
| `RabbitTemplate.replyTimeout` | Wait for RPC reply in request–reply. | Timeout for ordinary `convertAndSend`. |
| `CorrelationData.getFuture().get(timeout)` | Wait for one publish confirm. | Proof the broker definitely never received the message. |
| DB/HTTP client timeout | Wait for downstream calls inside listener. | A way to increase channel or broker capacity. |

Bounded timeouts help detect stalls quickly, yet only **outbox/retry/idempotency** safely handles events needing replay when outcomes are uncertain.

## 9. Real-World Diagnostic Scenarios

### Case A — `AmqpTimeoutException` Yet Zero Broker Alarms

```text
App:
  many threads WAITING in CachingConnectionFactory.createChannel
  channel.checkout-timeout = 2s
Broker:
  state=running, alarms=none
  channels near local cap
```

**Hypothesis:** local cap filled by consumers/RPCs or raw channel leaks. Inspect `getCacheProperties()`, broker channel counts, thread dumps, concurrent request volume, and missing `close()` calls. No need to expand broker disk or reset watermarks.

### Case B — Executor Full Due to DB Pool Contention

```text
SMLC ThreadPoolTaskExecutor:
  poolSize=8 activeCount=8 queueSize=100

Thread dump:
  rabbit-worker-1 ... HikariPool.getConnection(...)
  rabbit-worker-2 ... HikariPool.getConnection(...)
  ...
Broker:
  alarms=none, messages_unacknowledged rising
```

**Hypothesis:** insufficient DB resources or overly long transactions. Raising listener concurrency from 8 to 64 will likely worsen contention. Optimize SQL, cap in-flight work, fix connection leaks, enforce timeouts, and rebalance pools.

### Case C — Publisher Blocked Due to Disk Alarm

```text
RabbitMQ:
  rabbitmq-diagnostics -q alarms -> disk alarm
  application.publisher: blocked
  application.consumer: blocking/running

Spring:
  ConnectionBlockedEvent
  Pending publisher confirms rising
  API threads waiting
```

**Hypothesis:** broker protecting disk. Throttle ingress, drain backlogs safely, expand storage/quotas, and keep publisher connections separate. After `ConnectionUnblockedEvent`, retry outbox items with stable event IDs instead of minting new IDs.

### Case D — Channel Churn Due to Topology Errors

```text
Broker:
  404 NOT_FOUND - no queue 'orders.work.q'
  PRECONDITION_FAILED - inequivalent arg 'x-dead-letter-exchange'

App:
  repeated channel close/open
```

**Hypothesis:** channels close due to declaration/permission mismatches, not channel exhaustion. Fix queue/exchange/binding/vhost definitions and deploy proper topology migrations.

## 10. Dashboards, Alerts, and SLIs

| Source | Signal | Why needed |
| --- | --- | --- |
| Broker | Connection state `running/blocked/blocking` | Confirms broker flow control. |
| Broker | Channel count/connection, channel churn | Spots leaks and limits. |
| Broker | Memory used, disk free, alarms/node | Identifies underlying resource pressure. |
| Broker | `messages_ready`, `messages_unacknowledged` | Distinguishes queue backlog from unacked in-flight work. |
| Broker | Publisher confirm latency, unconfirmed | Detects stalled publishing. |
| Spring | CCF cache stats/high water | Spots idle cache pressure and `localPort` correlation. |
| JVM | ThreadPool active/max, queue length, rejects | Proves executor saturation. |
| JVM | Thread dumps, CPU, GC pauses | Separates CPU-bound work from blocking waits. |
| Downstream | DB pool waiters, HTTP timeouts | Locates bottlenecks outside RabbitMQ. |
| Business | Events processed, oldest pending outbox, duplicates skipped | Verifies whether business delivery truly recovered. |

Emit metrics and logs with low-cardinality tags (service, vhost, listener, queue, error class). **Never put event IDs, user IDs, or full stack traces into Prometheus labels**; reserve per-event details for structured logs/traces.

**Alert examples:**

- P1 when broker resource alarms persist or publisher connections remain blocked, pushing oldest outbox age past SLO.
- P1 when the broker repeatedly closes connections for hitting negotiated `channel_max`, dropping publishers/consumers.
- P2 when executor `active=max` with rising task queue/rejections and climbing listener latency.
- P2 when channel counts/churn spike without rising business throughput.
- P3 when cache idle high-water approaches size without timeouts; triggers capacity review rather than paging immediately.

## 11. Safe Recovery Runbook

### Step 1 — Preserve State

1. Record incident timestamp, vhost, app connection name, broker node, and affected services.
2. Capture alarms, channels, connections, queue ready/unacked, and thread dumps before restarting.
3. Preserve event IDs with uncertain confirms, outbox records, and logs/correlation IDs.
4. Never call `purgeQueue`, delete DLQs, disable ACKs, or disable broker safety watermarks just to quiet graphs.

### Step 2 — Identify the Triggering Cause

```text
If broker alarms != none:
    Investigate memory/disk alarms and blocked publishers.
Else if channel checkout timeout / channel_max:
    Investigate CCF, channel leaks, RPC/consumer concurrency.
Else if executor full / tasks rejected:
    Investigate SMLC/DMLC dispatch, DB/HTTP/locks.
Else if all three look normal:
    Check network/DNS, TLS, permissions,
    missing queues, cancelled consumers, publish routing.
```

### Step 3 — Recover by Branch

**Channels:**

- Locate unclosed raw channels and fix `finally`/`close()`.
- Budget listeners + publisher/RPC leases within local caps and broker limits.
- Lower excessive concurrency; raise caps **only when broker headroom exists**.
- If changing channel caps requires recreating connections, roll out carefully knowing redeliveries will occur.
- Check whether channel churn continues due to `404`/`PRECONDITION_FAILED`.

**Executors:**

- Confirm which pool executes business code (SMLC vs DMLC).
- Read thread dumps to see whether threads wait on DB/HTTP/locks before merely adding threads.
- Cap in-flight tasks, add timeouts/circuit breakers, and tune prefetch.
- Preserve sufficient RabbitMQ client dispatch capacity so recovery and ACKs proceed.
- When adjusting concurrency, sum across all containers, replicas, and downstream resource budgets.

**Broker blocked:**

- Confirm memory/disk alarms across the cluster.
- Rate-limit producers or buffer in outboxes so consumers have room to drain backlog.
- Expand disk or trim backlogs per approved retention policies—never delete business data arbitrarily.
- Use a separate publisher connection when transactions permit.
- Once unblocked, retry outbox items with backoff/jitter and stable event IDs; monitor confirms/returns.

### Step 4 — Verify Recovery

The incident is closed only when:

- Broker alarms clear and publisher connections are unblocked.
- Channel counts stabilize, abnormal churn stops, and checkout latency stays low.
- Executor active/queue/rejection metrics return to baseline; consumer counts and ACK rates recover.
- Queue ready/unacked counts drop; DLQ/parking checked for missing or spiking items.
- Publisher confirms and mandatory returns operate cleanly and pending outbox shrinks.
- Idempotent consumers produce zero duplicate business effects across replays/redeliveries.
- Business SLIs recover—not merely exception logs going quiet.

## 12. Hands-On Labs with Test RabbitMQ

Run only on an **isolated** broker or Testcontainers—never trigger artificial alarms, fill disks, or halt publishers in production.

### Lab A — Channel Cache and Checkout Cap

1. Configure CCF with `channelCacheSize=2` and `channelCheckoutTimeout=0` in a test process.
2. Borrow three channels concurrently in a controlled test; observe the broker allows >2 open channels up to negotiated max.
3. Close the channels; observe the cache retains at most two idle channels.
4. Create a new factory/connection with `channelCheckoutTimeout=1_000ms`.
5. Hold two channels busy and try borrowing a third; observe the timeout.
6. Explain why this is a local cap rather than broker `channel_max`.

### Lab B — Channel Leaks and Churn

1. Write a test-only helper that intentionally omits `close()`, opening a channel per call.
2. Watch `rabbitmqctl list_connections name channels`.
3. Fix the helper with `finally`/close and rerun.
4. Compare open channel counts and channel create/close rates.
5. Declare a queue with mismatched arguments and distinguish `PRECONDITION_FAILED` from a leak.

### Lab C — SMLC Thread Starvation

1. Create an SMLC with `concurrentConsumers=4` and a `ThreadPoolTaskExecutor` of only 2 threads and queue capacity 0.
2. Send light load and observe consumer task rejections / consumer count.
3. Size the executor for concurrency, then simulate a 5-second HTTP wait downstream.
4. Measure `activeCount`, `messages_unacknowledged`, and thread dumps.
5. Lower blocking timeouts and tune concurrency; explain why scaling workers endlessly cannot heal downstream dependencies.

### Lab D — DMLC and RabbitMQ Client Dispatch

1. Configure DMLC with several consumers per queue and a listener simulating a blocking call.
2. Print thread names to confirm business callbacks run on RabbitMQ client dispatch threads.
3. Change only DMLC's `taskExecutor` and observe whether business listeners move threads.
4. Configure CCF's executor **before opening the connection** and rerun the workload.
5. Measure throughput, latency, client thread counts, and ACK/recovery behavior.

### Lab E — Blocked Publishers

1. In a RabbitMQ sandbox, use controlled memory/disk thresholds (**never fill the host disk**) to trigger a brief alarm.
2. Enable logging for `ConnectionBlockedEvent`, `ConnectionUnblockedEvent`, and correlated confirms.
3. Publish test events and run `rabbitmq-diagnostics -q alarms`.
4. Observe blocked state, pending confirms, and API latencies.
5. Drain test backlog or safely restore capacity so the alarm clears.
6. Verify the unblocked event, outbox retry with the same event ID, and consumer idempotency.
7. Compare a shared connection against a separate publisher connection.

### Lab F — Confirm Timeouts and Duplicates

1. Enable publisher confirms and mandatory returns.
2. Simulate a lost confirm after the broker may already have accepted the publish via a network fault / test seam.
3. Record uncertain state in an outbox and retry with the **exact same event ID**.
4. Use a DB unique constraint to verify business side effects apply only once.
5. Distinguish returned unroutable messages from publisher NACKs and timeouts.

## 13. Mistakes to Avoid

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Assuming default `channelCacheSize` is a hard channel cap. | Wrong tuning; confusion why open channels exceed cache size. | Check `channelCheckoutTimeout`. |
| Raising broker `channel_max` on `404 NOT_FOUND`. | Ignores broken topology while increasing churn. | Read root exceptions; fix queues/exchanges/vhosts. |
| Failing to close raw channels. | Channel leaks hit caps/limits. | Close channels in `finally`. |
| Using pooled channel factories for long-lived consumers. | Pool drains permanently. | Use CCF for listeners. |
| Raising SMLC concurrency with a tiny executor. | Consumer tasks starve or get rejected. | Size executor for total consumer tasks. |
| Raising DMLC `taskExecutor` to add handler threads. | Tunes the wrong layer. | Inspect Rabbit client dispatch executor. |
| Sharing one tiny pool for client callbacks and blocking jobs. | ACK and recovery starvation. | Isolate/protect dispatch capacity. |
| Adding workers when DB pool is already exhausted. | More threads stall on DB, worsening timeouts. | Optimize downstream and add backpressure. |
| Treating `blocked` as broker crash / TCP close. | Restarts never clear resource alarms. | Check alarms and connection states. |
| Disabling memory/disk watermarks to keep publishing. | Risks full disks or OOM crashes. | Throttle ingress / expand capacity. |
| Sharing one connection for consumers that publish before ACK. | Deadlock risk when broker blocks publishers. | Separate publisher connection where transactions allow. |
| Assuming confirm timeout means broker never received it. | Retrying with a new event ID creates duplicates. | Stable event ID + outbox + consumer idempotency. |
| Purging queues to clear backlogs fast. | Destroys unprocessed business data. | Throttle ingress and drain per runbook. |
| Restarting before collecting evidence. | Destroys root-cause evidence and triggers redeliveries. | Capture logs, metrics, and thread dumps first. |

## 14. On-Call Checklist

1. [ ] Record incident timestamp, vhost, app connection name, and broker node.
2. [ ] Run `rabbitmq-diagnostics -q alarms`, `list_connections`, and `list_channels`.
3. [ ] Check CCF cache stats, checkout timeout, and broker negotiated `channel_max`.
4. [ ] Capture thread dumps and classify SMLC/DMLC/client dispatch threads.
5. [ ] Inspect executor active/queue/rejections and DB pool/HTTP timeouts.
6. [ ] Verify connection states (`blocked`/`blocking`) and memory/disk watermarks.
7. [ ] Check whether producer and consumer share one TCP connection or use separate ones.
8. [ ] Check publisher confirms/returns, pending outbox, and uncertain event IDs.
9. [ ] Never purge or disable broker alarms without verifying data safety.
10. [ ] Recover with rate limits/backoff and confirm idempotent redelivery handling.
11. [ ] Monitor queue ready/unacked, business throughput, and DLQs post-recovery.
12. [ ] Update postmortem, tune alerts, and rehearse the failure mode.

## 15. Core Takeaways

- **Channel exhaustion:** separate **CCF checkout cap** from **RabbitMQ negotiated `channel_max`**; `channelCacheSize` defaults to idle cache size, not total cap.
- **Executor starvation:** SMLC business listeners run on the container `taskExecutor`; DMLC runs on RabbitMQ Java Client dispatch threads. Scale the pool **at the right layer**.
- **Broker-blocked publishers:** memory/disk alarms keep TCP connections open while pausing publishes and emitting `connection.blocked/unblocked`; alarms can span the entire cluster.
- **Deadlock risk:** consumers that publish on the same blocked connection before ACKing cannot drain pressure; separate publisher connections when appropriate.
- **Publish timeout does not prove message loss.** Rely on publisher confirms/returns, stable event IDs, transactional outboxes, and idempotent consumers.
- **Diagnose from multi-layer evidence:** broker alarms + open channels + executor thread dumps + downstream health + business SLIs, never blindly raising limits.

## References

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): CCF channel cache, checkout timeout, runtime stats, blocked events, and publisher connections.
- [Spring AMQP 3.2 — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/3.2/amqp/connections.html): corresponding 3.2 behavior.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): SMLC, DMLC, and client dispatch executors.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): listener processing models and concurrency.
- [Spring AMQP — RabbitTemplate API](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/core/RabbitTemplate.html): `setUsePublisherConnection`.
- [Spring AMQP — CachingConnectionFactory API](https://docs.spring.io/spring-amqp/docs/3.2.5/api/org/springframework/amqp/rabbit/connection/CachingConnectionFactory.html): `setChannelCacheSize`, `setChannelCheckoutTimeout`, and `getCacheProperties`.
- [Spring Boot 3.5 — Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html): `spring.rabbitmq.*` configuration.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel max, per-node limits, churn, and diagnostic commands.
- [RabbitMQ — Blocked Connection Notifications](https://www.rabbitmq.com/docs/connection-blocked): `connection.blocked` and `connection.unblocked`.
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms): memory/disk watermarks, blocking states, and cluster-wide alarms.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): `rabbitmq-diagnostics alarms` and health checks.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `list_connections`, `list_channels`, and `list_queues`.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): consumer ACK, publisher confirm, redelivery, and uncertain states.
