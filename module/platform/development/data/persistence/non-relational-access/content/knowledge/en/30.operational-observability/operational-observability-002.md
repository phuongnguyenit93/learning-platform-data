# Tracking Connection Counts, In-Flight Requests, Timeouts, and Retries

A Java application reads courses from MongoDB, fetches cache from Redis, looks up keyed analytics in Cassandra, and traverses Neo4j for course relationships. Normally, the API responds in 80 ms. During peak hours, **p99 climbs to several seconds**; the operations team sees MongoDB connection counts not increasing and concludes the database is fine. Yet the truth may be that **the pool has reached its limit, requests are waiting for a connection**, and timeouts plus retries multiply actual operations many times over the original HTTP traffic.

An observable NoSQL system must answer with numbers: **how many physical connections exist**, **how many connections are in use or waiting for allocation**, **how many logical requests and how many physical attempts are in progress**, **at which layer timeouts occur**, and **whether retries are recovering from errors or amplifying load**. Measuring only HTTP duration, a single connection counter, or a total error count is insufficient.

This lesson belongs to the **Operational Observability** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. In a Java context using drivers/SDKs to access document, key-value, wide-column, and graph NoSQL stores via MongoDB, Redis, Cassandra, and Neo4j, we will design metrics, logs, traces, dashboards, alerts, and investigation workflows. The practices apply to both synchronous and asynchronous/reactive drivers, adjusted to the actual observability capabilities of each version.

After this lesson, you will be able to:

- Distinguish **open/idle/checked-out connections**, **pending acquires**, **in-flight logical operations**, **driver requests**, and **retry attempts**.
- Measure **pool utilization, queue time, request latency, timeout rate, and retry amplification** without mixing units or measurement layers.
- Identify **connect timeout, pool checkout timeout, socket/read timeout, command timeout, server timeout, application deadline**, and cancellation boundaries.
- Design Java instrumentation with **Micrometer**, Spring Boot Actuator, OpenTelemetry, and driver hooks without inflating cardinality or exposing sensitive data.
- Read signals accurately from MongoDB, Redis Lettuce/Jedis, Cassandra Java Driver, and Neo4j Java Driver.
- Build dashboards combining **RED/USE**, PromQL expressions, alert thresholds, SLOs, runbooks, and fault-injection exercises.
- Prove via tests that timeouts/retries/cancellations are counted accurately without causing retry storms or exhausting thread/connection pools.

## 1. Operational Questions You Must Be Able to Answer

Consider a hypothetical API:

~~~text
HTTP client request
    |
    +--> auth / validation
    |
    +--> Redis GET
    |       connection / pending commands / timeout
    |
    +--> MongoDB find
    |       pool checkout / driver command / retry
    |
    +--> Cassandra query (if needed)
    |       node connection / in-flight requests / paging
    |
    +--> Neo4j traversal (if needed)
    |       session / acquire / transaction / result consumption
    |
    +--> map DTO / respond
~~~

If HTTP 5xx increases, you must at minimum distinguish:

1. **Failed to acquire a connection yet:** pool saturated, waiting in acquire/checkout.
2. **Acquired connection, but command is slow:** network, DB query plan, hot partition, locks/transactions, server overload.
3. **Request timed out by application before driver:** client sees an error, but driver work may still be running.
4. **Driver or SDK retried automatically:** one HTTP request generates multiple network attempts.
5. **Application retried above the driver layer:** can multiply attempts even further.
6. **Consumer/caller canceled subscription:** logical operation ended, yet underlying I/O may not have stopped.
7. **Flapping connections or failover:** reconnects, node-selection errors, and retries increase even if open socket count barely changes.

Never pick a single metric as "database health". **Low connection count** can be good due to multiplexing, or bad due to inability to allocate connections. **High connection count** can be normal for a properly sized pool, or a leak when connections are not returned.

## 2. Four Measurement Layers: From Business Request to Socket

One user request does not equal one database query:

~~~mermaid
flowchart TD
    A["HTTP request / logical operation"] --> B["Application retry policy"]
    B --> C["One or more logical DB invocations"]
    C --> D["Driver retry / speculative execution / routing"]
    D --> E["One or more physical attempts"]
    E --> F["Connection acquire / checkout"]
    F --> G["Socket / network command"]
    G --> H["NoSQL server processing"]
    H --> I["Response / error / timeout"]
~~~

### 2.1. Definitions and Units

| Metric/Concept | What Does It Count? | Unit | What Not to Infer |
| --- | --- | --- | --- |
| **Logical HTTP requests** | One incoming HTTP request to the API | requests | Number of DB commands |
| **Logical DB operations** | One read/write intent handled at the app repository | operations | Number of network attempts |
| **Driver command attempts** | Each time the driver/SDK attempts to send a command | attempts | Number of HTTP requests |
| **Open connections** | Sockets/connections currently open in the pool | connections | That all of them are busy |
| **Idle connections** | Available connections not currently allocated | connections | That all other connections are overloaded |
| **Checked-out/in-use connections** | Connections borrowed or in use per pool semantics | connections | Equal to number of running requests |
| **Pending acquires** | Tasks currently waiting to acquire a connection | waiters | That every request is waiting on the pool |
| **In-flight operations** | Operations started but not yet terminal under a boundary | operations | Number of physical sockets |
| **Queue/acquire duration** | Time spent waiting for a connection | milliseconds/seconds | Time server spent running the query |
| **Command duration** | From driver send/start to result/error per hook | milliseconds/seconds | Entire HTTP latency |
| **Retries** | Additional attempts after the first attempt | retry attempts | Number of failed logical requests |
| **Timeouts** | Deadline exceeded events at a given layer | events | That the server definitely canceled work |

**Note:** drivers use different concepts and metric names. A single connection can serve multiple concurrent commands via multiplexing/pipelining; a single operation can borrow multiple connections across retries/failovers. Definitions of **in-use**, **pending**, and **active requests** must be read against the specific driver/version.

### 2.2. Metrics Have Two Forms: Gauge vs. Counter/Histogram

- **Gauge** represents point-in-time state: open connections, checked-out, pending acquires, in-flight.
- **Counter** increments monotonically per event: operations started, completed, timed out, retry attempts, connection failures.
- **Timer/histogram** represents duration distributions: acquire wait, command latency, logical operation latency, backoff, end-to-end request.
- **Long-task timer** or active request gauge can observe long-running work depending on needs and instrumentation.

Do not sum gauges sampled at different timestamps as an event total; do not compare a cumulative counter since app startup against a "per 5 minutes" limit. Use **rate/increase** over a window for counters; use current gauge values or `max_over_time` when inspecting peaks.

## 3. The Most Important Connection Metrics

### 3.1. Open, Idle, Checked-Out, and Pending Are Distinct

Example pool on one Java instance:

~~~text
configured max connections       = 50
currently open                   = 50
checked-out/in-use               = 48
idle                              = 2
pending checkout                  = 70 requests
checkout wait p95                 = 450 ms
DB command p95                    = 30 ms
~~~

The database processes commands relatively quickly, yet **requests wait far longer for a connection than for the query itself**. Looking only at 30 ms command latency and 50 open sockets leads to the wrong conclusion. The bottleneck is in **pool acquisition or concurrency volume**.

An opposite example:

~~~text
configured max connections       = 50
currently open                   = 20
checked-out/in-use               = 5
pending checkout                  = 0
DB command p95                    = 3.2 s
~~~

Here, raising max connections will not cure a slow query. Inspect **query plans, indexes, locks/transactions, partitions, server CPU, disk I/O, or network**.

### 3.2. Utilization Formula Has Limits

For a pool with a fixed maximum:

\[
\text{pool utilization}=\frac{\text{checked-out connections}}{\text{max configured connections}}
\]

At 48/50 = 96%, the pool is near saturation. However:

- Some drivers call **active** borrowed connections; others count request slots or channels.
- Limits may be **min/max per host/node**, rather than one cluster-wide pool.
- In Redis multiplexed connections, "checked-out" does not map 1:1 to in-flight commands.
- Pools can scale connections dynamically; comparing against max reflects **headroom capacity**, whereas comparing against currently open reflects **utilization of currently open connections**—two distinct ratios.

Therefore, display utilization alongside **pending acquires, acquire wait, command latency, and error/timeout rates**.

### 3.3. Do Not Confuse Connections with Sessions, Cursors, or Transactions

A MongoDB **cursor** can hold server state and continue issuing `getMore`; a Neo4j **session/transaction** has its own lifecycle; a Cassandra **CqlSession** typically manages multiple connections; a Redis `StatefulRedisConnection` can multiplex commands. An open session does not necessarily hold an exclusive physical socket for its entire lifetime, and an open socket does not prove a query is running.

To investigate resource leaks, also measure:

- Active cursors, close counts, and overly long-lived cursors.
- Session/transaction lifetimes and close/rollback status.
- Pool checked-out counts failing to return to baseline after load drops.
- In-flight operations remaining after client cancel or timeout.
- Connections created and closed per second; reconnect churn.

### 3.4. Pool Saturation: Do Not Just Increase Pool Size

When pending checkouts rise:

1. Did a query suddenly slow down and hold connections longer?
2. Are retries/speculative executions multiplying attempt counts?
3. Are there N+1 queries or excessive fan-out?
4. Is the pool connecting to the wrong host/region/cluster topology?
5. Are cursors/transactions leaking or missing `close()`?
6. Has the DB hit CPU/IOPS/request limits?
7. Are timeout/acquire queues growing too deep?

Raising max pool size when the database is already overloaded can make **latency and errors worse**. Prioritize lowering query cost, setting concurrency limits, bounding waits, fixing indexes/partitions, and controlling retries.

## 4. In-Flight Requests: Unfinished Work at Which Boundary?

**In-flight** means work started but not yet finished under a specific definition. Never display `"in-flight: 100"` without specifying the layer:

~~~text
HTTP in-flight                 100
logical Mongo read in-flight    80
physical Mongo command active  120
Redis commands pending          65
Neo4j transactions active        5
~~~

All of these numbers can be simultaneously true. One HTTP request may read Redis first, fall back to MongoDB, and trigger a retry that increases physical commands. A reactive pipeline may have operations canceled downstream whose driver/network I/O has not stopped yet, creating a gap between **logical in-flight** and **physical active**.

### 4.1. Lifecycle States of a Logical Operation

~~~mermaid
flowchart TD
    A["operation created"] --> B["operation subscribed/started"]
    B --> C["in-flight +1"]
    C --> D{"terminal signal?"}
    D -- "complete" --> E["in-flight -1; success +1"]
    D -- "error" --> F["in-flight -1; error +1"]
    D -- "cancel" --> G["in-flight -1; canceled +1"]
    E --> H["duration recorded"]
    F --> H
    G --> H
~~~

In Reactor, the `doFinally` callback reports completion/error/cancel via signal type, making it suitable for decrementing a **logical** gauge. However, a synchronous driver running on `boundedElastic` may continue socket I/O after subscription cancellation; this gauge is **not** the number of queries still running on the server. Measuring physical work requires driver hooks and server-side metrics.

### 4.2. Little's Law as a Sanity Check

When a system is relatively stable:

\[
L \approx \lambda W
\]

Where:

- \(L\): average number of in-flight operations.
- \(\lambda\): steady arrival/completion rate, operations/second.
- \(W\): time spent in the system, seconds.

If an API handles 200 logical DB operations/s and average `W` is 0.1 s, average in-flight is roughly 20. If timeouts push `W` up to 1 s at the same throughput, in-flight can rise toward 200. This is an **observational heuristic**, not a substitute for real measurements when the system is unstable, dropping queued requests, or sampled at a different scope.

### 4.3. Do Not Confuse Active HTTP with Pending Driver Work

If a Redis client times out after 500 ms and falls back to MongoDB, the **logical Redis operation** may have terminated at the application layer, yet the dispatched command may remain in client/server queues depending on cancellation semantics. When investigating overload, use metrics across **application, driver, and server** to see which work was actually aborted.

## 5. Timeouts: Must Specify Layer and Deadline

"Timeouts increased" is not enough to blame the database. Each layer can enforce independent deadlines:

| Timeout | Where Does It Start Counting? | What It Reports | Does It Stop the Server Query? |
| --- | --- | --- | --- |
| **DNS/connect timeout** | Establishing connection/host | Unable to connect in time | Query likely never started |
| **TLS/auth handshake timeout** | Initializing transport/auth | Connection setup incomplete | Usually no query executed yet |
| **Pool checkout/acquire timeout** | Starting to wait for connection | Failed to obtain connection | Usually no command sent |
| **Socket/read timeout** | Waiting for data on socket per driver semantics | Did not receive response in time | Depends on driver/protocol |
| **Driver command/request timeout** | Driver dispatches/schedules operation | Operation exceeded timeout | Does not automatically roll back |
| **Server execution limit** | Server executes query | Query exceeded server limit | Depends on engine/method/feature |
| **Application/Reactive timeout** | Subscription or logical operation | Caller stopped waiting for signal | Upstream cancel does not guarantee server stops |
| **Gateway/HTTP deadline** | Incoming user request | Gateway returns 504/closes socket | Backend work may continue |

### 5.1. Deadline Budgets: Ordering Deadlines Sensibly

Example for a read request:

~~~text
HTTP end-to-end deadline       2.0 s
MongoDB logical operation      1.2 s
MongoDB pool acquisition       0.2 s
MongoDB server query target    <= 0.7 s
Budget for serialization,
fallback, network, and cleanup remaining time
~~~

These figures are **illustrative assumptions**; you cannot rigidly sum every timeout when steps overlap. Use an **absolute deadline or remaining-time budget** at each layer to avoid:

~~~text
Gateway 2 s
  -> App retries 3 attempts
       -> each DB attempt timeout 2 s
=> API already returned timeout, yet backend keeps trying to work.
~~~

### 5.2. Categorizing Timeouts Instead of Lumping Everything into "DB Timeout"

A pool checkout timeout means **insufficient connection slots**; a query execution timeout may mean an **expensive query**; an application timeout means a **logical deadline**. Tag bounded `timeout_stage` or `error_kind` values, for example:

~~~text
stage = connect | acquire | command | server | application | gateway
kind  = timeout | unavailable | throttled | auth | validation | conflict
~~~

Do not treat every exception containing the word `"timeout"` as **retryable**. Classify by driver exception types/codes, operation semantics, idempotency, and whether the backend may have committed.

### 5.3. Timeouts on Writes Have Unknown Outcomes

An update may have been processed by MongoDB/Neo4j/Cassandra or Redis while the response was lost. When the caller sees a timeout, **you cannot assume the write did not happen**. Retrying commands like `INCR` or creating an order without an idempotency key can duplicate side effects. Metrics must distinguish **known failure**, **timeout/unknown outcome**, and **confirmed success** at the proper layer.

**A timeout is not a rollback.** Before retrying a write, use an idempotent operation ID, conditional update/version, or engine-appropriate reconciliation process.

## 6. Retries: Measuring Both First Attempts and Extra Attempts

A system can retry at multiple layers:

~~~mermaid
flowchart TD
    A["One logical HTTP request"] --> B["Application retry: max 3 attempts"]
    B --> C["Driver request attempt"]
    C --> D{"Does driver retry/failover?"}
    D -- "Yes" --> E["Extra physical attempt"]
    D -- "No" --> F["One physical attempt"]
    E --> G["DB server"]
    F --> G
~~~

If the application permits **3 total attempts**, and the driver can issue **2 physical attempts per app attempt**, one logical request **could** generate up to 6 physical attempts in this hypothetical scenario. It is not always that exact; it depends on retry conditions, driver/server topology, and cancellation. That is why metrics at **each layer** are essential to understand retry amplification.

### 6.1. Three Non-Interchangeable Metrics

| Metric | When It Increments | Question |
| --- | --- | --- |
| **logical_operations_total** | When starting a business operation | How many operations did users request? |
| **db_attempts_total** | Each time driver/app actually attempts a request per chosen hook | How many attempts did the system generate? |
| **retry_attempts_total** | From the second attempt onward at a specific layer | Which layer is retrying? |

Reference ratio:

\[
\text{attempt amplification} =
\frac{\text{physical attempts}}{\text{logical operations}}
\]

When a logical operation normally needs one physical command, the baseline ratio is near 1. However, for an operation designed to read multiple pages, execute multiple queries, or scatter/gather across nodes, **amplification above 1 is normal**; do not use that formula to label every extra attempt a retry. Also measure **attempts per driver command**, **retry attempts by reason**, and **command count per logical request**.

### 6.2. Retry Rate Needs an Accurate Denominator

~~~text
100 logical reads
  90 succeed on attempt 1
   8 succeed on attempt 2
   2 fail after 3 attempts

Logical operations:         100
Physical attempts:         90 + 16 + 6 = 112
Extra retry attempts:      12
Logical failures:           2
~~~

Here:

- **Logical error rate** = 2/100 = 2%.
- **Extra retry attempts per logical operation** = 12/100 = 0.12.
- **Attempts per logical operation** = 112/100 = 1.12.
- **Share of attempts that are retries** = 12/112 ≈ 10.7%.

These ratios describe different phenomena. If the dashboard shows only **2% HTTP errors**, you may miss a 12% physical load increase on the database and retry latency slowing down the remaining traffic.

### 6.3. Retry Policies Must Be Bounded

For eligible operations, consider:

- **Max attempts**—never retry infinitely.
- **Exponential backoff** and jitter so instances do not retry in lockstep.
- **Total deadline**—do not let retries spill past the user's wait budget.
- **Retry budget** or separate rate limit to curb storms when the backend is down.
- Retry only **transient errors** allowed by the driver/operation contract.
- **Idempotency** for writes, especially when timeouts produce unknown outcomes.
- Avoid nested retries without knowing whether the driver/SDK already retries underneath.
- Under throttling, respect rate-limit feedback alongside circuit breakers/admission control.

### 6.4. Retry Metrics Need Reasons, Never Secrets

Bounded tags you can use:

~~~text
db_system      mongodb | redis | cassandra | neo4j
operation      course_read | course_update | graph_lookup
retry_layer    application | driver
retry_reason   timeout | unavailable | throttled | topology | transient
outcome        success | error | cancel
~~~

Never attach `exception_message`, `raw_cql`, per-tenant collection names, `redis_key`, `courseId`, `userId`, `traceId`, or full URLs to counters/histograms: cardinality can grow unbounded and leak data. Investigation details belong in **access-controlled, appropriately sampled traces/logs**.

### 6.5. Retry Storms: A Positive Feedback Loop

~~~mermaid
flowchart LR
    A["High DB latency"] --> B["More timeouts"]
    B --> C["App/driver retries rise"]
    C --> D["In-flight operations rise"]
    D --> E["Pool/DB queues grow"]
    E --> A
~~~

An overloaded system cannot heal itself by raising `maxAttempts`. When the backend is already saturated, retries **increase actual traffic**. Cutting attempt counts, enforcing budgets, widening backoff, capping concurrency, and fixing the root cause are far more effective.

## 7. Metric Inventory: Naming, Units, and Ownership

Before building dashboards, define a **metric contract** so every service shares the same terminology.

| Proposed Metric (Conceptual Name) | Type | Unit | When Recorded / Source |
| --- | --- | --- | --- |
| **app.db.operations** | Counter | operations | A logical DB operation starts |
| **app.db.operation.duration** | Timer | seconds | From subscribe/start to terminal |
| **app.db.operations.inflight** | Gauge | operations | Non-terminal logical operations |
| **app.db.operation.errors** | Counter | errors | Logical operation ends in error |
| **app.db.operation.canceled** | Counter | cancellations | Downstream cancel |
| **app.db.operation.timeouts** | Counter | timeouts | Timeout identified by layer |
| **app.db.attempts** | Counter | attempts | Each attempt at the defined layer |
| **app.db.retry.attempts** | Counter | retries | Retry attempts actually launched |
| **app.db.retry.backoff** | Timer | seconds | Wait duration between attempts |
| **app.db.pool.connections** | Gauge | connections | Open/idle/in-use per driver |
| **app.db.pool.pending** | Gauge | waiters | Pending pool acquire/checkout |
| **app.db.pool.acquire.duration** | Timer | seconds | Pool checkout wait |
| **app.db.command.duration** | Timer | seconds | Command duration in driver hook |
| **app.db.connection.failures** | Counter | failures | Connection establish/acquire failures |

**These are standardized application-layer names**, not claims that MongoDB/Redis/Cassandra/Neo4j drivers emit these exact names natively. You can keep native driver metrics and map them onto a common dashboard via recording rules. Always document which sources are **real driver hooks** and which are **application-side estimates**; never build an `"active connections"` gauge from HTTP request counts.

### 7.1. At What Level Should Labels Be Kept?

Bounded label template:

~~~text
service      course-api | recommendation-worker
environment  prod | staging
db_system    mongodb | redis | cassandra | neo4j
operation    read_by_id | list_by_tenant | update_course
pool         mongo-primary | redis-cache | cassandra-local
outcome      success | error | cancel
timeout_stage acquire | command | application
~~~

`pool` and `operation` labels must come from a backend-defined allowlist, never generated dynamically from connection IDs or query text. Per-node/host tracking must weigh topology label cardinality; IPs/node IDs shift in Kubernetes and cause churn. Do not use raw tenant IDs as metric labels unless cardinality governance and data-access policies explicitly justify it.

### 7.2. Metric Pipeline Overview

~~~mermaid
flowchart LR
    A["Java app: Micrometer / Actuator"] --> E["Prometheus or metric backend"]
    B["Driver hooks / connection pool"] --> A
    C["DB server metrics/JMX/INFO"] --> E
    D["OpenTelemetry traces/logs"] --> F["Trace/log backend"]
    E --> G["Dashboard + Alerts"]
    F --> G
~~~

**You do not strictly have to use Prometheus/Grafana/OpenTelemetry**: this lesson applies to other metrics/tracing systems as long as an equivalent semantic contract is preserved. In managed databases, some server metrics are available only via cloud monitoring; on-prem setups can collect via exporters/JMX/`INFO`.

## 8. Java Micrometer: Counting Logical In-Flight Correctly Across Lifecycle

The example below uses **Micrometer `MeterRegistry`** and **Project Reactor**, illustrating a scope suitable for a repository adapter. The goal is not "counting connections" but counting **live logical DB operations** accurately at subscription and termination.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class DbOperationObserver {
    private final AtomicInteger inflight = new AtomicInteger();
    private final Counter started;
    private final Counter failures;
    private final Counter canceled;
    private final Counter completed;
    private final Timer duration;

    public DbOperationObserver(
            MeterRegistry registry,
            String dbSystem,
            String operation) {

        // dbSystem and operation must come from a code-defined allowlist.
        started = Counter.builder("app.db.operations")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        failures = Counter.builder("app.db.operation.errors")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        canceled = Counter.builder("app.db.operation.canceled")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        completed = Counter.builder("app.db.operation.completed")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        duration = Timer.builder("app.db.operation.duration")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        Gauge.builder(
                "app.db.operations.inflight",
                inflight, AtomicInteger::get)
            .tags("db_system", dbSystem,
                  "operation", operation)
            .strongReference(true)
            .register(registry);
    }

    public <T> Mono<T> observe(
            Supplier<Mono<T>> sourceFactory) {
        return Mono.defer(() -> {
            long startNanos = System.nanoTime();
            started.increment();
            inflight.incrementAndGet();

            Mono<T> source;
            try {
                source = Objects.requireNonNull(
                    sourceFactory.get(),
                    "sourceFactory returned null");
            } catch (Throwable error) {
                source = Mono.error(error);
            }

            return source
                .doFinally(signal -> {
                    duration.record(
                        System.nanoTime() - startNanos,
                        TimeUnit.NANOSECONDS);

                    switch (signal) {
                        case ON_COMPLETE -> completed.increment();
                        case ON_ERROR -> failures.increment();
                        case CANCEL -> canceled.increment();
                        default -> { }
                    }

                    inflight.decrementAndGet();
                });
        });
    }
}
~~~

### 8.1. Why Use `Mono.defer`?

A `Mono` can be constructed early and subscribed to only later. Incrementing in-flight at assembly time raises the gauge without decrementing if nobody subscribes. `Mono.defer` moves the *start* event to subscription time, invokes `sourceFactory` lazily, and tracks lifecycle signals cleanly. If `sourceFactory` throws synchronously, the snippet converts it to `Mono.error` so `doFinally` still decrements the gauge.

Usage example with native async Mongo/Redis:

~~~java
Mono<Course> observed = courseObserver.observe(
    () -> reactiveCourseRepository.find(tenantId, courseId)
);
~~~

`courseObserver` is a singleton/app-scoped instrument matching an allowlisted operation; never instantiate new `Counter`/`Gauge` instances per request. `ReactiveCourseRepository.find` must be genuinely non-blocking or properly offloaded; instrumentation **does not fix blocking calls**.

### 8.2. Be Careful What Cancel Means

