# Ramp, Spike, and Soak Load Testing

When operating **Apache Tomcat** as a servlet container for Java web applications, performance cannot be judged from a single successful API call or a single-user speed check. Tomcat spans an HTTP Connector, worker threads, connection queues, JVM heap/GC, Servlets, sessions, JNDI DataSources, and downstream dependencies. Different traffic patterns bottleneck different components.

Three essential test shapes are:

- **Ramp / stress testing:** stepping load upward under control to locate degradation onset, capacity ceilings, and failure modes.
- **Spike testing:** verifying admission, limits, and recovery when traffic surges briefly and drops back down.
- **Soak / endurance testing:** holding steady load long enough to expose memory leaks, connection leaks, session churn, cache growth, and cumulative drift.

This lesson belongs to the **Performance** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, focusing on reproducible test design, well-defined metrics, and evidence-based operational decisions. **Generate load only against systems you manage and are authorized to test**, prioritizing staging environments isolated from production data and users.

## 1. What Questions Must Performance Testing Answer?

A useful test evaluates:

1. **Capacity:** how many requests or business transactions complete at required quality?
2. **Latency:** how do p95/p99 response times shift as load rises?
3. **Reliability:** how many operations succeed at both HTTP and business layers?
4. **Saturation:** which exhausts first—CPU, Tomcat threads, connection queues, JDBC pool, DB, or downstreams?
5. **Recovery:** once load drops, do latency, errors, heap, and connection counts return to baseline?
6. **Endurance:** over hours, do throughput or resources drift or leak?
7. **Deployment safety:** does a new WAR/JDK/Connector improve performance without breaking sessions or correctness?

A headline **10,000 RPS** means nothing if most requests error, hit an unrepresentative warm cache, or fail to complete business transactions.

### 1.1. Core Terminology

| Term | Meaning |
|---|---|
| VU (virtual user) | Simulated actor running a user workflow |
| Concurrent users | Active users/sessions simultaneously inside the test model |
| In-flight requests | HTTP requests started and not yet completed at an instant |
| RPS | HTTP requests/second; does not automatically equal transactions/second |
| Arrival rate | Rate at which operations/requests start independently of latency (when tool-supported) |
| Think time | Pause between user actions |
| Throughput | Requests or transactions completed per second |
| p95/p99 | 95%/99% of latency samples do not exceed the respective percentile |
| Saturation | Resource utilization approaching its limit |
| Error budget | Permitted failure margin under the SLO |

### 1.2. Distinguishing a Request from a Transaction

Example checkout flow:

~~~text
1. GET  /orders/catalog
2. GET  /orders/items/{id}
3. POST /orders/cart
4. POST /orders/checkout
5. GET  /orders/receipt/{id}
~~~

One **checkout business transaction** comprises five HTTP requests. Tracking RPS is necessary yet does not show how many checkouts completed. Measure both **business success rate** and **business transaction duration**.

## 2. End-to-End Tomcat Test Topology

~~~mermaid
flowchart LR
    LG["Load generator"]
    Proxy["Reverse proxy / LB"]
    TA["Tomcat A<br/>Connector + Servlet"]
    TB["Tomcat B<br/>Connector + Servlet"]
    PA["JNDI pool A"]
    PB["JNDI pool B"]
    DB[("Database")]
    Ext["Cache / External APIs"]
    Obs["Metrics / Logs / Traces"]

    LG -->|"HTTPS"| Proxy
    Proxy --> TA
    Proxy --> TB
    TA --> PA
    TB --> PB
    PA --> DB
    PB --> DB
    TA --> Ext
    TB --> Ext
    TA --> Obs
    TB --> Obs
    Proxy --> Obs
    DB --> Obs
~~~

| Layer | Bottleneck | Signals |
|---|---|---|
| Load generator | Cannot emit target load; out of CPU/bandwidth/sockets | Actual RPS misses target, dropped iterations |
| Proxy | Upstream caps, TLS/connections, timeouts | 502/503/504, upstream timings |
| Tomcat Connector | Busy threads, `maxConnections`, accept queue | Backlogs, tail latency, resets/timeouts |
| Servlet/application | Lock contention, blocking, code bugs | Thread dumps, route latency, 5xx |
| JVM | CPU, heap, GC pauses | GC logs, post-GC heap, CPU |
| JNDI pool | Borrow waits, pool exhaustion | Active near max, idle 0, waiters |
| Database | Lock waits, slow SQL, max connections | Query/transaction latency, lock metrics |
| Session/cache | Bloated sessions, cache misses/replication | Heap, hit ratios, active sessions |
| External service | Quotas, rate limits, retry storms | Downstream timeouts, 429/5xx |

Client-side throughput is only the final output. To see why throughput plateaued, inspect telemetry across every layer shaping that limit.

## 3. Load, Ramp, Stress, Spike, and Soak Differ

~~~mermaid
flowchart TD
    T["Performance testing"]
    Baseline["Baseline<br/>low, steady load"]
    Load["Load<br/>expected load"]
    Ramp["Ramp / Stress<br/>stepped increases"]
    Spike["Spike<br/>sharp surge and drop"]
    Soak["Soak<br/>long sustained hold"]

    T --> Baseline
    T --> Load
    T --> Ramp
    T --> Spike
    T --> Soak
~~~

| Type | Load profile | Primary question |
|---|---|---|
| Baseline | Low and steady | How fast is the system under normal light load? |
| Load | Expected target | Are SLOs met at normal and expected peak load? |
| Ramp/stress | Stepped toward and past limits | Where are capacity and degradation onset? |
| Spike | Sudden rise then drop | Can it absorb bursts and recover? |
| Soak | Held steady for hours | Are there leaks or gradual slowdowns? |

Ramp, spike, and soak tests should share **the same application behavior and metrics**, varying only load shape, duration, and stop criteria—not running one generic script and merely renaming the report.

## 4. Closed Model vs. Open Model

### 4.1. Closed Model: Each VU Waits for a Response Before Continuing

~~~text
Virtual user:
  request -> wait for response -> think time -> next request
~~~

When the server slows down, each VU finishes fewer iterations, so RPS drops automatically. This suits a bounded population of interactive human users waiting for screens.

k6's `ramping-vus` is a closed-model executor.

### 4.2. Open Model: Arrivals Keep Coming on Schedule

~~~text
Time:       0s    1s    2s    3s
Arrivals:  200   200   200   200 iterations/s
~~~

Even when latency climbs, the generator keeps starting iterations on schedule, provided it has enough resources.

k6's `constant-arrival-rate` and `ramping-arrival-rate` implement this model.

### 4.3. Why Model Choice Changes Conclusions

Suppose responses take 100 ms at low load yet jump to 2 seconds under contention. With 100 waiting VUs, VUs emit fewer requests per second; observed throughput drops simply because the script stopped sending.

In an arrival-rate test, incoming load sticks to schedule, exposing queueing, saturation, timeouts, and shedding.

### 4.4. Coordinated Omission and Dropped Iterations

