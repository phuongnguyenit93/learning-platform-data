# Measuring a Baseline Before Changing Configuration

Apache Tomcat performance tuning does not begin by raising `maxThreads`, increasing heap, or changing `keepAliveTimeout`. It begins with a verifiable question: **what kind of load does the current system handle, and at what latency, error rate, and resource utilization?** The measured and recorded answer is the **performance baseline**.

A single change to `server.xml` might increase throughput while worsening p99 latency, or speed up requests in a synthetic benchmark while increasing errors under real traffic through a reverse proxy. Without a proper baseline, it is difficult to tell whether a change helped, caused a regression, or merely reflected fluctuations in caches, JIT, GC, or backend load.

This lesson belongs to the **Performance** chapter of the **Apache Tomcat** path on operating Tomcat as a servlet container for Java web applications. We will build a repeatable measurement methodology spanning the HTTP Connector, servlet requests, thread/connection pools, JVM and garbage collection, CPU, memory, JNDI DataSource, proxies, databases, and downstream dependencies. The final result is a grounded **before/after** record for proposing, testing, and rolling back production configurations.

## 1. What Is a Baseline and What Is It Not?

### 1.1. Definition

A **baseline** is a set of measurements paired with context fixed clearly enough for future comparison:

- **What** is measured: throughput, latency percentiles, errors, connection/thread saturation, CPU, GC, database.
- **Where** it is measured: client, edge/proxy, Tomcat, JVM, OS, or backend.
- **Under what conditions**: request mix, concurrency, arrival rate, payloads, caches, JDK/Tomcat/OS, data.
- **When and for how long**: warm-up, steady state, ramp-up, cooldown, multiple repetitions.
- **With which tools**: access logs, JMX, load generator, tracing, OS metrics.
- **Before which version/change**: application build, config snapshot, resource limits.

A good baseline is **a description of system behavior under defined conditions**, not a single maximum speed figure for all traffic types.

### 1.2. What Does Not Count as a Reliable Baseline

- A single `curl` call to `/health` returning 200 in 3 ms.
- A dashboard screenshot taken during off-peak hours without recording the time window or traffic level.
- A benchmark run from a laptop over Wi-Fi compared against another run inside a datacenter.
- Treating `maxThreads=200` in `server.xml` as proof that Tomcat can handle 200 requests/second.
- Measuring average latency without p95/p99, error rates, and request counts.
- Running test A with connection keep-alive enabled and test B with keep-alive disabled.
- Testing with database caches and JIT in different states, or after changing the application version.

### 1.3. Why Measure **Before** Editing Configuration?

Suppose you raise `maxThreads` from 200 to 400 and p95 drops by 20%. You must ask: was the result due to thread count, or because caches had warmed up, the backend was quieter, the load generator differed, or metric aggregation changed? Without recording the prior state, you cannot be certain.

A change can shift the bottleneck elsewhere: adding request threads can lengthen the JDBC wait queue, raise database CPU, or increase RAM/GC usage. Therefore tuning decisions always rely on **latency + throughput + errors + saturation**, never a single metric.

## 2. Defining Goals and Test Hypotheses

### 2.1. Pick a Measurable Target

For example, an ordering API might target:

- Sustain `POST /api/orders` at 120 requests/second in steady state.
- Client-side p95 latency under 250 ms and p99 under 500 ms.
- HTTP 5xx below 0.5% in the measurement window.
- No abnormal GC pause spikes or uncontrolled JDBC queues.
- No dropped or incomplete requests at test end.

**This is an illustrative assumption, not a standard Tomcat SLO.** Real targets must come from business requirements, service SLOs, and infrastructure constraints.

### 2.2. Write a Hypothesis, Not Just "Tuning"

For example:

> When p95 is high at 120 RPS, the Connector thread pool frequently fills up and requests wait. If true, increasing request-processing capacity in a controlled way can reduce queue delay without increasing JDBC/GC latency.

To test this, measure **current busy threads**, Executor configuration, active DB connections, waiting threads, CPU, and response times **before** tuning.

The counter-hypothesis could be: the thread pool is not full, but the database connection pool has reached its limit; increasing `maxThreads` will not fix the root cause and could make it worse.

### 2.3. Distinguishing Test Types

| Type | Primary question | Expected output |
|---|---|---|
| Baseline at representative load | How does the system behave today? | Real profile before changes |
| Load test | At expected load, is the SLO met? | p95/p99, errors, resources at fixed load |
| Capacity test | As arrival rate rises, where does degradation start? | Capacity ceiling and knee point |
| Stress test | Beyond capacity, how does the system fail? | Error mode, queue growth, recovery |
| Soak/endurance test | Over long runs, are there leaks/drift? | Memory, threads, handles, GC, errors by hour |
| Spike test | Under sudden load surges, does it recover? | Queue, autoscaling, latency recovery |
| Microbenchmark | Is a code snippet/function faster? | CPU/allocations/operation under controlled conditions |

**Do not replace an end-to-end Tomcat baseline with a microbenchmark.** A Servlet that runs fast locally can still be slow behind TLS, auth, DB, and proxy hops.

## 3. Mapping the Request Path Before Measuring

### 3.1. System Map

~~~mermaid
flowchart LR
    U[Load generator / Client] --> P[CDN / Proxy / LB]
    P --> T[Tomcat Connector]
    T --> W[Executor / Servlet threads]
    W --> A[Filters + App / JSP]
    A --> D[(JDBC / Database)]
    A --> X[External API / Cache]
    T --> M[AccessLogValve / JMX]
    A --> R[App metrics / tracing]
~~~

Know at which layer `wss`, HTTP/2, TLS termination, gzip, caching, keep-alive, and connection pooling occur. During testing, the same public URL may not hit the same Tomcat node if the load balancer distributes requests and sticky sessions apply.

### 3.2. Choosing Specific Measurement Points and Timing

| Location | Measurement question | Data source |
|---|---|---|
| Load generator | What latency/errors does the caller actually see? | k6, Gatling, JMeter, curl tests |
| Proxy / Load balancer | Are there upstream queues/retries/timeouts? | Proxy access logs, edge metrics |
| Tomcat | How long did container processing take and what HTTP status was returned? | AccessLogValve, JMX, Manager status |
| Servlet/filter | Time inside the application and async lifecycle? | Per-route tracing/metrics |
| JDBC pool | How many connections are busy/waiting? | DataSource/pool metrics |
| Database | Query time, pool size, locks, CPU? | DB telemetry |
| JVM | Is there pressure on heap/GC/threads/allocations? | JVM metrics, GC logs, JFR |
| Host/container | CPU quota, RSS, I/O, network, FDs? | OS/cgroup metrics |

**Client latency does not equal Tomcat latency.** Client-side time can include DNS, TCP/TLS, proxy, request upload, and response download. To pinpoint bottlenecks, measure all layers over the same test window.

### 3.3. Separate Routes with Different Characteristics

- `GET /health`: fast response, not representative of business traffic.
- `GET /catalog`: cached, JSON response.
- `POST /orders`: authentication, validation, DB transaction.
- `GET /reports/export`: streaming, large response.
- WebSocket/SSE/Servlet async: different lifecycle from short JSON requests.

Optimizing a Connector around `/health` may do nothing for `/orders`; therefore a baseline must include **traffic mix and route-specific metrics**.

## 4. Minimum Metric Set for a Useful Baseline

### 4.1. Four Core Metric Groups

