# Choosing Instance Allocation Policies Across Multiple Availability Zones on Alibaba Cloud

> **Chapter:** Compute Scaling and Selection
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Scope:** Learn how to build and operate applications on Alibaba Cloud—from accounts, access control, VPC, ECS, OSS, and databases to containers, serverless, and event integration. Practice designing secure, scalable, observable, and cost-controlled infrastructure.

A Spring Boot application serving customers from an ECS group on Alibaba Cloud must withstand an Availability Zone (AZ) running out of instances, losing connectivity, or becoming temporarily unavailable. Simply selecting two vSwitches in two AZs **is not enough**: if Auto Scaling prioritizes one vSwitch first, all ECS instances may still be created in a single AZ until that AZ runs out of stock. Conversely, forcing strict even balancing can cause scale-out requests to be rejected when one AZ lacks resources even though the other AZ still has capacity.

Thus, the practical question is not "should we pick two or three AZs?", but rather: **when adding or removing instances, what principle does Alibaba Cloud Auto Scaling (ESS) follow to allocate them, and how well does that principle fit our availability, provisioning, and cost priorities?**

This lesson focuses on **ECS-type scaling groups in a VPC**, explaining the four `MultiAZPolicy` policies—`PRIORITY`, `BALANCE`, `COST_OPTIMIZED`, and `COMPOSABLE`—as well as combining vSwitches, ALB, instance types, Spot, and failure testing. Instance counts, CIDRs, CPU numbers, and lab settings are **illustrative examples**, not forecasts of actual AZ provisioning capacity or real pricing.

## 1. Learning outcomes

After this lesson, learners can:

1. Explain differences among **Region**, **Availability Zone**, **VPC**, **vSwitch**, **ECS instance**, **scaling group**, and **ALB server group**.
2. Correctly interpret `MinSize`, `MaxSize`, `DesiredCapacity`, instance configuration/launch template, and `MultiAZPolicy`.
3. Distinguish **Priority**, **Distribution Balancing**, **Cost Optimization**, and **Custom Combination** allocation strategies, including applicability rules.
4. Explain the `BalancedBestEffort` and `BalancedOnly` modes, the role of `AutoRebalance`, and per-AZ stockout risks.
5. Select policies for applications prioritizing **HA**, **capacity fulfillment**, or **cost**; explain trade-offs with Spot/preemptible instances.
6. Build a scaling group across multiple vSwitches/AZs, integrate it with ALB and private data services, and plan capacity for a single-AZ failure.
7. Observe scale-out/scale-in, per-AZ distribution, drain behavior, and rebalancing without confusing "enough total instances" with "healthy service."
8. Write a pre-production checklist, an ALLOW/DENY/success-failure test matrix, and a safe rollback plan.

## 2. Starting scenario: six ECS instances for an API

A team deploys a Spring Boot API as follows:

- Internet clients connect over HTTPS via an **Internet-facing Application Load Balancer (ALB)**.
- ALB forwards requests to API ECS instances on internal port `8080`.
- ECS instances are managed by Auto Scaling, run the same application image/version, and store no session state on local disks.
- Persistent state lives in **RDS** and files in **OSS**; sessions or caches can move to an appropriate shared store.
- The team plans to maintain **6 ECS** normally, scaling up to **12 ECS** under peak load.
- The VPC has two private vSwitches: `vsw-app-a` in Zone A and `vsw-app-b` in Zone B.

Under normal load, the ideal distribution may be:

| Zone | Initial ECS count | Workload |
|---|---:|---|
| Zone A | 3 | Spring Boot API, health check OK |
| Zone B | 3 | Spring Boot API, health check OK |
| **Total** | **6** | One ALB distributes traffic across both Zones |

However, a **3 + 3 split does not happen automatically just because the scaling group has two vSwitches**. You must pick the right allocation policy. If **Priority** is selected with vSwitch A listed first, the system may create **6 + 0** whenever Zone A has available capacity.

This is a **capacity placement** problem. A separate problem is **when to scale out/in** (driven by CPU, QPS, schedules, or target tracking). Never confuse the two concepts.

## 3. Multi-AZ foundation and an instance's path

### 3.1. Region, AZ, VPC, and vSwitch

- **Region:** logical deployment location of Alibaba Cloud services; one Region can contain multiple Zones.
- **Availability Zone:** an infrastructure unit isolated at the provider-designed level. Multi-AZ distribution reduces single-location dependency, though not all Region-level risks or shared dependencies vanish.
- **VPC:** virtual network within a Region with CIDRs, routes, and connectivity policies.
- **vSwitch:** subnet belonging to **one AZ**; every ECS created in that vSwitch resides in that vSwitch's AZ.
- **Auto Scaling group (ESS):** logical group managing ECS/ECI instance counts via configurations and scaling activities. An ECS group in a VPC can select **multiple vSwitches** in the same VPC to launch machines across multiple AZs.
- **Scaling configuration or Launch Template:** defines ECS type, image, disks, security group, RAM role, and bootstrap for **new instances**.
- **Scaling policy (`MultiAZPolicy`):** determines how ESS selects **AZ/vSwitch/instance type/cost** during scaling. It is not a rule setting CPU thresholds.

An ECS scaling group binds to **one VPC**; all vSwitches chosen by the group must belong to that same VPC. The VPC selected at group creation **cannot be changed via normal scaling group edits**, so finalize CIDR/Region/VPC decisions upfront.

### 3.2. Reference architecture

```mermaid
flowchart TB
    Internet["Internet clients"] -->|"HTTPS :443"| ALB["Multi-AZ ALB\nListener + Health Check"]
    ESS["ECS Auto Scaling Group\nMin / Desired / Max\nMultiAZPolicy"] -.->|"Create / remove ECS"| A
    ESS -.->|"Create / remove ECS"| B
    subgraph VPC["VPC Region X"]
      subgraph AZA["Zone A"]
        A["vsw-app-a\nECS API A1, A2, A3"]
      end
      subgraph AZB["Zone B"]
        B["vsw-app-b\nECS API B1, B2, B3"]
      end
      DB["RDS HA / private endpoint"]
    end
    ALB -->|"Traffic to healthy backends"| A
    ALB -->|"Traffic to healthy backends"| B
    A --> DB
    B --> DB
    A --> OSS["OSS private + RAM role"]
    B --> OSS
```

In practice, ESS launches ECS from the launch template/config and registers or deregisters them with the **ALB server group** when linked; ALB health checks govern which backends receive traffic. ESS and ALB hold distinct responsibilities:

| Component | Responsibility |
|---|---|
| ESS | Maintains and adjusts ECS count/capacity, selecting provisioning sources per policy |
| vSwitch/AZ | Determines where instances get private IPs and run physically |
| ALB | Distributes requests to backends per listeners, server groups, and health |
| ECS | Runs the application/agents and serves requests once ready |
| RDS/OSS | Provides durable storage independent of terminated ECS disks |
| CloudMonitor | Measures CPU/QPS/metrics; triggers configured alarms/rules |

