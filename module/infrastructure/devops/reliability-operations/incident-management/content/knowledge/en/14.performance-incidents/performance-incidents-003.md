# Responding to Sudden Traffic Spikes and Unforecasted Load

A flash sale starts at 09:00. Operations forecast a peak of roughly **700 checkout transactions/second**, yet within minutes the system records **1,200 valid checkouts/second**, plus hundreds of retry requests. The API still returns some HTTP 200 responses, yet p99 latency climbs, the database connection pool saturates, and the order confirmation queue piles up. Autoscaling is enabled, yet adding pods does not fix a database bottleneck. Should the team scale capacity, shed load, rate-limit, shift traffic, enable graceful degradation, or pause accepting orders?

No single move fits every traffic surge. You must separate **real demand**, **retry requests**, **admission capacity**, **completion capacity**, **business success**, and **impact on individual user cohorts**. One action might bring CPU down while hitting thousands of customers with HTTP 429. Another might accept more orders while driving backlog, timeouts, and duplicate-record risks sharply higher.

This lesson belongs to the **Performance Incidents** chapter in **DEVOPS_INCIDENT_MANAGEMENT**. The goal is not merely optimizing throughput, but building capabilities across detection, severity classification, Incident Command coordination, mitigation and recovery verification, emergency communication, blameless postmortems, runbook updates, and drills for load exceeding forecast.

**Learning objectives:** After this lesson, you will be able to recognize traffic spikes and capacity incidents; trace load flow from client to dependencies; evaluate bottlenecks, impact, and headroom; select among load shedding, backpressure, admission control, caching, retry control, autoscaling, or traffic shifting; organize response accountability; and confirm recovery via business outcomes rather than CPU alone.

## 1. Distinguishing Sudden Traffic Spikes from Capacity Degradation

A sudden jump in requests/second (RPS) can stem from very different causes:

| Situation | Observable Signs | Underlying Nature to Check |
|---|---|---|
| **Legitimate demand surge** | Users flood product pages, checkout, and search concurrently. | Forecasted level, seasonality, capacity per user journey. |
| **Known campaign under-forecasted** | Real load exceeds peak forecast; multiple regions or methods rise together. | Forecast assumptions, pre-provisioned capacity, downstream limits. |
| **Retry storm** | HTTP attempts grow faster than unique transactions/users. | Timeouts, retry policy, backoff, jitter, idempotency, amplification. |
| **Batch/jobs overlapping peak hours** | Database, queue, or IO load rises without matching user growth. | Batch schedules, priority levels, resource isolation. |
| **Abnormal/bot traffic** | Unusual request patterns; shifts in IP/client and endpoint distributions. | Authorized security analysis; avoid blocking real users by mistake. |
| **Serving capacity degradation** | Completion RPS drops even at steady demand; latency/queues rise. | Slow dependency, DB pool, GC, bad deploy, quota, or regional infra degradation. |
| **Telemetry distortion** | RPS jumps/drops due to instrumentation, routing changes, or counter resets. | Source, measurement point, labels, samples, ingestion lag. |

**Higher load is not automatically an incident.** If the system meets SLOs, business outcomes hold, and data integrity remains intact, high traffic may simply be a successful business event to monitor. Conversely, **RPS does not need to rise** for a capacity incident to occur: steady user volume paired with a slower dependency is enough to grow queues and fail transactions.

### Three Triage Questions

1. **Has incoming load genuinely increased?** Compare logical operations against request attempts, checking segments and baselines.
2. **Does serving capacity still keep up?** Compare accepted, completed, successful outcomes, latency, queues, and saturation.
3. **Who is being impacted?** Which user flows miss deadlines, get rejected, fail, or suffer data corruption?

The label “exceeded forecast” describes a gap between actual demand and plan. It does **not** by itself dictate severity: severity must reflect **current impact and risk**, not merely a traffic number above forecast.

## 2. Measure the Right Load Types Before Deciding

If one checkout transaction retries five times, the system may log **five HTTP requests** for **one purchasing intent**. Using total requests to estimate buyer volume warps the diagnosis.

| Metric | Meaning | Key Caveat |
|---|---|---|
| **Logical demand / unique operations** | Business operations users genuinely intend to complete in an interval. | One checkout with multiple attempts remains one logical checkout; requires safe identifiers. |
| **Offered load / ingress RPS** | Requests/attempts arriving at edge or service. | May include retries, bots, health checks, and internal traffic. |
| **Admitted/accepted rate** | Requests/work passing admission control for processing. | Measure rejections separately; never count blocked requests as successful. |
| **Completion throughput** | Requests/jobs finishing per second, potentially including successes and failures. | High completion RPS may consist mostly of fast-failing errors. |
| **Goodput** | **Accurate, unique, useful business outcomes** completed per second. | Far more important than attempt RPS for gauging impact. |
| **Rejection rate** | 429, 503, queue-full, and pre-processing rejections. | Intentional load shedding can still leave customers unable to complete tasks. |
| **In-flight / active concurrency** | Work currently executing or awaiting completion. | Rapid growth typically accompanies higher latency and resource pressure. |
| **Queue depth / oldest age** | Accepted work still waiting; age of oldest item. | Depth can drop via drops; check final outcomes and dead-letter queues. |
| **Latency p50/p95/p99** | Time distribution at defined measurement boundaries. | Timed-out/unfinished requests may be missing from histograms. |
| **Errors and deadline misses** | Failures or failure to complete within business deadlines. | State numerator/denominator, client timeouts, HTTP, and business errors. |

### 2.1. Inflow and Outflow Relationship

For a clearly scoped queue over a measurement interval:

\[
\Delta Q = N_{\text{accepted}} - N_{\text{departed}}
\]

This conservation law holds **only when** enqueues, dequeues, requeues, drops, cancellations, and cross-queue transfers are fully accounted for. You cannot compute **edge ingress − app completions** and call the remainder “queued requests” if rate limiting, branching, or retries exist.

In steady state, Little's Law takes the form:

\[
L = \lambda W
\]

Where **L** is average work inside the system, **λ** is average steady-state throughput, and **W** is average time spent in the system. For instance, a stable system completing 800 requests/s with 0.25 s average system time holds roughly **200** active requests on average.

If system time grows to 2 seconds while throughput genuinely holds at 800/s in steady state over the same boundary, average concurrency reaches **1,600**. That illustrates why slowdowns/waits exhaust connection pools. **Never apply Little's Law mechanically** during phases of continuously growing backlog, volatile traffic, or dropped measurement samples.

### 2.2. Ways Performance Can “Improve” Falsely

- A circuit breaker returns 503 in 20 ms: p95 of completed responses drops while **goodput collapses**.
- Rate limits reject 40% of requests: CPU drops, queues shrink, yet **40% of users may fail to complete checkout**.
- Most clients abandon the page: RPS drops, latency improves for remaining users, yet business harm rises.
- Turning off monitoring or shifting routes empties one region's metrics: **missing data is not recovery**.

Every mitigation decision therefore requires **multi-dimensional success criteria**, not “CPU under 70%” or “p95 turned green.”

## 3. Demand, Capacity, and Bottlenecks Shift Across Layers

A distributed application has no single “capacity = 1,000 RPS” valid for every request. One checkout costs more than a cache read; each logical checkout may fan out to APIs, databases, caches, payment providers, and background jobs.

