# Resource Exhaustion, Quota Limits, and Load-Induced Failures

## 1. Why do failures surface only when the system is under load?

An application may start cleanly, pass health checks, and handle a few test requests fine yet still fail under production traffic. As concurrent requests climb, CPU can get throttled, memory can breach limits, connection pools can drain, queues can back up, or dependent services can reject requests due to quotas. These failures often stay hidden in basic tests because load is neither large enough nor sustained long enough.

Resource exhaustion happens when a component demands more resources than can be allocated or used. Quota or rate limit exhaustion happens when the system hits limits set by the platform, account, tenant, external service, or operational policy. Load-induced failures can stem from either, or from interactions among concurrency, timeouts, retries, and dependencies.

For example, `orders-api` can handle 100 requests/second in staging. When production climbs to 1,500 requests/second, rising concurrency exhausts the database connection pool. Requests wait for connections, latency climbs, clients time out and retry. Retries generate extra requests, starving the pool further. The system can tip from slowness into cascading errors even while CPU sits below 100%.

Such incidents must be investigated across the entire work path, not solely application CPU and memory. Inspect gateways, services, runtimes, nodes, databases, caches, brokers, external APIs, quotas, and logical limits.

This lesson focuses on recognizing and handling:

- Exhaustion of CPU, memory, disk, ephemeral storage, network, and file descriptors.
- Exhaustion of connections, threads, worker slots, queue capacity, or concurrency.
- Breaching quotas for clusters, namespaces, cloud accounts, API providers, or tenants.
- Autoscaling lagging behind load spikes or blocked by quotas.
- Rolling deployments temporarily increasing replica counts and resource demand.
- Retry storms, queue backlogs, and dependency saturation.
- Failures appearing only during traffic peaks, batch windows, or specific cohorts.
- Missing capacity headroom, unrepresentative load tests, and poorly tuned alert thresholds.

## 2. Distinguishing resource capacity, quotas, rate limits, and concurrency limits

These bounds are related yet distinct. Proper classification drives the right mitigation.

| Concept | Meaning | Example |
|---|---|---|
| Resource capacity | Physical or logical capacity available to supply | CPU cores, RAM, disk IOPS, network bandwidth |
| Resource request/reservation | Resources requested or guaranteed for a workload | Pod request of 500m CPU and 1 GiB memory |
| Resource limit | Maximum resources a workload is allowed to consume | Container memory limit of 2 GiB |
| Quota | Aggregate cap per account, project, namespace, or resource type | Maximum 100 Pods or 20 load balancers |
| Rate limit | Operations permitted within a time window | 500 API calls/minute |
| Concurrency limit | Maximum operations running simultaneously | 40 requests or 10 worker jobs |
| Admission limit | Conditions for admitting new resources into the platform | Namespace out of quota so new Pods get rejected |
| Service capacity | Work a service can handle while meeting targets | 1,000 requests/second at p95 under 200 ms |

Capacity generally bounds physical or processing capability. Quotas are policy caps on consuming capacity. Rate limits bound request velocity. Concurrency limits bound simultaneously executing tasks.

A service may have spare CPU yet still breach an external API quota. A cluster may have free RAM yet a namespace has exhausted its quota. An API gateway may have spare capacity yet a tenant hit its rate limit. Workers may have idle CPU yet hit concurrency limits because the database allows only so many connections.

### Hard limits vs. soft limits

Hard limits enforce strictly: excess requests are rejected, processes are killed, or resources are denied. Soft limits act as alert thresholds or short-term burst allowances. Know which type the platform enforces and how it behaves when breached.

Never treat a soft limit as indefinitely usable capacity. Prolonged overruns can trigger throttling, evictions, or steep cost spikes.

## 3. Modeling capacity along the request path

System capacity is bounded by the first limiting component along the request or job path. Adding CPU to the application achieves nothing if the database connection pool is saturated or an external API returns 429.

A request may traverse:

1. Client or edge gateway.
2. Load balancer, ingress, or API gateway.
3. Application instance and runtime.
4. Thread pool, event loop, or connection pool.
5. Database, cache, message broker, or object storage.
6. External services.
7. Asynchronous workers and result storage.

At each step, identify:

