# Rightsizing ECS, Databases, and ACK Node Pools

## 1. Context and Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud, from accounts and RAM permissions, VPC networking, ECS, OSS, and RDS/PolarDB to containers, ACK, serverless, events, security, monitoring, and cost management. In the **Cost Management** chapter, a core skill is **rightsizing**: choosing resource sizes and types just sufficient to meet **current and projected** demand, rather than defaulting to the largest option or cutting bills by shrinking everything blindly.

Consider an `orders-api` system written in Java/Spring Boot, deployed on **Container Service for Kubernetes (ACK)**. An ALB sits in front, order state lives in ApsaraDB RDS/PolarDB, images and invoices reside in OSS, and async events flow through ApsaraMQ. The system pays bills for:

- Several **Elastic Compute Service (ECS)** instances running batch workers, bastions, and supporting services.
- An **RDS MySQL** instance or **PolarDB MySQL** cluster provisioned with more CPU/RAM than typical daily usage.
- ECS workers in **ACK node pools**, which may have spare CPU/memory yet still cannot easily shrink if Pods declare oversized resource requests.
- EBS/ESSD, OSS, networking, ALB, logs/metrics, and ancillary services, which do not automatically shrink when vCPU changes.

For example: database CPU utilization is only 12%, a batch ECS runs only at night, and ACK nodes average 20% CPU. **Savings are possible, yet you cannot immediately conclude CPU should be halved.** The database might be saturating IOPS or memory cache, Pods might hit 75% RAM at peak hours, or the cluster might need standby capacity for an availability zone failure. A sound rightsizing plan must prove both **cost** and **SLO** post-change.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **rightsizing**, **autoscaling**, **resource cleanup**, **purchase optimization**, and **re-architecture**.
2. Build a baseline of **cost + usage + performance + SLOs** by service, environment, region, and resource type.
3. Properly interpret **Alibaba Cloud Cost Analysis, cost allocation tags, CloudMonitor, ARMS, DAS**, and **ACK Cost Insights**.
4. Propose ECS sizing based on CPU, RAM, network, disk, burst credits, instance families, and zone stock availability.
5. Evaluate RDS/PolarDB scale-down/scale-up decisions from **CPU/RAM, SQL, DB connections, memory cache, IOPS/storage, backups, and HA**.
6. Analyze ACK across **Pod requests/limits → schedulable capacity → node pool → HPA/VPA/node scaling**, avoiding utilization misinterpretations.
7. Plan change/canary/drain/restart/rollback workflows verifying **PDBs, topology, quotas, local data**, and application behavior.
8. Estimate **net** cost savings from current pricing and actual bills without confusing list prices with actual payable amounts.
9. Monitor post-change metrics: p95/p99 latency, errors, capacity headroom, saturation, cost/order, and rollback triggers.
10. Practice rightsizing in test environments without disrupting production.

**Note:** Alibaba Cloud console labels, resize rules, billing mechanics, editions/regions, and discounts can change. All USD figures, QPS, percentages, and durations in this lesson are **hypothetical numbers for calculation**, not real prices, default recommendations, or Alibaba Cloud SLA commitments.

## 2. Rightsizing Is Constrained Optimization

Rightsizing is not simply "low CPU → cut vCPU." Frame it as:

```text
Objective: minimize Total Cost of Ownership (TCO) / business outcome
Constraints:
  - Availability, latency, correctness, and business SLOs
  - Peak-hour demand + growth + safety margin for zone/node failures
  - RPO/RTO, HA, recovery, security/compliance
  - CPU, RAM, disk IOPS, storage bandwidth, network PPS/BPS throughput
  - Scaling capability and instance type inventory in the region/zone
  - Billing terms, Savings Plans/Reserved Instances/Subscription commitments
```

### 2.1. Five Distinct Actions

| Action | What Changes? | Example | Conditions to Check |
| --- | --- | --- | --- |
| **Right-size** | Resource type/size | `ecs.c7.4xlarge` → smaller spec if suitable; RDS 8 vCPU → 4 vCPU | Peak CPU/RAM/IOPS, spec-change support, and downtime. |
| **Autoscale** | Resource count by load | ACK HPA scales Pods up/down, node autoscaling | Requests/limits, startup time, PDBs, min nodes, and stability. |
| **Schedule** | Active runtime hours | Build/test ECS runs 10 hours/day instead of 24/7 | Charges persisting when stopped; startup time and job deadlines. |
| **Clean up** | Remove unused resources | Release idle EIPs, EBS disks/old snapshots/test ALBs | Dependency inventory, backup/retention, approval. |
| **Purchase optimization** | Billing method | Savings Plans, Reserved Instances, subscription/spot | Baseline usage, commitment, eligibility, coverage, and refunds. |

**Rule:** perform technical rightsizing **before** locking in additional commitments sized to old specs. If Savings Plans/RIs/subscriptions are already purchased, assess the impact on **coverage/utilization and unused commitment**; shrinking pay-as-you-go ECS may not immediately cut cash bills if hourly commitments remain unfilled.

### 2.2. Success Metrics

Do not measure only list-price USD saved. Evaluate simultaneously:

- **SLOs:** success rate, p95/p99 latency, error budget, peak handling capacity.
- **Capacity:** peak CPU/RAM, disk IOPS/throughput, DB connections/locks, node allocatable, and Pod scheduling failures.
- **Cost:** net invoice after discounts/commitments, management fees, storage/network, migration costs.
- **Unit economics:** cost per 1,000 valid API requests, per completed order, or per GB/transaction.
- **Reliability:** incident count, rollbacks, restarts/OOMs, autoscale lag, RTO/RPO, and single-zone fault tolerance.

A change that "saves 25% on ECS" while raising transaction failures by 2 percentage points can inflict **business losses** far greater than the saved fees. Never decide solely from one day's average utilization.

## 3. Data to Gather Before Proposing Changes

### 3.1. Data Sources on Alibaba Cloud

| Source | Primary Data | Used For | Limits to Remember |
| --- | --- | --- | --- |
| **Expenses and Costs → Cost Analysis** | Cost trends by account/product/region/instance/tag, forecasts | Measure spend and cost drivers, compare before/after | Billing data has **latency**; not a real-time cost meter. |
| **Cost Allocation Tags / resource groups** | Tags like `service`, `env`, `owner`, `cost-center` | Attribute costs to teams/services | Cost tags must be activated; tags do not apply to all charge types. |
| **ECS CloudMonitor** | CPU, network, disk, and host metrics per agent | Detect ECS under-/over-utilization | Low CPU does not mean RAM or IOPS has headroom. |
| **ECS console / instance family specs** | vCPU, RAM, ENI, network PPS/BPS, EBS bandwidth/IOPS, zone stock | Pick target instance types suited to workload | Newer/smaller families carry different trade-offs beyond vCPU count. |
| **RDS/PolarDB monitoring + DAS** | CPU, memory, sessions, active connections, slow SQL, locks, IOPS/latency, storage | Pinpoint database CPU/memory/storage bottlenecks | Low CPU can still mask lock contention, log IO, buffer pool misses, or connection limits. |
| **ACK Managed Prometheus / ARMS / Grafana** | Pod/container usage, requests, node allocatable, HPA, 5xx/p99 | Assess performance and scheduling | Filter exact namespace, owner, and time window; watch for missing series. |
| **ACK Cost Insights** | Estimated/allocated costs by cluster, namespace, node pool, workload | Spot over-requested workloads or idle nodes | Allocation/estimation models **do not always match actual invoices**. |
| **ActionTrail / GitOps / CI** | History of instance type edits, node pool configs, scaling | Attribution during cost spikes | Does not replace billing numbers; protect audit logs. |

**New 2026 Cost Analysis details:** official docs note finalized-bill data may lag by over **one day**, current-month spend appears roughly **48 hours after bill details are generated**, and unsettled charges may not yet show. Therefore, never declare official savings today simply because the Cost Analysis chart has not plotted the charge yet. Refer to [Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/).

### 3.2. Allocating Costs with Tags

Sample tags:

```yaml
costAllocation:
  service: orders-api
  environment: production
  team: orders-platform
  cost-center: commerce
  owner: sre-orders
  criticality: tier-1
```

This is a **classification template**, not a manifest applied directly to ECS/RDS/ACK. Apply real tags to resources per each Alibaba Cloud API/console schema, and activate them as **cost allocation tags** in Expenses and Costs where supported. Keep tag values consistent and exclude secrets/PII. Shared resources may need a **shared-cost allocation rule** (allocated by CPU/RAM requests, QPS, or department share) rather than forcing all costs onto one team.

Per Resource Management docs, new tags can take **up to ~24 hours** to appear in Cost Analysis, and full billing allocation can take longer. [Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label), [Resource tags for cost](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs).

### 3.3. Measurement Windows and Load Profiles

Capture at least one **full business cycle**: weekdays, weekends, month-end, promotional days, nightly batches, major releases, and reconciliation/backups. Seven days of data may be too short if peak traffic arrives only once a month. Segment at least:

1. **Normal baseline:** p50/p95 CPU, memory working set, IOPS, QPS, and p95 latency.
2. **Peak/seasonal:** peak hours, peak days, 1–5 minute bursts, report runs, backups, or marketing campaigns.
3. **Failure/maintenance:** loss of a Pod/node/zone, DB failover, rolling deploy, or schema migration.
4. **Growth:** projected traffic and data growth over 1–3 months or the purchase horizon.
5. **Instrument quality:** missing metrics, UTC alignment, gaps, sampling, canary vs. full fleet.

Never use "15% average CPU" to downgrade from 16 vCPU to 2 vCPU if p99 CPU hits 85%, RAM hits 85%, or SQL latency spikes during 5-minute peaks.

## 4. Guardrails: Setting Boundaries Before Cutting Costs

### 4.1. Approved SLOs

Example for `POST /api/orders`:

| SLI | Illustrative Target | What to Monitor During Rightsizing |
| --- | --- | --- |
| Availability | ≥99.9% valid requests succeed over 30 days | 5xx/timeouts, business failures, error budget burn. |
| Latency | ≥99% valid requests complete ≤800 ms | p95/p99 and % of requests under 800 ms. |
| Throughput | Sustain **140 QPS peak** with 200 QPS bursts | Queue lag, ALB target health, database throughput. |
| Consistency | No duplicate orders or lost outbox events on retries | DB unique keys, idempotency, MQ DLQ/replay. |
| Resilience | Losing one node still keeps at least two API Pods Ready | PDBs/topology spread, node pool headroom. |
| Recovery | RPO/RTO per business/data owners | Backup/restore and failover rehearsals. |

**These are not default Alibaba Cloud SLOs.** The organization must define which requests enter the denominator and what counts as an error; an HTTP 200 response where an order fails to persist can still be a **business failure**.

### 4.2. Safety Thresholds Go Beyond CPU

Recommended **stop-downgrading** conditions:

- Peak vCPU or **throttling** nears limits after testing, and p99 request latency rises.
- Memory `working_set`/RSS crosses safety thresholds, GC pauses lengthen, or OOMKilled/swapping occurs.
- RDS `max_connections` or Hikari `pending`/auth failures rise as the API scales.
- Disk IOPS/BPS/latency hits the **target instance's** ceiling, even with spare CPU.
- Node `allocatable` cannot fit desired Pods if one node/zone is lost.
- HPA max replicas run out of headroom; Pending Pods or node scale-out lag exceeds business tolerance.
- Backup windows/compaction/ETLs slow the application outside measured peak hours.
- Savings Plan/RI/subscription commitments lose effectiveness after the change.

Specific percentage thresholds must come from **load tests, app profiles, and product limits**. A blanket rule like "under 30% CPU means cut 50%" does not hold across all services.

## 5. Choosing ECS Specs: Look Beyond vCPU and RAM

An **ECS instance type** pairs fixed vCPU and memory; you cannot cut vCPU alone while keeping RAM in a single instance-type change. Beyond vCPU/RAM, the instance family dictates I/O, network, burst behavior, CPU platform, and local disk/GPU traits.

### 5.1. Decision-Grade Metrics

| Signal | Source | Interpretation |
| --- | --- | --- |
| vCPU utilization p50/p95/p99 | CloudMonitor/ECS agent | Consistently low suggests spare CPU, but check peak windows and throughput. |
| Load average / runnable threads | OS/agent/APM | CPU saturation can rise before average CPU looks alarming. |
| Memory used/available, page faults, swap, OOM | OS/CloudMonitor agent | Moving 32 GiB → 8 GiB RAM: do app caches/heaps/OS page caches still fit? |
| Disk read/write IOPS and throughput | CloudMonitor/EBS metrics | Smaller instance types may lower the **EBS performance ceiling**. |
| Storage latency/queue depth | EBS/OS metrics | Disk queuing adds latency even at 10% CPU. |
| Network bandwidth, packets/s, connections | ECS/ALB/OS metrics | Avoid moving network-heavy APIs onto families with low ENI/PPS caps. |
| CPU credits (burstable) | Instance metrics on t-family | Exhausted credits throttle performance despite low multi-hour average CPU. |
| Billing method, renewal/discounts | Expenses and Costs | Subscription/RI/SP alters realized post-resize bill. |
| Instance family/zone inventory | ECS instance type availability | Target type must have quota, zone stock, and OS/architecture compatibility. |

Examples:

- A CPU-bound batch job running 2 hours/day may fit **scheduling + pay-as-you-go** better than keeping an instance running 24/7 even after downsizing.
- Self-managed Redis cache on ECS depends on **RAM**; cutting from 16 to 8 GiB because CPU is low causes OOMs/evictions.
- A Java worker with `-Xmx12g` and 9 GiB peak heap cannot fit on an 8 GiB machine; budget **JVM heap + metaspace + native memory + direct buffers + OS + agents**.
- High short-lived connection APIs must watch **PPS, ENI, and connection tracking**, not just Mbps throughput.
- Short critical bursts may not suit burstable families if credit balances fluctuate.

### 5.2. Scoring Candidate Instance Types

Do not rank candidates by price alone:

| Candidate | CPU/RAM | I/O/Network Fit | Risk Level | Decision |
| --- | --- | --- | --- | --- |
| Keep current | Spare CPU, spare RAM | Passes | Low technical risk, high waste | Baseline/control. |
| Smaller General-purpose | Clears peak CPU, RAM fits, I/O sufficient | Passes if verified | Needs restart/change window | **Test/canary** before adopting. |
| Compute-optimized | Excess CPU, insufficient RAM for JVM/cache | Fails RAM | OOM/GC | Reject. |
| Memory-optimized | Good RAM, higher price/CPU | Suits cache-heavy | Cost may rise | Pick only if memory-bound. |
| Burstable | Low average, long peaks may drain credits | Uncertain | Throttling/credits | Use only if profile sustains credits. |
| Spot | Cheaper, reclaimable | Suits batch/tolerant stateless | Capacity interruption | Never use blindly for stateful DBs. |

**A smaller instance type can have a lower sticker price yet higher total cost** if it forces more replicas, paid disk/network performance add-ons, or timeouts and retries.

## 6. Safe ECS Rightsizing Workflow

### 6.1. Prerequisites Before Modifying

1. Record resource/instance ID, region, zone, billing method, family, CPU/RAM, attached disks, ENI, EIP, security groups, RAM role, and owner.
2. Collect at least one load cycle, SLOs, peak CPU/RAM/IOPS/PPS, and maintenance loads. Establish a **before baseline**.
3. Verify the target type supports conversion from the current type, has stock/quota, and matches OS, architecture, drivers, ENIs, and disk/NVMe naming.
4. Confirm replicas/HA, backups/snapshots, service restart readiness, and no unique state held solely in RAM/local disks.
5. Estimate real price differences **by billing method** and active commitments/discounts.
6. File a change ticket with maintenance window, approvals, rollback triggers, and on-call owner.

2026 ECS docs confirm instance type changes can cause **service interruption**; changing across families/generations can alter NVMe device names. [ECS configuration changes](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-configuration-changes).

### 6.2. Subscription ECS vs. Pay-as-you-go

| Scenario | General Flow/Impact | Billing |
| --- | --- | --- |
| **Pay-as-you-go** | For `Running` instances, stop, change type, and start; `ModifyInstanceSpec` requires `Stopped` | Billed at new spec once effective; never confuse stop with release. |
| **Subscription** | Console workflow may schedule change/restart; new type requires **restart/start** to take effect | Upgrades pay prorated difference; downgrades carry specific refund/quota/discount rules. |
| **Subscription downgrade at renewal** | Reduced spec may take effect only in the new term, requiring restart at renewal | Does not automatically save money on the old term. |
| **Spot** | Spec changes differ or are unsupported compared to standard PAYG per product rules | Reclaimable with dynamic pricing; design capacity replacement instead of manual resizing. |

For pay-as-you-go, **Change the instance type of a pay-as-you-go ECS instance** instructs using **Standard Mode** when stopping. **Economical Mode** reclaims vCPU/RAM and risks restart failure due to stockouts; avoid it as the default during maintenance resizes. [ECS PAYG change](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance).

### 6.3. Data and Rollback Considerations

- **Snapshots** protect disks before changes, yet do not replace transaction quiescing/consistency; stateful apps need app-level backups or checkpoints.
- **Scaling in CPU/RAM differs from scaling in disks.** Disks do not always support shrinking, and where supported, strict rules apply; never assume disk resizes are reversible.
- **Changing instance type does not alter OS/app data**, yet rebooting loses RAM-only state, in-flight jobs, and connections. Differing ENI/network/storage traits can still break workloads.
- Rollback means **reversing the instance type change**, which may require another stop/restart and faces stock/quota/billing constraints. Never assume a "30-second rollback."
- If the ECS instance is an **ACK worker node**, do not operate on it like an isolated production VM. Use the **ACK cordon/drain/node pool** process in Section 12.

### 6.4. Canaries and Validation

For a homogeneous ECS fleet behind an ALB or job scheduler, modify **one** instance/test replica first:

1. Drain traffic or migrate jobs off the target instance.
2. Take snapshot/backup per runbook and resize within the maintenance window.
3. Verify OS boot, NIC/storage paths, Java heap, service health, and monitoring.
4. Reintroduce the canary, measuring p95/p99, 5xx, CPU/RAM/IOPS/PPS through a controlled mini-peak.
5. Expand rollout only after passing checks while verifying the rollback path remains viable.

**Do not rely on an OS-level `reboot` command to apply every instance type change**: ECS documentation specifies using the console/API restart/start flow so new compute specs take effect. [ECS restart](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances).

## 7. Rightsizing Databases Differs from Rightsizing VMs

A database is not merely a CPU/RAM process. Database sizing also governs **connection limits, data access speed, cache hit rate, disk/network capacity, query plans, checkpoint/binlog throughput, and failover stability**.

### 7.1. Measuring RDS/PolarDB Performance Across Four Layers

| Layer | Metrics / Observations | Questions Before Shrinking |
| --- | --- | --- |
| **CPU/compute** | CPU usage, active SQL threads, QPS/TPS, execution plans, slow queries | Is CPU low because load is light, or because queries are waiting on locks/I/O? Enough vCPU for peaks/maintenance? |
| **Memory/cache** | Buffer pool/cache hit, memory used/available, sort/temp tables, swap/OOM | Will cutting RAM increase physical reads and query latency? |
| **Storage/I/O** | IOPS, throughput, I/O latency, disk usage, log flush/fsync time, backups | Does the target spec/disk tier have enough I/O? Is there headroom for storage growth and free space? |
| **Connections/locking** | Current/max connections, active sessions, Hikari pending, locks/deadlocks | Can ACK scaling exhaust connections? Does the pool block sessions? |

10–15% CPU **does not prove** a database is over-provisioned if the buffer pool consumes nearly all RAM, queries spill to disk when cache shrinks, or workloads serialize on locks. Use **Database Autonomy Service (DAS)**, RDS/PolarDB metrics, and slow SQL logs to separate compute-bound, I/O-bound, and query-plan bottlenecks before deciding.

