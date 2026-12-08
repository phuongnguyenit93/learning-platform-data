# Estimating Costs for FC, SAE, and Container Workloads on Alibaba Cloud

## 1. Learning Objectives and Context

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud, from accounts, RAM permissions, VPC, ECS, OSS, and databases to containers, serverless, event integration, monitoring, and cost control. The **Cost Management** chapter turns architectural choices into economic questions: *for a given workload, which compute platform balances performance, reliability, and budget?*

The lesson **Estimating Costs for FC, SAE, and Container Workloads** covers four ways to run applications:

1. **Function Compute (FC):** runs event-driven or HTTP functions, billing by invocations and active/idle resource-duration under current rules.
2. **Serverless App Engine (SAE):** runs web apps and microservices like Spring Boot on serverless PaaS, billing vCPU/memory/disk and runtime converted into CUs.
3. **Container Service for Kubernetes (ACK) on ECS:** runs pods on ECS worker nodes, billing cluster and node infrastructure **even when pods use little CPU**.
4. **Serverless containers:** **Elastic Container Instance (ECI)** and **Container Compute Service (ACS)** bill per pod and allocated resources without buying fixed ECS nodes.

After this lesson, learners can:

- Distinguish **pricing units**, **configured specs**, **actual usage**, and **billable duration** across FC, SAE, ACK/ECS, ECI, and ACS.
- Assemble input tables: request count, duration, vCPU, memory, replicas, operating hours, peak concurrency, storage, network, and shared service costs.
- Compute trial **CUs** for FC/SAE and monthly estimates under **explicitly stated unit-price assumptions**.
- Explain why **autoscaling**, **minimum instances**, **cold starts**, JVM heap, HPA, and pod placement alter costs even at constant traffic.
- Move from **pre-deployment estimates** to **actual invoice reconciliation** and budget alerts using Expenses and Costs/Cost Analysis.
- Pick suitable platforms while meeting latency/SLOs, HA/DR, security, and operational overhead targets.

**Running scenario:** an e-commerce platform has `order-service` Spring Boot (always-on order API), `invoice-generator` (event-driven PDF generation), `nightly-export` (once-daily batch), RDS MySQL for orders, OSS for invoices, and SLS/ARMS for observability. The team needs cost estimates across FC, SAE, or Kubernetes, plus per-service cost allocation.

> **Pricing note:** Alibaba Cloud pricing varies by region, edition, billing tier, specs, and commercial terms. Dated coefficients/rates here come from official 2026 documentation solely for **learning the math**, not as binding quotes for your account. Before purchasing, check the Pricing Calculator, order screens, and actual bills; expired promotional rates must not be treated as current prices.

## 2. First Principle: Total Cost Is Not Just vCPU Spend

```mermaid
flowchart TD
  Work["Workload / traffic / SLO"] --> Meter["Billing units of FC / SAE / ACK / ECI / ACS"]
  Meter --> Compute["Compute: vCPU, memory, GPU, replicas, duration"]
  Work --> Edge["ALB/API Gateway/NAT/CDT, network egress"]
  Work --> Data["RDS, OSS, NAS/ESSD, backups"]
  Work --> Obs["SLS, ARMS, CloudMonitor, Prometheus"]
  Work --> Ops["Operations: deploy, security, on-call, DR tests"]
  Compute --> Total["Total Cost of Ownership (TCO)"]
  Edge --> Total
  Data --> Total
  Obs --> Total
  Ops --> Total
```

General formula:

```text
Monthly_TCO =
  Compute_runtime
+ Cluster_control_plane (if any)
+ Networking / ingress / egress / CDT
+ Storage / backup / database
+ Logging / tracing / monitoring
+ Registry / CI-CD / security / DR standby
+ Operational labor (in full TCO analysis)
- Valid applicable discounts/credits/resource plans
```

When **comparing identical workloads**, identify which costs stay **constant** and which **vary by platform choice**. When every option shares the same RDS and OSS, present:

- **Compute-only:** reveals packaging/runtime efficiency.
- **Incremental cost:** net new/added spend from choosing that platform.
- **Fully loaded cost:** includes allocated shared components (RDS, ALB, logs, NAT, backups, CI/CD).
- **TCO:** adds operations, release risk, and reliability overhead.

Never compare **FC compute-only** against **ACK with full ALB/RDS/NAT** and conclude FC is cheaper; that comparison omits half the bill on one side.

## 3. Modeling the Workload Before Pricing

### 3.1. Pick the Right Profile Instead of One Average QPS

| Profile | Traits | Example | Platforms to Evaluate |
| --- | --- | --- | --- |
| **Event-driven, bursty** | Idle most of the time, brief invocation spikes | Generate invoice PDF per order | FC; ECI/ACS Jobs |
| **24/7 HTTP API** | Always-on, tight p95/p99, persistent DB pools | `order-service` Spring Boot | SAE or ACK/ECI/ACS; FC depending on cold starts and model |
| **Scheduled batch** | Periodic runs that exit completely | 02:00 order export | FC if runtime/limits fit; container Jobs |
| **Steady compute** | Flat CPU/memory for long hours, minimal idle | Continuous consumers/workers | SAE or ACK/ECS Reserved/Savings Plans |
| **Large peaks, small baseline** | 2 steady replicas scaling to 10 during sales | Catalog/search API | SAE autoscale, ACK+HPA/Cluster Autoscaler, ECI/ACS burst |
| **GPU** | Needs VRAM, model loading, warm-up, batching | Inference/image processing | FC GPU/ECI GPU/ACS GPU/ECS GPU per support and pricing |

Never enter "100 req/s" and guess a pod count directly. Gather **p50/p95 latency**, CPU time/request, memory working set, JVM startup, RDS connections, concurrency, payload sizes, retries, and error rates.

### 3.2. Minimum Input Variables

| Variable | Symbol | Unit | Source |
| --- | --- | --- | --- |
| Monthly requests | `N` | invocations/month | Logs/Gateway/FC/ALB metrics |
| Average duration | `t` | seconds/request | APM/ARMS, load samples, percentiles |
| Configured vCPU | `c` | vCPU/instance | Function config, SAE spec, pod limits |
| Configured memory | `m` | GB or GiB/instance | Match exact product unit |
| Minimum replicas | `r_min` | instances | HA/SLO, min instance config |
| Maximum replicas | `r_max` | instances | Peak capacity/quotas |
| Operating hours | `H` | hours/month | 24×30=720h or actual schedule |
| Peak traffic window | `H_peak` | hours/month | Marketing calendar/metrics |
| Temp/persistent storage | `d` | GB/GiB | Function/SAE/ECI/ACS/PVC |
| Internet outbound | `E` | GiB/month | CDT, OSS/CDN, ALB, NAT |
| RDS connections | `q` | concurrent connections | Pool size × replicas |
| Redundancy/DR | `d_r` | cross-region replicas | SLO/DR requirements |

**Common mistake:** seeing **20% CPU utilization** and pricing based on **0.2 vCPU**, whereas ECI/SAE/FC bill **configured/provisioned specs and duration**, and ACK/ECS generally bill **running nodes**. Low utilization is a **rightsizing** signal, not a default billing unit.

### 3.3. From Request Rate to Concurrency and Capacity

Approximate concurrency via Little's Law:

```text
Average concurrency ≈ average request rate × average response time

Example:
  50 requests/s × 0.2 s/request ≈ 10 concurrent requests
```

However, **10 concurrent requests** does not translate 1:1 into **10 vCPU**. Requests spend time waiting on DB/network, share CPU cores, and hit Java thread/virtual-thread limits. Determine replica counts from **measured throughput per instance at passing p95 latency and safe CPU/memory**, adding headroom for AZ loss, rolling updates, and bursts.

### 3.4. Three Estimation Scenarios

| Scenario | Traffic | Configuration | Purpose |
| --- | --- | --- | --- |
| **Base** | Normal weekly traffic | Min replicas + moderate autoscale | Core budget |
| **Peak** | 3–10× sales/events (hypothetical) | Max replicas + network/DB scaling | Risk and quota planning |
| **Failure/DR** | Loss of 1 AZ/region | Standby, cross-region failover, extra logs/egress | Prove SLO survival |

