# Pay-as-you-go, Subscription, and Commitment Models

A Spring Boot application running continuously on **Alibaba Cloud Elastic Compute Service (ECS)** can save costs by choosing a **subscription** or purchasing a **Savings Plan**, whereas making the same choice for a test environment that only runs a few hours a day may cause an organization to pay for unused resources. Conversely, moving all 24/7 instances to **pay-as-you-go** without evaluating steady utilization can result in unnecessarily high bills. Costs do not lie solely in CPU: the system also pays for disks, snapshots, RDS, OSS storage/requests/traffic, EIP/NAT, load balancers, ACK, logs, data transfer, and many other services.

This lesson belongs to the **Cost Management** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Within the module scope, learners need to design and operate applications on Alibaba Cloud from accounts/RAM, VPC, ECS, OSS, and RDS to containers/serverless and events, while ensuring security, scalability, monitoring, and cost control. This topic explains how to choose **pay-as-you-go (PAYG)**, **subscription (upfront term purchase)**, and **commitment/deduction models** such as **Savings Plans, Reserved Instances, and resource plans**, along with quantitative calculations, billing and operational risks, and examples for Java/Spring Boot on ECS/ACK.

**Principle:** A discount mechanism only has value when it matches the **right product, right cost type, right Region/matching rules, and full utilization of committed capacity**. Do not treat any advertised discount percentage, hourly USD rate, or "prepaid" option as the effective price for a real account. Prices, quotas, billing-method conversion rules, and refund terms can vary by Region, edition, contract, and purchase time; always verify via the Pricing Calculator, purchase page, and actual bills.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish a **billable item** (what is charged) from a **billing method** (how you pay) and a **discount/commitment plan** (deduction mechanism).
2. Explain PAYG, subscription, Spot, ECS Savings Plans, Reserved Instances (RIs), OSS resource plans, SCU, and data transfer plans.
3. Clearly state the difference between a **spend commitment** and a **resource capacity reservation**; identify their benefits, limits, and flexibility.
4. Read ECS/ACK/RDS/OSS bills and detect charges that still occur outside the scope of a subscription or discount plan.
5. Calculate cost by usage hours, break-even point, coverage ratio, commitment utilization ratio, overage spend, and waste.
6. Select the appropriate model for 24/7 Java systems, fluctuating workloads, dev/test environments, interruptible batch jobs, and stored data.
7. Understand the consequences of stopping ECS in standard mode versus **economical mode**, and the risks of releasing ECS/RDS instances that hold data.
8. Design a portfolio of **baseline PAYG + appropriate commitment + PAYG/Spot burst**, without overcommitting.
9. Configure **cost allocation tags, budget alerts, Cost Analysis, chargeback/showback**, and guardrails for CI/IaC.
10. Write a proposal to purchase/change a billing method with a verification plan, renewal conditions, and an exit plan.

## 2. Distinguishing Three Layers: Resources, Methods, and Deductions

~~~mermaid
flowchart TD
    APP["Java Application / ACK"] --> RES["Resources: ECS, RDS, OSS, ALB, NAT, Disk, SLS"]
    RES --> ITEM["Billable items: compute, GiB-month, requests, traffic, CU/LCU"]
    ITEM --> METHOD["Billing methods: PAYG, Subscription, Spot, Serverless"]
    METHOD --> DISCOUNT["Deduction instruments: Savings Plan, RI, Resource Plan, SCU"]
    DISCOUNT --> BILL["Bill by billing account, Region, product, item"]
    BILL --> REVIEW["Budget / Cost Analysis / Allocation / Optimization"]
~~~

The three layers serve independent roles:

- **Billable item:** ECS vCPU/RAM, disk capacity, snapshot GiB, EIP public bandwidth/traffic, OSS storage/request/outbound transfer, RDS compute+storage, NAT CU, ALB LCU, etc.
- **Billing method:** paying upfront for a term (subscription), paying based on consumption (PAYG), Spot with fluctuating prices, or Serverless metered by consumed capacity units.
- **Discount/commitment instrument:** tools that discount or offset **specific eligible billable items**, such as a Savings Plan for eligible ECS/ECI PAYG, an RI for matching compute, or a resource plan for OSS storage/traffic.

An ECS subscription does not mean every product attached to that ECS instance is prepaid. A savings plan is not a new virtual machine; purchasing one without eligible PAYG compute still incurs a financial obligation.

## 3. Quick Comparison Table of Models

| Model | How You Pay | Resource Guaranteed? | Best Suited For | Typical Risks |
|---|---|---|---|---|
| **ECS pay-as-you-go** | Postpaid by usage duration/metered units | Does not automatically reserve long-term capacity | Dev/test, burst, autoscaling, product trials | Forgetting to release/stop in the right mode incurs charges |
| **ECS subscription** | Prepaid for a selected monthly/annual term | Instance resources purchased for the lease term, per product terms | Continuously running apps with relatively stable scale | Still paid when idle; renewal/expiry risks |
| **Spot instance** | Postpaid at market price; reclaimable | No continuity guarantee | Batch, stateless workers, retryable queues | Preemption, loss of local progress |
| **Savings Plan** | Hourly spend commitment for 1/3 years, discounting eligible PAYG | **Does not** reserve instances/capacity | Multiple stable PAYG ECS/ECI workloads changing types/Regions | Paying the full commitment when usage falls short |
| **Reserved Instance (RI)** | Purchasing discount rights for PAYG compute over a term | **Zonal RI includes reservation; regional RI does not** | Need stable pricing or zonal capacity | Matching mismatch, unused commitment |
| **Resource Plan/SCU** | Prepaid usage quota/units | Does not provision a bucket/disk | OSS storage/traffic, eligible ECS storage items | Wrong storage class/Region/item type, unused/expired quota |
| **RDS serverless** | By RCU/capacity and actual billable items | Auto-scales within service limits | DBs with uneven demand | Compute and storage billed differently; scale/performance limits |

According to Alibaba Cloud's **Expenses and Costs** documentation, the general classification consists of two families—PAYG and subscription/prepaid—where Savings Plans and resource plans are commitment variants. In engineering governance, each type should be named separately because **resource logic and upfront payment terms differ significantly**.

## 4. PAYG: Flexible, but You Must Know Which Resources Keep Charging

### 4.1. ECS PAYG Is Billed by Time

For **ECS instance compute**, 2026 documentation describes billing by the second and settling bills hourly. Even if an instance only runs for 30 minutes within an hour, compute charges apply for the actual billable duration; do not assume all other products share the same unit or minimum billing period.

Example using a **hypothetical** unit price of USD 0.12/hour for ECS compute:

\[
C_{\mathrm{compute}} =
H_{\mathrm{billable}}\times 0.12
\]

- Running 100 hours: USD 12 for **compute**.
- Running 730 hours: USD 87.60 for **compute**.
- Disks, snapshots, EIP, bandwidth, OS images/licenses, and related services may be billed separately.

730 hours is an approximate monthly assumption and does not represent every month exactly: PAYG bills by actual elapsed time and periods, whereas subscription follows the **calendar month/year** per the subscription terms.

### 4.2. Standard Stop Does Not Mean Stopping Compute Charges

For ECS PAYG:

| State | Compute vCPU/RAM | Disk/snapshot | EIP/other | Risk |
|---|---|---|---|---|
| `Running` | Billed | Billed | Per billing item | Using resources |
| `Stopped - standard` | **Still billed** because compute is retained | Billed | Per item | Misconception that "stop = free" |
| `Stopped - economical` | Compute charges stop if eligible | **Still billed** | EIP/snapshots etc. may still incur charges | Restart may lack capacity; system-assigned public IP changes |
| `Released` | No compute charge for deleted instance | Disk/data depends on retention/detach; existing snapshots still billed | EIP/NAT/etc. not necessarily auto-deleted | **Data and configuration loss** if deleted mistakenly |

Economical mode for ECS PAYG applies to **VPCs and supported instances without local disks/persistent memory**. It releases compute capacity, may release system-assigned public IPs, drops accumulated CPU credits on burstable instances, and **does not guarantee the instance can restart if the Zone runs out of capacity**.

Therefore:
- Dev/test can be scheduled to run 09:00–18:00 using Operation Orchestration Service (OOS) when the business accepts the risk.
- Do not casually use economical mode for a database node or critical API requiring instant restart.
- If the application needs a stable public IP, evaluate EIP/DNS/ALB and their costs.
- Do not "release to save money" without restore-tested snapshots/backups and owner approval.

### 4.3. PAYG Outside ECS

