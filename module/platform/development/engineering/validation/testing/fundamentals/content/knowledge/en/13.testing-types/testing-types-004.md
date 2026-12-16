# Performance Testing and Questions About Speed, Load, and Resources

> **Learning Objectives:** After this lesson, learners can (1) explain performance testing and distinguish it from merely measuring response time; (2) turn speed, load, and resource requirements into measurable targets; (3) understand latency, percentiles, throughput, concurrency, error rate, and saturation; (4) distinguish load, stress, spike, endurance, scalability, and volume testing; (5) build a load model close to how users and systems actually operate; (6) prepare suitable environments, data, and measurement tools; (7) analyze results to find bottlenecks instead of looking at a single number; and (8) produce reports, assess risks, and recommend actions based on evidence.

This lesson belongs to the **Test Types** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. The module builds software testing fundamentals from distinguishing *error – defect – failure*, *verification – validation*, test levels and types to test case design, data/environment preparation, choosing manual or automated testing, defect logging, and risk-based coverage assessment. This lesson focuses on one key question: **Does the system meet response time, processing throughput, and resource limits under expected usage conditions, as well as when load changes?**

## 1. What Is Performance Testing?

**Performance testing** evaluates a system's response speed, work-processing capacity, resource consumption, stability, and scalability under defined conditions.

Performance is not just "the page loads fast". A system might return responses quickly yet process transactions wrongly; achieve high throughput while a group of users suffers extreme latency; run well for a few minutes yet degrade after hours; or handle current load yet exhaust resources as users grow.

Therefore, performance testing must examine simultaneously:

- **Response time / latency:** how long must a user or calling system wait?
- **Throughput:** how many requests, transactions, or tasks does the system process per unit of time?
- **Load / concurrency:** how much work is arriving or being processed at the same time?
- **Resource utilization:** how are CPU, memory, disk, network, database connections, threads, and queues used?
- **Stability:** does performance hold steady over extended periods?
- **Scalability:** when adding resources or increasing load, how does the system change?
- **Quality under load:** do error rates, timeouts, corrupted data, or incomplete transactions increase?

A performance test result is only meaningful when tied to a **specific load model, environment, data, configuration, and acceptance criteria**.

### 1.1. Distinguishing Performance Testing from Load Testing

Performance testing is a broad category of activities. **Load testing** is one type of performance testing focused on evaluating the system under expected or representative load levels.

Examples:
- Checking whether a search API achieves p95 under 500 ms at 300 requests/second is a performance test with a target workload.
- Increasing load from 100 to 300 concurrent users to verify the system meets typical demand is a load test.
- Continuing to push load past designed limits to find breaking points is a stress test.

Avoid calling every speed measurement activity a "load test". State the test type, load, and question to be answered clearly.

### 1.2. Performance Is an Attribute of the Entire Journey

A user clicks "Search flights" and waits for results. The time they perceive may include:

1. Browser sending the request.
2. DNS, TLS, and network connection.
3. Gateway authentication and routing.
4. Backend business processing.
5. Database queries.
6. Search service or partner response.
7. Backend aggregating results.
8. Browser receiving and rendering content.

If you only measure the duration of a single backend function, you have not measured the full user experience. Conversely, if you only measure end-to-end browser time, you may know it is slow yet struggle to pinpoint which component caused the slowdown. Choose measurement points based on the question and use traces/metrics to connect layers.

## 2. Turning Performance Requirements into Measurable Criteria

A requirement like "the system must be fast with many users" is not sufficient to design tests. Clarify **which action, what load, what conditions, where to measure, and which thresholds are acceptable**.

### 2.1. Structure of a Performance Criterion

A good criterion typically specifies:

- **Subject:** API, page, background job, or full journey?
- **Load conditions:** request rate, concurrent users, data, and operation mix?
- **Metrics:** latency, throughput, error rate, CPU, memory, or queue lag?
- **Thresholds:** targets, limits, and required percentiles?
- **Measurement window:** warm-up, steady state, and observation duration?
- **Environment:** application, database, network, and dependency configurations?
- **Quality conditions:** must transactions complete accurately without data loss?

Example of a requirement clarified into criteria:

> In a staging environment configured close to production, under a mixed workload generating 200 requests/second over a 20-minute steady window, the order lookup API must achieve p95 ≤ 400 ms and p99 ≤ 900 ms; error rate excluding expected business rejections below 0.5%; zero lost or duplicate transactions; application CPU not sustained above the agreed operational threshold.

Numbers are illustrative examples, not universal standards. Actual thresholds must come from user needs, SLOs, infrastructure capacity, and business impact.

### 2.2. Distinguishing SLA, SLO, and Test Thresholds

- **SLA (Service Level Agreement):** service commitment between provider and customer, potentially carrying consequences if unmet.
- **SLO (Service Level Objective):** service quality target an operations team aims for, e.g., request success rate or latency over a window.
- **SLI (Service Level Indicator):** actual measured metric used to evaluate an SLO, e.g., proportion of requests completing within 500 ms.
- **Performance test threshold:** threshold used within a specific test to evaluate outcomes under a defined workload and environment.

