# Calculating Resource Demand When Old and New Versions Coexist

**Chapter: Capacity and Cost**

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module. Its content places capacity sizing in the context of comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk. When deploying on Kubernetes or the cloud, old and new versions often coexist for a period of time to maintain availability, validate the Candidate, or enable fast rollback. During that window, the system may require more CPU, memory, nodes, IPs, connections, cache, storage, and quota than in steady state.

Resources should not be sized solely by the desired replica count after deployment. You must calculate the **concurrent resource peak** across every phase: new Pods starting up, old Pods still terminating, Candidate warming up, traffic shifting gradually, background workers running in parallel, and rollback reserves being kept ready. Cost also depends on the overlap duration, the billable resource types, and the number of nodes that actually have to be added.

The goal of this lesson is to build an explainable and verifiable sizing model: forecasting load, measuring safe throughput per replica, calculating the replica count for each version, adding overhead and headroom, checking placement/quota feasibility, and estimating the cost of the entire rollout window.

## 1. Why Must Capacity Be Sized for the Overlap Window?

In steady state, a service may run 10 Pods to handle its load. When releasing a new version, the system may simultaneously need:

- Stable Pods serving current requests.
- Candidate Pods starting up, warming caches, or running smoke tests.
- Old Pods draining connections and waiting through the termination grace period.
- Old and new workers coexisting while transitioning consumer ownership.
- Additional replicas to maintain availability according to `maxSurge` and `maxUnavailable`.
- New nodes provisioned to provide scheduling capacity for Pods.
- Database connection pools, cache namespaces, or message consumers for both versions.
- Observability, logging, and tracing systems ingesting additional telemetry during the rollout.

If the cluster only has enough resources for steady state, the rollout may get stuck in `Pending`, HPA/Cluster Autoscaler may scale too slowly, Pods may suffer CPU throttling/OOM, or the Candidate may lack sufficient capacity when receiving traffic. In Blue-Green, the old environment may need to keep full capacity to take back 100% of traffic during a rollback. In Canary, the Stable pool must have a plan to absorb Candidate traffic if Canary needs to be withdrawn quickly.

Therefore, capacity planning must answer two separate questions:

1. What is the maximum resource capacity required during the transition?
2. How long must those resources be held, and at what point can they be released?

## 2. Gathering Inputs Before Sizing

Do not start from the current Pod count and blindly double it. Gather inputs by workload, release, and infrastructure.

| Category | Required Data | Why It Is Needed |
|---|---|---|
| Traffic | Peak RPS, concurrency, request mix, burst, seasonality | Determine the actual load to serve |
| Workload | CPU/request, memory working set, payload, I/O, job rate | Estimate resources per unit of work |
| Pod benchmark | Safe throughput/Pod at SLO, startup time, warm-up time | Calculate replica count per version |
| Kubernetes | Requests/limits, desired replicas, HPA min/max, `maxSurge`/`maxUnavailable` | Calculate Pod and scheduling demand |
| Node pool | Allocatable CPU/memory, pod capacity, taints, zones, spare capacity | Determine whether Pods can schedule or need new nodes |
| Dependencies | DB connections, cache, broker, external APIs, storage IOPS | Avoid having enough compute while lacking dependency capacity |
| Rollout | Traffic weights, wave duration, drain/termination time, rollback window | Calculate overlap duration |
| Policy | SLO, headroom, quota, PDB, topology spread | Establish safety conditions and limits |
| Cost | Node-hours, storage, network egress, LB, logging, licenses | Estimate incremental cost |

The data must represent peak hours and complex workloads. Do not use the average CPU of a quiet day to size a release taking place during peak hours. For scheduled jobs, account for when a rollout may overlap with batch jobs, backups, ETL, or campaigns.

## 3. Forecasting Load and Determining Design Load

Let:

- **λ_peak**: forecasted peak request rate during the rollout window.
- **g**: expected load growth rate during the sizing period.
- **b**: burst factor if not already reflected in the measured peak.
- **q_safe**: safe throughput of one Pod while still meeting the SLO.

One way to calculate design load:

~~~text
λ_design = λ_peak × (1 + g) × b
~~~

Apply the burst factor only when the current peak data does not yet include the bursts that need protection. Avoid stacking multiple overlapping safety factors that inflate capacity without justification.

