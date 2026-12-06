# Choosing Initial Percentage, Observation Time, and Ramp-up Conditions

> **Chapter:** Canary Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** choosing initial Canary traffic weight, sample size, and observation window; designing conditions to ramp up, hold, stop, or roll back based on application health, SLOs, and business metrics on Kubernetes or cloud.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Select an initial Canary ratio based on risk level, traffic volume, isolation capability, and treatment capacity.
2. Distinguish request ratio, user ratio, and resource ratio allocated to Canary.
3. Calculate minimum sample sizes and observation times needed to detect changes in error rate or latency.
4. Design promotion gates based on technical metrics, business metrics, data reliability, and safety conditions.
5. Determine when to increase traffic, hold to gather more data, halt rollout, or roll back.
6. Apply progressive delivery workflows with Kubernetes Gateway/Ingress/service mesh or cloud load balancers.

## 2. Canary is a controlled chain of decisions

**Canary deployment** routes a small portion of traffic or a user group to a new version while the stable version continues serving the rest. The operations team observes the new version's impact under real load before deciding whether to expand its scope.

A typical cycle:

```text
Prepare Stable and Canary
          |
          v
Health checks + smoke tests
          |
          v
Set initial ratio (e.g., 5%)
          |
          v
Observe enough samples and time
          |
          v
Evaluate promotion gates
      /       |        \
   PASS     INCONCLUSIVE  FAIL
    |           |          |
    v           v          v
 Ramp up      Hold ratio   Stop / rollback
    |       or gather more     |
    v                          v
Observe again           Investigate / fix
    |
    v
 100% traffic
    |
    v
Confirm stability and close
```

Initial percentages and observation times should not be chosen by habit or a fixed number for every service. They must reflect:

- The severity if the new version fails.
- The actual number of requests and users available for testing.
- The ability to distinguish metrics between Stable and Canary.
- The load Canary can safely sustain.
- How quickly errors surface and the business cycle length.
- Rollback capability and data compatibility.

Canary is not "send 5% and wait a few minutes." It is a decision-making process with explicit conditions, data, and accountable owners.

## 3. Choosing the initial Canary ratio

### 3.1. Traffic ratio is not Pod ratio

If the Gateway sends 5% of requests to Canary, that does not mean you only need 5% of Stable's Pod count.

Pod count must be based on QPS, request heaviness, safe throughput, concurrency, latency, and redundancy. For example, Stable has 20 Pods, each safely handling 100 requests/second; peak traffic is 2,000 requests/second. A 5% Canary weight corresponds to about 100 requests/second. One Pod might suffice by basic arithmetic, but production usually requires more to survive instance failure, zone distribution, bursts, and uneven requests.

Also ensure Stable retains enough capacity if rollback sends 100% of traffic back to it. If Stable only holds 95% of load, Canary has no safe exit path when traffic must revert.

### 3.2. Request, user, and cohort ratios differ

- **Request-based weight:** the router splits requests by weight. A single user may hit both Stable and Canary.
- **User/cohort-based assignment:** a group of accounts or users is stably assigned to Canary; suitable when a consistent experience across requests is needed.
- **Session-based routing:** keeps requests of the same session on one backend, avoiding state loss, though actual shares may deviate from configured weights.
- **Header/cookie/region routing:** targets a test group by specific criteria; headers must be protected against user spoofing.

If an experiment affects data or behavior across a session, assigning by user/tenant is usually easier to analyze than random request splitting. If the goal is simply evaluating backend load handling, request-based routing can work well.

### 3.3. Factors determining the starting ratio

| Factor | Start smaller when | Consider a higher ratio when |
|---|---|---|
| Impact severity | Errors could miscalculate money, lose data, breach security, or break transactions | Low-risk UI/logic change, easily toggled off with no side effects |
| Isolation level | Shared DB, cache, queue, or sensitive dependencies | Strong isolation; test data and side effects are bounded |
| Traffic volume | High traffic yields sufficient samples even at low ratios | Low traffic prevents small ratios from generating enough samples |
| Metric reliability | Versions/cohorts are not yet separated or telemetry is lacking | Version-segmented dashboards, baselines, and alerts exist |
| Capacity | Canary starts with few replicas or downstream is near limits | Canary is load-tested and has spare headroom |
| Rollback capability | Stable is unverified for full load or schema is incompatible | Stable handles full load, rollback is rehearsed, and data is compatible |