- Concurrency or throughput limits.
- Resource requests/limits and quotas.
- Where queues or buffers can accumulate.
- Timeouts, retries, and backpressure.
- Saturation metrics.
- Overload behavior: queue, reject, shed load, or degrade.
- Scaling capability and lead time to add capacity.

### Bottlenecks and overall capacity

When a request calls three dependencies sequentially, flow throughput is bounded by the lowest-capacity dependency or total processing duration. When calling in parallel, throughput and latency also depend on concurrency, fan-out, and each dependency's limits.

For instance, a service handles 2,000 requests/second while the database sustains only 800 queries/second. If every request runs two queries, the theoretical safe request ceiling is far lower than the service's standalone capacity. Measure calls per operation instead of request rate alone.

Capacity must be verified under realistic conditions: payload sizes, query mix, cache hit ratios, dependency call counts, TLS, logging, and background jobs all matter.

## 4. CPU exhaustion and throttling

CPU becomes a bottleneck as concurrency, compute-heavy algorithms, serialization, compression, cryptography, or garbage collection climb. Inside containers, CPU limits can throttle workloads even when the host node still has idle CPU.

Signs:

- CPU usage hugging limits continuously.
- Rising CPU throttled time or throttled periods.
- Growing request queues or event loop lag.
- Rising p95/p99 latency alongside plateauing throughput.
- Autoscaler adding replicas while each replica remains capped too low.
- Certain instances running hotter than others due to skewed traffic distribution.

### CPU usage vs. CPU throttling

CPU usage shows consumed CPU. CPU throttling shows the container was blocked from running despite having work queued. Looking only at average CPU percentages can miss short-window throttling that drives tail latency.

Inspect containers, nodes, and processes together. If node CPU is saturated, adding Pods fails when the scheduler finds no CPU. If nodes have spare CPU while containers hit low limits, adjust limits after evaluating fairness and impact on neighboring workloads.

### Mitigations

- Optimize hot code paths, serialization, queries, and algorithms.
- Size CPU requests/limits from load testing.
- Scale horizontally when workloads distribute cleanly.
- Lower concurrency if each request triggers heavy CPU work.
- Throttle background and batch tasks when interactive traffic rises.
- Check traffic skew and noisy neighbors.
- Profile CPU hotspots instead of blindly raising limits.

Do not raise CPU limits blindly. If nodes lack headroom, higher limits can starve other workloads or leave Pods unschedulable.

## 5. Memory pressure, leaks, and OOM

Memory exhaustion triggers process kills, container restarts, node evictions, or excessive garbage collection. Memory pressure sometimes surfaces only after hours due to leaks, unbounded caches, or queues buffering payloads in memory.

Monitor:

- Working set and resident memory.
- Heap used, heap committed, and garbage collection.
- Native/direct buffers and off-heap memory.
- Container limits and memory headroom.
- OOM kills, restart counts, and exit reasons.
- Page faults, swap, and node memory pressure.
- Cache size, evictions, and object retention.
- Memory by version and per replica.

### Distinguishing memory leaks from workload growth

Rising memory is not always a leak. Traffic, cache warm-up, or large batches legitimately increase memory under load. Leaks typically show memory failing to settle back to baseline after load drops or processing cycles finish. Observe trends over time and correlate with request counts, object counts, queue depth, and GC.

### Mitigations

- Bound caches and queue buffers.
- Reduce batch size or concurrency.
- Tighten object lifetimes and stream payloads instead of buffering entire bodies in memory.
- Tune heap sizes within container limits.
- Isolate workloads with distinct memory profiles.
- Scale horizontally when state and workload permit.
- Set memory requests high enough for the scheduler to place Pods on adequate nodes.

If OOMs begin after a deploy, compare heap/native memory, payloads, and object allocations between old and new versions. Rollback can cut memory usage, yet verify data and dependencies remain compatible.

## 6. Storage, ephemeral storage, and inodes

Storage carries multiple distinct bounds: capacity, IOPS, throughput, latency, queue depth, and inodes. A container can be evicted for filling ephemeral storage even while persistent volumes have space left.

Storage consumers:

- Container writable layers.
- Log files and temporary files.
- Caches and temporary upload files.
- Package/artifact downloads.
- Database data, WAL, or transaction logs.
- Persistent volumes and snapshots.
- Container image caches on nodes.

