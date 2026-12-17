# Per-Instance Resource Limits and Cluster-Wide Shared Budgets

A limit configured inside a Pod controls only one instance. When HPA increases replica counts, a Deployment creates surge Pods during rollouts, batch jobs run concurrently, or multiple zones serve traffic together, total resource consumption can multiply many times over. Each instance may obey its own pool size, thread count, and memory limit while the service as a whole still exhausts database connections, remote API quotas, file descriptors, node capacity, or cluster memory budgets.

Capacity planning therefore requires two perspectives:

- **Per-instance budget:** limits on CPU, memory, threads, sockets, connections, buffers, and queues that a single process is allowed to use.
- **Fleet/cluster budget:** total limits across all instances, including max replicas, rollout surge, terminating Pods, background jobs, tenants, and capacity reserved for failures.

Both perspectives must align. A 20-connection pool may be safe with 3 Pods, yet create 240 connections when HPA scales out to 12 Pods. A 2 GiB heap may fit inside one container, yet 20 Pods using that amount simultaneously can exceed node or cluster capacity.

Within the scope of **RUNTIME_RESOURCE_MANAGEMENT**, this lesson helps learners build per-instance and fleet-wide budgets for CPU and memory, threads, file descriptors, sockets, connection pools, buffers, and queues. Learners also design admission control, shared quotas, rollouts, and autoscaling so scaling out never overloads dependencies.

## Learning Objectives

After this lesson, learners can:

- Distinguish per-instance, per-node, per-zone, and fleet-wide budgets.
- Calculate peak instance counts from HPA `maxReplicas`, rollout surge, and terminating overlap.
- Sum total resource demand from pools/threads/queues/buffers across all replicas.
- Distinguish Kubernetes requests, limits, allocatable capacity, and actual usage.
- Budget heap, native memory, RSS, and container memory.
- Calculate total database/HTTP connections and remote concurrency.
- Bound threads, file descriptors, sockets, and pending bytes.
- Carve out reserves for system components, other workloads, and failure scenarios.
- Split global quotas into per-replica quotas or quota leases.
- Use distributed semaphores/admission control for shared dependencies.
- Calculate capacity under node/zone loss or rolling/blue-green deployments.
- Monitor budgets over time and test scale/failure scenarios.

## 1. Why Are Per-Instance Limits Not Enough?

Suppose each Pod has:

- Database pool max 15 connections.
- HTTP client max 40 connections.
- 80 platform threads.
- Queue max 200 tasks.
- Heap max 1 GiB.

If the service runs 4 Pods, total database pool demand can reach 60 connections and total HTTP connections can reach 160. When HPA scales up to 12 Pods, these totals become 180 and 480 respectively. If a rollout simultaneously spawns new Pods before old Pods terminate, total demand can climb even higher.

No single Pod breaks its own local limit, yet the dependency or cluster still breaches its aggregate limit. This is the **multiplication by replicas** problem.

### 1.1. Four Budget Layers

| Layer | Scope | Examples |
|---|---|---|
| Instance | One process/container | `Xmx`, worker pools, local connection pools |
| Node | Pods on the same node | Allocatable CPU, memory, PIDs, ephemeral ports |
| Zone/cluster | Multiple nodes/zones | Total replicas, storage/network capacity |
| Shared dependency | All callers hitting one backend | Database max connections, API quotas, broker throughput |

A limit at a lower layer does not automatically enforce a limit at a higher layer. For instance, a pool size of 10 per Pod does not cap the entire service at 10 connections.

### 1.2. Resource Demand Is Not Only Current Usage

Capacity plans must use **configured maximums** and **peak expected concurrency**, not merely usage during quiet intervals.

Figures to distinguish:

- Configured maximum: maximum that can be allocated.
- Observed peak: highest level measured during the observation window.
- Expected peak: expected level when traffic, replicas, and background work peak together.
- Safe budget: level permitted after subtracting reserves.

If you sum only average usage, the system can fail during HPA scale-out, rollouts, or node/zone loss.

## 2. Determining Peak Instance Count

Total budgeting begins with how many processes can exist simultaneously.

### 2.1. HPA `maxReplicas`

HPA can scale from normal replica counts up to `maxReplicas`. Use `maxReplicas` when calculating peak fleet capacity, not average replica count.

Example:

- Normal: 4 Pods.
- HPA `minReplicas`: 3.
- HPA `maxReplicas`: 12.

The capacity plan must withstand at least 12 active Pods under the autoscaling policy.

### 2.2. Rolling Updates and `maxSurge`

Deployment rolling updates can create new Pods before deleting old Pods. `maxSurge` permits total Pods to exceed desired replicas during a rollout.

An initial estimate:

\[
N_{\text{rollout}} = N_{\text{desired,max}} + N_{\text{maxSurge}}
\]

If HPA `maxReplicas` is 12 and `maxSurge` is 25% (rounded per Kubernetes rules), total old and new Pods coexisting can exceed 12 during rollouts.