### 3.4. Illustrative percentage steps

A common ramp-up schedule might be:

```text
1% -> 5% -> 10% -> 25% -> 50% -> 100%
```

Some systems use 5% → 25% → 50% → 100%. High-risk systems may start at 1% or lower; low-traffic systems sometimes need higher initial shares to gather enough samples. These are examples, not mandatory rules.

The first ratio must be small enough to bound impact if bugs happen, yet large enough to yield meaningful data within the observation window. If 1% equals 2 requests per hour, stability cannot be concluded after 5 minutes. If 1% equals thousands of requests per second, 1% is already substantial load.

### 3.5. Calculating expected Canary load

Simple formula:

```text
QPS_canary = QPS_total × traffic_weight

Pods_canary = ceil(QPS_canary / safe_QPS_per_pod)
```

Where `safe_QPS_per_pod` is the measured throughput within acceptable latency/error limits, not maximum throughput before overload.

Example:

- Peak traffic: 4,000 requests/second.
- Initial ratio: 2%.
- Safe throughput per Canary Pod: 80 requests/second.

```text
QPS_canary = 4,000 × 0.02 = 80 requests/second
Pods_canary = ceil(80 / 80) = 1 Pod (theoretical)
```

A single Pod is a single point of failure. If single-Pod fault tolerance and multi-zone distribution are required, at least two or three Pods may be needed depending on architecture. Re-measure actual load, as requests vary in CPU/DB cost and traffic may concentrate on one instance due to sticky sessions.

## 4. Choosing observation time

Observation time is the period spent collecting data after setting a traffic weight before deciding to expand or reduce scope. It must be long enough to:

- Collect a reliable number of requests/samples.
- Cover latency incurred by dependencies and asynchronous jobs.
- Observe critical business cycles.
- Detect slow-burn bugs like memory leaks, retry storms, queue backlogs, or cache misses.
- Avoid mistaking natural hourly/daily variations for effects of the new version.

### 4.1. Do not use one duration for all signal types

| Signal | Suggested observation window | Rationale |
|---|---|---|
| Startup/readiness/restarts | Immediately post-deploy and first few minutes | Catch startup bugs or crash loops |
| HTTP 5xx/timeouts | After sufficient requests, often minutes at high traffic | Error rates need enough samples |
| p95/p99 latency | Needs sufficient requests and representative load mix | Percentiles are unstable at low sample counts |
| DB/queue/dependencies | Match processing lag and retry cycles | Bugs may surface after initial requests |
| Memory leak/saturation | Tens of minutes or longer depending on workload | Trends need time to emerge |
| Conversion/payments/orders | Match transaction count and business cycle | Fewer samples than raw HTTP requests |
| Batch/cron/nightly jobs | Cover at least one meaningful run cycle | Canary must be verified on this load type |

These durations are guidelines only. If workloads have hourly or daily cycles, a 5-minute window cannot prove those jobs work properly.

### 4.2. Sample count matters more than the wall clock

An error rate observed over 10 requests does not carry the same confidence as one over 100,000 requests. At low traffic shares, you may need to wait longer to reach the minimum sample count.

Estimating Canary request count:

```text
N_canary = QPS_total × traffic_weight × observation_seconds
```

For example, peak traffic is 500 requests/second, Canary weight is 2%, 10-minute window:

```text
N_canary = 500 × 0.02 × 600
         = 6,000 requests
```

If total system traffic is only 5 requests/second, the same 2% over 10 minutes yields only:

```text
N_canary = 5 × 0.02 × 600 = 60 requests
```

60 requests may be far too few to conclude a low error rate or reliable latency percentiles. Increase duration, increase ratio, use controlled synthetic traffic, or add separate tests.

### 4.3. Determining sample size for error rates

If zero errors are observed across `n` independent requests, the "rule of three" approximation estimates the 95% upper bound on the error rate as roughly:

```text
Upper 95% bound ≈ 3 / n
```

For example, zero errors in 300 requests still yields an upper bound near 1%; it does not prove a 0% error rate. For an upper bound near 0.1%, roughly 3,000 error-free requests are needed under independence assumptions. Real traffic can be correlated by user, session, tenant, or time, so this calculation is statistical intuition rather than a substitute for formal test design.

When evaluating a small change in error rate, compare Canary against Stable during the same time and load conditions. Avoid concluding from tiny sample sizes or groups with differing traffic mixes.

### 4.4. The observation window must cover representative load