Track used space, growth rate, inodes, I/O latency, IOPS, queue depth, and disk errors. Fast-growing logs or uncleaned temp files can trigger failures strictly under heavy load.

### Space vs. I/O capacity

Having 40% free disk space does not guarantee I/O capacity remains. Once IOPS or throughput saturates, queries and file operations stall even on half-empty volumes. Conversely, low I/O alongside exhausted space still blocks writes.

### Mitigations

- Enforce log rotation and retention.
- Clean up temporary files via safe lifecycles.
- Set appropriate ephemeral storage requests/limits.
- Provision storage classes and volumes with matching IOPS/throughput.
- Reduce write amplification and batch I/O.
- Monitor WAL/log growth and snapshot storage.
- Check inodes and file descriptors, not just byte capacity.

Never delete data files or logs arbitrarily during an incident. Identify owners and impact first; prefer expanding storage or applying established retention policies.

## 7. Network, connection, and file descriptor exhaustion

Network bottlenecks stem from bandwidth, packet loss, retransmissions, NAT/conntrack limits, ephemeral port exhaustion, DNS, TLS handshakes, or excessive open sockets.

Signs:

- Rising connection timeouts or resets.
- Rising retransmissions and packet loss.
- Slow or failing DNS lookups.
- Unusual spikes in `TIME_WAIT` sockets or connection counts.
- NAT gateways or conntrack tables nearing limits.
- Rising TLS handshake latency.
- Network throughput saturating or traffic piling onto one interface.

### Connection lifecycle

Unreused connections create excessive handshakes and sockets. Keep-alive or connection pooling reduces overhead, yet oversized pools can overwhelm dependencies. Configure connection limits, idle timeouts, max lifetimes, and verify proper cleanup.

File descriptor limits also cap sockets, files, and pipes a process can open. Once exhausted, apps fail opening files or sockets despite ample CPU/RAM.

### Mitigations

- Use connection reuse and bounded pools.
- Set explicit connect/read/write timeouts.
- Cap concurrent outbound requests.
- Verify NAT, conntrack, and ephemeral port capacity.
- Monitor DNS and TLS.
- Tune file descriptor limits per workload and host policy.
- Avoid expanding pool sizes without checking dependency capacity.

## 8. Connection pools, thread pools, and concurrency limits

A service can have spare CPU yet stop serving requests because pools are full. Database connection pools, HTTP client pools, thread pools, worker concurrency, and event loops are all finite logical resources.

Metrics to monitor:

- Active, idle, and maximum connections.
- Pending waiters and pool acquisition latency.
- Connection timeouts and rejected acquisitions.
- Active/queued/blocked threads.
- In-flight request counts.
- Active worker slots and pending jobs.
- Event loop lag.
- Semaphore permits and rate limiter rejections.

### Pool saturation

If a connection pool holds 50 connections and all are busy, new requests wait. Once wait exceeds timeout, requests fail. Bumping the pool to 200 may merely push the bottleneck onto the database, forcing it to handle more concurrent queries.

Size pools against total dependency capacity and replica counts. If each replica opens up to 50 connections across 20 replicas, the database faces up to 1,000 connections from this single service. Budget across the entire fleet, not per instance.

### Little's Law

Little's Law relates items in a system, arrival rate, and time spent in the system:

\[
L = \lambda W
\]

Where `L` is the average number of requests in the system, \(\lambda\) is the average arrival rate, and `W` is the average time a request spends in the system.

If a service receives 500 requests/second with an average processing time of 0.2 seconds, average in-flight requests sit around 100. If latency climbs to 1 second at the same arrival rate, in-flight requests jump to roughly 500. This explains why latency spikes drive up memory, connection, and thread pressure.

This law applies to steady-state systems over suitable windows. Do not treat it as an exact forecast during sudden load spikes or unstable queues.

## 9. Queue backlogs and worker saturation

In asynchronous systems, APIs can return success upon enqueuing a message while workers fall behind. Queue depth and oldest message age climb until data or tasks miss business SLAs.

Monitor:

- Enqueue rate and consume rate.
- Queue depth and oldest message age.
- Consumer lag and processing latency.
- Worker concurrency and utilization.
- Retry rate, retry delay, and dead-letter counts.
- Message size and processing duration.
- Partition/consumer counts and load distribution.

