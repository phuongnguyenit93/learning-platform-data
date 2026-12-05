# Monitoring Connections, Channels, Consumers, and Executor Utilization

A **Spring AMQP** application may still return HTTP 200 and show its RabbitMQ connection as `open`, while queue `orders.jobs` swells from 100 to 100.000 messages with zero orders completing. The cause might be **zero remaining consumers**, consumers still connected yet stuck on the database, **channels** churning from bad ACKs, or the thread pool backing the listener running out of capacity.

To diagnose this, checking `messages_ready` or a `"Connected to RabbitMQ"` log is not enough. You must connect signals from the **RabbitMQ broker**, the **application connection/channel cache**, the **listener container**, the **executor**, and **business outcomes**. This lesson belongs to the **Observability** chapter of the **SPRING_AMQP** module, tying together `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, consumer ACKs, retries, and dead-lettering to build an asynchronous system whose behavior can be explained during incidents.

After this lesson, you will be able to:

- Distinguish connections, channels, consumer subscriptions, listener threads, and business tasks, and understand why their counts differ.
- Track connection/channel open and close rates, channel errors, publisher confirms, and unacked deliveries.
- Observe active consumer counts, lifecycle events, listener latency, retries/redeliveries, and queue state.
- Measure `ThreadPoolTaskExecutor`: active threads, pool size, queue depth, completed tasks, and rejected tasks.
- Distinguish threading in `SimpleMessageListenerContainer` (SMLC) vs. `DirectMessageListenerContainer` (DMLC).
- Build dashboards, alert thresholds, and investigation workflows that find **root causes**, not just rising gauges.

## 1. Map of Layers to Observe

```mermaid
flowchart LR
    P["Order API<br/>RabbitTemplate"] -->|"AMQP connection + channel"| X["RabbitMQ exchange"]
    X -->|"binding"| Q["orders.jobs<br/>ready / unacked"]
    Q -->|"delivery"| C["Consumer subscription<br/>consumerTag"]
    C --> L["Spring listener container<br/>@RabbitListener"]
    L -->|"TaskExecutor / thread"| H["Business processing<br/>DB / API"]
    H -->|"commit then ack"| Q
    B["Broker metrics<br/>Prometheus"] -.-> X
    B -.-> Q
    A["Actuator / Micrometer<br/>application metrics"] -.-> P
    A -.-> L
    A -.-> H
```

Terms that sound similar can refer to completely different resources:

| Entity | What is it? | Typically measured | Do not infer |
| --- | --- | --- | --- |
| **Connection** | An AMQP/TCP connection between client and broker | Count, open/close, reconnects, blocked state, traffic | An open connection **does not prove** a queue has consumers |
| **Channel** | Logical AMQP 0-9-1 channel multiplexed on a connection | Open/close, channel churn, cache, unconfirmed publishes, unacked deliveries | One channel is not one message or one thread |
| **Consumer** | A `basic.consume` subscription on a queue | Consumer count, consumer tag, prefetch, cancels/restarts | Registered consumer **does not prove** handlers are fast |
| **Listener container** | Spring component managing consumers, recovery, and dispatching deliveries | Running state, concurrency, success/failure, lifecycle | One container can manage **multiple consumers** |
| **Executor** | Thread source running listeners or management tasks, depending on container type | Active, queued, pool size, rejections, wait time | DMLC's executor does not necessarily invoke business listeners |
| **Business operation** | DB transaction or business side effect | Success, latency, duplicates, retries, SLA | A successful `basicAck` does not prove business rules ran right |

**Keep observation units stable:** `service`, `environment`, `vhost`, `queue`, `listenerId`, `executorName`, and `instance` are useful labels when bounded. `messageId`, `correlationId`, `deliveryTag`, changing consumer tags, and payload values belong in **controlled logs/traces**, not as metric labels where they cause **high cardinality**.

## 2. Reading Dashboards Along the Cause-and-Effect Chain

Suppose producers publish 200 events/second and consumers finish only 120 events/second. Over time, queue backlog grows. Yet low consumer throughput has several distinct causes:

```text
Publish rate > successful processing rate
               |
               v
        messages_ready rises
               |
      +--------+---------+
      |                  |
  consumers = 0      consumers > 0
      |                  |
 Lost subscription      +---- messages_unacked high?
 / missing queue        |              |
 / auth error          Yes             No
                        |              |
                Slow handler /      Credit, permissions,
                DB lock, retry,     dispatch, executor,
                missing ACK         routing/ingress