Do not copy a production SLA verbatim onto a test environment with a different configuration without explanation. Nor should you pick arbitrary test thresholds just to pass easily. State the relationship between test criteria, service objectives, and environment limitations.

### 2.3. Criteria Must Tie to Business Outcomes

An API can return HTTP 200 very fast without creating an order. Measuring only latency and throughput might mislead a team into concluding performance is great.

For an order-creation task, measure:
- time from request to response;
- time until order state reaches its final workflow state;
- number of orders created successfully;
- business error rate vs. technical error rate;
- duplicate or lost transactions;
- queue lag and background processing duration.

Performance must be evaluated alongside behavioral correctness. Never optimize speed by skipping validation, skipping persistence, or returning success before the system can guarantee its promise.

## 3. Core Performance Metrics

### 3.1. Latency and Response Time

**Latency** usually refers to the delay of an operation or a segment of a path. **Response time** is the interval from sending a request to receiving the response at defined measurement points.

Agree upfront on:
- does measurement start at client, gateway, or server?
- does it stop at first byte, full response, or UI render completion?
- does it include DNS/TLS/network?
- does it include asynchronous processing after the initial response?

For instance, an API returns `202 Accepted` in 80 ms, while the job finishes after 4 seconds. Request response time is 80 ms; end-to-end task completion time is 4 seconds. Both can matter, yet they measure two different questions.

### 3.2. Averages and Percentiles

The mean (average) helps show general trends, yet can conceal slow requests in the distribution tail.

Suppose 100 requests take:
- 90 requests at 100 ms;
- 9 requests at 400 ms;
- 1 request at 5,000 ms.

The mean is:

\[
\frac{90(100)+9(400)+1(5000)}{100}=185\text{ ms}
\]

185 ms sounds good, yet one user waited 5 seconds. Therefore, percentiles are commonly inspected too:

- **p50:** 50% of requests have latency at or below this value; close to the median.
- **p90:** 90% of requests do not exceed this value.
- **p95:** 95% of requests do not exceed this value.
- **p99:** 99% of requests do not exceed this value.

If p95 = 400 ms, roughly 95% of observations fall at or below 400 ms within that sample and measurement window; roughly 5% are slower. It is not a guarantee that every request stays under 400 ms.

Percentiles depend on sample size, load distribution, and collection method. A p99 from 100 requests rests on very few tail observations and is unstable; ensure enough samples and multiple runs for reliable interpretation.

### 3.3. Throughput

**Throughput** is the volume of completed work per unit of time, such as:
- requests/second (RPS);
- transactions/second (TPS);
- messages/second;
- completed tasks/minute;
- MB/second for data transfer.

Distinguish between:
- requests sent;
- requests received by the server;
- requests responded to;
- transactions actually completed successfully.

If a client sends 1,000 requests/second yet only 700 transactions complete accurately, successful throughput is not 1,000 transactions/second.

### 3.4. Concurrency and Arrival Rate

- **Concurrency:** number of requests, sessions, or jobs actively executing at a given instant.
- **Arrival rate:** rate at which new work enters the system, e.g., 200 requests/second.
- **Virtual users (VU):** simulated users representing interactive sessions.
- **Think time:** pauses a user takes between actions, such as reading a page or filling out a form.

VU count does not map one-to-one to RPS. One virtual user may send multiple requests in a journey or pause long between actions. Load models must explicitly state how requests are generated.

### 3.5. Error Rate and Completion Rate

Error rates must be defined by objective. Not every HTTP 4xx is a system failure: an unauthorized request may be properly rejected by business logic. Conversely, an HTTP 200 may wrap a domain-level failure.

Track separately:
- technical errors: 5xx, timeouts, connection resets;
- dependency errors: provider unavailable, database timeouts;
- business rejections: payment declined, invalid coupon;
- data errors: lost, duplicate, or invalid-state transactions;
- client-aborted requests.

Reports must state the denominator, filters, and counted error categories. Mixing valid validation rejections with server crashes produces misleading error rates.

### 3.6. Resource Utilization and Saturation

**Resource utilization** measures consumption of resources:
- CPU utilization;
- memory and heap;
- garbage collection;
- disk I/O, IOPS, and disk latency;
- network bandwidth, packet loss, and connections;
- database connection pools;
- thread pools, worker pools;
- queue depth and queue lag.

**Saturation** is the point where a resource or component nears full serving capacity, forcing work to queue or be rejected. CPU below 100% does not mean the system is unsaturated: connection pools may be exhausted, thread pools blocked, or database locks delaying requests.

Measure both utilization levels and queuing/saturation signals, not just a CPU percentage.

## 4. Understanding Relationships Between Latency, Throughput, and Concurrency

These three metrics are interrelated yet not interchangeable.

- Raising concurrency can initially increase throughput by utilizing spare resources.
- Once a component hits its limit, requests begin queuing and latency rises.
- Pushing load further can flatten or drop throughput while error rates surge.
- Cutting latency in one service may not speed up the full journey if the bottleneck is the database or an external service.

