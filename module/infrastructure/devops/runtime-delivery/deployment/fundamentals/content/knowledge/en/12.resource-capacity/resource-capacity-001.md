# Estimating Required CPU, Memory, Storage, and Connections

A service can deploy successfully yet still fail to handle production load if too few resources are provisioned. Insufficient CPU increases latency and queueing; insufficient memory causes prolonged garbage collection or OOM; full storage prevents the database from writing; a connection pool that is too small makes requests wait, while a pool that is too large can exhaust database limits.

Capacity planning is the process of forecasting resource demand from workload characteristics, system measurements, and operational objectives. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, sizing needs to happen before selecting the target environment configuration, while also being verified in load tests and monitored again after release. The goal is not to find a single fixed number for all times, but to determine a resource level sufficient to serve expected load, with headroom for fluctuations and a way to scale when demand grows.

## 1. Capacity planning starts from the workload

You should not choose CPU, memory, disk, and connection pool sizes based solely on the replica count or the configuration of a similar service. Two applications with the same requests per second can consume vastly different resources: one application primarily reads from cache, while another performs heavy computation or complex database queries.

Before sizing, describe the workload:

- **Throughput:** number of requests, messages, jobs, or transactions per second/minute/hour.
- **Concurrency:** number of requests or tasks active simultaneously.
- **Latency:** average processing time and p50, p95, p99 percentiles.
- **Request mix:** read/write ratio, light/heavy endpoints, small/large payloads.
- **Burst and seasonality:** traffic peaks, rush hours, scheduled batch jobs, and campaigns.
- **Data profile:** record size, data growth rate, retention, and access ratio.
- **Dependency profile:** number of calls to databases, caches, brokers, and external APIs per request.
- **Availability target:** load level that must be sustained when a replica, node, or zone is unavailable.
- **Growth horizon:** demand forecast over the next planning period.

### From request rate to concurrency

Little's Law relates the number of items in a system to the arrival rate and time spent in the system:

\[
L = \lambda W
\]

Where:

- \(L\) is the average number of requests in the system.
- \(\lambda\) is the arrival request rate, e.g., requests/second.
- \(W\) is the average time a request spends in the system, in seconds.

For example, if a service receives 200 requests/second and average processing time is 0.15 seconds, the average number of active requests is approximately 30. This number helps estimate concurrency, threads/workers, and the number of connections that might be needed. It does not mean you must create exactly 30 threads or 30 database connections: a request may wait on I/O, use an async runtime, or not need database access at all.

### Distinguishing average load from peak load

Capacity must serve peak load under defined conditions, not just daily average load. You can use these levels:

- **Baseline:** steady-state regular load.
- **Peak:** predictable high-traffic load.
- **Burst:** short-term sudden spike.
- **Failure load:** remaining load when losing a replica, node, or zone.
- **Growth load:** projected load after a given period.

If you size only for the average, the system can overload during peak hours. If you size the entire infrastructure for a rare burst without autoscaling or queueing, costs can become prohibitive. You need to combine baseline capacity, scaling capability, and acceptable workload limits.

## 2. General sizing process

A repeatable process includes:

1. **Define SLOs and target load:** throughput, latency, error rate, availability, and recovery time.
2. **Measure a representative workload:** use safely sanitized production telemetry or synthetic test data.
3. **Measure consumption per unit of work:** CPU-seconds/request, memory/request or per replica, bytes/record, DB operations/request.
4. **Calculate resource demand:** based on peak load, concurrency, growth, and overhead.
5. **Select limits and headroom:** requests/limits, quotas, disk headroom, pool size, and failure capacity.
6. **Load test and stress test:** verify the system at target load, burst, and controlled overload.
7. **Define scaling policy:** scaling thresholds, min/max replicas, startup time, and cooldown.
8. **Monitor after deploy:** compare forecasts with actuals and adjust as the workload changes.