| Group | Metrics | Diagnostic value |
|---|---|---|
| Traffic | Offered arrival rate, completed RPS, request count, concurrency | Know incoming load and completed rate |
| Latency | p50, p90, p95, p99, max; at client and Tomcat | Reveal distribution tail, not just average |
| Errors | 4xx/5xx, timeouts, connect failures, aborted, bad responses | Avoid "improving performance" by dropping requests |
| Saturation | Busy threads, connections, queues, CPU, GC, DB pool waits | Identify resources hitting limits |

You can add byte throughput, request/response size, TLS handshakes, rate-limit rejects, session counts, and dependency durations depending on application traits.

### 4.2. Throughput Must Specify Offered vs. Completed

If a load generator tries to send 300 requests/second but only 200 requests/second finish, the two numbers mean different things:

- **Offered load = 300 arrivals/s**: the rate of requests the test intends to inject into the system.
- **Completed throughput = 200 responses/s**: the rate of requests that actually complete.
- The 100 requests/s gap does not automatically mean dropped requests; they may be pending or rejected/timed out depending on the window.

Report sent, completed, failed, and end-of-window in-flight counts. Never equate VUs with RPS.

### 4.3. What Are Percentiles?

- p50: roughly 50% of requests have latency no greater than this value.
- p95: roughly 95% do not exceed this value.
- p99: roughly 99% do not exceed this value.

**Simulated** example: avg 80 ms, p95 180 ms, p99 700 ms. A clean average can still hide a small group of very slow requests.

In particular, p99 from a few dozen requests is unreliable. Use a sufficiently large sample size, choose a stable window, and document the aggregation method.

### 4.4. Do Not Compute the "p95 of p95s" for Overall p95

If two nodes handle different request counts, taking the arithmetic mean of node A's and node B's p95 **does not yield the combined p95**. A valid system-wide percentile requires mergeable distributions/histograms or proper sample data.

Likewise, do not convert microseconds to milliseconds on one series while leaving the old unit label; normalize units before comparing.

### 4.5. Error Rate Needs the Right Denominator

With 10,000 completed requests and 80 5xx responses:

~~~text
http_5xx_rate = 80 / 10000 = 0.8%
~~~

This is only the HTTP 5xx rate **across completed and observed requests**. Client connection timeouts, TLS handshake failures, or requests that never reached Tomcat must be counted separately. A proxy returning 502/504 may have no corresponding Tomcat log entry.

Report success rate, HTTP status distribution, timeouts, and load-generator dropped iterations to avoid making results look "better" by discarding failed requests.

## 5. Recording Exact Timing Definitions

### 5.1. In Tomcat: `%D`, `%{ms}T`, and `%F`

Tomcat's `AccessLogValve` supports:

| Pattern | Meaning |
|---|---|
| `%D` | Request processing time in **microseconds** |
| `%{ms}T` | Request processing time in **milliseconds** |
| `%T` | Processing time in seconds |
| `%F` | Time from start of request until **response commit**, milliseconds |
| `%s` | HTTP response status code |
| `%m` | HTTP method |
| `%U` | URL path (excluding query string) |

**`%F` is not client-observed TTFB.** It only measures when Tomcat commits the response. Browsers also experience proxy buffering and network transit.

### 5.2. Sample AccessLogValve for Baseline Measurement

Declared inside the appropriate `Host` in `CATALINA_BASE/conf/server.xml`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="baseline-access."
       suffix=".log"
       rotatable="true"
       maxDays="14"
       buffered="true"
       encoding="UTF-8"
       pattern="%t &quot;%m %U %H&quot; %s duration_ms=%{ms}T commit_ms=%F bytes=%B" />
~~~

This is a **snippet**, not a complete `server.xml`. `directory="logs"` is relative to `CATALINA_BASE`. When production requires a JSON schema, `JsonAccessLogValve` can be used, but verify the exact keys and units emitted by that version.

### 5.3. Example Log Reading

~~~text
[28/Nov/2026:15:42:11 +0700] "POST /shop/api/orders HTTP/1.1" 201 duration_ms=87 commit_ms=81 bytes=438
~~~

These numbers are examples only. It indicates Tomcat wrote a 201 response for a request with roughly 87 ms processing duration and 81 ms time-to-commit; **it does not prove the DB transaction committed** if application logic returns 201 before an asynchronous job finishes.

### 5.4. At the Load Generator: Record Client-Side Timing

A single `curl` probe can help verify the measurement pipeline:

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'code=%{http_code} total_s=%{time_total} ttfb_s=%{time_starttransfer}\n' \
  http://127.0.0.1:8080/shop/api/orders
~~~

`curl` reports values in seconds for these timing variables; `time_starttransfer` is the time from start until the first byte is received from curl's perspective. This check is **not a statistically valid benchmark** because it is a single request.

Use a route safe for `GET` in the lab; the `/api/orders` URL is only an example of formatting output and does not imply a real app exposes a GET handler there.

## 6. Capturing Configuration and Environment Before Measuring

### 6.1. Recording the Environment Fingerprint

A baseline must include an inventory:

| Category | Examples to record |
|---|---|
| Application | Git commit/build ID, WAR hash, deployment mode |
| Tomcat | Version, `CATALINA_BASE`, Connector protocol, Executor type |
| JVM | Vendor/version, `-Xms`, `-Xmx`, GC, flags, virtual threads |
| Host | CPU model/vCPU quota, RAM/cgroup limit, NUMA, filesystem |
| Network | Proxy/LB, TLS termination, HTTP/1.1 vs HTTP/2, connection reuse |
| Tomcat config | `maxThreads`, `maxConnections`, `acceptCount`, `keepAliveTimeout` |
| Application | DB pool config, servlet async, cache sizes, session behavior |
| Backend | DB version/instance, data volume, index state, cache, downstream latency |
| Observability | Exporter/version, sampling, log pattern, metric unit |
| Generator | Load generator CPU/network, script, version, geographic location |
| Test | Arrival rate, VUs, think time, ramp, warmup, steady window |

These values **must be recorded as observed data**, never assuming any Tomcat instance uses common tutorial defaults.

### 6.2. `maxThreads` Does Not Always Control Actual Worker Count

Per Tomcat 11 HTTP Connector documentation:

- Connector `maxThreads` defaults to 200 when using a traditional private internal thread pool.
- If the Connector points to a shared `Executor`, Connector thread attributes like `maxThreads` are **ignored**; inspect the actual Executor.
- `useVirtualThreads` can make the thread model differ from a platform-thread pool depending on Connector/JDK and configuration.

Therefore, before changing `maxThreads`, read the actual `Service`, `Executor`, and `Connector` relationship. Do not assume a property showing `-1` in JMX means "Tomcat has no threads"; it may indicate a Connector property is unused because an Executor is configured.

### 6.3. Three Easily Confused Limits

| Setting | General role |
|---|---|
| `maxThreads` / Executor capacity | Limit on request-processing threads for the applicable thread pool |
| `maxConnections` | Limit on connections currently accepted/processed by the Connector per implementation |
| `acceptCount` | Hint for OS-level listen queue length once connection limit is reached; OS may behave differently |

**Connections are not running requests.** An idle HTTP keep-alive connection can still hold a connection slot without continuously holding a request worker thread. HTTP/2 multiplexing adds further complexity. Therefore do not treat `connectionCount` as running requests.

### 6.4. Baseline Parameters to Keep Constant

When comparing before/after, keep everything unchanged except the parameter under test:

- WAR/build, JDK, Tomcat, image/container.
- Database dataset and cache state.
- Node count, CPU/memory limits, thread/DB pool settings.
- TLS/compression/keep-alive/protocol.
- Workload profile and script.
- Generator location, proxy routing, and network path.
- Warmup duration, steady-state length, metric collection method.

