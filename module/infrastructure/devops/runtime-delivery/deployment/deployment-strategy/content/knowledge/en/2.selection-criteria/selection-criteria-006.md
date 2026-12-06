# Balancing Spare Resources, Cost, and Deployment Completion Time

> **Chapter:** Selection Criteria  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** choosing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, cost, and time; practicing capacity calculation, traffic shifting, health checks, observability, and rollbacks on Kubernetes or cloud platforms.

## 1. Learning Objectives

After this lesson, learners can:

1. Estimate resources needed when deploying old and new versions concurrently.
2. Distinguish capacity for normal load from **rollout spare capacity (headroom)**, while identifying CPU, memory, quotas, and node limits.
3. Estimate incremental costs based on how long overlapping resources are retained.
4. Analyze factors that lengthen deployment completion time, including initialization, health checks, observation, and traffic shift decisions.
5. Compare Recreate, Rolling Update, Blue-Green, and Canary under constraints of resources, budget, deadlines, and downtime tolerance.
6. Draft a rollout plan with verified headroom, stop thresholds, and a proven rollback path.

## 2. Three Quantities to Balance

A deployment strategy is typically chosen under three constraints: **spare resources**, **cost**, and **completion time**. These three quantities interact, yet cannot substitute for one another.

### 2.1. Spare Resources (Headroom)

Normal load capacity is the CPU, memory, network, and dependency limits a system needs to handle expected load. During a rollout, the system may have to run extra Pods, VMs, or a second environment. The additional capacity reserved for that overlap period is **rollout headroom**.

Headroom is more than free CPU cores. Account for:

- CPU and memory requests/limits per Pod or VM.
- Replica counts required to handle peak traffic and survive losing an instance.
- Node allocatable resources, namespace quotas, cloud quotas, IP limits, and storage.
- Shared resources such as database connections, caches, queues, NAT gateways, load balancers, and bandwidth.
- Warm-up capacity: caches, JVMs, models, connections, and data loaded when new instances start.
- Node scaling capability: time to provision machines, pull images, attach volumes, and boot workloads.

A cluster with low average CPU may still lack headroom if memory is fragmented, nodes are too small, quotas are maxed out, or new Pods cannot be scheduled onto suitable nodes.

### 2.2. Cost

Rollout costs fall into at least four buckets:

1. **Compute:** CPU, memory, VMs, Pod/node capacity, and GPUs if applicable.
2. **Supporting infrastructure:** load balancers, network egress, storage, databases, caches, queues, and telemetry.
3. **Operations:** pipelines, progressive delivery tooling, on-call monitoring staff, and investigation time.
4. **Disruption impact:** failed requests, lost orders, breached SLAs/SLOs, rework, and customer impact.

Thus, the option with the fewest Pods is not necessarily the cheapest. If Recreate takes a service down for 8 minutes during peak hours, expected business losses can far exceed the compute savings.

### 2.3. Deployment Completion Time

Clearly define what "complete" means. A pipeline turning green after a controller creates Pods does not necessarily mean the release is finished. A reliable completion milestone typically includes:

- Artifacts and configurations prepared.
- New instances started and passing readiness.
- Traffic shifted according to plan.
- Technical and business metrics staying within thresholds throughout the observation window.
- Decision made to expand or halt.
- Old resources retained or reclaimed per rollback policy.

This total duration can far exceed deployment command execution time because it also includes warm-up, collecting sufficient telemetry samples, waiting for approvals, or retaining the old version.

## 3. Capacity and Cost Estimation Model

### 3.1. Calculating Baseline Capacity

Suppose a service runs `N` replicas. Each replica declares CPU request `c` and memory request `m`. Baseline requested capacity is:

```text
CPU_base    = N × c
Memory_base = N × m
```

This is the requested capacity used by the scheduler to place Pods, not an exact forecast of actual CPU/memory consumption. When calculating headroom, examine requests, limits, peak usage, and shared workloads.

Example: a service has 10 Pods, each requesting 500m CPU and 512 MiB memory:

- Baseline CPU request: 10 × 0.5 = 5 vCPU.
- Baseline memory request: 10 × 512 = 5,120 MiB, roughly 5 GiB.