### 4.1. Little's Law

In a stable system, a useful relationship is Little's Law:

\[
L=\lambda W
\]

Where:
- \(L\): average number of jobs inside the system (effectively average concurrency);
- \(\lambda\): average arrival/completion rate in steady state;
- \(W\): average time a job spends in the system.

For example, if the system processes an average of 50 requests/second and each request spends an average of 0.4 seconds inside the system:

\[
L=50\times0.4=20
\]

On average, about 20 requests are inside the system. This formula helps sanity-check metrics, though it assumes steady state and consistently defined quantities. Do not use it to directly deduce maximum system capacity.

### 4.2. Illustrating the Saturation Point

<text>Example trend as load increases: throughput rises then hits a ceiling, while latency spikes sharply past the saturation point.</text>

~~~mermaid
flowchart LR
  A["Low load"] --> B["Throughput increases"]
  B --> C["Resources near threshold"]
  C --> D["Queueing and latency rise"]
  D --> E["Saturation: errors/timeouts surge"]
~~~

In a specific system, saturation can stem from CPU, database, locks, connection pools, network, external services, or configuration caps. Use metrics and traces to identify it.

## 5. Types of Performance Testing

Names may vary across organizations and tools. What matters is describing the test's question, workload, and criteria.

### 5.1. Load Testing

Objective: verify whether the system handles defined expected or normal load levels.

Examples:
- 300 active users following search and booking journeys;
- 150 requests/second for a lookup API;
- a mix of 70% reads, 20% updates, 10% transaction creations.

Questions:
- Do latency and throughput meet targets?
- Is the error rate within limits?
- Do resources retain headroom?
- Are there data errors or duplicate transactions under load?

### 5.2. Stress Testing

Objective: push load past designed or expected capacity to locate limits, observe degradation behavior, and verify recovery.

Questions:
- Under overload, does the system shed/reject gracefully or crash completely?
- Are data and transaction integrity protected?
- Do queues grow without bound?
- Can the system recover once load subsides?
- Do alerts and backpressure mechanisms work?

Stress tests require clear safety boundaries and environments. Never run them on production or third-party services without approval, load caps, and a stop plan.

### 5.3. Spike Testing

Objective: evaluate responses when load surges or drops abruptly.

Examples:
- flash sale openings multiplying traffic within minutes;
- push notifications triggering simultaneous requests;
- batch jobs flooding a queue with messages.

Observations:
- does autoscaling keep up?
- do queues build up and drain properly after the spike?
- do rate limiting and retries amplify load?
- how fast do latency and error rates recover?

### 5.4. Endurance / Soak Testing

Objective: detect degradation over long periods under steady or mildly fluctuating load.

Can uncover:
- memory leaks;
- unreleased connections;
- accumulating queue backlogs;
- unbounded log or cache growth;
- worsening garbage collection pauses;
- uncleaned expired tokens/sessions or resources.

A short few-minute test may miss issues that only appear after several hours. Run duration should align with risk and system operating cycles.

### 5.5. Scalability Testing

Objective: evaluate how the system responds when adding resources or changing load scale.

- **Vertical scaling:** increasing CPU/RAM or power of a single node.
- **Horizontal scaling:** adding instances/workers/nodes.
- Measure throughput and latency as resources scale.
- Check whether shared databases, caches, locks, or dependencies become new bottlenecks.

Doubling instance count does not guarantee doubled throughput. If the database is the bottleneck, adding application servers may simply make more requests contend over the database.

### 5.6. Volume Testing

Objective: evaluate performance as data volume grows large, for example:
- tables with tens of millions of rows;
- an account with a long transaction history;
- summary reports over multi-month data;
- search over large indexes or skewed data distributions.

Volume tests focus on data scale, query plans, indexes, storage, and processing time. They can combine with load tests when multiple users query large datasets concurrently.

### 5.7. Capacity Testing

Objective: determine the maximum load the system can sustain while still meeting defined criteria.

Results help:
- plan infrastructure;
- set concurrency caps or rate limits;
- forecast growth;
- decide when to scale;
- establish safety margins.

Capacity is not a single permanent number. It depends on workload, data, configuration, dependencies, and chosen latency/error criteria.

### 5.8. Baseline and Comparative Testing

- **Baseline testing:** measure performance under a defined configuration/workload as a reference point.
- **Comparative testing:** compare two builds, configurations, or architectures under equivalent conditions.

For example, after query optimization, compare p95, throughput, CPU, and database I/O between before/after builds with matching data and workload. Never conclude an improvement from a single run if environments or traffic differed notably.

### 5.9. Quick Comparison Table

| Test Type | Primary Question | Load Characteristic |
|---|---|---|
| Load | Can the system handle expected load? | Target load levels |
| Stress | How does it degrade and recover under overload? | Escalating beyond design limits |
| Spike | How does it react to sudden surges/drops? | Rapid increases/decreases |
| Endurance / Soak | Does it degrade over long runs? | Extended duration |
| Scalability | Does adding resources improve capacity? | Varying resources and load |
| Volume | How does large data size impact behavior? | Large data volume |
| Capacity | What maximum load still satisfies criteria? | Ramping to the limit |
| Baseline / Comparative | Is the new build/config better or worse? | Controlled measurement conditions |

