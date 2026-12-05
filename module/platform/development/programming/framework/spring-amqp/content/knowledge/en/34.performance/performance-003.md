# Scaling Consumer Concurrency Based on Downstream Capacity

In a system using **RabbitMQ and Spring AMQP**, a growing queue backlog often prompts the immediate thought: "Just add more consumers to process faster." This only holds when existing consumers **have not yet exhausted the processing capacity** of the application and downstream systems, such as a database, HTTP API, cache, or payment service. If the bottleneck is PostgreSQL's connection pool or a target API's requests-per-second limit, raising consumers from 8 to 40 can leave **throughput flat while timeouts, retries, redeliveries, and backlogs surge**.

This lesson belongs to the **Performance** chapter of the **SPRING_AMQP** module. We will practice connecting to RabbitMQ with `RabbitTemplate` and `@RabbitListener`, understanding exchange–queue–binding, distinguishing **consumer concurrency** from **prefetch**, sizing downstream resource budgets, measuring throughput and latency, and combining publisher confirms, post-commit ACKs, retries, dead-lettering, and observability to build asynchronous flows that are both fast and reliable.

> **Core principle:** increasing consumer concurrency **allocates more concurrent work**. It **does not create** extra CPU, database connections, IOPS, or downstream quotas. The right concurrency is the level that sustains **business commit rates** within SLO without overloading downstream dependencies.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship between consumer count, queue arrival rate, message processing time, and downstream capacity.
2. Distinguish **concurrency**, **prefetch**, **replica count**, **channels**, **messages in processing**, and **unacknowledged messages**.
3. Configure fixed or elastic concurrency on `SimpleMessageListenerContainer`, while understanding how it differs from `DirectMessageListenerContainer`.
4. Estimate concurrency limits from **DB connection pools**, **HTTP rate limits**, **thread pools**, CPU, memory, and broker resources.
5. Design a step-by-step concurrency benchmark based on **successful throughput, p95/p99 latency, error rate, and queue age**.
6. Recognize when adding consumers stops helping and instead causes retry storms and throughput degradation.
7. Preserve ACK semantics, transactions, idempotency, and retry/DLQ behavior while scaling.
8. Build dashboards, runbooks, and rollback plans when increased consumer concurrency overloads downstream systems.

## 2. System Picture: One Queue, Many Consumers, Finite Downstream

Suppose Order Service publishes `OrderPaid` to `orders.events.exchange` with routing key `order.paid`. RabbitMQ routes messages via a binding into `billing.order-paid.queue`. `@RabbitListener` instances process messages, then call the Billing API and update the database.

~~~mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> E["Exchange orders.events.exchange"]
    E -->|"order.paid / binding"| Q["Queue billing.order-paid.queue"]
    Q --> C1["Consumer 1"]
    Q --> C2["Consumer 2"]
    Q --> C3["Consumer 3"]
    Q --> CN["Consumer N"]
    C1 --> API["Billing API<br/>finite quota"]
    C2 --> API
    C3 --> API
    CN --> API
    API --> DB["Billing DB<br/>finite pool / IOPS"]
~~~

If each consumer runs a synchronous handler, concurrency `C` approximates the number of **listener workers that can execute one processing unit at the same time**. When `C` increases:

- More messages are pulled and processed in parallel.
- Concurrent load on the database/API increases.
- Total connections, threads, memory, and unacked messages may grow.
- Message completion order becomes less predictable.
- Duplicates or retries when downstream overloads can increase.

**Adding consumers does not automatically make producers or exchange routing faster.** If the limit lies in publish speed, topology, queue leader, network, or broker resource alarms, address that bottleneck first.

### 2.1. Distinguishing Units of Parallelism

| Concept | Meaning | Always Increases Business Throughput? |
| --- | --- | --- |
| **Consumer concurrency** | Number of consumers able to receive/process deliveries concurrently | No, if downstream is already saturated |
| **Prefetch** | Budget of unacked deliveries granted by the broker to a consumer | No, raising prefetch mainly increases in-flight deliveries |
| **Replica count** | Number of application processes/pods | Can increase total consumers and total DB/API connections |
| **RabbitMQ channel** | Logical AMQP path inside a connection | Does not equal an independent business worker |
| **Unacked messages** | Deliveries whose ACK the broker has not yet received | Does not mean running on CPU; may sit waiting to be processed |
| **Active DB connections** | Connections borrowed and currently in use | Finite resource that can become a bottleneck |
| **HTTP in-flight requests** | Requests awaiting responses from target service | Bounded by quota, pool, and latency |

Read each metric within its exact scope. A queue with 2,000 unacked messages does not prove 2,000 transactions are actually running; most may simply be **prefetched and waiting on the client**.

## 3. Why Concurrency Does Not Scale Linearly

The ideal maximum processing rate of `C` synchronous workers, each taking `W` seconds on average per message, can be approximated as:

\[
\mu_{\text{worker}} \approx \frac{C}{W}
\]

For example, with `C=4` and average processing time `W=0{,}2\ \text{s}`, ideal capacity is around `20 message/s`. Increasing to `C=8` can bring it close to `40 message/s` **if W stays constant** and downstream still has headroom.

However, when too many consumers hit the DB together, processing time can climb. Suppose:

| Concurrent Consumers | Observed Mean W | Ideal Rate via C/W |
| ---: | ---: | ---: |
| 2 | 0.20 s | 10 msg/s |
| 4 | 0.20 s | 20 msg/s |
| 8 | 0.23 s | ~35 msg/s |
| 12 | 0.40 s | 30 msg/s |
| 20 | 1.10 s | ~18 msg/s |

These figures **illustrate a hypothetical experiment**, not a fixed property of Spring AMQP. From `C=8` to `C=20`, throughput actually drops because `W` spikes—for example due to pool contention, database locks, or API throttling.

**Increasing concurrency is only worthwhile when business completion rate grows steadily while processing time, timeouts, and retries stay within bounds.**

### 3.1. Queue Ingress Rate Matters Too

Let:

- `λ`: rate of valid messages **arriving at the queue** (message/s).
- `μ`: rate of messages **processed and completed** (message/s).
- `B`: number of ready messages waiting in backlog.

Approximate model:

\[
\frac{dB}{dt} \approx \lambda-\mu
\]

If `λ=150/s` and `μ=120/s`, the queue grows by roughly `30 message/s` or `1,800 messages/minute`. Adding consumers only helps if it raises `μ` by tapping **spare** downstream capacity.

If downstream can sustain at most `140/s` stably, trying to push `250/s` can trigger timeouts and retries, driving actual `μ` even lower than `140/s`.

### 3.2. Backlog Drain Time

If arrival and completion rates are steady with `μ>λ`:

\[
T_{\text{drain}}\approx \frac{B}{\mu-\lambda}
\]

