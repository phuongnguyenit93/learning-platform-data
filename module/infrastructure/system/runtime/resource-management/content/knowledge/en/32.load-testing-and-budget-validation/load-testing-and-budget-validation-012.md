# Determining Per-Instance Capacity and Shared Downstream Budgets

A service's capacity is constrained simultaneously by each instance's processing capability and the budgets of dependencies shared across the entire fleet. A single Pod may respond fast, have spare room in its local connection pool, and show unsaturated CPU—yet when many replicas call a database or remote API together, total connections, request rate, or concurrency can breach the backend's hard limits.

Capacity planning therefore requires two distinct calculations:

- **Per-instance capacity:** how much goodput one replica can sustain while meeting SLOs and retaining headroom.
- **Fleet and downstream capacity:** at peak replica count, how much load the entire service can emit without exceeding shared budgets of databases, HTTP services, brokers, caches, or other systems.

Both calculations must be combined before choosing HPA `maxReplicas`, pool sizes, concurrency limits, and rate limits. Measuring only a single Pod and multiplying by replica count can generate load far beyond downstream limits. Looking solely at backend quotas can overlook per-Pod CPU, memory, or queues.

Within **RUNTIME_RESOURCE_MANAGEMENT**, this lesson links load testing with CPU, heap/off-heap, thread, file descriptor, socket, connection pool, and buffer budgets. Learners will compute safe per-replica capacity, convert request fan-out into downstream load, allocate global quotas, and validate configurations through fleet-scale testing.

## Learning Objectives

After this lesson, learners can:

- Distinguish per-instance capacity, fleet capacity, and downstream capacity.
- Define sustainable capacity using goodput, latency, error rate, and headroom.
- Measure single-replica capacity with a representative workload.
- Compute peak instance count across HPA, rollout surge, terminating overlap, and blue-green deployments.
- Sum CPU, memory, thread, socket, connection, and queue budgets across the entire fleet.
- Model downstream fan-out and average per-request cost.
- Apply Little's Law to convert request rates into concurrency.
- Distinguish downstream limits by request rate, concurrency, connections, and byte throughput.
- Compute maximum service request rate across multiple downstream budgets.
- Choose among static per-instance quotas, global rate limiters, distributed semaphores, and quota leases.
- Keep quotas stable as replica counts change.
- Test autoscaling, rollouts, failover, and recovery with shared dependencies.
- Monitor headroom using per-instance and aggregate metrics.

## 1. Three Capacity Layers to Calculate

### 1.1. Per-Instance Capacity

Per-instance capacity is the highest load a single replica can sustain over the measurement window while:

- Goodput meets target.
- p95/p99 latency stays within SLO.
- Error and timeout rates stay within thresholds.
- CPU, heap, native memory, and container RSS retain headroom.
- Threads, queues, sockets, and connection pools do not saturate.
- No continuous queue growth or resource leaks occur.

Never treat instantaneous peak throughput as capacity. When goodput begins plateauing while latency and queues spike, the instance has already crossed the saturation knee.

### 1.2. Fleet Capacity

If each instance has sustainable capacity `C_instance` and `N_serving` instances can concurrently receive new load:

\[
C_{\text{fleet,local}} = N_{\text{serving}} \times C_{\text{instance}}
\]

This is aggregate capacity based on local limits. It assumes replicas handle comparable workloads and no shared dependency imposes a lower cap.

### 1.3. Shared Downstream Capacity

One service request may call one or more dependencies. If each request issues an average of `f` calls to dependency `j`, total downstream request rate is:

\[
\lambda_j = \lambda_{\text{service}} \times f_j
\]

If the dependency allows only `R_j` calls/second:

\[
\lambda_{\text{service}} \le \frac{R_j}{f_j}
\]

If the dependency has a concurrency budget `K_j` and each call holds the resource for an average of `W_j` seconds:

\[
L_j = \lambda_{\text{service}} \times f_j \times W_j
\]

By Little's Law, to stay within the concurrency budget:

\[
\lambda_{\text{service}} \le \frac{K_j}{f_j \times W_j}
\]

Ultimate service capacity is bounded by the lowest limit among local fleet capacity and all downstream budgets.

## 2. Defining Sustainable Capacity Relative to SLOs

### 2.1. Goodput Instead of Raw Throughput

Separate these quantities:

- Offered load: rate the load generator attempts to emit.
- Accepted rate: rate the service admits requests.
- Completed throughput: rate requests terminate.
- Goodput: rate operations complete successfully and fulfill business contracts.
- Rejected rate: rate requests are rejected by admission/rate/concurrency limits.

If a service returns HTTP 503 quickly, raw throughput can appear high while goodput is low. Never count error responses as useful capacity.

### 2.2. SLOs and Acceptance Conditions

Capacity tests must predefine:

| Metric | Question |
|---|---|
| Goodput | Are enough successful operations completing per second? |
| p95/p99 latency | Is tail latency still within SLO? |
| Error/timeout rate | Are error rates within thresholds? |
| Queue wait | Does waiting delay requests past deadlines? |
| CPU throttling | Is the container losing execution time to quotas? |
| Heap/GC/native | Are memory and GC stable? |
| Dependency wait | Are pool acquire or remote latencies climbing? |
| Rejections | Does admission control reject promptly when needed? |

Illustrative SLO example: p99 under 400 ms, error rate under 0.5%, and database acquire wait p95 under 30 ms. Actual figures must come from service commitments.

### 2.3. Representative Workload

Specify the workload mix before measuring:

- Proportions of each endpoint and operation.
- Read/write and CPU-bound/I/O-bound ratios.
- Payload sizes p50/p95/p99 and maximum.
- Database/HTTP/broker calls per request.
- Parallel vs. sequential fan-out.
- Cache hit/miss, hot keys, and tenant distributions.
- Background jobs, scheduled tasks, and message consumers.
- Bursts, think time, and session journeys.

A workload hitting only one cache-hit endpoint does not represent requests that query databases, invoke multiple remote services, and hold response streams.

### 2.4. Measuring Single-Replica Capacity

Run tests at a fixed replica count and step offered load upward. Hold each step long enough for latency, queues, and resources to stabilize.

Record:

- Goodput and offered rate.
- p50/p95/p99 latency.
- CPU usage, throttled periods/time, and CPU profiles.
- Post-GC heap, allocation rate, direct memory, and RSS.
- Thread counts, active workers, and queue depth.
- FDs, socket states, and connection pool wait.
- Downstream request rate, latency, and concurrency.

Per-instance capacity is the highest load that still satisfies all SLOs with headroom. If queues climb continuously or dependency waits surge, that is not a sustainable operating point.

### 2.5. Instance Headroom

Do not place operational limits right at the saturation knee. Headroom should reflect bursts, payload variance, GC, CPU throttling, noisy neighbors, and autoscaling lag.

One representation:

\[
C_{\text{instance,safe}} =
C_{\text{instance,measured}} \times (1-h)
\]

Where `h` is the headroom fraction derived from operational data. No single percentage suits every workload.

## 3. Calculating Peak Instance Count

Downstream budgets must use the maximum number of coexisting instances, not just currently Ready Pods at measurement time.

### 3.1. HPA `maxReplicas`

HPA can scale from normal counts up to `maxReplicas`. Use `maxReplicas` as the basis for peak fleet capacity. If a service has HPA max 12, the capacity plan must account for at least 12 active replicas under autoscaling policy.

### 3.2. Rolling Updates and `maxSurge`

Rolling Deployment updates can spin up new Pods before old Pods terminate. With desired replicas `N` and `maxSurge` `S`:

\[
N_{\text{rollout}} \approx N + S
\]

If `maxSurge` is configured as a percentage, Kubernetes rounds up per Deployment rules. For example, 25% of 12 replicas equals a maximum surge of 3 Pods.

### 3.3. Terminating Overlap

Terminating Pods can continue holding processes, connections, workers, and memory while draining. They may stop receiving new traffic while resources remain unreleased.

A conservative capacity model:

\[
N_{\text{peak}} =
N_{\text{HPA max}} +
N_{\text{surge}} +
N_{\text{terminating overlap}}
\]

This is a budgeting model. Actual terminating Pod counts depend on rollouts, termination grace periods, controllers, and drain speeds; measure real lifecycles rather than treating the formula as a hard controller limit.

### 3.4. Blue-Green and Canary

Blue-green deployments can keep both old and new fleets running simultaneously. Peak process count can nearly double normal replica counts. Canaries also add extra connection pools, caches, and background work.

Account separately for:

- Old replicas still serving traffic.
- New replicas warming up.
- Surge and terminating Pods.
- Sidecars, workers, and migration jobs.
- Consumers or scheduled tasks potentially running in both fleets.

### 3.5. Batch and Scheduled Jobs

CronJobs, consumer workers, exports, and maintenance jobs can share database/API quotas with the request path. Include all callers in the same capacity model.

If jobs are guaranteed not to overlap peak API traffic via schedulers/locks, document and test that guarantee. Never rely on an assumption that schedules usually do not overlap.

## 4. Local Capacity and Per-Instance Resource Budgets

### 4.1. CPU

Measure CPU usage in cores, quota/throttling, and CPU time per operation. Kubernetes requests/limits govern scheduling and CPU time; they do not directly translate to service request rates.

If CPU is the bottleneck, base per-instance capacity on CPU profiles, container quotas, runnable threads, and latency. If CPU is low while pool wait is high, raising CPU limits usually will not raise capacity.

### 4.2. Heap, Native, and Container Memory

A JVM process uses heap, Metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, and memory mappings. `Xmx` is not total container memory.

