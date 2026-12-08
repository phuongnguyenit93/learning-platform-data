# Setting Latency, Throughput, and Concurrency Targets

A Java application deployed on Apache Tomcat cannot be called "high-performing under load" simply because it reaches many requests per second. If 1,000 requests/second are sent but only 700 requests complete successfully, p99 climbs to 10 seconds, and queues keep growing, the system is approaching overload rather than actually meeting requirements.

This lesson belongs to the **Performance** chapter of the Apache Tomcat operations module. It covers how to set **latency, throughput, concurrency, and saturation** targets for Servlets/Connectors, distinguish in-flight requests from connections and users, use SLIs/SLOs and Little’s Law, design JDBC resource budgets, measure via AccessLogValve/JMX, and run reproducible load tests.

> **Principle:** A performance target must be accompanied by workload, measurement boundary, percentiles, error rate, test duration, infrastructure conditions, and acceptance evidence. Do not treat `maxThreads`, session count, or peak RPS from a single test run as "system capacity" without checking tail latency and dependencies.

## 1. Distinguishing the Four Quantities

| Quantity | Question | Unit |
|---|---|---|
| **Latency** | How long does one request/operation take? | ms, s; p50/p95/p99 |
| **Throughput** | How many operations actually complete per second? | RPS, TPS, jobs/s |
| **Concurrency** | How many operations are in the system at the same time? | In-flight requests, active tasks, DB leases |
| **Saturation** | How close are resources/queues to their limit? | CPU %, busy threads, pool waiters, queue depth |

These numbers are related, but they are not interchangeable. For example, increasing concurrency may help throughput for an I/O-bound workload at low load, yet when the database is saturated, higher concurrency only forces more requests to wait.

### 1.1. Traffic Is Different from Throughput

Distinguish between:

- **Offered load:** the rate of requests clients want to send to the system.
- **Accepted load:** requests accepted by the ingress/backend.
- **Completed throughput:** requests that actually finish per second, including error responses.
- **Goodput:** requests/operations that complete **correctly** according to the business contract; this may require completing within a latency deadline.

For example, with 900 offered RPS, 850 responses/second, 820 valid operations/second, and only 760 operations finishing on time, you must not claim the system "achieves 900 good RPS" based solely on the load generator.

### 1.2. Do Not Define Only "Users"

An existing session does not mean a user is actively sending requests. 500 virtual users with a 10-second think time are not equivalent to 500 concurrent in-flight requests. Nor do 500 TCP keep-alive connections mean 500 busy Servlet threads.

## 2. Choosing the Latency Measurement Boundary

~~~mermaid
flowchart LR
    U["User / Load generator"] --> E["CDN / WAF / Ingress"]
    E --> T["Tomcat Connector"]
    T --> A["Servlet / Framework"]
    A --> D["Database / Downstream"]
    D --> A
    A --> T
    T --> E
    E --> U
~~~

Different measurement sources:

| Where measured | Usually includes | Not guaranteed to include |
|---|---|---|
| HTTP client | Sending request to receiving response per tool | UI rendering time |
| Edge/LB | Proxy processing, upstream latency | DNS/browser rendering |
| Tomcat access log | Container-side processing time | Internet hops |
| Servlet method | Execution time of measured code block | Wait time before entering the method |
| JDBC query | SQL execution time | Time waiting to borrow a Connection |
| DB pool borrow | Time waiting for a Connection | Subsequent query and commit |

When stating "p99 under 500 ms", you must specify where it is measured. A 200 ms server p99 and a 420 ms client p99 can both be completely accurate.

### 2.1. Do Not Add Percentiles Like Ordinary Numbers

A request may incur proxy wait, Tomcat queue time, Java execution, DB wait, and response transmission. However, **end-to-end p99 does not necessarily equal the sum of each step's p99**; those percentiles belong to different distributions.

To investigate which hop causes slowness, use traces with a shared request ID and per-component histograms; do not manually add up p99 values from dashboards.

## 3. SLI, SLO, SLA, and Acceptance Target

- **SLI:** a quality indicator defined by a measurement, scope, and population.
- **SLO:** the target for an SLI over a time window, such as 28 days.
- **SLA:** a commitment with contractual consequences; not automatically the same as an operational target.
- **Load-test acceptance target:** criteria that must be met under a specific test workload.

Example SLO:

> Over a 28-day window, at least 99.5% of valid requests to `GET /catalog` at the public ingress must receive a successful response within 500 ms.

You must clearly define what a "valid" request is and whether success requires HTTP 200, a valid JSON schema, or other business conditions.

Example load-test criterion:

> At 600 offered RPS for 30 minutes after warm-up, p95 is at most 250 ms, p99 is at most 700 ms, errors are below 0.5%, there are no dropped arrivals, and queues do not grow continuously.

The two criteria measure different contexts; passing a 30-minute test does not prove a 28-day SLO will always be met.

### 3.1. Each Request Type Has Its Own Target