If a factor cannot be held constant, document it as a **confounder** and consider parallel A/B testing or discarding the affected run.

## 7. Measuring Realistically: Describing the Workload

### 7.1. Traffic Mix Must Represent the Business

Simulated example:

| Route | Share | Characteristics |
|---|---:|---|
| `GET /api/products` | 50% | Read, cacheable, medium JSON |
| `GET /api/orders/{id}` | 25% | DB read, auth |
| `POST /api/orders` | 20% | Write transaction, validation |
| `GET /api/reports` | 5% | Long query, large payload |

A test sending only `GET /health` reveals little about transactional workloads. Derive the traffic mix from anonymized production telemetry and tune valid payloads/test data.

### 7.2. Read/Write Ratio, Hot Keys, and ID Distribution

If every virtual user reads the exact same product ID, cache hit rates will be artificially high. If all IDs are completely uncached random IDs, the benchmark fails to reflect production hot items.

Document:

- Diversity of accounts/tenants and business keys.
- Expected cache hit ratio.
- Request/response payload sizes.
- Presence of authentication tokens/sessions/cookies.
- Retries or pagination.
- Whether images/static assets are served by a CDN.
- Write operation ratio and test-data rollback/cleanup.

### 7.3. Think Time and Connection Reuse

Human users usually pause between actions; machine-to-machine APIs may not. Load tests should set realistic think times when using virtual users (closed model).

Specify HTTP keep-alive, TLS session reuse, and connections per client. Disabling keep-alive in one run and enabling it in another changes connection-setup cost and invalidates the comparison.

### 7.4. Do Not Let the Load Generator Become the Bottleneck

Monitor CPU, network, open file descriptors, ephemeral ports, dropped iterations, and client errors on the **load generator**. If the generator saturates, Tomcat may appear to hit lower throughput than its true capacity.

Run the generator on a host separate from Tomcat when measuring end-to-end capacity or high connection counts. When testing Tomcat directly to isolate the backend, clearly note that production proxy/TLS/caching layers were **bypassed**.

## 8. Observing Tomcat via JMX and Manager Status

### 8.1. Do Not Benchmark "Blind"

Access logs provide per-request latency and status, but cannot explain **why** p99 climbed. Measure Tomcat runtime state during the same window:

- Busy threads and pool capacity.
- Connection count and connection limit.
- Request count, error count, bytes sent/received.
- Cumulative/max processing times on relevant MBeans.
- Active sessions if the webapp uses HTTP sessions.
- Executor queue/active threads if the application uses a shared Executor.
- Per-app Servlet metrics if instrumented.

Verify the actual MBeans of the **running Connector/Executor**. Bean names depend on Service name, Connector, port, and configuration; never hardcode a name copied from another machine.

### 8.2. Commonly Useful MBeans

| MBean / scope | Typical attributes | Watch out for |
|---|---|---|
| `Catalina:type=ThreadPool,name=...` | `currentThreadCount`, `currentThreadsBusy`, `maxThreads`, `connectionCount` | Semantics can differ with shared Executor or virtual threads |
| `Catalina:type=GlobalRequestProcessor,name=...` | `requestCount`, `errorCount`, `processingTime`, `maxTime`, `bytesSent`, `bytesReceived` | Counters are usually cumulative; not p95/p99 |
| `Catalina:type=Executor,name=...` | Pool size/active/queue metrics per implementation | Crucial when Connector uses a shared Executor |
| `Catalina:type=Manager,context=...,host=...` | `activeSessions`, `sessionCounter`, `expiredSessions` | Do not infer CPU workload from session count |
| JVM `java.lang:type=Memory` | Heap/non-heap usage | Distinguish used/committed/max |
| JVM `java.lang:type=GarbageCollector,name=...` | Collection counts/time or provider-specific metrics | Cumulative; does not directly give p99 pauses |
| DataSource/connection pool MBeans | Active/idle/waiting connections per pool | Names differ across DBCP, Tomcat JDBC, and HikariCP |

Do not equate `GlobalRequestProcessor.errorCount` with HTTP 5xx count over an interval. For an accurate 5xx rate, rely on HTTP status from access logs or well-defined HTTP metrics.

### 8.3. Manager Status for a Quick Look

Tomcat Manager provides status endpoints:

~~~text
http://127.0.0.1:8080/manager/status
http://127.0.0.1:8080/manager/status?JSON=true
http://127.0.0.1:8080/manager/status/all?JSON=true
~~~

These work only if the Manager app is installed and an appropriate role (such as `manager-status`) is granted. JSON is typically easier to scrape than HTML; fields can differ between `status` and `status/all`.

**Never expose Manager/JMX proxies to the public Internet and never put Manager passwords into terminal history or logs.** In production, use an authenticated, network-restricted exporter/JMX setup. Do not install or enable management UIs solely for benchmarking if your organization already has secure telemetry.

### 8.4. Querying MBeans via JMX

Example inside an authorized JConsole/VisualVM session:

~~~text
MBeans
  Catalina
    ThreadPool
      name="<connector-specific-name>"
        currentThreadCount
        currentThreadsBusy
        connectionCount
    GlobalRequestProcessor
      name="<connector-specific-name>"
        requestCount
        errorCount
        bytesSent
        processingTime
~~~

`<connector-specific-name>` is a placeholder, not a fixed name. Discover the actual name at runtime.

If `maxThreads` on the Connector reports `-1`, check whether `executor="..."` is attached to the Connector: Tomcat 11 documentation notes that the Connector attribute no longer controls the pool when a shared Executor is used.

### 8.5. Converting Cumulative Counters to Rates

Suppose `requestCount` increases from 1,200,000 to 1,230,000 over 60 seconds:

~~~text
completed_request_rate = (1,230,000 - 1,200,000) / 60
                       = 500 requests/s
~~~

This example is simulated. Ensure the process did not restart between the two samples, since counters reset. Track process start time or instance ID when calculating deltas.

For `processingTime`, confirm the unit from the MBean/runtime before computing an average. Dividing cumulative processing time by `requestCount` can estimate the mean under valid conditions, but **cannot yield p95/p99**.

### 8.6. Distinguishing Busy Threads from Connection Count

An idle HTTP/1.1 keep-alive connection can remain open without holding a request-processing worker thread. HTTP/2 can carry multiple streams over one connection. Async Servlets can release the request-processing thread while waiting for results.

Therefore:

- High `connectionCount` alone does not prove thread-pool saturation.
- Sustained high `currentThreadsBusy` may suggest saturation, but must be correlated with queues, CPU, and active requests.
- A shared Executor across Connectors makes attributing all busy threads to one Connector misleading.
- Virtual threads change how "thread count" is interpreted compared to traditional platform threads.

## 9. JVM Baseline: Heap, GC, Threads, and Diagnostics

### 9.1. Heap and Non-Heap

Record:

- Heap used, committed, max, post-GC levels, and trend under load.
- Metaspace/class loading, direct/native memory when relevant to NIO.
- Allocation rate if instrumentation is available.
- GC pause duration p95/p99/max and application pause time where measurable.
- CPU usage of GC and application threads.

Low heap alone does not prove good performance; a huge heap does not automatically make a system faster either. Evaluate pause latency, allocation churn, memory headroom, and OOM risk.

### 9.2. GC Logs and JFR

In lab/staging, the JVM can enable unified GC logging (syntax for supporting HotSpot JDKs):

