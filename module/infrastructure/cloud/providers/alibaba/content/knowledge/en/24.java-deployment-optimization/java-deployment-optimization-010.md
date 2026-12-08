# Load Testing and Determining the Serving Capacity of a Java Instance on Alibaba Cloud

## 1. Learning Objectives

When deploying a Java application to Alibaba Cloud, the key question is not merely "can the application run?" but also: **how many requests per second can a single instance serve while still meeting quality commitments?** Load testing generates controlled traffic to answer that question with data rather than guessing from vCPU counts or RAM capacity.

After this lesson, learners can:

- Distinguish throughput, concurrency, response time, error rate, and the *sustainable serving capacity* of an instance.
- Build load scenarios close to real operations for a Java/Spring Boot API on ECS or an application replica in ACK.
- Measure latency, errors, CPU, memory, GC, thread pools, connection pools, and dependency limits.
- Identify load thresholds meeting SLOs, recognize saturation points, and distinguish application errors from load-generator limitations.
- Convert measured capacity into the number of instances to deploy, with headroom and a re-verification method.

The running example assumes a Spring Boot service providing a product-detail read API, running on an Alibaba Cloud ECS instance. The same methodology applies to a pod in Alibaba Cloud Container Service for Kubernetes (ACK), provided **the measurement target and resources are isolated and clearly recorded**.

## 2. What Does "Single-Instance Serving Capacity" Mean?

There is no universal RPS number valid for every application or API. A cached read endpoint can achieve much higher throughput than an order-creation endpoint with transactions and database writes. Therefore, capacity must be defined by **resource configuration + software version + load pattern + dependency conditions + SLO**.

| Concept | Meaning | What to Avoid |
| --- | --- | --- |
| Offered request rate | Requests per second the load generator attempts to send | Confusing intended request rate with successfully processed rate |
| Completed throughput (RPS) | Completed requests per second, separating successes from failures | Using total requests including errors to claim capacity |
| Concurrency / in-flight requests | Requests executing concurrently at a point in time | Equating 100 virtual users with 100 RPS |
| Latency p50, p95, p99 | Response time percentiles; p95 means 95% of samples do not exceed this value | Tracking only averages and ignoring tail distribution |
| Error rate | Rate of timeouts, HTTP 5xx, unexpected responses, or business failures by convention | Counting only HTTP errors while ignoring incorrect business results |
| Saturation | Reaching limits of CPU, GC, pools, queues, I/O, or dependencies | Attributing all bottlenecks to CPU |
| Sustainable capacity | Highest **verified** load maintainable over the defined window while meeting SLOs | Taking a few-second RPS spike as deployment capacity |

An illustrative acceptance criterion for `GET /api/v1/products/{id}` is: `p95 < 400 ms`, `p99 < 900 ms`, errors `< 1%`, no dropped load-generator iterations, no unbounded queue growth, and stable instance operation for **10 minutes per load step**. An average CPU cap `< 85%` can be added as a headroom policy for this system; it is **not a universal threshold**. Real projects must choose SLOs based on user experience, business criticality, and budget.

**Little's Law** helps sanity-check measurements in steady state:

\[
L = \lambda \times W
\]

Where `L` is average concurrent requests in the system under observation, `λ` is average completed throughput (requests/second), and `W` is average time a request spends inside that same system (seconds). For instance, completing `200 req/s` with `0.15 s` average end-to-end time yields roughly `30` in-flight requests on average. This formula does **not** imply increasing virtual users linearly increases RPS; it assumes quantities are measured over the same boundary and the system is sufficiently stable.

## 3. Defining the Single-Instance Boundary Correctly

For meaningful results, first decide what is being measured: an **ECS instance running a JVM**, a **container/pod**, or an **application replica**. If an ECS machine runs multiple JVMs, total machine capacity does not equal individual JVM capacity. If a pod has a CPU limit lower than the node's physical resources, results must be tied to that CPU limit.

```mermaid
flowchart LR
    A[Load generator: PTS or k6] -->|HTTP request| B[ALB / test access path]
    B --> C[Single ECS / single Java pod under test]
    C --> D[(ApsaraDB RDS / cache / OSS)]
    C -. Metrics & traces .-> E[ARMS / CloudMonitor / SLS]
    A -. Latency & error results .-> F[Load test results table]
    E --> F
```