This is the workload's requested capacity alone. The cluster also needs capacity for system Pods, DaemonSets, other workloads, and scheduling slack to absorb changes.

### 3.2. Calculating Peak Resources During Rollout

A simple estimation model:

```text
Peak rollout capacity
  = capacity of existing instances that must be retained
  + capacity of overlapping new instances
  + deployment system overhead
```

With Rolling Update, Pod count can grow per `maxSurge`. Given `N` desired replicas and `S` maximum surge Pods:

```text
Pod_peak ≈ N + S
```

With `N = 10` and `maxSurge = 2`, a rollout may require up to 12 Pods. If all Pods share the requests from the previous example, estimated peak requests are 6 vCPU and 6 GiB—about 20% above baseline.

With Blue-Green, if keeping all 10 Blue Pods and spinning up 10 Green Pods:

```text
Pod_peak ≈ N_blue + N_green = 2N
```

The example's peak requests could approach 10 vCPU and 10 GiB for the two application groups, excluding overhead. This estimate assumes both environments are sized equally; Green can be provisioned smaller for smoke tests and scaled up before cutover. However, it must be scaled to full capacity before taking live load.

With Canary, you cannot mechanically derive Canary Pod count by multiplying traffic percentage by replica count. If Canary gets 5% of requests, needed Pods depend on peak QPS, request weight, safe per-Pod throughput, and required headroom. A single-Pod Canary group can overload if traffic spikes or certain requests are CPU-heavy.

### 3.3. Sizing Canary Capacity by Load

A practical approach:

```text
QPS_canary = QPS_peak × traffic_weight

Pods_canary =
  ceil(QPS_canary / safe_QPS_per_pod)
```

Where `safe_QPS_per_pod` is the per-Pod throughput measured via load testing at acceptable latency and error rates, not the breaking-point maximum.

Illustrative example:

- Expected peak traffic: 2,000 requests/second.
- Canary weight: 5%.
- Measured safe throughput: 100 requests/second per Pod.

Canary needs roughly `ceil(2,000 × 5% / 100) = 1` Pod by baseline math. In production, more than one Pod may be necessary to survive instance failure, span zones, absorb traffic bursts, and avoid a single point of failure. Also factor in uneven request distribution, long-lived connections, and session affinity.

### 3.4. Estimating Overlap Cost

If an additional resource group has an average hourly cost `C_hour` and is retained for `T` extra hours:

```text
Incremental compute cost ≈ C_hour × T
```

For Blue-Green, if Green is the same size as Blue and kept 2 hours post-cutover, Green's compute cost equals roughly 2 hours of running a full environment (at the assumed unit price). If Blue is retained for 24 hours for rollback, that retention duration must also enter the budget.

A more general model:

```text
Total rollout cost =
  compute overlap
  + network / storage / load balancer
  + observability and delivery tooling
  + operational effort
  + expected cost of downtime or incident
```

Do not double-count resources already in the baseline bill. When comparing strategies, count only **incremental costs relative to steady state**, while separately noting expected disruption costs.

## 4. Recreate: Saving Headroom at the Price of a Service Gap

**How it works:** stops old instances first, then creates new instances. With a Kubernetes Deployment, `strategy.type: Recreate` instructs the controller to stop the old group before creating the new group.

**Resource demand:** usually does not require running two full groups concurrently. This helps when a cluster nears capacity limits or budgets disallow surge. Still, capacity is needed to boot the new group, cover system overhead, and run auxiliary workloads. If the app runs migrations or conversion jobs, those resources still apply.

**Completion time:** execution steps can be short because you do not wait for two groups to coexist or step through traffic ramps. However, user-facing outage time includes stopping old Pods, scheduling, image pulls, startup, warm-up, and readiness. Large images or node shortages lengthen the outage.

**Cost:** low overlapping compute; disruption cost can be high. If the old version must be redeployed after a bad release, operators must wait through another startup and verification cycle.

**Best suited when:**

- Internal apps or batch jobs have an approved maintenance window.
- Workloads can stop completely prior to replacement.
- Resources are tight and downtime has been agreed upon.
- Two versions cannot coexist due to singleton or state locks.

**Unsuitable when:** public services require continuous request handling, transaction systems lack queuing/buffering, or SLAs forbid outages.