`doFinally(CANCEL)` decrements logical in-flight on the Reactor signal, yet if it wraps `Mono.fromCallable(syncMongoCall).subscribeOn(boundedElastic)`, the worker may still wait on a socket or the server query may keep running. An app-level gauge cannot replace driver-level active commands and server execution metrics.

### 8.3. Avoiding Double Counting

Suppose:

~~~java
Mono<Course> result = observer.observe(
    () -> mongoReactive.find(tenantId, courseId)
        .retryWhen(retryPolicy)
);
~~~

`observer` sits outside the retry policy, so one logical operation subscription is counted once even when retries re-subscribe the inner source multiple times. Placing `observer` **inside the retried source** causes `started` to increment per attempt—valid if named `attempts`, but no longer logical operations.

**Never use `app.db.operations` to represent both logical calls and physical driver attempts.** Define them separately so dashboards do not contradict themselves.

### 8.4. Do Not Create Metric Series Per Course ID

Wrong:

~~~java
Counter.builder("app.db.reads")
    .tag("courseId", courseId)
    .register(registry)
    .increment();
~~~

One million courses create millions of time series, bloating memory in Java/the metrics backend and leaking metadata. Replace `courseId` with low-cardinality `operation="course_read"`; keep `courseId` in sanitized, access-controlled traces/logs if needed.

## 9. Java Reactor: Counting Attempts, Timeouts, and Retries in the Right Place

When using Spring WebFlux and Reactor, watch the difference between **Publisher assembly** and **subscription**. A MongoDB/Redis command may only dispatch on subscribe; `retryWhen` typically resubscribes the source on error. Counting at the right layer is a design problem.

### 9.1. A Pipeline Separating Logical Metrics and Attempt Metrics

~~~java
import io.micrometer.core.instrument.Counter;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import java.time.Duration;

public final class ObservedCourseReader {
    private final ReactiveCourseRepository repository;
    private final DbOperationObserver logicalObserver;
    private final Counter applicationAttempts;
    private final Counter applicationRetries;

    public ObservedCourseReader(
            ReactiveCourseRepository repository,
            DbOperationObserver logicalObserver,
            Counter applicationAttempts,
            Counter applicationRetries) {
        this.repository = repository;
        this.logicalObserver = logicalObserver;
        this.applicationAttempts = applicationAttempts;
        this.applicationRetries = applicationRetries;
    }

    public Mono<Course> find(String tenantId, String courseId) {
        return logicalObserver.observe(() ->
            Mono.defer(() -> {
                    applicationAttempts.increment();
                    return repository.find(tenantId, courseId);
                })
                .retryWhen(
                    Retry.backoff(2, Duration.ofMillis(100))
                        .maxBackoff(Duration.ofMillis(800))
                        .jitter(0.5)
                        .filter(this::isRetryableReadError)
                        .doBeforeRetry(signal ->
                            applicationRetries.increment())
                )
                .timeout(Duration.ofSeconds(1))
        );
    }

    private boolean isRetryableReadError(Throwable error) {
        // Illustrative: production must classify per driver/version.
        return error instanceof TransientStorageFailure;
    }
}
~~~

`Course`, `ReactiveCourseRepository`, and `TransientStorageFailure` are application-defined abstractions. `applicationAttempts` counts subscriptions to the repository call within this retry scope, while `applicationRetries` counts retry decisions. If the factory has eager side effects or the driver retries underneath, **that is still not the physical attempt count**. Driver hooks are required to count physical command attempts. Placing `.timeout` after `.retryWhen` enforces a deadline over the **logical chain** per Reactor semantics; coordinate it with driver timeouts and remaining deadlines.

**Note:** `doBeforeRetry` counts decisions preparing to retry, not proof that a new network attempt executed. If canceled during backoff, scheduled retries and actual attempts can diverge. Metric names and boundary definitions must reflect exactly what is measured.

### 9.2. Attempt vs. Retry Event

If the source succeeds on the first subscription:

~~~text
applicationAttempts = 1
applicationRetries  = 0
~~~

If a transient error happens on the first attempt and the retry succeeds:

~~~text
applicationAttempts = 2
applicationRetries  = 1
~~~

However, the driver may retry underneath, or a single read may issue multiple network requests to fetch pages. Never treat `applicationAttempts` as the true count of MongoDB commands unless measured at the driver layer.

### 9.3. `Mono.fromFuture` Must Be Created Lazily

Java async client example:

~~~java
Mono<String> readAsync() {
    return Mono.defer(() ->
        Mono.fromCompletionStage(
            redisAsyncCommands.get("course:org-42:100")));
}
~~~

This fragment assumes `redisAsyncCommands` is already initialized. Creating the future outside `Mono.defer` can **dispatch the command before subscription**; instrumentation outside the chain then fails to cover the full execution time. For a **cold reactive API** returning a `Publisher`, verify whether the command dispatches on subscribe or immediately upon method invocation. **Never call `Future.join()`/`get()`** on the event loop just to "measure duration" of a future.

### 9.4. Classifying Errors Using Real Driver APIs

Do not use:

~~~java
boolean retryable(Throwable error) {
    return error.getMessage().contains("timeout");
}
~~~

Exception messages can vary by locale/version, expose sensitive details, or fail to indicate commit outcome. Replace with an **error taxonomy layer** using exception types/codes, operation semantics, and idempotency:

~~~text
NOT_FOUND         -> do not retry
VALIDATION        -> do not retry
UNAUTHORIZED      -> do not retry; investigate security
CONFLICT          -> application policy; do not blindly retry
POOL_ACQUIRE      -> check queue/capacity, bounded retry
CONNECTION_LOST   -> conditionally transient
DRIVER_TIMEOUT    -> reads may retry, writes need unknown-outcome handling
SERVER_THROTTLED  -> backoff + budget + quotas
UNKNOWN_COMMIT    -> reconcile / idempotency key
~~~

Not every **read** is retry-safe either: a read with side effects or non-idempotent access logging inside also requires review.

## 10. MongoDB Java Driver: Command Events and Connection-Pool Events

The MongoDB Java Driver exposes hooks to monitor **commands** and the **connection pool**; exact APIs can vary by driver major version. Pick the synchronous or Reactive Streams driver matching your application and verify instrumentation is registered on the **actual client instance in use**.

### 10.1. Two Listener Types Answer Different Questions

| Hook/Source | Use to Measure | Do Not Use to Measure |
| --- | --- | --- |
| **CommandListener** | Command started/succeeded/failed, name, duration from driver events | Count of logical HTTP requests |
| **ConnectionPoolListener** | Connection created/ready/closed/checked-out/checked-in, checkout failures and wait per events | Server query execution time |
| **MongoDB serverStatus/metrics** | Server connections, opcounters, cursors, waits, query behavior per permissions/config | Which Java callbacks timed out |
| **Slow query/profiler/explain** | Query plans and expensive commands | Overall load if viewing only slow samples |

General wiring example:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.event.CommandListener;
import com.mongodb.event.ConnectionPoolListener;

MongoClientSettings settings =
    MongoClientSettings.builder()
        .applyConnectionString(new ConnectionString(mongoUri))
        .addCommandListener(commandListener)
        .applyToConnectionPoolSettings(pool ->
            pool.addConnectionPoolListener(poolListener))
        .build();
~~~

`mongoUri`, `commandListener`, and `poolListener` are preconfigured objects. This illustrates how hooks are attached; verify exact overloads and your driver version. Never instantiate a new `MongoClient` per HTTP request.

### 10.2. Example `CommandListener` Measuring Duration by Command Type

~~~java
import com.mongodb.event.CommandListener;
import com.mongodb.event.CommandStartedEvent;
import com.mongodb.event.CommandSucceededEvent;
import com.mongodb.event.CommandFailedEvent;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

final class MongoCommandMetrics implements CommandListener {
    private final MeterRegistry registry;

    MongoCommandMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void commandStarted(CommandStartedEvent event) {
        // Count command attempts when matching the hook's semantics.
        registry.counter(
            "app.db.command.attempts",
            "db_system", "mongodb",
            "command", normalize(event.getCommandName()))
            .increment();
    }

    @Override
    public void commandSucceeded(CommandSucceededEvent event) {
        Timer.builder("app.db.command.duration")
            .tags("db_system", "mongodb",
                  "command", normalize(event.getCommandName()),
                  "outcome", "success")
            .register(registry)
            .record(
                event.getElapsedTime(TimeUnit.NANOSECONDS),
                TimeUnit.NANOSECONDS);
    }

    @Override
    public void commandFailed(CommandFailedEvent event) {
        Timer.builder("app.db.command.duration")
            .tags("db_system", "mongodb",
                  "command", normalize(event.getCommandName()),
                  "outcome", "error")
            .register(registry)
            .record(
                event.getElapsedTime(TimeUnit.NANOSECONDS),
                TimeUnit.NANOSECONDS);
    }

    private String normalize(String name) {
        return switch (name) {
            case "find", "aggregate", "insert",
                 "update", "delete", "getMore",
                 "commitTransaction", "abortTransaction" -> name;
            default -> "other";
        };
    }
}
~~~

**Accuracy must be verified per driver version:** command event callbacks may include auxiliary/metadata commands, and retryable writes/reads may emit extra command attempts. `getMore` is a separate command for cursors. Counting `commandStarted` does not equal HTTP request count or documents read. Never log `event.getCommand()` because commands can hold filters, access tokens, PII, large BSON, or multi-tenant data. **Timer creation/registration inside callbacks** must keep tag cardinality and overhead low; pre-caching meters for the finite command set at startup is even better.

### 10.3. Pool Events: Measure Acquire Wait, Not Just Connection Counts

Events to observe (exact names and API availability vary by version):

~~~text
connectionPoolCreated/Ready/Closed
connectionCreated/Ready/Closed
connectionCheckOutStarted
connectionCheckedOut
connectionCheckedIn
connectionCheckOutFailed
~~~

Metric design:

- **open connections**: adjust when connections actually become ready/close, accounting for pool state.
- **checked-out connections**: increment on checkout success, decrement on checkin; reset when the pool is cleared/closed per semantics.
- **checkout wait**: time from checkout start to checked-out or failed; requires proper correlation and leak avoidance if checkout never finishes.
- **pending checkout**: waiting count, estimable from checkout started/terminal events if native gauges are missing, while carefully balancing callbacks and pool resets.
- **connection churn**: connections created/closed per minute, separating idle expiry from failures.
- **per-server pool**: pools may exist per host/node; do not misaggregate into a single cluster-wide number.

**Do not treat listener event counts as an absolute pool snapshot if events were missed, listeners registered late, pools reset, or metrics restarted.** Prefer reliable native pool gauges when available; event-derived gauges need proper reset/reconciliation.

### 10.4. When to Suspect Mongo Pool Saturation?

~~~text
Mongo p95 command duration:       25 ms
Mongo p95 checkout wait:        500 ms
Mongo pending checkout:        rising continuously
Mongo checked-out/max:         95-100%
HTTP p99:                      rising
~~~

The issue is very likely connection pool contention, excessive concurrency, long-lived cursors/transactions, or pool sizing—**do not jump to "missing index"**. Conversely, if checkout takes 2 ms while commands take 3 s, examine query plans/indexes, aggregation cardinality, disk I/O, locks, shard hot spots, and server load.

### 10.5. MongoDB-Specific Dashboard Additions

- **getMore/cursors**: batch size, active cursors, cursor lifetime, and `getMore` count per logical query.
- **Transactions**: duration, retries/unknown commit outcomes, and checked-out hold time.
- **Server selection**: topology/failover, host selection errors, latency to primary/secondaries.
- **Write concern/read concern**: changes in consistency requirements alter command latency.
- **Sharded clusters**: measure per-router/per-shard where sensible rather than relying on one average.
- **Slow commands**: inspect redacted query shapes, explain plans, index usage, and scanned/returned ratios.

## 11. Redis: One Connection Can Carry Many Commands

**Redis** has two common Java implementations: **Jedis** with largely synchronous APIs and **Lettuce** supporting sync/async/reactive interfaces. Even for the same Redis server, connection measurement must match the client implementation.

### 11.1. Lettuce Multiplexing/Pipelining

A Lettuce `StatefulRedisConnection` can coordinate many commands without borrowing a dedicated socket per `GET`. For example:

~~~text
Open Redis connections:        2
Commands queued/in-flight:   500
Command latency p99:         900 ms
Timeouts/s:                  60
~~~

Two connections do not prove the Redis client is lightly loaded. Measure **pending commands/queue depth, command throughput, latency percentiles, timeouts, and reconnects**. Do not apply the `"active connections ≈ active requests"` intuition of a blocking JDBC pool to a multiplexed async Redis transport.

### 11.2. Lettuce Metrics by Version