Capacity tests must inspect:

- Post-GC heap and allocation rate.
- Direct/mapped buffer pools.
- NMT categories if enabled.
- RSS and cgroup memory.
- OOM/reclaim behavior.

Adding replicas multiplies memory footprint. Total fleet memory must include sidecars and terminating overlap.

### 4.3. Threads and Executors

If each Pod has `T` worker threads and peak count is `N_peak`:

\[
T_{\text{fleet}} = T_{\text{per instance}} \times N_{\text{peak}}
\]

Add JVM internal threads, monitoring agents, and sidecars. Virtual threads do not eliminate downstream, socket, connection, or pending-byte limits.

### 4.4. File Descriptors and Sockets

FD limits typically apply per process. However, fleet-wide socket totals affect remote servers, NAT, conntrack, and ephemeral ports.

Measure:

- Open FDs and `RLIMIT_NOFILE`.
- `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`, and connection churn.
- Connection creation rates.
- Socket queues and remote endpoints.

Never mistake per-process FD limits for global socket budgets.

### 4.5. Queues and Pending Bytes

If each Pod has queue capacity `Q` and `N_peak` replicas:

\[
Q_{\text{fleet}} = Q \times N_{\text{peak}}
\]

Count-only queues are insufficient when payload sizes vary. Compute total pending bytes and queue wait durations. Queues do not increase service rates; they only absorb brief bursts.

### 4.6. Local Connection Pools

Per-Pod pool size multiplies by replica count. If each Pod has `P` connections:

\[
P_{\text{fleet}} = P \times N_{\text{peak}}
\]

Include API Pods, worker Pods, batch jobs, and other services sharing the backend.

## 5. Modeling Downstream Fan-Out

### 5.1. Calls per Request

A single service request may:

- Query the database once or multiple times.
- Call several HTTP dependencies.
- Publish messages.
- Read cache and fall back to the database.
- Call downstream services in parallel or sequentially.

For dependency `j`, `f_j` is the average number of calls to that dependency per service request. If only a subset of requests calls the dependency, use the weighted average across the workload mix.

For example, if 40% of requests call the fraud API once and 60% do not:

\[
f_{\text{fraud}} = 0.4 \times 1 + 0.6 \times 0 = 0.4
\]

If 20% of requests query the database twice and 80% query once:

\[
f_{\text{DB}} = 0.2 \times 2 + 0.8 \times 1 = 1.2
\]

Do not rely solely on average fan-out if specific tenants/endpoints exhibit much larger fan-out; compute per class or peak scenarios.

### 5.2. Parallel vs. Sequential Fan-Out

Parallel fan-out lowers request latency while raising simultaneous concurrency at dependencies. Sequential fan-out holds the caller longer without necessarily launching many downstream operations concurrently.

When computing concurrency, use actual resource hold time at the downstream and concurrent operation counts—not just end-to-end request latency.

### 5.3. Weighted Operation Cost

Not all calls cost the same. A heavy query, export, or search can consume far more CPU/connection time than a small lookup.

Convert into cost units:

\[
Cost_{\text{request}} = \sum_j f_j \times w_j
\]

Where `w_j` is a weight grounded in measured resources such as connection-seconds, CPU-seconds, bytes, or quota units. Choose explainable weights calibrated with real data.

### 5.4. Retries and Hedged Requests

Retries, hedges, and speculative requests raise downstream call counts above initial logical fan-out. If each request retries up to `r` times, worst-case call counts can multiply severalfold; actual impact depends on retry policies and failures.

Include:

- Retry attempt rates.
- Timeouts and retry overlap.
- Hedged requests still executing after one response wins.
- Whether cancellation genuinely halts losing operations.

Retry budgets must fit inside downstream budgets rather than being tacked on outside the model.

## 6. Little's Law: Converting Rate to Concurrency

Little's Law:

\[
L = \lambda W
\]

Where:

- `L` is average operations inside the system.
- `λ` is steady throughput, in operations/second.
- `W` is average residence time in the system, in seconds.

With service request rate `λ_service` and dependency fan-out `f_j`:

\[
L_j = \lambda_{\text{service}} \times f_j \times W_j
\]

`W_j` is the average duration a call holds resources at dependency `j`. If calls wait on pool acquisition before holding a connection, separate pool wait from connection hold time.

### 6.1. Example

A service receives 500 requests/second. Each request calls the database an average of 1.2 times. A database call holds a connection for an average of 40 ms:

\[
L_{\text{DB}} = 500 \times 1.2 \times 0.040 = 24
\]

Under steady-state assumptions, roughly 24 database operations hold connections on average. This is an average value, not a recommended pool size. Account for tail latency, bursts, transaction overlap, and headroom.

### 6.2. Computing Rate from a Concurrency Cap

If the database concurrency budget allocated to the service is 120, `f_DB` is 1.2, and `W_DB` is 40 ms:

\[
\lambda_{\text{service}} \le
\frac{120}{1.2 \times 0.040}
= 2500\ requests/s
\]

This is solely the concurrency-derived bound. The database may have a lower RPS, CPU, or I/O cap.

### 6.3. Never Substitute p99 for Mean `W` in Little's Law

Little's Law uses means under steady-state conditions. p95/p99 are useful for evaluating tails and choosing headroom, but plugging percentiles directly into the formula violates standard Little's Law.

For safe design, use mean occupancy for baseline calculations and evaluate worst-case zones via service-time distributions, bursts, tail latencies, and stress tests.

### 6.4. Queue Wait vs. Service Time

Separate:

- Queue wait before operation processing begins.
- Pool acquire wait.
- Service time while the resource is actually used.
- End-to-end latency.

Using end-to-end latency containing queue wait to estimate connection occupancy exaggerates connection concurrency. Measure true resource hold time.

## 7. Distinguishing Downstream Rate, Concurrency, and Connection Budgets

### 7.1. Request Rate Budget

If a remote API allows `R_j` requests/second and each service request makes `f_j` calls:

\[
\lambda_{\text{service,max}} = \frac{R_j}{f_j}
\]

Rate limits cap call starts per unit time. They do not bound concurrent in-flight calls if response times spike.

### 7.2. Concurrency Budget

If downstream tolerates only `K_j` concurrent operations:

\[
\lambda_{\text{service,max}} =
\frac{K_j}{f_j \times W_j}
\]

Concurrency limits cap active resource-holding operations. They do not ensure a specific RPS if service times shift sharply or bursts occur.

### 7.3. Connection Budget

Connection caps bound open transport/database connections. They do not necessarily equal concurrent operations:

- HTTP/2 multiplexes many streams over one TCP connection.
- A database connection typically serves one transaction/operation at a time depending on driver/pool usage.
- Idle connections still consume backend connection slots.
- A request may hold a connection for only a fraction of its total lifetime.

Measure connection occupancy, stream concurrency, and pool pending separately.

### 7.4. Byte Throughput Budget

Dependencies can throttle bandwidth or bytes/second. If each request transfers an average of `b_j` bytes:

\[
\lambda_{\text{service,max}} = \frac{B_j}{b_j}
\]

Where `B_j` is byte throughput budget/second. For streaming and skewed payloads, inspect distributions and hard maximums rather than averages alone.

### 7.5. Multiple Coexisting Limits

Capacity relative to a dependency is the minimum across all constraints:

\[
C_j = \min(
C_{\text{rate}},
C_{\text{concurrency}},
C_{\text{connections}},
C_{\text{bytes}},
C_{\text{CPU/I/O}})
\]

Raising just one quota does not help when another constraint is already saturated.

## 8. Computing the Global Downstream Budget

### 8.1. Start from Hard Capacity

Determine actual backend limits:

- Database max connections, CPU, query throughput, and I/O.
- Remote API quotas, concurrent requests, and rate limits.
- Broker throughput, partition/consumer capacity, and unacked messages.
- Cache command rates, connections, and memory budgets.
- File/object store request rates and bandwidth.

Distinguish hard limits, tested sustainable capacity, and the slice granted to the service.

### 8.2. Subtract Reserves and Other Workloads

Global safe budget:

\[
B_{\text{service}} =
B_{\text{hard}} -
B_{\text{other callers}} -
B_{\text{reserve}}
\]

Reserves cover administration, monitoring, migrations, failover, recovery, bursts, and unmeasured callers.

Never allocate 100% of a database's hard capacity to one service. Databases serve other workloads and need headroom for checkpoints, replication, maintenance, and ad-hoc queries.

### 8.3. Summing Multiple Callers

If services A, B, and C share a database:

\[
B_{\text{DB,total}} =
B_A + B_B + B_C + B_{\text{admin}} + B_{\text{background}}
\]

Each service must align its quota with the dependency owner. Autoscaling of one service must never silently consume another service's quota.

### 8.4. Budgets by Tenant or Class

Partition quotas by tenant tier, endpoint, or operation cost when fairness is required. One tenant may generate heavier fan-out or queries than another.

Use weighted fair queues, per-tenant rate/concurrency caps, and reserved capacity for critical workloads. Tenant quotas must be enforced globally across replicas.

## 9. Combining Per-Instance Capacity with Downstream Budgets

### 9.1. Overall Formula

With `N_serving peak` replicas able to take new load, per-instance safe capacity `C_i`, and dependencies `j`:

\[
C_{\text{service,safe}} =
\min\left(
N_{\text{serving peak}} \times C_i,\;
\min_j C_{j,\text{service limit}}
\right)
\]

Where `C_j` has been converted into service requests/second using fan-out and the corresponding budget type. `N_serving peak` represents replicas able to accept new load; do not include draining Pods in local throughput capacity.