### 7.2. Distinguishing CPU, Memory, Disk Size, and Disk Performance

Consider an 8 vCPU / 32 GiB RDS MySQL instance:

- p95 CPU = 23%, peak burst 60%.
- RAM used = 28 GiB; buffer pool ≈ 22 GiB; high cache hit rate.
- Average disk IOPS is low, yet p99 read latency rises during month-end reports.

Downgrading to 4 vCPU / 8 GiB saves compute yet causes **cache misses** and disk I/O, spiking p99 query latency even when CPU stays under 100%. Better candidates may be **4 vCPU / 16 GiB** if supported by the family/edition and validated by load tests, or keeping 32 GiB while **optimizing SQL/indexes/table layouts** to cut I/O first.

Conversely, a database at 8% p95 CPU, 20% memory used, and low connection peaks may be a downgrade candidate—after checking backups, ETLs, failovers, batch jobs, and traffic spikes. **DB connection count alone** is also insufficient: 200 idle connections differ vastly from 200 active heavy queries.

## 8. ApsaraDB RDS MySQL: Scaling Up/Down Workflow

### 8.1. Pre-Checks and Constraints

Per ApsaraDB RDS MySQL docs updated August 2026:

- Subscription or pay-as-you-go instances (this workflow does not apply identically to serverless) must be **Running**, with no unpaid orders or conflicting change tasks.
- A change can alter instance edition, type, and storage within **supported combinations**; inspect available choices on the **Change Specifications** page.
- **Instance ID and endpoint** generally stay unchanged after scaling; if host migration occurs, the IP behind the hostname may change. **Never hardcode RDS IPs**; use endpoints and client reconnection.
- You do not manually reboot RDS after changing specs, yet a **transient connection disconnect/switchover** may happen. Ensure JDBC pools handle retry/reconnect and writes are idempotent.
- Once submitted, some change orders **cannot be canceled**; rolling back may require submitting a reverse order and waiting for completion.

Storage scale-in availability depends on **disk type/engine/edition**; neither claim "RDS disks can never shrink" nor rely on shrink options unavailable in the console. Verify exact engine support and backups beforehand. [RDS MySQL Change Configuration](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance).

### 8.2. Load and Cost Mechanics

Size a target DB by checking:

1. **Active workload:** peak TPS/queries, read/write ratio, and backup/maintenance windows.
2. **Query efficiency:** top slow SQL, execution plans, indexes, overfetching, N+1 queries, lock contention. Tuning SQL often saves more than cutting RAM.
3. **Memory budget:** buffer pool, temp tables, connection buffers, OS/engine overhead; monitor cache misses.
4. **Connection ceiling:** sum of pools across Spring Boot Pods + workers + reporting, with headroom.
5. **I/O limits:** cloud disk IOPS, BPS, latency, and throughput during restores, backups, and compaction.
6. **Resilience:** HA edition, standby/secondary, failover time, RPO/RTO, and backups/PITR.
7. **Pricing:** new cost by region/edition/type, pay-as-you-go vs. subscription/refund terms; never confuse storage fees with instance compute.

**Never downgrade HA Edition to Basic Edition solely to "cut one node" without evaluating RTO/RPO.** RDS Basic has one node, leading to longer unavailability during restarts, spec changes, or failures. Spend drops while the **failure model** shifts fundamentally; require explicit business/security sign-off.

### 8.3. Auditable RDS Change Plan

| Step | Action | Evidence |
| --- | --- | --- |
| Preflight | Backups/restore points, free storage, replication lag, permissions, peak SQL, connection metrics | Change ticket + dashboard + backup status |
| Compare | Check candidate types, IOPS/memory/connection caps, pricing, and edition | Config diff, real console pricing |
| Readiness | App reconnect policy, Hikari pool, transaction idempotency, timeouts/retries, DBA on-call | Staging failover/drill results |
| Execute | Change **one** test or production DB within maintenance window and approvals | Task ID, timestamp, approver |
| Validate | Connections, p95/p99 SQL, deadlocks, replica lag, write correctness, API SLOs | Before/after charts, smoke tests |
| Observe | Mini-peak + real peak, backup jobs, storage capacity, post-lag billing | 24–72 hour report covering at least one peak cycle |
| Rollback | If guardrails breach, safely scale back up or fail over to prepared replica/cluster per DR plan | Runbook and approval |

Example **rollback triggers** (illustrative; calibrate to baseline):

```text
Within 15 minutes post-change:
  - API 5xx >1% for at least 5 minutes, or
  - p99 /api/orders rises >30% over baseline at comparable traffic, or
  - RDS connections >85% of configured maximum, or
  - Sustained Hikari pending >0 alongside timeouts, or
  - DB deadlocks / slow query p99 breaches SLO.
When triggered:
  - Halt rollout/traffic amplification
  - Evaluate scaling spec back up or failing over/recovering per runbook
  - Never auto-rollback schema/data and never blindly retry non-idempotent POSTs
```

**Looser thresholds may fit staging, while critical production demands stricter bounds.** A failed spec change is never a reason to silence DB alerts.

### 8.4. DAS Automatic Scaling Is Not "Turn On for Every RDS"

Alibaba Cloud **Database Autonomy Service (DAS)** supports **automatic performance scaling** for listed RDS MySQL and PolarDB editions/instances, scaling up and down with fluctuating load. Verify:

- Engine, edition, disk type, region, role, and operating preconditions.
- CPU thresholds/observation windows, scale-in cooldowns, and min/max bounds.
- Whether switchovers/transient disconnects occur; apps must reconnect cleanly.
- Each scale event carries cost and stability impact; avoid triggering scaling on 30-second bursts.
- Total spend caps, packages, and alerts so auto-scaling does not create bill shocks.