If the workload has multiple request types, separate them by route or class. For example, catalog read requests may be cheaper than checkout or export. You can convert them into weighted request units if relative costs have been benchmarked; otherwise, sizing each pool per workload class is safer.

For background workers, use job rate, processing time per job, and concurrency instead of RPS. For example, if one worker safely processes 20 jobs/second and peak load is 150 jobs/second, at least 8 workers are needed before adding min replicas and headroom.

## 4. Measuring Safe Throughput per Pod

`q_safe` is not the maximum throughput when CPU hits 100%. It is the throughput that a Pod can sustain under production-equivalent test conditions while still meeting latency, error rate, and resource guardrails.

Benchmark procedure:

1. Use the same image, requests/limits, runtime settings, and dependencies as production.
2. Generate a realistic traffic mix.
3. Increase load in steps and hold each step long enough to stabilize.
4. Measure p95/p99 latency, error rate, CPU throttling, memory working set, GC, and connection pool metrics.
5. Identify the first point where an SLO or guardrail is violated.
6. Choose an operating point below the saturation point as the safe throughput.
7. Repeat with warm/cold caches, large payloads, and slow dependencies if those are realistic scenarios.

For example, a Pod achieves 150 RPS with p95 under 250 ms, but at 180 RPS p95 exceeds 500 ms and CPU throttling rises. If the service requires p95 under 300 ms, do not use 180 RPS as capacity. You can choose 120 RPS as `q_safe` to leave a reserve margin.

Stable and Candidate must be benchmarked separately. New code may increase CPU/request, memory footprint, or the number of downstream calls. Do not assume two versions have the same capacity just because they have the same replica count.

## 5. Formulas for Replicas and Resources

For a pool with load `λ_pool` and safe throughput `q_safe`:

~~~text
N_capacity = ceil(λ_pool / q_safe)

N_required = max(N_min, N_capacity)

If N_required <= N_max:
    N_planned = N_required
Else:
    capacity_plan = INFEASIBLE
~~~

If `N_required` exceeds `N_max`, the autoscaling configuration cannot meet the design load; you must adjust `maxReplicas`, capacity per Pod, node quota, or load.

Total requested resources for the pool:

~~~text
CPU_request_total = N_planned × CPU_request_per_pod
Memory_request_total = N_planned × Memory_request_per_pod
Ephemeral_request_total = N_planned × Ephemeral_request_per_pod
~~~

Calculate requests and limits separately. The scheduler uses requests to make placement decisions; limits cap runtime usage. Total Pod requests are not an exact forecast of actual usage, but they are an essential baseline for checking scheduling feasibility. With a low CPU limit, a Pod may be throttled even when the node still has free CPU. With a low memory limit, a Pod may be `OOMKilled`.

If there are sidecars, init containers, agents, or ephemeral storage, add them according to Kubernetes resource calculation semantics. Init containers can affect scheduling requests differently from regular running containers; use the corresponding Kubernetes formula when calculating exact Pod requests.

## 6. Calculating Concurrent Replicas by Strategy

Let `N` be the number of replicas needed for one version to serve the entire design load.

| Strategy | Typical Overlap Model | Estimated Peak Replicas |
|---|---|---:|
| Recreate | Stops the old pool before creating the new pool | Close to `N_new`; the two pools do not serve in parallel |
| Rolling Update | New Pods scale up gradually while old Pods scale down | Up to roughly `N + maxSurge` per configuration |
| Blue-Green | Keeps two pools with enough capacity to switch traffic back and forth | Close to `N_blue + N_green`, often around `2N` |
| Canary | Stable and Candidate receive traffic concurrently by ratio | `N_stable + N_candidate`, plus rollback reserve if Stable is kept at full load |

This is a high-level model. Actual Pod counts also depend on HPA, min/max replicas, Pod startup, termination grace period, node placement, traffic routing, and worker behavior.

Do not derive resource ratios directly from traffic ratios. A Canary receiving 10% of traffic does not mean Candidate only needs 10% of resources: there are still min replicas, sidecars, caches, connection pools, startup overhead, and burst capacity. At the same time, Stable may need enough capacity to take back 100% of traffic if rollback requires an immediate switch.

## 7. Recreate: Low Compute Overlap but Incurs Downtime

