# Warm-Up and Startup Time in Spring Batch

## 1. Why Can Good Steady-State Throughput Still Miss the SLA?

Suppose a data platform runs a reconciliation job every 15 minutes. Once warmed up, four workers process 20,000 records/second. However, a single run has only 120,000 records, so useful processing takes around 6 seconds—meanwhile, the manager takes 12 seconds to start, new workers take 18 seconds to become ready, database connections take additional time, and only then does the job commit its first chunk. **Time spent waiting before producing any output can exceed the data-processing time itself.**

The second run on the same workers is usually faster. Yet you cannot assume adding more workers is the answer: if every new worker needs its own warm-up phase, aggressive horizontal scaling can actually delay when the system reaches peak throughput. Conversely, keeping excessive workers and connection pools running idle wastes CPU, memory, and connections.

This **"Warm-Up and Startup Time"** lesson belongs to the **Throughput** chapter in the `SPRING_BATCH_SCALING_OPERATIONS` module. The module aims to scale Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed architectures—measuring bottlenecks, ensuring thread safety, handling retries/restarts, operating jobs, and matching architecture to real resource limits.

After this lesson, you will be able to:

- Distinguish **startup latency**, **readiness latency**, **time to first successful chunk**, **ramp-up time**, **steady-state throughput**, and **end-to-end job wall-clock time**.
- Identify sources of warm-up: JVM class loading/JIT, Spring context, dependency initialization, JDBC connection pools, database caches, drivers, brokers, object storage, and autoscaling.
- Measure startup milestones using Spring Boot events, Spring Batch listeners, and transaction-scoped metrics.
- Design repeatable **cold start** and **warm start** benchmarks without letting warm caches mask production costs.
- Choose between always-on workers and scale-per-batch models, balancing latency, throughput, resources, and SLAs.
- Design health/startup/readiness checks for managers and workers, avoiding launching jobs before infrastructure is truly ready.
- Preserve input snapshots, checkpoints, and idempotency across restarts or re-runs following deployments.

**Technical scope:** Java examples primarily target **Java 17+, Spring Batch 5.2.x, and Spring Boot 3.x**; operational sections use PostgreSQL/JDBC, HikariCP, and Kubernetes where appropriate. Spring Batch 6.x / Boot 4.x setups should be checked against version-specific docs since APIs, auto-configuration, and job launching behavior may differ.

## 2. Define Time Milestones Before Benchmarking

A system with a Spring Batch manager and standalone workers requires tracking multiple clocks:

~~~mermaid
sequenceDiagram
    participant S as Scheduler
    participant M as Manager process
    participant B as Broker / metadata
    participant W as Worker process
    participant D as Business DB
    S->>M: Trigger workload / create process
    Note over M: JVM + Spring context startup
    M->>B: Connect metadata, publish request
    Note over W: Worker pod start, JVM warm-up
    W->>B: Consumer ready to receive requests
    B-->>W: Deliver request
    W->>D: Open reader / write first chunk
    D-->>W: First chunk committed
    Note over W,D: Throughput ramps up and stabilizes
    W->>B: StepExecution completes
    B-->>M: Job finishes per lifecycle
    M-->>S: Job result / status
~~~

### 2.1. Metrics to Separate

| Metric / Concept | Clock Starts When | Clock Stops When | What It Does **Not** Prove |
|---|---|---|---|
| **Process startup time** | Process/container starts | JVM/application hits defined startup milestone | Worker is connected to broker or processing items |
| **Spring context/startup time** | `SpringApplication.run` starts | Context refresh / Boot startup event fires | Schedulers or jobs have finished |
| **Readiness latency** | Pod/process starts | Ready to serve defined function | All downstreams can sustain max load |
| **Time to first work** | Workload is requested | Worker begins first execution/chunk | Any chunk has committed |
| **Time to first successful chunk (TTFSC)** | Workload requested or step starts (as defined) | First chunk completes per lifecycle | Whole job finished; external non-DB side effects are durable |
| **Ramp-up time** | Processing starts | Throughput enters defined steady band | Throughput will hold steady if data/lock distributions shift |
| **Steady-state throughput** | Post-ramp-up window opens | Measurement window closes | Minimum total job runtime |
| **End-to-end wall-clock** | Scheduler triggers/scheduled time | Job reaches final usable outcome | All downstream events consumed unless part of completion criteria |

A metric name is meaningful only when you **state its start and end points explicitly**. Saying "startup = 10 seconds" is ambiguous: is that 10 seconds from container creation to process start, from `main()` to `ApplicationReadyEvent`, or from scheduler trigger until a worker can commit?

### 2.2. An Operational Equation

When a run has relatively distinct sequential phases:

\[
T_{\mathrm{job,wall}} \approx
T_{\mathrm{queue/start}}+
T_{\mathrm{app/init}}+
T_{\mathrm{worker/wait}}+
T_{\mathrm{first\ work}}+
T_{\mathrm{remaining\ work}}+
T_{\mathrm{finalize}}
\]

This is a **model for inspecting latency sources**, not a claim that all phases are strictly serial: managers may boot alongside workers, the DB warms during processing, and checkpoints/flushes overlap. Never add overlapping timers and claim the sum is actual wall-clock time.

### 2.3. Illustrative Numerical Example

| Component | Short Job, New Worker | Short Job, Warm Worker |
|---|---:|---:|
| Scheduling and process allocation | 7 s | 1 s |
| Spring/application initialization | 11 s | 0 s if worker stays running |
| Waiting for consumer/DB readiness | 9 s | 1 s |
| Useful data processing | 6 s | 6 s |
| Finalization and reconciliation | 2 s | 2 s |
| **Illustrative total (assuming serial)** | **35 s** | **10 s** |

These are **not Spring Batch benchmark results**, just an illustration showing that a short workload can be far more sensitive to startup than steady-state throughput. For multi-hour workloads, boot time is a tiny fraction and rarely justifies trading correctness for a 1% runtime trim.

## 3. Cold Start, Warm Start, and Steady State Are Three Distinct States

There is no single "warm" state. A worker can be warm at one layer and cold at another.

| Layer | What Cold Means | What Warm Means | How to Verify |
|---|---|---|---|
| **Container/image** | Node must pull image, build filesystem/network | Image cached on node, fast pod creation | K8s pod events, pull time, scheduling latency |
| **JVM** | Class loading, bytecode verification, unoptimized JIT | Classes loaded, hot methods compiled | JVM startup/JFR/CPU profile, compilation data |
| **Spring context** | Bean creation, scanning, config, migration tasks | Context/beans already live in process | Boot startup events and startup step tracing |
| **JDBC pool** | No open/TLS/authenticated connections yet | Valid connections ready in pool | Hikari active/idle/total, acquire p95 |
| **DB buffer cache** | Data/index pages not yet in shared buffers/OS cache | Frequently accessed pages cached | Buffer reads/hits, I/O metrics, query latency |
| **Query plan / prepared statements** | Driver/server lacks prepared state/plan cache | Reusable across long-lived connections | Server/driver stats, SQL behavior |
| **Broker/client** | DNS, TLS, auth, channel/consumer setup | Active connections and subscriptions | Consumer count, connection/subscribe time |
| **Object storage/filesystem** | DNS/TLS, metadata lookup, cold file reads | Connections/caches ready | Request latency, cache hits, object reads |
| **Application logic** | Regex/parser/classes/codepaths unused yet | Data structures/caches populated | Stage timer breakdown, JFR |