With `B=6,000`, `λ=100/s`, `μ=160/s`, the ideal estimate is **100 seconds**. Do not treat this formula as a hard SLA: retries, varying message sizes, network jitter, DB variance, and skewed distributions make actual results diverge from the model.

## 4. Using Little's Law to Estimate Concurrency

Under Little's relationship when the system is sufficiently stable:

\[
L \approx \lambda_{\text{completed}}\times W
\]

Where:

- `L`: average number of concurrent work items currently in processing.
- `λ_completed`: average completion throughput.
- `W`: time a work item spends in that processing stage.

For example, to process `100 message/s` when a synchronous handler averages `0{,}15s`, the ideal average concurrency needed is:

\[
L \approx 100\times0{,}15=15
\]

Because durations fluctuate, **do not pick exactly 15 and declare 100/s achieved**. Measure p95/p99, jitter, and connection contention, and add headroom. More importantly, **downstream must withstand 100/s**. Little's Law creates no new capacity.

### 4.1. Mean and p95/p99 Do Not Replace Each Other

- **Mean latency** is useful for estimating average concurrency.
- **p95/p99** checks tail latency, timeouts, and queueing buildup.
- Using `C / p95` alone as max throughput is overly pessimistic; using `C / mean` alone as an SLA is overly optimistic.
- Benchmarks must measure both **business commit rate** and percentile latencies under realistic load.

If a handler calls the Billing API with a 3-second p99 but a 100 ms median, a few very slow requests can pin consumers for a long time and cut capacity. Solve this with sensible timeouts, circuit breakers, delayed retries, or offloading long work to a separate workflow rather than just adding consumers.

## 5. Identify the Bottleneck Before Increasing Concurrency

A consumer handler can pass through multiple stages:

~~~mermaid
flowchart LR
    A["Receive delivery"] --> B["Deserialize / validate"]
    B --> C["DB read/write"]
    C --> D["HTTP downstream"]
    D --> E["DB commit"]
    E --> F["Container ACK"]
~~~

Time each stage to see where latency goes.

| Signal | Possible Bottleneck | What to Check Next |
| --- | --- | --- |
| App CPU 90–100%, GC pressure | CPU-bound serialization/computation | Profiling, heap, CPU quotas, cores |
| Hikari pending connections rising | Undersized DB pool or queries holding connections long | DB active/idle/pending, SQL latency |
| High DB CPU/IOPS/locks | DB saturated | Query plans, indexes, transaction duration, locks |
| HTTP 429/503 or timeouts rising | Quota or downstream overloaded | HTTP rate, in-flight, breaker, rate limit |
| RabbitMQ resource alarm, blocked publishers | Broker memory/disk pressure | Node alarms, disk, memory, queue bytes |
| Unacked growing, ACK rate flat | Slow handler, prefetch too high, forgotten ACK | Listener traces, prefetch, ACK mode |
| Ready growing but consumer count=0 | No active consumers | Container startup, vhost, permissions |
| High delivery rate, low commit rate | Retry/requeue/poison loop | Redeliveries, DLQ, exception classes |

The optimal fix **is not necessarily increasing concurrency**. Sometimes optimizing SQL or eliminating N+1 queries cuts `W` in half, increasing throughput without adding a single connection.

## 6. Downstream Limits Must Be Budgeted Across *All* Instances

Applications run across multiple pods. A `concurrency=10` setting typically means **10 consumers per instance** for that queue/listener, not 10 consumers across the entire deployment.

With `N` pods, each running `C` consumers on the same queue:

\[
C_{\text{total}}\approx N\times C
\]

For instance, 4 pods with 8 consumers each ⇒ about **32 concurrent consumers**. Raising to 12 consumers/pod yields up to **48 workers**, all potentially hitting the same database/API.

Distinguish **created consumers**, **actively working consumers**, and **concurrent resource leases**. One consumer might be parsing JSON before acquiring a DB connection; another handler might hold a DB connection while waiting on HTTP. Measure actual pool usage rather than assuming 1 consumer always holds 1 connection for its entire execution.

### 6.1. DB Connection Budget

Suppose:

- The database allows at most `80` connections.
- Reserve `20` for admin, migrations, direct APIs, and headroom.
- Three replicas share the database.
- Each concurrent message can hold at most **one** DB connection during its transaction.

Theoretical budget per replica:

\[
C_{\text{DB,pod}} \lesssim
\left\lfloor \frac{80-20}{3}\right\rfloor = 20
\]

This is **not a recommendation to immediately set concurrency=20**. Hikari pool sizing, HTTP API traffic in the same JVM, transaction duration, bursts, and background tasks may warrant a lower cap such as 8–12 to preserve headroom.

If each pod sets `spring.datasource.hikari.maximum-pool-size=12`, the maximum total pool across three pods is **36 connections**. Concurrency above 12/pod can still run if not all workers hit the DB simultaneously; however, when all workers enter transactions at once, threads will **wait for connections**, raising processing duration and slowing ACKs.

### 6.2. Downstream HTTP API Budget

Suppose the Billing API sustains **120 request/s** and each message sends **one** request. Across three pods, a fair share is around `40 req/s/pod`. If mean HTTP latency is `0{,}25s`:

\[
C_{\text{HTTP,pod}}\approx40\times0{,}25=10
\]

If the consumer only makes synchronous HTTP calls, concurrency around 10/pod may already saturate the quota; raising to 30/pod will not turn the API into 360 req/s. Under high load, the API begins returning 429s, latency climbs, and retries compound pressure.

Use a **client-side rate limiter/bulkhead** and timeouts. Per-pod concurrency must also account for other services sharing the same API quota; one consumer service must not starve the organization's quota.

### 6.3. Capacity Is Not Only DB and HTTP

| Resource | Measurable Limit | Impact When Exceeded |
| --- | --- | --- |
| CPU cores/container quota | CPU utilization, throttling | Handlers and GC slow down, tail latency climbs |
| Memory/heap | GC pauses, object allocation, unacked body bytes | OOM, reconnects, redeliveries |
| DB pool | Active/idle/pending, acquisition timeout | Threads block waiting, transactions stretch |
| DB server | CPU, IOPS, WAL, locks | Slow queries and deadlocks |
| HTTP pool | Max connections, pending acquires | Socket waits, timeouts |
| HTTP quota | 429, rate-limit headers, contract | Transient failures and retry storms |
| Thread pool | Active, queued, rejected tasks | Stalled listeners or growing internal queues |
| RabbitMQ | Queue throughput, connections/channels, alarms | Broker blocks publishers or consumer lag grows |
| External payment service | Request quota, idempotency contract | Duplicate side effects or throttling |

**Sensible concurrency is the lowest of the binding constraints on the flow**, with margin for variance and failure recovery.