RDS PAYG bills according to instance/compute/storage resources and corresponding cycles; an existing RDS instance does not become free just because the Java app stops calling the DB. OSS PAYG bills storage, requests, public outbound traffic, and value-added services; a bucket with zero requests can still incur **storage fees**. NAT Gateway, ALB, EIP, cloud disks, snapshots, and ARMS/SLS all have their own billable items.

**PAYG is the flexibility to create and release resources, not a promise that you only pay when the application receives requests.**

## 5. Subscription: Paying Upfront for a Lower Unit Cost

**Subscription** is a term-based purchase—typically one or more months/years—paid upfront before use according to the product and Region pricing/discounts. For ECS, a subscription may cover the instance type, image, system/data disks, and bandwidth depending on the selected options. For RDS, subscription is an option alongside PAYG and serverless.

### 5.1. When Subscription Makes Sense

- A Java API or website running **24/7** with no plans to decommission during the lease term.
- Relatively stable vCPU/RAM demand, with measured p95 CPU, memory, concurrency, and load tests.
- Predictable budget and upfront capital, with low risk of changing Region/instance type.
- The project has a clear owner and renewal/exit plan.
- For HA, each AZ/instance must have its lifecycle accounted for, not just a single server.

### 5.2. Subscription Does Not Cover the Entire Bill

An ECS subscription can still generate PAYG charges for:

- **Pay-by-traffic** public bandwidth or EIP under EIP's billing rules.
- Separately created NAT Gateway, SLB/ALB, and networking resources.
- ESSD AutoPL provisioned performance/burst, if configured as PAYG.
- Manual/automatic snapshots and custom images.
- Additionally attached pay-as-you-go data disks.
- Extra CPU credits for burstable instances in unlimited mode.
- RDS, OSS, SLS, ARMS, WAF, and services external to ECS.

Similarly, prepaying for an RDS instance does not automatically waive over-quota backups, inter-Region traffic, OSS snapshots, or all I/O add-ons. **The bill must be broken down by billable item**, not stopped at the instance-level price.

### 5.3. Expiration, Auto-Renew, and Refunds

A subscription has an **expiration date**: resource suspension/release and recovery upon expiration depend on the product. For ECS, documentation states an instance may be stopped upon expiration and then reclaimed after an unrenewed grace/handling period. Do not assume "expired instances keep running for free." Check:

1. Billing is based on **calendar months**, not a default 30 days.
2. Is auto-renew enabled, and does the account have sufficient balance/valid payment method?
3. Does the expiration date fall near a business peak, holiday, or DR window?
4. If a downgrade or unsubscription is needed, is a refund available under product policy, and are there fees?
5. When converting to PAYG, which resources convert along with it and which retain their old billing?
6. Upon expiration/non-renewal, what are the **data recovery capabilities** and storage retention rules?

**Prepayment is not a 100% refundable deposit if you stop using it early.** Every long-term subscription proposal needs explicit terms and termination scenarios.

## 6. Spot Instance: Steep Discounts by Accepting Capacity Loss

**Spot** is a type of ECS PAYG that uses spare capacity; its price fluctuates with supply and demand, and Alibaba Cloud can **reclaim** it when capacity runs out or the market price exceeds your bid. Discounts can be substantial (documentation mentions up to 90% off PAYG), but **you must never use that maximum percentage for guaranteed budgeting**.

| Suitable | Should Not Be Used Alone |
|---|---|
| Batch thumbnail generation, OSS file transfers, ETL with checkpoints | Primary RDS/DB holding unique data |
| Ephemeral CI build runners, retryable container image builds | A single Java API that cannot lose sessions |
| RocketMQ/Kafka-like queue workers with idempotency and retries | Financial jobs that cannot checkpoint |
| Stateless ACK node pools with an On-Demand baseline | Control plane or critical services lacking fallback |
| Parallel map/reduce, batch inference without strict SLA | Workloads requiring guaranteed capacity |

Spot requires **interruption handling**: drain, preStop, checkpointing, timely job queue acknowledgments, idempotency, and saving outputs to OSS/RDS rather than local disks. In ACK, autoscaling needs a PAYG baseline node pool so capacity does not drop to zero if Spot instances are reclaimed simultaneously.

**Spot is not covered by ECS Savings Plans or RIs** under current billing documentation. Do not promise double savings from two discounts on the same Spot compute.

## 7. Savings Plan: Hourly Spend Commitment, Not an ECS Reservation

According to Alibaba Cloud ECS Savings Plans documentation (updated 30/10/2026), a **Savings Plan** applies discounts to **eligible ECS/ECI pay-as-you-go usage, excluding Spot**, in exchange for an **hourly spend commitment in USD/hour** for **1 or 3 years**. Buyers may have all-upfront, partial-upfront, or no-upfront options depending on the product/account. The commitment continues to incur charges during the term even when no ECS/ECI instances are running.

**Key points:**
- A Savings Plan **does not provision VMs** or reserve capacity in a Zone.
- PAYG instances are still created, resized, released, or autoscaled as usual.
- Each hour, the plan offsets **discounted eligible spend** up to the hourly commitment; usage above the commitment is billed at PAYG or other valid discount rates.
- If usage is lower than the commitment, you still pay the **full hourly commitment**; the unused portion of that hour does not become a "credit" rolled over to the next hour.
- Matching rules apply for Region, instance family, OS, charge type, and deduction priority; check the **Eligible items / Offset Rules** section before purchasing.

### 7.1. Two Types of Savings Plans

| Type | Flexibility | When to Choose |
|---|---|---|
| **ECS Compute Savings Plan** | Tied to an **instance family and Region** per product terms; typically offers a better discount | Stable baseline within the same family/Region |
| **General-purpose Savings Plan** | **Broader** scope across Regions/families/OSs per eligible list | Workloads changing instance families, expanding across Regions, shifting capacity |

Do not interpret "general-purpose" as discounting every Alibaba Cloud service. ECS savings plan documentation primarily specifies **ECS and ECI PAYG** and lists specific supported billable items; **RDS, OSS, NAT, and ALB** are not automatically offset by an ECS Savings Plan.

### 7.2. Upfront Payment Differs from Committed Spend

- **Hourly spend commitment** is the amount the plan must spend each hour until the end of the term.
- **Payment option** determines how much is paid upfront versus periodically.
- **Actual usage coverage** is the total eligible charges offset by the plan.
- **Uncovered usage** continues to be billed at PAYG or supported discounts.
- **Unused commitment** is opportunity cost/waste if purchased above the baseline.

If you choose a 3-year term solely for a higher effective discount rate while the workload might end in 6 months, the waste risk can exceed the discount savings.

### 7.3. A Savings Plan Does Not Solve Availability

When an Alibaba Cloud AZ runs out of capacity, a Savings Plan can still keep charging its commitment even though you cannot launch matching instances. **Capacity reservation** is a separate problem requiring subscription/Capacity Reservation/Zonal RI per product rules—do not buy a Savings Plan alone to guarantee runtime capacity for critical workloads.

## 8. Reserved Instance (RI): PAYG Compute Discounts by Matching Rules

A **Reserved Instance** in the ECS ecosystem is a **billing discount mechanism for matching PAYG instances**, not an actual ECS instance. RIs have a term and all-upfront/partial-upfront/no-upfront payment options as supported; RI charges still apply even without matching instances.

| Criterion | **Regional RI** | **Zonal RI** |
|---|---|---|
| Scope | By Region, with Zone and instance size flexibility within the matching family | By Region + specific **Availability Zone + instance type** |
| Capacity reservation | **No** | **Yes**, per product description |
| PAYG bill discount | Yes, when matched | Yes, when matched |
| Workload changes | More flexible within Region/family | Narrower, mismatch risk |
| Best for | Stable workloads by family that shift AZs | Critical workloads needing guaranteed capacity in one AZ |

Alibaba Cloud recommends in 2026 documentation **considering Savings Plans before RIs** due to flexibility. However, **Zonal RIs** still make sense when capacity reservation is required. Check specific ECS/Zone eligibility, normalization ratio matching, and rights; RIs do not offset Spot and typically apply primarily to **compute**, not discounting all disks/networking.

### 8.1. RIs Are Not Free If Unused

An organization that buys an RI in Region A and later moves its Java service to Region B does not automatically carry Regional A RI benefits over. If an instance family change breaks matching, new PAYG costs rise while the old RI keeps billing. Before any compute refactor/migration, check the **RI utilization/coverage** table.

### 8.2. Difference Between RI and Capacity Reservation

A **capacity reservation** reserves the ability to provision resources under supported models; a **Savings Plan** only commits spend and discounts bills. A **Zonal RI** combines some discount attributes with capacity reservation. Do not equate this with "prepaying PAYG means Alibaba must guarantee GPU availability in any Region."