~~~mermaid
flowchart LR
    C["Customers / partners<br/>logical operations"] --> E["CDN / Edge / WAF<br/>offered load"]
    E --> G["Gateway / admission<br/>accepted load"]
    G --> A["Checkout app<br/>concurrency, CPU"]
    A --> D["Database<br/>pool, locks, IO"]
    A --> P["Payment provider<br/>quota, timeout"]
    A --> Q["Queue / order-worker<br/>backlog, age"]
    Q --> B["Business result<br/>accurate order"]
    P --> B
    D --> B
    G --> R["Controlled 429/503<br/>rejected demand"]
~~~

A bottleneck at the **database** means adding checkout pods increases DB connections, wait times, and degradation. A limit at the **payment provider** does not automatically expand when you add compute instances. A **global quota** does not necessarily equal the sum of regional quotas.

### Bottleneck Identification Matrix

| Layer | Signs | Verify | Do Not Assume |
|---|---|---|---|
| **Edge/CDN/WAF** | Rising rejections, high cache misses, requests never reach app. | Edge 429/403/5xx, legitimate traffic, cache hit, network. | Zero app errors means users are healthy. |
| **API gateway** | High connections/in-flight, upstream timeouts, admission queues. | Timeout budgets, routes, pools, rejection rate. | Scaling the app fixes gateway failures. |
| **Application** | CPU, GC, thread pool, event loop lag, pod saturation. | CPU throttling, limits, profiles, concurrency, errors, per-pod traffic. | High CPU is the ultimate root cause. |
| **Database** | Pool wait, lock time, slow queries, WAL/replica lag, IO saturation. | Active connections, query shapes, transaction duration, consistency. | Raising pool max endlessly increases DB throughput. |
| **Cache** | Miss bursts, stampedes, evictions, memory pressure. | Hit rate, key distribution, TTL expirations, origin backend rate. | Caching all data is safe. |
| **Queue/worker** | Growing depth, oldest age, retries/dead-letters. | Enqueue/dequeue/completion, poison messages, worker budgets. | Falling queue depth guarantees accurate completion. |
| **Vendor/dependency** | Third-party timeouts/429/quotas. | Contract limits, rate limits, provider status, retries. | Scaling internal services bypasses vendor quotas. |
| **Telemetry pipeline** | Missing series or sudden sample shifts on dashboards. | Scrape lag, counter resets, routes/labels, sampling. | Empty charts mean errors stopped. |

**Tracing along the transaction path** (client → gateway → app → DB/vendor → worker → business outcome) exposes cascading effects. If login is healthy while checkout lags, focus on the impacted path rather than chasing the “highest CPU pod in the cluster.”

## 4. Classifying Traffic Surges: Forecasted, Unforecasted, and Abnormal

Before choosing a response, place the surge in context:

### 4.1. Planned High Load

For flash sales or ticket drops, the team knows the time and region of traffic growth. **Preparation outputs** should include forecasts in logical transactions, peak levels, load curves, dependency quotas, pre-scaling plans, cache warm-up, load tests, and on-call staffing. This is reliability readiness, not an incident while the service stays healthy.

### 4.2. Load Exceeding Forecast

Load can surpass even the **high-forecast bound** via viral social sharing, a major merchant launching an off-schedule promo, users refreshing pages, or retries. Compare **actual load vs forecast**, yet trigger emergency response based on **current or imminent SLO/business breaches with verifiable risk**.

### 4.3. Non-Legitimate User Load

Unusual request spikes may come from bots, scrapers, broken integrations, or attacks. SRE should partner with Security/Anti-abuse under **explicit policies and permissions**, avoiding blanket blocks on whole countries, ASNs, or customer groups without evidence. WAF/rate-limit rules need false-positive monitoring and safe unblocking paths for legitimate users.

### 4.4. Capacity Drop Turning Normal Load into “Overload”

A DB failover, connection leak, or deploy doubling per-request CPU can overload the system **with zero user growth**. If the team clings to a “traffic spike” label, the IC can miss the capacity regression. Separate two axes on dashboards: **demand** vs **serving capacity/goodput**.

## 5. Detecting and Classifying Severity by Impact

There is no universal rule like “RPS 30% above forecast is SEV1.” Services differ in SLOs, deadlines, and risk. To decide whether to declare an incident, evaluate:

- **User impact:** rate of incomplete, overdue, rejected, or data-corrupted operations.
- **Scope:** regions, tenants, endpoints, payment methods, key partners.
- **Trajectory:** whether error rates, p95/p99, backlog, rejections, and saturation are worsening or stabilizing.
- **Time until loss of control:** oldest queue age approaching deadlines, pools nearing exhaustion, vendor quotas near ceiling.
- **Data and financial consequences:** duplicate transactions, inconsistent order states, missed settlement batch windows.
- **Mitigation options:** fallbacks, load-limiting levers, rollback reversibility, real remaining headroom.

### Illustrative Observations and Initial Decisions

| Observation | Initial Action | Caveat |
|---|---|---|
| Load up 80%, latency/errors within SLO, goodput keeps up. | Heighten monitoring, check headroom; not necessarily an incident. | Never treat high RPS alone as proof of degradation. |
| Checkout p99 up 10x, deadline-missed transactions rising sharply. | Triage impact and declare/escalate per policy. | Can be severe even when HTTP 5xx stays low. |
| Database pool saturated, queue age climbing by the minute, orders stuck. | Activate Incident Command, shed load, isolate bottleneck. | Do not wait for every request to time out before acting. |
| One region heavily rate-limited, others healthy. | Assess severity by impacted region/cohort. | System-wide averages can hide small cohorts. |
| Some transactions processed twice during retry storm. | Trigger appropriate data/payment risk response. | Do not wait for percentile sample minimums. |

**Severity can be adjusted** as new scope emerges. The IC must separate “exceeded forecast” from “current impact” in updates to avoid exaggerating or understating severity.

## 6. Emergency Triage Loop in the First 10 Minutes

Ten minutes is an **illustrative coordination frame**, not a mandatory SLA. In severe incidents, several steps run in parallel.

1. **Verify the signal:** is telemetry intact, using identical measurement points, enough samples, and compared against baseline/forecast?
2. **Identify affected users:** logical checkout success, deadline misses, 429/503, client timeouts, regions, tenants.
3. **Separate real demand from retries:** unique operations vs HTTP attempts vs retries per operation.
4. **Locate the limiting bottleneck:** CPU throttling, thread pool, DB pool wait, queue age, vendor quota, edge rejections.
5. **Log source and growth rate:** dashboards, traces, deploy/change events, estimated impact start time, detection time.
6. **Activate command when warranted:** assign IC, Technical Lead, dependency owners, Communications Lead, Scribe, and update cadence.
7. **Pick safe “stop the bleeding” moves:** cap retries, isolate batches, prioritize critical flows, roll back changes when warranted, shed load with control.
8. **Set post-action measurement criteria:** goodput, rejection counts, p95/p99, timeouts, queue age, data integrity.

### Incident Command Role Split

| Role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Prioritizes UX stability and integrity; delegates, coordinates interventions, sets severity, manages state transitions and comms cadence. |
| **Technical Lead** | Isolates bottlenecks, forms evidence-based hypotheses and load-reduction plans, verifies effects and recovery guards. |
| **On-call/SME** | Executes authorized changes; surfaces telemetry for app, DB, cache, queue, network, and vendors. |
| **Capacity/platform owner** | Understands autoscaling, quotas, regional limits, scaling cost/latency, failover paths. |
| **Security/anti-abuse** | Assists if invalid traffic is suspected; guards against blocking legitimate users. |
| **Communications Lead** | Publishes impact, workarounds, service limits, and next update time per policy. |
| **Scribe** | Records impact/detection timestamps, states, hypotheses, decisions, actions, results, owners, and evidence sources. |