## 6. Building a Representative Workload Model

A test can send thousands of requests yet fail to represent real users if it only repeats one endpoint with identical data.

A **workload model** describes how work arrives and executes:
- user or client groups;
- ratio of each journey;
- request rate or concurrent sessions;
- think time between actions;
- test duration and ramp stages;
- data and data distribution;
- retry, timeout, and dependency error behavior.

### 6.1. Analyzing Journeys and Transaction Mix

Store example:
- 60% visits browsing products;
- 25% searching/filtering;
- 10% adding to cart;
- 4% starting checkout;
- 1% confirming orders.

These ratios are illustrative. Pull numbers from analytics, access logs, business teams, or stakeholder-confirmed assumptions. Do not generate 100% checkout traffic if production is mostly reads—unless your specific goal is stressing the checkout path.

### 6.2. Closed Workload vs. Open Workload

**Closed workload model:** fixes the number of concurrent users/sessions. A user finishes a journey before starting the next loop, usually with think time. When the system slows down, users generate new requests more slowly.

**Open workload model:** fixes the rate of arriving work independently of previous processing times, e.g., 200 requests/second. When the server slows down, requests keep arriving and queues grow.

The two models answer different questions:
- Closed models fit a fixed pool of concurrent interactive sessions.
- Open models fit systems receiving traffic by external arrival rate, events, or upstream services.

Choosing the wrong model can underestimate or overestimate real load. Explicitly document how the tool generates load.

### 6.3. Think Time and Pacing

Real users do not fire requests continuously with zero pause. They read pages, enter fields, inspect results, and decide next steps. **Think time** simulates this delay.

- Think time set too low makes the workload behave more like bots than humans.
- Think time set too high can drive request rates below expectations.
- Pacing controls intervals between transaction iterations or journey start times.

State whether think time is fixed or randomized over a range, and why the simulation is representative.

### 6.4. Load Data Needs Realistic Distribution

If every virtual user hits one product ID or one account, tests may create artificially high cache hits, abnormal locks, or data contention unlike production.

Consider:
- count of users/accounts/products/orders;
- hot vs. cold data ratio;
- tenant distribution;
- payload sizes;
- expected cache hit rates;
- data states;
- data creation and cleanup procedures;
- permissions and safety limits.

Synthetic data should match production structure and distribution, avoiding unnecessary use of real personal data.

### 6.5. Sample Load Model

| Parameter | Assumed Value | Meaning |
|---|---:|---|
| Virtual users | 300 | Concurrent user sessions in a closed model |
| Think time | 2–6 seconds | Pause between actions |
| Arrival rate | 150 requests/second | Applicable only if using a corresponding open model |
| Test duration | 20 minutes steady state | Stable measurement window |
| Ramp-up | 5 minutes | Gradual load increase to target |
| Transaction mix | 60/25/10/4/1 | Journey ratios described above |
| Dataset | 10,000 accounts, 100,000 products | Reduce contention and simulate data scale |
| Acceptance | p95, p99, error rate, throughput | Decision criteria |

Do not configure VU count and arrival rate simultaneously as though independent if the tool supports only one model. Document the exact configuration actually used.

## 7. Preparing Environments and Testing Tools

### 7.1. Meaningful Comparable Environments

A performance test environment should document:
- application version and database schema;
- node count, CPU, RAM, autoscaling;
- database type, connection pool, indexes;
- cache and configuration;
- network, region, latency to dependencies;
- mocked vs. sandboxed services;
- container limits, quotas, and rate limits;
- load generator setup.

If staging is much smaller than production, results can still compare builds within staging, but never extrapolate directly to production capacity without a calibrated scaling model.

### 7.2. Load Generators Can Become Bottlenecks Too

Load-generation tools need sufficient capacity:
- generator CPU/RAM stays unsaturated;
- network has adequate bandwidth;
- sufficient sockets/connections;
- scripts do not consume excessive CPU;
- multiple generators synchronized if needed;
- system clocks synchronized when correlating traces.

If a generator caps out at 80 requests/second despite a 200 RPS target, the target system looks lightly loaded and results are invalid. Monitor generator metrics alongside SUT metrics.

### 7.3. Choosing Tools by Protocol and Question

Tools may support:
- HTTP/API load testing;
- browser-based performance;
- protocol-level testing;
- message queue and event workloads;
- database benchmarking;
- mobile/network performance;
- profiling and tracing.

Choose based on protocol, workload simulation capability, CI integration, percentile capture, distributed load generation, data management, and result export—not merely tool popularity.

### 7.4. Safety Controls

Before running:
- confirm the exact target environment;
- verify endpoints and accounts;
- set load caps and time limits;
- notify operations teams;
- define emergency stop conditions;
- use sandboxes or test data;
- prevent sending real emails/SMS/payments;
- verify cleanup and rollback;
- ensure the load generator cannot accidentally call unauthorized external systems.