```

This flowchart is only an **initial triage branch**. Low `messages_unacknowledged` might happen because consumers ack prematurely and fail asynchronously afterward, or because producers are not actually routing into the queue. Accurate diagnosis requires adding **publish, deliver, ack, and redelivery rates alongside executor and transaction health**.

### 2.1. Minimal Signal Set

| Signal | Where to read | Meaning |
| --- | --- | --- |
| Open connections/channels | RabbitMQ Management/Prometheus | How many connections and logical channels exist on the broker |
| Connections/channels opened/closed | Application events/logs, broker metrics | High churn signals lifecycle bugs, timeouts, or channel exceptions |
| Consumers per **specific queue** | Broker Management/Prometheus | Confirms real subscriptions on the expected queue |
| `messages_ready` | Broker per-queue | Messages waiting to be delivered |
| `messages_unacknowledged` | Broker per-queue | Deliveries awaiting consumer ack/nack |
| Delivery/ack/redelivery rates | Broker per-queue | How fast consumers receive and settle work; whether repeats occur |
| Listener latency and outcomes | Spring Micrometer/Observation | Handler duration and exceptions inside listeners |
| Executor active/pool/queued/rejected | Spring Boot Actuator/Micrometer or custom binder | Whether threads are busy/starved, tasks queued, or tasks rejected |
| DB latency, timeouts, connection pool | Driver/DB/Micrometer | Separates executor exhaustion caused by slow external resources |
| Age of unfinished work | Outbox/inbox and business DB | How long users are waiting; whether SLAs are breached |

**Never equate ACK counts with successful business transactions.** With manual acks, a message can be acked despite buggy handler logic; with redeliveries, one transaction can be retried multiple times. Measure **business success**, **business duplicates blocked**, and **business failures** separately.

## 3. Broker Metrics: RabbitMQ Management and Prometheus

The RabbitMQ Management plugin offers a UI and HTTP API to inspect connections, channels, consumers, queue depth, and routing. For long-term retention, alerting, and Grafana dashboards, RabbitMQ recommends the **`rabbitmq_prometheus`** plugin.

Example in an **environment with admin privileges**:

```bash
# Enable Prometheus exporter on RabbitMQ if not already enabled by the platform.
rabbitmq-plugins enable rabbitmq_prometheus

# By default the exporter typically serves on TCP 15692;
# the metrics endpoint may differ depending on infrastructure configuration.
curl -fsS http://localhost:15692/metrics
```

**Security:** never expose metrics endpoints or the Management API to the public Internet. Restrict network access, enable auth/TLS or a reverse proxy per platform standards; the exporter exposes detailed infrastructure topology.

### 3.1. Aggregated, Per-Object, and Detailed Metrics

| Endpoint | Characteristics | When to use |
| --- | --- | --- |
| `/metrics` | Default **aggregated** stats, smaller payload | Overall cluster/node health monitoring |
| `/metrics/per-object` | Per connection/queue/channel metrics depending on family | Detailed debugging in small environments or when essential; high cost/cardinality |
| `/metrics/detailed?family=...` | Fetches only **requested metric families** | Monitoring specific queues/consumers without pulling all per-object metrics |
| Management UI/API | Live inspection of individual connections, consumer tags, channels, queues, topology | Point-in-time incident investigation; not a long-term time-series store |

Examples fetching specific metric families:

```text
GET http://rabbitmq-host:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count
GET http://rabbitmq-host:15692/metrics/detailed?family=queue_delivery_metrics
GET http://rabbitmq-host:15692/metrics/detailed?family=connection_metrics&family=channel_metrics
```

`connection_metrics` and `channel_metrics` can be **very expensive** on brokers with many connections/channels. Never scrape full detail every few seconds on every node just to plot a single aggregate number. Select only needed families, set sensible scrape intervals, use shorter retention for detailed metrics, and bound cardinality.

### 3.2. Real Metric Names on the Detailed Endpoint

| Metric (RabbitMQ Prometheus detailed) | Interpretation |
| --- | --- |
| `rabbitmq_detailed_queue_messages_ready` | Messages waiting to be delivered on the queue |
| `rabbitmq_detailed_queue_messages_unacked` | Messages delivered but not yet acked |
| `rabbitmq_detailed_queue_messages` | Total ready + unacked |
| `rabbitmq_detailed_queue_consumers` | Consumers registered on the queue |
| `rabbitmq_detailed_queue_messages_delivered_ack_total` | Deliveries using manual acknowledgement mode |
| `rabbitmq_detailed_queue_messages_acked_total` | Total acknowledged messages |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Total redeliveries |
| `rabbitmq_detailed_connection_channels` | Channels on a connection |
| `rabbitmq_detailed_channel_messages_unacked` | Unacked deliveries on a channel |
| `rabbitmq_detailed_channel_messages_unconfirmed` | Publishes awaiting publisher confirm on a channel |
| `rabbitmq_detailed_channel_consumers` | Consumers on a channel |

Metrics in this table **exist only when scraping the matching family**; not all appear on `/metrics` by default. Some per-object metrics carry `vhost`, `queue`, `node`, or dynamic ID labels depending on exporter/version. When writing PromQL, inspect real output and avoid summing the same queue across multiple nodes without checking metric semantics.

### 3.3. Illustrative PromQL Queries

These examples assume Prometheus scrapes `/metrics/detailed` with the appropriate families and `queue`/`vhost` labels:

```promql
# Queue has undelivered backlog (in messages).
rabbitmq_detailed_queue_messages_ready{
  vhost="orders-prod", queue="orders.jobs"
}

# Consumers on a queue dropped to 0.
rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="orders.jobs"
} == 0