If a rollout happens at 2 AM when traffic is low and mostly read-only, you cannot infer the new version is safe for daytime peak traffic with heavy writes. Consider:

- Peak and off-peak hours.
- Read/write request mix, tenants/regions, devices, and client versions.
- Retries, timeouts, and queue processing.
- Scheduled tasks or batches.
- Low-frequency, high-consequence business events.

For high-risk changes, consider holding Canary across a peak period or representative batch job before expanding.

## 5. Designing ramp-up conditions (promotion gates)

A **promotion gate** is a set of conditions that must pass before increasing traffic share or expanding cohorts. Gates must be explicit, measurable, have an accountable owner, and define actions when data is insufficient.

### 5.1. Deployment health gates

Baseline conditions:

- Canary Pods are Ready and Available for the required duration.
- No abnormal restarts, OOMs, or CrashLoops.
- Service/Gateway/Ingress routes properly to Canary backends.
- Smoke tests succeed through the real traffic path.
- No critical config, secret, permission, or dependency errors.

### 5.2. SLO and technical metric gates

| Metric | Example promotion condition | Stop condition |
|---|---|---|
| Error rate | Canary no worse than Stable beyond allowed margin | 5xx/timeouts breach absolute limit or show large delta |
| p95/p99 latency | Within SLO with no significant regression | p95/p99 exceeds threshold across sufficient-sample window |
| Saturation | CPU/memory/connection pool retain headroom | OOM, throttling, or pool near exhaustion |
| Restarts | No abnormal increase over Stable | Crash loops or repeated restarts |
| Dependencies | Downstream errors/timeouts within bounds | Retry storms, circuit breakers tripping continuously |
| Queues | Backlog/consumer lag stable | Continuously growing backlog or poison messages |

Do not rely on a single aggregate metric. For example, HTTP 200 can still return miscalculated prices; normal latency can coexist with duplicate database writes.

### 5.3. Business gates

Set service-specific invariants:

- Payment success rate does not drop beyond allowed tolerance.
- Zero duplicate orders or lost orders.
- Pricing/discount calculations follow business rules.
- Transaction completion rate shows no meaningful degradation.
- No access control violations or data leaks occur.

For rare but severe indicators like incorrect monetary amounts, never use average percentages to overlook a confirmed occurrence. A single critical error can trigger an immediate stop.

### 5.4. Data and compatibility gates

Before ramping up, verify:

- v1/v2 safely read and write the current schema concurrently.
- New messages/events are still handled by old consumers or use versioned contracts.
- No destructive migrations occur within the rollback window.
- Cache serialization, idempotency keys, and sessions remain compatible.
- Traffic can revert to Stable without corrupting data.

Canary limits traffic to the new version, but it does not automatically isolate writes to shared DBs or queues. If incompatible side effects are detected, stop immediately and assess affected data.

## 6. Three outcomes of an observation window

Not every window leads to ramping traffic or rolling back. Distinguish three states:

```text
PASS
  All gates met, sufficient samples, representative load.
  -> Proceed to increase ratio per planned step.

INCONCLUSIVE
  Insufficient samples, missing metrics, unrepresentative traffic,
  or unstable signals.
  -> Hold current ratio, extend window, or supplement tests.

FAIL
  Gate breached, critical business error,
  or signs of data impact.
  -> Stop promotion, drop Canary to 0 / roll back,
     investigate and verify recovery.
```

**INCONCLUSIVE is not PASS.** If traffic is too low, dashboards do not distinguish versions, or telemetry is missing, never increase the ratio simply because no errors were seen.

## 7. Scheduling ramp-up steps by risk

A sample schedule:

| Step | Canary weight | Purpose | Condition to proceed |
|---|---:|---|---|
| 0 | 0% | Deploy and smoke test new backend | Pods Ready, dependencies and config verified |
| 1 | 1% | Expose real traffic at small scale | Sufficient samples, no critical gate breaches |
| 2 | 5% | Validate under higher load | Error/latency/business metrics within thresholds |
| 3 | 10% | Expand to broader request mix | No regressions and Stable retains enough capacity |
| 4 | 25% | Test behavior under substantial load | Representative business cycles covered |
| 5 | 50% | Verify both versions handling heavy load | No saturation or dependency anomalies |
| 6 | 100% | Complete traffic cutover | Final validation and post-release monitoring |