**Note:** spreading ECS across two AZs is only part of fault tolerance. ALB must span multiple Zones appropriately, RDS needs its own HA/recovery, the app must be stateless, and startup/registration/drain flows must work cleanly. Never declare "production HA" based solely on vSwitch count.

## 4. Two commonly confused decision axes

There are two independent decision axes:

**Axis A — *When* do we change the instance count?**

- `MinSize`: minimum floor to maintain.
- `MaxSize`: upper limit.
- `DesiredCapacity`: target capacity/instance count when that feature is enabled.
- Scaling rules: simple, step, target tracking, predictive (depending on group type).
- Triggers: scheduled tasks or CloudMonitor event-triggered tasks.
- Cooldown, instance warmup, thresholds, and health checks: govern scaling speed and behavior.

**Axis B — *Where and what kind* of instances do we add/remove?**

- Which **vSwitch** among configured AZs to select.
- Which **instance type** among eligible types to select.
- Whether to pick **Spot/preemptible** or **pay-as-you-go**.
- During scale-in, which instance type/Zone to release first.
- Whether to proactively **rebalance** when AZs become imbalanced.

`MultiAZPolicy` sits on **Axis B**. A scaling group can have flawless autoscaling triggers yet still pile all ECS into one AZ under a **Priority policy**. Conversely, picking **BALANCE** will not make a group auto-scale on high CPU without scaling rules/triggers or DesiredCapacity adjustments.

## 5. Four multi-AZ ECS allocation policies

Alibaba Cloud Auto Scaling offers these policies for **ECS-type scaling groups in a VPC**:

| Console policy | API `MultiAZPolicy` | Instance selection logic | Suitable scenarios |
|---|---|---|---|
| **Priority** | `PRIORITY` | Prioritizes vSwitches in configured order; tries next vSwitch only when capacity is lacking | Preferring a primary AZ for data locality, latency, or controlled placement |
| **Distribution Balancing** | `BALANCE` | Aims to distribute ECS evenly across selected AZs, with fallback or balanced-only modes | Stateless web/API prioritizing multi-AZ availability |
| **Cost Optimization** | `COST_OPTIMIZED` | Prioritizes instance types with lowest **vCPU unit price** and/or Spot per config; scale-in tends to remove pricier machines first | Batch/stateless workloads tolerating placement shifts to cut costs |
| **Custom Combination** | `COMPOSABLE` | Customizable mix of AZ balancing, pay-as-you-go/Spot ratios, instance type order, or price | Workloads balancing HA with cost control and baseline capacity |

**Scope:** `MultiAZPolicy` is configurable for **ECS + VPC**. For **ECI-type scaling groups**, the default policy is Priority and the full ECS customization suite does not apply directly. If a group backs ACK, do not assume this ESS policy replaces Kubernetes Pod scheduling and topology constraints.

### 5.1. Quick selection table

| Priority objective | Starting choice | Trade-offs to accept/control |
|---|---|---|
| Relatively even Zone split while still trying to hit total count | `BALANCE` + `BalancedBestEffort` | Temporary Zone skew when one AZ lacks capacity |
| Preserve Zone ratio strictly, reject skewed fallback | `BALANCE` + `BalancedOnly` | Scale-out may miss Desired/Min if a target Zone lacks stock |
| Proactively restore balance after Zone skew | `BALANCE` + `BalancedOnly` + `AutoRebalance` (where suitable) | Extra instance churn; check capacity and disruption |
| Prefer one Zone with others as provisioning fallback | `PRIORITY` | Normally packs most capacity into the priority Zone |
| Mostly cheap, fast-scaling workloads | `COST_OPTIMIZED` | Price fluctuations, Spot reclaims, no AZ-balance guarantee |
| On-Demand baseline + Spot burst while preserving AZ balance | `COMPOSABLE`, `AzBalance=true`, and mix params | More complex; test rules, quotas, types, and scale-in |

These are **design heuristics**, not provisioning guarantees if the account exhausts quotas, vSwitches run out of IPs, or AZs lack stock.

## 6. Priority: allocation by vSwitch order

With `PRIORITY`, vSwitches follow a prioritized list. Auto Scaling launches ECS first in the Zone of the first vSwitch; if provisioning fails due to capacity or other constraints, it tries the next Zone.

Example:

```text
VPC: vpc-app
VSwitchIds.1 = vsw-app-a   (Zone A, priority 1)
VSwitchIds.2 = vsw-app-b   (Zone B, priority 2)
DesiredCapacity = 6
MultiAZPolicy = PRIORITY
```

While Zone A has stock and IPs, the group can reach **6 ECS in A, 0 ECS in B**. If Zone A cannot launch more, ESS tries Zone B to meet total capacity. Having "two vSwitches" does not guarantee balance.

### 6.1. When does Priority make sense?

- The app is highly latency-sensitive to resources hosted in one specific Zone and accepts instance concentration risk.
- You intentionally want a preferred Zone first for resource placement or capacity planning.
- The workload does not require **even distribution** for Zone fault tolerance, yet wants a **secondary provisioning option** if the primary Zone runs out of stock.

### 6.2. Why not default to Priority for every production API?

If all six ECS live in Zone A, a Zone A outage removes **100% of backends** simultaneously. ESS must then launch instances in B subject to remaining capacity, run bootstrap, pass health checks, and register with ALB—none of which happens instantaneously.

For systems requiring single-AZ fault tolerance with low RTO, **Priority is not a straightforward way to maintain pre-distributed capacity**. Do not mistake Priority's provisioning fallback for full disaster recovery.

## 7. Distribution Balancing: spreading instances evenly across AZs

`BALANCE` aims to **distribute ECS evenly** across the AZs attached to the scaling group. With two Zones and DesiredCapacity = 6, the usual target is **3 + 3**. With three Zones and DesiredCapacity = 8, it may aim for **3 + 3 + 2** when every Zone provisions cleanly. Actual counts depend on inventory, instance types, IPs, scaling state, existing instances, and balance mode.

### 7.1. BalancedBestEffort — prioritizing instance count completion

`BalancedBestEffort` (*Best-effort Delivery*, default for `BALANCE`):

- ESS attempts even distribution first.
- If a Zone cannot launch an instance due to resource limits, ESS **falls back to another Zone** to meet requested capacity.
- Placement may become **skewed** away from 50/50, trading symmetry for a better chance of hitting total ECS count.

Example: group needs 6 ECS; Zone A temporarily runs out of eligible types while Zone B has stock:

| Moment | Zone A | Zone B | Interpretation |
|---|---:|---:|---|
| Normal | 3 | 3 | Balanced |
| Need +2 and A is out of stock | 3 | 5 | System aims for total 8, accepting skew |
| A recovers | 3 | 5 | **Do not assume** machines automatically migrate back to 4 + 4; check policy/rebalance |

When total machine count matters more than exact per-AZ parity, `BalancedBestEffort` is usually a pragmatic starting choice for stateless APIs.

### 7.2. BalancedOnly — prioritizing balance constraints