~~~mermaid
flowchart TD
    A[Define SLOs and workload] --> B[Measure load and consumption]
    B --> C[Calculate CPU, memory, storage, connections]
    C --> D[Add headroom and failure capacity]
    D --> E[Select requests, limits, and scaling policy]
    E --> F[Load/stress test]
    F --> G{SLOs met at target load?}
    G -->|No| H[Identify bottleneck and adjust]
    H --> C
    G -->|Yes| I[Deploy and observe]
    I --> J[Compare forecast with actuals]
    J --> C
~~~

Calculations are a starting point. Final results must be confirmed by measurement because CPU cache, garbage collection, query plans, network latency, and dependency behavior can cause simple models to diverge.

## 3. Estimating CPU

CPU serves computation, request handling, serialization/deserialization, encryption, compression, garbage collection, background processing, and runtime operations. CPU shortage typically shows up as sustained high CPU utilization, throttling, increasing run queue, and rising latency and queue depth.

### 3.1. Measuring CPU per unit of work

A useful approach is to measure CPU time consumed per representative request or job:

\[
CPU_{demand} = R \times C
\]

Where:

- \(R\) is throughput, in requests/second.
- \(C\) is average CPU-seconds consumed per request.
- \(CPU_{demand}\) is the equivalent number of cores needed at that load level.

For example, if one request consumes 0.012 CPU-seconds and the service receives 250 requests/second:

\[
250 \times 0.012 = 3\ CPU\ cores
\]

This is the raw measured CPU demand, not yet including headroom and other background tasks.

### 3.2. Calculating by target utilization

You should not design CPU to run at 100% continuously. When CPU nears saturation, a small traffic increase can cause queues to grow rapidly and latency to degrade. Choose a target utilization based on latency sensitivity, burstiness, and autoscaling capability.

Formula for estimating total core capacity:

\[
Cores_{needed} = \left\lceil \frac{R \times C}{U_{target}} \right\rceil
\]

Where \(U_{target}\) is the target CPU utilization ratio, expressed as a number from 0 to 1. If raw demand is 3 cores and target utilization is 60%, approximately 5 cores of capacity are needed:

\[
\left\lceil \frac{3}{0.60} \right\rceil = 5
\]

This is a model for steady load. For bursts, CPU quotas, background tasks, and scale-out time, you need extra headroom or higher baseline capacity.

### 3.3. From core capacity to replica count

If each replica can provide 1 vCPU and you need to keep utilization around 60%, 5 replicas provide about 5 vCPU of capacity for the example above. However, you must also factor in:

- CPU for sidecars, agents, and runtime overhead.
- Scheduled tasks or batch jobs running concurrently.
- CPU throttling due to container limits or node contention.
- New replicas currently warming up.
- Remaining replicas when a node or zone is lost.
- `maxSurge` during rolling updates.

You should not set CPU request equal to average usage. Requests should reflect resource demand so the scheduler can place workloads properly; limits should account for platform throttling behavior and isolation.

### 3.4. CPU requests, limits, and node capacity

In container environments:

- **CPU request** is the amount of CPU used for scheduling and quota calculation according to platform mechanics.
- **CPU limit** is the CPU cap a container can use according to enforcement mechanics.
- **Node allocatable** is the node resources available to allocate to workloads after subtracting reservations for the system and kubelet/agents.

If a limit is lower than peak demand, a container can be throttled even when the node still has idle CPU. If a request is too low, the scheduler may pack too many workloads onto the same node and cause contention. If a request is too high, the cluster may run out of schedulable space even while actual usage is low.

Watch both utilization and throttling. Moderate average CPU utilization paired with rising latency and throttling can indicate limits are too tight or the workload has short bursts.

## 4. Estimating memory

Memory holds the heap, objects, caches, buffers, thread stacks, runtime metadata, native allocations, shared libraries, memory-mapped files, and sidecar data. Unlike CPU, memory pressure can lead to OOM kills or prolonged garbage collection; the system cannot always recover simply by waiting for more CPU.

### 4.1. Memory breakdown

A simple sizing model:

\[
M_{total} = M_{runtime} + M_{baseline} + M_{concurrency} + M_{cache} + M_{native} + M_{headroom}
\]

Where:

- \(M_{runtime}\): runtime, framework, and library overhead.
- \(M_{baseline}\): always-present data and structures.
- \(M_{concurrency}\): buffers, objects, and stacks generated per concurrent request/worker.
- \(M_{cache}\): in-memory cache.
- \(M_{native}\): native memory, direct buffers, mmap, and off-heap components.
- \(M_{headroom}\): headroom for peaks and variance.

This formula helps categorize consumption sources, even if each part cannot always be measured independently. Use working set, RSS, heap metrics, and container memory metrics to cross-check.

### 4.2. Measuring usage under load

Measure memory when:

- The application has just started and after warm-up.
- Under baseline and peak load.
- As concurrency increases.
- When caches reach typical size.
- During batch jobs or background tasks.
- During rolling updates or autoscaling.

Use p95/p99 or observed peaks over a suitable window, not just a single snapshot. Distinguish allocated heap from live used heap, RSS from virtual memory, and container working set from total node memory.

### 4.3. Memory by concurrency

An application may have relatively stable baseline memory, while each in-flight request allocates additional buffers or objects. You can estimate:

\[
M_{concurrency} \approx N_{active} \times M_{per\ request}
\]

If there are 100 concurrent requests and each request holds an average of 2 MiB of temporary data, this memory portion may be roughly 200 MiB. This is only an estimate; object sharing, allocation lifetime, and garbage collection cause actual measurements to differ.

Limiting concurrency can be a more effective memory safeguard than simply raising limits. Internal queues must be bounded so they do not grow indefinitely when arrival rate exceeds processing rate.

### 4.4. Heap, native memory, and OOM

Setting maximum heap equal to the entire container memory limit can cause OOM because the runtime also needs native memory, thread stacks, direct buffers, and other regions. Leave room for overhead and monitor RSS/container memory.

Signals to analyze:

- Heap grows continuously and does not drop after GC: possible leak or references held too long.
- Long GC pauses: heap too small, high allocation rate, or unsuitable collector configuration.
- RSS rises while heap is stable: check native memory, direct buffers, threads, or mmap.
- OOM kill: container exceeded memory limit or node experienced memory pressure.
- Frequent cache evictions: cache too small or working set larger than expected.

Do not increase memory limits without checking growth trends. If a memory leak exists, a higher limit only delays the incident.

## 5. Estimating storage

Storage capacity must account for both business data and auxiliary components. A database may need indexes, WAL/transaction logs, temporary space, vacuum/rebuild space, and replication. A file service may need metadata, object versions, multipart uploads, and staging areas. Logs and artifacts also consume storage but have different retention requirements.

### 5.1. Estimating data capacity

A basic model:

\[
D_{future} = D_{current} + G \times T
\]

Where:

- \(D_{current}\): current data volume.
- \(G\): data growth rate per unit of time.
- \(T\): planning horizon.

Then add overhead:

\[
D_{provisioned} = D_{future} \times (1 + O) \times (1 + H)
\]

Where \(O\) is the overhead ratio for indexes, metadata, WAL, and auxiliary data; \(H\) is headroom. Avoid double-counting replication if storage is provisioned separately for each replica or volume.

### 5.2. Storage components to account for

- Primary data and historical records.
- Indexes, materialized views, and metadata.
- WAL, transaction logs, journals, and temporary files.
- File uploads, object versions, and staging data.
- Logs, traces, and metrics if stored locally or on volumes.
- Artifacts, image layers, and build caches.
- Snapshots, backups, and recovery copies.
- Space needed for migrations, reindexing, or compaction.

Backups are usually calculated in a separate storage/retention system. Do not simply add backups onto the database volume size while ignoring retention, version count, and restore overhead.

### 5.3. Capacity is not storage performance

A volume with enough GB can still be too slow. You also need to size:

- **IOPS:** number of read/write operations per second.
- **Throughput:** volume of data read/written per second.
- **Latency:** time to complete an I/O operation.
- **Queue depth:** number of pending I/O requests.
- **Read/write mix:** read-to-write ratio, block size, and randomness.
- **Durability/replication:** data protection level and its corresponding cost.

A small transactional database with many random operations may need high IOPS. Batch analytics reading large datasets sequentially may need high throughput. Benchmark against real patterns rather than comparing capacity alone.

### 5.4. Retention and growth

Retention determines how much data must be kept. For example, if logs grow by 15 GB/day and are retained for 14 days, raw log storage needs roughly 210 GB before overhead and copies. Doubling retention nearly doubles storage when ingestion rate is steady.

You need automated deletion or archiving policies, alerts based on projected days-until-full, and an expansion plan before hitting thresholds. A full volume can force a database into read-only mode, prevent WAL writes, or halt the service.

## 6. Estimating connections

Connection capacity is frequently overlooked during sizing. Each replica may open multiple connections to databases, caches, brokers, and external APIs. During rollouts or autoscaling, replica counts increase temporarily and can exceed dependency limits.

### 6.1. Connection pools per replica

A general formula for a dependency:

\[
Connections_{peak} = R_{max} \times P_{max} + C_{other} + C_{surge}
\]

Where:

- \(R_{max}\): maximum replicas allowed by the autoscaler.
- \(P_{max}\): maximum pool size per replica to that dependency.
- \(C_{other}\): connections from jobs, migrations, admin, monitoring, and other applications.
- \(C_{surge}\): additional connections during rolling updates or replacements if not already included in \(R_{max}\).

Make sure it is clear whether \(R_{max}\) already includes `maxSurge` to avoid undercounting or double-counting. For shared databases, sum across all services and environments that can access that database.

### 6.2. Estimating active connections

Little's Law can be applied to connection hold time:

\[
Active\ connections \approx DB\ operations/sec \times DB\ time
\]

For example, if a service performs 300 database operations per second and each operation holds a connection for an average of 0.04 seconds, average active connections are around 12. The pool must be large enough for peaks and variance, but does not necessarily need to equal total concurrent requests if many requests do not hit the database or use short transactions.

### 6.3. Connection pools too small or too large

**Pool too small:**

- Requests wait to acquire a connection.
- Pool wait time and request latency increase.
- Workers can get tied up by waiting tasks.
- Throughput fails to scale even with spare CPU.

**Pool too large:**

- The database has to manage too many sessions.
- Memory and scheduler overhead on the database increase.
- Many concurrent queries contend for CPU, locks, and I/O.
- Rolling updates can cause connection spikes.
- One service can exhaust connection slots needed by other services.

Pool size must be based on database processing capacity and workload concurrency needs, not just application thread counts.

### 6.4. Reserving room for system and operational tasks

Do not allocate 100% of the database connection limit to application pools. Reserve room for:

- Superuser/admin and emergency operations.
- Monitoring, replication, and backups.
- Migrations, maintenance, and background jobs.
- Other services sharing the database.
- Connections during rollouts, failovers, or autoscaling.

A connection pooler or proxy can help manage backend session counts, but you must understand transaction pooling limits, session state, prepared statements, and timeouts for the specific product in use.

## 7. Headroom, redundancy, and failure capacity

Capacity needs buffer room to absorb fluctuations and keep the service running when a component loses availability. Headroom is not a fixed percentage across all systems; it depends on burstiness, scale-out time, SLOs, and degradation behavior.

Layers of headroom:

- **Runtime headroom:** unused CPU and memory to handle short-term peaks.
- **Rollout headroom:** resources for new replicas during `maxSurge`.
- **Failure headroom:** remaining capacity when losing a node or zone.
- **Storage headroom:** free space for growth, WAL, compaction, and recovery.
- **Connection headroom:** slots reserved for admin, monitoring, migrations, and other services.
- **Dependency headroom:** capacity on databases, caches, and brokers for spikes from multiple clients.

