# Worker Concurrency and Resource Pools in Spring Batch

## Lesson Objectives

When scaling Spring Batch, a common instinct is to crank up worker counts: from 2 to 8 threads, adding JVMs/pods, raising message consumers, or bumping the partition manager's `gridSize`. Yet **more workers do not equal higher throughput**. If workers all contend for JDBC connections, fight over a hot database row, or exceed an HTTP API's quota, raising concurrency can actually slow the job down and trigger retries, rollbacks, and data errors.

The lesson **“Worker Concurrency and Resource Pools”** belongs to the **Worker Design** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed models—while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating within real resource constraints.

Here, **worker concurrency** refers to the amount of work actively progressing in parallel; **resource pools** are the mechanisms that cap and reuse JDBC/HTTP connections, threads, message consumers, sessions, buffers, and expensive resources. Both must be designed **together**.

After this lesson, you will be able to:

- Distinguish worker JVMs, partitions, StepExecutions, chunk threads, broker consumers, and in-flight requests.
- Read concurrency topology and identify where queuing or resource contention occurs.
- Calculate **cluster-wide** JDBC connection ceilings, including the manager and headroom.
- Configure bounded local partition executors, worker listeners, and resource pools.
- Evaluate chunk size, prefetch, queue capacity, API rate limits, and backpressure.
- Audit thread safety of readers/processors/writers and SDKs shared across workers.
- Analyze retry storms, duplicate deliveries, shutdown, restarts, and idempotency.
- Run controlled benchmarks and choose concurrency based on SLA, **useful** throughput, and data correctness.

## 1. A “Worker” Is Not Always a Single Thread

A distributed Batch system has multiple execution layers:

| Unit | Role | Common Misconception |
| --- | --- | --- |
| **Worker JVM/pod** | A process running the worker application | One JVM can process multiple work items concurrently |
| **Consumer** | Pulls messages from a broker | Prefetch may buffer many messages without processing them concurrently |
| **Handler invocation** | Single chunk/request execution | May run synchronously or dispatch further via an executor |
| **Worker StepExecution** | One partition running the worker step | May use one or multiple chunk threads |
| **Chunk thread** | Thread executing chunks inside a StepExecution | Distinct from the partition coordination thread |
| **Partition** | Input slice created by the Partitioner | Not necessarily running; may be waiting on an executor |
| **In-flight request** | Dispatched but lacking a final outcome | May still sit in the broker or wait on the DB |
| **JDBC/HTTP connection** | Handle accessing downstream systems | Does not map 1:1 to workers |

For example, a cluster of **4 worker JVMs**, each with **3 consumer threads**, can have around 12 concurrent request handlers if each consumer runs handlers synchronously with no other limit. If the handler spawns four async tasks, internal concurrency can exceed 12. If the DB grants only six connections, 12 requests cannot commit simultaneously.

**Rule:** never infer pipeline-wide parallelism from a single `concurrency` property.

## 2. Map of Queues and Resource Pools

~~~mermaid
flowchart LR
    M["Manager / PartitionHandler"] --> Q[["Request broker"]]
    Q --> C["Consumer concurrency"]
    C --> E["Worker handler/executor"]
    E --> CPU["CPU quota"]
    E --> DBP["JDBC connection pool"]
    E --> HTTP["HTTP client pool"]
    E --> MEM["Heap / chunk buffers"]
    DBP --> DB[("Source/target DB")]
    HTTP --> API[["External API"]]
    E -. "reply" .-> Q
~~~

A chunk may wait sequentially at:

1. Manager: read/built, waiting for permission to dispatch.
2. Broker: queued in a queue/topic, not yet pulled by a consumer.
3. Consumer: prefetched/unacked, handler not yet running.
4. Executor: task queued inside the worker's thread pool.
5. Connection pool: handler waiting for a JDBC or HTTP connection.
6. Database: connection acquired, SQL waiting on I/O or locks.
7. Reply path: worker finished, reply not yet delivered to manager.

Adding consumers can shrink broker backlogs while growing **executor queues or JDBC pending waits**. That merely shifts the waiting point from one tier to another without increasing completed items.

### A Quick Diagnostic Snapshot

Suppose 40 requests are in flight:

~~~text
18 sitting in broker/consumer buffers
10 queued inside executor
 8 waiting for a connection
 4 actively querying the DB
~~~

These numbers are illustrative. Having 40 in flight **does not mean 40 requests are using CPU or committing to the DB**. Before adding workers, see where requests are actually waiting.

## 3. Concurrency, Parallelism, and In-Flight

- **Concurrency:** number of work units logically in progress simultaneously, including those waiting on I/O.
- **Parallelism:** number of units truly executing at the exact same instant on compute resources.
- **In-flight:** requests dispatched without a protocol-final outcome yet.
- **Capacity:** volume of useful work a system can complete per unit time.
- **Saturation:** point where adding load increases wait/latency while useful throughput barely grows or drops.

For instance, a process with 8 threads on 2 vCPUs may run eight handlers concurrently, yet at most roughly two CPU-bound threads can actively execute on CPU at once under that quota. For I/O-bound work, concurrency exceeding CPU cores can help—provided downstream systems still have capacity.

Always state **units explicitly**: items/s, chunks/s, partitions/s, requests/s, or transactions/s. A chunk can contain 100 or 1,000 items; never compare chunks/s directly against items/s.

## 4. Resource Budgeting Before Adding Workers

| Resource | Limit to Check | Consequence When Exceeded |
| --- | --- | --- |
| CPU / vCPU quota | Cores and CPU throttling | Context switching, latency/CPU saturation |
| JVM heap | `-Xmx`, pod memory limit, GC | `OutOfMemoryError`, GC pauses |
| JDBC pool | Max connections, acquire timeout | Handler pending queues, timeouts |
| DB server | Connection cap, CPU, IOPS, locks, WAL | Slow queries, deadlocks, rollbacks |
| HTTP pool | Connections per host/route, acquire timeout | Client pending queues, network timeouts |
| API quota | QPS, concurrent requests, token bucket | HTTP 429s, retry storms |
| Broker | Consumers, prefetch, unacked, lag, channels | Backlogs, redeliveries, memory pressure |
| Executor | Core/max threads, queue capacity | Task rejections, bloated queues |
| File descriptors | Open files/sockets | Unable to allocate handles |
| JobRepository | Metadata DB latency and connections | Slow checkpoints/partition dispatch |
| External SDK | Session/object pools and concurrency contract | Races, internal locks, state leaks |

Never size pools aiming to “max out” every resource. Pools serve as caps and reuse mechanisms; optimal sizing depends on **resource hold duration** and downstream capacity.

## 5. Measuring a Baseline to Pinpoint Bottlenecks