`BalancedOnly` specifies **no fallback to other Zones** when provisioning into the Zone needed for balance fails.

For example, with 3 ECS in A and 3 in B wanting +2, if A cannot provision, the group may **not complete** the full expected scale-out even if B has stock. This prevents increasing Zone skew merely to reach total count.

Trade-off comparison:

| Criterion | BalancedBestEffort | BalancedOnly |
|---|---|---|
| Priority on hitting total capacity | Higher when other Zones have capacity | Lower when one Zone lacks stock |
| Preserving even balance | Best-effort goal | Stricter constraint |
| Can fall back to another Zone | Yes | No |
| Suited for | Needing availability and full backend count on spikes | Strict placement parity, tolerating scale-out shortfalls |
| Primary risk | Zone skew enlarges blast radius | Instance shortfall despite aggregate multi-Zone capacity |

**Do not call BalancedOnly an "HA guarantee."** Failing to launch enough machines can still degrade performance and load capacity. Meeting SLAs still requires reserve headroom and incident contingencies.

### 7.3. AutoRebalance and manual rebalance

Per current API specs, `AutoRebalance` takes effect when:

```text
MultiAZPolicy = BALANCE
BalanceMode = BalancedOnly
AutoRebalance = true
```

When Zones become imbalanced, ESS can proactively redistribute capacity; under `BalancedBestEffort`, do not assume toggling an AutoRebalance checkbox behaves identically to BalancedOnly. Verify active conditions in current version docs.

If a group becomes skewed after a stockout, Alibaba Cloud offers the **`RebalanceInstances`** API (and console rebalance features where supported) to replace older ECS with new ones in target Zones. Key rules to note:

- Group must be **Enabled**, use **VPC**, use **`BALANCE`**, and span **at least two AZs**.
- Rebalance is **not** a "live-migrate ECS across AZs" command; it provisions replacement instances first, then releases old ones.
- One rebalance operation replaces up to **20 ECS** per documentation limits; larger fleets must be batched.
- Near `MaxSize`, the system may **temporarily exceed `MaxSize` by up to 10%** to spin up replacements.
- Even though docs describe creating new instances before releasing old ones, **the app still needs real health checks, session draining, and readiness**. Never assume zero user errors if bootstrap or Zone-specific data paths fail.

Because rebalance replaces live servers, set **churn limits, monitor ALB and data ports**, and run off-peak unless tested in production.

## 8. Cost Optimization: prioritizing price over balanced placement

`COST_OPTIMIZED` prioritizes ECS selection by **unit vCPU price** across eligible instance types. With configurations supporting Spot/preemptible instances, it can create Spot first and fall back to pay-as-you-go if allowed. During scale-in, higher-vCPU-price instances may be removed first.

This policy shows clear benefit only when the scaling configuration permits **multiple instance types** or **Spot instances**. With a single ECS type, cost-optimization flexibility is minimal.

### 8.1. What risks do Spot/preemptible instances carry?

- Spot instances can be **reclaimed** as market prices, inventory, or service conditions shift.
- A cheap Zone with scarce supply is unsuitable for always-on critical workloads.
- Putting most of the baseline on Spot risks simultaneous reclaims or slow replacements.
- Before using Spot, apps must be stateless with graceful shutdown, retries/idempotency, and external queues/data stores.

Key Cost Optimization parameters:

| Setting | Meaning |
|---|---|
| **Minimum Number of Pay-as-you-go Instances** / `OnDemandBaseCapacity` | Minimum baseline pay-as-you-go ECS count |
| **Percentage of Pay-as-you-go Instances** / `OnDemandPercentageAboveBaseCapacity` | On-Demand ratio for capacity above the baseline |
| **Lowest Cost Instance Types** / `SpotInstancePools` | Number of lowest-priced instance type pools considered/distributed across |
| **Supplemental Spot Instances** / `SpotInstanceRemedy` | Attempts to launch replacements ahead of expected reclamation notices |
| **Use Pay-as-you-go to Supplement Spot** / `CompensateWithOnDemand` | Falls back to On-Demand if Spot capacity is unavailable |
| **Replace Pay-as-you-go with Spot** | Option to swap supplemental On-Demand instances back to Spot when eligible |

**Pricing note:** "cheapest per vCPU" does not equal "cheapest per processed request." A 4-vCPU machine starved of RAM, slow disk, or network bandwidth can yield a **higher** cost per request than a pricier type. Spot prices vary by type, Zone, and time. Benchmark app performance and estimate using live regional pricing.

### 8.2. When should you prefer COST_OPTIMIZED?

- Image processing batches and queue-backed retryable tasks.
- CI runners, short-lived jobs, and non-urgent analytics.
- Stateless APIs with a steady pay-as-you-go baseline and Spot-tolerant burst capacity, **while understanding that price optimization does not prioritize AZ balance**.

If you need "both tight AZ balance and cost bounds," look at `COMPOSABLE` next.

## 9. Custom Combination: combining AZ balance and cost

`COMPOSABLE` allows combining:

- `AzBalance`: balances capacity across selected AZs.
- `OnDemandBaseCapacity`: minimum On-Demand count.
- `OnDemandPercentageAboveBaseCapacity`: On-Demand share above baseline.
- `AllocationStrategy`: selects instance types by **`priority`** or **`lowestPrice`**.
- `SpotAllocationStrategy`: Spot-specific strategy where supported.
- `SpotInstancePools`: lowest-price pools when using eligible strategies.
- Supported supplemental/replacement Spot options per API/console.

Example API requirement: **4 pay-as-you-go ECS baseline** (2 AZs × 2), with burst capacity split **50% On-Demand and 50% Spot**, distributed across Zones A/B.

```text
MultiAZPolicy = COMPOSABLE
AzBalance = true
OnDemandBaseCapacity = 4
OnDemandPercentageAboveBaseCapacity = 50
AllocationStrategy = priority
SpotAllocationStrategy = lowestPrice
```

**This is a planning model, not a guarantee of exact ratios at all times.** Due to Spot stockouts and fallbacks, On-Demand counts may rise above the target ratio, and AZ balance remains subject to per-Zone stock.

API parameter defaults **differ by policy**, and console tables do not always display identical defaults as the API. Cross-check the `ModifyScalingGroup` API docs for your version instead of copying one formula blindly across accounts.

### 9.1. Pros and cons

**Benefits:** guarantees a steady baseline, leverages Spot for elastic bursts, maintains multi-AZ distribution intent, and adapts when one instance type runs scarce.

**Operational overhead:** many interacting parameters make stockout behavior harder to predict; requires tracking actual counts by AZ/Spot/On-Demand and testing every scale-in scenario. Never toggle every option assuming you automatically get both HA and lowest cost.

## 10. Preparing vSwitches, instance types, and networking properly

### 10.1. Example IP addressing plan

Reference VPC `10.52.0.0/16` in a Region with Zones A/B. Create only if CIDRs do not conflict with existing VPCs, IDCs, CENs, or peer networks.