If routing through an Application Load Balancer (ALB), configure it so test traffic reaches **exactly one backend** and verify the request count on that backend. Going through ALB also includes network and load balancer time in results; state this scope clearly in the report. In ACK, temporarily isolate one replica for the measurement or use a dedicated test deployment with fixed replicas and disable HPA during the controlled experiment. Measuring cluster-wide capacity requires a separate experiment.

Dependencies such as RDS, Redis/Tair, OSS, external APIs, and DNS can still become bottlenecks. Thus, "one instance achieves 250 RPS" actually means **250 RPS under the recorded dependency conditions**, not that scaling to 10 instances will automatically yield 2,500 RPS.

## 4. Designing the Experiment Before Generating Load

### 4.1. Lock Configuration and Test Conditions

Record at minimum in the test log:

| Component | Example Details to Record |
| --- | --- |
| Infrastructure | Region/zone, ECS type and vCPU/RAM; or ACK pod requests/limits, replica count = 1 |
| Runtime | Java/JDK version, framework version, GC type, heap `-Xms`/`-Xmx`, container limits, JVM options |
| Application | Git commit/build, thread pool, HTTP server, timeouts, connection pool configs, logging level |
| Dependencies | RDS/cache version/config, pool sizes, connection limits, dataset, cache state |
| Network | Load generator location, protocol, TLS, ALB/direct port, keep-alive, retry policy |
| Load pattern | Endpoint mix, payload sizes, user types, data distribution, read/write ratio, SLO |
| Environment | Authorized staging or performance environment, no unscheduled competing jobs |

Place the load generator close to the test region to reduce Internet noise; if the goal is global user experience, measure from multiple regions as a separate experiment. Synchronize clocks and record start/end timestamps to correlate generator metrics with application metrics.

### 4.2. Simulating Realistic Transactions

A test repeatedly calling the same product ID may inadvertently measure cache speed. For example, an e-commerce workload might comprise **60% product detail views, 25% search, 10% cart reads, 5% cart updates**; these are illustrative ratios, not default characteristics of Alibaba Cloud services. When measuring only a single endpoint, clearly label it an *API-level micro-benchmark*, not representative of full-service capacity.

Design test data so accessed IDs have realistic distribution, record counts are large enough, payloads mirror production, cache state is explicitly defined (`cold`, `warm`, or mixed), tokens are validly issued, and write operations have data reset or rollback mechanisms. Only send load to authorized systems and estimate costs for ECS, PTS, bandwidth, databases, and monitoring beforehand.

**Retries must be controlled:** if clients automatically retry on timeout, actual backend requests may exceed initial business operations. Report retry rates and timeout policies separately; do not let retries mask errors or amplify load unexpectedly.

### 4.3. Choosing a Load Model

- **Closed model (virtual-user based):** each VU sends a request, waits for completion, then sends the next; suited for simulating user journeys with think time. When the system slows down, request rate drops automatically, easily causing *coordinated omission* if used to find RPS thresholds.
- **Open model (arrival-rate based):** the generator attempts to issue requests at a fixed pace regardless of whether prior requests completed. Suited for measuring serving capacity at steps like `100`, `200`, `250`, `300 req/s`. Monitor dropped iterations caused by the **load generator failing to keep pace**.

For capacity determination, use an open model at each RPS step and verify that the generator is not saturated on CPU, bandwidth, connection limits, or VU count.

## 5. Staged Load Testing Procedure

1. **Smoke test:** a few requests to confirm URL, DNS, TLS, tokens, test data, HTTP statuses, and metrics all work.
2. **Baseline:** measure latency and CPU near zero load to catch configuration or dependency errors before benchmarking.
3. **Warm-up:** run low load for 5–10 minutes so JVM JIT, class loading, connection pools, and caches reach expected steady state. Do not use warm-up metrics alone to publish capacity.
4. **Step load:** increase in steps, e.g., `50 → 100 → 150 → 200 → 250 → 300 → 350 req/s`; hold each step for about 10 minutes, excluding transition phases from the evaluation window.
5. **Find the breaking point:** near the first step failing the SLO, adjust in finer increments—for example, test `275` and `285` between `250` and `300 req/s`.
6. **Soak test:** hold the candidate load for 30–60 minutes or longer depending on system traits to uncover memory leaks, connection leaks, queue buildup, log/disk pressure, or rising GC pauses.
7. **Spike/recovery test:** send a bounded traffic burst and return to normal; observe timeouts, retries, recovery time, and backlog clearance.

Between runs, reset test data/queues and restore defined state if needed. Repeat the candidate load several times under equivalent conditions to assess variance; high variance indicates an unstable environment. Never increase load unboundedly when impacting shared dependencies.