This is only an example. Not every tier is mandatory; steps may be skipped if risk is low and metrics respond quickly, or finer steps added for sensitive changes.

### 7.1. Ramp by load, not percentage alone

As traffic fluctuates by hour, the same weight produces vastly different QPS. 5% of 100 QPS is only 5 QPS, while 5% of 20,000 QPS is 1,000 QPS.

Therefore, consider setting both limits:

- Maximum weight at the router.
- Maximum QPS/concurrency Canary is permitted to handle.

If needed, use rate limiting or capacity autoscaling so a promotion step does not unexpectedly overwhelm Canary.

### 7.2. Do not ramp if Stable lacks rollback capacity

Before every promotion, verify Stable can reabsorb the added traffic if Canary must stop. At 50/50, rolling back to Stable means Stable must handle 100% of load. If Stable only has capacity for 60%, a rollback will overload the system.

Maintain Stable capacity, autoscaling policies, and downstream headroom throughout the Canary window.

## 8. When to ramp up, hold, stop, or roll back?

| Decision | Conditions | Action |
|---|---|---|
| **Ramp up** | All gates PASS, enough samples, representative traffic, Stable has capacity | Advance one planned step and start a new window |
| **Hold** | Insufficient samples, fluctuating metric, business cycle incomplete | Keep weight, extend observation, add synthetic tests |
| **Stop promotion** | Regression needs investigation without immediate traffic cut | Pause rollout, collect logs/traces/metrics |
| **Traffic rollback** | Canary breaches thresholds, Stable is healthy and data is compatible | Set weight to 0, confirm new requests return to Stable |
| **Incident response** | Data corruption, security bug, or side effects spilling into shared resources | Halt changes, isolate, remediate data/dependencies, coordinate incident |

Clarify what layer "rollback" refers to:

- **Traffic rollback:** moving new requests off Canary back to Stable.
- **Application rollback:** reverting Canary workloads to the previous image.
- **Feature rollback:** disabling a feature flag.
- **Data recovery:** fixing/restoring/compensating impacted data.

Setting weight to 0 does not undo already-processed requests, recall emitted messages, or automatically restore data. Data-write bugs require dedicated runbooks.

## 9. Canary configuration examples on Kubernetes

### 9.1. Gateway API with 95/5 weights

Assume a Gateway controller supporting Gateway API, a Gateway `shop-gateway`, and two Services `checkout-stable`/`checkout-canary`. Each Service targets Ready Pods of its respective version.

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: shop-gateway
  hostnames:
    - checkout.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
```

Weights are relative; 95/5 expresses expected distribution. Gateway controllers may distribute differently at small sample sizes, with sticky sessions, or over long-lived connections. Check route status and measure actual requests per backend.

Inspect configuration and endpoints:

```bash
kubectl get httproute checkout-route -o yaml
kubectl get endpointslices -l kubernetes.io/service-name=checkout-canary
```

After gates PASS, update weights step-by-step. When a gate FAILS, set Canary to 0 and verify the route has taken effect.

### 9.2. ingress-nginx Canary annotations

With ingress-nginx, a separate Ingress can declare the Canary backend and weight:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout-canary
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "5"
spec:
  ingressClassName: nginx
  rules:
    - host: checkout.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: checkout-canary
                port:
                  number: 80
```

These annotations are specific to ingress-nginx, not standard across all Ingress controllers. If using Gateway API, a service mesh, or a cloud load balancer, traffic-splitting configuration will differ.

### 9.3. Using Argo Rollouts for steps and analysis

Argo Rollouts is a progressive delivery controller that defines `setWeight`, `pause`, and `AnalysisTemplate` steps. Abbreviated example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout-api
spec:
  replicas: 10
  strategy:
    canary:
      canaryService: checkout-canary
      stableService: checkout-stable
      steps:
        - setWeight: 1
        - pause:
            duration: 5m
        - setWeight: 5
        - pause:
            duration: 10m
        - setWeight: 10
        - pause:
            duration: 10m
        - setWeight: 25
        - pause:
            duration: 15m