| Role | AZ | vSwitch | CIDR | Status |
|---|---|---|---|---|
| Public ingress | A | `vsw-ingress-a` | `10.52.0.0/24` | ALB matching network type/Zone |
| Public ingress | B | `vsw-ingress-b` | `10.52.1.0/24` | ALB matching network type/Zone |
| Private application | A | `vsw-app-a` | `10.52.10.0/24` | Scaling group ECS instances |
| Private application | B | `vsw-app-b` | `10.52.11.0/24` | Scaling group ECS instances |
| Private data | A | `vsw-data-a` | `10.52.20.0/24` | RDS/data per service capabilities |
| Private data | B | `vsw-data-b` | `10.52.21.0/24` | Data HA if service supports it |

**Never place backend ECS in public ingress vSwitches** if they only serve traffic through ALB. Bind the scaling group to `vsw-app-a` and `vsw-app-b` so new ECS receive private IPs and inherit app SGs. If a vSwitch runs out of free IPs, ESS fails even when the Zone still has compute stock.

### 10.2. Instance types and capacity pools

A single AZ does not always stock every instance type:

- Permit **multiple equivalent instance types** after benchmarking CPU/RAM/network to improve scale-out success.
- Do not pick machines solely by family name. Spring Boot depends on throughput, heap, GC, bandwidth, and disk IOPS; measure real latency and throughput.
- Candidate instance types must be available in **the vSwitches' Zones** and match image/disk/security requirements.
- Verify ECS quotas, scaling group limits, EIPs, ENIs/IPs, RAM roles, and load balancer capacity.
- If using **weighted capacity** instance types, capacity accounting differs from raw machine count: a larger ECS contributes multiple capacity units. Verify what `MinSize/DesiredCapacity` mean in weighted mode so you do not mistake "6 capacity units" for "6 machines."

Alibaba Cloud Auto Scaling API docs for `VSwitchIds.N` commonly cap the list at **up to five vSwitches** in APIs using that parameter; check current API versions and quotas before use. All vSwitches must still reside in **the same VPC**.

### 10.3. Externalizing data and sessions from ECS

A scaling group can launch or release ECS at any time per policy. Therefore:

- Store transactions in **RDS/ApsaraDB**, accessed over private endpoints and proper whitelists/SGs.
- Store objects in **OSS** via RAM instance roles and appropriate endpoints; never bake long-lived AccessKeys into images.
- Store shared sessions/caches in appropriate systems like Tair/Redis as needed, never `localhost`.
- Ship application logs to **SLS**; never keep logs solely on local disks of releasable ECS instances.
- Use versioned startup scripts/images, health endpoints, and idempotent deploy steps so new ECS behave identically to existing ones.
- Keep secrets in managed secret stores; never embed passwords in launch templates/user-data.

When associating a scaling group with supported ESS database types, Auto Scaling can **automatically add new instances' private IPs to database whitelists** within service limits. Even with integration enabled, verify effective whitelists, update timing, and DB permissions. Never open `0.0.0.0/0` on RDS just because a new instance fails to connect.

## 11. Designing enough capacity for a single-AZ failure

### 11.1. "3 + 3" does not automatically survive losing a Zone

Suppose the app needs **6 identical ECS** to meet peak SLOs. Normally, `BALANCE` places 3 ECS in A and 3 in B. If A fails completely, only 3 ECS remain in B.

| State | Zone A | Zone B | Remaining | Relative to 6-ECS requirement |
|---|---:|---:|---:|---|
| Normal | 3 | 3 | 6 | Sufficient |
| Zone A fails, before replacement | 0 | 3 | 3 | Short by 3 |
| ESS launches 3 more in B and app readies | 0 | 6 | 6 | Sufficient if B has stock/IPs/quotas |
| B lacks matching instance types | 0 | 3–5 | 3–5 | Potentially still short |

**Implication:** Distribution Balancing lowers the risk of losing every backend in an AZ outage, yet **does not guarantee instant full capacity when a Zone fails**. Define RTO, temporary overload tolerance, baseline count, scale-out limits, and reserve provisioning options.

### 11.2. Two resilience capacity strategies

**Strategy A — Permanent headroom (hot capacity):** if full traffic must survive a Zone failure instantaneously, each surviving AZ must hold enough capacity to carry the whole load. With two Zones and a 6-machine requirement, this means roughly **6 ECS/Zone** (12 total) pre-incident, before extra margins or instance-type variance. Higher cost, minimal reliance on provisioning speed.

**Strategy B — Reactive recovery scaling:** run 3 + 3 normally and scale up in the surviving Zone when an AZ fails. Lower steady-state cost, but incurs **provisioning, bootstrap, health check, ALB registration time, and stock availability risk**. Viable if SLOs tolerate brief degradation or requests can queue.

**Zone stock availability is never deterministic**; setting MaxSize = 12 does not reserve 12 ECS. For strict SLOs, evaluate capacity reservations or alternative provisioning strategies based on service terms and budget rather than assuming ESS can always buy machines on demand.

### 11.3. Balancing across three AZs

If the Region supports three AZs and the workload benefits from a smaller blast radius, bind vSwitches in A/B/C. With 9 ECS, target placement is 3 + 3 + 3. Losing A leaves 6/9 (~67%) before scale-out.

Three AZs cut single-Zone capacity loss compared to two AZs, but add architectural/cost factors: cross-AZ traffic, database latency, vSwitch/IP pools, and per-Zone instance type availability. Avoid three AZs if one Zone lacks required instance types or if data dependencies remain single-AZ without a solution.

### 11.4. Health checks do not replace capacity planning

ALB can stop routing to unhealthy backends and ESS can launch replacements per config, yet:

- If **all RDS** sits in a single Zone without HA, APIs in the surviving Zone still fail.
- If **bootstrap** pulls packages from one location or DNS relies on a single point of failure, new machines fail to start.
- If a Zone retains network reachability but loses data-tier access, overly shallow ALB health checks may mark backends healthy while real requests fail.
- If scale-out lags traffic growth, capacity still falls short.

Test the application end-to-end rather than stopping once ESS reports instances `Running`.

## 12. Safe scale-in and rebalancing rules

Scale-in is not simply "delete any machine." `MultiAZPolicy` influences which Zone is chosen; the **instance removing policy** then determines which specific instance is removed.

For example, under `BALANCE`, if Zone A holds 5 ECS and Zone B holds 3 ECS, scale-in generally removes from the **more populated Zone** to restore balance. Under `COST_OPTIMIZED`, cost priority may remove pricier instances first. Once Zone/type criteria apply, the removing policy chooses the exact instance.

### 12.1. Proper scale-in cycle

1. CloudMonitor/event/rule requests capacity reduction.
2. ESS selects target instance via MultiAZPolicy and instance removing policy.
3. Instance is removed from ALB server group or stops receiving requests via integrated health/drain.
4. **Lifecycle hook** (if present) pauses termination so the app finishes in-flight requests/jobs.
5. Application handles shutdown signal, pauses intake, finishes work, or saves checkpoints.
6. ESS releases/recycles the instance per reclaim mode and policy.
7. Verify SLOs and remaining healthy backends per Zone.