Quantify every assumption with an owner. Sound estimates show **variable sensitivity** and review triggers, not just a single sum.

## 4. Function Compute (FC): Converting Invocations and Time into CUs

### 4.1. Current FC Billing Principles

Per **Function Compute Billing** docs updated 2026, FC uses **Compute Units (CUs)** as its billing unit. Core factors:

- **Invocations:** total function executions across event triggers and HTTP calls.
- **Active vCPU time:** configured vCPU × active instance execution seconds.
- **Memory time:** configured GB memory × billable active or idle seconds.
- **Temporary disk time:** disk exceeding free quota × billable seconds.
- **Idle/provisioned instances:** can incur charges even with zero incoming requests.
- **GPU:** adds GPU VRAM and active/idle duration by GPU series when selected.
- **Outbound Internet traffic:** metered via **Cloud Data Transfer (CDT)** or related network products, not always bundled into CUs.

FC offers **trial CU quotas**, **pay-as-you-go**, and **resource plans**. Exclude uncertain free trials from long-term budgets.

### 4.2. Illustrative Coefficients for FC Elastic CPU Instances

Pay-as-you-go documentation updated **25/08/2026** states:

| Component | Raw Metered Unit | CU Conversion Factor |
| --- | --- | ---: |
| Active vCPU | vCPU-second | **1 CU / vCPU-second** |
| Active memory | GB-second | **0.15 CU / GB-second** |
| Invocation | 10,000 calls | **75 CU / 10,000 calls** = 0.0075 CU/call |
| Active/idle disk >10 GB free quota | GB-second | **0.05 CU / GB-second** |
| Light sleep/idle vCPU | vCPU-second | **0** |
| Light sleep/idle memory | GB-second | **0.15 CU / GB-second** |

Additional **deep sleep and snapshot charges** follow separate rules. Never swap **SAE Standard** or **FC GPU** coefficients for FC CPU. When using delayed release, session affinity, minimum instances, or sleep states, verify exact state rules before calculating.

```text
FC_CU =
  Invocations * 0.0075
+ Active_vCPU_seconds * 1
+ Active_memory_GB_seconds * 0.15
+ Idle_memory_GB_seconds * 0.15
+ Billable_disk_GB_seconds * 0.05
+ GPU/deep_sleep/snapshot_CU (if applicable)
```

**CU costs** follow **progressive monthly tiers per region**, then hourly rounding/billing settlement and any discounts/resource plans. Pay-as-you-go docs cite **Tier 1 standard price USD 0.000020/CU**, while a promotional website discount expired **27/08/2026**; **never use expired promotional rates for post-expiry budgets without verified new offers**. Higher tiers use distinct rates and must be calculated progressively.

**Minimum charge rule:** FC enforces a **USD 0.01 minimum per function in any hour with invocations/resource occupancy** if CU charges fall below that floor. For sparse workloads spread across many hours, this visibly changes totals—never just multiply monthly total CUs blindly.

### 4.3. FC On-Demand Example: `invoice-generator`

Assume a **30-day month**, CPU function configuration, and test traffic:

- 1,000,000 invocations/month averaging **200 ms** each.
- Each instance configured at **0.5 vCPU and 1 GB RAM**, temp disk under 10 GB free quota.
- **Minimum instances = 0**, no delayed release creating idle CUs, no GPU.
- Assume **concurrency = 1**, total active instance time equals total request time, with negligible background work or cold starts.
- Apply **hypothetical reference** Tier 1 price: `P_FC = USD 0.000020/CU`; ignore trials, discounts, hourly minimums (assuming hours exceed USD 0.01), SLS/network/OSS.

Calculation:

```text
Active instance seconds = 1,000,000 × 0.2 = 200,000 s
Invocation CU            = 1,000,000 × 0.0075 = 7,500 CU
vCPU CU                  = 200,000 × 0.5 × 1 = 100,000 CU
Memory CU                = 200,000 × 1 × 0.15 = 30,000 CU
Disk CU                  = 0

Total                   = 137,500 CU
Compute-only estimate   = 137,500 × USD 0.000020
                        = USD 2.75 / month (idealized model)
```

**Reading the result:** USD 2.75 is an **exercise output under idealized assumptions**, **not an actual invoice quote**. Cold starts, retries, background threads, concurrency, provisioned minimum instances, billing granularity, and hourly minimums raise real charges. Reading/writing 1 million OSS objects, SLS logs, or Internet responses can easily cost more than FC compute itself.

### 4.4. Minimum Instances and Keeping Java Warm

With **minimum instance count = 0**, FC scales to zero when idle, typically avoiding compute charges with no invocations or retained resources. The trade-off for Spring Boot or large images is **cold start** impact on p95/p99 latency.

Setting `minInstances = 1` charges idle retention on that warm instance. Using Section 4.3's spec over a full **720 hours = 2,592,000 seconds**, with 200,000s active and 2,392,000s eligible idle:

```text
Idle memory CU = 2,392,000 × 1 GB × 0.15 = 358,800 CU
Incremental idle compute cost ≈ 358,800 × 0.000020
                             ≈ USD 7.18 / month

Total CU estimate = 137,500 + 358,800 = 496,300 CU
Total compute estimate ≈ USD 9.93 / month
```

This illustrates **warm-instance cost delta**. Real months may need multiple warm instances for spikes, involve different active/idle distributions, rounding on provisioned execution, or delayed release. 2026 FC also includes light/deep sleep states with distinct billing; calibrate using **FC Resource Usage Details**.

**Never generalize that `minInstances=1` costs USD 9.93 for every Java service**; it depends on vCPU/memory, warm versions, instance count, hours, traffic, and pricing terms.

### 4.5. FC for GPU, Async, and Long-Running Workloads

For AI/inference functions, add **GPU VRAM × active/idle seconds**, CPU, memory, disk, and inference requests. Check duration/concurrency caps, cold-start latency, resource pooling, and GPU series per region rather than applying CPU-only formulas.

For asynchronous tasks:

- Invocations include **retries** on failures and replayed events.
- Queues, OSS triggers, and EventBridge incur their own bills.
- Long jobs must check runtime limits; if exceeded, evaluate ECI/ACS container Jobs or long-lived workers on SAE/ACK.
- Requests returning HTTP 4xx/5xx after the function executes **still incur execution charges**; HTTP error codes do not waive fees.
- Enforce **idempotency** to avoid duplicate orders/payments and eliminate wasteful retry invocations.

### 4.6. When Is FC Economical?

FC shines for sparse traffic, event handlers, workloads not needing 24/7 warm pools, standalone functions, and short batches. Latency-sensitive APIs requiring warm instances, long-lived connections, multi-step workflows, or heavy DB pools change the math—**benchmark load plus cold/warm behavior** before committing.

## 5. Serverless App Engine (SAE): Costs by CU and App Lifetime

### 5.1. Current SAE Billing Mechanics

SAE manages runtime infrastructure for JARs, WARs, container images, and Spring Cloud/Dubbo/microservices, configured by **instances × vCPU × memory** and autoscaling. **SAE Billing** docs updated **27/05/2026** also use **CUs**, yet with **different coefficients from FC**.

```text
vCPU_seconds   = Σ(instances_k × vCPU_k × running_seconds_k)
memory_seconds = Σ(instances_k × memory_GB_k × running_seconds_k)
disk_seconds   = Σ(instances_k × max(0, disk_GiB_k - 20 GiB) × running_seconds_k)

SAE_CU =
  vCPU_seconds × factor_CPU(edition, server_type)
+ memory_seconds × factor_memory(edition, server_type)
+ disk_seconds × factor_disk(edition, server_type)

SAE_compute_cost = SAE_CU × price_per_CU(region, commercial_offer)
```

SAE provides **20 GiB free temporary disk per app instance** in default configurations described in docs; excess disk bills separately. Runtime rounds up to a minimum of 1 second. For **SAE Standard** on **default servers**:

| Unit | CU Factor |
| --- | ---: |
| 1 vCPU-second | **1 CU** |
| 1 GB memory-second | **0.25 CU** |
| 1 GiB-second disk > 20 GiB | **0.015 CU** |

SAE also offers **Lightweight** and **Professional** editions with different coefficients; per 2026 docs, both are in **invite-only beta**, so uninvited users default to **Standard**. Certain server types like **Hygon** carry separate factors. Always cite **edition, server type, region, and pricing date** in comparisons.

### 5.2. SAE Standard Example: 24/7 `order-service`

Assume a Spring Boot app with **2 always-on instances**:

- Each instance: **1 vCPU + 2 GB RAM**, temp disk ≤ 20 GiB.
- Runs **720 hours/month = 2,592,000 seconds/instance**.
- No autoscaling swings; both replicas stay up all month.
- **SAE Standard**, **default server**, using doc reference rate **Singapore USD 0.00001069/CU** (27/05/2026 docs), excluding resource plans/discounts.
- Excludes ALB, RDS, outbound traffic, SLS, ARMS advanced monitoring, and MSE.

```text
vCPU_seconds = 2 instances × 1 vCPU × 2,592,000
             = 5,184,000 vCPU-seconds
vCPU_CU      = 5,184,000 × 1 = 5,184,000 CU

Memory_seconds = 2 × 2 GB × 2,592,000
               = 10,368,000 GB-seconds
Memory_CU      = 10,368,000 × 0.25 = 2,592,000 CU

Disk_CU = 0  (within 20 GiB free/default per instance)

SAE_CU = 5,184,000 + 2,592,000 = 7,776,000 CU
SAE_compute_estimate = 7,776,000 × USD 0.00001069
                     = USD 83.12544 ≈ USD 83.13/month
```

**USD 83.13** is strictly an illustrative Singapore reference figure, not a live commercial quote; use `P_SAE_region` for other regions. Crucially, **never add FC invocation fees to SAE**, because SAE already bills app instance × duration/CU.

### 5.3. Impact of Autoscaling on SAE

Suppose baseline stays 2 instances, and **100 hours in the month** require 3 extra peak instances at 1 vCPU + 2 GB each:

```text
Baseline CU = 7,776,000
Extra instance-seconds = 3 instances × 100 h × 3,600 s/h
                       = 1,080,000 instance-seconds
Extra CU = 1,080,000 × (1 CPU × 1 + 2 GB × 0.25)
         = 1,620,000 CU

Monthly CU estimate = 9,396,000 CU
Extra compute cost ≈ 1,620,000 × 0.00001069
                   ≈ USD 17.32
Total ≈ USD 100.45/month (excluding other items)
```

Do not plug `maxReplicas=5` into all 720 hours when bursts last only 100 hours. Equally, **do not take 20% average CPU utilization and slash cost estimates by 80%**; savings require actual scaling/rightsizing verified against min instances and app specs.

SAE bills by time duration with **billing generation lag**; never view a few hours' delay as proof that stopping an app eliminated fees.

### 5.4. Scale-to-Zero Does Not Apply to Every Spring Boot Microservice

SAE 2.0 docs updated **01/04/2026** clarify **scale-to-zero supports only certain web scenarios** under request-allocated CPU mode; **microservice scenarios are unsupported**, typically due to Java cold starts and serving latency.

Therefore:

- Never assume **`min replicas=0`** in budgets for every Spring Boot microservice without checking edition/mode support.
- For web apps supporting scale-to-zero, weigh active runtime hours against cold-start cost/SLOs.
- For services using service discovery, long-lived connections, scheduled jobs, or background workers, budget an appropriate baseline.
- When stopping/deleting an SAE app, **supporting services** like ALB, NAT, RDS, SLS, and OSS **do not automatically stop billing**.

### 5.5. Services Related to SAE

SAE docs list separately billed services:

- **Ingress:** Public/Private ALB, NLB, CLB, API Gateway, MSE cloud-native gateway.
- **Outbound:** NAT Gateway, EIP, CDT, and data transfer.
- **Data:** RDS/PolarDB, OSS, NAS, Cache, MQ.
- **Service governance:** MSE capabilities differ across SAE Standard/Professional.
- **Observability:** ARMS Advanced Monitoring and SLS bill by edition/integration mode.
- **Security/DR:** WAF, backups, KMS, and cross-region standby if used.

SAE cuts cluster/node operations toil—an **operational TCO** benefit—which never implies supporting services become free.

## 6. Managed ACK on ECS: Billed by Node, Not Just Pod Usage

### 6.1. ACK Bill Components

In **ACK managed clusters**, workload nodes are typically ECS worker nodes. **ACK managed Pro** per June 2026 docs carries an hourly **cluster management fee**, referenced at **USD 0.09/cluster-hour** depending on region. **ACK managed Basic** skips this fee while still billing cloud resources; it is not a "free cluster."

Typical charges:

| Item | Unit | Reality |
| --- | --- | --- |
| ACK managed Pro control plane | Cluster-hour | Management fee even with few pods |
| ECS worker nodes | Instance-hour or subscription/savings plan | Bills whenever nodes run, even with idle CPU |
| System/data disks | Disk size × duration, snapshots | Billed beyond compute per config |
| ALB/CLB/NLB | Instance/LCU and traffic | Ingress and API server exposure per cluster setup |
| NAT/EIP/CDT | Gateway, CU, bandwidth/traffic | Pods pulling public images, calling Internet APIs, serving responses |
| NAS/OSS | Storage/requests | Persistent data and objects |
| SLS/Prometheus/ARMS | Logs, metrics, traces | Ingestion volume and retention |
| ACR | Registry service/image transfer | Edition and image storage |
| ECI/ACS virtual nodes (if used) | Per pod | Serverless burst beyond ECS node pools |

**ACK dedicated clusters** differ, including customer-owned ECS master nodes; never apply managed Pro rates to dedicated clusters. **ACK Serverless/ACS** follows its own model below.

### 6.2. Node Capacity and Bin Packing

Kubernetes `requests` guide scheduler placement; `limits` enforce ceilings. On **ACK ECS nodes**, compute bills follow **running node instances**, not the sum of pod requests.

Example:

```text
One ECS worker node:
  4 vCPU / 8 GiB memory (nominal)
  Reserved for OS, kubelet, DaemonSets, system pods: > 0

One order-service pod:
  requests 0.5 CPU / 1 GiB memory
  limits   1 CPU / 2 GiB memory

Theoretical raw nominal max pods = min(4/0.5, 8/1) = 8
Actual usable pods <= 8 due to kube/system reserved, memory,
PDBs, topology spread, anti-affinity, DaemonSets, and headroom.
```

Never plug `8 pods/node` into production budgets without checking **Node Allocatable** and HA rules. Spreading across 2 AZs with single-AZ fault tolerance often requires more nodes than idealized bin packing.

### 6.3. ACK Managed Pro Example: Minimum Fixed Baseline

Assume a **training model**, not a real ECS quote:

- 1 ACK managed Pro cluster running 720 hours/month.
- 3 always-on ECS worker nodes.
- Hypothetical rate **each ECS node = USD 0.08/hour** solely for math; real node pricing varies by region, family, and plan.
- Reference cluster management fee **USD 0.09/hour**.
- Excludes disks, ALB, NAT, ACR, SLS, ARMS, networking, and RDS.

```text
ACK Pro control plane = 1 × 720 h × $0.09/h = $64.80
Worker compute        = 3 × 720 h × $0.08/h = $172.80
ACK + nodes subtotal  = $237.60/month
```

**Interpretation:** these **3 nodes can host many workloads**, not solely 2 `order-service` pods. If 20 microservices share the cluster, allocate cluster/node spend across **requests, usage, reserved shares, namespaces, or cost centers** via clear rules. Dedicating an entire 3-node cluster to 2 pods yields poor unit economics compared to high-density shared usage.

### 6.4. Autoscaling on ACK Does Not Always Cut Spend Immediately

