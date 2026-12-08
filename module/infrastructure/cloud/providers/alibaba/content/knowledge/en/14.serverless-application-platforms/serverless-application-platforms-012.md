# Comparing Costs and Operational Limits Across FC, SAE, and ECS

When choosing where to run an application on Alibaba Cloud, asking "which service is cheapest?" can be misleading. A **Function Compute (FC)** invocation running 500 milliseconds to process a new file bills completely differently from **Serverless App Engine (SAE)** keeping two application instances ready or **Elastic Compute Service (ECS)** running two VMs 24/7. Even for the same business requirement, each option carries different compute, network, storage, monitoring, and operational costs. You cannot compare one vCPU unit rate or one **CU** price and jump to a conclusion.

**FC** targets function execution triggered by HTTP requests or events; **SAE** hosts web apps/microservices with managed application lifecycles; **ECS** gives users full VM/OS control along with patching, security configuration, and operational duties. "Serverless" does not mean free or limitless. FC still has quotas, cold starts, retries, maximum execution durations, and fees for holding warm instances; SAE does not automatically scale to zero for every microservice; ECS can be very economical for steady workloads using commitment plans or Spot instances.

This lesson belongs to the **Serverless and Application Platforms** chapter of **CLOUD_PROVIDERS_ALIBABA**. The module teaches building Alibaba Cloud applications from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, and event integration—targeting security, scalability, monitoring, and cost control. Running scenarios include an **OSS-event image pipeline**, a **24/7 Spring Boot ordering API**, and a **scheduled batch job**.

> **Reference date: 2026-11-29.** Quotas, billing formulas, regional availability, application editions, and prices can change. CU coefficients below follow Alibaba Cloud documentation published in 2026; **illustrative USD prices are not quotes for real accounts**. Before spending money, look up live pricing in Billing/Price Calculator for your exact region, edition, account, promotions, and date.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **FaaS**, **managed application hosting**, and **IaaS** across FC, SAE, and ECS.
2. Model **FC CUs from invocations, active/idle vCPU, RAM, and disk**, rather than assuming a flat per-request price.
3. Calculate **SAE CUs from resource-seconds by application edition**, accounting for charges while replicas remain running.
4. Calculate **ECS instance-hours/seconds**, understanding Subscription, Pay-as-you-go, Spot, Savings Plans, and disk/EIP fees.
5. Explain **scale-to-zero**, cold starts, and differing support conditions between FC and SAE.
6. Compare quotas, max runtime/memory, payloads, networking, OS/runtime access, concurrency, and availability.
7. Design capacity for bursts, always-on APIs, batch jobs, and multi-Availability-Zone needs.
8. Include **RDS, OSS, ALB/CLB, NAT, EIP, SLS/ARMS, EventBridge/SMQ, and operational effort** in TCO.
9. Interpret break-even points, run sensitivity analyses, and build SLO-driven decision matrices.
10. Complete a modeling and evaluation lab **without deploying billable resources**.

## 2. Comparing Architectures Across Three Abstraction Levels

~~~mermaid
flowchart TB
    USER["Client / OSS event / API request"]
    USER --> F["FC: function + trigger + runtime"]
    USER --> S["SAE: application + managed replicas"]
    USER --> LB["ALB / CLB"]
    LB --> E["ECS: VM + OS + process"]
    F --> D["RDS / OSS / Tablestore"]
    S --> D
    E --> D
    F -. "Metrics / logs" .-> OBS["CloudMonitor / SLS / Billing"]
    S -. "Metrics / logs" .-> OBS
    E -. "Metrics / logs" .-> OBS
~~~

| Criterion | Function Compute 3.0 | Serverless App Engine 2.0 | Elastic Compute Service |
|---|---|---|---|
| Deployment unit | Function, code/image, trigger, version/alias | Application and instances/replicas | ECS VM and app running on OS |
| Activation | HTTP/event/async/cron | Web/microservice/job per lifecycle | Processes/services/cron/consumers |
| OS administration | Platform-managed | Platform-managed | App/SRE team |
| Compute billing | **CU** from invocations and active/idle resources | **CU** from vCPU/RAM/disk resource-seconds | Instance price × occupied compute time |
| When idle (no requests) | Min=0 typically zero compute; min>0 incurs idle fees | Running replicas continue accruing usage; zero is conditional | Running VM keeps billing instance hours |
| Scaling | By invocation/quotas, instance concurrency | App-level autoscaling by metrics/schedule | ESS Auto Scaling managing VMs |
| Cold start | Runtime/image/initializer/VPC | Image/JVM/registration/readiness | VM boot, user data, app warmup |
| HTTP web | HTTP trigger/custom runtime | App/web endpoints, load balancer | Service on VM + LB |
| OSS events | Native/EventBridge triggers | Separate consumer/app integration | Separate consumer/worker |
| Runtime limits | Timeout, memory, event payload, instance specs | Linux containers, image/quotas, app edition | Instance family, OS, quotas |
| Persistent state | Offload to RDS/OSS/Tablestore/NAS | Offload to RDS/OSS/NAS | EBS available; still needs backup/HA |
| System privileges | Minimal host access | Application/container level | Root/OS/kernel per policy |
| Initial fit | Short/bursty/event-driven jobs | Spring Boot/Spring Cloud, web/microservices | Custom OS, daemons, steady baselines |

**You do not have to pick one platform for the whole system.** An ordering API on SAE can emit events for FC to resize images; databases sit on RDS, assets on OSS, and batches on ECS Spot. What matters is each component meeting its contract and SLOs.

### 2.1. FC: Function as the Unit of Work

In **FC 3.0**, you deploy handlers and configure HTTP/event triggers, CPU/RAM/disk, roles, VPC, logging, and lifecycles. Synchronous calls wait for results; async calls queue with retry/callback policies. FC handles provisioning and instance reuse, while your code owns idempotency, authorization, business retries, and data durability.

### 2.2. SAE: Application as the Unit of Work

**SAE** deploys Java JAR/WARs, images, or packages by app type; it supports Spring Cloud/Dubbo, discovery, releases/canaries, configs, QPS/response-time scaling, and monitoring. You skip running a Kubernetes cluster yet still choose specs, min/max replicas, startup/readiness probes, and networking.

### 2.3. ECS: VM as the Unit of Work

**ECS** provides virtual machines, system/data disks, images, VPC/security groups, and RAM roles. Operations teams manage daemons, patching, processes, metrics, deployments, firewalls, and disk lifecycles. Pair with **Auto Scaling (ESS)**, launch templates, ALB, multi-vSwitch/zone placement, and policies for elasticity.

## 3. Fair Cost Comparisons Lock Workload and SLO Together

Metrics to gather before opening the Price Calculator:

| Parameter | How to measure/capture |
|---|---|
| Traffic | 1-min/5-min RPS, peaks, monthly requests, idle hours |
| Duration | Handler duration or request CPU/wall time, p50/p95/p99 |
| Memory/CPU | Peak RSS, heap, GC, CPU throttling, I/O wait |
| Concurrency | RPS × duration, request queues, active DB connections |
| Availability | Min healthy replicas, zone failures, uptime, RTO/RPO |
| Cold starts | Startup time, frequency, p95/p99 impact |
| Dependencies | RDS, Redis, OSS, network endpoints, queues/brokers |
| Storage | Temporary, persistent EBS/NAS/OSS, snapshots/backups |
| Runtime | Java/JVM, Python, Windows/Linux, native libs, root/daemons |
| Security/compliance | RAM roles, VPC, data residency, KMS, auditing |
| Deployment | Canary/blue-green needs, downtime windows, rollbacks |
| Observability | SLS ingested GB, log retention, trace sampling, alerts |
| Pricing | Region, edition, time horizon, subscriptions/plans/Spot, discounts |