Never assume lifecycle hooks run for every **manual direct stop/delete** operation; follow the designed scale-in path. Never store exclusive session or queue state on a releasable instance.

### 12.2. Rebalancing and graceful termination

Rebalancing replaces machines across Zones. Before production:

- Set minimum backend availability with enough buffer to launch new nodes before removing old ones.
- Keep launch templates and images capable of creating **application-identical instances**.
- Verify data whitelists, secrets, DNS, and metric agents in target Zones.
- Enable application-level health checks, not just ECS running state.
- Use lifecycle hooks to drain connections, gracefully stop Spring Boot, and complete background jobs.
- Account for Spot interruptions and concurrent scale-out/in triggers.

**Cosmetic balance** (equal ECS counts across AZs) helps nobody if newly created instances fail readiness or cannot reach RDS.

## 13. Selecting a policy by scenario — decision tree

```mermaid
flowchart TD
    S["Choose policy for multi-AZ ECS group"] --> H{"Must distribute evenly\nunder normal state?"}
    H -->|"No"| C{"Prioritize price/Spot\nover placement?"}
    C -->|"No, prefer specific Zone"| P["PRIORITY"]
    C -->|"Yes"| CO["COST_OPTIMIZED"]
    H -->|"Yes"| MIX{"Need Spot mix\nplus On-Demand baseline?"}
    MIX -->|"Yes"| COM["COMPOSABLE\nAzBalance + capacity mix"]
    MIX -->|"No"| B{"If 1 Zone runs out of stock,\nallow fallback to another AZ?"}
    B -->|"Yes"| BE["BALANCE\nBalancedBestEffort"]
    B -->|"No"| BO["BALANCE\nBalancedOnly\nconsider AutoRebalance"]
    P --> V["Verify quotas, stock, RTO,\nALB/health, and failover tests"]
    CO --> V
    COM --> V
    BE --> V
    BO --> V
```

Decision trees guide team discussions rather than overriding business requirements. For instance, services needing **zero-lag Zone failover** may require hot capacity even with BALANCE. If cost matters yet steady responses are critical, COMPOSABLE with an On-Demand baseline may outperform all-Spot COST_OPTIMIZED.

### 13.1. Trade-off matrix

| Criterion | PRIORITY | BALANCE + BestEffort | BALANCE + Only | COST_OPTIMIZED | COMPOSABLE |
|---|---|---|---|---|---|
| Intent to spread evenly across AZs | Low | High but not strict | High, stricter | Not by default | Yes if `AzBalance=true` |
| When preferred Zone lacks stock | Tries next Zone | Can fall back | No fallback when preserving balance | Picks by price/availability | Depends on policy components |
| Complexity | Low | Low–medium | Medium | Medium | High |
| Spot/price optimization | Not a priority | Not a priority | Not a priority | High | High, configurable |
| Risks to manage | Zone concentration | Temporary Zone skew | Short of desired capacity | Spot reclaim, skewed placement | Policy interactions, monitoring |
| Typical recommendation | Preferred-Zone apps | Pragmatic HA web APIs | Strict placement parity | Batch/CI | Mixed API/worker fleets |

## 14. Lab 1 — Create a two-AZ ECS scaling group with BALANCE

**Goal:** deploy 6 API ECS across two AZs, link ALB, and verify distribution. Practice in an approved lab account/Region; costs apply for ECS, disks, ALB, traffic, logs, and optionally RDS/OSS.

### 14.1. Preparation

- A Region with at least two Zones supporting the chosen ECS types.
- VPC `10.52.0.0/16` or an approved lab VPC without CIDR conflicts.
- `vsw-app-a` and `vsw-app-b` as two **private vSwitches in two distinct AZs** with ample IPs.
- An **ALB** with an appropriate internal server group, listener, and health check configured.
- RAM role and security group for API ECS; instances **need no EIP** if serving solely behind ALB.
- Launch Template/scaling configuration with a valid ECS image, instance types stocked in **both Zones**, and an OS configured for Spring Boot.
- Approved ESS/RAM permissions, budget, and cleanup plan.

**Never use production RDS/passwords or modify live service group policies** for labs.

### 14.2. Step 1 — Create launch template/scaling configuration

Select:

1. A Linux image with Java/runtime installed or an idempotent bootstrap.
2. Instance types with adequate vCPU/RAM for Spring Boot; allow multiple compatible types where supported.
3. System disk sized for OS/agents; keep durable data off ECS disks.
4. `sg-app-api` allowing port `8080` only from ALB/authorized backends; no public SSH.
5. Least-privilege instance RAM role for secrets/OSS objects if needed.
6. Secret-free bootstrap user data, using environment variables/secret managers at startup.
7. CloudMonitor/SLS agents and health endpoint.

Illustrative launch plan structure (for config discussion, **not a full API JSON payload**):

```yaml
application: spring-boot-orders-api
network:
  vpc: vpc-app-lab
  vSwitches:
    - vsw-app-a
    - vsw-app-b
  publicIpPerInstance: false
instance:
  candidateTypes:
    - ecs.example.family.small
    - ecs.example.family.medium
  image: <APPROVED_IMAGE_ID>
  securityGroup: <SG_APP_API_ID>
  ramRole: <APP_INSTANCE_ROLE>
runtime:
  port: 8080
  healthPath: /actuator/health/readiness
```

Both instance type names above are placeholders that **do not exist as purchasable SKUs**; replace with actual supported ECS types verified via console/capacity inquiry in your Region/AZ.

### 14.3. Step 2 — Create scaling group

Open **Auto Scaling console -> Scaling Groups -> Create Scaling Group**:

| Item | Lab value | Explanation |
|---|---|---|
| Type | **ECS** | Multi-AZ policies apply to ECS-type |
| Network Type | **VPC** | Target VPC |
| VPC | `vpc-app-lab` | Fixed once created |
| vSwitch | `vsw-app-a` and `vsw-app-b` | Must span two AZs |
| Scaling Policy | **Distribution Balancing** | `MultiAZPolicy=BALANCE` |
| Balanced Mode | **Best-effort Delivery** | `BalanceMode=BalancedBestEffort` |
| MinSize | **4** | Never drop below four ECS |
| DesiredCapacity | **6** if enabled | Target six ECS |
| MaxSize | **12** | Headroom for scale-out |
| Health check | ECS and ALB if supported | Detects unhealthy backends |
| ALB server group | Group checking HTTP `/actuator/health/readiness` | ESS registers/removes ECS during scaling |

These Min/Desired/Max figures suit labs whose budget allows six instances. On tighter budgets, use **Min=2, Desired=2, Max=4** to prove a 1 + 1 split without running six machines.

### 14.4. Step 3 — Enable and verify the group