## 7. Distinguishing Concurrency from Prefetch in RabbitMQ

`prefetch` caps how many unacknowledged deliveries the broker sends to a consumer before further ACKs are needed, per RabbitMQ/AMQP 0-9-1 semantics. In standard RabbitMQ usage, QoS applies per **consumer**; check version/container behavior if using other QoS modes.

Example:

- 4 consumers; `prefetch=20`.
- The broker can dispatch roughly **80 unacknowledged messages** across the four consumers.
- Yet if each consumer handles **one synchronous message at a time**, only about four business handlers run concurrently.

The remaining messages sit buffered on the client side, no longer in the broker's ready state.

### 7.1. Why Excessive Prefetch Hurts Observability

With `C_total=40` and `prefetch=100`, thousands of **unacked** deliveries can accumulate even though the application only executes 40 messages concurrently. Consequences:

- Extra client/broker memory to track deliveries.
- Unfair distribution where slow consumers hoard messages.
- Large redelivery waves when a pod crashes.
- Queue `ready` drops sharply, making dashboards look overly optimistic.
- When ACKs are batched, an error can affect multiple deliveries in the same cycle.

**Prefetch is not "worker count".** If the goal is calling DB/API faster, raising prefetch from 20 to 1,000 does not create more parallel handlers.

### 7.2. Practical Prefetch Selection

- Start with a moderate value such as `10–30` when messages are uniformly sized and handlers are synchronous; this is only an **experimental starting point**.
- If messages are heavy, low latency is required, or memory is tight, test lower prefetch values.
- If handlers are ultra-fast so ACK round-trips become the bottleneck, prefetch may need to increase—verify by measuring.
- For transactions requiring strict ordering or minimal in-flight state, `prefetch=1` may fit best.
- Watch `messages_unacked`, unfair distribution, redeliveries, and handler duration when adjusting.

Do not hardcode a "universal optimum". The right value depends on message size, batching, network latency, queue type, concurrency, and ordering needs.

## 8. Spring AMQP's Two Common Listener Container Types

### 8.1. `SimpleMessageListenerContainer` (SMLC)

SMLC exposes:

- `concurrentConsumers`: minimum consumers to maintain.
- `maxConcurrentConsumers`: maximum consumers when using automatic scaling.
- `prefetchCount`: unacknowledged deliveries granted per consumer as configured.
- Trigger/min intervals allowing SMLC to scale consumers up/down based on **consumer activity levels**.

If min equals max, the target consumer count is essentially fixed. If min is below max, SMLC can adjust consumer count within that range under load/idle periods. **This algorithm has no idea whether your database is overloaded.** It evaluates consumer activity, not DB p95 latency.

### 8.2. `DirectMessageListenerContainer` (DMLC)

DMLC wires consumers and delivery callbacks differently from SMLC; common settings include:

- `consumersPerQueue`: number of consumers per queue.
- `prefetchCount` and corresponding connection/executor components.

Do not copy SMLC's `concurrentConsumers/maxConcurrentConsumers` logic directly to DMLC. DMLC suits certain multi-queue topologies, but thread/callback counts and consumption capacity must be measured for the workload; **consumersPerQueue** multiplied by the number of queues can create more consumers than expected.

### 8.3. Comparison

| Aspect | SMLC | DMLC |
| --- | --- | --- |
| Basic concurrency config | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| Container scaling | Activity/idle triggers within min–max | Does not use SMLC's min–max scaling mechanism |
| Large queue counts | Watch thread/consumer/monitoring overhead | May fit certain multi-queue setups better |
| Prefetch | Yes | Yes |
| ACK, retry/DLQ | Configured via listener and error handling | Similar goals, different internal lifecycle |
| Which to choose | Based on workload and measurability/tuning | Never assume "Direct is always faster" |

In this lesson, the main code uses **SMLC** because it offers both minimum and maximum concurrency for practicing controlled load increases.

## 9. Configuring Concurrency in Spring Boot

Using Spring Boot 3.x with `spring-boot-starter-amqp` and SMLC, you can start with a bounded configuration:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    virtual-host: /orders
    requested-heartbeat: 30s
    connection-timeout: 5s

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 8
        prefetch: 20
        acknowledge-mode: auto
        default-requeue-rejected: false

  datasource:
    hikari:
      maximum-pool-size: 12
      connection-timeout: 2s
~~~

Meaning:

- Each instance starts with about **2 consumers** for the corresponding listener factory, scaling up to **8 consumers** when the container detects sufficient activity.
- Each consumer has prefetch 20: at 8 consumers, total unacked budget reaches roughly **160 deliveries/instance**, not 160 concurrent business handlers.
- Max DB pool is 12 connections/instance. This does **not** mean all 12 connections belong solely to listeners if HTTP controllers or scheduled jobs in the same JVM also use the DB.
- `default-requeue-rejected: false` avoids infinite requeue loops for exceptions handled as rejections by the container when a suitable DLX exists; it does not replace error classification and retry budgets.

**Note:** once you declare a custom `SimpleRabbitListenerContainerFactory` or set concurrency directly on `@RabbitListener`, verify which properties actually apply to that listener. Do not assume Spring Boot automatically copies all YAML settings into manually created factories.

### 9.1. What If You Want Fixed Concurrency?

If benchmarks show 4 consumers/instance is the stable level, set:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 4
        max-concurrency: 4
        prefetch: 10
~~~

Locking min=max helps when:

- Downstream has strict quotas and you want to prevent the container from adding consumers automatically.
- Load is steady and capacity has been verified.
- You need strict control over concurrent handlers per deployment.
- Pod-level autoscaling already manages total consumers and you want to avoid two simultaneous scaling loops.

Do not pick a fixed concurrency above downstream capacity just to shrink queue backlog on a dashboard.

### 9.2. DMLC Uses Different Settings

If choosing a direct listener container:

~~~yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        consumers-per-queue: 3
        prefetch: 20
        acknowledge-mode: auto
~~~

`consumers-per-queue` applies **per queue** involved. For example, if a DMLC listener covers 10 queues, setting 3 may create many more consumers than "3 total". Verify total consumers/channels/threads against actual downstream capacity.

## 10. Java Configuration with Bounded Concurrency and Finite Retries

An explicit factory lets the lab control exact values rather than relying on defaults:

~~~java
package com.example.amqp.performance;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConsumerPerformanceConfig {

    @Bean
    Jackson2JsonMessageConverter jsonMessageConverter() {
        return new Jackson2JsonMessageConverter();
    }

    @Bean("billingListenerFactory")
    SimpleRabbitListenerContainerFactory billingListenerFactory(
            ConnectionFactory connectionFactory,
            Jackson2JsonMessageConverter jsonMessageConverter) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setMessageConverter(jsonMessageConverter);

        // Consumer count can vary within 2..8.
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(8);
        factory.setPrefetchCount(20);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);

        // Message processing retry is distinct from connection recovery retry.
        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 1_200L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());

        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