### N+1 and capacity when losing a node

If a service needs 5 node-equivalents to serve target load, deploying exactly 5 nodes may leave insufficient capacity when one node is lost. An N+1 design adds at least one capacity unit aligned with the failure domain.

In a cluster, the scheduler also factors in replica distribution, anti-affinity, zone topology, and node allocatable resources. Having enough aggregate CPU in the cluster does not guarantee a Pod can be placed if resources are fragmented or topology constraints cannot be met.

### Rolling updates and autoscaling

During a rolling update, replica count can temporarily exceed desired replica count due to `maxSurge`. The autoscaler can simultaneously add replicas as load increases. Capacity planning must consider the case where both happen at the same time.

Do not set max replicas higher than what the database or broker can handle. Scaling an application when its dependencies cannot scale alongside it can accelerate cascading failures.

## 8. Selecting requests, limits, and autoscaling

Requests, limits, and autoscaling are three distinct mechanisms:

- Requests guide the scheduler in allocating resources.
- Limits cap resource usage through runtime enforcement.
- Autoscalers adjust replica counts or resources based on configured signals.

### CPU and memory requests

Requests should reflect actual demand measured in a representative workload, accounting for the load each replica must carry. If requests are too low, the scheduler may overcommit nodes; if too high, resources are reserved without being utilized efficiently.

### CPU and memory limits

CPU limits can cause throttling when a workload needs to burst. Memory limits are typically critical boundaries because exceeding them can trigger OOM kills. Choose limits based on usage distribution and node protection needs, not just an arbitrary multiplier of requests.

### Autoscaling

HPA or equivalent mechanisms can scale on CPU, memory, or custom metrics such as queue depth, request rate, and concurrency. CPU does not always reflect the bottleneck: a worker can be blocked waiting on a database with low CPU while queue lag climbs.

You need to define:

- Min/max replicas.
- Metrics and targets.
- Scale-up/down behavior and stabilization windows.
- Startup/warm-up time.
- Node capacity and quotas.
- Dependency limits.
- Behavior when metrics are missing or stale.

Autoscaling does not replace baseline capacity. If scale-out takes 2 minutes but bursts last 30 seconds, you need queueing, admission control, reserve capacity, or predictive scaling.

## 9. Load testing to verify sizing

A capacity model must be validated under controlled load. Common test types include:

- **Load test:** run at expected load to verify SLOs.
- **Stress test:** increase load beyond target to find saturation points and failure modes.
- **Spike test:** apply sudden load increases to test responsiveness.
- **Soak test:** sustain load over a long period to catch leaks, queue buildup, and gradual degradation.
- **Capacity test:** ramp load gradually to find maximum throughput while still meeting SLOs.
- **Failover test:** verify remaining capacity when losing a replica, node, or zone.

### How to structure testing

1. Prepare representative data and topology.
2. Define request mix, concurrency, and ramp-up.
3. Warm up the system if required by the workload.
4. Apply load in stages, holding each stage long enough to stabilize.
5. Collect CPU, memory, I/O, connections, queues, and latency.
6. Identify the first bottleneck.
7. Change one factor at a time and re-run.
8. Record SLO-compliant capacity along with assumptions and limits.

Do not look only at maximum throughput. A system may process more requests while p99 latency breaches SLO or error rate rises. Useful capacity is the highest load at which the system still meets its committed targets.

## 10. Identifying bottlenecks from operational signals

| Symptom | Resource or layer to inspect | Suggested metrics |
|---|---|---|
| High CPU, rising latency | CPU, throttling, lock contention | CPU usage, throttled time, run queue |
| Low CPU, requests waiting | I/O, dependency, or connection pool | Pool wait, DB latency, queue depth |
| OOM or restarts | Memory, heap, native allocation | RSS, heap, GC pause, OOM events |
| Database unable to write | Storage capacity or I/O | Disk free, IOPS, WAL growth, fsync latency |
| Requests waiting for DB connections | Pool sizing or DB connection limit | Active/idle/waiting connections |
| Queue lag rising | Worker capacity or slow dependency | Consumer throughput, in-flight, oldest age |
| Latency growing with data volume | Indexes, query plans, storage I/O | Query latency, cache hit, disk queue |
| Scaling yields no extra throughput | Dependency bottleneck or shared lock | DB saturation, broker throttling, lock wait |