| Request | Characteristics | Illustrative target |
|---|---|---|
| `GET /catalog` | Read-heavy, cached | p95 250 ms, p99 700 ms |
| `GET /product/{id}` | DB/cache read | p95 350 ms |
| `POST /checkout` | Transactional, idempotency | p95 800 ms and stricter error rate |
| `POST /reports` | Starts an async job | Low accept latency, job duration under a separate SLO |
| `GET /health/ready` | Readiness | Must reflect real serving capability, does not replace user SLO |

These numbers are for **exercises only**, not Tomcat defaults.

## 4. Latency Percentiles: p50, p95, p99

Given 10,000 duration samples:

- p50=90 ms: roughly half of requests are no slower than 90 ms.
- p95=250 ms: roughly 95% of requests are no slower than 250 ms.
- p99=700 ms: roughly 99% of requests are no slower than 700 ms; the slow tail accounts for roughly 1%.

These figures are illustrative. Percentile interpolation formulas can differ across tools.

### 4.1. Why Looking Only at the Mean Is Dangerous

Suppose 99% of requests are fast, while 1% take 8 seconds waiting on the DB. The mean can hide this poor experience. Use the mean for Little’s Law, but use p95/p99 to evaluate tail latency.

### 4.2. Do Not Average p95 Across Nodes

If node A has a p95 of 120 ms and node B has a p95 of 500 ms, the cluster p95 **does not automatically equal** 310 ms. You must aggregate observations/histograms weighted by request count rather than taking the mean of percentiles.

Similarly, the hourly p99 is not the average of 60 per-minute p99s.

### 4.3. Sample Count and Window

A p99 over only 100 requests depends on very few samples and lacks statistical reliability. You should:

- Record request count and measurement interval.
- Use histogram buckets with sufficient resolution around the SLO region.
- Track timeouts/errors separately; do not silently drop error responses.
- Compare with the same version, route mix, and conditions.
- For low-traffic routes, consider a count-of-good-events SLI or a longer SLO window.

## 5. Defining a Successful Response

Not every HTTP 200 is a business success, and not every HTTP 4xx is a server error.

For example:

~~~text
GET /catalog:
  HTTP 200
  Valid JSON per contract
  Completed under deadline

POST /checkout:
  Valid outcome, no duplicate transaction
  Idempotency working
  Completed under deadline
~~~

Groups requiring clear policy:

- HTTP 5xx is typically counted as a service error.
- HTTP 429/503 from overload may count as availability failures depending on the contract.
- HTTP 404 for a nonexistent resource may be a valid response.
- Client timeouts, connection resets, and cancelled requests must be recorded/counted per definition.
- HTTP 200 containing a business error should usually not be counted as goodput.
- Retry attempts and business transactions must be tracked separately.

Do not report 100% success just because the load generator excludes timeouts from responded samples.

## 6. Error Budget and Time Windows

With 10,000,000 eligible requests and a 99.9% success SLO:

\[
\text{Error budget} = 10\,000\,000 \times (1-0.999) = 10\,000
\]

With a 99.5% success SLO:

\[
10\,000\,000 \times 0.005 = 50\,000
\]

This is the maximum number of failed requests allowed under the SLO in the **defined measurement window**, not "permission to fail 10,000 requests at will".

### 6.1. Budgets Can Be Consumed Very Quickly

A brief outage during high traffic can consume most of several days' error budget. Use burn-rate alerts over short and long windows combined with root-cause analysis.

### 6.2. Error Budget and Capacity Testing Do Not Replace Each Other

SLOs measure experienced quality over a window; capacity tests predict thresholds under higher load, failover, or slow dependencies. Both are needed to make Tomcat scaling decisions.

## 7. Offered Load, Throughput, Goodput, and Retries

Under normal conditions, completed throughput can stay close to offered load. Under overload, offered load rises while goodput can fall.

| Offered RPS | Completed RPS | Goodput RPS | p99 | Errors among completed responses |
|---:|---:|---:|---:|---:|
| 300 | 300 | 299 | 200 ms | 0.3% |
| 500 | 500 | 498 | 350 ms | 0.4% |
| 700 | 690 | 650 | 1,500 ms | 5.8% |
| 900 | 720 | 600 | 6,000 ms | 16.7% |

This illustrative table shows **saturation**: increasing request arrivals produces no additional goodput.

### 7.1. Retry Amplification

If one user transaction generates an average of 1.3 backend attempts:

\[
100\text{ transactions/s} \times 1.3 = 130\text{ attempts/s}
\]

If the client, proxy, and service each retry independently, the load on Tomcat/downstreams can be much higher. Specify retry budgets, timeouts, backoff/jitter, and idempotency in the workload profile.

## 8. Concurrency Is Not Threads or Connections

A server can simultaneously have:

~~~text
Logged-in sessions:         15,000
Open keep-alive sockets:     2,000
Servlet worker threads busy:    80
Requests in flight:            100
JDBC connections active:        20
JDBC pool waiters:              35
~~~

These numbers do not contradict one another. With Tomcat NIO, many connections can remain idle without occupying a request-processing thread; a synchronous request may occupy a thread without yet holding a JDBC Connection.