1. Create the group and confirm the instance configuration/launch template is active.
2. **Enable** the scaling group: a newly created group does not scale until enabled.
3. Wait for provisioning and record instance IDs, AZs, vSwitches, and `InService`/`Healthy` states.
4. Inspect the ALB server group to verify backends are registered and passing health checks.
5. From a client, call the ALB URL to confirm proper responses; never hit private IPs over the Internet.
6. If one AZ lacks stock, record actual outcomes and inspect **Activity History/Scaling Activities** to verify whether ESS fell back.

**Expected observation:** if both Zones hold full stock, six instances normally distribute **3 + 3** under BALANCE. Seeing 4 + 2 or 5 + 1 warrants investigation instead of declaring balance achieved solely because total count equals six.

### 14.5. Step 4 — Verify with a small scale-out

Create a **Simple Scaling Rule** adding an appropriate step (e.g., +2) and execute it in lab, or adjust DesiredCapacity from 6 to 8 where supported.

Expected result when both AZs have stock: ECS count shifts from 3 + 3 to roughly **4 + 4**. Then return to 6 and observe which Zone's instances scale-in targets, ALB draining, and Spring Boot shutdown behavior.

**Never change DesiredCapacity like this in production outside approved schedules/change windows**, as it creates billed ECS or releases traffic-serving machines.

## 15. Lab 2 — Comparing BALANCE, PRIORITY, and stockout scenarios

To gather clear evidence, break the lab into focused experiments on a test group:

| Experiment | Action | Expected result |
|---|---|---|
| A: BALANCE with stock | 2-AZ group, Desired=6, BestEffort | Aims for 3 + 3 |
| B: PRIORITY | Switch to `MultiAZPolicy=PRIORITY`, vSwitch A first | Subsequent provisioning can pack into A |
| C: BALANCE BestEffort, A out of stock | Simulate or observe A failing to provision | Can fall back to B to meet capacity |
| D: BALANCE Only, A out of stock | `BalancedOnly` | Refuses fallback solely to reach total if it breaks balance |
| E: Skewed Zones after stock recovers | Inspect status and consider controlled rebalance | Do not assume existing ECS automatically "move" |
| F: COST_OPTIMIZED, multiple types | Allow multiple instance types or Spot | Observe selection by real price/inventory |
| G: COMPOSABLE + AzBalance | Pay-as-you-go baseline + Spot | Observe both per-Zone count and billing mix |

**Intentionally exhausting quotas, blocking APIs, or inducing real AZ stockouts** is unsafe. In small labs, use **scenario simulation tables** or inspect naturally occurring stockout events; run live fault tests only in approved, budget-capped environments.

### 15.1. Changing policies via console and API examples

Under **Scaling Groups -> Edit -> Scaling Policy**, you can switch policies when no conflicting scaling activities are running and ESS prerequisites are met. Policy changes generally govern **subsequent scaling activities**; never treat switching policies as a command that instantly migrates existing machines.

Alibaba Cloud CLI example (assuming CLI is installed with temporary RAM credentials and a valid Region):

```bash
# Illustrative CLI: replace with real region, scaling group ID, and profile
aliyun ess ModifyScalingGroup \
  --RegionId ap-southeast-1 \
  --ScalingGroupId asg-example-lab \
  --MultiAZPolicy BALANCE \
  --BalanceMode BalancedBestEffort \
  --profile lab-ess
```

IDs prefixed with `asg-example-lab` are placeholders and cannot be called verbatim. CLI/SDK parameter formats and endpoints may vary by version. Only set `AutoRebalance` when using a supported mode and after understanding instance replacement impacts.

Conceptual **API parameter payload** (not a literal full API JSON request):

```json
{
  "RegionId": "ap-southeast-1",
  "ScalingGroupId": "asg-REPLACE_WITH_REAL_ID",
  "MultiAZPolicy": "BALANCE",
  "BalanceMode": "BalancedBestEffort"
}
```

Consult the exact `ModifyScalingGroup` doc version; verify HTTP status, RequestId, and **DescribeScalingGroups** afterward. For strict environments, draft a change/rollback plan beforehand.

### 15.2. Inspecting via API/console

- **DescribeScalingGroups**: verify `MultiAZPolicy`, `VSwitchIds`, `MinSize`, `MaxSize`, `DesiredCapacity`, `BalanceMode`.
- **DescribeScalingInstances**: list group ECS instances; combine with ECS describe to inspect AZ, vSwitch, type, and lifecycle status.
- **DescribeScalingActivities**: review successful/failed creations/removals and allocation reasons.
- **ALB server group health**: verify each backend in Zones A/B actually serves requests.
- **RebalanceInstances**: use only on eligible groups with a clear replacement plan.

Never rely solely on a total instance chart; reporting dashboards must show **instance counts by AZ, by billing type, and by readiness state**.

## 16. Pre-production test matrix

| Test | Condition | What to prove |
|---|---|---|
| T1 | Group uses two vSwitches in the **same AZ** | Cannot prove multi-AZ HA despite two vSwitches |
| T2 | Group uses two vSwitches in **different AZs**, `PRIORITY` | Instances can concentrate in the priority Zone |
| T3 | `BALANCE/BestEffort`, sufficient quota/stock | Near-even distribution across Zones |
| T4 | `BALANCE/BestEffort`, Zone A cannot add more | ESS can fall back to B |
| T5 | `BALANCE/BalancedOnly`, Zone A out of stock | Scale-out may stay incomplete even though B has capacity |
| T6 | Skewed group, valid auto/manual rebalance triggered | Launches replacement ECS, then releases old ECS per rules |
| T7 | Desired=6, 3 + 3; Zone A backends unhealthy | ALB routes only to healthy backends in B; effective capacity drops |
| T8 | ALB health check misconfigured path/port | ECS can be Running yet not Ready/Healthy for user traffic |
| T9 | New launch template missing RAM role/secret | ECS launches, but API startup fails; inspect readiness |
| T10 | One candidate instance type out of stock | Falls back to other compatible configured instance types |
| T11 | Spot instance reclaimed in approved lab | Zero durable data loss; tasks retry/drain |
| T12 | Lower DesiredCapacity from 8 to 6 | Instance removing policy, Zone choice, and connection drain behave properly |
| T13 | New ECS gets a different private IP | RDS whitelist/SG still permits it; app connects |
| T14 | New ECS sits in private vSwitch | No public IP and no open public SSH |
| T15 | Change policy without triggering scaling | Existing instances do not magically migrate Zones |
| T16 | Insufficient quota/stock/vSwitch IPs | Activity log records failure; alerts and remediation trigger |

**You do not need to force an AZ outage or overload production** to validate T4–T7. Use lab instances, controlled mocks/tests, or historical activity records. Execute disruptive failover tests only with approval, maintenance windows, and rollback plans.

### 16.1. Recording meaningful results