~~~text
-Xlog:gc*:file=/srv/tomcat/metrics/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Pre-create a secure directory with sufficient disk space and write permissions. Differing logging configurations between A and B can introduce different overhead; if the baseline enables GC logs, **keep the same configuration** when re-measuring.

Java Flight Recorder (JFR) helps analyze CPU, allocations, lock contention, I/O, and GC in greater detail. However, never assume zero overhead for every event/setting; use controlled settings and durations.

### 9.3. JDK Diagnostic Commands on Authorized Hosts

The following commands are **read-only lab diagnostic examples**; use the real Tomcat process ID with an appropriate service account/permissions:

~~~bash
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> Thread.print
~~~

`<PID>` is a placeholder to replace. `Thread.print` can produce large output and noticeable overhead when thread counts are high; do not capture it continuously at high frequency in production. Avoid capturing heap dumps by default: dumps are expensive, consume disk space, and may hold passwords, tokens, and PII in RAM.

### 9.4. When to Use Thread Dumps

If p99 climbs alongside rising busy threads, a thread dump captured during the incident reveals stacks:

- Waiting on DB pool/locks.
- Waiting on socket reads or external APIs.
- Waiting on synchronized locks.
- Executing CPU-heavy logic.
- GC safepoint or thread scheduling issues.

A single thread dump is a **point-in-time snapshot**; it cannot prove every slow request shares the observed stack. Take several controlled samples and correlate with traces/JFR.

### 9.5. Do Not Change GC, Heap, and Tomcat Threads Simultaneously

Changing `-Xmx`, the GC collector, JDK version, and `maxThreads` at the same time destroys causal attribution. The baseline must record the original JVM flags. When proposing a configuration change, test one hypothesis at a time under identical traffic and pass/fail criteria.

## 10. OS, Container, and Database Also Need a Baseline

### 10.1. CPU Is Not Just Average %

Measure:

- CPU usage and load against the **actual cgroup/container quota**.
- CPU throttling time and throttled periods.
- Context switches, run queue, thread scheduling delay.
- Per-process/per-thread CPU when needed.
- CPU steal time on virtual machines if applicable.

An average 50% host CPU can hide the fact that a container is throttled by its own quota. A single core pegged at 100% can also bottleneck the app even with plenty of total host CPU left.

### 10.2. RAM, Disk, and Network

- RSS/container memory working set, heap + native memory.
- Page faults, swap activity, OOM kills.
- Disk IOPS, latency, and queue depth; log flush overhead.
- Network throughput, retransmissions, connection resets.
- File descriptors/sockets, ephemeral port exhaustion on the load generator.
- Connection accepts/refusals and proxy upstream pools.

Know whether a load test is stressing the **generator host** or Tomcat. Running both on one machine causes CPU/network contention and makes measuring independent Tomcat capacity difficult.

### 10.3. Example Linux Observation Commands

Use in authorized environments, replacing `<PID>` with the real PID:

~~~bash
# Process CPU and memory
ps -p <PID> -o pid,etime,%cpu,%mem,rss,cmd

# Periodic machine state; stop with Ctrl+C
vmstat 1

# Filesystem and network socket summary
df -h
ss -s

# Note: these tools may not be pre-installed
pidstat -p <PID> 1
iostat -xz 1
~~~

`vmstat`/`pidstat`/`iostat` are interval sampling tools, not single-instant measurements. The first interval of some tools may report averages since boot; understand how they compute output when analyzing.

Do not run heavy profilers or capture heap dumps in production without an impact assessment.

### 10.4. JNDI DataSource / JDBC Pool

For applications using a DataSource, record:

- Active/idle connections.
- Waiting count or borrow wait time.
- Connection acquire timeouts and error counts.
- Database transaction duration.
- Query p95/p99 by query type.
- Database connection limits.

Metric names depend on the pool: Tomcat JDBC Pool, DBCP2, HikariCP, or another datasource. There is no single universal MBean name across all pools.

### 10.5. How to Spot a DB Bottleneck

If Tomcat CPU is low, worker threads are mostly `WAITING` to borrow a connection, JDBC pool active count is near max, and DB query p99 is rising, **do not rush to increase `maxThreads`**. Adding threads can lengthen the DB wait queue and increase timeouts.

Conversely, if the DB is mostly idle while Tomcat CPU is quota-throttled, investigate container resource limits, application code/serialization, or crypto/compression first.

## 11. Designing Repeatable Tests

### 11.1. Closed Workload vs. Open Workload

**Closed model:** there are N virtual users; each user issues a request, waits for a response, pauses for think time, and sends the next. When the server slows down, users naturally slow down → offered load drops automatically.

**Open model:** the generator issues requests at a scheduled arrival rate (e.g., 120 arrivals/s) largely independent of response time, provided the generator has sufficient capacity.

~~~text
Closed:
VU1: request ---wait--- response --think--> next
VU2: request ---wait--- response --think--> next

Open:
t=0ms  -> request
t=8ms  -> request
t=16ms -> request
...      following arrival schedule
~~~

Both are useful, but you must document the model and **never compare their results directly** as if they represent identical load. Open models typically expose queue growth much more clearly under fixed arrival rates.

### 11.2. Coordinated Omission

In a closed workload, when the server stalls, the generator automatically sends fewer requests. Those quiet intervals where no requests are sent make latency statistics look cleaner than an independent arrival process that keeps generating load.

This phenomenon is called **coordinated omission**. Mitigations include picking a load model suited to the goal, measuring offered rate and backlog, computing latency from scheduled send time when supported by the tool, and never hiding dropped/unscheduled work.

Do not assume an open load test automatically eliminates all bias: a generator short on VUs/CPU can still fall behind its arrival schedule, and dropped requests must be reported separately.

### 11.3. Test Phases

~~~text
Prepare -> Warm-up -> Ramp-up -> Steady-state -> Cooldown -> Repeat
             |           |             |
        JIT/cache   avoid shock  main measurements
~~~

Illustrative example:

| Phase | Duration | Purpose |
|---|---:|---|
| Prepare | As needed | Verify environment, data reset, metrics |
| Warm-up | 5 min | Let JIT/cache/pools stabilize |
| Ramp-up | 3 min | Bring load to target gradually |
| Steady-state | 10 min | Record latency/rate/errors/saturation |
| Cooldown | 2 min | Observe connections and queue draining |
| Repeat | 3+ runs when feasible | Estimate run-to-run variance |

These durations are **not universal defaults for every system**. Long-running workloads, JVM warm-up, or soak tests may require different windows. What matters is applying the same schedule for before and after.

### 11.4. Guardrails So Tests Do Not Cause Outages

Do not run arbitrary stress tests against production. In staging:

- Cap initial RPS/concurrency.
- Ensure test accounts and data cannot corrupt real data.
- Set max duration, max arrivals, and global timeouts.
- Continuously monitor CPU, memory, DB pool, queues, and 5xx.
- Define early stop conditions if thresholds are breached.
- Never use payloads containing real tokens or PII.
- Keep rollback capability and isolate downstream dependencies.

In production, if a live baseline is needed, prefer **passive telemetry** or a small approved experiment with SLO guardrails; never run capacity-to-failure tests on user-facing systems.

## 12. k6 Example: Fixed Arrival Rate in the Lab

### 12.1. Concept

An example open-model test issuing 60 requests/second to a safe GET endpoint. It collects client-side latency, success/failure, and dropped iterations when the generator cannot keep pace.

The `baseline.js` file below is **illustrative lesson code**, not a file created outside Markdown:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    baseline: {
      executor: 'constant-arrival-rate',
      rate: 60,
      timeUnit: '1s',
      duration: '10m',
      preAllocatedVUs: 50,
      maxVUs: 150,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250', 'p(99)<500'],
  },
};