### 2.3. Terminating Overlap

Terminating Pods can still hold processes, connections, buffers, and memory throughout their grace period. Being removed from endpoints or losing `Ready` status does not mean resources are released immediately.

Therefore, when budgeting strictly, add terminating overlap based on `terminationGracePeriodSeconds`, drain duration, shutdown hooks, and rollout speed:

\[
N_{\text{peak}} \approx N_{\text{max}} + N_{\text{surge}} + N_{\text{terminating overlap}}
\]

This is a conservative model for capacity planning, not a formula guaranteeing the absolute maximum Pods under every controller. Measure real lifecycles and cluster rollout policies.

### 2.4. Blue-Green and Canary

Blue-green deployments can keep both old and new fleets running simultaneously before shifting traffic. Peak process count can approach double the normal replica count, plus jobs or sidecars.

Canary deployments typically add only a subset of new replicas, yet you must still account for the canary group's connection pools, cache warm-ups, and background tasks.

### 2.5. Batch Jobs and Scheduled Work

`CronJob`s, consumer workers, and maintenance tasks can run alongside API Pods. If multiple jobs open database connections or create temp files, they must fit inside the same dependency and node budgets.

Do not count Deployments alone. Inventory every workload touching the same resource.

## 3. Fleet-Wide Budget Formula

For a resource with maximum per-instance consumption \(r_i\) and peak instance count \(N_{\text{peak}}\):

\[
R_{\text{fleet}} = N_{\text{peak}} \times r_i + R_{\text{fixed}} + R_{\text{background}}
\]

Where:

- \(r_i\): per-instance budget.
- \(N_{\text{peak}}\): concurrent instances during peak scenarios.
- \(R_{\text{fixed}}\): resources of fixed components such as sidecars, controllers, or gateways.
- \(R_{\text{background}}\): resources of batch jobs, migrations, and scheduled work.

Ensure:

\[
R_{\text{fleet}} \le R_{\text{shared safe budget}}
\]

If multiple workload types exist, sum each type according to peaks that can coincide. If peaks are guaranteed mutually exclusive by policy, document the assumption and verify via scheduler/coordination.

### 3.1. Reserve Before Dividing Quotas

Shared safe budget does not necessarily equal total backend/cluster capacity:

\[
R_{\text{safe}} = R_{\text{hard capacity}} - R_{\text{reserved}} - R_{\text{other workloads}}
\]

Reserves may cover:

- Admin, monitoring, and health operations.
- Migrations, failovers, and recovery.
- Other workloads sharing the dependency.
- Replica/zone failures.
- Bursts and estimation tolerances.

Do not allocate 100% of hard capacity to the primary application and leave every other workload fighting over scraps.

### 3.2. Count Budgets and Byte Budgets

Some resources are measured by count: threads, connections, sockets, file descriptors, tasks. Others are measured in bytes: heap, native memory, direct buffers, payloads, and temporary files.

For count resources:

\[
C_{\text{fleet}} = \sum_{k=1}^{N_{\text{peak}}} C_k
\]

For memory:

\[
M_{\text{fleet}} = \sum_{k=1}^{N_{\text{peak}}} M_{k,\text{peak}} + M_{\text{fixed}}
\]

Do not substitute a count calculation for a byte budget. 100 messages might be 100 KiB or 10 GiB depending on payload size.

## 4. Instance and Cluster CPU Budgets

### 4.1. Requests and Allocatable Capacity

The Kubernetes scheduler places Pods based on resource requests compared against node allocatable capacity. Summed Pod requests, init container requests per scheduler rules, and Pod overhead affect placement eligibility.

At the cluster level:

\[
CPU_{\text{requests,total}} = \sum_{\text{all scheduled Pods}} CPU_{\text{request}}
\]

Total requests must fit within allocatable capacity after reserving room for kube/system daemons and background workloads.

### 4.2. Limits and Oversubscription

CPU limits can sum past physical/allocatable cores because CPU is time-shared. That does not mean every container can consume its full limit simultaneously.

If many Pods run CPU-bound work at once, aggregate demand exceeding node capacity triggers contention/throttling and drives up tail latency. Capacity plans must review total requests, total limits, and expected concurrency.

### 4.3. Fleet CPU Budget

For example, if each Pod has a 1.5 CPU limit and peak Pods is 15:

\[
CPU_{\text{limit,fleet}} = 1.5 \times 15 = 22.5\ CPU
\]

If the service runs 3 additional batch Pods, peak limit budget rises to 27 CPUs. This is the configured upper bound total, not guaranteed CPU usage.

### 4.4. N-1 Node Capacity

If a workload must survive losing one node, calculate remaining capacity:

\[
CPU_{\text{remaining}} = CPU_{\text{allocatable,total}} - CPU_{\text{lost node}}
\]