# 5-minute redelivery rate (events/second).
rate(rabbitmq_detailed_queue_messages_redelivered_total{
  vhost="orders-prod", queue="orders.jobs"
}[5m])
```

**PromQL alerts must also handle "disappearing metrics".** If a queue is deleted, its per-queue metric may **cease to exist** instead of reporting 0. A rule checking only `== 0` can miss a deleted-queue outage; combine `absent()`, exporter health, and topology governance.

## 4. Connections: Tracking Counts, Lifecycle, and Blocked State

An AMQP 0-9-1 connection is long-lived; Spring's `CachingConnectionFactory` normally reuses connections and channels. Broker and app should observe:

- **Open connections per service/instance/vhost.** A service with separate publisher/consumer or multiple connection factories can legitimately open multiple connections; do not assume one connection is standard for every app.
- **Connection churn:** frequent opens/closes outside deployments warrant investigation—causes include network drops, heartbeats, expired TLS credentials, auth/permissions, or code recreating factories repeatedly.
- **Blocked/unblocked state:** when the broker blocks publishers due to memory/disk alarms, producers hit latency/timeouts; clients should track blocked events and confirm wait durations.
- **Client-provided connection name:** structured names like `service/env/instance` let you match broker connections directly to Spring logs and deployments.
- **Publisher confirm timeouts:** not always caused by an unreachable broker; disk pressure, flow control, or post-publish network errors can also trigger them.

**Connection count ≥ 1 does not mean healthy.** The connection may be open while consumers were canceled, the queue disappeared, or handlers are deadlocked. Conversely, rising connections during a rolling deploy can be normal while old and new instances overlap.

### 4.1. Observing Connection Events in Spring

`CachingConnectionFactory` lets you register a `ConnectionListener` for connection lifecycle events. Count events by **outcome type**, source service/instance, and timestamp, avoiding logging usernames, passwords, or full URIs containing credentials.

Simple connection-naming configuration:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConnectionMonitoringConfig {

    // Illustrative for an app EXPLICITLY creating a connection factory;
    // if Boot already auto-configures a factory, do not declare a duplicate bean.
    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("localhost");
        factory.setConnectionNameStrategy(cf -> "orders-worker/dev");
        return factory;
    }
}
```

**Local example only:** in production Spring Boot apps, keep the auto-configured factory and attach a `ConnectionNameStrategy` via proper customizers/properties rather than building a `localhost` factory that bypasses deployment TLS/secrets/vhost. Never put ephemeral instance UUIDs into metric labels via connection names if cardinality must stay low.

### 4.2. Checking via RabbitMQ CLI

```bash
# Run by an operator with privileges in the target RabbitMQ environment.
rabbitmqctl list_connections name user vhost state channels
rabbitmqctl list_channels connection number consumer_count messages_unacknowledged
```

CLI field names can vary across broker versions; if a command rejects a field, check `rabbitmqctl help list_connections` or `list_channels`. Never diagnose an app solely from connection counts: compare over time and across deployments.

## 5. Channels: Caching, Churn, and Resource Limits

RabbitMQ multiplexes multiple **AMQP channels** over one connection. `RabbitTemplate` borrows channels to publish; listeners hold channels for deliveries and acknowledgements. Channels should not be created and closed at high frequency unnecessarily.

### 5.1. `channelCacheSize` Is Not a Total Channel Cap by Default

In standard `CachingConnectionFactory.CacheMode.CHANNEL`:

- `channelCacheSize` sets the **number of idle channels kept in cache**, not the maximum concurrent channels allowed.
- When demand exceeds the cache, Spring opens additional channels; channels returned when the cache is full are physically closed.
- When `channelCheckoutTimeout` is **greater than 0**, Spring enforces a **channel limit**: `channelCacheSize` becomes the max concurrent channels per connection and callers wait to borrow one, throwing a timeout exception if the deadline expires.
- Separate caches exist for transactional and non-transactional channels; never assume broker channel count equals a single "idle" gauge.

Illustrative example:

```text
channelCacheSize = 25
channelCheckoutTimeout = 0
Peak 80 concurrent publish operations
  -> may create >25 channels on one connection
  -> on return, only some remain idle; others are closed.

channelCacheSize = 25
channelCheckoutTimeout = 1000 ms
  -> borrow demand exceeding the limit may WAIT
  -> after 1 second may throw AmqpTimeoutException.
```

**Do not raise `channelCacheSize` just because `messages_unacked` is high.** Those are unrelated resources: unacked deliveries indicate slow listener processing, and enlarging the publisher cache will not unstick a blocked DB transaction.

### 5.2. Reading Cache Properties Inside the Application

`CachingConnectionFactory.getCacheProperties()` returns diagnostic `Properties`:

```java
import java.util.Properties;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.stereotype.Component;

@Component
public class RabbitChannelCacheInspector {
    private final CachingConnectionFactory connectionFactory;

    public RabbitChannelCacheInspector(
            CachingConnectionFactory connectionFactory) {
        this.connectionFactory = connectionFactory;
    }

    public String snapshot() {
        Properties p = connectionFactory.getCacheProperties();
        return "mode=" + p.getProperty("cacheMode")
             + ", cacheSize=" + p.getProperty("channelCacheSize")
             + ", idleNonTx=" + p.getProperty("idleChannelsNotTx")
             + ", idleTx=" + p.getProperty("idleChannelsTx")
             + ", idleNonTxHighWater="
             + p.getProperty("idleChannelsNotTxHighWater");
    }
}
```

This is a **diagnostic helper snippet**, not an out-of-the-box metrics endpoint. Exact property keys and high-water marks depend on `CacheMode` and version. `idleChannelsNotTxHighWater` tracks the peak **idle cached channels**, **not peak total channels created/in-use**. Analyzing churn requires combining broker channel opened/closed rates with client error events.

Never export dynamic `connectionName` or `localPort` as scrape labels if their values grow unbounded. They help **correlate a specific connection in investigative logs**, not general time series.

### 5.3. Diagnosing Repeatedly Closed Channels