Recreate usually stops old Pods before creating new Pods. If no standby pool is run elsewhere, peak application replicas can be close to `N_new`, lower than Rolling Update or Blue-Green.

However, you must account for:

- Old Pods in `Terminating` state that have not yet released CPU/memory.
- Nodes that may still retain image/cache data or volume attachments.
- New Pods needing startup and warm-up capacity.
- Potential need for standby capacity in another region/cluster to maintain availability.
- Workers processing jobs that must drain/checkpoint before stopping.
- Having to recreate the old pool and wait for startup if a rollback is needed.

Recreate is suitable when downtime is acceptable or the workload has another failover mechanism. Do not choose Recreate solely because it has low peak replicas if downtime causes greater business damage than capacity cost.

## 8. Rolling Update: Calculating `maxSurge` and `maxUnavailable`

Rolling Update replaces old Pods with new Pods incrementally. For a Kubernetes Deployment:

- `maxSurge` is the maximum number of Pods that can be created above desired replicas during a rollout.
- `maxUnavailable` is the maximum number of Pods that can be unavailable during a rollout.
- Percentage values for `maxSurge` are rounded up.
- Percentage values for `maxUnavailable` are rounded down.
- Do not set both `maxSurge` and `maxUnavailable` to 0 at the same time; at least one must allow the rollout to progress.

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 30%
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:4.8.2
          resources:
            requests:
              cpu: 600m
              memory: 1536Mi
            limits:
              cpu: "1"
              memory: 2Gi
~~~

With 10 replicas and `maxSurge: 30%`, the controller can create up to 3 Pods above the desired count, meaning around 13 Pods during the surge phase. `maxUnavailable: 0` requires keeping the full desired number of Pods available as the rollout target, while still needing capacity to schedule surge Pods.

Old Pods in the `Terminating` state may still hold resources during their grace period. As a result, the number of Pods existing briefly can exceed the simple `N + maxSurge` calculation. Check termination duration and node usage in actual rollout tests.

### 8.1. Trade-offs Between Surge and Unavailable

- Higher surge: rollout may be faster, but requires more CPU/memory/nodes/IPs/quota.
- Higher unavailable: reduces peak compute demand, but reduces serving capacity during the rollout.
- Zero surge: limits additional Pods, but replacement usually requires old Pods to be scaled down first.
- Zero unavailable: prioritizes serving capacity, but requires scheduling room for new Pods.

A `PodDisruptionBudget` (PDB) governs voluntary disruptions in applicable scenarios; it does not replace Deployment `maxUnavailable` and does not create extra capacity. Understand clearly which controller is orchestrating the disruption.

## 9. Blue-Green: Keeping Two Environments Capable of Taking Load

Blue-Green maintains separate Blue and Green pools. Before cutover, Blue serves production while Green is deployed and tested. After shifting traffic, Blue is usually kept ready for rollback.

If both pools need to be able to take the entire design load:

~~~text
N_blue = ceil(λ_design / q_safe_blue)
N_green = ceil(λ_design / q_safe_green)

N_peak = N_blue + N_green
~~~

If both versions have the same capacity and the same replica count `N`, application compute can be close to `2N` during the overlap window.

Besides Pods/VMs, account for double capacity or incremental demand for:

- Local caches and cache namespaces.
- Database connection pools.
- Worker pools or consumers.
- Load balancer targets and IPs.
- Image pulls, startup I/O, and telemetry.
- PVCs/volumes if each environment uses separate storage.
- Instance-based licenses or quotas.

Some components may be shared, such as databases or object storage, but that does not mean they experience no extra load. Green can generate additional queries, connections, and cache misses during smoke tests/warm-up.

If Blue is scaled down before cutover to save cost, rollback is no longer instantaneous. You must calculate scale-up time and whether node quota can accommodate it. Explicitly specify in the recovery objective whether Blue-Green means "keeping Blue at full load" or "keeping Blue able to scale back up within X minutes".

## 10. Canary: Small Traffic Does Not Mean Small Resources

Canary routes a portion of traffic to Candidate while Stable continues serving the rest. With Candidate share `p`:

~~~text
λ_candidate = p × λ_design
λ_stable = (1 - p) × λ_design
~~~

Minimum replicas required by load:

~~~text
N_candidate = max(N_min_candidate,
                  ceil(λ_candidate / q_safe_candidate))