Example configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
spec:
  replicas: 4
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      containers:
        - name: worker
          image: registry.example.com/report-worker:v2
```

This manifest illustrates the strategy only. Confirm workers stop fetching jobs, finish or checkpoint in-flight tasks, and never let two processes claim an exclusive resource simultaneously.

## 5. Rolling Update: Buying Headroom to Preserve Serving Capacity

**How it works:** creates new Pods in batches, waits until new Pods are ready, then scales down old Pods. Kubernetes Deployments use `maxSurge` and `maxUnavailable` to govern overlap and allowable replica reduction.

- Higher `maxSurge`: creates more new Pods simultaneously, speeding rollouts at the cost of extra CPU/memory and scheduling slots.
- Higher `maxUnavailable`: allows fewer available Pods during updates, cutting surge demand while reducing serving capacity and raising overload risk.
- `maxUnavailable: 0` helps maintain desired available Pods per controller rules, provided enough resources exist to create new Pods and readiness reflects real serving ability.

Example with 10 replicas, `maxSurge: 2`, and `maxUnavailable: 1`: allows up to 12 Pods total and lets available Pods drop by at most 1 below desired count under corresponding rollout conditions. At 500m CPU and 512 MiB per Pod, surge peak is roughly 6 vCPU and 6 GiB; while one Pod is unavailable, actual serving capacity drops below steady state.

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 2
    maxUnavailable: 1
```

**Resource demand:** higher than Recreate, lower than full Blue-Green. Headroom scales with surge. Add warm-up resources, node autoscaling, and components outside replica counts.

**Completion time:** replaces Pods batch by batch. Duration depends on batch count, scheduling, image pulls, startup, readiness, and `minReadySeconds`. Raising surge can reduce wait cycles, though if the cluster lacks capacity, new Pods sit `Pending` and slow rollouts further. Raising `maxUnavailable` reduces resource demand while serving with fewer replicas.

**Cost:** compute rises during rollout; typically only a fraction of running two full environments. If the cluster must scale nodes for surge, factor in node boot times and billing duration. New nodes may stay alive post-rollout before autoscalers scale back down.

**Best suited when:**

- Stateless services or architectures supporting multi-version coexistence.
- Moderate headroom exists for a subset of new Pods.
- Frequent low-downtime rollouts are required.
- Readiness probes, graceful shutdown, and cross-version API/DB compatibility exist.

**Risks:** rollouts can stall from resource exhaustion; or new Pods report Ready prematurely, taking traffic before warm-up completes. If old and new versions write incompatible data, scaling down old Pods does not make data safe.

## 6. Blue-Green: Paying for Two Environments to Shorten Cutover

**How it works:** keeps Blue serving while deploying Green in parallel. Verify Green, warm it up, and confirm capacity, then switch routing to Green. Retain Blue during an observation window to allow reverting if needed.

**Resource demand:** usually the highest of the four options when both environments run at full scale. If each environment runs 10 Pods, peak approaches 20 Pods for the application alone. Shared resources like DBs, queues, and caches might not double, yet may need extra connections, throughput, or storage while both versions access them.

**Completion time:** cutover itself can be brief since Green is already running and verified. However, total end-to-end deployment duration can be long due to provisioning Green, pulling images, warm-up, smoke tests, and observation windows. If new nodes must be provisioned from scratch, environment prep may dominate total time.

**Cost:** high while both environments run concurrently. Cost scales with Green's size and how long Blue is retained post-cutover. To save cost, spin up a smaller Green for initial checks and scale up before shifting load; never cut over before Green has full peak capacity.

**Best suited when:**

- Critical systems needing a crisp cutover and fast routing-level revert.
- Sufficient quotas/capacity exist to maintain two environments.
- Green can be tested independently before taking live traffic.
- Databases, caches, queues, and contracts stay compatible across both versions during overlap.

**Risks:** shifting 100% traffic can expose all users to bugs if smoke tests fail to mirror live load. Keeping Blue does not guarantee rollback succeeds if Green already altered shared schemas or data.

## 7. Canary: Adding Just Enough Resources to Test Under Live Load

**How it works:** keeps Stable and Canary running concurrently, routing a portion of traffic to Canary. Ramp weights up in steps as metrics pass criteria. Canary can be implemented via Gateway, service mesh, ingress controller, or cloud load balancer supporting traffic splitting.