**Three starkly different workloads:**

- **A — 1,000,000 images/month**: 0.5 s processing each, arriving in bursts; users do not wait synchronously.
- **B — 24/7 transactional API**: p95 under 200 ms, at least 2 healthy backends across multiple zones, private RDS.
- **C — 2-hour/day batch**: scheduled, resumable/restartable, outputs written to OSS.

One generic price sheet cannot decide all three.

## 4. Function Compute 3.0 Billing: More Than Invocation Counts

Per **FC Billing overview 08/2026**, usage on **elastic CPU instances** converts to **Compute Units (CU)**:

| Billable item | FC CPU coefficient | Base unit |
|---|---:|---|
| Function invocation | **75 CU** | Per 10,000 invocations |
| Active vCPU | **1.0 CU** | 1 vCPU-second |
| Active memory | **0.15 CU** | 1 GB-second |
| Billable active disk | **0.05 CU** | 1 GB-second |
| Light-sleep vCPU | **0 CU** | 1 vCPU-second |
| Light-sleep memory | **0.15 CU** | 1 GB-second |
| Billable light-sleep disk | **0.05 CU** | 1 GB-second |

Docs specify **10 GB free temporary disk** during active/light-sleep; deep sleep, snapshots, resident instances, and GPUs have **separate coefficients and rules**. Never use this elastic CPU table to price GPUs, resident pools, or accounts on different promo plans.

### 4.1. Minimal FC Formula

Assuming min=0, zero idle provisioned capacity, disk within free tier, and instance concurrency=1:

\[
CU_{FC}
=N_{\mathrm{invocations}}\frac{75}{10000}
+T_{\mathrm{active}}(v+0.15m)
\]

Where:

- `N_invocations`: number of function invocations, **including retries that actually execute**.
- `T_active`: total billable active instance-seconds, never confused with wall-clock hours in a month.
- `v` and `m`: **configured** vCPU and GB RAM for the function, not actual utilization.
- Real bills also include extra disk, minimum instances, GPU, and state-specific charges.

**Important:** with instance concurrency > 1, requests overlap on one instance; do not sum individual request durations straight into active instance time when they share wall time.

### 4.2. Active, Light Sleep, and Deep Sleep

| FC state | Cost characteristics |
|---|---|
| **Active** | Bills vCPU + RAM + eligible disk; errors occurring after execution starts still accrue usage |
| **Light sleep/idle** | vCPU is unbilled, while RAM/eligible disk still bill; min>0 keeps instances warm |
| **Deep sleep** | Uses separate coefficients and snapshot storage rules; never assume strictly zero |
| **Min=0 and zero invocations** | Typically zero compute usage, though event buses/OSS/SLS/NAT can still bill |

**Minimum instances** cut cold starts, never for free. FC offers **elastic, resident, and hybrid** instance modes with different pricing and cold-start trade-offs.

### 4.3. FC Unit Price and Promo Expiration

2026 pay-as-you-go docs list a tier-1 rate of **0.000020 USD/CU**. A documented promotional discount carried an expiration date of **2026-08-27**; by **2026-11-29**, expired promotional rates must not be assumed. Actual prices depend on region, usage tiers, contracts, resource plans, and date.

**Why HTTP 404/500 is not free:** once an invocation reaches an instance and executes code, CUs accrue even if the handler errors out. Rejections at the gateway before an instance runs follow separate rules.

## 5. SAE 2.0 Billing: Also "CU," Different From FC CU

**SAE** meters **Cost Units (CU)** from runtime vCPU/RAM/disk, using coefficients and unit prices distinct from FC. In **SAE Billing 05/2026**, **Standard Edition, default server** uses:

| Billable item | SAE Standard coefficient |
|---|---:|
| vCPU usage | **1 CU/vCPU-second** |
| Memory usage | **0.25 CU/GB-second** |
| Temporary disk above 20 GiB/instance free quota | **0.015 CU/GiB-second** |

**Lightweight** and **Professional** editions use different coefficients; 2026 docs describe both as **invite-only beta**. Accounts without access typically deploy Standard. SAE provides **20 GiB free temporary disk/instance** per billing; do not confuse it with persistent database disks.

### 5.1. SAE Standard Formula

\[
CU_{SAE}=
\sum_{i=1}^{N_{\mathrm{instances}}}
T_i(1.0\,v_i+0.25\,m_i)
+CU_{\mathrm{disk-extra}}
\]

Here `T_i` is running seconds of instance `i` under billing rules, not just CPU-bound handler seconds. The published **Singapore Standard** rate of **0.00001069 USD/CU** (updated 05/2026) is illustrative; check **your account's live pricing and app edition**.

**Never multiply SAE CUs by FC's USD/CU rate or vice versa.** Despite sharing the letters "CU," they are two unrelated product-specific conversion units, not an interchangeable currency.

### 5.2. Not All SAE Apps Scale to Zero

Per SAE 2.0 FAQ 04/2026, **scale-to-zero only supports web scenarios using the "CPU allocated when request arrives" mode**; **microservice scenarios do not support scale-to-zero by default**. Java/Spring Cloud apps also face nontrivial cold starts, so do not budget zero nighttime compute across all services.

- **SAE Standard microservice with 2 replicas 24/7:** accrues resource-seconds even with sparse traffic.
- **Scale-to-zero-eligible SAE web app:** can stop replicas during zero traffic, yet verify wake latency and real billing states.
- **Scheduled dev/staging start/stop:** saves money when downtime is acceptable.
- **Edition, CPU allocation mode, and quotas** govern actual behavior—not just flipping an Auto Scaling toggle.

### 5.3. SAE Scaling Policies

SAE supports scaling on **CPU, memory, QPS, response time, TCP connections, CLB metrics**, or schedules per docs. Configure min/max, thresholds, evaluation windows, and warm-up. For Java microservices, startup includes JVM, image pulls, discovery registration, and DB pools.

Never assume **CPU=40%** indicates headroom if p95 is spiking on slow RDS queries.

## 6. ECS Billing: Instance-Hours, Subscriptions, and Spot

| Purchasing model | How purchased | Best fit | Drawbacks |
|---|---|---|---|
| **Subscription** | Prepaid for fixed term | Predictable 24/7 workloads | Stopping VMs does not refund prepaid term |
| **Pay-as-you-go** | Billed by active duration, settled periodically | Dev/test, variable/short workloads | Idle running VMs still bill compute |
| **Spot** | Dynamic price, reclaimable | Batch/stateless overflow | No capacity guarantee when needed |
| **Savings Plans/Reserved Instances** | Commitment-based discounts | Long-term baselines | Underutilized commitments hurt ROI |

ECS instance types bundle vCPU/RAM and hardware traits; **cloud disks, paid images/licenses, public bandwidth/EIPs, snapshots, ALB/CLB, and RDS** can bill separately. VMs are never billed per HTTP request.

### 6.1. Stopping an ECS Does Not Always Stop Charges