Size workload requests and safe CPU demand so remaining capacity suffices for required replicas. Anti-affinity and topology spread help distribute Pods, yet do not create extra CPU.

### 4.5. Multi-Layer Throttling

Pods can be capped by container cgroups, Pod parent cgroups, or node/system cgroups. Per-replica CPU requests and limits must be evaluated against node placement and cgroup metrics, not just a single container spec.

### 4.6. Per-Node Placement

Cluster-wide total CPU requests may fit within cluster allocatable capacity while a Pod stays Pending if requests cannot fit onto any individual node with remaining space. Check per node:

\[
CPU_{\text{requests,node}} =
\sum_{\text{Pods on node}} CPU_{\text{request}}
\]

This value must stay within allocatable after accounting for `DaemonSet`s and system reservations. The same applies to memory requests. Topology spread, anti-affinity, zone failures, and Pod size affect bin-packing; do not look solely at cluster-wide CPU/memory sums.

## 5. Memory Budgets: Heap, Native, and Container RSS

A JVM process has multiple memory regions:

- Java heap.
- Metaspace and class metadata.
- Code cache/JIT.
- Thread stacks.
- Direct buffers.
- JNI/native allocations.
- Memory-mapped files.
- TLS/network buffers and native libraries.
- Other cgroup memory accounting such as page cache depending on workload.

`Xmx` caps only the heap, not the entire process/container RSS.

### 5.1. Per-Instance Memory Budget

A container memory limit must cover:

\[
M_{\text{container}} \ge
M_{\text{heap}} +
M_{\text{nonheap}} +
M_{\text{native}} +
M_{\text{stacks}} +
M_{\text{buffers}} +
M_{\text{margin}}
\]

Components may overlap in metrics depending on measurement; the formula is a budgeting framework rather than a direct addition of overlapping accounting figures.

### 5.2. Fleet Memory Budget

If each Pod has a 1.8 GiB peak RSS budget and peak instances is 15:

\[
M_{\text{fleet}} \approx 1.8 \times 15 = 27\ GiB
\]

This excludes sidecars, terminating Pod overlap, batch jobs, and node/system overhead. The cluster must have enough allocatable memory for peak placement after subtracting daemon/system reserves.

### 5.3. Heap Should Not Equal Container Limit

If `Xmx` equals the full container memory limit, non-heap/native/thread stacks/direct buffers can push RSS past the limit and trigger OOM kills. Keep margin grounded in Native Memory Tracking, RSS, direct buffer pools, and soak tests.

### 5.4. Native/Direct Memory

Cap direct memory when workloads use heavy direct buffers and the JDK supports the option. Monitor NMT, `BufferPoolMXBean`, RSS, and cgroup memory. A Pod with low heap can still breach its memory limit via native allocations or memory mappings.

### 5.5. Shared Page Cache and Memory Accounting

Container memory accounting can include file cache and kernel memory depending on cgroup version/configuration. Do not sum RSS across all processes and compare directly against node memory when shared pages exist; use cgroup `memory.current`/working set and appropriate runtime metrics to avoid double counting.

### 5.6. Kubernetes Memory Requests and Limits

Memory requests govern scheduling, and memory limits set cgroup bounds that can trigger OOM kills when exceeded. Unlike CPU, memory is not time-sliced via throttling when exceeding limits.

At the node level, sum memory requests to check placement and allocatable capacity; simultaneously evaluate peak working set/RSS, page cache, and memory pressure. Total memory limits can oversubscribe a node, yet if many containers hit peak limits/usage together, the node can suffer memory pressure or OOM. Do not treat summed limits as guaranteed physical RAM.

## 6. Cluster-Wide Thread and Task Concurrency

### 6.1. Platform Threads

If each Pod runs 120 platform threads and peak is 15 Pods:

\[
T_{\text{fleet}} = 120 \times 15 = 1800\ threads
\]

This excludes sidecars, JVM internal threads, agents, native libraries, and batch workers. Thread stack reservation/commit and native thread resources must fit inside memory/PID budgets.

### 6.2. Virtual Threads

Virtual threads reduce thread creation costs for many blocking I/O workloads, yet do not make sockets, connections, heap, native handles, or remote concurrency infinite.

Thousands of virtual threads can wait inside one process. Bound actual concurrent operations hitting databases/HTTP dependencies using semaphores/bulkheads and cap pending work/bytes.

### 6.3. Worker Pools Multiply by Replicas

If each Pod creates a 32-worker executor, 15 Pods create 480 workers. If every worker calls the database, total concurrency can exceed pool/backend budgets.

As replicas scale, total worker concurrency scales as:

\[
C_{\text{fleet}} = C_{\text{per Pod}} \times N_{\text{peak}}
\]

Size per-Pod worker counts from global capacity or enforce a shared quota.

### 6.4. JVM Internal Threads

GC, JIT, `ForkJoinPool`, schedulers, monitoring agents, and frameworks all spawn their own threads. Do not treat business worker count as total thread count. Measure actual thread counts and reserve headroom for internal threads.

