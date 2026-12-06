# Combining Service Symptoms with Resource Signals for Diagnosis

High CPU, nearly full memory, or heavy disk utilization does not automatically mean a service is having an incident. Conversely, an API can return errors and spike in latency even while CPU stays low because it is waiting on a database, exhausting a connection pool, hitting a quota, or dealing with an unresponsive external dependency. Good diagnosis starts from user-visible symptoms, then correlates resource signals to uncover the underlying mechanism.

In `DEVOPS_ALERTING_STRATEGY`, operational alerts must reflect service health, SLOs, and user impact. Resource signals help explain why latency, traffic, errors, or saturation changed; they belong on the same timeline, same service/instance/region scope, and same deployment context. This lesson shows how to combine both signal groups for evidence-based diagnosis rather than guessing root cause from a single resource graph.

## 1. Starting from Service Symptoms

Service symptoms describe what users or dependent systems are currently experiencing. First questions should be:

- Are requests succeeding? Which request type, API, or journey has rising errors?
- How long are users waiting? Did p50, p95, or p99 latency shift?
- How many requests or transactions are affected? Is traffic rising, dropping, or piling up in queues?
- Is the incident service-wide or limited to one region, tenant tier, version, or dependency?
- Which SLI/SLO is breaching, and how fast is the error budget burning?

Common symptoms include:

| Symptom | Signals to Inspect | Initial Diagnostic Questions |
|---|---|---|
| Rising error rate | HTTP 5xx, timeouts, business errors, failed jobs | At which step do errors occur, and are they concentrated by route/region? |
| Rising latency | p50/p95/p99, timeouts, request duration | Is time spent in app processing, queueing, or dependencies? |
| Dropping throughput | Request rate, completed jobs, accepted events | Did demand drop or is processing capacity bottlenecked? |
| Growing queue backlog | Queue depth, oldest message age, processing rate | Do consumers lack capacity, fail, or block on a dependency? |
| Incomplete transactions | Business outcome success rate, workflow state | Did HTTP succeed while the final business step failed? |
| Flaky connectivity | Connection errors, resets, DNS/TLS failures | Is the fault at client, network, service, or dependency? |

Do not start by finding the node with the highest CPU and assuming it is the cause. Establish the symptom, scope, and onset time first; then look for resource signals that explain that behavior.

## 2. Combining RED and USE

Two complementary perspectives:

- **RED** focuses on service requests or transactions: Rate, Errors, Duration.
- **USE** focuses on resources: Utilization, Saturation, Errors.

RED tells you how the service is performing; USE helps pinpoint where resources are saturated or failing. Inspect both groups across the same time range and scope.

| RED | USE | Combined Example |
|---|---|---|
| Request rate rises | CPU utilization and throttling rise | Higher demand may be pushing the app against CPU limits |
| p95 latency rises | CPU low, DB pool nearly exhausted | App may be waiting for connections rather than CPU-bound |
| Error rate rises | Memory working set grows, OOM events appear | Memory pressure may cause restarts or allocation failures |
| Throughput drops | Disk latency and I/O queue grow | Workers may be blocked on slow storage reads/writes |
| Queue age grows | Consumer CPU low, connection pool full | Consumers sit idle waiting on a dependency |

High resource utilization with zero saturation and zero service symptoms may not warrant a page. Moderate utilization accompanied by rising operation latency may signal an early bottleneck. Never use a fixed utilization threshold as the sole proxy for service health.

## 3. Aligning Timelines and Scopes

Correlation is only meaningful when signals are compared over the same time window and target entity. Before drawing conclusions, verify:

1. Are timestamps across metrics, logs, traces, and deployment events synchronized; is data delayed or affected by scrape gaps?
2. Do service metrics and resource metrics match the exact `service`, `environment`, `region`, `cluster`, `namespace`, `pod`, or instance?
3. Did any rollout, config change, traffic shift, quota update, feature flag, or dependency incident happen in that window?
4. Did the service symptom begin before, alongside, or after the resource signal?
5. Does the issue repeat across other instances or disappear when shifting traffic off one instance group?

For example, p95 latency rising at 10:05 alongside CPU throttling rising at 10:04 on the exact same checkout pods is a correlation worth investigating. However, if CPU metrics are cluster-wide while latency is from one region, two rising lines do not prove a shared cause.

