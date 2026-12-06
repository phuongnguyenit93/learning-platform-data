# Recording Connection Time, Resource Wait Time, and Operation Execution Time

A slow data read request is not necessarily caused by the database executing the query slowly. A Java application may be waiting to acquire a connection from the pool, waiting for a worker thread, opening a new network connection, performing authentication, waiting for a response from the database, or decoding the result. If you only measure the total repository call duration, the operations team knows the operation is slow but struggles to identify where to fix it.

In the **Operational Observability** chapter, this lesson focuses on how to **record connection time, resource wait time, and operation execution time** for the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The techniques apply when a Java application works with **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph). Beyond the measurements themselves, the lesson explains the exact measurement boundaries, how to correlate metrics with traces/logs, and how to avoid drawing wrong conclusions from observability data.

## 1. Breaking an Operation into Time Checkpoints

Consider an API reading a product profile from MongoDB, or reading a key from Redis. In practice, each request can pass through several stages:

~~~text
  User                Java Application             Driver / Pool           Database
       │                     │                            │                    │
  t0 ──┼──► HTTP request ────►│                            │                    │
       │                     ├─ receive request, validate ─┐ │                    │
  t1   │                     ├─ start repository call      │ │                    │
       │                     ├─ may wait for executor      │ │                    │
  t2   │                     ├─ checkout connection ──────┼►│                    │
       │                     │                            ├─ wait pool / create │
  t3   │                     │                            ├─ connection ready
  t4   │                     │                            ├─ send command ──────►│
  t5   │                     │                            │       server receives│
  t6   │                     │                            │       server finishes│
  t7   │                     │                            │◄──── response ───────┤
  t8   │                     │◄─ decode / process result ──┤                    │
  t9 ◄─┼── HTTP response ────┤                            │                    │
~~~

The checkpoints above are an **idealized model for analysis**; not every driver emits corresponding events. For example, a driver may multiplex multiple requests over a single connection, create connections before new requests arrive, or send internal commands on its own to maintain topology. You need to specify clearly **where** each metric is captured, **for which target/entity**, and at **which events** it starts and ends.

| Quantity | Start → End Checkpoints | What Does It Reflect? |
| --- | --- | --- |
| **API end-to-end** | t0 → t9 | Client experience, including network, middleware, business logic, and NoSQL |
| **Repository/driver call** | t1 → t8 | Wait and execution time observed by the Java call |
| **Connection acquisition (pool acquisition)** | t2 → t3 | Time spent requesting an eligible connection to use, which may include waiting and creating a new one |
| **Client-side command round-trip** | t4 → t7 | Sending the command, network, server processing, and receiving the response |
| **Server execution** | t5 → t6 | The execution portion actually recorded by the server, if the engine supports it |
| **Physical connection establishment** | connect start → connection ready | DNS, TCP, TLS, auth/handshake, etc., depending on the driver and checkpoint placement |

**Do not directly sum the values above to compute a total:** a repository call may include pool acquisition and command round-trip; physical connection establishment may occur inside pool acquisition; a single request may issue multiple commands. Intervals can overlap, and percentiles such as p95 of individual intervals cannot be summed to obtain the p95 of the overall operation.

To know the **total duration** of a request, measure from the beginning to the end of the request. To know **where it is slow**, add inner checkpoints and correlate them on the same trace or within the same time window.

## 2. Recording Connection Time: Distinguishing New Creation from Reuse

A new network connection typically goes through several steps, depending on the protocol:

1. Domain name resolution or server address selection (DNS, service discovery, topology discovery).
2. Establishing TCP or an equivalent transport.
3. TLS negotiation if encryption is enabled.
4. Authentication, handshake, and protocol version negotiation.
5. Bringing the connection into a state ready to handle commands; some drivers check server status or select a node beforehand.

The **connect** duration must be clearly defined: does it start when the application requests connection creation, or does it only count the TCP handshake? Wrapping only the client constructor usually produces wrong results because many Java drivers **initialize connections lazily** or open connections in the background after the client object is constructed.

Recommended metrics to track:

| Suggested Metric | Type | Explanation |
| --- | --- | --- |
| **connection.establish.duration** | Histogram/Timer | Distribution of time to create a new connection until it is usable |
| **connection.establish.attempts** | Counter | Number of new connection attempts, classified by success/failure |
| **connection.active / idle / in_use** | Gauge | Active, idle, and currently held connections |
| **connection.reconnects** | Counter | Number of reconnections after disruption |
| **connection.failures** | Counter | Connection refused, timed out, TLS/authentication errors |
| **pool.acquire.duration** | Histogram/Timer | Time an operation waits to acquire a suitable connection for use |

