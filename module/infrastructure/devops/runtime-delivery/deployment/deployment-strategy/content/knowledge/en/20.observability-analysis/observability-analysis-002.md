# Tracking Error Rate, Latency, Traffic, and Saturation

A service can still respond to requests while its quality of service has degraded: errors spike on an endpoint, p95 latency stretches out, traffic exceeds capacity, or CPU, memory, connection pools, and queues approach their limits. Looking only at Pod Ready status or a single aggregate metric can cause operations teams to detect incidents too late or miss whether the root cause lies in the application, infrastructure, or a dependency.

The four golden signals — **errors, latency, traffic, and saturation** — provide visibility into service health from both the user perspective and load-handling capacity. This lesson belongs to the **Observability and Analysis** chapter of DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. Learners will define and measure the four signals, build dashboards/alerts, interpret metrics in Kubernetes, and use them as gates during rollout or rollback.

## 1. The Four Golden Signals Answer Four Questions

| Signal | Question | Example metrics | Anomaly signs |
| --- | --- | --- | --- |
| Errors | How many requests or tasks are failing? | HTTP 5xx rate, failed job ratio, timeout rate | Error rate rises, errors cluster on a route or release |
| Latency | How long does it take to complete a request? | p50/p95/p99 request duration | p95/p99 rises even while average stays low |
| Traffic | How much demand is entering the system? | Requests/second, messages/second, bytes/second | Bursts, traffic mix shifts, or larger request sizes |
| Saturation | How much capacity remains on resources or dependencies? | CPU, memory, disk I/O, connection pool, queue depth | Resources near limits, throttling, rising backlog and wait times |

The signals are interrelated. Higher traffic can raise saturation; higher saturation typically pushes latency up; when timeouts occur or queues fill up, errors climb. However, they do not always appear in that sequence. A logic bug can increase error rate at low CPU; a slow dependency can raise latency while traffic remains flat.

~~~text
Traffic increases / workload shifts
              |
              v
     Saturation builds up
              |
              v
      Latency climbs high
              |
              v
        Timeouts / Errors
              |
              v
        SLO is impacted
~~~

This diagram illustrates a common capacity-shortage chain. In real incidents, use metrics, logs, and traces to establish causality; never assume every error stems from resource exhaustion.

## 2. Define Metrics Before Building Dashboards

A metric is meaningful only when you know exactly what it counts, what the denominator is, over what time window it is aggregated, and whether retries/health checks are included.

An HTTP service should define at minimum:

- Where requests are counted: gateway, ingress, application handler, or downstream client?
- Which requests are in the denominator: all requests, business requests only, or eligible requests?
- Are client-canceled requests counted as errors?
- Are 4xx errors from invalid user input counted against the service error budget?
- How is a request recorded when the gateway times out (504) while the backend finishes processing?
- Are retries counted as separate requests or grouped with the logical operation?
- Are health checks, synthetic probes, and internal traffic separated from user traffic?

For example, the gateway may record a request as 504 due to timeout while the backend completes processing later. If the application only counts its final 200 response, the two views diverge. Measure both edge experience and internal processing outcomes, then correlate them via trace/correlation IDs.

### Counter, Gauge, and Histogram

| Metric type | Meaning | Examples | Analysis method |
| --- | --- | --- | --- |
| Counter | Only increases during process lifetime, may reset on restart | Total requests, total errors, total retries | Use rate/increase over a time window |
| Gauge | Value at a point in time, can rise or fall | CPU usage, memory, queue depth, active connections | Inspect current value, trend, min/max, and time near threshold |
| Histogram | Distribution of observations across buckets plus sum/count | Request duration, processing duration | Compute percentiles/quantiles or share exceeding threshold |
| Summary | Client-side quantiles plus count/sum depending on library | Local latency quantiles | Hard to aggregate quantiles accurately across instances; prefer histogram when aggregating |

Do not apply `rate()` to gauges like queue depth or memory usage. Do not directly average or sum per-Pod percentiles to derive a service-wide percentile. With histograms, aggregate buckets first and then compute quantiles.

## 3. Errors — Error Rate and Classification

Error rate is typically failed requests divided by total requests in the same window:

$$
\text{Error rate} =
\frac{\text{Failed requests}}{\text{Total requests}}
\times 100\%
$$

For example, if 5 minutes see 20,000 requests and 100 fail, the error rate is 0.5%. State clearly how "failed" is defined. An API may treat 5xx and timeouts as service errors; 4xx validation errors may be normal business behavior, whereas a sudden jump in 401/403 after a deploy may indicate an auth/config bug.

### Useful Error Categories

| Category | Examples | Interpretation |
| --- | --- | --- |
| Server errors | HTTP 500, 502, 503, 504 | Service or dependency failed to handle request |
| Client/business errors | HTTP 400, 404, 409, 422 | May be invalid requests or expected business outcomes |
| Authentication/authorization | HTTP 401, 403 | Token, policy, identity, or permission config may have changed |
| Timeouts | Gateway timeout, DB timeout, client timeout | Identify which layer timed out and whether the request kept running |
| Dependency errors | DB connection failure, downstream 5xx, broker unavailable | Failures may propagate across services |
| Background job failures | Job failed, retry, dead-letter | May not show up in HTTP error rates |

Do not lump all 4xx responses into the error budget if users normally send invalid input. Conversely, do not exclude all 4xx: a surge in 401 after key rotation can be a critical regression. Classify according to endpoint semantics and SLOs.

### Error Rate Must Accompany Absolute Counts

A 50% error rate across 2 requests may just be a single test failure; a 0.1% error rate across 10 million requests impacts thousands of users. Dashboards should display rate, error count, and traffic denominator together.

Under low traffic, use longer observation windows or minimum volume thresholds to avoid alerts triggered by a single request. For critical transactions like payments, even a single error may warrant a dedicated business alert.

## 4. Latency — Measuring Response Time Properly

Latency is the time from a defined start point to a defined end point. You can measure:

- End-to-end latency from when the gateway receives a request to when it returns a response.
- Application handler duration from entering the handler to returning the result.
- Dependency latency for database, Redis, or called services.
- Queue wait time and processing duration for background jobs.
- Time-to-first-byte or content load time on the client if experience must be measured in browser/mobile.

Measurement boundaries must be standardized. Gateway latency includes network and some middleware steps; handler latency may exclude ingress or load balancer queuing.

### Why Percentiles Matter

Averages hide slow request clusters. Suppose 99 requests finish in 100 ms and one request takes 10 seconds; the average is around 199 ms, yet one user waited 10 seconds. Percentiles reveal the tail of the distribution:

| Metric | Meaning |
| --- | --- |
| p50 | 50% of requests finish within this time or faster; close to typical experience |
| p90 | 90% of requests finish within this time or faster |
| p95 | 95% of requests finish within this time or faster; commonly useful for SLOs |
| p99 | 99% of requests finish within this time or faster; reflects tail latency |
| Max | Slowest request in the observation set; sensitive to outliers and sample size |

No single percentile fits every product. p95 suits many interactive APIs; p99 may matter for payment flows or dependency chains; batch jobs require total job completion time. Define targets based on user experience and service commitments.

### Histograms and Quantiles

With Prometheus histograms, duration metrics typically expose bucket, sum, and count series. Example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

This expression illustrates service-wide p95. Metric names and labels must match actual instrumentation. Histogram buckets must have sufficient granularity around the SLO threshold; overly coarse buckets yield rough percentile estimates.

Do not average per-Pod p95 values. Sum buckets across the labels you want to keep, then compute the quantile on the aggregated histogram.

## 5. Traffic — Measuring Load Volume and Mix

Traffic is not merely requests per second (RPS). A simple cache-read request is far cheaper than an order-creation request calling multiple dependencies.

Perspectives on traffic:

- Request rate by service, route, method, and status class.
- Throughput in bytes/second and response size.
- Concurrent requests and open connections.
- Queue message publish/consume rates.
- Batch size, job arrival rate, and workflow starts.
- Traffic by tenant group, region, client type, or release cohort.
- Cache hit/miss ratio and rate of requests calling downstream services.

### Traffic Mix Matters More Than a Single Total