Performance tests can cause real overloads. Manage risk like a controlled operational change.

## 8. Designing and Executing a Performance Test

### 8.1. Step 1: Define the Question and Scope

Examples:
- Does the search API sustain 200 RPS?
- Does checkout handle 100 concurrent transactions?
- Can workers process 5,000 messages/minute?
- After 6 hours of steady load, does memory climb continuously?

Each test needs a primary question, relevant metrics, and decision criteria.

### 8.2. Step 2: Define Workload and Acceptance Criteria

Record:
- journeys and transaction mix;
- user concurrency or arrival rate;
- ramp-up, steady-state, ramp-down;
- think time and retries;
- dataset sizes;
- latency percentiles, throughput, error rates;
- resource utilization and saturation;
- duration limits and stop conditions.

### 8.3. Step 3: Prepare and Verify Data

- Generate accounts and data with realistic distributions.
- Ensure data is not improperly shared/colliding.
- Clarify cold vs. warm cache state.
- Seed large datasets for volume tests.
- Provide repeatable setup and cleanup.
- Verify the generator builds valid payloads.

### 8.4. Step 4: Warm-Up and Small Dry Run

Before formal measurement:
- verify connectivity and scripts;
- run with a few users to confirm behavior;
- warm up JVM/runtime/caches if appropriate;
- verify metrics and traces arrive;
- confirm load generator headroom;
- confirm business results are accurate.

Exclude the warm-up phase from steady-state measurements if the goal is measuring steady state; if slow startup affects real users, measure startup/cold-start separately.

### 8.5. Step 5: Ramp-Up, Steady State, and Ramp-Down

- **Ramp-up:** raise load gradually to observe behavior and avoid artificial spikes, unless running a spike test.
- **Steady state:** hold target load long enough to collect stable samples.
- **Ramp-down:** reduce load cleanly and observe resource release, queue drainage, and recovery.

A test can fail during ramp-up; save the full timeline to identify when degradation began.

### 8.6. Step 6: Repeat and Control Variability

Results can be affected by:
- noisy neighbors;
- autoscaling;
- cache states;
- background jobs;
- network conditions;
- data skew;
- garbage collection;
- time of day.

Repeat tests under equivalent conditions, reporting medians/ranges or distributions where appropriate. Never discard a bad run just because it looks unexpected; investigate whether it is environmental noise or real instability.

### 8.7. Step 7: Collect Evidence

Save:
- test scripts and versions;
- workload parameters;
- build/configuration;
- timestamps and test windows;
- latency histograms/percentiles;
- throughput and error breakdowns;
- CPU, memory, GC, disk, network;
- database metrics, locks, slow queries;
- queue depth/lag;
- relevant traces and logs;
- data/transaction states;
- alerts and environment changes during execution.

## 9. Reading Results and Locating Bottlenecks

A **bottleneck** is the component or resource constraining overall system throughput or speed under specific conditions.

### 9.1. Look Beyond a Single Dashboard

If p95 rises, align metrics on the same timeline:
- request rate;
- successful throughput;
- p50/p95/p99;
- error rate;
- CPU and memory;
- thread/connection pools;
- database query latency/locks;
- queue depth;
- dependency latency.

Time correlation suggests where to investigate, yet does not prove causation alone. Use traces, profiling, or isolating experiments.

### 9.2. Common Bottleneck Patterns

| Symptom | Possible Causes | Further Evidence |
|---|---|---|
| High CPU, rising latency | CPU-heavy algorithms, serialization, encryption, contention | CPU profiles, flame graphs, thread dumps |
| Low CPU, requests waiting | I/O, locks, connection pools, slow dependencies | Traces, wait events, pool metrics |
| Continuously rising memory | Leaks, unbounded caches, object retention | Heap profiles, GC logs, memory trends |
| Increasing GC pauses | Heap pressure, allocation rate, object churn | GC metrics, heap analysis |
| Slow database | Missing indexes, locks, exhausted connections, I/O | Query plans, slow queries, lock waits |
| Growing queue depth | Consumers lagging behind producers, poison messages | Queue lag, consumer throughput, retry counts |
| Network spikes or packet loss | Oversized payloads, retransmissions, bandwidth caps | Network metrics, packet/connection telemetry |
| Flat throughput, rising latency | Saturation in a component | Resource metrics, queues, and traces |
| Only p99 spikes | Some requests hit cache misses, locks, GC, or slow dependencies | Tail traces, grouping by route/tenant |
| All APIs slow simultaneously | Shared gateway, database, or common dependency | Cross-service traces, shared resource metrics |

These are investigative hints, not automated diagnostic rules.

### 9.3. Using Traces to Decompose Time

An end-to-end request might contain spans:
- gateway: 10 ms;
- order service: 35 ms;
- database: 220 ms;
- payment provider: 80 ms;
- serialization/network: 25 ms.

Total is ~370 ms if sequential without overlap. If the database dominates, optimizing browser CSS will not fix the backend bottleneck. If spans execute in parallel, you cannot simply add durations; inspect the trace topology.