One person may wear multiple hats in smaller teams, yet every production change still needs **a clear owner and policy-compliant approver**. IC authority coordinates the incident; it does not automatically bypass data-safety approvals for DB or payment modifications.

## 7. Selecting Mitigations by Bottleneck, Not Habit

| Mitigation | When Useful | Risks or Limits | Verification of Success |
|---|---|---|---|
| **Pre-scale/scale app** | App CPU/workers are the bottleneck and downstream has headroom. | Slow warm-up; added connections overload DB; quotas. | Goodput rises, app latency drops, DB/vendor stay healthy. |
| **Cap retries, backoff + jitter** | Attempts outpace logical demand. | Fewer retries may fail some requests sooner. | Attempts/logical operation drop, on-time completion rises. |
| **Admission control / rate limit** | Backend must cap load to prevent full collapse. | Users rejected; fairness and UX affected. | Rejections transparently tracked, business priorities preserved, goodput steady. |
| **Load shedding / graceful degradation** | Protect core transactions by dropping lower-priority features. | Degraded features cannot be called fully recovered. | Priority impact drops and degraded scope is clearly stated. |
| **Backpressure / bounded queues** | Work can wait within deadlines and supports safe reprocessing. | Queue swells, latency accumulates, timeouts, consistency loss. | Queue age, backlog, and deadline misses stay bounded. |
| **Cache/CDN/stale fallback** | Repeat reads, cacheable data, saturated origin. | Staleness, cache stampede, authorization leaks, sensitive data. | Hit ratio rises, origin load falls, results remain policy-compliant. |
| **Pause non-essential batches** | Batches compete with checkout for CPU/IO/DB. | Background tasks lag, risking other deadlines. | Interactive goodput rises; backlog has owner and drain plan. |
| **Roll back feature/config** | Recent change raised per-request cost or retries. | Schema compatibility, sessions, in-flight data. | Metrics and business outcomes improve without secondary errors. |
| **Shift region / switch dependency** | One region/vendor degrades while fallback has capacity. | Overloading receiving region, consistency, quotas. | Both shifted and receiving cohorts meet criteria. |
| **Optimize hot query/index** | Specific query drives heavy locks/IO and change risk is low. | DDL/index builds can worsen DB congestion. | Query latency/locks drop; data and total load stay stable. |

**The same action can backfire** depending on the bottleneck. Growing a thread pool boosts throughput when the app lacks workers; it can also pile more DB-waiting requests onto a saturated database and worsen p99. Never blindly apply a “scale 2x immediately” runbook to every incident.

## 8. Admission Control and Load Shedding: Protecting the Core Without Hiding Impact

When demand exceeds capacity and immediate scaling is impossible, one option is **not accepting every request**. Controlled rejection beats letting the entire system hang, time out, and spiral into infinite retries. Nevertheless, rejections remain **user impact** and must be measured and communicated honestly.

### 8.1. Placing Admission Control Properly

- **Before heavy backends:** cap requests entering the app or jobs enqueued when queues near capacity.
- **By concurrency:** limit simultaneous tasks to keep connection or thread pools from exhausting.
- **By dependency:** restrict requests specifically toward quota-bound vendors/DBs rather than applying unnecessary global caps.
- **By user/tenant:** enforce fairness so one aggressively retrying partner cannot starve shared capacity.
- **By work priority:** protect money/critical-data transactions ahead of reporting, recommendations, or non-urgent recomputes.

### 8.2. Responses and User Experience

When intentionally shedding load, return outcomes aligned with API contracts and client retry behavior: **429** for rate limits or **503** for temporary unavailability. If returning `Retry-After`, ensure values match policy and avoid synchronizing all clients to retry **at the exact same instant**.

Never advise every client to “retry immediately”: a second synchronized burst can derail recovery. Clients and servers must align on **deadlines**, retry budgets, exponential backoff with jitter, and **idempotency** for writes.

### 8.3. Fairness Does Not Mean Blind Equal Distribution

A tenant with 10,000 logical operations and a tenant with 10 operations do not necessarily receive an identical flat 10 requests/s cap. Policies can account for contracts, business priority, and fairness, yet must be **pre-defined, explainable, and protective of vulnerable groups**. During an incident, the IC must note if prioritization shifts who is impacted.

### 8.4. Never Call the System Healthy Just Because Load Shedding Worked

Suppose 1,000 logical checkouts/s arrive, 750/s are admitted and succeed, and 250/s are rejected. The backend looks steady, yet **25% of legitimate demand goes unserved**. That is **partial mitigation**, insufficient on its own to declare checkout RESOLVED.

## 9. Retries, Timeouts, Circuit Breakers, and Bulkheads

Actual load can self-amplify once errors begin:

~~~mermaid
flowchart TD
    A["Dependency responds slowly"] --> B["Timeouts / deadline misses"]
    B --> C["Clients and services retry"]
    C --> D["Attempt rate climbs past logical demand"]
    D --> E["Pools, queues, and dependency overload"]
    E --> A
    E --> F["Goodput drops; impact spreads"]
    G["Retry budget + jitter + deadline"] -.-> C
    H["Circuit breaker / bulkhead"] -.-> E
~~~

### Control Mechanisms

1. **Budget-capped retries:** each logical operation gets a maximum attempt cap and overall deadline; prevent each layer from multiplying retries independently.
2. **Exponential backoff with jitter:** prevents synchronized retry waves when thousands of clients fail together; honor API contracts and `Retry-After`.
3. **Deadline propagation across layers:** a 3-second operation cannot grant each of five sequential dependencies a cumulative 3-second wait.
4. **Circuit breakers:** pause calls to failing dependencies under valid thresholds to protect pools and return deliberate degraded responses.
5. **Bulkheads/concurrency isolation:** keep one unhealthy dependency from exhausting workers or connections shared with healthy flows.
6. **Idempotency and write deduplication:** ensure retries never create duplicate orders or charges; resolve ambiguous “unknown if succeeded” states via business protocols.
7. **Track attempt-to-logical-operation ratio:** falling retries paired with rising logical success signals genuine load relief.

**Fail-fast is not always recovery.** Circuit breakers can improve completed-response p95 while raising error rates. Measure **goodput and on-time success rate** per cohort before declaring health.

## 10. Autoscaling and Capacity Expansion: Understand Latency and Limits

Autoscaling is valuable, yet **never delivers instant infinite capacity**. Whether using HPA, KEDA, cloud autoscalers, or custom controllers, verify:

| Factor | Question |
|---|---|
| **Scaling signal** | Does it scale on CPU, queue, concurrency, requests, or an SLI directly tied to the bottleneck? |
| **Detection lag** | How long do metric scraping, aggregation, and scaling decisions take? |
| **Provisioning time** | How long do pods/nodes/VMs take to boot, pull images, initialize, warm caches, and become truly ready? |
| **Scaling limits** | Max replicas, node pool quotas, IPs, CPU/memory quotas, licenses, and regional limits? |
| **Downstream headroom** | Can the DB, cache, message broker, and payment provider handle added concurrency? |
| **Scale-in** | Could premature shrink cause flapping, lose warm caches, or sever in-flight work? |
| **Data and sessions** | Does shifting regions/instances affect sticky sessions, consistency, or read-replica lag? |
| **Cost and policy** | Are emergency scaling budgets/approvals in place; who is authorized to raise caps? |

### 10.1. Why Can Scaling the App Make an Incident Worse?