- **HPA** scales **pods**, not ECS nodes directly; shrinking from 10 pods to 2 while keeping 5 nodes leaves all 5 nodes billing.
- **Cluster Autoscaler/Auto Scaling** shrinks node pools once pods leave, subject to PodDisruptionBudgets, DaemonSets, cooldowns, and drain rules.
- **Kubernetes requests/limits** aren't direct cloud bill lines, yet they govern **bin packing and node count**.
- **Spot/preemptible ECS** or savings plans cut unit node prices if workloads tolerate preemption or remain steady.
- **Multi-AZ** spreading boosts HA at the cost of bin-packing density; budget HA overhead in baselines.
- **Idle nodes** keep billing; saving money requires actually terminating/releasing nodes per policy.

### 6.5. Optimizing ACK with the Right Data

Inspect at least:

1. Billable node hours and instance types (actual rates).
2. Node allocatable CPU/memory and requested vs. used ratios.
3. Cross-AZ pod distribution, fragmentation, and over-requested specs.
4. Nodes safely removable after PDB/headroom checks.
5. Shared ALB/CLB/NAT, PVC, SLS, and ACR spend.
6. 24/7 baseline workloads vs. Jobs suitable for ECI/ACS burst.
7. Reserved/Savings Plan coverage vs. baseline stability risk.
8. Migration/scaling/DR drill overhead and operational complexity.

Never set requests artificially low just to pack more pods: OOMs, CPU throttling, latency spikes, and AZ outages inflict **business losses** far exceeding cloud savings.

## 7. Serverless Containers: ECI, ACS, and ACK Serverless Status

### 7.1. ECI: Paying by Pod/Instance Specification

**Elastic Container Instance (ECI)** runs containers without managing ECS nodes. Two compute billing modes per **26/08/2026** docs:

- **vCPU + memory pricing:** cost = (`configured vCPU × vCPU rate + configured memory × memory rate`) × billable seconds.
- **ECS instance type pricing:** bills by selected ECS type, often for GPUs or specialized hardware.

ECI is **billed per second** and settled hourly, starting from **image pull (`Pending`)** until termination (`Succeeded`/`Failed`) per product rules. **Bills follow requested/configured specs, not CPU utilization.** Unsupported spec combinations get rounded/adjusted, so inspect **actual provisioned ECI specs**, not just your YAML request.

ECI bills separately for image caches, data caches, expanded temporary storage, disks/snapshots, EIP/NAT, and related services. In hybrid ACK, pods on ECI virtual nodes bill under ECI, while pods on ECS nodes fall under ECS node bills—never double-count both.

### 7.2. ECI Example: Two Always-On Pods

2026 ECI doc reference rates for vCPU/memory billing:

- `P_CPU = USD 0.0000077/vCPU-second`.
- `P_MEM = USD 0.00000096/GiB-second`.

Suppose 2 pods, each **1 vCPU and 2 GiB**, run 720 hours/month with no GPU or extra storage:

```text
Per-pod per-second = 1 × 0.0000077 + 2 × 0.00000096
                   = USD 0.00000962/s

Total = 2 pods × 2,592,000 s × 0.00000962
      = USD 49.87008 ≈ USD 49.87/month
```

This is **ECI compute-only** under stated assumptions, excluding networking/storage/caches, quotas, spec adjustments, and cluster resources. For batch Jobs that start and finish, never multiply by 720 hours—sum actual billable seconds per pod.

### 7.3. ACS: Billing by Summed Limits and Spec Rounding

**Container Compute Service (ACS)** supplies pod and cluster compute; **09/10/2026** docs state:

- Billed by the **sum of container CPU/memory limits in the pod**.
- If the sum doesn't match a supported tier, the system **rounds up** to the nearest supported spec.
- Per-second billing, settled hourly.
- Formula: `(vCPU × rateCPU + memoryGiB × rateMEM + GPU × rateGPU) × billableSeconds`.
- **Ephemeral storage** includes a default free quota per docs (typically 30 GiB for running pods); excess storage and hibernation follow separate rules.
- Pod class, QoS, architecture, and region alter pricing factors.

Example for the same **2 pods, 1 vCPU/2 GiB**, 720 hours at reference rates for **ACS general-purpose default QoS outside Mainland China**: `P_CPU = USD 0.00000381/vCPU-second`; `P_MEM = USD 0.00000192/GiB-second`.

```text
Per-pod per-second = (1 × 0.00000381 + 2 × 0.00000192)
                   = USD 0.00000765/s
Total = 2 × 2,592,000 × 0.00000765
      = USD 39.6576 ≈ USD 39.66/month
```

Never conclude **ACS always beats ECI or SAE** from this table alone: availability, scheduling, service overhead, regions, purchase terms, QoS, and spec rounding differ. If a pod requests `1.5 vCPU / 3.5 GiB` and ACS rounds up to the next tier, real charges exceed naive unrounded math. Verify actual provisioned specs post-launch.

### 7.4. Important Update on ACK Serverless

Alibaba Cloud docs (**10/10/2026**) state: since **17/02/2025**, **new users can no longer create legacy ACK Serverless clusters**. Existing entitled accounts/clusters continue under existing quotas. For new serverless Kubernetes needs, evaluate:

1. **ACS clusters** powered by Container Compute Service.
2. **ACK Managed Cluster Pro** paired with serverless compute via ECI or ACS (where supported).
3. **SAE/FC** when Kubernetes APIs are unnecessary.

Therefore, **do not put legacy ACK Serverless into default architectures for new accounts** based on outdated blog posts. For organizations already running ACK Serverless, spend tracks ECI and cloud resources; ACK Serverless Pro control-plane fees follow separate policies, listed in 03/2026 docs as free during preview—subject to change, so check live console pricing.

### 7.5. Why Container Jobs Still Bill While Pending

ECI/ACS start billing once image pulling begins per respective documentation. Huge images, cold pulls across NAT, missing image caches, or distant registries inflate **billable seconds** and batch duration even if business code runs for seconds.

Optimizations:

- Keep images slim, layer-cached, and avoid downloading dependencies at runtime.
- Place registries close to workloads and use private ACR endpoints where supported.
- Track pull times, Pod Pending duration, and retry counts in logs.
- Minimize startup-to-exit wall time and terminate completed Jobs cleanly.
- Cap job concurrency so RDS/OSS don't bottleneck and stretch pod runtimes.

## 8. Pricing Model Comparison: Align Units Before Choosing Platforms

| Platform | Primary Compute Meter | Baseline When Idle? | Scale-to-Zero Behavior | Ancillary Costs to Track |
| --- | --- | --- | --- | --- |
| **FC elastic CPU** | Invocations + active vCPU/GB-seconds + idle/disk CUs | Zero if `min=0` and no held resources; yes if kept warm | Supported in select configs; cold starts | CDT, SLS, OSS, triggers, provisioned/GPU |
| **SAE Standard** | Configured instances × CPU/memory/disk seconds → CUs | Yes while app replicas run | Supported only for specific web modes/scenarios | Ingress, NAT, RDS, SLS/ARMS/MSE |
| **ACK managed Pro + ECS** | Cluster-hours + ECS node-hours (+ add-ons) | Yes while cluster/nodes run | Zero pods alone won't stop node bills | ALB, NAT, PVCs, logs, ACR, backups |
| **ECI pods** | Configured vCPU/memory or ECS type × seconds | Zero once pod exits; cloud resources may remain | Completed jobs/pods stop compute billing | Pull/startup time, caches, disks, networking |
| **ACS pods** | Summed CPU/memory limits (rounded spec) × seconds | Zero once pod exits; cluster/network may remain | Per pod/Job lifecycle | QoS, architecture, disks, load balancers |
| **Legacy ACK Serverless** | ECI compute + cloud resources and cluster management per tier | Scales with running ECI pods | Per pod lifecycle | Not default option for new users |

**Never double-count:** once you account for full ECS worker nodes in ACK, do not also multiply `pod requests × CPU rate` as if pods ran on ECI. Conversely, pods scheduled onto ECI virtual nodes must be separated from ECS node-pool bills.

## 9. Illustrative Cost Comparison Table and How to Read It Properly