```

This illustrates steps and pause durations, not a complete production manifest. Add appropriate traffic routing, `AnalysisTemplate`/metric providers, success/failure thresholds, health checks, and abort rules. Timed pauses merely wait; they do not prove metrics pass unless analysis is configured.

## 10. Choosing observation windows by service type

| Workload type | How to pick the window | Priority metrics |
|---|---|---|
| High-traffic stateless API | Sufficient requests and at least some representative peak periods | 5xx, timeouts, p95/p99, CPU/memory |
| Transactional/checkout API | Sufficient real transactions and completed processing cycles | Payment success, order integrity, duplicates, error rate |
| Async worker | Enough time for queues to receive and process representative backlogs | Consumer lag, retries, DLQ, processing latency |
| Batch/nightly job | Cover one run cycle or controlled replay run | Job success, duration, data reconciliation |
| Low-traffic service | Extend duration or use synthetic traffic | Sample counts, errors by request class, contract/business tests |
| Service prone to memory leaks | Observe long enough for memory usage trends to appear | Memory trend, restarts, GC, saturation |
| Seasonal/peak service | Observe or test at representative load | Throughput, queues, downstream, latency |

Waiting a full day is not mandatory if representative load can be generated in staging or via safe synthetic traffic. However, do not use synthetic traffic as a substitute for behaviors that only surface with real data, real permissions, or real side effects.

## 11. Decision-making examples with numbers

Suppose a checkout API has Stable and Canary. Baseline in the same time frame:

- Stable: 100,000 requests in 10 minutes.
- Stable error rate: 0.20%.
- Stable p95: 180 ms.
- p95 SLO: 250 ms.
- Initial Canary weight: 5%.

After 10 minutes:

- Canary has 5,000 requests.
- Canary error rate: 0.24%.
- Canary p95: 190 ms.
- No critical business errors.
- CPU/memory retain headroom, DB connections are stable.

Promotion can be considered if predefined thresholds allow this error rate and latency delta, sample size is sufficient, traffic mix is comparable, and other gates PASS. Do not decide solely because p95 is below the SLO; evaluate regressions against Stable.

Another window:

- Canary has 800 requests.
- Zero 5xx observed.
- Business metrics show no completed transactions yet.
- Dashboard lacks tenant-segmented metrics.

The outcome is **INCONCLUSIVE**, not PASS. Hold the ratio or add tests, wait for enough transactions, and fix telemetry.

A critical case:

- Canary receives only 1% of requests.
- One transaction is caught miscalculating payment amount due to a data bug.

Halt promotion immediately and trigger incident response. Do not wait for 5,000 requests because a single confirmed monetary bug can be an absolute stop condition.

### Example distinguishing signals and decisions

| Signal | Interpretation | Decision |
|---|---|---|
| Slight error rate rise with tiny sample | Insufficient data | Hold ratio and collect more samples |
| p95 rises but traffic mix differs | Unfair comparison | Stratify by endpoint/tenant |
| Zero 5xx but payment success drops | Business logic bug | Stop promotion, investigate |
| Pods Ready but high CPU throttling | Unstable runtime health | Hold/stop, add capacity or fix resources |
| Canary stable but Stable lacks full-load capacity | Rollback unsafe | Do not ramp further until capacity plan is ready |

## 12. Practice: designing a Canary plan for checkout-api

**Scenario:** `checkout-api` handles 1,500 requests/second at peak. Stable runs 15 Pods. Load tests show each Pod safely handles 120 requests/second. v2 modifies promotion logic and a database query. The team wants to start Canary during off-peak hours, then expand before the next peak.

### Tasks

1. Propose an initial ratio (1%, 2%, or 5%) and justify by risk, load, and isolation capability.
2. Calculate expected Canary QPS at each ratio.
3. Calculate minimum Canary Pods at 120 QPS/Pod; recommend practical replica counts considering zones and single-Pod failure.
4. Determine whether Stable has enough capacity to reabsorb 100% traffic upon rollback.
5. Select technical and business metrics; set promotion/abort thresholds.
6. Calculate Canary request counts over 5-, 10-, and 20-minute windows at each ratio.
7. Choose a window with sufficient samples that covers promotion transaction completion.
8. Define INCONCLUSIVE conditions and handling for missing metrics.
9. Design a ramp-up schedule and criteria for moving to 100%.
10. Rehearse traffic rollback, feature rollback, and inspection of written data.

### Suggested calculation table

At 1,500 total QPS:

| Canary weight | Expected QPS | Min Pods at 120 QPS/Pod |
|---:|---:|---:|
| 1% | 15 | 1 |
| 2% | 30 | 1 |
| 5% | 75 | 1 |
| 10% | 150 | 2 |
| 25% | 375 | 4 |
| 50% | 750 | 7 |

These are theoretical Pod counts rounded up without redundancy. If surviving a single Pod failure is required, add at least one replica; zone distribution, capacity, and topology spread also affect Pod count.

Stable's 15 Pods × 120 QPS/Pod = 1,800 QPS assumed safe throughput, providing roughly 20% headroom at 1,500 QPS. Still, verify via load testing and account for DB/downstream limits. If stable cannot actually survive peak alone, increase capacity before expanding Canary.

### Expected sample counts

At 1,500 QPS assuming steady traffic:

| Weight | 5 minutes | 10 minutes | 20 minutes |
|---:|---:|---:|---:|
| 1% | 4,500 | 9,000 | 18,000 |
| 2% | 9,000 | 18,000 | 36,000 |
| 5% | 22,500 | 45,000 | 90,000 |

These calculations are expected request counts, not guarantees of independent or representative samples. If actual traffic is lower than peak, or if session affinity or retries apply, use real measured figures.

### Post-window decision template

| Window | Weight | Actual samples | Error rate | p95/p99 | Business metric | Conclusion |
|---|---:|---:|---:|---:|---|---|
| 1 | 1% | | | | | PASS / INCONCLUSIVE / FAIL |
| 2 | 2% | | | | | PASS / INCONCLUSIVE / FAIL |
| 3 | 5% | | | | | PASS / INCONCLUSIVE / FAIL |
| 4 | 10% | | | | | PASS / INCONCLUSIVE / FAIL |
| 5 | 25% | | | | | PASS / INCONCLUSIVE / FAIL |
| 6 | 50% | | | | | PASS / INCONCLUSIVE / FAIL |
| 7 | 100% | | | | | PASS / INCONCLUSIVE / FAIL |

### Self-check questions

1. **Why can 1% be too large for a very high-traffic service?**  
   *Because 1% of a large peak QPS can still impose substantial load on Canary and dependencies.*

2. **Why is 10 minutes not always a sufficient observation window?**  
   *Because samples may be lacking, business cycles unaddressed, or slow bugs like memory leaks/queue backlogs unexposed.*

3. **Does zero errors in 100 requests prove safety?**  
   *No. Small samples retain a high error-rate upper bound; evaluate confidence and representativeness.*

4. **When metrics lack sufficient data, should we ramp up or hold?**  
   *Hold or add tests. INCONCLUSIVE is not PASS.*

5. **Does a 5% Canary guarantee only 5% of users are affected?**  
   *No, if weights split requests; users can hit both versions, and shared data side effects can spread.*

6. **When must you stop immediately before the observation window finishes?**  
   *When severe bugs involving data, security, transactions, or predefined abort conditions are detected.*

## 13. Promotion gate checklist

**Before opening Canary**

- [ ] Selected request-based or cohort-based routing.
- [ ] Calculated Canary QPS and Pod count based on safe throughput.
- [ ] Stable has capacity to reabsorb 100% traffic.
- [ ] Health checks, smoke tests, and dependencies pass.
- [ ] Metrics distinguish Stable/Canary with a contemporaneous baseline.
- [ ] API/schema/events are compatible; data rollback is addressed.
- [ ] Defined percentages, observation windows, sample sizes, and decision owner.

**Before each percentage increase**

- [ ] Canary Pods Ready/Available with no abnormal restarts.
- [ ] Sufficient request/transaction volume and representative load.
- [ ] Error rate, latency, and saturation within thresholds.
- [ ] Business metrics violate no invariants.
- [ ] Queues, databases, and downstream services stable.
- [ ] Stable can still carry load on rollback.
- [ ] Window outcome is PASS, not INCONCLUSIVE.

**When stopping or rolling back**

- [ ] Halted promotion and preserved logs/traces/metrics.
- [ ] Reverted traffic to Stable if data permits.
- [ ] Verified new requests have left Canary.
- [ ] Assessed side effects, events, and written data.
- [ ] Disabled feature flag if bug is isolated to flag-controlled behavior.
- [ ] Rolled back image only if old version is compatible.
- [ ] Monitored metrics and reconciled business state post-recovery.

**Conclusion:** initial Canary percentage must be small enough to bound risk yet large enough to yield meaningful samples; observation time must cover both sample counts and business cycles; ramp-up conditions must combine health, SLOs, capacity, data, and business metrics. When data is insufficient, hold the ratio and keep verifying. When severe bugs appear, stop promotion immediately. Only expand to 100% when gates pass and Stable still has a safe rollback path.