| Symptom | Possibility | What to check |
| --- | --- | --- |
| `PRECONDITION_FAILED - unknown delivery tag` | Ack on wrong channel, duplicate ack, or wrong `multiple=true` scope | Stack trace, channel identity, and ack path |
| `NOT_FOUND` on consume/declare | Queue/exchange missing | Topology, vhost, owner, and listener recovery |
| `ACCESS_REFUSED` | Missing declare/read/write permissions | ACLs `configure/write/read` |
| Channel count climbing steadily | Channel lifecycle leak or rising concurrency | Distinguish in-use vs. cached; check consumer/publisher counts |
| High channel churn with low steady count | Cache too small for bursts, constant open/close | Compare `channelCacheSize` against workload and latency |
| `AmqpTimeoutException` borrowing channel | Checkout cap hit or stalled broker/network | `channelCheckoutTimeout`, concurrent channels, publisher concurrency |

**A channel error can leave the underlying connection alive.** Thus a "RabbitMQ connected" health check can miss channels closing repeatedly due to invalid AMQP operations.

## 6. Consumers: Counting Subscriptions, Lifecycle, and Progress

Consumer count on a queue reports **how many subscriptions are registered**, not how many messages/second are committing. A listener with fixed concurrency 4 creates four consumers on the queue; scaling to 3 pods multiplies total consumers across instances.

**Do not hardcode an expected consumer count without accounting for replication/deployments.** During rolling deployments, counts temporarily rise; with Single Active Consumer, multiple consumers register while only one **active** consumer receives deliveries per broker rules.

### 6.1. Monitoring Spring Listener Events

Spring AMQP publishes key lifecycle events:

| Event | What it lets you observe | Limitation |
| --- | --- | --- |
| `ConsumeOkEvent` | Broker accepted subscription, with queue and consumer tag | Does not prove listener has processed any messages |
| `ListenerContainerConsumerFailedEvent` | Consumer failure, `reason`, `fatal`, `Throwable` | One broker outage can emit events across many consumers |
| `MissingQueueEvent` | Target queue is missing | Does not tell whether messages were recovered |
| `AsyncConsumerRestartedEvent` | SMLC restarted a consumer after error | Does not prove business processing resumed cleanly |
| `ListenerContainerIdleEvent` | Listener received no deliveries during an interval | Idle is normal when the queue is empty |

Example counting failures and logging stable identifiers:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.listener.ConsumeOkEvent;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.amqp.rabbit.listener.MissingQueueEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class RabbitConsumerLifecycleMetrics {
    private static final Logger log =
            LoggerFactory.getLogger(RabbitConsumerLifecycleMetrics.class);
    private final Counter failed;
    private final Counter missingQueue;

    public RabbitConsumerLifecycleMetrics(MeterRegistry registry) {
        this.failed = Counter.builder("app.rabbit.consumer.failures")
                .description("Listener consumer failure events")
                .register(registry);
        this.missingQueue = Counter.builder("app.rabbit.consumer.missing_queue")
                .description("Missing queue events")
                .register(registry);
    }

    @EventListener
    public void failed(ListenerContainerConsumerFailedEvent event) {
        failed.increment();
        log.warn("Rabbit consumer failed fatal={} reason={}",
                event.isFatal(), event.getReason());
    }

    @EventListener
    public void missing(MissingQueueEvent event) {
        missingQueue.increment();
        log.error("RabbitMQ queue missing: {}", event.getQueue());
    }

    @EventListener
    public void subscribed(ConsumeOkEvent event) {
        log.info("RabbitMQ subscription ok queue={} tag={}",
                event.getQueue(), event.getConsumerTag());
    }
}
```

The `app.rabbit.consumer.*` counters are **custom metrics**, not emitted automatically by RabbitMQ. Notice this example intentionally omits consumer tags and verbatim `reason` strings from metric labels because those change constantly; logs retain full investigative context instead.

With multiple listeners, you can add a static `listenerId`/`service` tag when registering meters, avoiding new series per message or exception string. To observe **current state** (whether consumers are still registered), check broker metrics or container snapshots; **an event counter is not a current-state gauge**.

### 6.2. Consumers Running Yet Business Progress Stalls

When `consumers > 0`, analyze:

- `messages_ready` rising with `messages_unacked` near **prefetch × consumers**: consumers pulled messages but are slow/hung or failing to ACK.
- `messages_unacked` low with `messages_ready` high: consumers may not be receiving evenly, prefetch is tiny, executor is thread-starved, flow control is active, or dispatch is failing.
- `redelivery rate` climbing alongside listener errors: suspect poison messages, DB failures, continuous nack-requeue, or consumer restarts.
- `ack rate` high yet **business success** low: check premature ACKs before commit, swallowed exceptions, transaction rollbacks, or dedup branches.
- `consumers = 0`: check queue existence, auth errors, `missingQueuesFatal`, stopped listeners, lost connections, or deployments missing listener beans.

In `AcknowledgeMode.MANUAL`, **forgetting to ack/nack** leaves deliveries unacked. If a handler catches/swallows exceptions improperly, the broker never gets final status. Log event IDs, handler outcomes, and acknowledgement actions.

## 7. Executors: SMLC and DMLC Use **Different** Execution Paths

This is a classic dashboard pitfall.

| Container type | Which thread invokes `@RabbitListener`? | What container `taskExecutor` does | What else to measure |
| --- | --- | --- | --- |
| **SMLC** (`SimpleMessageListenerContainer`) | **Thread from `TaskExecutor`** configured on the container | Runs consumer/listener tasks | Pool active, queued, rejections, listener latency |
| **DMLC** (`DirectMessageListenerContainer`) | **Callback thread of the RabbitMQ Java client** | Mainly **consumer monitoring** work, not business listener calls | RabbitMQ client dispatch executor/threads, consumer status, broker metrics |

In SMLC, setting `concurrentConsumers=8` on an executor with only **4 runnable threads** prevents some consumer tasks from starting or running as expected. In DMLC, enlarging the container's `taskExecutor` **does not increase business-message processing threads** because listeners execute on a different thread pool.

Spring AMQP defaults SMLC to `SimpleAsyncTaskExecutor` if none is configured. That is **not a bounded `ThreadPoolTaskExecutor` with easily observed core/max, queue depth, and rejected counts**. When explicit executor control and metrics are needed, define a dedicated `ThreadPoolTaskExecutor` bean and monitor it with Spring Boot Actuator/Micrometer.

### 7.1. Configuring SMLC with a Dedicated Executor

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ObservedRabbitConsumerConfig {

    @Bean("rabbitListenerExecutor")
    ThreadPoolTaskExecutor rabbitListenerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("rabbit-orders-");
        return executor;
    }

    @Bean("observedRabbitFactory")
    SimpleRabbitListenerContainerFactory observedRabbitFactory(
            ConnectionFactory connectionFactory,
            ThreadPoolTaskExecutor rabbitListenerExecutor) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setTaskExecutor(rabbitListenerExecutor);
        factory.setConcurrentConsumers(4);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

Spring note: if multiple `ThreadPoolTaskExecutor` beans exist, inject with `@Qualifier("rabbitListenerExecutor")` to avoid ambiguity. This example assumes the intended executor bean is wired and the container runs on Spring Boot/AMQP with Micrometer Observation support.

**Reading the configuration:**

- `concurrentConsumers=4`: SMLC starts with four consumers and can scale up to `maxConcurrentConsumers=8` when container scaling triggers are met.
- `prefetchCount=20`: each consumer can hold multiple unacked deliveries; it is **not** concurrent processing thread count.
- Core 8, max 16, queue 100 are lab values and **do not mean 16 consumers always require 16 threads**. With up to 8 consumers, this pool has spare capacity for the example; size from real workloads.
- `setObservationEnabled(true)` enables Spring Observation for listeners instead of relying solely on legacy timers.

**`ThreadPoolExecutor` trap:** when core threads are busy and the queue is not full yet, new tasks are **queued** before scaling toward `maxPoolSize`. Hence `maxPoolSize=16` does not mean the pool immediately grows to 16 threads once core=8 is full. For long-lived consumer tasks, tasks sitting in the executor queue can trick you into thinking concurrency scaled up when the executor never actually granted threads.

### 7.2. Attaching a Listener and Distinguishing Latency

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObservedOrderListener {
    private final OrderHandler handler;

    public ObservedOrderListener(OrderHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(id = "orders-jobs-listener",
                    queues = "orders.jobs",
                    containerFactory = "observedRabbitFactory")
    public void onOrder(String payload) {
        // OrderHandler is an application-implemented service;
        // transaction + idempotency, errors propagated clearly.
        handler.process(payload);
    }
}
```