~~~

In this example, `maxAttempts(3)` includes the initial attempt; in-process retries keep the consumer thread occupied and **can reduce throughput** when downstream fails. An alternative to long in-process backoff is rejecting/routing to a **delay retry queue** or budgeted scheduler, then moving to the DLQ once attempts are exhausted.

Increasing `maxConcurrentConsumers` does not guarantee SMLC jumps immediately to the maximum. Its scaling logic evaluates **activity and min/trigger intervals**, not merely `messages_ready`. When you need fixed concurrency for benchmarking, pin min and max at each test step.

### 10.1. When to Avoid SMLC Dynamic Concurrency

- When the DB permits only a strict number of concurrent transactions.
- When downstream latency spikes sharply whenever many requests arrive together.
- When a Horizontal Pod Autoscaler is also active: two independent scaling loops can multiply total consumers beyond budget.
- When you want reproducible comparisons across load-test steps `C=2,4,6,8`.
- When a partner enforces rate limits—dynamic concurrency does not replace a rate limiter.

Dynamic scaling helps when workloads vary and downstream still has spare capacity, provided **`maxConcurrentConsumers` is still capped based on real load**.

## 11. Illustrative Topology and Listener

The lab uses a direct exchange, a durable work queue, and a terminal DLQ. The goal is not to pile as many consumers onto one queue as possible, but to establish a path where **publishing, processing, ACK, and error handling can all be verified**.

### 11.1. Exchange, Queue, Binding, and DLX

~~~java
package com.example.amqp.performance;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {

    public static final String EXCHANGE = "orders.events.exchange";
    public static final String KEY = "order.paid";
    public static final String WORK_QUEUE = "billing.order-paid.queue";
    public static final String DLX = "billing.errors.exchange";
    public static final String DLQ = "billing.order-paid.dlq";

    @Bean
    DirectExchange ordersEventsExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue billingWorkQueue() {
        return QueueBuilder.durable(WORK_QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("order.failed")
                .build();
    }

    @Bean
    Binding billingWorkBinding() {
        return BindingBuilder.bind(billingWorkQueue())
                .to(ordersEventsExchange())
                .with(KEY);
    }

    @Bean
    DirectExchange billingErrorsExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue billingDlq() {
        // Terminal DLQ, do not route directly back to the source queue.
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding billingDlqBinding() {
        return BindingBuilder.bind(billingDlq())
                .to(billingErrorsExchange())
                .with("order.failed");
    }
}
~~~

Every queue/exchange name and binding must be declared by `RabbitAdmin` for the active virtual host/broker, or provisioned externally. If a production queue already exists with different arguments, redeclaration can fail with `PRECONDITION_FAILED`; never alter topology casually during load tests without a plan.

### 11.2. DTO with a Stable ID for Deduplication

~~~java
package com.example.amqp.performance;

import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        String orderId,
        long version,
        Instant occurredAt
) {}
~~~

The business ID must survive across **publish retries**, **consumer redeliveries**, and **DLQ replays**. Never use a RabbitMQ delivery tag as a business ID because delivery tags are channel-scoped and reset when connections/channels recreate.

### 11.3. Synchronous Listener: Commit Before Returning

~~~java
package com.example.amqp.performance;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderPaidListener {

    private final IdempotentBillingService service;

    public BillingOrderPaidListener(IdempotentBillingService service) {
        this.service = service;
    }

    @RabbitListener(
            id = "billingOrderPaidListener",
            queues = BillingTopology.WORK_QUEUE,
            containerFactory = "billingListenerFactory")
    public void onOrderPaid(OrderPaid event) {
        service.applyOnce(event);
        // Do not return before the business transaction commits.
    }
}
~~~

With `AcknowledgeMode.AUTO`, the listener container ACKs after the listener completes successfully per container semantics. This is **not** RabbitMQ's unconditional `autoAck=true`. If a listener merely offloads work to an `ExecutorService` and returns, the container can ACK **before the task actually succeeds**.

Remember: post-commit ACKs still leave a window where **the DB commit succeeded but the ACK has not reached the broker**, causing redelivery. Higher concurrency also makes duplicate deliveries or parallel processing of the same `orderId` more likely; enforce idempotency and ordering rules.

## 12. Example: Protecting the Database with Transactions and Idempotency

A marker table with a unique constraint ensures duplicates never re-execute side effects:

~~~sql
CREATE TABLE processed_order_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_projection (
    order_id VARCHAR(80) PRIMARY KEY,
    order_version BIGINT NOT NULL,
    paid BOOLEAN NOT NULL
);
~~~

Example using Spring JDBC/PostgreSQL:

~~~java
package com.example.amqp.performance;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdempotentBillingService {

    private final JdbcTemplate jdbc;

    public IdempotentBillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderPaid event) {
        int marker = jdbc.update("""
                INSERT INTO processed_order_events(
                    consumer_name, event_id
                )
                VALUES (?, ?)
                ON CONFLICT DO NOTHING
                """, "billing-projection", event.eventId());

        if (marker == 0) {
            // Duplicate message: do not execute side effects a second time.
            return;
        }

        jdbc.update("""
                INSERT INTO billing_projection(
                    order_id, order_version, paid
                )
                VALUES (?, ?, TRUE)
                ON CONFLICT (order_id) DO UPDATE
                    SET order_version = EXCLUDED.order_version,
                        paid = EXCLUDED.paid
                WHERE billing_projection.order_version
                    < EXCLUDED.order_version
                """, event.orderId(), event.version());
    }
}
~~~

Both the marker insert and projection update reside in **the same DB transaction**. If the update throws an exception, the transaction rolls back the marker as well so redelivery can retry processing. `@Transactional` must go through the Spring proxy properly; avoid self-invocation that bypasses the transaction.

**Crucial concurrency note:** two events for the **same order** can arrive or finish out of order. Here the projection uses `order_version` so an older event never overwrites newer state. If business rules require processing **every version sequentially** (not just latest state), a simple version guard is insufficient; use key partitioning, sequencing, or gap-detection workflows.

### 12.1. Avoid Holding a DB Transaction Across Slow HTTP Calls Whenever Possible

An anti-pattern:

~~~java
@Transactional
public void process(OrderPaid event) {
    repository.saveSomething(event);
    billingApi.callRemote(); // May hang for several seconds.
    repository.updateAgain(event);
}
~~~

Holding a transaction/connection across an HTTP call allows additional consumers to starve the Hikari pool, increase lock contention, and collapse throughput. Instead, structure it as:

1. **Local transaction** persisting work/inbox state and an outbox entry for the next step.
2. **Worker/relay** making the HTTP call outside long DB transactions.
3. **Short transaction** recording the outcome state.
4. **Idempotency key** on the target API plus reconciliation when the HTTP outcome is uncertain.

Do not assume every workflow can be split atomically. For critical operations like payments, define business contracts for state transitions and compensation rather than merely toggling annotations.

## 13. Combined Budget When Scaling Both Pods and Concurrency

If the deployment uses autoscaling:

~~~text
Replica count × consumers per replica
        ↓
Concurrent listener count
        ↓
DB connections / HTTP requests / CPU load
~~~

Example:

| Stage | Replicas | Consumers per Replica | Total Consumers |
| --- | ---: | ---: | ---: |
| Baseline | 2 | 4 | 8 |
| Scale consumers only | 2 | 8 | 16 |
| Scale replicas only | 4 | 4 | 16 |
| Scale both | 4 | 8 | 32 |
| Sudden HPA surge to 8 pods | 8 | 8 | 64 |

If the API quota only supports 20 concurrent requests and there is no system-wide bulkhead, the final stage can trigger widespread 429s and timeouts. **The two scaling dimensions are not independent in impact**, even though configured separately.

### 13.1. Practical Budgeting Formula

Let:

- `R` be the maximum replicas possible during an autoscaling event.
- `C` be the maximum consumers per replica.
- `D_db` be the DB connection budget dedicated to this workload.
- `q_db` be the maximum concurrent DB connections a business handler can hold in worst-case protection scenarios.

A conservative bound:

\[
R\times C\times q_{\mathrm{db}}\le D_{\mathrm{db}}
\]

This is a **design bound**, not an exact model of every code path. If handlers acquire and release DB connections intermittently, actual usage may be lower; however, when many handlers hit the DB together, this bound prevents severe oversubscription.

For HTTP APIs, if each message issues a request, limit **request rate** and **in-flight requests** independently of concurrency. A `120 req/s` rate limit cannot be solved by spinning up 64 listeners; you must control rate and retries.

### 13.2. Bulkheads and Rate Limiting

A bulkhead caps concurrent operations against a dependency, protecting downstream systems when total listeners grow. Use a `Semaphore`, bounded HTTP connection pool, or resilience library providing bulkheads/rate limiters.

Example **illustrating only a per-process local bulkhead**:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BillingApiBulkhead {

    private final Semaphore permits = new Semaphore(8);
    private final BillingApi api;

    public BillingApiBulkhead(BillingApi api) {
        this.api = api;
    }

    public void call(String orderId, String idempotencyKey)
            throws InterruptedException {

        if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new DownstreamBusyException(
                    "Billing API in-flight limit reached");
        }

        try {
            api.submit(orderId, idempotencyKey);
        } finally {
            permits.release();
        }
    }
}
~~~

`BillingApi` and `DownstreamBusyException` are application-defined types. This is a **per-JVM limit**, not a distributed quota: 4 pods × 8 permits allows up to **32 in-flight requests**. If the API enforces a global system quota, adjust per max replicas or use an appropriate distributed rate limiter.

Never block indefinitely inside a listener waiting on a semaphore: it pins the consumer thread, inflates unacked counts, and risks timeouts. Timeouts or controlled rejections should route to **backoff retries**/delay queues rather than busy-looping.

## 14. Measuring Throughput and Saturation Accurately

Essential metrics when testing higher concurrency:

| Metric | Source | Interpretation |
| --- | --- | --- |
| Queue `messages_ready` | RabbitMQ | Pending backlog |
| Queue `messages_unacknowledged` | RabbitMQ | Delivered but not yet ACKed |
| Consumer count | RabbitMQ | Registered consumers, **not necessarily** actively processing |
| Delivery, ACK, redelivery rate | RabbitMQ | Transport activity; does not replace business commits |
| Handler success/commit per second | Application | Useful throughput |
| Handler duration p50/p95/p99 | Micrometer/APM | Latency and tail under saturation |
| DB pool active/idle/pending | HikariCP | Connection wait contention |
| DB query latency, locks, CPU/IOPS | Database | Actual bottleneck state |
| HTTP 429/5xx/timeout, p95 | API client/downstream | Quota and overload |
| Thread pool active/queued/rejected | JVM | Blocked workers |
| CPU throttling/GC/OOM | Container/JVM | Process limits |
| Outbox pending/oldest age | Producer | Unconfirmed events |
| DLQ length and retry counts | Broker + application | Errors rising under pressure |
| Business event age | Application | End-to-end SLO |

Actual Spring/Micrometer metrics depend on version and observation setup. Some metrics may need manual instrumentation. Do not assume every illustrative metric name below is exported automatically by Spring Boot.

### 14.1. Example PromQL for Queue and DB Pool

If using RabbitMQ Prometheus `/metrics/detailed` with matching metric families/labels:

~~~promql
rabbitmq_detailed_queue_messages_ready{
  vhost="/orders",queue="billing.order-paid.queue"
}
~~~

Queue ACK rate (verify exact exporter counter name):

~~~promql
rate(
  rabbitmq_detailed_queue_messages_acked_total{
    vhost="/orders",queue="billing.order-paid.queue"
  }[5m]
)
~~~

HikariCP metrics exported to Prometheus may include:

~~~promql
hikaricp_connections_active{pool="HikariPool-1"}

hikaricp_connections_pending{pool="HikariPool-1"}
~~~

The `pool` label may vary by project configuration. Do not compare one specific queue against an entire DB pool shared by multiple services without isolating workloads.

### 14.2. Align Charts on the Same Time Axis

Dashboards should display simultaneously:

1. `C_total`, pod count, and consumer count.
2. RabbitMQ ready/unacked.
3. Business commits per second and p95/p99 latency.
4. Hikari active/pending and DB query p95.
5. HTTP request rate, 429/5xx, and p95 latency.
6. Redeliveries, retries, DLQ, and duplicate suppression.
7. CPU/GC and broker alarms.

If increasing consumers raises ACK rate by 5% while tripling DB p99, increasing HTTP 429s, and growing the DLQ, that is not a worthwhile improvement.

## 15. Step-by-Step Concurrency Benchmark Procedure

A meaningful test must control **input workload**, **size distribution**, **consumer replicas**, **prefetch**, **DB/API capacity**, and measurement timing. Avoid changing concurrency, prefetch, pod count, and SQL together because you won't know which change caused the result.

### 15.1. Preparation

1. Use an environment matching production resources; never experiment on a production queue carrying live orders.
2. Capture current baseline: throughput, p95/p99 latency, ready/unacked, DLQ, DB/API saturation.
3. Use a diverse dataset: small/large messages, hot keys, expected retry percentage.
4. Ensure the producer generates steady input, assigning a unique `eventId` to each new event.
5. Define an illustrative SLO, e.g.: 99% of events complete within 10 seconds, business error rate under 0.1%.
6. Define rollback criteria: sustained DB pending connections, rising 429s, p99 breaching threshold, or abnormal DLQ growth.