One bottleneck can trigger another. For example, a slow database causes connections to be held longer; full pools make requests wait; request timeouts trigger retries; retries further increase database load. Find the first cause in the chain instead of blindly adding replicas.

## 11. Calculation example for orders-api

Suppose an `orders-api` service targets 250 requests/second at peak. Each request consumes an average of 0.012 CPU-seconds; load testing shows the p95 memory working set of a warmed-up replica is 600 MiB. The service uses PostgreSQL and can scale up to 5 replicas.

### CPU

Raw CPU demand:

\[
250 \times 0.012 = 3\ cores
\]

With a 60% target utilization:

\[
3 / 0.60 = 5\ vCPU
\]

You can start with 5 replicas, each with a 1 vCPU request, then load test to verify throttling and latency. If rolling updates allow a `maxSurge` of 1, the cluster needs room for 6 replicas during replacement—meaning up to 6 vCPU requested for this workload, excluding sidecars and system daemons.

### Memory

Assuming a p95 working set of 600 MiB/replica, you can start evaluating with a 768 MiB memory request and a 1 GiB limit after verifying runtime overhead, native memory, and peaks in a soak test. With 5 normal replicas, total requests are 3.75 GiB; during a rollout with one surge replica, requests can reach 4.5 GiB.

These values are a starting point for testing. If containers approach the limit or hit OOM/GC pauses, tune the application or sizing.

### Storage

Suppose the database currently holds 80 GB of data and grows by an average of 8 GB per month. With a 12-month horizon:

\[
80 + (8 \times 12) = 176\ GB
\]

If indexes, WAL, and metadata require roughly 35% extra, estimated primary storage:

\[
176 \times 1.35 \approx 238\ GB
\]

Adding 20% headroom:

\[
238 \times 1.20 \approx 286\ GB
\]

You can start by provisioning a ~300 GB volume for the primary data copy, then separately calculate replicas, backups, retention, and IOPS/throughput requirements. If the database has one physical replica of equivalent size, total operational storage for the two copies will be nearly double the corresponding data portion, excluding backups.

### Connections

Suppose each replica has a maximum pool of 12 PostgreSQL connections and a rollout can run 6 replicas. Peak pool demand for `orders-api`:

\[
6 \times 12 = 72\ connections
\]

Adding 20 connections reserved for migrations, monitoring, and operational tasks gives a projected total of 92. If the database has a 120-connection limit, you must reserve the remainder for other services and admin; verify the database can actually handle 92 concurrent sessions. If not, reduce pool sizes, use a pooler, or adjust concurrency.

This example shows that CPU, memory, storage, and connections must be calculated together. Adding replicas to handle CPU increases total connections and memory, potentially shifting the bottleneck to the database or node capacity.

## 12. Managing quotas and capacity at cluster level

Even when a single Pod is sized reasonably, a workload may still fail to schedule if namespace quotas, node allocatable resources, or cluster capacity are insufficient.

Check:

- Namespace `ResourceQuota` and `LimitRange`.
- Total CPU/memory requests of workloads.
- Node allocatable after system reservations.
- DaemonSet, system Pod, and sidecar overhead.
- Resources needed for `maxSurge` and autoscalers.
- Taints, tolerations, affinity, and topology spread.
- Persistent volume capacity and zone binding.
- IP address capacity, ephemeral ports, and file descriptors if applicable.

A Pod stuck in `Pending` due to `Insufficient cpu` does not necessarily mean the entire cluster is out of CPU; resources may exist on nodes that do not satisfy affinity rules or volume zone constraints. Capacity planning must consider both quantity and placement feasibility.

## 13. Growth forecasting and review cadence