This example uses **AUTO acknowledgement** so the container ACKs once the handler completes normally; errors follow the container's error handler policy. `OrderHandler` needs application implementation for transactions and retry/DLQ rules. Where strict per-delivery control is required, choose MANUAL ack and call `basicAck`/`basicNack` on the right channel strictly after commit.

**Listener latency** measures handler execution (plus some adapter overhead), **not end-to-end latency from producer publish**. To measure end-to-end, store a safe event-creation timestamp in the payload/header and measure at business commit; watch for clock skew and never confuse broker queue wait with Java processing time.

## 8. Using Spring Boot Actuator and Micrometer

An application with `spring-boot-starter-actuator` and `micrometer-registry-prometheus` exports metrics via `/actuator/prometheus` once the **endpoint is exposed**.

Maven dependencies example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

For current Spring Boot releases:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,metrics,prometheus"
  metrics:
    tags:
      application: "orders-worker"
      environment: "staging"
```

**Expose metrics endpoints only on administrative networks**; protect them with TLS/auth/RBAC/network policies per infrastructure standards. Adding dependencies without exposing `prometheus` does not make the HTTP endpoint reachable.

### 8.1. Two Listener Measurement Modes

| Measurement mode | When used | Typical metric |
| --- | --- | --- |
| **Legacy Micrometer Timer** | Micrometer registry present, observation disabled | `spring.rabbitmq.listener` with tags `listenerId`, `queue`, `result`, `exception` (version-dependent) |
| **Micrometer Observation** | `observationEnabled` set on factory/template | `spring.rabbit.listener` and `spring.rabbit.listener.active` per conventions, trace-capable |

When `observationEnabled` is on, Spring AMQP **does not keep emitting the legacy timer simultaneously**, since Observation owns measurement. Do not build dashboards dependent on `spring.rabbitmq.listener` and then turn on Observation without updating queries.

**Batch listener caveat:** Spring AMQP does not create standard observations for batch listener containers because trace attribution is ambiguous. If consumer batching is enabled, verify actual exported metrics and add custom business metrics where needed.

### 8.2. Executor Metrics

Spring Boot Actuator automatically instruments `ThreadPoolTaskExecutor`/`ThreadPoolTaskScheduler` beans when the underlying executor is available. Meters appear under **`executor.*`**, tagged with the bean name:

| Logical meter | Meaning |
| --- | --- |
| `executor.active` | Threads currently executing tasks |
| `executor.pool.size` | Current threads in the pool |
| `executor.pool.core` / `executor.pool.max` | Core/max bounds of the pool |
| `executor.queued` | Tasks waiting in the executor queue |
| `executor.queue.remaining` | Remaining queue capacity when bounded |
| `executor.completed` | Total completed tasks |

Exported Prometheus names may be **normalized** (dots to underscores, type suffixes), and exact meter lists depend on Spring Boot/Micrometer versions. Verify at `/actuator/metrics` before writing queries; if no default `rejected` metric exists, add a **custom counter** in a `RejectedExecutionHandler` or where `TaskRejectedException` is caught instead of assuming it always exists.

**`executor.queued=0` does not mean the executor is idle.** An 8/8 pool running eight long-lived consumer tasks can have an empty queue yet **zero free threads** for anything else. Read `active/pool` together with queue depth, listener concurrency, and task wait times.

### 8.3. Traces and Correlation IDs

With Spring AMQP 3.x+, Micrometer Observation integrates tracing for `RabbitTemplate` and listeners. Keep business identifiers (`eventId`, `orderId`) in logs/traces under data governance rules; never push payloads or PII into metric tags.

Publisher confirms tell you the broker accepted a publish, and consumer ACKs tell you the broker received delivery confirmation. A trace with publish/consume spans **is not enough to prove a business transaction committed**, so pair it with `DB_COMMITTED`/`BUSINESS_COMPLETED` log markers or business database checks.

## 9. Sizing Executor Metrics to Actual Load

Suppose you have 4 consumers, a listener pool with 8 core threads, and a queue of 100 tasks:

| Observation | Likely valid interpretation | Check next |
| --- | --- | --- |
| `active=4`, `pool=8`, `queued=0`, CPU normal | Four long-lived consumer tasks running with headroom | Compare broker consumer count; backlog and handler latency |
| `active=8`, `pool=8`, `queued=100` | Saturation / insufficient worker threads, or shared executor contended | Which tasks are running? Why is queue growing? Blocking I/O? |
| `active=8`, `pool=8`, `queued=0` | Pool full with no queued backlog yet | Thread dump, producer throughput, consumer latency |
| `pool` jumping, rejections rising | Load or pool/queue sizing mismatched | Backpressure, handler optimization, concurrency caps |
| Thread pool idle while `messages_unacked` very high | Listener may run on a **different executor**, or handlers wait on external I/O | Check SMLC/DMLC, Rabbit client threads, DB pool |
| Pool has only 2 threads, 8 consumers configured | Not enough threads to run 8 SMLC consumers | Grow executor appropriately or lower concurrency |

Some listener work may be handed off to `@Async` or another executor. Then `rabbitListenerExecutor` metrics **do not reflect** the whole workload. If a listener returns before async side effects finish while the container ACKs immediately, tasks can be lost when async jobs fail. Design async acknowledgements or transaction/outbox patterns deliberately before tuning thread pools.

### 9.1. Distinguishing Executor Starvation from Database Bottlenecks

```mermaid
flowchart TD
    A["Queue backlog rising"] --> B{"Consumers still online?"}
    B -->|"No"| C["Check listener startup,<br/>auth, missing queue"]
    B -->|"Yes"| D{"Unacked near prefetch × consumers?"}
    D -->|"Yes"| E{"Listener / DB latency high?"}
    E -->|"Yes"| F["DB locks, API timeouts,<br/>thread dump, GC, retries"]
    E -->|"No"| G["Ack mode, channel errors,<br/>unsettled deliveries"]
    D -->|"No"| H["Executor active/queued,<br/>routing, dispatch, flow control"]
    H --> I["Verify SMLC vs DMLC"]