```text
Region/VPC: [Lab Region]/vpc-app-lab
AZ/vSwitch: A/vsw-app-a, B/vsw-app-b
Scaling group: [Internal ID only]
MultiAZPolicy: BALANCE
BalanceMode: BalancedBestEffort
Capacity: Min=4, Desired=6, Max=12
Instance types: [Verified available types]
Distribution: A=3, B=3
Ready backends: A=3, B=3
OnDemand/Spot: [Actual counts]
ALB health: 6/6 healthy
Scale-out +2: A=4, B=4 (if stock permits)
Scale-in -2: post-drain distribution
Failures: error code / AZ / quota / vSwitch IP / instance type
Rollback: previous policy and capacity / previous launch template version
```

Never record AccessKeys, STS tokens, RDS passwords, secrets, or sensitive customer data in lab reports.

## 17. Troubleshooting: why did multi-AZ still fail?

| Symptom | Causes to check | Remediation |
|---|---|---|
| All ECS concentrated in one AZ | Group uses `PRIORITY` or both vSwitches sit in the same Zone | Check `MultiAZPolicy` and each vSwitch's AZ; switch policy |
| `BALANCE` yet A/B counts skewed | Stockout, vSwitch IP exhaustion, older instances, BestEffort fallback | Inspect scaling activities, inventory/quotas; consider rebalance |
| `BalancedOnly` fails to reach Desired | Target Zone lacks instance type/IP/quota; mode forbids fallback | Add types, IPs/quotas, or consider BestEffort per SLO |
| Switched policy yet old VMs stay in Zone A | Policy governs future scaling, does not auto-move VMs | Use controlled scale/rebalance; avoid manual deletion |
| ESS reports 6 total, ALB shows only 3 healthy | Bootstrap failure, SG port 8080, readiness failure, RDS unreachable | Inspect ALB health, ECS logs, user-data, SG/RDS whitelist |
| New instance receives no traffic | Not linked to ALB server group or health check failing | Check group association, target registration, health checks |
| AZ B fails to launch despite ECS quota | Type/stock shortage in B, ENI/vSwitch IPs, disk/image constraints | Verify per-type quotas and per-Zone instance stock |
| COST_OPTIMIZED creates more On-Demand than expected | Spot stockout with fallback enabled | Check `CompensateWithOnDemand`, billing mix, costs |
| Spot reclaims drop throughput | Missing baseline, slow warmup, too few candidate types | Raise On-Demand baseline, diversify types, add retries/queues |
| Scale-in drops in-flight requests | Missing drain/lifecycle hook, abrupt shutdown | Enable graceful shutdown and hooks with tuned SLO/timeouts |
| Spring Boot fails startup after scale-out | Launch template wrong image/secret/role/port | Test bootstrap on standalone ECS; pin approved versions |
| Capacity unchanged despite CPU alarm breach | Group disabled, rule/trigger unbound, cooldown, wrong metric | Inspect group lifecycle, rule history, and CloudMonitor |
| Rapidly scales out then immediately scales in | Overly tight thresholds, bad cooldown/warmup | Tune thresholds, step sizes, cooldown, and evaluate QPS |
| Multi-AZ increases costs sharply | Holding higher hot capacity, cross-AZ traffic, Spot fallback, logs | Review Cost Center, instance hours, ALB/RDS/network |
| RDS errors only from Zone B | Network routes, whitelists, SGs/NACLs, private endpoints | Verify data path for each Zone independently |
| Rebalance refuses to run | Policy not `BALANCE`, single AZ, group disabled, distribution not skewed enough | Verify `RebalanceInstances` prerequisites |

**Diagnostic order:** (1) policy and target capacity -> (2) correct AZs/vSwitches -> (3) quotas/stock/IPs -> (4) scaling activity/results -> (5) ALB registration/health -> (6) app/data/RAM -> (7) costs and alerts. An ALB HTTP 503 cannot be fixed simply by switching `PRIORITY` to `BALANCE`.

## 18. Monitoring, security, and cost optimization

### 18.1. What should dashboards display?

| Metric group | Data | Significance |
|---|---|---|
| **Capacity per AZ** | Active/InService ECS counts and weighted capacity in A/B/C | Measures Zone skew under policy |
| **Healthy backends per AZ** | ALB health status, response rate, p95/p99 latency | Shows **serving** capacity, not just `Running` |
| **Scaling activities** | Success/failure, reason codes, time-to-ready | Catches stock/quota or bootstrap failures |
| **Workload** | CPU, memory, requests/second, ALB QPS/backend | Scales on real demand |
| **Availability** | 5xx, error budget, timeouts, DB connection errors | Tracks application SLOs |
| **Spot mix** | On-Demand vs. Spot, reclaim events, price pools | Tracks preemption exposure and fallback costs |
| **Network** | Inter-AZ traffic, NAT/ALB bandwidth, egress | Prevents saving on ECS only to spike network bills |
| **Security** | SG edits, RAM grants, launch template versions, Cloud Assistant logs | Audits permissions and image provenance |

Set alerts for **severe zone skew**, failed scale-out activities, ready instances below minimum threshold, low healthy ALB backends, abnormal Spot reclaims, and forecasted budget overruns. Under sustained provisioning errors, a group may halt autoscaling per product protections; configure proactive alerts rather than waiting indefinitely on the autoscaler.

### 18.2. Security and consistency of new instances

- **RAM:** pipelines/operators may only modify groups, policies, launch templates, and ALB within approved scope. Guard permissions for creating/releasing ECS and completing lifecycle hooks.
- **Images and patches:** use version-controlled images. Updating a launch template does not update running ECS; schedule rolling replacements.
- **Security Groups:** all new ECS inherit tight policies accepting traffic only from ALB/authorized private sources, with no sprawling EIPs.
- **Secrets:** fetch from secret managers via temporary STS tokens from instance RAM roles; never hardcode AccessKeys in launch templates/user-data.
- **Data:** enable RDS HA/backups, private OSS, and centralized logging; never keep exclusive state on releasable ECS.
- **Audit:** use ActionTrail, scaling activities, and config change logs; review who alters `MultiAZPolicy`, `DesiredCapacity`, or `MaxSize`.

### 18.3. Cost control

Auto Scaling aligns compute bills with running machines, yet multi-AZ architectures carry additional factors:

- **ECS compute/disks/IOPS**, varying by instance type/Zone/billing method.
- **ALB and traffic**: load balancer capacity, bandwidth, and health checks.
- **Cross-AZ and cross-Region data**: fees and latency can impact total cost.
- **NAT/EIP** if private instances need Internet egress.
- **RDS HA**, OSS, backups, CloudMonitor/SLS, snapshots.
- **Spot fallback to On-Demand**, raising bills when Spot runs out.
- **Hot standby capacity** for zero-lag Zone failover: standby instances still cost money.

To optimize, track three numbers: **baseline cost** at normal load, **peak cost** at scale-out, and **recovery cost** during an AZ outage. Never compare ECS unit prices alone; evaluate cost per successful request and SLO impact.

## 19. Comprehensive lab exercise — justifying a policy choice

**Scenario:** an online learning platform runs Spring Boot on ECS behind ALB, storing course data in RDS and videos/materials in OSS. Normal traffic needs 4 ECS; peak needs 10 ECS. The company has two Zones, wants strong Zone fault tolerance, and operates under a finite budget.