### Arrival rate exceeding service rate

If producers push 1,000 messages/second while consumers process 700 messages/second, backlog grows by roughly 300 messages/second all else equal. Raising worker concurrency helps if workers are the bottleneck, yet can overload downstream databases or APIs.

### Poison messages and retry loops

A persistently failing message can retry endlessly and occupy worker slots. Retries lacking backoff or caps generate load loops. Enforce bounded retries, exponential backoff with jitter, dead-letter queues, and controlled replay workflows.

Never purge backlogs just to turn dashboards green. Identify failing messages, data impact, and safe replay procedures.

## 10. Platform and external service quotas and rate limits

Quotas can apply per account, project, region, namespace, tenant, or resource type. Rate limits typically apply per API key, user, IP, client, or endpoint.

Examples:

- Cloud account hits VM or public IP quota.
- Namespace exhausts CPU/memory request or Pod quota.
- Registry throttles pull requests or bandwidth.
- Payment provider API returns 429 on requests/minute limit.
- Database hits connection or transaction limits.
- Tenant breaches storage or concurrent task quota.
- Certificate authority caps certificate issuance rates.
- Load balancer or gateway hits resource quota.

### Recognizing quota exhaustion

Signs include 429, 403, or provider-specific codes; `quota exceeded` errors; rejected resource creation; autoscaler failing to provision nodes; or APIs returning `Retry-After`.

Log quota name, scope, current usage, limit, reset window, and provider request ID. Never infer quotas solely from HTTP status codes, as providers vary codes for policy, authentication, or capacity.

### Handling rate limits

- Honor `Retry-After` or reset window headers.
- Use token/leaky buckets or client-side limiters where appropriate.
- Reduce concurrency and request rates.
- Cache or batch requests when contracts permit.
- Prioritize critical requests and shed non-essential load.
- Avoid synchronized retry bursts right when quotas reset.
- Request quota increases ahead of forecasted traffic or rollouts.

When quotas are hard limits, adding replicas can burn through quotas faster. Calculate aggregate fleet traffic and enforce shared client-side budgets.

## 11. Autoscaling and limits of scaling out

Autoscaling adds or removes instances based on CPU, memory, request rate, or queue depth. Yet autoscaling is not instantaneous and hits limits from quotas, node capacity, image pulls, or startup times.

Factors to check:

- Scale-up lag and scheduling duration.
- Pending Pods waiting on node CPU/memory.
- Cluster autoscaler blocked by VM/IP or subnet quotas.
- Image pull and startup durations.
- Readiness delay before instances accept traffic.
- Metric lag or poorly tuned target utilization.
- Max replica cap set too low.
- HPA scaling replicas while total database connections exceed capacity.
- Aggressive scale-down interrupting long-running requests.

### Scaling on the true bottleneck

CPU-based scaling will not clear a queue backlog if workers are bottlenecked by downstream rate limits. Request-rate scaling can push database load past its breaking point. Queue-depth scaling can spin up too many workers at once.

Pick scaling metrics closest to the bottleneck and cap maximum concurrency appropriately. You can combine signals—such as oldest queue age and worker utilization—while capping total workers within database capacity.

### Warm capacity and headroom

When fast scaling is required, maintain reserve capacity or pre-scale ahead of traffic peaks. Compute headroom across node resources, cloud quotas, IPs/subnets, load balancers, database connections, and dependency quotas.

Never rely solely on autoscaling for sudden spikes if startup takes longer than the system can absorb backlog.

## 12. Capacity during rolling deployments and surge

Rolling deployments run old and new replicas simultaneously for a window. This temporarily raises resource consumption, especially when `maxSurge` creates new Pods before terminating old ones.

Account for:

- Current replicas and peak replicas during rollout.
- CPU/memory requests and limits for both versions.
- Node capacity and scheduling constraints.
- Image caches and network pull bandwidth.
- Readiness/startup durations.
- Database connections across both fleets.
- Parallel queue consumers or scheduled jobs.
- Pod disruption budgets and capacity for node drains.

For instance, a deployment has 20 replicas, each requesting 1 CPU and 2 GiB RAM. Allowing a 25% surge requires capacity for roughly 25 replicas—25 CPU and 50 GiB RAM in requests—before counting DaemonSets and other workloads.