Assume **two 24/7 Spring Boot instances/pods**, each 1 vCPU + 2 GB/GiB, for a 720-hour month. This **excludes request volume** and **is not an invocation-driven FC workload**, so never copy Section 4.3's FC figure across to 24/7 comparisons.

| Option | Formula | Compute/Control-Plane Estimate |
| --- | --- | ---: |
| SAE Standard, Singapore reference rate | 7,776,000 CU × $0.00001069 | **$83.13** |
| ECI configured vCPU/memory | 2 × 2,592,000 s × ($0.0000077 + 2 × $0.00000096) | **$49.87** |
| ACS general-purpose default QoS outside Mainland China | 2 × 2,592,000 s × ($0.00000381 + 2 × $0.00000192) | **$39.66** |
| ACK managed Pro, **3 hypothetical $0.08/h nodes** | $0.09 × 720 + 3 × $0.08 × 720 | **$237.60** for **shared** cluster + nodes |
| FC event-driven separate example, 1M req × 200 ms | 137,500 CU × $0.000020 | **$2.75** for a **different** profile (not directly comparable) |

**Four mandatory caveats:**

1. The table mixes **compute-only** and **cluster + node** costs—do not declare a "cheapest production platform" from it. ACK shares those 3 nodes across multiple workloads using allocation rules.
2. SAE, ECI, and ACS rates come from **official 2026 illustrative reference tables** that vary by region, spec, QoS, and commercial offers—never treat them as universal quotes.
3. The FC example executes **200,000 request-seconds** total, completely unlike **two replicas running 2,592,000 seconds each**. Fair comparisons require matching request volume, latency, concurrency, warm minimums, and SLOs.
4. **TCO** still needs RDS, OSS, ALB, NAT/CDT, logs/traces, DR, networking, TLS/WAF, storage, and operations labor.

## 10. Building a Parameterized Cost Model

A sound model evaluates **by time slice**, not just monthly averages.

### 10.1. Sample Input Table

| Parameter | Base | Peak | DR | Source |
| --- | --- | --- | --- | --- |
| `Requests` | 1M/month | 5M/month | 1M/month in Region B | CloudMonitor/ALB |
| `Average duration` | 0.2s | 0.3s | 0.25s | ARMS/FC logs |
| `Min replicas` | 2 | 2 | 2 | SLO/HA policy |
| `Max replicas` | 4 | 10 | 10 | Load tests/quotas |
| `Hours at each size` | 600h base | 120h peak | Per drill/outage | HPA/SAE metrics |
| `vCPU per instance` | 1 | 1 | 1 | Measured sizing |
| `Memory per instance` | 2 GiB | 2 GiB | 2 GiB | JVM heap + overhead |
| `Internet egress` | 100 GiB | 400 GiB | 200 GiB | CDT |
| `Log ingestion` | 50 GiB | 150 GiB | 70 GiB | SLS |
| `Database` | 1 RDS primary | High IOPS | RDS backup/standby | RDS bill |
| `Storage` | OSS + persistent disks | Traffic-sensitive | Extra backups/copies | OSS/NAS/ESSD |

These figures are **synthetic exercises**, not real usage. Never blindly sum `600h base + 120h peak + 720h DR` as if DR ran active all month unless warm standby truly runs 720h. Build non-overlapping timeline buckets.

### 10.2. Hourly Formulas

```text
for each hour h:
  FC_CU_h =
      invocation_count_h * k_invocation
    + active_instance_seconds_h * configured_vCPU * k_vCPU
    + (active + idle)_memory_GB_seconds_h * k_memory
    + disk/GPU/deep_sleep contributions

  SAE_CU_h =
      Σ_replicas(seconds_running_h * vCPU * k_SAE_CPU)
    + Σ_replicas(seconds_running_h * memory_GB * k_SAE_MEMORY)
    + disk contribution

  ACK_cost_h =
      ACK_cluster_fee_h
    + Σ_ECS_nodes(actual_node_billable_hours * node_rate)
    + other cloud resources

  ECI_cost_h =
      Σ_ECI_pods[(vCPU * rate_CPU + memory * rate_MEM)
                 * actual_pod_billable_seconds]
    + cache/storage/network

  ACS_cost_h =
      Σ_ACS_pods[(rounded_vCPU * rate_CPU
                 + rounded_memory * rate_MEM)
                 * actual_pod_billable_seconds]
    + cluster/service resources

monthly estimate = Σ_hourly_compute + shared-services
                   - applicable plan/discount credits
```

For **FC**, monthly tiered CU pricing, **hourly minimums/rounding**, and resource plans can diverge from flat monthly math; apply **regional tiers**. For **SAE**, distinguish editions and server types. For **ECS**, actual node costs may reflect subscriptions/RIs/savings plans rather than pure hourly PAYG rates.

### 10.3. Cost per Request and per Order

```text
Cost per 1,000 requests =
  (Fully loaded cost allocated to service / successful requests) × 1,000

Cost per order =
  (Cost allocated to order workflow) / successful orders

Cloud spend as % of gross margin =
  (Total relevant cloud costs / Gross margin) × 100%
```

**Pick the right denominator:** retried/4xx/5xx requests still cost money without generating revenue. Cost per successful order climbs during retry storms even when request counts stay flat. Allocate shared DB/ALB costs sensibly and document rules in dashboards.

### 10.4. Sources of Estimation Variance

- Traffic bursts have **higher p99** than averages, forcing extra replicas/instances.
- FC runtimes face cold starts, concurrency caps, and idle/provisioned time; `t` does not always equal billable duration.
- Kubernetes requests/limits **round up** to supported ECI/ACS specs.
- Spring Boot CPU includes GC, JIT warm-up, class loading, heap headroom, and JDBC pools.
- Autoscaler cooldowns and boot delays keep `actual instance-hours > workload-seconds`.
- Node bin-packing is constrained by zone spread, DaemonSets, PDBs, and capacity reservations.
- Logging/tracing sampling shifts bills; NAT Gateway and ALB LCU scale non-linearly with traffic.
- Promotions, canaries, blue-green deploys, and DR **temporarily run duplicate versions**.
- Purchased resource plans offset charges under priority/expiration rules, not simple cash subtraction.
- FX, taxes, billing regions, contracts, and promos shift invoices from list pricing.

## 11. Integrating Network, Storage, Database, and Observability Costs

### 11.1. Networking

Frequently missed items:

- **ALB/NLB/CLB:** instance/capacity (LCU/CU) fees, traffic, rules, static IPs by type.
- **NAT Gateway:** instance/CU usage processing egress when pods/functions reach the Internet, including public image pulls.
- **EIP/Internet bandwidth:** Internet traffic, large outbound payloads, domains, API Gateway.
- **CDT:** aggregates outbound Internet and cross-region traffic for eligible services; notably, FC traffic aggregates through CDT.
- **CDN/ESA/WAF/Anti-DDoS:** per ingress architecture and security mandates.
- **Cross-region replication:** RDS/OSS/ACR sync or DR requires budgeting Region B network + storage.

Practice: never enter the same egress volume twice under both CDT and EIP, or ALB and CDN, when pricing rules indicate it bills in one place. Inspect real **Billable Items** in Expenses and Costs to prevent double-counting.

### 11.2. Database and Storage

- **RDS/MySQL:** instance compute, storage, data/log backups, read replicas, and I/O per billing mode.
- **OSS:** storage classes, requests, lifecycles, replication, retrieval/transfers.
- **NAS/ESSD:** persistent volumes, snapshots, cross-region copies, IOPS/throughput, backups.
- **Ephemeral storage:** free only within documented FC/SAE/ACS quotas; overages bill.
- **Container Registry:** image storage, editions, and cross-region distribution.

With serverless, cheap compute can trigger **DB connection explosions** during autoscaling. If 100 FC/SAE/ECI instances each open a 20-connection pool, RDS sees **2,000 connections**—requiring pool caps, backpressure, concurrency limits, and properly sized DB tiers. RDS upgrade costs can easily dwarf the compute difference between FC and SAE.

### 11.3. Logs, Metrics, and Traces