## 7. File Descriptor and Socket Budgets

File descriptors are per-process resources. Every socket, file, pipe, event descriptor, and certain other resources can consume descriptors.

### 7.1. Per-Process Limits

Check:

- `RLIMIT_NOFILE` soft/hard.
- Open FD count.
- Connection pool and socket counts.
- Files/temp files and log files.
- Socket accept queues and outbound connections.

If a process has a 4096 FD limit, do not design connection pools to consume every single FD. Keep reserves for logs, files, monitoring, DNS, health checks, and spikes.

### 7.2. Fleet FD and Socket Counts

If each Pod holds 300 outbound sockets and peak is 15 Pods, total outbound sockets can reach 4500. That load hits remote services, load balancers, NATs, and conntrack tables.

Per-process FD limits do not protect NAT gateways or remote servers from total fleet socket volume.

### 7.3. Ephemeral Ports and `TIME_WAIT`

Many short-lived outbound connections can exhaust ephemeral ports or pile up `TIME_WAIT`. Use connection reuse/pooling where appropriate, set sensible timeouts/lifetimes, and track connection churn.

Do not count only `ESTABLISHED` sockets; inspect `SYN-SENT`, `CLOSE-WAIT`, `TIME_WAIT`, and conntrack/NAT capacity.

### 7.4. Connection Churn During Scaling

Scaling out many new Pods at once can open hundreds of connections simultaneously. If every Pod boots and opens its pool straight to max size, the backend gets hit by a connection storm.

Use sensible lazy/minimum pool sizes, bounded warm-ups, connection creation rate limits, and batched rollouts. Configure max lifetime/idle timeouts with jitter so all connections do not expire at once.

## 8. Database and HTTP Connection Pools

### 8.1. Total Pool Formula

With pool size \(P_i\) per Pod:

\[
P_{\text{fleet}} = P_i \times N_{\text{peak}}
\]

If multiple pool types exist:

\[
P_{\text{total}} = \sum_j P_{j,\text{per Pod}} \times N_{j,\text{peak}}
\]

Sum API Pods, worker Pods, migration jobs, and any other services sharing the database.

### 8.2. Database Budget Example

Suppose a database has a max of 240 connections:

- Reserve 40 for admin/monitoring/replication.
- Reserve 20 for other workloads.
- Safe budget for this service is 180.
- HPA `maxReplicas` is 12.
- Rollout `maxSurge` is 3.
- Up to 3 old Pods may be terminating during drain.

Peak instance estimate:

\[
N_{\text{peak}} = 12 + 3 + 3 = 18
\]

If each Pod opens an 8-connection pool:

\[
P_{\text{fleet}} = 18 \times 8 = 144
\]

The service retains 36 connections of headroom inside its safe budget. Raising the pool to 12 would yield 216 and breach the 180 safe budget even though the database hard max is 240.

This example illustrates the math; actual terminating Pod counts depend on rollout/drain policies.

### 8.3. Pool Size Is Not Throughput

Enlarging a connection pool can increase concurrent queries, yet databases have CPU, I/O, lock, memory, and worker limits. Once a database saturates, a larger pool only increases active queries, queueing, and contention.

Size pools to database throughput capacity and connection hold time, not to the number of threads you can spawn.

### 8.4. HTTP Client Pools

HTTP pools must account for:

- Max connections per route/host.
- Max total connections.
- HTTP/1.1 keep-alive vs. HTTP/2 multiplexing.
- Concurrent streams and server limits.
- Idle/lifetime eviction.
- Retries and connection churn.

With HTTP/2, TCP connection count does not equal concurrent requests; stream limits and server concurrency must also be budgeted.

### 8.5. Shared Dependency Caps

A database or remote API may be called by multiple services. Total budget must cover all callers:

\[
C_{\text{dependency}} =
\sum_{\text{services}} C_{\text{service peak}}
\]

Without a global coordinator, partition quotas across services/tenants with explicit reserves. One service scaling out must not consume the entire shared capacity.

## 9. Buffers, Queues, and Pending Bytes

### 9.1. Queue Counts Multiply by Replicas

If each Pod has a queue capacity of 500 tasks and peak is 18 Pods:

\[
Q_{\text{fleet}} = 500 \times 18 = 9000\ pending\ tasks
\]

Per-Pod queues are bounded, yet fleet-wide pending work can still be huge. Queue capacities must align with fleet-wide deadlines and downstream service rates.

### 9.2. Byte Budgets

If each pending task holds an average of 256 KiB, 9000 tasks retain roughly 2.2 GiB of payload before object overhead and buffer copies. Use p95/p99/hard maximum payload sizes for conservative budgeting.

### 9.3. Streaming and Backpressure

For streaming, bound:

- Open streams.
- Pending chunks per stream.
- Total pending bytes.
- Retained direct/native buffers.
- Timeout and cancellation lifecycles.