Suppose the database sustains ~**650 write transactions/s** with the current query shape, while the app scales from 5 to 20 pods. If each pod opens additional connections and fires concurrent queries, DB lock waits, timeouts, and retries can climb. More app pods exist, yet **goodput cannot exceed write-path capacity**—and may drop.

In that case, **cut non-core work, cap DB concurrency, curb retries, and defer deferrable tasks**, while evaluating safe DB optimization or capacity expansion.

### 10.2. Pre-Scaling for Known Traffic Events

When sale hours are known, pre-provisioning avoids cold starts. Yet pre-scaling only works when **load tests mirror real request mix and dependencies**. A test hitting only cache-backed read APIs proves nothing about DB/payment write checkouts at the same RPS.

### 10.3. Cross-Region Traffic Shifting Without Losing Work

When shifting traffic to a standby region, verify **quotas, consistency, active sessions, idempotency, and replication lag**. Never declare region A load drop a success if region B begins timing out. Status pages and recovery guards must track **both user groups**.

## 11. Caching, CDNs, and Protecting Hot Backends

Caching sharply lowers load for **repeated reads**, though not every dataset may be served from cache.

### Useful Measures

- **CDN/static caching:** static assets, images, CSS/JS, and public content with suitable TTLs.
- **Application caching:** read results tolerant of bounded staleness, strictly keyed by tenant and authorization scope.
- **Request coalescing / singleflight:** on a hot-key miss, issue one backend fetch while concurrent callers wait on the same result.
- **TTL jitter:** prevent mass simultaneous expirations that trigger cache stampedes.
- **Stale-while-revalidate:** only where product semantics tolerate stale values and security policy allows.
- **Reasonable pre-warming:** warm caches/connections ahead of flash sales to avoid warm-up storms slamming the DB at peak.

### Risks to Control

Never blindly cache final payment states, balances, personal data, or strongly consistent records. For prices and inventory, define exact staleness tolerances to prevent overselling or displaying wrong prices. Cache keys must isolate tenants and permissions; broken keys can leak data across customers.

**Rising cache hit rate** does not prove recovery if checkouts still fail. Check origin load, business outcomes, consistency, and impact on **uncacheable** paths.

## 12. Queues and Backpressure: Deferring Is Not Solving

Queues absorb bursts when **work can wait** and solid async processing exists. Yet unbounded queues merely convert immediate errors into **latency debt**.

Suppose 900 jobs/s enter a queue while workers complete only 600 jobs/s over an interval, with negligible drops or requeues. Backlog grows by ~**300 jobs/s**, or **18,000 jobs per minute**. At steady rates, 10 minutes adds ~**180,000 jobs**. This illustrates steady-flow accounting.

### Measure More Than Queue Depth

| Signal | Why It Matters |
|---|---|
| **Enqueue/accepted rate** | How much work was accepted and promised execution? |
| **Completion throughput** | How much work actually finished accurately? |
| **Oldest message age / lag** | Is the oldest item approaching or past its deadline? |
| **Retries/dead-letter/drops** | Is queue depth “falling” simply because work was discarded or failed? |
| **Idempotency/dedup** | Is any transaction processed or charged twice? |
| **Deadlines and priorities** | Which work needs immediate results vs what can wait? |
| **Drain time estimate** | At current excess throughput, how long to clear backlog? Are assumptions stable? |

### Backlog Drain Time Estimate Formula

Given current backlog **Q**, average completion rate **μ**, average newly accepted work **λ**, and steady rates with **μ > λ**:

\[
T_{\text{drain}} \approx \frac{Q}{\mu-\lambda}
\]

For example, `Q = 30,000` jobs, workers complete 900 jobs/s, new arrivals are 600 jobs/s, giving a net drain rate of 300 jobs/s; the simplified drain time is ~**100 seconds**. This formula **does not hold when** rates fluctuate, job costs vary, or retries, dead-letters, and priority changes occur. During incidents, treat it as an **assumption-bounded estimate**, never a hard customer ETA.

To verify recovery, do not merely wait for queue depth to hit 0. Inspect **final business outcomes**, failed/missing/duplicate transactions, and dead-lettered or cancelled tasks.

## 13. Forecasting, Headroom, and Planning for Known Events

For marketing campaigns, sales launches, or month-end batches, base forecasts on **logical operations, request mix, and dependency capacities**, not merely last year's peak RPS.

### 13.1. Required Inputs

1. **Expected users/transactions** by hour, region, and journey type.
2. **Concurrency (burstiness)**, not just 5-minute averages; launches often spike within seconds.
3. **Request fan-out:** how many HTTP calls, queries, payment calls, and jobs does one logical checkout trigger?
4. **Retries and cache misses** under slow-dependency conditions.
5. **Per-bottleneck capacity:** app, DB, cache, broker, vendor quotas, network, region.
6. **Failover headroom:** if one region is lost, can surviving regions carry projected load?
7. **Autoscaling/pre-warm latency**, plus cloud/provider quota-increase lead times.
8. **SLOs and load-shedding thresholds**, rollback plans, approvers, and comms cadence.

### 13.2. Headroom Is Not One Universal Percentage

If **verified** effective capacity is 1,000 logical checkouts/s for the same workload and peak forecast is 700/s, the absolute margin is **300/s**, which is **30% of capacity** or ~**42.9% above forecasted demand**. Always state the denominator when citing “30% headroom.”

Yet effective capacity shifts if request mix tilts toward cards, cache misses climb, providers tighten quotas, or a region drops. **Capacity tests must represent reasonable worst cases**, never extrapolating light read throughput to complex write transactions.

### 13.3. Pre-Event Readiness Practice

| Stage | Deliverables |
|---|---|
| **Pre-campaign** | Forecasts with low/base/high scenarios, bottleneck maps, journey-level capacity tests. |
| **Pre-peak** | Pre-scaling/warm-up, confirmed quotas, dashboards, owners, rollback/admission-control policies. |
| **During event** | Monitor logical demand, goodput, saturation, rejections, and per-cohort SLOs; keep comms cadence. |
| **At guard threshold** | Execute runbook load shedding, prioritization, or failover; log owner and impact. |
| **Post-event** | Compare forecast vs actual, review incident timelines, assign action items, re-test mitigations, update assumptions. |

## 14. End-to-End Scenario: Flash Sale Checkout Exceeding Forecast

**Hypothetical scenario:** Ticket/order sales open at 09:00. Peak forecast is **700 logical checkouts/s**. In pre-event load testing, the database write path held steady at ~**850 logical operations/s** for the tested mix. On launch day, valid demand reaches **1,200 logical checkouts/s**; client retries and fan-out push ingress attempts well above logical demand. Figures and timestamps are **instructional examples**, not data from a live system.

### 14.1. What Does the Dashboard Show?

| Metric | Pre-Campaign Normal | 09:06 — During Incident | After First Mitigations |
|---|---:|---:|---:|
| **Logical checkout demand** | 400/s | 1,200/s | 1,200/s |
| **HTTP attempt ingress** | 450/s | 1,800/s | 1,300/s |
| **Admitted logical checkouts** | ~400/s | ~900/s | ~750/s |
| **Business goodput** | ~398/s | ~520/s | ~735/s |
| **Rejection/deferred demand** | Very low | Rising, needs breakdown | ~450/s not served immediately |
| **p95 checkout on successful requests** | 250 ms | 2,400 ms | 450 ms |
| **Client timeouts / deadline misses** | Within baseline | Spiking sharply | Down clearly, not zero |
| **Queue age** | Stable | Rising continuously | Slowing/falling on priority flow |
| **Database pool wait** | Low | High | Dropping after concurrency cap |