If total RPS stays constant while report-generation requests jump from 5% to 40%, CPU and database load can surge. Dashboards should separate critical routes or workload classes while keeping label counts bounded to avoid high cardinality.

| Workload class | Load metrics | Reason to separate |
| --- | --- | --- |
| Read API | RPS, cache hit ratio, response bytes | Primarily consumes CPU/DB read/cache |
| Write API | RPS, transaction rate, conflicts/retries | Impacts locks, WAL, and consistency |
| Search/report | Concurrent queries, duration, bytes scanned | Can consume much more CPU/I/O than typical requests |
| Background worker | Jobs received/completed, processing rate | Backlog and completion time affect separate SLAs |
| External callback | Requests, retries, signature failures | Can create partner bursts requiring separate rate limits |

### Comparing Traffic Over Time

Always compare against baselines from equivalent times/contexts when traffic is periodic. Weekday peak hours differ from overnight; payroll days differ from normal days. Use 1–5 minute rate windows for operational dashboards and longer windows for trend analysis.

Do not conclude a release caused errors solely because traffic rose concurrently. Normalize by request mix, region, tenant cohort, or compare stable/candidate under equivalent load.

## 6. Saturation — Resource and Dependency Exhaustion

Saturation indicates how close a resource is to its limit or how much work is queuing for service. 70% CPU is not necessarily saturated; however, high CPU throttling, long run queues, and rising latency indicate the container is CPU-constrained. 80% memory may be normal; steadily climbing memory, GC pauses, and OOMKilled events are warning signs.

### Types of Saturation

| Resource | Metrics to inspect | Saturation signs |
| --- | --- | --- |
| CPU | Usage, throttling, run queue, load | Rising throttling, CPU near limit, requests waiting |
| Memory | Working set, RSS, heap, GC, OOM | Steadily growing memory, GC pauses, OOMKilled/eviction |
| Disk/storage | IOPS, throughput, latency, queue depth, free space | High I/O wait, rising disk latency, space nearly full |
| Network | Throughput, packet drops, retransmits, connection errors | Bandwidth or connection limits reached |
| Database | Active connections, pool wait, lock wait, query latency, replication lag | Pool exhaustion, lock contention, slow queries |
| Cache | Connections, ops/sec, memory, evictions, hit ratio | Rising evictions, higher latency or cache misses |
| Thread/worker pool | Active threads, pending tasks, queue length | Worker exhaustion, rising task wait and timeouts |
| Message broker | Queue depth, consumer lag, in-flight, oldest age | Consumers falling behind producers |
| External API | Concurrency, rate limits, timeouts, retries | Rising 429/5xx or quota limits hit |

Saturation usually requires looking at both utilization and waiting. A long wait queue indicates the resource cannot keep up with arrival rate; a full connection pool with rising acquire latency shows requests are waiting even when CPU looks low.

### CPU Throttling in Kubernetes

Container CPU limits can throttle processes even when the node still has spare total CPU. Track CPU usage alongside throttled periods/time. If CPU usage looks low while request latency is high, inspect throttling, thread pools, locks, and dependencies rather than blindly adding replicas.

### Memory and OOM

Memory near the limit can trigger OOM kills or evictions. Watch working set, heap/GC, restart reasons, and memory growth over time. If memory grows with request count or retained objects, scaling out increases total cluster memory without fixing the per-Pod leak.

## 7. RED and USE — Two Ways to Structure Observability

RED and USE are two frameworks complementing the four golden signals:

- **RED** for services/requests: Rate, Errors, Duration.
- **USE** for resources: Utilization, Saturation, Errors.

| Framework | Component | Question |
| --- | --- | --- |
| RED | Rate | How many requests is the service receiving? |
| RED | Errors | How many requests are failing? |
| RED | Duration | How long do requests take? |
| USE | Utilization | What percentage/time of the resource is in use? |
| USE | Saturation | Is work waiting or queuing up? |
| USE | Errors | Are there hardware/driver/resource errors? |

RED fits dashboards for APIs or workers; USE fits investigating nodes, disks, networks, databases, and pools. Do not force every service into an identical dashboard; keep the signal set consistent while choosing workload-specific metrics.