Lettuce provides command latency collection/metrics and `ClientResources` integration depending on version. When configuring, verify:

- Is the command latency collector enabled, at what resolution and overhead?
- Are metrics broken down by command type/node or aggregated together?
- Are queue/pending commands measured separately?
- Are client timeouts, socket latencies, and reconnect counters captured?
- Does auto-reconnect cause queued commands to linger past logical deadlines?
- Are callbacks/JSON decoding blocking the client's Netty event loop?

**An async `RedisFuture` completing does not mean that Redis connection is now idle**, because other commands may still be in flight. Never call `Future.join()` on the event loop to time a future: that creates blocking and invalidates the measurement.

### 11.3. Jedis Pool

With Jedis using a connection pool, read metrics from the underlying pool abstraction:

~~~text
maxTotal
numActive
numIdle
numWaiters
borrow wait duration
borrow timeout/failure
returned/destroyed objects
~~~

Exact accessor names and integrations vary by Jedis/Commons Pool version. A **borrowed Jedis connection** for a blocking call differs semantically from multiplexed Lettuce async commands. If the application creates Jedis clients directly per request, watch **TCP churn**, handshakes, and connection counts on the Redis server.

### 11.4. Redis Server-Side `INFO` and Slow Operations

Redis observability tools per permissions/config:

~~~text
INFO clients        connected_clients, blocked_clients, ...
INFO stats          instantaneous_ops_per_sec, rejected_connections, ...
INFO memory         used_memory, evictions, ...
INFO commandstats   calls and time per command
SLOWLOG GET         commands exceeding slowlog threshold
LATENCY LATEST      tracked latency spikes
~~~

Field/metric names may vary by Redis version. `blocked_clients` on the Redis server typically counts clients waiting on **blocking Redis commands** like `BLPOP`/`XREAD BLOCK` per Redis semantics—**not Java threads blocked on `GET`**. `SLOWLOG` primarily measures server-side command execution exceeding the configured threshold and directly excludes network transit, pool queuing, and client serialization.

**Avoid running Redis `MONITOR` in production as a continuous metric source**: it incurs heavy overhead and can expose commands/keys/values. Use `INFO`, metrics collectors, and controlled sampling instead.

### 11.5. Redis Cluster: Node-Level Metrics and Hot Keys

Showing only cluster-wide average Redis latency can hide an overloaded hash slot or node. Inspect:

- Latency/timeouts per node and command type (keeping cardinality bounded).
- `MOVED`/`ASK` redirects, topology refreshes/reconnects where relevant.
- Hot keys, payload sizes, Lua script durations, transaction/pipeline queues.
- Memory pressure, evictions, persistence/failover events.
- Retry amplification during cluster role changes or network flaps.

Never store raw Redis keys in metric labels. In multi-tenant keyspaces, per-tenant observability requires cardinality protection and data-access governance.

## 12. Cassandra Java Driver: Measuring Per Node, Streams, and Data Pages

In Cassandra Java Driver 4.x, a `CqlSession` is the entrypoint managing connections to multiple nodes. Each connection can send many concurrent CQL requests using protocol stream IDs. Therefore:

~~~text
open connections per node       does not equal in-flight CQL requests
client request started          may spawn extra speculative executions
executeAsync first page         is not all rows of the query
timeout at client               does not confirm the write failed
~~~

### 12.1. Metric Layers to Distinguish

| Layer | What to Observe | Meaning |
| --- | --- | --- |
| **Session/topology** | connected/available nodes, node status | Ability to select coordinators |
| **Pool per node** | open connections, available request slots/streams, in-flight | Parallel execution capacity per host |
| **CQL request** | started/completed, p95/p99, client timeouts | Logical request at the driver |
| **Retries/speculative execution** | attempts, retries by reason, speculative attempts | Additional generated load |
| **Paging** | first-page latency, next-page fetches, page size | How many pages are actually read |
| **Server** | read/write latency, dropped messages, pending tasks, compactions | Server bottlenecks |
| **Query/data model** | partition hotness, tombstones, coordinator timeouts | Bad query cost/path |

**Native metric names and enablement** depend on the driver 4.x version, registered metric provider (Micrometer/Dropwizard/JMX depending on integration), and configuration. Never copy a metric name from another version and assume it exists.

### 12.2. Distinguishing Client Timeouts from Server Timeouts

A request may:

- Hit a **client request timeout** when total elapsed time exceeds the driver deadline.
- Receive a **read timeout** or **write timeout** from the Cassandra coordinator.
- Fail with **overloaded/unavailable** when replicas/coordinator cannot satisfy the consistency requirement.
- Stall in a **pool request queue** or client **throttling/limiter**.
- Fail on one attempt, after which the driver retries another coordinator.

Each case needs its own `error_kind`. On a **write timeout**, data may already have reached some replicas or been applied to some extent; whether to retry depends on idempotency/consistency and driver retry policy—never treat a timeout as a cluster-wide rollback.

### 12.3. Paging and Measuring Per-Page Latency

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> readFirstPage(
        CqlSession session,
        String tenantId) {
    SimpleStatement stmt = SimpleStatement.builder(
            "SELECT course_id, title FROM courses_by_tenant " +
            "WHERE tenant_id = ?")
        .addPositionalValue(tenantId)
        .setPageSize(100)
        .build();

    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(stmt)));
}
~~~

This is a **method fragment** assuming a suitable table/partition, initialized session, and already-authorized tenant. **First-page latency** is not the time to scan the entire dataset. If the application continues calling `AsyncResultSet.fetchNextPage()`, measure **page count, bytes, fetch latency, cancellations, and pending pages**. Reporting `"query 20 ms"` by timing only `executeAsync` while an export reads 1,000 pages over 60 seconds misrepresents the scope.

### 12.4. Speculative Execution Impacts Actual Load

Some Cassandra driver configurations can dispatch the request to another coordinator when the first is slow in order to curb tail latency. This feature **differs from retrying after an error** and can produce multiple concurrent physical attempts. Measure:

- Logical CQL request count.
- Retry attempts from errors and speculative execution attempts from slowness.
- Per-node in-flight/timeouts/latency.
- Impact on capacity and hot partitions.

Do not enable speculative execution indiscriminately for non-idempotent writes or unsuitable operations. Verify exact driver behavior against policy/statement idempotence and benchmark cluster-wide impact.

### 12.5. Server-Side Cassandra Metrics

Data sources include driver metrics, JMX/Prometheus exporters, cluster management tools, or authorized diagnostics:

~~~text
Client CQL request latency p95/p99
Coordinator read/write latency
Pending tasks / dropped messages
Compaction backlog, disk I/O, GC
Tombstones and large partitions
Connection errors / node unavailability
Consistency-related timeouts
~~~

**Client latency and coordinator/server latency can differ widely** due to pool waits, networking, driver scheduling, serialization, and paging. Never combine vastly different CQL query costs into one p99; group by **allowlisted query shapes**, never full CQL strings carrying tenant/user variables.

## 13. Neo4j Java Driver: Pool Acquisition and Query/Transaction Lifetime

Neo4j executes graph queries where query time can be dominated by traversal depth, fan-out, cardinality, and transaction lifecycle. Separate:

~~~text
Driver connection acquisition
  -> session/transaction start
  -> Cypher RUN
  -> result consumption / streaming
  -> commit/rollback
  -> session/transaction cleanup
~~~

A Cypher query can return its first record quickly while **full result streaming** drags on, keeping the connection/transaction held per driver semantics. Timing only `run()` can miss the result-consumption phase.

### 13.1. Key Indicators

| Metric | Boundary to Clarify |
| --- | --- |
| **Pool acquired/in-use** | Connections currently borrowed per Neo4j driver |
| **Pool acquisition wait** | Waiting for a connection matching target server/role |
| **Connection creation/failure** | Network/auth/TLS/routing issues |
| **Session active** | Open sessions (does not automatically equal socket count) |
| **Transaction active/duration** | From start through commit/rollback/close |
| **Cypher run latency** | Sending query until initial result per API |
| **Result consumption duration** | From initial result until fully consumed |
| **Retries/transient failures** | Driver-managed transaction retries and attempts |
| **Timeout/cancel/rollback** | Logical outcome and transaction state |

**The Neo4j Java Driver's metrics/config API varies by major version.** Verify options and integrations supported by your driver version; do not assume a `driver.metrics()` API exists in every release.

### 13.2. Synchronous Transaction Example: Measure the Full Scope

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class GraphCourseLookup {
    private final Driver driver;
    private final Timer fullTransactionDuration;

    public GraphCourseLookup(
            Driver driver, MeterRegistry registry) {
        this.driver = driver;
        this.fullTransactionDuration =
            Timer.builder("app.db.neo4j.lookup.duration")
                .tag("operation", "course_title_read")
                .register(registry);
    }

    public String readTitle(String tenantId, String courseId) {
        return fullTransactionDuration.record(() -> {
            try (var session = driver.session()) {
                return session.executeRead(tx ->
                    tx.run(
                        "MATCH (c:Course {tenantId:$tenant, " +
                        "courseId:$course}) " +
                        "RETURN c.title AS title",
                        Values.parameters(
                            "tenant", tenantId,
                            "course", courseId))
                    .single().get("title").asString());
            }
        });
    }
}
~~~

**This uses the synchronous Neo4j API.** The timer spans session creation, acquisition, transaction execution, retrieving the single result, and cleanup within the code scope; null/not-found results and exception handling must match your real contract. **Tenant authorization must occur at the security boundary** before calling the adapter. On a WebFlux event loop, offload sync APIs or use the corresponding native reactive/async API.

### 13.3. Distinguishing Managed Transaction Retries

Neo4j managed transaction functions can be re-executed by the driver on transient errors per policy. If the callback has side effects outside Neo4j (sending email, Redis `INCR`, publishing events), those side effects can execute multiple times. Metrics should count:

- Logical application transactions.
- Driver transaction attempts (when supported by instrumentation).
- Retry reasons and attempt durations.
- Commit/rollback outcomes.

Keep transaction callbacks idempotent for permitted side effects or move external effects to an outbox/saga. **A transaction timeout does not prove prior external side effects did not occur.**

### 13.4. When Pool Usage Is Low Yet Graph Queries Are Slow

If acquisition wait is low and open connections are stable while graph p99 is very high, check:

- Cypher `EXPLAIN`/`PROFILE` on test data or safely in production.
- Indexes/constraints on starting node lookups.
- Traversal depth, variable-length paths, Cartesian products, fan-out.
- Result cardinality/streaming and transaction lifetimes.
- CPU, heap/page cache, disk I/O, and cluster leader routing.

Do not scale the pool endlessly to fix a query generating millions of paths.

## 14. Other Stores: Same Metric Contract, Different Sources

The module focuses on MongoDB, Redis, Cassandra, and Neo4j, yet other NoSQL integrations follow the same structure:

| Store | Important Observations | Key Differences |
| --- | --- | --- |
| **DynamoDB AsyncClient** | SDK API latency, retry counts, throttling, HTTP connection pools, capacity | Service-managed capacity/throttling; no server pool visibility |
| **Elasticsearch/OpenSearch** | HTTP client pool, in-flight searches, 429/rejections, search latency, shards, refresh lag | Query cost, search thread pools, aggregations, pagination |
| **MongoDB Atlas/managed** | Client pool + service metrics + server-side profiling when permitted | Server metric access and exact names vary by provider |
| **Managed Redis** | Client-side command metrics, service CPU/memory/connections, evictions | Some `INFO`/`SLOWLOG` privileges may be restricted |

**If you lack access to server metrics**, never fabricate pool/server utilization numbers from client latency. Document the **observability gap** and supplement with client-side signals, cloud provider metrics, or request instrumentation.

## 15. Tracing: Separating Acquire, Execute, and Retry in One Trace

Metrics show **broadly where problems exist**; traces walk through **one sample request**:

~~~text
HTTP GET /courses/{id}                 1.6 s
  auth.check                            12 ms
  redis.get                             480 ms
     redis.command                      480 ms -> timeout
  mongo.find                             900 ms
     pool.acquire                       350 ms
     mongo.command(find)                 25 ms -> transient error
     retry.backoff                      120 ms
     mongo.command(find)                 40 ms -> success
  response.encode                       15 ms
~~~

This is **illustrative**; durations do not have to sum exactly to the HTTP duration because of overlapping operations, span gaps, and scheduling/callbacks. The trace reveals the slowdown came from **a Redis timeout plus Mongo pool wait and backoff**, not a 900 ms Mongo query.

### 15.1. Attaching Tracing Attributes per Semantic Conventions