| Quantity | Boundary |
|---|---|
| Active sessions/users | Identity/login state |
| TCP connections | Socket connections at the Connector |
| Busy worker threads | Threads actively executing request processing |
| Requests in flight | Requests accepted but not yet completed |
| JDBC active leases | Borrowed connections |
| Queue depth | Work waiting to be processed |

Servlet asynchronous processing can return a worker thread to the pool while the request remains in flight. Virtual threads, when supported by the runtime and version, can reduce the cost of certain blocking operations, but they do not automatically increase database or CPU capacity.

## 9. Little’s Law: Relating Throughput, Latency, and Concurrency

In a **stable** system, when measurement boundaries are consistent:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of operations in the system.
- \(\lambda\) is the steady-state average throughput in operations/second.
- \(W\) is the **mean** time spent in the system, in seconds.

For example, 500 RPS and a mean response duration of 120 ms:

\[
L = 500 \times 0.120 = 60\text{ in-flight requests (mean)}
\]

**Do not substitute p99 for the mean in the formula.** The result is a mean, not peak/max concurrency.

### 9.1. When Latency Rises, In-Flight Count Rises

At a steady throughput/arrival rate of 500 RPS:

| Mean duration | Mean in-flight |
|---|---:|
| 50 ms | 25 |
| 100 ms | 50 |
| 200 ms | 100 |
| 500 ms | 250 |
| 1,000 ms | 500 |

If the database slows down 5x, the number of requests in the system can increase 5x even though the arrival rate stays unchanged. With synchronous Servlets, many waiting requests can tie up worker threads and create cascading effects.

### 9.2. Conditions That Must Not Be Ignored

- The system is stable: queues do not grow unboundedly within the window.
- Measurement boundaries for throughput, duration, and in-flight count must match.
- Convert duration to seconds before multiplying by RPS.
- Distinguish HTTP attempts from business operations.
- Use the mean of a **homogeneous sample set**.
- Peak concurrency must be measured directly, not inferred from `RPS × p99`.

## 10. Estimating Concurrency Targets from Workload

A practical workflow:

1. Select peak offered load based on business forecast.
2. Measure mean latency at steady load near the target.
3. Use Little’s Law to estimate mean in-flight count.
4. Measure actual peak in-flight/burst variability.
5. Distinguish synchronous blocking, async, and dependency waits.
6. Determine an admission cap/queue capacity with appropriate headroom.
7. Run stress/spike/N-1 tests to verify recovery.
8. Configure overload handling: 429/503, timeouts, bounded queues, bulkheads.

Example:

~~~text
Target offered load: 800 RPS
Mean HTTP duration: 180 ms = 0.180 s

Predicted mean in-flight = 800 × 0.180 = 144
Measured burst peak in-flight = 310

If cap=144 is set solely from the mean:
  valid requests may be rejected during bursts.
If cap=10,000 while downstream only has 24 DB leases:
  contention may shift to JDBC/DB.
~~~

There is no single right cap for every system; you must inspect tail latency, queues, dependencies, and error behavior during testing.

## 11. Workload Profile Determines the Target

Instead of writing only "600 RPS", describe the traffic mix:

~~~text
GET  /catalog           55%
GET  /product/{id}      25%
POST /cart/items        12%
POST /checkout           5%
GET  /account            3%

Payload:
  GET small JSON: 1–5 KiB
  POST body: 2–20 KiB
Cache hit/miss distribution:
  Measured from staging/production data
Authentication:
  Stateful sessions and CSRF flow, as applicable
Think time:
  Modelled separately when testing user journeys
~~~

Also include dataset size, read/write ratio, response size, geographical location, session continuity, retry policy, background jobs, and load-generator network constraints.

### 11.1. A Cheap Endpoint Does Not Represent Everything

Testing 1,000 RPS against only `/health` or a static file measures lightweight route delivery, not 1,000 RPS of checkout requiring transactions, DB access, authentication, and serialization.

### 11.2. Test Both Hot and Cold Cache

System capacity can drop sharply during simultaneous cache misses after a deploy/restart. Record cache warm-up, key distribution, and hit/miss ratios in every test.

## 12. Tomcat Connector and Its Limits

For the HTTP/1.1 NIO Connector on Tomcat 10.1, commonly examined attributes are:

| Attribute | Meaning | Not synonymous with |
|---|---|---|
| `maxThreads` | Worker limit when the Connector manages its own thread pool | Maximum RPS |
| `maxConnections` | Number of connections managed by the Connector | Concurrently executing requests |
| `acceptCount` | Connection backlog related to accept handling, influenced by OS | Unbounded application queue |
| `connectionTimeout` | Read/wait timeout for data at the Connector per its semantics | End-to-end business deadline |
| `keepAliveTimeout` | Wait time for the next request on a keep-alive connection | Request processing timeout |
| `maxKeepAliveRequests` | Limit of requests reusing a connection | Total throughput |
| `Executor` | Shared worker pool if referenced by the Connector | Increased database capacity |