## 8. SLI, SLO, and Error Budget

Observability metrics become operational criteria only when tied to service objectives.

- **SLI (Service Level Indicator):** actual quality measurement, e.g., successful request ratio or ratio of requests completing under 300 ms.
- **SLO (Service Level Objective):** target set for an SLI over a window, e.g., 99.9% successful requests over 30 days.
- **SLA (Service Level Agreement):** service commitment to customers/partners, potentially tied to support or compensation terms.
- **Error budget:** allowable margin of non-compliance within the SLO window.

Example SLOs:

| SLI | Illustrative target | Measurement |
| --- | --- | --- |
| Availability/success | 99.9% of business requests succeed in 30 days | Good requests / eligible requests |
| Latency | 95% of eligible requests finish under 300 ms | Good latency events / eligible latency events |
| Async completion | 99% of jobs finish within 5 minutes | Jobs completed within 5 min / eligible jobs |

These numbers are examples only. Actual SLOs must reflect user expectations, architecture, baselines, and cost of reliability. Define eligible requests clearly, exclude maintenance/synthetic traffic where appropriate, and avoid excluding errors merely because they are inconvenient.

### Error Budget

With a 99.9% availability SLO, the error budget is 0.1% of eligible requests in the window. When the error budget burns quickly, the team can slow down risky feature releases, increase testing, or prioritize reliability work.

Do not use Pod uptime alone as an SLI. If Pods are 99.99% Ready yet users cannot complete checkout because a payment dependency fails, the service is not delivering the expected experience.

## 9. Instrumentation — Placing Metrics at the Right Boundaries

To measure the four signals reliably, instrument at the appropriate layers:

1. **Edge/gateway:** request count, response status, end-to-end latency, route, and upstream.
2. **Application:** handler duration, business outcome, exception class, and dependency calls.
3. **Runtime/container:** CPU, memory, GC, thread pools, restarts, and throttling.
4. **Dependency:** DB queries/connections/locks, cache latency/hits, downstream API errors.
5. **Queue/worker:** publish, consume, completion, retries, lag, and oldest message age.
6. **Client/synthetic:** browser/mobile experience or external cluster probes.

Use OpenTelemetry or equivalent instrumentation to generate correlated metrics, traces, and logs. Attach service name, service version, environment, region, and deployment/release identifiers appropriately. Do not put tokens, emails, raw user IDs, or sensitive data into telemetry.

### Metric Naming and Labels

Metric names should indicate units:

- `http_requests_total` — counter, request count.
- `http_request_duration_seconds` — histogram, duration in seconds.
- `worker_jobs_completed_total` — counter, completed jobs.
- `db_pool_connections_active` — gauge, active connections.
- `process_resident_memory_bytes` — gauge, memory in bytes.

Keep labels bounded in cardinality, such as service, route template, method, status class, region, and release. Avoid labels with nearly unique values per request such as full URLs with IDs, request IDs, user IDs, order IDs, or exception messages.

## 10. Overview Dashboard for a Service

An operational dashboard can be organized into rows:

| Row | Panels | Question to answer |
| --- | --- | --- |
| Service overview | Request rate, success/error rate, p50/p95/p99 | What are users experiencing? |
| Traffic mix | RPS by route/method/region | Where is load coming from and which workload is growing? |
| Saturation | CPU, throttling, memory, disk, network | Which resource is nearing its limit? |
| Dependencies | DB pool wait, query latency, cache hit, downstream errors | Where is the bottleneck? |
| Kubernetes | Ready replicas, restarts, pending Pods, HPA, rollout status | Does the workload have enough stable replicas? |
| Async processing | Queue depth, oldest age, consumer lag, DLQ | Are background workers keeping up? |
| Release comparison | Stable/candidate metrics by version | Does the new release introduce regressions? |
| SLO/error budget | Current SLI, burn rate, remaining budget | Are we burning reliability budget too fast? |

Dashboards should start with the questions on-call engineers need to answer, not a dump of every collectable metric. Panels linking to logs/traces and runbooks reduce investigation time.

## 11. Sample PromQL for the Four Signals