**Coordinated omission** is measurement bias occurring when a slow server causes the generator to pause sending requests, omitting periods when real users would still be arriving and queueing.

Open models mitigate this bias, yet still require tracking:

- Target vs. actual arrival rate.
- `dropped_iterations`.
- Generator CPU, network, and available VUs.
- Response times and timeouts of failed requests too.
- Whether unstarted iterations are reflected in outcomes.

Never claim "we tested 500 RPS" simply because the script said `target=500`.

## 5. Concurrency, Throughput, and Latency

An intuitive relationship in stable systems is **Little's Law**:

\[
L = \lambda W
\]

Where:

- \(L\): average requests present inside the measured system boundary.
- \(\lambda\): average throughput in requests/second.
- \(W\): average residence time of a request within that boundary.

Hypothetical example: 200 requests/second with 0.25 s residence time corresponds to ~50 average concurrent requests in a stable system.

**Never apply this naively during fast ramps, spikes, uncounted timeouts, or mismatched metric boundaries.** VU count does not equal in-flight HTTP requests either, because VUs spend time in think time.

### 5.1. When Overload Starts

~~~text
Arrivals rise
  -> Queues lengthen
  -> Wait times climb
  -> p95/p99 climbs
  -> Timeouts/retries climb
  -> Completed throughput stalls or falls
~~~

Capacity is not simply 100% CPU. JDBC pools, DB locks, or downstream rate limits often cap the system long before CPU saturates.

## 6. Designing a Production-Representative Workload

The same 1,000 RPS stresses the system differently depending on endpoint mix.

| Action | Illustrative share | Key dependency |
|---|---:|---|
| GET catalog | 50% | Cache/DB read |
| GET item details | 25% | DB/cache, JSON serialization |
| GET cart | 15% | Session, DB |
| POST checkout | 8% | Transaction, payment sandbox |
| GET order status | 2% | DB, auth |

These shares are examples only. In real projects, derive mixes from anonymized logs and user journeys, factoring in peak hours, geography, and account types.

### 6.1. Test Data Must Be Diverse

- Multiple product/order IDs—avoid 100% cache hits.
- Varied response sizes and authorization levels.
- Valid sessions or tokens.
- Realistic cache-hit vs. cache-miss ratios.
- Representative request payload sizes.
- Intentional validation/error edge cases.
- Real DB reads/writes where the app performs them.

Repeatedly GETting one URL never exercises checkout locks, permissions, or session behavior.

### 6.2. Isolate Data and Side Effects

Never generate real production transactions or use real payment cards or customer PII. Use staging, payment sandboxes, test tenants, synthetic data, idempotency keys, and cleanup scripts.

If an external dependency is out of load-test scope, mock it or cap traffic reaching it.

### 6.3. Model User Authentication Accurately

If the app uses `HttpSession`, maintain `JSESSIONID` cookies properly rather than spawning a fresh session on every request. With bearer tokens, ensure test tokens stay valid with proper permissions.

Never extrapolate capacity for an authenticated, transactional app from an unauthenticated public endpoint.

## 7. Defining SLOs and Stop Conditions Before Testing

Example pre-defined acceptance criteria:

| Category | Evaluation criterion |
|---|---|
| HTTP success | 5xx errors within error budget |
| Business success | Checkout or core operations succeed |
| Latency | Per-route p95/p99 within targets |
| Throughput | Actual meets target with negligible missed arrivals |
| JDBC | Borrow waits/timeouts within limits |
| JVM/Connector | No sustained dangerous saturation |
| Recovery | Metrics return to baseline after load drops |
| Endurance | No abnormal memory/connection/session drift |

Thresholds must come from service requirements—there is no universal p95 or error rate for every webapp.

### 7.1. Abort / Kill Switch

Assign clear ownership and emergency stop procedures. Abort if data integrity breaks, DB impacts sibling services, errors/timeouts breach safety caps, JVM/DB risks crashing, or the generator exceeds rate limits.

If special authorization grants a production test, enforce a fixed window, dedicated on-call owner, abort authority, and data protection guards.

## 8. Environment Setup and Baseline

Before running:

1. Record Tomcat version, Java/JDK, WAR checksum, and release ID.
2. Record Connector protocol, `maxThreads`, `maxConnections`, `acceptCount`, keep-alive.
3. Record JVM heap settings, GC, container CPU/memory limits.
4. Record JNDI pool factory, max size, borrow timeout.
5. Record DB version, dataset, indexes/schema, and key query plans.
6. Record LB/proxy routing, TLS termination, timeouts, session affinity.
7. Record Tomcat node count; prohibit unplanned scaling changes.
8. Warm up JIT, connection pools, and caches consistently.
9. Enable synchronized-timestamp metrics/logs/traces.
10. Run a baseline and confirm generator health.

### 8.1. Warm-up and Cold-Start

JVM classloading, JIT compilation, lazy Servlet init, DB pools, and caches slow initial requests. Separate:

- **Cold-start testing:** evaluates traffic hitting right after deploy/startup.
- **Warm steady-state testing:** evaluates steady capacity once warmed up.

Do not ignore cold-start latency if rolling deployments send live traffic to fresh pods immediately.

### 8.2. Control Variables

Never change JDK, heap, WAR, proxy rules, and DB pools at once when isolating the effect of `maxThreads`. Archive configs and test datasets alongside results for repeatability.

## 9. Choosing a Load Generator

| Tool | Strength | Caveat |
|---|---|---|
| k6 | JavaScript scenarios, `ramping-vus`, `arrival-rate` | Must understand executors and generator capacity |
| Apache JMeter | Rich Test Plans / Thread Groups | Standard Thread Groups are not arrival-rate generators |
| Gatling | Code-based scenarios and injection profiles | Separate workload model from real app logic |
| Vegeta/HTTP tools | Simple fixed-rate HTTP testing | Weak for multi-step user journeys |
| Browser RUM | Real user experience | Cannot replace controlled capacity tests |

Examples below use **k6** for concreteness; any equivalent tool works.

### 9.1. The Load Generator Can Also Bottleneck

Monitor generator CPU, RAM, sockets, network, `dropped_iterations`, actual vs. target RPS, TLS/DNS errors, and script overhead.

If the generator falls short of target rate, never claim Tomcat maxed out there.

## 10. Request Template and Response Validation in k6

Staging catalog-read snippet:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';
const TOKEN = __ENV.TEST_TOKEN || '';

export default function () {
  const params = {
    headers: {
      Accept: 'application/json',
      ...(TOKEN ? { Authorization: 'Bearer ' + TOKEN } : {}),
    },
    tags: { endpoint: 'catalog' },
    timeout: '10s',
  };

  const res = http.get(BASE + '/api/catalog?category=books', params);

  check(res, {
    'catalog status 200': (r) => r.status === 200,
    'catalog JSON': (r) =>
      (r.headers['Content-Type'] || '').includes('application/json'),
  });

  sleep(1);
}
~~~

This is a simple learning snippet, not a full business workflow. Real tests add route mix, cache misses, cookies/sessions, POST/PUT writes, data setup/cleanup, and business outcome checks.