**Explanation:** Accepting ~900 logical operations/s **does not mean 900 transactions/s complete**. Many stall or fail, leaving goodput near 520/s. After admission control and retry limits, the system admits ~750/s immediately yet finishes ~735/s usefully: UX improves for admitted users while ~450/s of valid demand **goes unserved immediately**. This is **partial mitigation**, not full recovery.

**HTTP attempt ingress** differs from logical demand due to retries, sub-calls, or health checks depending on measurement placement. Never subtract those two numbers directly to deduce exact queue counts.

### 14.2. Response Timeline

| Time (UTC+07:00) | Observation / Decision | Operational Output |
|---|---|---|
| **08:40** | Pre-scaled checkout app and verified launch readiness; forecast 700/s. | Readiness checkpoint, on-call, comms channels. |
| **09:00** | Sale opens; logical demand climbs rapidly. | Log campaign start event; not automatically an incident. |
| **09:02** | Checkout p95, deadline misses, and queue age begin degrading. | **Estimated impact start**; verify cohorts and measurement points. |
| **09:04** | On-call receives error-budget burn and rising queue-age alerts. | DETECTED; link dashboards and customer tickets. |
| **09:06** | 1,200 logical/s, 1,800 attempts/s, goodput ~520/s; DB pool wait climbs. | Confirm demand exceeds forecast and DB may be the bottleneck. |
| **09:08** | IC declares provisional SEV2 by impact, pages DB/checkout/SRE, sets update cadence. | Incident Command, authority, and scope established. |
| **09:12** | Traces show retries amplifying load; DB writes running slow. | Two evidence-backed hypotheses; do not conclude only one cause. |
| **09:16** | IC approves capping retries, limiting DB concurrency, and pausing non-essential reporting batches. | Mitigation plan with owner, reversibility, and verification metrics. |
| **09:21** | Goodput for admitted traffic rises and latency falls, yet 450 logical checkouts/s are limited/deferred. | **Partially mitigated**, customer impact continues. |
| **09:25** | Communications Lead informs users some transactions face waits/limits; does not declare recovery. | Honest public status update. |
| **09:33** | DB team optimizes hot query and verifies safe capacity headroom; small monitored scale-up. | Approved change; monitoring locks/pools and data safety. |
| **09:42** | Goodput meets current demand in key cohorts, rejections return to baseline, backlog begins draining. | Evidence of serving-capacity recovery; continue queue and data checks. |
| **09:48** | E2E checkout passes, backlog under threshold, reconciliation finds no duplicates/gaps; enter Monitoring. | IC approves Monitoring with owner and illustrative 20-min window. |
| **10:08** | 20 continuous minutes with sufficient samples passed across latency, goodput, timeouts, rejections, and E2E checks. | IC confirms **RESOLVED** for agreed scope. |
| **10:12** | Sends recovery notice and guidance for users with incomplete sessions. | Notification time distinct from `recovered_at`. |
| **10:25** | Coordination closes; hands off capacity follow-ups and postmortem. | CLOSED; action items remain tracked. |

### 14.3. Why Not Choose a Blanket “Scale Everything” Move?

The app was already pre-scaled. At 09:06, **DB pool wait rose** and write transactions slowed; adding app replicas would inject more concurrent connections and queries. The team needed to:

1. **Dampen retry amplification** so attempts stop multiplying themselves.
2. **Cap concurrency/admission** to protect the DB and priority checkout flow.
3. **Shed non-core background workloads** competing for resources.
4. **Optimize/expand the actual bottleneck** with data guards and step-by-step verification.
5. **Restore service to rejected cohorts**, drain backlog, and verify transaction accuracy.

Scaling is not wrong; scaling **without checking downstream limits** and data-consistency risks is.

### 14.4. Separating Mitigation from Recovery

From 09:21, latency for admitted requests improved and DB congestion eased. However, a large share of valid demand **was not completing**, permitting only a **mitigating** update. By 09:42, the system met current demand; by 09:48, backlog and data checks passed to enter Monitoring; and only at 10:08 was **Resolved** declared after the stability window.

Here, impact start 09:02 to recovered 10:08 spans **66 minutes** per the chosen recovery definition. Detection delay 09:02–09:04 is **2 minutes**; detect to declare is **4 minutes**. Never call 10:25 impact end simply because the ticket closed then.

Actual recovery time in real life may precede IC confirmation if telemetry proves impact ended earlier. Record **evidence-backed impact end**, **recovery decision time**, **public update**, and **closed** separately, logging audited estimates/corrections.

## 15. Communicating During Overload Incidents

Customers do not need every CPU/RPS chart, yet they must know **which services are slow, which actions are rejected, whether to retry, and when the next update arrives**. Never encourage rapid retries while the backend is saturated.

### Initial Update Template

> **09:10 — Investigating.** Due to surging request volume, some users are experiencing slow or incomplete checkouts. Engineering is determining the scope and applying safeguards to protect transactions. If an attempt has no result yet, please check your order status before retrying. Next update at 09:25.

### Rate-Limiting / Load-Shedding Update Template

> **09:25 — Mitigating.** We adjusted request admission and processing to curb cascading failures. Response speed has improved for accepted transactions, though some requests may still wait or be temporarily rejected. We continue expanding serving capacity and reconciling transactions; next update at 09:40.

### Monitoring Update Template

> **09:49 — Monitoring.** Transaction volume is now processing steadily again and admission limits have been eased appropriately. We are continuing end-to-end transaction, queue, and order-integrity verification before confirming full recovery.

### Resolved Update Template

> **10:12 — Resolved.** Checkout was verified stable as of 10:08 after engineering tuned load controls and cleared backlog. End-to-end transactions, latency, and related data passed recovery criteria. We continue reviewing the surge to improve serving capacity.

**Load shedding status must be stated accurately:** “Backend is stable” does not mean “all users are succeeding” while significant 429/503s continue. If using a virtual waiting room or reservation mechanism, explain **how users should check status** to avoid duplicate retries and orders.

## 16. Guards for Monitoring and Resolved

### 16.1. Entry Criteria for Monitoring

Typically transition only after:

- **Logical-operation goodput** has risen to meet target demand per policy; any remaining impact has a clear scope and owner.
- p95/p99 latency and deadline misses in **affected cohorts** return within acceptable thresholds.
- Rejections/rate limits no longer cause severe uncommunicated or unaddressed degradation.
- Queue depth/oldest age and retries are no longer climbing uncontrollably.
- Dependencies, DB pools, and quotas are no longer at immediate risk of cascading failure.
- A **monitoring plan**, owner, verification window, and trigger to return to responding exist.

Specific criteria vary by service. A queuing system with generous deadlines may enter Monitoring while backlog drains under a safe plan; an interactive real-time checkout cannot be called “stable” while large shares of customers are still rejected.

### 16.2. Evidence Required for Resolved