Capacity is a time-bound forecast. When traffic, data, features, or dependencies change, the sizing model must be updated.

Review capacity when:

- Request rate or concurrency grows significantly.
- Expensive endpoints or business flows are added.
- Runtime, framework, database, or cache changes.
- Retention or data size changes.
- Maximum replica count or rollout strategy changes.
- SLOs or availability requirements change.
- A dependency begins throttling or hitting quotas.
- Resource costs rise without a corresponding increase in throughput.

You can use weekly/monthly growth trends, business-event forecasts, and seasonal uplifts. Do not extrapolate linearly indefinitely if the workload is seasonal or the architecture is about to change.

## 14. Common sizing mistakes

- **Sizing from average load:** leaves insufficient capacity during peaks or bursts.
- **Looking only at CPU utilization:** misses throttling, memory, I/O, connections, and dependencies.
- **Setting memory equal to heap size:** forgets native memory, stacks, sidecars, and caches.
- **Calculating only primary data size:** ignores indexes, WAL, temp space, retention, and backups.
- **Sizing connections from current replicas only:** forgets max replicas, surge, and shared-database services.
- **Setting pools too large:** exhausts connections and increases database contention.
- **Scaling the app without checking dependencies:** throughput stalls while the database overloads.
- **Ignoring capacity when losing a node/zone:** service fails SLOs during an outage.
- **Ignoring warm-up and rollout overhead:** new replicas consume resources before contributing capacity.
- **Relying purely on formulas:** failing to verify via load tests and real telemetry.
- **Lacking predictive alerts:** discovering full storage or exhausted connections only after the service fails.
- **Failing to update the model:** stale sizing no longer reflects the current workload.

## 15. Pre-production capacity checklist

### Workload and targets

- [ ] Baseline, peak, burst, and growth forecasts are defined.
- [ ] Request mix, concurrency, latency percentiles, and dependency profile are documented.
- [ ] SLOs and failure scenarios are defined.
- [ ] Test data represents production size and distribution.

### CPU and memory

- [ ] CPU-seconds/request or CPU consumption per workload unit has been measured.
- [ ] Target utilization and headroom have clear rationale.
- [ ] CPU requests/limits have been checked against throttling.
- [ ] Memory working set, heap, and native memory have been measured.
- [ ] OOM, GC pauses, and concurrency peaks have been tested.
- [ ] Sidecars, warm-up, and `maxSurge` are accounted for.

### Storage and connections

- [ ] Data growth rate and retention horizon are established.
- [ ] Indexes, WAL, metadata, temporary space, and backups are accounted for.
- [ ] Storage IOPS, throughput, and latency meet workload needs.
- [ ] Connection pools are sized for max replicas and rollout surge.
- [ ] Reservations exist for admin, migrations, monitoring, and other services.
- [ ] Database/broker has capacity for projected total connections and concurrency.

### Cluster and verification

- [ ] Quotas, node allocatable, topology, and volume placement have sufficient room.
- [ ] Capacity exists for node or zone loss per availability targets.
- [ ] Autoscaling has appropriate min/max, metrics, and warm-up considerations.
- [ ] Load, stress, spike, and soak tests have been run against targets.
- [ ] Bottlenecks and alert thresholds are documented.
- [ ] A plan exists to review capacity as the workload evolves.

## Conclusion

Capacity estimation must start from workload characteristics and SLOs, then translate load into CPU, memory, storage, and connection requirements. CPU can be estimated from CPU time per request and target utilization; memory must include runtime, concurrency, caches, and native allocations; storage must factor in growth, retention, indexes, logs, and I/O performance; connections must account for pool size per replica, max replicas, rollout surge, and reservations for other clients.

Calculated numbers are only an initial hypothesis. Load tests, telemetry, headroom, failure capacity, and dependency limits validate whether a configuration can meet production demands. When the capacity model is tied to releases, autoscaling, and periodic reviews, teams can scale services cleanly without creating new bottlenecks in dependent layers.