## 6. Hands-On Example with k6 for a Spring Boot API

Suppose the endpoint under test is `GET /api/v1/products/123`. You can use Alibaba Cloud **Performance Testing Service (PTS)** to build scenarios and generate load, or k6 on a dedicated load generator. The k6 example below uses `constant-arrival-rate`, allowing the RPS of each run to be set via an environment variable. Equivalent steps can be configured in PTS.

Create `load.js` on the **load generator**:

```javascript
import http from 'k6/http';
import { check } from 'k6';

const rate = Number(__ENV.RATE || 100);
const baseUrl = __ENV.BASE_URL;

if (!baseUrl) {
  throw new Error('BASE_URL must be provided for the test server');
}

export const options = {
  scenarios: {
    single_instance_capacity: {
      executor: 'constant-arrival-rate',
      rate,
      timeUnit: '1s',
      duration: __ENV.DURATION || '10m',
      preAllocatedVUs: Number(__ENV.PRE_VUS || 100),
      maxVUs: Number(__ENV.MAX_VUS || 500),
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    'http_req_duration{endpoint:product-detail}': [
      'p(95)<400',
      'p(99)<900',
    ],
    checks: ['rate>0.99'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const token = __ENV.TEST_TOKEN;
  const headers = { Accept: 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;

  const response = http.get(`${baseUrl}/api/v1/products/123`, {
    headers,
    tags: { endpoint: 'product-detail', name: 'GET /api/v1/products/:id' },
    timeout: '3s',
  });

  check(response, {
    'HTTP 200': (res) => res.status === 200,
    'non-empty body': (res) => Boolean(res.body),
  });
}
```

Example shell invocation with k6:

```bash
k6 run -e BASE_URL=https://staging.example.internal -e RATE=200 -e DURATION=10m load.js
k6 run -e BASE_URL=https://staging.example.internal -e RATE=250 -e DURATION=10m load.js
k6 run -e BASE_URL=https://staging.example.internal -e RATE=300 -e DURATION=10m load.js
```

`BASE_URL` is a test environment URL configured by your team; it is not a real endpoint. If the API requires authentication, pass `TEST_TOKEN` through the execution environment's secret mechanism and avoid writing tokens to logs, scripts, or command history. For real systems, replace the path, validate data correctness, and distribute requests across multiple IDs to avoid overestimating capacity due to caching.

Key k6 metrics explained:

- `http_reqs`: total requests sent; divide by duration to confirm actual RPS.
- `http_req_duration`: HTTP request duration; examine percentiles and note the measurement boundary. For multi-API journeys, measure end-to-end transaction time separately.
- `http_req_failed`: failure rate per k6 rules; `checks` additionally verifies expected status codes and response bodies.
- `dropped_iterations`: scheduled iterations that could not execute, e.g., due to insufficient VUs; if non-zero, do not infer backend saturation solely because the offered rate fell short.
- `vus`/`vus_max`: active/max VUs, helping identify generator capacity shortages. A VU is k6's execution unit, not directly a real user.

High `maxVUs` alone does not guarantee the generator has enough CPU or network bandwidth. Calibrate the generator against a lightweight endpoint or mock under authorized conditions, monitor generator resources, and distribute load generation when necessary. Increasing VUs only helps maintain the arrival rate when requests slow down; it does not increase backend processing capacity.

## 7. Measuring Simultaneously Across Application and Alibaba Cloud Infrastructure

Charts from k6/PTS show what the client experiences. To find the root cause, correlate them with metrics from the **exact instance under load** and its dependencies over the same window.

| Layer | Metrics to Track | Common Tools / Sources |
| --- | --- | --- |
| Load generator | Offered RPS, completed RPS, p50/p95/p99, timeouts, HTTP status, dropped iterations, generator CPU | k6 or Alibaba Cloud PTS |
| JVM/Spring Boot | Request latency/status by route, active requests, thread pools, heap/non-heap, GC pauses/count, process CPU, queues | Micrometer + Spring Boot Actuator; Application Real-Time Monitoring Service (ARMS) when configured |
| ECS or pod | CPU usage, CPU throttling if quota-limited, RAM/RSS, network in/out, disk I/O, restarts/OOM | CloudMonitor, ECS metrics, ACK/Kubernetes metrics |
| Database | Query latency, slow SQL, connection count, CPU, disk IOPS, locks/waits, pool wait time | ApsaraDB RDS monitoring and connection pool metrics |
| Cache/queue | Hit/miss, latency, evictions, connections, backlog, consumer lag | Tair/Redis, Message Queue, or corresponding system metrics |
| Logs/traces | Exceptions, `429`, `5xx`, timeouts, dependency spans, slow traces | Simple Log Service (SLS), ARMS/tracing when enabled |