Do not bound only request/stream counts. A single stream can accumulate many chunks and buffers if consumers slow down.

### 9.4. Broker Prefetch and Consumer Fleets

If each consumer prefetches \(P\) and peak consumers is \(N_c\):

\[
N_{\text{unacked,fleet}} \le P \times N_c
\]

This bounds message count, not bytes. Add message payload budgets and client dispatch buffers. Count consumers across all Pods and replicas.

### 9.5. Caches and In-Flight Load

Local cache memory multiplies by replicas when every Pod holds its own cache. Distributed caches centralize memory yet add network/connection demand. Local single-flight coalesces only within one process; scaling out can trigger one loader per replica for the same key.

If the backend cannot tolerate one loader per replica, use distributed coordination or a global load cap.

## 10. Per-Instance Quotas and Global Quotas

Three common patterns keep total concurrency/rate within dependency budgets.

### 10.1. Static Quota Partitioning

If the global concurrency budget is 120 and peak instance count is 15 (after HPA max, rollout surge, and terminating overlap), assign 8 permits per instance:

\[
C_{\text{per instance}} = \left\lfloor \frac{C_{\text{global}}}{N_{\text{peak}}} \right\rfloor
\]

Any remainder from floor division is kept as reserve or issued by a coordinator under separate policy; do not add the remainder to every instance.

Pros:

- No central call needed per operation.
- Predictable aggregate cap.
- New Pods never receive more than their allotted share.

Cons:

- With only 4 Pods running, only 32/120 permits are usable unless quotas are rebalanced.
- A busy Pod can exhaust permits while another Pod sits idle.
- Changing HPA max, `maxSurge`, or terminating overlap requires synchronized quota updates.

This is simple and safe when dependencies have hard caps, though it can underutilize capacity.

### 10.2. Distributed Semaphores

Distributed semaphores issue permits from a shared pool across all replicas. Each operation acquires a permit before calling the dependency and releases it only after the operation genuinely finishes.

Handle:

- Acquire timeout/deadline.
- Lease expiration.
- Process crashes and permit recovery.
- Double releases or releases from wrong owners.
- Network partitions.
- Permit fencing/owner tokens.
- Central store outages.

Never hold permits indefinitely if a process dies. When using leases, an old operation might still run after lease expiry; lease expiry alone does not stop that operation. Immediately reissuing the permit can temporarily push actual concurrency above the hard cap. Use deadlines/cancellation to halt old operations, plus fencing tokens or idempotency on the dependency if stale holders can cause side effects. Fencing protects downstream resources only when the receiver validates tokens.

### 10.3. Batched Quota Leases

Instead of calling a central coordinator per request, each Pod leases a batch of permits for a time window. For example, the coordinator grants 20 tokens to Pod A on a 5-second lease.

Pros:

- Fewer network round trips.
- Suitable for high-throughput admission.
- The coordinator tracks total granted tokens.

Cons:

- Unused tokens may sit idle on quiet Pods.
- Dead Pods hold quota until leases expire.
- Poorly designed lease renewals and expiries cause overshoots.

The coordinator must ensure total unexpired leases never exceed the global budget. Once a lease expires, the Pod must stop using old tokens. Use fencing/generations to prevent stale leases from being reused.

### 10.4. Central Rate Limiters

Global rate limiting can use atomic token buckets or centralized quota services. Specify:

- Global refill rate and burst capacity.
- Tenant/service partitions.
- Behavior when the limiter is unreachable.
- Timeouts and local fallbacks.
- Consistency guarantees and acceptable overshoot.

Fail-open preserves availability yet risks breaching backend caps. Fail-closed protects dependencies yet can reject valid traffic during limiter outages. Choose based on risk and maintain an emergency local budget.

If each Pod runs a local token bucket with burst capacity \(B\) and refill rate \(r\), the fleet permits roughly \(B \times N_{\text{peak}}\) burst and \(r \times N_{\text{peak}}\) total refill. Local rate limits thus multiply automatically with replicas. To hold global rate constant, divide burst/refill by peak instance count or use a centralized limiter/quota lease.

### 10.5. Shared Proxies/Pools

Centralized connection pools or database proxies can consolidate many client pools into one aggregate control point. However, proxies introduce their own capacity, file descriptor, memory, and failure-domain limits. Per-client caps and monitoring remain necessary.

## 11. Allocating Budgets by Node and Zone

A global budget may look valid in aggregate yet fail Pod placement due to topology or shortage in a single zone.

### 11.1. Node Allocatable Capacity

Node capacity must subtract:

- Kube/system reserved.
- `DaemonSet`s.
- Monitoring/logging agents.
- OS/kernel needs.
- Other workloads.

Compute requests for scheduler placement; use observed peaks and limits to assess actual resource pressure.

### 11.2. Topology Spread and Anti-Affinity