### 10.1. Separating HTTP Errors from Check Failures

k6 tracks **checks** separately. A failed check **does not turn an HTTP 200 into `http_req_failed`**. Measure `http_req_failed`, check pass rate, and business success together.

If a test expects HTTP 4xx on validation cases, define expected statuses explicitly so validation cases aren't miscounted as server outages.

## 11. Ramp Testing: Designing Load Steps

A **ramp test** steps load upward under control to pinpoint degradation onset and capacity limits, rather than chasing a single peak RPS number.

~~~text
Traffic
  ^
  |                     _________ 120% expected load
  |             _______|
  |     _______| 100% expected load
  |____| 50%
  +--------------------------------> Time
    Warm  Step1 Step2 Step3 Recovery
~~~

Define upfront:

- Baseline, normal, and expected peak loads from telemetry.
- VU or arrival-rate steps and hold duration per step.
- Warm-up and recovery phases.
- Constant workload mix, think time, and session behavior across steps.
- Per-step metrics for SLOs and bottleneck detection.
- Safety limits, abort conditions, and who holds stop authority.
- Post-test synthetic data cleanup.

### 11.1. Why Hold Each Step Steady?

Ramping continuously every few seconds gives queues, GC, JDBC pools, and DB locks too little time to settle into steady state—missing throughput plateaus or confusing JIT warm-up with saturation.

Size step durations to request latency, transaction length, GC cycles, and autoscaling windows rather than assuming a tiny hold suffices for all apps.

### 11.2. Capacity Is Defined by Quality

If an app pushes 500 RPS while p95 breaks SLO and 5xx climbs, 500 RPS is not valid operating capacity.

**Operational capacity** is the highest sustained load meeting all defined quality and safety criteria.

### 11.3. Stress Testing Beyond Expected Peak

Push past expected peak only in staging or approved environments with rate caps and abort switches. You rarely need to crash Tomcat to prove where its useful capacity ends.

## 12. k6 `ramping-vus` Example (Closed Model)

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    ramp_users: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '2m', target: 20 },
        { duration: '4m', target: 20 },
        { duration: '2m', target: 50 },
        { duration: '5m', target: 50 },
        { duration: '2m', target: 80 },
        { duration: '5m', target: 80 },
        { duration: '2m', target: 0 },
      ],
      gracefulRampDown: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
    checks: ['rate>0.99'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const r = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
    tags: { endpoint: 'catalog' },
  });

  check(r, { 'catalog HTTP 200': (res) => res.status === 200 });
  sleep(1);
}
~~~

VU counts, durations, and thresholds here **are not real SLOs** and belong in staging only.

### 12.1. Reading the Config

- `startVUs` starts at 0, ramping and holding 20/50/80 VUs in sequence.
- `gracefulRampDown` gives active iterations time to finish before cutting VUs.
- `http_req_failed` tracks errors per k6's expected-response policy.
- `checks` tracks assertion pass rates.
- `sleep(1)` models closed-loop think time.

### 12.2. VUs Do Not Equal Concurrent HTTP Requests

VUs spend time sleeping, parsing JSON, or executing multi-step logic. 80 VUs never means 80 simultaneous HTTP requests, let alone 80 Tomcat threads.

Measure **actual RPS, in-flight requests, and response latency**.

## 13. `ramping-arrival-rate` Example (Open Model)