N_stable = max(N_min_stable,
               ceil(λ_stable / q_safe_stable))
~~~

However, if fast rollback is required, Stable may need enough capacity to take all of `λ_design`, not just the `1 - p` portion. In that case:

~~~text
N_stable_rollback = ceil(λ_design / q_safe_stable)

N_peak_canary = N_stable_rollback + N_candidate
~~~

Alternatively, keep Stable sized for current load and accept the measured scale-up time, if RTO permits. This is a capacity/availability decision that must be explicitly documented in the rollout plan.

Candidate also has `minReplicas` to verify readiness, warm up, and collect enough telemetry. At low traffic, Candidate may run 2 Pods even if it only receives 1% of traffic. Do not drop to a single Pod if HA, topology spread, or failure-domain policies require more.

## 11. Reserving Capacity for Rollback

A rollback can shift traffic back to Stable within seconds, whereas HPA/Cluster Autoscaler takes time to add Pods or nodes. If Stable only has enough capacity for 90% of load, shifting 100% of traffic back to it can trigger an immediate overload during an incident.

There are three approaches:

1. **Warm reserve:** keep Stable with enough replicas and node capacity to handle full load.
2. **Fast scale reserve:** keep spare node/instance capacity available and verify that scale-up time fits within RTO.
3. **Degraded rollback mode:** explicitly define that the service may temporarily reduce features or throughput while preserving critical flows.

Do not double-count headroom. If `q_safe` was already benchmarked at a target utilization with a safety margin, do not multiply by another utilization factor without explanation. Remaining headroom should be reserved for bursts, node failures, rollout overlap, or dependency uncertainty.

In Blue-Green, Blue is typically the rollback reserve. In Canary, Stable can be the rollback reserve. In Rolling Update, the old Pods still available during the rollout provide part of the capacity, but once the rollout completes, a separate policy is needed if instant rollback is desired.

## 12. Calculating Resources Beyond CPU and Memory

Compute is not the only limit. Version overlap can increase load across multiple layers:

| Resource | How to Calculate / Check |
|---|---|
| CPU | Sum Pod requests/usage, throttling, and runtime overhead |
| Memory | Working set, cache, heap, sidecars, and peak RSS |
| Ephemeral storage | Image unpack, temp files, log buffers, and writable layers |
| Pod/IP quota | Pod count, CNI IPs, ENIs, or subnet address capacity |
| Network | Ingress/egress bandwidth, cross-zone traffic, connection tracking |
| Load balancer | Target count, rules/weights, connection and request capacity |
| Database | Connection pools, query rate, locks, IOPS, and replication |
| Cache | Memory, key namespaces, miss rate, and warm-up load |
| Broker | Consumer count, partition assignment, throughput, and lag |
| Storage | Volume attachments, IOPS, throughput, snapshots, and capacity |
| License | Number of concurrently licensed instances/agents/workers |
| Observability | Log/trace volume, cardinality, retention, and ingestion quota |

A commonly overlooked example is database connections. If each Pod has a max pool of 40 connections, 10 Stable Pods need up to 400; when Rolling Update surges to 13 Pods, demand can rise to 520. If Blue-Green keeps 20 Pods, the theoretical upper bound can reach 800. Actual numbers also depend on lazy/eager pooling, concurrency, and database-side limits; you must measure and set an appropriate pool cap.

## 13. Node Capacity and Schedulability

Total Pod requests do not automatically translate into node count. You must calculate based on node allocatable capacity after subtracting system and DaemonSet overhead, while accounting for bin packing and placement constraints.

Example:

~~~text
Node allocatable CPU = 7.2 vCPU
Node allocatable memory = 28 GiB

Pod request:
  CPU = 600m
  Memory = 1.5 GiB

CPU fit per node = floor(7.2 / 0.6) = 12 Pods
Memory fit per node = floor(28 / 1.5) = 18 Pods

CPU is the tighter constraint => max 12 Pods/node by simple calculation.
~~~

This is only a theoretical upper bound. Reality also includes:

- DaemonSets and system workloads.
- Pod density/IP limits.
- Taints/tolerations and node selectors.
- Node affinity, anti-affinity, and topology spread.
- Persistent volume zone binding.
- GPUs/accelerators or local SSDs.
- PDBs and node drains.
- Node fragmentation caused by uneven Pod requests.