The expressions below are examples using illustrative metric names. Replace metrics and labels to match actual instrumentation; verify counter/gauge/histogram types before using in production.

### Traffic — Request Rate

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Request rate by route template:

~~~promql
sum by (route) (
  rate(http_requests_total[5m])
)
~~~

### Errors — HTTP 5xx Ratio

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
clamp_min(sum(rate(http_requests_total[5m])), 0.001)
~~~

If instrumentation uses `status_class` or another label, adjust the selector. Decide which 4xx codes belong in the error SLI and consider tracking timeouts/dependency failures separately.

### Latency — p95 from Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Average latency from histogram:

~~~promql
sum(rate(http_request_duration_seconds_sum[5m]))
/
clamp_min(sum(rate(http_request_duration_seconds_count[5m])), 0.001)
~~~

Average is useful for spotting broad trends but does not replace percentiles. Always keep p95/p99 for flows with tail latency requirements.

### Saturation — Container CPU Usage

Using standard container CPU metrics:

~~~promql
sum by (pod) (
  rate(container_cpu_usage_seconds_total{container!="",image!=""}[5m])
)
~~~

Comparing CPU usage against CPU limits requires joining the proper limit metric from kube-state-metrics or an equivalent source. Metrics and labels vary by cluster/runtime; avoid deploying unverified expressions as alerts.

### Saturation — Memory Working Set

~~~promql
sum by (pod) (
  container_memory_working_set_bytes{container!="",image!=""}
)
~~~

### Saturation — Connection Pool Pending

~~~promql
max by (service) (
  db_pool_pending_acquire
)
~~~

If pending acquires rise alongside acquire latency and request latency, the pool may lack capacity or connections are held too long. Check active/idle/max connections and database health before simply increasing pool size.

## 12. Symptom- and Impact-Based Alerting

Good alerts indicate that users or SLOs are impacted and point toward investigation paths. Do not page on every metric briefly crossing a static threshold.

Alert designs to consider:

- Error rate exceeds threshold over a sustained window with sufficient request volume.
- p95/p99 latency breaches SLO across multiple windows.
- Traffic surges above baseline while saturation approaches limits.
- Rising CPU throttling, memory pressure, or OOM restarts.
- Prolonged connection pool pending/acquire timeouts.
- Disk space or queue storage approaching limits.
- Dependency latency/errors rising concurrently with service latency.
- SLO burn rate showing rapid error budget consumption.

### Multi-Window, Multi-Burn-Rate

To avoid alerting on brief spikes, combine multiple time windows and error budget burn rates. For instance, a critical page can require a high burn rate in a short window that persists in a longer window; a warning alert can use a longer window with a lower threshold.

Do not apply a single burn-rate threshold set across all SLOs without accounting for SLO window, criticality, and traffic volume. Test configurations against historical data to balance fast detection against noise.

### Alerts Need Runbooks

Every alert should include:

- Relevant service name, route, region, and release.
- Metric, threshold, window, and trigger condition.
- Impact severity and threatened SLO.
- First dashboard/trace/log to open.
- Common root causes and safe diagnostic steps.
- Owner/team and escalation criteria.
- Authorized mitigation actions such as pausing rollout, bounded scaling, or traffic routing.

An alert saying "CPU > 80%" is insufficient without knowing whether it is node or container CPU, for how long, whether throttling occurs, and whether the service is impacted.

## 13. Kubernetes: Observing Workloads and Nodes

Kubernetes provides basic workload state and resource usage; Prometheus/exporters or monitoring platforms add history and granular metrics.

Quick inspection commands:

~~~bash
kubectl get deploy,pods -n checkout -o wide
kubectl get hpa -n checkout
kubectl top pods -n checkout
kubectl top nodes
kubectl describe pod <pod-name> -n checkout
kubectl get events -n checkout --sort-by=.lastTimestamp
kubectl rollout status deployment/checkout-api -n checkout
~~~

These commands show current state and do not replace time series or SLO dashboards. `kubectl top` requires Metrics Server and typically does not provide history, p95 latency, request rate, or dependency saturation.

When inspecting Pods:

- Check Ready condition, restart count, and last termination reason.
- Check CPU/memory requests and limits.
- Check OOMKilled, evictions, pending scheduling, and probe failures.
- Check HPA desired/current replicas and scaling metrics.
- Check node pressure, disk pressure, and topology placement.
- Compare resource usage by release and workload class.

Do not blindly raise limits or replica counts. If the bottleneck is database connections or a single Kafka partition, adding Pods may not increase throughput.

## 14. Comparing Stable and Candidate During Deployment

The four golden signals provide crucial evidence during Rolling Update, Blue-Green, and Canary deployments. Tagging metrics with release/version reveals whether the new version introduces regressions.

| Signal | Stable/candidate comparison | Question before promoting |
| --- | --- | --- |
| Errors | 5xx, timeouts, business failures by release | Does candidate have a higher error rate than baseline? |
| Latency | p50/p95/p99 by route and release | Does candidate have worse tail latency? |
| Traffic | Request volume, route mix, request size, cohort | Do both groups have comparable load for a fair comparison? |
| Saturation | CPU, memory, throttling, pools, queues, and dependencies | Does candidate consume more resources or cause cascading load? |

### Normalizing Comparisons

If candidate receives 1% of traffic and stable receives 99%, comparing total CPU or total errors is unfair. Compare per-request rates, latency distributions, error ratios, and resource consumption per request. Ensure candidate receives a representative route/tenant mix; if traffic is too low, do not draw firm conclusions yet.

### Example Promotion Gate

An illustrative gate might require:

- No critical business errors or data correctness violations.
- Candidate error rate stays below the defined threshold and does not degrade beyond the allowed margin relative to stable.
- p95/p99 do not breach SLOs.
- Saturation and dependency load remain within headroom.
- Sufficient request volume and observation duration.
- No abnormal DLQ/retry/queue lag if the service uses background processing.

Specific thresholds must be grounded in baselines and SLOs. Never promote solely because all Pods are Ready; readiness does not prove quality under production load.

## 15. Common Metric Interpretation Mistakes

| Mistake | Why it is wrong | Better practice |
| --- | --- | --- |
| Looking only at average latency | Tail latency is hidden | Track p50/p95/p99 and distributions |
| Looking only at CPU | Bottlenecks may be in DB, network, locks, or pools while CPU is low | Monitor saturation across every dependency |
| Looking only at error count | Changing traffic makes absolute counts hard to compare | Use error ratio and show the denominator |
| Merging all routes | Low-traffic critical endpoints are masked by high-traffic ones | Separate key route templates/workload classes |
| Averaging per-Pod p95 | Percentiles do not aggregate linearly | Aggregate histogram buckets then compute quantile |
| Using rate() on gauges | Fluctuating values are not cumulative counters | Inspect gauges directly with trends and thresholds |
| Alerting on a single spike | Causes noise and alert fatigue | Use windows, persistence, burn rate, and minimum traffic |
| Scaling on backlog without checking dependencies | Can overload DB or downstream APIs further | Identify bottlenecks and capacity before scaling |
| Using user/request IDs as labels | Cardinality explodes, increasing monitoring cost and slowing queries | Put IDs in controlled traces/logs |
| Comparing releases with different traffic mix | Conclusions may be skewed by workload | Normalize by route/cohort and compare like-for-like |
| Looking only at cluster-wide metrics | A single Pod/zone/tenant may fail independently | Drill down by instance, region, route, and release |

## 16. From Symptoms to Root Cause: Investigation Scenarios

### Case A — Latency Up, CPU Low

Possible causes: slow database queries, pending connection pools, downstream timeouts, lock contention, or network issues. Inspect dependency latency, pool wait, DB locks, trace spans, and per-layer timeouts. Raising CPU limits will not help if requests are blocked waiting on the database.

### Case B — CPU Throttling Spikes After Deploy

Possible causes: new release uses more CPU, changed serialization/algorithm, or heavier request mix. Compare CPU per request, throttled time, route mix, and profiles by release. You may pause rollout or temporarily add capacity while investigating, but identify the root cause.

### Case C — Error Rate Up While p95 Unchanged