const base = __ENV.BASE_URL || 'http://127.0.0.1:8080';

export default function () {
  const response = http.get(base + '/shop/api/products', {
    headers: { Accept: 'application/json' },
    timeout: '5s',
    tags: { route: '/api/products' },
  });

  check(response, {
    'HTTP 200': (r) => r.status === 200,
  });
}
~~~

Here `60`, `10m`, `250 ms`, and `500 ms` are synthetic learning values. Replace the path with an actual safe endpoint existing in your lab.

### 12.2. Hypothetical Execution

~~~bash
BASE_URL=http://127.0.0.1:8080 k6 run baseline.js
~~~

This command assumes k6 is installed and testing is authorized. Do not run on the same host as Tomcat when measuring backend capacity free of resource contention.

### 12.3. Interpreting Key Metrics

- `http_req_duration` is the time spent sending/waiting/receiving the HTTP response per k6's definition; it does **not** fully include DNS/connect/TLS in that metric.
- `http_req_failed` depends on k6's expected-response/status policy. A request expected by the app to return 404 may need custom handling so it is not mixed into success throughput.
- `dropped_iterations` reports that the generator failed to start iterations on schedule due to insufficient VUs or other bottlenecks; never count those as completed requests.
- `checks` measures the pass rate of expected application conditions; it differs from `http_req_failed` when custom checks differ from status policy.
- `vus` is the number of virtual users, **not** requests/s.
- `rate` in the scenario is the **target arrivals/s**, with no guarantee the generator actually achieved it.

To record a baseline, capture the CLI summary, raw metrics/histograms, and Tomcat/JVM/OS metrics sharing the same timestamps.

### 12.4. The Example Does Not Simulate Full Business Flows

It only GETs a single route. A realistic app test requires scripts covering login, cookies, route mix, write validation, account variation, representative data, think time where appropriate, and cleanup. Never generate bulk orders in production without controlled procedures.

### 12.5. Warning About Tag Cardinality

The tag `route: '/api/products'` is a **fixed** route label. Never attach URL paths containing random `orderId`/session IDs as per-request metric tags: time-series cardinality will explode.

## 13. Warm-up, Caching, and Cold-Start

### 13.1. Why Warm-up Matters

On the JVM, initial request handling can include:

- Class loading and dynamic linking.
- JIT compilation.
- Servlet/JSP initialization.
- Opening the database connection pool.
- Populating application/CDN caches.
- TLS session setup.
- Framework lazy initialization.

Therefore, taking the first 30 seconds after restart as a steady-state baseline mainly measures **startup transients** rather than steady operational performance.

### 13.2. Cold-Start Is Also a Separate Target

If an application scales to zero, deploys frequently, or restarts after failures, **cold-start latency** matters greatly. Measure it as a dedicated scenario instead of silently mixing it into a steady-state baseline.

For example:

~~~text
scenario=cold_start: start process -> first ready -> first N requests
scenario=warm_steady: pre-warmed -> stable 120 RPS for 10 min
~~~

The two metrics answer two different questions.

### 13.3. Caching Rules

Choose one of these models explicitly:

- Cold cache: every component starts with empty caches.
- Warm cache: traffic warms caches beforehand, then measurement begins.
- Production-like cache: simulates realistic hot/cold keys and hit ratios.

If config A runs first and warms the DB cache while config B runs second, B may win independently of Tomcat settings. Alternate test order (ABBA) or perform controlled state resets to reduce time/order bias.

### 13.4. Time Synchronization and Measurement Intervals

Servers, generators, and proxies need sufficiently stable NTP/time sources to correlate events. However, **duration** measurements should come from proper timers rather than subtracting wall-clock timestamps across hosts as a primary metric.

Record exact UTC timestamps, test-run ID, process uptime, and events such as deployments/GC/DB failovers during the steady window.

## 14. Repeatability, Noise, and Comparison Conditions

### 14.1. One Run Does Not Prove an Improvement

If p95 before = 220 ms and after = 205 ms, a ~7% difference may be real improvement or natural variance. Check:

- Multiple independent runs.
- Sample count in each run.
- Full latency distribution and p99.
- Error counts, offered vs. completed throughput.
- Equivalent CPU/DB/GC state.
- Any infrastructure or application changes between runs.

Never claim a "7% performance gain" if the measurement method cannot support that conclusion.

### 14.2. AB Comparisons and Order Reversal

A simple pattern:

~~~text
Run 1: Config A (baseline)
Run 2: Config B (candidate)
Run 3: Config B
Run 4: Config A
~~~

With multiple nodes, simultaneous canary A/B is possible given equivalent hardware, data, and traffic distribution. However, simultaneous A/B instances can share a DB and interfere with each other; verify isolation and traffic balance.

### 14.3. Median Run and Variance Range

Report at least:

- p50/p95/p99 and errors for **each run**.
- Aggregated samples or histograms (if supported).
- Median across runs and the min–max/percentile range across runs.
- Discarded runs with clear reasons.

If using confidence intervals or bootstrapping, respect autocorrelation in request time series and define independent units properly. Do not present fake precise CIs when samples are not independent.

### 14.4. Decision Thresholds Must Be Defined Upfront

For example, keep candidate B if:

- Completed throughput equals or exceeds baseline under the same offered load.
- p95 improves by at least 10% with no p99 regression > 5%.
- HTTP 5xx/timeouts stay within policy.
- CPU/GC/DB pool saturation does not worsen significantly.
- Results repeat across runs.
- No security or functional violations occur.

These thresholds are **examples** only. What matters is locking criteria **before seeing results**, avoiding cherry-picking favorable metrics to justify a choice.

## 15. Using the Baseline to Locate Bottlenecks Instead of Guessing

### 15.1. Reading Signals Together

| Steady-state signal | Hypothesis | Further check |
|---|---|---|
| p99 rises, busy request threads approach limit | Thread pool or blocking code | Shared Executor, thread dumps, request queues, downstreams |
| CPU near quota, throttling rises, RPS flat | CPU saturation | CPU profiles, serialization, TLS/compression, cgroup |
| JDBC pool active near max, borrow waits rise | DB pool contention | Query latency, DB CPU, connection usage |
| Large GC pauses, rising heap used, RPS drops | Memory/allocation pressure | GC logs, heap occupancy, JFR, object allocations |
| Connections surge, worker threads idle | Keep-alive idle/slow clients or high connection count | Connection count, accept queue, timeouts, proxy |
| Client p99 rises while Tomcat p99 stays steady | Edge/network/LB/generator | Proxy metrics, TLS, retries, client timings |
| 502/504 appears only at proxy | Backend routing/timeout/availability | LB health, upstream connections, Tomcat accept metrics |
| 5xx rises with load while app/DB remain idle | Queue/limit/timing at another layer | Status details, connector logs, auth/filters, load generator |
| Good p95 but sharp p99 spike | Tail latency from locks, cache misses, GC, or downstreams | Trace p99 samples, lock/GC correlation |

**These are directional cues, not automated diagnosis rules.** A system can experience multiple bottlenecks simultaneously.

### 15.2. Little's Law for Consistency Checks

In a stable system under appropriate assumptions:

\[
L = \lambda W
\]

Where:

- `L`: average number of requests inside the system (in-flight).
- `λ`: average completed throughput (requests/second) in stable steady state.
- `W`: corresponding time a request spends inside the system (seconds).

Simulated example: throughput 120 req/s, mean response time 0.1 s:

\[
L \approx 120 \times 0.1 = 12
\]