### 9.2. Distinguishing Serving Instances, `N_peak`, and `N_available`

Three counts serve distinct calculations:

- `N_serving peak`: replicas able to receive new traffic concurrently, e.g., desired replicas plus Ready surge replicas.
- `N_peak`: total instances/processes potentially retaining resources, including Terminating Pods, blue-green overlap, and background workers.
- `N_available`: replicas remaining available after a node/zone failure.

`N_serving peak` computes local throughput. `N_peak` computes resource budgets such as memory, connection pools, threads, and quota leases. `N_available` computes throughput during failure scenarios.

Example:

- HPA max: 12.
- Rollout surge: 3.
- Terminating overlap: 2.
- `N_serving peak`: 15.
- `N_peak` (resources): 17.
- After losing one zone, only 8 replicas remain available.

The global downstream quota stays unchanged. Normal local fleet capacity uses 15 serving replicas; resource budgets still count 17 processes because two Terminating Pods can hold connections/memory. After failure, local fleet capacity drops to `8 × C_i`. Never raise backend quotas merely because fewer replicas remain; check dependency headroom and degraded modes first.

### 9.3. N-1 Capacity

When SLOs must hold after losing a node or zone:

\[
N_{\text{surviving}} \times C_{\text{instance,safe}}
\ge C_{\text{required after failure}}
\]

This must hold simultaneously with downstream budgets. Surviving replicas might have enough CPU while still unable to exceed global database quotas.

### 9.4. Final Service Bound

A service may be bounded by:

- Per-instance CPU capacity.
- Memory/GC or thread saturation.
- Global DB concurrency.
- Remote API RPS quotas.
- Broker throughput.
- Global pending-byte budgets.

Take the minimum bound after normalizing to request rate. When units differ, preserve each constraint and check them simultaneously rather than comparing raw numbers directly.

## 10. Allocating Global Quotas Across Replicas

### 10.1. Static Quota by Peak Instance Count

Given global concurrency budget `B` and peak instance count `N_peak`:

\[
C_{\text{per instance}} =
\left\lfloor \frac{B}{N_{\text{peak}}} \right\rfloor
\]

Any remainder stays in reserve or is distributed by a coordinator under a separate policy. Never divide by current replica count if HPA can scale higher.

Advantages:

- No per-request central coordination required.
- Predictable aggregate cap.
- New Pods always start bounded.

Disadvantages:

- Unused quota sits idle when Pod count is low.
- Busy Pods can run out of permits while other Pods sit idle.
- Changes to HPA max or rollout policies require updating quotas.

### 10.2. Local Token Buckets Are Not Automatically Global Limits

If each Pod runs a local token bucket with refill rate `r` and burst `B`:

\[
R_{\text{fleet}} \approx N_{\text{serving peak}} \times r
\]

\[
Burst_{\text{fleet}} \approx N_{\text{serving peak}} \times B
\]

Local limiters across 10 serving replicas allow 10x the refill and burst of a single limiter. To keep global rates stable, divide quotas by `N_serving peak` or coordinate shared quotas.

### 10.3. Distributed Semaphores

Distributed semaphores issue shared permits across replicas. Operations acquire before calling dependencies and release only when operations genuinely complete.

Define:

- Acquire timeout/deadline.
- Lease/owner identity.
- Release idempotency.
- Process crash and permit recovery.
- Network partitions.
- Stale owners after lease expiry.
- Fencing tokens or downstream idempotency.

Lease expiration does not automatically halt an old operation. If the coordinator reissues the permit while the old operation keeps running, real concurrency can exceed the cap. Enforce cancellation/deadlines on stale operations and have downstream validate fencing tokens when stale owners can cause side effects.

### 10.4. Batch Quota Leases

Coordinators can grant permit batches to Pods for short lease periods. Pods consume local quota without hitting a central store on every request.

Advantages:

- Fewer round trips to the coordinator.
- Better suited to high-throughput admission.
- Coordinator bounds total issued quota.

Disadvantages:

- Unused tokens sit stranded on idle replicas.
- Dead Pods can lock up quota until leases expire.
- Lease expiry/renewal can overshoot if old tokens remain in use.

Use generations/fencing to invalidate stale leases. Total unexpired issued leases must never exceed the global budget.

### 10.5. Central Rate Limiters

A global token bucket or quota service maintains shared refill rates and bursts. Design must specify:

- Required atomicity and consistency.
- Timeout when calling the limiter.
- Fail-open vs. fail-closed behavior.
- Local fallback budgets.
- Tenant fairness.
- Behavior when the coordinator disconnects.

Fail-open prioritizes availability at the risk of overshooting backend caps. Fail-closed protects dependencies at the risk of rejecting traffic if the limiter fails. Choose based on risk with explicit local emergency caps.

### 10.6. Shared Proxies or Connection Pools

