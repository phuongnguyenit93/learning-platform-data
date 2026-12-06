# Monitoring Error Rate, Latency, Traffic, and Resource Utilization

## 1. Why Observe Changes After Deployment?

A deployment can succeed at the orchestration layer while still degrading service quality. New replicas can start and pass readiness probes while request error rates edge up, p99 latency stretches, traffic concentrates in a single zone, or CPU gets throttled. Looking only at Pod status or a single health endpoint can miss degradations affecting users.

Change observability is the deliberate monitoring of technical and business signals before, during, and after deployment to determine whether a change causes unintended impact. Four key signal groups are commonly called the golden signals:

- **Error rate:** proportion of failed requests or operations.
- **Latency:** time taken by the system to process a request or complete work.
- **Traffic:** volume of requests or work entering the system.
- **Saturation/resource utilization:** how busy resources are and how much capacity remains.

These four groups must be viewed together. Error rates can climb because a traffic burst overloads a dependency; latency can increase due to CPU throttling even when request volume is flat; CPU can drop because traffic fails to reach the service; and queue backlogs can grow even while APIs return success if asynchronous processing slows down.

The goal of post-deployment observation is to detect abnormal changes early enough to decide whether to continue the rollout, hold traffic percentage, halt expansion, or trigger recovery. Results also support root cause identification, version comparison, and release handoff evidence.

An observation process should answer:

- How do indicators change before and after deployment?
- Do errors increase by version, endpoint, region, tenant, or dependency?
- At which percentile and in which request stage does latency increase?
- Does actual traffic match expected traffic?
- Do CPU, memory, network, disk, connection pools, and queues still have sufficient headroom?
- Which change coincided with the start of degradation?
- Are metrics fresh enough, sufficiently sampled, and properly attributed to the release to draw conclusions?
- Which thresholds require hold, rollback, or escalation?

## 2. Golden Signals, RED, and USE

The golden signals group key metrics for observing services. The RED and USE methodologies organize metrics in greater detail.

### Golden signals

| Signal | Content | Operational question |
|---|---|---|
| Errors | Failed requests, timeouts, rejections, or failed business outcomes | Are users experiencing more errors? |
| Latency | Time to process a request or task | Is the system slower? |
| Traffic | Request rate, transaction rate, message rate, or throughput | What is current load and how is it distributed? |
| Saturation | Resource utilization or queued work waiting for resources | Which resources are nearing their limits? |

### RED for request-driven services

RED consists of:

- **Rate:** requests per second or per minute.
- **Errors:** count and rate of failed requests.
- **Duration:** distribution of request processing time.

RED works well for APIs, gateways, and request-handling services. Break metrics down by normalized route or operation, method, status class, service version, and region. Avoid using full URLs containing dynamic IDs as metric labels.

### USE for resources

USE consists of:

- **Utilization:** proportion of a resource currently in use.
- **Saturation:** amount of queued work waiting because the resource cannot serve immediately.
- **Errors:** resource-related errors.

USE fits CPU, memory, disk, network, connection pools, and thread pools. For example, high CPU utilization indicates busyness; rising CPU throttling or run queues indicate workloads waiting for CPU. Disk utilization is not just percentage of space used; monitor IOPS, throughput, latency, and queue depth to see whether storage is saturating.

RED and USE complement each other. RED shows the quality of the request path; USE helps pinpoint the resource creating a degradation. Never rely on only one metric set while ignoring dependencies or business outcomes.

## 3. Designing Metrics with Clear Semantics

A metric is only useful when readers know what it measures, its unit, scope, and aggregation method. An ambiguous name like `request_count` might count incoming requests, completed requests, failed requests, or retries.

Each key metric should define:

- Stable name and description of meaning.
- Metric type and unit.
- Scope: service, endpoint, worker, region, or dependency.
- Counting rules and recording point.
- Allowed labels.
- Metric source and instrumentation version.
- Update latency and retention period.
- Owner and associated dashboards/alerts.

### Counters, gauges, and histograms

| Metric type | Meaning | Examples |
|---|---|---|
| Counter | Monotonically increasing value over a process lifetime; typically used to compute rates or totals | Total requests, total errors, retry count |
| Gauge | Value that can increase or decrease over time | In-flight requests, memory in use, queue depth |
| Histogram | Distribution of observations across buckets to compute percentiles and sums | Request duration, query latency, payload size |
| Summary | Aggregated observations that may compute quantiles per process | Duration quantiles on a single instance |