When using OpenTelemetry (semantic convention versions depend on instrumentation), attributes may include:

~~~text
service.name
db.system.name             (or equivalent per semantic version)
db.operation.name
db.namespace
server.address             (controlled)
error.type
retry.attempt              (in spans/logs only, not as a metric label)
timeout.stage
trace_id / span_id         (in context/correlated logs)
~~~

Do not assume every driver natively emits the exact same attribute set. Conventions and built-in instrumentation evolve across versions. Use **Micrometer Observation/OpenTelemetry bridge** or the Java agent matching your stack, ensuring you do not double-instrument one operation and count latency twice.

### 15.2. Never Record Raw Query/Command Payloads

A Mongo command can contain emails/`tenantId`; a Redis key can leak users/sessions; Cypher parameters can hold account data. In traces/logs:

- Record allowlisted **query shape/name**: `read_course_by_id`, `courses_by_tenant`.
- Optionally record **parameter count/size buckets** instead of raw values.
- Mask/redact secrets, access tokens, user emails, full documents, and PII.
- Restrict sampling/log volume and trace viewing permissions.
- Never put `traceId`/`spanId`/`requestId` into high-cardinality metric labels.
- If logging tenant for investigation is unavoidable, use policy-compliant hashed/pseudonymized IDs.

### 15.3. Asynchronous Spans and Propagation

In Reactor/`CompletableFuture`, a method can return before I/O completes. Creating a span and closing it immediately when returning a `Mono` measures **assembly** rather than execution. Open and close spans around **subscription and terminal signals**, propagating context across schedulers, driver callbacks, and cancellation. Use async-aware instrumentation when possible; for custom spans, test for no leaks and no double-closes.

### 15.4. Logs Must State Outcomes Clearly

A structured log:

~~~json
{
  "service": "course-api",
  "operation": "read_course_by_id",
  "dbSystem": "mongodb",
  "timeoutStage": "acquire",
  "outcome": "timeout",
  "attempt": 2,
  "elapsedMs": 480,
  "traceId": "sanitized-trace-id",
  "errorKind": "POOL_TIMEOUT"
}
~~~

Illustrative content. `TraceId` is typically a random technical identifier kept in controlled log stores; the example uses a placeholder string to avoid confusion with a real trace. Never log raw credentials, business IDs, or payloads. Distinguish **attempt outcome** from **final logical request outcome**.

## 16. Spring Boot Actuator and Prometheus: Controlled Metric Export

In a Spring Boot application using Micrometer, depending on versions/dependencies, Actuator and Prometheus registries can expose registered Java meters. Illustrative configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    distribution:
      percentiles-histogram:
        app.db.operation.duration: true
        app.db.command.duration: true
        app.db.pool.acquire.duration: true
~~~

This is a **reference configuration**; verify property names, registries, exporters, and permissions against your project's Spring Boot/Micrometer version. Histograms must be enabled for relevant timers; if only `count`/`sum` are exported without buckets, `histogram_quantile` cannot be computed over non-existent buckets.

### 16.1. Securing the Metrics Endpoint

Metrics endpoints can reveal topology, service versions, hostnames, database pool names, and incident status. Never expose `/actuator/prometheus` publicly on the Internet just for convenient scraping. Enforce:

- Network policies/ingress ACLs/mTLS or authentication suitable for the environment.
- Exposing only needed Actuator endpoints.
- Keeping secrets out of tags/descriptions/custom metrics.
- Sensible scrape intervals and retention.
- Monitoring time-series counts, heap usage, and exporter overhead.
- Verifying metrics are exported from **all application instances**, not just one Pod.

### 16.2. Distinguishing `rate`, `increase`, and `gauge`

For the `app_db_operations_total` counter:

~~~promql
sum(rate(app_db_operations_total[5m]))
~~~

This gives logical DB operations/second computed from counters over a 5-minute window. `rate` handles counter resets on instance restarts; never read a raw counter value and call it requests per minute.

To count logical operations within a window:

~~~promql
sum(increase(app_db_operations_total[5m]))
~~~

To view current in-flight counts by service and datastore:

~~~promql
sum by (service, db_system) (
  app_db_operations_inflight
)
~~~

These are **illustrative PromQL queries based on the lesson's standardized names**. Actual exported Prometheus names/labels depend on library/registry versions, and labels like `service` appear only when configured as common tags.

### 16.3. p95/p99 Logical DB Latency

With histogram buckets enabled:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system, operation) (
    rate(app_db_operation_duration_seconds_bucket[5m])
  )
)
~~~

For p99, replace `0.95` with `0.99`. Across multiple instances, aggregate by `le` + grouping labels rather than averaging per-Pod p95 values—the mean of percentiles does not equal the percentile of the combined distribution.

**The lesson's timer measures logical operation duration**, so it includes pool wait, driver commands, retries, and backoff. To isolate root causes, create separate histograms for **acquire duration** and **command duration**.

### 16.4. Timeout Rate and Error Rate

Example logical timeout rate:

~~~promql
sum by (db_system, operation) (
  rate(app_db_operation_timeouts_total[5m])
)
/
clamp_min(
  sum by (db_system, operation) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

`app_db_operation_timeouts_total` is an additional counter that must be instrumented when the error classifier confirms a timeout. The earlier `DbOperationObserver` sample counts errors/cancellations/completions only and **does not automatically emit a timeout counter**; add classification logic or a metric adapter tagged with `timeout_stage`.

Similar logic for logical error rate:

~~~promql
sum by (db_system, operation) (
  rate(app_db_operation_errors_total[5m])
)
/
clamp_min(
  sum by (db_system, operation) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

**Watch out when the denominator nears 0:** `clamp_min` prevents division by zero, yet at very low traffic the ratio swings wildly. Alerts should include a **minimum traffic/count gate** and multiple evaluation windows so the team is not paged over one error on a 2-calls/day endpoint unless the SLO requires it.

### 16.5. Retry Rate and Attempt Amplification

When consistently instrumented:

~~~promql
sum by (db_system) (
  rate(app_db_retry_attempts_total[5m])
)
/
clamp_min(
  sum by (db_system) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

`app_db_retry_attempts_total` must specify whether retries are **application-layer or driver-layer**, rather than summing both ambiguously. If both layers are measured, one application retry can contain two driver attempts; when aggregating, clarify that these are two distinct event types.

~~~promql
sum by (db_system) (
  rate(app_db_command_attempts_total[5m])
)
/
clamp_min(
  sum by (db_system) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

This ratio is **commands per logical operation**, not a pure "retry factor" if a logical call normally runs multiple commands or `getMore` pagination. Measure per **query shape** against baseline to avoid false alarms.

### 16.6. Pool Saturation and Pending Acquires

Assuming standardized gauges:

~~~promql
app_db_pool_checked_out
/
clamp_min(app_db_pool_max_connections, 1)
~~~

~~~promql
sum by (db_system, pool) (
  app_db_pool_pending
)
~~~

`app_db_pool_checked_out` and `app_db_pool_max_connections` are normalized example names not yet present in the Java snippets. For Redis Lettuce multiplexing or Cassandra request streams, adapt the pool ratio to the **driver's capacity model** rather than pretending JDBC-style socket checkout gauges exist.

### 16.7. Combining Signals to Pinpoint Bottlenecks

~~~text
HIGH pool utilization + pending high + checkout wait high
    -> pool bottleneck, leaks, long-lived transactions,
       too many in-flight operations.

LOW checkout wait + HIGH command latency
    -> DB query/host/network/server load.

HIGH retry attempts + HIGH timeout + LOW throughput growth
    -> retry amplification/storm, need to reduce retry budget.

LOW connections + HIGH Redis command queue
    -> multiplexed client, command backlog/hot Redis.
~~~

Do not alert solely on `connections > 80%`. Inspect trends alongside **pending queues, acquire p95, and logical latency/errors** to eliminate alert noise.

## 17. Recommended Dashboard: Four Tiers from User to Server

A diagnostic dashboard typically contains these rows:

| Row | Panels | Purpose |
| --- | --- | --- |
| **1 — User impact** | HTTP RPS, p50/p95/p99, error rate, canceled requests | Confirm user-facing symptoms |
| **2 — Logical DB** | Operation rate/in-flight, logical latency, timeouts by stage | Isolate service/operation |
| **3 — Driver/Pool** | Open/checked-out/idle, pending, acquire wait p95, command p95, retries | Locate queues, sockets, or retries |
| **4 — Server/Resources** | CPU, disk, memory, network, slow queries, hot partitions, Redis evictions, cluster events | Confirm root cause in storage |

### 17.1. Driver-Specific Panels

| Driver | Connection/Pool Panel | In-Flight Panel | Timeout/Retry Panel |
| --- | --- | --- | --- |
| **MongoDB** | Checked-out/idle, checkout wait, per host | In-flight commands, cursors/transactions | Checkout failures, command timeouts, retryable reads/writes |
| **Redis** | Client connections, Jedis borrowed, Lettuce command queue | Pending/pipelined commands | Command timeouts, reconnects, redirects/retries |
| **Cassandra** | Per-node connections and available protocol streams | In-flight CQL, active/pending page fetches | Client/server timeouts, retries, speculative attempts |
| **Neo4j** | Pool acquired/idle/acquire wait | Active sessions/transactions/result consumption | Transaction timeouts, transient retries, rollbacks |

**This table is a conceptual blueprint** and does not claim every driver exposes every gauge natively. Where a native metric is absent, clearly display **"not measured"** or build a tested adapter; never plot fake zeros for uninstrumented items.

### 17.2. Why Both a Service Dashboard and a Database Dashboard Are Needed

A **service view** tells developers which endpoint/read path is failing; a **database view** tells infrastructure teams which host/partition/pool is overloaded. When MongoDB is shared by multiple Java services, rising server CPU does not immediately identify which service caused the spike. Use service/operation tags plus tracing/query shapes to bridge both views without exposing raw tenant/user IDs on public dashboards.

### 17.3. Units and Aggregation

Timers export in **seconds** under common Prometheus conventions. If dashboards display **milliseconds**, convert units and labels accurately to avoid 1,000× errors. **Average duration** hides tail latency: p99 matters when a slice of users time out while p50 stays flat.

Never compute service-wide p95 by taking the **average of per-Pod p95s**; aggregate histogram buckets properly or use a backend supporting valid quantile aggregation. Aggregated histogram buckets must share identical bucket boundaries (`le`) across instances.

## 18. Alerting: Tying Symptoms to Action

Design alerts around **user impact + actionability**, avoiding paging on vanity metrics:

| Alert | Illustrative Condition | First Action |
| --- | --- | --- |
| **DB logical p99 breaches SLO** | Sustained high p99 with sufficient traffic | Compare acquire vs. command latency |
| **Pool near saturation** | High utilization + rising pending/acquire wait | Inspect long transactions, concurrency, leaks |
| **Rising timeouts** | Timeout rate/age above threshold with user impact | Classify timeout stage/driver |
| **Retry amplification** | Retries/operation far above baseline | Check backoff, nested retries, budget |
| **Redis reconnect storm** | Reconnects + command timeouts + cache misses rising | Check network/cluster/failover and fallback |
| **Cassandra node saturation** | High per-node in-flight + rising timeouts/drops | Inspect hot partitions/coordinators |
| **Neo4j transactions stuck** | High transaction duration + pool pending | Check Cypher/result consumption/cleanup |
| **Monitoring blind spot** | Scrape failure / no data / collector errors | Verify telemetry before assuming system is healthy |

### 18.1. Numeric Thresholds Are Examples Only

~~~text
Logical DB timeout rate > 2% over 10 min with sufficient request volume
Pool checked-out/max > 90% + pending > 0 for 5 min
Acquire wait p95 > 200 ms over 10 min
Retry attempts / logical operation > 0.25 vs. baseline near 0.02
DB operation p99 > 1.5 s when SLO allows 1.0 s
~~~

Thresholds **are not universal defaults**. Choose them based on SLOs, traffic, driver behavior, baselines, peak hours, and operational capacity. Pair with **multi-window burn-rate** alerts for critical SLOs; avoid firing multiple duplicate alerts for the same database incident.

### 18.2. Rising Retries Do Not Always Warrant Paging

A brief failover can bump retry counts while keeping error rates near 0 and latency inside the SLO. That is a **signal to log and review**, not necessarily a reason to wake on-call at midnight. By contrast, sustained retry growth causing pool saturation—even while HTTP success remains high—warrants prompt investigation.

### 18.3. Alert When Metrics Disappear

If dashboards show zeros because the scraper stopped collecting metrics, operators might assume "no errors". Monitor **scrape health**, missing series, exporter restarts, and data freshness; distinguish **genuine zeros** from **missing/unmeasured data**.

## 19. Investigation Runbook: From HTTP p99 to Root Cause

Suppose an alert fires:

~~~text
SERVICE=course-api
HTTP p99=3.5 s
logical Mongo read p99=2.9 s
Mongo error rate=3%
~~~

### Step 1 — Determine Blast Radius

Check affected services/endpoints, environment, traffic, impacted tenants/regions (via authorized dashboards), success rate, and recent changes: deployments, pool config, driver versions, index migrations, failovers. Never conclude from a single instance's metrics.

### Step 2 — Break Down Application-Side Time

Compare **HTTP total**, **logical DB duration**, **pool acquire wait**, **driver command duration**, **retry backoff**, and **serialization** via tracing. If logical DB p99 is high while command p99 is low, the gap likely sits in **queueing/acquisition/retries**.

### Step 3 — Inspect Pool and In-Flight

~~~text
checked-out/max ≈ 100%
pending acquire rising
acquire p95 rising
active cursors/transactions rising
~~~

Investigate leaks, long-lived sessions, query fan-out, async cancellations failing to free resources, concurrency limits, and pool topology. Do not raise max pool size immediately if the DB server is already saturated.

### Step 4 — Inspect Timeout Stage and Retries

If timeouts cluster at **pool acquire**, prioritize reducing wait, tuning admission control, capping in-flight, and releasing connections. If timeouts hit **command/server**, examine queries and infrastructure. If **retry attempts** surge, review driver/application retry policies and overall deadlines.

### Step 5 — Inspect the Server

MongoDB explain/indexes/slow commands, Redis `commandstats`/latency, Cassandra per-node/hot partitions, Neo4j Cypher `PROFILE` and transaction metrics. Check server CPU, memory, disk, network, and cluster health against client-side timings.

### Step 6 — Remediate in Priority Order

Options include:

- Temporarily cap concurrency/rate to ease saturation.
- Dial back or trip a circuit breaker on ineffective retries.
- Roll back recently changed config/indexes if supported by evidence.
- Fix queries/filters, batching/pagination, pool leaks, and transaction lifetimes.
- Tune pool/timeouts only after confirming bottleneck and DB capacity headroom.
- Scale service/DB when workload demands it, while controlling total fleet connections.

**Never apply destructive database changes or bypass authorization/data-consistency just to "rescue" latency.** For writes with unknown outcomes, evaluate idempotency before manually retrying.

### Step 7 — Verify and Document

After mitigations, watch p95/p99, timeouts by stage, pool pending, retry amplification, and data correctness. Update dashboards, regression tests, and runbooks rather than closing the alert merely because a metric dipped below threshold once.

## 20. Four Operational Reference Cases

### 20.1. Case A: Pool Checkout Timeout

~~~text
HTTP RPS:                 unchanged
Mongo checked-out/max:    99%
Mongo pending acquire:    200
Acquire p95:              800 ms
Mongo command p95:         40 ms
Logical operation p95:     900 ms
Timeouts stage:           acquire
~~~

**Primary diagnosis:** connection pool contention, long-lived operations, or N+1 fan-out. Server queries are relatively fast, so adding indexes is unlikely to help immediately. Use traces and cursor/transaction metrics to find operations holding connections; reduce in-flight/retries, and adjust pool size only if the DB has headroom.

### 20.2. Case B: Slow Query/DB Server

~~~text
Checked-out/max:           35%
Pending acquire:            0
Acquire p95:                3 ms
Command p95:             2.5 s
Timeouts stage:         command/server
Server CPU/IOPS:         high
~~~

**Primary diagnosis:** server query plan/hot partition, disk, locks, or cluster overload. If a MongoDB query `COLLSCAN`s many documents, adding app threads or pool connections will not reduce query cost.

### 20.3. Case C: Retry Storm

~~~text
Logical reads/s:           200
Physical attempts/s:      800
Logical error rate:       1%
Retry rate:               surging
DB CPU:                   100%
Latency p99:              rising
~~~

Some requests eventually succeed, yet attempt cost quadrupled. **Lower retry budgets**, apply jitter/backoff, admission control/circuit breakers, and fix the transient cause before increasing backend load.

### 20.4. Case D: High Redis Queue Despite Low Connections

~~~text
Redis open connections:       2
Lettuce pending commands:  3,000
Redis command p99:          1.4 s
Redis timeouts/s:            rising
Mongo fallback/s:           rising
~~~

This points to an async command backlog, Redis server overload, hot keys, or network stalls. **Never infer spare Redis capacity from a low connection count.** Rate-limit MongoDB fallback so cache failures do not cascade to the primary DB; inspect command queues, Redis latency, memory/evictions, and failover events.

## 21. Testing Instrumentation: Counters Must Be Consistent

Instrumenting a metric and seeing numbers on a dashboard **does not prove it counts accurately**. Test lifecycle scenarios:

| Scenario | Logical Operations | In-Flight After Completion | Attempts/Retries |
| --- | --- | --- | --- |
| Immediate success | +1 | Returns to 0 | 1 attempt, 0 retries |
| Non-retryable error | +1 | Returns to 0 | 1 attempt |
| Transient error, succeeds on 2nd try | +1 | Returns to 0 | 2 attempts, 1 retry |
| All 3 attempts fail | +1 | Returns to 0 | 3 attempts, 2 retries |
| Subscriber cancels before completion | +1 if subscribed | Returns to 0 on logical signal | Physical work may still run |
| Publisher created but never subscribed | 0 | Unchanged | 0 attempts |
| Multiple subscribers on same cold `Mono` | Each subscription counts as one operation per current contract | Non-negative after completion/cancel | Depends on source/retry |
| `SourceFactory` throws immediately | +1 then error | Returns to 0 | Network command may not have run |

**Crucial definition:** the `DbOperationObserver` pattern counts **each subscription** as one logical operation. If a caller shares/caches a `Publisher` across subscribers, "one subscription = one logical operation" may diverge from "one HTTP request" or "one DB invocation". Place the observer at the right business boundary to prevent over- or under-counting.

### 21.1. JUnit + `StepVerifier` Testing Cancellation Gauge

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class DbOperationObserverTest {
    @Test
    void cancellationReleasesLogicalInflight() {
        try (SimpleMeterRegistry registry =
                 new SimpleMeterRegistry()) {
            var observer = new DbOperationObserver(
                registry, "mongodb", "course_read");

            Mono<String> neverCompletes =
                observer.observe(() -> Mono.never());

            StepVerifier.create(neverCompletes, 0)
                .expectSubscription()
                .then(() ->
                    assertEquals(
                        1.0,
                        registry.get(
                            "app.db.operations.inflight")
                            .tags(
                                "db_system", "mongodb",
                                "operation", "course_read")
                            .gauge().value()))
                .thenCancel()
                .verify();

            assertEquals(
                0.0,
                registry.get("app.db.operations.inflight")
                    .tags("db_system", "mongodb",
                          "operation", "course_read")
                    .gauge().value());
        }
    }
}
~~~

**What this test verifies:** logical in-flight increments on subscription and decrements on cancellation. **What it does not verify:** that the MongoDB server aborted the query or returned the connection to the pool. Integration tests with the real driver/DB are required for those layers. The test uses `reactor-test` and `micrometer-core` in test scope.

### 21.2. JUnit + `StepVerifier` Counting Actual Retries

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

import static org.junit.jupiter.api.Assertions.*;

class RetryAttemptTest {
    @Test
    void twoRetriesMeanThreeAttempts() {
        AtomicInteger attempts = new AtomicInteger();
        AtomicInteger retryDecisions = new AtomicInteger();

        Mono<String> observed =
            Mono.defer(() -> {
                    int n = attempts.incrementAndGet();
                    return n < 3
                        ? Mono.<String>error(
                            new IOException("transient"))
                        : Mono.just("ok");
                })
                .retryWhen(
                    Retry.max(2)
                        .filter(e -> e instanceof IOException)
                        .doBeforeRetry(signal ->
                            retryDecisions.incrementAndGet())
                );

        StepVerifier.create(observed)
            .expectNext("ok")
            .verifyComplete();

        assertEquals(3, attempts.get());
        assertEquals(2, retryDecisions.get());
    }
}
~~~

This test demonstrates **application attempts** on a cold source. Drivers may have internal retries invisible to this test. Under cancellation during backoff, retry decisions and real attempts can diverge; write dedicated tests if the metric contract demands exact alignment.

### 21.3. Virtual Time Testing Logical Timeouts

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class LogicalTimeoutTest {
    @Test
    void reportsTimeoutAfterDeadline() {
        StepVerifier.withVirtualTime(
                () -> Mono.<String>never()
                    .timeout(Duration.ofSeconds(3)))
            .thenAwait(Duration.ofSeconds(3))
            .expectError(TimeoutException.class)
            .verify();
    }
}
~~~

**Virtual time** tests reactive timers/operators without waiting 3 real seconds; it does not simulate socket timeouts, pool acquisition, database execution, or physical work cancellation. Use **controlled live dependencies/network proxies** in integration tests to verify driver timeouts.

### 21.4. Testing Error Semantics

Build an adapter emitting each defined failure type:

~~~text
PoolAcquireTimeout
DriverCommandTimeout
ApplicationTimeout
ServerTimeout
Throttled
AuthenticationFailure
ValidationFailure
UnknownCommitOutcome
~~~

Expectations:

- **timeout counter** increments only when the event is genuinely a timeout per taxonomy.
- **retryable reads** and **non-retryable auth/validation** errors are distinguished.
- Logical errors are counted **once**, despite intermediate failing attempts.
- Retry counters are not double-counted by both an app wrapper and a driver listener.
- A cache error covered by fallback does not count as a logical HTTP error when fallback succeeds, while still recording on cache attempt/operation metrics.
- Traces/spans close on complete/error/cancel without negative gauges or span leaks.

### 21.5. Metrics Must Have Cardinality Tests

With 10,000 distinct course IDs and 100 distinct tenant IDs, meter series counts **must not scale linearly with IDs** when measuring allowlisted operations. Inspect `MeterRegistry` to confirm series remain bounded by `service`, `dbSystem`, `operation`, and `outcome`/`pool`; add tests or meter filters rejecting unapproved high-cardinality tags.

## 22. Integration Testing: Injecting Faults at the Exact Layer to Measure

Tests using only `Mono.just` or mocked drivers rarely surface pool contention. Use dedicated test environments with MongoDB replica sets, Redis, Cassandra, Neo4j, or test containers/dependencies faithful enough to reproduce faults.

### 22.1. Testing MongoDB Pool Exhaustion

Configure a small max pool **in the test environment only**, and launch enough concurrent requests holding valid connections long enough to observe. Verify:

1. Open and checked-out connections hit the driver limit.
2. Pending checkouts and acquire latency climb.
3. Acquire timeouts classify under **pool/acquire**, not misattributed to server queries.
4. Once tasks finish, checked-out and pending return to baseline.
5. Cursor/transaction closes and listener gauges never go negative.
6. If the client retries, retry counts are accurate and do not spawn unbounded tasks.

Avoid locking/blocking commands that could disrupt shared clusters. Never induce pool exhaustion in production.

### 22.2. Testing Redis Slow Commands / Network Outages

Reproduce each fault separately:

- Redis server takes a long time to execute one command.
- High network latency while server command execution stays fast.
- Connection drops or TLS handshake failures.
- Commands queued in Lettuce's command queue; client command timeouts.
- Redis Cluster failovers/redirects.
- Cache outages triggering bounded fallback to MongoDB.

Verify dashboards keep **command latency**, **connections/reconnects**, **in-flight queues**, and **fallback rates** distinct rather than collapsing them into one generic error count. Remember Redis server `SLOWLOG` does not reflect client-side network latency.

### 22.3. Testing Cassandra Coordinator Timeouts

Create controlled test data with a hot partition and configure driver retries/speculative execution per test scenario. Verify:

- Client timeouts and server timeouts are distinguished by exception types.
- Per-node metrics pinpoint the troubled coordinator.
- Retry/speculative attempts are counted separately when supported by instrumentation.
- Paged queries issuing multiple physical requests are not misclassified as retries.
- On write timeouts, test idempotency/consistency instead of assuming rollback.

### 22.4. Testing Neo4j Long-Running Transactions

In a test environment, hold transactions/result streams longer than baseline while issuing concurrent session requests. Verify **pool acquire wait**, **transaction duration**, **session cleanup**, **rollbacks**, **retry callbacks**, and resource cleanup after cancellation. Never place real HTTP/email side effects inside retryable transaction callbacks.

### 22.5. Using Bounded Fault Injection

Network proxies, containers, or controlled test services can inject latency, disconnects, or throttling. Rules:

- Change **one factor** at a time when isolating cause.
- Record **baseline before**, **comparison after**, across multiple concurrency levels.
- Document driver/server versions, connection pool settings, and timeout/retry configs.
- Clean up test data without exposing keys/tokens.
- Never run destructive overload/network chaos on production.
- Distinguish **missing metric** from **zero metric**.

## 23. Load Testing and Capacity Modeling: Don't Be Fooled by Pool Max

A service runs **10 Pods**, each with a MongoDB max pool of **50 connections**:

\[
\text{configured fleet max connections}
= 10 \times 50 = 500
\]

If HPA scales to 40 Pods, the fleet can permit up to **2,000 configured connection slots**—before counting multiple MongoDB servers, other connection types, `mongos`/replica topologies, or overhead. That is not the number of sockets open right now, yet the **capacity envelope** grows 4× as the app scales. The database server can run out of connection capacity or throughput even while each Pod looks fine.

### 23.1. Fleet-Wide Connection Budget

Never tune one instance in isolation:

~~~text
service A: 20 pods × max 50 connections = 1,000 potential slots
service B: 10 pods × max 40 connections =   400 potential slots
workers:    5 pods × max 30 connections =   150 potential slots

configured fleet envelope = 1,550 slots
~~~

For MongoDB, per-host pools complicate fleet math further; for Redis Lettuce and Cassandra, one connection can multiplex many operations. **This calculation is only a capacity-planning step**, not a substitute for real active/open/in-flight metrics.

### 23.2. Testing Load Levels with Identical Data and SLOs

| Phase | Workload | What to Record |
| --- | --- | --- |
| Baseline | 10 concurrent requests | p50/p95, sockets, attempts |
| Moderate load | 50 concurrent requests | In-flight, acquire wait, command latency |
| Near capacity | 200 concurrent requests | Pending, timeouts, retries, saturation |
| Degraded backend | Latency × 5 | Backoff, retry amplification, queues |
| Recovery | Backend returns to normal | Queue drain, baseline gauges, error recovery |

Numbers are illustrative; realistic workloads must match **read/write mix, payload sizes, tenant distribution, cache hit ratio, query patterns, and request deadlines**. Never test only a single hot key and generalize to the entire NoSQL module.

### 23.3. Higher Throughput with Worse Tail Latency

An app can raise completed RPS by allowing more concurrency, yet p99 breaches the SLO, pool waits grow, and retries explode. In that case, higher throughput **is not an improvement**. Evaluate on **goodput**: requests completing on time, with valid data, within acceptable error and consistency limits.

### 23.4. Post-Load Evaluation

Once the load generator stops:

- Logical in-flight must return to baseline.
- Pending pool acquires and driver commands must drop.
- Idle connections may remain open as retained by the pool—**they do not need to drop to 0**.
- Traces have no non-terminal dangling spans per contract.
- Cursors/transactions do not leak.
- Timeout/retry rates return to baseline.
- No duplicate writes or unresolved unknown outcomes remain.

If logical in-flight drops to 0 while driver work stays elevated, cancellation/timeout may not be releasing physical operations as expected.

## 24. Observability Security and Instrumentation Cost

Observability can become a **data leak vector** if queries, values, tenant IDs, or tokens are automatically copied into telemetry. Worse still: a shared dashboard exporting per-customer metric labels lets unauthorized viewers infer other organizations' scale and status.

### 24.1. Telemetry Data Classification

| Data | Safer Usage |
| --- | --- |
| **dbSystem/operationName/outcome** | Bounded code-defined tags |
| **Pool name/node role/region** | Bounded tags with appropriate viewer permissions |
| **Tenant/user/course ID** | Never as metric labels; only in pseudonymized, access-controlled traces/logs if genuinely needed |
| **Query parameters/Redis keys/Neo4j Cypher values** | Never log raw; use query shapes/templates or hashed identifiers where policy permits |
| **Access tokens, connection strings, passwords** | Never in logs/traces/metrics; redact/mask |
| **Exception messages/stack traces** | Sampled and redacted in traces/logs; normalized error types in metric labels |
| **Server topology/IP/host** | Restrict dashboard/metrics endpoint access; review network metadata exposure |

### 24.2. Cardinality Is a Form of Resource Exhaustion

Generating a metric series per `courseId`, `tenantId`, `userId`, and `traceId` can explode time series into the millions, causing:

- High heap usage in the Java process/registry.
- Overload on collectors/scrapers and the metrics backend.
- Slow dashboard queries or dropped data.
- High storage costs and leaked sensitive metadata.

Mitigations: **allowlisted tags**, bounded outcome/error categories, fixed operation names, cardinality checks during load tests, and governance on every new custom metric. For high-cardinality diagnostics, use **sampled, access-controlled traces/logs**.

### 24.3. Sampling Can Skew Error Rates If Misused

Counter metrics must be collected reliably enough to measure **error budgets**. Traces might sample 1% of requests. Taking 1% of traces and counting errors to estimate total timeout rates without proper sampling math/weighting produces severe bias—especially when error-biased tail sampling is active. Never substitute **sampled trace counts** for logical operation counters.

### 24.4. Instrumentation Has Its Own Latency

A `CommandListener` callback must never:

- Perform synchronous file I/O or call a remote metrics service per command.
- Serialize full BSON commands just to log them.
- Register new meters with unbounded tags on every request.
- Hold global locks for long periods or block driver event-loop threads.
- Call another database to "log an error" when a command fails.

Prefer low-cost counters/timers, asynchronous or scrape-based exporters, buffered logging with explicit drop policies, and overhead benchmarks. **Never sacrifice data correctness to cut overhead**; mandatory audit events need a dedicated durable path rather than being dropped like debug logs.

### 24.5. Telemetry Does Not Replace Backups or Audits

Metrics with 15-day retention are not an immutable transaction audit log. Sampled traces do not guarantee complete records for legal compliance. For auditable business records, use **durable, integrity-protected audit logs/outboxes with dedicated retention**; observability exists primarily to detect and investigate operational behavior.

## 25. Layer-by-Layer Implementation Checklist

### 25.1. Contracts and Scope

- Are **logical operation**, **driver attempt**, and **physical command** consistently defined?
- How many DB operations can one HTTP request generate? Are there N+1 queries or fan-out?
- Does each metric have a clear **type/unit/tags/source/owner**?
- Are counters used for events, gauges for state, and histograms for duration distributions?
- Is it clear whether a metric is measured at **subscribe**, **driver command**, **pool event**, or **server**?
- Are logical successes kept separate from attempt successes across retries?
- Are **complete, error, cancel**, and **unknown write outcomes** distinguished?

### 25.2. Connections and Resources

- Are pool open/idle/checked-out/max and pending measured accurately per driver?
- Are checkout/acquire p95/p99, timeouts, and failed acquires tracked?
- Are per-host metrics available when drivers use per-node pools?
- Is Redis Lettuce multiplexing measured via command queue/in-flight rather than confused with borrowed connections?
- Are Cassandra per-node available streams/in-flight, retries, and speculative attempts tracked separately?
- Is Neo4j transaction/result consumption lifetime measured through cleanup?
- Are MongoDB cursors/`getMore`/long-lived transactions observed?
- Do pool checked-out counts, cursors, and transactions return to baseline when load stops?
- Has the **fleet-wide configured connection budget** under HPA scaling been calculated?

### 25.3. Timeouts and Retries

- Are connect/TLS/acquire/command/server/app/gateway timeouts separately defined?
- Does the timeout classifier use exception types/codes rather than ad-hoc message regexes?
- Does the logical deadline encompass attempts and backoff?
- Does the driver have default retries? How much more does the app retry?
- Do retries enforce max attempts/backoff/jitter/budgets without unintended multi-layer stacking?
- Are retry reasons classified (transient, throttled, topology)?
- For writes, are idempotency/conditional versions/unknown-outcome reconciliation in place?
- Are timeout/retry rates compared against the proper denominator and baseline?
- Have you verified cancellation does not automatically halt server-side work?

### 25.4. Telemetry and Security

- Are Micrometer/Actuator/Prometheus/OTel dependencies and versions compatible?
- Are histogram buckets enabled before plotting percentiles?
- Do dashboards display consistent seconds/milliseconds units?
- Are raw tenant/user/resource IDs, query text, and secrets excluded from metric labels?
- Does trace context propagate properly across Reactor/`CompletionStage`/callbacks?
- Are metrics endpoints secured with network/auth controls and dashboard permissions?
- Have cardinality and instrumentation overhead been tested?
- Are scrape health/no-data alerts configured so missing data is not mistaken for zero?
- Are logs/traces diagnostic enough while properly redacted with bounded retention?

### 25.5. Testing and Operations

- Are there JUnit/`StepVerifier` tests for unsubscribed publishers, success/error/cancel/retry?
- Do driver integration tests separate pool acquire timeouts from command timeouts?
- Have slow backends, network disconnects, failovers, and cluster throttling been tested?
- Has active driver work after logical timeout/cancel been verified?
- Do load tests cover varied concurrency, read/write/cache mixes, and p99?
- Are alerts tied to user impact rather than just `connections > threshold`?
- Do runbooks distinguish pool bottlenecks, query bottlenecks, and retry storms?
- Is data correctness/idempotency verified after incidents rather than checking only that metrics returned to normal?

## 26. Misconceptions to Eliminate

**"Low open connection count means the database has plenty of spare capacity."** Not necessarily. Async Redis can multiplex thousands of commands over a few connections; server queries can also be slow even while pools are unsaturated.

**"Open connection count equals currently running requests."** False across many drivers: pool reuse, multiplexing, multiple attempts, sessions, and cursors separate the two numbers.

**"An open but unused connection is a leak."** Not necessarily. Pools intentionally retain idle connections for reuse; leaks show up as resources not released/cleaned up after work completes.

**"Connection pool max=50 means the service has at most 50 logical requests in flight."** False. Requests may queue on the pool, a single connection may multiplex commands, and the app can still hold many concurrent HTTP requests.

**"100% pool utilization means increase max immediately."** No. Inspect pending/acquire wait, query latency, cursor/transaction lifetimes, and DB capacity first.

**"MongoDB `CommandListener` saw 10 `find` calls, so there were 10 HTTP requests."** False. One logical request can issue multiple commands; retries, `getMore`, transactions, and other endpoints skew the count.

**"One Cassandra `CqlSession` is one TCP connection."** False. A session manages connections across multiple nodes; protocol streams carry many concurrent CQL operations.

**"Redis `blocked_clients` equals the number of Java threads blocked calling `GET`."** False. It is a server-side metric for clients waiting on blocking Redis commands per Redis semantics.

**"Neo4j `tx.run` returned fast, so the full query finished."** False. Result consumption/streaming and transaction closing can still hold time and resources.

**"Time measured in the HTTP handler is DB command duration."** False. HTTP includes auth, queues, acquisition, retries, serialization, and networking.

**"Logical in-flight dropping to 0 on cancel means the server query stopped."** False. Physical I/O may still be executing.

**"Reactor's timeout always interrupts a waiting synchronous driver."** Interruption and driver cancellation are not guaranteed.

**"If the client timed out, the write definitely did not commit."** False. It may be an unknown outcome requiring idempotency/verification.

**"Increasing timeouts fixes a slow DB."** No. It often just holds resources longer, increasing in-flight operations and queues.

**"Retries reduce errors, so raise `maxAttempts`."** No. Retry storms overload the DB, worsen tail latency, and can cause even more errors.

**"Retry attempt count equals logical error count."** False. One logical success can undergo several failed attempts.

**"Kafka/CDC consumer retries have the same semantics as driver request retries."** No. They operate at different layers; do not merge counters without defining semantics.

**"A metric counter reading 1000 means 1000 requests in the last 5 minutes."** False. Counters accumulate from process start; use `rate`/`increase`.

**"Cluster average latency across nodes is enough to catch p99."** No. Tail latency is masked by mixing workloads and averaging.

**"Averaging Pod p95s gives the service-wide p95."** False. Aggregate histogram buckets properly instead.

**"Having a Micrometer Timer means `histogram_quantile` always works."** No. Histogram buckets or backend quantile support must be enabled.

**"An exception containing the word `timeout` is retryable."** False. Decide by exception type, stage, operation idempotency, and deadline.

**"Tagging Redis key/`tenantId` helps debugging and causes no harm."** False. It causes cardinality explosions and data exposure.

**"If BlockHound reports no errors, the event loop is never blocked."** Insufficient. Driver/native calls, queue saturation, and tooling limits still apply.

**"No scrape data means no errors."** False. Monitoring itself can break; alert on no-data/scrape-health.

**"Once timeouts are gone, all writes succeeded exactly once."** Not guaranteed. Unknown outcomes and retries can create duplicates or break consistency.

**"Just adding Pods scales throughput infinitely."** False. Total connection envelopes and DB capacity can cause sharper bottlenecks when autoscaling.

## 27. Scenario Exercises

**Q1 — Open vs. in-flight.** A Redis service using Lettuce shows 2 connections, 1,000 unfinished async `GET`s, and 200 command timeouts/minute. Can you conclude low connection count means Redis is not overloaded?

**Q2 — Connection pool.** MongoDB pool max=40, open=40, checked-out=39, idle=1, pending=120, acquire p95=600 ms, while command p95=20 ms. Which bottleneck should you investigate first?

**Q3 — Slow DB query.** MongoDB checked-out/max=30%, pending=0, acquire p95=3 ms, command p95=2 s. Should you raise pool max or inspect the query plan?

**Q4 — Gauge vs. counter.** In-flight operations=15 is sampled every 15 seconds. Should you add the 4 samples in one minute and report 60 operations executed?

**Q5 — Counter semantics.** Counter `logical_operations_total` rises from 10,000 to 10,600 over 5 minutes. How many logical operations occurred in that window, assuming no reset?

**Q6 — Attempts.** 100 logical reads: 90 succeed immediately, 8 succeed on attempt 2, 2 fail after attempt 3. What are total physical attempts and extra retry attempts if each app attempt corresponds to one physical command?

**Q7 — Multiple retry layers.** Application allows max 3 attempts; driver allows max 2 physical attempts per app attempt. Assuming no cancellation and every attempt retries maximally, how many physical attempts can one logical request send?

**Q8 — Retry storm.** Over 10 minutes, logical RPS stays flat while physical DB attempts quadruple, and timeouts plus p99 rise. Should you raise `maxAttempts` or shrink the retry budget and investigate the database?

**Q9 — Unknown outcome.** A Redis `INCR` was sent to the server and the client timed out. Is it safe to retry unconditionally so it increments once?

**Q10 — Timeout stage.** The application times out before obtaining a connection; MongoDB's command listener sees no `find` dispatched. Which layer could this timeout be?

**Q11 — Deadlines.** Gateway timeout is 2 seconds; the app retries three times with a 2-second driver timeout per attempt. What is wrong with this deadline configuration?

**Q12 — Reactor cancellation.** `StepVerifier` shows a `Mono` canceled and app in-flight drops to 0. Does that prove the running MongoDB query stopped?

**Q13 — Jedis and Lettuce.** Why can two clients handling 20 concurrent Redis commands report vastly different connection counts?

**Q14 — Redis `blocked_clients`.** `INFO clients` shows `blocked_clients=2`. Does that mean only 2 Java threads are blocked on Redis `GET`?

**Q15 — Redis `SLOWLOG`.** Client `GET` p99=1 s while Redis `SLOWLOG` shows no slow `GET`s. What could the causes be?

**Q16 — Cassandra.** Cassandra `CqlSession` has 4 connections to a node and 200 in-flight requests. Is this a metric bug?

**Q17 — Cassandra paging.** `executeAsync` first page finishes in 15 ms; a worker fetches 100 more pages over 2 minutes. Should you report end-to-end query latency as 15 ms?

**Q18 — Speculative execution.** Cassandra enables speculative execution and reports high physical attempts even though logical CQL requests did not grow. Is this equivalent to retrying after errors?

**Q19 — Neo4j.** Cypher `run()` returns a result in 10 ms, then the consumer iterates hundreds of thousands of records over 25 seconds. What additional metric must be measured?

**Q20 — Neo4j managed transaction.** A transaction callback is retried by the driver on a transient error and sends an HTTP notification inside. What is the risk?

**Q21 — Command listener.** MongoDB `CommandListener` records 1 `find` and 5 `getMore` events. Can that be called 6 logical HTTP requests?

**Q22 — Metrics placement.** `DbOperationObserver` is placed inside a retried `Mono` source. Counter `started` increments three times for one HTTP request. How do you fix it to count logical operations?

**Q23 — `Mono` assembly.** Code increments in-flight in a method returning `Mono` before subscription. What happens if the client never subscribes?

**Q24 — Cold publisher.** The same cold `Mono` is subscribed to twice. If each subscription re-runs the query, how many DB invocations should proper instrumentation count?

**Q25 — Micrometer histograms.** A dashboard uses `histogram_quantile` while the exporter emits only `count` and `sum`. What is missing?

**Q26 — Aggregated p95.** Two Pods have individual p95s of 10 ms and 1 s. Is their average 505 ms the service-wide p95?

**Q27 — PromQL `rate`.** Why use `rate`/`increase` on a counter instead of taking its current value as "requests per 5 minutes"?

**Q28 — Metric labels.** A developer tags `courseId`, `tenantId`, `userId`, and `traceId` on every DB operation. What are the risks?

**Q29 — Trace duration.** A WebFlux method builds a `Mono`, creates a span, and closes it right before returning the `Mono`. Does the measured duration reflect database time?

**Q30 — Retry classification.** A query fails due to authentication denied. Should it be marked transient and retried with exponential backoff?

**Q31 — Driver timeout vs. application timeout.** App times out after 1 s, driver times out after 5 s. User request canceled, yet the DB pool stays busy. Why?

**Q32 — Horizontal scaling.** 10 Pods with max 50 Mongo connections each. HPA scales to 30 Pods. From what to what does the configured connection slot envelope grow before topology considerations?

**Q33 — No-data dashboard.** Prometheus fails to scrape the app for 10 minutes, and the timeout rate chart shows 0. Should you report the service has recovered?

**Q34 — Metrics and PII.** A MongoDB command listener logs raw BSON filters containing emails and tokens. What kind of bug is this and what should be measured instead?

**Q35 — Pool leak.** After a load test stops, open connections stay at max with checked-out=0, idle=max, and pending=0. Is there definitely a leak?

**Q36 — Real pool leak.** After traffic stops, checked-out fails to drop, transactions/cursors stay alive, and pending requests stay high. Where do you look?

**Q37 — Retry test.** Does `Retry.max(2)` mean max two total attempts or two extra retries? How many attempts occur for a source that fails twice then succeeds?

**Q38 — Fault injection.** To prove pool acquire timeout metrics work properly, should you slow down server queries or create pool contention in the test environment?

**Q39 — Alerts.** Pool utilization hits 90% for 5 seconds with pending=0, good p99, and steady throughput. Should you page on-call immediately?

**Q40 — Incident.** HTTP p99=4 s, Mongo command p95=25 ms, checkout wait p95=900 ms, attempts per logical read=3. Order the first three investigation steps.

### Suggested Answers

1. **No.** Lettuce can multiplex many commands over few connections; inspect command queues, latency, timeouts, Redis server load, and network.
2. **Pool saturation/checkout wait.** Investigate long-lived cursors/transactions, fan-out/concurrency, connection leaks, pool sizing, and overall DB capacity.
3. **Query plan/server.** Acquisition is fast and the pool has headroom, so slow commands are the primary signal; check indexes, scans, locks, disk, CPU, and topology.
4. **No.** Gauges are point-in-time snapshots; summing samples does not yield event counts. Use `started`/`completed` counters or `rate`/`increase`.
5. **600 logical operations** in 5 minutes assuming no counter resets or missing data.
6. **112 physical attempts** and **12 extra retry attempts**; logical failures = 2.
7. Hypothetical maximum of **6 physical attempts** with 3 app attempts and up to 2 driver attempts each, excluding paging/multi-command operations.
8. **Reduce retry amplification** via budgets/backoff/jitter/concurrency limits and investigate root cause; raising `maxAttempts` can worsen the storm.
9. **No.** `INCR` may already have executed; use an idempotent operation ID/script/ledger or reconcile before retrying.
10. Likely **pool checkout/acquire**, connection establishment, or server selection depending on timeline and driver; instrument the exact stage.
11. **Inconsistent deadlines:** the app/backend can keep retrying after the gateway already timed out; use an overall remaining-time budget.
12. **No.** Logical cancellation does not guarantee physical socket commands or server operations stopped; verify via driver/server metrics and integration tests.
13. Jedis borrowed synchronous connections typically tie to a worker; Lettuce can multiplex async commands on one connection. Distinguish pool vs. command metrics.
14. **No.** Redis `blocked_clients` is a server-side metric for clients waiting on blocking Redis commands, not Java threads waiting on `GET`.
15. Network latency, client queue/backpressure, pool wait, GC, reconnects, command transmission/response decoding, or another backend; `SLOWLOG` excludes client-side time.
16. **Not necessarily.** The Cassandra protocol allows multiple concurrent streams/in-flight requests per connection, so measure available streams and request counts.
17. **No.** 15 ms is first-page latency only; measure page count, each fetch, and duration from start through full result consumption.
18. **No.** Speculative execution launches parallel attempts due to slowness, unlike retrying after errors; measure separately to assess load.
19. **Result consumption/transaction duration**, session/connection hold time, and record/page counts—not just time to first record.
20. The callback can send **duplicate** notifications even when Neo4j retries validly; isolate side effects via outbox/idempotency.
21. **No.** `find`/`getMore` are physical commands; one logical cursor can issue multiple commands for a single HTTP request.
22. Place the **logical observer outside `retryWhen`**, keep separate **attempt counters** inside the cold source, and use driver hooks for physical calls.
23. The gauge increments even when no operation runs and may **never decrement**; instrument on subscription and `doFinally`.
24. If each subscription triggers a database query, count **2 invocations**; place the observer at the boundary matching your metric definition.
25. Missing **histogram buckets or quantile support**. Enable histograms in Micrometer/backend, verify exported series, then plot.
26. **No.** Per-Pod percentiles cannot be summed or averaged directly; aggregate histograms and compute quantiles over the combined distribution.
27. Counters accumulate from startup and reset on process restarts; windowed **rate/increase** gives rates and counts over intervals.
28. **Cardinality explosion**, high overhead, storage cost, and leaking tenant/user/trace details. Use tag allowlists and protected logs/traces.
29. **No.** The span measures assembly time only; span from subscription through terminal signal and propagate context across async boundaries.
30. **No.** Authentication/authorization failures are not transient DB errors; fix credentials/permissions instead of retrying.
31. The app stops waiting earlier, yet driver/network/server work can continue up to its own timeout; cancellation does not interrupt all I/O.
32. **500 → 1,500 configured slots** (`pods × max`); actual open sockets and per-host pools may differ.
33. **No.** Missing telemetry does not mean zero errors; alert on scrape/no-data and check health from independent signals.
34. **Sensitive data exposure / telemetry governance bug**. Record command type/query shape, duration, error type, and controlled trace IDs; redact values.
35. **No.** Pools retain idle connections for reuse. Leaks appear as checked-out/held resources not released after work finishes.
36. Check code paths failing to close cursors/sessions/transactions, cancellation handling, leaked async work, pool events/traces, and add integration regression tests.
37. **Two extra retries**, meaning **3 total attempts** max; a source failing twice then succeeding is subscribed three times.
38. **Create pool contention** with a small test max pool and controlled connection-holding operations; verify acquire wait/pending/timeouts rather than only slowing server queries.
39. **Not necessarily.** Evaluate user impact, pending/acquire wait, SLOs, and duration first. A brief high-utilization snapshot alone does not warrant paging.
40. **(1)** inspect checkout pending/checked-out and long cursors/transactions; **(2)** inspect retry layers, max attempts, timeout stage, and backoff; **(3)** compare server capacity/queries, throttle concurrency/retries if overloaded, then verify p99.

## Key Takeaways

**Effective NoSQL observability separates connection counts from work counts, and logical requests from physical attempts.** In Java, measure **open/idle/checked-out connections, pending acquisitions, in-flight operations, checkout wait, command latency, layered timeouts, and retry attempts** by combining Micrometer, driver listeners, server metrics, and distributed tracing. **MongoDB** needs pool/command/`getMore` tracking; **Redis** needs queue/latency/reconnect and multiplexing awareness; **Cassandra** needs per-node/stream in-flight, paging, and speculative attempts; **Neo4j** needs connection acquisition, transaction, and result consumption tracking. When timeouts climb, ask **waiting on connections or waiting on the server?** When retries climb, ask **are they amplifying load?** When requests cancel, never assume server work stopped. Finally, build dashboards with accurate units and labels, SLO-tied alerts, and test crashes, pool exhaustion, failovers, cancellations, and unknown write outcomes; measuring accurately and safely matters far more than building lots of charts.