**Key point:** the time to **acquire a connection from the pool** is not the same as the time to **create a new network connection**. A pool with idle connections available typically yields very short acquisition times; when the pool is exhausted, acquisition increases even though no new connections are created. Conversely, a connection recreated after a network failure can take a long time even when concurrency is low.

With Redis, many applications use Lettuce through a shared connection that can multiplex multiple commands, without a checkout step per command. In that case, only label **pool wait** if the application actually configures a pool and the driver/application emits pool wait events. With Cassandra, driver connections usually serve multiple concurrent requests; observe in-flight requests and channel limits instead of assuming each request borrows an exclusive connection. Neo4j and MongoDB have their own connection management mechanisms, and specific metric/event names depend on the driver version.

### Example: Measuring Redis Connection Establishment with Lettuce

Measure the actual connection-establishing call directly, rather than measuring client object creation:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

public final class RedisConnectionExample {
    public static StatefulRedisConnection<String, String> connect(
            RedisClient client, MeterRegistry registry) {
        long started = System.nanoTime();
        String outcome = "success";
        try {
            return client.connect();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            Timer.builder("nosql.connection.establish.duration")
                    .tags("engine", "redis", "outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry)
                    .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }
}
~~~

This method measures **the return time of the synchronous connect call**, including the steps Lettuce performs inside that call. It does not separate DNS, TCP, and TLS; if decomposition is needed, use connection events, network tracing, or library-provided metrics. Once created, you should **reuse and close the connection according to the application lifecycle**, avoiding opening a connection per request just to gather metrics. This illustrative code does not show retry configuration, timeouts, TLS, or full client lifecycle management.

## 3. Measuring Resource Wait Time

Wait time does not occur only in the connection pool. An operation can be queued at several points:

- **HTTP worker / event loop:** the request has entered the application but has not been processed yet, or the event loop is blocked.
- **Executor/task queue:** a read/write task waits for a Java thread or a concurrency limit.
- **Connection pool:** the driver is waiting for an available connection, or waiting for a new connection to be created.
- **In-flight limit / request throttler:** the driver limits concurrent commands per node/channel.
- **Rate limiter and backpressure:** the application actively waits to prevent overload.
- **Server side:** the command may wait on CPU, disk I/O, locks, scheduler, memory, or quorum/replicas.

Each wait point needs **two event checkpoints**, such as "checkout started" and "checkout completed/failed". Take the difference using a monotonic clock like **System.nanoTime()** within the same process. Resource acquisition time must record timeout/failure cases as well; if only successful acquisitions are recorded, the p95 chart can look better than reality precisely when the pool is congested.

| Recommended Indicator | Meaning When Read Together |
| --- | --- |
| **wait.duration** by resource | p50/p95/p99 of wait time, split by outcome |
| **waiters** | Number of operations currently waiting at sample time |
| **active/in_use and idle** | Pool utilization; zero idle alongside rising waiters is a notable signal |
| **configured.max / queue.capacity** | Configured limit, which should be shown on the dashboard to see whether thresholds are reached |
| **timeout / reject / throttled rate** | How many requests failed to acquire the resource in time |
| **in_flight** | Number of commands currently executing or awaiting a response on the driver side |

For example: active connections hit maximum, idle = 0, pool acquisition p95 increases from 2 ms to 180 ms, while command round-trip remains at 20 ms. The data indicates the bottleneck is primarily on the **connection wait side**. In this case, inspect concurrency, connection hold times, pool limits, and resource leaks; adding a database index is unlikely to directly fix this bottleneck.

Do not increase pool size by default. If the server is already saturated, more connections can increase contention and p99. Verify the bottleneck using concurrency charts, queues, command durations, and database resources.

### For Asynchronous APIs (async/reactive)

The measurement lifecycle must track **completion**, not just the creation of a Future/Publisher:

~~~text
Wrong:   start → call repository.findAsync() → receive Future → stop
Right:   start → call repository.findAsync() → Future completes/fails → stop

Wrong:   start → create Publisher → stop
Right:   start on subscribe → stream receives final result/error/cancel → stop
~~~

Keep conventions consistent: for streaming data, measure **time to first item** and **time to completion** separately. Subscription cancellation should be classified separately from errors. In addition, a single request may complete after multiple retries; measure both total **logical request** duration and **attempt** count to detect load amplification.

## 4. Recording Operation Execution Time: What Does the Client See vs. What Does the Server See?

In every NoSQL system, client-side latency is typically longer than or different from server latency because of network, serialization, queuing, backpressure, result processing, and retries. Always specify which metric is **command RTT** and which is **server execution**.

| Signal Source | Observation Scope | Proper Usage |
| --- | --- | --- |
| **Timer around Java call** | Total duration of the wrapped driver call, usually including acquisition, network, and decoding | Measure repository-level experience; separate business operations |
| **Driver command/request listener or metric** | Duration of a single command/attempt or pool wait, depending on the driver API | Inspect driver details; verify the library's start/end boundaries |
| **Server metrics/profiler/logs** | In-engine execution, CPU/I/O/locks/indexes/replication | Distinguish slow database execution from client-side waiting |
| **Distributed tracing** | Causal relationship across HTTP, repository, cache, DB, and retries | Trace slow requests, paying attention to clocks and sampling |

Engine-specific notes:

**MongoDB**

- The Java Driver provides **command monitoring** and **connection pool monitoring** to track commands and checkout events. Note that command events may not cover pool wait time.
- Server metrics such as connection count, operation count, tickets/queues, and I/O, along with profiler and explain, help investigate slow queries, but the profiler has overhead and must be used selectively in production.
- Latency under read preference, read/write concern, retries, and node selection in a replica set must be analyzed according to actual configuration. Do not equate execution time on the primary with the total time the client waits to satisfy a write concern.

**Redis**

- Observe command response time from Lettuce/Jedis (if the driver emits metrics), event loop, reconnects, pool (if enabled), and network latency.
- Also inspect CPU, memory, eviction, expired keys, blocked clients, slow commands, and latency events on the Redis side. A fast command reported by the Redis server does not mean Java is not waiting on the event loop or network.
- For pipelines/batches, distinguish **whole-batch** duration from individual command duration; total batch latency does not equal the sum of individual command RTTs because commands can be sent sequentially without waiting for each response.

**Cassandra**

- The Java Driver typically provides per-request/per-node metrics, in-flight requests, connections, and errors; check the request throttler, timeouts, speculative execution, and retry counts.
- Results are also affected by consistency level, coordinator, partition distribution, compaction, tombstones, and repair. Do not attribute the time spent waiting on multiple replicas to a single node's cost.
- When speculative execution is enabled, one logical read can generate multiple attempts; link attempts to the same logical request to accurately compute error rates and observed latency.

**Neo4j**

- Measure connection acquisition in the Bolt driver, session/transaction start time, and query duration through result consumption.
- With streaming results, **time to first record** differs from **time to consume all records**. Calling only `run()` without consuming the result can miss most of the retrieval time.
- Use query logs, execution plans, or `PROFILE` in an appropriate environment to inspect scans, traversals, indexes, and db hits. Query plans must be interpreted alongside graph size and branching factor.

Do not treat the metric names in this table as a common API across all four drivers: each library and version has its own callbacks, names, and timing scopes. When designing an observability adapter, document the **source and definition of each metric** so the operations team knows exactly which phases it includes.

## 5. Designing Metrics for Comparable Measurements

A minimal metric set can be standardized at the application's observability layer:

| Suggested Internal Metric | Type | Recommended Tags (bounded values) |
| --- | --- | --- |
| **nosql.phase.duration** | Histogram/Timer | engine, operation, phase, outcome |
| **nosql.operations.total** | Counter | engine, operation, outcome |
| **nosql.attempts.total** | Counter | engine, operation, result |
| **nosql.pool.in_use** | Gauge | engine, pool |
| **nosql.pool.waiters** | Gauge | engine, pool |
| **nosql.pool.acquire.failures** | Counter | engine, reason |
| **nosql.connection.reconnects** | Counter | engine, reason |
| **nosql.operation.in_flight** | Gauge | engine, operation |

Example of a stable phase list: **connection_establish**, **pool_acquire**, **driver_call**, **command_roundtrip**, **server_execution**. Only emit phases with observable boundaries; **server_execution** must not be inferred by subtracting `pool_acquire` from `driver_call` because there are other components and possible overlaps.

Follow at least these conventions:

1. **Units:** Timers measure in nanoseconds/seconds and exporters convert consistently; dashboards display ms without mixing units.
2. **Outcome:** `success`, `failure`, `timeout`, `cancel` if the API can distinguish them; treat timeout as a measured outcome rather than silently dropping it from the histogram.
3. **Operation classification:** choose bounded labels like `find_by_id`, `upsert_item`, `get_cache`, `traverse_2_hops` instead of full query text.
4. **Histograms:** enable buckets suitable for p95/p99/SLO targets to aggregate across instances. To obtain overall p99, merge histograms of the same type before computing; do not average individual p99 values.
5. **Cardinality and security:** do not place user IDs, Redis keys, product IDs, tokens, raw SQL/Cypher/JSON payloads, or sensitive data details into metric labels. Traces/logs should retain only necessary data and apply redaction.
6. **Symmetric measurement:** use the same checkpoint definitions across environments; track driver versions, pool configurations, retries, and concurrency when comparing across deployments.

### Example: Measuring Driver Calls with Micrometer

The helper class below records the duration of a **synchronous driver call** (`driver_call`); it does not claim this is database execution time:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

public final class NoSqlPhaseProbe {
    private final MeterRegistry registry;

    public NoSqlPhaseProbe(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T timeDriverCall(
            String engine, String operation, Supplier<T> work) {
        long started = System.nanoTime();
        String outcome = "success";
        try {
            return work.get();
        } catch (RuntimeException ex) {
            outcome = "failure";
            throw ex;
        } finally {
            Timer.builder("nosql.phase.duration")
                    .description("Duration of an observed NoSQL phase")
                    .tags("engine", engine,
                          "operation", operation,
                          "phase", "driver_call",
                          "outcome", outcome)
                    .publishPercentileHistogram()
                    .register(registry)
                    .record(System.nanoTime() - started,
                            TimeUnit.NANOSECONDS);
        }
    }
}
~~~

Calling it from a MongoDB repository:

~~~java
Document doc = probe.timeDriverCall(
    "mongodb",
    "find_by_id",
    () -> collection.find(Filters.eq("_id", productId)).first()
);
~~~

Note that **invoking `first()`** is what triggers execution of the synchronous find command. For operations returning multiple records via a cursor, if you want to measure **full read time**, place the end checkpoint after consuming the cursor and closing resources. For `CompletableFuture` or reactive publishers, record when the terminal signal/future completes; only use `Supplier` as above for synchronous calls.

To measure `pool_acquire` separately, add a listener/hook using the driver's proper API on **checkout started** and **checkout completed/failed** events, save the timestamp with `nanoTime`, and record the histogram upon completion. Do not infer pool wait by timing the entire repository call. If the driver does not provide the necessary hook, document clearly that it **cannot be measured directly yet** and use indirect signals (waiters, connection counts, timeouts) rather than mislabeling.

### Reference Prometheus Queries

Assuming the **nosql.phase.duration** metric is exported by Micrometer as a Prometheus histogram **nosql_phase_duration_seconds_bucket** with the tags above:

~~~promql
# p95 driver call duration by engine/operation (in seconds).
histogram_quantile(
  0.95,
  sum by (le, engine, operation) (
    rate(nosql_phase_duration_seconds_bucket{
      phase="driver_call",outcome="success"
    }[5m])
  )
)

# p99 connection acquisition wait time, only when this phase is instrumented.
histogram_quantile(
  0.99,
  sum by (le, engine, operation) (
    rate(nosql_phase_duration_seconds_bucket{
      phase="pool_acquire"
    }[5m])
  )
)

# Error rate of driver_call per second.
sum by (engine, operation) (
  rate(nosql_phase_duration_seconds_count{
    phase="driver_call",outcome="failure"
  }[5m])
)
~~~

When tracking error rate, divide the failure count by the total count of completed outcomes for the same operation type over the same window. If timeout/cancel are separated into distinct outcomes, include them in the numerator according to the SLO definition. Avoid using the database-side retry command count as the denominator for an HTTP request's error rate.

## 6. Combining Metrics, Traces, and Logs to Pinpoint Wait Points

Metrics show **trends and distributions**; traces answer **which steps a specific request went through**; logs explain errors or configuration changes. An illustrative trace:

~~~text
trace_id=abc...   HTTP GET /products/{id}         410 ms
                  ├─ auth/business logic           15 ms
                  └─ product_repository            374 ms
                     ├─ pool_acquire              230 ms
                     └─ mongo command RTT         128 ms
                  serialize/response                21 ms
~~~

These are illustrative sequential spans; a parent span's total duration may differ from the sum of child spans because of uninstrumented work. In async applications, spans may execute concurrently or overlap. The Trace ID links them together instead of summing p95s from a dashboard.

A practical investigation workflow:

1. Start from the API SLO and error rate: which requests are affected, and during what time window?
2. Break down by operation (GET cache, MongoDB find, Cassandra update, Neo4j traversal...), node, and outcome; compare p50/p95/p99 over the same window.
3. Check `pool_acquire`, queue depth, active/idle/in-flight, retries, and timeouts at the same timestamp. Use slow traces to identify which stage is stretched.
4. Correlate command RTT with server-side execution, CPU/IOPS, cache hits, GC, network, and background tasks (compaction, snapshot, checkpoint...).
5. Form a hypothesis, change **one factor**, re-measure under an equivalent workload, and confirm or refute the hypothesis.

**Do not use absolute timestamps across two machines as an exact latency measurement** if clock synchronization is not controlled. It is best to measure durations using a monotonic clock within the same process; when comparing traces across multiple hosts, use time synchronization and account for potential clock skew.

### Logging Guidelines for Investigation Evidence

An event log entry should include: `timestamp`, `service`, `environment`, `trace_id`/`span_id`, `engine`, `operation`, `outcome`/error category, `duration_ms`, and a version/config ID if applicable. Record concise failure reasons such as `pool_timeout`, `query_timeout`, `network_reset`, `authentication_failed`; prefer stable error codes so they can be aggregated.

Detailed logging should only be enabled for slow requests or errors based on thresholds/sampling, because logging every command under high load adds I/O and can cause measurements to be distorted by the observability system itself. Do not log credentials, tokens, sensitive data values, raw documents, or full uncontrolled query contents.

## 7. Analyzing Operational Scenarios

| Symptom | How to Check | Evidence-Based Remediation |
| --- | --- | --- |
| `pool_acquire` p95 rises, command RTT stable | Pool `in_use` near max, waiters/timeouts rising | Check connection release behavior, concurrency, timeouts, and appropriate pool sizing |
| `connection_establish` p99 spikes | Reconnects, DNS, TLS, handshake/auth failures, network loss | Correlate connection events with DNS, certificate, firewall, or node restart changes |
| `driver_call` slow while server execution is low | Pool wait, request queue, client GC/event loop, network, decoding | Compare client traces and metrics; check application saturation |
| Server execution and command RTT rise together | CPU, cache misses, disk I/O, locks, indexes, query plans, compaction | Analyze engine metrics/queries and the accessed data |
| Logical request slow, attempt count increases | Retries, failover, speculative execution | Inspect retry budget, idempotency, topology, and distinguish attempts from logical operations |
| p99 increases while p50 is nearly unchanged | Only a subset of keys/partitions/traversals is hot; GC/background tasks | Group workload, check hot keys, partition distribution, and time-series graphs |
| Throughput drops even though pool has idle capacity | Server or network limits; client throttler, blocked event loop | Compare offered rate, completed rate, in-flight, rejections, CPU/I/O, network |

Operational example: after deploying a new Java release, a GET API's p95 jumps from 90 ms to 360 ms. The dashboard shows `pool_acquire` p95 jumped from 4 ms to 210 ms, while MongoDB command RTT p95 only rose from 30 ms to 35 ms. The team can isolate pool usage or how connections/cursors are held; check recent access code changes and concurrent request counts. Looking only at the 35 ms server query time would cause the team to miss the primary cause.

Another example: Redis reports fast command execution, yet client command latency increases after the event loop is blocked by a CPU-bound task. Observe event-loop latency, application saturation, and network before concluding Redis lacks resources.

## 8. Setting Up Dashboards and Actionable Alerts

To be operationally effective, do not display just a single total latency chart. A concise dashboard can be organized into four signal groups:

1. **User-facing results:** API requests/s, latency p50/p95/p99, error/timeout rate, active in-flight request count.
2. **Application-side waiting:** executor queue wait, waiting task count, pool acquisition p95/p99, in_use/idle/waiters, throttling/rejection.
3. **Commands to NoSQL:** `driver_call` and command RTT by engine/operation, success/failure, attempts per logical operation.
4. **Engine resources and health:** CPU/RAM, GC, network, disk I/O, hit/miss, connection count, topology/replica status, and engine-specific metrics.

Use the same time axis and calculation window (e.g., rolling 5 minutes) for comparison. Good alerts should be tied to **operationally meaningful thresholds**, rather than picking one universal number for all datastores:

- **User impact:** p95/p99 breaching SLO, rapid error budget burn, or rising timeout rate.
- **Saturation risk:** sustained increase in pool waiters alongside rising pool acquisition p95; timeouts/rejections occurring.
- **Disconnection risk:** reconnects/failures exceeding baseline, abnormal spike in new connection creation rate.
- **Load amplification risk:** attempts/logical request increasing while successful throughput drops.

Illustrative example: alert when p95 `pool_acquire` exceeds 80 ms continuously for 5 minutes **and** waiters > 0 over the same window. An 80 ms threshold is only appropriate if the latency budget allocated to the pool actually allows it; calibrate against each system's SLO and baseline metrics. For retries, monitor both success and failure rates to prevent retries from masking incidents.

## 9. Hands-On Exercise: Identifying the Stage Causing Latency in a Java Application

**Context:** a Java service accesses Redis to read cache, queries MongoDB on cache miss, and updates a document on write. The goal is to distinguish **resource wait time**, **new connection creation**, and **command execution time** as load increases.

**Preparation:** a sample dataset with a known hot/cold distribution, clear key counts and document sizes; fixed pool/timeout settings; a Micrometer–Prometheus dashboard or equivalent metric system; sampled tracing; and a dedicated load generator. Do not use sensitive production data in the test.

**Procedure:**

1. Diagram the path of one GET request and one UPDATE request. Clearly define start/end checkpoints for HTTP, `driver_call`, `pool_acquire`, command RTT, and `connection_establish`. Mark which metrics **lack a direct measurement hook**.
2. Attach a `Timer` around synchronous calls and driver listeners for the connection/pool/command events supported by the library. For Redis using a shared connection, do not artificially label a pool checkout step per GET.
3. Apply load in steps, holding each step long enough to observe; collect offered/completed rate, p50/p95/p99, timeouts, pool in_use/waiters, CPU, I/O, and reconnects. Record alongside the application version and configuration.
4. Increase concurrency or restrict the pool **in the test environment** to induce slow acquisition. Then test a slow network or slow DB processing scenario using an appropriate fault setup. Observe which metrics change.
5. Capture at least one slow trace and analyze it: which stage holds the time, do client/server events align, and did retries occur? Propose a technical change and re-measure under the same workload.

Example result table for a practice run:

| Condition | API p95 | Pool acquire p95 | Command RTT p95 | Timeout Rate | Conclusion |
| --- | ---: | ---: | ---: | ---: | --- |
| Baseline load | 85 ms | 3 ms | 28 ms | 0.0% | No signs of saturation |
| High load, undersized pool | 310 ms | 190 ms | 31 ms | 0.8% | Connection waiting is the primary suspect |
| Data-dependent slow query | 420 ms | 4 ms | 340 ms | 0.6% | Investigate index/engine/network |

**The numbers above are purely illustrative.** Do not sum the three p95 columns to deduce the API p95. Real results must include time-series charts, definitions for each checkpoint, and evidence explaining why a hypothesis can be accepted.

**Deliverables:** a timing checkpoint diagram, a metric table with names/units/tags/sources, a dashboard measuring both successes and timeouts, a sample trace, and a bottleneck analysis report with before/after results.

### Self-Check Questions

1. Why is timing the `MongoClient`/`RedisClient` constructor insufficient to determine TCP connect time?
2. When pool acquisition p95 spikes while command RTT stays constant, which additional metrics do you inspect?
3. On a multiplexed Lettuce connection, why should you not label a pool wait for every Redis GET?
4. Why can a server query taking 10 ms still cause an HTTP request to take 400 ms?
5. When consuming a Neo4j `Result` or a Cassandra/Reactive stream, where should the completion checkpoint be placed?
6. Why can't you add `pool_acquire` p99 and command RTT p99 to derive the repository call's p99?

Operational observability is valuable when each measurement answers **where the timing starts, where it ends, which request/attempt it belongs to, and at which layer it is recorded**. Keeping these boundaries clear helps Java engineers distinguish bottlenecks in the application, connection pool, network, or MongoDB, Redis, Cassandra, and Neo4j themselves—allowing them to fix the right component and verify improvements through repeatable measurements.