Counters typically need to be converted to rates over an interval to compare load. Gauges reflect state at sampling time. Histograms allow aggregating distributions across multiple instances if buckets are designed consistently.

Do not average or sum per-replica quantiles directly to infer service-wide quantiles. For instance, p99 from replica A and p99 from replica B cannot be averaged to produce cluster-wide p99. In distributed systems, aggregate histogram buckets first and then compute quantiles on the combined data.

### Metrics require units and scope

Latency should specify milliseconds or seconds; throughput should specify requests/second, messages/second, or bytes/second; memory should use bytes or a standardized unit. Distinguish container CPU utilization from node CPU, heap from resident memory, and open connections from connections waiting on a pool.

A dashboard can mislead decisions if it mixes metrics with differing units, scopes, or intervals. Names, descriptions, and units should be standardized at instrumentation time.

## 4. Tracking Error Rates Properly

Error rate is typically calculated as failed requests divided by total requests within the same scope and time window:

\[
Error\ Rate = \frac{Failed\ Requests}{Total\ Requests} \times 100\%
\]

Clearly define which requests count as errors. HTTP 5xx usually represents server errors; 4xx can be valid client errors such as validation or permission denied. Timeouts, connection resets, retry exhaustion, and business failures may not appear as 5xx yet still represent failed operations.

### Categorizing errors

At a minimum, separate:

- Server errors: internal processing or dependency failures.
- Client errors: invalid requests or insufficient permissions.
- Timeouts: operations not completing within deadlines.
- Dependency errors: database, cache, broker, or external API failures.
- Rejected/throttled: proactive rejections due to quota or capacity.
- Business failures: technically successful operations whose business outcome failed.
- Cancelled/aborted: requests cancelled by the client or system.

Do not lump all 4xx responses into application errors, and do not ignore 429s or timeouts if they prevent users from finishing work. Establish service-level definitions for failed requests and business failures.

### Counting retries and logical requests

A logical operation can trigger multiple calls due to retries. Counting every attempt can yield an HTTP-layer error rate different from the final transaction failure rate. Observe both:

- Request attempts.
- Logical operations.
- Retry counts and retry exhaustion.
- Successful completions after retry.
- Idempotency conflicts or duplicate operations.

For example, 100 user operations might generate 120 request attempts due to 20 retries. If 10 initial attempts fail but retries succeed, the attempt error rate is 8.3% while the final operation failure rate may be 0%. These two numbers answer different questions and should be named separately.

### Error budgets and error rates

Error rates must be evaluated in the context of SLOs. If an availability SLO is 99.9% over a period, the corresponding error budget is 0.1% failed requests under the agreed SLI definition. Do not apply the same threshold to every endpoint; payment or login operations may have different targets than auxiliary endpoints.

Monitor both absolute error counts and error rates. Under very low traffic, one error can produce a high rate without statistical significance; under very high traffic, a small percentage can still affect many users.

## 5. Tracking Latency by Percentiles

Latency is the time from start to completion of a request or task. Start and end points must be defined consistently. For instance, gateway latency may include connection wait, upstream processing, and response transmission, whereas application latency may measure only internal processing.

Common percentiles:

- **p50:** half of observations have latency at or below this value; describes typical experience.
- **p90/p95:** reflects the slower subset of requests compared to the majority.
- **p99:** focuses on tail latency, where timeouts, queueing, or slow dependencies often show up.
- **Maximum:** highest observed value, sensitive to outliers and sample size.

Average latency can mask tail latency. For example, 99 requests taking 50 ms and 1 request taking 5 seconds yield a modest average, yet the user hitting the slow request suffers a very poor experience.

### Measuring at the right boundaries

Measure latency across layers when diagnosing issues:

- Gateway/ingress: time users wait at the edge.
- Application handler: processing time inside the service.
- Database query: query execution and connection wait time.
- Cache/broker/external APIs: time spent calling dependencies.
- Queue processing: time from message receipt to processing completion.
- End-to-end: time to complete the entire business flow.

Do not sum percentiles from individual layers to deduce end-to-end percentiles. Traces show span durations for individual requests; overall distributions must be measured directly at their respective boundaries.

### Tail latency and queueing

When a resource nears saturation, wait times can grow faster than load increases. Requests may spend most of their time waiting in connection pools, thread pools, or queues rather than executing application code. Therefore, pair latency with queue wait, in-flight count, pool wait, and saturation metrics.