A **Running pay-as-you-go ECS** bills compute even at near-zero CPU. **Stop Standard Mode** can keep billing compute too. **Economical Mode** on eligible pay-as-you-go/Spot instances halts vCPU/RAM charges (and certain parts), yet **disks/EIPs/snapshots** still accrue fees, system-assigned public IPs can change, and **restarting can fail if the zone lacks inventory**.

**Running `shutdown` inside the guest OS does not trigger Economical Mode.** Select the stop mode explicitly via Console/API/OOS and confirm in live billing. Subscription VMs never refund stopped time.

### 6.2. ECS Compute Formula

With `N(t)` instances and hourly rate `P_ECS`:

\[
C_{ECS,\mathrm{compute}}\approx
P_{ECS}\int N(t)\,dt_{\mathrm{hours}}
\]

Keeping **2 ECS VMs for 30 days** equals **2 × 720 = 1,440 instance-hours**. Compute cost is **`1440 × P_ECS(hour)`**, plus disks, networking, images, and support.

**Auto Scaling (ESS) itself has zero service fee**, while the ECS/SLB/storage/RDS resources it launches are billed normally. Scaling in by merely detaching a manually added ECS can leave the VM running and billing outside the group.

## 7. Comparing Billing Clocks When Idle

~~~mermaid
flowchart LR
  T["Traffic: burst then idle"] --> FC["FC min=0"]
  T --> SAE["SAE keeps replicas"]
  T --> ECS["ECS runs continuously"]
  FC --> A["CU by invocation + active duration"]
  SAE --> B["CU by instance runtime seconds"]
  ECS --> C["Instance price × occupied time"]
  A --> K["TCO + SLO + quota"]
  B --> K
  C --> K
~~~

| Situation | FC | SAE | ECS |
|---|---|---|---|
| 0 requests, min=0 | Typically 0 compute usage | Zero only when scale-to-zero mode qualifies | Running VM still bills compute |
| 0 requests, kept warm | Idle memory/disk or provisioned fees | Replicas keep accruing resource-seconds | VM still bills instance fee |
| Handler errors | Requests/resources still bill if executed | Running instance still bills | Instance still bills |
| 10x burst | Concurrency/resource usage scales within quota | Replicas scale per policy | ESS launches VMs with boot/warmup lag |
| Scale-in | Drops active instances down to min/idle | Drops replicas down to min | Must release or stop appropriately to cut compute |
| Data/DB traffic | OSS/RDS/NAT billed outside FC | Similar external billing | Similar external billing |

**Two conclusions to avoid:** "SAE's CU price is lower so SAE beats FC" and "ECS CPU is at 10% so we only pay 10%." Both ignore **conversion coefficients, billable duration, and architecture**.

## 8. Problem A — 1 Million OSS Image Events/Month

**Illustrative assumptions:** 1 million invocations; each runs **0.5 s at 0.5 vCPU, 1 GB RAM**; FC min=0, concurrency=1, no retries/idle/disk charges. Comparison SAE/ECS keep **2 persistent workers for 720 hours/month**, an availability assumption rather than the only optimal architecture.

### 8.1. Calculating FC

\[
T_{\mathrm{active}}=1\,000\,000\times0.5=500\,000\ \mathrm{s}
\]

\[
CU_{FC}=1\,000\,000\frac{75}{10000}
+500\,000(0.5+0.15\times1)
\]

\[
CU_{FC}=\boxed{7\,500+250\,000+75\,000=332\,500\ CU}
\]

At **0.000020 USD/CU (tier 1, reference)**: **USD 6.65** for simple FC compute/invocations. Excludes OSS GET/PUT, storage, SLS, EventBridge, retries, min instances, and networking.

### 8.2. Calculating SAE Standard

Two instances at **1 vCPU/2 GB RAM** across 30 days:

\[
T_{\mathrm{month}}=30\times24\times3600=2\,592\,000\ \mathrm{s}
\]

\[
CU_{SAE}=2\times2\,592\,000(1+2\times0.25)
=\boxed{7\,776\,000\ CU}
\]

At **USD 0.00001069/CU (Singapore, Standard, reference)**: **roughly USD 83.13** for resource usage, excluding network/monitoring/discounts and without proving real throughput.

### 8.3. Calculating ECS

Assume 2 ECS VMs for the same job:

\[
C_{\mathrm{ECS}}=1440\ \text{instance-hours}\times P_{\mathrm{ECS/hour}}
\]

Using a **mock rate of 0.04 USD/instance-hour** (not a live Alibaba Cloud price) gives **USD 57.60 compute**, plus EBS, EIP, ALB, and ops overhead.

| Option | Estimated compute/resource | Key deciding assumption |
|---|---:|---|
| FC | 6.65 USD | Pays only when invocations execute, min=0 |
| SAE Standard | 83.13 USD | 2 workers kept running all 720 hours |
| ECS | 57.60 USD | 2 VMs for 720 hours at mock 0.04 USD/h |

**Never read this table as "FC is always cheaper."** Adding FC warm instances or heavier processing shifts the math; scheduled SAE start/stop or ECS Subscriptions/Spot also change numbers. Ensure **identical peak throughput, queue latency, and resilience** before comparing.

## 9. Break-Even Point for an Always-On API

Suppose an API takes **0.05 s** CPU/wall time per request; FC uses **1 vCPU, 2 GB RAM** with zero billable disk or idle capacity. SAE Standard runs **one 1 vCPU, 2 GB instance** all 30 days; this is an economic exercise only, excluding HA.

\[
CU_{FC/request}=\frac{75}{10000}
+0.05(1+2\times0.15)=\boxed{0.0725}
\]

\[
CU_{SAE/month}=2\,592\,000(1+2\times0.25)
=\boxed{3\,888\,000}
\]

At reference rates FC **0.000020 USD/CU** and SAE Singapore **0.00001069 USD/CU**:

\[
C_{SAE}\approx 41.56\ \mathrm{USD/month}
\]

\[
C_{FC}\approx Q\times0.0725\times0.000020
\]

Solving the break-even equation:

\[
Q^*\approx\frac{41.56}{0.0725\times0.000020}
\approx 28.7\ \text{million requests/month}
\]

**28.7 million is not a production recommendation.** One SAE replica may not survive peak load, FC incurs cold starts, instance concurrency alters active-seconds math, and real requests have skewed duration distributions. Requiring **2 multi-zone replicas** changes the SAE baseline immediately. Use this calculation to grasp the **methodology**, not to sign off an architecture alone.

### 9.1. How Sensitivity Shifts Outcomes

| Shift | FC | SAE | ECS |
|---|---|---|---|
| RPS ×10, same duration | Invocations/active CUs grow | May keep replicas if headroom remains | May keep VMs if headroom remains |
| Handler 3x slower on RDS | Resource duration/concurrency climb | May scale replicas yet DB still bottlenecks | Same |
| Tighter p95 SLO | Keep warm instances, higher idle fees | Higher min replicas | Higher min VMs |
| Zero overnight traffic | Min=0 saves money | Saves only if scale-to-zero/stop qualifies | Saves only via release/economical stop |
| Spot/subscription discounts | Does not apply directly to elastic FC | Conditional resource plans | Can slash steady baseline costs |
| Logs ×5 | SLS rises | SLS/APM rises | SLS/agent ingestion rises |

## 10. Function Compute Quotas and Limits

**FC Quotas and Limits 09/2026** docs list reference figures:

| Limit | Documented value | Implication |
|---|---:|---|
| Instances/account/region | **300** default in Quota Center | May need quota increase request |
| Triggers/function | **50** default in Quota Center | Cannot route endlessly via triggers |
| Concurrency/instance | **1–200** | Subject to runtime/custom image support |
| Max RAM/function | **32 GB** | Jobs needing 64 GB do not fit one function |
| Max runtime | **86,400 s (24 hours)** | Do not assume 15-minute caps from other clouds |
| CPU temporary disk | **10 GB** | Offload large data to OSS/NAS |
| GPU temporary disk | **60 GB** | Dedicated GPU SKU rules |
| Sync invocation payload | **32 MB** | Store large files in OSS |
| Async invocation payload | **128 KB**, adjustable up to **256 KB** conditionally | Pass metadata/keys only |
| Initializer | **300 s** | No unbounded startup loading |

Older doc pages show differing quotas; check **your account/region Quota Center, Fixed limits, and active version docs**. Unrequested quota bottlenecks cause production **429/throttling** even when estimated bills look cheap.

In FC, **instance concurrency > 1** is documented for custom runtimes/images under specific conditions; never assume every built-in event function runs 200 concurrent requests per instance.

## 11. SAE and ECS Quotas and Limits

### 11.1. SAE per Limits 04/2026

| SAE limit | Reference figure |
|---|---|
| Instances/application | **50** |
| Total instances/region/account | **300** |
| Network | **VPC mandatory**, classic network unsupported |
| Container OS | **Linux**, Windows containers unsupported |
| Image registry | Supported **Alibaba Cloud Container Registry** |
| System disk | **20 GiB** default per product limit |
| Zero replicas | Eligible web modes only; not default for microservices |

Permissions, regions, editions, versions, and support quota raises alter bounds. SAE manages deployments and lifecycles, yet never supplies outbound Internet inside a VPC without configured **NAT/routes**.

### 11.2. ECS Limits Span Multiple Axes

ECS faces **vCPU/instance quotas**, Availability Zone stock, ENI/vSwitch IPs, instance families, disk attachments, OS/architecture, cloud service access, and Spot supply. No single VM limit governs every account.

ECS Auto Scaling must ensure:

- At least two zones/vSwitches when required by SLOs.
- Multiple benchmarked instance types to survive stockouts.
- Fast-booting launch templates/golden images.
- Working ALB health/readiness probes.
- MaxInstances capped to protect RDS.
- Safe scale-in draining/backups preserving state.

**Summary:** FC minimizes OS ops with strict runtime/event bounds; SAE manages applications within quota/edition limits; ECS maximizes OS flexibility at the cost of capacity and ops planning.

## 12. Startup and Scaling: Real Timings Differ from Marketing

~~~mermaid
flowchart LR
  EVT["Traffic spike"] --> F["FC cold/warm instance"]
  EVT --> S["SAE new app replica"]
  EVT --> E["ECS Auto Scaling instance"]
  F --> FA["Handler ready + dependencies"]
  S --> SA["Image/JVM/Nacos/readiness"]
  E --> EA["VM boot/user data/ALB health"]
  FA --> SLO["p95/p99 latency + success rate"]
  SA --> SLO
  EA --> SLO
~~~

End-to-end latency estimates as:

\[
T_{\mathrm{end-to-end}}=
T_{\mathrm{routing/queue}}+
T_{\mathrm{provision/warmup}}+
T_{\mathrm{handler}}+
T_{\mathrm{downstream}}
\]

- **FC**: image/package loading, runtime init, VPC attach, SDK clients, minimum instances.
- **SAE**: image pull, JVM startup, discovery registration, ConfigMaps/secrets, readiness, CLB/ALB registration.
- **ECS**: VM inventory allocation, boot, cloud-init, OS packages, app bootstrap, ALB health.

Never cite "SAE scales in seconds" as proof every Spring Cloud service boots in seconds. Measure **p95/p99 under real load, including rollouts and instance resets**.

### Capacity via Little's Law

\[
C\approx\lambda\times W
\]

Example: **40 req/s × 0.5 s = 20 concurrent requests**. FC with instance concurrency=1 needs about **20 instances** at steady peak. Raising concurrency=10 lowers instance counts, yet CPU/RAM/threads/sockets and DB pools must still handle 20 requests—**raising concurrency does not automatically multiply throughput**.

For SAE/ECS, benchmark **safe RPS/replica**, then calculate:

\[
N_{\mathrm{required}}=
\left\lceil\frac{R_{\mathrm{peak}}}
{R_{\mathrm{safe\ per\ instance}}}\right\rceil
+N_{\mathrm{buffer}}
\]

Size buffers for single-instance loss, zone failures, rolling deploys, and startup lag. Project costs from actual required replicas—never the reverse.

## 13. Operations and Responsibility: "Managed" Never Means "No SRE Needed"

**FC** and **SAE** eliminate host OS administration, not responsibility for code, data, security, latency, quotas, or budgets. **ECS** gives greater control while adding OS patching, SSH hardening, VM troubleshooting, golden images, disks, and HA.

| Task | FC | SAE | ECS |
|---|---|---|---|
| Host/compute platform patching | Alibaba Cloud | Alibaba Cloud | User ops |
| Runtime/app dependencies | User | User | User |
| Roles and IAM config | User | User | User |
| Compute resilience | Platform + quotas | Replicas/app config | ASG, multi-zone, images |
| Business data backups | User designs on OSS/RDS | User designs on OSS/RDS | User designs on EBS/RDS/OSS |
| Sessions/state | External state, idempotency | External state, graceful shutdown | Manage OS/local state carefully |
| App deployment | Function version/alias | Application release/canary | Images/VMs/CI-CD/rolling updates |
| Business SLO monitoring | User | User | User |
| Host/root/daemon debugging | Limited | Limited | Full control |
| Idle cost optimization | Min instances/concurrency/async | Replicas/modes/schedules | Instance hours/discounts/economical stop |
| Data-error recovery | User | User | User |

### 13.1. Stateful vs. Stateless

Never treat a reused function or container as durable storage. FC's local temp disk and SAE's container filesystem both disappear when instances cycle. On ECS, EBS survives restarts yet remains vulnerable to **Release with Instance**, snapshot retention, or operator errors.

Ordering apps belong on RDS/PolarDB/Tablestore; uploads go to OSS; sessions live in Redis/tokens or durable stores. Keeping compute stateless makes scale-in safe across all three platforms.

### 13.2. Scale-In and Shutdown

- **FC:** handlers must survive timeout retries, failure destinations, and duplicate events; never rely on cleanup hooks to commit transactions.
- **SAE:** align readiness/liveness, graceful shutdown, CLB/ALB draining, and in-flight request handling.
- **ECS:** use lifecycle hooks/ALB connection draining, drain worker jobs, and inspect scaling histories before releasing instances.

If a task PUTs data to OSS then crashes before updating RDS, **retries can repeat side effects** on any platform. Enforce idempotency keys, deterministic output keys, and reconciliation.

## 14. Network, Security, and Data-Plane Limits Analysis

### 14.1. VPC and Downstream Connections

**FC** requires enabling VPC access to reach private RDS/NAS/ECS in a VPC. **SAE** mandates a VPC/vSwitch; instances inside a VPC lack Internet egress without NAT/routes. **ECS** deploys VMs inside VPCs/SGs with deep networking controls.