This means an average of roughly 12 requests are in the system **under the exact start/end boundary measured**. Do not plug p99 into the formula in place of the mean as if they were equivalent.

If offered arrival rate consistently exceeds completed throughput and queues grow without bound, the system is **not in steady state**; do not apply Little's Law naively to claim capacity.

### 15.3. Throughput Plateau and Latency Breakpoint

As arrivals increase:

~~~text
Offered load:    40   80  120  160  200 req/s
Completed RPS:   40   80  119  151  153
p95 latency:     70   90  130  400  1600 ms
5xx+timeout:    ~0   ~0   ~0   rising  high
~~~

These figures are **simulated**, not real Tomcat benchmark results.

The example shows throughput barely increasing from 160 to 200 arrivals/s while latency and errors surge. This indicates the system may have crossed its safe operating region, requiring CPU/threads/DB/queue/tracing data to pinpoint the bottleneck.

### 15.4. Do Not Raise Limits Before Knowing Where the Queue Is

An HTTP request can wait:

1. At the load balancer/proxy.
2. In the OS socket backlog.
3. In the Connector's accept/processing path.
4. For Executor/worker availability.
5. In the JDBC connection pool.
6. On database locks/queries.
7. At an external API or downstream queue.

Increasing `acceptCount` may only make requests wait longer in the OS without speeding up processing. Increasing `maxThreads` may simply push the bottleneck to the DB. A baseline must locate **where the queue sits and the service rate**.

### 15.5. Hypothesis-Verification Experiments

- Suspecting CPU: test the same RPS with a different CPU quota **in the lab** and measure throttling/profiles.
- Suspecting thread pool: measure busy threads, queues, thread states, and check for a shared Executor or virtual threads.
- Suspecting JDBC: measure borrow wait p95, active connections, slow queries, and lock contention.
- Suspecting GC: correlate p99 spikes with GC pause timestamps before switching collectors.
- Suspecting proxy: compare edge and Tomcat timings; verify retries and connection reuse.
- Suspecting compression/TLS: hold payload, algorithm, and CPU measurement fixed between A and B.

## 16. Sample Baseline Report

### 16.1. Environment Record

~~~yaml
run_id: baseline-tomcat-lab-01
scenario: orders-mix-120rps
environment: staging-isolated
tomcat_version: "11.0.x"   # Record actual version when running
jdk_version: "21.x"        # Example only
application_build: "build-abc123"
connector: "HTTP/1.1 NIO :8080"
executor: "private-platform-threads"
warmup: "5m"
steady_state: "10m"
repetitions: 3
protocol: "HTTP/1.1 keep-alive"
database_dataset: "staging-snapshot-v3"
proxy_path: "test-lb -> tomcat"
timezone: "UTC"
notes: "Synthetic data; no production credentials"
~~~

This is **simulated sample metadata**, not a description of an actual measured system. Practitioners must record full CPU/memory limits, `maxThreads`, `maxConnections`, `acceptCount`, thread/DB pools, and real JVM flags in the official baseline artifact.

### 16.2. Simulated Result Table

| Metric | Baseline A | Unit / source |
|---|---:|---|
| Offered rate | 120 | arrivals/s from generator |
| Completed throughput | 119.5 | responses/s |
| Client p50 | 75 | ms, generator |
| Client p95 | 190 | ms, generator |
| Client p99 | 410 | ms, generator |
| Tomcat p95 | 150 | ms, AccessLogValve |
| HTTP 5xx | 0.2 | % of completed |
| Client timeouts | 0.1 | % of arrivals |
| CPU usage | 68 | % of quota |
| CPU throttling | 0.5 | % of periods, example |
| JVM heap after GC | 44 | % of max |
| GC pause p99 | 12 | ms |
| Busy worker threads p95 | 105 | threads |
| JDBC active p95 | 28 | connections |
| JDBC borrow wait p95 | 8 | ms |
| Generator dropped iterations | 0 | count |
| In-flight at test end | 0 | requests |

**All values in this table are simulated examples for illustrating a report.** They represent neither Tomcat 11 defaults nor recommended SLOs.

### 16.3. Every Metric Needs Provenance

Record not only the number, but also:

- Exact metric name.
- Source/exporter and version.
- Unit.
- Aggregation method (gauge/max/histogram/cumulative delta).
- Time window and time zone.
- Route/status filters.
- Sampling rate and missing samples.
- Node/instance and collector pipeline.
- Query/dashboard ID or internal path to stored data.

If p99 comes from `k6 http_req_duration` while p95 comes from Tomcat `%D`, they are not from the same distribution and should not share a table without explicitly noting their sources.

### 16.4. Keep Reproducible Artifacts

A baseline archive should be stored in a controlled way:

~~~text
baseline-run-01/
  environment-and-config-fingerprint
  workload-profile-and-load-script
  generator-summary-and-distributions
  tomcat-access-log-extract
  jmx-and-jvm-time-series
  host-and-database-metrics
  result-table-and-decision-notes
~~~

This is an **illustrative structure**, not a requirement to create external directories/files. In real projects, tag artifacts with version/run ID, protect sensitive data, and apply retention policies.

## 17. Evaluating a Configuration Change via A/B Testing

### 17.1. Rule: One Primary Intervention Variable

Suppose the hypothesis is that `maxThreads` is too low. Workflow:

1. Capture baseline snapshot A with config/build/metrics.
2. Confirm whether the Connector uses a **private executor or shared Executor**.
3. Keep the workload and all other resources identical.
4. Change the single parameter that controls effective thread-pool capacity.
5. Restart/reload according to documented procedures.
6. Re-run the exact same warm-up.
7. Run B with identical offered load and repetitions.
8. Compare p95/p99, success/5xx, throughput, CPU/DB/GC/queues.
9. Keep B only if pre-agreed criteria pass; otherwise roll back.

Increasing thread capacity without checking the JDBC connection pool and CPU can be the wrong change.

### 17.2. Simulated Comparison Example

| Metric | A – before | B – after | Interpretation |
|---|---:|---:|---|
| Completed RPS | 120 | 120 | Same 120 offered RPS, equivalent throughput |
| Client p95 | 230 ms | 185 ms | Looks better |
| Client p99 | 480 ms | 620 ms | **Tail latency regression** |
| HTTP 5xx | 0.1% | 0.8% | **Error regression** |
| Busy threads p95 | 185 | 260 | Higher concurrency |
| JDBC borrow wait p95 | 5 ms | 120 ms | DB pool became the bottleneck |
| CPU | 65% | 72% | Resource usage increased |

Even with improved p95, B **must not be accepted** if p99/error criteria exceed allowed thresholds. Investigate DB pool/transaction contention before trying another change.

### 17.3. Same Offered Load or Same Completed Throughput?

Two different questions:

- **Compare at the same offered load**: given identical arrivals, does the candidate improve latency/errors?
- **Compare at the same latency SLO**: how much additional completed RPS can the candidate serve before breaching the SLO?

State clearly which test you are running. Never compare results from two different load levels directly.

### 17.4. When Must You Roll Back?

Roll back if the candidate:

- Increases 5xx/timeouts or drops requests.
- Worsens p99 or key SLOs.
- Increases GC/CPU/DB contention unacceptably.
- Causes memory growth, FD leaks, or undrained queues.
- Changes semantics (sessions, sticky routing, auth, TLS) unintentionally.
- Fails to stabilize across multiple runs.

Maintain config snapshots and a verified recovery procedure rather than relying on memory of old values.

## 18. Configuration Knobs to Measure, Not Guess

### 18.1. `maxThreads` and Executor