**Resource demand:** typically lower than Blue-Green since Canary initially only needs capacity for a fraction of load. Still, never size Pods by traffic percentage alone while ignoring throughput, skewed load, redundancy, and zone distribution. Stable must keep enough capacity for the bulk of traffic and handle 100% load on rollback.

Example: if Canary receives 5% of requests, determine peak QPS and how many requests each Pod handles within SLO. After dropping Canary back to 0%, Stable must absorb 100% of load without exceeding capacity.

**Completion time:** deploying Canary Pods can be fast, yet total release duration stretches across observation windows at each step, e.g. 5% → 25% → 50% → 100%. Low traffic demands longer holds for adequate samples. Upon severe bugs, early-halt procedures save time and limit blast radius.

**Cost:** initial extra compute is lower than Blue-Green, though routing infrastructure, per-version metrics, cohort splitting, and progressive delivery operations add cost. Leaving a Canary running for hours to gather samples still accrues time-based compute cost.

**Best suited when:**

- Bugs only surface under real traffic or specific user cohorts.
- Reliable metrics exist and can distinguish Stable from Canary.
- Traffic can be controlled by weight or cohort.
- Canary can drop to 0 quickly and Stable can bear full load.

**Risks:** a small traffic percentage does not mean small impact if the new version writes bad data to shared resources. Too small a Canary lacks statistical significance; too large a Canary defeats blast-radius containment.

## 8. Comparing the Four Strategies Across Three Constraints

| Strategy | Overlap Headroom/Capacity | Incremental Compute Cost | Cutover Time | Total Rollout Duration |
|---|---|---|---|---|
| **Recreate** | Low; stops old before creating new | Low during replacement | Incurs outage gap while starting new version | Execution steps can be short, yet service outage is long |
| **Rolling Update** | Moderate; depends on `maxSurge` and `maxUnavailable` | Low to moderate, plus node autoscaling if needed | Incremental per readiness | Depends on batch count and wait per batch |
| **Blue-Green** | High; typically nearly two full sets | High while keeping both environments | Can be very brief once Green is ready | Provisioning and testing Green can lengthen total time |
| **Canary** | Low to moderate; per actual Canary group capacity | Low initially, grows with weights and hold duration | Step-by-step by weights | Can be long due to observation windows and decision gates |

This table reflects general tendencies. Real outcomes depend on new version size, Pod placement, live load, routing architecture, provisioning speed, and old-version retention time.

### Do Not Confuse Cutover Time with Completion Time

For instance, Blue-Green can switch routes in seconds once Green is ready, yet require 20 minutes to provision nodes, 8 minutes to warm up, 5 minutes for smoke tests, and 30 minutes of observation. The end-to-end process is far longer than the route switch itself.

Canary may take mere minutes to update weights, yet if four steps each require 15 minutes of observation, observation windows alone take an hour. That duration is an intentional part of risk control.

## 9. Quantitative Example: 10-Pod Service

Suppose `checkout-api` runs 10 Pods, each requesting 500m CPU and 512 MiB memory. Baseline requested capacity is 5 vCPU and roughly 5 GiB. Operations needs to deploy `v2`, maintain availability, and complete cutover within 30 minutes.

Numbers below are illustrative comparisons; they exclude system Pods, DaemonSets, node overhead, databases, caches, networking, and node-failure buffers.

| Option | Assumed Peak Pods | App CPU Request | App Memory Request | Notes |
|---|---:|---:|---:|---|
| Recreate | 10 after stopping old group | 5 vCPU | ~5 GiB | Zero overlapping group; accepts outage during swap |
| Rolling, surge 2 | 12 | 6 vCPU | ~6 GiB | Needs +20% app capacity during peak |
| Full Blue-Green 10+10 | 20 | 10 vCPU | ~10 GiB | Needs nearly double app capacity while keeping both groups |
| Canary 1 Pod | 11 | 5.5 vCPU | ~5.5 GiB | Valid only if 1 Pod handles Canary QPS with proper redundancy |