Central proxies/pools consolidate connection demand from many replicas. They establish a single aggregate control point, yet become a resource needing its own budget: CPU, memory, FDs, sockets, queues, and HA capacity.

Never treat proxies as infinite capacity. Budget client-side pools, proxy-side pools, and backend connections together.

## 11. Coordinating Rate Limits, Concurrency Limits, and Queues

### 11.1. Rate Limits Control Arrivals

Rate limits bound operation starts per time window. Base refill rates and bursts on downstream capacity and traffic contracts.

### 11.2. Concurrency Limits Protect Active Operations

Semaphores or bulkheads keep simultaneous operations within budget. Permits must be released only when operations truly terminate, including timeouts/cancellations/errors.

### 11.3. Queues Absorb Only Brief Bursts

Queues must be bounded by count and bytes. If arrival rate persistently exceeds service rate, queues fill. Enlarging queues does not create downstream capacity.

### 11.4. Deadlines and Retry Budgets

Queue wait, pool acquisition, and downstream calls must fit within overall deadlines. Never retry once deadlines expire or when retries would breach global budgets.

### 11.5. Admission Order

An admission pipeline can follow:

1. Check global/service rate budget.
2. Check tenant quota.
3. Check queue/pending-byte budget.
4. Acquire dependency concurrency permit.
5. Start operation and record owner.
6. Release permit and byte reservation across all completion paths.

Avoid acquiring multiple dependency permits in inconsistent orders across code paths, which risks deadlocks or holding one permit while waiting on another. If multiple permits are required, enforce a consistent acquisition order or use an admission coordinator.

## 12. Worked Example: Capacity of a Service with Database and HTTP Dependencies

Suppose a service has a fixed workload mix and these measurements:

| Parameter | Value |
|---|---:|
| Sustainable capacity per Pod | 100 requests/s |
| HPA `maxReplicas` | 12 |
| `maxSurge` | 3 Pods |
| Terminating overlap budget | 2 Pods |
| Database hard concurrency | 240 connections |
| Reserve for admin/replication | 40 |
| Reserve for other workloads | 30 |
| Reserve for recovery/headroom | 20 |
| Database budget for service | 150 |
| Average DB calls/request | 1.2 |
| Average DB connection hold time | 50 ms |
| Database call-rate budget for service | 1,600 calls/s |
| HTTP API rate budget for service | 900 calls/s |
| Average HTTP calls/request | 0.6 |

Figures are hypothetical to illustrate calculations.

### 12.1. Serving Instances and Resource-Holding Instances

\[
N_{\text{serving peak}} = 12 + 3 = 15
\]

\[
N_{\text{resource peak}} = 15 + 2 = 17
\]

Local fleet capacity:

\[
C_{\text{fleet,local}} = 15 \times 100 = 1500\ requests/s
\]

### 12.2. Database Concurrency Constraint

With a 150-connection database budget:

\[
\lambda_{\text{DB,concurrency}} \le
\frac{150}{1.2 \times 0.050}
= 2500\ requests/s
\]

By concurrency alone, the database is not the tightest constraint.

### 12.3. Database Call-Rate Constraint

The database allocates only 1,600 calls/s to the service:

\[
\lambda_{\text{DB,rate}} \le
\frac{1600}{1.2}
\approx 1333\ requests/s
\]

The rate budget is tighter than the concurrency budget.

### 12.4. HTTP API Constraint

The remote API grants 900 calls/s and each service request averages 0.6 calls:

\[
\lambda_{\text{HTTP}} \le
\frac{900}{0.6}
= 1500\ requests/s
\]

### 12.5. Combined Service Capacity

\[
C_{\text{service}} =
\min(1500,\;2500,\;1333,\;1500)
= 1333\ requests/s
\]

Database call-rate is the tightest constraint in this example.

### 12.6. Setting the Operating Limit

Applying an illustrative 20% headroom for workload variance:

\[
C_{\text{operating}} = 1333 \times 0.8
\approx 1066\ requests/s
\]

The service's global rate limiter should cap near this operating budget, with an appropriate burst. Local per-Pod caps of 100 requests/s still protect individual replicas; the global limiter prevents aggregate traffic from exceeding downstream budgets when many Pods operate concurrently.

### 12.7. Pool Connections per Pod

If every process, including Terminating Pods, can hold a pool max of 8 connections:

\[
P_{\text{fleet}} = 17 \times 8 = 136
\]

136 is below the 150-connection service database budget, leaving 14 connections of headroom. Pool sizing must still account for API replicas, workers, migrations, and other callers sharing the database.

### 12.8. What Happens During Scale-Out?

When scaling from 6 to 12 replicas:

- Local fleet capacity grows as new Pods become Ready and take traffic.
- Total local pool connections grow.
- Total local token-bucket refill/burst grows unless adjusted.
- Global database and HTTP budgets stay fixed.