| Check Area | Required Evidence | Interpretation Pitfalls to Avoid |
|---|---|---|
| **Business outcome** | Logical checkouts finish accurately with no duplicate/lost orders. | Treating HTTP 200 or empty queue as sufficient. |
| **Demand and capacity** | Offered/accepted/completed/goodput balanced within thresholds; no over-promising work. | Treating low RPS from user abandonment as recovery. |
| **Latency and errors** | p95/p99, client timeouts, error/rejection rates using accurate denominators and cohorts. | Inspecting only successful-response latency. |
| **Load-shedding impact** | Previously throttled cohorts can transact again or have an accepted recovery plan. | Green CPU while 429s stay high. |
| **Queue and data** | Backlog/dead-letter/oldest age and reconciliation pass guards; pending work has clear plans. | Depth shrinking due to drops while data is wrong. |
| **Downstream capacity** | DB/vendor/queues off danger thresholds; changes did not overload another region. | Looking only at higher app replica counts. |
| **Stability** | Sufficient duration or representative business cycle with live telemetry and synthetics. | One green data point or traffic dropping to 0. |
| **Sign-off** | Technical Lead/data owner supplies evidence; IC decides Resolved. | Bot auto-transitions when one alert stops firing. |

If load spikes again during Monitoring, the IC returns to RESPONDING per criteria, re-evaluates severity, and **resets the stability window** when policy requires. If an incident recurs after Resolved, log a new event and follow reopen/linked-incident rules without erasing the prior recovery timestamp.

## 17. On-Call Runbook for “Load Exceeding Forecast”

~~~text
1. VERIFY SIGNAL
   Confirm source, dashboards, traffic mix, sample count, and start time.

2. MEASURE IMPACT
   Logical operations, user deadline misses, errors, rejected/429/503.

3. SEPARATE DEMAND FROM ATTEMPTS
   Unique operations vs retries, ingress vs accepted/completed/goodput.

4. IDENTIFY BOTTLENECK
   App CPU/thread pool, DB pool/lock/IO, cache, queue, vendor quota.

5. ESCALATE
   Severity by impact; IC, Tech Lead, Comms, Scribe, dependency SMEs.

6. CONTAIN
   Cap retries, pause batch, admission control, protect data and core flow.

7. EVALUATE SCALE/FAILOVER
   Check downstream headroom, cold start, quotas, consistency.

8. EXECUTE SAFELY
   Owner, approver, scope, reversal, expected metrics, next check.

9. VERIFY EFFECT
   Goodput + p95/p99 + timeouts + rejections + oldest queue age.

10. RESTORE ALL USERS
    Relax load controls to match real capacity; drain backlog and reconcile.

11. MONITOR
    Window, owner, cohort coverage, return-to-RESPONDING threshold.

12. RESOLVE & LEARN
    IC verifies evidence, Comms announces, handoff, postmortem/game day.
~~~

### Example “Mitigation Action Card”

~~~yaml
incident_id: INC-2026-093
action_id: mitigate-03
type: reduce_retry_and_concurrency
status: proposed
reason: 'Attempt ingress growing faster than logical demand; DB pool wait elevated'
hypothesis_confidence: suspected
scope: 'Checkout production region A'
owner: 'Checkout Technical Lead'
decision_owner: 'Incident Commander'
requires_change_approval: true
risk:
  - 'Some operations may return errors sooner once retry budget exhausts'
  - 'Must preserve idempotency for transactions in unknown state'
rollback_plan: 'Restore parameters under controlled change policy'
expected_signals:
  - 'Attempts per logical checkout drop'
  - 'DB pool wait and p99 drop'
  - 'Logical goodput and deadline success rise'
  - 'No increase in duplicate transactions or reconciliation errors'
next_review_at: '2026-12-01T09:21:00+07:00'
~~~

This schema is **purely illustrative**, not a default configuration for any concrete system. In production, adapt approval permissions, metrics, rollback guards, thresholds, and review cadence to the service.

## 18. Example Policy Specs and Monitoring Expressions

### 18.1. Policy Described in YAML

~~~yaml
capacity_incident_policy:
  service: checkout
  environment: production
  logical_operation: confirmed_checkout
  key_dimensions: [region, payment_method, client_cohort]
  signals:
    - logical_demand_rate
    - attempt_ingress_rate
    - admitted_rate
    - business_goodput_rate
    - client_deadline_miss_ratio
    - rejection_ratio
    - latency_p95_p99
    - database_pool_wait
    - oldest_queue_age
  guardrails:
    protect_data_integrity: true
    deduplicate_payment_attempts: true
    preserve_client_timeout_visibility: true
    escalate_new_critical_cohort: true
  response:
    first: verify_impact_and_bottleneck
    if_retries_amplify: evaluate_retry_budget
    if_capacity_exceeded: evaluate_admission_and_graceful_degradation
    if_downstream_has_headroom: consider_targeted_scale
    if_backlog_rises: assign_queue_owner_and_drain_plan
  recovered_when:
    - core_goodput_and_deadline_within_service_policy
    - critical_rejection_back_to_acceptable_level
    - backlog_and_business_data_verified
    - affected_cohorts_pass_monitoring_window
    - incident_commander_approves
~~~

This is a **conceptual model**, not an executable config for Kubernetes, API gateways, Alertmanager, or specific vendors. Never deploy guardrails without testing data correctness, impacted rejections, and failover behavior.

### 18.2. Illustrative PromQL

Assume custom instrumentation counters: `checkout_attempts_total` (HTTP attempts), `checkout_logical_completed_total` (incremented once per logical operation reaching final outcome), and histogram `http_request_duration_seconds_bucket` by `service`/`route`/`outcome`. Names and labels are examples only.

~~~promql
# Offered attempt rate, requests/second:
sum(rate(checkout_attempts_total{service="checkout"}[5m]))

# Goodput: successful logical checkouts, operations/second:
sum(rate(checkout_logical_completed_total{
  service="checkout",outcome="success"
}[5m]))

# Failure ratio of logical operations with final outcomes:
sum(rate(checkout_logical_completed_total{
  service="checkout",outcome="failure"
}[5m]))
/
sum(rate(checkout_logical_completed_total{service="checkout"}[5m]))

# Successful HTTP checkout response p95, in seconds:
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",route="/checkout",outcome="success"
    }[5m])
  )
)
~~~

**Important:** The error ratio above is undefined when the denominator is 0; handle **no-data** states explicitly. It omits pending operations, client timeouts lacking final outcomes, and uninstrumented business errors. Success-only p95 misses timeouts and cancellations. Measuring **admitted, rejected, and queued** counts requires dedicated boundary counters without mixing operations and attempts.

### 18.3. Quantifying Forecast Deviation

~~~text
Forecast peak logical demand:         700 operations/s
Actual peak logical demand:         1,200 operations/s
Variance:                            +500 operations/s
Excess over forecast denominator:   500 / 700 ≈ 71.4%

Tested capacity for workload:         850 operations/s
Actual demand / tested capacity:    1,200 / 850 ≈ 1.41x
~~~

These figures highlight forecast divergence, yet **do not directly indicate downtime**, because effective capacity changes with request mix, caching, dependencies, and load controls. Always return to **goodput, errors, timeouts, rejections, and business outcomes** to assess impact.

## 19. Edge Cases and Decision Traps

### 19.1. “Bot Traffic” and Blocking Real Users

When suspecting bots, never rush to block all requests by IP or geography, as legitimate users often share NAT/CDNs. Coordinate with Security, use trusted signals and traffic policies, measure **false positives**, and keep unblocking paths for real customers. Communicate only verified, disclosable facts.

### 19.2. Event-Driven Flash Crowds

For legitimate launch events, favor transparent UX: waiting rooms, time slots, or admission tokens if pre-built into the product; **never invent reservation logic mid-incident** without validating fairness, expiration, and order correctness.

### 19.3. One Tenant Consuming Shared Capacity

Per-tenant/concurrency caps and workload isolation prevent noisy neighbors. Yet “fairness” must match contracts, job types, and impact; avoid applying identical flat limits across tenants without accounting for legitimate demand and business priorities.