| Requirement | Verification question |
|---|---|
| Private RDS | Do routes/vSwitches/SGs permit TCP on the DB port? |
| OSS | Are regional internal endpoints and valid bucket policies/RAM roles used? |
| Pulling images/deps | Are ACR access, NAT/EIP, or private endpoints ready? |
| Public APIs | How are HTTP triggers/custom domains, ALB/CLB, TLS, and WAF wired? |
| Cross-zone | Are cross-zone fees or latencies incurred; where is egress metered? |
| Connection limits | Can RDS pools handle FC concurrency / SAE replicas / ECS counts? |
| Observability | Do ingress/egress logs incur fees or expose sensitive data? |

**VPC reachability differs from IAM authorization.** An IAM role allowing OSS `GetObject` opens no routes to private RDS; an open SG port supplies no valid DB credentials.

### 14.2. Runtime and OS Flexibility

| Constraint | FC | SAE | ECS |
|---|---|---|---|
| Linux/Windows kernel modules | No arbitrary host access | Linux containers, restricted kernel rights | Pick compatible OS/instance family |
| Long-lived connections | Must fit runtime/instance lifecycle | Better suited to app connections | Full TCP server control |
| File locking/mounts | NAS/OSS integrations have limits | PVC/file mounts per features | EBS/NAS/raw block per architecture |
| GPU | FC GPU SKUs have separate limits/billing | Per edition/feature support | Broadest ECS GPU families |
| Memory >32 GB/unit | Exceeds current FC function limit | Check SAE instance specs/quotas | Pick ECS high-memory families |
| Custom network daemons/agents | Not user's host OS | No full node control | Full host configuration rights |
| OS cron/process control | Not for privileged host jobs | Restricted container runtime | Full cron/daemon/service managers |

Never pick ECS just because "we run Java." SAE deploys Java/Spring Cloud natively, and FC supports Java/custom runtimes. **Choosing ECS must rest on explicit control, resource limits, economics, or ops requirements**, not language misconceptions.

## 15. High Availability, SLOs, and Fault Tolerance

### 15.1. Lock SLOs Before Comparing Bills

Suppose an API mandates **99.9% of requests under 200 ms**. A cheap scale-to-zero setup causing 3-second cold starts on 0.5% of requests **fails the requirement**. Two ECS/SAE instances placed in a single zone also risk a full-zone outage.

Before pricing, specify:

- **p95/p99 latency** across warm and cold paths.
- Minimum healthy backends surviving an instance or zone loss.
- Scale-out speed on bursts and post-deploy readiness time.
- Application, database, and object storage RTO/RPO.
- Failover, retries, rate limits, and queue backlogs.
- 429/5xx error budgets, CPU/GC caps, and DB connection ceilings.

### 15.2. Capacity Does Not Equal Availability

| Design | Risk |
|---|---|
| FC min=0 with 100 ms API SLA | Cold starts/queue waits ruin tail latency |
| FC min>0 yet quota 300 while peak needs 500 | Throttles/429 despite warm capacity |
| SAE 1 replica | Pod/container crash causes downtime |
| SAE 2 replicas in same zone | Fails single-zone outage tests |
| ECS 2 VMs with no health check | Clients keep hitting broken VM |
| Multi-zone ECS with single-AZ RDS | Compute HA does not deliver service HA |

**Equalize SLAs** across options before comparing dollars. If FC needs 2 minimum instances to meet SLA, update its cost; if SAE/ECS need 4 replicas instead of 2 at peak, update theirs.

### 15.3. Metrics Proving SLO Compliance

- **FC:** invocations, errors, durations, cold starts, throttles, async backlogs, expired messages, failure destinations, instance metrics.
- **SAE:** desired/ready replicas, CPU/RAM, QPS/RT, app errors, JVM/GC, failed deploys, CLB/ALB healthy backends.
- **ECS:** instance status, node CPU/memory/disk/network, scaling activities, patching/agent health, ALB health, RDS metrics.
- **Shared:** app traces, HTTP 4xx/5xx, p95/p99, error-budget burn, SLS ingestion, budget burn, external dependencies.

Set alert thresholds from **workload baselines**, not a single CPU/latency threshold copied across all platforms.

## 16. Problem C — Batch Running Only 2 Hours Every Night

**Assumptions:** batch needs **2 vCPU, 4 GB RAM**, runs **2 hours/day for 30 days**, no GPU, restartable with OSS/RDS checkpoints. Total runtime **60 hours = 216,000 seconds/month**.

### 16.1. FC Active Billing

\[
CU_{FC,\mathrm{active}}=
216000(2+4\times0.15)=561600\ CU
\]

At reference 0.000020 USD/CU, resource cost **≈ 11.23 USD**, plus invocations, disk, retries, and integrations. The job fits inside FC's 24-hour 2026 limit, yet still requires verifying **memory, CPU, payload, queue TTL, and configured timeouts**. Multi-step workflows with side effects benefit from CloudFlow/SMQ orchestration and recovery.

### 16.2. SAE Standard Running Strictly 60 Hours

\[
CU_{SAE}=216000(2+4\times0.25)=648000\ CU
\]

At Singapore reference 0.00001069 USD/CU, compute cost **≈ 6.93 USD**. This assumes the app/job **starts and stops strictly on schedule** for **60 hours**, without holding 24/7 replicas.

If SAE instead leaves one 2 vCPU/4 GB instance running all **720 hours**:

\[
CU_{SAE,24/7}=2\,592\,000(2+1)=7\,776\,000\ CU
\]

Giving **≈ 83.13 USD/month** at the same unit rate. The gap comes from **active runtime and safe stopping**, not unit CU price alone.

### 16.3. ECS 2 vCPU/4 GB

Spinning up a scheduled pay-as-you-go ECS and **releasing** it afterward, or using valid **Economical Mode** stops, keeps compute near **60 hours** (plus boot/runtime/rounding), i.e., `60 × P_ECS(hour)`. Leaving ECS Running 24/7 costs **720 × P_ECS(hour)**—**12x the instance-hours**.

Never delete an ECS VM holding unique files or critical snapshots just to cut bills. Keep batches stateless: store source/targets in OSS, checkpoint externally, deploy via golden images/containers, resume idempotently, and verify outputs before cleanup.

### Scenario C Conclusion

You cannot claim "FC is always cheapest for batches." **FC is straightforward for event-driven tasks**, yet **scheduled start/stop SAE** or **ECS Spot/PayGo** competes strongly on longer runs. Deciding factors are **scheduling control, startup lag, quotas, SLOs, checkpointing, stop rules, and storage/network fees**.

## 17. TCO: The Cloud Bill Is Only Part of Total Cost

Model **Total Cost of Ownership** as:

\[
TCO=
C_{\mathrm{compute}}
+C_{\mathrm{storage}}
+C_{\mathrm{network}}
+C_{\mathrm{monitoring}}
+C_{\mathrm{security}}
+C_{\mathrm{support}}
+C_{\mathrm{operations}}
+C_{\mathrm{risk}}
\]

`C_operations` can estimate **SRE/DevOps hours × loaded labor rates** using real organizational data. `C_risk` models expected outage, data-loss, or SLO-breach costs per enterprise methodology; it is not an Alibaba Cloud invoice line item.

### 17.1. Commonly Missed Ancillary Costs