## 9. Resource Plans, SCUs, and Data Transfer Plans

Not everything should be bought per instance/month. A **Resource plan** prepays for the **deduction rights of consumed volume** on a billable item, such as OSS storage by class or Internet outbound traffic.

### 9.1. OSS Resource Plans

Per the 2026 OSS Billing Overview, OSS defaults to **PAYG**, and resource plans can be purchased for common billable items:

| Plan Type | Can Offset | Does Not Automatically Offset |
|---|---|---|
| OSS Standard LRS storage plan | Eligible **Standard LRS** storage capacity | ZRS/IA/Archive or requests/public outbound unless matched by the plan |
| OSS Standard ZRS storage plan | Eligible **Standard ZRS** storage capacity | LRS if redundancy type differs |
| Outbound Internet data transfer plan | Eligible public Internet outbound traffic | OSS cross-region replication traffic and unsupported origin traffic |
| Some class-specific plans | IA/Archive/Cold Archive per specific rules | Does not automatically apply across all storage classes |
| Storage Capacity Unit (SCU) | SCU-supported storage capacity items, potentially across services | Requests/traffic or out-of-scope items |

An OSS bucket does not become a "subscription bucket" just because a plan is purchased. The bucket still exists and generates usage; the billing system **prioritizes deducting matching plan quota**, with excess usage billed at PAYG; after the plan expires, billing typically reverts to PAYG.

### 9.2. Plan Mismatches Cause Real Waste

Examples:
- Bucket actually uses Standard **ZRS** while a Standard **LRS** plan was purchased: the plan does not offset ZRS.
- Workload generates 5 million requests while only a storage plan was purchased: request fees remain PAYG.
- Copying OSS across Regions: **cross-region replication traffic** is not automatically discounted by an outbound Internet plan.
- Buying a huge quota just for one Black Friday month: remaining months may go underutilized.

Before purchasing, inspect **Region, redundancy type, storage class, billing item, term, quota refresh frequency**, and how deductions appear on the billing statement. Do not assume one plan covers multiple item types unless documentation states so.

### 9.3. Storage Quota Example

Suppose a storage plan provides **500 GiB-month equivalent** per published cycle, and eligible usage during the month equals **300 GiB-month**:

- 300 is offset per the plan's mechanism.
- 200 GiB-month equivalent goes **unused** during that period (per the plan's measurement).
- The plan was already purchased; unused quota is **not refunded by default** without applicable terms.

If usage the following month equals 600 GiB-month:
- 500 is offset if full quota is available for that cycle.
- The remaining 100 is **PAYG**, plus all requests/traffic and out-of-scope services.

**Note:** Storage plans vary in deduction units/cycles by class—some deduct hourly by GiB, while others have a total package quota. Illustrating with GiB-month is only an estimation tool; always convert according to the **plan's actual deduction rules** before ordering.

### 9.4. Data Transfer Plans and SCUs

- **Data Transfer Plans** for networking services have specific scopes and terms; do not infer from the general name that they reduce all cross-region, NAT CU, or CDN fees.
- **Storage Capacity Unit (SCU)** is a deduction unit for storage costs in a supported list. Check exact cloud disk types, snapshots, NAS, OSS, and conversion factors; do not treat an SCU as a disk itself.
- Each plan/SCU may have deduction priority over other discount plans. If multiple deduction instruments apply to the same item, check the **official priority order** rather than adding discount percentages independently.

## 10. Deduction Order and Avoiding Illusionary "Discount Stacking"

According to Alibaba Cloud's 2026 **Eligible resources and deduction rules of savings plans** page, the general priority order for eligible compute/storage items may be:

1. **Reserved Instances and Storage Capacity Units** (for corresponding items).
2. **ECS Compute Savings Plans**.
3. **General-purpose Savings Plans**.
4. **Coupons**.

Additional rules apply across multiple savings plans (expiration date/purchase time), product items, and billing cycles. Once one plan offsets a valid charge, another plan does not necessarily apply an extra percentage discount on **that exact same charge**. Changes to offset rules can affect bills currently being processed.

For example, the pitch "30% off from RI, 20% off from Savings Plan, 10% off from coupon equals 60% total discount" is **invalid** without understanding target items, priority order, and the base prices used for deduction.

### 10.1. How to Investigate an Undiscounted Charge

- Which **product/billable item** does the charge belong to?
- Is it eligible ECS/ECI PAYG compute, or is it Subscription/Spot?
- Do the **Region, family, OS, charge type**, and billing account match?
- Was the RI/SCU already exhausted earlier?
- Has the Savings Plan reached its hourly commitment?
- Is each plan active with the right payment/term/offset settings?
- Did the charge occur **before purchase** or outside the effective period?
- Is there an accounting delay where it has not appeared in Cost Analysis yet, though it is in bill details?

Conclude using bill line items and the plan usage report, not just daily total payments.

## 11. Cost Decisions Based on the Demand Curve Over Time

~~~mermaid
flowchart TD
    W["Measure workload for at least one representative cycle"] --> SEG["Separate baseline / peaks / batch / stateful"]
    SEG --> C1{"Runs continuously with few config changes?"}
    C1 -->|"Yes"| SUB["Compare Subscription vs Savings Plan/RI vs PAYG"]
    C1 -->|"No"| PAYG["PAYG / Serverless / scheduled shutdown"]
    SEG --> BATCH{"Can tolerate interruption/checkpoint?"}
    BATCH -->|"Yes"| SPOT["Spot for burst/batch portion, with fallback"]
    BATCH -->|"No"| GUAR["PAYG baseline / capacity protection"]
    SEG --> STORAGE["OSS/Disk/Traffic usage by billing item"]
    STORAGE --> PACK["Resource plan/SCU when matching and fully utilized"]
    SUB --> FIN["Calculate break-even, cash flow, commitment risk"]
    PAYG --> FIN
    SPOT --> FIN
    PACK --> FIN
    FIN --> BUY{"Owner + Finance + SRE approval"}
    BUY --> MON["Monitor utilization/coverage/cost anomalies"]
~~~

An application's load curve can be segmented into:

- **Baseline:** 2 ECS API instances running 24/7 to maintain SLA.
- **Business-hour traffic:** 3 ECS workers running 8 hours × 22 days.
- **Peak:** autoscaling up to 10 additional Pods/ECS instances for a few hours.
- **Batch:** 30 workers running 2 hours/day with retry/checkpointing.
- **Stateful:** RDS MySQL/Redis/OSS that cannot be stopped arbitrarily.
- **Managed fees:** ACK cluster, ALB LCU, NAT CU, SLS ingest/requests, and traffic.

A **hybrid strategy** usually outperforms applying a single model across the whole account: baseline covered by an appropriate commitment, autoscale kept on PAYG, Spot for interruptible workloads, and resource plans for storage/traffic matching real demand.

## 12. Total Cost of Ownership (TCO) Model for a Java Application

The cost of "one ECS/month" is not the operating cost of a Spring Boot system with HA and observability. Qualitative model:

\[
C_{\mathrm{system}} =
C_{\mathrm{compute}} + C_{\mathrm{storage}} +
C_{\mathrm{database}} + C_{\mathrm{network}} +
C_{\mathrm{managed}} + C_{\mathrm{security}} +
C_{\mathrm{observability}} + C_{\mathrm{backup}} +
C_{\mathrm{operational}}
\]

Where:
- Compute includes ECS instances/ECI/ACS under their respective billing methods.
- Storage includes ECS disks, OSS objects/versions, NAS, snapshots, and backups.
- Database includes RDS instance class, storage, proxy, read replicas, and backup/IO extras.
- Network includes EIP outbound, NAT, ALB/CLB/NLB, cross-region traffic, and gateways.
- Managed includes ACK Pro cluster fees, API gateways/queues/serverless, and certificate services if used.
- Observability includes SLS log ingest/storage/query, ARMS/Prometheus tracing, and CloudMonitor add-ons.
- Security includes WAF/Cloud Firewall/KMS/Secrets Manager/Security Center by edition.
- Operational includes team time, incident/DR drills, migration, and cost of downtime.

Not every category applies in every architecture; **list the services actually used and select official unit prices by Region**. Cutting compute costs by 30% might only reduce the total system bill by 10% if networking/DB dominate the invoice.

### 12.1. Cost Model by Billable Item

| Service | Units to Extract from Bill | Scales With | Discount Plans to Evaluate |
|---|---|---|---|
| ECS API | vCPU/RAM instance-hours, image/disk | Node count × duration | Subscription/Savings Plan/RI/Spot |
| ACK Pro | Cluster-hours + ECS/ECI/ACS node charges | Cluster count and node/pod-hours | Cluster management resource package if supported; compute plans separately |
| RDS | Instance/RCU-hour, storage GiB, backup/IO | DB load, replica count, storage | Subscription/PAYG/serverless by engine |
| OSS | GiB-duration, requests, outbound GiB, class | Capacity, objects, traffic | Storage/traffic plans, SCU per scope |
| ALB/NAT/EIP | LCU/CU/instance-hours, bandwidth/traffic | Requests/connections/bytes | Per separate billing; do not blindly apply ECS Savings Plan |
| SLS/ARMS | Ingest, storage, query/trace, agents | Log volume, sampling, retention | Per separate pricing/edition |
| Backup | Snapshot/backup GiB, cross-region transfer | Retention and data churn | Storage plans when matching exact product/item |

## 13. Calculating Subscription vs. PAYG Break-Even

Assume the exact same ECS configuration, **compute only**, with PAYG price \(p\) USD/hour and equivalent subscription \(S\) USD/month. If PAYG compute is only billed for \(H\) actual hours via **valid release/scheduling/economical mode**:

\[
C_{\mathrm{PAYG}}=p\times H
\qquad
C_{\mathrm{subscription}}=S
\]

Theoretical break-even point:

\[
H_{\mathrm{break-even}}=\frac{S}{p}
\]

### 13.1. Purely Hypothetical Numerical Example

Assume:
- ECS PAYG compute: **USD 0.12/hour**.
- Equivalent ECS subscription compute: **USD 58/month**.
- Comparison month assumes **730 hours**.
- Excludes disks, EIP, paid images, VAT, special pricing, refunds, or spec-change fees in both figures.

\[
H_{\mathrm{break-even}}=\frac{58}{0.12}\approx483.33\ \text{hours/month}
\]

Break-even utilization ratio \(483.33/730\approx66.2\%\).

| Usage Pattern | Billed PAYG Hours | PAYG Compute (USD) | Subscription Compute (USD) | Cheaper Option in Example |
|---|---:|---:|---:|---|
| Always-on app | 730 | 87.60 | 58.00 | Subscription |
| Worker only 22 days × 8 hours | 176 | 21.12 | 58.00 | PAYG if compute billing validly stops |
| Temporary task 300 hours | 300 | 36.00 | 58.00 | PAYG |
| Near break-even | 483.33 | ≈58.00 | 58.00 | Depends on terms and risk |
| Peak 600 hours | 600 | 72.00 | 58.00 | Subscription for compute alone |

**Do not misapply the formula:** if the worker is `Running` for 176 hours but stays **`Stopped - standard`** for the remaining 554 hours, ECS PAYG can still bill compute for nearly **730 hours**. Using 176 as \(H\) in that case is wrong. You must choose a valid stop/release method and account for retained disk/EIP fees.

### 13.2. Why Real-World Break-Even Differs

- Subscription discounts vary across 1/3/12-month terms and policies.
- Upfront payment has **cost of capital/cash flow**, not just monthly unit price.
- PAYG scales down and changes instance families easily; subscription is less flexible.
- Modifying specs or canceling a subscription early involves fees/refund rules.
- Restart/availability risks of economical mode may be unacceptable.
- Residual resources (disks, traffic, snapshots) are not offset identically.
- Actual hours in a month differ from 730; use actual hourly figures from bills and schedules.

Therefore, break-even math is an **initial filter**, not the final purchasing decision.

## 14. Calculating Savings Plan Effectiveness by USD/Hour Commitment

A **simplified model** for learning, not a replacement for Alibaba Cloud's billing engine:

- Two PAYG ECS instances run steadily 24/7.
- A third ECS instance runs an average of 25% of hours.
- PAYG compute per ECS is **USD 0.12/hour**.
- Assume a Savings Plan discounts eligible compute by **20%**, giving an effective price of **USD 0.096/hour** for the same configuration (purely hypothetical numbers).
- Purchase an hourly spend commitment of **USD 0.192/hour** to cover exactly **the two baseline ECS instances** while running.

### 14.1. Without a Savings Plan

\[
C_0 = 730\times(2+0.25)\times0.12
=197.10\ \mathrm{USD}
\]

### 14.2. With a Savings Plan Matched to Baseline

Commitment and PAYG overage under the assumptions:

\[
C_{\mathrm{commit}}=730\times0.192=140.16
\]

\[
C_{\mathrm{extra}}=730\times0.25\times0.12=21.90
\]

\[
C_{\mathrm{mixed}}=140.16+21.90=162.06\ \mathrm{USD}
\]

Savings compared to PAYG are **USD 35.04/month**, or roughly **17.78%** in this example. This is **not an actual product discount rate**: real matching/deduction, upfront options, eligible billed items, and instance generations all affect the invoice.

### 14.3. Overcommitting Causes Waste

If you buy a commitment covering three continuous ECS instances \(3\times0.096=0.288\) USD/hour while the third ECS runs only 25% of the time, the commitment cost is:

\[
730\times0.288=210.24\ \mathrm{USD}
\]

Even without compute overage, this cost is **higher than the USD 197.10 PAYG total** in the example. A "20% discount" can still **increase** total spend due to unused hourly commitment.

**Selection conclusion:** Prefer buying commitments to cover **reliably steady, low-end eligible PAYG demand**, keeping bursts on PAYG/Spot; increase commitments only after observing historical usage and conservative forecasts.

## 15. Coverage, Utilization, Effective Discount, and Waste

For Savings Plans and RIs, distinguish:

- **Coverage:** what percentage of eligible PAYG usage/spend is covered by the plan.
- **Utilization:** what percentage of the purchased commitment/RI entitlement is actually used to offset eligible charges.
- **Effective savings:** the difference in actual total bill between having and not having the commitment, accounting for all/partial-upfront payments.
- **Waste:** the portion of commitment paid for but not matched/consumed, or expired resource plan quota.
- **Uncovered cost:** PAYG usage exceeding plan capacity/scope.

Conceptual measurement formulas:

\[
\mathrm{coverage} =
\frac{\mathrm{eligible\ usage\ covered}}{\mathrm{total\ eligible\ usage}}
\]

\[
\mathrm{utilization} =
\frac{\mathrm{commitment\ used}}{\mathrm{commitment\ purchased}}
\]

**Note:** Alibaba Cloud reports utilization/coverage using its own metrics and billing cycles, which may use discounted currency amounts rather than raw unit-hours. Do not mix a discounted USD numerator with an on-demand USD denominator and assume the ratio is accurate. Use the official **Savings Plan/Reserved Instance Usage and Coverage** reports as the final source of truth.

### 15.1. Metric Patterns to Alert On

| Metric | Warning Signal | Action |
|---|---|---|
| SP utilization | 50% for multiple weeks | Stop buying more, check workload shifting/matching; review contract |
| SP coverage | 20% while PAYG compute rises sharply | Evaluate adding commitment **if baseline is stable enough** |
| RI match rate | 0% after changing instance family/Zone | Check matching rules/RI modification options or align workloads |
| OSS plan usage | Standard LRS plan has leftover quota, ZRS PAYG is high | Plan/bucket redundancy mismatch |
| Subscription idle | ECS CPU is very low while paid 24/7 | Rightsize/evaluate lifecycle; idle CPU alone is insufficient to prove excess capacity |
| Spot interruption | Batch fails or recovery cost is high | Increase PAYG baseline, lower spot ratio/redesign job |
| Network overage | NAT/ALB/data transfer exceeds budget | Inspect traffic paths, caching, internal endpoints, throttling |

A plan with high coverage but low utilization can still be wasteful; a plan with 100% utilization but low coverage may be too small, or the burst workload is genuinely unsuitable for commitments.

## 16. RDS: Subscription, PAYG, and Serverless Differ from ECS

Per the 2026 RDS Billing Overview, ApsaraDB RDS offers **subscription, PAYG, and serverless** depending on engine/edition. Serverless bills by actually consumed **RDS Capacity Units (RCUs)** and related storage/billable items, not like a fixed instance-type VPS purchased 24/7.

### 16.1. Comparing RDS by Workload

| Need | Option to Evaluate | Notes |
|---|---|---|
| Steady 24/7 production database | Subscription or PAYG by long-term cost | Include storage, backups, replicas, availability |
| Short-lived integration tests | PAYG or supported serverless | Storage/backups may still bill even with zero queries |
| Highly fluctuating database load | Serverless if engine supports it and performance meets needs | Min/max RCUs, cold behavior, SLA, and configuration |
| Temporary migration/DR rehearsal | PAYG test DB instance with TTL | Watch out for forgotten releases and backup retention |
| DR standby | PAYG/subscription/serverless depending on RTO | Warm standby costs money but enables fast recovery |

Switching an RDS billing method **is not a label rename**: per documentation, PAYG ↔ Subscription conversion is supported for MySQL/SQL Server/PostgreSQL/MariaDB; PAYG ↔ Serverless has engine restrictions (e.g., MySQL listed in the 2026 matrix). Verify edition/charge type, status, and backups before making changes that affect availability.

**Do not buy an ECS Savings Plan expecting RDS compute costs to drop.** The two products have separate billing and discount programs.

### 16.2. Do Not Save Money by Losing Data

RDS holds order data and strict backup retention requirements. Releasing a PAYG instance to avoid charges cannot be automated without data-owner approval, restore-tested snapshots/backups, and a retention plan. Put resources under Terraform `prevent_destroy` and cloud-side deletion protection where supported, plus budget policies that never auto-delete critical resources.

## 17. ACK/ECI/ACS and Node Pool Costs

An ACK managed cluster has **separate** billable items:

- **Cluster management fee:** by ACK type (2026 docs state ACK Pro has a cluster management fee; Basic/Dedicated have different mechanisms).
- **ECS nodes:** each node is an ECS instance with its own billing method.
- **ECI virtual nodes/Pods and ACS:** billed at ECI/ACS rates with **separate** discounts; do not assume every ECS plan covers all container services.
- **SLB/ALB/NLB:** ingress/load balancers and API server endpoints.
- **EIP/NAT Gateway:** outbound traffic, NAT CU, public bandwidth.
- **Disks/NAS/OSS:** PV/PVC, container logs, registry artifacts.
- **Observability:** ARMS/SLS/traces/metrics and monitoring agents where applicable.

### 17.1. HPA Does Not Immediately Reduce ECS Spend

In Kubernetes:
- **Horizontal Pod Autoscaler (HPA)** scales Pod count up/down.
- **Cluster Autoscaler/ESS** must scale node capacity up/down when Pod requests align.
- If HPA scales down Pods but the node pool **does not scale down**, ECS nodes continue billing.
- Subscription node pools cannot simply be deleted and refunded under simple PAYG logic during low traffic.
- Some autoscaled ECS nodes default to **PAYG**, which can be offset by Savings Plans/RIs if eligible.

A practical design:
- 2–3 baseline nodes running continuously under the optimal model.
- PAYG autoscaling nodes for load spikes.
- Spot pool for interruption-tolerant jobs using appropriate taints/tolerations or node selectors.
- HPA/VPA/node autoscaling driven by measured CPU/memory/queue lag, not guesswork.

### 17.2. Unit Economics for Java Workloads

Create metrics:
- **USD / 1,000 HTTP requests**.
- **USD / 1,000 successful orders**.
- **USD / GiB object stored**.
- **USD / consumer event processed**.

For example, if relevant ACK/ECS/ALB costs in a month are a **hypothetical USD 1,000**, processing **2 million successful orders**, the compute-related unit cost is:

\[
\frac{1000}{2{,}000{,}000}\times1000
=0.50\ \mathrm{USD / 1000\ orders}
\]

Do not treat this unit cost as total system cost without adding RDS/OSS/requests/network/security/DR. Notably, if order volume drops 50% while commitments stay fixed, **unit cost rises** even if the nominal bill does not change.

## 18. OSS, EIP, NAT, ALB: Do Not Overlook Non-Compute Charges

### 18.1. OSS Has Many Billable Items, Not Just Storage

| Item | Occurrence Example | Appropriate Action |
|---|---|---|
| Storage capacity | Storing 1 TiB of objects year-round | Choose right LRS/ZRS and storage class, matching resource plan/SCU |
| Requests | Frequent GET/LIST/PUT from Java app | Caching, batching, access patterns aligned with API semantics |
| Public outbound traffic | Users downloading directly from OSS | CDN/cache when effective, payload optimization, matching outbound data plan |
| Cross-region traffic | CRR/DR object copying | Choose appropriate RPO/Region, avoid unnecessary copying |
| Temporary storage/retrieval | Archive restore or class conversion | Budget for retrieval and minimum storage duration |
| Replication/processing | Image processing/acceleration | Enable only per business need |

Note: An outbound Internet traffic resource plan **does not automatically offset cross-region replication traffic** per OSS traffic billing docs. This is a common cause of "we bought a plan, yet the bill still went up."

### 18.2. Network Paths Change the Bill

- ECS with a public IP differs from egressing via EIP/NAT.
- NAT Gateway has instance/CU fees, and Internet egress carries corresponding charges.
- ALB/NLB/CLB have billing models by instance/LCU/traffic/edition.
- Cross-zone/cross-region/cross-border traffic can generate line items.
- Calling OSS/RDS via **private/internal endpoints** can optimize routing/latency and reduce some traffic fees depending on Region and product, but **do not assume all internal traffic is free**.

Merely switching ECS compute from PAYG to subscription does not make network charges disappear.

## 19. Real Costs Across the Resource Lifecycle

### 19.1. Create, Run, Stop, Scale, Expire

~~~mermaid
flowchart LR
    CREATE["Create ECS/RDS/OSS"] --> RUN["Running/Active usage"]
    RUN --> SCALE["Resize/Autoscale"]
    SCALE --> RUN
    RUN --> STOP["Stop / Economical mode"]
    STOP --> RESTART["Start; capacity may differ"]
    RESTART --> RUN
    RUN --> RETIRE["Release / Expire / Unsubscribe"]
    RETIRE --> LEFT["Remaining disks, snapshots, EIP, backups, logs"]
    LEFT --> BILL["Audit for residual charges"]
~~~

After deleting an ECS instance, the following may remain:
- Detached disks, custom images/snapshots.
- EIP/SLB/NAT resources.
- OSS buckets and object versions.
- RDS backups/DR snapshots.
- SLS Logstore retention and ARMS data.
- Unused Savings Plan/RI commitments.

**Do not delete resources just to clean up the pricing sheet:** data-bearing resources must be protected by backups/retention, approvals, and restore tests. Good FinOps optimizes lifecycle without sacrificing security/availability.

### 19.2. Steps to Change Billing Method

1. Verify instance ID, product/Region/AZ, state, and current pricing.
2. Read the **Convert Subscription ↔ PAYG** docs for the exact service/edition; some states are unsupported.
3. Compare new purchase cost, refund/proration, or payment due.
4. Assess service impact (restart, capacity change, disk association, renewal).
5. Obtain owner/SRE/finance approval when modifying production resources.
6. Test in a sandbox before applying to critical resources.
7. Verify billing status in the console **and in bill details after the settlement cycle**.
8. Record changes in inventory/IaC so automation does not recreate the instance with the old billing method.

Do not edit `instance_charge_type` in Terraform and apply to production without reviewing the plan: changing billing may be an in-place update or `ForceNew` depending on resource/provider version and API constraints, requiring a plan to avoid replacing stateful resources.

## 20. FinOps: Which Data Drives Commitment Decisions?

A decision should be based on at least one representative business cycle:

| Data | How It Is Used |
|---|---|
| 30–90 days hourly eligible compute spend | Identify a solid baseline for buying Savings Plans |
| ECS family/Region/OS breakdown | Decide between ECS Compute Savings Plan vs. General-purpose/RI |
| Resource count + lifecycle | Detect idle dev/test ECS or `Stopped - standard` instances |
| CloudMonitor CPU/memory/network | Rightsize alongside SLO, not just finding low-CPU machines |
| RDS usage/RCU/storage/backup | Evaluate fixed vs. serverless and data fees |
| OSS capacity/class/requests/egress | Pick plans matching exact class/billing item |
| Budget by env/team/product | Cap anomalies and enable chargeback |
| Deployment/DR forecast | Avoid 3-year lock-in before a migration |
| Utilization/coverage reports | Prove new commitments deliver savings |
| Business volume | USD/order, USD/tenant, cost vs. customer growth |

**Prioritize hourly data, not just monthly totals.** Two teams each spending USD 5,000/month on PAYG compute can have different usage shapes: Team A runs evenly 24/7, while Team B spikes during the last 20 hours of the month. An hourly USD commitment benefits Team A far more.

### 20.1. Spend Percentiles Alone Are Not Always Enough

Picking a Savings Plan at **p5/p10 hourly spend** (or a conservative baseline) helps prevent overcommitting, but you must:
- Exclude non-representative anomaly/incident hours with documented reasoning.
- Forecast ECS/ECI decommissioning/migrations over the 1/3-year horizon.
- Inspect each account/Region/family and existing RIs that deduct first.
- Never include total PAYG of RDS/OSS/NAT as eligible savings spend.
- Account for seasonal volume, weekend shutdowns, and growth/decline.

Past data does not guarantee the future, so commitments should include **conservative/base/growth scenarios** and break-even analysis.

## 21. Cost Allocation Tags and Cost Analysis

Alibaba Cloud **Expenses and Costs → Cost Analysis** supports filtering by account, product, Region, billing item, tags, and time. **Cost Allocation Tags** help group/route costs by team, service, environment, and cost center.

### 21.1. Taxonomy for the Java/Alibaba Cloud Module

~~~yaml
# Illustrative internal tag policy, NOT an official API schema.
requiredTags:
  - key: environment
    allowedValues: [dev, staging, prod]
  - key: application
    example: order-service
  - key: owner
    example: team-commerce
  - key: cost-center
    example: cc-42
  - key: data-classification
    allowedValues: [public, internal, confidential]
  - key: lifecycle
    allowedValues: [permanent, temporary]
temporaryResources:
  required:
    - expires-at
    - cleanup-owner
~~~

Resources must have **actual tags attached** and **cost allocation tags enabled** in Expenses and Costs where supported by the service before they can filter bills. Do not assume all products support tags and cost allocation equally. Shared ALB/ACK/SLS/RDS may require external **allocation keys** such as CPU requests, namespace metrics, tenant traffic, or business volume beyond native billing.

### 21.2. Showback and Chargeback

- **Showback:** reporting costs by team without internal billing transfers.
- **Chargeback:** allocating costs to budgets/cost centers under agreed rules.

For a shared ACK cluster, one way to allocate compute:
1. Separate baseline shared cluster fees/node fees.
2. Allocate by namespace and CPU/memory requests or actual usage per policy.
3. Allocate shared traffic/ALB/OSS/RDS using verifiable metrics.
4. Record **unallocated/idle** costs separately; do not force artificial splits that distort behavior.
5. Reconcile allocated totals against **post-discount** bills and document Savings Plan/RI allocation rules.

An ordering app using 60% of cluster CPU requests does not necessarily generate exactly 60% of all network/database fees. Choose allocation proxies that match the actual cost driver.

## 22. Budgets, Alerts, and Real-Time Data Limits

Alibaba Cloud **Budget Management** supports spend-based budgets and Savings Plan/RI usage/coverage budgets, along with alerts when actual/forecast hits thresholds. **Cost Analysis** is useful for analysis, but has **latency**: 2026 documentation notes data is aggregated from finalized bills, which may lag by about one day, with current-month data taking roughly 48 hours after detailed bills are generated and excluding unsettled charges.

Therefore, **a budget alert is not a hard quota** that immediately blocks resource provisioning. Before billing data updates, a runaway worker/bug can provision many resources and generate significant charges.

### 22.1. Multi-Layered Workflow

1. **Budget:** 50/80/100% actual and forecast thresholds; notify owner/finance/SRE.
2. **Provisioning guardrail:** Policy-as-code/approvals for instance types/GPUs/Regions, quotas, and allowed services.
3. **Near-real-time monitoring:** CloudMonitor/ACK node count/EIP traffic/SLS ingest/OSS request volume, since billing data lags.
4. **Allocation:** resource groups/tags/accounts/subscriptions help identify the owner of anomalous spend.
5. **Action:** stop TTL-expired sandbox workers after verifying no critical data exists, or lower autoscaling limits through an approved process.
6. **Audit:** record who created/changed plans, who bought SP/RI and why; review saved IaC commits/CRs.
7. **Review:** compare budgets against finalized actuals and adjust forecasts/commitments.

### 22.2. Commitment-Specific Alerts

- Savings Plan/RI **utilization stays too low** below internal thresholds for consecutive days.
- Upcoming expiration/term end while PAYG baseline remains large.
- Low Savings Plan coverage while stable eligible spend grows.
- OSS resource plan quota nearing exhaustion/expiration, reverting to PAYG.
- ECS/RDS subscriptions nearing expiration or auto-renew payments at risk of failing.
- Unallocated cloud costs rising sharply compared to the previous month.

Do not celebrate "costs dropped today" as a success if production is actually down with zero users; cost and reliability must be monitored together.

## 23. Safely Operating Long-Term Commitments

Purchasing commitments is both a **financial and engineering** decision; platform teams should not buy a 3-year term based on one week of dashboards.

### 23.1. What a Purchase Approval Dossier Should Include

- Billing account and whether cross-account sharing is permitted.
- Plan type: subscription, ECS Compute SP, General-purpose SP, Regional/Zonal RI, OSS plan/SCU.
- Scope of products/Regions/families/eligible billing items.
- Term/upfront payment option and total cash commitment.
- Historical eligible hourly spend and forecast across the commitment term.
- Estimated utilization/coverage under conservative/base/growth scenarios.
- Risks of migration, instance family changes, product/Region deprecation, and autoscaling plans.
- Specific capacity assurance requirements, if any.
- Renewal/expiration and refund/unsubscription constraints.
- Assigned monthly tracking owner and re-evaluation dates.

### 23.2. Sudden Demand Drop Scenario

Suppose a company buys a 3-year Savings Plan covering 20 ECS instances, then 8 months later migrates to RDS serverless and managed functions, leaving only 4 ECS instances. The remaining commitment **does not automatically terminate** simply because ECS instances were deleted. You must evaluate **remaining eligible PAYG compute** and cross-family/region applicability beforehand, never assuming plans can be refunded or resold.

With subscriptions, converting an instance to PAYG may have refunds per policy and conditions; upfront or term RIs/SPs follow different financial handling. Do not extrapolate conversion policies from one instrument to another.

### 23.3. Incremental Purchasing Strategy

1. Run on PAYG during the demand measurement phase.
2. Rightsize and eliminate idle resources before buying commitments.
3. Buy enough commitment to cover a conservative baseline.
4. Observe several billing cycles and utilization/coverage reports.
5. Expand commitments only when stable eligible spend continues to grow.
6. Never buy commitments sized to holiday peak hours unless those peaks persist most hours.
7. Set expiration/renewal alerts and prepare an exit plan.

## 24. Code/IaC and Cost Guardrails

### 24.1. Do Not Vaguely Hardcode Discount Numbers in Resource HCL

Alibaba Cloud ECS/RDS billing methods can be declared in IaC per the **provider schema/version**; however, Savings Plans, RIs, and resource plans are **financial/offset instruments**, not necessarily created or modified with the same resource blocks or ordinary HCL syntax. Before automating plan purchases, verify APIs, quotas, permissions, and billing approval workflows.

Example **internal policy** content (not directly executable Terraform/ROS/OPA schema):

~~~yaml
costPolicy:
  environment: prod
  maxInstanceFamilyChangeWithoutApproval: false
  allowedRegions: ["approved-region-a", "approved-region-b"]
  requireOwnerAndCostCenter: true
  requireBudgetEstimateForNewResources: true
  disallowUnreviewedLongTermCommitment: true
  requireDataBackupBeforeRelease: true
  reviewSubscriptionExpiryDaysBefore: 30
  alertOnSavingsPlanUtilizationBelowPercent: 75
  enforceDevResourceTTL: true
  prodAutoDeleteOnBudgetAlert: false
~~~

Why `prodAutoDeleteOnBudgetAlert: false`? Spend alerts do not know which resources hold data, SLO mandates, or DR status. Auto-deleting RDS/OSS can turn a budget overrun into **catastrophic data loss**.

### 24.2. Build Cost Checks into CI/CD

~~~text
Infrastructure change PR (Terraform/ROS/Kubernetes)
  -> Validate syntax + plan review
  -> Detect create/resize/Region change
  -> Estimate incremental run-rate and peak overlap
  -> Check budget/approval/quota
  -> Check destructive data-risk
  -> Deploy canary/staging
  -> Compare actual billable signals
  -> Review invoice and unit economics
~~~

Do not assume a cost estimate from a plan equals the actual bill: pricing also depends on network traffic, requests, tiering, time in state, negotiated discounts, and resource plan matching. Compare **estimated vs. actual** and document variances.

## 25. Lab Exercise: Choosing Models for a Spring Boot E-Commerce System

**Sandbox context:** `order-service` has two 24/7 API ECS instances, one worker running 8 hours/workday, ACK running batch image processing, RDS MySQL storing orders, OSS storing invoices, and ALB plus NAT Gateway serving public/API egress. You do not need to purchase expensive resources or real Savings Plans to complete this lab; use the **billing/pricing calculator + synthetic data** and only provision small permitted sandbox resources.

### Part A — Inventory

1. List ECS instance IDs/type/Region/AZ/billing method, status, disks, EIPs, and snapshots.
2. List RDS class/storage/backup and OSS storage class/LRS-ZRS/requests/traffic.
3. List ACK cluster type, ECS node pools, ECI/ACS, SLB/ALB/NAT, and SLS/ARMS.
4. Attach `owner`, `application`, `environment`, `cost-center`, and `lifecycle` tags.
5. Inspect bills/Cost Analysis by product, item, Region, and owner; do not use customer PII.

### Part B — Compute Selection Simulation

1. Assume PAYG ECS compute is USD 0.12/hour, subscription is USD 58/month, and a month has 730 hours.
2. Calculate `H_break-even` and compare 24/7, 22×8 hours, 300 hours, and 600 hours.
3. Verify PAYG cost differences between **`Stopped - standard`** and **Economical Mode**.
4. Using the 2 baseline ECS + 1 ECS at 25% utilization model, calculate a Savings Plan commitment of USD 0.192/hour at hypothetical rates.
5. Compare against overcommitting at USD 0.288/hour and explain why it costs more than PAYG.
6. Select baseline subscription/SP/RI, PAYG autoscale, and Spot batch, noting availability risks.

### Part C — Storage/Network Plan Simulation

1. Calculate a 500 GiB quota plan with only 300 GiB-month equivalent used; identify the unused portion.
2. Simulate 600 GiB-month equivalent usage; identify the PAYG overage portion.
3. Mix Standard LRS and Standard ZRS to demonstrate an LRS plan does not offset ZRS.
4. Add OSS requests and Internet outbound/cross-region traffic; list items not offset by the plans.
5. Calculate residual costs of detached disks, snapshots, EIP, and SLS after stopping ECS.

### Part D — Guardrails and Reporting

1. Create budgets by environment/project with 50/80/100% thresholds.
2. Build a tag policy and allocation dashboard by owner/cost center.
3. Create a pre-purchase checklist for 1/3-year SP/RI commitments and an owner approval workflow.
4. Design lifecycle TTLs for dev/test; never auto-release RDS/OSS holding data.
5. Report estimated vs. observed run-rate, eligible spend, utilization/coverage, and monthly bill residuals.
6. Propose an optimized portfolio across **3 scenarios**: conservative, base, and peak.
7. Define commitment expiration alerts and contract-compliant rollback/change-of-plan procedures.

**Passing criteria:** select models aligned with demand shapes, clearly identify non-compute charges, calculate break-even accurately, never treat a Savings Plan as a capacity reservation, avoid illusionary discount stacking, and include data-protection guardrails.

## 26. Knowledge and Calculation Verification Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| C01 | ECS PAYG runs 100 hours, compute USD 0.12/hour | Hypothetical compute cost = USD 12 |
| C02 | ECS PAYG standard stop for 500 hours | Compute may still be billed |
| C03 | ECS PAYG economical mode, eligible | Compute billing stops; disk/EIP/snapshot may still bill |
| C04 | ECS economical mode restart during AZ capacity shortage | Risk of failing to start |
| C05 | ECS subscription 24/7 | Compare full-month PAYG vs. term-accurate prepaid fee |
| C06 | ECS subscription stopped | No automatic fee refund |
| C07 | ECS subscription with attached PAYG data disk/EIP | Additional PAYG charges still occur |
| C08 | PAYG instance needs 176 hours and can release/stop economy | PAYG cheaper than subscription under assumptions |
| C09 | Subscription USD 58 vs. PAYG 0.12/h | Break-even ≈ 483.33 hours |
| C10 | Savings Plan purchased without eligible ECS/ECI | Commitment must still be paid |
| C11 | Savings Plan purchased to cover Spot | Does not offset Spot |
| C12 | Savings Plan purchased to discount RDS | Outside ECS/ECI SP scope |
| C13 | Savings Plan commitment 0.192/h for 730 hours | Hypothetical USD 140.16 commitment |
| C14 | Baseline 2 ECS, worker at 25%, hypothetical 20% SP discount | Total cost USD 162.06 |
| C15 | Overcommit USD 0.288/h | USD 210.24 commitment > USD 197.10 PAYG |
| C16 | Zonal RI vs. Regional RI | Zonal provides capacity reservation per terms |
| C17 | RI matched to wrong Region | No discount applied to that instance |
| C18 | ECS subscription changes Region mid-term | Check conversion/refund constraints; not portable |
| C19 | OSS Standard LRS plan + ZRS bucket | Does not match; charges PAYG |
| C20 | OSS outbound plan + cross-region replication | Does not offset CRR traffic |
| C21 | OSS plan 500 quota vs. 600 usage | Excess 100 billed PAYG if quota is in scope |
| C22 | OSS plan expires | Reverts to PAYG per standard mechanism |
| C23 | ACK HPA scales down Pods without scaling down ECS nodes | ECS node fees remain |
| C24 | ACK Pro cluster using ECS nodes | Cluster fee and cloud resource fees billed separately |
| C25 | Spot node reclaimed | Batch checkpoints/retries, falls back to PAYG |
| C26 | ECS released while snapshot remains | Snapshot can still incur charges |
| C27 | SLS logs spike 10× due to debug logging | Cost alert on ingestion, not just ECS |
| C28 | Cost Analysis shows delayed numbers | Do not use to judge real-time spend |
| C29 | Budget alert reaches 100% | Does not automatically block all cloud provisioning |
| C30 | Tags added to resource without enabling allocation | Cost Allocation view may not reflect the tag yet |
| C31 | SP utilization 50%, coverage 80% | Investigate overcommitment/matching; do not buy more immediately |
| C32 | Identical monthly totals but different hourly patterns | Commitment decisions may differ |
| C33 | Product changes billing method while add-ons stay PAYG | Inspect every billable item |
| C34 | Proposal to delete RDS on budget alert | Hard gate for backup/approval prevents auto-delete |
| C35 | SP/RI both match a resource | Do not add discount % linearly; check deduction priority |
| C36 | Forecasting after migrating ECS → serverless | Reduce compute commitments as eligible baseline changes |

## 27. Common Mistakes

1. **Assuming PAYG only charges when HTTP requests arrive.** ECS, RDS, and disks can bill even when the application is idle.
2. **Stopping ECS in standard mode and assuming compute cost drops to 0.**
3. **Assuming economical mode makes everything free or always restarts successfully.**
4. **Buying a subscription for dev/test running only a few hours a day.**
5. **Buying a 3-year commitment before knowing whether workloads survive post-migration.**
6. **Treating a Savings Plan as a virtual machine or guaranteed GPU/capacity availability.**
7. **Assuming Savings Plans offset Spot, RDS, OSS, or all services.**
8. **Confusing Regional RI with Zonal RI when capacity reservation is required.**
9. **Buying an RI in the wrong Region/instance family and blaming the bill for not dropping.**
10. **Failing to distinguish upfront payment, hourly commitment, and eligible usage.**
11. **Counting "20% discount purchased" while ignoring unused hourly commitment.**
12. **Adding RI, SP, and coupon percentages arithmetically on the same bill.**
13. **Buying an OSS resource plan with the wrong LRS/ZRS or storage class.**
14. **Assuming an OSS storage plan also reduces GET/PUT and Internet outbound charges.**
15. **Assuming an outbound traffic plan covers CRR/cross-region traffic.**
16. **Measuring cost for one ECS while ignoring RDS, NAT, ALB, SLS, backups, and cloud disks.**
17. **Seeing low CPU and deleting an ECS holding data without backups/owner approval.**
18. **Optimizing solely for cost while ignoring SLOs and Spot interruption risks.**
19. **Assuming HPA scaling down Pods automatically releases ECS nodes.**
20. **Using budget alerts as hard quotas and trusting data as strictly real-time.**
21. **Omitting tags/cost centers, leaving idle resources with no accountable owner.**
22. **Failing to check PAYG charges still accruing inside an ECS subscription.**
23. **Ignoring expiry/renewal; applications go down when subscriptions expire.**
24. **Lacking approval authority when buying long-term financial commitments.**
25. **Changing billing methods in Terraform without reviewing replacement/data loss risks.**
26. **Not measuring SP utilization/coverage, looking only at advertised "savings rates."**
27. **Evaluating savings from a single unrepresentative peak month.**
28. **Ignoring cash flow, cost of capital, VAT/FX, negotiated discounts, and refunds.**

## 28. Pre-Selection Checklist for Billing Models

- [ ] Identified cloud account/Region, services, editions, and all billable items.
- [ ] Collected representative hourly usage data and 1/3-year plans if committing.
- [ ] Classified baseline, peaks, interruptible batch, and stateful workloads.
- [ ] Compared PAYG/subscription/Spot/Serverless using identical units and assumptions.
- [ ] When using economical mode, verified eligibility, IP behavior, capacity risk, and disk charges.
- [ ] Calculated subscription break-even along with term/cost of capital and upfront cash flow.
- [ ] Verified Savings Plan/RI eligible items, Region/family/OS, and billing account.
- [ ] Confirmed Savings Plans are not treated as capacity reservations.
- [ ] For RIs, weighed regional vs. zonal and instance matching rules.
- [ ] Sized hourly commitments to a conservative baseline, not peak.
- [ ] Forecasted utilization, coverage, unused commitment, and overage.
- [ ] Verified resource plans/SCUs match storage class, redundancy, Region, quota, and term.
- [ ] Configured renewal/expiration alerts so production RDS/ECS never expire unexpectedly.
- [ ] Reviewed refund/conversion rules before changing billing methods.
- [ ] Included ECS/ACK/RDS/OSS/network/storage/logs/backup/security and residual charges in total cost.
- [ ] Implemented cost allocation tags, cost centers/owners, and shared-cost rules.
- [ ] Configured budget alerts and near-real-time metrics without treating budgets as hard quotas.
- [ ] Enforced IaC/CI guardrails for instance types, Regions, and data-deletion risks.
- [ ] Checked that migration/scaling plans will not strand commitments.
- [ ] Scheduled post-purchase reviews using actual bills and utilization/coverage reports.
- [ ] Assigned an owner accountable for ongoing optimization without violating SLOs/security.

## 29. Self-Check Questions

1. How does a billable item differ from a billing method and a discount plan?
2. What unit does ECS PAYG compute bill by, and on what cycle does it settle in current documentation?
3. Why can an ECS PAYG instance in `Stopped - standard` still incur compute charges?
4. What does economical mode release, what does it retain, and what restart risk does it carry?
5. How does PAYG differ from subscription in spec/Region flexibility and payment timing?
6. Which resources can still generate PAYG charges on a subscription ECS instance?
7. Is Spot suitable for a standalone primary database? Why or why not?
8. Is a Savings Plan a capacity reservation or an hourly spend commitment discount?
9. How do the two Savings Plan types differ in Region/family flexibility?
10. If there are no eligible resources running in an hour, is the hourly commitment lost?
11. Why does an ECS Savings Plan not automatically apply to RDS or OSS?
12. How do Regional RIs and Zonal RIs differ in capacity reservation?
13. When might a Zonal RI be more useful than a Savings Plan despite lower flexibility?
14. Why should RI/SP/coupon percentages not be summed arithmetically?
15. Can an OSS Standard LRS plan offset a ZRS bucket?
16. What happens to the bill when an OSS resource plan exhausts its quota or expires?
17. What is the break-even formula between subscription and PAYG?
18. At USD 0.12/hour and USD 58/month, roughly how many hours is break-even?
19. Calculate the PAYG cost for 176 hours at a hypothetical rate of USD 0.12/h.
20. If you buy an hourly commitment of USD 0.288/h for fluctuating usage, why can it cost more than PAYG?
21. How do coverage and utilization differ in denominator and purpose?
22. How does HPA reducing Pod count without reducing ECS nodes affect the bill?
23. What does RDS serverless bill compute by, and is storage free?
24. Why does an OSS outbound data transfer plan not reduce cross-region replication traffic?
25. Which charges are missed when looking only at ECS instance price?
26. Why might Cost Analysis not reflect costs incurred this exact minute?
27. Is tagging a resource enough to split costs by cost center, or must cost allocation tags be enabled?
28. Why must RDS/OSS holding data never be auto-deleted upon a budget alert?
29. What evidence is needed before purchasing a 1- or 3-year commitment?
30. When should you combine a subscription/SP baseline with PAYG/Spot bursts instead of picking one model for everything?

## 30. Official References

The sources below are Alibaba Cloud documentation updated in 2026. The product purchase page, contract, pricing calculator, and bill details in your own account remain the final authority for **unit prices, Regions, payment terms, and entitlements**. All monetary figures in this lesson are hypothetical for learning calculations, not commercial quotes.

### Billing Methods Overview

- [Expenses and Costs — Understand Alibaba Cloud billing methods](https://www.alibabacloud.com/help/en/user-center/product-overview/quickly-understand-the-billing-modes-of-alibaba-cloud-products) — PAYG, subscription, Savings Plans, and resource plans.
- [ECS — Overview of billing methods](https://www.alibabacloud.com/help/en/ecs/overview-of-billing-methods) — compute/disk/network, Spot, RI, SCU, and data transfer plans.
- [ECS — Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview) — billable items and resource billing.
- [ECS — Instance type billing](https://www.alibabacloud.com/help/en/ecs/instance-types) — subscription, PAYG, Spot, and billing characteristics.
- [ECS — Pay-as-you-go](https://www.alibabacloud.com/help/en/ecs/pay-as-you-go-1) — per-second billing, stop/release, and economical mode.
- [ECS — Subscription](https://www.alibabacloud.com/help/en/ecs/subscription) — upfront payment, expiry, conversion, and PAYG add-ons.
- [ECS — Economical mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode) — residual charges and restart/capacity risks.
- [ECS — Change PAYG to Subscription](https://www.alibabacloud.com/help/en/ecs/change-the-billing-method-of-an-ecs-instance-from-pay-as-you-go-to-subscription-1) — prerequisites and scope of converted components.

### Commitments, Deductions, and Capacity

- [ECS — What is a savings plan?](https://www.alibabacloud.com/help/en/ecs/savings-plans) — plan types, 1/3-year terms, hourly spend, overage, limits.
- [ECS — Savings Plan eligible items and deduction rules](https://www.alibabacloud.com/help/en/ecs/savings-plan-credit-rules) — matching/priority and commitment utilization.
- [ECS — What is a reserved instance?](https://www.alibabacloud.com/help/en/ecs/reserved-instances) — Regional/Zonal RI, payment options, capacity reservation.
- [ECS — Billing method FAQ](https://www.alibabacloud.com/help/en/ecs/billing-method-faqs) — comparison table of subscription/RI/SP and billing FAQs.
- [ECS — Purchase resource reservation](https://www.alibabacloud.com/help/en/ecs/user-guide/purchase-a-resource-reservation) — capacity reservations and constraints.
- [ECS — Spot instance overview](https://www.alibabacloud.com/help/en/ecs/spot-instances) — price fluctuations and preemption.

### RDS, ACK, OSS, and Cost Management

- [RDS — Billing overview](https://www.alibabacloud.com/help/en/rds/product-overview/billing-overview) — subscription, PAYG, serverless RCU.
- [ACK — Billing overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) — management fees and cloud resources.
- [ACK — Cloud resource costs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/billing-of-cloud-services) — ECS/ECI/ACS, EIP, ALB, and NAT.
- [OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview) — storage, requests, outbound transfer, and plans.
- [OSS — Billing methods](https://www.alibabacloud.com/help/en/oss/billing-method/) — PAYG vs. prepaid resource plans/SCU.
- [OSS — Traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees) — outbound Internet plan scope, CRR not covered.
- [OSS — Purchase resource plans](https://www.alibabacloud.com/help/en/oss/purchase-resource-plans) — storage class/quota/cycle and applicability.
- [OSS — Plan expiry and renewal](https://www.alibabacloud.com/help/en/oss/when-a-resource-plan-is-about-to-expire-or-when-the-plan-expires) — reverting to PAYG on expiry and matching.
- [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/) — reporting, filters, forecast, and data latency.
- [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget) — spend budgets and commitment utilization/coverage.
- [Expenses and Costs — Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label) — tags, cost centers, and allocation.
- [Expenses and Costs — Resource plan FAQ](https://www.alibabacloud.com/help/en/user-center/support/resource-plan-faq) — quota, overage, effective time, and billing delay.

**Conclusion:** Choosing the right financial model starts with a **map of billable items and the real hourly demand curve**, not a single advertised discount rate. **PAYG** optimizes flexibility; **subscription** fits steady demand willing to prepay; **Savings Plans/RIs** reduce eligible PAYG bills in exchange for a commitment; **resource plans/SCUs** reduce storage/traffic fees within exact scopes; **Spot** suits preemption-tolerant workloads. Every choice must be verified through **invoices, utilization/coverage, cost alerts, risk estimates, and SLOs**, never saving money by destroying data or degrading availability.