Always use UTC or explicit timezone offsets when aligning sources. Watch scrape intervals, recording rule intervals, event timestamps, and `rate()`/`increase()` windows; differing resolutions can shift graphs by several minutes.

## 4. CPU: Utilization, Saturation, and Throttling

CPU utilization shows how much CPU time is used relative to allocated capacity. Yet for containers with CPU limits, the critical signal is often throttling: runnable threads blocked by the kernel after exhausting their period quota.

Signals to combine:

- CPU usage by service/pod/container and by node.
- Configured CPU requests/limits and usage-to-limit ratio.
- CPU throttled periods or throttled seconds.
- Node run queue / load average, where meaningful for the runtime.
- Request rate, p95/p99 latency, timeouts, and error ratio on the same instances.

Illustrative PromQL for container CPU usage:

```promql
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="production",
    container!="",
    container!="POD"
  }[5m])
)
```

Container throttled-period ratio (varies by metric/cAdvisor version):

```promql
sum by (namespace, pod) (
  rate(container_cpu_cfs_throttled_periods_total{
    namespace="production",
    container!="",
    container!="POD"
  }[5m])
)
/
clamp_min(
  sum by (namespace, pod) (
    rate(container_cpu_cfs_periods_total{
      namespace="production",
      container!="",
      container!="POD"
    }[5m])
  ),
  1e-9
)
```

Metric and label names depend on Kubernetes, cAdvisor, and scrape configuration. Verify actual metrics before deploying rules.

### Interpretation

- High CPU usage, low throttling, steady latency: heavy load, likely still within serving capacity.
- CPU usage hitting limit, rising throttling, and rising p95/p99 on the same instances: strong evidence of CPU quota throttling slowing requests.
- Low CPU alongside rising latency and growing queue age: app may be blocked on I/O, locks, connection pools, or dependencies.
- High node CPU while service pods show low CPU: check noisy neighbors, system processes, sidecars, or other workloads on the same node.

Do not immediately raise CPU limits upon seeing throttling. Inspect requests/limits, replica counts, concurrency, CPU profiles, GC, lock contention, and actual load. Raising limits can shift pressure onto the node or hurt scheduling for other workloads.

## 5. Memory: Working Set, Heap, GC, and OOM

Memory usage must be read according to memory type and runtime. `container_memory_working_set_bytes` is commonly used for container working set, though it does not fully replace heap metrics, RSS, caches, or node memory pressure.

Combine:

- Container working set/RSS against memory requests/limits.
- Heap used/committed, allocation rate, and GC pauses for JVM or garbage-collected runtimes.
- OOM kill events, container restart counts, and exit reasons.
- Request rate, p99 latency, error ratio, and in-flight requests.
- Node available memory, reclaim, swap (if enabled), and memory pressure.

Illustrative PromQL comparing working set to limit:

```promql
container_memory_working_set_bytes{
  namespace="production",
  container!="",
  container!="POD"
}
/
clamp_min(
  kube_pod_container_resource_limits{
    namespace="production",
    resource="memory",
    unit="byte"
  },
  1
)
```

Resource limit metric names or labels vary by `kube-state-metrics` version. Verify vector matching joins the exact container/pod; otherwise, expressions may mismatch or return empty.

### Interpretation

- Working set climbing steadily near limit, restarts/OOMs appearing, error rate rising: suspect a memory leak, unbounded cache, or workload exceeding limits.
- Heap rising while working set stays stable and GC behaves normally: insufficient evidence to conclude impending OOM.
- Rising GC pauses, high allocation rate, and rising p99 latency: heap pressure may be directly impacting response times.
- Node available memory dropping across multiple services: may reflect node-level pressure or another workload rather than the investigated service.

Do not page just because heap touches a high percentage for a few seconds. Look at trends, GC behavior, headroom, OOMs, and request impact. For container restarts, inspect `last_terminated_reason`, OOM events, and restart timestamps rather than cumulative restart counts alone.

## 6. Disk and Filesystem: Capacity vs. I/O Latency

Two distinct problems are frequently confused:

- **Capacity exhaustion:** filesystem, inodes, or ephemeral storage nearly full; writes to files/logs/caches can fail.
- **I/O saturation/latency:** device or storage backend responds slowly, queues grow, throughput/IOPS hit limits.