If a rollout needs 3 extra Pods but existing nodes lack fitting allocatable capacity, the scheduler can leave Pods `Pending` even though average cluster CPU usage looks low. Capacity planning must use requests/allocatable and placement constraints, not just CPU utilization dashboards.

## 14. HPA and Cluster Autoscaler Do Not Replace Capacity Reserves

HPA adjusts replica counts based on metrics. Cluster Autoscaler or node autoscaling can add nodes when Pods cannot be scheduled. Both have latency:

1. Traffic increases or Candidate is created.
2. Metrics are scraped and HPA calculates desired replicas.
3. Deployment creates Pods.
4. Scheduler looks for suitable nodes.
5. If nodes are insufficient, the autoscaler decides to scale out.
6. Cloud provider provisions VMs/nodes.
7. Nodes join the cluster, images are pulled, and containers start up.
8. Readiness passes and Pods receive traffic.

If the time from step 1 to step 8 is longer than the duration the system can tolerate overload, reserve capacity must be kept ready. Do not rely on autoscaling to absorb instantaneous spikes without measuring end-to-end scale latency.

Monitor desired/current/ready/available replicas, Pending Pods, node provisioning time, image pull time, startup duration, and time-to-first-request. A new Candidate may create CPU/memory spikes during startup or warm-up.

## 15. Headroom, Failure Domains, and Capacity on Node Loss

Do not size only for scenarios where every node is healthy. When a node or zone fails, the workload must still be able to serve within SLO.

Calculate scenarios for:

- Normal peak, no rollout.
- Normal peak during Rolling surge.
- Blue-Green overlap.
- Canary with rollback reserve.
- Loss of one node during overlap.
- Loss of one zone if the service requires multi-zone resilience.
- Node drain/upgrade happening concurrently with a rollout.
- Dependency capacity degradation or increased latency.

Topology spread and anti-affinity may increase the number of nodes required, but they help distribute failures. If Blue and Green are both scheduled onto the same node/zone due to capacity shortages, the Blue-Green model cannot protect against that failure domain.

Set policies to avoid major rollouts occurring concurrently with node upgrades, autoscaling events, or batch windows if total capacity is insufficient. If unavoidable, size for the simultaneous peaks.

## 16. Calculating Cost by Resource and Overlap Duration

Incremental cost does not depend solely on Pod count. Cloud billing is typically based on node/VM-hours, storage, network, load balancers, licenses, and telemetry.

A general model:

~~~text
C_total =
  C_compute
  + C_storage
  + C_network
  + C_load_balancer
  + C_database/cache/broker
  + C_license
  + C_observability
~~~

Compute cost over a period of time:

~~~text
C_compute = Σ(resource_unit_price × billed_quantity × duration)
~~~

Incremental cost due to rollout:

~~~text
ΔC_rollout = C_during_overlap - C_steady_state
~~~

With node-based billing, a surge Pod might not increase cost if allocatable capacity remains on existing nodes; conversely, a single `Pending` Pod can trigger a new node and incur a full node-hour charge. Therefore, simulate bin packing and node scale thresholds rather than multiplying a per-Pod unit price directly.

Overlap duration also matters. Keeping two Blue-Green pools for 20 minutes has a different cost than keeping them for 24 hours awaiting sign-off. Keeping a 10% Canary Candidate for one hour may cost less than a single Blue-Green rollout, but if a full-size rollback reserve is kept, compute cost remains high.

## 17. Calculation Example: 1,200 RPS Catalog Service

Assume a service has the following benchmarked parameters in a production-like environment:

| Parameter | Value |
|---|---:|
| Design peak traffic | 1,200 RPS |
| Safe throughput/Stable Pod | 120 RPS |
| Safe throughput/Candidate Pod | 120 RPS |
| CPU request/Pod | 600m |
| Memory request/Pod | 1.5 GiB |
| Stable min replicas | 2 |
| Candidate min replicas | 2 |
| Rolling `maxSurge` | 30% |
| Rolling `maxUnavailable` | 0 |
| Canary traffic | 10% |

Replicas needed to serve the full load:

~~~text
N = ceil(1,200 / 120) = 10 Pods
~~~

### 17.1. Recreate

If only one pool runs at a time:

- Old pool: 10 Pods before stopping.
- New pool: 10 Pods after startup.
- Peak compute of the two pools does not add up to 20 because Recreate stops the old pool before creating the new pool; old Pods may still hold resources during shutdown.
- Downtime or failover capacity must be calculated separately.

New pool requests: 6 vCPU and 15 GiB memory.

### 17.2. Rolling Update

With 10 replicas and `maxSurge` 30%:

~~~text
maxSurge = ceil(10 × 30%) = 3
Peak rollout replicas ≈ 10 + 3 = 13
CPU request = 13 × 0.6 = 7.8 vCPU
Memory request = 13 × 1.5 = 19.5 GiB
~~~

Increase over steady state: 1.8 vCPU and 4.5 GiB memory, excluding sidecars, terminating overlap, and node/system overhead.

### 17.3. Blue-Green

Keeping both Blue and Green able to handle 1,200 RPS:

~~~text
N_blue = 10
N_green = 10
N_peak = 20 Pods
CPU request = 12 vCPU
Memory request = 30 GiB
~~~

Application compute nearly doubles steady state during the window when both pools coexist. Database, cache, broker, and telemetry must also account for the load Green generates during smoke tests/warm-up.

### 17.4. Canary 10%

Load split by traffic weight:

~~~text
λ_candidate = 1,200 × 10% = 120 RPS
λ_stable = 1,200 × 90% = 1,080 RPS

N_candidate = max(2, ceil(120 / 120)) = 2
N_stable_for_current_load = ceil(1,080 / 120) = 9
~~~

If Stable keeps enough capacity to take back all traffic immediately upon rollback:

~~~text
N_stable_rollback = ceil(1,200 / 120) = 10
N_peak_canary = 10 + 2 = 12 Pods
CPU request = 7.2 vCPU
Memory request = 18 GiB
~~~

If Stable is kept at only 9 Pods, you must prove that HPA/node reserves can add the 10th Pod within the allowed RTO. Do not treat a 10% Candidate weight as a reason to skip rollback capacity.

### 17.5. Comparing Results

| Strategy | Illustrative Peak Pods | CPU Request | Memory Request | Characteristics |
|---|---:|---:|---:|---|
| Recreate | 10 (sequential) | 6 vCPU | 15 GiB | Minimal overlap between versions, higher downtime |
| Rolling Update | 13 | 7.8 vCPU | 19.5 GiB | Controlled surge |
| Blue-Green | 20 | 12 vCPU | 30 GiB | Two full-load pools, fast rollback |
| Canary 10%, keeping Stable full | 12 | 7.2 vCPU | 18 GiB | Small Candidate, but Stable keeps rollback reserve |

These numbers illustrate application Pod requests only. They do not yet include node overhead, sidecars, cache/database, storage, network, logs/traces, or quotas. If Candidate has different throughput or memory than Stable, calculate using Candidate's specific metrics.

## 18. Database, Cache, and Background Worker Capacity

### 18.1. Database Connections

Simple upper-bound formula:

~~~text
DB_connections_peak =
  Σ(version_pool_replicas × max_connections_per_pod)
  + migration_connections
  + admin/monitoring_connections
  + other_services_connections
~~~

If each Pod has a max pool of 40 connections and Rolling Update runs 13 Pods, this service alone can open up to 520 connections. Compare this against database `max_connections`, connections reserved for admin/replication, and proxy/pooler limits.

Not every pool necessarily opens all connections immediately at startup. Measure eager/lazy connection behavior, reconnect storms, and connection lifetimes. Two coexisting versions can increase connection counts even when traffic does not increase.

### 18.2. Cache

Candidate may use a new cache namespace/key version, making the cache cold and increasing misses to the database. Blue-Green may need two local cache pools. Size memory by working set and monitor:

- Hit ratio by release.
- Miss rate and backend QPS.
- Evictions and memory pressure.
- Warm-up request rate.
- Cache key compatibility on rollback.

Do not warm the entire cache at once if doing so triggers a thundering herd.

### 18.3. Queues and Workers

If old and new workers run simultaneously, account for concurrency and potential duplicate processing:

- Consumer replicas per partition/queue concurrency.
- In-flight jobs and lease duration.
- Retry/DLQ capacity.
- Message throughput and processing time.
- Idempotency/leader election.
- Backlog when new workers start up or roll back.