Thus, HPA scale-out never raises global quotas automatically. If a dependency is the bottleneck, adding Pods merely spreads load within the existing quota; it creates zero extra database capacity.

## 13. Capacity When Replica Counts Change

### 13.1. HPA Scale-Out

When replicas increase, local capacity grows while downstream budgets stay constant. Global limiters must hold total offered load within granted limits.

### 13.2. HPA Scale-In

When replicas decrease:

- Drain requests and tasks.
- Release distributed permits.
- Close pools and sockets.
- Cancel retries/timers.
- Return quota leases or wait for leases to expire.

If quota leases are not reclaimed promptly, remaining replicas may starve for quota even though the coordinator sees fewer Pods.

### 13.3. Rollouts

Old and new Pods can open connection pools simultaneously. Include surge and terminating overlap in connection budgets. Use lazy pool initialization, bounded warm-up, and batched rollouts if backends are sensitive to connection storms.

### 13.4. Node/Zone Failures

Surviving replicas receive shifted traffic while global quotas remain constant. If quotas are statically partitioned per replica/zone, define clear failover policies to reassign lost zones' quotas without double-issuing.

### 13.5. Autoscaling Does Not Fix Every Bottleneck

If Pod CPU is saturated, scale-out increases fleet capacity. If the database or remote API is saturated, scale-out increases caller concurrency and worsens dependency overload. HPA signals should combine queues, latency, and dependency saturation—not CPU alone.

## 14. Observability for the Capacity Model

Monitor per-instance and aggregate simultaneously:

| Group | Per-instance | Fleet/downstream |
|---|---|---|
| Requests | Offered, accepted, goodput, rejected | Total rate and request mix |
| Latency | p50/p95/p99 | End-to-end and dependency latency |
| CPU | Usage, throttling, runnable threads | Total CPU and node pressure |
| Memory | Heap, direct, RSS | Total working set and headroom |
| Threads | Active/blocked/waiting | Total platform threads/PIDs |
| Queues | Depth, oldest age, pending bytes | Total queued work/bytes |
| DB pool | Active/idle/pending/acquire wait | Total connections and query rate |
| HTTP pool | Per-host active/pending | Total remote concurrency/RPS |
| Sockets | States, churn, FDs | Total connections, NAT/conntrack |
| Limiters | Local tokens/permits | Global quotas, leases, and rejections |

### 14.1. Configured Bounds vs. Observed Peaks

Record separately:

- Configured upper bound.
- Observed peak.
- Safe budget.
- Current usage.
- Headroom.

A low observed peak does not prove a configured bound is safe when HPA or rollouts can spawn more instances.

### 14.2. Alerting on Budget Utilization

For a resource with safe budget `B`:

\[
U = \frac{R_{\text{observed}}}{B}
\]

Alert when utilization nears operational thresholds or when growth rates project hitting hard limits before scaling/mitigation completes. Set thresholds based on reaction time and resource volatility.

### 14.3. Limiter Metrics

Expose:

- Global rate limits and bursts.
- Current token balance.
- Active global permits.
- Acquire wait and timeouts.
- Leases allocated/expired/revoked.
- Permit leak/recovery counts.
- Rejections by dependency and tenant.

If the coordinator disconnects, record the local fallback quota and maximum possible overshoot.

## 15. Load Testing Workflow to Validate Capacity

### 15.1. Per-Instance Testing

1. Fix one replica and the workload mix.
2. Warm up JVM, caches, and connection pools.
3. Ramp offered load in steps.
4. Record goodput, p99, CPU, memory, queues, and pool waits.
5. Identify the saturation knee.
6. Select sustainable capacity below the knee with headroom.

### 15.2. Fleet Testing

1. Run a representative replica count.
2. Scale HPA up to `maxReplicas`.
3. Verify total local pools/threads/queues.
4. Run a rolling update with `maxSurge`.
5. Measure aggregate downstream rate/concurrency.
6. Confirm global limiters hold quotas steady.

### 15.3. Failure Testing

Simulate:

- A Pod crashing while holding permits.
- Limiter/coordinator losing connectivity.
- Database failover or reduced connection budgets.
- Remote API lowering rate limits.
- A zone outage with traffic failover.
- Replica scale-in with active in-flight work.
- Lease expiration while an old operation continues running.

Measure overshoot, rejections, recovery time, duplicate side effects, and quota leaks.

### 15.4. Retry Amplification Testing

When downstream slows or errors, verify retry budgets keep call rates within global caps. Test synchronized timeouts and reconnect storms.

### 15.5. Soak Testing

Hold workloads near the operating point long enough to uncover:

- Pool/permit leaks.
- Growing queues or pending bytes.
- Connection churn.
- Gradual direct memory and RSS growth.
- Unbounded limiter state or tenant cardinality growth.

## 16. Common Pitfalls