Combine disk usage/inodes with read/write latency, I/O time, queue depth, throughput, and filesystem errors. For applications, inspect log write times, database fsyncs, volume latency, and request duration.

Example node-exporter filesystem usage query:

```promql
100 * (
  1 - node_filesystem_avail_bytes{
    fstype!~"tmpfs|overlay",
    mountpoint!=""
  }
  /
  node_filesystem_size_bytes{
    fstype!~"tmpfs|overlay",
    mountpoint!=""
  }
)
```

Example device busy-time ratio:

```promql
rate(node_disk_io_time_seconds_total[5m])
```

Disk busy metrics do not always equate to high latency, especially on devices capable of parallel I/O. Combine await/latency, queue depth, and throughput according to device type.

If API p99 rises alongside volume latency and DB fsync duration, storage is a hypothesis to check. If a filesystem is filling up while latency and error ratio remain normal, an early capacity warning is usually better than waking on-call immediately—unless critical data/log volumes are about to hit zero and halt writes.

## 7. Network and Connectivity

Network issues can break requests even when CPU, memory, and disk all look normal. Useful signals include:

- Bytes/packets in/out and throughput versus NIC or link limits.
- Packet drops, errors, retransmits, and TCP resets.
- Connection setup latency, active connections, and conntrack pressure.
- DNS lookup latency/failures, TLS handshake errors, and certificate validation failures.
- Network latency/loss between service and dependencies by zone/region.
- Socket backlogs, ephemeral port exhaustion, or conntrack table usage where exposed.

Combine with request timeouts, gRPC statuses, upstream connect times, dependency latency, and active connection pool counts. For instance, API p99 spikes while CPU stays low; traces show most time spent in upstream connect; simultaneously TCP retransmits spike in one zone. That points investigation toward the network path, while still verifying specific endpoints, nodes, and dependencies.

Do not conclude network congestion solely from high bytes/s. A high-throughput link can run cleanly without drops or queueing; a low-utilization link can still fail due to DNS, MTU, routing, or firewalls.

## 8. Connection Pools, Thread Pools, and Queues Are Finite Resources

Not every critical resource is CPU, memory, or disk. Application pools and queues are often the first place saturation appears:

- Database connection pool: active/idle connections, pending borrowers, wait time, acquisition timeouts.
- HTTP client pool: connections in use, pending requests, connection reuse, upstream timeouts.
- Thread/worker pool: active threads, queue length, rejected tasks, task wait time.
- Message queue: depth, oldest message age, enqueue/dequeue rates, consumer lag, retry/dead-letter counts.
- Locks/semaphores: contention, wait duration, waiter counts.
- File descriptors/sockets: open count, limits, and `too many open files` errors.

For example, checkout p95 rises and error ratios show DB timeouts. App CPU is only 35% and memory is flat, yet active DB connections hit max and pending acquisitions climb. The immediate mechanism may be pool exhaustion or slow database queries holding connections; adding CPU will not solve it.

When queue depth grows, look at both enqueue and dequeue rates. High queue depth with steady oldest message age may just be buffering an expected burst. Steadily climbing oldest age with completion rate below arrival rate means backlog is piling up and business deadlines are at risk.

## 9. Dependencies and Multi-Layer Resource Signals

A distributed service typically relies on databases, caches, message brokers, identity providers, payment gateways, or internal APIs. Service symptoms can stem from resource exhaustion or failures inside a dependency.

Build an end-to-end observation chain:

```text
User request
  -> API gateway / ingress
  -> application handler
  -> local pool / queue
  -> database / cache / broker / external API
  -> response or business completion
```

At each hop, gather appropriate latency, errors, timeouts, retries, saturation, and resource metrics. Distributed tracing pinpoints which span consumes time; service/route metrics show how widespread the issue is; logs provide error details; resource signals explain why a hop slowed down.

Example: Inventory API p99 spikes. Traces show the Redis span takes 80% of total time. Redis command latency and CPU look normal, yet client-side connection pools show high waiters and rising connection acquisition times. That steers diagnosis toward client pool sizing or connection counts rather than immediately scaling Redis CPU.

If an external dependency exposes no metrics, use client-side latency, timeouts, retries, and error codes to observe it. Never assume a dependency is healthy simply because its own dashboard shows no alerts.

## 10. Symptom-Driven Diagnostic Workflow

A structured sequence prevents jumping randomly across graphs without hypotheses:

1. **Confirm the symptom:** establish affected SLIs, routes, business outcomes, latency percentiles, error ratios, and onset time.
2. **Scope the impact:** segment by service, region, cluster, version, tenant tier, endpoint, or dependency; check sample counts.
3. **Build a timeline:** mark deployments, config changes, traffic shifts, dependency incidents, and when resource shifts occurred.
4. **Check RED:** rate, errors, duration to understand whether the service is failing, slowing down, or losing throughput.
5. **Check USE:** utilization, saturation, and errors across CPU, memory, disk, network, and pools/queues.
6. **Follow traces and dependencies:** locate slowest spans, timeouts, retries, or failing downstream business steps.
7. **Compare good and bad instances:** same version, traffic class, and region; spot resource or config differences.
8. **Review recent changes:** rollouts, quotas, autoscaling, configs, schemas, routing, secrets/certs, or dependencies.
9. **Test hypotheses safely:** canary rollback, traffic shift, controlled replica scaling, or approved synthetic tests.
10. **Verify recovery:** inspect SLIs, resources, queue age, and dependencies; do not stop just because CPU dropped.

Every step should produce a testable hypothesis. For instance, "p95 rose because of CPU throttling on the new version" should be checked by comparing pods/versions, throttling, request rates, and latencies before/after rollout.

## 11. Common Correlation Patterns

| Service Symptom | Accompanying Resource Signal | Hypothesis to Check | Next Evidence |
|---|---|---|---|
| p95/p99 rising, throughput dropping | CPU at limit and throttling rising | CPU quota or CPU contention | Compare pods, profiles, run queue, and request rate |
| Error rate rising, restarts rising | Memory near limit, OOM events | Memory leak or workload exceeding limit | Heap dump/profile, working set, GC, and restart reason |
| API slow, CPU low | DB pool active=max, waiters rising | Pool exhaustion or slow DB queries | Pool acquisition time, DB query latency, lock/wait events |
| Job backlog growing | Consumer lag rising, worker rejected tasks | Low worker capacity or failing tasks | Arrival/dequeue rates, task duration, dead-letter queue |
| Regional API timeouts | Retransmits/drops or DNS latency rising | Unstable network path or DNS | Zonal probes, packet metrics, resolver logs |
| Write failures | Filesystem/inodes nearly full or high volume latency | Storage capacity or I/O bottleneck | Free bytes/inodes, volume latency, write errors |
| Latency spike after rollout | One version shows differing heap/CPU/pool behavior | Release or config regression | Canary comparison, traces, profiles, rollback test |
| Error rate rising with flat resources | Dependency timeouts/retries rising | External dependency or protocol fault | Upstream spans, provider status, circuit breaker metrics |

These are suggestive patterns, not rigid laws of causation. One symptom can have multiple causes, and a resource signal may be a consequence of the incident rather than its initial cause.

## 12. Investigation Example: Slow API Despite Low CPU

Suppose the checkout API sees p95 latency jump from 180 ms to 1.8 seconds over 10 minutes. Error ratio rises to 4%, while average CPU is only 32% and memory stays flat.

**Step 1 — Confirm scope.** Errors cluster on `POST /checkout` in production region `ap-southeast-1`; catalog read endpoints remain normal. Traffic has not risen significantly.

**Step 2 — Inspect traces.** Most request time sits in the PostgreSQL query span; application handlers and validation take very little time.

**Step 3 — Inspect pools.** The DB connection pool hits its 80-connection cap; requests waiting for connections climb and acquisition timeouts appear. App CPU stays low because many requests are blocked waiting on the pool.

**Step 4 — Inspect the database.** Database query latency climbs and lock waits appear after a newly deployed query. Active connections stay high and transaction durations lengthen.

**Step 5 — Act.** On-call follows the runbook to identify the lock-inducing query, halts rollout or rolls back the related change per approved procedure, and watches pool waits and SLIs.

**Step 6 — Verify.** Query latency and lock waits drop, pool waits return to normal, checkout p95 recovers, and error ratio falls below threshold. Raising CPU was never needed to resolve the outage.

This example shows why resources must be interpreted mechanically: low CPU can result from blocked requests, while pool saturation and dependency waits directly explain latency.

## 13. Investigation Example: CPU and Throttling Rising Together After Rollout