If the Connector uses a separate Executor, `maxThreads` set on the Connector may no longer be the effective worker limit. Check the Executor configuration actually in use.

### 12.1. Illustrative server.xml Fragment

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="160"
           maxConnections="2000"
           acceptCount="100"
           connectionTimeout="20000"
           keepAliveTimeout="15000"
           maxKeepAliveRequests="100" />
~~~

These values are for lab exercises only, not production recommendations. Depending on the protocol handler, defaults and limits may differ. Benchmark on the actual hardware/workload.

### 12.2. Increasing maxThreads Can Backfire

Raising workers from 160 to 320 sometimes helps when threads are the bottleneck and downstreams have spare capacity. However, if the JDBC pool only has 24 connections, more threads can wait on the DB simultaneously, increasing GC, tail latency, and timeouts.

Do not "tune" by increasing every parameter at once.

## 13. Synchronous and Asynchronous Servlets

With synchronous Servlets, a request typically holds a worker thread while executing and waiting on blocking JDBC/HTTP calls. When a dependency slows down, threads are held longer.

With async Servlets:

- The request is still incomplete even though the thread has been returned.
- Request completion/callbacks still require an executor or thread.
- DB connections, sockets, CPU, and downstream concurrency remain limits.
- Timeouts, cancellation, and cleanup must be designed.
- Busy thread count is no longer sufficient to infer requests in flight.

Async can solve one form of thread starvation, but it does not replace capacity planning.

## 14. The JDBC Pool Is a Separate Concurrency Budget

Example Context-local DataSource using Tomcat's DBCP 2:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="orders_app"
              password="SECRET_FROM_MANAGED_SOURCE"
              maxTotal="24"
              initialSize="2"
              maxIdle="12"
              maxWaitMillis="1000"
              testOnBorrow="true"
              validationQuery="SELECT 1" />
</Context>
~~~

This is an illustrative fragment, not a config to use directly with a real secret. `maxTotal`/`maxWaitMillis` are DBCP 2 attribute names; Tomcat JDBC Pool uses other names such as `maxActive`/`maxWait`.

### 14.1. DB Borrow Wait Is Different from Query Duration

A request might spend:

~~~text
Borrow JDBC Connection: 450 ms
Execute SQL query:        30 ms
Commit and return:       10 ms
Other application work:  20 ms
Total server time:      ~510 ms
~~~

If dashboards report only 30 ms of SQL execution, operators can miss the 450 ms bottleneck waiting to borrow a connection. Measure pool waiters, borrow wait, and transaction time.

### 14.2. Calculating the Cluster-Wide Pool Budget

Suppose the database allows 220 connections; reserve 40 for administration and 30 for other services:

\[
C_{\mathrm{available}} = 220 - 40 - 30 = 150
\]

Six Tomcat instances, each with a maximum pool of 24:

\[
C_{\mathrm{configured}} = 6 \times 24 = 144
\]

If a rolling update temporarily brings up eight instances:

\[
8 \times 24 = 192 > 150
\]

Therefore account for peak replica count, parallel deployments, and connection pools of other applications on the same node, not just steady-state replica count.

### 14.3. Little’s Law for DB Work

If a DB operation has a steady throughput of 300 ops/s and a mean connection-hold time of 40 ms:

\[
L_{\mathrm{DB}} = 300 \times 0.040 = 12\text{ active DB leases (mean)}
\]

This is not proof that a max pool of 12 is sufficient. You must measure bursts, query tail, and headroom. A single HTTP request can perform multiple DB operations, so use database ops/s rather than substituting HTTP RPS directly.

## 15. Common Bottlenecks

| Symptom | Possibility | Next check |
|---|---|---|
| High busy servlet threads, low CPU, high DB waiters | Blocking on JDBC pool | Pool max, borrow wait, transaction length |
| High CPU, low DB wait | CPU-bound work or GC | Profiler, allocation, GC logs |
| Many TCP connections but low busy threads | Idle keep-alive | Connection/keep-alive metrics |
| Request queue grows, DB active low | Connector/proxy/other lock | Thread dump, LB pending requests |
| Stable p50 but rising p99 | Queueing, outlier node, GC, dependency tail | Histograms, per-node traces |
| Offered load rises, goodput drops | Saturation/collapse | Queue, CPU, DB, errors |
| Rising 502/504 at LB | Backend timeout/failure | Proxy and Tomcat timing |
| Rising 429/503 | Admission control/rate limit | Load shedding policy and SLO |
| Load generator fails to reach target rate | Generator bottleneck | CPU/network/VUs, dropped arrivals |

Before changing `maxThreads`, identify which resource is actually congested.

## 16. Queueing and the Capacity Knee Point

At low utilization, raising offered RPS can increase goodput nearly linearly. Near saturation, queue wait climbs rapidly; p99 usually degrades before throughput collapses.

~~~text
Latency
   ^
   |                           /
   |                        __/
   |                    ___/
   |                ___/
   |______________/
   +----------------------------------> Offered RPS
                 saturation onset zone