### 15.2. Step Up Gradually While Holding Other Variables Fixed

Example with two fixed pods, `prefetch=10`:

| Run | Consumers/Pod | Total Consumers | Goal |
| --- | ---: | ---: | --- |
| A | 2 | 4 | Baseline |
| B | 4 | 8 | Verify throughput scales and p95 stays stable |
| C | 6 | 12 | Watch for early contention signs |
| D | 8 | 16 | Probe saturation point |
| E | 10 | 20 | Only if downstream still has capacity |

Hold each step long enough to clear warm-up, JIT, connection pool initialization, load bursts, and long timeouts. For clean benchmarks, set min=max in SMLC so autoscaling does not shift consumer counts unexpectedly.

### 15.3. Sample Result Sheet

| Total C | Commit/s | Handler p95 | DB Pool Pending | HTTP 429 | Assessment |
| ---: | ---: | ---: | ---: | ---: | --- |
| 4 | 30 | 180 ms | 0 | 0 | Spare capacity remains |
| 8 | 58 | 200 ms | 0 | 0 | Good improvement |
| 12 | 72 | 310 ms | 1 | 0 | Contention begins |
| 16 | 73 | 700 ms | 9 | 4/s | Near saturation, do not increase |
| 20 | 65 | 1,600 ms | 17 | 15/s | Degradation from overload |

**Numbers are illustrative only.** Here you might choose **8–12 total consumers** depending on SLO and headroom, not 20 just for a bigger number. With a tight p95 SLO, 8 may be better than 12.

### 15.4. Evaluate by *Goodput*, Not Just Delivery Rate

- **Delivery throughput**: messages delivered by the broker to consumers.
- **ACK throughput**: messages acknowledged to the broker; may include skipped duplicates.
- **Business goodput**: new valid events processed and **successfully committed**, deduplicated.
- **Retry rate**: repeated work due to transient errors or poison messages.
- **Business latency**: time from source event creation until persistent result.

The goal is raising **goodput** within latency/error/SLO bounds, not increasing how many times the broker delivers the same message.

## 16. When Concurrency Should Be Reduced Instead of Increased

After benchmarking or during an incident, **reduce** concurrency if you see:

- Hikari pending threads or connection acquisition timeouts rising steadily.
- Downstream 429/503/timeouts increasing.
- DB lock waits, deadlocks, CPU, or IOPS saturated.
- Handler p95/p99 surging while additional consumers add no commits.
- Redeliveries, retries, and DLQ growing, with the same events failing repeatedly.
- JVM memory/GC or RabbitMQ unacked bytes climbing abnormally.
- Consumer scaling competing with front-end services sharing the same DB.

Lowering concurrency can **increase goodput** because each message spends less time waiting on locks/connections and the system stabilizes. Maintain a tested rollback point—for example reverting from 12 to 8 consumers/pod when pending connections and 429s cross guardrails.

## 17. Concurrency and Message Processing Ordering

A RabbitMQ queue maintains a certain storage/routing order, but with multiple consumers and multiple in-flight deliveries, **completion order is no longer guaranteed as with a single sequential consumer**.

Example:

~~~text
Queue: OrderEvent(version=1) → OrderEvent(version=2)

Consumer A receives version=1 → slow 2-second API call
Consumer B receives version=2 → DB commit after 100 ms

Completion order: version=2 before version=1
~~~

If the handler overwrites state blindly without a guard, version=1 can **clobber** version=2. This is not a RabbitMQ bug: parallelization changed completion order.

Strategies include:

1. **Tolerate out-of-order execution** when business logic supports version guards or commutative operations.
2. **Partition by business key**, ensuring all events for the same `orderId` enter the same partition queue with an appropriate sequential consumer.
3. **Single Active Consumer** per queue when only one active consumer is allowed at a time.
4. **`prefetch=1` and concurrency=1** when minimizing in-flight state/simplifying order, accepting the throughput cap.
5. **Use idempotency and event versions** to guard against redeliveries and stale late arrivals.

### 17.1. When You Cannot Scale Consumers on One Queue

A Single Active Consumer queue can have multiple registered consumers, but the broker selects only **one active consumer**. Adding standby pods **does not raise concurrent throughput on that queue**. To scale throughput while preserving per-entity ordering, shard into multiple queues by a stable key:

~~~mermaid
flowchart LR
    E["Exchange / partition router"] -->|"hash(orderId) % N = 0"| Q0["Queue partition 0 / SAC"]
    E -->|"hash(orderId) % N = 1"| Q1["Queue partition 1 / SAC"]
    E -->|"hash(orderId) % N = 2"| Q2["Queue partition 2 / SAC"]
    Q0 --> C0["Active consumer 0"]
    Q1 --> C1["Active consumer 1"]
    Q2 --> C2["Active consumer 2"]
~~~

This is an **application/routing partitioning strategy**, not just changing a listener's `concurrency`. You must manage routing keys, partition count changes, and hot-key skew so one partition does not saturate while others sit empty.

**Never scale concurrency past business ordering requirements.** Higher goodput with corrupted state is not a performance win.

## 18. ACK, Retry, and Dead-Lettering Under Higher Load

More consumers mean more concurrent deliveries, widening failure windows:

- A consumer may be killed mid-transaction.
- DB commits, yet the ACK never reaches the broker.
- The API accepted the request, yet the caller timed out.
- The publisher sent successfully, yet the confirm was lost.
- Many consumers hit DB locks/429s simultaneously and retry in lockstep.

### 18.1. Post-Commit ACK and Idempotency

`AcknowledgeMode.AUTO` in Spring listener containers ACKs after the listener finishes successfully per container behavior. Handlers must finish transactions **before returning**. When the DB commits but the connection/channel drops before ACK, the broker can redeliver the same event.

To prevent duplicate business effects:

1. The producer attaches a stable `eventId`.
2. The consumer stores a unique marker keyed by `(consumerName, eventId)`.
3. Marker and side effect commit in the same database transaction.
4. Duplicates are detected, side effects skipped, and processing still finishes cleanly.
5. If side effects hit external HTTP/payment APIs outside the DB, use an idempotency key supported by the target and reconcile unknown outcomes.

As concurrency rises, the chance of two consumers concurrently attempting to process the same ID or order must be controlled via **storage constraints**, not merely an in-JVM `ConcurrentHashMap`.

### 18.2. Retries Can Multiply Downstream Load

Suppose 100 message/s arrive, 20% fail transiently, and each failed message retries up to three times. Actual HTTP requests can rise substantially above 100/s even though arrival rate is still 100 message/s. Without backoff—or if all consumers retry in sync—overload failures amplify themselves.