### 9.4. Confirming Bottlenecks via Controlled Experiments

Example hypothesis: a missing database index drives up p95.

You can:
1. Save a baseline with current build, dataset, and workload.
2. Capture query plans, rows scanned, locks, and I/O.
3. Add the index in a test branch/environment per design.
4. Rerun the exact same workload and equivalent data.
5. Compare latency, throughput, CPU, I/O, and write cost.
6. Verify the index does not materially slow writes or bloat storage.

Do not celebrate lower p95 while ignoring degraded write throughput or other strained resources.

## 10. Tail Latency and Distributed System Issues

In multi-service architectures, one request may call many dependencies. Even if each dependency is usually fast, tail latency can severely delay end-to-end completion.

### 10.1. Tail Latency

**Tail latency** is delay in the upper tail of the distribution, typically seen at p95, p99, or higher percentiles. A small fraction of very slow requests can heavily degrade user experience and critical transaction SLAs.

Causes:
- GC pauses;
- lock contention;
- cache misses;
- noisy neighbors;
- queueing;
- retries;
- network retransmissions;
- slow dependencies;
- skewed shards or tenants.

### 10.2. Retries Can Amplify Load

When a service slows down, client retries multiply incoming requests, pushing the service deeper into overload. This is retry amplification.

Examine:
- do retries have caps and backoff?
- is jitter applied to avoid synchronized retry storms?
- are requests idempotent?
- are caller timeouts aligned with dependencies?
- do circuit breakers/rate limits engage?
- are retries counted in workload and error breakdowns?

Never add retries to mask a slow dependency without assessing load impact.

### 10.3. Coordinated Omission

In closed-loop load models, the generator only sends the next request after the prior one finishes. When the server stalls, the generator slows itself down and fails to record requests that would have arrived during the stall under an independent arrival rate. This can make reported latency look much lower than real-world experience under open traffic.

This phenomenon is known as **coordinated omission**. To mitigate it:
- choose an open-loop model when testing fixed arrival rates;
- understand how the tool schedules requests and records histograms;
- check missed/late scheduled iterations;
- clearly report the load model and measurement limitations.

Not every test needs to be open-loop; choose according to real traffic patterns and the question being asked.

## 11. Performance Testing Across Different Layers

| Layer | Question | Examples |
|---|---|---|
| **Frontend / browser** | Do users see content quickly and interact smoothly? | LCP, INP, CLS, asset loading, JavaScript execution |
| **API / service** | What latency/throughput does the endpoint meet? | RPS, p95/p99, error rate |
| **Database** | What data/load can queries and transactions sustain? | Query latency, locks, IOPS, connections |
| **Cache** | How do hit ratios and invalidation affect speed? | Hit/miss, evictions, stale data |
| **Message / worker** | Do queues process as fast as messages arrive? | Queue lag, message throughput, processing time |
| **Mobile / client** | How does the app consume device resources and respond? | Startup time, memory, CPU, battery, network |
| **End-to-end** | What duration and completion rate does the full journey achieve? | Search-to-book, checkout completion time |

Frontend metrics like LCP, INP, and CLS measure distinct experience aspects; they do not replace API latency. State clearly which metrics and measurement points are used.

## 12. Analyzing a Performance Test Example

### 12.1. Context

An appointment lookup API serves both customer and staff apps. Illustrative targets:

- steady load of 120 requests/second for 15 minutes;
- p95 ≤ 350 ms;
- p99 ≤ 800 ms;
- technical error rate < 0.5%;
- successful throughput ≥ 118 requests/second;
- no lost or mismatched appointment data;
- database connection pools and queues do not remain saturated.

### 12.2. Hypothetical Results

| Metric | Target | Result |
|---|---|---|
| Offered load | 120 RPS | 120 RPS |
| Successful throughput | >= 118 RPS | 113 RPS |
| p50 latency | Tracked | 110 ms |
| p95 latency | <= 350 ms | 620 ms |
| p99 latency | <= 800 ms | 1,450 ms |
| Technical error rate | < 0.5% | 1.8% |
| App CPU | Below operational threshold | 55% |
| DB connection pool | Unsaturated | 98% utilized, wait rising |
| Data correctness | No lost/wrong appointments | No errors found in checked sample |

Results miss targets even though application CPU is only 55%. The database connection pool is nearly exhausted and wait times are rising; this is a prime investigative lead. Still, traces and database metrics are required to confirm whether connections are held too long by queries, transactions, locks, or pool configuration.

### 12.3. Evidence-Based Conclusion

You can report:
- offered load reached 120 RPS;
- successful throughput was only 113 RPS;
- p95/p99 and error rate exceeded thresholds;
- DB pool showed signs of saturation;
- data correctness held across the checked sample, though this does not prove integrity across all data;
- connection wait and query traces must be analyzed before proposing changes.

Never conclude "the server still has spare CPU, so just add CPU". Current evidence points toward a database access bottleneck, while the exact root cause still requires verification.

## 13. Common Mistakes in Performance Testing