**Fast app startup does not mean DB caches are warm.** Conversely, a newly started app hitting an already-warm DB cache may achieve a fast `first chunk`, yet that is not a true database cold benchmark "from scratch".

### 3.1. External Sources of Variance

- Kubernetes scheduling, node autoscaling, image pulls, and container runtime overhead.
- CPU throttling or memory pressure on pods.
- DNS, service discovery, TLS handshakes, and secret retrieval.
- Flyway/Liquibase/DDL migrations running on startup; having every worker run schema migrations simultaneously is discouraged.
- Spring beans opening connections or running queries in constructors/`@PostConstruct`.
- JVM GC/initial heap sizing, CPU frequency scaling, and tiered compilation.
- DB served by caches from a prior job or contending with concurrent workloads.
- Remote worker pod readiness not necessarily matching broker consumer registration.

Every benchmark must record **pod/node/image**, JVM, database version, cache state, input snapshot, query plans, and worker count. Without these details, "warm-up cut runtime by 40%" could merely be an image cache hit or an idle node.

## 4. JVM Warm-Up: Class Loading, JIT, and Tiered Compilation

HotSpot JVM does not execute every code path at peak speed immediately after `main()`:

1. Classes are loaded and verified on demand.
2. Methods may start interpreted or lightly compiled.
3. JIT/tiered compilation profiles execution and recompiles hot paths at higher optimization tiers.
4. Optimized code and inline caches can raise throughput after initial iterations.
5. GC cycles, allocations, branch profiles, and object diversity can cause throughput fluctuations.

### 4.1. Reading the Throughput Curve

~~~text
rows/s
  ^
  |                         ____________ steady band
  |                    ____/
  |               ____/
  |         _____/
  |________/
  +----------------------------------------> time since processing started
       JVM/app       warm-up      steady
~~~

This diagram is **illustrative only**. Not every job ramps upward: many hit peak speed immediately, while others slow down due to DB cache churn, GC, or contention. **Never label any ramp slope "JIT" without profiler/compilation evidence.**

### 4.2. Warm-Up Must Exercise Representative Code Paths

Running 1,000 integer additions before a job does not warm JSON parsing, JDBC row mapping, serializers, or SQL writers. To observe real JIT effects, warm-up must exercise **the same code paths and representative data**, without producing duplicate business side effects.

Safer approaches:

- Benchmark on **staging** with an isolated snapshot, never writing to production tables.
- Separate **side-effect-free read/compute warm-up** from real runs; never assume read-only warm-up warms writer/JDBC commit paths.
- Use Java Flight Recorder (JFR), JIT compilation logs, CPU profiles, and GC logs to verify which phase truly consumes time.
- For short jobs, include warm-up inside the SLA budget instead of discarding it to make benchmark charts look good.

### 4.3. Tools That Can Alter Startup

| Technique | Goal | Trade-off |
|---|---|---|
| **Class Data Sharing (CDS/AppCDS)** | Reduce part of class-loading/memory cost | Requires matching archive/runtime setup; gains must be measured |
| **Spring AOT** | Pre-compute configuration/bean metadata | Version-specific support/limits; native reflection/resource hints |
| **GraalVM Native Image** | Cut JVM startup/footprint for many workloads | Different GC, peak throughput, native compatibility, and build complexity |
| **CRaC / checkpoint restore** in supported environments | Restore process from a post-init snapshot | File descriptors/connections/threads/secrets require lifecycle hooks; never assume old DB connections stay valid |
| **Long-lived workers** | Amortize JVM/connection startup across jobs | Idle resource cost; requires stale-connection handling and leak prevention |

No single technique fits all jobs. For a job running every 15 minutes, long-lived workers may make sense; for a once-nightly job, optimizing image pulls, app startup, and measuring true wall time beats keeping hundreds of pods idling.

## 5. Spring Boot Lifecycle: "Started", "Ready", and Jobs Running on Startup

In Spring Boot, lifecycle milestones are commonly observed via `ApplicationStartedEvent` and `ApplicationReadyEvent`. `ApplicationStartedEvent` fires after context refresh but **before** `ApplicationRunner`/`CommandLineRunner`; `ApplicationReadyEvent` fires **after** those runners complete.

This distinction is frequently misunderstood when Spring Boot auto-launches a Spring Batch job.

### 5.1. Startup Events Do Not Automatically Prove a Worker Is Ready

~~~mermaid
flowchart TD
    A["main() / SpringApplication.run"] --> B[Create ApplicationContext / initialize beans]
    B --> C[ApplicationStartedEvent]
    C --> D[ApplicationRunner / CommandLineRunner]
    D --> E[ApplicationReadyEvent]
    E --> F{Can worker actually process work?}
    F -->|Yes| G[Readiness / consumer-healthy]
    F -->|Not yet| H[Wait for broker, metadata DB, custom readiness]
~~~

If an `ApplicationRunner` launches a job **synchronously** and blocks until completion, `ApplicationReadyEvent` may fire **after the entire job finishes**, making it invalid as a measure of "app ready time before job execution". With asynchronous launches, the event fires earlier while the job is still running; track execution separately.

Spring Boot 3.x supports auto-launching Spring Batch jobs through runner infrastructure when enabled and configured; when upgrading versions or changing configuration, **verify who actually launches the job and at what stage**. Never let both Boot auto-launch and a scheduler/API/second runner launch the same job twice.

### 5.2. Agree on Timestamp Conventions Upfront

Record three milestone groups in structured logs:

- `processStart`: when the runtime/orchestrator starts the process, or `mainEnteredAt` if instrumented only inside Java.
- `appStarted/ready`: Spring lifecycle events with event name and timestamp.
- `jobRequested/jobStarted/firstChunkCommitted/jobCompleted`: **job execution** milestones correlated by `jobExecutionId`.

Never subtract `System.nanoTime()` values from **two different JVMs**. Monotonic clocks are valid only for durations **within the same process**; for end-to-end timing across scheduler/manager/worker, use synchronized UTC timestamps, trace spans, or central orchestrator measurements.

## 6. Measuring Spring Startup Properly in Code

Example capturing `main()`, `ApplicationStartedEvent`, and `ApplicationReadyEvent`:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class BatchApplication {
    // Used for single-JVM measurement starting from class initialization.
    static final long MAIN_CLASS_INIT_NANOS = System.nanoTime();

    public static void main(String[] args) {
        SpringApplication.run(BatchApplication.class, args);
    }
}
~~~

~~~java
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.boot.context.event.ApplicationStartedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class StartupMilestoneLogger {
    private static final Logger log =
            LoggerFactory.getLogger(StartupMilestoneLogger.class);

    @EventListener
    public void onStarted(ApplicationStartedEvent event) {
        logMilestone("spring_started");
    }

    @EventListener
    public void onReady(ApplicationReadyEvent event) {
        logMilestone("spring_ready_after_runners");
    }

    private static void logMilestone(String milestone) {
        long elapsed = System.nanoTime()
                - BatchApplication.MAIN_CLASS_INIT_NANOS;
        log.info("milestone={} elapsed_ms={}", milestone,
                TimeUnit.NANOSECONDS.toMillis(elapsed));
    }
}
~~~

Both classes sit in the same package (or add appropriate imports); this illustrates a Spring Boot app using SLF4J and event listeners. **`MAIN_CLASS_INIT_NANOS` measures from class initialization**, not from Kubernetes pod scheduling, container start, or full JVM launch. To capture complete *process* startup, pull timestamps from the container runtime/orchestrator.