Distinguish:

- **Connection recovery**: listener lost its broker connection.
- **Business retry**: handler received the message, but DB/API failed.
- **Publish retry**: producer lacks a reliable confirm.
- **Dead-letter**: broker routes failing messages per DLX/queue policy.

Never build infinite `basic.nack(requeue=true)` loops to "give every message another try". For permanent errors, reject cleanly and route to a terminal DLQ or investigation flow. For extended transient errors, delayed retries/backoff relieve pressure instead of spinning consumer threads in busy loops.

### 18.3. Publisher Confirms/Returns Do Not Replace Consumer ACKs

Illustrative producer configuration:

~~~yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

- Confirm ACK covers **publisher → broker**.
- Return detects unroutable publishes when mandatory applies.
- Consumer ACK covers **broker → listener**.
- DB commit is the **business** outcome.

Low queue depth does not prove publishers aren't blocked by resource alarms or broken bindings. Monitor **outbox pending age** alongside confirms/returns and business goodput.

## 19. Autoscaling Grounded in Real System Capacity

You can tune container concurrency, pod count, or both. What matters is that **total consumers never exceed downstream budgets**.

### 19.1. A Starting Formula for Horizontal Scaling

If each pod sustainably processes `g` event/s at a fixed consumer setting and the target rate is `λ_target`, ideal minimum pods:

\[
R_{\text{needed}}\approx
\left\lceil \frac{\lambda_{\text{target}}}{g}\right\rceil
\]

This assumes linear scaling; shared DB/API quotas can cause `g` to **drop** as pods grow. `R_needed` must be capped by `R_max` derived from downstream capacity, not solely from CPU or queue length.

For example, if one pod at `C=4` handles `50 event/s`, a `150/s` target suggests 3 pods. Yet if the target API only permits `120 request/s` system-wide, three pods **cannot** sustain `150/s` regardless of worker health; you must reduce ingress, redesign, or raise quotas.

### 19.2. Queue Depth Is a Lagging Signal, Not a Smart Controller

Autoscaling solely on ready messages easily causes trouble:

- New pods are not warmed up and connection pools aren't ready.
- A downstream outage grows the backlog; the autoscaler adds pods and worsens the outage.
- Consumers hold large unacked batches so `ready` drops even though business progress stalls.
- A scheduled batch creates expected backlog; the autoscaler reacts too fast and immediately scales back down.
- When pods scale down, unacked messages are redelivered, spiking retries.

If using KEDA/HPA or similar tools, verify actual metric behavior, cap max replicas by downstream budget, configure stabilization/cooldown windows, and add guardrails on error rate, latency, and resource saturation.

### 19.3. Circuit Breakers and Backpressure Cannot Rely on Scaling Alone

An API returning constant 429s needs **lower request rates**, not more workers. Options include:

- System-wide or per-tenant rate limiters.
- Bulkheads capping in-flight requests.
- Timeouts and circuit breakers to avoid pinning threads indefinitely.
- Delay retry queues instead of immediate requeue.
- Admission control at the producer or outbox relay.
- Splitting high/low priority workloads into separate queues with dedicated concurrency budgets.

When the broker already buffers messages, you generally **do not need another unbounded in-memory queue inside the app**. Use RabbitMQ as a monitored buffer and drain at the rate downstream can sustain.

## 20. Concurrency Testing Scenarios

Run these experiments in staging with broker, queues, database, and mock APIs matching production, isolated data, and instrumentation. Never raise production concurrency on guesswork without guardrails.

### Scenario A — Raising Concurrency While Downstream Has Headroom

1. Set SMLC `concurrency=2` and `max-concurrency=2`.
2. Send steady load; measure business commits/s, p95, DB pool, and ready queue.
3. Step up to 4, then 6, keeping prefetch and pod count fixed.
4. Compare throughput and tail latency after warm-up.

**Expected:** throughput rises while downstream has capacity; latency and error rate remain within SLO.

### Scenario B — Database Saturation

1. Use a test database with a constrained pool size.
2. Raise consumers past the connection budget.
3. Watch `hikaricp_connections_pending`, acquisition timeouts, DB CPU/locks.
4. Measure commit rate at each step.
5. Step back down below saturation.

**Expected:** learn to spot the point where extra consumers yield zero additional goodput.

### Scenario C — Rate-Limited HTTP API

1. Give the test Billing API a quota, e.g., 120 request/s.
2. Increase consumers while capping request rate with an appropriate limiter.
3. Briefly disable the limiter in a safe test, observing 429s/timeouts and retries.
4. Re-enable the limiter and measure goodput and queue age.

**Expected:** concurrency does not replace rate limiting.

### Scenario D — Varying Prefetch at Fixed Concurrency

1. Fix `C=8` and payload distribution.
2. Test `prefetch=1`, `10`, `50` and compare.
3. Measure ready, unacked, memory, fairness, and ACK/commit rate.
4. Stop increasing once unacked/memory climb without goodput gains.

**Expected:** see that prefetch does not equal active handler count.

### Scenario E — Scaling Pods and Consumers Simultaneously

1. Baseline 2 pods × 4 consumers.
2. Test 4 pods × 4 consumers, then 4 pods × 8.
3. Observe **total** DB connections, HTTP in-flight, and error rates.
4. Return within the combined budget.

**Expected:** understand that effective concurrency is replicas × consumers/pod.

### Scenario F — Sudden Downstream Slowdown

1. Inject slow responses or 503s into the test Billing API.
2. Watch listener latency, unacked, retries, and queue ready.
3. Check whether dynamic container concurrency escalates load across min–max.
4. Cap concurrency/rate and enable backoff/circuit breaker.
5. Restore API and measure backlog drain time.

**Expected:** when a dependency degrades, **shedding pressure** usually outperforms adding workers.

### Scenario G — Lost ACK After DB Commit

1. Consumer receives `E42`, commits inbox marker and projection.
2. Simulate connection drop before the broker receives the ACK.
3. Let E42 redeliver after recovery.
4. Verify unique constraints prevent duplicate side effects.

**Expected:** scaling never breaks idempotency.

### Scenario H — Poison Messages with Multiple Consumers

1. Send a message violating schema or business invariants.
2. Let the listener retry finitely and reject without requeue.
3. Verify the message lands in the terminal DLQ.
4. Check delivery rate, retry rate, and goodput of valid messages.
5. Selectively replay after fixing the bug.

**Expected:** higher concurrency does not trigger infinite requeue loops.

### Scenario I — Ordering per Business Key

1. Publish versions 1 and 2 of the same `orderId`.
2. With `concurrency>1`, intentionally delay the version 1 handler.
3. Observe version 2 committing first.
4. Verify version guard or partitioning/SAC prevents invalid state overwrites.

**Expected:** higher throughput preserves business invariants.