### 19.4. Autoscaler Hits Max Replicas While DB Still Saturates

Adding replicas or raising `maxReplicas` will not fix a database. Inspect pool waits, queries, and downstream caps; trim concurrency and batches; scale only after proving downstream headroom.

### 19.5. Post-Deploy Cache Stampede

Mass simultaneous TTL expirations can spike backend RPS while user demand stays flat. Distinguish cache misses, origin requests, and logical demand. Consider request coalescing/TTL jitter for cacheable data, checking staleness and business accuracy.

### 19.6. Rate Limiting Protects Tech Metrics While Users Fail

If 429s hit 30% of valid operations, the backend may stabilize while **the incident is not over**. Acknowledge partial mitigation, disclose limits, and keep restoring capacity/service paths.

### 19.7. Empty Queue Due to Drops or Dead-Letters

A rapidly shrinking queue post-change does not prove work finished. Cross-check **completed successes, dead-letters, rejections/cancellations, and data reconciliation** before changing incident state.

### 19.8. Traffic Drops After Launch Window

RPS falling below forecast may simply mean shoppers left or the campaign ended. If already-accepted transactions remain unserved, falling traffic is not recovery. Verify backlog and outcomes by transaction ID.

### 19.9. Load Test Differing from Production Mix

A 2,000 RPS test dominated by cached GETs proves nothing about 2,000 write checkouts/s. Test multi-path flows, transaction mixes, timeouts, burstiness, data correctness, and dependency quotas. Never run load tests adding load to an active production incident without safety plans and approvals.

## 20. Blameless Postmortem: Learning from Unforecasted Load

Postmortems should explain not just “how high load climbed,” but **why the system degraded before safeguards engaged** and what aided response.

### Analysis Questions

1. What sources, peak windows, and units (**logical demand** vs attempts) informed the forecast?
2. Which shifts in traffic mix, retries, cache misses, payment methods, or regions did load tests omit?
3. Where did the first bottleneck appear: app CPU, DB pool, locks, vendor quota, queue, or gateway? What evidence confirms it?
4. Did autoscaling trigger early enough? Were cold starts, max replicas, quotas, and downstream headroom checked pre-event?
5. Did load shedding/rate limiting protect essential work without unfair impact or false blocks?
6. Did retries, timeouts, and circuit breakers amplify or contain the incident? Were there idempotency gaps?
7. Which alerts fired first, which metrics hid impact, and were low-traffic cohorts overlooked?
8. Did the IC have sufficient data and authority, or did missing runbooks/approvals slow action?
9. When did real users recover? Did impact persist after backend saturation eased?
10. What verifiable design, observability, capacity planning, and game-day changes reduce recurrence risk?

Avoid ending at “the forecaster guessed wrong” or “on-call didn't scale fast enough.” Identify **systemic and process gaps**: forecasts lacking high scenarios, tests omitting retry storms, uncounted vendor quotas, missing scaling guards, ingress-only dashboards, or unclear load-shedding authority.

### Acceptance-Testable Action Items with Owners

| Finding | Concrete Action | Illustrative Owner | Verification Method |
|---|---|---|---|
| Forecast relied only on average RPS. | Build low/base/high scenarios by logical demand, bursts, and retry amplification. | Capacity owner | Compare forecast to real events, run high-scenario game days, refine assumptions. |
| App autoscaling increased DB pool waits. | Add DB-headroom scaling guards; test concurrency caps/bulkheads. | Platform + DB owners | Multi-pod load test confirms DB goodput does not drop during scale-out. |
| Retry storm multiplied load severalfold. | Standardize retry budgets, deadlines, jitter, and idempotency across client/service. | Checkout owner | Dependency-timeout chaos test keeps attempts/logical operation within policy. |
| Rate limits hid user impact. | Build accepted/rejected/goodput cohort dashboards and degraded-state notice templates. | Observability + Comms | High-429 drill accurately reflects impact on dashboards and status pages. |
| Queue dropped while dead-letters climbed. | Add reconciliation guards and oldest-age/dead-letter alerts. | Data/queue owners | Drop/retry game day blocks Resolved while transactions remain incomplete. |
| Scaling quotas unprepared for flash sale. | Create pre-scale checklist, quota/vendor capacity checks, and pre-campaign warm-ups. | Infra owner | Pre-launch rehearsal checks cold starts and failover paths. |
| Receiving region slowed during traffic shift. | Add regional capacity/fairness checks for failover targets. | SRE + networking | Failover drill keeps both old and new cohorts within recovery guards. |

Every action requires a **real owner, deadline, priority, pass/fail criteria, and test evidence**. “Raised max replicas” proves nothing about resolving the bottleneck if the database still locks up.

## 21. Game Day: Controlled Drills for Unforecasted Load

An approved-environment game day should test **detection, decision-making, recovery, and communication**, not just throughput charts.

### Suggested Drill Sequence

1. **Baseline:** 400 logical operations/s, p95 250 ms, stable goodput and data.
2. **Valid ramp:** climb to 700/s forecast; team checks readiness and headroom.
3. **Unforecasted spike:** jump to 1,200 logical/s with matching request mix; simulate DB dependency hitting limits.
4. **Retry amplification:** subset of clients retry aggressively on timeouts; watch offered attempts diverge from logical demand.
5. **Trial mitigations:** team triages bottleneck, picks admission/retry controls, states expected impacts and rollbacks.
6. **Secondary effects:** queue ages, one region receives shifted load; measure fallback capacity and fairness.
7. **Recovery:** conditionally relax load controls, drain backlog, reconcile transactions, observe stability window.
8. **Surprise injects:** success-only p95 stays green via fail-fast, or queue empties into dead-letters; team must catch it.
9. **Handoff and review:** timeline, IC handoff, comms, action items, and runbook validation.

### Game-Day Evaluation Criteria

| Criterion | Evaluation Question |
|---|---|
| **Detection** | Did the team separate real demand from HTTP attempts and detect affected cohorts? |
| **Triage** | Did they isolate the downstream bottleneck instead of blindly scaling the app? |
| **Command** | Were IC, Technical Lead, change approvers, Comms, and Scribe clearly assigned? |
| **Safety** | Did actions carry clear scope, rollback paths, and data/idempotency protection? |
| **Impact** | Did they measure goodput, timeouts, rejections, and logical completion rather than CPU alone? |
| **Recovery** | Did they verify backlog, data, rejected groups, and failover-target regions? |
| **Communication** | Did they accurately report “partial mitigation” and next update times? |
| **Learning** | Do action items carry owners, deadlines, and acceptance tests? |

Never run stress tests or disruption-causing chaos on live production without protective plans, approvals, and verified rollback scripts.

## 22. Self-Check Exercises and Answers

### Exercise 1 — Is Rising Load Always an Incident?

RPS doubles during a sale launch while p95, error rate, goodput, and business metrics all meet SLO. Should we declare a high-SEV incident just because traffic beat forecast?

**Answer:** **Not automatically.** Rising load is a signal to watch headroom, dependency quotas, and risks; incident/severity status follows evidence-backed impact or severe risk per policy, not raw RPS alone.

### Exercise 2 — Logical Operations vs HTTP Attempts

100 customers each attempt checkout once; 30 experience timeouts and send two extra HTTP retries each. Assuming one initial request per customer, how many logical checkouts and HTTP attempts occurred?