Estimation template:

```text
Log_cost =
  ingestion_GiB × price_ingest
+ retained_GiB × price_storage × time
+ query/index/scan charges (if applicable)

Tracing_cost =
  ingested_spans / samples × applicable price
+ retention/index storage

Monitor_cost =
  metrics cardinality/samples × unit price
+ alerting/service fees per policy
```

At 20 log lines per request and 2 KB per line, 1 million requests emit roughly **40 GB of raw logs** (20 × 2 KB × 1,000,000 ≈ 40 GB by unit convention) before indexing/compression/metadata. This is illustrative; real volumes vary by encoding, line length, and sampling. Slashing logs recklessly blinds audits—optimize using **structured logs**, tiered retention, smart trace sampling, and scrubbing PII/secrets.

## 12. Autoscaling, Java Performance, and Targeted Optimization

### 12.1. Rightsize Before Picking a Platform

For Spring Boot:

1. Measure RSS memory, heap, metaspace, direct buffers, native allocations, and GC pauses.
2. Measure peak CPU, throttling, p95/p99 latency, and per-instance throughput.
3. Size `requests`/`limits` or SAE/FC specs with headroom; never set JVM heap to 100% of the memory limit.
4. Test smaller vCPU/memory specs **under realistic load**, measuring instance counts and errors.
5. Run canaries, roll back if SLOs dip, and record costs at verified rates.

A 2 vCPU / 4 GB config may or may not handle double the throughput of 1 vCPU / 2 GB depending on DB-bound vs. CPU-bound behavior. Measure **cost per successful request**, not just price per instance.

### 12.2. Optimizing FC

- Use `minInstances = 0` for cold-start-tolerant functions where appropriate.
- For strict p95 latency, schedule **minimal warm instances during active windows** and track idle spend.
- Shrink packages/images, initialize SDK/DB clients outside request handlers, and reuse connections safely.
- Benchmark CPU/memory specs, concurrency, and batch sizes to cut instance-seconds without timeouts.
- Set DLQs/retry limits and idempotency to prevent runaway retry invocations.
- Watch logs, OSS access, outbound traffic, and hourly minimum fees.

### 12.3. Optimizing SAE

- Set `min/max instances` to HA and peak requirements; autoscale on reliable metrics.
- For stateless web apps, verify **whether scale-to-zero is supported** and cold starts are acceptable.
- Optimize Spring Boot startup, heap, and lazy initialization to shrink per-instance specs.
- Pick editions for needed features without assuming beta/free tiers in long-term budgets.
- Budget ALB/MSE/Nacos/ARMS/SLS fees per edition rather than assuming SAE bundles everything free.
- Stop/delete dev environments off-hours cleanly and verify supporting cloud services stopped billing.

### 12.4. Optimizing ACK/ECS

- Compare actual pod requests against node allocatable; **bin-pack** sensibly while keeping HA/headroom.
- Pair HPA with Cluster Autoscaler so node counts genuinely drop when load falls.
- Use Spot for preemption-tolerant batches/stateless workers while holding critical baselines on on-demand.
- Cover **observed steady baselines** with savings plans/RIs—never commit peaks.
- Consolidate microservices onto shared clusters where isolation/compliance permits.
- Retire unused node pools properly (drain, detach, release) instead of just scaling Deployments to 0.
- Burst short peaks onto ECI/ACS instead of keeping idle ECS nodes waiting.

### 12.5. Optimizing ECI/ACS

- Ensure Jobs exit cleanly upon completion.
- Cut image pull and startup times via ACR caches and private endpoints.
- Check **actual provisioned/rounded specs** and QoS classes before finalizing estimates.
- Trim extra temp storage and unneeded volumes while protecting persistent data.
- Benchmark CPU/memory/GPU across classes, multi-AZ placement, and scale-out failures.
- Inside ACK/ACS clusters, include cluster/cloud-resource fees at real offer rates, not just pod-seconds.

## 13. Cost Governance and Alibaba Cloud Invoice Reconciliation

### 13.1. Essential Tools

| Tool | What It Does | Caveats |
| --- | --- | --- |
| **Pricing Calculator** | Pre-creation cost estimates across regions/specs | Reference pricing; verify live offers |
| **Expenses and Costs / Billing Details** | Actual accrued charges and billing items | Bill generation lag |
| **Cost Analysis** | Group spend by product, account, tag, time | Requires enabled cost allocation tags |
| **Cost Allocation Tags** | Attribute by `project`, `env`, `team` | Only enabled keys populate eligible bills |
| **Cost Centers** | Group by unit, department, app, environment | Shared resources need allocation rules |
| **Budget Management** | Budgets and actual/forecast alerts | Does not auto-shut off services |
| **Cost Alerts / Anomaly Detection** | Spot abnormal spend spikes | Assign owners and sensible thresholds |
| **ACK Cost Insights** | Workload/namespace/node cost splits | Must reconcile against ECS/cluster bills |
| **SAE Billing/Usage Details** | Check CU/instance-seconds per app | Application ID, edition, billable items |
| **FC Resource Usage Details** | Check invocations, CUs, actual durations | Filter by region/function and state |

Per **Cost Allocation Tags** docs updated 09/2026, only **enabled** tag keys populate new allocation data; enabling today **does not retroactively split historical bills**. Tag data can also lag attachment/activation, so standardize tags at resource creation.

### 13.2. Minimum Tag Taxonomy

Use consistent keys:

```text
project        = learning-shop
environment    = prod | staging | dev
service        = order-service | invoice-generator | export-job
team           = platform | commerce | finance
cost-center    = cc-001 | cc-002
owner          = team-alias
lifecycle      = persistent | temporary
```

Never store sensitive data in tags. Organizations must decide whether shared ALB/NAT/ACK clusters/RDS allocate by **requests, pod requested CPU-hours, chargeback, or fixed ratios**. If using fixed ratios, schedule reviews so outdated weights do not skew optimization decisions.

### 13.3. Budgets and Alerts

Suppose a test budget for `learning-shop` is a hypothetical **USD 200/month** with policy thresholds:

| Threshold | Purpose | Action |
| --- | --- | --- |
| 50% budget | Early heads-up | Review spend trend and newly provisioned resources |
| 80% budget | Owner review | Inspect idle ACK nodes, warm FC instances, SAE min replicas |
| 100% budget | Escalation | Hold/approve non-essential spend; never kill prod blindly |
| Forecast > 120% | Trend warning | Check traffic growth vs. misconfiguration/billing anomaly |

2026 Budget Management docs emphasize actual/forecast and alerts have **latency** (e.g., alerts often fire the day after crossing a threshold). Thus **budget alerts are not hard spending caps**; combine quotas, RAM permissions, and deployment approvals while avoiding shutting down critical apps over spend alerts.

### 13.4. Monthly Reconciliation Workflow

1. Archive pre-release forecasts with traffic assumptions, instance-hours, CUs, storage/network, and pricing sheets.
2. Post-deploy, pull FC/SAE resource usage or ACK/ECI/ACS pod/node usage.
3. Inspect **Billable Item, Region, Application/Instance ID, Time Range** in Expenses and Costs.
4. Reconcile **quantity** variances first, then **unit price**, **discounts/plans**, and **shared service fees**.
5. Trace root causes: stuck min instances, leftover nodes, image pulls, log surges, egress, RDS scaling, backups, wrong region.
6. Update forecasts and optimization runbooks with owners, rollbacks, and SLO verification.
7. Book savings **from actual settled bills**, not theoretical node/pod counts.

### 13.5. FinOps Metrics to Report

- Actual vs. budget and month-end forecast.
- Compute spend by platform: FC, SAE, ECS/ACK, ECI/ACS.
- Cost per 1,000 requests and cost per successful order.
- CPU/memory rightsizing headroom and idle node-hours.
- Share of baseline covered by savings plans/RIs/resource plans.
- FC cold-start count and idle/provisioned compute hours.
- SAE autoscaling replica-hours and high-water marks.
- SLS log GB/requests and NAT/ALB/CDT egress share.
- Team/project allocation coverage (% spend tagged/owned).
- Post-optimization SLO/availability and DR readiness.