### Scenario J — Consumer Count and Backlog Under SAC

1. Create an SAC queue in staging.
2. Run multiple consumers against the same queue.
3. Verify only one active consumer receives deliveries.
4. Try adding consumers and measure throughput.
5. If needed, test key-partitioned queues in a separate exercise.

**Expected:** never equate many registered consumers with many active workers.

### Scenario K — Autoscaling During Backlog Caused by Downstream Errors

1. Build a backlog by making the target API fail temporarily.
2. Observe queue-depth-based autoscaling.
3. Check whether pod/concurrency counts breach DB/API budgets.
4. Apply max replicas, limiters, and proper stabilization.
5. Restore API and measure drain time.

**Expected:** autoscalers do not amplify overloads.

### Scenario L — Benchmarking After SQL Optimization

1. Hold consumer count fixed and measure baseline.
2. Optimize SQL/indexing via an independent DB tuning pass.
3. Re-measure mean/p95 processing time and goodput.
4. Only then step concurrency up gradually.
5. Check whether the bottleneck moved to API/network.

**Expected:** optimizing handlers first scales throughput more safely than simply raising concurrency.

## 21. Runbook When Raising Concurrency Degrades the System

Suppose `concurrency=4` was raised to `12`, after which p99 latency spiked, queue unacked grew large, Billing API returned 429s, and new messages entered the DLQ.

Response order:

1. **Halt further rollout/scaling.** Record before and after configs: pod count, consumers/pod, prefetch, retry settings.
2. **Locate the choke point:** DB pool pending? API quota? CPU/GC? Broker alarm? Queue leader throughput?
3. **Roll back to the prior safe setting** if guardrails were breached, e.g., 4 consumers/pod.
4. **Throttle downstream requests** using bulkheads/rate limiters/backoff; avoid flooding retries.
5. **Keep outboxes and queues intact**—never purge just to make dashboards look clean.
6. **Inspect the DLQ** and poison events; do not replay before identifying root cause.
7. **Reconcile ACKs/commits and duplicates** because many messages may redeliver during restarts.
8. **Monitor recovery:** HTTP 429s drop, DB pending returns to normal, business goodput rises, queue age falls.
9. **Re-run controlled benchmarks** changing only one variable at a time.
10. **Update runbooks and concurrency budgets** from observed capacity.

**Post-incident sizing rule:** never pick the concurrency that hit the highest throughput during a brief 30-second burst. Pick the level that **sustains** throughput/latency with headroom for spikes, retries, rolling restarts, and single-replica failures.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Queue grows → scale consumers without bound | Downstream saturates, throughput drops | Identify bottleneck and budget |
| Treating `prefetch=100` as 100 parallel handlers | Unacked grows, capacity misread | Separate prefetch from concurrency |
| Counting consumers per pod only | Total consumers breach DB/API quota | Calculate `replicas × consumers/pod` |
| Assuming SMLC autoscaling knows DB is busy | Consumers scale on activity despite slow DB | Cap max per downstream, monitor saturation |
| Oversized Hikari pool per replica | Total DB connections exceed server limit | Budget pools across all instances |
| Holding DB transactions across slow HTTP calls | Locks/connections held too long | Split workflow, outbox, and idempotency |
| Retrying immediately on 429 forever | Triggers retry storms | Rate limiter, bounded backoff |
| Measuring only RabbitMQ delivery rate | Poison requeues fake high numbers | Measure business goodput and commits |
| Ignoring p95/p99 | Tail latency/SLO fails despite good average | Track percentiles and error budgets |
| Adding consumers to an SAC queue | Extra standbys add zero throughput | Partition by key or change semantics |
| Forgetting completion ordering under parallelism | Old event overwrites new event | Version guards, partitioning/sequencing |
| ACKing before commit for speed | Crashes lose side effects | ACK after transaction, use idempotency |
| Missing a terminal DLQ | Poison loops or dropped messages | Bounded retries, tested DLX/DLQ |
| HPA scaling purely on ready queue | Scales up right into overloaded downstream | Cap replicas, combine with guardrails |

## 23. Production Readiness Checklist

- [ ] Defined business SLOs, target throughput, and error/retry budgets.
- [ ] Can tell whether backlog comes from producer spikes, lost consumers, broker, or downstream.
- [ ] Measured baseline goodput, handler mean/p95/p99, and queue ready/unacked.
- [ ] Measured DB pool active/pending, query latency, CPU/IOPS, and locks.
- [ ] Measured HTTP rate, 429/5xx, timeouts, in-flight count, and actual quota.
- [ ] Budgeted total `R_max × C_max`, not just max consumers/pod.
- [ ] Selected SMLC/DMLC and concurrency parameters matching the container API used.
- [ ] Chosen prefetch via load tests, not as a stand-in for concurrency.
- [ ] Added backpressure/bulkheads/rate limiters for overload-prone dependencies.
- [ ] Listener ACKs after business commit and never returns before async work finishes.
- [ ] Consumer uses `eventId`, unique markers, and business-appropriate out-of-order handling.
- [ ] Retries are bounded; terminal DLQ is declared and tested on the target broker/vhost.
- [ ] Producer uses confirms/returns and an outbox whenever events must not be lost.
- [ ] No uncoordinated two-dimensional autoscaling that exceeds capacity during bursts.
- [ ] Benchmarked step-by-step changing one variable at a time, with rollback thresholds.
- [ ] Dashboards cover business goodput, p95/p99, queue age, downstream saturation, and DLQ.
- [ ] Rehearsed DB pool saturation, HTTP 429, lost ACKs, poison messages, ordering, and autoscaling.
- [ ] Documented a runbook to safely lower concurrency when downstream begins overloading.

## 24. References and Summary

Verify references against the exact Spring AMQP, Spring Boot, and RabbitMQ versions deployed:

- [Spring AMQP Reference — Listener Container](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html)
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/)
- [RabbitMQ Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)

**Scaling consumer concurrency** only pays off when both the application and downstream systems still have processing capacity. In **SPRING_AMQP**, SMLC adjusts consumers between min and max while DMLC uses `consumersPerQueue`; both remain constrained by **database pools, API quotas, CPU, memory, queue types, and business ordering requirements**. Prefetch controls unacknowledged deliveries, **not** concurrent business handlers.

A sound optimization workflow follows: **measure baseline → locate bottleneck → budget entire deployment → step up concurrency → verify goodput/p95/p99/error rates → preserve headroom → prepare rollback**. Simultaneously maintain publisher confirms, post-commit ACKs, idempotency, bounded retries, and a terminal DLQ so higher throughput **never drops or duplicates business effects**.

The ultimate question is not "how many consumers did we spin up?", but **"How many more valid events per second did the system process and commit within latency and error SLOs while databases and APIs remained resilient under failure?"**