A single Canary Pod in the table is a rough calculation, not a production recommendation. If at least two Canary replicas are needed for instance fault tolerance or multi-zone spread, peak hits 12 Pods—similar to Rolling surge 2. However, their goals differ: Rolling swaps replicas in batches, while Canary maintains a separate backend for traffic control.

### Time Calculation Against the Same Deadline

Assume provisioning a new group takes 8 minutes, startup/warm-up takes 5 minutes, and health/smoke tests take 3 minutes:

- Recreate: stopping old group plus provision/startup/health takes at least 16 minutes; during most of that window the service may be down. Rollback needs additional time.
- Rolling: with 5 batches averaging 3 minutes each to create, ready, and stabilize, total time can reach ~15 minutes; batches may vary. If nodes lack capacity, time increases.
- Blue-Green: 8 min provision + 5 min warm-up + 3 min test = 16 minutes pre-cutover; cutover is short, followed by observation. Pre-provisioning Green reduces time-to-cutover.
- Canary: creating the backend takes 16 minutes, followed by observing 5%, 25%, 50%, 100%. If the first three windows take 5 minutes each, time to 100% adds 15 minutes.

The example shows a strategy can finish cutover quickly while total release time still exceeds 30 minutes. Clarify whether the deadline applies to **bringing the new version online**, **shifting 100% traffic**, or **completing observation and reclaiming old resources**.

## 10. Factors That Frequently Skew Estimates

### 10.1. CPU and Memory Requests Do Not Reflect Peak Usage

If requests sit far below peak usage, the scheduler can pack too many Pods onto one node. During rollout, newly warming Pods contend for CPU/memory. Measure p95/p99 usage and check container limits instead of relying on daily averages.

### 10.2. Autoscalers Have Latency

When surge creates `Pending` Pods, Cluster Autoscaler or cloud node provisioning takes time to add machines. Image pulls, volume attaches, daemon startup, and node registration all delay rollouts. Never treat autoscaled capacity as instantaneous.

### 10.3. Resource Quotas and Cloud Limits

Namespaces can run out of Pod/CPU/memory quotas; cloud accounts can hit instance, IP, load balancer, or disk caps. Having physical cluster capacity while lacking quota still stalls rollouts.

### 10.4. Readiness and Warm-Up

Overly loose readiness admits traffic before caches or connections are warm, spiking latency. Overly strict readiness can stall rollouts indefinitely when dependencies jitter. Measure actual startup durations and set grounded timeouts/thresholds.

### 10.5. Shared Resources

Two versions running concurrently can multiply DB connections, queue consumers, cache misses, log volume, and traces. If each Pod opens 20 connections, going from 10 to 20 Pods doubles connections. Databases or downstream services may bottleneck before application CPU maxes out.

### 10.6. Retaining Old Versions Too Long

Keeping Blue or Stable aids rollback, yet extends compute costs and can leave old versions interacting with new data. Set retention deadlines, rollback-window exit criteria, and resource teardown procedures.

## 11. Selecting a Strategy by Constraints

| Key Constraint | Initial Selection Direction | What to Verify |
|---|---|---|
| Zero headroom, downtime acceptable | **Recreate** | Outage duration, handling in-flight jobs, restarting old version |
| Small headroom, some surge affordable | **Rolling Update** with low surge | Minimum capacity, per-batch time, readiness, and version compatibility |
| Spare budget/capacity, fast cutover and clear revert needed | **Blue-Green** | Green handles peak load, Blue retention cost, schema compatibility |
| Need live-traffic validation with strong telemetry | **Canary** | Canary capacity/samples, Stable handles 100%, observation window |
| Tight deadline but missing telemetry or untested rollback | **Do not accelerate rollout** | Complete health checks, metrics, capacity, and runbook first |

Decision-making principles:

- Start with **hard constraints**: maximum downtime, budget, quotas, deadlines, and load levels.
- Size for peak rollout capacity, not steady-state capacity.
- Estimate time to true completion, including observation and rollback buffers.
- Factor expected disruption cost into comparisons; never compare Pod CPU pricing alone.
- Pick the simplest strategy that meets all constraints and required recoverability.
- If capacity cannot support Blue-Green, use Rolling or Canary; if the Canary backend requires many replicas, real costs may approach Rolling.
- Never trim headroom so tightly that a single Pod or node failure breaks the entire rollout.