```

If growing the pool does not increase throughput and the DB connection pool is already maxed out, you may simply shift contention from the executor to the database. When optimizing, measure **throughput, p95/p99 latency, error/retry rates, and resource utilization** before and after on identical workloads.

## 10. Alert Thresholds: Prioritize Business Outcomes

A good dashboard does more than draw clean lines—it catches when a service stops finishing work within SLA.

| Condition | Suggested alert | Avoiding false positives |
| --- | --- | --- |
| Critical queue has no consumers | `consumers == 0` or missing queue metric over a sustained window | Temporary/unowned queues or approved migrations |
| Sustained backlog growth | `messages_ready` climbing across windows and publish rate > ack/business throughput | Short bursts, scheduled batch jobs |
| Prolonged high `unacked` | Unacked near credit/prefetch for a sustained duration | Workloads intentionally running long tasks or large prefetch |
| Executor at saturation | Active near max **and** queued rising/rejections appearing | Long-lived consumer tasks naturally keeping active high |
| Connection/channel churn | Unusual opens/closes outside rollouts | Planned rolling deploys, autoscale, or broker failovers |
| Consumer failures/restarts | `ListenerContainerConsumerFailedEvent` rising alongside redeliveries | Intentional restarts |
| Rising DLQ/retries | Reject/requeue rate and DLQ depth climbing | Incident drills or approved replay campaigns |
| Business SLA breach | Age of incomplete events exceeds business threshold | Legitimate workflow pending states |

**Never apply one fixed threshold to every queue.** An email queue may tolerate minutes of backlog; a payment queue needs much earlier alerts. Set **business-level SLOs** and use connection/channel/consumer/executor metrics to explain why an SLO broke.

### PromQL: Examples of More Resilient Alerts

```promql
# Example: critical queue has 0 consumers for 5 minutes
# (use for: 5m in the alert rule, not just an instant query):
rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="orders.jobs"
} == 0