| Mistake | Consequence | Fix |
|---|---|---|
| Measuring only average latency | Hides slow tail requests | Inspect p50/p90/p95/p99 and histograms |
| Using VU count as sole load representation | Unknown real request rate and journeys | Record VUs, think time, arrival rate, and transaction mix |
| Hitting only one endpoint | Fails to represent real workloads | Build mixed workloads across journeys |
| Using tiny datasets | Artificial cache hits; unrealistic queries and indexes | Seed representative datasets |
| Skipping warm-up or mixing warm-up with steady state | Mixes cold-start and steady-state numbers | Measure startup and steady state separately |
| Bottlenecked load generator | Generated load falls short of target | Monitor generators and distribute across nodes if needed |
| Ignoring correctness checks | High throughput with corrupted data | Run business assertions and post-test reconciliation |
| Running on vastly different environments | Invalid extrapolation to production | Document configuration and calibrate carefully |
| Running only once | Environment noise weakens conclusions | Repeat runs and compare distributions and conditions |
| Escalating load without stop conditions | Can cause outages cascading to other systems | Enforce load caps, monitoring, and stop runbooks |
| Watching only CPU | Misses pools, locks, queues, I/O | Measure saturation across all critical components |
| Retrying just to pass tests | Masks latency/errors and amplifies load | Analyze retries, timeouts, and idempotency separately |
| Concluding from a percentile with too few samples | Unstable results | Increase observation counts and state statistical limits |

## 14. Reporting Performance Test Results

A report should let readers understand measurement conditions, outcomes, pass/fail status, bottlenecks, and limitations.

### 14.1. Report Structure

~~~text
1. Objectives and Scope
   System/API/journeys tested
   Performance questions to answer

2. Environment
   Build, app/DB/cache configuration
   Network, dependencies, load generator
   Differences compared to production

3. Workload
   Test type
   VU or arrival rate
   Think time, transaction mix, data
   Ramp-up, steady state, ramp-down

4. Criteria
   p95/p99, throughput, error rate
   Resource budgets and correctness conditions

5. Results
   Offered load and successful throughput
   Latency distribution
   Error breakdown
   CPU, memory, DB, network, queues

6. Analysis
   Evidence-backed bottlenecks
   Open hypotheses
   Baseline/build comparison

7. Conclusion and Actions
   Pass/fail against criteria
   Residual risks
   Owners, next steps, and retest conditions
~~~

### 14.2. Distinguishing Pass, Fail, and Insufficient Evidence

- **Pass:** all mandatory criteria within defined scope and conditions are met with reliable evidence.
- **Fail:** at least one mandatory criterion is missed or a failure invalidates results.
- **Insufficient evidence:** generator failed to reach target load, wrong environment, flawed data, missing metrics, or sample size too small to conclude.
- **Blocked:** unable to execute due to dependencies, permissions, or safety conditions.

Never convert "insufficient evidence" into a pass. If a criterion cannot be measured, state the limitation clearly and let the authorized decision maker choose next steps.

### 14.3. Example Report Summary

> **Result: Fail.** The 120 RPS workload was sustained for 15 minutes. Successful throughput reached 113 RPS against a minimum target of 118; p95 was 620 ms and p99 was 1,450 ms, both exceeding thresholds. DB connection pool utilization approached exhaustion and wait times rose in the same window. Traces are currently insufficient to confirm root cause; recommend inspecting connection hold times, query plans, and lock waits, then rerunning the identical workload on the same configuration.

## 15. Practice Exercise: Evaluating Scheduling API Performance

### Context

A scheduling application has three journeys:
- search open time slots;
- view doctor details;
- book an appointment and receive confirmation.

The team sets load targets:
- 70% slot search requests;
- 25% detail views;
- 5% appointment bookings;
- 200 RPS total for 20 minutes;
- search p95 under 400 ms;
- booking p95 under 700 ms;
- technical error rate under 0.5%;
- no two customers receive the same single slot.

Hypothetical results:
- offered load: 200 RPS;
- successful throughput: 194 RPS;
- search p95: 320 ms;
- booking p95: 1,100 ms;
- booking p99: 2,800 ms;
- technical error rate: 0.3%;
- database lock waits surged during booking operations;
- one instance occurred in test data where two requests received the same slot.

### 15.1. Tasks

1. Conclude which criteria passed and failed.
2. Explain why a low error rate does not mean the system meets requirements.
3. List additional metrics and traces needed to investigate slow bookings.
4. Propose at least three hypotheses for rising lock waits.
5. Design a concurrency test to verify the invariant that each slot is booked only once.
6. State safety precautions when rerunning stress or concurrency tests.
7. Write a brief conclusion for the release owner, explicitly noting evidence limits.

### 15.2. Suggested Answers

**Criteria:**
- Offered load passed.
- Search p95 passed at 320 ms vs. 400 ms threshold.
- Booking p95 failed because 1,100 ms exceeds 700 ms.
- Technical error rate met the 0.5% threshold, yet failed to reflect the duplicate-slot business error.
- Successful throughput of 194 RPS must be evaluated against any throughput target if defined; the prompt stated no separate threshold.
- Single-slot invariant failed because two requests booked the same slot.