Possible causes: a request branch fails fast, misconfigured auth/config, or changed business validation. Break down errors by status/error code, route, client version, and release. Do not rely on latency to conclude the service is healthy.

### Case D — Steady Traffic, Rising Backlog and Oldest Age

Possible causes: reduced consumer throughput, worker crashes, slow dependencies, or incompatible message schemas. Compare publish/completion rates, active consumers, processing duration, retries/DLQ, and release version.

### Case E — Memory Growing Steadily After Each Rollout

Possible causes: unbounded caches, object retention, or leaks. Compare memory per Pod by process age, heap/GC, working set, and requests processed. Restarts provide temporary relief without fixing the underlying cause.

## 17. Lab: Evaluating a Checkout API Release Using the Four Golden Signals

**Context:** `checkout-api` v1 is serving production. The team deploys v2 using Canary, initially routing a small fraction of traffic to the candidate. After a few minutes, dashboards show rising p95 latency, higher candidate CPU, and an upward trend in 5xx errors on the order-creation route.

### Part A — Define SLIs and Baseline

1. Define eligible requests and success/error semantics for checkout.
2. Record baseline request rate, 5xx ratio, p50/p95/p99, and CPU/memory/pool usage.
3. Select key business routes and exclude health checks/internal traffic per policy.
4. Define SLOs and promotion gates before shifting more traffic.

### Part B — Read the Four Signals

1. Errors: compare 5xx/timeouts and business failures between stable and candidate.
2. Latency: inspect histogram p95/p99 by route, not just average.
3. Traffic: verify candidate receives a proper workload mix and request volume.
4. Saturation: compare CPU throttling, memory, DB pool pending, query latency, and downstream errors.
5. Inspect logs/traces of failing requests to pinpoint slow spans or dependencies.

### Part C — Make a Decision

1. If severe data or transaction errors occur, stop Canary and drain candidate traffic immediately per runbook.
2. If latency rises due to DB pool exhaustion, verify total connection budget and database load before scaling.
3. If CPU per request increases due to a new code path, pause rollout and profile the candidate.
4. Continue increasing traffic only when metrics stabilize, samples are sufficient, and all gates pass.

### Part D — Post-Action Verification

1. Confirm candidate traffic has stopped or increased to the approved percentage.
2. Watch error rate, latency, and saturation return to baseline or stay within limits.
3. Reconcile orders, payments/events, and queues if business impact occurred.
4. Record release ID, timestamps, before/after metrics, promote/rollback decision, and root cause.

### Results Record Sheet

| Item | Evidence to retain |
| --- | --- |
| SLI/SLO | Good/bad event definitions, window, and target |
| Errors | Request count, error count/ratio, status and error codes |
| Latency | p50/p95/p99 by route and release |
| Traffic | RPS, route mix, request size, and candidate share |
| Saturation | CPU/throttling, memory, DB pool, queue, disk/network |
| Dependencies | DB/query, cache, downstream latency/errors |
| Release comparison | Stable/candidate, observation duration, and sample size |
| Decision | Promote, pause, or rollback; which gates passed/failed |
| Verification | SLOs, data correctness, and post-action status |

## 18. Lab Completion Criteria

Learners complete the lab when they can:

1. Explain the four signals — errors, latency, traffic, and saturation — and how they relate.
2. Define metrics with clear denominators, measurement windows, and semantics.
3. Distinguish counter, gauge, histogram, and summary.
4. Measure error ratio, request rate, p95/p99, and saturation across applications and dependencies.
5. Explain why average latency and standalone CPU are insufficient to assess health.
6. Apply RED and USE to organize dashboards.
7. Establish SLIs/SLOs/error budgets aligned with business experience.
8. Write and verify basic PromQL queries for traffic, errors, latency, and resource usage.
9. Design alerts with windows, impact severity, owners, and runbooks.
10. Compare stable/candidate under comparable traffic mixes to decide promote, pause, or rollback.

The four golden signals connect user experience to system capacity: errors show whether requests succeed, latency shows how long users wait, traffic shows what load the system receives, and saturation shows how much headroom remains. With clearly defined metrics, route/release-level visibility, and SLO alignment, teams can catch regressions early and make evidence-based deployment decisions.