Configure histogram buckets aligned with SLOs. If the p99 SLO is 300 ms but the largest bucket is 100 ms, the system cannot accurately observe threshold breaches. Too many buckets increase storage cost and cardinality; choose boundaries around operationally meaningful values.

## 6. Monitoring Traffic and Throughput

Traffic describes how much work the system receives and processes. For APIs, measure request rate. For workers, measure jobs/messages received and completed. For storage, measure bytes read/written. For streaming, measure event rate and throughput.

Dimensions to inspect:

- Incoming request rate and completed request rate.
- Request rate by route, method, region, and cohort.
- Database read/write throughput.
- Message publish/consume rate.
- Job enqueue, start, success, and failure counts.
- Payload size and bytes/sec.
- Active sessions or concurrent connections.
- Traffic distribution across replicas, zones, or tenant tiers.

### Incoming vs. completed throughput

An incoming rate persistently exceeding the completed rate causes queues or in-flight work to grow. If incoming rate drops while completed rate remains high, the system may be draining a backlog. Watching only one counter can miss accumulation states.

For queues, monitor:

- Enqueue rate.
- Dequeue/consume rate.
- Queue depth.
- Oldest message age.
- Consumer lag.
- Retry and dead-letter rates.

Rising queue depth does not immediately cause errors if the backlog stays within business time limits. However, oldest message age exceeding the SLO is often a clearer sign that work is falling behind.

### Traffic distribution

Total traffic may be stable while skewed across replicas or regions. For example, one zone may receive 70% of requests while others sit idle. Tracking requests per instance, connection counts, load balancer distribution, and traffic per zone helps spot hot spots.

Traffic can also shift due to cache hit ratios, client retries, or health checks. A new version might generate more internal calls for the same user transaction. Observe both user-level operations and service-to-service calls to detect amplification.

## 7. Monitoring Resource Utilization and Saturation

Resource utilization shows how much of a resource is currently used. Saturation shows how much work is waiting or constrained because the resource cannot keep up. The two concepts are related but not identical.

### CPU

Monitor:

- CPU usage by process, container, and node.
- CPU requests/limits when using container orchestration.
- CPU throttling and throttled duration.
- Run queue or load average in OS context.
- CPU steal or noisy-neighbor effects in virtualized environments.

Short bursts of high CPU usage may be normal. However, high CPU throttling paired with rising latency suggests limits are too low or load surged abnormally. Load average is not a CPU percentage; interpret it alongside core counts and process states.

### Memory

Monitor:

- Working set or resident memory.
- Heap usage and garbage collection.
- Container memory limit and remaining headroom.
- Page faults, swap, and memory pressure.
- OOM kills/restarts.
- Cache memory and evictions.
- Memory leak trends over time.

High memory usage is not always bad if the system uses memory for caching. Distinguish reclaimable cache from required memory, and monitor evictions, GC pauses, and OOMs. A process can exceed its container limit and be killed before the node runs out of memory.

### Disk and storage

Monitor:

- IOPS and throughput.
- Read/write latency.
- Queue depth and utilization.
- Free capacity and growth rate.
- Filesystem inode usage.
- Disk errors and saturation.
- Database WAL/redo logs, log growth, and checkpoint activity.

Free space and I/O capacity are separate limits. A volume can have plenty of free GB yet hit its IOPS ceiling or suffer high latency. Conversely, low current I/O with nearly full disk space is also a risk.

### Network

Monitor:

- Bytes/sec and packets/sec.
- Throughput per interface, pod, or service.
- Packet loss, retransmissions, and connection resets.
- Connection tracking and socket exhaustion.
- DNS latency/errors.
- TLS handshake latency and certificate failures.
- Network policy or service mesh proxy saturation.

Low network utilization does not prove healthy connectivity if packet loss or DNS timeouts occur. For service-to-service communication, combine network metrics with traces and dependency errors.

### Threads, connection pools, and logical limits

Resources are not just CPU and RAM. Thread pools, database connection pools, file descriptors, rate limits, API quotas, and worker concurrency can also saturate.

Signals to track:

- Active, idle, and waiting connections.
- Pool acquisition latency and timeouts.
- In-flight requests and pending tasks.
- Thread counts, blocked threads, and queue wait times.
- Open file descriptors and sockets.
- Rate-limit rejections and remaining quota.
- Worker concurrency and task backlogs.