## 14. Choose Platforms by Workload Fit, Not One Example's Lowest Sticker Price

### 14.1. Decision Matrix

| Criterion | FC | SAE | ACK on ECS | ECI/ACS |
| --- | --- | --- | --- | --- |
| Short event-driven tasks | Great fit | Possible, keeps app alive | Good if cluster exists | Great fit for container Jobs |
| 24/7 Spring Boot API | Watch cold starts/concurrency | Great fit | Great fit if K8s needed | Fits if pod billing preferred |
| Microservice discovery/governance | DIY integration | Built-in by edition | Self-managed K8s stack | Usually via cluster/K8s stack |
| Heavy bursty traffic | Request-elastic | Policy autoscaling | HPA + node scaling | Elastic pod provisioning |
| Pod-level K8s APIs/CRDs | Not Kubernetes | Hides raw K8s controls | Full power | Available via ACS/ACK+ECI models |
| Idle cost | Low if truly `min=0` | Bills while instances run | Cluster/nodes keep billing | Stops compute fee when pod exits |
| Operational control | Minimal runtime ops | Managed PaaS | Flexible, higher ops | Pod management without node ops |
| Long connections/streaming | Check FC limits/features | Usually fits | Good fit | Fits per spec |
| Network/DB/OSS integrations | Available, billed separately | Available, billed separately | Available, billed separately | Available, billed separately |

### 14.2. Recommendations for the Three Shop Components

**`invoice-generator`:** generates a PDF per new order with low-to-moderate volume and no strict synchronous HTTP latency need. **Benchmark FC** first; if jobs run long or need heavy native libraries/headless Chrome awkward in FC, evaluate ECI/ACS Jobs. Budget invocations, duration, retries, OSS ops, and outbound.

**`order-service`:** 24/7 Spring Boot API with heavy RDS pooling, tight p95 latency, and multi-AZ HA. Compare **SAE Standard**, **ACK on ECS** if cluster/skills already exist, or **ECI/ACS** for pod-level billing with Kubernetes support. Decide by SLOs, baseline replicas, RDS pools, HA, and full TCO.

**`nightly-export`:** runs 15–30 minutes/night (assumed), needing no 24/7 node. Prefer **FC if runtime/limits fit** or a **Kubernetes Job on ECI/ACS**; if an existing always-on ACK cluster has spare off-peak node capacity, running the batch there can yield a lower **incremental cost** than spinning up new serverless containers.

### 14.3. When a Platform Looks Cheaper on Paper Yet Costs More in Practice

- FC `min=0` cuts idle spend while cold starts degrade checkout p99 and conversions.
- ACK crams workloads onto fewer nodes while leaving zero headroom for an AZ failure.
- SAE cuts node ops while unbudgeted MSE/ARMS/ALB/DB fees pile up.
- ECI bills tiny business compute while slow NAT image pulls inflate pull-time charges.
- ACS rounds specs up beyond original CPU requests.
- Overbought Reserved Instances waste unused commitments above on-demand baselines.
- Overusing Spot causes preemptions, job retries, and p99/SLO misses.
- Disabling logging saves pennies while blinding data/security incident response.

## 15. Lab Exercise: Building Estimates and Reconciling Invoices

### 15.1. Lab Objectives

Build a **monthly cost estimate sheet** for three `CLOUD_PROVIDERS_ALIBABA` workloads on Alibaba Cloud:

- `invoice-generator`: 1,000,000 calls/month, 200ms/call, 0.5 vCPU / 1 GB memory.
- `order-service`: Spring Boot running 2 replicas, 1 vCPU / 2 GiB each, 24h/day, plus 100 peak hours adding 3 replicas.
- `nightly-export`: one container/Job running **30 minutes/day**, configured at 2 vCPU / 4 GiB, 30 days/month.

Inputs are **academic assumptions**; never touch production resources without authorization.

### 15.2. Part A — Compute FC in CUs

1. Record date, region, CPU/GPU function type, billing mode, and CU tier.
2. Compute active instance-seconds, invocation CUs, vCPU CUs, and memory CUs.
3. Check free disk quota, min instances, active/idle hours, and hourly minimum charges.
4. Estimate FC with `min=0` vs. `min=1`, explaining cold-start latency trade-offs.
5. Add OSS requests/storage, SLS logs, and CDT egress for a **fully loaded estimate**.

**Evidence:** worksheet/formulas and both scenarios with stated assumptions—never copy USD 2.75 without ancillary costs.

### 15.3. Part B — Compute SAE and Autoscaling

1. Pick SAE Standard/default server in a supported region, noting vCPU/memory factors and CU rate at lab time.
2. Calculate `2 replicas × 720 h` plus `3 extra replicas × 100 h`.
3. Verify whether the app mode permits scale-to-zero—never assume every Spring Boot microservice does.
4. Add ALB/NAT/RDS/SLS/ARMS per actual usage.
5. Build a sensitivity table across **50, 100, and 200 peak hours** instead of one static number.

**Evidence:** baseline CUs, peak CUs, compute-only USD, and fully loaded USD (or symbolic rates if regional quotes are unavailable).

### 15.4. Part C — Compute ACK/ECS and Serverless Pods

1. Choose ACK managed Pro/Basic as appropriate and note cluster management fees.
2. Size ECS worker nodes for `order-service` using `Node Allocatable`, zone spread, DaemonSets, and N+1 headroom.
3. Pull real node rates from Pricing Calculator or mark **hypothetical rates** clearly without an account.
4. Sum cluster fees + node-hours + disks + ALB/NAT/ACR/logs.
5. Compute ECI Pod compute for `order-service`, and ACS Pod compute (using **resource limits** + rounded specs) at matching regional rates.
6. Compute `nightly-export`: 30 × 30 min = **900 min = 15 hours** billable work, adding image pull/setup/pending time.
7. Compare running the batch on **already-paid** ACK ECS nodes vs. ECI/ACS serverless containers.

**Evidence:** clear breakdown of compute, cluster fees, storage/network, and shared costs.

### 15.5. Part D — Enable Cost Visibility

Where an authorized lab account exists:

1. Tag supported resources with `project=learning-shop`, `env=lab`, `service=...`.
2. Open **Expenses and Costs → Cost Allocation Tags** and enable required allocation keys.
3. Create a lab cost budget and alert, noting data/alert lag.
4. Inspect FC Resource Usage Details, SAE Usage Details, or ACK Cost Insights/ECI bills for actual usage.
5. Reconcile bills by product, region, billable item, and resource ID once updated.
6. Record **estimate-to-actual deltas** and causes without retroactively faking initial assumptions.
7. Delete/stop test resources cleanly post-lab and verify supporting services stopped billing.

### 15.6. Submission Table

| Platform | Compute | Management | Shared Services | Total/Month | Estimate Confidence |
| --- | ---: | ---: | ---: | ---: | --- |
| FC | $... | $0 or per mode | $... | $... | Base/Peak, latency |
| SAE | $... | Per SAE pricing | $... | $... | Edition/region |
| ACK + ECS | $... | $... | $... | $... | Node capacity/HA |
| ECI pods | $... | Per cluster if any | $... | $... | Real provisioned spec |
| ACS pods | $... | Per cluster type | $... | $... | Rounded limits/QoS |

Never write "0" for unknown fees; write **TBD** with price source, owner, and verification plan.

### 15.7. Completion Criteria

| Criterion | Required Evidence |
| --- | --- |
| Meter mastery | Accurately explains FC/SAE CUs vs. ACK node-hours vs. ECI/ACS pod-seconds |
| FC math | Includes invocation/CPU/memory/idle CUs and hourly minimums where relevant |
| SAE math | Applies exact Standard CU factors and excess disk charges |
| ACK/ECS | Accounts for node-hours, cluster fees, node allocatable, and supporting services |
| ECI/ACS | Accounts for pod billable seconds, spec rounding, QoS/limits |
| SLOs | Includes base/peak/DR scenarios without unsafe cuts |
| Full cost | Includes networking, storage, DB, logging/observability |
| Governance | Includes cost tags, budgets, estimate-vs-actual reconciliation |
| Honesty | Clearly separates reference rates from live quotes/bills |
| Optimization | Proposes actionable improvements with operational/rollback risks |