# Queue may have been deleted and the series disappeared:
absent(rabbitmq_detailed_queue_consumers{
  vhost="orders-prod", queue="orders.jobs"
})
```

In multi-node clusters, per-queue metrics may be emitted by one or more scrape targets depending on queue type and placement. Check `instance`/`node` labels and per-queue aggregation before using `absent()` or comparing counts cluster-wide. `absent()` can also fire when **the exporter/scrape target is down**; pair with `up==0` alerts to distinguish lost metrics from lost queues.

## 11. Runbook: Investigating Three Common Incidents

### Scenario A — RabbitMQ Connections Continuously Reconnect

**Symptoms:** broker connection count oscillates, Spring logs show connection shutdowns, publisher confirms time out, listeners restart intermittently.

**Investigation:**

1. Align timestamps across app logs, RabbitMQ node logs, Kubernetes pods/deployments, and network events.
2. Check for TLS cert/credential rotation, heartbeat timeouts, broker memory/disk alarms, or rolling restarts.
3. Inspect `connection_name` and `localPort` to match the exact client to the broker; check separate publisher connections if used.
4. Measure connection/channel open/close rates, subscription recovery time, and outbox pending age.
5. Upon recovery, verify that committed messages whose ACK was lost can redeliver safely; confirm idempotency holds.

**Do not auto-remediate with ultra-short retry loops:** hammering reconnects while the broker is overloaded only worsens pressure. Use proper recovery intervals/backoff and alerts.

### Scenario B — Connection Still Open, Consumer Count Drops to 0

**Symptoms:** RabbitMQ connection is `open`, yet `orders.jobs` has zero consumers and `messages_ready` rises.

**Investigation:**

1. Check listener container `running` state, `@RabbitListener` registration, and exact queue/vhost names.
2. Inspect `MissingQueueEvent`, `ListenerContainerConsumerFailedEvent`, and `ConsumeOkEvent`; correlate broker `basic.cancel`, `NOT_FOUND`, and `ACCESS_REFUSED`.
3. Check whether the SMLC executor has enough threads to launch consumer tasks.
4. Check whether the queue was deleted or only missing a binding; **recreating a queue does not restore deleted messages**.
5. Restore topology via its owner, verify subscriptions end-to-end, and reconcile outbox/DB to republish missing events if needed.

### Scenario C — Consumer Count Healthy, Yet Backlog and Unacked Climb

**Symptoms:** consumer count unchanged, `messages_unacked` climbs near prefetch, listener latency high, executor shows many active threads.

**Investigation:**

1. Measure DB connection pool, lock waits, transaction duration, API timeouts, and GC pauses.
2. Capture thread dumps in authorized environments to see what threads are waiting on, distinguishing SMLC consumer threads from DMLC RabbitMQ client dispatch threads.
3. Check for continuously `redelivered` messages, poison messages, hot retries, or listeners forgetting to ack/nack in MANUAL mode.
4. Compare publish rate, ack rate, business success rate, and executor queue depth to determine real throughput.
5. Fix the root cause (transactions/I/O/retries) first, then tune concurrency/prefetch/executor in a test environment.

## 12. Hands-On Load Measurement and Fault Simulation

Prepare a Spring Boot app with `RabbitTemplate` publishing to direct exchange `orders.events`, bound to queue `orders.jobs`, and `@RabbitListener` using `observedRabbitFactory`. Enable Actuator/Micrometer, the RabbitMQ Prometheus plugin, and a Prometheus/Grafana dashboard in a **development/staging environment**.

1. **Steady baseline:** producer sends 10 messages/second, handler takes ~20 ms/message. Record consumer count, listener duration, ack rate, ready/unacked, and executor active/queued.
2. **Gradual load ramp:** raise producer to 100 then 500 messages/second. Compare when backlog rises against executor active, DB pool, and handler latency.
3. **Constrain executor capacity:** set core/max below concurrent consumers in an SMLC test. Observe the mismatch between configured and running consumers, executor queued/rejections, and startup behavior.
4. **Compare SMLC and DMLC:** switch a test listener to a properly configured DMLC and observe that handler threads come from RabbitMQ client dispatch while the container task executor plays a different role.
5. **Channel limits:** enable `channelCheckoutTimeout` > 0 and send a publish burst beyond capacity; inspect `AmqpTimeoutException` and channel activity. Never run destructive load tests on production brokers.
6. **ACK errors:** on an isolated listener, intentionally simulate duplicate acks or wrong tags to observe channel close and recovery; never test on live data.
7. **Lost consumer subscription:** in test RabbitMQ, stop the listener or temporarily make the queue unavailable in a controlled scenario. Observe `ConsumeOkEvent`/consumer failure events and consumer-count alerts.
8. **Slow DB:** inject artificial latency into the handler; observe `messages_unacked`/listener latency/DB metrics. Does growing the executor fix the root cause or merely increase contention?
9. **Redelivery:** crash the consumer after DB commit before ACK; verify redelivery, idempotency, and final business success.
10. **Alert drill:** verify alerts fire for consumer count 0, missing queue metric, executor saturation, and SLO breaches, while avoiding false positives during rolling deploys.

### Record the Results

| Experiment | Throughput (msg/s) | p95 listener (ms) | Ready / unacked | Consumer count | Executor active/queued | Conclusion |
| --- | ---: | ---: | --- | ---: | --- | --- |
| Baseline | Fill after run | Fill after run | Fill after run | Fill after run | Fill after run | Do not pre-assume |
| Producer burst | Fill after run | Fill after run | Fill after run | Fill after run | Fill after run | Identify bottleneck |
| DB slow | Fill after run | Fill after run | Fill after run | Fill after run | Fill after run | Compare with burst |
| Executor constrained | Fill after run | Fill after run | Fill after run | Fill after run | Fill after run | Isolate thread wait |

**When reporting:** use identical measurement windows, broker settings, and comparable message types. Never compare p95 when the queue is empty against p95 during a backlog without noting queue wait time.

## 13. Misconceptions Leading to Wrong Conclusions

| Misconception | Why it is wrong | Fix |
| --- | --- | --- |
| "Open connection means healthy consumers" | Subscriptions may be canceled or queues missing | Monitor consumers per queue + lifecycle events |
| "Channel cache size = max total channels" | By default it only bounds idle cached channels | Check `channelCheckoutTimeout` and broker open channels |
| "Idle channels high water = peak used channels" | That is the high-water mark of **idle cached** channels, not in-use peak | Combine with broker channel metrics |
| "`prefetch=20` means 20 threads" | Prefetch bounds outstanding deliveries | Measure concurrency and executor separately |
| "DMLC's executor runs the listener" | DMLC invokes listeners on RabbitMQ client threads | Watch client dispatch + container monitoring |
| "`executor.queued=0` means the pool isn't busy" | Active threads may be full on long-lived consumer tasks | Check active/pool and thread dumps |
| "Message ACK = business work complete" | Ack and DB commit are two separate mechanisms | Business success + idempotent transactions |
| "More consumer metrics means faster processing" | More consumers may stall on DB or retry loops | Measure successful throughput and p95/p99 |
| "Zero listener errors means zero failures" | Error handlers may catch/retry without propagating | Monitor retries, DLQ, and business outcomes |
| "A per-message metric series aids debugging" | High cardinality blows up monitoring cost/stability | Keep IDs in logs/traces; fixed metric tags |

## 14. Operational Checklist

| Question | What is required |
| --- | --- |
| How many connections, channels, and consumers are actually running? | Broker metrics by node/vhost/queue, matched to instances |
| Are connections/channels opening and closing abnormally? | Churn rates, error codes, deploy/restart correlation |
| Is the channel cache hitting limits or churning? | Cache properties + broker channel count + checkout timeout |
| Are listeners subscribed and advancing business state? | Consumer count, lifecycle events, business success rate |
| Is the queue growing from missing consumers or slow work? | Ready/unacked, deliver/ack, listener latency, executor |
| Does the executor have sufficient threads and queue capacity? | Active/pool/queued/rejected, distinguishing SMLC/DMLC |
| Did enabling Observation rename metrics? | Verify `spring.rabbit.listener` vs `spring.rabbitmq.listener` |
| Are retries/redeliveries/DLQs rising? | Error rates, redeliveries, DLQs, idempotency counters |
| Are monitoring endpoints secure and cardinality bounded? | TLS/RBAC, fixed tags, sampling, right scrape families |
| Do alerts measure real business SLAs? | Business completion latency and end-to-end outcomes |

**Conclusion:** Monitoring connections, channels, consumers, and executors means monitoring **the health of the transport pipe and processing engine**, not merely counting messages left in a queue. Combining broker metrics, Spring listener observations, executor metrics, and database outcomes makes it clear whether an incident lies in **connectivity, channel resources, subscriptions, thread pools, or business logic**, guiding the right recovery action.

## 15. Self-Check Questions

1. Why can an application still have an open AMQP connection while its queue shows `consumers=0`?
2. With `channelCacheSize=25` and `channelCheckoutTimeout=0`, can the app open more than 25 concurrent channels? When does cache size become a hard cap?
3. What does `idleChannelsNotTxHighWater` represent, and why shouldn't you call it peak active channels?
4. `messages_ready` is rising while `messages_unacked` stays low. Which components should you inspect before raising prefetch?
5. Between SMLC and DMLC, whose `taskExecutor` calls the listener directly? Why must you watch RabbitMQ client threads with DMLC?
6. If `executor.active` hits max and `executor.queued=0`, can you conclude the pool is not saturated?
7. What is the difference between `spring.rabbitmq.listener` and `spring.rabbit.listener` when Micrometer Observation is enabled?
8. Why is `ConsumeOkEvent` not enough to prove consumers are successfully processing work?
9. When a queue is deleted, why might `rabbitmq_detailed_queue_consumers == 0` fail to fire?
10. Why might increasing listener concurrency fail to improve throughput if the DB connection pool is saturated?

## References

- [RabbitMQ — Monitoring with Prometheus and Grafana](https://www.rabbitmq.com/docs/prometheus): exporter, aggregated/per-object/detailed metrics, queue/consumer/channel metrics, and collection cost.
- [RabbitMQ — Management Plugin](https://www.rabbitmq.com/docs/management): UI and HTTP API for connections, channels, consumers, and queues.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): meaning of outstanding delivery limits and why prefetch is not thread count.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): unacked, confirms, and redeliveries.
- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, `getCacheProperties()`, channel caching, and recovery.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): architectural differences between SMLC and DMLC.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): task executors, RabbitMQ client threads, and concurrency.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ConsumeOkEvent`, `MissingQueueEvent`, `ListenerContainerConsumerFailedEvent`, and lifecycle.
- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): legacy listener timers.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): observation, traces, and timer changes.
- [Spring AMQP — Micrometer Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): observation metric names and tags.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): `ThreadPoolTaskExecutor` metrics, registry, custom metrics, and Actuator.