A pool can exhaust its limit while CPU remains low. Requests then wait on connections and latency climbs. Blindly increasing pool sizes can overload the database; verify capacity on both sides.

## 8. Observing Dependencies and Cascading Impact

A service does not operate in isolation. Application changes can increase load on databases, caches, brokers, external APIs, or other services. Monitor both the primary service and critical dependencies.

For each dependency, track:

- Request/operation rate.
- Error, timeout, and retry rates.
- Latency by percentile.
- Connections/concurrency and queue wait.
- CPU, memory, I/O, or remaining quota where observable.
- Circuit breaker state.
- Replication lag, consumer lag, or cache evictions.
- Rate of fallback/degraded behavior.

### Dependency amplification

A code change can cause a single user request to issue extra dependency calls. If a request previously queried the database twice and the new version queries six times, identical user traffic triples database QPS.

Monitor fan-out, calls per operation, retry attempts, and payload size. Traces pinpoint which service generates extra calls; aggregated metrics show whether the increase is widespread or confined to a specific request group.

### Separating root errors from cascading errors

If a database slows down, multiple services may see rising latency and errors together. Do not blame all errors on whichever service just deployed. Compare timestamps, dependency spans, error codes, and service versions. If errors began before the deploy or appear simultaneously across unrelated services, the cause may be a shared dependency or infrastructure incident.

## 9. Tying Telemetry to Releases and Versions

To isolate the impact of a change, metrics must show which version served each request and which release it belongs to. If only service-wide aggregates exist, errors from the new version can be masked by traffic on the older version.

Useful attributes include:

- Service name and environment.
- Application version or build revision.
- Artifact digest or release ID where appropriate.
- Deployment revision.
- Region, zone, or cluster.
- Route template or operation name.
- Outcome class/status class.
- Canary cohort or traffic weight.
- Target dependency/service.

Do not place long artifact digests, request IDs, user IDs, order IDs, or dynamic-ID URLs into metric labels. Unbounded values explode cardinality. Detailed identifiers belong in logs, traces, or lookupable release metadata.

### Version-aware comparison

During a rolling update, dashboards should support comparing:

- Old and new versions over the same time interval.
- Canary cohort and control cohort.
- Rolled-out regions and unrolled regions.
- Affected request paths and unchanged paths.
- Errors/latency before and after traffic shifts.

Comparisons must account for traffic differences and request mix. If the new version receives more complex requests, higher latency does not necessarily indicate a regression. Stratify by route, payload class, or normalized operation type.

### Correlation and release markers

Record deployment events or release markers in the observability system at rollout start, checkpoints, and completion. Markers should include release ID, version, environment, region, and traffic ratio. When viewing charts, operators can correlate metric shifts with deployment milestones.

Synchronize clocks across build, deploy, metrics, and logging systems. Timestamp drift can mislead teams into thinking errors began before or after a deployment.

## 10. Baselines and Before/After Deployment Comparisons

A baseline is the reference state prior to a change. A useful baseline must be captured under sufficiently similar conditions regarding traffic, time of day, day of week, and workload.

Capture baselines for:

- Error rate by endpoint and operation.
- p50/p95/p99 latency.
- Request rate and completed throughput.
- CPU, memory, throttling, and restarts.
- Disk/network saturation.
- Connection pool wait and dependency latency.
- Queue depth, oldest message age, and consumer lag.
- Business success rate and other key indicators.

### Comparing like for like

Traffic varies by hour and day. Comparing 10 minutes post-deploy against 10 minutes pre-deploy can be unfair if traffic rises into peak hours. Compare against the same time window on the prior day, a rolling baseline, or a control cohort not yet running the new version.

Document the time window, sample counts, and load differences. Do not treat p99 from 20 requests as equally reliable to p99 from millions of requests.

### Baselines are not fixed targets

If a service already violated its SLO before deployment, metrics not getting worse post-deploy does not mean the release passes. Distinguish release regressions from overall service health. Gates may require both avoiding excessive degradation and staying within agreed SLOs.

## 11. Observing Canary and Progressive Rollouts

Canary deployments let teams observe a new version on a slice of traffic before expanding. Meaningful comparison requires knowing exact traffic weights, cohorts, and change timestamps.

An observation sequence:

1. Record baseline and release marker.
2. Deploy the new version receiving zero or internal-only traffic.
3. Run smoke tests and check workload/resource health.
4. Shift a small percentage of traffic.
5. Wait for sufficient samples and the observation interval.
6. Compare errors, latency, throughput, saturation, and business metrics by version.
7. Hold, increase, decrease, or halt traffic per policy.
8. Repeat at each checkpoint.
9. After rollout completes, continue observing to catch delayed effects.

### Canaries need appropriate controls

A canary group may differ from the rest in region, tenant, or request type. Whenever possible, distribute traffic so cohorts are equivalent and keep assignment stable. If no direct control exists, compare against historical baselines and stratify by workload type.

Do not increase traffic merely because aggregate service metrics look fine. The new version could break one endpoint or small tenant while being masked by unaffected majority traffic.

### Stop conditions

Halt expansion when:

- Error rate exceeds thresholds or error budget burn rises abnormally.
- p95/p99 latency exceeds the SLO or climbs significantly over control.
- CPU throttling, memory pressure, or restarts increase.
- Connection pool wait, database latency, or broker lag exceeds thresholds.
- Business success rate drops.
- Metrics stop updating or sample size is insufficient to conclude.
- A single region or cohort suffers severe impact even if overall metrics have not breached thresholds.

Thresholds must be defined in advance by the service owner. Do not arbitrarily apply the same numbers across every service.

## 12. SLOs, Error Budgets, and Burn Rates

A Service Level Indicator (SLI) measures quality received by users. A Service Level Objective (SLO) is the target for an SLI over a window. An error budget is the allowable deviation before the SLO is breached.

For example, if an availability SLO is 99.9% over 30 days and the SLI counts successful requests over valid requests, the error budget is 0.1% failed requests in that period. Separate SLOs can be defined for latency, freshness, or background job completion.

### Burn rate

Burn rate expresses how fast the error budget is being consumed relative to the sustainable rate for meeting the SLO. If the budget is burning many times faster than normal, a release may pose risk even if the absolute error rate has not crossed a static threshold.

Tracking burn rate over short and long windows distinguishes brief spikes from sustained degradation. Multi-window alerts reduce false positives while still catching rapid budget depletion quickly.

### Error budgets in rollouts

In progressive delivery, error budgets can serve as a gate. If a rollout pushes burn rate past policy limits, stop increasing traffic and investigate. If a service has nearly exhausted its budget before deployment, teams may require slower rollouts or postpone high-risk changes.

Do not use SLOs to excuse critical business errors. A payment charging the wrong amount is severe even if availability and latency meet targets.

## 13. Change Observability Dashboards

Dashboards should help operators quickly determine which release is running, how users are affected, where bottlenecks lie, and what the next decision should be.

A reference layout:

| Section | Content |
|---|---|
| Release context | Release ID, version, digest, deployment marker, traffic weight |
| Golden signals | Error rate, p50/p95/p99 latency, traffic, saturation |
| Version comparison | Metrics by old/new version, canary/control |
| Resource health | CPU, memory, throttling, restarts, disk, network |
| Dependency health | DB, cache, broker, external APIs, connections/lag |
| Business outcomes | Successful transactions, conversion, job completion |
| Rollout progress | Batch/region, replica state, checkpoints, decisions |
| Evidence | Alerts, traces, log queries, smoke tests, and verification reports |

### Dashboards need context

Every chart needs a title, unit, scope, and time range. Display traffic or sample counts alongside error rates and latency percentiles. When data is missing, show `no data` or `stale` rather than plotting zeros.

Release dashboards should link to deployment records, change records, and runbooks. On-call engineers should not have to hunt across systems for image names or rollout timestamps.

### Do not cram every metric onto one screen

An overview dashboard should surface signals needed for decisions. Detailed dashboards can break down by endpoint, region, dependency, or resource. Avoid cluttering screens with charts that lack corresponding actions; every panel should answer an operational question.

## 14. Alerting and Response Thresholds

Alerts should indicate actionable conditions. Not every metric fluctuation deserves a page. A good alert clearly states service, environment, signal, threshold, duration, impact, and runbook.

Common alert categories:

- Error rate or timeouts exceeding thresholds.
- p95/p99 latency breaching SLOs.
- Abnormally dropping traffic or requests concentrating in one zone.
- Sustained CPU throttling or memory pressure.
- OOM kills, crash loops, or nearly full disks.
- Rising connection pool waits and rejected connections.
- Queue oldest message age or consumer lag exceeding limits.
- Rising dependency errors/latency.
- Stale metrics or interrupted telemetry ingestion.

