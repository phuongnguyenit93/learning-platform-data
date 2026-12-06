# Measuring Performance by Percentiles and Testing APIs with Representative Load

> **Chapter:** Performance, Caching, and Resource Utilization  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

An exam-results API boasts a mean latency of only **180 ms**, yet at peak hours some learners wait over **5 seconds** or hit timeouts. The engineering team reports a benchmark of "1,000 requests/second," yet most test traffic consisted of cached GETs—while real users run multi-condition searches, update profiles, trigger tenant permission checks, and download certificates.

Both claims—"the API is fast" and "the API handles 1,000 RPS"—can **fail to reflect real integration experience** if measurement methods, request mixes, or test data miss reality.

This lesson answers two tightly linked questions:

1. **How should we measure?** Track latency distributions—especially p50, p95, and p99—alongside success rates, errors, and timeouts.
2. **Under what conditions?** Faithfully reproduce endpoint mixes, users, tenants, datasets, caches, authentication, load dynamics, dependencies, and retry behaviors.

Within `INTEGRATION_API_FUNDAMENTALS`, APIs act as **communication contracts between systems** spanning request–response, data, HTTP, errors, security, reliability, performance, and compatibility. Performance testing is meaningful only when **contract behavior holds**: never count `429` or `500` as business successes, never bypass authorization to boost RPS, and never treat `202 Accepted` as completed business work.

After this lesson, you can:

1. Explain **latency percentiles** and interpret p50/p95/p99 without confusing them with averages or maxima.
2. Pick **measurement milestones**: client end-to-end, gateway, service, time-to-first-byte, and async completion time.
3. Spot distortions from **small sample sizes, percentile averaging, timeouts, coordinated omission**, and measuring only successes.
4. Design **representative workloads** covering route mix, data shape, tenants, caching, credentials, parameter distributions, arrival patterns, and error rates.
5. Distinguish **offered load, completed throughput, goodput, concurrency**, and queue wait time.
6. Select the right test type: baseline, load, stress, spike, soak, and dependency fault injection.
7. Read metrics to diagnose bottlenecks across CPU, databases, caches, networks, queues, quotas, and downstreams.
8. Write a **reproducible test plan**, pass/fail gates, and transparent reports for consumers and operations.

## 1. Performance Measurement Tests a Promise, Not Chasing Benchmark Scores

Common statements:

> "Certificate GET is always under 100 ms."

> "99% of valid list requests complete within 500 ms."

> "At peak hours, the system processes 300 useful operations/s with an error rate below 0.5%."

The first statement is **absolute** and virtually impossible to guarantee in distributed systems. The next two are testable once you publish **measurement windows, eligibility rules, measurement points, and workloads**.

Every solid test plan must answer:

| Question | What Must Be Specified |
| --- | --- |
| **What is measured?** | HTTP endpoint, user journey, or final business task? |
| **From where to where?** | From client send until headers arrive, body finishes reading, or commit completes? |
| **For how long?** | 5 minutes steady, 1 hour peak, or 24-hour soak? |
| **Who is calling?** | Mobile, web, backend integration, internal bots, large/small tenants? |
| **What requests?** | Real mix of GET/POST/PATCH, payloads, filters, and response sizes? |
| **How much load?** | Target RPS, bursts, arrival pattern, concurrency? |
| **What counts as right?** | HTTP success, business success, authorized data? |
| **Pass or fail?** | Thresholds for latency/goodput/errors/availability and safety constraints. |

A shiny benchmark failing to answer these questions **cannot prove an API meets integration needs**.

## 2. Define Response-Time Milestones Before Measuring Percentiles

### 2.1. Milestones Differ

```mermaid
sequenceDiagram
    autonumber
    participant C as API Client
    participant G as Gateway
    participant A as API Service
    participant D as Data Store
    C->>G: Send request
    G->>A: Route, check credentials
    A->>D: Wait connection / query
    D-->>A: Data
    A-->>G: Headers and initial body
    G-->>C: First byte / headers
    Note over C: TTFB milestone
    G-->>C: Remaining body bytes
    Note over C: Response read complete milestone
```

Several metrics get loosely called "API latency" despite measuring different spans:

- **Client end-to-end response time:** from request initiation per tool until the full response is read, including network and body transfer.
- **TTFB — Time To First Byte:** until the client receives the first response byte per tool definition; valuable for large or streamed bodies.
- **Gateway request duration:** time from gateway receipt through upstream exchange per gateway probes.
- **Service request duration:** application-internal execution; often excludes gateway queues and client networks.
- **Dependency latency:** DB queries, cache lookups, outbound HTTP calls.
- **Queue wait:** time waiting for a worker/slot/connection before active processing starts.
- **Async completion latency:** from job acceptance until business completion—distinct from `202` response time.

**Never blindly sum tracing spans**: spans overlap. Diagnose slow requests by finding the **critical path**, stating explicitly which milestone was measured.

### 2.2. Do Not Swap "Fast Acceptance" with "Fast Business Completion"

```http
POST /v1/certificate-requests HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json

{"completionAttemptId":"cmp_8245"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/certificate-requests/cerq_8245
Content-Type: application/json

{
  "operationId": "cerq_8245",
  "processingStatus": "PENDING"
}
```

If POST replies in 90 ms, that is **admission latency**. If workers issue the certificate 45 seconds later, **completion latency** is ~45 seconds. Reporting only `POST p95 = 90 ms` hides how long users actually wait for certificates.

## 3. How Are p50, p95, and p99 Computed?

A latency **percentile** is the threshold at or below which a stated share of observations falls under a specific **estimation rule**.

Given \(n\) observations sorted ascending:

\[
t_{(1)} \le t_{(2)} \le \dots \le t_{(n)}
\]

A simple rule of thumb is **nearest-rank**:

\[
P_p = t_{(\lceil p n\rceil)}
\]

where \(p=0.50\), \(0.95\), or \(0.99\), and \(n>0\). Some tools use linear interpolation or histograms/t-digests, producing slightly different values on small samples. **Document the exact method** when comparing tools.

### 3.1. 20-Request Example

Sorted latencies (ms):

```text
  1:  80     6:  95    11: 110    16: 150
  2:  82     7: 100    12: 115    17: 170
  3:  85     8: 100    13: 120    18: 190
  4:  90     9: 105    14: 125    19: 400
  5:  92    10: 108    15: 130    20: 900
```

Using nearest-rank:
- p50: rank \(\lceil0.50\times20\rceil=10\) → **108 ms**.
- p95: rank \(\lceil0.95\times20\rceil=19\) → **400 ms**.
- p99: rank \(\lceil0.99\times20\rceil=20\) → **900 ms**.

**Limitation:** with just 20 requests, p99 collapses onto the **single maximum sample**. Never cite 20 samples to commit production p99 SLOs—helpful for arithmetic, unreliable for SLAs.

### 3.2. Reading a p95 Statement Accurately

"p95 latency = 420 ms" means **95% of observations in the measured dataset** did not exceed 420 ms under the chosen estimator. It does **not** mean:
- Every request stays under 420 ms.
- The remaining 5% are only slightly slower.
- The system is 95% successful if failures/timeouts were excluded.
- Every endpoint or tenant shares 420 ms.
- 420 ms holds automatically in every future window.