### Rollouts stalled by capacity

New Pods can sit `Pending` due to insufficient CPU/memory, quotas, or node affinity. Controllers may wait indefinitely while old Pods stay running. Distinguish rollout failures caused by unhealthy apps from unschedulable rollouts lacking capacity.

### Avoiding self-inflicted overload

- Calculate surge capacity pre-release.
- Tune `maxSurge`/`maxUnavailable` appropriately.
- Limit concurrent rollouts across services.
- Coordinate node drains and deployment windows.
- Monitor database/queue load from both coexisting versions.
- Pre-pull large images when registries enforce quotas.
- Verify the autoscaler can scale out before starting the rollout.

## 13. Retry storms, timeouts, and cascading failures

When dependencies slow down, clients time out and retry. If many clients retry at once, load surges right when the dependency is weakest. This retry storm can trigger cascading failures.

A typical sequence:

1. Slow database pushes request latency up.
2. Clients time out before the server finishes.
3. Retries send fresh requests.
4. Server keeps processing old requests or already wrote side effects.
5. In-flight requests and connections multiply.
6. Database saturates further; error rates and timeouts climb.

### Designing safe retries

- Retry only transient errors and safely retryable operations.
- Apply exponential backoff with jitter.
- Cap maximum retries and total retry budgets.
- Honor `Retry-After`.
- Use idempotency keys for write operations.
- Set overall deadlines and per-dependency timeouts.
- Avoid stacking retries at every tier when outer tiers already retry.
- Use circuit breakers or load shedding when dependencies cannot serve.

### Aligning timeouts with deadlines

If a gateway times out at 2 seconds while the app keeps processing for 30 seconds, the server wastes threads and connections on abandoned requests. Propagate deadlines or coordinate timeouts across tiers.

Overly long timeouts tie up resources; overly short timeouts trigger false errors and retries. Choose timeouts using latency distributions, SLOs, and dependency contracts.

## 14. Load shedding, backpressure, and graceful degradation

When a system cannot handle every request, attempting to accept all of them can collapse the entire service. Load shedding drops excess work early to preserve service for critical requests. Backpressure slows producers or limits work entering consumers. Graceful degradation trims non-essential features to protect core flows.

Techniques:

- Cap concurrent requests or in-flight work.
- Bound queues and reject when full.
- Prioritize critical paths and tenants per policy.
- Disable background tasks or optional features.
- Serve cached responses or read data when acceptable.
- Trim payloads or skip non-essential processing steps.
- Enforce admission control before allocating resources.
- Return 429/503 with `Retry-After` when safe to retry.

### Avoid unbounded queues

Unbounded queues merely convert overload into memory/disk exhaustion and extreme latency. Cap maximum depth, message age, and retention. Define explicit full-queue behavior: reject, dead-letter, shed, or throttle producers.

### Prioritizing work

During an incident, preserve logins or payments while shedding reports, exports, or batch jobs. Design priority rules beforehand so a single tenant or job type cannot starve all capacity.

## 15. Failures triggered only by traffic peaks or special workloads

Not every load failure hits at peak aggregate RPS. Some depend on request mix, payload size, tenant shape, or timing.

Examples:

- A reporting endpoint executes a heavy query called only at end of day.
- Large payloads trigger sudden memory spikes.
- One large tenant creates a hot partition.
- Batch jobs collide with interactive traffic hours.
- Cold caches post-deploy spike database QPS.
- Simultaneous token/certificate refreshes create spikes.
- Cron jobs replay post-outage and flood queues.
- Failover skews traffic heavily onto one region.
- A new feature amplifies fan-out to dependencies.

Analyze by operation, payload class, tenant tier, region, time window, and workload type. Never put raw user IDs or order IDs in metric labels; use normalized buckets and controlled logs/traces for detail.

### Cache warm-up and cold starts

After deploys, restarts, or scale-outs, caches start cold. If all new replicas fetch data simultaneously, the database sees a spike. Pre-warm caches, stagger startups, cap warm-up concurrency, and track cache hit ratios.

### Batch and cron workloads