### Symptom-based vs. cause-based alerts

Symptom-based alerts report user impact, such as falling request success rate. Cause-based alerts report potential root causes, such as high CPU throttling. Prioritize symptom alerts for paging to reflect real impact; cause alerts aid diagnosis and can provide early warning before SLOs degrade.

### Preventing alert fatigue

- Use appropriate sustained durations and multi-window checks.
- Group alerts sharing a cause or service.
- Define clear severity levels and routing.
- Avoid per-replica paging for service-level problems.
- Provide runbooks or concrete next actions.
- Track ignored alerts and false positives.
- Do not silence or delete noisy alerts blindly; tune conditions and thresholds with evidence.

If the telemetry backend loses data, maintain dedicated alerts on the observability pipeline itself. A service cannot be assumed healthy when it can no longer be measured.

## 15. Cardinality, Sampling, and Telemetry Cost

Metrics carry labels for grouping. Every label combination creates a time series. Using user IDs, request IDs, order IDs, or full URLs as labels causes series counts to explode, consuming memory, increasing cost, and slowing queries.

Labels should have bounded sets of values:

- service, environment, and region.
- version or release channel with controlled cardinality.
- route template instead of concrete URLs.
- HTTP method and status class.
- operation name or dependency name.
- outcome class and workload type.

High-cardinality identifiers belong in logs or traces, where individual IDs can be queried during investigation. Never use sensitive data or personal information as labels.

### Trace sampling

Traces can be sampled to control cost. Sampling must retain error traces, slow traces, and a baseline sample of normal requests. Low-rate random head sampling alone can miss rare bugs or tail latency. Tail-based sampling can prioritize keeping traces with errors or high durations after observing the outcome.

Metrics should detect overall trends; traces analyze individual requests; logs record detailed events and context. All three signals complement one another and should link via trace ID or correlation ID.

### Retention and resolution

High-resolution metrics are helpful during rollouts but do not always need long retention. Balance retention duration, downsampling, cost, and audit requirements. For critical incidents or releases, save snapshots or checkpoint reports so evidence survives after detailed data expires.

## 16. Telemetry Gaps and Interpreting Missing Data

Absence of metrics does not mean absence of errors. Data can go missing if an agent stops, scraping fails, an exporter errors out, the network blocks traffic, labels change, or ingestion lags.

Monitor:

- Last sample timestamp.
- Scrape/collection success rate.
- Ingestion delay.
- Missing series or down targets.
- Clock skew.
- Instrumentation version.
- Sampling rate and dropped spans.
- Dashboard query errors.

If metrics go stale beyond limits, the observation outcome should be UNKNOWN or BLOCKED per policy. Do not treat the last displayed value on a dashboard as current state if it is outdated.

### Distinguishing zero from no data

Zero requests may mean a service receives no traffic; no data may mean the collector stopped gathering metrics. These two cases have entirely different meanings. Dashboards and alerts must preserve this distinction.

If a series disappears after deployment because a version label changed, legacy dashboards may stop showing data. Check instrumentation and queries before concluding the service is down.

## 17. Investigation Workflow When Metrics Shift Abnormally

When a signal breaches thresholds, follow a structured path from confirming scope to checking root causes:

1. Confirm metrics have fresh data for the right environment and release.
2. Identify onset time, duration, and affected cohort.
3. Compare the new version against the old version and baseline.
4. Break down by endpoint, region, dependency, and workload type.
5. Inspect representative traces and logs to find prominent spans or errors.
6. Cross-check resource saturation, queue waits, and dependency health.
7. Check recent config changes, feature flags, schema changes, routing, and traffic weights.
8. Assess business impact and error budget.
9. Choose an action: continue, hold, reduce traffic, disable feature, roll back, or roll forward.
10. Document the decision, evidence, and accountable owner.

### Do not confuse correlation with causation

Metrics shifting at deployment time do not prove the deployment caused them. Compare cohorts not yet receiving the change, shared dependencies, traffic mix, and infrastructure events. However, if impact is severe, holding the rollout while investigating limits blast radius without waiting for absolute proof before pausing expansion.

### Using traces to follow latency

A trace might show a request spent 20 ms in application code while waiting 800 ms on a database connection pool or external API. When multiple traces show the same slow span, combine with dependency metrics to confirm whether it is systemic or isolated.