Before tuning, run a representative workload with **1–2 workers** against a stable data snapshot. Measure each stage:

| Metric | Purpose |
| --- | --- |
| Read/processor/write throughput | Pinpoint slow stages |
| CPU, GC, allocation | Spot CPU/memory bottlenecks |
| JDBC active/idle/pending/acquire wait | Detect pool congestion |
| SQL p95, rows scanned, DB I/O/locks | Distinguish undersized pools from overloaded DBs |
| HTTP p95, pool pending, 429/5xx | Detect API saturation |
| Broker queue age/unacked/redelivery | Detect workers falling behind |
| Chunk latency, commit/rollback | Track transactions and errors |
| Business reconciliation | Verify data correctness after parallelizing |

Simple upper bound for a 1-input-to-1-output pipeline:

\[
R_{\mathrm{job}}
\le \min(R_{\mathrm{read}},R_{\mathrm{process}},
         R_{\mathrm{write}},R_{\mathrm{transport}})
\]

If the processor filters or fans out records, normalize all rates to the same unit. When the manager reader delivers at most 5,000 items/s, adding 20 workers cannot surpass that ceiling.

**Never reason “worker CPU is low → add threads.”** Low CPU often means threads are blocked waiting on connections, locks, or API quotas.

## 6. Sizing CPU-Bound vs. I/O-Bound Workloads

**CPU-bound** workloads include complex parsing, encryption, heavy math normalization, compression, and large in-memory transforms. Adding runnable threads far beyond CPU cores on a CPU-bound host creates context-switching and GC overhead instead of useful work.

**I/O-bound** workloads include JDBC, HTTP APIs, object storage, filesystems, and brokers. Other threads can run while one waits on I/O, provided the DB or API still has headroom.

An initial heuristic:

\[
N_{\mathrm{threads}}
\approx N_{\mathrm{CPU}}
\left(1+\frac{W}{C}\right)
\]

Where `W` is wait time and `C` is CPU time. With 4 vCPUs, 10 ms CPU time, and 30 ms I/O wait per item, the heuristic yields `4(1+30/10)=16` threads.

**This is not a target to deploy blindly.** If the DB handles at most 8 concurrent queries effectively, 16 handlers will spike pool wait times. Step through 4 → 8 → 12 → 16 under identical conditions and pick the best useful-throughput/cost sweet spot.

### Note on Virtual Threads

Virtual threads reduce thread overhead during I/O waits on supported Java runtimes, yet **they do not manufacture DB connections, CPU cores, or API quotas**. Using them with Spring Batch/Integration and external SDKs requires testing context propagation, pinning/blocking, transaction/thread-local lifecycles, and downstream caps. Never swap threading models merely to avoid sizing resource pools.

## 7. Calculating the Cluster-Wide JDBC Connection Budget

Given `P` worker JVMs, each configured with HikariCP `maximumPoolSize=C`, the worker-side configuration ceiling is:

\[
C_{\mathrm{workers,max}}=P\times C
\]

This is **not the number of permanently open connections**, but the peak possible under heavy load. Total usage must also budget for the manager, `JobRepository`, and other applications.

For example, suppose PostgreSQL allows **160 connections**, reserving 35 for other services and headroom:

\[
C_{\mathrm{batch,budget}}=160-35=125
\]

With eight worker JVMs at max 12 connections each:

\[
C_{\mathrm{workers,max}}=8\times12=96
\]

That leaves at most 29 for manager/metadata and other batch pools in this budget. If autoscaling raises workers to 12 JVMs keeping pool size 12:

\[
C_{\mathrm{workers,max}}=12\times12=144
\]

Workers alone exceed the 125-connection budget.

### General Formula

\[
\sum_{\mathrm{pools\ to\ DB}} C_{\mathrm{pool,max}}
+C_{\mathrm{other}}
+C_{\mathrm{reserve}}
\le C_{\mathrm{DB,allowed}}
\]

Sum over **actual distinct pools**—do not double-count if `JobRepository` and the writer share the same `DataSource`. If multiple `DataSource`s point to the same DB, sum all of them.

### Relationship to Worker Concurrency

There is no universal `pool size = thread count` rule:

- A chunk may acquire a connection per transaction.
- A cursor reader may hold its own connection over a long span.
- `JobRepository` may need connections during metadata updates.
- Handlers might wait on HTTP before releasing a DB connection.
- CPU-only workers may hold no DB connections during processing.

**Measure active/pending connections and hold durations**, then size pools to the workload rather than copying consumer counts.

## 8. Spring Boot Example: Bounding HikariCP

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/batch
    username: DB_USER_FROM_SECRET
    password: DB_PASSWORD_FROM_SECRET
    hikari:
      maximum-pool-size: 10
      minimum-idle: 2
      connection-timeout: 10000
      max-lifetime: 1800000
~~~

This is an **illustrative configuration**, not universal optimal tuning. Values ending in `FROM_SECRET` are placeholders indicating secret injection—never commit real secrets to a repository.

- `maximum-pool-size`: upper limit of connections in the pool.
- `minimum-idle`: target minimum idle connections per pool policy.
- `connection-timeout`: max wait milliseconds to borrow a connection before failing.
- `max-lifetime`: expected max lifetime of a connection; align with infrastructure limits.

### Questions Before Increasing Pool Size

1. Does the DB have spare CPU/I/O, or is it already saturated?
2. Do query plans and indexes match the partition ranges?
3. Are there slow transactions or prolonged lock waits?
4. Is a cursor reader holding connections open indefinitely?
5. Are connections leaking after exceptions or retries?
6. Do other processes share the DB without an explicit budget?
7. When replicas autoscale up, what does total `maximum-pool-size` become?

If the DB is already saturated, enlarging pools can make queries slower. Fix SQL, chunk transactions, hot rows, and concurrency first.

## 9. How Readers and Writers Affect Connection Hold Times

| Component | Behavior to Examine |
| --- | --- |
| `JdbcCursorItemReader` | Can hold a cursor/connection across multiple chunks; profile per driver and TX setup |
| `JdbcPagingItemReader` | Queries page by page; needs a unique sort key and stable data for restarts |
| `JdbcBatchItemWriter` | Writes batches per transaction; watch commit cost, locks, and batch size |
| Spring Batch `JobRepository` | Persists executions/checkpoints; can contend on DB/pools |
| JPA/Hibernate | Mutable session/persistence context is normally unsafe to share across threads |
| Custom SDKs | May retain connections in singleton fields outside proper lifecycles |

A `JdbcCursorItemReader` holding a cursor open for tens of minutes ties up a DB resource for the entire `StepExecution`, even while the worker performs CPU work. Increasing partition counts increases open cursors proportionally.