| Add-on cost | FC | SAE | ECS |
|---|---|---|---|
| **OSS** | Event input/output, API calls, storage | App uploads/downloads, assets | App uploads/downloads, backups |
| **RDS/Redis** | DB connections and instance fees | Same | Same |
| **ALB/CLB** | If placed before functions/API gateways | Public ingress, Services | Web/API load balancing |
| **EIP/NAT** | Per VPC/Internet access | Per VPC outbound | Public IPs/NAT/networking |
| **SLS/ARMS** | Function logs/traces | SAE logs/APM per edition | Agents/log ingestion |
| **EventBridge/SMQ** | Trigger routing/retries/destinations | Consumer integrations | Worker/queue integrations |
| **EBS/NAS** | NAS mounts/temp disk per limits | Shared filesystems per edition | System/data disks, snapshots |
| **KMS/Secrets** | Function keys/RAM | Runtime secrets | OS/application secrets |
| **Backup/DR** | External data restoration | External data restoration | Disks/DB/images + DR |
| **Human ops** | Triggers/handlers/cost guardrails | Deploys/scaling/microservice ops | OS, patching, VMs, HA, scaling, security |

### 17.2. Equalize Observability for Fair Comparisons

If FC keeps 30 days of SLS logs while ECS logs nothing, pricing tilts artificially toward ECS due to **lower observability**. Equalize **log retention, trace sampling, alerts, backups, audit evidence, and RPO/RTO** across contenders.

Across SAE **Standard/Lightweight/Professional**, monitoring features vary—never price Standard while assuming Professional capabilities. On ECS, cheap VM CPU can be outweighed by OS/agent/security labor.

### 17.3. Cost of System Mistakes

An FC recursive OSS trigger can multiply invocations thousands of times; CPU-driven SAE scaling without caps can spin up useless replicas behind a DB bottleneck; ECS Auto Scaling can leak orphaned disks/EIPs after scale-in. Every architecture needs **budget alerts, quotas/min-max caps, tagging, anomaly detection, audits, and cleanup runbooks**.

## 18. Security and Access Control Across Platforms

### 18.1. Security Spans Multiple Layers

| Layer | FC | SAE | ECS |
|---|---|---|---|
| **Control plane** | RAM rights for Create/UpdateFunction, triggers/aliases | RAM rights to deploy/configure apps | RAM rights for ECS Create/Stop/Release |
| **Workload identity** | Function execution RAM role + STS | App-scoped identity/roles | ECS instance RAM role + STS |
| **Network** | VPC/SG for private resources | VPC/vSwitch/SG/NAT | VPC/SG/NACL/OS firewalls |
| **OS control** | No host management | No host management | Root/users/SSH/patching |
| **Secrets** | Secrets Manager/KMS/env per policy | Secure config/secret managers | Secret manager, OS file permissions |
| **Audit** | ActionTrail/APIs + FC logs | ActionTrail + app logs | ActionTrail + OS/app audits |

Never put long-lived **AccessKey Secrets** in FC env vars, SAE images, or ECS user data. Use RAM roles and short-lived credentials. **VPC reachability never grants API permissions**, and RAM OSS permissions never open TCP routes to private RDS.

### 18.2. Input Controls and Resource Exhaustion Prevention

- Public FC HTTP triggers can be abused to run up **CU bills**; enforce auth, rate limits, and WAF/API Gateway.
- FC OSS event handlers must validate buckets/keys and avoid recursive output prefixes.
- Public SAE CLB/ALB needs TLS/WAF, health checks, auth, and QPS protection.
- ECS requires OS patches, SSH lockdown, least-privilege security groups, and image scans.
- All three need egress restrictions, least-privilege IAM, backup drills, and forensic logging.

**Managed platforms do not make insecure code secure.**

## 19. Decision Table by Workload

| Scenario | Initial choice | When to re-evaluate |
|---|---|---|
| Resize images on OSS ObjectCreated | **FC + OSS trigger** | Heavy/GPU work or huge data staging |
| HTTP webhook firing a few times daily | **FC** | Cold starts miss SLA or persistent sockets needed |
| 24/7 Spring Boot API | **SAE** | Needs custom root/kernel → ECS; ultra-low traffic → check FC |
| Spring Cloud/Dubbo microservices | **SAE** | Needs full K8s/CRDs/node control → ACK/ECS |
| 2-hour/day batch | **FC/SAE/ECS by measurements** | Duration, rates, startup, Spot, job restarts |
| Low-traffic web app tolerating cold starts | **FC or zero-eligible SAE web** | Strict p99 SLO → warm capacity |
| Always-on 24/7 CPU-bound workload | **Evaluate SAE/ECS first** | FC resident/special plans may compete |
| Privileged daemon or custom kernel | **ECS** | Managed FC/SAE cannot yield OS control |
| Stateful filesystem database | **RDS/PolarDB or ECS + EBS** | Never use ephemeral function disk as a DB |
| Long-lived streaming connections | **SAE/ECS** | FC only if runtime/lifecycle/limits fit |
| Event fan-out routing | **EventBridge + FC/queues** | Long stateful workflows → CloudFlow |
| GPU training/high-memory jobs | **ECS GPU/PAI/ACK or FC GPU per specs** | Check quotas, runtimes, networking, pipelines |

### 19.1. Screen by Hard Constraints First

Recommended process:

1. Eliminate options **violating OS/kernel, memory, runtime, protocol, or quota rules**.
2. Eliminate options **failing SLOs, availability, or RTO/RPO under load tests**.
3. For survivors, model **30/90/365-day TCO** across normal, peak, and failure modes.
4. Weigh operations, team skills, deploy velocity, and platform lock-in.
5. Pick the highest **overall value**, not just the lowest raw unit rate.

### 19.2. Hybrid Architectures Are Often Optimal

~~~mermaid
flowchart LR
  W["Web/mobile clients"] --> ALB["ALB HTTPS"]
  ALB --> API["SAE: Orders API"]
  API --> DB["RDS / Redis"]
  W --> UP["OSS: Product images"]
  UP --> EVT["EventBridge / OSS trigger"]
  EVT --> FC["FC: Resize / validate"]
  FC --> OUT["OSS: Processed images"]
  B["Scheduled report"] --> ECS["ECS Spot / Paygo batch"]
  ECS --> DB
  ECS --> OUT
  API --> MON["SLS / CloudMonitor"]
  FC --> MON
  ECS --> MON
~~~

Running the continuous API on SAE, event-driven image processing on FC, and scheduled batches on ECS often optimizes both engineering effort and cloud bills far better than forcing every workload onto one platform.

## 20. FinOps Checklist and Guardrails

| Item | Verification question |
|---|---|
| **Pricing** | Correct region/account/edition/tier, excluding expired promos? |
| **FC min instances** | Keeping warm instances? Accounted for idle/snapshot fees? |
| **FC retries** | Exponential backoff, failure destinations, idempotency configured? |
| **FC concurrency** | Quotas and max caps set so RDS cannot saturate? |
| **SAE replicas** | Min/Max and CPU allocation modes accurate? |
| **SAE scale-to-zero** | Does the app truly qualify under web mode? |
| **ECS Running/Stop mode** | VM released or only Standard Stopped? |
| **ECS Spot** | Checkpointing/replacement strategy and on-demand fallback ready? |
| **Disk/OSS** | Unattached disks, old snapshots, noncurrent versions, multipart debris cleaned? |
| **Networking** | How do NAT/EIP/ALB/egress paths bill? |
| **Observability** | SLS/ARMS retention, indexing, and sampling sized appropriately? |
| **SLOs** | p95/p99, startup lag, failover, and health tests passing? |
| **RTO/RPO** | Backups/restore drills tested with clear owners? |
| **Tags** | owner, project, environment, cost-center, billing tags applied? |
| **Alerts** | Budget, traffic anomaly, 429, retry storms, unhealthy backends active? |