This approach yields clear internal milestones. Its limitation is that `ApplicationReadyEvent` **does not guarantee consumer-readiness**. If a worker still waits on broker subscriptions or async custom resources, add a dedicated readiness gate; if a job runs synchronously in a runner, the ready event fires after the job.

### 6.1. Spring Boot `ApplicationStartup` and Profilers

Spring Boot supports tracking startup steps (such as `ApplicationStartup`/`BufferingApplicationStartup` in supporting versions) and integrates with Actuator/JFR. These tools help uncover:

- Expensive bean creation or classpath scanning.
- Long-running migrations or config initialization.
- Framework/config/proxy generation overhead.
- Blocking threads or I/O inside factory methods.

Avoid running heavy profilers on every production pod if overhead outweighs the benefit. Choose sampling/profiling per environment and cross-check against external **wall-clock** timings.

## 7. Measuring Time to First Successful Chunk in Spring Batch

A worker reporting "ready" on its health endpoint yet unable to read the snapshot or commit its first chunk **has not proven the pipeline works**. To measure useful startup latency, track the time from `StepExecution` start until the first chunk completes successfully.

### 7.1. Concurrency-Safe Listener Across Worker Executions

Spring Batch 5.x example:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public class FirstSuccessfulChunkListener
        implements StepExecutionListener, ChunkListener {

    private final MeterRegistry registry;
    private final ConcurrentMap<Long, Long> starts =
            new ConcurrentHashMap<>();

    public FirstSuccessfulChunkListener(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void beforeStep(StepExecution stepExecution) {
        Long id = stepExecution.getId();
        if (id != null) {
            starts.put(id, System.nanoTime());
        }
    }

    @Override
    public void afterChunk(ChunkContext context) {
        StepExecution stepExecution =
                context.getStepContext().getStepExecution();
        Long id = stepExecution.getId();
        if (id == null) {
            return;
        }

        // Atomic remove: record a sample only for the first successful chunk
        // of each StepExecution, even when multiple chunks run concurrently.
        Long started = starts.remove(id);
        if (started != null) {
            registry.timer(
                    "batch.step.first.successful.chunk",
                    "step", stepExecution.getStepName())
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);
        }
    }

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        Long id = stepExecution.getId();
        if (id != null) {
            starts.remove(id);
        }
        return null; // Preserve existing ExitStatus.
    }
}
~~~

Registering the listener on a chunk step (builder snippet; other beans supplied by the application):