### Anti-Pattern: Holding a Transaction Open While Waiting on HTTP

~~~text
BEGIN DB transaction
  → update several rows
  → call HTTP API, wait 20 seconds
  → update more rows
COMMIT
~~~

Holding transactions/locks across HTTP waits rapidly exhausts pools under multi-worker concurrency. Keep transaction boundaries short where business rules allow, or use outbox/idempotency to decouple external side effects from local DB transactions recoverably.

Never blindly move an API call outside the transaction while ignoring duplicate risks: two separate systems still do not commit atomically together.

## 10. Scope and Thread Safety When Multiple Workers Run Concurrently

A Spring singleton means **one bean per ApplicationContext**, not thread-safe by default. Within one JVM, concurrent partitions or chunk requests can hit the same singleton processor, writer, or SDK.

**`@StepScope` binds to `StepExecution`, not to chunk threads.** This distinction matters across models:

| Model | Concurrency Unit | State-Sharing Risk |
| --- | --- | --- |
| Multi-threaded step | Multiple chunk threads in one `StepExecution` | `@StepScope` reader/processor/writer can share the same target instance |
| Parallel steps | `StepExecution`s of separate flows | Singleton SDKs/services still share the JVM |
| Local partitioning | Multiple worker `StepExecution`s in one JVM | Scoped readers isolate partitions; `DataSource` and singletons remain shared |
| Remote partitioning | Multiple worker `StepExecution`s across one or more JVMs | Singletons shared per JVM; DB shared cluster-wide |
| Remote chunking | Multiple chunk messages/handlers | Shared processor/writer singletons in worker JVM if configured as singletons |

### Common Thread-Safety Bug

~~~java
@Service
public class UnsafeEncoder {
    private final StringBuilder shared = new StringBuilder();

    public String encode(long id, String value) {
        shared.setLength(0);
        shared.append(id).append('|').append(value);
        return shared.toString();
    }
}
~~~

Multiple threads sharing `shared` corrupt each other's output. Increasing the JDBC pool or putting `@StepScope` on a processor that injects singleton `UnsafeEncoder` **does not fix the race**.

Replace with stateless logic, instances scoped to actual concurrency, or properly designed synchronization/object pooling. Because synchronization can become a bottleneck, re-measure throughput after fixing.

## 11. Local Partitioning: Concurrency Across StepExecutions

In local partitioning, the manager splits input into partitions and dispatches worker `StepExecution`s via a `TaskExecutor` inside the same JVM.

~~~mermaid
flowchart TB
    M["Partition manager"] --> A["StepExecution A"]
    M --> B["StepExecution B"]
    M --> C["StepExecution C"]
    A --> R1["Reader @StepScope A"]
    B --> R2["Reader @StepScope B"]
    C --> R3["Reader @StepScope C"]
    R1 --> P["Shared DataSource pool"]
    R2 --> P
    R3 --> P
    P --> DB[("Shared DB")]
~~~

When each worker step processes chunks sequentially, stateful readers stay cleanly isolated per `StepExecution`. Yet all of them still contend for the connection pool and DB.

**Grid size is not thread count.** A `Partitioner` might create 20 partitions while the executor allows only 4 to run concurrently; the rest wait. A single partition may also use 1 or more chunk threads if internal multi-threading is enabled on the worker step.

If the worker step is already stateful, prefer scaling concurrency at the **independent partition** level before adding multi-threading inside each partition. That makes proving checkpoint safety and disjointness much simpler.

## 12. Java: Bounded TaskExecutor for Local Partitioning

Spring Batch 5.x, Java 17 example. Assumes `ordersPartitioner`, `ordersWorkerStep`, and `JobRepository` are properly configured.

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class LocalPartitionWorkerConfig {

    @Bean
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(12);
        executor.setThreadNamePrefix("partition-worker-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(60);
        executor.initialize();
        return executor;
    }

    @Bean
    public Step ordersManagerStep(
            JobRepository jobRepository,
            @Qualifier("ordersPartitioner")
                    Partitioner partitioner,
            @Qualifier("ordersWorkerStep")
                    Step workerStep,
            @Qualifier("partitionExecutor")
                    TaskExecutor executor) {

        return new StepBuilder("ordersManagerStep", jobRepository)
                .partitioner("ordersWorkerStep", partitioner)
                .step(workerStep)
                .gridSize(12)
                .taskExecutor(executor)
                .build();
    }
}
~~~

### Interpreting These Limits Correctly

- The executor runs **at most 4 threads executing tasks managed by this bean**.
- `queueCapacity(12)` bounds how many tasks can wait in the executor queue—**not 12 actively running tasks**.
- `gridSize(12)` is a hint passed to the `Partitioner`/handler, not a guarantee of exactly 12 partitions.
- `awaitTerminationSeconds(60)` is a shutdown grace wait, not a guarantee every worker finishes transactions within 60 seconds.
- If the `Partitioner` emits more tasks than executor threads + queue capacity and the handler submits them too quickly, task rejection can occur; test rejection and backpressure behavior.

**Not a standalone program:** you still need the worker step, partitioner, job, and infrastructure beans. The code illustrates architectural wiring without claiming a complete build.

### Two Layers of Concurrency Multiply Resource Demand

If 4 partitions run concurrently and each worker `StepExecution` also spawns 8 chunk threads, potential chunk threads multiply far beyond expectations. Never assume `gridSize=4` means a DB pool of size 4 is guaranteed sufficient.

## 13. Remote Partitioning: Partition Count Differs from Worker Process Count

In remote partitioning, the manager creates `StepExecution`s and `ExecutionContext`s and dispatches execution requests over middleware; workers fetch metadata and read partition inputs themselves.

~~~mermaid
flowchart LR
    M["Manager + Partitioner"] --> Q[["Request broker"]]
    Q --> A["Worker JVM A: 2 StepExecutions"]
    Q --> B["Worker JVM B: 2 StepExecutions"]
    Q --> C["Worker JVM C: 2 StepExecutions"]
    A --> DB[("Source/target DB")]
    B --> DB
    C --> DB
    J[("JobRepository")] --- M
    J --- A
    J --- B
    J --- C
~~~

If the manager creates 80 partitions and three JVMs each handle two concurrent `StepExecution`s, around **6 partitions** run actively at once depending on listeners, handlers, executors, and sibling work.

**Distinguish clearly:**

1. Total defined partitions.
2. Requests queued in the broker.
3. Concurrent worker `StepExecution`s per JVM.
4. Chunk threads inside each `StepExecution` (if any).
5. Resource pools in each JVM and the shared DB.

### Restart Requirements