- `maxThreads` controls maximum request-processing threads of a traditional Connector's private internal pool.
- With a shared `Executor`, `maxThreads` on the Connector is ignored.
- `StandardThreadExecutor` enforces maxThreads/minSpareThreads/queue limits; measure queue/active threads.
- `StandardVirtualThreadExecutor` uses virtual threads with different bottlenecks; do not interpret `thread count` identically to platform threads.

**The baseline decides whether tuning is even warranted**, rather than assuming "Tomcat is slow, so raise maxThreads".

### 18.2. `maxConnections` and `acceptCount`

- `maxConnections` limits connections the Connector accepts/handles at a time per connector implementation.
- `acceptCount` relates to the OS accept queue once connection limits are reached; the OS may not honor the requested value literally.

Measure open connections, refused connections, proxy errors, accept backlog, and latency under load. Raising queues only lets more requests wait longer if service rate does not improve.

### 18.3. `keepAliveTimeout` and `connectionTimeout`

`keepAliveTimeout` is the wait time for the next request on a persistent connection; the HTTP Connector default usually falls back to `connectionTimeout` if unspecified.

It is **not a request execution timeout**. Too long holds many idle connections; too short increases reconnect/TLS overhead. Measure connection counts, handshake rates, latency, and proxy idle timeouts before changing it.

### 18.4. Compression, TLS, and `sendfile`

Compression reduces network bytes at the cost of CPU; impact depends on payload and client `Accept-Encoding`. Terminating TLS at the proxy versus directly in Tomcat has different costs.

`sendfile` can offload static file transfers to a different I/O path; access-log timings/bytes may not reflect total client-delivered bytes in the way you expect. Measure actual static/download traffic rather than extrapolating from short JSON APIs.

### 18.5. HTTP/2, Servlet Async, and WebSocket

HTTP/2 multiplexes streams on one connection; requests/connections/threads have no one-to-one mapping. Servlet async can release threads while waiting on I/O; WebSocket connections are long-lived without creating a new HTTP request per message.

Baselines must match the actual protocol and workload. Never use open connections or worker threads as the sole capacity metric for these models.

### 18.6. DataSource and Sessions

Session replication, serialization, persistent session stores, and JNDI DataSources all affect performance. With sticky sessions, changing routing strategy can alter cache hits/session load; do not inadvertently alter session topology while benchmarking Connector settings.

## 19. Common Confounding Variables

| Confounder | Why it skews results | Mitigation |
|---|---|---|
| JIT/class loading | First requests are slower than steady state | Identical warm-up; measure cold-start separately |
| App/DB cache | Config B sees a warmer cache than A | Reset/reverse order/record hit ratio |
| Data volume | Config B queries a smaller dataset | Fixed snapshot/test data |
| Shared DB varying load | Downstream latency fluctuates | Isolate or record DB telemetry |
| GC/heap | Different pauses and allocations | Keep JVM flags fixed; measure GC/heap |
| Container CPU quota | Throttling varies across deployments | Record resource limits/cgroup metrics |
| Saturated generator | Fails to deliver target arrivals | Track dropped iterations and generator CPU |
| HTTP/TLS mode | Handshake and connection reuse differ | Keep protocol/proxy path identical |
| Log/trace sampling | Changes overhead and visibility | Fix instrumentation |
| Time of day | Production traffic/backups vary | Compare same window or use control group |
| Autoscaling | Node count shifts between A and B | Fix replica count or record scale events |
| Inconsistent build | Code changed, confounding config effect | Pin artifact hash |
| Network noise | CDN/proxy/route differences | Fixed test location; measure edge |
| Retry policy | Retries mask errors while amplifying load | Record attempts, successes, client failures |
| DB locks | Concurrent writes contend for resources | Use standardized dataset/order mix |
| Connection pool warm-up | Opens many new connections at start of run | Warm up and measure borrow waits |

### 19.1. Do Not "Cherry-Pick" the Best Window After Seeing Results

Reporting only the fastest 1 minute of a 10-minute benchmark can hide timeouts, GC spikes, or saturation. Define the steady-state window upfront, documenting every exclusion and its reason.

### 19.2. Do Not Disable Security to Benchmark Faster

Turning off authentication/TLS/authorization, skipping audit logs, or bypassing validation lowers latency, but results no longer represent the real system. If measuring the overhead of one layer specifically, label that scenario clearly and never substitute it for an end-to-end baseline.

## 20. End-to-End Baseline Runbook

### Step 1: Approve Scope

Define the staging/lab environment, load caps, owner, measurement window, stop mechanism, permitted backend targets, and test data types. Production baselines should prefer passive observation over active heavy load injection.

### Step 2: Record Versions and Config Fingerprint

Record Tomcat/JDK/OS versions, image digest, WAR hash, Connector/Executor, heap/GC flags, DB pool, CPU/memory limits, proxy routing, and TLS mode.

### Step 3: Set Up Observability Before Testing

Prepare access logs with normalized duration/status/route, secure JMX/Manager status, JVM/GC, CPU/cgroup, DB pool, and load-generator metrics. Verify clocks/time zones and units of every field.

### Step 4: Verify the Script at Small Scale

Run a few test requests to verify HTTP status, payload validation, login/session, received data, and cleanup. Use a single `curl` only to verify paths and metrics, never to draw performance conclusions.

### Step 5: Warm-up

Run low/representative load until JIT, pools, and caches stabilize per defined criteria. Record warm-up duration and exclude it from steady-state metrics when measuring warm performance.

### Step 6: Ramp and Steady-State

Bring arrival rate up to target on a fixed schedule while watching errors and queues. Hold steady state long enough for reliable p99 samples and GC cycles. Collect generator metrics alongside Tomcat/OS/DB telemetry.

### Step 7: Cooldown, Drain, and Integrity Check

Stop arrivals, monitor in-flight requests/queues draining, ensure no jobs remain stuck, clean up test data, and check for abnormal leaks. Record exceptions and downtime.

### Step 8: Repeat

Run repetitions with the same script and config, recording raw run IDs. If background load spikes or a backend failover occurs, flag the noisy run rather than silently discarding it.

### Step 9: Compile the Results Table

Report offered/completed RPS, p50/p95/p99, HTTP errors, timeouts/drops, CPU/GC, threads/connections, DB pool, and route-level differences. Include source and unit for every metric.

### Step 10: Lock Hypothesis and Change Decision

Based on evidence (e.g., busy threads, DB waits, CPU throttling), select **one configuration change to test** or decide no change is warranted. Write pass/fail and rollback criteria before editing.

## 21. Troubleshooting When a Baseline Looks Wrong