To hold scheduled arrival pacing even when the server slows down:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    ramp_arrivals: {
      executor: 'ramping-arrival-rate',
      startRate: 10,
      timeUnit: '1s',
      preAllocatedVUs: 80,
      maxVUs: 300,
      stages: [
        { duration: '3m', target: 30 },
        { duration: '4m', target: 30 },
        { duration: '3m', target: 60 },
        { duration: '4m', target: 60 },
        { duration: '3m', target: 90 },
        { duration: '4m', target: 90 },
        { duration: '3m', target: 0 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
    dropped_iterations: ['count<1'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const r = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
    tags: { endpoint: 'catalog' },
  });

  check(r, { 'catalog HTTP 200': (res) => res.status === 200 });
}
~~~

Each iteration executes one HTTP GET, so iterations/second closely track started GETs while the generator keeps pace. When an iteration sends multiple HTTP calls, arrival rate tracks **started journeys**, not raw RPS.

### 13.1. `preAllocatedVUs` and `maxVUs`

- **`preAllocatedVUs`**: VUs reserved upfront to launch scheduled iterations.
- **`maxVUs`**: ceiling of VUs k6 can spin up as latency rises.
- Insufficient generator VUs/capacity shows up as **`dropped_iterations`**.
- A run passing other thresholds while dropping many iterations failed to deliver the planned load.
- Raising generator VUs never increases Tomcat capacity; it only preserves the scheduled arrival rate.

### 13.2. Should You Add `sleep` in an Open Model?

Open models already govern iteration start pacing. Adding `sleep(1)` inside each iteration keeps VUs occupied longer and demands a higher `maxVUs`. Think times inside multi-step user journeys are fine, provided you remember the arrival rate counts **initiated journeys**, not individual HTTP requests.

## 14. Analyzing Ramp Results and the Knee Point

**Simulated staging** dataset:

| Target arrivals/s | Actual completed req/s | p95 | HTTP 5xx | JDBC borrow wait p95 |
|---:|---:|---:|---:|---:|
| 30 | 30 | 120 ms | 0% | 3 ms |
| 60 | 60 | 180 ms | 0% | 8 ms |
| 90 | 89 | 430 ms | 0.1% | 40 ms |
| 120 | 110 | 1,200 ms | 2.3% | 400 ms |
| 150 | 112 | 3,000 ms | 8% | 1,100 ms |

This table is simulated, not measured from a live Tomcat server.

### 14.1. Interpreting the Data

- Completed throughput barely grows between targets 120 and 150.
- Latency and errors jump sharply, showing the safe operating region was crossed.
- Rising JDBC wait points to DB pool or DB bottlenecks.
- Tomcat CPU may stay low while threads wait on connections.
- If actual arrivals fall below target, inspect `dropped_iterations` and generator capacity.

Never raise `maxThreads` before checking thread dumps, JDBC metrics, and DB wait states.

### 14.2. Knee Point Is Not Crash Threshold

An app can stay alive without crashing long after p95 breaches SLOs at a lower load. Operational capacity comes from **quality gates**, not survival of the JVM.

### 14.3. Record Per Step and Per Node

~~~text
timestamp, target_arrivals, actual_arrivals, completions
p50, p95, p99, errors, business_success
Tomcat busy_threads/maxThreads
JDBC active/max, idle, waiters
JVM CPU, post_GC_heap, GC_pause
DB query_latency, lock_waits
Proxy upstream_errors, response_time
~~~

In a two-node Tomcat cluster, one node can saturate early due to session affinity or uneven pool configs; cluster-wide averages hide single-node saturation.

## 15. Spike Testing: Purpose and Goals

**Spike tests** surge arrival rates sharply for a brief period and drop back down, simulating flash sales, marketing campaigns, post-outage reconnect waves, or cache stampedes.

~~~text
Traffic
  ^
  |           __________
  |          |          |
  |__________|          |____________
  +------------------------------------> Time
     baseline    peak       recovery
~~~

### 15.1. What to Observe

- Can the proxy open/maintain upstream connections quickly enough?
- Do Tomcat `maxThreads`, `maxConnections`, or `acceptCount` queue or reset connections?
- How long does the JDBC pool stay exhausted?
- Are CPU/GC spikes brief or prolonged pauses?
- Do rate limiting and backpressure trigger intentionally and show up in metrics?
- After the spike, do latency, errors, and queues return to baseline?
- Do client/proxy retries extend the incident after the spike ends?

### 15.2. Never Turn a Spike Test into an Uncontrolled Flood

Base spike amplitudes on forecasts, incident history, and approved scope. Maintain rate caps, abort switches, fixed windows, isolation, and on-call coverage. Never blast spikes at third-party services or unapproved production targets.

### 15.3. Recovery Phase Is Mandatory

After traffic drops, backlogs, DB locks, GC, and retries can linger. Ending a spike test right at peak never proves the system actually **recovered**.

## 16. k6 Spike Example with `ramping-arrival-rate`

Illustrative **open-model** script jumping quickly from baseline to peak, holding briefly, and dropping back:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    sudden_traffic: {
      executor: 'ramping-arrival-rate',
      startRate: 15,
      timeUnit: '1s',
      preAllocatedVUs: 100,
      maxVUs: 400,
      stages: [
        { duration: '2m', target: 15 },
        { duration: '10s', target: 100 },
        { duration: '90s', target: 100 },
        { duration: '10s', target: 15 },
        { duration: '5m', target: 15 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<1200'],
    dropped_iterations: ['count<1'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const res = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
  });

  check(res, { 'HTTP 200': (r) => r.status === 200 });
}
~~~

**15 → 100 iterations/s** and the latency/error thresholds are learning numbers only. Choose real spike levels from traffic forecasts, resource budgets, and test authorization.

### 16.1. How Fast Is "Instant"?

A 10-second stage ramps target rate across 10 seconds. For near-instant jumps, configure timelines/executors accordingly and preallocate enough VUs in the generator.

Always report the **actual delivered load curve**, rather than just calling a script a spike.

### 16.2. Whole-Test Percentiles Hide Peak Pain

A long recovery window makes overall p95 look clean even when the 90-second spike was disastrous. Tag phases or slice windows separately:

- Baseline.
- Transition.
- Peak.
- Recovery.

Likewise, low overall 5xx can conceal 100% failure during a brief spike.

### 16.3. `429`/`503` Can Reflect Intentional Protection

Controlled load shedding emits `429` or `503` beyond capacity. Track shed counts, `Retry-After` behavior, and post-spike recovery.

**Never strip shed responses from user-experience stats** to inflate success rates. Agree on acceptable shedding bounds per SLO.

## 17. Measuring Post-Spike Recovery

Timeline:

~~~text
T0 baseline -> steady p95/errors
T1 spike climbs -> queues/threads/DB pool climb
T2 peak -> actual throughput, 5xx/429, timeouts
T3 load drops -> do backlogs start shrinking?
T4 recovery -> do p95/errors/threads/borrow waits return to baseline?
~~~

Measure **recovery time**: how long after load returns to baseline before quality metrics and backlogs settle back into acceptable bands.

| Metric | During spike | During recovery |
|---|---|---|
| HTTP p95/p99 | May climb | Returns within budget |
| Errors/timeouts | May climb | Drops with load |
| Tomcat busy threads | Surges quickly | Does not remain stuck |
| JDBC active/waiters | Climbs sharply | Waiters clear |
| DB lock waits | May climb | No lingering queues |
| Heap/GC | May peak | Post-GC baseline does not drift |
| Sessions created | May rise with logins | No unbounded session growth |

### 17.1. Retry Storms Prolong Spikes

After timeouts, concurrent client retries create secondary surges even after organic traffic fades. If proxies retry too, Tomcat receives multiples of the original business demand.

Use backoff with jitter, idempotency keys for writes, and circuit breakers/rate limits. Never blindly retry side-effecting POSTs.

### 17.2. Autoscaling Is Not Magic

If spinning up a Tomcat node takes minutes (container boot, cache warm-up, readiness), a 20-second spike ends before new nodes help. Keep headroom, bounded queues/backpressure, and realistic scaling policies.

Fixed-node tests and autoscaling tests measure different things; always document node counts over time.

## 18. Soak / Endurance Testing

**Soak tests** hold realistic traffic long enough for slow, cumulative bugs to surface.

~~~text
Traffic
  ^
  |       ____________________________________
  |______|                                    |______
  +-----------------------------------------------> Time
       warm-up        hours of steady load      recovery
~~~

Pick an **operationally meaningful yet non-saturated** load level to detect leaks and drift under normal operation. To soak near peak, run a separate test with tighter resource monitoring and abort rules.

### 18.1. What Soak Tests Uncover

- Post-GC heap creeping up over hours.
- `HttpSession` or caches retaining uncollected objects.
- JDBC Connections borrowed and never closed.
- Thread or scheduled-job leaks.
- Gradually rising file descriptors/sockets.
- Connection pools failing to recover after DB restarts or idle timeouts.
- Log files or DB transaction logs filling disks.
- Queries slowing down as datasets grow.
- Periodic latency spikes from cache eviction or GC cycles.
- Periodic background jobs colliding with steady traffic.
- Classloader leaks when tests include redeploys.

### 18.2. Workloads Need Realistic Cycles

Hitting one hot cached GET endpoint forever misses transactions, session expiry, and cleanup paths.

Include controlled proportions of login/logout, CRUD on synthetic data, cache invalidation, background jobs, token refreshes, timeouts, scheduled maintenance, and cleanup.

### 18.3. Keep Data Growth Within Storage Budgets

A multi-hour soak can insert millions of rows, events, and log lines. Configure data cleanup, quotas, log rotation/retention, and dataset resets so the test itself does not fill the DB or disk.

## 19. k6 Soak Example with `constant-arrival-rate`

Staging example holding **20 iterations/second for 4 hours** on a read endpoint to illustrate syntax:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    endurance: {
      executor: 'constant-arrival-rate',
      rate: 20,
      timeUnit: '1s',
      duration: '4h',
      preAllocatedVUs: 80,
      maxVUs: 250,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
    dropped_iterations: ['count<1'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const res = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
    tags: { endpoint: 'catalog' },
  });

  check(res, { 'catalog HTTP 200': (r) => r.status === 200 });
}
~~~

This is an **executor template only**, not a full business mix. Swap the `default` function for scenarios covering sessions, DB writes, and cleanup as needed. Since one iteration can send multiple HTTP requests, never read `rate` directly as RPS without measuring actual requests.

### 19.1. Add Warm-Up and Recovery

Before the 4-hour soak, warm caches/JIT/pools consistently. Afterward, stop load and verify:

- Any JDBC connections remain borrowed?
- HTTP worker threads return to baseline?
- Post-GC heap stays steady rather than drifting upward?
- HTTP session count settles cleanly as timeouts fire?
- Background jobs/schedulers release resources?

A test with 100% HTTP 200s during execution while heap/threads grow unboundedly **still FAILS**.

### 19.2. Generator Overhead and Monitoring

Even the load generator can leak memory, logs, or sockets over 4 hours. Monitor it independently to distinguish script bugs from Tomcat bugs.

## 20. Soak Analysis: Spotting Resource Drift

Compare identical load slices from start, middle, and end:

| Metric | Healthy sign | Investigate further |
|---|---|---|
| Per-route p95 | Steady | Climbs steadily |
| Post-GC heap | Oscillates around flat baseline | Baseline slopes upward over time |
| JDBC active | Returns to baseline between requests | Creeps up and never resets |
| JDBC waiters | Near 0 without saturation | Rises under constant load |
| Thread count | Steady near expected | Climbs from leaked tasks/threads |
| FDs/sockets | Flat in normal band | Climbs toward OS limit |
| DB query latency | Steady | Slows from locks or table growth |
| Business success | Steady | Rising failures/retries |
| Log/storage usage | Matches budget | Unexpected disk/DB exhaustion |

### 20.1. High Heap Alone Does Not Prove a Memory Leak

The JVM can expand heap and later reclaim it on GC. Watch **post-GC** heap, live set, and allocation rates alongside session/cache metrics.

Production heap dumps can hold PII/credentials; capture, store, and share them strictly under approved security procedures.

### 20.2. Idle DB Connections Are Not Automatically a JDBC Leak

Connection pools intentionally hold idle physical connections for reuse. Seeing idle sessions on the DB does not prove Java forgot `Connection.close()`.

Suspect a leak when **borrowed/active** pool counts rise without dropping back to baseline, idle drops, borrow waiters/timeouts climb, and code paths lack cleanup.

### 20.3. Normal Periodic Cycles

GC, session expiry, cache eviction, cron jobs, DB maintenance, and token refreshes create normal "sawtooth" patterns.

Separate **periodic oscillations** from secular drift across multiple cycles using event annotations.

## 21. Tomcat Connector: Reading Limits and Queues Properly

Key Connector attributes during load testing:

| Attribute | General meaning |
|---|---|
| `maxThreads` | Caps Connector request-processing threads when no shared Executor is used |
| `maxConnections` | Caps connections accepted and managed by the Connector per implementation |
| `acceptCount` | Incoming connection backlog once limits hit; not an infinite app HTTP queue |
| `connectionTimeout` | Wait timeout for request/connection reads per HTTP Connector and version |
| `keepAliveTimeout` | Wait timeout for the next request on a keep-alive connection |
| `maxKeepAliveRequests` | Requests allowed on one keep-alive connection per config |
| `Executor` | Shared thread pool changing where `maxThreads` is configured/enforced |

Never treat **`maxConnections`**, **`maxThreads`**, and **`acceptCount`** as sharing the same unit. One keep-alive TCP connection serves multiple HTTP requests sequentially; HTTP/2 multiplexes streams per protocol and config.

### 21.1. Connector Example Is Not a Universal Tuning Recipe

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

These numbers illustrate attribute roles inside an HTTP NIO Connector, not defaults for every environment. When using a shared Executor, check thread caps on the Executor.

### 21.2. When `maxThreads` Is Exhausted

If busy threads near max while CPU stays low:

- Do thread dumps show many `WAITING` on the JDBC pool?
- Are external HTTP calls waiting on timeouts?
- Is there `synchronized` lock contention?
- Are streaming or Servlet async requests incomplete?
- Is an unmonitored task queue filling?

Raising `maxThreads` can simply shove load into the DB and worsen matters. Fix wait points and shorten thread hold times first.

### 21.3. Backlogs and Connection Refusals

When socket/connection handling saturates, clients see connect timeouts, resets, or proxy upstream errors. Inspect proxy error logs, Tomcat Connector metrics, and OS network counters.

A client error may never reach a Servlet; if Tomcat access logs lack the request, inspect proxies, Connectors, and networks instead of searching controller exceptions.

## 22. JVM, GC, and Heap During Ramp, Spike, and Soak

Tomcat runs on the JVM. What looks like "slow Tomcat" is often CPU saturation, allocation pressure, or GC pauses.

### 22.1. Metrics to Observe

- JVM heap used/committed/max.
- Post-GC heap baseline.
- Allocation rate where instrumented.
- Young/old GC frequency and pause durations.
- Process/container CPU vs. quota.
- Thread states and blocked/waiting counts.
- Native memory and direct buffers when using NIO/TLS.
- Class counts and classloader unloading during redeploys.

Never watch **max heap** alone; containers whose memory limit sits below heap + metaspace + direct buffers + thread stacks hit OOMKill even before Java heap reaches `-Xmx`.

### 22.2. When Ramps Trigger GC Pauses

If p99 spikes alongside GC pauses, check:

1. Does the traffic mix allocate unusually large objects?
2. Did JSON serialization or response sizes grow?
3. Do sessions retain oversized objects?
4. Do heap/GC settings fit container memory limits?
5. Did allocations surge from cache misses or excessive exception/log formatting?
6. Do GC pauses actually align with latency spikes?

Never swap GC collectors or bump heap blindly upon seeing a single normal GC event. Correlate timestamps, load profiles, and metrics.

### 22.3. Soak Tests and Memory Leaks

If post-GC heap climbs steadily under constant load, inspect:

- Uncleaned `HttpSession` attributes.
- Static maps/caches lacking eviction.
- `ThreadLocal` retaining objects.
- Unregistered async tasks or listeners.
- Retained classloaders across redeploys.
- Growing log or tracing buffers.

Analyze object retention via authorized heap dumps; never declare a leak from RSS growth alone, since JVMs may keep committed memory without immediately returning it to the OS.

### 22.4. Virtual Threads Do Not Remove Every Bottleneck

Supporting Java/Tomcat versions with virtual-thread Executors ease platform-thread pressure on compatible blocking workloads. Still, virtual threads **do not expand database capacity**, nor cure pool exhaustion or lock contention. Re-test throughput and downstream connection bounds.

Never assume every Tomcat version enables virtual threads by default on Connectors/Executors.

## 23. JNDI DataSource in Performance Tests

An app can sit at 40% CPU while timing out in **`DataSource.getConnection()`** waiting on the pool.

Key metrics:

| Metric | Meaning |
|---|---|
| Active/borrowed | Connections currently checked out by the app |
| Idle | Connections ready in the pool |
| Pool max | Total/active cap per factory |
| Borrow wait | Time waiting to acquire a connection |
| Borrow timeouts | Failed to borrow within timeout |
| SQL latency | Time spent executing DB queries |
| Transaction duration | Time holding a transaction |
| DB locks | Lock contention inside the database |

Tomcat DBCP 2 uses **`maxTotal`/`maxWaitMillis`**, while Tomcat JDBC Pool uses **`maxActive`/`maxWait`**. Verify factory, metrics, and units for your version.

### 23.1. Do Not Raise `maxTotal` Unboundedly

Suppose 4 Tomcat nodes each cap pools at 40 connections: nominal total is 160 before counting other apps and admin connections.

Bumping each node to 100 can throw 400 connections at the DB, worsening lock contention, memory, and context switching.

Size pools against throughput, transaction length, and DB capacity, verifying end-to-end instead of editing one number.

### 23.2. Distinguishing Leaks from Slow Queries

- **Leak:** active fails to return to baseline after requests finish, climbing across soak.
- **Slow query:** active climbs while SQL runs, dropping once queries complete.
- **Long transaction:** active stays high; DB may show `idle in transaction`.
- **Traffic spike:** active surges yet recovers cleanly once load drops.

Use controlled borrow-stack logging, thread dumps, DB wait states, and traces to find causes. Never set aggressive abandoned-connection timeouts just to "pass" a stress test, as that can kill valid running transactions.

## 24. Sessions, Caching, and Load Balancing

Testing only unauthenticated cookie-free endpoints skips major costs of stateful web apps.

### 24.1. Session Workload Patterns

- Returning users reusing the same `HttpSession`.
- Concurrent new users creating sessions simultaneously.
- Session timeouts/expirations during soak runs.
- Logouts and re-authentication.
- Clients failing over across nodes behind an LB.
- Session persistence/replication where enabled.
- WebSocket reconnects after proxy/node restarts where used.

**`HttpSession` count does not directly equal user count**, and `JSESSIONID` is a session token—keep raw session IDs out of logs and metrics.

### 24.2. Sticky Sessions

When local sessions stay in Tomcat A, requests landing on Tomcat B lose state—triggering 401s, login redirects, or session-creation spikes that masquerade as performance bugs.

Test the real topology:

- Is stickiness/affinity enabled?
- Does the LB honor `jvmRoute` or its configured stickiness mechanism?
- If node A dies, can users continue seamlessly on node B?
- Does session replication/shared store handle peak write rates?
- Are cookie `Path`/`Domain`/`Secure`/`SameSite` attributes preserved through the proxy?

### 24.3. Session Replication Has Cost

Frequent session attribute writes generate serialization and network replication traffic, raising CPU and network overhead. Match test session-write ratios to production.

Never disable replication in staging and extrapolate results to a replicated production cluster.

### 24.4. Caching and Data State

Warm-cache numbers can vastly outperform cold-cache numbers. Test distinct scenarios explicitly:

- Warm-cache steady state.
- Cold cache right after deploy.
- Cache stampede on simultaneous expiry.
- Cache invalidation and data updates.
- Distributed cache latency/evictions.

Never blend all of these into one unannotated RPS figure.

## 25. Databases and Dependencies Under Rising Load

With databases or external APIs, response time spans multiple hops.

~~~mermaid
sequenceDiagram
    participant Client as Load generator
    participant Proxy as Reverse proxy
    participant Tomcat as Tomcat Servlet
    participant Pool as JDBC Pool
    participant DB as Database

    Client->>Proxy: HTTP request
    Proxy->>Tomcat: Forward
    Tomcat->>Pool: getConnection()
    Pool-->>Tomcat: Borrow or wait
    Tomcat->>DB: SQL query
    DB-->>Tomcat: Result
    Tomcat->>Pool: close() / return
    Tomcat-->>Proxy: Response
    Proxy-->>Client: HTTP result
~~~

### 25.1. Measure Stage-by-Stage Timings

- Proxy request/upstream time.
- Tomcat request processing time.
- JDBC borrow wait.
- SQL execution duration.
- Transaction duration.
- Cache fetch/miss.
- External HTTP call duration.
- Serialization/response generation.

Distributed tracing and app timers separate DB time from Java work; keep tracing sampling rates constant across test runs since tracing adds overhead too.

### 25.2. Query Plans and Test Datasets

A test table with a few hundred rows chooses completely different query plans than production's millions of rows. For meaningful tests:

- Use synthetic datasets matching production scale and skew.
- Match indexes and schema versions to production.
- Exercise contention, hot keys, and write patterns.
- Protect sensitive data—never copy raw production PII without proper policy/anonymization.
- Avoid background auto-vacuuming or index rebuilds mid-run without annotating events.

### 25.3. External APIs Have Quotas

When checkout calls payment gateways, email services, or identity providers, load tests can incur billing charges, trigger rate limits, or pollute external systems. Use sandboxes, mocks, or explicitly partner-approved scopes.

Good results against mocked dependencies never prove end-to-end production capacity; document all mock boundaries in reports.

## 26. JMeter: Translating Test Design to Thread Groups

When using **Apache JMeter**, structure plans cleanly:

~~~text
Test Plan
  Thread Group: Baseline / Ramp
    HTTP Request Defaults
    HTTP Cookie Manager
    HTTP Header Manager
    CSV Data Set Config
    Transaction Controller: Checkout
      HTTP Request: Catalog
      HTTP Request: Add cart
      HTTP Request: Checkout
    Response Assertions
    Timers / Think time
  Backend Listener / Metrics exporter
~~~

### 26.1. Ramps in JMeter

In standard Thread Groups, configure thread count and ramp-up periods to scale VUs over time. Hold stages long enough and inspect achieved throughput; **standard Thread Groups follow closed/concurrency models**, not latency-independent arrival rates.

For open models or strict arrival-rate control, use appropriate shaping plugins/components and verify actual scheduling—never assume a single Constant Throughput Timer guarantees target RPS under all conditions.

### 26.2. Spikes and Soaks in JMeter

- Spike: needs fast ramp-up/ramp-down scheduling plus sufficient generator headroom.
- Soak: run multi-hour non-GUI tests with proper route mixes, cookie management, periodic cleanup, and external backend listeners.
- Avoid retaining full response bodies in GUI listeners during long/heavy tests.
- Run in non-GUI CLI mode with separate metrics collectors.

Regardless of tool, SLO definitions and faithful modeling of sessions, DBs, and caches govern trustworthiness.

## 27. Repeatable Test Execution Workflow

Assign every run an ID and complete metadata:

~~~text
Run ID: perf-2026-11-28-001
Scenario: ramp-arrival-rate
Service: orders
Tomcat version: per target runtime
JDK: per target runtime
WAR checksum: <sha256 from pipeline>
Nodes: 2
DB dataset: synthetic-large
Proxy/LB policy: captured in report
Test window: timestamp with timezone
Load generator capacity: record CPU/network/VUs
SLO: confirmed before starting
~~~

### 27.1. Pre-Test

1. Confirm target scope and authorization.
2. Snapshot configs/versions while keeping secrets secure.
3. Verify data seeding, cleanup, and dependency mocks.
4. Run health/readiness and smoke tests.
5. Verify collectors and clock sync.
6. Benchmark generator baseline with light traffic.
7. Test the kill switch/abort trigger.
8. Lock metrics and thresholds before starting.

### 27.2. During Test

- Track target vs. actual arrivals/throughput.
- Log phase start/end and deployment markers.
- Monitor the load generator alongside the SUT.
- Monitor HTTP success **and** business success.
- Watch Tomcat Connector, JVM/GC, JNDI, DB, and proxy.
- Note anomalies with timestamps.
- Trigger abort immediately on safety breaches.

Never edit `maxThreads`, JVM heap, or DB indexes mid-run and report the run as a single fixed-config measurement. Stop, change, and start a fresh run ID.

### 27.3. Post-Test

1. Drop load through the recovery phase.
2. Confirm app readiness and normal functionality.
3. Verify sessions/JDBC/threads/heap returned to acceptable baselines.
4. Clean up synthetic data and jobs.
5. Archive raw metrics, authorized logs/traces, and config snapshots.
6. Publish report with conclusions, measurement limitations, and next steps.
7. Compare against prior baselines and releases.

## 28. Test Results Report Template

A technical report can include:

| Field | What to record |
|---|---|
| Objective | Validate estimated capacity, spike recovery, or endurance |
| Scope | Endpoints/transactions, environment, and mocked services |
| Workload | Open/closed model, VUs/arrival profile, traffic mix |
| Artifact | WAR checksum/version, JDK/Tomcat, Connector/JNDI configs |
| Infrastructure | Nodes, proxies, DB/cache topology, resource limits |
| Quality | HTTP/business success, p50/p95/p99, throughput |
| Saturation | Thread pools, JVM/GC, JDBC, DB, generator |
| Limitations | Dataset scale, cache state, mocks, telemetry gaps |
| Risks | Leak signs, timeouts, failover/session anomalies |
| Recovery | Time for quality and resources to return to baseline |
| Verdict | PASS/FAIL/INCONCLUSIVE with evidence |
| Actions | Fixes/tuning/retests, owners, and re-test plan |

### 28.1. `INCONCLUSIVE` Is a Valid Verdict

If the generator failed to reach target load or monitoring dropped JDBC waits, never guess capacity and mark `PASS`. Mark **`INCONCLUSIVE`**, fix the harness, and re-run.

### 28.2. Before/After Comparisons

When comparing two builds/configs:

- Use equivalent workloads and datasets.
- Use identical warm-up and measurement durations.
- Compare identical routes, percentiles, and error definitions.
- Repeat enough times to assess variance.
- Compare CPU/GC/DB alongside throughput.
- Under autoscaling, record node counts and scale events.
- Never declare a win if throughput rose while error rates or latency degraded.

### 28.3. Useful Visualizations

Align time-series panels on a shared timeline:

~~~text
Panel 1: Target arrivals vs actual arrivals vs completions
Panel 2: p50/p95/p99 latency + HTTP failures
Panel 3: Tomcat busy threads + JVM CPU/GC
Panel 4: JDBC active/idle/waiters + DB query latency
Panel 5: Session count + business success + deployment events
~~~

Annotate ramp steps, spike start/end, soak phases, and test stop so anomalies read clearly.

## 29. Lab A — Finding the Ramp Limit

Assume staging Orders environment:

~~~text
Public URL: https://staging.example.com/orders
Tomcat nodes: A, B
Connector: HTTP NIO behind reverse proxy
Database: Staging PostgreSQL with synthetic data
WAR: orders.war at Context /orders
~~~

All values are examples; substitute your authorized system and set rate caps to real capacity.

### 29.1. Objective

Find the highest traffic step simultaneously meeting:

- HTTP and business success per SLO.
- Per-route p95/p99 targets.
- JDBC borrow waits/timeouts within budget.
- Tomcat Connector free of sustained dangerous saturation.
- Zero data corruption or duplicate checkouts.
- Generator delivering target arrivals with acceptable dropped iterations.

### 29.2. Steps

1. Record Tomcat/JDK/WAR/JDBC/DB/LB configs.
2. Seed synthetic data and warm JIT/caches consistently.
3. Verify response assertions and workflow outcomes.
4. Run a low-load baseline.
5. Step arrivals upward across approved levels.
6. Hold each step long enough to observe steady state.
7. Collect per-step, per-node, and per-route metrics.
8. Once quality gates fail, drop load cleanly.
9. Observe recovery.
10. Document knee point, bottleneck hypothesis, and re-test plan.
11. If tuning, start a **new run**—never alter configs mid-run.

### 29.3. Example Interpretation

If p95 climbs sharply while Tomcat CPU is only 55%, JDBC waiters climb, and DB lock waits surge, the logical hypothesis is **DB pool/transaction contention**, not missing Tomcat threads.

Confirm via SQL wait graphs, transaction durations, thread dumps, and pool metrics before tuning.

## 30. Lab B — Spike and Recovery Time

Context: a marketing campaign triggers a sharp short-lived traffic burst.

### 30.1. Steps

1. Pick an approved peak rate within environment budgets.
2. Warm up and hold baseline.
3. Fire an open-model spike and record actual arrival rate.
4. Watch LB, Tomcat threads, JDBC, DB, and HTTP failures.
5. Drop load back to baseline.
6. Monitor until the recovery window closes or metrics settle.
7. Run smoke tests verifying sessions and authentication.
8. If recovery stalls, pinpoint which resource retains backlog.
9. Tune rate limits/backpressure in one controlled change.
10. Re-run to confirm recovery.

### 30.2. What Does Recovery PASS Mean?

- Readiness stays green.
- 5xx/429 return to acceptable levels.
- p95/p99 drop back within budget.
- JDBC waiters/queues clear.
- Zero duplicate or lost jobs outside contract.
- Cookies/sessions/authorization remain functional.
- Generator actually delivered the planned peak load.

### 30.3. Retries and Idempotency

A timed-out checkout POST may have already committed in the DB. Blind client retries create duplicate transactions without idempotency keys/deduplication.

Embed transaction IDs in synthetic test payloads to verify committed business counts alongside HTTP codes.

## 31. Lab C — Soak Testing to Catch Leaks

Hold non-saturated steady load in staging across multiple GC cycles, session expirations, pool maintenance runs, and background jobs.

### 31.1. Steps

1. Seed data and bound storage growth rate.
2. Warm up JVM/JNDI/DB/caches.
3. Hold the synthetic workload mix.
4. Collect periodic metrics, marking periodic jobs/GC.
5. Compare post-GC heap, JDBC active, threads/FDs, and p95 over time.
6. Check for business failure drift.
7. Drop load and inspect residual resources.
8. If a leak hypothesis forms, capture authorized diagnostics.
9. Fix code and re-run the exact same scenario.
10. Archive before/after reports.

### 31.2. Suspected Connection Leak Example

~~~text
Hour 0: JDBC active baseline=3, idle=7
Hour 1: JDBC active baseline=5
Hour 2: JDBC active baseline=8
Hour 3: JDBC active baseline=10, idle=0, waiters rising
~~~

When throughput hasn't risen and long transactions are absent, inspect borrow stacks and **`Connection.close()`** paths. An idle DB session alone does not prove a pool leak.

### 31.3. Suspected Memory Retention Example

~~~text
Start post-GC heap:  400 MiB
Middle post-GC heap: 520 MiB
End post-GC heap:    680 MiB
Active sessions:     nearly unchanged
~~~

This is an investigation cue only—causes include cache warm-up, dataset growth, intentional retention, or leaks. Profile heap objects under security policy rather than declaring a leak from three numbers.

## 32. Test Result Diagnostic Table

| Symptom | Hypothesis | Evidence to inspect | Action |
|---|---|---|---|
| RPS below target while Tomcat sits idle | Generator lacks VUs/CPU/network | `dropped_iterations`, generator metrics | Fix test harness |
| p95 climbs while Tomcat CPU stays low | Blocking DB/I/O/locks | Thread dumps, JDBC borrow wait, traces | Shorten blocking time |
| Busy threads near `maxThreads` | Worker saturation | ThreadPool MBean, stacks | Find cause before raising threads |
| Proxy 502/504 spikes | Upstream timeout/reset | Proxy logs, Connector/network | Inspect every hop |
| HTTP 200 yet checkouts fail | Missing business checks | DB outcomes, assertions | Fix correctness assertions |
| Latency rises, throughput stalls | Capacity / knee point | Completions, queues, JDBC, CPU | Identify bottleneck |
| JDBC active near max, waiters climb | DB/pool contention | Pool JMX, SQL/locks | Optimize queries/transactions |
| CPU near quota, throttling | CPU bottleneck | Container CPU, JVM profiling | Optimize or scale capacity |
| GC pauses climb alongside p99 spikes | Allocation/heap pressure | GC logs, allocation rate | Cut allocations, size heap |
| Soak post-GC heap climbs | Session/cache/classloader retention | Heap trend, object profiling | Find owners and cleanup |
| JDBC active fails to recover | Connection leak / long transaction | Borrow stacks, code lifecycle | Use try-with-resources |
| Errors persist post-spike | Retry storm / backlog | Retries, queues, downstreams | Backpressure/idempotent retries |
| 401s spike behind LB | Broken session affinity/cookies | Proxy routing, cookies, Manager metrics | Fix session routing |
| One Tomcat node lags peers | Config/version/traffic skew | Per-node metrics, checksums | Diff nodes |
| Initial requests slow, later fast | JIT/cache/classloading | Startup metrics/cache stats | Separate cold/warm tests |
| Checkout creates duplicate rows | Non-idempotent retries | Transaction IDs / DB | Add idempotency keys |
| Soak fills DB or log disk | Unbounded test data/retention | Storage/log volumes | Add quotas and cleanup |

### 32.1. Never Optimize One Metric in Isolation

A change speeding up GETs while holding DB connections longer can wreck checkouts or soak stability. Evaluate **all quality gates**, not peak throughput alone.

## 33. Common Mistakes

1. **Reporting only average latency:** hides tail latency. Use per-route p95/p99, error rates, and sample counts.
2. **Confusing target with actual RPS:** generators can lack VUs/CPU. Report `dropped_iterations` and actual arrivals.
3. **Checking only HTTP 200:** misses business failures, duplicate writes, or broken response schemas.
4. **Hammering one cache-hot GET URL:** ignores DB writes, auth, sessions, and realistic data skew.
5. **Omitting Tomcat/JVM/JNDI/DB metrics:** leaves bottlenecks invisible.
6. **Bumping threads/pools by intuition:** often worsens DB contention.
7. **Skipping the recovery phase:** leaves backlog, queue, and session recovery unproven.
8. **Triggering out-of-scope side effects:** sending real emails, payments, webhooks, or polluting live data.
9. **Comparing unequal runs:** mismatched WAR/JDK/DB/cache/traffic invalidates comparisons.
10. **Treating VU count as RPS:** closed and open models mean completely different things.
11. **Ignoring the load generator:** an overloaded k6/JMeter host skews every result.
12. **Hiding intentional 429/503s:** load shedding and user impact must be reported honestly.
13. **Ignoring session strategy:** broken stickiness/replication/cookies trigger 401 storms at peak.
14. **Ignoring cluster-wide DB connections:** scaling Tomcat nodes can overwhelm the shared DB.

## 34. Checklist Before Declaring PASS

- [ ] Target is within authorized scope.
- [ ] Assigned owner, test window, and kill switch.
- [ ] Zero impact on real data or out-of-scope external APIs.
- [ ] Recorded Tomcat/JDK/WAR checksums, Connector/JNDI/DB/LB configs.
- [ ] Recorded node count, resource limits, and autoscaling policy.
- [ ] Workload mix represents the app, not just a cache-hot GET.
- [ ] Synthetic data includes cleanup and storage budgets.
- [ ] Auth/session/cookie workflows match production topology.
- [ ] Separated HTTP requests, iterations, and business transactions.
- [ ] Justified open vs. closed model choice.
- [ ] Think time and arrival schedules explicitly defined.
- [ ] Target and actual arrivals/throughput reported separately.
- [ ] Tracked generator CPU/network/VUs/`dropped_iterations`.
- [ ] Captured HTTP success, business success, p95/p99.
- [ ] Measured Tomcat busy threads, CPU, heap, GC.
- [ ] Measured JDBC active/idle/waiters, DB queries/locks.
- [ ] Captured proxy upstream statuses/timings.
- [ ] Held ramp steps long enough to locate the knee point.
- [ ] Spike tests included peak/recovery and per-phase analysis.
- [ ] Soak ran long enough to cover sessions, GC cycles, and background jobs.
- [ ] Verified session/JDBC/thread/heap recovery.
- [ ] Defined quality gates and abort conditions pre-run.
- [ ] Kept HTTP errors and shed responses visible in reports.
- [ ] Collected logs/traces and event markers.
- [ ] Documented measurement limitations and `PASS`/`FAIL`/`INCONCLUSIVE` verdict.
- [ ] Verified retest after fixes/tuning plus rollback readiness.

## 35. Summary

**Ramp, spike, and soak tests** offer three complementary views of Apache Tomcat performance:

1. **Ramp/stress** finds the knee point and SLO-compliant capacity. Peak RPS is invalid once p95 or errors breach budget.
2. **Spike** tests how the system absorbs, limits, and recovers from sudden surges. Post-surge recovery is mandatory evidence.
3. **Soak/endurance** exposes memory leaks, JDBC connection leaks, session/cache growth, thread leaks, and time-dependent drift.
4. **Closed vs. open models** generate load differently; track VUs, actual arrivals, dropped iterations, and coordinated omission.
5. **Tomcat never runs alone.** Connectors, Servlets, JVM/GC, JNDI pools, sessions, reverse proxies, databases, and downstreams jointly dictate capacity.
6. **Trustworthy reports** include workload, versions, SLOs, actual load, raw metrics, scope, recovery, and verifiable verdicts.

A valuable performance test answers not just **how many requests the app survived**, but **how far it holds quality, what breaks first, how cleanly it recovers after spikes, and whether it stays stable over sustained continuous operation**.