**Additional metrics needed:**
- per-request and per-transaction traces;
- query latency, lock waits, deadlocks;
- connection pool waits;
- transaction duration and isolation level;
- queues, retries, and conflict counts;
- database CPU/I/O;
- latency distribution by endpoint and slot type.

**Hypotheses:**
- Missing unique constraint or proper locking mechanism.
- Transactions holding locks too long.
- Two requests reading the open slot before one commits.
- Unsuitable index causing broad lock ranges.
- Retries after conflicts causing non-idempotent behavior.

**Concurrency test:**
- Seed exactly one open slot.
- Send multiple independent concurrent requests from distinct customers.
- Capture responses, appointment records, slot states, and events.
- Expected: at most one booking succeeds; remaining requests receive conflict/slot unavailable per contract; never two bookings or confirmations for the same slot.
- Run repeatedly with isolated data and distinct correlation IDs.

**Safety:**
- Use only test environments and test accounts.
- Cap RPS, duration, request counts, and set stop conditions.
- Notify operations; avoid sending real SMS or calling unauthorized external services.
- Clean up test bookings and verify no real bookings/notifications remain.

**Sample conclusion:**

> Release targets are not met: the search endpoint achieved its p95 target, but appointment booking exceeded thresholds and concurrency checks detected a slot-uniqueness violation. A low technical error rate does not rule out severe business defects. Investigate transaction/locking and unique constraints, add concurrency tests, then rerun the mixed workload and reconcile data before reconsidering release.

### Self-Check Questions

1. How does performance testing differ from load testing?
2. Why are p95 and p99 usually more informative than averages for evaluating experience?
3. How does successful throughput differ from offered load?
4. Is concurrency always equal to requests/second?
5. Distinguish load, stress, spike, and endurance tests.
6. Why do we need a representative workload model and transaction mix?
7. How does a closed workload differ from an open workload?
8. How can a load generator distort results?
9. What can cause low CPU alongside high latency?
10. What is coordinated omission and when should you watch for it?
11. Why must correctness be checked alongside performance?
12. How should a test that fails to reach target load be reported?

**Answer guidelines:** (1) Performance testing is the broad category; load testing is a subtype under expected load. (2) Percentiles reveal the slow tail that averages hide. (3) Offered load is what was sent; successful throughput is what completed accurately over time. (4) No; concurrency is active jobs in flight, while RPS is arrival/completion rate. (5) Target load, beyond limits, sudden surges, and sustained duration. (6) So results reflect real behavior, data, and journey ratios. (7) Closed depends on session count and think time; open sets arrival rates independent of prior processing times. (8) Saturated generators make real load lower than targeted or skew latency readings. (9) Database waits, locks, pools, network, queues, or dependencies. (10) A closed-loop generator slowing down when the server stalls, missing requests that should have arrived. (11) High speed with corrupted data is not high quality. (12) Insufficient evidence or blocked depending on cause—never report as pass.

## 16. Checklist Before, During, and After a Performance Test

**Before Running**
- [ ] Are test questions and scope clear?
- [ ] Are latency percentile, throughput, error rate, and resource budget targets defined?
- [ ] Does the workload model reflect journeys, arrival rate/VUs, think time, and transaction mix?
- [ ] Are data and dataset sizes representative?
- [ ] Are environment, build, configuration, and dependencies documented?
- [ ] Does the load generator have sufficient capacity?
- [ ] Are warm-up, ramp-up, steady state, and measurement duration defined?
- [ ] Are load caps, stop conditions, and operational notifications in place?
- [ ] Are correctness and side-effect checks included?

**During Execution**
- [ ] Is offered load reaching target?
- [ ] Are latency distribution, throughput, and error breakdowns being captured?
- [ ] Are CPU, memory, GC, disk, network, DB, pools, and queues being observed?
- [ ] Is the generator becoming saturated?
- [ ] Are environment changes or background tasks distorting results?
- [ ] Are stop conditions active if safety limits are breached?

**After Execution**
- [ ] Were results compared against acceptance criteria?
- [ ] Was successful throughput distinguished from sent requests?
- [ ] Are bottlenecks supported by evidence or still hypotheses?
- [ ] Were scripts, builds, configs, workloads, and raw evidence saved?
- [ ] Did comparative runs share equivalent conditions?
- [ ] Were data correctness, duplicates, and lost transactions verified?
- [ ] Are environment limitations and unmeasured parts clearly stated?
- [ ] Are next steps, owners, and retest conditions defined?

---

**Takeaways:** Performance testing answers three connected groups of questions: **how fast the system responds, how much work it processes, and how it consumes resources**. Select the right test type, load model, and data; measure percentiles, throughput, error rates, and saturation signals; watch both the load generator and dependencies; and use traces and controlled experiments to locate bottlenecks. Results are trustworthy only when measurement conditions are documented, business behavior remains accurate, and evidence limitations are openly disclosed.