- **Multiplying per-Pod capacity and calling it fleet capacity:** ignores downstream budgets.
- **Using current replica count:** ignores HPA max, surge, and terminating overlap.
- **Using `N_peak` for throughput:** `N_peak` governs resource budgets; post-failure throughput requires `N_available`.
- **Treating local rate limiters as global:** total refill/burst multiplies by replica count.
- **Equating connection count with concurrency:** HTTP/2 streams and idle pools separate these metrics.
- **Using end-to-end latency as connection hold time:** miscalculates Little's Law.
- **Using p99 as mean `W`:** percentiles are not means in Little's Law.
- **Ignoring fan-out and retries:** downstream call rates exceed request rates.
- **Budgeting only the database:** remote APIs, brokers, caches, and object stores also have budgets.
- **Dividing quotas by HPA max while ignoring surge:** rollouts can push aggregate quotas over budget.
- **Treating lease expiry as cancellation:** old operations may keep running after permits are reissued.
- **Raising HPA when dependencies are saturated:** increases callers and connection demand.
- **Enlarging pools to raise throughput:** the backend may already be CPU/lock/I/O-bound.
- **Omitting reserves:** starves admin, migrations, and failover capacity.
- **Skipping scale-in tests:** leaks permits, connections, or pending work.
- **Watching only per-Pod dashboards:** fleet aggregates can exceed budgets while every Pod looks green.

## 17. Capacity and Downstream Budget Checklist

### Per-Instance Capacity

- [ ] Workload mix and payload distribution representative.
- [ ] SLOs, goodput, and error criteria defined.
- [ ] Capacity measured via ramp tests and steady-state windows.
- [ ] Saturation knee and headroom identified.
- [ ] CPU quota/throttling, heap, native/RSS, and GC measured.
- [ ] Threads, executors, queues, and pending bytes bounded.
- [ ] FDs, sockets, and local pools have hard caps.

### Fleet Instance Count

- [ ] HPA `maxReplicas` used in the peak model.
- [ ] Rolling `maxSurge` and terminating overlap included.
- [ ] Canary/blue-green and batch jobs included.
- [ ] `N_available` after node/zone failure computed separately.
- [ ] Total local pools/threads/memory/queues summed across `N_peak`.

### Shared Downstream

- [ ] All callers and workloads sharing dependencies listed.
- [ ] Hard capacity, tested capacity, other callers, and reserves separated.
- [ ] Average and worst-case fan-out measured.
- [ ] Retry/hedge amplification calculated.
- [ ] RPS, concurrency, connections, and byte throughput computed separately.
- [ ] Little's Law applied with appropriate mean service/hold times.
- [ ] Global quotas never auto-multiply by replica count.
- [ ] Lease, fencing, cancellation, and recovery semantics defined.

### Validation

- [ ] Single replica tested and sustainable capacity established.
- [ ] Fleet tested at HPA max.
- [ ] Rollout surge and terminating overlap tested.
- [ ] Dependency degradation and limiter outages tested.
- [ ] Scale-in, Pod crashes, and lease recovery tested.
- [ ] Aggregate metrics expose usage, caps, and headroom.
- [ ] Runbook exists for approaching downstream budget exhaustion.

## 18. Capacity Decision Workflow

**1. Measure per-instance capacity.** Use a representative workload mix, identify the highest SLO-compliant goodput, and pick an operating capacity with headroom.

**2. Calculate peak instance count.** Sum HPA max, rollout surge, terminating overlap, blue-green/canary, and concurrent background workers.

**3. Compute local fleet capacity.** Multiply safe per-instance capacity by `N_serving peak`; simultaneously sum memory, thread, FD, socket, pool, and queue budgets across `N_peak` since Terminating Pods can still retain resources.

**4. Model downstream fan-out.** Compute average/worst-case calls per request plus retry amplification.

**5. Compute downstream service limits.** Convert RPS, concurrency, connection, and byte budgets into service request rates using fan-out and resource hold times.

**6. Subtract reserves.** Set aside capacity for other callers, admin, migrations, failover, and recovery.

**7. Choose global/local admission.** Select global rate limiters, distributed semaphores, quota leases, or static per-instance allocations based on consistency and availability needs.

**8. Test the fleet.** Run HPA max, rollouts, failovers, scale-in, and dependency degradation; confirm limiters never overshoot.

**9. Monitor and update.** Whenever HPA, pool sizes, fan-out, timeouts, or dependency quotas change, recalculate the capacity contract.

Per-instance capacity tells you how much work one replica can handle; downstream budgets tell you how much load the whole fleet may place on each dependency. Sustainable service capacity is the tightest constraint once local throughput, fan-out, downstream rates/concurrency, and headroom are normalized to the same units. Keep global quotas independent of replica counts, include surge/terminating overlap, and validate via fleet-scale load tests so scaling out never turns into downstream overload.