A new version of the search service rolls out to 20% of traffic. p99 latency on the new version triples; the old version stays healthy. CPU usage on new pods hits the limit and throttled periods spike, while per-pod request rate is no higher than on old pods.

Investigation sequence:

1. Compare the exact same routes and traffic classes between versions to rule out load skew.
2. Confirm whether new pods have identical CPU requests/limits as old pods.
3. Inspect profiles and traces to find CPU-heavy code paths or new loops/retries.
4. Check GC, lock contention, and sidecar usage.
5. Use canary analysis or controlled rollback to see whether latency and throttling revert.

If rollback brings both p99 and throttling back down, the release regression hypothesis is confirmed. If throttling stays high on the node after rollback, investigate noisy neighbors or node capacity. Never merely bump CPU limits before identifying the cause and scheduler impact.

## 14. Distinguishing Correlation, Causation, and Cascading Effects

Two signals moving together do not prove one caused the other. A third common cause may exist, or the resource signal may be an effect of the symptom.

Examples:

- Traffic surge raises both CPU and latency: traffic is the load driver, CPU may be the capacity bottleneck.
- Slow database holds connections longer, exhausting pools and causing API timeouts: pool saturation is an effect of database latency.
- Excessive API retries spike internal traffic and CPU: retry storm is the proximate driver, high CPU is the consequence.
- One region loses network connectivity to the database so requests time out; app CPU drops because work never completes: low CPU does not prove service health.

To establish causality, verify temporal order, instance scope, trace spans, error logs, recent changes, and safe intervention outcomes. Where possible, compare affected cohorts against healthy control groups. Never run load tests or unapproved production mutations outside runbook authority.

## 15. Designing Alerts Combining Symptoms and Resources

Separate user-impact alerts from resource-risk alerts:

- **Service symptom alert:** pages when SLIs/error budgets or critical journeys degrade severely.
- **Resource risk alert:** warns early when headroom, saturation, or capacity approaches exhaustion before users feel it.
- **Diagnostic context:** embed related resource signals in annotations, dashboards, or runbooks to speed triage without generating extra pages.

Example combined rule: warn/page when p95 exceeds threshold and CPU throttling is high on the same service/version across multiple windows. However, never require resource anomalies as a prerequisite for every page: dependency, network, or business-logic failures can cause severe impact while CPU and memory stay normal.

Illustrative PromQL for per-pod CPU throttling signal:

```promql
(
  sum by (namespace, pod) (
    rate(container_cpu_cfs_throttled_periods_total{
      namespace="production",
      container!="",
      container!="POD"
    }[5m])
  )
  /
  clamp_min(
    sum by (namespace, pod) (
      rate(container_cpu_cfs_periods_total{
        namespace="production",
        container!="",
        container!="POD"
      }[5m])
    ),
    1e-9
  )
) > 0.20
```

Resource rules can carry warning/ticket severity and link to the service dashboard. When writing combined expressions, match labels properly and ensure the service symptom is also computed at the same pod/service/version granularity. Never join a service-wide aggregate vector with a pod metric without matching keys.

### Combined Alert Rule Example

```yaml
groups:
  - name: checkout-diagnostic-alerts
    rules:
      - alert: CheckoutLatencyAndCpuThrottling
        expr: |
          (checkout:p95_latency_seconds:rate5m > 1)
          and on (namespace, pod)
          (checkout:cpu_throttled_ratio:rate5m > 0.20)
        for: 5m
        labels:
          severity: warning
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Checkout slow alongside rising CPU throttling"
          description: "Check pod, CPU limits, profiles, and traces before concluding root cause."
          runbook_url: "https://runbooks.example/checkout-diagnostics"
```

This is a structural example. Recording rules, metrics, and `namespace/pod` labels must be defined consistently. Depending on impact, this alert can generate an investigation ticket; paging on-call should still rely on SLIs/SLOs or critical impact, even when CPU metrics stay flat.

## 16. How Should Diagnostic Dashboards Be Organized?

A useful dashboard places service symptoms at the top and explanatory signals below:

1. **Impact:** success/error ratio, p50/p95/p99 latency, request rate, business completion, and SLO/error budget.
2. **Scope:** region, version, route, tenant tier, pod/instance, and dependencies.
3. **Compute resources:** CPU usage, limits, throttling, memory working set, heap/GC, restarts, and OOMs.
4. **Storage/network:** disk capacity/inodes/latency, network errors/retransmits, DNS/TLS, and connection status.
5. **Pools/queues:** DB/client pool usage, wait time, thread pools, queue depth, oldest age, consumer lag, and retries.
6. **Dependencies/traces:** upstream latency, error codes, span durations, query/lock waits, and provider health.
7. **Changes:** deployments, configs, quotas, autoscaling, feature flags, and maintenance windows.

Panels should share one time range and support drilling down from service to instance. Display deployment annotations on timelines and link directly from alerts to dashboards/runbooks. Avoid dashboards packed with dozens of mismatched-scope or inconsistent-unit charts that force responders to visually align them manually.

## 17. Controlling Telemetry Quality and Avoiding Interpretation Traps

Before diagnosing from resource metrics, verify the underlying telemetry:

- Did counters reset on restarts; are `rate()`/`increase()` applied properly?
- Are gauges missing scrapes, stale, or duplicated across exporters?
- Do labels align across app metrics, kube-state-metrics, cAdvisor, and node exporter?
- Do container metrics include sidecars, pause containers, or empty container labels?
- Are units consistent: bytes vs. GiB, seconds vs. milliseconds, cores vs. millicores?
- Does aggregation hide a single broken pod or region?
- Do recording rules share evaluation intervals and windows?
- Do latency histograms have sufficient buckets and proper quantile queries?

Never average per-pod p95 latencies to estimate service-wide p95. For histograms, aggregate buckets first, then compute quantiles. Never divide counters/gauges with incompatible label vectors. An empty graph may indicate broken telemetry rather than zero resource usage.

## 18. Testing the Diagnostic Workflow

Create test scenarios with similar symptoms yet different root causes to check whether dashboards, alerts, and runbooks distinguish them:

1. **CPU quota:** generate controlled load causing throttling and higher latency; verify metrics match the right pod/version.
2. **Slow dependency:** slow down a test database/query or mock dependency; verify pool waits, traces, and service latency correlate.
3. **Memory pressure:** simulate memory growth/OOM in isolation; verify working set, restart reasons, and SLI timeline.
4. **Disk I/O:** run test I/O load to inspect latency/queues; confirm full disk is distinguishable from slow I/O.
5. **Network fault:** simulate packet loss/DNS delay in a test zone; confirm it is not misdiagnosed as CPU or app bugs.
6. **Queue backlog:** raise arrival rate or cut consumer capacity; verify oldest message age and completion rate expose deadline risk.
7. **Retry storm:** simulate dependency errors with client retries; confirm retry traffic is distinguishable from real user demand.
8. **Telemetry fault:** stop an exporter or induce a scrape gap; confirm dashboards mark missing data instead of plotting zero.
9. **Canary regression:** impact only one version; verify version segmentation and good/bad comparison.
10. **No resource anomaly:** simulate a business or provider bug; confirm SLI paging fires even with normal CPU/memory.

After each drill, measure time from symptom alert to evidence-backed hypothesis, number of dashboard/query hops needed, false-conclusion rate, and time to verify recovery. Update runbooks whenever responders struggle to locate required panels, labels, or queries.

## 19. Incident Diagnosis Record Template

The template below helps on-call teams document the link between symptoms and resources:

```text
Service / environment / region:
Affected journey or API:
Impact start and alert fired time:
Affected SLI/SLO:
Rate / error ratio / p95 / p99:
Affected requests or transactions count:
Version / pod / node / dependency scope:
CPU usage / limit / throttling / run queue:
Memory working set / heap / GC / OOM / restart:
Disk capacity / inode / I/O latency / queue:
Network loss / retransmit / DNS / TLS / connection:
Pool / thread / queue depth / oldest age:
Dependency span latency / timeout / retry:
Deployment/config/traffic changes on same timeline:
Root-cause hypothesis and supporting evidence:
Disconfirming evidence or missing data:
Test/mitigation actions and outcome:
SLI, resources, and queues after recovery:
Related runbook/dashboard/queries:
Owner and follow-ups to create:
```

Before concluding root cause, confirm user symptoms and scope; align timelines; inspect RED and USE; trace dependencies; compare healthy and unhealthy instances; and validate hypotheses via data or safe checks. Resource signals explain symptoms when placed in context. This discipline keeps alerts tied to real impact while giving responders the evidence needed to locate root causes and restore service.