Do not increase worker replicas just to raise throughput if queue partitions or the downstream database are the bottleneck. For schedulers, ensure only one owner runs non-idempotent jobs at a time.

## 19. Calculating Overlap Duration and Resource Release Timing

Additional resources can only be released once the old version no longer holds a rollback role or active work.

A rollout timeline may look like:

~~~mermaid
gantt
    title Example Release Overlap Window
    dateFormat HH:mm
    axisFormat %H:%M
    section Stable
    Serving 100% traffic       :a1, 10:00, 20m
    Traffic drain / scale-down :a2, 10:20, 10m
    Hold rollback reserve      :a3, 10:30, 30m
    section Candidate
    Startup and warm-up        :b1, 10:10, 10m
    Canary / smoke test        :b2, 10:20, 15m
    Serving 100% traffic       :b3, 10:35, 25m
~~~

Actual overlap duration is affected by:

- Pod startup and image pull.
- Readiness and warm-up.
- Canary observation window.
- Traffic drain and connection lifetimes.
- Background job completion.
- Data replication/reconciliation.
- Approval/sign-off and rollback window.
- Scale-down stabilization window.

If Blue or Stable is kept for an extra 30 minutes after cutover for fast rollback, the cost must cover that entire period. Do not terminate the old pool before the rollback window ends or an authorized owner accepts losing instant rollback capability.

## 20. Monitoring Capacity During a Rollout

Dashboards should separate metrics by release/version and show both demand and capacity:

| Category | Suggested Metrics |
|---|---|
| Replica | Desired, current, ready, available, terminating |
| Scheduler | Pending Pods, unschedulable reasons, placement |
| Node | Allocatable, requested, actual usage, pressure |
| CPU | Usage, throttling, CPU/request |
| Memory | Working set, RSS, OOM/restarts |
| Traffic | RPS, concurrency, traffic share by version |
| Efficiency | Throughput/Pod, CPU/request, memory/request |
| Dependencies | DB connections, query latency, cache hits, broker lag |
| Scaling | HPA desired/current, scale events, node provisioning time |
| Rollout | `maxSurge`, `maxUnavailable`, wave duration, drain time |
| Cost | Node-hours, storage, egress, LB, telemetry ingestion |

Monitor Candidate metrics separately. Aggregated metrics can hide the fact that Candidate uses more CPU or has a higher error rate than Stable. Use release labels with controlled cardinality; avoid attaching Pod UIDs or raw user IDs to every metric.

## 21. Runbook for Calculating and Validating Capacity Before Rollout

**Step 1 – Determine design load**

- Collect peak RPS/concurrency/job rate and traffic mix.
- Add justified growth/burst factors.
- Define SLOs and failure scenarios that must be tolerated.

**Step 2 – Benchmark Stable and Candidate**

- Measure safe throughput/Pod at SLO.
- Measure CPU/memory requests and usage.
- Measure startup, warm-up, connections, and downstream calls.
- Record differences between the two versions.

**Step 3 – Calculate overlap by strategy**

- Recreate: capacity target and downtime/failover.
- Rolling: desired replicas + `maxSurge` + terminating overlap.
- Blue-Green: sum of both pools and rollback reserve.
- Canary: stable/candidate traffic split and stable full-load reserve.

**Step 4 – Check cluster placement**

- Sum requests for CPU/memory/ephemeral storage.
- Check allocatable, Pod/IP quotas, and node pools.
- Check zone spread, affinity, taints, and volume constraints.
- Check cloud quotas and node provisioning time.

**Step 5 – Check dependencies**

- DB max connections and query capacity.
- Cache memory/warm-up.
- Broker partitions/consumers/lag.
- Network, LB, storage IOPS, and licenses.
- Log/trace ingestion and retention.

**Step 6 – Define rollback reserve**

- Decide whether to keep Stable full-size or scale up on rollback.
- Measure end-to-end scale-up time.
- Check node quota and failure-domain headroom.
- Define degraded mode if full capacity is not kept.

**Step 7 – Estimate cost**

- Calculate node-hours and overlap duration.
- Add storage, network, LB, database/cache, and telemetry.
- Compare cost against RTO, downtime, and blast radius.
- Define when the old pool can be scaled down.