Batch jobs generate bursty load. Cap batch sizes, concurrency, execution windows, and priority relative to interactive traffic. Design jobs with checkpoints and resume capability to avoid re-running full loads after failures.

## 16. Capacity planning and headroom

Capacity planning estimates resources and throughput needed for projected load—normal traffic, peaks, bursts, rollout surge, and partial infrastructure loss.

Inputs:

- Average, peak, and projected traffic growth.
- Request mix, payload sizes, and calls per operation.
- Latency SLOs and concurrency.
- CPU/memory per request or worker.
- Database query rates and connection budgets.
- Queue arrival/service rates.
- External API quotas.
- Replica counts and resource requests.
- Scale-up, image pull, and startup lead times.
- Failure scenarios like losing a zone or node pool.

### Headroom

Headroom is spare capacity left after serving current load. No single headroom percentage fits every system. Stateless services scale fast with broad quotas; databases or external services scale slowly or carry hard caps.

Size headroom by:

- Traffic volatility and burst durations.
- Lead time to scale or raise quotas.
- Acceptable degradation during node/zone loss.
- Rolling deployment surge needs.
- Dependency capacity for concurrent load.
- Cost of maintaining idle capacity.

Never treat high utilization as the sole goal. Running at 95–100% utilization optimizes cost yet leaves zero buffer for bursts and drives severe tail latency.

### Forecasting and recalibration

Update capacity models whenever code, traffic mix, dependencies, instance types, or quotas change. Calibrate forecasts against production telemetry. Document assumptions and limits; never treat staging numbers as representative when config or data diverges from production.

## 17. Load, stress, spike, and soak testing

Load tests uncover bottlenecks before production. Each test answers a distinct question.

| Test type | Objective | Example |
|---|---|---|
| Load test | Validate expected load under normal/peak conditions | 1,000 req/s for 30 minutes |
| Stress test | Find where the system starts degrading or failing | Ramp load until latency/errors breach thresholds |
| Spike test | Test response to sudden traffic jumps | Jump from 200 to 2,000 req/s within seconds |
| Soak test | Catch leaks, queue buildup, or gradual degradation | Hold 70% peak for multiple hours |
| Capacity test | Measure max throughput within defined SLOs | Find max RPS keeping p95 under target |
| Failover/load test | Verify load handling when partial infrastructure drops | Run peak load with one zone removed |

### Designing representative workloads

Load tests must model request mix, payloads, cache states, concurrency, think time, authentication, dependencies, and background jobs. Calling only a health endpoint misrepresents real business load.

Ramp load in steps to locate saturation points. Record throughput, latency percentiles, error rates, resource utilization, queue wait times, dependency metrics, and quota responses. Run long enough for caches, GC, connection pools, and batch behavior to manifest.

### Controlling blast radius

Never run stress tests against production or shared dependencies without approval and bounds. Use test data, isolated tenants, and dedicated sandboxes. Ensure load generators themselves do not become the bottleneck; many tests inadvertently measure generator limits.

### Testing autoscaling

Measure elapsed time from metric threshold breach until new replicas/nodes reach Ready and serve traffic. Check quotas, image pulls, scheduling, startup, warm-up, and scale-down. Autoscaling helps only if fresh capacity arrives before backlogs or error budgets exhaust.

## 18. Observability for resource and quota exhaustion

Dashboards must correlate user signals with platform resources and limits.

Essential panels:

| Layer | Metrics |
|---|---|
| User impact | Error rate, p95/p99 latency, successful operations |
| Traffic | Request rate, concurrency, payload size, traffic distribution |
| Application | In-flight count, thread/worker pools, event loop lag, retries |
| CPU/memory | Usage, throttling, working set, GC, OOM/restarts |
| Storage | Free space, inodes, IOPS, latency, queue depth |
| Network | Throughput, packet loss, retransmissions, connection count |
| Dependency | DB connections/query latency, cache, broker lag, API 429s |
| Platform | Pending Pods, quota usage, node allocatable, autoscaler events |
| Deployment | Surge replicas, rollout progress, image pulls, startup times |

### Threshold and trend alerting

Alert as quota usage approaches limits—never wait for request rejections. Combine percentage thresholds with burn rate and time-to-exhaustion estimates. For disks, time-to-full forecasts beat static 80% alerts.