This is a **supplementary feature**, not a substitute for SQL tuning or schema optimization. [DAS Automatic Performance Scaling](https://www.alibabacloud.com/help/en/das/user-guide/automatic-performance-scaling), [RDS Scaling FAQ](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance).

## 9. PolarDB: Primary, Read-Only Nodes, Storage, and Serverless

**PolarDB** is a managed database separating compute nodes and shared storage depending on architecture/edition. Costs can include **primary/read-only compute**, storage, over-quota backups, SQL Explorer, and add-on features; even on a subscription cluster, storage/backups/features can continue incurring usage charges.

### 9.1. PolarDB-Specific Rightsizing Decisions

| Question | Impact |
| --- | --- |
| How many read-only nodes does the cluster run? | Adds compute cost; removing them may overload the primary with read queries. |
| Is the primary bottlenecked on write CPU/locks? | Removing read-only nodes will not relieve write bottlenecks. |
| Does read/write splitting actually work? | An app hitting only the primary endpoint wastes read replicas at high cost. |
| Do nodes have mismatched specs? | Some autoscaling modes enforce uniform specs or align read-only specs during scale-in. |
| Does the edition/version support Serverless/elastic capacity? | Can optimize variable load, but requires latency, cap, and billing tests. |
| How much do storage/backups/egress represent? | Shrinking compute does not eliminate storage, snapshots, logs, or network fees. |

### 9.2. Manual Spec Changes and Autoscaling

PolarDB for MySQL supports changing node specs, node counts, storage policies, or enabling Serverless depending on product/edition. In some modes, spec changes involve a **planned switchover and transient disconnect**; monitor replication lag, endpoints, JDBC reconnection, and hot sessions.

**2026 version difference note:** [PolarDB elastic auto scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-configuration-changes-auto-scaling) docs describe a distinct auto-scaling mechanism for **PolarDB MySQL 5.6**; other editions/versions use **Serverless** or DAS auto scaling with separate support rules. **Never** assume "PolarDB always scales up/down for free" or apply 5.6 instructions to other clusters. DAS auto scaling may require **Enterprise Edition / Cluster Edition**, and scale-in may resize the whole cluster. [DAS/PolarDB auto scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-the-auto-scaling-feature-of-das).

Workflow:

1. Verify product edition/cluster series, primary/read replicas, vCPU/RAM per node, storage mode, and billing.
2. Separate **write** and **read** workloads in telemetry. Inspect primary CPU/locks and read-only node QPS/lag/CPU.
3. Inspect SQL query plans and indexes before removing nodes; if read-heavy traffic leaves one node idle, check **routing** rather than calling the node useless.
4. Pick one option: downgrade **node class**, reduce **read-only count**, migrate to **Serverless**, or tune version-appropriate **auto scaling**. Each carries distinct risks.
5. Test in staging with representative data, then follow a maintenance/cutover plan with smoke tests and data-integrity checks.
6. Inspect the new bill without overlooking shared storage and backup fees.

### 9.3. Do Not Conflate Storage with Compute Savings

Illustrative billing table:

```text
PolarDB compute (primary + replicas)   1,800 USD/month
Shared storage                           420 USD/month
Over-quota backup/storage                120 USD/month
SQL Explorer/logging                      60 USD/month
Prior total                            2,400 USD/month

25% compute reduction:
  New compute ≈ 1,350 USD
  Other fees assumed unchanged ≈ 600 USD
  Total ≈ 1,950 USD
Total bill savings ≈ 450/2,400 = 18.75%, not 25%.
```

These are **synthetic rates**, not real fees. If removing a read replica pushes load back onto the primary and forces a primary upgrade later, realized savings shrink further. Check console pricing/Cost Analysis for your exact region/account/discounts before acting. [PolarDB Change Configuration](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/change-configuration).

## 10. Standardizing Permissions and Workflows for Database Rightsizing

A database change plan requires owners/approvals and coordination among:

| Role | Responsibility |
| --- | --- |
| **Business owner** | Confirm SLOs, loss tolerance, and maintenance windows. |
| **DBA/Data owner** | Review SQL/backups/replication, modify specs, verify data correctness. |
| **Service engineer** | Verify JDBC pools, timeouts/retries, transaction idempotency, and smoke tests. |
| **SRE/Platform** | Gather telemetry, adjust routing if needed, handle rollback and on-call. |
| **FinOps** | Confirm spend/rates, discounts/commitments, and measure realized savings. |
| **Security** | Review RAM roles/secrets and impact if endpoints/permissions change. |

Grant **read-only** observability broadly while restricting **ModifyDBInstanceSpec / ModifyDBNodeClass** to approved roles; never use the root account in pipelines. When testing in production, **never** paste DB passwords into change tickets; use KMS Secrets Manager, RAM roles/STS, and ActionTrail auditing.

## 11. ACK: Why Low CPU Utilization Does Not Mean a Node Pool Can Shrink

A Pod declares resource `requests` so the scheduler reserves capacity—it does not mean the Pod **is actively consuming** that CPU/RAM. ACK/Kubernetes decides whether a node can accept another Pod using **requested resources**, not instantaneous CPU usage. Nodes must also reserve capacity for kubelet, OS, container runtime, CNI, DaemonSets, and system components.

### 11.1. Four Resource Layers to Distinguish

```mermaid
flowchart TD
    A["Business demand: QPS / jobs / queue backlog"] --> B["Workload Pods: HPA / KEDA / VPA"]
    B --> C["Pod CPU/memory requests + limits"]
    C --> D["Kubernetes scheduler vs node allocatable"]
    D --> E["ACK node pool min/max + instance types"]
    E --> F["ECS node billing + disk/network cost"]
    F --> G["ACK Cost Insights + Expenses and Costs"]
    H["ARMS/Prometheus: real usage, p95/p99, OOM/throttle"] --> B
    H --> C
    H --> D
```

| Layer | Concept | Example |
| --- | --- | --- |
| **Node Capacity** | Physical/virtual vCPU/RAM supplied by the ECS instance | ECS 8 vCPU / 32 GiB. |
| **Node Allocatable** | Resources available to scheduler after system reservation/eviction | Less than 8 vCPU / 32 GiB. |
| **Pod Requests** | Guaranteed amount reserved by scheduler for Pods | 4 Pods × `2 CPU` = 8 CPU requests. |
| **Pod Actual Usage** | Actual CPU/memory consumed at measurement time | 4 Pods each using 0.3 CPU → 1.2 CPU. |
| **Pod Limits** | Ceiling triggering CPU throttling / memory OOM if set | `cpu=3`, `memory=2Gi` per Pod. |
| **Node pool Expected/Min/Max** | Node count maintained by ACK/manual/auto scaling | Min 3 nodes, max 10 nodes. |

If Pods request 7.5 CPU while node allocatable is 7.0 CPU, the scheduler forces another node **even when actual usage is only 1.2 CPU**. Thus, **rightsizing Pod requests** is usually a prerequisite before shrinking node counts.

### 11.2. Setting Requests Too Low Is Equally Dangerous

Setting `requests.cpu: 10m` just to cram 100 Pods onto one node when each Pod actually uses 250m causes **CPU contention/throttling**, hot nodes, rising p99, and erratic HPA scaling. Memory requests set too low trigger **node memory pressure**, evictions, or OOMs; memory limits set too low directly cause OOMKilled.

Safe approach:

1. Collect p50/p95/p99 CPU usage, memory working set/RSS, and workload peaks **per container**, separating sidecars/agents.
2. Account for JVM heap/direct/native memory, startup spikes, request concurrency, and batch jobs.
3. Set CPU requests based on throughput/SLOs and contention tolerance; size memory requests/limits to peaks plus headroom.
4. Configure resource limits understanding throttling/evictions; never blindly apply `requests = average`.
5. Monitor scheduling, OOMs, Pod readiness, p99/error budget, and roll back on breaches.
6. With **CPU-utilization HPA** using `usage / requests`, **lowering CPU requests can cause HPA to scale out more replicas** at constant traffic; re-model total node cost.

### 11.3. Why Dedicated Cost Insights Are Needed for ACK

Alibaba Cloud typically bills **ECS workers**, storage, networking, CLB/ALB, and management services; Kubernetes Pods do not have individual cloud bills per instance. **ACK Cost Insights** estimates/allocates node costs to **namespaces, workloads, and node pools** using CPU/memory request models and weightings. [Enable Cost Insights](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-cost-insights), [Cost Estimation Models](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cost-allocation-model-overview).

Distinguish:

- **Allocated cost:** ECS/node fees attributed to Pods by model; totals may include shared/system/unallocated residuals.
- **Actual invoice:** Alibaba Cloud bill by resource, pricing, discounts, taxes/credits, and usage; never matches the model identically.
- **Opportunity cost:** cost of **unused/schedulable capacity** recoverable only if node count/types actually shrink. Lowering Pod requests **without removing nodes** raises utilization ratios without saving cash yet.

ACK Cost Insights docs (October 2026) offer multiple models: **CPU requests**, **memory requests**, and **weighted CPU-memory hybrid**. Pick a model matching workload traits; do not assume CPU-based splits fairly price memory-heavy Pods. One key dashboard distinction: **cluster-level cost** offers actual billing with discounts, whereas **application/namespace cost estimates** use original pre-discount billing; therefore, never sum Pod cost estimates and claim that figure is your net invoice. [ACK Cost Insights dashboard](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cost-analysis).

## 12. Measuring ACK Before Resizing Node Pools

### 12.1. Read-Only Commands in Authorized Test/Prod Clusters

```bash
# Verify cluster/namespace/context before reading:
kubectl config current-context
kubectl get nodes -o wide
kubectl top nodes
kubectl top pods -A --containers

# Inspect requests, limits, and scheduling:
kubectl -n orders get deploy orders-api -o yaml
kubectl describe node <node-name>
kubectl get pods -A --field-selector=status.phase=Pending
kubectl -n orders get hpa
kubectl -n orders get pdb

# Spot unschedulable Pods or retries:
kubectl -n orders get events --sort-by=.lastTimestamp
```

These commands do not mutate state, yet `get deploy -o yaml` can expose **Pod environment variables, image references, and metadata**; never paste raw dumps into public tickets. `kubectl top` requires Metrics Server; if missing, do not assume CPU usage is 0.

### 12.2. Reference PromQL Queries

Assuming Prometheus/cAdvisor/kube-state-metrics are enabled on ACK; exact metric names and labels depend on exporter versions:

```promql
# Active CPU cores used, summed by application containers:
sum by (namespace, pod) (
  rate(container_cpu_usage_seconds_total{
    namespace="orders",container!="",container!="POD"
  }[5m])
)

# Memory working set per Pod (bytes):
sum by (namespace, pod) (
  container_memory_working_set_bytes{
    namespace="orders",container!="",container!="POD"
  }
)

# Pod CPU requests by namespace (cores):
sum by (namespace) (
  kube_pod_container_resource_requests{
    resource="cpu",unit="core"
  }
)

# Node allocatable CPU cores:
sum(kube_node_status_allocatable{resource="cpu",unit="core"})
```

Do not use these queries to finalize savings unless you have verified:

- Proper filtering of stopped/terminating Pods and sidecar containers.
- Metric semantics and labels for your KSM/cAdvisor version.
- CPU requests represent scheduler reservations, not utilization.
- Node allocatable is scoped to the **target cluster or filtered pool**, not using whole-cluster totals to size one dedicated pool.
- Memory working set can include reclaimable cache; inspect RSS/OOMs/evictions and JVM heap before setting limits.

### 12.3. Signals of Node Pool Waste

| Signal | Further Evaluation |
| --- | --- |
| Low average node CPU | Check **per-node** p95/p99, Pod requests, and scheduling constraints, not just cluster averages. |
| Spare allocatable memory while Pods sit Pending | Check CPU requests, taints/tolerations, node selectors, topology, PV affinity, GPUs, and maxPods/IP limits. |
| One node very hot while others sit idle | Topology/affinity, load imbalance, network locality, and pod placement; do not rush to scale down. |
| HPA keeps many replicas during low traffic | Check CPU usage/requests, `stabilizationWindow`, custom metrics, CronHPA/KEDA, and `minReplicas`. |
| Autoscaler refuses to scale in | PDBs, DaemonSets, Pods using local storage/`hostPath`, scale-down thresholds, min nodes, or fixed workloads. |
| Node pool switched to cheaper type yet old nodes remain | **Editing a node pool only affects new nodes**; plan migration/drain/removal of old nodes. |

ACK also notes that how node auto scaling evaluates **allocatable/reservations** and scaling triggers depends on the **scaling solution**, with differences between traditional node auto scaling and node instant scaling. [ACK Node Autoscaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling).

## 13. Rightsizing ACK Node Pools: Config Edits vs. Replacing Running Nodes

A **Node pool** groups ECS worker nodes sharing common configs and management rules. In the ACK console, you can edit fields such as **instance types, vSwitches, billing method, system disk, and auto scaling settings**.

**Most common mistake:** ACK node pool docs explicitly state that **editing the instance type in node pool settings typically applies only to newly added nodes**, without changing existing running ECS nodes. Thus, changing `ecs.g7.large` → a cheaper type in the form **does not automatically lower existing nodes' bills**. To capture new pricing, you must **add new nodes of the new type, safely drain workloads, and remove old nodes per procedure**. [Manage ACK Node Pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool).

### 13.1. Two Change Approaches

| Approach | Best For | Limitations |
| --- | --- | --- |
| **Resize individual ECS workers** | One/few pay-as-you-go nodes where identity/node storage layout must remain | Must drain, stop ECS, change instance type, start, and uncordon; node downtime, risky if pool autoscales. |
| **Blue/green node pool or rolling node replacement** | Many nodes, switching instance families/zones/billing, or cleaning legacy configs | Temporary **double capacity cost**; requires scheduler placement, PDBs, and old-node cleanup; custom node-local data is lost. |

Per **Change the instance type of a worker node** (updated 2026), single-node resizing requires backing up node data, temporarily switching node pool scaling to Manual if autoscaling is active, **draining before changing ECS specs**, and re-enabling scheduling and autoscaling once Ready. For replacing nodes within the same pool, the workflow is **edit pool → scale out new nodes → drain old nodes → verify → remove old nodes**. [ACK Worker Node Resize](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-the-configurations-of-a-worker-node).

### 13.2. Blue/Green Node Pool Migration Plan

```mermaid
flowchart TD
    A["Baseline: SLO + requests/limits + Cost Insights"] --> B["Select instance type/zone/stock + calculate target cost"]
    B --> C["Create/edit new node pool config, taints/labels policies"]
    C --> D["Scale out 1-2 candidate nodes (temporary overlap cost)"]
    D --> E["Validate Ready + CNI/CSI/DaemonSets + Pod scheduling"]
    E --> F["Cordon + drain 1 old node respecting PDB"]
    F --> G{"Pods healthy and API/DB SLO PASS?"}
    G -->|No| R["Stop migration; restore capacity/rollback"]
    G -->|Yes| H["Repeat in small batches and zones"]
    H --> I["Remove old nodes via ACK lifecycle controls"]
    I --> J["Verify actual ECS bill and capacity headroom"]
```

Detailed steps:

1. **Preflight:** Pod requests/limits/HPA, PDBs, topology spread, taints/tolerations, affinity, DaemonSet overhead, PV node affinity, local storage, and maxPods/IP capacity.
2. **Select target:** check stock per **individual zone**, system disk/image/OS architecture, CPU platform, ENI, ESSD bandwidth, ECS quota, and min/max nodes.
3. **Provision:** create a new node pool or edit the pool per docs; scale out **a small batch**, verifying node Ready, CNI, CSI, and log/monitor agents.
4. **Place canary workload:** use controlled scheduling (tolerations/node affinity or rollout) for 1–2 services and run smoke/load tests.
5. **Cordon/drain old node:** verify PDBs and new capacity. Drain **one node at a time**, watching Ready Pods, ALB targets, and p95/p99. Never force-delete critical Pods just to rush savings.
6. **Validate:** DB pools, MQ, session continuity, and storage mounts; never declare pass solely because `kubectl get nodes` says Ready.
7. **Remove old node:** via ACK node pool management/lifecycle, confirming ECS instances and attached **disks/EIPs** release cleanly without orphans.
8. **Observe and bill:** monitor 24–72 hours including at least one peak hour, then check Cost Analysis after billing latency settles.

### 13.3. Illustrative Inspection and Drain Commands

```bash
# Verify context, permissions, and node workloads first:
kubectl config current-context
kubectl get nodes -o wide
kubectl describe node <old-node>
kubectl get pods -A --field-selector spec.nodeName=<old-node> -o wide
kubectl get pdb -A

# ONLY WITHIN AN APPROVED CHANGE WINDOW:
kubectl cordon <old-node>
kubectl drain <old-node> --ignore-daemonsets --delete-emptydir-data --timeout=10m

# Check effects and Pod status:
kubectl get pods -A -o wide
kubectl -n orders rollout status deployment/orders-api --timeout=5m

# If halting migration, re-enable scheduling on valid remaining nodes:
kubectl uncordon <old-node>
```

**WARNING:** `--delete-emptydir-data` permits **deleting EmptyDir data** when Pods evict; use it only after confirming apps hold no business state there. Never use `--force` or `--disable-eviction` to bypass PDBs in production except under an approved emergency procedure. Drains blocked by PDBs, stateful Pods, unmanaged Pods, local storage, IP exhaustion, or topology are **safety feedback**, not errors to ignore. These commands are **runbook templates**, not instructions to execute on production.

Notably, when **scaling in a node pool**, pay-as-you-go ECS instances may be released together with **node-lifecycle-bound system/data disks**, permanently wiping local data. [ACK Manual Node Pool Scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool). Use OSS/NAS/PVCs properly, back up first, and never store databases or business files solely on `hostPath`/node disks.

### 13.4. Why Does Scale-In Fail to Happen?

| Symptom | Typical Cause | Remediation |
| --- | --- | --- |
| HPA scales down Pods yet node count stays flat | Node pool set to Manual or autoscaler scale-down disabled/high min nodes | Check scaling mode, min/max, and autoscaler logs. |
| Node is nearly empty yet autoscaler won't evict | PDB requires `minAvailable`, single replica, or local storage | Fix HA/PDB/storage; never force-evict and cause downtime. |
| Pods Pending while other nodes have CPU | High CPU/memory requests, topology/taints/PV affinity, maxPods/IP caps | Inspect events/describe/scheduling diagnostics. |
| New nodes join pool yet Pods won't schedule | Different labels/taints/architecture/OS, CNI/CSI not ready | Compare node config with workload selectors and DaemonSets. |
| Cluster bill does not drop | Old ECS nodes unreleased, active subscriptions, fixed commitments, billing lag | Audit ECS instances, bills, and commitment coverage after 48h+. |
| CPU very idle yet memory near limit | Memory-bound service or heavy sidecars | Rightsize CPU separately from memory using a suited family ratio. |

**Do not blindly enforce `minNodes=0` across all pools.** Critical systems need warm node capacity to avoid waiting for ECS provisioning during traffic bursts or zone failures; account for that idle capacity as an **availability insurance cost**, not default "waste."

## 14. HPA, VPA, CronHPA, KEDA, and Node Scaling: Aligning Roles

### 14.1. Workload Scaling and Node Scaling Have Different Jobs

| Tool | Scales What? | Best Suited For | Risks / Requirements |
| --- | --- | --- | --- |
| **HPA** | Pod replica count | HTTP QPS/CPU/traffic metrics | CPU target depends on requests, metric availability, and stabilization. |
| **VPA** | Pod CPU/memory requests (and limits per mode/policy) | Variable-profile apps needing request tuning | Some update modes **evict/recreate Pods**; conflicts with CPU-based HPA. |
| **CronHPA** | Replicas on a schedule | Predictable traffic by hour or event day | Conflicts if controlling replicas alongside HPA; needs compatibility rules. |
| **KEDA** | Replicas on event metrics | ApsaraMQ/Kafka/RabbitMQ, job backlogs | Event source credentials/metrics, min replicas, cold start, DLQ semantics. |
| **Node auto scaling** | ECS worker node count for unschedulable Pods | Planned/elastic workloads | PDBs, allocatable, stock, node boot latency, scale-down rules. |
| **Node instant scaling** | Provisions nodes quickly / at large scale | Large ACK clusters, bursts, multi-family/zone | Version/cluster limits and stock policies. |
| **Virtual nodes / ECI** | Pod capacity without managing traditional ECS workers | Bursts/batches avoiding over-provisioned nodes | ECI billing, startup/performance/storage/network compatibility. |

Per 2026 ACK **cluster cost optimization** docs, HPA, VPA, KEDA, CronHPA, and node/instant scaling can work together, subject to each autoscaler's constraints. Never enable everything at once assuming automatic harmony. [ACK Cluster Cost Optimization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-cost-optimization-recommendations).

### 14.2. Example HPA Using CPU Utilization

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api
  namespace: orders
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
```

If a Pod requests `cpu=1000m` and actually uses `500m`, HPA sees ~50% CPU utilization. Lowering the request to `500m` while actual usage stays 500m turns utilization into **100%**, prompting HPA to scale out toward its 65% target. Thus, **cutting CPU requests can raise Pod counts and node costs**, rather than automatically saving money.

Likewise, **VPA + HPA both targeting CPU/memory utilization** can fight each other. A sound pattern runs VPA in **recommendation-only** mode to advise request sizing while HPA scales on custom metrics like QPS/queue depth, or picks one primary scaling owner per architecture.

### 14.3. KEDA for Asynchronous Workers

Suppose `fulfillment-worker` processes ApsaraMQ jobs spiking from 0 → 20,000 messages/minute during a campaign. Consider autoscaling on **queue lag/age** instead of CPU alone, while checking:

- How many messages one worker processes within target latency/ack deadlines.
- Sensible `minReplicaCount` if consumer warm-up or SLOs are tight.
- Securing metric/MQ credentials with RAM roles/STS/Secrets Manager.
- Deduplication/idempotency for redeliveries during failovers/scale-ins.
- Node capacity: fast Pod scale-out paired with slow node provisioning still grows backlogs.
- ECI/virtual nodes for short peaks based on real pricing—never assuming ECI is always cheaper than ECS workers.

**Autoscaling aims to meet SLOs with minimal resources**, not to keep every Pod pinned at 90% CPU.

## 15. Placement, Bin Packing, and Failure Domains

**Bin packing** packs Pods onto fewer nodes to cut idle capacity. Yet "packing the entire cluster tight" weakens fault tolerance, especially when a zone/node drops and Pods must reschedule.

### 15.1. Constraints That Commonly Bound Savings

- **Topology spread / anti-affinity:** spreading 3 API replicas across nodes/zones requires intentional spare headroom.
- **PDBs:** protect against voluntary disruptions during drains; a single-replica Pod with `minAvailable: 1` blocks eviction.
- **Dedicated pools:** GPU, high-memory, regulated data, spot/batch, and system Pods require isolation, leaving some spare capacity.
- **Taints/labels:** overly narrow Pod selectors prevent idle nodes from accepting other Pods.
- **PVC locality:** zonal/node-bound disks restrict Pod rescheduling.
- **DaemonSet overhead:** agents/CNI/security drivers consume CPU/RAM on **every** node; running many tiny nodes increases total overhead.
- **Network Pod IP/ENI limits:** nodes with free CPU can still run out of Pod IP slots or ENI capacity.

### 15.2. Example: "Cheap on Paper, Fails on Node Loss"

Suppose 3 API replicas each request `1 CPU / 2Gi`, on a pool of two nodes each with `4 CPU / 8Gi` allocatable. All 3 Pods fit across the two nodes and appear fine. Yet if one node fails while the survivor already holds 2 Pods + system DaemonSets, **remaining capacity may be unable to fit the third Pod**. Budget for **N+1 capacity** or multi-zone standby, node scale-out time, and business RTO/SLOs.

Never pick the single cheapest node pool at the expense of resilience. Keep `minNodes > 0` and zonal spread for P0/critical services, targeting optimizations at **batch/cron workloads** first.

### 15.3. Optimizing Node Pools by Workload Class

| Pool | Example Workloads | Strategy |
| --- | --- | --- |
| **System-critical** | CNI, observability gateways, ingress controllers | Stable min capacity, standard nodes, avoid spot interruptions. |
| **API production** | `orders-api`, payment adapter | Multi-zone, PDBs, HPA, and node scaling with headroom. |
| **Batch/queue** | ETL, image processing, retryable consumers | Spot/Pay-as-you-go, taints/tolerations, and queue checkpointing. |
| **Memory-heavy** | JVM analytics, cache-adjacent processing | Memory-optimized family; avoid CPU-only sizing. |
| **GPU/AI** | Batch inference/training | GPU sharing/multi-GPU per compatibility, workload isolation, measure GPU memory/utilization. |

Never assume spot nodes fit a **single-replica stateful database**: Spot ECS can be reclaimed, requiring PDBs, checkpointing, and idempotency. Spot lowers unit prices while raising interruption risk and receives no Savings Plan/RI coverage.

## 16. Pricing Models: Real Savings vs. Different Bill Presentation

### 16.1. Core Purchase Options

| Billing/Purchase | Best For | Financial Risk |
| --- | --- | --- |
| **Pay-as-you-go** | Uncertain loads, testing, short runtimes | Higher unit rates; suboptimal for 24/7. |
| **Subscription** | Steady term baselines and planned configurations | Upfront lock-in; spec-change/refund/renewal terms apply; idle still bills. |
| **ECS Savings Plan** | Steady PAYG ECS/ECI spend needing type/family flexibility | **Hourly commitment** even when usage drops; no capacity guarantee; excludes spot. |
| **Reserved Instance (RI)** | Steady capacity or zonal inventory reservation | Region/family/type matching rules, term lock-in; excludes spot. |
| **Spot/Preemptible** | Retryable/checkpointed batches, burst-tolerant tasks | Dynamic pricing, preemption interruptions; needs checkpoint/dedupe. |
| **ECI/virtual nodes** | Burst Pods avoiding idle ECS nodes | Separate billing dimensions/rates; not automatically cheaper than ECS. |

Per Alibaba Cloud, **Savings Plans** cover eligible **ECS/ECI pay-as-you-go** (excluding Spot) with 1- or 3-year hourly spend commitments. **Savings Plans are not capacity reservations**; for stock guarantees inspect **zonal RIs/capacity reservations** and product docs. [ECS Savings Plans](https://www.alibabacloud.com/help/en/ecs/savings-plans), [RI FAQ](https://www.alibabacloud.com/help/en/ecs/cost-optimization-faqs).

Deduction priority per ECS docs: **Reserved Instances and SCUs**, then **ECS compute Savings Plans**, then **General-purpose Savings Plans**, followed by eligible coupons. Never double-count savings where two discounts overlap on one charge. [Savings Plan Deduction Rules](https://www.alibabacloud.com/help/en/ecs/savings-plan-credit-rules).

### 16.2. Example: Why Cost Analysis May Not Drop After Scale-In

Suppose a company commits to a **USD 120/hour** Savings Plan over eligible usage. Before rightsizing, eligible usage was USD 150/hour; after shrinking ECS, usage drops to USD 95/hour at discounted rates:

```text
Before: Eligible spend 150 USD/h; commitment 120 USD/h
After:  Eligible spend  95 USD/h; commitment 120 USD/h

The commitment remains payable per contract terms.
Roughly 25 USD/h of commitment risks going unused
  unless absorbed by other eligible workloads.
```

This is a **simplified illustration**, not exact invoice math: every Savings Plan has distinct commitment terms, coverage, discounted rates, and deduction rules. Rightsizing when commitments exist is an **account/organization-wide optimization**: shift coverage toward other pay-as-you-go workloads, or align major resource reductions with SP renewal dates.

### 16.3. Spot Savings Are Conditional

Spot ECS uses spare capacity and is reclaimable; it suits **restartable batches, stateless jobs, ephemeral CI runners, and idempotent MQ consumers**. For spot node pools:

- Isolate pools with node labels/taints and configure pay-as-you-go fallback when spot runs out of stock.
- Ensure workloads support retries/checkpointing, PDBs, and graceful termination; spot still incurs **involuntary interruptions** that PDBs cannot block completely.
- Measure **completion cost**, not just hourly rate: cheap jobs that fail and restart repeatedly can cost more.
- Keep critical API baselines on on-demand/subscription per business requirements.

Spot charges are excluded from Savings Plans/RIs and can still incur disk/network/image fees per billing rules. [ECS Spot Instances](https://www.alibabacloud.com/help/en/ecs/spot-instance).

## 17. Calculating Savings and Proving Impact

### 17.1. Never Compute Savings from List Prices

Reliable estimates use the **actual current charge basis**:

```text
Baseline net monthly cost
  = Compute + DB/OSS/storage + network + logging/monitoring
    + commitments/discount effects + support/add-ons

Expected new net monthly cost
  = New compute + possibly changed storage/network/monitoring
    + unused commitments + change/migration overhead

Gross saving = Baseline comparable cost - New comparable cost
Net saving   = Gross saving - amortized migration effort/cost

Cost per 1,000 successful orders
  = Monthly service cost / Monthly successful orders × 1,000
```

Normalize calculations to **identical days, region/currency, and workload**. Across different months, account for seasonality, campaigns, FX/credit/tax shifts, and order-volume changes. If an optimization breaks requests, shrinking **successful orders** inflates unit cost.

### 17.2. Three-Item Example

Assume monthly USD figures below are **hypothetical rates**, not Alibaba Cloud quotes:

| Resource | Cost Before | Action | Cost After | Nominal Saving |
| --- | ---: | --- | ---: | ---: |
| ECS batch workers | USD 900 | Smaller type and schedule | USD 540 | USD 360 |
| RDS MySQL | USD 1,200 | 8→4 vCPU, RAM sufficient, IOPS passes | USD 900 | USD 300 |
| ACK worker nodes | USD 2,400 | Node type + requests + fewer nodes | USD 1,680 | USD 720 |
| **Subtotal (three groups)** | **USD 4,500** | | **USD 3,120** | **USD 1,380** |

Gross saving = `1,380 / 4,500 ≈ 30.7%` across **those three lines**. If migration costs USD 300 once, amortized over 6 months as `USD 50/month`, net monthly savings during the measurement window ≈ **USD 1,330**. Yet if those ECS/ACK nodes sat under an underutilized Savings Plan commitment, **actual cash savings may be lower**. If storage/bandwidth/ALB/OSS/MQ stay flat, never claim "total cloud bill dropped 30.7%" from this table alone.

### 17.3. Cost per Successful Business Outcome

Suppose total `orders-api` cost (including related DB/ACK/ALB/OSS/MQ) is USD 6,000/month across 1,200,000 successful orders:

```text
Before unit cost = 6,000 / 1,200,000 × 1,000 = 5 USD / 1,000 orders

After:
  Monthly service cost = 5,200 USD
  Successful orders    = 1,200,000
  Unit cost            ≈ 4.33 USD / 1,000 orders

If post-change successful orders drop to 900,000:
  Unit cost = 5,200 / 900,000 × 1,000 ≈ 5.78 USD / 1,000 orders
  → Cost per successful order ROSE, even though the bill dropped.
```

That is why **SLOs and business correctness** belong in cost-optimization acceptance criteria.

### 17.4. Realized Savings vs. Projected Savings

Track at least three stages:

1. **Identified:** potential waste quantified, no action taken yet.
2. **Implemented:** instance type/node pool/database changed, metrics pass; invoice cycle not yet closed.
3. **Realized:** post-reconciliation bill demonstrates net savings after discounts/commitments.

Each opportunity needs an **owner, baseline bill reference, projection, change ID, SLO evidence, realized cost, and status**. Never sum multiple overlapping proposals on the same ECS instance to double-count savings.

## 18. FinOps Governance and Cost Alerting

### 18.1. Operating Cadence

| Cadence | Activities | Owner |
| --- | --- | --- |
| Daily | Cost anomaly alerts, autoscaling errors, critical saturation, untagged prod resources | SRE/FinOps |
| Weekly | Top 10 cost drivers, idle nodes, low-usage ECS, over-provisioned DB candidates | Platform/DBA/Cost owner |
| Biweekly or per release | Canary/test rightsizing with rollback, log change evidence | Service team + SRE |
| Monthly | Cost per outcome, realized savings, Savings Plan/RI coverage/utilization, budget variance | FinOps + Finance |
| Quarterly | Review SLOs, growth, instance families, tech migrations/DR, purchase commitments | Architecture board |

### 18.2. Pairing Financial and Engineering Dashboards

Every initiative should display **two axes**:

- **Cost:** Alibaba Cloud Cost Analysis sliced by account, service, region, instance ID, resource group, tag, and billing item; ACK Cost Insights for namespace/workload/pool.
- **Reliability:** ARMS/RDS/DAS/Prometheus showing QPS, p95/p99, 5xx, CPU/RAM/IOPS, HPA, Pending/OOMKilled, DB connections, and queue lag.

For example, when cloud costs jump 30% in a day:

1. Check if it is **actual billed usage, amortization, credit/discount shift, or data lag**.
2. Inspect resource tags/owners and change history.
3. Check HPA/cluster autoscaler: real traffic growth, or did edited requests/limits trigger extra Pods?
4. Check if RDS autoscaling scaled up without scaling back down due to thresholds/cooldowns.
5. Check for unreleased post-migration node pools, test RDS restores, or orphaned EBS/OSS.
6. Verify SLO impact before stopping or downsizing any resource.

Never run automated resource deletion based solely on one day of zero CPU metrics: it could be DR standby, compliance retention, database backup infrastructure, or a peak-reserve machine.

## 19. Practical Case Study: Three Candidates, Only Two Worth Implementing

### 19.1. Current State

An ordering platform on Alibaba Cloud has three optimization targets:

| Proposal | Pre-Change Telemetry | Hidden Risk | Initial Verdict |
| --- | --- | --- | --- |
| **A: ECS batch worker** | 8 vCPU/16 GiB, p95 CPU 9%, peak 22%, p99 RAM 4 GiB; runs 2 hours nightly | Job deadline and disk charges when stopped | **Worth testing:** scheduling/power management or smaller type. |
| **B: RDS MySQL** | 8 vCPU/32 GiB, p95 CPU 18%, memory 29 GiB, SQL p99 80 ms, large buffer pool | Shrinking RAM increases cache misses and disk I/O | **Hold on shrink:** test memory/IOPS, optimize SQL and indexes first. |
| **C: ACK API pool** | 6 nodes, node CPU usage 20%, Pod CPU requests at 72% allocatable, memory requests at 63% | PDBs, zone spread, HPA CPU target, over-requested CPU | **Worth testing:** tune requests, adjust HPA max to load, migrate pool. |

These figures are **illustrative models**, not real benchmarks. Good engineering **never optimizes every resource simultaneously**.

### 19.2. Test Results

**A – ECS batch:** the team moved a pay-as-you-go worker to a smaller CPU/RAM type and ran full synthetic job volume; job deadlines passed, peak CPU hit 68%, peak memory 55%, zero errors. They can also explore **scheduled start/stop** if non-24/7. Check OS, EBS, EIP, and Savings Plan costs that do not drop during stopped hours.

**B – RDS:** staging moved from 8 vCPU/32 GiB to 4 vCPU/16 GiB. SQL p99 jumped from 80 to 210 ms, read IOPS spiked, and API p99 neared its limit. Even with CPU under 60%, cutting RAM starved the buffer pool. Decision: **roll back the database**, open a query/index optimization ticket, and record zero savings.

**C – ACK:** after checking workload memory and HPA CPU behavior, the team lowered CPU requests on selected Pods without over-cutting memory requests, tuned autoscaling, and added right-sized new nodes. Using PDB/topology constraints to drain nodes one by one, monitoring Pending Pods and p99, they removed old nodes. **Cost Insights** showed lower allocated idle cost; final ECS bills must be checked after lag before claiming "realized."

### 19.3. Lessons from the Case Study

- **Smaller specs on paper** ≠ lower invoice.
- **Low CPU** does not rule out **memory/I/O/database bottlenecks**.
- **Inflated requests** force the scheduler to keep extra nodes despite low real CPU.
- **Editing node pool configs** does not automatically resize existing nodes.
- **Post-change SLOs** are a prerequisite for accepting savings.
- **Deciding not to ship** a risky rightsizing change is a valuable engineering outcome.

## 20. Rightsizing Change Management Playbook

### 20.1. One Change at a Time

For clean root-cause attribution, avoid doing these together:

- Downgrading RDS, swapping node pools, shrinking JVM heap, and upgrading frameworks in one release.
- Editing API Pod requests and enabling new HPA/node autoscaling simultaneously without measurement windows.
- Buying long-term Savings Plans sized to pre-rightsizing baselines.
- Turning off logs/APM to cut costs right before benchmarking, blinding observability.

Sequence in **waves**: telemetry & tagging → workload requests → standalone ECS → database canary → ACK pool migration → purchasing commitments. Every wave needs a baseline, acceptance criteria, owner, and rollback path.

### 20.2. Sample Change Ticket

```yaml
change:
  id: CHG-2026-11-29-RS-ORDERS
  type: cost-rightsizing
  environment: staging
  service: orders-api
  region: ap-southeast-1
  resource: ack-nodepool-orders
  baseline:
    nodes: 6
    requestCpuToAllocatableRatio: 0.72
    p99ApiLatencyMs: 420
    monthlyEstimatedComputeUsd: 2400
  proposal:
    action: replace-node-pool-types-and-tune-pod-requests
    targetNodes: 4
    estimatedMonthlyComputeUsd: 1680
  preconditions:
    - baseline-and-peak-data-reviewed
    - target-instance-types-in-stock
    - backup-and-rollback-approved
    - PDB-and-topology-validated
    - cost-commitment-coverage-reviewed
  guardrails:
    api5xxRatioMax: 0.01
    p99ApiLatencyMsMax: 700
    pendingPodDurationSecondsMax: 120
    noOomKilled: true
  approvals: [service-owner, sre, finops]
  status: PROPOSED
```

This is a **synthetic record template**, not an ACK API schema. Never put AccessKeys, tokens, kubeconfigs, DB passwords, or customer PII in change tickets. `targetNodes=4` applies only once load testing and **N+1 headroom** validate it; never treat it as a default target.

### 20.3. Go / No-Go / Rollback Matrix

| Status | Conditions | Action |
| --- | --- | --- |
| **NO-GO pre-change** | Missing peak metrics, no backups, no node-loss headroom, unverified RDS restores | Block production change; resolve blockers and re-review. |
| **GO canary** | Target type in stock, SLO baseline exists, approvals/rollback/on-call ready, staging passed | Change one replica/node first; observe closely. |
| **GO expand** | Canary meets SLO/correctness, no Pending/OOMs, billing projection holds | Roll out in small batches, observing after each batch. |
| **STOP/ROLLBACK** | p99/5xx breaches guardrail, DB auth/lock errors, sustained Pending Pods, HPA thrash, MQ backlog grows | Halt expansion, restore capacity/type/routing per runbook, raise incident. |
| **CLOSE implemented** | Stable across load windows, inventory/owner updated | Wait for official cost data before marking realized savings. |
| **CLOSE realized** | Net bill post-discount/commitment drops, unit cost stays flat/drops, SLOs pass | Update FinOps scorecard and lessons learned. |

### 20.4. Responsibility Matrix

| Activity | Dev/Service | SRE/Platform | DBA | FinOps | Business Owner |
| --- | --- | --- | --- | --- | --- |
| Define SLOs and traffic peaks | **R** | C | C | I | **A** |
| ECS/ACK capacity benchmarks | R | **A/R** | C | C | I |
| RDS/PolarDB changes | C | R | **A/R** | C | I |
| Analyze bills, discounts, commitments | C | C | C | **A/R** | I |
| Go-live and rollback decisions | R | **A/R** | C | C | I |
| Verify savings and business outcomes | R | R | C | **A** | C |

This matrix illustrates team roles; every real initiative needs a single named **Accountable** owner per organization rules. Cutting costs never means letting a FinOps role modify production DBs without DBA expertise and approval.

## 21. Lab Exercises with Measurable Outcomes

All labs should run in **authorized Alibaba Cloud test accounts/namespaces**. Never stop ECS, shrink RDS, drain nodes, or purchase Savings Plans in production without approvals and rollback plans. Check costs/quotas before creating ECS/RDS/ACK; snapshot and clean up lab resources afterward.

### Lab A — Cost Baseline and Cost Allocation

1. In **Expenses and Costs → Cost Analysis**, filter the past 30 days by `service=orders-api`, account/region, ECS, RDS, and ACK-related ECS/ALB/OSS.
2. Build a pre-change cost table by billing item and tags `team`, `environment`, `cost-center`. Note any missing tags.
3. For ACK (if eligible and Cost Insights is enabled), inspect allocated costs by namespace/node pool/Deployment.
4. Distinguish **actual invoice** from **allocated cost model**, estimate shared costs, and record data freshness.
5. Build a baseline dashboard pairing cost with **p95/p99, 5xx, QPS**, not just cost charts.

**Output:** normalized baseline cost table with owners and at least three quantified opportunities.

### Lab B — Analyzing an ECS Instance Before Resizing

1. Pick a pay-as-you-go lab ECS running a Java worker; inspect current instance type, CPU/RAM, disk/network specs, zone, and billing.
2. Generate normal and peak load profiles; record p95 CPU, max RAM, disk IOPS/p99 latency, and batch completion time.
3. Compare two target instance types across vCPU/RAM/I/O/network/quota and **console pricing**; document rationale.
4. Back up/snapshot if lab data is needed, drain/stop workload, and change instance type within a maintenance window.
5. Restart via proper ECS workflow, verify functionality, latency, and deadlines; record if the smaller type slows batches.
6. If the target fails, roll back via the tested spec-change flow; compare rollback overhead against projected savings.

**Output:** PASS/FAIL decision record with before/after benchmarks, not just proof that the ECS type changed.

### Lab C — RDS MySQL: Low CPU Yet High Buffer Pool

1. Deploy a test RDS database with enough synthetic data to distinguish cache hits from cache misses; simulate read-heavy traffic.
2. Collect CloudMonitor/DAS metrics: CPU, memory, active/max connections, IOPS, slow SQL, and p95/p99 query latency.
3. Compare a same-edition target instance with lower CPU/RAM; note buffer pool and IO risks.
4. Execute **change configuration on the test RDS** in a change window with backups; never use production data.
5. Post-change, replay identical workload and compare SQL p99, DB connections, API 5xx, and disk latency.
6. If p99 degrades even below CPU ceiling, identify memory/I/O root causes instead of reflexively adding Pods.

**Output:** proceed/rollback decision, technical root cause, net projected savings, and non-applicability limits.

### Lab D — ACK Pod Requests and Cost Insights

1. For a test Deployment with HPA, record `requests/limits`, actual CPU/memory, current replicas, node allocatable, and Pending Pods.
2. Give an API worker CPU requests far above test usage; inspect scheduler placement and Cost Insights by Pod/namespace.
3. Lower CPU requests **according to measured load profiles**, checking HPA utilization targets—it may scale out.
4. Hold memory requests steady until headroom is proven; monitor OOMs/evictions/working set.
5. Measure node pool utilization, Pod counts, and allocated cost; **do not** claim real savings until nodes shrink.
6. Document when VPA recommendations or KEDA fit better than CPU-based HPA.

**Output:** before/after charts of request-to-usage ratio, HPA decisions, node capacity, and SLOs.

### Lab E — Migrating an ACK Node Pool and Testing Drain

1. Select a test ACK node pool with 2+ nodes, or model the workflow without live mutations if lacking quota.
2. Inspect DaemonSet overhead, `PDB`, taints, node selectors, topology spread, and PV/local storage.
3. Edit the pool to a new instance type in the lab; verify **old nodes retain the old instance type**.
4. Scale out one new node, verify Ready status, and test canary workload scheduling.
5. Drain one old lab node, confirm Deployment Pods become Ready elsewhere and SLOs hold.
6. Remove the old node only once safe; record node overlap costs and potential local data deletion.
7. Cross-check old/new ECS instance IDs and Cost Insights/Cost Analysis after billing delay.

**Output:** node pool migration log with timestamps, rollout checks, and backout strategy.

### Lab F — Savings Plan, Subscription, and Spot Scenarios

1. Using synthetic pricing/bills or console estimates, build a pay-as-you-go baseline for 24/7 plus a 4-hour/day batch.
2. Model three scenarios: PAYG downsizing, Savings Plan for baseline, and Spot for retryable batches.
3. Compare **cash cost** including discount coverage and unused commitment; never double-count savings.
4. Simulate a 40% traffic drop: which option stops paying off due to hourly commitments?
5. Simulate Spot preemption: what checkpoint/idempotency and fallback does the job need, and how does completion cost change?
6. Write a financial decision with reliability guardrails and review dates.

**Output:** scenario comparison table and recommendation stating explicit assumptions rather than guaranteed prices.

### Lab G — Dashboards and Savings Verification Game Day

1. Configure alerts for p99 latency, 5xx, OOM, Pod Pending, unschedulable nodes, RDS connections, disk IOPS, and MQ backlog.
2. In test, simulate peak traffic alongside a single-node failure post-rightsizing.
3. Verify the node scaler provisions capacity within SLO bounds, HPA doesn't thrash, and RDS doesn't exhaust connections.
4. Halt the test if guardrails breach; execute rollback per change record.
5. After the observation window, compare **cost per successful order** before/after under identical synthetic load.
6. Write a post-change review: projected, implemented, and realized savings (once bills settle), plus risks/owner.

**Output:** data-backed Game Day PASS/FAIL report and follow-up actions, not just screenshots of Ready Pods.

### Acceptance Checklist

- [ ] Baseline bills, resource inventory, tags/owners, and full-cycle metrics collected.
- [ ] SLOs/guardrails defined for p95/p99, 5xx, business correctness, failure domains, and RPO/RTO.
- [ ] ECS not downsized on average CPU alone; memory, IOPS, PPS, network, credits, JVM, and instance family checked.
- [ ] Differences between ECS PAYG/subscription resizing, stop/restart needs, and rollback/stock risks understood.
- [ ] RDS/PolarDB candidates evaluated on SQL, buffer pool, locks, connections, storage, edition/HA, and billing.
- [ ] DAS autoscaling recognized as not enabled by default on all RDS/PolarDB instances.
- [ ] ACK distinguishes capacity/allocatable/requests/limits/actual use with per-node/pool analysis.
- [ ] Understood that editing node pools applies mainly to **new nodes**; practiced canary/drain/migrate/remove.
- [ ] PDBs/topology/node capacity and N+1 headroom verified under fault scenarios.
- [ ] HPA/VPA/KEDA/node autoscaling configured conflict-free, watching Pending/OOM/throttling.
- [ ] Savings Plans/RIs/Spot evaluated on eligibility, commitment, utilization, and outage risk.
- [ ] "Savings" marked realized only after appearing on reconciled bills.
- [ ] Change approvals, rollbacks, on-call, audit logs, and post-change reviews in place.
- [ ] Labs run solely on authorized resources and temporary resources cleaned up.

## 22. Self-Check Questions

1. How does rightsizing differ from autoscaling and resource cleanup?
2. Why might an ECS instance with 15% average CPU still be unsuitable for a smaller instance type?
3. Beyond vCPU/RAM, which limits must be compared when picking a smaller ECS instance?
4. Why does changing a pay-as-you-go ECS instance type usually require stop/start, and which stop mode should be used?
5. Can a subscription ECS always be downgraded immediately with a full refund?
6. An RDS shows 12% p95 CPU, 90% RAM used, and rising peak IOPS. Is shrinking vCPU/RAM justified yet?
7. How does shrinking the RDS/PolarDB buffer pool impact disk I/O and query p99?
8. When an RDS spec change finishes with the same instance ID/endpoint, must the application still handle reconnects?
9. Why shouldn't an RDS be downgraded from HA Edition to Basic Edition based solely on price difference?
10. Does DAS automatic performance scaling work identically across every engine/edition/region?
11. When a PolarDB cluster has multiple read replicas, how do you verify which replicas actually receive read traffic?
12. Why can a Pod using 100m CPU yet requesting 2 cores force the autoscaler to keep extra ECS nodes?
13. Does 8 vCPU node capacity mean Pods get a full 8 vCPU allocatable?
14. If CPU requests drop from 1000m to 500m while actual usage stays 500m, how does an HPA with a 65% target react?
15. Why does editing a node pool's instance type not automatically reduce bills for existing nodes?
16. What does `kubectl drain --delete-emptydir-data` do, and why must data be checked first?
17. How can a PDB with `minAvailable` equal to replica count block node pool scale-in?
18. How can shrinking nodes to 90% utilization cause SLO failures during a zone/node outage?
19. Does a Savings Plan guarantee stock/capacity in a zone? Does it cover Spot?
20. Why might a team cut ECS specs by 30% yet see no invoice drop when hourly commitments remain?
21. How does ACK Cost Insights allocation differ from the actual invoice?
22. Which evidence proves savings are **realized** rather than merely **estimated**?
23. If bills drop while successful orders also drop, which unit economics metric exposes the failure?
24. When a node pool has low-CPU nodes yet Pending Pods, which non-CPU limits should you check?
25. Why is SQL/index optimization sometimes a better first step than shrinking RDS specs?

## 23. References

The sources below are official Alibaba Cloud/Kubernetes documentation and must be re-verified by **edition, region, billing status, and product version** at implementation time:

1. [Alibaba Cloud Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — cost tables, dimensions, update lag, and forecasts.
2. [Alibaba Cloud Expenses and Costs — Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — activating tags for cost analysis and allocation.
3. [Alibaba Cloud Resource Management — Use Tags to Allocate Costs](https://www.alibabacloud.com/help/en/resource-management/tag/use-cases/use-tags-to-allocate-costs) — resource owners and tag propagation timing.
4. [Alibaba Cloud ECS — Instance Configuration Changes](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-configuration-changes) — vCPU/RAM change limits and runtime impact.
5. [Alibaba Cloud ECS — Change PAYG Instance Type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance) — stop/start, Standard Mode, and preconditions.
6. [Alibaba Cloud ECS — Change Subscription Instance Type](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-types-of-subscription-instances) — upgrades/downgrades, restarts, pricing, and refunds.
7. [Alibaba Cloud ECS — Restart an Instance](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances) — restart impact and applying new specs.
8. [Alibaba Cloud ECS — ECS Limits and Quotas](https://www.alibabacloud.com/help/en/ecs/user-guide/limitations) — quotas by family/region/billing method.
9. [Alibaba Cloud RDS MySQL — Change Configurations](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/change-the-specifications-of-an-apsaradb-rds-for-mysql-instance) — type, storage, switchover, and endpoints.
10. [Alibaba Cloud RDS — How to Scale](https://www.alibabacloud.com/help/en/rds/support/how-do-i-scale-an-apsaradb-rds-instance) — manual vs. automatic scaling.
11. [Alibaba Cloud DAS — Automatic Performance Scaling](https://www.alibabacloud.com/help/en/das/user-guide/automatic-performance-scaling) — engine/edition eligibility, scale-in/out.
12. [Alibaba Cloud PolarDB — Auto Scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/automatic-configuration-changes-auto-scaling) — version limitations and scale-down.
13. [Alibaba Cloud PolarDB — DAS Auto Scaling](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/user-guide/configure-the-auto-scaling-feature-of-das) — node behavior/scale-in constraints.
14. [Alibaba Cloud PolarDB — Change Configuration Pricing](https://www.alibabacloud.com/help/en/polardb/polardb-for-mysql/change-configuration) — billing during spec/node changes.
15. [Alibaba Cloud ACK — Cluster Cost Optimization](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cluster-cost-optimization-recommendations) — scaling, workload placement, and cost hygiene.
16. [Alibaba Cloud ACK — Enable Cost Insights](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/enable-cost-insights) — prerequisites and cost allocation.
17. [Alibaba Cloud ACK — Cost Insights Dashboards](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/work-with-cost-analysis) — namespace/node pool/workload estimates.
18. [Alibaba Cloud ACK — Cost Estimation Models](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/cost-allocation-model-overview) — CPU/memory request allocation.
19. [Alibaba Cloud ACK — Manage Node Pools](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-a-node-pool) — type edits apply to new nodes.
20. [Alibaba Cloud ACK — Change Worker Node Instance Type](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/upgrade-the-configurations-of-a-worker-node) — drain/stop/start and migrating workers.
21. [Alibaba Cloud ACK — Manual Node Pool Scaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool) — scale-in, release, and local disk risk.
22. [Alibaba Cloud ACK — Auto Scaling Overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) — workload vs. node scaling options.
23. [Alibaba Cloud ACK — Node Auto Scaling FAQ](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/faq-about-node-auto-scaling) — allocatable, unschedulable Pods, and scaling blockers.
24. [Alibaba Cloud ECS — Savings Plans](https://www.alibabacloud.com/help/en/ecs/savings-plans) — hourly commitment, eligibility, and capacity.
25. [Alibaba Cloud ECS — Cost Optimization FAQ](https://www.alibabacloud.com/help/en/ecs/cost-optimization-faqs) — Reserved Instances, Savings Plans, coverage, and discounts.
26. [Alibaba Cloud ECS — Spot Instance Billing](https://www.alibabacloud.com/help/en/ecs/spot-instance) — interruption, pricing, and billing limitations.
27. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — requests/limits, CPU throttling, and memory behavior.
28. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — CPU utilization/requests and stabilization.
29. [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/) — drain, PDBs, voluntary/involuntary disruptions.