Partition names and `ExecutionContext`s must stay stable for the same logical job; never generate random IDs or ranges on restart. When the manager times out, old workers **may still be running**: never re-dispatch the same `StepExecution` to another worker without reconciling state and enforcing an ownership policy.

## 14. Remote Chunking: Consumer Concurrency and In-Flight Chunks

Remote chunking differs from remote partitioning: **the manager reads and builds chunks**, and workers receive chunks from a broker to process/write and reply.

~~~mermaid
flowchart LR
    M["Manager reader/chunk"] --> B[["Request broker"]]
    B --> C["Consumer threads"]
    C --> H["Worker handler"]
    H --> DB[("DB/API")]
    H --> REP[["Reply broker"]]
    REP --> M
~~~

One worker JVM can handle multiple chunks concurrently, creating distinct constraints:

- Consumer count can exceed actively processing requests.
- Prefetch can hold many *unacked* requests.
- Handlers may dispatch asynchronously onto another executor.
- Multiple chunks can invoke the same singleton writer/SDK simultaneously.
- Replies can return out of order; correlation must match each request accurately.
- Redeliveries can replay the same business operation after commit.

**Never assume a remote chunk corresponds to an independent worker `StepExecution`**, and do not rely on `@StepScope` as a default concurrency fix in remote chunking.

If the manager reader outputs at most 4,000 items/s, adding workers beyond that rate will not speed up the pipeline.

## 15. RabbitMQ: Consumer Count, Prefetch, and ACK

For RabbitMQ/AMQP:

- **Consumer concurrency** determines how many consumers/listeners can receive messages concurrently.
- **Prefetch** caps unacknowledged messages dispatched to a consumer per broker/adapter scope.
- **ACK/NACK** reflects delivery status, **not automatically atomic** with DB commits.
- **Requeue/redelivery** can produce duplicate work.
- **Request–reply correlation** must hold even when workers finish out of order.

Illustrative Spring AMQP factory:

~~~java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.context.annotation.Bean;

@Bean
public SimpleRabbitListenerContainerFactory workerListenerFactory(
        ConnectionFactory connectionFactory) {

    SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setConcurrentConsumers(4);
    factory.setMaxConcurrentConsumers(4);
    factory.setPrefetchCount(2);
    factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
    return factory;
}
~~~

**This is only a Spring AMQP listener factory.** If the app uses Spring Integration AMQP inbound gateways/adapters, wire the factory/container per your adapter version; this snippet alone does not build a remote chunking worker flow.

With four consumers and prefetch 2 per consumer, more messages can be delivered-yet-unacked than active handler threads. Verify actual prefetch scope, message size, and container behavior.

### What to Test

1. When does ACK occur under your specific listener/transaction config?
2. If a worker commits and dies before ACK/reply, does the broker redeliver?
3. If prefetch is high and a worker dies, how many requests get redelivered?
4. On a non-retryable schema error, does the message go to DLQ or hot-loop on requeue?
5. If a worker dispatches to an async handler and returns, is ACK sent before business completion?

**Prefetch is not thread count**, and broker ACK does not prove business side effects happened exactly once.

## 16. Kafka: Topic Partitions Bound Consumer Parallelism

In Kafka, consumer concurrency within one consumer group only scales up to the number of **topic partitions** available. If the request topic has only four partitions, raising group concurrency to 16 will not assign partitions to all 16 consumers.

Illustrative Spring Boot snippet:

~~~yaml
spring:
  kafka:
    listener:
      concurrency: 4
    consumer:
      enable-auto-commit: false
      max-poll-records: 100
~~~

Verify your actual listener container factory, ack mode, and adapter behavior. `enable-auto-commit: false` **alone does not define when offsets commit** or whether worker DB commits synchronize with offset commits.

### Ordering in Kafka

Kafka guarantees log order within a partition, **not DB commit order across async tasks**. If business rules require per-key ordering, enforce key routing, consumer execution semantics, and target-side sequence guards.

Retry topics can allow newer messages to overtake a message being retried. Watching lag drop while business outputs arrive out of order is not a valid architecture.

### Kafka Observability

Track partition assignments, consumer lag, rebalance counts, poll/handler latency, offset commit failures, heap, and useful throughput. If one slow worker drives lag up, adding consumers helps only when the topic has spare partitions and downstream systems have headroom.

## 17. HTTP Pools Differ from API Rate Limits

HTTP clients typically reuse connections or cap per-host concurrency. However, **HTTP connection count is not the API's allowed requests/s**.

Suppose an API allows **50 requests/s account-wide**, while 10 worker JVMs each run 8 handlers. Even with a 20-connection HTTP pool per JVM, the entire cluster must still throttle to that shared quota.

| Area | What to Verify |
| --- | --- |
| Connection pool | Total/per-host connections, acquire timeout |
| Network | Connect timeout, read timeout, keep-alive |
| API quota | QPS, burst size, concurrency, `Retry-After` |
| Retry | SDK retries + handler retries + broker redeliveries |
| Security | Token refresh and credential lifecycle under concurrency |
| Correctness | Idempotency keys when the API produces side effects |

**Never hold DB transactions/connections open across long API waits** when an alternative recoverable design exists. For APIs outside DB transactions, use idempotency, outboxes, or reconciliation.

Even a thread-safe HTTP client does not guarantee mutable request builders or sessions returned by it are safe for concurrent reuse.

## 18. Using a Semaphore to Bound Downstream Calls Within a Worker JVM