For reset-window quotas, display current usage, limit, reset time, and scope. For autoscalers, alert on Pending Pods, node scale failures, and quota errors.

### Cardinality and freshness

Use bounded-cardinality labels such as service, environment, version, region, route template, and dependency name. Never use arbitrary request IDs or tenant IDs as metric labels. If telemetry drops out, mark state `UNKNOWN`; never treat stale values as live status.

## 19. Incident response workflow for resource or quota exhaustion

During an incident, prioritize cutting impact and preserving evidence. Avoid blindly raising every limit, which can overload downstream systems.

Recommended workflow:

1. Confirm user impact: error rate, latency, traffic, and business failures.
2. Determine scope: service, region, tenant, endpoint, worker, or dependency.
3. Check onset timestamp and recent release/config changes.
4. Classify as resource exhaustion, quota/rate limit, concurrency, or another fault.
5. Inspect saturation, quota usage, pending resources, and provider errors.
6. Apply containment: hold rollout, throttle traffic, shed load, or disable optional features.
7. Cap retries/concurrency if amplifying load.
8. Restore capacity or quotas per dependency rules and policy.
9. Verify recovery via synthetic checks and metrics.
10. Record incident timeline, root cause, actions, owners, and follow-ups.

### Containment before scaling

If the database is saturated, scaling out app replicas makes things worse. Lowering concurrency, capping pools, or pausing batches helps the database recover. If a namespace ran out of quota due to auxiliary Pods, identify reducible or cleanable workloads per policy before requesting quota bumps.

### Action selection by incident type

| Incident | Short-term action | Long-term remediation |
|---|---|---|
| CPU throttling | Shed load or add node capacity if available | Optimize code and tune requests/limits |
| OOM | Shrink batches/concurrency, raise memory if capacity allows | Fix leaks, bound caches and payloads |
| DB pool exhausted | Lower request concurrency and retries | Optimize queries, pool budgets, and DB capacity |
| Queue backlog | Throttle producers or scale workers carefully | Tune service rate and dead-letter handling |
| API quota 429 | Honor `Retry-After`, reduce rate | Request quota, cache/batch, client-side limiter |
| Pod Pending | Reduce surge or add nodes/quotas | Capacity planning and scheduling review |
| Disk full | Apply approved retention or expand volume | Log lifecycles, storage forecasts, alerts |
| Network/FD exhausted | Cut connection churn and concurrency | Pooling, network capacity, descriptor budgets |

## 20. Rollouts, rollbacks, and capacity guardrails

Deployments can raise load even when user traffic stays flat. Coexisting versions, cold caches, migrations, image pulls, and overlapping workers all consume capacity. Pre-deployment checks must verify capacity for both rollout and steady serving.

Guardrails to define:

- Maximum surge replicas and total resource requests during rollout.
- Maximum concurrent rollouts across services.
- Database connection budgets spanning old and new fleets.
- Worker concurrency and queue thresholds.
- API quota budgets for canary and production traffic.
- Headroom for nodes, IPs, storage, and load balancers.
- Stop thresholds for error rate, latency, saturation, and quotas.
- Conditions for reducing traffic or halting rollout.
- Rollback capacity and resources needed to run the prior version alongside.

### Rollbacks require capacity too

Rolling back may spin up old replicas, pull old images, warm caches, or restart workers. If cluster capacity is exhausted, rollback Pods may stay unschedulable. Reserving spare capacity and keeping old artifacts in the registry belong in every recovery plan.

### Avoid blind rollbacks when dependencies are saturated

If the incident stems from traffic overloading the database, rolling back the app accomplishes nothing while traffic and query volume stay identical. If the new version raised calls per request, rollback cuts load—verify metrics before and after. During an incident, hold rollout, cut concurrency, and then pick rollback or forward-fix.

## 21. Example: failure surfacing only as canary traffic ramps

A team deploys `catalog-api` version 7.5.0. Smoke tests and readiness pass. Canary takes 10% traffic, and p99 latency jumps from 350 ms to 1.4 seconds. Error rates climb and database connection pool waits emerge.

Telemetry shows:

- Overall request rate is flat.
- Version 7.5.0 averages more queries per request.
- Each replica's connection pool sits near full.
- Fleet-wide database connections climbed because rolling update ran extra concurrent replicas.
- Gateway retries further multiplied attempts.
- Application CPU sits under 60%, ruling out CPU as the primary bottleneck.