~~~

Production targets should sit far enough below the knee point to handle bursts, failovers, GC pauses, cache misses, and maintenance.

### 16.1. Headroom Has No Single Universal Value

You can start with a 20–30% CPU headroom heuristic for some workloads, but do not treat it as a Tomcat standard. An I/O-bound workload can bottleneck while CPU is still idle. Use load testing and N-1 testing to find the real boundary.

## 17. Steady, Peak, and Degraded-Mode Targets

A useful capacity plan has three modes:

| Mode | What to test |
|---|---|
| Steady | Everyday workload; latency SLO, errors, stable cost |
| Peak/spike | Burst/campaign; no unbounded queue growth, tail within peak target |
| Degraded/N-1 | Node loss or slow dependency; business-critical operations still prioritized |

Reference example **for exercises only**:

~~~text
Steady: 400 RPS for 30 minutes
  p95 < 250ms; p99 < 700ms; errors < 0.5%

Peak: 700 RPS for 10 minutes
  p95 < 450ms; p99 < 1200ms; bounded errors

N-1: loss of 1/4 nodes
  Critical requests served per policy
  No unbounded queue growth
  Clear recovery time target
~~~

When one node in a 4-node cluster is removed, the remaining three nodes can receive roughly 4/3 of normal load per node if traffic is balanced, though sticky sessions/cache/DB can cause uneven distribution.

## 18. AccessLogValve and Processing Time in Tomcat

Tomcat provides `AccessLogValve` with these tokens:

| Token | Meaning | Unit |
|---|---|---|
| `%D` | Request processing time | **Microseconds** |
| `%T` | Request processing time | **Seconds** |
| `%F` | Time until response commit | **Milliseconds** |
| `%s` | HTTP status | Integer |
| `%b` | Response bytes excluding headers | Bytes |
| `%m` | HTTP method | Text |
| `%U` | URI path, without query string | Text |

Example Host fragment:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="perf_access."
       suffix=".log"
       rotatable="true"
       maxDays="7"
       pattern='%t "%m %U" %s %b %D' />
~~~

If the log records `%D=250000`, that means roughly **250 ms**, not 250,000 ms. `%F` measures only until response commit; for streaming/async, check full semantics.

Do not add `Authorization`, cookies, query strings containing tokens, or bodies to access logs just to measure performance. Feed sanitized records into a suitable histogram/metrics pipeline instead of computing p99 from a total processing-time counter.

## 19. JMX and Saturation Metrics

Tomcat exposes MBeans related to ThreadPool/GlobalRequestProcessor/Connector and configured JNDI datasources.

Common ObjectName examples:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Exact MBean names depend on runtime, protocol/Connector name, domain, and Executor. Inspect from a real node before building dashboards.

| Metric type | Example | Purpose |
|---|---|---|
| Gauge | `currentThreadsBusy`, `currentThreadCount` | Worker busyness |
| Gauge | Connection count, in-flight requests | Socket/request occupancy |
| Counter | Request count, error count | Throughput/errors |
| Histogram | HTTP request duration, DB borrow duration | p95/p99 |
| Gauge | JDBC active/idle/waiters | Pool saturation |
| JVM metrics | CPU, GC pause, heap, Metaspace | Compute/memory pressure |
| LB metrics | Pending, upstream latency, 502/504 | Queue before Tomcat |

With a shared Executor, busy thread metrics must be interpreted for the Executor actually processing requests.

### 19.1. Counters Do Not Produce p99

Total `processingTime` and `requestCount` can estimate the mean if metric and reset semantics match, but cannot yield p99. You need a histogram/distribution with enough bucket resolution around the SLO.

## 20. Open and Closed Load-Testing Models

| Model | How requests are generated | Benefits | Limitations |
|---|---|---|---|
| Closed | N virtual users; users typically wait for response before the next request | Tests journeys with sessions/think time | When server slows, arrival rate drops automatically |
| Open | Sets arrival rate independent of response duration | Tests capacity to handle arrival/peak RPS | Requires load generator with sufficient resources |
| Hybrid | Combines journey and arrival workloads | Closer to real workload | Harder to model/interpret |

### 20.1. Coordinated Omission

In a closed model, if Tomcat pauses for 5 seconds, waiting virtual users send no new requests for those 5 seconds. The tool records fewer slow requests than actually occur in production where real user arrivals continue.

This is a form of **coordinated omission**. When testing arrival-rate capacity, prefer an open model and track offered/achieved RPS, dropped arrivals, generator saturation, and client-observed duration.

That does not mean closed models are useless: they suit user journey testing, provided conclusions reflect the model used.

## 21. k6 constant-arrival-rate Example

k6 is a separate tool, not bundled with Tomcat. Use this example only against lab/staging systems you are authorized to load-test.

~~~javascript
import http from 'k6/http';
import { Rate } from 'k6/metrics';

const badOutcome = new Rate('bad_outcome');