**Step 8 – Observe and update**

- Watch Pending/Terminating Pods and node pressure.
- Compare traffic/throughput by version.
- Halt rollout if capacity or dependency guardrails are violated.
- Record actual peaks and durations to improve future sizing.

## 22. Lab Exercise: Comparing Peak Capacity Across Four Strategies

Perform this in a lab/staging environment with a sample service, two image versions, and synthetic traffic. Do not generate overload traffic in production.

**Step 1 – Measure baseline**

- Run Stable at low, medium, and simulated peak loads.
- Determine safe throughput/Pod.
- Record CPU/memory requests, usage, and p95.
- Record DB connections, cache hits, and queue lag.

**Step 2 – Calculate Rolling Update**

- Set desired replicas and `maxSurge`/`maxUnavailable`.
- Calculate peak Pod count using percentages and rounding rules.
- Execute the rollout in the lab.
- Record Running/Ready/Terminating Pod counts and peak node requests.

**Step 3 – Calculate Blue-Green**

- Create a Green pool sized for design traffic.
- Keep Blue as a rollback reserve.
- Measure total Pods, CPU/memory, DB connections, and cache footprint.
- Switch traffic in the lab and test the rollback route.

**Step 4 – Calculate Canary**

- Set Candidate traffic to 10%.
- Calculate Stable/Candidate replicas from their respective throughputs.
- Test two options: Stable sized for full traffic and Stable sized for 90% load only.
- Simulate rolling back traffic to Stable; measure scale-up time and latency.

**Step 5 – Compare cost**

- Record the overlap duration of each strategy.
- Estimate node-hours and dependency costs.
- Calculate the increment over steady state.
- State the trade-offs between cost, downtime, rollback time, and failure risk.

**Step 6 – Review failure scenarios**

- Simulate one node becoming unavailable during the rollout.
- Check whether Pods can still be scheduled.
- Observe HPA/Cluster Autoscaler and Pending duration.
- Identify which strategy lacks headroom and why.

### Record Sheet

| Item | Results to Record |
|---|---|
| Load model | Peak RPS, growth, burst, traffic mix |
| Pod benchmark | Safe throughput, CPU, memory, startup/warm-up |
| Stable pool | Desired/min/max replicas and full-load capacity |
| Candidate pool | Traffic share, replicas, and capacity |
| Rollout config | `maxSurge`, `maxUnavailable`, wave duration |
| Cluster | Allocatable, requests, spare nodes/IPs/quotas |
| Dependencies | DB connections, cache, queue, network, storage |
| Rollback reserve | Full-size warm reserve or measured scale-up time |
| Cost | Incremental node-hour/storage/network/dependency cost |
| Result | Peak demand, bottlenecks, and strategy trade-offs |

## 23. Completion Criteria

A rollout capacity/cost plan meets requirements when the operations team can demonstrate that:

- Design load reflects peak, growth, burst, and traffic mix.
- Safe throughput of Stable and Candidate is benchmarked against SLOs.
- Replica counts are calculated separately for each pool/version.
- Rolling Update correctly accounts for `maxSurge`/`maxUnavailable` and terminating overlap.
- Blue-Green accounts for both pools when instant rollback is required.
- Canary does not derive resource demand directly from traffic percentage and has a clear rollback reserve.
- CPU, memory, ephemeral storage, Pod/IP quota, and node allocatable capacity are all checked.
- Placement constraints and failure-domain headroom are included in sizing.
- HPA/Cluster Autoscaler scale latency is measured, not assumed instantaneous.
- Database connections, cache, queues, network, storage, LB, licenses, and observability are accounted for.
- Cost is calculated from actually billed resources and overlap duration.
- Runbooks, guardrails, and release timing for old resources are defined.
- Rollout results are reconciled against forecasts to update the sizing model.

When old and new versions coexist, peak demand depends on traffic shifting, minimum replica counts, surge, rollback reserves, and how long the old environment is retained. Recreate generally minimizes compute overlap but can increase downtime; Rolling Update requires surge capacity; Blue-Green can nearly double the application pool; Canary requires sizing both pools and ensuring Stable can take back full traffic. Accurate capacity sizing must include node placement, dependencies, and time-based cost so the rollout meets SLOs without resource exhaustion or holding excess capacity for too long.