~~~java
return new StepBuilder("workerStep", jobRepository)
        .<InputRow, OutputRow>chunk(200, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .listener((StepExecutionListener) firstSuccessfulChunkListener)
        .listener((ChunkListener) firstSuccessfulChunkListener)
        .build();
~~~

`InputRow`/`OutputRow` are application DTOs; this snippet sits inside a configuration method where `jobRepository`, `transactionManager`, `reader`, `processor`, `writer`, and `firstSuccessfulChunkListener` exist. Explicit interface casts avoid overload ambiguity when a class implements both listener interfaces.

### 7.2. What Does This Metric Prove?

- `beforeStep` marks **execution start**, not the full span from scheduler request to worker process creation.
- `afterChunk` fires after a chunk succeeds in the chunk lifecycle; it is a **proxy for the first completed chunk**, not proof that external API/message/file side effects outside the transaction are durable.
- `starts.remove(id)` ensures **at most one sample per `StepExecution`**, avoiding double-counting when a step is multi-threaded. `ConcurrentMap` prevents races across concurrent executions in the same process.
- `afterStep` cleans up entries if a step fails early with zero successful chunks. Process crashes discard the in-memory map; **never use this metric as a checkpoint**.
- Use low-cardinality `stepName` tags; **never put `stepExecutionId` as a label on long-lived time series**. Put IDs in logs/traces for per-run debugging.

This metric measures **step-start → first-successful-chunk latency**, not scheduler → first chunk. To measure end-to-end, add job-requested/queue-dispatch timestamps and correlation IDs across manager and worker. If a singleton listener spans multiple job instances, `StepExecution` IDs still separate executions; if multiple independent `JobRepository` instances generate overlapping IDs inside one JVM, key by repository identity as well or scope the listener per job/step.

### 7.3. What to Measure When a Job Has No Chunks

Tasklet steps lack a chunk lifecycle, so measure **tasklet-start → tasklet-complete** or a custom business milestone. For a job running a single set-based SQL `INSERT ... SELECT`, time to first chunk is **meaningless**; measure time to first committed SQL unit or time to completion instead.

## 8. Warm-Up and Readiness: Distinguish "Alive", "Ready", and "Productively Working"

A worker service passes through three states:

1. **Process alive:** JVM is running and HTTP health endpoints can respond.
2. **Service ready:** broker consumers/subscriptions and required dependencies are ready to accept work per contract.
3. **Productively processing:** worker loads the right `StepExecution`, reader/messaging/DB work, and the first chunk has committed.

These states **are not automatically equivalent**. A health endpoint checking only JVM liveness does not prove the worker has the right metadata DB or can process assigned messages.

### 8.1. Rules for Standalone Managers and Workers

- A manager can start early if a durable broker queue buffers requests safely, yet it must handle timeouts and status tracking while workers have not subscribed; never assume publish success equals execution start.
- Workers must configure `JobRepository` pointing to the shared DB/schema used by the manager when required by the architecture. Using `ResourcelessJobRepository` or a separate metadata store breaks remote architectures requiring shared metadata.
- Readiness should reflect dependencies **necessary** to accept work, whereas liveness must not fail simply because a shared DB/broker is temporarily slow—otherwise pods restart en masse during a shared outage.
- On shutdown, stop accepting new work, drain in-flight work per policy, finish/roll back transactions, and only then close connections.
- A high queue backlog right after deployment **does not prove workers are slow**: workers might still be unready or in JVM/startup warm-up.

**A readiness gate is not a distributed lock or exactly-once guarantee.** Even after probes pass, brokers can redeliver, networks can drop, and executions can restart. Idempotency and restart safety remain mandatory.

## 9. JDBC Connection Pools: How Early Should You Warm Them?

With JDBC, workers do not necessarily hold authenticated connections when the JVM reports started. HikariCP can pre-open connections, create them on demand, or validate them per configuration. The first connection borrow may pay for DNS, TCP/TLS, database authentication, driver startup, and connection validation.

### 9.1. Illustrative Configuration for Long-Lived Workers

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://business-db.internal:5432/batch
    hikari:
      pool-name: business-worker-pool
      maximum-pool-size: 8
      minimum-idle: 2
      connection-timeout: 30000
      validation-timeout: 5000
      max-lifetime: 1800000
      keepalive-time: 120000
management:
  endpoint:
    health:
      probes:
        enabled: true
~~~

Values are **illustrative of capacity**; verify against pod counts, concurrency, database headroom, DB/network idle timeouts, and Hikari version. `maximumPoolSize=8` is a cap **per pool/pod**, not cluster-wide. `minimumIdle=2` is the target idle count, **not a guarantee that two warm connections already exist when the first message arrives** unless readiness/warmup policies enforce it.

Running 20 worker pods with `minimumIdle=5` targets 100 idle connections across the cluster even when idle. Keeping pools warm has a **fixed cost** while no workload runs. On DB servers with `max_connections` limits, include manager pools, metadata pools, APIs, and rolling deployment surges before raising `minimumIdle`.

### 9.2. A Purposeful DB Connectivity Ping

A worker can run a lightweight query to verify **the business database is reachable**, such as `SELECT 1`. In Spring Boot 3.x, an `ApplicationRunner` can do this **before `ApplicationReadyEvent`**:

~~~java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class BusinessDatabaseConnectivityCheck
        implements ApplicationRunner {
    private final JdbcTemplate businessJdbcTemplate;

    public BusinessDatabaseConnectivityCheck(
            @Qualifier("businessJdbcTemplate")
            JdbcTemplate businessJdbcTemplate) {
        this.businessJdbcTemplate = businessJdbcTemplate;
    }

    @Override
    public void run(ApplicationArguments args) {
        Integer ok = businessJdbcTemplate.queryForObject(
                "SELECT 1", Integer.class);
        if (!Integer.valueOf(1).equals(ok)) {
            throw new IllegalStateException("Business DB unavailable");
        }
    }
}
~~~

This is an **example for deployments where the database is a mandatory startup dependency**, not advice to run SQL from every pod in all situations. The application must supply the `businessJdbcTemplate` bean wired to the right datasource. If another `ApplicationRunner` auto-launches jobs, runner ordering must be explicitly controlled and tested; **never assume the ping runner runs before the job** just because both are runners.

Crucially, `SELECT 1` proves only that a connection can run **one trivial query**—**not** that metadata schemas match, permissions allow updates on business tables, query plans are warm, constraints are valid, or chunks can commit.

### 9.3. Warm Both the Business Pool and Metadata Pool?

When manager/workers use remote partitioning, `JobRepository` requires a shared metadata store. You can measure separately:

- `metadata_pool_acquire_ms` for loading/updating `StepExecution`.
- `business_pool_acquire_ms` for readers/writers.
- `first_business_query_ms` and `first_metadata_query_ms` when needed.

When both pools point to **the same database instance**, total connections still share the same server ceiling. Never configure two 20-connection pools and assume "total connections = 20".

### 9.4. Prewarm Is Not Liveness

`connectionTimeout` bounds connection borrowing time, not query, transaction, or network timeouts. During temporary DB slowness, never tie liveness probes directly to the DB—otherwise all workers restart simultaneously and trigger a **thundering herd** of reconnects.

Readiness should reflect ability to accept work; for workers running message listeners outside HTTP Services, **passing an HTTP readiness probe does not stop a broker from delivering messages**. To prevent receiving requests before pools/schemas/consumers are ready, gate listener/consumer startup directly.

## 10. Database Caches, SQL Plans, and Artificial "Warm Queries"

A first query run can be slow because data/index pages are absent from PostgreSQL shared buffers or the OS page cache. After one scan, pages may stay cached, making the second run faster without any Java code changes.

### 10.1. When Does a Warm Cache Actually Help?

- Repeated jobs touching **the same small key/index set**, such as heavily queried dimension/reference tables.
- Selective indexed queries repeatedly hitting the same pages.
- Multiple jobs sharing cached reference data without exhausting memory.

Conversely, a single scan over hundreds of GBs of data can **churn caches**; prewarming the whole dataset merely shifts the I/O **before** the job instead of reducing total useful I/O.

### 10.2. Measure Cache Effects Instead of Guessing

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, snapshot_key
FROM incoming_payments
WHERE snapshot_key = 'test-snapshot'
  AND id >= 10000
  AND id < 20000
ORDER BY id;
~~~

This SQL assumes a test table with matching columns; **do not create new tables** in your workspace. `EXPLAIN ANALYZE` **executes the query**, so run it on staging or in a safe window. Inspect `shared hit/read`, plans, row counts, and latencies; a faster second run does not prove database caching alone caused the difference, since JVM, driver, and network states can also shift.

PostgreSQL offers extensions like `pg_prewarm` in supported environments, but do not automatically scan production caches before every job. Weigh **buffer eviction**, disk I/O, DBA approval, and whether prewarming slows down critical online workloads.

### 10.3. Query Plans and Metadata Startup

Prepared statements, server-side preparation, and plan caches can make subsequent queries behave differently from the first, depending on PostgreSQL, driver, session, and SQL shape. A slow first query can also stem from:

- Initial connection/TLS/auth setup.
- Driver prepare threshold settings and metadata lookups.
- Stale database statistics or suboptimal query plans.
- Table/index bloat and cold storage caches.
- Lock waits caused by concurrent transactions.

**Never "fix" slow startup by issuing a test `INSERT` on the business DB and rolling it back**: even when rolled back, it touches indexes, generates WAL, and can trigger sequences/triggers without simple rollback semantics—it is not a harmless warm-up.

## 11. Brokers, Object Storage, and Application Caches

Not all startup slowness lives in the JVM or JDBC:

| Dependency | First-Time Cost | What to Measure |
|---|---|---|
| RabbitMQ/JMS/Kafka client | DNS, TCP/TLS, auth, channel/consumer setup | Time to connected/subscribed, failed reconnects |
| Object storage | DNS/TLS, metadata/listing, first GET/PUT latency | First-request p95 and sustained requests/s |
| Filesystem | Mounts, permissions, metadata lookups, cold file reads | I/O queue, latency, page cache |
| Secrets/config service | Token retrieval, decryption, refresh | Startup latency and retry/backoff |
| HTTP/gRPC downstream | Connection pool, TLS, discovery, auth | First-request vs. steady-request latency |
| Application in-memory cache | Loading catalogs/reference data | Bytes loaded, memory footprint, invalidation, correctness |

### 11.1. Message Consumer Readiness

A message client being "connected" does not mean it has **subscribed and is ready to consume**. For remote partitioning workers, verify:

1. The consumer is bound to the right queue/topic/version contract.
2. The worker holds the required `StepLocator` and worker step beans.
3. The metadata DB contains the `StepExecution` referenced by incoming requests.
4. Schemas/serializers match the request version.
5. Consumers have capacity and broker delivery/ACK/retry policies are sound.

Never send "dummy" requests pointing to a non-existent `stepExecutionId` just to warm `StepExecutionRequestHandler`: workers may fail, route to DLQs, and pollute dashboards.

### 11.2. Reference Data Caches

Preloading **versioned**, frequently accessed reference data can keep processors from querying DBs/APIs per item. However:

- Caches need clear data sources and version/cutoff boundaries.
- If each worker loads a 1 GB dictionary, 20 replicas require 20 GB RAM and create an I/O burst.
- Cache eviction and restarts must produce identical results; never use unverified caches for billing/reconciliation.
- Mutating reference data mid-job can cause partition 1 and partition 2 to compute against **different versions**; enforce snapshots or version contracts.

If warming a cache takes 60 seconds only to shave 10 seconds off processing, it worsens end-to-end latency for single-run jobs.

## 12. Long-Lived Workers vs. Ephemeral Pods Per Job?

Both models fit depending on frequency and SLAs.

### 12.1. Ephemeral Pod Per Run Model

~~~text
Scheduler → Kubernetes Job
   → schedule pod → image pull → JVM/Spring startup
   → connect metadata/broker/DB → process → exit
~~~

Pros: workload isolation, zero idle resources, easy per-job image/config pinning. Trade-off: **every run pays startup cost** and faces variance in node provisioning and image pulls. Suits large, infrequent workloads where startup can be scheduled ahead if SLAs permit.

### 12.2. Long-Lived Worker Deployment Model

~~~text
Worker Deployment (ready, consumers active)
         ↑               ↑
Manager Job 1          Manager Job 2
         └──── Broker / metadata ────┘
~~~

Pros: amortizes JVM/Spring/DB/broker connection startup across many jobs; short jobs see lower TTFSC. Trade-off: idle pool/CPU/memory cost, stale connections, aging caches, rolling-deploy version compatibility, and risk of workers leaking state across `StepExecution`s.

### 12.3. Break-Even Formula

Let:

- `S`: startup overhead per run if spawning new processes.
- `R`: useful processing duration once workers are steady.
- `F`: number of runs in an operational period.
- `C_idle`: cost of keeping workers warm throughout that period.

For **per-job latency**, if `S` is large compared to `R`, long-lived workers yield clear gains. For **infrastructure cost**, compare total idle CPU/memory/pool cost `C_idle` against restart cost `F×S` (converted to consistent cost units), alongside SLAs and operational risk.

Never add seconds directly to dollars; keep **time**, **resource cost**, and **SLA budgets** separate in your analysis.

### 12.4. Latency When Autoscaling from Zero

A scale-to-zero worker pool saves resources, yet the first request must wait for:

\[
T_{\mathrm{first\ result}}\gtrsim
T_{\mathrm{scale\ trigger}}+
T_{\mathrm{node/pod/start}}+
T_{\mathrm{worker\ ready}}+
T_{\mathrm{first\ commit}}
\]

If a broker queue buffers requests safely, messages are not lost, though first-job SLA and queue age rise. An HPA watching worker CPU **cannot detect new work when workers are at 0 without an event-driven scaler or external signal**; trigger scaling on queue depth/age or job schedules.

Never evaluate autoscaling solely by final pod count. Record timestamps for scale signal, pod scheduled, image pulled, ready, consumer subscribed, first chunk committed, and steady throughput.

## 13. Kubernetes: Worker Startup, Liveness, and Readiness

For a **long-running worker Deployment**, probes prevent Kubernetes from killing slow-starting processes prematurely:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-partition-worker
spec:
  replicas: 3
  selector:
    matchLabels:
      app: batch-partition-worker
  template:
    metadata:
      labels:
        app: batch-partition-worker
    spec:
      containers:
        - name: worker
          image: example/partition-worker:1.0.0
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              memory: 1024Mi
~~~

This is an **illustrative manifest**; the image is not a real deployment artifact. It requires Spring Boot Actuator/probes enabled with matching ports/paths; never copy timeouts/resources verbatim to production without measuring. `startupProbe` instructs Kubernetes to **hold off liveness/readiness checks until startup succeeds**, giving slower startups time before liveness triggers a restart.

**Important limitation:** Kubernetes readiness probes control inclusion in **Service endpoints**. Workers pulling messages directly from a broker **do not rely on Service routing**, so `readiness=false` **does not automatically stop consumers from receiving requests**. Synchronize message listener start/stop with dependency readiness or configure independent work-acceptance gating.

### 13.1. Why Liveness Must Not Depend on the DB or Broker

If a 60-second database outage flips liveness to `FAILED` across 50 pods, Kubernetes may restart every worker—causing a reconnect and image-pull storm that worsens the outage. Liveness should reflect **unrecoverable process failure**; readiness and consumer gating handle temporary dependency outages per recovery policy.

For workers holding in-flight transactions, shutdown must enforce bounded drain times, stop pulling new work, and rely on **idempotency/restart** if a pod is killed before commit.

### 13.2. Managers as Kubernetes Jobs, Not Worker Services

A one-shot manager can run as a Kubernetes `Job`:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: payment-batch-manager-20261125
spec:
  backoffLimit: 1
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: manager
          image: example/payment-batch-manager:1.0.0
          env:
            - name: SPRING_BATCH_JOB_ENABLED
              value: "true"
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              memory: 1024Mi
~~~

This manifest illustrates only the **one-shot lifecycle**, omitting `JobParameters`, secrets, datasources, broker credentials, workload identity, and job selection. The application must supply **fixed identifying `JobParameters`** for the snapshot and ensure a single well-defined job launch mechanism. Depending on Spring Boot Batch auto-run configuration, `SPRING_BATCH_JOB_ENABLED` may need to be paired with explicit job name and parameter settings.

**Kubernetes Job retries are container/workload retries**, not automatic Spring Batch `JobInstance` restarts. If a recreated manager pod launches with fresh parameters, it creates a new execution and risks duplicate side effects. Define a clear contract linking scheduler run IDs, `JobInstance`, checkpoints, and business idempotency.

### 13.3. Do Not Confuse Manager "Ready" with Job "COMPLETED"

A batch manager that runs to completion and exits may **not need an HTTP readiness endpoint** like a long-running service. Monitor Kubernetes `Job` conditions, process exit codes, and Spring Batch `JobExecution`/`ExitStatus` per operational design. Boot's `ApplicationReadyEvent` does not certify batch completion unless your application deliberately ties those lifecycles together and verifies it.

## 14. Startup Time, Partition Skew, and Job Wall-Clock

In partitioned jobs, total runtime is governed by **the slowest finishing partition**, not just the average worker:

~~~text
manager creates 8 partitions
  worker A (already warm): partition 0 → 40s
  worker B (new pod):      boot 15s + partition 1 → 65s
  worker C (already warm): partition 2 → 35s
  worker D (new pod):      boot 18s + partition 3 → 52s
  ... remaining partitions

Job cannot complete until all required partitions complete.
~~~

If workload is skewed (one partition holds 50% of the data), speeding up startup for three idle workers will not help the heaviest partition. Effective scaling requires measuring **worker startup distribution**, partition skew, scheduling fairness, and DB/CPU contention.

### 14.1. Separating Fixed Overhead from Processing Speed

A simple model:

\[
T_{\mathrm{total}} \approx S+\frac{N}{R_{\mathrm{steady}}}
\]

Here `S` is fixed overhead actually sitting on the critical path, `N` is item count, and `R_steady` is steady-state throughput. When `N` is small, cutting `S` often pays off more than raising `R_steady`. When `N` is large, raising `R_steady` tends to dominate.

**Do not apply this formula unadjusted when worker startups overlap, partition skew is severe, or the DB is saturated.** In parallel partitioning, track the critical path / slowest worker and overlapping phases.

### 14.2. Warm Workers Cannot Rescue Downstream Bottlenecks

If PostgreSQL WAL/disk or hot-row locks cap throughput at 10,000 rows/s, keeping 100 warm worker JVMs only creates 100 connection pools and more contending transactions. **Warm-up eliminates startup overhead**, not downstream capacity limits.

Scale worker counts only after measuring throughput alongside CPU, I/O, locks, and pools; never judge warming solely by first-request JVM latency.

## 15. Benchmarking Cold Start vs. Warm Start Without Fooling Yourself

Valid benchmarks separate **app warm/cold** from **data cache warm/cold**. Restarting the JVM while PostgreSQL shared buffers, OS page caches, and broker connections stay warm is **not** a full-system cold start.

### 15.1. Four Run Profiles to Distinguish

| Test Profile | Worker/JVM | DB Cache | Purpose |
|---|---|---|---|
| **A: App cold, DB warm** | Fresh JVM/process | Data caches warm | Measure app startup, classloading/JIT, connection setup |
| **B: App warm, DB warm** | Long-lived process, exercised codepaths | Caches warm | Best-case baseline throughput and job latency |
| **C: App cold, DB cold-ish** | Fresh JVM/process | DB/OS caches hold little of dataset | Approximate post-reboot / major deploy state in controlled staging |
| **D: App warm, DB cold-ish** | Long-lived process | Uncached dataset | Separate data/I/O bottlenecks from JVM warm-up |

`Cold-ish` highlights that **it is hard to engineer a truly "100% cold database"** manually. Never drop OS caches, restart production PostgreSQL, or disable system caches for benchmarks; perform DB-wide cache resets only in staging/lab environments with proper operational approval.

### 15.2. Same Snapshot and Write Target

For jobs writing business data:

- Use an **immutable input snapshot** and the same set of business IDs.
- Reset the target consistently before every run: empty for `INSERT only`, or cleanly reset/reseeded in staging when benchmarking UPSERTs.
- Hold schema, indexes, query plans, JDK, JDBC driver, Spring Boot/Batch versions, and transaction policies constant.
- Record worker pod counts, CPU/memory requests/limits, image cache state, and node placement.
- Never let a warm-up run **populate the target** so later runs merely execute `DO NOTHING`; fake throughput climbs only because real writes stopped happening.
- Verify unique keys and checksums of **committed outcomes**, not just `writeCount`.

### 15.3. Timeline Milestones to Capture

~~~text
t0  Scheduler triggers run
t1  Pod scheduled / process started
t2  Spring ApplicationStartedEvent
t3  Spring ApplicationReadyEvent (may occur after runner)
t4  Worker consumer subscribed + metadata/business deps ready
t5  Manager dispatches first StepExecution request
t6  Worker begins StepExecution / first item read
t7  First successful chunk completes
t8  Throughput enters predefined steady band
t9  Last required partition completed
t10 Manager reports final job outcome
~~~

Not every job follows **this exact linear order**: `t4` can precede `t3` if message listeners auto-start during context refresh; `t5` can precede `t4` when queues buffer requests; workers may already be running before `t0`. **Log timestamps by event name and inspect actual order** instead of forcing the system into an idealized timeline.

### 15.4. Defining Steady State Verifiably

Illustrative operational definition (tailor to your data):

> The system reaches steady state when committed unique items/s across at least three consecutive 30-second windows stays within ±10% of the run's median, **and** CPU, DB, GC, and queue backlog are not shifting sharply.

This is an **illustrative criterion**, not a Spring Batch standard. For jobs lasting only 10–20 seconds, never claim a "90-second steady state"; report **total wall-clock time** and time-to-first-commit instead. With skewed partitions, throughput shifts may reflect data difficulty rather than warm-up; analyze per partition/phase.

### 15.5. Benchmark Matrix

| Run | Workers | Process State | Snapshot/DB State | Primary Metrics |
|---|---:|---|---|---|
| 1 | 1 | Cold | Target reset | TTFSC, job wall-clock |
| 2 | 1 | Warm | Target reset | Warm-up delta and committed rate |
| 3 | 4 | Cold | Target reset | Startup fan-out, pod scheduling p95 |
| 4 | 4 | Warm | Target reset | Steady throughput, DB contention |
| 5 | 8 | Cold | Target reset | Pod/resource ramp and queue lag |
| 6 | 8 | Warm | Target reset | Did throughput rise or did locks/WAL saturate? |

Each row is an **experimental scenario**, not a result. Repeat runs and report medians alongside p95/p99 startup distributions. Observing a faster second run once is insufficient to blame **JIT** as the root cause.

### 15.6. Benchmark Report Fields

| Category | Fields to Capture |
|---|---|
| Build & runtime | Image digest, Spring Batch/Boot, JDK, architecture, CPU/memory limits |
| Orchestration | Scheduler timestamp, pod pending/pull/start, node placement, surge |
| Boot startup | `ApplicationStartedEvent`, `ApplicationReadyEvent`, runner/job autolaunch mode |
| Worker readiness | Consumer subscribe time, metadata/business DB connection health |
| Batch timeline | Job/`StepExecution` ID, first chunk, first commit, last partition, total wall time |
| Throughput | Unique committed items/s, rolling rate, p50/p95 ramp duration |
| JDBC | Hikari active/idle/pending, acquisition p95, query latency |
| Database | Buffer hit/read, WAL/IO, lock wait, CPU, connection headroom |
| JVM | Class loading/JIT/GC as needed, heap, CPU throttling |
| Business | Input snapshot key, unique target keys, checksum, restart pass/fail |

## 16. Reading Benchmark Numbers: Same Steady Throughput, Different SLA

Suppose two configurations both reach 25,000 records/s once warm, yet each run processes only 200,000 records:

| Illustrative Metric | Configuration X | Configuration Y |
|---|---:|---:|
| Startup and readiness on critical path | 30 s | 5 s |
| Useful processing at steady rate | 8 s | 8 s |
| Finalization / reconciliation | 2 s | 2 s |
| **Wall-clock (assuming serial phases)** | **40 s** | **15 s** |
| Steady-state throughput | 25,000/s | 25,000/s |

Configuration Y improves the SLA **without raising warm throughput**—achieved via pre-warmed workers, faster image pulls, trimming unnecessary initialization, or controlled connection readiness.

With 100 million records, processing runs for minutes to hours; saving 25 seconds on startup matters far less than improving database throughput by 10% or eliminating partition skew. **Optimization priorities depend on job duration and SLOs, not a gut feeling that "startup feels slow".**

### Multi-Pod Warm-Up Cost

If one worker needs 10 seconds of CPU-bound warm-up and you launch 40 pods simultaneously, aggregate ramp-up CPU demand can trigger **node CPU throttling**, stretching warm-up for every pod. Staggered ramp-up at a bounded pace can stabilize the cluster and yield better **time-to-full-capacity** than booting 40 JVMs at once.

Never guess an optimal pod count from an example: measure CPU throttling, scheduling, image pull times, and time-to-consumer-ready across replica counts.

## 17. When Can Startup Optimization Hurt?

| Tempting Shortcut | Real-World Risk | Verified Solution |
|---|---|---|
| Every pod warms pool up to `maximumPoolSize` | Database runs out of connections during scale/rolling deploy | Budget `maxReplicas × pools` plus headroom |
| Run full-table scans to "warm the cache" | Consumes I/O and evicts hot data of other apps | Warm only small, proven-beneficial reference sets |
| Run writer `INSERT/UPDATE` then roll back to warm | Sequence/WAL/trigger/lock side effects and DB load | Use staging or side-effect-free codepath warm-up |
| Auto-launch jobs from multiple replicas | Duplicate `JobExecution`s or duplicate business writes | Single launch authority, identifying parameters/idempotency |
| Tie liveness to the database | DB outage causes cluster-wide restart storm | Keep liveness process-focused; separate readiness/consumer gating |
| Keep all workers permanently warm | Wastes CPU/memory/connections | Calculate break-even vs. SLA/cost; add idle scaling policies |
| Strip logging and health checks | Loses visibility into real readiness/timeouts | Use targeted sampling/metrics; keep essential checks |
| Infinite retries when broker/DB isn't ready | Stretches startup, spams dependencies and DLQs | Bounded backoff/jitter and clear status reporting |
| Mutable singleton caches shared across partitions | Races and inconsistent data across jobs | Immutable/versioned caches or proper `@StepScope` |
| Disable durability/unique constraints for faster first chunk | Data loss or duplicate processing on crash | Keep business invariants; optimize SQL/IO instead |

### Faster Startup Does Not Mean Safer

A worker might skip schema checks to report ready early, only to crash when loading its first `StepExecution`. A manager might dispatch requests before matching consumer versions subscribe; queue backlog grows while dashboards proudly report "app ready = 2 s".

**Proper optimization shortens the critical path while preserving every precondition before accepting work.** Keep enough logs and metrics to expose dependency failures and verify contract-compliant recovery.

## 18. Retries, Restarts, and Warm State Must Never Become the Source of Truth

Warm-up creates caches, pooled connections, JIT-compiled code, or in-memory reference data. None of those are **persistent Spring Batch checkpoints**.

### 18.1. When a Worker Crashes After Warming Up

The replacement worker may:

- Re-run JIT compilation and class loading from scratch.
- Open fresh connection pools and broker subscriptions.
- Receive an in-progress `StepExecution`.
- Re-read committed or uncommitted chunks depending on `JobRepository`/business transaction boundaries.

**Business results must stay identical** even though prior caches, JIT state, and pooled connections vanished. You need:

1. Fixed identifying `JobParameters` and immutable input snapshots.
2. Persisted `ExecutionContext`/`ItemStream` checkpoints per model.
3. Readers with deterministic sort keys/snapshots independent of old in-memory cursors.
4. Idempotent writers when items or chunks replay.
5. Confirmation that old workers truly stopped, or fencing/leases where work units might overlap.
6. Reference caches **versioned** per job instance so restarts do not silently swap data versions.

### 18.2. Changing Code Between Restarts Can Break Checkpoints

Suppose an old reader was named `ordersReaderV1` and a new release renames it `ordersReaderV2`. Keys in `ExecutionContext` may no longer match; even if the new release starts faster, restarting can miscount or duplicate records.

Never rename jobs, steps, readers, or partitions casually when older instances may need to resume. Rolling upgrades across workers require migration/restart drills and drain plans, not just deploying a new image.

### 18.3. Which Resource Owns Metadata vs. Business Output?

If the business DB, metadata `JobRepository`, broker, and object storage are separate resources, never assume atomic commits across all of them. A worker may commit business outputs and crash before metadata/ACK updates persist. Warm-up and `startupProbe` **do not prevent** this failure mode.

An idempotent PostgreSQL example:

~~~sql
INSERT INTO processed_events
    (snapshot_key, event_id, payload)
VALUES
    (:snapshotKey, :eventId, :payload)
ON CONFLICT (snapshot_key, event_id) DO NOTHING;
~~~

This **illustrative SQL** assumes `processed_events` has a unique constraint `(snapshot_key,event_id)` and immutable snapshot payloads. `DO NOTHING` does not flag duplicate IDs carrying altered payloads; add checksum/version validation if required by the business contract.

### 18.4. Naming States Accurately

A passing worker readiness check does not mean `StepExecution` is `COMPLETED`. A broker ACK does not guarantee business effects finished in every topology. JVM startup/health are **operational states**, whereas Spring Batch `BatchStatus`/`ExitStatus` and business reconciliation are distinct sources of truth.

## 19. Runbook When the First Job After Deploy Is Very Slow

### Step 1 — Capture Timestamps and Identities

Collect scheduler trigger time, pod schedule/start times, image digest, Java/Boot/Batch versions, `ApplicationStartedEvent`, `ApplicationReadyEvent`, worker subscribe time, `jobExecutionId`, `stepExecutionId`, and first successful chunk.

### Step 2 — Confirm It Is Truly a Cold-Start Delay

Compare two runs over **the exact same input snapshot and target state**. If run 2 merely hits `DO NOTHING` on already-written data, they are two different workloads; you cannot claim warm-up helped.

### Step 3 — Classify Which Layer Is Slow

- **Pod Pending / ImagePullBackOff:** scheduler/node capacity, registry/network/image size.
- **JVM / Bean initialization:** class loading, bean creation, startup runners, schema migrations.
- **First DB connection:** DNS/TLS/auth, Hikari acquisition/creation, DB saturation.
- **First SQL:** buffer/cache misses, SQL plans, locks, I/O—do not blame JIT automatically.
- **Consumer not ready:** broker connect/subscribe, schemas/serializers, metadata DB.
- **First chunk slow, later chunks fast:** possibly JIT/cache/pool warm-up or heavier leading data.
- **All chunks slow:** inspect DB/CPU/I/O/locks/partition skew; do not label it startup-only.

### Step 4 — Check Liveness/Readiness and Runners

Verify whether Boot's `ApplicationReadyEvent` is delayed by a synchronous auto-launched job. Check whether `startupProbe` gives legitimate warm-up enough headroom and whether readiness reflects real broker consumer readiness rather than HTTP health alone.

### Step 5 — Pinpoint Root Cause with Data

Capture JFR/Boot startup metrics for JVM slowness; Hikari active/idle/pending and time-to-connection for DB delays; PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` on staging for suspected cold queries; broker consumer counts for delivery lags; and Kubernetes events for pod scheduling delays.

### Step 6 — Choose Targeted Mitigations

| Root Cause | Appropriate Fix |
|---|---|
| Slow image pull / node scheduling | Image caching, node pre-provisioning, proper workload priority |
| Unnecessary Spring bean init | Remove unneeded startup work, intentional configuration/lazy init |
| Repeated JVM startup for short jobs | Long-lived workers, or AOT/CDS/native if benchmarked and compatible |
| Slow first DB connection | Reasonable Hikari `minimumIdle`, check TLS/DB, bound reconnect bursts |
| Cold reference data cache | Preload versioned hot sets when benefit outweighs cost |
| Manager dispatches before workers subscribe | Durable queues / consumer gating; monitor queue age and readiness |
| One heavy partition | Rebalance / partition manifest; faster JVM startup alone will not fix it |
| Saturated WAL / locks / DB | Optimize SQL/transactions/concurrency; avoid fake warm-ups |

### Step 7 — Recover Data Properly

If workers restarted repeatedly due to liveness or DB outages, inspect `JobRepository` and business outputs before re-dispatching. Restart the same `JobInstance`/snapshot, verify idempotency, and preserve partition plans. Never delete metadata rows or mint a new `run.id` to hide startup failures.

### Step 8 — Report Full SLA Metrics

Report end-to-end wall time, TTFSC, startup p50/p95, ramp-up, steady rate, and business correctness. Never boast "steady throughput improved 20%" while startup doubled runtime for short jobs.

## 20. Cold/Warm and Resilience Test Matrix

| Scenario | Staging Setup | Expected Outcome |
|---|---|---|
| Cold app / warm DB | Start fresh JVM, keep DB caches | Measure Boot startup, first chunk, and wall time |
| Warm app / warm DB | Run next job on live process with cleanly reset target | Fair comparison without `DO NOTHING` distortion |
| Cold-ish DB | Uncached dataset / isolated lab | Separate I/O from JVM warm-up |
| JVM JIT warm-up | Identical codepath, data shape, and JFR profile | Attribute cause accurately instead of guessing from one run |
| Hikari pool `minimumIdle` | Vary idle setting on staging | Measure both first-connection latency and DB pool budget |
| Slow broker subscribe | Artificially delay consumer startup | Manager tracks queue without dropping requests |
| DB unavailable at startup | Briefly disconnect in test env | Startup/backoff/readiness follow policy without restart storms |
| Uncached pod image | Test cold node, measure pull/schedule | Quantify image/node impact on startup |
| Scale from zero | Start at 0 workers, inject workload | Measure TTFSC, queue age, and scale lag |
| Concurrent multi-worker boot | Start many replicas at once | Stay within connection headroom and node CPU |
| Mid-run worker kill | Kill worker mid-chunk | Clean checkpoint/restart with zero duplicate business keys |
| Business commit then lost ACK | Simulate in split-resource topology | Idempotent replay and reconciliation succeed |
| Reader rename on restart | Fail a job instance, then rename config | Test detects checkpoint mismatch |
| Mixed-version rolling deploy | Mix old/new worker images in lab queue | Safe version contract or clean drain |
| Severely skewed partition | Intentional input skew | Critical path identified instead of blaming JVM warm-up |
| Short vs. long benchmark | 50,000 vs. 50M items with same logic | Observe shifting share of startup time |

For fault injection, never trigger real production outages "to see if the job restarts"; use test DBs, test brokers, and synthetic data with clean resets between runs.

## 21. Pre-Production Checklist for Startup Optimization

- [ ] Agreed on exact start/end boundaries for startup, readiness, first chunk, ramp-up, and job wall-clock.
- [ ] Understood that Boot `ApplicationReadyEvent` fires after application runners; verified job autolaunch behavior.
- [ ] Separated app cold, DB cache cold, worker cold, and cache warm states.
- [ ] Never equated `main()` timestamps with orchestrator timestamps.
- [ ] Never subtracted `System.nanoTime()` across two JVMs; used traces/UTC timestamps instead.
- [ ] Measured time to first successful chunk **separately** from writer-call latency and throughput.
- [ ] Kept unbounded execution IDs off time-series metric labels.
- [ ] Verified Hikari pools, broker subscriptions, and metadata DB in the readiness contract.
- [ ] Configured appropriate startup/liveness/readiness probes; liveness never resets the cluster on DB outages.
- [ ] For queue consumers, ensured HTTP readiness does **not** falsely assume broker delivery is gated.
- [ ] Budgeted `maxReplicas × pools` and startup CPU bursts, including rolling surges.
- [ ] Ensured cache/SQL warm-ups produce no business side effects and do not cost more resources than they save.
- [ ] Refused to use `DO NOTHING` on repeat runs to fake faster warm benchmarks.
- [ ] Preserved snapshots, identifying parameters, partition plans, and checkpoints across restarts.
- [ ] Ensured idempotent writers and post-crash/redelivery business reconciliation.
- [ ] Confirmed whether startup actually sits on the SLA critical path.
- [ ] Measured DB CPU/IO/WAL/locks, worker CPU/GC, broker queue age, and slowest partitions.
- [ ] Never weakened durability or dropped constraints in exchange for faster warm-up.
- [ ] Maintained repeatable cold/warm benchmarks and runbooks for slow first runs and scale-from-zero.

## 22. Hands-on Exercises

### Exercise 1 — Define the Clocks

Given timeline: scheduler triggers at 01:00:00, pod schedules at 01:00:03, process starts at 01:00:05, Spring started at 01:00:10, Spring ready at 01:00:14, worker subscribes at 01:00:16, first chunk commits at 01:00:23, job completes at 01:01:05. Compute process-to-ready, scheduler-to-first-commit, and scheduler-to-job-complete. Explain why "Spring ready at 01:00:14" alone cannot predict SLA compliance.

### Exercise 2 — Boot Lifecycle and `JobRunner`

Create a practice Spring Boot 3.x + Spring Batch 5.2.x project. Attach `ApplicationStartedEvent` and `ApplicationReadyEvent` listeners as in Section 6; test a synchronous `ApplicationRunner` and an auto-launched job. Observe event ordering and conclude which event properly measures **app startup** in each mode.

### Exercise 3 — Measure First Chunk Under Partitioning

Add `FirstSuccessfulChunkListener` to a partitioned worker step with 8 `StepExecution`s. Record a histogram of first-successful-chunk latency per step and log execution IDs. Test one partition failing before its first chunk, one succeeding, and one retrying; verify map cleanup and confirm the metric records at most one sample per execution rather than per chunk.

### Exercise 4 — JVM Warm-Up vs. DB Cache

Run two benchmarks: (A) fresh worker process with warm DB cache; (B) live worker process reading a newly generated uncached dataset. Use JFR/CPU profiles and PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` on staging. Provide evidence showing which layer changed speed instead of attributing everything to JIT.

### Exercise 5 — Pools and Scale-to-Zero

Suppose a workload runs every 5 minutes, takes 20 seconds for a new worker to subscribe, and 12 seconds to process, with a 25-second SLA. Compare long-lived workers against scale-to-zero and design a strategy meeting the SLA within connection and cost limits—accounting for scheduler/node/pod time and cold first chunks.

### Exercise 6 — Kubernetes Readiness

Deploy the worker Deployment on staging with startup/liveness/readiness probes. Temporarily slow down the broker and verify **whether HTTP readiness actually prevents consumers from receiving requests**. If not, design listener start/stop gating and duplicate protection. Explain why liveness should not fail during a 30-second DB blip.

### Exercise 7 — Find Hidden Startup Time

A 30-second job runs inside a synchronous Spring Boot `ApplicationRunner`. `ApplicationStartedEvent` fires at 9 seconds, `ApplicationReadyEvent` at 40 seconds. Explain why ready time is not 40 seconds of bean initialization, and design instrumentation separating Boot startup, job execution, and time-to-first-commit.

### Exercise 8 — Compare Short vs. Long Workloads

With identical 20-second startup overhead and 10,000 items/s steady throughput, compare processing times for 50,000 vs. 5,000,000 items. Recommend when to prioritize warm workers/Boot startup versus SQL/JDBC/partition throughput, verifying against total wall-clock time and output accuracy.

### Exercise 9 — Cache-Independent Restart

A worker processes 80% of input and gets killed. A replacement worker boots with cold JVM and DB pools, and the job restarts from `JobRepository`. Design a test verifying that fresh caches do not alter reference data versions, the reader resumes from the right checkpoint, and output has zero duplicates or gaps. Record restart latency and post-restart first-chunk latency separately.

**Self-Check Questions:** How does startup latency differ from steady throughput? Why can `ApplicationReadyEvent` fire **after** a job finishes? Does `@StepScope` make a shared mutable singleton cache thread-safe? Why does `SELECT 1` not prove a worker can commit chunks? Why does Kubernetes HTTP readiness not automatically block broker consumers? Why is a cold JVM with a warm DB not a full cold start? How does scale-to-zero impact short-job SLAs? Why must input snapshots and checkpoints remain consistent across worker restarts?

## 23. Summary

**Warm-up and startup time** are integral parts of Spring Batch performance, not mere deployment trivia. For short jobs or remote workers frequently scaling from zero, pod scheduling, JVM/Spring startup, JDBC/broker initialization, and committing the first chunk can take longer than useful processing itself. For long jobs, database throughput, partition skew, and locks/WAL/I/O usually outweigh a few seconds of startup.

The reliable path is **measuring the full chain—scheduler → process → ready → first successful chunk → steady throughput → job completed**—separating JVM cold/warm states from database caches, and diagnosing each bottleneck before altering worker counts or pools. Warm-up must remain safe, avoid fake side effects, and never mask transaction or restart bugs; caching and long-lived workers must balance CPU, memory, connections, and SLAs.

**The ultimate goal is not an isolated "lowest startup number", but finishing jobs on time with accurate data and proven recovery across failures and version changes.**