The team holds canary at 10%, halts rollout expansion, reduces concurrency, and caps retries. Once the database stabilizes, they inspect new queries, optimize them, and load test in a representative environment.

| Signal | Pre-deploy | Canary | Interpretation |
|---|---:|---:|---|
| p99 latency | 350 ms | 1,400 ms | Sharp tail latency jump |
| Error rate | 0.2% | 2.1% | Users impacted |
| Application CPU | 45% | 58% | CPU not saturated |
| DB pool wait p95 | 5 ms | 240 ms | Connection pool is bottleneck |
| Queries/request | 3 | 8 | New version raised fan-out |
| Retry attempts | Baseline | 2.4x baseline | Retries amplifying load |

If version 7.4.0 remains schema- and data-compatible, the team can roll back after verifying preconditions. If migrations or new data broke compatibility, hold traffic low and ship a forward-fix. Post-fix load tests must confirm calls per request, pool wait, and p99 return to baseline.

This example shows how load-induced failures can start from a small change in dependency usage and get amplified via pools, retries, and rollout surge. Adding CPU or replicas does not resolve a database bottleneck.

## 22. Checklist for preventing and handling resource/quota incidents

**Capacity and limits:**

- [ ] Modeled the request path and identified per-tier bottlenecks.
- [ ] Documented budgets for CPU, memory, storage, network, connections, threads, and workers.
- [ ] Checked quotas across accounts, regions, namespaces, tenants, and providers.
- [ ] Budgeted aggregate fleet-wide connections/concurrency.
- [ ] Identified hard limits, soft limits, rate limits, and reset windows.
- [ ] Maintained headroom for peaks, bursts, failovers, and rollout surge.
- [ ] Checked autoscaler max replicas, node quotas, and scale-up durations.

**Pre-rollout:**

- [ ] Verified capacity for old and new replicas running concurrently.
- [ ] Confirmed databases, brokers, and external APIs absorb incremental load.
- [ ] Configured suitable `maxSurge`/`maxUnavailable` and rollout concurrency.
- [ ] Validated image pulls, startup, cache warm-up, and readiness.
- [ ] Executed load/stress/spike/soak tests matching risk.
- [ ] Defined stop conditions and rollback capacity.
- [ ] Verified retries, timeouts, backoff, and idempotency.

**During an incident:**

- [ ] Confirmed user impact and accurate scope.
- [ ] Distinguished zero traffic from missing telemetry.
- [ ] Inspected saturation, quota responses, pending resources, and dependencies.
- [ ] Held rollout or throttled traffic as needed.
- [ ] Avoided scaling the application when downstream is saturated.
- [ ] Capped retries, concurrency, and queue growth.
- [ ] Restored capacity/quotas within proper scope and policy.
- [ ] Verified via metrics and synthetic checks post-containment.

**Post-incident:**

- [ ] Recorded timeline, release/config revisions, and evidence.
- [ ] Identified root cause and amplifying factors.
- [ ] Updated capacity models and quota forecasts.
- [ ] Added load tests covering the failing workload or payload.
- [ ] Tuned alerts, autoscalers, and rollout guardrails.
- [ ] Tracked action owners and completion deadlines.

## 23. Connecting capacity management to deployment reliability

Resource exhaustion, quota breaches, and load-induced failures span the entire work path. CPU and memory are only part of the picture; connection pools, queues, disk I/O, networking, external API quotas, and concurrency often bottleneck well before hardware limits.

A reliable process pairs capacity modeling, quota inventories, headroom, load testing, and per-version telemetry. Before rollout, budget both surge capacity and dual-version load. During rollout, compare error, latency, traffic, saturation, and dependency signals by cohort; if overload emerges, hold traffic, cut concurrency, or shed load before failures cascade.

Autoscaling succeeds only when dependent layers hold matching quotas and capacity. Retries require backoff and budgets; queues require bounds; pools must be budgeted fleet-wide. Post-incident findings must feed back into capacity plans, load tests, alerts, and rollout guardrails. When limits are known upfront and overload behavior is explicit, systems absorb bursts cleanly without letting local bottlenecks escalate into widespread outages.
