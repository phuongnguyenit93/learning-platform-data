# Bounding Concurrency by Downstream Database or API Resources

## 1. The Problem: Consumers Faster Than Downstream Resources

In the **Ordering and Concurrency** chapter of the **SPRING_AMQP** module, we use RabbitMQ and Spring AMQP (`RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings) to process asynchronous work. When backlog grows, the common reflex is to crank `concurrency` from 2 up to 20 consumers to drain the queue faster.

This only helps if **the database (DB), downstream HTTP services, and related resources have headroom**. Otherwise, adding consumers turns a RabbitMQ queue into an in-application queue, causing:

- Consumer threads waiting for connections from the DB pool, inflating ack latency.
- Downstream APIs returning `429 Too Many Requests`, `503`, or timing out under excessive concurrent requests.
- HikariCP connection pool exhaustion, with requests waiting up to `connectionTimeout` before failing.
- Many prefetched but unprocessed deliveries consuming RAM and inflating tail latency (p95/p99).
- Continuous retries generating extra load and pushing downstream further into overload.
- Multiple consumers mutating the same entity concurrently, making completion order and business outcomes hard to control.

For example: a service receives `RiskCheckRequested` to call a risk-scoring API and save the result to PostgreSQL. The API tolerates at most **12 concurrent in-flight requests** across the entire application. If **3 replicas** run, each opening **8 consumers**, up to **24 synchronous listeners** can hit the API simultaneously. That is far too many even when thousands of messages wait in the queue.

**Lesson objective:** design concurrency limits based on **DB connection budgets, in-flight API requests, rate limits, and replica count**; configure Spring AMQP so RabbitMQ holds the backlog instead of pushing everything downstream; observe and load-test to determine real limits.

## 2. Distinguish Frequently Confused Concepts

| Concept | What Does It Limit? | What Does It Not Guarantee? |
| --- | --- | --- |
| `concurrentConsumers` | Concurrent consumers in `SimpleMessageListenerContainer`; with **synchronous** listeners, roughly the number of concurrent listener calls per instance | Does not directly cap API QPS if each listener makes multiple API calls, spawns threads, or returns async results |
| `maxConcurrentConsumers` | Maximum consumers when the container dynamically scales up/down with load | Knows nothing about DB/API limits; can scale up into a bottleneck if set too high |
| `consumersPerQueue` | Consumers **per queue** in `DirectMessageListenerContainer` | Not total container consumers if the listener subscribes to multiple queues |
| `prefetchCount` | Maximum unacked deliveries the broker lets each consumer hold, under standard RabbitMQ QoS | Not equal to active API calls; deliveries may sit buffered |
| `AcknowledgeMode.AUTO` | Spring container acks when a synchronous listener succeeds; handles reject/nack on failure | Does not provide distributed transactions spanning DB/API and RabbitMQ |
| DB connection pool | Physical connections kept to the DB, e.g., HikariCP `maximumPoolSize` | Does not throttle API requests or guarantee DB has enough CPU, IOPS, or lock capacity |
| HTTP connection pool | Connections/sockets reused or opened concurrently by the HTTP client per config | Does not necessarily cap in-flight requests or QPS, especially with HTTP/2 multiplexing |
| Bulkhead / semaphore | Concurrent operations allowed into a downstream dependency | Does not guarantee requests per second stay below a rate limit |
| Rate limiter | Requests per time window, such as 100 requests/s | Does not automatically bound in-flight requests if individual requests become very slow |

**Three distinct metrics:** consumers/threads, in-flight requests, and requests/second. Track all three. `prefetch=1` stops each consumer from buffering too many deliveries, yet with 30 consumers or a listener spawning 100 async tasks, downstream can still be overwhelmed.

### 2.1. Diagram of Where Limits Apply

```mermaid
flowchart LR
    P["Producer<br/>RabbitTemplate"] --> X["Exchange<br/>routing"]
    X --> Q["RabbitMQ queue<br/>backlog"]
    Q --> F["Prefetch per consumer<br/>unacked window"]
    F --> C["SMLC: bounded<br/>concurrentConsumers"]
    C --> A["API bulkhead +<br/>rate limiter"]
    A --> H["Downstream API"]
    C --> D["HikariCP pool<br/>max connections"]
    D --> DB[("Database")]
    H --> C
    DB --> C
    C -->|Ack/Nack| Q
```

In a **synchronous** listener pipeline, lowering consumer concurrency directly reduces concurrent business executions while the excess waits safely in the queue. In an **asynchronous** pipeline, methods can return early while tasks keep running; additional executor/bulkhead bounds and unacked delivery controls are required.

## 3. Compute Resource Budgets Before Setting Concurrency

### 3.1. DB Budget

Suppose PostgreSQL allows at most 100 connections, of which other apps, admin tools, background transactions, and non-RabbitMQ work need 40. Remaining budget is **60 connections**, yet you should never allocate all 60 to consumers; leave spike headroom and track actual total connections across **all replicas**.

Let:

- `R`: number of application replicas.
- `C`: max synchronous consumers per replica for the listener in question.
- `K_db`: DB connections one message can hold **concurrently**, typically ~1 when executing sequentially in one transaction.
- `B_db_global`: DB connections allocatable to **this workload** cluster-wide after reserving other services' budgets.
- `B_db_pod`: connections available from HikariCP on **each replica**, after reserving room for HTTP endpoints, background jobs, and other tasks.

Conservative budget conditions:

\[
R \times C \times K_{db} \le B_{db\_global}
\]

and simultaneously:

\[
C \times K_{db} \le B_{db\_pod}
\]

This bound is **only a connection constraint**; it does not prove the DB has enough CPU, disk IOPS, or row-lock capacity for that many operations.

**HikariCP detail:** `maximumPoolSize` is generally a limit **per DataSource in one process**, not a cluster-wide limit. With 3 replicas each setting `maximumPoolSize=20`, the cluster can theoretically open up to 60 connections for that pool alone, excluding other services. When the pool runs out of idle connections, threads **wait up to `connectionTimeout`** and then fail; inflating the pool too far can actually slow down the DB.

### 3.2. API Budget: Concurrency and Rate Limit Are Two Separate Constraints

Let:

- `B_api_global`: **concurrently running** HTTP requests allowed by the API system-wide.
- `K_api`: HTTP requests one job issues **concurrently**, not sequential call count.
- `Q_api_global`: requests/second permitted by the API.
- `A_api`: average API calls per job.
- `T_jobs`: cluster-wide successful job throughput per second.

Consider at least:

\[
R \times C \times K_{api} \le B_{api\_global}
\]

and:

\[
T_{jobs} \times A_{api} \le Q_{api\_global}
\]

**Concurrency limits do not automatically create rate limiting.** For instance, just 4 concurrent requests taking 20 ms each already reach roughly 200 requests/s theoretically under steady load. An API with a 100 requests/s quota will still return 429 even though in-flight stays below 4. Add a **token bucket or rate limiter matched to real quotas**, and consider whether quotas are shared across replicas/applications.

### 3.3. Initial Sizing Formula

If one message uses at most one DB connection and one API call at a time, an initial estimate is:

\[
C_{pod} \le \min\left(
\left\lfloor \frac{B_{db\_pod}}{K_{db}} \right\rfloor,\quad
\left\lfloor \frac{B_{api\_global}}{R \times K_{api}} \right\rfloor,\quad
B_{worker\_threads}
\right)
\]

Here `B_worker_threads` is the execution thread budget reserved for the listener. Adjust this formula if consumers hold DB connections only briefly, if the API has endpoints with separate quotas, or if jobs spawn parallel sub-tasks. **Always load-test and leave headroom** rather than treating pure math as an absolute optimum.

### 3.4. Example Sizing Consumers for 3 Replicas

Suppose budgets **dedicated to the RiskCheckRequested stream** are allocated as follows:

| Resource | Budget for This Workload | Per-Replica Calculation |
| --- | --- | --- |
| PostgreSQL | 24 connections cluster-wide | 8 connections/replica if split evenly |
| HikariCP Pool | `maximumPoolSize=10`, reserve 6 for other work | ~4 connections/replica remaining |
| Risk Check API | 12 concurrent requests cluster-wide, reserve 3 for another service | 9 requests left, ~3/replica |
| Replica count | 3 | Fixed for this design pass |
| Single job | Max 1 DB connection and 1 HTTP request at once | `K_db=K_api=1` |

The tightest constraint is the API: `9/3 = 3` consumers/replica. You can start with **2 consumers/replica**, keeping at most **6 synchronous jobs** running concurrently and leaving slack when the API slows down. If load tests show spare capacity, consider raising to 3.

These numbers are **a worked example**, not a universal recommendation. If autoscaling scales replicas from 3 to 6 while keeping 2 consumers/replica, total concurrency hits **12**, exceeding the 9 allocated to this job group: recalculate or enforce a **cluster-wide cap**.

### 3.5. Little's Law to Estimate Achievable Throughput

In steady state, with `N` concurrent active tasks and average processing time `W`:

\[
N \approx \lambda W \quad \Rightarrow \quad \lambda \approx \frac{N}{W}
\]

For example, 6 processing slots averaging 250 ms per job yield a theoretical saturated capacity of roughly `6/0.25=24` jobs/s. This number **does not guarantee throughput**, because database locks, skewed latency distributions, retries, and API quotas can lower real speed.

If publishers produce 100 jobs/s while downstream sustains only 24 jobs/s, the queue grows by about **76 jobs/s** during that burst. Plan for backlog retention, wait SLAs, and scaling downstream capacity. Raising consumers to 40 will not magically make the API respond faster.

## 4. Spring AMQP Configuration: Bounding Synchronous Listeners

This example uses **Spring Boot 3.2+**, Java 17+, RabbitMQ, JDBC/HikariCP, and an HTTP API. The task: receive a `jobId`, perform a `GET` API lookup, and persist the outcome idempotently to PostgreSQL.

> Code snippets illustrate separate classes within one application. Configure the API URL, RabbitMQ/DB connections, and create the database table before running.

### 4.1. Queue, Exchange, and Binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RiskTopology {
    @Bean
    DirectExchange riskExchange() {
        return new DirectExchange("risk.x", true, false);
    }

    @Bean
    Queue riskJobsQueue() {
        return QueueBuilder.durable("risk.jobs").build();
    }

    @Bean
    Binding riskBinding(Queue riskJobsQueue, DirectExchange riskExchange) {
        return BindingBuilder.bind(riskJobsQueue)
                .to(riskExchange)
                .with("risk.run");
    }
}
```

The producer can submit jobs one by one:

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
class RiskJobPublisher {
    private final RabbitTemplate rabbitTemplate;

    RiskJobPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void submit(String jobId) {
        rabbitTemplate.convertAndSend("risk.x", "risk.run", jobId);
    }
}
```

**Note:** durable queues, persistent messages, publisher confirms, and handling unroutable returns are distinct mechanisms. In production, align them with your message redelivery contract.

### 4.2. Fixing Consumer Count and Lowering Prefetch

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class LimitedRiskListenerConfig {

    @Bean("limitedRiskListenerFactory")
    SimpleRabbitListenerContainerFactory limitedRiskListenerFactory(
            ConnectionFactory connectionFactory) {

        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);

        // Keep fixed at 2 consumers/replica.
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);

        // Cap unacked deliveries held by each consumer.
        factory.setPrefetchCount(2);

        // Synchronous method: Spring ACKs after successful completion.
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return factory;
    }
}
```

With `concurrentConsumers=2` and `prefetch=2`, one replica holds at most ~**4 unacked deliveries** across two consumers when no additional QoS/consumer config alters the scope. **Only ~2 synchronous invocations** of this listener run simultaneously; the other two deliveries wait buffered. Do not treat `2×2=4` as the number of concurrent API calls.

When `maxConcurrentConsumers` is set higher, `SimpleMessageListenerContainer` can scale consumers under load; to protect downstream with a **hard** cap, set min=max or add a bulkhead. For `DirectMessageListenerContainer`, the analogous setting is `consumersPerQueue`; total consumers depend on queue count and replicas, so never copy SMLC properties blindly onto DMLC.

You can configure globally via Spring Boot properties `spring.rabbitmq.listener.simple.concurrency`, `max-concurrency`, and `prefetch` **if using the default Boot-configured factory**. Since this example defines a **custom factory**, configure those properties directly as shown. If `@RabbitListener(concurrency = "...")` is set, it overrides the factory's concurrency setting.

**Why not leave prefetch at default?** Spring AMQP sets a fairly high default prefetch in common versions. For large payloads, slow downstream dependencies, or fairer distribution across replicas, a small prefetch (try 1–4) is usually more predictable. Still, `prefetch=1` can throttle throughput when ack round-trips are long; measure instead of assuming every higher prefetch is bad.

### 4.3. DataSource and Connection Timeout

Example `application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://postgres:5432/app
    username: app
    password: change-me
    hikari:
      maximum-pool-size: 10
      connection-timeout: 2000
```

These are sample credentials for practice only; in production manage secrets securely. `maximum-pool-size=10` limits **connections per pool/replica**, and web requests or other background jobs sharing the pool also consume slots. `connection-timeout=2000` causes threads to fail after waiting ~2 seconds for a connection rather than "opening extra connections past the limit."

Size the DB pool and listener concurrency together. If each job holds a DB connection across a slow HTTP call, the pool can exhaust quickly even with few consumers. Therefore, **never hold a DB transaction open across an HTTP call**.

### 4.4. Listener Calls the API Before Writing the Result

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class RiskJobListener {
    private final RiskApiClient apiClient;
    private final RiskResultRepository repository;

    RiskJobListener(RiskApiClient apiClient, RiskResultRepository repository) {
        this.apiClient = apiClient;
        this.repository = repository;
    }

    @RabbitListener(
            queues = "risk.jobs",
            containerFactory = "limitedRiskListenerFactory")
    public void handle(String jobId) {
        if (jobId == null || jobId.isBlank()) {
            throw new AmqpRejectAndDontRequeueException("Missing job ID");
        }

        // Do not wrap this HTTP call inside a DB transaction.
        RiskAssessment assessment = apiClient.fetch(jobId);

        // Atomic DB write, completing before listener returns.
        repository.saveOnce(jobId, assessment.verdict());
    }
}
```

The HTTP client can use `RestClient` (Spring Framework 6.1+, included in Spring Boot 3.2+):

```java
import java.util.Objects;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

record RiskAssessment(String verdict) {}

@Component
class RiskApiClient {
    private final RestClient client;

    RiskApiClient(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("http://risk-api:8080")
                .build();
    }

    RiskAssessment fetch(String jobId) {
        RiskAssessment result = client.get()
                .uri("/assessments/{id}", jobId)
                .retrieve()
                .body(RiskAssessment.class);
        return Objects.requireNonNull(result, "Missing risk response");
    }
}
```

In real applications, configure **connection timeouts, response/read timeouts, HTTP connection pools, and concurrent connection/request limits** appropriate for the chosen HTTP client. If the API has endpoints with distinct quotas, avoid an arbitrary blanket limit.

### 4.5. Idempotently Persisting the Result

Create the PostgreSQL table:

```sql
CREATE TABLE risk_results (
    job_id TEXT PRIMARY KEY,
    verdict TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

DB repository service:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
class RiskResultRepository {
    private final JdbcTemplate jdbc;

    RiskResultRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void saveOnce(String jobId, String verdict) {
        jdbc.update("""
                INSERT INTO risk_results(job_id, verdict)
                VALUES (?, ?)
                ON CONFLICT (job_id) DO NOTHING
                """, jobId, verdict);
    }
}
```

This example handles **a side-effect-free API GET** and one DB record keyed by `jobId`. The unique key prevents duplicate inserts if the message redelivers after commit but before ack. If the same `jobId` can legitimately receive a newer verdict, never use `ON CONFLICT DO NOTHING` unconditionally; define events/versions and explicit update rules.

**Cost note:** the GET may be called again before the DB detects a duplicate. You can optimize by checking existing state before calling the API, while **unique constraints and transactions** remain the final barrier against races across replicas. For side-effecting APIs (`POST` charging payment, creating orders), pass a **stable idempotency key** so the target API deduplicates; a local DB transaction does not cover HTTP side effects.

## 5. Handling Downstream Overload

Limiting listener concurrency is a start, yet the API can still saturate when other background jobs share it or autoscaling raises replica counts.

### 5.1. Bulkheads, Semaphores, and Limit Scope

A **bulkhead** pattern caps concurrent calls to a resource. The pure-Java snippet below enforces 3 permits per instance:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class ApiBulkhead {
    private final Semaphore permits = new Semaphore(3, true);

    <T> T call(Callable<T> operation) throws Exception {
        if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new DownstreamBusyException("API concurrency limit reached");
        }
        try {
            return operation.call();
        } finally {
            permits.release();
        }
    }
}

class DownstreamBusyException extends RuntimeException {
    DownstreamBusyException(String message) { super(message); }
}
```

In a synchronous listener, you can invoke `bulkhead.call(() -> apiClient.fetch(jobId))` and release the permit when the HTTP call ends, even on error. Remember this is a **single-JVM semaphore**:

- Three replicas with 3 permits each → up to 9 concurrent requests.
- If other services share the same API, a local semaphore **has no visibility** into their requests.
- When replicas scale or async jobs fan out, the aggregate limit shifts.
- For strict system-wide thresholds, use a **centralized quota/rate limiter/bulkhead or gateway enforcement**, paired with appropriate error handling and reliability. Distributed semaphores must handle leases, crashes, and expirations carefully.

**Never handle permit exhaustion with a hot loop.** Throwing immediately into a container that defaults to requeue floods an already overloaded API with retry storms. Use **bounded retries with backoff or delayed retry queues**, plus a DLQ for unrecoverable errors.

### 5.2. Classifying Errors

| Scenario | Appropriate Response |
| --- | --- |
| Malformed payload, missing `jobId` | Reject without requeue; send to DLQ for investigation |
| API returns 429 with `Retry-After` | Respect retry timing; use limiter/backoff/delayed retry |
| API returns 503 or brief timeout | Bounded retry, jitter, and circuit breaker; avoid parking too many consumers sleeping long |
| HikariCP out of connections | Lower concurrency, inspect pending pool, shorten transaction hold times; backoff retry if transient |
| Same job already committed to DB | Detect idempotently and ack duplicate; skip side effects |
| Sustained API outage or permanently bad payload | Route to DLQ or investigation workflow; never requeue infinitely |

With `AcknowledgeMode.AUTO`, returning normally from a synchronous listener triggers an ack. Throwing an exception invokes the container's reject/nack policy; many errors default to requeue. You can attach a Spring Retry interceptor with `RejectAndDontRequeueRecoverer` to cap attempts before dead-lettering, tailoring counts and backoff to **error class** and SLA. In-listener retries occupy the busy consumer while waiting; for long delays, a **delayed retry queue** is usually more suitable.

### 5.3. Be Careful With Transactions and ACKs

A DB + API + RabbitMQ workflow **is not automatically a distributed transaction**. The example above keeps the DB transaction short and commits before the listener returns; if the ack is lost, the broker can redeliver, requiring idempotency. If an operation mutates multiple independent resources, consider a transactional outbox, idempotency keys at target services, and reconciliation.

Semantics:

- **Publisher confirm:** broker confirms the publisher delivered into the broker under confirm semantics; does not prove business success.
- **Consumer ack:** broker is told the delivery was handled; does not replace a database commit.
- **Prefetch:** unacked deliveries permitted in flight; not a retry or rate-limiting mechanism.
- **Dead-letter:** configured path for rejected/expired messages; does not appear automatically just by enabling `MANUAL` or `AUTO`.

## 6. Async Listeners: Consumer Concurrency May No Longer Bound Work

Pay close attention to this pattern:

```java
@RabbitListener(queues = "risk.jobs")
public void handle(String jobId) {
    executor.submit(() -> callDownstream(jobId));
    // Method returns immediately; synchronous container may ack too early.
}
```

**This pattern is unsafe** when downstream work must finish before acking: the listener returns while the API call is still running, losing visibility into async failures. Active tasks in the executor can also vastly exceed consumer count.

On Spring AMQP versions supporting async return types, return `CompletableFuture<?>` or `Mono<?>` directly so Spring acks/nacks upon completion. Where auto-detection applies, ack mode is switched to `MANUAL` for that async method. Even so:

- **Container concurrency only limits receiving threads**, not necessarily running async tasks, since the listener can return a future very quickly.
- While an async result is incomplete, the delivery typically stays **unacked**. Prefetch caps unacked deliveries, yet a large prefetch still permits many concurrent API tasks.
- You must configure a **bounded executor**, hold bulkhead permits **until the future completes**, and handle timeouts, cancellation, and rejected tasks.
- Never ack manually from another thread if Spring is managing async ack/nack; avoid double acks and wrong-channel errors.

Conceptual pattern for holding a permit:

```text
acquire permit
    |
    +-- submit async task ---- completion success/failure
                                |
                                +-- release permit in finally/whenComplete
                                |
                                +-- Spring manages ACK/NACK for async result
```

A semaphore wrapped only around `executor.submit()` and released right away is **wrong**, because it throttles submission microseconds rather than running requests. When the executor saturates, `RejectedExecutionException` must become a failed async result under Spring AMQP's contract, paired with delayed retry—never drop messages or swallow exceptions.

## 7. Trade-offs With Processing Order

Raising consumers from 1 to 2 parallelizes independent jobs, yet **no longer guarantees completion in queue order**. Message A may enter consumer 1 first; message B enters consumer 2 later, yet B finishes before A due to API or DB latency.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ queue
    participant C1 as Consumer 1
    participant C2 as Consumer 2
    participant DB as Database
    Q->>C1: Account-7 version 10
    Q->>C2: Account-7 version 11
    C2->>DB: Update version 11 (fast)
    C1->>DB: Update version 10 (late)
    Note over DB: Risk of overwriting newer data with older version
```

When data requires ordering by `accountId`/`orderId`, common approaches are:

1. **Design updates with version/CAS or optimistic locking**, applying events only when version rules pass; handle missing versions via reconciliation.
2. **Partition by business key** across a stable set of shard queues, processing each shard sequentially when needed. Same key goes to the same shard; different keys run concurrently.
3. **Restrict a queue to one active consumer** when queue-level serialization is required. RabbitMQ supports Single Active Consumer for compatible setups, though retries, requeues, priority, and multiple producers still apply: "one consumer" does not solve every business ordering case on its own.
4. **Idempotency and business locking** so redeliveries never duplicate effects, even under high concurrency.

Using `prefetch=1` alone while multiple consumers read the same queue still allows consumers to process adjacent messages **concurrently**. Low prefetch bounds queued unacked deliveries; **it does not serialize the entire queue**.

## 8. Observing Resource Pressure and Identifying Bottlenecks

### 8.1. Minimum Metric Set

| Component | Metric / Signal | Interpretation |
| --- | --- | --- |
| RabbitMQ | `messages_ready`, `messages_unacknowledged` | Growing ready: backlog; high unacked: deliveries held unacked |
| RabbitMQ | Deliver/ack/redelivery rate, consumer capacity | Steady ack progress or redelivery loops? |
| Spring AMQP | Active consumers, processing duration p50/p95/p99, failures | Are listener limits respected; is downstream stretching duration? |
| HikariCP | Active, idle, pending, max, connection timeout | High pending or active pinned at max: pool is the bottleneck |
| PostgreSQL | Active sessions, lock waits, slow queries, CPU/IOPS | Even with free connections, DB can be saturated |
| HTTP API | In-flight requests, p95/p99, 429/503, timeouts, QPS | Separate concurrency limits, rate limits, and service errors |
| JVM | Threads, heap, allocation, GC pauses, executor queue depth | Is high prefetch/task queueing pushing contention into RAM? |
| Business | Unique completed jobs/s, queue age p95/p99, DLQ | Real business throughput and wait SLA, not raw attempt counts |

With Spring Boot Actuator/Micrometer, pools often expose metrics like `hikaricp.connections.active`, `hikaricp.connections.pending`, and `hikaricp.connections.max`, depending on version and registry. Verify exact emitted metric names before authoring alerts.

**Classic symptom of over-configured concurrency:** completed jobs/s flatlines or drops, HTTP 429/503 spikes, Hikari pending and p99 surge, retries climb, and DB/API saturate. When this happens, **reduce concurrency** and optimize downstream rather than raising it further.

### 8.2. Load-Test Matrix

Keep payload, test window, and input load constant, changing **one variable per run**:

| Run | Replicas | Consumers/Replica | Prefetch | What to Test |
| --- | ---: | ---: | ---: | --- |
| A | 3 | 1 | 1 | Safe baseline, minimal in-flight |
| B | 3 | 2 | 1 | Raise concurrency within budget |
| C | 3 | 2 | 2 | Test prefetch benefit |
| D | 3 | 3 | 2 | Approach API budget |
| E | 3 | 4 | 2 | Controlled overload test in staging |
| F | 6 | 2 | 2 | Observe autoscaling impact on cluster-wide limit |

Capture at least:

- **Completed business throughput** (unique successes/s), not merely publisher sends or delivery attempts.
- **End-to-end latency** from publish to DB commit completion, p95/p99; queue wait duration.
- **Connection/API utilization**: Hikari active/pending, API in-flight/QPS/429, and database load.
- **Retry/redeliver/DLQ counts**, queue depth, heap/GC, and backlog drain time.
- **Fixed-load runs** and capacity-finding runs within SLO bounds. A run achieving peak throughput while violating p99 or error budgets is a failed configuration.

### 8.3. Controlling Limits When Replica Count Changes

Queue-length consumer autoscaling is helpful, yet if each replica runs 4 consumers, scaling from 3 to 8 replicas jumps theoretical synchronous work from 12 to 32. If system-wide API quota allows only 12 in-flight requests, **HPA can amplify overload**.

Control mechanisms:

- Constrain `maxReplicas × consumersPerReplica` to the tightest budget when downstream lacks centralized throttling.
- When scaling replicas for HA/CPU, **reduce consumers per replica** or enforce distributed/global quotas to stay in budget.
- For mixed job types, use separate queues/listener containers with separate bounds so heavy jobs do not starve critical ones.
- Alert when Hikari pending, HTTP 429, API in-flight, or queue age cross thresholds instead of watching queue depth alone.
- If backlog persists while downstream is saturated, scale downstream capacity, reduce per-job cost, or adjust SLAs; adding more consumers cannot bypass physical limits.

## 9. Common Configuration Mistakes

**Confusing `prefetch` with concurrency.** `prefetch=50` does not run 50 listeners concurrently, though it can buffer many unacked deliveries in RAM. Conversely, `prefetch=1` does not prevent 30 consumers from running in parallel.

**Looking only at one pod's DB connection count.** Hikari pools are per-process; other replicas and services open connections to the same DB.

**Equating in-flight limit with requests/s quota.** A fast API can exceed its rate limit even with very low concurrent in-flight requests.

**Holding DB transactions open while waiting on HTTP.** This pins connections and locks unnecessarily. Move HTTP outside transactions when domain rules allow; use idempotency, outboxes, or sagas to coordinate side effects.

**Unbounded executors.** `@Async` or `CompletableFuture` can make listeners return early; real thread/task counts exceed consumer bounds and `void` methods ack prematurely.

**Hot requeues on API 429/503.** RabbitMQ redelivers immediately, hammering downstream harder. Use backoff/jitter, delayed retries, and DLQs.

**Ignoring replica multiplication under autoscaling.** `concurrency=4` on 1 pod is not `concurrency=4` on 10 pods.

**Raising concurrency when ordering is required.** Multiple consumers handling the same business key can finish out of order; use partitioning/versioning/locking instead.

**Measuring received messages instead of completed work.** A system may pull thousands of messages/s while most stall on DB locks or retries. The real metric is business success and SLA.

## 10. Checklist for Choosing Safe Limits

Before deploying Spring AMQP consumers to production:

1. **Identify the bottleneck:** DB connections, locks/CPU/IOPS, API in-flight, API QPS, HTTP connections, worker threads, or memory?
2. **Measure real budgets** and subtract load from other services, jobs, and users. Sum across **all replicas**.
3. For **synchronous** listeners, start with small `concurrentConsumers=maxConcurrentConsumers`, moderate `prefetch`, and monitor queue/unacked counts.
4. For **async** listeners, bound with a finite executor + bulkhead, tie ack/nack to async completion, and handle fan-out and rejected tasks.
5. Design **timeouts, rate limiters, bounded retry/backoff, DLQ, and idempotency**; prevent transient errors from creating infinite requeues.
6. Keep DB transactions short; avoid holding DB connections across API calls wherever possible.
7. Verify per-business-key ordering: if required, use partitioning/versioning/CAS and handle redeliveries.
8. Monitor completion throughput, queue age, Hikari pending, API 429/503, p99, heap/GC, and DLQ under both steady and burst traffic.
9. Bound autoscaling to downstream budgets or enforce tested cluster-wide quotas.
10. Re-measure whenever replica counts, pool sizes, API quotas, client versions, processing times, or message profiles change.

**Conclusion:** RabbitMQ absorbs backlog; Spring AMQP paces consumption. **Consumer concurrency is derived from real downstream DB/API capacity**, while prefetch tunes unacked deliveries in flight. Combining per-replica budgeting, bulkheads/rate limiters, proper acknowledgements, bounded retries, idempotency, and observability produces a stable async pipeline even during traffic spikes.

## References

- [Spring AMQP Reference — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers`, dynamic scaling, DMLC `consumersPerQueue`.
- [Spring AMQP Reference — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `prefetchCount`, `acknowledgeMode`, `batchSize`, and container limits.
- [Spring AMQP Reference — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): prefetch limits and when to reduce prefetch for large, slow, or ordered messages.
- [Spring AMQP Reference — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html): ack/nack tied to `CompletableFuture` or `Mono` completion.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): per-consumer QoS/prefetch scope and unacked windows.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack/nack, publisher confirmations, and redelivery.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): `maximumPoolSize`, `connectionTimeout`, and connection pool sizing principles.