### 15.8. Self-Check Questions

1. Why do FC and SAE both use CUs yet cannot share one coefficient table?
2. For 1M FC invocations at 0.5 vCPU/1 GB and 200 ms, why don't you multiply 1M by 720 hours?
3. Raising FC minimum instance count from 0 to 1 impacts which fees and trades off which latency metric?
4. Why does a request returning HTTP 500 after function execution still incur fees?
5. When does FC's USD 0.01 hourly minimum fee matter significantly?
6. Why must you never use a promotion expiring 27/08/2026 as default pricing for later months?
7. How many CUs/instance-second does 1 vCPU / 2 GB SAE Standard consume under default factors?
8. Why does 100 hours of autoscaled peaks not equal running `maxReplicas` for all 720 hours?
9. Can every Java microservice on SAE always scale to 0?
10. Does ACK HPA shrinking pod count automatically cut ECS node bills right away? Why or why not?
11. Why can poorly chosen Kubernetes requests/limits increase the number of nodes you pay for?
12. When an ECI pod enters `Pending` to pull images, when does billing start per documentation?
13. Does ACS sum CPU/memory from `requests` or `limits`, and how does it round?
14. Why is legacy ACK Serverless no longer the default cluster path for new users since 2025?
15. Why can NAT/ALB/CDT fees exceed compute-only fees on an FC event handler?
16. Why aren't "2 pods running 24/7" enough to price ACK without knowing node count?
17. How do you allocate shared ALB/NAT and RDS costs across services?
18. If you enable a cost allocation tag today, will last month's bills automatically be split retroactively?
19. Is a budget alert a real-time hard cap that halts excess spend immediately?
20. For a 30-minute/day batch, when does running on already-paid ACK nodes cost less incrementally than serverless containers?

## 16. Common Mistakes and Fixes

**Mistake 1 – Treating FC CUs and SAE CUs as identical.** Each service defines its own CU factors and tiers; apply exact documentation.

**Mistake 2 – Counting only FC invocations.** FC also bills active/idle vCPU/memory, disk/GPU, deep sleep, hourly minimums, and CDT/SLS.

**Mistake 3 – Treating average latency as exact billing duration.** Concurrency, cold starts, provisioned duration, retries, and background work skew estimates.

**Mistake 4 – Assuming low CPU utilization automatically lowers bills.** SAE/ECI bill allocated specs; ACK/ECS bill nodes. Rightsizing/scale-down must happen to change meters.

**Mistake 5 – Assuming all SAE apps scale to zero.** Java microservices/SAE 2.0 have mode restrictions; verify before assuming zero idle spend.

**Mistake 6 – Ignoring ACK cluster and control-plane fees.** ACK managed Pro bills cluster management fees; ECS nodes, CLB/NAT/ALB, and observability bill separately.

**Mistake 7 – Pricing node-based ACK by multiplying pod CPU requests × ECI rates.** ACK/ECS bills node-hours; never double-bill.

**Mistake 8 – Assuming new accounts can always create legacy ACK Serverless clusters.** 2026 docs note restrictions for new users; evaluate ACS or ACK Managed Pro with virtual nodes.

**Mistake 9 – Assuming ECI/ACS pods only bill business logic runtime.** Image pulls/`Pending` bill too; include startup and retries in seconds.

**Mistake 10 – Omitting storage, NAT, RDS, SLS, and backups.** Always report compute-only and TCO separately.

**Mistake 11 – Using expired promo rates or wrong-region prices.** Pricing varies by version, region, and offer; note dates and sources.

**Mistake 12 – Sizing resource plans/RIs for peak traffic.** Unconsumed commitments create waste; size from steady baselines and track coverage.

**Mistake 13 – Autoscaling down pods while nodes stay idle.** Pair with Cluster Autoscaler and resolve eviction blockers.

**Mistake 14 – Cranking concurrency to cut compute while ignoring RDS.** DB connection storms, timeouts, retries, and DB upgrades raise total cost.

**Mistake 15 – Skipping HA/DR during rightsizing.** One AZ/node outage without headroom causes downtime.

**Mistake 16 – Treating budget alerts as real-time kill switches.** Billing/alerts lag; rely on guardrails and ownership.

**Mistake 17 – Comparing raw USD without tracking business outcomes.** Measure **cost per successful order** and p95/SLO, not just instance-hours.

## 17. Official References

Use these Alibaba Cloud documents and product guides, re-verifying update dates, regions, and prices at deployment time:

1. [Function Compute – Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc): CUs, active/idle, minimum instances, network fees, and examples.
2. [Function Compute – Pay-as-you-go](https://www.alibabacloud.com/help/en/functioncompute/pay-as-you-go-billing-methods): coefficients, tiers, minimum hourly charge, granularity.
3. [Function Compute – Billing methods](https://www.alibabacloud.com/help/en/functioncompute/billing-fc/): resource plans, free trials, and ancillary services.
4. [Serverless App Engine – Billing](https://www.alibabacloud.com/help/en/sae/product-overview/billing-new): Standard/Lightweight/Professional coefficients, regional rates, free disk quota, and related services.
5. [SAE 2.0 – Can all applications scale to zero?](https://www.alibabacloud.com/help/en/sae/does-sae-2-0-all-applications-support-shrinking-to-0): scale-to-zero limits by application mode.
6. [SAE – Auto Scaling best practices](https://www.alibabacloud.com/help/en/sae/best-practices-for-configuring-advanced-parameters-in-auto-scaling-policies): min/max policies, stabilization windows, and capacity.
7. [ACK managed/dedicated – Billing](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing): managed Pro control-plane and ECS/resource costs.
8. [ACK – Billing FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/resource-billing): CLB/NAT/management and charges.
9. [ACK – Cloud resource costs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/billing-of-cloud-services): ECS workers, storage, monitoring, ACR, virtual nodes.
10. [ACK Serverless – Billing](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ack-serverless-cluster-billing-instructions): ECI resource costs and cluster management policies.
11. [ACK Serverless – Create a cluster](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/create-an-ask-cluster-2): new-cluster creation restrictions since 17/02/2025.
12. [ECI – Billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview): compute, cache, temp storage, VNode.
13. [ECI – Instance billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances): configured specs, per-second pricing, and durations.
14. [ECI – Use ECI with ACK](https://www.alibabacloud.com/help/en/eci/getting-started/use-elastic-container-instances): ECI pods on ACK Serverless and hybrid ACK.
15. [ACK – Specify ECI Pod specifications](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-an-eci-pod): requested vs. provisioned/billed specs.
16. [Container Compute Service – ACS Billing](https://www.alibabacloud.com/help/en/cs/product-overview/product-billing-rules): limits, round-up, QoS, ephemeral storage, and billing duration.
17. [Expenses and Costs – Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label): enabling tags, T+1/T+N delay, no retroactive reallocation.
18. [Resource Management – Allocate costs with tags](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs): tagging conventions.
19. [Expenses and Costs – Cost alerts](https://www.alibabacloud.com/help/en/user-center/cost-alert): product high-spend, budget, and anomaly alerts.
20. [Expenses and Costs – Budget management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget): actual/forecast and alert thresholds.
21. [Expenses and Costs – Cost Centers](https://www.alibabacloud.com/help/en/user-center/cost-center-1): project/team/environment cost allocation.
22. [Auto Scaling – Scaling policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy): node distribution and cost-optimization policies.
23. [SAE – Product introduction](https://www.alibabacloud.com/help/en/sae/): positioning for Java/Spring Cloud/Dubbo workloads.

**Closing message:** accurate cost estimation for FC, SAE, and containers starts by knowing **each platform's exact billing meter**, multiplying **provisioned specs × actual runtime × regional rates**, adding networking/data/observability, and reconciling against bills. Optimization succeeds when **cost per successful business outcome** falls while reliability, security, and SLOs remain intact.