With Spring Boot, enable `spring-boot-starter-actuator` and configure an appropriate Micrometer registry to export metrics. Secure observability endpoints (e.g., do not expose `/actuator/prometheus` to the Internet), standardize endpoint labels to prevent high cardinality, and verify metrics-server/Actuator configuration for your Spring Boot version. Record sampling intervals; overly coarse sampling can hide CPU or GC spikes.

### Interpreting Bottleneck Signals

| Simultaneous Observation | Hypothesis to Verify | Next Check |
| --- | --- | --- |
| Java/ECS CPU near ceiling, RPS flat, p99 surges | CPU-bound work, serialization, crypto, hotspots, or CPU limits | Profile CPU, compare per-process CPU, inspect throttling and flame graphs |
| CPU still low while requests wait long | DB/network/lock, pool, or queue bottleneck | Inspect pool wait, slow queries, dependency traces, thread dumps |
| GC pauses/heap steadily grow during soak test | Excessive allocation, memory pressure, or leak | Measure allocation/GC, post-GC heap over cycles, RSS and OOM events |
| Many `429` or `503` responses from gateway/dependencies | Rate limits, connection quotas, or overloaded downstream services | Identify error source via logs/traces and gateway/dependency metrics |
| High offered RPS with many `dropped_iterations`, backend idle | Insufficient load generator or VU configuration | Check generator CPU/network, add generators, or adjust VUs carefully |
| Connections/queues climb steadily even if initial p95 looks fine | Unsustainable load; accumulating backlog | Extend step/soak duration, observe recovery time and queue growth rate |

When latency rises, identify the saturated component before adding vCPUs or threads. For instance, raising HikariCP `maximumPoolSize` can send more concurrent queries to RDS and slow the database down further if RDS is already saturated.

## 8. Determining the RPS Threshold from Experimental Results

Suppose an ECS instance runs Spring Boot with fixed settings. After warm-up, the team collects the following **illustrative** data (10 minutes per step, zero dropped iterations):

| Offered RPS | Approx. Successful RPS | p95 | p99 | Error Rate | Avg App CPU | Meets Criteria? |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 100 | 100 | 95 ms | 190 ms | 0.0% | 32% | Pass |
| 150 | 150 | 130 ms | 250 ms | 0.0% | 46% | Pass |
| 200 | 200 | 210 ms | 440 ms | 0.1% | 61% | Pass |
| 250 | 249.5 | 320 ms | 710 ms | 0.2% | 76% | Pass |
| 300 | 295.8 | 480 ms | 1,100 ms | 1.4% | 89% | Fail |
| 350 | 341.6 | 1,200 ms | 2,700 ms | 2.4% | 97% | Fail |

Under the illustrative SLO (`p95 < 400 ms`, `p99 < 900 ms`, errors `< 1%`) and average CPU policy `< 85%`, **250 RPS is the highest measured and confirmed passing level**. Do not call it the exact maximum capacity: the true threshold may lie between `250` and `300 RPS`. Measure `275` and `285 RPS`, repeat trials, and run a soak test at the chosen level. Table values are solely for practicing result interpretation and are **not official benchmarks of Alibaba Cloud, ECS, Java, or Spring Boot**.

In the report, distinguish three values:

1. **Peak observed throughput:** maximum observed RPS, which may violate SLOs and therefore must not be used for sizing.
2. **Validated sustainable capacity (`C_validated`):** highest successful RPS stably measured and meeting SLOs under a specific workload and configuration.
3. **Planning capacity (`C_plan`):** capacity used for planning after reserving headroom for traffic fluctuations, rolling deployments, resource noise, and measurement error.

For example, a team chooses a planning factor of `0.70` based on operational requirements:

\[
C_{plan} = C_{validated} \times 0.70
= 250 \times 0.70 = 175\ \text{req/s/instance}
\]

If forecasted peak load is `1,600 req/s` for the **same workload**:

\[
N_{base}=\left\lceil \frac{1600}{175}\right\rceil=10
\]