export const options = {
  scenarios: {
    catalog: {
      executor: 'constant-arrival-rate',
      rate: 400,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 150,
      maxVUs: 500
    }
  },
  thresholds: {
    'http_req_duration{endpoint:catalog}': [
      'p(95)<250',
      'p(99)<700'
    ],
    bad_outcome: ['rate<0.005'],
    dropped_iterations: ['count==0']
  }
};

export default function () {
  const base = __ENV.BASE_URL;
  if (!base) {
    throw new Error('BASE_URL is required');
  }

  const response = http.get(base + '/catalog', {
    tags: { endpoint: 'catalog' },
    timeout: '5s'
  });

  badOutcome.add(response.status !== 200);
}
~~~

Run in an authorized test environment:

~~~bash
BASE_URL="https://staging.example.test" k6 run catalog.js
~~~

Explanation:

- `rate=400` targets **iterations started/second**, not guaranteed 400 completed successful RPS.
- `dropped_iterations` shows arrivals dropped because the tool could not keep up; also measure generator CPU/network.
- `preAllocatedVUs`/`maxVUs` are generator capacities, not Tomcat worker limits.
- `http_req_duration` covers sending, waiting, and receiving per the k6 metric; it excludes full DNS/connect/TLS time.
- `bad_outcome` checks HTTP status 200; complex business flows should add body/outcome validation.
- A 5-minute run is only a short example; soak/steady acceptance may need longer.

## 22. Designing a Load-Testing Campaign

A performance testing program should include:

1. **Smoke:** verify right endpoints, correctness, traces/metrics.
2. **Warm-up:** stabilize JVM JIT, pools, caches.
3. **Steady:** hold target offered RPS long enough.
4. **Ramp:** step up RPS to locate the knee-point region.
5. **Stress:** go past target under control, observe overload.
6. **Spike:** simulate bursts and recovery ability.
7. **Soak:** sustained load to detect connection/memory/thread leaks.
8. **N-1/failover:** remove a node or slow a dependency in the lab.
9. **Recovery:** reduce load, verify queues and latency return to baseline.

### 22.1. Safe Stop Conditions

Stop when errors/latency exceed approved hard limits, DB nears exhaustion, request queues grow unboundedly, disk/heap/GC/network hit dangerous thresholds, or the generator lacks capacity. You do not need to crash the server to prove a limit.

### 22.2. Keeping Comparison Conditions Stable

Record:

~~~text
Tomcat version / JDK / JVM options
WAR release ID, deploy mode, session strategy
Node CPU/RAM, zone, replicas, autoscaling
Connector/Executor settings
DB pool config and database dataset
Proxy routing and retry policy
Traffic mix, payload size, cache state
Generator location, version and open/closed model
Warm-up, test duration, offered RPS and expected result
Latency percentiles, errors, goodput and queue metrics
~~~

If test A has a warm cache and test B is cold, you cannot conclude that changing `maxThreads` caused the entire difference.

## 23. Reading the Capacity Curve and Setting Realistic Targets

**Hypothetical** table:

| Offered RPS | Goodput RPS | p95 | p99 | Errors | CPU | DB waiters |
|---:|---:|---:|---:|---:|---:|---:|
| 200 | 200 | 100 ms | 220 ms | 0% | 28% | 0 |
| 400 | 399 | 140 ms | 320 ms | 0.25% | 45% | 0 |
| 600 | 595 | 220 ms | 650 ms | 0.83% | 66% | 2 |
| 800 | 730 | 700 ms | 3,500 ms | 8.75% | 83% | 45 |
| 1,000 | 690 | 2,800 ms | 9,000 ms | 31% | 89% | 100 |

If acceptance requires errors below 0.5% and p99 below 700 ms, then 600 RPS **fails** even though p99 is still within target. 400 RPS passes in this test, yet still needs headroom and N-1 validation.

Do not pick the highest offered RPS just because the system survived it for a few minutes. Capacity must satisfy latency, goodput, errors, queue stability, and dependency budgets **simultaneously**.

## 24. Admission Control, Bounded Queues, and Backpressure

A well-behaved system knows when to reject or delay work instead of holding every request indefinitely.

Measures:

- Rate limits/429 per API contract.
- Controlled server overload 503.
- Per-dependency concurrency limiters/bulkheads.
- Bounded queues and rejection policies.
- Deadlines/timeouts including queue wait time.
- Retry budgets, exponential backoff, and jitter.
- Prioritizing critical operations.
- Protecting JDBC and HTTP client pools.

If the DB sustainably handles only 250 operations/s while Tomcat admits 1,000 operations/s, increasing threads and queues may simply spread timeouts wider. Rejecting excess traffic early helps keep the system recoverable.

**However:** 429/503 responses must still be counted according to SLO policy. Intentional load shedding does not permit stripping error responses from reports to make numbers look good.

## 25. Diagnosing CPU, I/O, GC, and Lock Contention

### 25.1. CPU-bound

Large serialization, compression, computation, or template rendering can drive CPU high. Adding threads may cause extra context switching without improving throughput. Use a CPU profiler, optimize algorithms, add caching, and scale compute where appropriate.