Spreading replicas across nodes/zones lowers single-node failure risk. Yet if a zone drops out, surviving replicas absorb higher traffic and CPU/connection/memory demand in remaining zones climbs.

Verify N-1 node and N-1 zone survivability:

\[
C_{\text{remaining}} \ge C_{\text{required after failure}}
\]

Do not check cluster totals only when all zones are healthy.

### 11.3. Per-Zone Dependency Budgets

If each zone has its own connection quota or regional endpoint, budget per zone. Traffic failover can concentrate load into one zone and breach zonal quotas even when cluster-wide totals stay under budget.

### 11.4. Locality and Cross-Zone Traffic

Scale-out or failover can raise cross-zone network traffic, latency, and egress costs. Measure sockets/connections per zone, not just cluster totals.

## 12. Autoscaling and Resource Budgets

Autoscaling changes instance counts dynamically; local pool/thread/queue settings must remain compatible with changing replica counts.

### 12.1. HPA `maxReplicas` Is Part of the Capacity Contract

Choose HPA `maxReplicas` based on:

- Node allocatable capacity and scheduling headroom.
- Global DB/HTTP connection budgets.
- Fleet-wide memory/CPU.
- Remote API quotas.
- Cache and broker capacity.
- Rollout surge and terminating overlap.

If HPA can scale to 30 Pods while the database budget holds only 120 connections, a per-Pod pool size of 10 breaches the cap.

### 12.2. Scale-Out Storms

When many Pods start simultaneously:

- JVM warm-up and JIT consume CPU.
- Class loading and cache warm-up consume memory/network.
- Pools open connections en masse.
- Consumers start prefetching messages.
- Health checks and registration generate request bursts.

Use startup jitter, bounded warm-up, lazy pool initialization, and rate-limited connection creation.

### 12.3. Scale-In and Graceful Draining

During scale-in:

- Stop accepting new requests/messages.
- Drain active workers and in-flight operations.
- Release distributed permits.
- Close connections/sockets/files.
- Cancel or hand off tasks per policy.
- Wait within a sufficient termination grace period.

If a Pod is killed before releasing permits, lease timeouts must recover the quota. Otherwise, global semaphores leak permits.

### 12.4. HPA Signals Should Not Be CPU Alone

Low CPU utilization does not prove dependencies have capacity. A service can be bottlenecked on a DB pool or remote API. Custom metrics like queue depth, pending requests, latency, and in-flight operations can reflect pressure better.

Scale-out helps only when the bottleneck parallelizes across replicas. If the database is already saturated, adding replicas raises total connections and query concurrency, making things worse.

## 13. Rolling Updates, Canary, and Blue-Green

### 13.1. Rolling Updates

Include `maxSurge` and terminating overlap in peak process counts. Ensure nodes and shared dependencies retain headroom while new Pods warm up and old Pods drain.

### 13.2. Canary

Canary adds new replicas that multiply pools/caches/buffers. Carve out quota for the canary rather than letting it open full-sized pools unchecked.

### 13.3. Blue-Green

In blue-green, two fleets can run concurrently. Account for:

- Memory and CPU of both fleets.
- Database/HTTP connections of both fleets.
- Cache warm-ups and duplicate background jobs.
- Broker consumers and prefetch.
- Logging/tracing volume.

If the budget cannot cover both fleets at full size, shift traffic in stages or scale down the new fleet's capacity before opening traffic.

### 13.4. Migrations and Scheduled Tasks

Avoid letting both old and new fleets run migrations or scheduled jobs simultaneously. Use leader election, distributed locks, or singleton jobs with fencing. Distributed locks require lease/owner semantics and idempotent operations.

## 14. Multi-Tenancy and Quota Fairness

Global limits protect dependencies, yet a single tenant can consume the entire quota. Combine:

- Per-tenant request rates.
- Per-tenant concurrency.
- Reserved capacity for critical workloads.
- Weighted fair queues.
- Per-tenant byte budgets.
- Separate quotas for batch/export jobs.

Tenant quotas must aggregate across replicas. A local limit of 10 per Pod does not restrict a tenant to 10 fleet-wide operations.

### 14.1. Cardinality and Quota State

Do not create unbounded limiter state for arbitrary user/tenant IDs. Use TTL/eviction, bounded key counts, or quota stores with explicit capacity.

### 14.2. Fairness Under Scaling

When replicas scale up, tenant quotas must not multiply automatically if the quota contract is global. Tenant budgets must stay constant across scale-outs and failovers.

## 15. Worked Example: Budgeting a Service

Suppose a service has:

- HPA min 4, max 12 replicas.
- Deployment `maxSurge` 3.
- Terminating overlap of 2 Pods during rollouts.
- Per-Pod heap budget 1.5 GiB.
- Per-Pod database pool 8 connections.
- Per-Pod HTTP client 30 connections.
- Per-Pod 64 platform worker threads.
- Per-Pod queue capacity 100 tasks, average retained payload 128 KiB.