If full capacity must still hold when **one instance is lost**, the simple condition `(N - 1) × 175 ≥ 1600` yields at least **11 instances**. This is only an initial calculation: the load balancer must distribute evenly, databases/caches must handle aggregate load, and availability zones plus budgets must be evaluated. In multi-endpoint systems, RPS for a product-read API cannot represent RPS for all transactions; benchmark with the corresponding workload mix.

When scaling from 1 to N instances, conduct a separate **cluster load test** to measure scaling efficiency, RDS contention, ALB limits, cache hot keys, and networking. Linear scaling is an assumption that must be verified.

## 9. Common Mistakes

- **Publishing max RPS from a single-second peak:** a successful burst does not prove continuous sustainability; always tie RPS to SLOs and duration.
- **Looking only at CPU:** low CPU can still coincide with waiting on databases, locks, external APIs, or exhausted connection pools; correlate multi-layer metrics.
- **Measuring while auto scaling changes replica counts:** invalidates "single-instance" results. Record exact replica counts and isolate the target.
- **Over-relying on cache by testing a single ID:** produces inflated numbers unrepresentative of production workloads; use realistic data and ID distributions.
- **Using only virtual user counts:** RPS cannot be derived without think time, latency, open/closed model details, and pacing.
- **Ignoring generator health:** `dropped_iterations` or high generator CPU can skew conclusions about the backend.
- **Computing RPS from all HTTP statuses:** 5xx/429 errors are not successful business capacity; break down statuses and timeouts clearly.
- **Running tests that are too short:** misses GC behavior, memory leaks, backlog buildup, cache eviction, or dependency degradation over time.
- **Testing in staging vastly different from production:** differing RDS tiers, caches, TLS, datasets, logging/tracing, and resources can cause large discrepancies.
- **Multiplying single-instance RPS linearly by instance count:** shared dependencies may saturate well before projected aggregate throughput.

## 10. Load Test Report Template

Learners can record a reproducible report using the following structure:

```text
Experiment: Single-instance Spring Boot product-detail capacity
Time: <date, time, and timezone>
Environment: <region/zone, ECS type or ACK pod requests/limits>
Build: <commit, JDK, Spring Boot, JVM options>
Dependencies: <RDS/cache config, dataset, cache state>
Access path: <direct/ALB, backend count=1, TLS/network>
Workload: <endpoint or API mix, payload, token, retry, think time>
SLO: p95 < ... ms; p99 < ... ms; error < ...%; duration ... minutes
Generator: <PTS/k6 version, region, arrival model type, VUs, dropped requests>

Per load step:
  - offered RPS, successful RPS, error breakdown
  - p50/p95/p99, timeouts, dropped iterations
  - CPU/RAM/GC/pools/queues and dependency metrics at the same timestamps

Conclusions:
  - C_validated: ... req/s, verified over ... minutes and ... runs
  - Unverified threshold range: ... to ... req/s
  - C_plan: ... req/s/instance, headroom factor, and rationale
  - Bottlenecks, configuration changes, remaining risks
  - Links to dashboards, raw results, scripts, and config versions
```

### Lab Completion Criteria

The measurement passes when: (1) it is confirmed only one instance receives load; (2) the load scenario and test data are documented; (3) SLOs and durations are explicit; (4) latency, throughput, errors, and app/infra/dependency metrics are captured; (5) the generator is proven not to distort results; (6) sustainable RPS is chosen from measurements with steps near the threshold; and (7) sizing calculations include assumptions that must be re-tested when scaling.

## 11. Self-Check Questions

1. Why can `p95` and `p99` rise sharply even when average latency increases only slightly? How does this affect user experience?
2. When the generator attempts `300 req/s` but records many `dropped_iterations`, what must you verify before concluding whether the backend can handle `300 RPS`?
3. An instance shows 45% CPU while p99 violates SLO and connection pools have long waits. Which metrics would you inspect next?
4. Why is benchmarking a cached GET API insufficient for sizing an entire application that includes write transactions?
5. If each instance has `C_plan = 175 req/s`, peak load is `1,600 req/s`, and one instance loss must be tolerated, what is the minimum calculation for N? Which dependencies could invalidate this calculation at full scale?

**Practical takeaway:** the serving capacity of a Java instance must be defined as **the verified sustained load meeting SLOs under stated conditions**, alongside load-generator and dependency limits. On Alibaba Cloud, combining PTS or k6 with application, ECS/ACK, and RDS observability via ARMS/CloudMonitor/SLS turns load test results into explainable, repeatable, and verifiable sizing decisions.