| Symptom | Possibility | Verification action |
|---|---|---|
| RPS too low despite high target | Generator lacks VUs/CPU/ports | `dropped_iterations`, generator metrics |
| p95 rises while RPS drops in closed test | Coordinated omission / reduced offered load | Compare offered vs. completed, try suitable open workload |
| Low Tomcat p95 but high client p95 | Proxy, TLS, network, or generator | Edge timings and `curl` breakdown |
| High p99 variance across runs | GC/cache/background load/DB variance | Correlate time series and repeat |
| JVM memory climbs continuously | Caches, sessions, leaks, large payloads | Post-GC heap, allocations |
| Busy threads near max while CPU is low | Blocking I/O, locks, DB pool | Thread dumps, DB wait metrics |
| High `connectionCount`, low busy threads | Idle keep-alive or long-lived connections | Keep-alive/HTTP2/proxy timeouts |
| `maxThreads=-1` via JMX | Connector uses shared Executor | Inspect `executor` and Executor MBean |
| 5xx only at edge | Proxy failed to connect or upstream timed out | Proxy 502/504, backend health |
| `errorCount` differs from access-log 5xx | Different metric semantics/windows | Use status histograms and counter deltas |
| 0 errors yet few completed requests | Dropped iterations or uncounted pending requests | Generator stats and drain check |
| p99 reads 0 or missing | Sampling/aggregation/too few samples | Check histogram and sample count |
| `%CPU > 100` for process | Metric sums across multiple cores | Normalize to cgroup quota/core semantics |
| GC time spikes during run | Allocation pressure or heap sizing | GC logs/JFR, app changes |
| DB p99 rises when threads increase | Connection pool/DB bottleneck | Active/wait and locks |
| Staging looks good, production does not | Data/topology/traffic mismatch | Compare environment fingerprints |
| Access log grows huge | Logging raw headers/URLs or heavy instrumentation | Safe patterns, sampling/retention |
| Long test slows down over time | Leaks, GC, pool depletion, log/disk | Soak test and resource time series |

## 22. Verifiable Practice Lab

### 22.1. Simulated Scenario

A staging Tomcat 11 instance serves `/shop`, with GET endpoints reading products and POST endpoints creating orders on a test database. Suppose an engineer wants to raise `maxThreads` because order API p95 is high.

**Requirement:** do not modify `server.xml` until a complete baseline is collected and a hypothesis is formed.

### 22.2. Task A: Build the Inventory

Record:

1. Tomcat/JDK versions and startup arguments.
2. Connector, private/shared Executor, `maxThreads`/`maxConnections`/`acceptCount`.
3. JVM heap/GC flags, container CPU/memory limits.
4. DB pool size and datasource.
5. Proxy route/TLS/keep-alive mode.
6. Application build and test dataset.
7. Access log and metrics configuration.

**Pass criterion:** know the exact effective parameters rather than copying values from a reference snippet.

### 22.3. Task B: Capture the Baseline

Generate a GET/POST workload in the defined lab ratio using test accounts and synthetic data. Warm up, ramp, and measure steady state for several minutes matching GC frequency and sample-size needs.

Collect the table:

~~~text
run_id | offered_rps | completed_rps | p50_ms | p95_ms | p99_ms
       | http_5xx | timeouts | dropped | cpu | gc_pause_p99_ms
       | busy_threads_p95 | jdbc_borrow_wait_p95 | db_cpu
~~~

Attach the configuration snapshot and timezone to each run for comparison.

### 22.4. Task C: Write the Hypothesis

Example findings:

~~~text
Client p99 latency climbs sharply when offered load > 140 RPS
currentThreadsBusy has not hit maximum
Tomcat CPU around 50% of quota
JDBC active near max, borrow wait p95 rising
~~~

**Suggested explanation:** the bottleneck is likely at JDBC/DB rather than a lack of Connector threads. Write the next verification step instead of raising `maxThreads` immediately.

### 22.5. Task D: Test One Small Change in the Lab

Only when evidence proves the thread pool is the bottleneck, adjust the **truly effective** thread-pool parameter under identical environment and arrival schedule. If results fail pass/fail criteria, roll back and document why.

### 22.6. Task E: Report

Create a before–after report (without modifying this lesson artifact) including:

- Objectives and SLO.
- Workload profile.
- Environment fingerprint.
- Multi-run metrics for A and B.
- Biases/confounders.
- Saturation evidence.
- Keep/rollback decision.
- Follow-up actions, owner, and re-test conditions.

Never conclude "faster" from a single aggregate score or a single dashboard screenshot.

## 23. Pre-Production Tuning Checklist

### Scope and Representativeness

1. SLO targets and critical business routes are defined.
2. Arrival rate, concurrency, route mix, think time, and payloads are documented.
3. Test data is representative while protecting user data.
4. Cold-start and warm steady-state are separated.
5. Rollback procedure exists and tests do not harm production.

### System and Instrumentation

6. Tomcat/JDK/build/OS/container versions are recorded.
7. Connector/Executor and effective thread/connection parameters are captured.
8. Heap, GC, CPU/memory quotas, DB pool, and proxy config are recorded.
9. Access logs use `%{ms}T` or explicit duration units.
10. p50/p95/p99 share the **same scope** with sufficient sample counts.
11. HTTP status histograms, timeouts, and client-side failures are captured.
12. Offered load, completed throughput, and dropped iterations are captured.
13. JMX/Manager/GC/OS metrics cover the same time window.
14. DB/downstream metrics are included and wait-queue sources are known.
15. Request/trace IDs and controlled route templates are available when needed.
16. Clocks, timestamps, metric units, and schemas are verified.

### Repeatability and Comparison

17. Warm-up/ramp/steady/cooldown phases are defined beforehand.
18. Multiple runs or reliable variance estimates are collected.
19. Generator is unsaturated with no unrecorded background load.
20. A/B keeps workload/build/data/TLS/HTTP mode fixed aside from the intervention variable.
21. Evaluation does not rely solely on average latency; tail latency and errors are checked.
22. Failed requests or slow runs are not dropped without explanation.
23. Pass/fail criteria, guardrails, and rollback are defined upfront.
24. Multiple parameters are not changed simultaneously when establishing causality.
25. If results are inconclusive, keep measuring and investigating rather than forcing a conclusion.

## 24. Summary

**Measuring a baseline before changing configuration** is the core principle of performance engineering on Apache Tomcat. A proper baseline captures workload, environment, metric definitions, p50/p95/p99 latency, offered/completed throughput, HTTP errors, Connector/Executor saturation, JVM/GC, and database telemetry with verifiable provenance.

In Tomcat 11, pay special attention to distinguishing Connector `maxThreads` from a shared `Executor`, `maxConnections` from running requests, and HTTP keep-alive connections from worker threads. `AccessLogValve` reveals HTTP status and processing duration, JMX/Manager reveals runtime state, and OS/GC/DB metrics pinpoint bottlenecks. **No single source alone explains end-to-end user latency.**

Once a baseline exists, write a hypothesis, test **one effective configuration variable**, repeat under identical load, and compare latency, errors, and resource consumption together. If improvement is unproven or regressions appear, roll back. A reproducible baseline is the foundation for safe tuning and evidence-based production troubleshooting rather than tuning by intuition.

## References

- [Apache Tomcat 11 – HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, `keepAliveTimeout`, `useVirtualThreads`, and shared Executor effects.
- [Apache Tomcat 11 – Executor](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): `StandardThreadExecutor`, `StandardVirtualThreadExecutor`, max threads, queue behavior.
- [Apache Tomcat 11 – Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html): JMX and runtime monitoring.
- [Apache Tomcat 11 – Manager App How-To](https://tomcat.apache.org/tomcat-11.0-doc/manager-howto.html): Manager Status JSON/XML, MBeans, and management permissions.
- [Apache Tomcat 11 – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `AccessLogValve`, response status, request duration, and commit time.
- [Apache Tomcat – Monitoring (ASF Wiki)](https://cwiki.apache.org/confluence/spaces/TOMCAT/pages/103099000/Monitoring): JMX beans for requests, threads, and sessions; verify against Tomcat 11 runtime.
- [Oracle JDK – jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): JVM diagnostic commands and their impact.
- [Oracle – Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html): capturing JFR for runtime analysis.
- [Grafana k6 – Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): open workload with an arrival schedule.
- [Grafana k6 – HTTP request metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): semantics of `http_req_duration`, throughput, and dropped iterations.
- [OpenTelemetry – HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/): standardized metric/route/status names and durations.