### Common Anti-Patterns

- **"FC bills per request, so returning 500 is free"**: once code executes, CUs can still accrue.
- **"SAE's CU price is smaller, so SAE always beats FC"**: CU definitions and billed durations differ.
- **"SAE microservices shrink to 0 overnight automatically"**: only eligible web modes support scale-to-zero per FAQ.
- **"Stopping ECS from inside the OS makes compute free"**: Standard stop keeps billing; Economical Mode must be explicitly chosen.
- **"ECS Spot is 90% off, so run all payments on Spot"**: preemptions can violate SLAs.
- **"Adding replicas always lowers latency"**: fails when RDS/queues/networks are the bottleneck.
- **"API returning 202 means the image finished processing"**: async acceptance is not business completion.
- **"FC caps at 15 minutes like other FaaS platforms"**: 2026 FC docs state 24-hour max runtime.
- **"No backups needed on managed compute"**: compute management is not data durability.
- **"Stopping the app / deleting the VM stops all charges"**: disks, snapshots, LBs, SLS, NAT, and OSS keep billing.

## 21. Lab A — Financial Comparison Using Simulated Data Only

**Goal:** Compute all three cost models for the same workload, understand assumptions, and identify invalid comparisons. Do not deploy live FC/SAE/ECS resources.

### Inputs

**Workload X — image processing:**

~~~yaml
# Learning data; not YAML for importing into Alibaba Cloud Console.
workload: image-transform
region: ap-southeast-1
monthlyEvents: 1000000
durationSeconds: 0.5
cpuVcoresPerInvocation: 0.5
memoryGiBPerInvocation: 1
diskExtraGiB: 0
fcMinInstances: 0
retryFactor: 1.0

sae:
  edition: Standard
  instances: 2
  vcpuPerInstance: 1
  memoryGBPerInstance: 2
  hoursPerMonth: 720

ecs:
  instances: 2
  hoursPerMonth: 720
  assumedInstanceHourlyUSD: 0.04 # MOCK PRICE, NOT A LIVE QUOTE
~~~

### Part 1 — Write the Formulas

- FC CU = `invocations × 75/10000 + active seconds × (vCPU×1 + GB×0.15)`.
- SAE Standard CU = `Σ(instance seconds × [vCPU×1 + GB×0.25])`.
- ECS compute = `instance hours × ECS hourly rate`.
- Supporting = `OSS + RDS + ALB/CLB + SLS + EventBridge/SMQ + NAT/EIP + backups`.

Verify **332,500 FC CUs**, **7,776,000 SAE CUs**, and **1,440 ECS instance-hours** before add-on costs.

### Part 2 — Sensitivity Matrix

| Scenario | FC | SAE | ECS |
|---|---|---|---|
| 1x traffic | … | … | … |
| 10x traffic | … | … | … |
| 3x duration | … | … | … |
| +20% errors/retries | … | … | … |
| Keep FC min=2 / SAE min=2 / ECS min=2 | … | … | … |
| Batch runs only 60h | … | … | … |
| 2-AZ HA required | … | … | … |
| Raise log retention from 30 to 180 days | … | … | … |

Explain why **the same traffic multiplier** does not immediately increase SAE/ECS bills while spare headroom exists, whereas FC invocation/resource billing scales directly with usage.

### Part 3 — Reject Invalid Comparisons

Flag as "invalid comparison" if any of these are missing:

1. Equal production SLOs/availability.
2. Same region and supporting services.
3. Identical workload/traffic and image/package complexity.
4. Equivalent business logic and data durability.
5. Current effective prices (no expired promos).
6. Adequate quotas for peaks and failovers.
7. Quantified operational labor, or consistently excluded across all contenders.

## 22. Lab B — Choosing a Platform for a 24/7 Transactional API

**Scenario:** Spring Boot API with private RDS, minimum **2 healthy backends**, peak **60 RPS**, one replica benchmarks at **20 RPS** meeting p95, peak hours last only 3 hours/day.

### 22.1. Capacity Math

\[
N_{\mathrm{steady}}=\left\lceil 60/20 \right\rceil=3
\]

Three replicas sit right at the benchmark ceiling with zero headroom; propose **4 replicas** at peak for headroom, keeping a 2-replica baseline against single-machine failures (also test multi-zone behavior).

### 22.2. SAE Option

- Keep 2 replicas off-peak, scaling to 4 ahead of peak via scheduled/metric rules.
- Benchmark JVM/Nacos startup, readiness, and graceful shutdown.
- Do not assume scale-to-zero because this is a **microservice scenario**.
- Select supported Standard/edition and sum resource-seconds per interval.
- Check the 50 instances/app quota and CLB/ALB/monitoring fees.

### 22.3. ECS Option

- Build an ECS Auto Scaling group with min=2, sensible max, multi-zone/vSwitch, and ALB health checks.
- Use launch templates/custom images; measure startup + health.
- Compare ECS PayGo vs. Subscription baseline (2 instances) + PayGo/Spot overflow (Spot only where interruption risk is acceptable).
- Include EBS system disks, snapshots, EIP/NAT, cloud-init/patching, and SRE hours.

### 22.4. FC Option

- Package API as an HTTP function/custom runtime if suitable.
- Benchmark 60 RPS with realistic duration, auth, connection pooling, cold starts, and per-instance concurrency.
- Check FC quotas, max RAM/runtime, min instances, expected CUs, and cold-start mitigation costs.
- Offload non-synchronous tasks to async processing; never run sensitive DB writes in background threads without idempotency.

### 22.5. Lab Decision Matrix

| Requirement | FC | SAE | ECS |
|---|---|---|---|
| Measured p95 <200 ms | … | … | … |
| ≥2 healthy backends | … | … | … |
| Multi-zone | … | … | … |
| Scale peak 60 RPS | … | … | … |
| Private RDS | … | … | … |
| Java startup | … | … | … |
| 30-day compute budget | … | … | … |
| LB/RDS/SLS/NAT fees | … | … | … |
| Monthly ops hours | … | … | … |
| RTO/RPO, backup drills | … | … | … |
| Quota/region support | … | … | … |
| Decision | … | … | … |

**Pass criteria:** decision backed by **30-day costs, peak/failure scenarios, SLO evidence, quotas, and ops labor**, never relying merely on the "serverless" label.

## 23. Read-Only Cost Audit Runbook on Live Accounts

When granted read-only access to an Alibaba Cloud account, use **Billing/CloudMonitor/FC/SAE/ECS Consoles**:

1. Lock **account/region/resource group** and UTC time window.
2. In FC, export invocations, active duration, CPU/memory/disk specs, min instances, and CU consumption; check async retries and 429s.
3. In SAE, check edition, app instance-hours/seconds, vCPU/RAM, scaling history, quotas, resource plan deductions, and service monitoring.
4. In ECS, check billing methods, instance types, Running/Stopped hours, Economical Mode usage, Auto Scaling activities, and discount coverage.
5. In Billing/Cost Management, add **EBS/NAS/OSS, ALB/CLB, NAT/EIP, SLS/ARMS, SMQ/EventBridge, snapshots, and KMS**.
6. Correlate traffic metrics and usage against business operation counts to spot retry amplification or cold starts.
7. Record **unit prices, effective dates, discount terms, and taxes/credits** where authorized.
8. Build **normal, peak, and failure/retry** tables projecting 30–90 days.
9. File change tickets for proposed optimizations; **never stop, delete, or resize production resources just to test billing impact**.

Never screenshot or paste secrets, AccessKeys, commercial contract terms, account numbers, or customer data into unauthorized reports.

### Complete Report Template

~~~text
Module: CLOUD_PROVIDERS_ALIBABA
Lesson: Comparing Costs and Operational Limits Across FC, SAE, and ECS
Application / Environment / Region:
Account and project cost center:
Measured request profile (p50, peak, idle):
Per-request duration and CPU/memory specs:
Production SLO and availability requirement:
Persistent state and downstream RDS/OSS:
FC: active/idle CU, invocations, concurrency, min instances:
SAE: edition, CU coefficients, instance seconds and min/max:
ECS: types, billing method, instance-hours, disks:
Unit price source + access/effective date:
Quota and unsupported features:
Cold start / scale-out latency:
Baseline cost 30 days:
Peak/Retry/failure scenario:
ALB/CLB, NAT/EIP, SLS/ARMS, OSS/RDS charges:
Operational hours / maintenance responsibility:
RPO/RTO, security and audit:
Decision + rejected options + owner:
Review and change approval:
~~~

## 24. Self-Assessment Questions

1. Which service abstraction models do FC, SAE, and ECS represent?
2. Why can't FC and SAE "USD/CU" rates be compared directly without converting usage?
3. How many CUs does FC elastic CPU charge per 10,000 invocations per the 2026 table?
4. For an FC function with 1 vCPU/2 GB RAM running 100 s, how many CUs are active CPU+memory?
5. With FC min=0 and zero invocations, what architecture fees can still accrue?
6. Why can a function returning HTTP 500 after executing still incur compute charges?
7. What are SAE Standard's CU coefficients for vCPU and memory?
8. Why does SAE web scale-to-zero not mean SAE microservices scale to 0?
9. When does ECS economical stop halt compute charges, and do disks/snapshots/EIPs become free?
10. Why is running `shutdown` inside a guest OS not the same as ECS StopCharging via API?
11. If 2 ECS VMs run 720 hours/month, how many instance-hours is that?
12. Why is Spot ECS unsuitable for the entire baseline of a strict-SLA service?
13. Which 2026 FC max memory/runtime/payload bounds must you verify before launching large jobs?
14. An API needs 60 RPS and one replica handles 20 RPS: why may 3 replicas fail SLOs during failures?
15. At 40 req/s taking 0.5 s each, roughly how much concurrency is needed?
16. Does raising FC per-instance concurrency to 10 guarantee 10x throughput?
17. When a job runs 60h/month, why do 24/7 SAE/ECS bills look dramatically different?
18. Is a quote built on an FC promo price that expired 2026-08-27 still valid on 2026-11-29?
19. Name at least 6 ancillary costs that must be added to TCO.
20. When is combining SAE for APIs, FC for triggers, and ECS for batches better than forcing one platform?
21. Does a managed OS guarantee backups and application correctness?
22. Is a proposal missing region, edition, pricing date, load tests, quotas, and SLOs ready for production approval?

## 25. Official Alibaba Cloud Documentation

The links below reference documentation published through late **November 2026**. Before production, check **current prices/limits, Console, and real account regions**; doc pages are not commercial guarantees.

1. [Function Compute — What is Function Compute](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute): event-driven model.
2. [FC — Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc): CU coefficients, active/light sleep, usage.
3. [FC — Pay-as-you-go](https://www.alibabacloud.com/help/en/functioncompute/pay-as-you-go-billing-methods): billing tiers, disk, resident/elastic notes.
4. [FC — Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage): instances, triggers, memory, runtime, payloads.
5. [FC — Instance types](https://www.alibabacloud.com/help/en/functioncompute/instance-types-and-specifications): elastic/resident, active/idle/CPU/GPU.
6. [FC — Instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance): concurrency 1–200 and billing.
7. [FC — Synchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations): request rate × duration, throttles.
8. [FC — Asynchronous invocation](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation): queues, retries, callbacks.
9. [FC — Configure network](https://www.alibabacloud.com/help/en/functioncompute/configure-network-settings): VPC and network settings.
10. [FC — Logging](https://www.alibabacloud.com/help/en/functioncompute/configure-the-logging-feature): SLS, request logs, metrics.
11. [SAE — What is Serverless App Engine](https://www.alibabacloud.com/help/en/sae/product-overview/what-is-serverless-app-engine): application hosting and scaling.
12. [SAE — Billing](https://www.alibabacloud.com/help/en/sae/product-overview/billing-new): CU coefficients, editions, regional unit prices, disk.
13. [SAE — Application editions](https://www.alibabacloud.com/help/en/sae/product-overview/application-version): Standard, Lightweight, Professional.
14. [SAE — Limits](https://www.alibabacloud.com/help/en/sae/product-overview/limits): VPC, instance quotas, container images.
15. [SAE — Can all applications scale to zero?](https://www.alibabacloud.com/help/en/sae/does-sae-2-0-all-applications-support-shrinking-to-0): web-only eligible cases.
16. [SAE — Configure auto scaling](https://www.alibabacloud.com/help/en/sae/configure-auto-scaling-new): QPS/CPU/RT, scheduled policies.
17. [SAE — Auto scaling best practices](https://www.alibabacloud.com/help/en/sae/sae-auto-scaling-best-practices-1): JVM warmup, startup, graceful shutdown.
18. [SAE — Deploy Java applications](https://www.alibabacloud.com/help/en/sae/deploy-java-applications-by-using-a-jar-package): Spring Boot/JAR/WAR deployment.
19. [ECS — Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview): compute, disk, images, networking.
20. [ECS — Billing methods](https://www.alibabacloud.com/help/en/ecs/overview-of-billing-methods): Subscription, Pay-as-you-go, Spot.
21. [ECS — Instance type billing](https://www.alibabacloud.com/help/en/ecs/instance-types): paygo, subscription, spot.
22. [ECS — Pay-as-you-go](https://www.alibabacloud.com/help/en/ecs/pay-as-you-go-1): granularity and stopped fees.
23. [ECS — Economical Mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode): halting compute charges, disks still billed, restart risk.
24. [Auto Scaling — Billing](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/billing-rules): ESS free, launched resources billed.
25. [SAE — Microservice scenarios](https://www.alibabacloud.com/help/en/sae/introduction-to-microservice-scenarios): Spring Cloud, Dubbo, service registry.

**Conclusion:** **FC** excels when code executes on events under variable traffic; **SAE** suits web/microservices minimizing host ops while keeping app lifecycles; **ECS** works best when OS control or steady long-term baselines matter. No option is universally cheapest: make **SLOs, technical limits, quotas, and security prerequisites**, calculate **each service in its own billing units**, add **storage/network/monitoring/backups, risk, and ops labor**, and compare under the exact same traffic profile before signing off.