## 12. Hands-On Exercise: Budgeting and Validating a Rollout

**Scenario:** `checkout-api` currently runs 10 Pods. Each Pod requests 500m CPU and 512 MiB memory. Peak traffic is 2,000 requests/second. Load tests show one Pod safely handles 100 requests/second within current SLOs. The team wants to release `v2`; budget allows at most a 25% compute increase during rollout, cutover deadline is 30 minutes, and maximum allowable downtime is 1 minute.

### Tasks

1. Calculate baseline requested capacity for 10 Pods.
2. For Rolling Update `maxSurge: 2`, calculate peak Pods/CPU/memory and percentage increase over baseline.
3. For Blue-Green with two 10-Pod groups, calculate peak and compare against the 25% budget cap.
4. For a 5% Canary, calculate Canary QPS and minimum Pods at 100 safe QPS/Pod. Propose a practical replica count accounting for single-Pod failure and zone spread.
5. Calculate minimum Stable Pods needed to handle full peak traffic if Canary drops to 0. Compare against the current 10 Pods.
6. Estimate total time per strategy from provisioning to cutover and observation windows. Indicate which milestones fit within the 30-minute deadline.
7. Choose a strategy meeting budget, downtime, and deadline; state remaining assumptions and risks.

### Solution Hints

- Baseline capacity: 5 vCPU and roughly 5 GiB memory requested.
- Rolling surge 2: 12 Pods, 6 vCPU, roughly 6 GiB; +20%, fitting inside the 25% compute budget unless extra overhead exceeds the remaining 5%.
- Blue-Green 10+10: 20 Pods, 10 vCPU, roughly 10 GiB; +100%, exceeding the 25% cap.
- Canary 5%: 100 QPS, needing at least 1 Pod theoretically; surviving one Pod failure requires at least 2 Pods, and multi-zone spread may require more.
- Stable must bear 2,000 QPS on rollback. At 100 QPS/Pod, at least 20 Pods are needed if safe throughput remains constant. The current 10 Pods only offer 1,000 QPS theoretical capacity under these assumptions, meaning the team must increase Stable capacity, shed load, or prove via load testing that real QPS/Pod differs. Key insight: **a small Canary does not make rollback safe if Stable cannot carry full traffic.**
- Rolling with 12 Pods adds only 20%, yet if `v2` fails, Stable Pods may fall short at peak unless prior capacity is retained/restored appropriately. Plan rollback capacity carefully.

### Recording Table Template

| Criterion | Recreate | Rolling | Blue-Green | Canary |
|---|---|---|---|---|
| Peak Pods/CPU/memory | | | | |
| Compute increase % | | | | |
| Time to Ready | | | | |
| Time to cutover | | | | |
| Observation window | | | | |
| Expected downtime | | | | |
| Rollback capacity | | | | |
| Overlap cost | | | | |
| Stop conditions | | | | |

Upon finishing, explain why the option with the lowest incremental compute does not necessarily have the lowest total cost, and why fast cutover time does not mean fast end-to-end release time.

## 13. Pre-Finalization Checklist

- [ ] CPU/memory requests and actual peak usage measured, not just averages.
- [ ] Surge or Green/Canary replica counts calculated.
- [ ] Node allocatable capacity, quotas, IPs, storage, and autoscaling checked.
- [ ] Capacity accounted for DB connections, caches, queues, and downstreams.
- [ ] Stable/Blue verified capable of absorbing full load on rollback.
- [ ] Deadline clarified as Ready, 100% cutover, or end of observation.
- [ ] Startup, warm-up, health check, smoke test, and observation times budgeted.
- [ ] Old-resource retention cost and expected downtime cost calculated.
- [ ] Rollout stop thresholds set per SLO and business metrics.
- [ ] Rollback tested with compatible schemas and data.

**Conclusion:** choosing a deployment strategy is a balancing act among overlapping capacity, total cost, and time to a safe release state. Recreate saves headroom while accepting disruption; Rolling uses moderate surge for gradual replacement; Blue-Green buys capacity for rapid cutover and clear fallback; Canary uses a small cohort to test under live load while demanding telemetry and strong Stable capacity. The right choice rests on peak load, real quotas, observation time, resource retention costs, and proven rollback capability.