If an expensive enrichment service permits at most four concurrent calls **inside one JVM**, a `Semaphore` can act as a local bulkhead.

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class LimitedEnrichmentGateway {

    private final Semaphore permits = new Semaphore(4);
    private final ExternalEnrichmentClient client;

    public LimitedEnrichmentGateway(
            ExternalEnrichmentClient client) {
        this.client = client;
    }

    public EnrichedResult enrich(String businessId) {
        final boolean acquired;
        try {
            acquired = permits.tryAcquire(
                    2, TimeUnit.SECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while waiting for permit", ex);
        }

        if (!acquired) {
            throw new DownstreamCapacityException(
                    "Enrichment capacity exhausted");
        }

        try {
            return client.enrich(businessId);
        } finally {
            permits.release();
        }
    }
}
~~~

`ExternalEnrichmentClient`, `EnrichedResult`, and `DownstreamCapacityException` are application placeholder types you must define. This guards calls passing through the gateway; callers bypassing it are unaffected.

**Limitations:**

- Ten JVMs carry ten separate semaphores: up to ~**40 concurrent calls** across the fleet, not four cluster-wide.
- Concurrency is not QPS.
- Permit acquisition timeouts must be classified as retryable or backpressure per business rules.
- A semaphore does not provide transactions, idempotency, or ordering.
- Avoid holding a JDBC connection while waiting for a permit whenever possible.

## 19. Backpressure: Cap In-Flight Work Instead of Unbounded Queues

**Backpressure** prevents the manager, broker, or workers from dispatching work faster than downstream systems can finish it.

~~~mermaid
flowchart TD
    M["Manager builds chunk"] --> D{"In-flight within limit?"}
    D -->|Yes| Q[["Broker request queue"]]
    D -->|No| STOP["Throttle / pause dispatch"]
    Q --> W["Worker executor"]
    W --> DB[("DB/API")]
    W -. "Reply/outcome" .-> M
~~~

Key limits:

1. **Manager outstanding requests**: chunks lacking final outcomes.
2. **Broker prefetch/unacked**: messages delivered to consumers awaiting ACK.
3. **Worker executor threads + queue**: running and queued tasks.
4. **JDBC/HTTP pools**: concurrent resource operations.
5. **External service quota**: cluster-wide allowed rate.

Oversized queues let producers dispatch fast, yet inflate *oldest message age* and recovery time after worker crashes. Prefer **bounded queues, deadlines, and explicit metrics**.

### Task Rejection

When an executor fills up, enforce a clear policy: pause dispatch, reject so middleware retries with backoff, or fail into a recoverable state.

**Never blindly enable `CallerRunsPolicy` on every listener.** It can exert backpressure, yet it can also block broker callback threads, disrupting ACKs, heartbeats, and timeouts. Test carefully against your specific adapter.

## 20. Little's Law for Cross-Checking In-Flight vs. Latency

In a steady-state system with metrics measured over the same scope, **Little's Law**:

\[
L=\lambda W
\]

Where:

- `L`: average number of requests/chunks in the measured system.
- `\lambda`: average completion rate.
- `W`: average time a request/chunk spends in the system.

For instance, at 80 chunks/s with an average 0.25 seconds from receipt to completion:

\[
L=80\times0.25=20\ \mathrm{chunks}
\]

That is the **average** in-flight count, not a mandate to create 20 threads. Chunks may be waiting on queues/I/O or vary in size.

### When Direct Application Breaks Down

- Backlog is growing steadily (not in steady state).
- Arrival rate differs from completion rate over the window.
- Retries/duplicates cause transport message counts to diverge from logical chunks.
- `W` is measured from manager send while `L` counts only consumer queues.
- Chunk size varies dramatically across data distributions.

Use the law as a sanity check on metrics; choose concurrency from benchmarks and real resource saturation.

## 21. Chunk Size, Prefetch, and Memory Footprint

Larger chunks reduce transaction and request/reply counts, yet increase the items held in memory per worker.

Rough payload memory estimate:

\[
M_{\mathrm{payload}}
\approx N_{\mathrm{resident\ chunks}}
\times C_{\mathrm{chunk}}
\times S_{\mathrm{item}}
\]

With eight resident chunks of 500 items each at ~2 KiB per deserialized item:

\[
M_{\mathrm{payload}}
\approx 8\times500\times2\ \mathrm{KiB}
=7.8125\ \mathrm{MiB}
\]

This is **payload data only**, excluding JVM object overhead, serializer buffers, writer batch arrays, threads, metaspace, GC headroom, and copies on manager/broker.

### Chunk Size Tradeoffs

| Small Chunks | Large Chunks |
| --- | --- |
| Fewer items rolled back on error | Lower commit/message overhead |
| Smaller payloads and cheaper retries | Can boost throughput when batch writes shine |
| More messages, replies, and metadata writes | Larger payloads/buffers and longer transactions |
| Lower per-chunk latency | Higher replay cost after timeout/crash |
| May underutilize JDBC batching | Risks exceeding broker message size limits |

**Never tune chunk size, concurrency, prefetch, and pool size all at once.** Vary one major parameter per round so you know what drove each gain or regression.

## 22. Retry Amplification and Pool Exhaustion

A failing workload can be retried across multiple layers:

| Layer | Example | Impact |
| --- | --- | --- |
| Producer retry | Publish confirm timeout | Can create duplicate requests |
| Broker redelivery | Worker dies before ACK | Entire request reprocessed |
| Integration handler retry | DB timeout | Handler invoked multiple times |
| Batch item/chunk retry | Fault-tolerant step | Processor/writer invoked again |
| Manager request timeout | Reply lost or delayed | May trigger reconciliation/retry |
| Job restart | Failed `StepExecution` | Re-reads incomplete work |

When the DB lacks connections, simultaneous immediate retries across consumers trigger a **retry storm** that crushes an already struggling DB. Enforce:

- Finite max attempts.
- Exponential backoff with jitter.
- Cross-layer retry deadlines/budgets.
- Separation of transient errors vs. permanent data errors.
- DLQ/quarantine for poison messages.
- Reducing consumer concurrency or pausing during downstream outages.
- Idempotency for side effects when chunks/messages replay.

### Critical Failure Window

~~~text
T0  Broker delivers chunk 42
T1  Worker writes DB successfully
T2  DB commits
T3  Reply lost / worker dies before ACK
T4  Chunk 42 is re-evaluated or redelivered
T5  Writer must prevent duplicate business effects
~~~

**Manager timeouts do not prove a worker stopped.** In remote partitioning, never reassign the same `StepExecution` to another worker without reconciling old worker state and enforcing ownership.

## 23. Idempotency and Writer Concurrency

When multiple workers can receive the same work again, a message correlation ID **is not** a durable idempotency key across all restarts.

### Versioned Snapshot Upsert

~~~sql
INSERT INTO order_projection
    (order_id, source_version, normalized_state)
VALUES (:orderId, :sourceVersion, :normalizedState)
ON CONFLICT (order_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    normalized_state = EXCLUDED.normalized_state
WHERE order_projection.source_version
      < EXCLUDED.source_version;
~~~

This PostgreSQL pattern fits when events carry **full snapshots** with monotonically increasing business versions. If the same version arrives with differing payloads, detect the conflict. Never use last-version-wins to drop mandatory delta events.

### Event Ledger for Additive Operations

~~~sql
CREATE TABLE applied_event (
    event_id UUID PRIMARY KEY,
    account_id BIGINT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Inside **the same DB transaction**:

1. Attempt to insert the event ID under the unique constraint.
2. On duplicate, verify payload hash and skip reapplying the delta.
3. If new, apply the business state update once.
4. Commit ledger and business update together; roll back both on error.

A `SELECT` followed by `INSERT` without unique constraints/locking races when two workers process the same event concurrently. For non-DB APIs, use idempotency keys, outboxes, or dedicated reconciliation.

## 24. Deadlocks, Hot Rows, and Long-Held Transactions

Not every pool exhaustion symptom stems from an undersized pool. Two workers can lock rows in opposite orders:

~~~text
Worker A: locks row 1 → waits for row 2
Worker B: locks row 2 → waits for row 1
~~~

Bumping the pool to 100 connections **will not fix a logical deadlock**.

Other causes include:

- Multiple partitions updating the same summary row.
- Missing indexes causing wide row scans.
- Holding DB locks across external API calls.
- Connection leaks from improper exception/rollback cleanup.
- Long-lived cursor readers starving DB sessions.
- Unbounded executor queues causing OOM.
- Cross-resource lock cycles between HTTP permits and DB connections.

~~~mermaid
flowchart LR
    A["Thread A holds DB connection"] --> B["Waits for HTTP permit"]
    C["Thread B holds HTTP permit"] --> D["Waits for DB connection"]
    B -. "resource dependency" .-> C
    D -. "resource dependency" .-> A
~~~

### Countermeasures

- Acquire resources in a consistent order.
- Shorten transaction lifetimes, add indexes, and batch SQL.
- Configure finite timeouts and clean rollbacks.
- Partition data disjointly to avoid hot rows.
- Avoid holding one scarce resource while blocking on another whenever possible.
- Test deadlocks, retries, pool leaks, and cancellations.
- Use transactions/outboxes cleanly when decoupling external side effects.

## 25. Data Skew: Multiple Workers Can Still Wait on One Partition

Suppose one partition holds 10 million records while seven others hold 100 thousand each. Eight workers start together, yet total job duration is dictated by the **single largest partition**.

~~~mermaid
flowchart TB
    M["8 partitions"] --> H["Hot partition: 10M rows"]
    M --> L["7 small partitions"]
    H --> W1["Worker 1: runs long"]
    L --> W2["Workers 2..8: finish early"]
    W1 --> DONE["Manager waits for all slices"]
    W2 --> DONE
~~~

Never throw more JVMs at a job bottlenecked by one indivisible partition. Instead:

1. Measure read counts and elapsed times per partition.
2. Split into small enough ID/time ranges to balance load.
3. Use workload histograms/statistics when distributions are heavily skewed.
4. Keep partition names and `ExecutionContext`s stable across restarts.
5. Avoid creating tens of thousands of tiny partitions that turn `JobRepository`/dispatch into a bottleneck.
6. If a hot business key requires sequential processing, optimize the algorithm or redesign the business flow rather than blindly splitting one key across workers.

## 26. Observing Concurrency in Production

A dashboard should answer: **Are workers doing useful work, or waiting on pools?**

| Layer | Recommended Metrics | Meaning |
| --- | --- | --- |
| Executor | Active threads, queued/rejected tasks | Is the handler tier saturated? |
| HikariCP | Active/idle/pending, acquire timeouts | Are workers waiting on connections? |
| DB | Query p95, IOPS, lock waits, deadlocks | Is the DB experiencing contention? |
| HTTP | Pool pending, in-flight, p95 latency, 429s | Is the API hitting quota? |
| RabbitMQ | Ready, unacked, redeliveries, oldest message age | Where is work piling up? |
| Kafka | Lag, assigned partitions, rebalances | Are consumers keeping pace? |
| JVM | CPU, heap/GC, thread count, FD count | Is a worker starved for local resources? |
| Spring Batch | Read/write/filter, commit/rollback, step elapsed | How much real work is completing? |
| JobRepository | Metadata latency, stale executions | Is orchestration/restart bottlenecked? |
| Business | Unique keys, duplicates blocked, reconciliation failures | Is output data accurate? |
| SLA | Job elapsed, pending work age | Will the job meet its window? |

Illustrative log line:

~~~text
jobExecutionId=7008
stepExecutionId=7021
workerInstance=worker-jvm-04
partition=customer-range-03
consumerThread=amqp-consumer-2
activeHandlers=4
jdbcPoolActive=8
jdbcPoolPending=3
jdbcAcquireP95Ms=410
brokerUnacked=12
chunkSize=500
chunkElapsedMs=1850
rollbackCount=1
action=LIMIT_CONCURRENCY
~~~

Values are illustrative. Never put high-cardinality IDs like `JobExecutionId`, `customerId`, or `correlationId` into metric labels; use structured logs/traces for dynamic identifiers.

### Useful Alerts

- Rising Hikari pending counts or acquire timeouts.
- Growing executor queues and rejections.
- Oldest message age approaching SLA buffer.
- DB lock waits or deadlocks spiking after scaling.
- HTTP 429s and retry attempts climbing together.
- Low worker CPU paired with high JDBC wait times.
- Heap/GC pressure rising after bumping chunk size or prefetch.
- Job `COMPLETED` while business reconciliation FAILS.

## 27. Single-Variable Benchmark Tuning

Recommended process:

1. Fix the exact dataset, cutoff/snapshot, and business assertions.
2. Measure a low-worker baseline.
3. Record CPU, JDBC pool stats, DB locks, broker age, rollbacks, and output correctness.
4. Increase concurrency in steps: 2 → 4 → 6 → 8.
5. Change one major variable at a time; hold chunk size/pools steady before drawing conclusions.
6. If pool waits are high, check whether the DB has spare headroom before enlarging the pool.
7. Repeat runs multiple times rather than cherry-picking the fastest trial.
8. Test failures and restarts on candidate configurations.
9. Pick a point with healthy headroom and cost—not bare peak throughput.

**Hypothetical** benchmark on a single worker JVM:

| Handler Concurrency | Max JDBC Pool | Useful Throughput | p95 Chunk Latency | DB Connection Wait | Notes |
| ---: | ---: | ---: | ---: | --- | --- |
| 1 | 8 | 3,200 items/s | 160 ms | Very low | Baseline |
| 2 | 8 | 5,900 items/s | 180 ms | Low | Helpful |
| 4 | 8 | 9,200 items/s | 220 ms | Low | Helpful |
| 6 | 8 | 10,400 items/s | 340 ms | Medium | Diminishing returns |
| 8 | 8 | 10,600 items/s | 650 ms | High | Near ceiling |
| 12 | 8 | 9,900 items/s | 1,200 ms | Very high | Counterproductive |

Numbers are **not real Spring Batch/HikariCP benchmarks**. The goal is spotting the inflection point where extra concurrency adds waiting rather than completed work.

## 28. Case Study: 36 Million Invoices in 45 Minutes

Suppose a system processes **36,000,000 invoices** within a **45-minute** window using a Spring Batch manager, RabbitMQ, and worker JVMs writing to PostgreSQL.

Ideal minimum throughput:

\[
R_{\mathrm{required}}=
\frac{36{,}000{,}000}{45\times60}
\approx 13{,}333\ \mathrm{items/s}
\]

You still need headroom for startup, retries, checkpoints, and final job steps.

### Step 1 — Measure Baseline

Four worker JVMs, four consumers each, achieve **11,500 items/s** in our hypothetical benchmark—missing SLA. Measurements show:

- Worker CPU around 58%—not CPU-bound.
- JDBC acquire wait climbs during peak throughput.
- High DB lock wait when workers concurrently update a daily summary table.
- Broker backlog grows because writers slow down.

**Do not immediately add JVMs:** hot-row contention is likely the bottleneck.

### Step 2 — Analyze DB Connection Budget

The DB permits 180 connections; reserving 50 for other services and headroom leaves a batch budget of 130. Four workers with pools of 12 give a 48 ceiling; manager/`JobRepository` take 24, totaling 72.

With eight JVMs: `96 + 24 = 120`, close to the 130 budget.

With 12 JVMs: `144 + 24 = 168`, **exceeding the budget**. And that is only the configuration ceiling; DB CPU/I/O/locks may saturate earlier.

### Step 3 — Reduce DB Contention

Instead of every worker updating one daily total row, writers persist by business key/partition and aggregate in a dedicated step or via appropriate atomic SQL. After fixing contention, lock waits drop and throughput rises.

### Step 4 — Hypothetical Benchmark

| Configuration | JVMs | Consumers/JVM | Useful Throughput | Ideal Time for 36M |
| --- | ---: | ---: | ---: | ---: |
| Initial | 4 | 4 | 11,500 items/s | 52.2 min |
| Hot-row contention fixed | 4 | 4 | 13,900 items/s | 43.2 min |
| Right-sized scale-out | 6 | 4 | 16,200 items/s | 37.0 min |
| Scaled further | 8 | 4 | 16,600 items/s | 36.1 min |
| Too many consumers | 8 | 8 | 15,800 items/s | 38.0 min |

All figures are **hypothetical**; `N/R` is an ideal estimate, **not a guarantee** of actual `JobExecution` wall time. Six JVMs give solid headroom over four; eight JVMs yield marginal gains at higher cost. Measure end-to-end runs repeatedly and test fault injection.

### Step 5 — Verify Recovery and Correctness

1. Deliver duplicates of already-committed chunks.
2. Kill a worker after commit yet before reply.
3. Simulate a brief DB outage; watch connection waits and retry storms.
4. Confirm bad messages do not enter a hot requeue loop.
5. Restart the same `JobInstance` against stable inputs.
6. Reconcile all invoice IDs and source versions.
7. Run a rolling deploy while unacked requests are in flight.
8. Verify connection budgets at maximum replica scale-out.

**Case takeaway:** eliminating DB contention, picking the right worker count, and bounding pools often outperforms unbounded concurrency scaling.

## 29. Graceful Shutdown, Rolling Deploys, and Scale-Down

A running Batch worker may hold open cursors, transactions, unacked requests, or unsent replies. During scale-down:

1. Stop accepting new work via proper quiesce/pause controls.
2. Monitor active handlers and unacked requests.
3. Allow in-flight chunks/`StepExecution`s to finish within the shutdown deadline.
4. Flush checkpoints, commits/rollbacks, and replies per protocol.
5. Close `DataSource`, HTTP clients, and executors cleanly in lifecycle order.
6. Recover incomplete work cleanly via broker/`JobRepository`.
7. Never assign the same `StepExecution` to two processes while the old worker may still be alive.
8. Reconcile business data after rollout.

Orchestrator `terminationGracePeriodSeconds` must reflect **p99 chunk latency, rollbacks, and reply publishing**. Graceful shutdown never guarantees every chunk commits; architecture must still survive sudden kills.

If old and new worker versions consume from the queue concurrently during a rolling upgrade, verify compatibility of message schemas, Spring Batch Integration protocol, serializers, and infrastructure beforehand.

## 30. Testing Concurrency and Pool Exhaustion

A passing single-worker test **does not** prove concurrency or recovery safety.

### 30.1. Measuring Peak Handler Concurrency

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class InflightProbe {
    private final AtomicInteger active =
            new AtomicInteger();
    private final AtomicInteger peak =
            new AtomicInteger();

    public void enter() {
        int now = active.incrementAndGet();
        peak.accumulateAndGet(now, Math::max);
    }

    public void exit() {
        active.decrementAndGet();
    }

    public int peak() {
        return peak.get();
    }
}
~~~

Instrument the handler:

~~~java
probe.enter();
try {
    processRequest();
} finally {
    probe.exit();
}
~~~

Send 100 requests to a JVM capped at four handlers and assert `peak() <= 4` once all handler paths are instrumented. **This test does not capture async tasks spawned outside the handler**, so instrument underlying resources directly when async dispatch is used.

### 30.2. Testing JDBC Pool Exhaustion

- Use an isolated test DB/environment.
- Hold several connections open inside controlled transactions.
- Let multiple handlers contend over a small pool.
- Verify pending waits/timeouts are bounded with zero deadlocks.
- Release held resources and confirm the pool recovers.
- Verify failed requests retry/recover cleanly without losing messages.

### 30.3. Testing Worker Crashes

- Stop the JVM before commit.
- Stop the JVM **after commit yet before ACK/reply**.
- Verify redelivery does not double business side effects.
- Restart `JobInstance`/`StepExecution` via proper mechanics.
- Reconcile business keys/values, not just `writeCount`.

### 30.4. Testing Multiple JVMs

A semaphore inside one JVM does not enforce cluster-wide caps. Run at least two worker processes to validate aggregate HTTP QPS, combined Hikari connections, lock contention, and data correctness against shared DBs/APIs.

### 30.5. Testing Retry Storms

Cut DB connectivity or simulate HTTP 503s; measure attempt counts, backoff/jitter, oldest message age, DB acquire wait, and active threads. Once connectivity returns, backlogs must drain with accurate business outputs, and poison messages must never spin indefinitely.

## 31. Pre-Scaling Checklist

- [ ] Worker JVM, consumer, `StepExecution`, chunk thread, and in-flight request are clearly distinguished.
- [ ] Baseline exists against a fixed dataset with business reconciliation.
- [ ] CPU-bound vs. I/O-bound stages are identified from real metrics.
- [ ] CPU, JDBC/HTTP pools, broker, executors, DB I/O/locks, and API quotas are all budgeted.
- [ ] Per-JVM pool caps and **cluster-wide** connection ceilings are known.
- [ ] DB connection budget includes manager, `JobRepository`, and headroom.
- [ ] Pools are never enlarged against an already-saturated DB without fixing bottlenecks first.
- [ ] Readers, processors, writers, and SDKs honor thread-safety contracts.
- [ ] `@StepScope` is not mistaken for per-chunk-thread isolation.
- [ ] `gridSize` is not mistaken for exact partition count or active worker concurrency.
- [ ] For RabbitMQ, listener concurrency, prefetch, and ACK/redelivery are verified.
- [ ] For Kafka, topic partitions, offset policies, and ordering are verified.
- [ ] Bounded queues, in-flight limits, and backpressure are enforced.
- [ ] Multi-layered async concurrency does not exceed resource budgets.
- [ ] HTTP connection concurrency and API rate limits are controlled independently.
- [ ] DB connections/locks are not held across unnecessary downstream waits.
- [ ] Writers are idempotent; checkpoints and partition identities stay stable on restart.
- [ ] Retries enforce attempt/backoff/budget caps without hot requeue loops.
- [ ] The same `StepExecution` is never reassigned without ownership checks and reconciliation.
- [ ] Metrics cover p95/p99 latencies, pending DB pool waits, broker queue age, rollbacks, and GC.
- [ ] Concurrency scaling is tested one variable at a time on immutable data.
- [ ] Worker kills after commit/before reply and replays are tested.
- [ ] Runbooks cover scale-down/rolling deploys, alerting, and rollbacks.
- [ ] Workers are scaled up only when both useful throughput and correctness PASS.

## 32. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| “16 workers means 16 JDBC connections.” | A worker may hold fewer or more connections depending on lifecycle. |
| “`gridSize=16` runs 16 partitions simultaneously.” | Executor/handler concurrency can be much smaller. |
| “`Prefetch=20` means 20 processing threads.” | Prefetch is unacked message credit, not thread count. |
| “Low CPU means add more threads.” | Threads may be blocked on DB, API, or locks. |
| “Bigger pools always make the database faster.” | Too many connections escalate contention. |
| “`@StepScope` creates a separate bean per chunk thread.” | `StepScope` binds to `StepExecution`. |
| “Separate JVMs eliminate resource contention.” | Each JVM gets its own heap, yet DB/broker/APIs remain shared. |
| “Unbounded executor queues prevent lost tasks.” | Oversized queues cause heap pressure and missed deadlines. |
| “Raising max threads always spawns that many threads.” | Many executors fill their queue first before spawning beyond core threads. |
| “RabbitMQ ACK guarantees exactly-once DB commits.” | ACKs are not automatically atomic with DB transactions. |
| “Kafka partition order guarantees DB commit order.” | Async handlers and transactions can reorder side effects. |
| “Connection pools solve SQL deadlocks.” | Deadlocks require fixing lock ordering and transactions. |
| “Adding retries improves throughput.” | Retry storms degrade useful throughput. |
| “A hot partition just needs more JVMs.” | If one partition isn't split, extra JVMs sit idle. |
| “An HTTP pool of 50 means 50 RPS API capacity.” | Concurrency and QPS quotas are distinct limits. |
| “`Job COMPLETED` guarantees accurate outputs.” | Business reconciliation is still needed after errors/restarts. |

## 33. Self-Check Questions

**1. With six JVMs each configured with HikariCP `maximumPoolSize=10`, what is the worker connection ceiling?**

Up to **60 connections** across worker configs if every pool expands to its max. Active counts may be lower; total DB budget must still include the manager and other apps.

**2. A worker runs eight consumers with a 4-connection JDBC pool. Can eight chunks commit simultaneously?**

No. Handlers will wait for connections, and the connections required per chunk are not fixed either.

**3. `gridSize=12` while the executor has only four threads. How many partitions run concurrently?**

If each task runs one worker `StepExecution` with no inner concurrency layer, up to **four** run at once on that executor; the `Partitioner` still decides how many partitions are generated.

**4. Why doesn't `@StepScope` protect a stateful reader in a multi-threaded step?**

Because multiple chunk threads within **the same `StepExecution`** share the same scoped target reader. Thread safety and checkpoints must be handled explicitly.

**5. Hikari pending counts are rising—should you immediately enlarge the pool?**

Not yet. Check DB CPU/I/O/locks, slow SQL, and connection hold times; if the DB is saturated, enlarging the pool can slow things down further.

**6. How does high RabbitMQ prefetch affect worker crashes?**

It increases the number of delivered-yet-unacked messages requiring redelivery/reconciliation and increases memory footprint, even with unchanged handler threads.

**7. A Kafka topic has four partitions, and a consumer group has 12 consumers. Will all 12 process partitions?**

No. A group cannot assign more than four partitions of that topic simultaneously; extra consumers sit idle.

**8. Why doesn't a 4-permit Semaphore guarantee at most four HTTP calls cluster-wide?**

Semaphores are JVM-local. Ten JVMs can permit up to ~40 concurrent calls across their separate gateways; cluster-wide throttling requires distributed coordination.

**9. A worker commits to the DB and loses its reply. What is the risk?**

The request may redeliver/retry, duplicating side effects if the writer is not idempotent. Correlation and reconciliation must pair with business keys/ledgers.

**10. What is Little's Law `L=λW` used for?**

Cross-checking average in-flight counts against completion rate and residence time in steady state—not directly picking an optimal thread count.

**11. Why shouldn't you hold a JDBC transaction open while waiting on an HTTP API?**

It holds connections and locks for long periods, blocking sibling workers and causing timeouts. Use shorter transaction boundaries paired with idempotency/outboxes.

**12. Scaling from four to eight workers raised throughput by 2% while DB lock waits tripled. What should you do?**

Re-evaluate bottlenecks and costs; keeping higher concurrency for minimal gain is usually unwise. Re-check SLA and resource headroom.

**13. How does a large chunk size affect behavior?**

Reduces transaction/message count while increasing payload sizes, memory usage, transaction hold times, and replay costs on failure.

**14. During worker scale-down, how must ACKs and checkpoints be handled?**

Stop accepting new work, drain in-flight tasks, complete commits/rollbacks and replies per protocol, and let the broker/`JobRepository` safely recover incomplete work—while still surviving sudden kills.

**15. Why can a benchmark showing 15,000 messages processed/s deliver less real value than 10,000 useful items/s?**

Because message counts may include retries, duplicates, and rollbacks; business throughput counts only validly committed work, not attempts.

---

**Remember:** Worker concurrency must be engineered alongside **resource pools and actual downstream capacity**, not a standalone thread count. Distinguish JVMs, consumers, `StepExecution`s, chunk threads, and in-flight requests; compute cluster-wide JDBC/HTTP budgets; and monitor pool waits, DB locks, broker queue age, and useful throughput. Spring Batch offers multiple scaling models, yet **thread safety, idempotency, retry/restart, and backpressure** must always be verified. A sound configuration **keeps data accurate, meets SLAs, and recovers cleanly when workers, brokers, or DBs fail**.