### 25.2. I/O-bound

Requests waiting on JDBC/HTTP dependencies often show high busy threads but low CPU. Inspect wait times, connection pools, and downstream latency rather than merely raising `maxThreads`.

### 25.3. GC/allocation-bound

p99 spikes can coincide with GC pauses or excessive allocation from JSON/logging/buffering. Check GC logs, heap pressure, allocation profiles, and memory limits; raising concurrency can worsen the situation.

### 25.4. Lock Contention

A shared `synchronized` lock or shared cache lock can serialize requests inside the application even while DB/CPU are unsaturated. Use thread dumps, profilers, and lock-wait metrics.

## 26. Comparing Direct Tomcat Tests with Tests Through an LB

~~~text
Client -> CDN/WAF -> Reverse proxy/LB -> Tomcat -> DB
~~~

| Test | Primary purpose | Limitation |
|---|---|---|
| Direct Tomcat in lab | Baseline code/container latency | Does not measure full edge/TLS |
| Through staging ingress | Proxy routing, queueing, HTTP/TLS behavior | May not match Internet users |
| From client region | End-to-end HTTP latency | Less root-cause detail |
| DB benchmark | Query throughput and connection limits | Excludes Servlet/auth/JSON |
| Full user journey | Business correctness/session/cookie | Requires extra telemetry to isolate bottlenecks |

If direct Tomcat reaches 900 RPS while via proxy it reaches only 650 RPS, inspect ingress workers, TLS, buffering, network, upstream connections, and retries; do not assume the Connector is the culprit.

## 27. Appropriate Dashboards and Alerts

| Group | Key metrics | Useful breakdown |
|---|---|---|
| Latency | p50/p95/p99 histograms | Route template, node, version |
| Traffic | Offered, completed, goodput | Ingress, endpoint |
| Errors | 5xx, timeouts, 429/503, business failures | Error category |
| Saturation | CPU/GC, busy threads, connections | Connector, node |
| Database | Borrow wait, active/idle/waiters | DataSource, DB |
| Queues | Depth, wait duration, rejects | Queue/bulkhead |
| Deployment | Ready replicas, version, rollback | Cluster/release |
| Test validity | Generator dropped arrivals, VU usage | Test run |

Do not use raw URLs, session IDs, user IDs, or tokens as metric labels. When per-request details are needed, use tracing/logs with redaction and restricted access.

Alerts should combine SLO burn rate, p99, error rate, pool waiters, queue growth, and readiness. High CPU alone is insufficient to conclude overload; a system can bottleneck on the DB at just 20% CPU.

## 28. Lab: Finding Capacity Under an SLO

**Objective:** determine the highest offered load meeting latency, error, goodput, and queue-stability criteria for a Tomcat 10.1 application in lab/staging.

### Step 1. Preparation

- Supported Tomcat 10.1 and JDK.
- WAR with `GET /catalog`, `GET /product/{id}`, and `POST /cart` using synthetic data.
- Test database with sufficient data, documented cache policy.
- Staging LB/ingress if production uses one.
- Metrics: request latency histograms, busy threads, CPU/GC, pool waiters, DB queries.
- Load generator supporting open arrival rates, run from an authorized network zone.

### Step 2. Lock the Acceptance Contract

~~~text
Load profile:
  GET /catalog       70%
  GET /product/{id}  25%
  POST /cart          5%

Steady phases:
  300, 400, 500, 600 RPS; 15 minutes each phase after warm-up

Acceptance:
  p95 < 250ms, p99 < 700ms
  unexpected outcomes < 0.5%
  no dropped arrivals
  goodput counted separately
  no unbounded queue growth
~~~

Illustrative numbers, not a universal standard. Measure endpoint groups separately so cheap GET traffic does not mask POST tail latency.

### Step 3. Measure Baseline

Record:

~~~text
Tomcat/JDK/WAR:
Node CPU/RAM/replica count:
Connector/Executor:
JDBC pool maxTotal:
DB max_connections:
Cache warm/cold:
Proxy/ingress:
Baseline throughput:
Mean/p50/p95/p99:
Error ratio:
~~~

### Step 4. Run Ramp and Steady

Step up phases while observing offered/achieved RPS, p50/p95/p99, errors, CPU, GC, busy threads, DB waiters, and queues. Verify the generator drops no arrivals. Stop early if safe thresholds are exceeded.

### Step 5. Verify Little’s Law

In a stable phase:

~~~text
Completed throughput: 400 RPS
Mean HTTP duration: 150 ms
Predicted mean in-flight = 400 × 0.15 = 60

Observed mean in-flight: 63
~~~

Discrepancies may arise from measurement boundaries, sampling, or traffic variance; do not compare predicted mean against **max** in-flight.

### Step 6. Inject a Dependency Bottleneck in the Lab

Reduce pool size or add delay in a fake lab dependency. Observe in-flight requests, busy threads, pool waiters, p99, and goodput. Do not run this against a shared production DB.