### 15.1. Peak Instance Estimate

\[
N_{\text{peak}} = 12 + 3 + 2 = 17
\]

### 15.2. Database Connections

\[
DB_{\text{fleet}} = 17 \times 8 = 136
\]

If the service is allocated 150 connections, 14 connections of headroom remain. If batch jobs use another 20 connections, the configuration breaches the service budget. Shrink pools, carve out separate quotas, or recalculate peak.

### 15.3. HTTP Connections

\[
HTTP_{\text{fleet}} = 17 \times 30 = 510
\]

If the remote API allows 400 concurrent connections, a per-Pod pool of 30 fails during rollout peaks. Lower the per-Pod cap, enforce a global concurrency limit, or use quota leases.

### 15.4. Platform Threads

\[
Threads_{\text{fleet}} = 17 \times 64 = 1088
\]

Excludes JVM internal threads, sidecars, monitoring agents, and batch workers. Check node PID budgets and native stack memory.

### 15.5. Heap

\[
Heap_{\text{fleet}} = 17 \times 1.5 = 25.5\ GiB
\]

This is only the heap budget. Container RSS must add non-heap/native/direct memory, thread stacks, sidecars, and system overhead.

### 15.6. Queue Payload

Each Pod holds at most:

\[
100 \times 128\ KiB = 12.5\ MiB
\]

Fleet:

\[
17 \times 12.5 = 212.5\ MiB
\]

If p99 payload exceeds 128 KiB or tasks hold multiple object/buffer copies, actual budgets must be higher. Use hard maxes or weighted byte semaphores.

### 15.7. Decision

The HTTP connection budget is the clearest breach. Do not assume the remote quota can simply be raised; first shrink the per-Pod pool or enforce a global 400-concurrency cap with reserves for health/admin. Then run HPA max + rollout tests to verify connections, queues, and latency.

This is a hypothetical example. Replace numbers with hard caps, peak traffic, and measured retained bytes from the real environment.

## 16. Observability for Fleet-Wide Budgets

Metrics must exist at both per-instance and aggregate levels:

| Resource | Per-instance metric | Fleet/cluster metric |
|---|---|---|
| CPU | Usage, throttling, request/limit | Total usage, requests, limits, node pressure |
| Memory | Heap, RSS, direct/native | Sum RSS/working set, node allocatable/headroom |
| Threads | JVM thread count, pool active | Sum platform threads, PID usage |
| File descriptors | Open FDs, process limit | Sum FDs, node/system FD pressure |
| Sockets | `ESTABLISHED`, `TIME_WAIT`, churn | Total outbound connections, conntrack/NAT |
| DB pool | Active/idle/pending | Total connections across all callers |
| HTTP pool | Per-route/total active | Total remote concurrency across fleet |
| Queue | Depth, wait, pending bytes | Sum queued tasks/bytes, oldest age |
| Broker | Unacked, prefetch, consumers | Total unacked and consumers |
| Cache | Local cache weight, in-flight keys | Sum local cache memory and loader concurrency |

### 16.1. Measuring Max and Coincident Peaks

Summing individual maximums can be overly conservative if peaks never coincide; use coincident peaks to understand real behavior. However, hard capacity caps must still hold safe for scenarios permitted to coincide such as rollouts or failovers.

Record:

- Current aggregate.
- Window peak.
- Configured upper bound.
- Safe budget.
- Remaining headroom.

### 16.2. Alerting on Budget Utilization

Alert when:

\[
U = \frac{R_{\text{observed}}}{R_{\text{safe budget}}}
\]

Approaching 1 means little headroom remains. Choose alert thresholds based on scaling/mitigation time and workload volatility. Do not apply a single generic threshold to every resource.

### 16.3. Cardinality and Aggregation

Avoid metric labels by Pod UID/request ID unless necessary. Aggregate by service, zone, tenant tier, and dependency. Keep per-Pod drill-downs via dashboards or traces during investigations.

## 17. Testing Scale and Failure Scenarios

Load testing a single Pod does not prove the fleet-wide budget holds. Test:

- HPA scaling from min to max replicas.
- Rolling updates at HPA `maxReplicas`.
- Terminating Pods holding connections during grace periods.
- Blue-green fleet overlap.
- Losing a node and rescheduling Pods.
- Losing a zone and failing over traffic.
- Database failover/reconnect storms.
- Sudden drops in remote API rate limits.
- Batch jobs overlapping peak API traffic.
- Pods crashing while holding distributed permits/leases.
- Autoscaler scale-in while workers are processing.
- Simultaneous cache cold starts across many replicas.
- Broker redelivery when the consumer fleet restarts.

Measure aggregate resource and dependency metrics throughout tests, not just per-Pod figures.

### 17.1. Testing Global Quota Recovery

Simulate a Pod dying while holding a permit:

1. Pod acquires permit.
2. Pod is killed before release.
3. Lease expires or coordinator detects owner loss.
4. Permit returns to the pool.
5. New Pod can acquire while total active operations remain within the cap.

If old operations can continue after lease expiry, use fencing/idempotency so two owners never produce conflicting side effects.

### 17.2. Testing Scale-Down

Scale-in must not leak permits, connections, or byte reservations. Check grace periods, cancellation, and coordinator state after Pods vanish.

## 18. Common Mistakes

- **Bounding only per Pod:** total resources multiply by replicas.
- **Using current replica count:** ignoring HPA max and surge.
- **Ignoring terminating Pods:** old processes still hold resources during drain.
- **Ignoring blue-green:** two fleets open pools/caches/consumers together.
- **Setting pool size equal to entire DB capacity:** leaves no room for other services and admin.
- **Raising HPA max without calculating connections:** scale-out overloads the DB.
- **Estimating heap solely from `Xmx`:** ignoring native/direct/stacks/RSS.
- **Counting only thread counts:** ignoring platform vs. virtual and JVM internal threads.
- **Treating per-process FD limits as global socket caps:** NAT/remote services can still be overwhelmed.
- **Bounding queues per Pod while aggregate queues grow huge:** fleet retains thousands of pending tasks.
- **Treating local rate limiters as global:** every replica gets its own quota and totals multiply with replicas.
- **Distributed semaphores without leases/fencing:** permit leaks or stale owners.
- **Fail-open when coordinators fail:** breaches shared dependency caps.
- **Scaling out to fix dependency saturation:** increases total callers.
- **Skipping N-1/zone headroom:** failures overload remaining fleets.
- **Skipping rollout tests:** peak resources exceed steady state.
- **Skipping aggregate metrics:** per-Pod dashboards look green while fleet/dependencies are red.

## 19. Budgeting and Allocation Procedure

**1. Inventory resources.** CPU, heap/RSS/native, threads, FDs, sockets, connections, queues, buffers, and downstream quotas.

**2. Identify workload owners.** Deployments, workers, `CronJob`s, sidecars, migrations, and other services sharing dependencies.

**3. Compute peak instance count.** HPA max, `maxSurge`, terminating overlap, blue-green, and failure replacements.

**4. Determine hard capacity.** Node allocatable, DB max connections, remote API quotas, broker capacity, PID/FD/NAT limits.

**5. Subtract reserves.** System/admin, other tenants, N-1/zone failures, rollouts, and recovery.

**6. Calculate fleet demand.** Multiply per-instance caps by peak instance count and add fixed/background resources.

**7. Allocate local/global quotas.** Static partitioning, distributed semaphores, quota leases, or shared proxies.

**8. Define lifecycles.** Acquire, renew, release, cancellation, lease expiry, shutdown, and fencing.

**9. Test scale/failures.** HPA max, rollouts, node/zone loss, backend failovers, and batch overlaps.

**10. Monitor aggregates.** Compare observed peaks, configured bounds, safe budgets, and headroom.

**11. Update when scale policies change.** Any change to HPA max, `maxSurge`, replica counts, or dependency quotas requires a capacity review.

## 20. Operational Checklist

- [ ] Per-instance and fleet-wide budgets are documented separately.
- [ ] HPA `maxReplicas` is used in calculations.
- [ ] Rolling `maxSurge` and terminating overlap are included.
- [ ] Blue-green/canary and batch jobs are included in peak models.
- [ ] CPU requests/limits and node allocatable capacity are checked.
- [ ] Heap, native, direct memory, stacks, and container RSS are budgeted.
- [ ] Platform/virtual threads and JVM internal threads are distinguished.
- [ ] File descriptors, sockets, ephemeral ports, and conntrack have headroom.
- [ ] DB/HTTP pools are multiplied by peak replicas and summed across all callers.
- [ ] Queue counts, pending bytes, and broker unacked messages are calculated fleet-wide.
- [ ] Shared dependencies keep reserves for admin and other workloads.
- [ ] N-1 node/zone capacity is verified.
- [ ] Global quotas do not automatically multiply with replicas.
- [ ] Distributed permits/leases have timeouts, owners, and recovery semantics.
- [ ] Scale-out/rollouts enforce warm-up and connection creation rate limits.
- [ ] Scale-in drains and releases resources per lifecycle.
- [ ] Dashboards expose both per-instance and aggregate metrics.
- [ ] HPA max, rollouts, failovers, crashes, and recovery have been tested.
- [ ] Headroom and review processes exist when configs/capacities change.

Per-instance limits control a single process; shared budgets control the total resources an entire fleet can claim. To scale safely, compute peak instance counts including HPA max, surge, and terminating overlap, multiply pools/threads/queues/memory per instance, add background workloads, and subtract cluster and shared dependency reserves. Global quotas, quota leases, or static partitioning keep total concurrency/rates within hard budgets; aggregate metrics and scale/failure tests confirm bounds still hold when replica counts change.