### Tasks

1. Sketch the architecture: one Region, one VPC, two application vSwitches in two AZs, ALB, and RDS/OSS.
2. Define **RTO/RPO/SLO**, normal/peak capacity needs, and acceptable load degradation during a single-AZ failure.
3. Choose among:
   - `BALANCE + BalancedBestEffort` with 4 baseline On-Demand ECS.
   - `BALANCE + BalancedOnly` if strict distribution parity must hold, accepting scale-out risk.
   - `COMPOSABLE + AzBalance=true` with burst capacity split between Spot and On-Demand.
4. Explain why `PRIORITY` may be unsuitable if the goal is avoiding losing every backend in a single-Zone failure.
5. Specify at least two compatible instance types and pre-deployment quota/stock checks.
6. Configure group Min/Desired/Max, ALB server group, health checks, cooldown/warmup, and graceful scale-in.
7. Build test matrix T1–T16; note which tests should be simulated rather than inducing live stockouts.
8. Observe distribution by AZ, Spot/On-Demand, time-to-ready, and healthy ALB backends.
9. Describe the Zone A failure strategy: enough hot capacity in B or waiting for scale-out, how long it takes, and SLO consequences.
10. Estimate baseline/peak/recovery cost ranges using real regional pricing across ECS, ALB, and networking.
11. Draft a rollback plan: old policy, old DesiredCapacity, launch template version, pausing conflicting scaling rules, and alerts.
12. Write a clear policy recommendation justified by HA, provisioning probability, Spot risk, and cost—not personal preference.

### Sample evaluation table

| Criterion (team-defined weights) | BALANCE BestEffort | BALANCE Only | COST_OPTIMIZED | COMPOSABLE |
|---|---|---|---|---|
| Preserves multi-AZ in normal state | Good | Good | Not by default | Good if AzBalance |
| When one AZ runs out of stock | Falls back | No fallback | Depends on stock/price | Depends on mix |
| Protects against Spot capacity loss | Easier if 100% On-Demand | Easier if 100% On-Demand | Requires baseline | Can set explicit baseline |
| Governance/explainability | Easy | Medium | Medium | Complex |
| Fit for stateless APIs | High | Depends on SLA | Depends on Spot risk | High if configured & tested well |

**Passing criteria:** clearly explain each policy's placement impact, demo a scaling group across at least two AZs, verify quotas/stock, test scale-in/ALB/DB, define an RTO plan, and present realistic cost estimates.

### Self-check questions

1. **Does putting two vSwitches in two AZs automatically make ESS place instances 50/50?** No. Default `PRIORITY` can pack into the first vSwitch.
2. **Which policies distribute evenly under normal conditions?** `BALANCE`, or `COMPOSABLE` with `AzBalance=true`, when provisioning conditions permit.
3. **How do `BalancedBestEffort` and `BalancedOnly` differ?** BestEffort falls back to another Zone on stockout; Only refuses fallback solely to reach total capacity.
4. **Can AutoRebalance be enabled freely with any BalanceMode?** No. API specs state `AutoRebalance` applies when `BalanceMode=BalancedOnly`.
5. **Does `COST_OPTIMIZED` guarantee AZ balance?** No; it prioritizes price/Spot per configuration.
6. **When should `COMPOSABLE` be used?** When you need zone balancing, an On-Demand baseline, and Spot cost optimization together, accepting higher config complexity.
7. **If a 3 + 3 group loses one AZ, does it still have enough capacity for a 6-ECS workload?** No; roughly three ECS remain before replacement provisioning.
8. **Does a group with six `Running` instances prove users are served properly?** No; verify readiness, ALB healthy backends, and RDS/OSS connectivity.
9. **Does Rebalance live-migrate a running ECS instance to another Zone?** No; it creates replacement instances and then retires old ones per workflow.
10. **Are Spot instances suitable for primary databases?** Usually not for durable stateful data; use HA data services and keep Spot for replaceable compute.
11. **Does changing MultiAZPolicy immediately move all existing machines to match the new policy?** Never assume so; check scaling activities and controlled rebalancing.
12. **Which charges are easy to overlook when spreading ECS across AZs?** Cross-AZ data transfer, ALB/NAT/EIP, logs, and non-compute standby overhead.

## 20. Official Alibaba Cloud documentation

The links below are primary product references for **Auto Scaling (ESS) on ECS-type scaling groups in VPC**. Limits, pricing, and console labels vary by Region, account, and API version; verify before configuring production.

1. [Auto Scaling — Scaling policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy): definitions of `PRIORITY`, `BALANCE`, `COST_OPTIMIZED`, `COMPOSABLE`; `BalanceMode` and `AutoRebalance`.
2. [Auto Scaling — Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): VPC/vSwitch, Min/Max/Desired, launch template/config, and ALB association.
3. [Auto Scaling API — ModifyScalingGroup](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-modifyscalinggroup): `MultiAZPolicy` values and combined parameters, InstanceWeights, Spot.
4. [Auto Scaling API — CreateScalingGroup](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-createscalinggroup): creating groups, `VSwitchIds.N`, and multi-AZ attributes.
5. [Auto Scaling — Rebalance ECS instances](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/rebalance-the-distribution-of-ecs-instances): conditions and notes for per-Zone rebalancing.
6. [Auto Scaling API — RebalanceInstances](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2022-02-22-rebalanceinstances.md): create-before-release behavior, per-run limit, and temporary MaxSize.
7. [Auto Scaling — Use Auto Scaling to manage ALB backends](https://www.alibabacloud.com/help/en/slb/application-load-balancer/use-a-scaling-group-to-scale-an-alb-instance): ALB server group integration and scaling activities.
8. [Auto Scaling — Configure scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules): simple/step/target tracking/predictive rules, CPU and backend QPS metrics.
9. [Auto Scaling — Graceful scale-in guide](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/scale-in-guide): instance removing policy, lifecycle hooks, and draining.
10. [Auto Scaling — Functional and quantity limits](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/limits): stateless workloads, quotas, ALB/RDS associations.
11. [Auto Scaling — Select multiple instance types and AZs for cost efficiency](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/reduce-costs-through-scaling-strategies): instance diversity, Spot, and resource optimization.
12. [Auto Scaling — Configure event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-event-triggered-tasks): CloudMonitor alarms and metric-driven scaling.
13. [Auto Scaling — Scale-in instance selection](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/configure-a-combination-policy-for-removing-instances): combining multi-AZ and instance removing policies.

**Key takeaway:** **multiple AZs do not create balance automatically**; `MultiAZPolicy` decides *where* and *what type* of ECS are created, while scaling rules decide *when* to adjust capacity. For stateless web/APIs, `BALANCE + BalancedBestEffort` is often a pragmatic baseline, yet you still need ALB, data HA, health checks, graceful scale-in, and a capacity plan for losing a Zone. When requirements change, re-select policies using **evidence from tests and SLO/cost metrics**, never merely from labels like "balanced" or "optimized."