### Step 7. Test One Change at a Time

For example query optimization, caching, JDBC borrow timeout, concurrency limiter, Connector threads, or replica count. Compare runs with the same workload and verify p99 did not "improve" merely by rejecting more requests.

### Step 8. N-1 and Recovery

Drain one node in staging, continue steady load, measure tail/errors and pools. Restore the node, confirm queues drain, sessions/auth remain valid, and latency returns to baseline.

### Step 9. Report

| Phase | Offered RPS | Goodput RPS | p95 | p99 | Error % | In-flight avg/max | Busy threads | DB waiters | PASS? |
|---|---|---|---|---|---|---|---|---|---|
| Baseline | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Assess |
| 300 RPS | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Assess |
| 400 RPS | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Assess |
| 500 RPS | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Assess |
| 600 RPS | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Assess |
| N-1 | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Record measured | Assess |

Fill in only actual measurements. Attach version/config, timestamp, tool output, and charts so others can reproduce.

## 29. Production Checklist

### SLI/SLO

- [ ] Does the SLI define measurement boundary, endpoint, user/traffic population, and success contract?
- [ ] Do p50/p95/p99 have enough samples and appropriate histogram buckets?
- [ ] Is mean separated from percentiles when applying Little’s Law?
- [ ] Are timeouts, 5xx, 429/503, and business errors clearly accounted for?
- [ ] Are long-term SLOs distinguished from load-test acceptance criteria?
- [ ] Are error budgets and burn-rate alerts in place?

### Capacity and Tomcat

- [ ] Are offered, accepted, completed throughput, and goodput measured?
- [ ] Are sessions, users, sockets, busy threads, and in-flight distinguished?
- [ ] Are Connector `maxThreads`/`maxConnections`/`acceptCount` and shared Executor checked?
- [ ] Is it clear how synchronous/async work affects busy threads differently?
- [ ] Does the JDBC pool have a cluster-wide and replica-surge budget?
- [ ] Are timeouts, bounded queues, admission control, and retry budgets configured?
- [ ] Is there headroom for spikes, failovers, and cache misses?

### Testing

- [ ] Do tests run only on authorized systems with stop conditions?
- [ ] Are traffic mix/payloads/data/cache equivalent to production?
- [ ] Are warm-up, steady, ramp, spike, soak, and recovery included as needed?
- [ ] Is the proper open/closed model chosen with awareness of coordinated omission?
- [ ] Does the generator have sufficient capacity with no unintended dropped arrivals?
- [ ] Are comparisons made under identical hardware/JDK/WAR/DB config and duration?
- [ ] Have N-1, rolling deployment, and overload recovery been tested?
- [ ] Are rollback/canary plans and reproducible data reports prepared?

### Observability and Security

- [ ] Do dashboards cover latency, traffic, errors, and saturation?
- [ ] Are DB borrow wait, busy threads, CPU/GC, and queue metrics included?
- [ ] Are credentials, session IDs, tokens, or PII kept out of metric labels/logs?
- [ ] Can thread dumps/traces/GC metrics be used to isolate bottlenecks?
- [ ] Is only one tuning parameter changed per hypothesis with before/after measurements?

## 30. Expected Outcomes After This Lesson

After this lesson, learners should be able to:

1. Distinguish latency, throughput/goodput, concurrency, and saturation.
2. Write SLIs/SLOs with success semantics, percentiles, windows, and measurement scope.
3. Explain p95/p99 and why percentiles must not be summed or averaged.
4. Apply Little’s Law using throughput and **mean** duration of a stable system.
5. Distinguish HTTP in-flight, users/sessions, TCP connections, Servlet workers, and DB leases.
6. Explain Tomcat's `maxThreads`, `maxConnections`, `acceptCount`, and shared Executor.
7. Calculate cluster-wide JDBC connection budgets including rolling surges.
8. Identify CPU, JDBC, GC, lock, and queue bottlenecks via combined metrics.
9. Design open arrival-rate tests and understand coordinated omission.
10. Choose a capacity target meeting latency, errors, goodput, and stability simultaneously, with headroom and N-1.

**Conclusion:** A well-performing Tomcat system is not one that pushes maximum RPS regardless of consequences; it is one that serves enough valid operations on time, avoids unbounded queues, protects dependencies from collapse, and recovers under load and infrastructure shifts.

## References

- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): worker/connection limits, accept backlog, and timeouts.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): shared worker pools.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): AccessLogValve timing tokens.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX and runtime metrics.
- [Apache Tomcat 10.1 — JNDI DataSource Examples](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): JDBC pools and connection handling.
- [Apache Tomcat 10.1 — Tomcat JDBC Connection Pool](https://tomcat.apache.org/tomcat-10.1-doc/jdbc-pool.html): pool saturation and timeouts.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLIs/SLOs and error budgets.
- [Google SRE — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors, saturation.
- [Grafana k6 — Open and Closed Models](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/open-vs-closed/): arrival vs concurrent virtual users.
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): rate-controlled testing.