**Percentiles describe an observed distribution**, not an absolute guarantee.

## 4. Why Averages Create a False Sense of Speed

Suppose 100 requests:
- 95 requests take **100 ms**;
- 4 requests take **800 ms**;
- 1 request takes **5,000 ms**.

Mean latency:

\[
\bar{t}=\frac{95\times100+4\times800+1\times5,000}{100}
=177\ \text{ms}
\]

Using nearest-rank:

| Metric | Value | Meaning |
| --- | ---: | --- |
| Mean | **177 ms** | Arithmetic average across all 100 samples. |
| p50 | **100 ms** | At least half of samples ≤ 100 ms. |
| p95 | **100 ms** | First 95 samples are all 100 ms. |
| p99 | **800 ms** | Sample 99 is 800 ms. |
| Max | **5,000 ms** | Actual slowest request observed. |

Publishing only mean = 177 ms hides **a 5-second request**. Even publishing p99 = 800 ms omits the 5-second outlier.

In multi-call workflows, rare slow tails dominate user experience. Inspect **p50 + p95 + p99 + timeout/error rate + max where relevant** instead of picking one flattering number.

## 5. p99 Differs from "Worst Case" and "99% of All Future Traffic"

p99 describes the **collected sample**; maxima can sit far higher. As traffic, cache warmth, deploys, or external providers shift, future p99 shifts too.

### 5.1. Distribution Tails and Outliers

A p99 spike can come from:
- Exhausted DB connection pools;
- Lock waits;
- Cache misses on ultra-hot keys;
- Garbage collection pauses;
- DNS/TLS reconnects;
- Downstream timeouts;
- Nested retries;
- Rate limiting;
- Replica lag or read-after-write waits.

Never blame "endpoint code got slow" from p99 alone; correlate traces and metrics in the same window.

### 5.2. Inspect Percentiles Across Fine Time Windows

If p95 sits at 200 ms for 59 minutes yet spikes to 5 seconds during minute 60, an hourly p95 blurs over that incident. Dashboards need:
- Short windows to spot spikes;
- Long windows for SLO evaluation;
- Request counts per bucket;
- Co-occurring errors and timeouts;
- Breakdowns by route, region, tenant tier, and cache hit/miss.

Avoid reporting "monthly p95" without seeing how peak-hour degradation was smoothed away.

## 6. Never Average Node p95/p99s to Compute Global Percentiles

**Common mistake:** taking each node's p95 and averaging them arithmetically for cluster p95.

Because **percentiles do not combine linearly**,

\[
\frac{P_{95,\mathrm{nodeA}}+P_{95,\mathrm{nodeB}}}{2}
\]

**does not** equal the p95 across all requests.

### 6.1. Counterexample with Unequal Sample Counts

- Node A serves **9,900 requests**, all 100 ms.
- Node B serves **100 requests**, all 5,000 ms.

Individual p95s:
- A: 100 ms.
- B: 5,000 ms.

Mean of both p95s = **2,550 ms**.

Yet cluster-wide there are **10,000 requests**, with **99%** at 100 ms. True global nearest-rank p95 is **100 ms**, not 2,550 ms.

Even "RPS-weighted averaging of p95s" fails: per-node percentiles **discard the distribution shape** needed to reconstruct the combined quantile.

### 6.2. Proper Aggregation

To get cluster-wide p95:
- Aggregate **raw observations** where feasible; or
- **Merge compatible histogram buckets**; or
- Use mergeable distribution sketches with documented error bounds.

Coarse histogram buckets distort p99. Publish bucket boundaries, sample counts, and aggregation algorithms for SLO commitments.

### 6.3. Preserve Distributions When Exporting Data

A CSV containing only `nodeId, p95, count` cannot yield cluster p95. Export raw observations, bucket counts, or mergeable sketches while controlling cardinality and cost.

## 7. Sample Size, Uncertainty, and Percentile Confidence

p99 over 100 requests rests on a single tail sample; over 10,000 requests it stabilizes better, yet still depends on **representativeness and correlation across requests**.

### 7.1. No Universal Fixed "Minimum Sample Count"

Confidence depends on:
- Target quantile: p99 needs far more samples than p50;
- Latency variance and skewness;
- Error/timeout rates;
- **Valid** sample count;
- Hourly/daily traffic cycles;
- Correlation among calls from the same client/tenant;
- Required precision for the decision;
- Histogram/sketch algorithm.

Never claim "1,000 requests always suffices for p99" across every product. Use repeated runs, confidence intervals/bootstrapping, or sensitivity checks where rigor is needed—never treating big sample counts as a substitute for realistic workloads.

### 7.2. Check Sample Counts per Slice

If endpoint A carries 95% of traffic and endpoint B carries 5%, overall p99 mostly reflects A. Measuring B's p99 requires adequate samples **for B specifically**—likewise for cache misses, large tenants, or mobile networks.

### 7.3. Never Pick the Percentile After Seeing the Results

Before running tests, lock in:
- Metrics and target percentiles;
- SLI thresholds;
- Measurement windows;
- Load conditions;
- Sample sizes / confidence requirements;
- How errors and timeouts are handled.

Dropping from p99 to p90 after seeing a bad run compromises reporting integrity.

## 8. Errors, Timeouts, and Missing Observations

A test logs **9,000 successes under 200 ms** and **1,000 timeouts at 10 seconds**. Reporting latency across the 9,000 successes alone produces a gorgeous p99 while **10% of requests failed**.

### 8.1. Separate Three Outcomes

| Outcome | Examples | What to Record |
| --- | --- | --- |
| **Successful response** | `200`/`201`/`202` with valid semantics. | Latency at defined milestone, payload, business status if relevant. |
| **HTTP error response** | `429`, `500`, `503`, `504`, `403`. | Error latency, status/code, error rate, root cause. |
| **No valid response** | Network timeout, TLS error, connection reset. | Configured deadline, elapsed time until abort, failure type, attempts. |

Do not lump every HTTP `4xx` into provider "availability errors" blindly: client-malformed `400`s may be excluded per contract. However, **never drop `429`/`503` just to pretty up numbers**—define error budgets cleanly and consistently.

### 8.2. Censored Observations

A request timing out at 5 seconds tells us it **did not succeed within 5 seconds**—not how long it would have taken with infinite patience. Recording timeouts as 5,000 ms, omitting them completely, or mixing them with `200`s alters results differently.

Good practice:
- Report **timeout counts/rates** explicitly;
- State clearly which request subset latency distributions cover;
- Against an SLI "succeeds within ≤500 ms," timeouts **fail**;
- Never cite success-only percentiles to claim "99% of all requests succeed fast."

### 8.3. Eligible-Request Fast-Success Ratio Beats Conditional p95

Example:

\[
\text{Fast-success ratio} =
\frac{\#\{\text{eligible requests succeeding within }\le 500\mathrm{ms}\}}
{\#\{\text{all eligible requests}\}}
\]

If 98% succeed within 500 ms, 1% error, and 1% time out, **fast success = 98%**—never report 99% just because success-only p99 is low.

## 9. Aligning Client, Gateway, and Service Measurements

A request records:
- Client end-to-end: **800 ms**;
- Gateway upstream duration: **650 ms**;
- App handler duration: **120 ms**;
- DB query: **70 ms**.

Gaps can stem from gateway queueing, network transit, proxying, TLS, connection acquisition, or body transfer. **Never subtract numbers blindly** across differing clocks, milestones, or overlapping spans.

### 9.1. Tracing to Pinpoint the Critical Path

Useful traces include:
- Request/correlation ID;
- Route template, status, tenant tier, or workload class;
- Gateway, authentication, and authorization durations;
- DB pool wait and query execution;
- Downstream attempts and timeouts;
- Cache hits/misses;
- Serialization and response write;
- Retry attempts.

Never record raw access tokens, emails, learner names, or sensitive PII in traces "for easy debugging."

### 9.2. Place Load Generators Realistically

In-datacenter benchmarks skip internet RTT and packet loss, misrepresenting remote mobile users. Often run two complementary tests:
- **Server capacity tests** from stable nearby networks to expose backend bottlenecks;
- **Synthetic/real-user end-to-end tests** across representative network profiles to measure UX.

Never publish one unannotated p95 mixing both.

## 10. What Is a Representative Workload?

A representative workload reproduces request types, sequencing, data shapes, and arrival timing **closely enough to validate the claim at hand**. It needn't mirror production 100%, yet any simplifications that skew conclusions must be disclosed.

A certificate API might see:
- 55% detail GETs;
- 20% filtered/paginated list GETs;
- 10% note PATCHes;
- 10% async certificate-issuance POSTs;
- 5% operation status GETs.

These are **illustrative proportions**, not real telemetry. Testing 100% cached detail GETs and claiming readiness for full traffic misleads everyone.

### 10.1. Six Dimensions to Specify

1. **Operation mix:** routes, methods, HTTP/business outcomes.
2. **Payload/data shape:** body sizes, item counts, filter/sort complexity.
3. **Caller population:** users, tenants, roles, client classes, authorization rates.
4. **State:** existing, newly created, modified, deleted records; cache warmth.
5. **Arrival pattern:** timing distribution, off-peak/peak, bursts, concurrency.
6. **Environment/dependencies:** DB scale/indexes, network, configs, provider quotas, failures.

Matching RPS while missing the other five dimensions still gives an **unrepresentative** test.

## 11. Building Operation Mixes from User Journeys

A user opening a certificates page might:
1. GET profile;
2. GET 20-certificate list;
3. Open one certificate detail;
4. Possibly download PDF;
5. Possibly request a new certificate.

Instead of totally independent random calls, model **journeys and state dependencies**:
- Only some users issue POSTs;
- POSTs create resources followed by post-write reads;
- `202` responses trigger status polling;
- Users download PDFs only for permitted certificates;
- `401` errors do not count as successful journey completions.

### 11.1. Sample Workload Matrix

| Operation | Share | Typical Payload | Likely Hot Path |
| --- | ---: | --- | --- |
| GET certificate by ID | 55% | 2–20 KiB, mostly existing | Cache + DB read + authorization. |
| GET certificate collection | 20% | 20–100 item page, filter/sort | DB indexes + count + pagination. |
| PATCH certificate note | 10% | Small JSON, `If-Match` | Transactions, locks, audit events. |
| POST issuance request | 10% | Small JSON, `Idempotency-Key` | Admission + durable enqueue. |
| GET operation status | 5% | 1–4 KiB JSON | State read + polling/TTL. |

This is an **illustrative test profile**; update from anonymized production telemetry without exposing PII. Pre-launch systems can estimate from expected business journeys and mark assumptions clearly.

### 11.2. Equal RPS Can Carry Vastly Different Costs

A 1 KiB cached GET costs pennies compared to a report POST calling three providers. "300 RPS" reveals little about CPU, DB writes, or external quotas. Representative load tests weigh **cost-weighted operation mixes** and completed business outcomes.

## 12. Test Data Must Match Production Scale and Distribution

A staging DB with **1,000 rows** behaves nothing like production with **50 million rows**. Query plans, cardinality, index selectivity, cache residency, sorting, and pagination all shift with scale.

### 12.1. Data Characteristics to Model

- Total resources and resources per tenant;
- Active/archived/deleted ratios;
- Text field lengths and JSON/file sizes;
- Null ratios and optional fields;
- Course–learner–certificate fan-out;
- Filter selectivity (`status`, `issuedAt`, `courseId`);
- Page depth distribution: page 1 vs. deep pages/cursors;
- Hot-key skew and high-activity learners;
- Ratio of huge tenants to tiny tenants;
- Mutation rates invalidating caches/indexes.

**Never clone one million identical rows.** Skewed or synthetic uniform data misleads query planners and exaggerates cache hits.

### 12.2. Test Data Safety

Prefer synthetic or properly anonymized data approved for test use. Never copy live tokens, passwords, emails, birthdates, or real grades into loosely guarded staging environments. Extract **aggregated, non-identifying statistical distributions** when mirroring production shapes.

## 13. Tenants, Roles, and Permissions Affect Real Latency

Multi-tenant authorization can involve:
- Verifying access tokens;
- Loading tenant memberships;
- Checking scopes/actions;
- Verifying ownership or course assignments;
- Enforcing row/object-level filters;
- Applying field-level projections.

Benchmarking without authn/authz, or using one super-admin user everywhere, **fails to represent** normal learners or instructors.

### 13.1. Tenant Skew Matters More Than Average Tenant Size

A few tenants hold millions of certificates while most hold hundreds. Testing only small tenants misses slow scans on huge tenants; testing only one huge tenant skews cache locality. Stratify tests across:
- Small tenants;
- Medium tenants;
- Large tenants;
- Bursting "hot" tenants;
- Tenants with complex role hierarchies.

Avoid exposing sensitive real tenant names in shared reports; label by size tiers or anonymized IDs.

### 13.2. Never Sacrifice Authorization for Better p99

A "fast path" fetching certificates by ID without tenant checks is fast yet broken. Tests must continuously verify **zero unauthorized data leaks**, including across caches, batches, and pagination. Do not blindly flag intentional `403` rejections as performance failures; separate expected authorization denials from valid requests.

## 14. Measure Warm Cache, Cold Cache, and Cache Misses Separately

Repeating a single `certificateId` yields 99.9% cache hits. Production traffic spanning millions of IDs hits caches far less often.

### 14.1. Three Useful Phases

1. **Cold cache:** empty cache at startup, revealing startup amplification.
2. **Warm-up:** bring caches, connection pools, and JIT to representative state per plan.
3. **Steady state:** measure over a stable window with realistic hit/miss ratios.

Do not report warm-up anomalies as steady-state SLOs, yet **do not hide cold-start storms** if deploys restart pods often.

### 14.2. Measure Hits and Misses Separately

Example:
- Cache hit p95: 30 ms;
- Cache miss p95: 450 ms;
- Hit rate: 90%.

Never compute combined p95 as \(0.9\times30+0.1\times450\). Combine the **underlying full observation distributions**—never average quantiles.

### 14.3. Freshness and Permissions Are Mandatory

When testing caches:
- Keys partition tenant/subject/auth contexts accurately;
- `Cache-Control`, `ETag`, `Vary`, and TTLs obey policy;
- Read-your-writes contracts aren't broken by stale cache hits;
- Revoking permissions blocks stale permit reuse;
- Cache stampedes don't overload the DB.

A fast cache violating permissions or freshness **fails the test**.

## 15. Representative Load Models Timing, Not Just Request Totals

Two workloads both send 60,000 requests in 10 minutes:
- A sends steady 100 req/s;
- B fires 1,000 req/s bursts separated by quiet gaps.

Total requests match, yet B can exhaust pools, trigger `429`s, grow queues, and spike p99.

### 15.1. Arrival Characteristics to Model

- Off-peak baseline;
- Peak hours;
- Bursts at class/registration open times;
- Synchronized spikes after notifications;
- Scheduled end-of-day partner sync jobs;
- Post-outage retry waves;
- Marketing launches;
- Partner batch schedules.

Model **actual peaks and rhythms** when known, not 24-hour average RPS.

### 15.2. Arrival Rate vs. Concurrency

Arrival rate is requests starting per second; concurrency is requests simultaneously in flight. At constant arrival rate, rising latency **raises required concurrency** if the system admits requests.

Never assume "100 virtual users = 100 RPS"; virtual user throughput varies with think time, response duration, and workflows.

## 16. Open-Loop vs. Closed-Loop Load Generation

### 16.1. Closed-Loop

A virtual user:
1. Sends request;
2. Waits for response;
3. Sleeps for "think time";
4. Repeats.

When the server slows down, virtual users slow their send rate automatically. This mirrors interactive human users reasonably, yet **masks offered load** when testing independent arrival capacity.

### 16.2. Open-Loop

The generator schedules requests at a fixed arrival rate largely independent of response times. This exposes saturation clearly when offered rate **exceeds capacity**: queues grow, errors rise, goodput plateaus.

Ensure the generator has ample CPU, sockets, and workers to sustain the schedule. When **the load generator itself saturates**, actual sent RPS falls below target and invalidates API capacity claims.

### 16.3. Coordinated Omission

**Coordinated omission** happens when a load tool accidentally **pauses or omits scheduled arrivals while waiting on a slow response**, hiding how badly an independent arrival stream queues up.

For instance, aiming for 100 req/s, one 5-second stall blocks the loop from firing the next 499 requests; only one 5-second request gets recorded while skipped arrivals disappear from the histogram.

Mitigations:
- Pick a load model matching real traffic;
- Use arrival-rate schedulers when testing offered-load capacity;
- Track `scheduled vs started vs completed vs dropped iterations`;
- Account for **scheduled arrival delays** and queueing where tools support it;
- Don't dismiss all closed-loop tests as wrong—they fit think-time human flows, just not every capacity question.

## 17. Little's Law Connects Throughput, Latency, and Concurrency

For a steady-state system with consistent measurement boundaries:

\[
L = \lambda W
\]

Where:
- \(L\): average requests **in the system**;
- \(\lambda\): steady-state throughput (requests/s);
- \(W\): average time a request spends in the system (seconds).

At **400 req/s** throughput and **0.25 s** mean residence time:

\[
L=400\times0.25=100
\]

Under steady-state assumptions, roughly **100 requests are in flight on average** within that boundary.

### 17.1. Three Common Mistakes

1. Substituting **p95** for \(W\), when the law requires the **mean**.
2. Plugging in **offered rate 800 req/s** when the system only completes 400 req/s and backlogs grow (unstable system).
3. Mixing client end-to-end time with server-only concurrency lacking matching queue/network boundaries.

Little's Law sanity-checks measurements; it is **not** a p99 estimator or overload latency predictor.

## 18. Matching Test Types to Goals

| Test Type | Goal | Sample Scenario | Signals to Watch |
| --- | --- | --- | --- |
| **Baseline / smoke** | Verify scripts, auth, correctness, telemetry | Light traffic covering all routes | Counts, statuses, data accuracy |
| **Load test** | Validate SLOs at expected traffic | Sustained peak-hour load | p95/p99, goodput, errors, resources |
| **Stress test** | Find saturation point and failure modes | Ramp RPS past expected peak | Goodput plateau, `429`/`503`, queues |
| **Spike test** | Test sudden bursts and recovery | Jump 100 → 800 RPS then drop | Queue growth, recovery, autoscale lag |
| **Soak / endurance** | Catch long-running degradation | Sustained load for hours as allowed | Memory leaks, pool exhaustion, disk/log growth |
| **Resilience / fault-injection** | Verify degradation under dependency failures | DB replica lag, downstream timeouts, cache loss | Fail-safe behavior, retries, deadlines, recovery |
| **Capacity planning** | Size serving headroom safely | Stepped load levels at full scale | Max goodput within error/latency budgets |

**Never run disruptive stress/spike tests against shared or production environments without explicit approval and guardrails.** Staging often shares DBs or external provider quotas with production.

### 18.1. Ground Load Levels in Evidence

If peak forecast is 300 RPS, test tiers might be:
- Baseline: 30 RPS;
- Expected peak: 300 RPS;
- Headroom: 390 RPS;
- Approved spike: 600 RPS briefly.

These are **illustrative only**, not standard targets. Anchor loads to real telemetry, growth projections, and infra limits.

## 19. Running a Reproducible Test

### 19.1. Before Running

- Lock objectives and pass/fail gates.
- Record environment, build version, and feature flags.
- Verify datasets, tenancy, roles, and test credentials.
- Check health of DB, caches, queues, downstreams, and quotas.
- Confirm load generator capacity.
- Prepare emergency stop procedures, owners, and scheduled test window.
- Verify dashboards, trace sampling, metrics, and logs.
- Run a low-load correctness smoke test across all routes.

### 19.2. During the Run

- Execute scheduled warm-up and ramp-up.
- Record offered, started, and completed rates—not just returned RPS.
- Watch p50/p95/p99 alongside error/timeout rates.
- Monitor CPU, RAM, DB pools, locks, cache hits, network, queues, provider throttles.
- Track terminal completion of `202` async jobs.
- Note any deploys, failovers, GC storms, or cache invalidations.
- Abort immediately if safety guardrails trip.

### 19.3. After the Run

- Wait for background jobs to finish or explicitly report incomplete ones.
- Merge latency distributions accurately within scope.
- Compute goodput and success rates.
- Reconcile created resources to catch duplicates or dropped writes.
- Verify tenant/permission invariants, concurrency safety, and idempotency.
- Diagnose bottlenecks and propose one measurable improvement.
- Archive test config, dataset/version, dashboards, and limitations.

## 20. Illustrative JSON Load Plan

This is an **illustrative spec**, not a specific tool's native format:

```json
{
  "testName": "certificate-api-representative-load",
  "environment": "isolated-staging",
  "targetOfferedRateRps": 300,
  "steadyDurationSeconds": 600,
  "warmupSeconds": 120,
  "arrivalModel": "scheduled-arrivals",
  "operationMix": [
    {"name": "GET certificate", "weight": 0.55},
    {"name": "GET list", "weight": 0.20},
    {"name": "PATCH note", "weight": 0.10},
    {"name": "POST issue request", "weight": 0.10},
    {"name": "GET operation", "weight": 0.05}
  ],
  "cacheState": "warm-realistic-key-distribution",
  "tenantDistribution": "small-medium-large-hot",
  "dataset": "synthetic-production-shape",
  "authentication": "real-validation-test-identities",
  "clientTimeoutMs": 5000,
  "limits": {
    "maxPayloadKiB": 256,
    "maxGeneratedJobs": 3000
  },
  "safety": {
    "stopIfGlobalErrorRateAbove": 0.15,
    "stopIfSharedDependencyUnhealthy": true
  }
}
```

**Important:** verify business correctness from app responses and wire automated stop conditions to live monitoring. A JSON plan does not enforce safety unless backed by executable logic. For open-loop capacity checks, confirm **actual started rate** matches target schedule and record dropped iterations.

## 21. Reference Load Script: Arrival Schedule and Route Mix

Example using **k6 JavaScript** syntax for authorized test environments. Replace base URL, tokens, IDs, data, and safety guards with your assigned test resources.

```js
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    representative_load: {
      executor: "ramping-arrival-rate",
      startRate: 10,
      timeUnit: "1s",
      preAllocatedVUs: 100,
      maxVUs: 400,
      stages: [
        { duration: "2m", target: 30 },
        { duration: "5m", target: 100 },
        { duration: "2m", target: 100 },
        { duration: "1m", target: 10 }
      ]
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    "http_req_duration{scenario:representative_load}": [
      "p(95)<500",
      "p(99)<1500"
    ]
  }
};

const baseUrl = __ENV.BASE_URL || "https://api.example.test";

export default function () {
  if (!__ENV.ACCESS_TOKEN) {
    throw new Error("Missing test access token");
  }

  const headers = {
    Authorization: "Bearer " + __ENV.ACCESS_TOKEN,
    Accept: "application/json"
  };

  // Random mix illustrates approximate ratios over large samples.
  const x = Math.random();
  let response;

  if (x < 0.55) {
    response = http.get(
      baseUrl + "/v1/certificates/cert_synthetic_1",
      {
        headers,
        tags: { name: "GET /v1/certificates/{id}" }
      }
    );
  } else if (x < 0.75) {
    response = http.get(
      baseUrl + "/v1/certificates?limit=20&status=ISSUED",
      {
        headers,
        tags: { name: "GET /v1/certificates" }
      }
    );
  } else if (x < 0.85) {
    response = http.patch(
      baseUrl + "/v1/certificates/cert_synthetic_2",
      JSON.stringify({ note: "Synthetic test note" }),
      {
        headers: {
          ...headers,
          "Content-Type": "application/json",
          "If-Match": "\"synthetic-version\""
        },
        tags: { name: "PATCH /v1/certificates/{id}" }
      }
    );
  } else if (x < 0.95) {
    response = http.post(
      baseUrl + "/v1/certificate-requests",
      JSON.stringify({ completionAttemptId: "synthetic_attempt" }),
      {
        headers: {
          ...headers,
          "Content-Type": "application/json",
          "Idempotency-Key": "synthetic-illustration-only"
        },
        tags: { name: "POST /v1/certificate-requests" }
      }
    );
  } else {
    response = http.get(
      baseUrl + "/v1/certificate-requests/op_synthetic_1",
      {
        headers,
        tags: { name: "GET /v1/certificate-requests/{id}" }
      }
    );
  }

  check(response, {
    "expected HTTP response": (r) =>
      [200, 201, 202, 204].includes(r.status)
  });
}
```

### 21.1. Fixes Needed Before Running for Real

This snippet is **not production-ready load-test code**:

- `BASE_URL` uses an example domain.
- `ACCESS_TOKEN` must be a least-privilege test credential; never hardcode secrets.
- Hardcoded IDs and ETags can trigger `404`/`412`, distorting the workload.
- A fixed `Idempotency-Key` collapses all POSTs onto one operation instead of creating realistic business work.
- Having all VUs PATCH the **same** resource exaggerates lock contention unrealistically.
- `Math.random()` mix converges only with large sample counts; verify actual ratios.
- Lacks user-journey sequencing, per-request timeouts, retry budgets, pagination cursors, data skew, and job completion checks.
- Global thresholds mask heavy-route p99s; set per-route thresholds and verify business success.
- Generator load can fall behind schedule if VUs/CPU cap out; monitor `dropped_iterations` and started rates.
- Tools may default-classify certain statuses as failed; explicitly mark expected responses for `202` or intentional business `4xx`s without counting genuine rejections as successes.

**Never run this script against unapproved live environments.** Its purpose is illustrating load schedules, route tags, and quantile thresholds.

### 21.2. Good Generators Maintain Valid State

For PATCH and POST:
1. Pre-seed authorized resources/tenants.
2. Assign each VU resources within its scope.
3. Fetch current ETags before conditional updates when workflows require them.
4. Generate fresh idempotency keys per **new business intent**, reusing the key only on **retries of that intent**.
5. Capture operation IDs from `202` responses for polling.
6. Verify terminal statuses and final side effects.
7. Clean up test data per environment rules.

Never "fix a red test" by removing `If-Match`, authorization, or validation.

## 22. Defining Testable SLIs and SLOs

An SLI must define **the eligible request set** and pass condition. Example:

> Over 28 days, at least 99% of eligible certificate read requests return a valid response within ≤500 ms end-to-end under the published synthetic measurement setup.

Mathematical form:

\[
\mathrm{FastSuccessRate}=
\frac{\mathrm{GoodRequests}_{\le 500ms}}
{\mathrm{EligibleRequests}}
\]

Notes:
- **Good** must satisfy HTTP/business contracts, data accuracy, and permissions.
- **Eligible** needs explicit rules—never exclude slow cohorts arbitrarily.
- Errors and timeouts typically count as bad events; agree upfront.
- Never conflate synthetic end-to-end probes with global Real User Monitoring (RUM).
- Evaluate within matching scopes, windows, loads, and client profiles.

### 22.1. p95 Latency vs. Fast-Success Ratio

"p95 of successful responses under 500 ms" can pass even while 20% of requests fail. "95% of eligible requests succeed within 500 ms" properly fails in that scenario. For critical APIs, **fast-success rate** prevents hiding failures behind clean percentiles.

### 22.2. Pair Latency Targets with Target Throughput

Achieving p95 = 100 ms at 10 req/s proves nothing about 1,000 req/s. Latency SLO tests must **state offered load and achieved throughput**. If the generator failed to reach target load, capacity remains unproven.

### 22.3. SLOs for Async Jobs

Examples:
- 99% of job-submission POSTs reply within 500 ms;
- 99% of eligible jobs complete within 10 minutes;
- Terminal failure rate stays below target;
- Monitor queue depth and oldest pending age so stuck jobs never go unnoticed.

Never report 100 ms admission p95 as certificate-issuance p95.

## 23. Hypothetical Load Results Table and Interpretation

Suppose after warm-up, under identical workload mix and data shape, three stepped runs record:

| Offered RPS | Completed Goodput | Error/Timeout | p50 Success | p95 Success | p99 Success | Queue Wait p95 | CPU |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **100** | 99/s | 0.3% | 80 ms | 210 ms | 450 ms | 12 ms | 38% |
| **250** | 246/s | 1.0% | 110 ms | 470 ms | 1,200 ms | 100 ms | 72% |
| **400** | 260/s | 31% | 190 ms | 2,100 ms | 6,000 ms | 1,700 ms | 96% |

**Completely hypothetical data.** "Error/timeout" and goodput need not sum to 100% in every window due to in-flight requests; here windows are assumed steady and reconciled.

### 23.1. Interpretation

- At 100 RPS, goodput tracks offered rate and p99 stays low.
- At 250 RPS, goodput still tracks offered rate yet p99 rises sharply, possibly breaching SLOs.
- At 400 RPS, offered load rises yet **goodput stalls at 260/s**: clear **capacity saturation**, surging queue wait and error rates.
- 96% CPU is a strong clue yet **does not prove** CPU is the sole bottleneck; check DB/connection pools, GC, downstreams, and latency breakdown.
- If target SLO is p95 ≤500 ms and error <1% at 300 RPS, do not interpolate between 250 and 400—test 300 directly and inspect variance.

### 23.2. Why Not Call 400 RPS the API's "Capacity"?

400 is **offered load**, not successful business work completed. "Capacity" requires qualifying constraints: e.g., maximum goodput while p95 ≤500 ms, errors stay below cap, permissions/safety hold, and queues do not grow unboundedly.

## 24. Investigating Bad p99: From Distribution to Root Cause

A practical triage sequence:

1. **Verify the sample:** same route, window, traffic mix, statuses, and cache hit/miss ratio?
2. **Verify the client:** any client timeouts, generator saturation, or network drops?
3. **Compare offered vs. completed:** are queues building up?
4. **Separate server/TTFB/transfer:** slow backend or large payload/network?
5. **Trace the critical path:** DB wait, locks, pools, remote calls, serialization?
6. **Check caches:** hot-key expiry, stampedes, miss ratio, invalidation?
7. **Check downstreams:** quotas, retries, timeouts, circuit breakers?
8. **Check concurrency:** pools, workers, GC, CPU throttling?
9. **Diff deployments/configs:** recent code, feature flags, indexes, or data shape shifts?
10. **Change one thing deliberately** and re-run the same workload.

### 24.1. Don't Optimize Only the Slowest Endpoint by Mean

A low-volume endpoint with p99 = 30 seconds can block critical journeys; a hot endpoint with p95 = 400 ms can burn most cluster CPU. Prioritize by **user impact, business severity, frequency, and engineering cost**—not a blind p99 leaderboard.

## 25. Checking Performance Regressions After API Changes

Changes such as:
- Adding object-level authorization checks;
- Changing pagination queries;
- Enabling compression;
- Adding caches;
- Migrating DB or search indexes;
- Swapping serializers;
- Adding webhook signature verification;
- Changing page-size limits;

can shift p95/p99 or goodput. Never drop security checks to protect p99: **optimize the implementation of mandatory controls**.

### 25.1. Controlled A/B Comparisons

Hold constant:
- Workload matrix;
- Dataset and indexes;
- Cold/warm cache policy;
- Offered load and ramp schedule;
- Instance sizes and configs;
- Measurement milestones;
- Dependency versions and retry settings.

Repeat runs to avoid flukes, and note uncontrolled variance such as noisy neighbors or shared provider quotas.

### 25.2. Regressions Go Beyond "p95 Increased"

A change might yield:
- p95 down 10%;
- Error rate up from 0.1% to 3%;
- Cost per operation up 50%;
- Stale cached data;
- Tenant isolation broken.

Never declare success merely because a latency graph looks prettier.

## 26. What Belongs in a Load Test Report?

Reports must enable others to **reproduce and audit conclusions**, not just admire dashboard screenshots.

### 26.1. Sample Report Structure

```yaml
test_id: certificate-api-load-2026-11-27
service: INTEGRATION_API_FUNDAMENTALS
environment: isolated-staging
build_version: example-build-1
data_version: synthetic-dataset-v3
workload:
  scenario: representative-user-journey
  offered_rps_target: 250
  arrival_model: scheduled-arrivals
  duration_minutes: 10
  warmup_minutes: 2
  operation_mix:
    get_certificate: 0.55
    get_collection: 0.20
    patch_note: 0.10
    post_certificate_request: 0.10
    get_operation: 0.05
measurement:
  point: client-response-body-complete
  percentile_method: mergeable-histogram
  success_definition: expected-business-result
  timeouts_counted_as_bad: true
observed:
  started_requests: 150000
  completed_requests: 149700
  successful_requests: 148200
  p50_ms_successful: 110
  p95_ms_successful: 470
  p99_ms_successful: 1200
  incomplete_requests: 300
constraints:
  tenant_isolation_verified: true
  duplicate_side_effects_detected: 0
  secrets_in_logs: false
notes:
  - Numbers only illustrate report structure.
  - Cite real source metrics and reconcile totals in actual runs.
```

These values are illustrative, not live run data. Production reports must set `constraints` true only after **explicit verification tests**—never assume true because no errors jumped out.

### 26.2. Minimum Required Fields

- System/version/environment;
- Test dataset and distribution;
- Workload mix, arrival rate, concurrency, and ramp schedule;
- Measurement points, percentile method, sample sizes, and window;
- Offered, started, completed, success, error, timeout, and dropped load;
- Per-route and properly merged cluster p50/p95/p99;
- Resource/DB/cache/network/queue metrics;
- Correctness/authorization/idempotency verification;
- Pass/fail gates and uncertainty bounds;
- Bottlenecks, recommendations, limitations, and reproduction steps.

## 27. Case Study: Cache Benchmark "Passed" Yet Production Crawled

### 27.1. Context

A team tests `GET /v1/courses/course_123` for 10 minutes from one in-datacenter client:
- 95% cache hit rate;
- 2 KiB responses;
- No authentication or tenant permission checks;
- Zero writes or mutations;
- One ID called repeatedly;
- Closed-loop load generator.

They report p99 = 40 ms at 2,000 RPS. Post-launch, real users generate:
- Thousands of distinct course IDs;
- Course and tenant authorization;
- 20–100 KiB payloads;
- Distant mobile networks;
- Course edits invalidating caches;
- Filtered/paginated list GETs.

Production p99 runs much higher without **contradicting** the benchmark: **the workloads were completely different**.

### 27.2. Redesigning the Test

| Skew | Scenario Fix |
| --- | --- |
| Single hot key | Realistic ID and hot-key distributions. |
| Cached GETs only | Mix lists, details, writes, and cache invalidations. |
| Authn/authz disabled | Use realistic test identities/roles/tenants and verify access. |
| 2 KiB payloads | Mirror production response sizes. |
| Single LAN location | Separate capacity tests from synthetic remote-client tests. |
| Closed-loop hides offered rate | Add scheduled-arrival tests for capacity/saturation. |
| Only `2xx` p99 tracked | Include `4xx`/`5xx`, timeouts, goodput, and dropped iterations. |
| No correctness checks | Assert data accuracy and zero cross-tenant leaks. |

The lesson isn't "caching failed"—it's that **test conditions must match the real contract promise**.

## 28. Practice Exercise: Peak-Hour Testing for the Certificate API

**Context:** A multi-tenant learning platform opens certificate issuance season. Forecasts:
- Normal load **80 RPS**;
- Peak load **250 RPS**;
- 1-minute burst up to **500 RPS**;
- 70% web users, 20% mobile, 10% backend integration;
- Large tenants hold hundreds of thousands of certificates; small tenants hold hundreds;
- 10% POSTs submit background issuance requests;
- Client timeout 5 seconds for GETs; separate deadline for operation status;
- Certificate payloads hold sensitive fields barred from public caches.

All figures are **hypothetical exercise inputs**, not real traffic.

### 28.1. Tasks

1. Define **latency SLIs** for GET by ID and GET collection: measure to body completion or TTFB? Justify.
2. Propose a route mix across **web, mobile, and backend**; note assumptions if lacking telemetry and how to update later.
3. Choose **sample counts, test duration, and run count** adequate for p99; explain why no single universal number exists.
4. Build a test-data matrix covering small/large/hot tenants, filters, sorts, page sizes, and cache warmth.
5. Design steady tests at 80 and 250 RPS plus a 500 RPS spike with **safety gates**.
6. Compare closed-loop journey tests vs. open-loop capacity tests and their distinct goals.
7. Plan how to prevent timeouts or dropped iterations from hiding true p95/p99.
8. Define goodput, error rate, and business completions/s for `POST 202`.
9. If success p95 = 300 ms yet 8% time out, does the SLO "99% of eligible requests complete within 500 ms" pass? Explain.
10. Apply Little's Law at 200 req/s steady throughput and 0.3 s mean in-system time.
11. Describe how to merge histograms across nodes; explain why averaging per-node p99s fails.
12. Contrast p99 on cache hits vs. misses, and design a cache-stampede test.
13. Include verification checks for authn/authz, read-your-writes, `ETag`/`If-Match`, and idempotency keys.
14. Design checks confirming retried POSTs never issue duplicate certificates.
15. Outline a report covering offered/completed/goodput rates, latency distributions, errors/timeouts, and bottlenecks.
16. Propose one performance improvement and an A/B verification plan holding workload fixed.

### 28.2. Guided Sample Answers

**Task 9:** Fails. If 8% time out and count as eligible, at most 92% can succeed—making "99% within 500 ms" impossible regardless of how low success-only p95 sits.

**Task 10:**

\[
L=\lambda W=200\times0.3=60
\]

Under steady state and consistent boundaries, roughly **60 requests are in the system on average**.

**Task 11:** Merge raw samples, compatible histogram buckets, or mergeable distribution sketches—**never average node p99s**.

**Task 14:** Each distinct intent uses a fresh key, retries of that intent reuse the same key, and providers/workers enforce domain idempotency or reconciliation on side effects.

## 29. Given–When–Then Acceptance Criteria

### AC-01 — p95/p99 Computed on Well-Defined Observation Sets

```gherkin
Given the system collects latency and status by route template
When reporting p95 or p99 for an endpoint
Then the report states measurement milestone, window, and request set
And does not arbitrarily mix client total time with server handler duration
```

### AC-02 — Low Mean Does Not Mask Slow Tails

```gherkin
Given 95 requests at 100 ms, 4 at 800 ms, and 1 at 5000 ms
When reporting nearest-rank distribution metrics
Then mean is reported as 177 ms
And p95 is 100 ms, p99 is 800 ms, and max is 5000 ms
And dashboards do not claim zero slow requests based solely on mean
```

### AC-03 — Node p95s Never Averaged

```gherkin
Given node A serves many fast requests and node B serves few slow requests
When computing cluster-wide p95
Then the system merges raw observations or compatible histograms
And never averages A's and B's p95 values
```

### AC-04 — Small Samples Never Used to Promise Production p99

```gherkin
Given a test run contains only 20 requests
When reporting p99
Then the report discloses sample-size limits and estimation method
And does not treat that value as sufficient for production p99 SLO commitments
```

### AC-05 — Timeouts Never Excluded to Inflate SLIs

```gherkin
Given 90 fast successful requests and 10 timeouts
When computing fast-success SLI across 100 eligible requests
Then the 10 timeouts do not count as fast successes
And timeout rate is reported separately
```

### AC-06 — End-to-End Latency Measured Properly

```gherkin
Given server processing takes 50 ms yet the response body is very large
When the client receives the first byte and then downloads the remaining body
Then client total response time includes full body transfer per definition
And TTFB is never published as total client download time
```

### AC-07 — Operation Mix Reflects Real Integration Traffic

```gherkin
Given production traffic mixes detail GETs, list GETs, PATCHes, async POSTs, and status polls
When running a representative load test
Then workload weights reflect the agreed, justified operation mix
And never substitutes a single cached GET for all traffic
```

### AC-08 — Test Data Covers Large and Small Tenants

```gherkin
Given production has small, large, and hot tenants
When generating synthetic test datasets
Then datasets capture key cardinality tiers and filter distributions
And test metrics are analyzed by tenant/workload tier
```

### AC-09 — Authorization Enforced Under Load

```gherkin
Given certificate endpoints require tenant and object permissions
When load tests run GET and PATCH traffic
Then authentication and authorization continue running on every request
And cross-tenant data is never leaked to hit target RPS
```

### AC-10 — Warm and Cold Caches Reported Separately

```gherkin
Given the API has sharply different cache-hit and cache-miss paths
When measuring performance before and after warm-up
Then results record cache state and hit/miss ratios
And hot-cache p99 is never reported as representative of all traffic
```

### AC-11 — Load Generators Never Silently Drop Offered Load

```gherkin
Given a test schedules 300 requests per second
When server latency climbs and free VUs drop
Then the test tracks scheduled, started, completed, and dropped iterations
And never claims 300 RPS capacity if the generator started only 150 RPS
```

### AC-12 — Coordinated Omission Considered

```gherkin
Given target traffic arrives independently of response latency
When a closed-loop generator throttles down as the server slows
Then the report documents model limitations and coordinated-omission risk
And supplements with appropriate tests for independent offered load
```

### AC-13 — Goodput Separated from Raw HTTP Attempts

```gherkin
Given the API returns 2xx, 429, 503, and timeouts
When calculating completed throughput and goodput
Then offered request rate and successful business throughput appear separately
And not every HTTP response counts as business success
```

### AC-14 — SLIs Evaluated at Target Offered Load

```gherkin
Given a performance goal targets 250 RPS
When only a 50 RPS test meets the p95 threshold
Then the system is not declared compliant at 250 RPS
And testing verifies latency and error rates at the committed load
```

### AC-15 — Spikes Preserve Overload Protections

```gherkin
Given a load test injects short bursts past normal capacity
When the system saturates
Then the API applies 429/503/backpressure per contract as needed
And never returns fake 200/202 for unaccepted or undone work
And records recovery behavior after the burst subsides
```

### AC-16 — Soak Tests Catch Stuck Jobs and Leaks

```gherkin
Given the system runs at steady load over an extended duration
When running endurance tests
Then memory, connection pools, queue depth, and oldest pending jobs are monitored
And evaluation does not inspect completed operations alone
```

### AC-17 — `202` Admission and Completion SLOs Separated

```gherkin
Given certificate POST returns 202 before workers issue the certificate
When evaluating performance
Then admission latency is measured at the POST response
And business completion latency is measured to terminal operation status
And 202 time is never reported as certificate issuance time
```

### AC-18 — Retries Never Duplicate Business Effects

```gherkin
Given a POST created an operation yet the response dropped
When the client retries the same intent with a valid idempotency key
Then the server links to the original operation per contract
And load tests verify zero duplicate business side effects
```

### AC-19 — Bottleneck Conclusions Backed by Evidence

```gherkin
Given p99 spikes and goodput plateaus as offered load climbs
When analyzing test results
Then the team correlates queue wait, CPU, DB, network, cache, and downstream metrics
And never guesses a bottleneck from one aggregate chart alone
```

### AC-20 — Performance Changes Preserve Compatibility

```gherkin
Given an optimization alters cache headers, page sizes, or response projections
When benchmarking before and after on identical workloads
Then latency, goodput, errors, correctness, and privacy are all checked
And consumer contracts and backward compatibility remain verified
```

### AC-21 — Tests Are Reproducible

```gherkin
Given a performance report informs a release decision
When a reviewer inspects the report
Then environment, build, dataset version, workload, load schedule, and measurement methods are documented
And others can repeat the test under equivalent conditions
```

### AC-22 — Generator-Limited Runs Never Claim API Capacity Limits

```gherkin
Given load-generator CPU or sockets hit saturation
When scheduled request rates can no longer be dispatched cleanly
Then the run is marked generator-limited
And never reported as the API's maximum capacity
```

## 30. Common Mistakes When Measuring p95/p99

| Mistake | Consequence | Fix |
| --- | --- | --- |
| "Look only at average latency." | Hides slow tails and timeouts. | Track p50/p95/p99 plus error rates. |
| "p99 is the slowest request." | Ignores outliers past p99. | Inspect max/outliers where relevant. |
| "p95 = 300 ms means all requests stay under 300 ms." | Misunderstands quantiles. | Applies only to ~95% of measured sample. |
| "Average each node's p95." | Wrong cluster p95. | Merge raw samples or compatible histograms. |
| "Use 20 requests to prove p99." | Huge uncertainty. | Increase samples, note uncertainty, use realistic workloads. |
| "Measure successful requests only." | Timeouts and errors vanish. | Use eligible denominator and track bad outcomes. |
| "Server span = user experience." | Misses network, queueing, body transfer. | Measure client, gateway, and server with clear milestones. |
| "100 VUs = 100 RPS." | Wrong arrival math. | Measure actual started rate and think time. |
| "Open-loop always matches real users." | Misses response-paced feedback. | Match model to question being tested. |
| "Closed-loop always measures capacity." | Hides overload / coordinated omission. | Use scheduled arrivals when testing offered capacity. |
| "Load generators never bottleneck." | Under-drives target load. | Monitor generator CPU, dropped iterations, network. |
| "One hot-key GET represents the API." | Overstates caches, skips writes/lists. | Mix routes and realistic key distributions. |
| "Tiny staging DB tests huge production." | Query plans and cardinality diverge. | Match production scale and skew. |
| "Skip permissions during load tests." | Skewed timings and security blind spots. | Keep authn/authz inside the workload. |
| "Warm cache always represents reality." | Ignores cold starts and invalidation. | Test cold, warm, misses, and mutations. |
| "Fast `202` means fast job." | Ignores completion SLO. | Measure admission and terminal completion separately. |
| "1,000 HTTP responses/s = 1,000 business ops/s." | Counts `429`/`503`/accepted jobs wrongly. | Measure contract-defined goodput. |
| "Test only average daily load." | Bursts overwhelm production. | Run baseline, peak, spike, stress, and soak tests. |
| "High CPU must be the only bottleneck." | Misses locks, DB, queues, network. | Trace critical paths and correlated metrics. |
| "Great p99 justifies cross-tenant cache leaks." | Severe correctness/privacy breach. | Treat safety as a hard non-negotiable constraint. |
| "Compare only p95 after tuning." | Errors, cost, or correctness may degrade. | Compare multi-metric vectors on fixed workloads. |
| "Omit workload details from reports." | Unreproducible and unverifiable. | Record full config, sample counts, windows, and caveats. |

## 31. Checklist Before Publishing Load Test Results

- [ ] Clear goal stated: latency, goodput, workload capacity, cost, or async completion.
- [ ] `SERVICE_NAME` and endpoints scoped accurately to the module/integration.
- [ ] Client end-to-end, TTFB, gateway, and server milestones clearly separated.
- [ ] p50/p95/p99 reported with estimator method, sample counts, and time windows.
- [ ] Node percentiles never averaged into cluster percentiles.
- [ ] Sample sizes adequate for target quantiles; uncertainty noted clearly.
- [ ] Max/outliers, errors, timeouts, and network failures tracked alongside percentiles.
- [ ] SLIs use well-defined eligible denominators without stripping timeouts.
- [ ] Offered, started, completed, and successful business throughput separated.
- [ ] Dropped iterations and generator-limited runs flagged transparently.
- [ ] Workload mix matches target routes, methods, payloads, and response sizes.
- [ ] Synthetic data captures scale, cardinality, filters, sorts, and hot-key skew.
- [ ] Test environment includes small/large/hot tenants, roles, and real permission checks.
- [ ] No unauthorized live secrets or PII used in tests or logs.
- [ ] Cold/warm/hit/miss caches and invalidations tested per plan.
- [ ] Open-loop vs. closed-loop choice and coordinated-omission limits documented.
- [ ] Tests cover normal, peak, and burst loads; stress/soak/fault tests run where needed.
- [ ] Approvals and safety gates enforced so shared systems aren't harmed.
- [ ] Generator CPU/network and arrival dispatch observed throughout.
- [ ] Resource metrics captured: CPU, memory, DB wait, caches, queues, network, downstreams.
- [ ] GET/POST/async latencies grouped by route template rather than lumped together.
- [ ] Separate business-completion SLO tracked for `202` + background jobs.
- [ ] Pagination, caching, retries, authn/authz, and idempotency kept contract-compliant.
- [ ] Verified correctness, tenant boundaries, and zero duplicate side effects.
- [ ] Baseline, build versions, feature flags, and dataset versions recorded for reproducibility.
- [ ] SLIs/SLOs and pass/fail gates locked **before** running tests.
- [ ] Report lists rejections, errors, timeouts, incomplete work, and policy exclusions.
- [ ] Capacity claims tied to goodput, latency, and error budgets—not offered RPS alone.
- [ ] Before/after comparisons match environments and workloads, noting uncontrolled shifts.
- [ ] Optimizations preserve privacy, data freshness, and backward compatibility.
- [ ] Bottlenecks justified via traces and metrics rather than guesswork.
- [ ] Runbooks exist for p99 spikes, generator saturation, stampedes, and job backlogs.
- [ ] Results published with timestamps, windows, scope, and applicability limits.

**Key takeaway:** Measuring performance via **p50/p95/p99** reveals both typical experiences and slow tails, yet percentiles mean something only when **milestones, sample sets, errors/timeouts, and calculation methods are explicit**. A **representative load test** mirrors route mixes, data scale, tenants/permissions, caching, arrival timing, client profiles, and dependencies—never a single hot-key GET or bare RPS count. Sound API engineering combines **latency distributions + goodput + errors/timeouts + resource saturation + business correctness**, then fixes real bottlenecks without trading away privacy, consistency, reliability, or compatibility.