Logs should carry release/version and correlation IDs while avoiding tokens, secrets, or sensitive payloads. Keep timestamps and severities consistent across services.

## 18. Example: Observing Canary for orders-api

A team deploys `orders-api` version `4.7.0` to production via canary. Before deployment, the service baseline is:

- Average request rate: 1,200 requests/second.
- Error rate: 0.15%.
- p95 latency: 180 ms; p99 latency: 420 ms.
- Average CPU: 48%; memory working set: 62%.
- Database connection pool wait: near 0.
- Consumer lag: stable within SLO.

The team emits a release marker, deploys new replicas, and shifts 5% of traffic. Dashboards separate versions `4.6.2` and `4.7.0`.

After a few minutes, metrics show:

| Metric | Version 4.6.2 | Version 4.7.0 | Observation |
|---|---:|---:|---|
| Error rate | 0.15% | 0.42% | Canary higher than baseline |
| p95 latency | 180 ms | 260 ms | Latency increased |
| p99 latency | 420 ms | 890 ms | Tail latency rose sharply |
| CPU usage | 48% | 67% | Processing load increased |
| DB pool wait | Near 0 | 75 ms p95 | Connection contention present |
| Request rate | 95% traffic | 5% traffic | Routing split accurate |

Traces reveal the new version executes an extra database query per request, increasing pool wait and p99 latency. The team holds the canary at 5% without expanding traffic, inspects query plans, and adds an appropriate index in testing. After building the fixed artifact, they redeploy the canary and repeat verification.

If error rate or latency had breached stop thresholds, the team could shift traffic back to the old version per the rollback plan. Before rolling back, verify schema and data changes remain compatible with `4.6.2`.

This example shows that checking only CPU or deployment status misses bottlenecks. Combining error, latency, traffic, resource, and dependency metrics clarifies impact and drives evidence-based actions.

## 19. Pre-, During-, and Post-Deployment Change Observability Checklist

**Before deployment:**

- [ ] Define golden signals and key SLIs for the service.
- [ ] Record baselines for error rate, latency percentiles, traffic, and resource saturation.
- [ ] Identify dependencies and relevant metrics.
- [ ] Verify dashboards, alerts, traces, and logs are collecting fresh data.
- [ ] Tag metrics with service, environment, version, and release markers.
- [ ] Define stop thresholds, observation windows, and owners.
- [ ] Verify metric labels do not cause high cardinality or expose sensitive data.

**During rollout:**

- [ ] Monitor traffic weight and request distribution by version/region.
- [ ] Compare error rates and business failures across cohorts.
- [ ] Track p50/p95/p99 latency and timeouts.
- [ ] Monitor CPU, throttling, memory, restarts, disk, and network.
- [ ] Check pool waits, dependency latency, retries, and quotas.
- [ ] Track queue depth, oldest message age, and consumer lag.
- [ ] Confirm metrics are fresh and sample sizes are adequate for conclusions.
- [ ] Hold or halt rollout if defined thresholds are breached.

**After deployment:**

- [ ] Complete an observation window suited to traffic and workload cycles.
- [ ] Compare against baseline and SLOs, recording sample counts and durations.
- [ ] Verify no replicas or workers remain outside the compatibility window.
- [ ] Record release markers, dashboard snapshots, and evidence.
- [ ] Document the decision: PASS, PASS WITH LIMITS, BLOCKED, FAIL, or UNKNOWN.
- [ ] Hand off known risks, dashboards, alerts, and follow-ups to the owner.
- [ ] Feed findings and incidents back into the backlog to improve instrumentation, testing, and rollout policies.

## 20. Connecting Change Observability to Release Reliability

Monitoring error rate, latency, traffic, and resource utilization enables teams to see the real impact of a change rather than relying solely on deployment status. Golden signals show how users and systems are affected; RED structures request-path analysis; USE pinpoints saturated resources; and SLIs/SLOs and error budgets provide decision criteria.

Telemetry must link to release, version, environment, and cohort to separate new-version impact from baselines or unrelated dependency incidents. Dashboards must display freshness and sample sizes; alerts must pair with actions; traces and logs support root cause analysis. Missing data should be treated as insufficient evidence, not healthy state.

When teams measure with clear semantics, compare by cohort, wait through sufficient observation windows, and enforce agreed stop conditions, progressive rollouts can safely increase traffic on solid evidence. These findings continue into release records and handoffs to support operations, incident response, and future deployments.