**Answer:** **100 logical checkouts** and **160 HTTP attempts** (100 initial + 30 × 2). Counting 160 purchases is wrong; enforce transaction identifiers and idempotency to avoid duplicate outcomes.

### Exercise 3 — Cutting CPU via Rate Limiting

The system receives 1,000 logical checkouts/s. After rate limiting, the backend serves 750/s successfully, rejects 250/s, and CPU drops to 60%. Can we declare full Resolved?

**Answer:** **No.** Roughly **25% of legitimate demand** goes unserved. This is partial mitigation if controlled; continue restoring capacity/alternate paths while measuring rejected demand, goodput, and deadline misses.

### Exercise 4 — Adding Pods When DB Is the Bottleneck

The app runs 10 pods at 45% CPU while DB connection pool wait is high and queries are slow. On-call proposes scaling immediately to 50 pods. What is the risk?

**Answer:** Adding pods can **multiply concurrent DB connections and queries**, worsening locks, waits, and timeouts. Isolate the bottleneck, cap concurrency, address queries/batches/retries, and scale only tiers with headroom.

### Exercise 5 — Backlog Estimation

A queue accepts 900 jobs/s and completes 600 jobs/s with negligible retries, drops, or requeues. After 2 minutes, roughly how much has the backlog grown?

**Answer:** Net growth **300 jobs/s**; over 120 seconds, backlog increases by roughly **36,000 jobs**, assuming steady rates and matching measurement boundaries.

### Exercise 6 — Drain Time

Backlog `Q = 24,000` jobs, workers complete 800 jobs/s, and newly accepted jobs arrive at 500 jobs/s at steady rates without retries. Estimate drain time.

**Answer:** \(24{,}000 / (800 - 500) = 80\) seconds. This is an **estimate**, not a guaranteed ETA if workload, priorities, or retries shift.

### Exercise 7 — Retry Storm

Logical demand holds at 600 operations/s while attempt ingress jumps from 650 to 1,500 requests/s and timeouts spike as a provider slows. What should you inspect before scaling?

**Answer:** Attempts per logical operation, per-layer retry policies, timeout budgets, backoff/jitter, circuit breakers, DB/vendor quotas, and idempotency. Retries may be amplifying errors; adding app capacity may fail to relieve the dependency.

### Exercise 8 — Does an Empty Queue Mean Valid Data?

After a change, queue depth drops to 0, yet dead-letters climb rapidly and customers receive no orders. Can we mark Resolved?

**Answer:** **No.** An empty queue may reflect work diverted to dead-letters or dropped rather than completed accurately. Cross-check business outcomes, retries, DLQs, and data before confirming recovery.

### Exercise 9 — Capacity Forecast Math

Peak forecast is 700 logical operations/s and actual demand hits 1,200/s. By what percentage did load exceed forecast using forecast as the denominator?

**Answer:** \((1{,}200 - 700)/700 \times 100\% \approx 71.4\%\). This measures forecast variance, **not directly error rate or downtime**.

### Exercise 10 — Fail-Fast Makes p95 Look Better

After enabling a circuit breaker, response p95 falls to 50 ms while 503 rate hits 35%. Has the service recovered?

**Answer:** **No.** Many requests are failing fast. Check logical goodput, client deadline success, 503/rejections, and business impact instead of relying solely on completed-response p95.

### Exercise 11 — Flash Sale and Bot Traffic

During a surge, the team suspects bots and wants to block all traffic from one geographic region. What should happen?

**Answer:** Coordinate with Security/Anti-abuse, verify behavioral patterns and **false-positive** risk, apply scoped/reversible policy controls, and monitor real-user impact. Never apply broad blocks without evidence and approval.

### Exercise 12 — Autoscaling and Cold Starts

HPA scales pods only after CPU spikes, each new pod takes several minutes to become ready, and the surge peaks in 30 seconds. For a known campaign, what preparations are needed?

**Answer:** Capacity planning and **pre-scaling/pre-warming before launch**, quota checks, production-mix load testing, cold-start measurement, and admission/queue guards for excess demand. Never rely solely on reactive autoscaling after impact begins.

### Exercise 13 — Headroom Has Two Denominators

Tested capacity is 1,000 operations/s against a 700/s peak forecast. The 300/s margin represents what percentage of capacity vs forecast?

**Answer:** **30% of capacity** (`300/1,000`) or ~**42.9% of forecast** (`300/700`). Always specify the denominator when reporting “headroom.”

### Exercise 14 — Calculating Incident Timestamps

Impact begins 09:02, alert fires 09:04, declared 09:08, Monitoring 09:48, Resolved 10:08, customers notified 10:12, Closed 10:25. Find detection delay and impact-to-recovered duration.

**Answer:** Detection delay **2 minutes**; 09:02 to 10:08 is **66 minutes** per example criteria. Public notice and Closed timestamps do not define impact end.

### Exercise 15 — Recovering Only One Cohort

Post-failover, region A checkout recovers, yet region B absorbs shifted load, its p99 jumps, and its payment provider begins rejecting transactions. Can the full incident be Resolved?

**Answer:** **No.** Mitigation merely shifted impact across regions. The IC must update scope/severity, add workstreams, and verify both old and new cohorts, vendor quotas, outcomes, and data before marking Resolved.

## 23. Comprehensive Checklist for the Incident Commander

- [ ] Distinguished **logical demand, attempt ingress, admitted, completed, and business goodput**?
- [ ] Verified **error rate denominators**, client timeouts, 429/503s, and deadline misses?
- [ ] Assessed impact by **journey, region, tenant/cohort, data, and revenue**, not just RPS?
- [ ] Identified whether surge is legitimate demand, retries, bots, batch, or **reduced capacity**, logging evidence and confidence?
- [ ] Assigned **IC, Technical Lead, SMEs, Comms, Scribe**, mitigation owners, and update cadence?
- [ ] Located bottleneck by **layer and dependency**, not merely app CPU?
- [ ] Checked **scope, approver, risks, rollback, and expected metrics** for admission/rate-limit/scale/cache/retry changes?
- [ ] When load shedding, explicitly tracked **impact on rejected cohorts** and planned restoration?
- [ ] Checked **warm-up, quotas, DB/vendor headroom, and receiving regions** when autoscaling?
- [ ] Monitored **oldest age, dead-letters, retries, and drain plans** on queues, not just depth?
- [ ] Verified **idempotency and reconciliation** on payment/write transactions?
- [ ] Set **owner, continuous window, cohort coverage, and return-to-RESPONDING triggers** for Monitoring?
- [ ] Based RESOLVED on **goodput, errors, latency, rejections, backlog, business outcomes, and data**?
- [ ] Kept communications accurate on **rate limiting, partial mitigation, vs full recovery**?
- [ ] Included **forecast vs actual, bottlenecks, missing guards, owners/deadlines, and game-day proof** in the postmortem?

## 24. Conclusion

**Responding to sudden traffic spikes is not a race to add more servers.** Operations must know how much demand is real, how much is retries, which layer constrains capacity, how customers are impacted, and which controls cut risk without creating data corruption.

When load exceeds forecast, prioritize **protecting transaction correctness, curbing load amplification, preserving core business flows, and coordinating verifiable changes**. Admission control, backpressure, caching, autoscaling, failover, and load shedding all have roles, yet each must be judged by **goodput, latency, errors, rejections, backlog, and business outcomes**.

The Incident Commander confirms recovery only once impacted cohorts receive acceptable service and residual backlog is resolved or safely managed per policy. Afterward, blameless postmortems, capacity planning, runbooks, and game days turn unforecasted surges into durable operational resilience.
