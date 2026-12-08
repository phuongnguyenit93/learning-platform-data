# Reading Bills and Distinguishing Resource Costs from Data Transfer

> **Chapter:** Cost Management  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — learning to deploy and operate applications on Alibaba Cloud, from accounts, RAM permissions, VPC, ECS, OSS, and databases to containers, serverless, and event integration; practicing designing secure, scalable infrastructure with monitoring and cost control.  
> **Scope:** Reading and interpreting Alibaba Cloud bills in **Expenses and Costs**, separating resource charges from data transfer charges, analyzing billable items for ECS, EIP, CDT, NAT Gateway, ALB, OSS, and supporting services; performing reconciliation, tracing cost changes, and building optimization plans. Monetary values, quantities, and IDs in this lesson are **synthetic**, not pricing or bills from a real account.

A stably running e-commerce application can still generate bills exceeding budget. Engineers see "already purchased a one-year ECS Subscription," yet monthly bills continue showing charges for **Internet data transfer**, **snapshot storage**, **EIP**, **ALB capacity**, or **OSS requests**. Looking only at total amounts and product names makes it easy to mistakenly think "Alibaba Cloud is double-charging for the server." Conversely, optimizing only CPU/RAM while ignoring egress lets costs climb as users download images, PDF invoices, or inter-region traffic grows.

Lesson principle: **Never infer charges from a resource name; read the billable item, billing method, usage quantity, unit, billing period, resource ID, and discount structure.** One resource can incur multiple charge types, and a single request path can traverse multiple services, each billing **different components**.

## 1. Learning Objectives and Scenario

After this lesson, learners can:

1. Distinguish **monthly bill**, **billing details**, **split bill**, **cost details/amortized costs**, and **invoice**, and know when to use each for payment versus internal cost allocation.
2. Read fields for account, region, product, billable item, resource ID, billing method, consumption time, quantity, unit, list price, discounts, and amount payable.
3. Separate **resource capacity/instance fees**, **storage**, **requests/operations**, **network processing**, **public Internet traffic**, **inter-region traffic**, and **cross-service traffic**.
4. Explain the differences among **subscription**, **pay-as-you-go**, **pay-by-bandwidth**, **pay-by-data-transfer**, resource plans, and savings plans.
5. Identify common surprise charges: ECS data disks/snapshots, EIP, NAT Gateway CU, ALB LCU, OSS Internet outbound, OSS CDN-origin and replication, and CDT.
6. Trace costs from the billable item to the resource, network configuration, traffic dashboards, and application changes, avoiding hasty conclusions of "duplicate billing."
7. Reconcile a sample synthetic bill and propose optimization actions with owners, result verification, and guardrails.

**Scenario:** A Java application `orders-api` on ECS/ACK is served through an ALB, stores invoices and product images in OSS, downloads packages through a NAT Gateway, accesses RDS inside a VPC, and replicates data to another region. This month's total bill rose 40%. The team must determine whether the increase came from **added resources/fixed configurations**, **actual traffic/request growth**, or **expired/non-deducting resource plans**.

## 2. The Language of a Cloud Bill

### 2.1. Five Information Layers

| Layer | Question | Example |
| --- | --- | --- |
| **Account and period** | Who is billed? Over what time range? | Production account, billing month 11/2026 |
| **Product/service** | Which Alibaba Cloud service generated the line item? | ECS, OSS, EIP, NAT Gateway, ALB, CDT |
| **Billable item** | What is actually being charged? | ECS instance specification, disk capacity, Internet outbound GB, ALB LCU |
| **Resource/usage** | Which resource, in which region, how much consumed, in what unit? | Instance `i-...` ran 720 instance-hours; an EIP had 200 GB outbound |
| **Settlement** | Pre-discount charge, deductions, coupons, tax, payable amount? | List price, discount, resource-plan deduction, payable |

**Product ≠ Billable item.** One ECS instance can have CPU/RAM, OS/image, system disk, data disk, public bandwidth, snapshots, and auxiliary charges. There is no rule that "each ECS appears as only one bill line."

**Resource ID ≠ business service.** One `orders-api` service can use multiple instances, ALB, NAT, OSS, and RDS. Calculating total service cost requires mapping **multiple bill lines** to an owner/cost center, not just filtering by the name `orders-api`.

### 2.2. Terms to Keep Distinct

| Term | Meaning | Easily Confused With |
| --- | --- | --- |
| **Billing month** | The invoice month in which charges are aggregated/settled | Exact timestamp when traffic occurred |
| **Consumption time / billing period** | Time usage occurred or the product's metering window | Invoice finalization date |
| **Billing method** | Payment model: subscription/pay-as-you-go | Network metering modes: pay-by-bandwidth/pay-by-data-transfer |
| **Usage quantity** | Volume of resource/traffic/requests in a specific unit | Application log volume using a different definition |
| **Unit price / price unit** | Price per billing unit within a region/tier | Final amount after promotions |
| **List price / pretax amount** | Price component before deductions (per report fields) | Amount payable |
| **Discount / coupon / resource-plan deduction** | Price adjustments and deductions | Reduction in actual usage volume |
| **Payable amount** | Net amount due after applicable adjustments | List price, cash already paid |
| **Amortized cost** | Spreading prepaid spend across usage periods/resources | Cash flow paid during the month |
| **Split bill / cost allocation** | Allocating costs to smaller teams/projects/resources | Legal invoice for payment reconciliation |

Field labels differ between **Bill Details (Legacy)** and **Bill Details (New)**. Do not rely on column names from an old screenshot. Verify the console/report version, units, calculation rules, and rounding rules when exporting CSVs.

### 2.3. Subscription and Pay-as-you-go

- **Subscription:** Prepaid for a purchased package over a term; new purchases/renewals appear in the corresponding billing period. Does not mean all accompanying resources are prepaid.
- **Pay-as-you-go:** Use first, billed by actual consumption on an hourly/daily/monthly cycle depending on the product. When stopping or deleting a resource, check **when billing stops** and what retained items remain (disks, snapshots, backups, EIPs).
- **Mixed billing:** An instance may be subscription while its EIP is pay-as-you-go, snapshot storage bills by capacity, and external bandwidth/traffic outside the package bills separately.
- **Savings plan/resource plan:** Purchasing a commitment/quota to offset eligible usage. Expiry, quota exhaustion, or out-of-scope usage triggers pay-as-you-go charges. When comparing costs across months, examine plan **coverage and utilization**.

**Example:** You purchased a 12-month subscription ECS instance, but if its public IPv4 bandwidth is set to **pay-by-data-transfer**, outbound Internet traffic still generates usage-based line items. Likewise, disks, snapshots, EIPs, or NATs are not automatically included in compute subscriptions.

### 2.4. Current Bills May Not Be Final Settlement Numbers

Documentation **Expenses and Costs – View and analyze bills** (updated October 2026) notes:

- Official monthly bills and aggregated Billing Details are generated on a schedule early the next month; for the version described in that document, the cutoff is **12:00 on day 3 (UTC+8)** of the following month for those reports and **12:00 on day 4 (UTC+8)** for split bills.
- Pay-as-you-go charges can appear with a **delay of minutes to hours** depending on the product, and current-month reports may not reflect final totals.
- Older documentation/console versions may have different report generation times, so always **check the report page and UI version in use** when finalizing reconciliation.
- Bill timestamps are presented in **UTC+8 (Beijing Time)**, whereas application logs/monitoring may use UTC or `Asia/Ho_Chi_Minh` (UTC+7). Convert time zones before correlating with deployment events.

For example, a traffic spike at **23:30 on November 28 Vietnam time** appears as **00:30 on November 29 UTC+8** in billing filters. Filtering the wrong date can falsely suggest no link between a deployment and the cost spike.

## 3. Navigating to the Right Alibaba Cloud Expenses and Costs Screens

### 3.1. Bill Overview, Bill Details, Split Bill, and Cost Details

| Screen | Right Purpose | Should Not Be Used To |
| --- | --- | --- |
| **Bill Overview / Monthly Bill** | View total spend, payable amount, by account, product, billing month, payment status | Diagnose the root cause of a specific request/network path |
| **Bill Details** | View product, billable item, usage, timestamp, unit, region, instance/resource ID, discount | Allocate every cost line to teams when tags/owners are missing |
| **Split Bill** | Allocate costs by resource/subresource, tag, resource group, cost center as supported | Serve as the sole basis for official payment settlement |
| **Cost Details** | Analyze per-cloud-resource costs and amortization where the new version is enabled | Replace official invoice figures for accounting when marked analytical-only |
| **Cost Analysis/Cost Center** | View trends, group spending, set budgets, and produce showback | Independently prove underlying traffic behind an egress charge |
| **Product Usage/Monitoring** | View bytes, bandwidth, requests, CPU, and event logs | Replace payable, deduction, and unit price columns on the bill |

**Important for 2026:** Alibaba Cloud is rolling out the **new Bill Details version in batches across account groups**; screens and histories may differ. Some features like **Cost Details** only appear after an account is upgraded and do not automatically contain historical data prior to the upgrade date. Do not require learners to find a menu that is not enabled on every account.

### 3.2. 10-Step Workflow for Reading a Charge Line

1. Open the Alibaba Cloud console → **Expenses and Costs → Bills → Bill Details** (or equivalent view).
2. Select account/currency and **billing month**, recording the analysis date and report version.
3. Switch from monthly summary to **daily details** or **billing period** at supported granularity to see when costs increased.
4. Filter by **product** (ECS, OSS, EIP/CDT, NAT, ALB...), keeping **related products** so network charges are not missed.
5. Enable columns for **billable item/product detail**, **billing method**, **billing item/resource ID**, **region**, **usage**, **unit**, **unit price**, **list price**, and **payable** appropriate to your version.
6. Read usage units: **instance-hour**, **GB-month**, **GB**, **requests**, **capacity units**, **Mbps-hours**, or product-specific units. Never sum quantities across different units.
7. Inspect **discounts, resource plans/savings plans, coupons, and adjustments**, then determine actual payable per report rules.
8. Open the resource ID in its owning service; check billing model, instance state, associated EIP, load balancer, bucket, or disk.
9. Cross-reference CloudMonitor/SLS/Access logs/ACR/OSS/CDT metrics for the **same time window, region, and resource** to investigate usage growth.
10. Export **CSV from Bill Details** and save filters, bill version, source/units, and reviewer; for team splits, also check Split Bill/Cost Allocation Tags.

In the new Bill Details, per Alibaba Cloud documentation, the **Resource Group** column is no longer placed directly in Bill Details; Resource Group allocation data is retrieved from **Split Bill**. Not finding Resource Group in Bill Details can simply be a report layout change, not a deleted resource group.

### 3.3. Permissions to Read Bills

A RAM user does not automatically have permission to view billing data. Per Expenses and Costs documentation, **`AliyunBSSReadOnlyAccess`** can be used for read-only billing access; in enterprises, scope permissions by role and permitted financial data. Bill readers do **not** need permissions to modify ECS/EIP/NAT or delete resources.

Note that billing data may contain account/resource identifiers and commercial terms; restrict public sharing of CSVs. In teaching/labs, use synthetic data or anonymized reports—never include real card numbers, invoice numbers, or real account IDs.

## 4. Classifying Cost Groups Before Analysis

### 4.1. A Practical Taxonomy

| Cost Group | Common Units | How It Arises | Examples |
| --- | --- | --- | --- |
| **Compute capacity** | instance-hour, vCPU/memory-hour, subscription term | Resources created/provisioned or consumed per product model | ECS instance specification, ACK/SAE compute |
| **Block/file/object storage** | GB-month, GB-hour, versioned GB | Capacity and retention duration | ESSD, NAS, OSS Standard, ECS snapshots |
| **Operations/requests** | API requests, PUT/GET, operations | Request count and operation type | OSS requests, DB requests per product |
| **Network service capacity** | instance-hour, LCU, CU, connections/processed bytes | Fees to maintain or process traffic in gateways/load balancers | ALB instance+LCU, NAT instance+CU |
| **Public Internet data transfer** | Outbound GB or provisioned Mbps | Bytes leaving to the Internet or allocated bandwidth | ECS static IP, EIP, OSS Internet outbound, CDN |
| **Inter-region transfer** | GB across regions | Moving data between regions via billable products | CDT/CEN/peering, OSS replication |
| **Value-added services** | By service type | Acceleration, image processing, logs, antivirus, backup | OSS Transfer Acceleration/image processing, Cloud Backup |
| **Commitments/discounts** | Monetary/quota deductions | Offset/discount eligible charges; does not eliminate usage | Savings plans, resource plans, coupons |

**Three common mistakes:**

1. Seeing `ECS` and assuming **everything** is CPU/RAM. System/data disks, images, snapshots, or Internet bandwidth have separate lines.
2. Seeing `OSS` and assuming everything is storage capacity. OSS also bills **GET/PUT**, Internet outbound, CDN back-to-origin, replication, and value-added features separately.
3. Seeing `ALB` or `NAT` and treating all charges as Internet bandwidth. ALB/NAT have **service processing fees**; EIP/CDT charges may appear under different products.

### 4.2. Resource Fees and Transfer Fees Can Coexist

An example request path:

~~~mermaid
flowchart LR
    User["Internet Client"] --> EIP["EIP / public network"]
    EIP --> ALB["ALB"]
    ALB --> API["ECS / ACK: orders-api"]
    API --> RDS["RDS in VPC"]
    API --> OSS["OSS bucket"]
    API --> NAT["NAT Gateway / EIP"]
    NAT --> Partner["Internet Partner API"]
    OSS --> CDN["CDN edge, if enabled"]
    CDN --> User
~~~

This diagram is an **illustrative architecture map**, not a claim that every link is billed simultaneously. You must determine the **actual data flow** via endpoints, listeners, target groups, route tables, NAT SNAT, OSS Internet/internal endpoints, and CDT configuration.

For example, with a public ALB, you may see an **ALB instance fee**, an **LCU fee**, and an **Internet transfer fee via EIP**. The same traffic volume triggers two cost types because they represent two distinct services, **not** double-billing of the same "Internet GB" across two products. To verify true double-billing, check **metering definitions and billable item specs**, rather than simply summing GB numbers from different dashboards.

## 5. ECS Charges: Instance, Disks, Snapshots, and Public Bandwidth

Per Alibaba Cloud ECS Billing Overview and Public Network Bandwidth Billing documentation:

| Component | Cause | What to Read on the Bill |
| --- | --- | --- |
| **Instance specification** | Provisioned CPU/memory/instance type under subscription or pay-as-you-go | Instance ID, type, payment mode, billed duration |
| **System/data cloud disks** | Disk capacity and/or performance by tier | Disk ID, disk type, GB, PL/burst/IOPS if billed extra |
| **Image/software** | Paid OS or marketplace licenses | Image/license billable item and purchase model |
| **Public bandwidth** | Static public IPv4 outbound or committed bandwidth | Pay-by-traffic vs. pay-by-bandwidth, usage GB or Mbps/time |
| **Snapshots** | Retained snapshot storage over time | Snapshot/region, storage amount, retention |
| **Attached networking** | Independent EIP, NAT, load balancers | Line items under corresponding EIP/NAT/ALB products |

**A subscription instance can still incur usage-based charges.** Examples include automatic snapshot storage, ESSD AutoPL capacity/provisioned performance/burst, attached pay-as-you-go EIPs, or pay-by-traffic static public IPs.

### 5.1. ECS Public IPv4: Pay-by-Bandwidth or Pay-by-Traffic?

- **Pay-by-bandwidth:** Billed on **provisioned bandwidth capacity and duration**, not actual GB transferred. This model still bills when traffic is low.
- **Pay-by-traffic / pay-by-data-transfer:** Billed on actual **outbound Internet data volume**, while configured **peak bandwidth** is only the speed cap allowed, not billed GB; peak does not guarantee dedicated bandwidth.
- For a **static public IPv4 directly attached to ECS**, ECS documentation states **inbound Internet data transfer is free** and outbound is billed per the chosen method. That is the **rule for static public IPv4 paths**—do not extrapolate identically to every network product.
- If ECS accesses the Internet via **EIP, NAT Gateway, or IPv6**, check the **billing rules of that specific product**. Avoid applying the "ECS static IP" label to an EIP/IPv6 or NAT.

**Example:** An instance has prepaid compute but serves a file-download endpoint generating 200 GB of egress via a pay-by-traffic static public IP. The bill may show the compute purchase in the purchase month and the traffic charge in the usage month. ECS is not re-billing vCPU.

### 5.2. Snapshots Do Not Disappear When an Instance Stops

Stopping an ECS instance may change/reduce compute fees depending on instance type and stop mode, but **retained cloud disks, snapshots, and networking resources** can still incur charges. Resolving bills requires inspecting each resource's state: disks, EIP, public bandwidth, snapshots, custom images, and data transfer—not just the Stop button in the ECS console.

### 5.3. Checklist for Investigating "ECS Cost Increase"

1. Filter ECS product and instance ID by billing month/day.
2. Check whether **instance-hours** increased or **disk/IOPS/snapshot GB** increased.
3. Check for instance resize events, added ESSDs, enabled snapshot policies, and custom image creation.
4. If networking rose, verify whether **static public IP or EIP/NAT** is used, since the billable item may sit under another product.
5. Cross-check deployment changes, ECS node increases from autoscaling, image pulls, and network egress from request logs.
6. Never delete an instance solely because of a bill: check owner, RDS dependencies, business SLOs, and backups/retention.

## 6. EIP and CDT: Counting Internet Bytes Under the Right Product

### 6.1. EIP Can Have Multiple Billing Lines

An **Elastic IP Address (EIP)** provides a public IP attachable to supported resources. Billing depends on payment/bandwidth method:

| Mode | Typical Charges | Notes |
| --- | --- | --- |
| EIP pay-as-you-go, **pay-by-data-transfer** | Outbound Internet GB and EIP configuration/retention fee if applicable | Inbound free per EIP rules; peak bandwidth is not GB pricing |
| EIP pay-as-you-go, **pay-by-bandwidth** | Bandwidth capacity fee over time and EIP config fee if applicable | Cost is not linearly proportional to actual GB |
| EIP subscription, pay-by-bandwidth | Prepaid package/term charge | Check add-ons and connected products |

Not seeing EIP data transfer charges on the EIP bill **does not prove transfer is free**: depending on account upgrade status, transfer charges may be recorded under **CDT**. Also do not assume EIP fees include ALB/NAT service processing.

### 6.2. What Is Cloud Data Transfer (CDT)?

**Cloud Data Transfer (CDT)** is a service that **unifies billing** for data transfer across eligible products. Per CDT documentation updated September 2026:

- CDT bills **pay-as-you-go** for Internet transfer and **inter-region transfer** of supported products.
- Internet traffic across certain products is **aggregated by region** for tiered pricing; inter-region transfer follows separate rules and does **not** use Internet tiers.
- Some products meter **outbound traffic**, while others meter the **dominant direction**. Never apply one universal formula to all CDT charges.
- CDT **only handles data transfer billing**; bandwidth configuration, instances, and throttling remain in the ECS/EIP/CEN/GA consoles.
- Whether a specific service uses CDT depends on **upgrade/enablement** status and product support roadmap. Do not assume enabling one service in CDT automatically switches all resources and bandwidth modes.
- For Internet transfer, 2026 CDT documentation mentions **regional free quotas** and pricing tiers; these rules have conditions, so verify CDT/region status, usage, and billable items before factoring free quotas into budgets.

**Key point:** After upgrading to CDT, bills can shift from product `EIP` or `ECS outbound` to product `CDT` for the same **transfer type**, while EIP configuration or ALB instance fees stay under their original products. Never celebrate "EIP dropped this month" while ignoring a CDT increase; always sum the full **network cost group**.

### 6.3. Inbound vs. Outbound: Always Take the Perspective of the Billed Resource

| Flow | Perspective | Assessment |
| --- | --- | --- |
| User uploads file to ECS public IPv4 | **Inbound to ECS** | Static ECS public IPv4 inbound is typically not billed per Internet GB, though other service fees may apply |
| User downloads 2 GB from ECS public IPv4 | **Outbound from ECS** | May be billed per bandwidth/traffic method |
| ECS app calls partner API via EIP/NAT | Outbound request and inbound response through gateway | Check EIP/CDT/NAT metering; do not assume bidirectional byte sum equals Internet outbound |
| Client downloads file from OSS Internet endpoint | **Outbound from OSS to Internet** | May incur OSS Internet outbound fee and OSS request fee |
| CEN transfers data from Region A to B | **Inter-region** | Check CDT/CEN billing and which traffic direction is metered |

**Never take NIC RX+TX and multiply by an Internet GB rate.** The OS counts private VPC traffic, loopback, retries, retransmissions, and both directions, whereas billing applies to specific directions/metering points/units per product. Match the metric to the exact billable item.

## 7. NAT Gateway and ALB: Processing Fees Are Not Internet Transfer Fees

### 7.1. NAT Gateway Has Both Service and Network Layers

For **Internet NAT Gateway**, per documentation updated October 2026:

1. **Instance fee:** hourly fee for maintaining the NAT Gateway.
2. **Capacity Unit (CU) fee:** traffic processing fee through NAT, per the product's CU metering.
3. **EIP/data transfer fee:** if NAT accesses the Internet via EIP, Internet outbound is billed per the EIP/CDT/bandwidth method.

Thus, an ECS workload calling partner APIs through NAT can increase both **NAT CU** and **EIP/CDT outbound**. These are two separate pricing layers. NAT instance fees appear even with low traffic; CU rises as processed data volume increases.

Current NAT Gateway docs specify **CU billing based on processed traffic** effective late September 2025; when reviewing older bills, verify the rules in force for each period. Do not use old new-connection/concurrent-connection CU rules to explain current CU without checking dates.

**Do not equate all NAT bytes with Internet outbound:** NAT gateways can meter bidirectional traffic processed, whereas EIP/CDT Internet transfer typically bills outbound. Their metering points differ.

### 7.2. Application Load Balancer (ALB)

For a public ALB:

| Component | Mechanism | Analysis |
| --- | --- | --- |
| **ALB instance fee** | Hourly instance existence fee | Increases when adding ALBs or running them longer |
| **ALB LCU fee** | Load Balancer Capacity Unit reflecting multiple load dimensions | Increases with connections/requests/bytes/rules per product definition |
| **Internet data transfer** | Public ALB via EIP | May sit under EIP/CDT, not inside the ALB LCU fee |

An **internal ALB** also incurs instance/LCU fees without generating public ALB Internet egress along that path. Switching a public ALB to private changes network fees, but requires architectural review to avoid disrupting clients.

Some architectures include WAF/CDN or multiple ALB server groups. Do not add the same traffic bytes from ALB LCU and EIP as double GB billing: LCU is a **capacity processing unit**, whereas EIP/CDT is **Internet transfer**. Both can be billed for the same request as distinct billable items.

### 7.3. Traffic Path Reference Table

| Actual Traffic Path | Bill Lines to Check | Common Misconceptions |
| --- | --- | --- |
| Internet → public ALB → ECS/ACK → response | ALB instance/LCU + EIP/CDT outbound | Backend ECS does not automatically incur its own public IP outbound fee for the same response |
| ECS → NAT → Internet API | NAT instance/CU + EIP/CDT | NAT CU is not the entire Internet GB cost |
| Client → OSS Internet endpoint | OSS requests + OSS Internet outbound | Do not attribute this fee to ECS public bandwidth |
| Cloud service → OSS internal endpoint in supported scope | OSS requests/storage; check specific network rules | Internal transfer may be free under OSS rules, while requests still bill |
| Region A → Region B via CEN/peering | CEN/CDT inter-region transfer + related link resources | Not identical to Internet outbound |
| OSS origin → CDN edge → user | OSS origin-to-CDN + CDN delivery/requests per product | Two separate transfer hops and services |

## 8. OSS: Storage, Requests, Outbound, and Replication

The **Object Storage Service Billing Overview** updated September 2026 distinguishes basic and value-added billable items. You cannot predict an OSS bill from bucket capacity alone.

### 8.1. Four Core Fee Groups

| Group | Usage Examples | Meaning |
| --- | --- | --- |
| **Storage** | GB-month storing objects by storage class and retention | Data still costs money even with zero downloads |
| **Request** | PUT, GET, LIST, and other operations by class/API | Millions of small-file requests can cost significantly despite low total GB |
| **Traffic** | Internet outbound GB; origin-to-CDN; cross-region replication | Cost of moving bytes across metered paths |
| **Value-added** | Transfer Acceleration, image processing, lifecycle, or other features | Add-on fees when features are enabled |

Use the exact **storage class** when comparing Standard/Infrequent Access/Archive/Cold Archive: colder classes can carry retrieval fees, minimum storage durations, or specific conditions. Never assume a lower GB-month rate guarantees a lower total bill.

### 8.2. Internet Endpoints vs. Internal Endpoints

- Accessing/downloading OSS via an **Internet endpoint** typically incurs an **Internet outbound traffic fee** for bytes leaving to the Internet; corresponding requests may also be billed.
- Per **OSS traffic fees** docs, outbound via an **internal endpoint** within supported internal scope **does not incur OSS Internet outbound traffic fees**, though storage and requests can still bill.
- The endpoint must match the **region and supported network scope**. Running ECS/ACK inside a VPC does not guarantee the SDK is using the internal endpoint; inspect actual endpoint configs, DNS, NAT, and logs.
- OSS **CDN origin traffic** covers CDN edges fetching data from OSS, which can carry its own fee separate from CDN delivery to end users.
- **Cross-region replication** can incur transfer fees plus destination storage and requests; do not confuse it with free intra-region traffic.

**Example:** A Java batch job on ECS downloads 1,000 files from OSS. If the SDK uses the Internet endpoint, it can trigger OSS Internet outbound even though both workloads are on Alibaba Cloud. Switching to the same-region internal endpoint can eliminate **Internet outbound fees on that path**, provided security/VPC connectivity checks pass, though it does not guarantee eliminating all OSS or unrelated NAT fees.

### 8.3. Why Can the OSS Bill Rise Even When OSS Storage Shrinks?

- Customers download more PDFs/images → **Outbound Internet GB rises**.
- A crawler or buggy retry loop sends repeated GET/LIST calls → **Request count rises**.
- Image processing or Transfer Acceleration was enabled → **Value-added items appear**.
- Cross-region replication was turned on → **Replication traffic** and destination storage rise.
- Lifecycle transitioned objects to Infrequent Access/Archive, followed by heavy reads → retrieval fees/latency arise.
- CDN is enabled with a low cache hit ratio → CDN fetches origin frequently, driving up origin traffic/requests.

Always inspect **billable item and usage quantity** to tell them apart. Total bucket GB alone cannot explain every driver.

## 9. Reading a Synthetic Bill End-to-End

To see why "total spend increased" cannot be explained by a single CPU column, inspect this example. All prices, quantities, and USD amounts are **purely for learning reconciliation**; they do not reflect Alibaba Cloud pricing in any region, exclude taxes and discounts, and exclude CDT free quotas.

### 9.1. Aggregated Bill Details by Billable Item

| Line | Product/Billable Item | Usage | **Synthetic** Unit Price | Amount (USD) | Interpretation Group |
| ---: | --- | ---: | ---: | ---: | --- |
| 1 | ECS instance capacity | 1,440 instance-hour | USD 0.08/hour | 115.20 | Compute |
| 2 | ECS cloud disks | 200 GB-month | USD 0.10/GB-month | 20.00 | Storage |
| 3 | ECS snapshots | 60 GB-month | USD 0.05/GB-month | 3.00 | Backup storage |
| 4 | ALB instance | 720 instance-hour | USD 0.01/hour | 7.20 | Network service |
| 5 | ALB capacity units | 120 LCU-hour | USD 0.04/LCU-hour | 4.80 | Processing |
| 6 | NAT Gateway instance | 720 instance-hour | USD 0.02/hour | 14.40 | Network service |
| 7 | NAT Gateway capacity units | 500 CU | USD 0.02/CU | 10.00 | Processing |
| 8 | EIP/CDT Internet outbound | 300 GB | USD 0.08/GB | 24.00 | **Data transfer** |
| 9 | OSS storage | 500 GB-month | USD 0.02/GB-month | 10.00 | Storage |
| 10 | OSS API requests | 3,000,000 requests | USD 0.0004/1,000 requests | 1.20 | Operations |
| 11 | OSS Internet outbound | 100 GB | USD 0.08/GB | 8.00 | **Data transfer** |
| 12 | Inter-region transfer | 50 GB | USD 0.04/GB | 2.00 | **Data transfer** |
| | **Synthetic Pre-Discount Total** | | | **219.80** | |

**Non-overlapping scope explanation of the sample:**

- Line 8 is Internet traffic via **EIP/CDT**, such as ALB responses and Internet calls via NAT. Do not assume the same 300 GB is also charged an extra ECS public egress fee on that same path.
- Line 11 is **direct OSS Internet outbound** along a separate download path, not part of Line 8's 300 GB. If a real flow is proxied through ECS/ALB, identify each hop and real billable item.
- Line 12 is data over a **billable inter-region link**, not Line 11's OSS Internet download hop.
- `CU` and `LCU-hour` values here are **synthetic units** for classification practice; official NAT/ALB rounding, metering points, and formulas follow specific rules.
- Real reports often have multiple lines per resource, tiered pricing, tier usage, discounts, and taxes; this table is intentionally simplified for learning.

### 9.2. Regrouping to Avoid Confusing "Network Service" with "Network Transfer"

| Allocation Group | Lines | Total USD |
| --- | --- | ---: |
| **Compute** | 1 | 115.20 |
| **Storage, including backup** | 2, 3, 9 | 33.00 |
| **Network service & processing** | 4, 5, 6, 7 | 36.40 |
| **Network/data transfer** | 8, 11, 12 | 34.00 |
| **Operations/requests** | 10 | 1.20 |
| **Total** | 1–12 | **219.80** |

Even though **ALB LCU** and **NAT CU** fluctuate with traffic, they remain **processing/service capacity fees** and should not be summed directly into "Internet outbound GB." If the question is "which costs scale with traffic," include the processing group. If the question is "what is the Internet egress bill," count only the data transfer lines for billable Internet paths.

This reading answers two distinct questions:

- **Resource/capacity cost:** How much is paid to provision compute, disks, ALB, NAT, and capacity units?
- **Data transfer cost:** How much is paid for bytes moved over the Internet/between regions per network billing rules?

Never use the term "network cost" without defining whether it means **data transfer only** or **data transfer + network service/processing**.

### 9.3. Formula for Reconciling a Line Item

Assuming flat unit pricing and no discounts yet:

~~~text
raw_charge = billed_usage_quantity * price_per_billing_unit

payable = raw_charge
          - eligible_discounts
          - resource_plan_or_savings_plan_deductions
          - eligible_coupon_deductions
          + adjustments_or_taxes_where_applicable
~~~

This formula **illustrates the principle** and must not be used to manually compute taxes/discounts as an official formula for every product. On real reports, tiers, rounding, deductions, coupons, and settlement order must be read from **the exact report fields** and that billing version's documentation. For subscriptions, a term purchase may be booked in the payment month while management cost allocation spreads it across usage months.

Example OSS requests line:

~~~text
3,000,000 requests / 1,000 requests * 0.0004 USD = 1.20 USD
~~~

Units matter: USD 0.0004 **per 1,000 requests**, not per 1 request. Misreading the unit creates a 1,000× error.

### 9.4. Sample Input CSV for Analysis Practice

~~~csv
billing_month,product,billable_item,resource_alias,quantity,unit,unit_price_usd,amount_usd,cost_category
2026-11,ECS,instance-capacity,orders-api-ecs,1440,instance-hour,0.08,115.20,compute
2026-11,ECS,cloud-disk,orders-api-disks,200,GB-month,0.10,20.00,storage
2026-11,ECS,snapshot-storage,orders-snapshots,60,GB-month,0.05,3.00,storage
2026-11,ALB,instance-fee,orders-public-alb,720,instance-hour,0.01,7.20,network-service
2026-11,ALB,lcu-fee,orders-public-alb,120,LCU-hour,0.04,4.80,processing
2026-11,NAT,instance-fee,egress-nat,720,instance-hour,0.02,14.40,network-service
2026-11,NAT,cu-fee,egress-nat,500,CU,0.02,10.00,processing
2026-11,CDT,eip-internet-outbound,orders-egress,300,GB,0.08,24.00,data-transfer
2026-11,OSS,storage,invoice-bucket,500,GB-month,0.02,10.00,storage
2026-11,OSS,requests,invoice-bucket,3000000,request,0.0000004,1.20,operations
2026-11,OSS,internet-outbound,invoice-bucket,100,GB,0.08,8.00,data-transfer
2026-11,CDT,inter-region,orders-replication-link,50,GB,0.04,2.00,data-transfer
~~~

This is a **self-constructed CSV**, not an official Alibaba Cloud export template. Column names and aliases were created for this lesson. The CSV request line records **USD/request** as `0.0000004` (equivalent to USD 0.0004/1,000 requests in the table). With real Bill Details exports, preserve **native units and billable item codes**; convert units for analysis only after archiving the raw data.

## 10. Reconciling Real Bills: Data, Keys, and Pitfalls

### 10.1. Minimum Data to Export

A sound reconciliation process saves:

- **Billing identity:** account, bill month, charge/consumption time, product, billable item code, currency.
- **Resource identity:** resource/instance ID, region, resource group/tags, and service owner where supported.
- **Metering:** usage quantity, unit, duration/period, tier, or metering method.
- **Pricing/settlement:** list price, discount, coupon/resource plan/savings plan deduction, payable amount.
- **Traceability:** export time, report version (Legacy/New), filters, file checksum or identifier.
- **Ownership:** application/service, environment, cost center, change/incident ID during root-cause analysis.

When processing exported CSVs, never aggregate solely by **resource ID**: one resource can have multiple billable items, regions, periods, and units. An analysis key might combine `billing_month + account + product + billable_item + region + resource_id + billing_period + pricing/discount attributes`, yet some reports contain multiple lines/tiers even within that group. **Preserve the provider's line ID or full exported fields** so valid lines are never dropped mistakenly.

### 10.2. A 3-Layer Verification Process

**Layer 1 — Finance / settlement:** Does the monthly payable total in Bill Overview match the final invoice? Are there taxes/discounts/credits, subscription orders, prepaid cards, or refunds? Split Bill is not used as official payment figures.

**Layer 2 — Bill Details:** Does the sum of lines for the exact account/period/currency/report version match Layer 1 after accounting for adjustments? Was any product omitted by filters? Is there a variance because the report is not yet finalized?

**Layer 3 — Resource usage:** Do major usage lines have corroborating evidence from resource configs, CloudMonitor, OSS/CDT/ALB/NAT metrics, and application logs? If they disagree, reconcile differences in **metering definitions**, sampling, time zones, late billing, tiers, and resource-plan deductions before claiming a provider billing error.

### 10.3. Distinguishing Billing Account from Resource-Owning Account

In multi-account organizations, there are **resource purchase accounts**, financial management accounts, linked accounts, and cost centers. Picking the wrong account or exporting only one child account misses charges booked at the financial management account or centrally purchased products. Determine the **consolidated billing scope** before stating "total organization cost."

For Cloud Data Transfer, a CDT line may allocate source attribution differently from the underlying resource line; inspect resource IDs/tags and split bills per feature rather than dumping all CDT onto "the network team," because a product name is not the benefiting service's name.

## 11. Finding Root Causes of Cost Increases with Verifiable Methods

### 11.1. Variance Decomposition

Total change compared to the prior period should consider at least:

~~~text
delta_cost = effect_of_usage_change
           + effect_of_unit_price_or_pricing_tier_change
           + effect_of_discount_or_plan_coverage_change
           + effect_of_resource_configuration_or_time_change
           + effect_of_accounting_adjustments
~~~

This decomposition guides investigation rather than serving as a universal accounting formula for every line. When both quantity and price change, establish a consistent rule for attributing the interaction term; do not assign the same increase to both drivers and double-count it.

An illustrative formula applicable to two flat-rate periods:

~~~text
previous_cost = previous_usage * previous_effective_unit_rate
current_cost  = current_usage * current_effective_unit_rate

usage_effect  = (current_usage - previous_usage) * previous_effective_unit_rate
rate_effect   = current_usage * (current_effective_unit_rate - previous_effective_unit_rate)
delta_cost    = usage_effect + rate_effect
~~~

Apply this only when both periods share the **exact same unit, billable item, region, usage type, and currency**. If one period involves tiered pricing/CDT/resource plans and the other does not, document the policy/coverage change separately.

### 11.2. Workflow for Investigating a 40% Increase

1. **Lock the baseline:** Same number of days as last month, or normalized per day? Compare finalized periods to finalized periods for official numbers.
2. **Split by product and item:** Compute vs. disk/snapshot vs. request/transfer vs. network processing.
3. **Sort by USD delta**, not just % delta. An item rising from USD 0.10 to USD 0.30 is +200% but matters far less than an item rising USD 300.
4. **Isolate the time window:** First day/hour usage or charges changed; convert UTC+8 to log time zones using the exact offset.
5. **Map resources:** Resource ID → app/owner/region/tag/resource group; include EIP, NAT, ALB, buckets, and cross-region links.
6. **Explain usage:** Autoscaling, user downloads, retry storms, crawlers, cache misses, backup replication, image pulls, log exports, malware/DDoS?
7. **Explain unit rate/coverage:** Exhausted resource plan, exhausted free quota, pricing tier shift, billing method change, region change, or image/license change.
8. **Correlate changes:** Git deployments, ROS/Terraform, ActionTrail, change tickets, traffic routing, and CloudMonitor metrics.
9. **Propose specific actions:** Reduce retries, cache, use internal endpoints, rightsize, adjust CDN cache policies, buy resource plans—checking functional and security impacts.
10. **Verify post-change:** Confirm metered usage drops and actual charges return to expected levels in subsequent billing cycles; never claim "savings achieved" solely because console settings changed.

### 11.3. Hypotheses to Test

| Bill Observation | Hypothesis | Corroborating Data |
| --- | --- | --- |
| ECS instance-hours rose | Autoscaler added nodes/instances or runtime extended | ECS instance list, ACK node pools, scaling events |
| EBS/ESSD charges rose | New disks or provisioned performance/IOPS/burst | Cloud disk configs, performance metrics, change tickets |
| ECS snapshot GB rose | Policy creates more points or longer retention | Snapshot history, backup plans, and sizes |
| CDT/EIP outbound rose | User downloads, API egress, image pulls, retry loop | EIP/CDT traffic, ALB logs, app traces, NAT logs if available |
| NAT CU rose while EIP outbound did not match | Higher internal/bidirectional traffic or path changed | NAT metrics and actual traffic directions |
| ALB LCU rose | Connections/requests/processed bytes/rules increased | ALB metrics, traffic, listener configs |
| OSS request fees rose while Internet GB stayed flat | Many small GET/LIST calls, crawler, or retries | OSS access logs, SDK retries, CDN cache hit ratio |
| OSS Internet outbound rose | SDK uses Internet endpoint or heavy user downloads | OSS endpoint access logs, object downloads |
| Inter-region cost rose | Backup/replication, batch copy, or CEN traffic | Replication tasks, routes, transfer logs |
| Payable rose while raw usage stayed flat | Discount expired, resource plan exhausted/mismatched, coupon expired | Deduction/coverage/discount fields |
| Fees appear under CDT while EIP network fees dropped | Billing path transitioned to CDT | CDT upgrade status and Bill Details in both products |
| ECS stopped yet spend did not reach 0 | Disks/EIP/snapshots/NAT still exist | Resource inventory, billing items, attached resources |

### 11.4. When to Suspect Abuse or a Security Incident

A sudden outbound spike may stem from legitimate traffic, a marketing campaign, backups, or bots; it could also indicate DDoS, compromised credentials, data exfiltration, or API abuse. On anomalous increases:

- Trace request sources via WAF/ALB/OSS logs, egress destinations, and timestamps.
- Check RAM/ActionTrail changes, Security Center alerts, and object/bucket exposure.
- **Never conclude the account was breached** from the bill alone; verify evidence.
- If substantiated, trigger Incident Response: contain traffic/credentials, preserve logs, and coordinate budget alarms with on-call.

## 12. Allocating Costs by Team and Application

### 12.1. Establishing an Ownership Convention

Suggested tags:

| Tag | Example | Purpose |
| --- | --- | --- |
| `environment` | `production` | Separate prod/staging/dev |
| `application` | `orders-api` | Group by application |
| `owner_team` | `commerce-platform` | Team receiving alerts and optimization decisions |
| `cost_center` | `commerce-ops` | Chargeback/showback |
| `business_service` | `order-processing` | Business linkage |
| `managed_by` | `ros` or `terraform` | Identify valid change path |
| `criticality` | `tier-1` | Prevent accidental deletion of critical resources |

This is an internal convention, not a mandatory Alibaba Cloud tag set. Not every resource type supports tagging or tag-based billing allocation. Separate allocation methods may be needed for shared items like NAT, ALB, CEN, CDN, or backup vaults.

### 12.2. Cost Allocation Tags and Split Bill

In **Expenses and Costs → Cost Allocation → Cost Allocation Tags**, you can enable eligible tag keys for viewing and splitting costs. Per 2026 **Cost Allocation Tags** documentation, enabling a tag does not retroactively update all historical reports; data has latency, and **split bill** products have their own update behaviors.

**Workflow:**

1. Define tag keys/values jointly with finance, platform, and service owners.
2. Apply tags via IaC, service catalogs, and governance permissions, restricting invalid values.
3. Enable cost allocation tags in billing where supported.
4. Enable **Split Bill** if not yet enabled, and wait for data generation per documentation.
5. Audit the share of **unallocated costs** and products lacking automatic allocation.
6. For shared costs, declare internal rules: by GB, requests, workload count, cost center, or business ratio, with documented math.
7. Review conflicting allocations monthly; do not assume a resource tag always reflects the true cost owner.

**Split Bill does not replace Bill Overview for payment.** Allocation data supports internal governance; if totals diverge due to timing or versions, wait for finalization and check data sources.

### 12.3. Shared Costs and Fair Allocation

Suppose one NAT Gateway serves three applications:

- App A accounts for 70% of processed traffic, B for 20%, and C for 10% per reliable logs/metrics.
- **NAT CU** can be split by processed traffic share, while the NAT instance fee splits by budget ownership/business priority.
- **EIP/CDT outbound** should be split by attributable Internet egress where measured; do not mechanically reuse NAT CU ratios if direction and metering differ.
- If accurate measurement is unavailable, report **shared/unallocated** with confidence levels; never fabricate numbers to force a 100% split.

A low-request service holding personal data may require multi-AZ/security/backups and thus carry a high cost floor. "Expensive" does not mean "wasteful" when it sustains SLOs or compliance.

## 13. Forecasting, Budgeting, and Controlling Cost Spikes

### 13.1. Choosing the Right Forecasting Units

Instead of forecasting solely from last month's total, model by workload drivers:

~~~text
monthly_compute_cost ≈ instance_hours * instance_effective_rate

monthly_storage_cost ≈ average_stored_GB * applicable_storage_rate

monthly_transfer_cost ≈ billable_outbound_GB * effective_transfer_rate

monthly_request_cost ≈ billable_request_units * applicable_request_rate
~~~

These formulas illustrate simple unit pricing; usage may involve tiers, resource plans, or minimum durations. For ALB/NAT/ACK and serverless services, also include **service processing capacity and per-operation costs**.

**Workload forecasting example:** If PDF invoice downloads from OSS double while total stored GB stays constant, **Internet outbound** forecasts can rise sharply while **storage** does not necessarily double. If small requests increase GET counts while total bytes stay flat, **request** fees change while transfer fees barely move.

### 13.2. Proactive Monitoring

- Set budgets by **account/project/application** and separately for **network transfer** on variable workloads.
- Use Alibaba Cloud Budget/Cost Alerts where supported, combined with CloudMonitor/SLS/ARMS for workload indicators.
- Alert on **daily USD delta**, **usage GB/hour**, and **abusable line items**.
- Set alerts prior to resource plan/quota exhaustion or billing tier thresholds.
- When reporting near-real-time estimates, display **data freshness** and billing latency.
- Link alerts to owners and incident runbooks; never auto-delete production resources when budgets are exceeded.

An `outbound GB +200%` alert is not sufficient reason to cut an application's Internet access; distinguish legitimate business demand, deployment rollouts, partner APIs, and anomalous traffic.

## 14. Optimizing Costs Without Breaking the Service

### 14.1. Matching Actions to Cost Categories

| Cost Group | Conditional Optimization Option | Mandatory Checks |
| --- | --- | --- |
| Compute | Rightsize instances, autoscaling, reservations/commitments for steady usage | CPU/memory p95, latency, HA capacity |
| Disk/snapshot | Delete verified unused disks, tune retention, optimize storage class | Backups/RPO/RTO, required data retention, owner approval |
| EIP/CDT egress | Shrink payloads, compress, cache, avoid unnecessary Internet endpoints | Correct endpoint, security, latency, and routing |
| NAT CU | Cut wasted requests/retries/bytes, use private links where appropriate | Quotas, NAT logs, egress paths, and service connectivity |
| ALB LCU | Optimize request/connection reuse, architecture, edge/CDN caching | SLO, WAF, listener rules, availability |
| OSS storage | Lifecycle and storage classes matching access frequency | Retrieval fees, minimum storage duration, retention/legal hold |
| OSS requests | Sensible batching, index/metadata caching, cut repetitive GET/LIST polling | Consistency, invalidation, latency, and correctness |
| OSS Internet outbound | Effective CDN/caching, internal endpoints for eligible ECS, compression | Cache hit, origin cost, security, total CDN cost |
| Inter-region | Sync only needed data, compress/batch/delta sync | RPO/RTO, compliance, disaster recovery |
| Resource plans | Select plans covering exact billable items and regions | Coverage/utilization, expiry, overage, lock-in |
| Idle test resources | TTLs, approved cleanup, owner tags | Never delete backups/DR or environments with active dependencies |

**Optimizations require hypotheses and measurement.** For example, switching an app to an OSS internal endpoint can remove OSS Internet outbound on supported internal paths, yet if requests/replication/storage dominate the bill, total spend may not drop as hoped. After any change, inspect the exact billable item lines in subsequent cycles.

### 14.2. Never Shift Cost to Another Line and Call It "Savings"

A change might cause:

- OSS Internet egress to drop, while CDN egress and CDN cache refreshes rise.
- ECS public network fees to drop, while NAT instance/CU and EIP fees rise.
- Subscription cash outlay in the purchase month to rise, while **amortized cost per usage hour** drops.
- RDS backup/storage fees to rise, while data-loss risk drops and RTO meets SLO.
- Instance count to drop while latency/error rates rise due to insufficient capacity.

Optimization reports must compare **total cost of ownership (TCO)** within the same scope alongside application **quality metrics**. A "USD 15 egress saving" is not a net saving if it adds USD 20 elsewhere in the same flow.

## 15. Lab Exercise: Reading a Synthetic Bill and Identifying Root Causes

**Prompt:** You are a platform engineer notified that "the `commerce-prod` bill rose sharply in November 2026." Using the synthetic table/CSV in Section 9 and an additional delta dataset, categorize charges, isolate network data transfer, identify service-processing costs, and propose verification steps. Do not use real organizational billing data.

### 15.1. Scenario Dataset

Assume compared to the prior month:

| Line | Prior Month (USD) | Current Month (USD) | Hypothetical Signal |
| --- | ---: | ---: | --- |
| ECS instance capacity | 115.20 | 115.20 | Instance count and hours unchanged |
| ECS disks + snapshots | 21.00 | 23.00 | Additional snapshots created |
| ALB instance + LCU | 10.00 | 12.00 | Slight traffic increase |
| NAT instance + CU | 17.40 | 24.40 | Batch job began calling external API |
| EIP/CDT Internet outbound | 12.00 | 24.00 | Internet traffic doubled |
| OSS storage + requests | 10.20 | 11.20 | Storage steady, requests increased |
| OSS Internet outbound | 4.00 | 8.00 | File downloads increased |
| Inter-region traffic | 1.00 | 2.00 | Replication increased |
| **Total** | **190.80** | **219.80** | **Increased USD 29.00** |

These numbers are **synthetic** and do not match the introductory scenario's 40% increase. In this dataset, the delta is **USD 29.00** on a prior total of USD 190.80. Learners must explain both **dollar impact** and **causes**, avoiding reporting only "CDT jumped 100%" while ignoring other items.

### 15.2. Tasks

1. Classify each line into compute, storage, network service/processing, data transfer, or operations.
2. Calculate **total data transfer cost** from Section 9's table (EIP/CDT, OSS outbound, inter-region only) and its share of the total.
3. Explain why ALB LCU and NAT CU **should not** be added to Internet transfer GB.
4. From the month-over-month table, rank the top three cost-increasing items by **USD delta**, not just %.
5. Propose an investigation path for each rising item: which Bill Details filters, metrics/logs, and resource IDs/regions?
6. Distinguish **EIP billing migrating to CDT** from an actual rise in outbound Internet traffic.
7. Design a time-series **usage** variance report and convert UTC+8 to log time zones.
8. Create a plan to reduce one charge without hurting p95 latency, availability, or security.
9. Identify at least two reasons "total payable increases" even when actual transferred bytes **did not** increase.
10. Draft a runbook for anomalous egress caused by bots, retry storms, or security incidents.

### 15.3. Sample Investigation Output

~~~yaml
# Internal exercise YAML, not an Alibaba Cloud billing API.
investigation_id: COST-202611-ORDERS
billing_scope:
  account_alias: commerce-prod
  billing_month: "2026-11"
  report_version: "Bill Details: verified per account"
  bill_timezone: "UTC+08:00"
  application_timezone: "UTC+07:00"

finding:
  product_group: "EIP/CDT Internet outbound"
  billable_item: "pay-by-data-transfer"
  previous_amount_usd: 12.0
  current_amount_usd: 24.0
  delta_amount_usd: 12.0
  suspected_change: "new batch export / application retries"
  confidence: "needs-evidence"

evidence_to_collect:
  - "Bill Details resource IDs, region, billing periods"
  - "CDT/EIP outbound traffic metrics"
  - "NAT processed traffic & batch job logs"
  - "Deployment change / ActionTrail timeline"

owner_team: commerce-platform
proposed_action: "verify traffic sources; limit redundant retries"
success_measure: "lower billable outbound GB with unchanged business SLO"
risk: "do not block legitimate customer downloads"
~~~

A `suspected_change` hypothesis is not yet a confirmed root cause. Close the investigation only when usage metrics, traffic paths, and change timestamps align; if the bill is not finalized, mark it as a **preliminary finding**.

### 15.4. Acceptance Criteria

- Distinguish **billable item, usage quantity, billing unit, pricing method, and payable**.
- Accurately read resource, network processing, and data transfer lines without double-counting.
- Correctly calculate the synthetic USD 219.80 bill total and USD 34.00 transfer group.
- Provide a delta table, testable hypotheses, and links to corroborating evidence sources.
- State report scope/version, account, region, currency, time zone, and finalization status.
- Distinguish Subscription/Pay-as-you-go, pay-by-bandwidth/pay-by-traffic, resource plans, and CDT.
- Include at least one optimization with owner, security/availability controls, and savings verification criteria.
- Exclude real account data, resource IDs, invoices, or credentials.

## 16. Common Mistakes

1. **Treating total ECS cost as VM compute only:** Ignoring disks, snapshots, images, and public bandwidth.
2. **Assuming subscriptions include all network fees:** Outbound, EIP/NAT/ALB, or add-ons can still bill.
3. **Ignoring the billable item:** The same product name covers multiple usage types and unit prices.
4. **Summing GB across different dashboards:** The same traffic is counted across layers, while billing follows specific rules.
5. **Equating LCU/CU with Internet outbound GB:** Processing services and data transfer are metered differently.
6. **Missing that CDT became the transfer biller:** Seeing EIP drop while CDT rises and misreporting.
7. **Applying outbound-only rules to all CDT products:** Some transfers meter dominant direction.
8. **Reading peak bandwidth as transferred volume:** Mbps is speed; GB is volume.
9. **Using OS RX+TX to estimate Internet fees:** Includes private traffic, retries, and different metering points.
10. **Assuming OSS only bills storage:** Forgetting requests, outbound, origin-to-CDN, cross-region replication, and retrieval.
11. **Thinking internal endpoints make all OSS usage free:** Requests and storage can still bill.
12. **Assuming stopped resources cost nothing:** Disks, snapshots, EIPs, backups, and NATs can keep billing.
13. **Comparing an unfinalized current bill with last month's finalized bill without noting it:** Leads to false conclusions.
14. **Ignoring the UTC+8 billing time zone:** Misaligns deployment dates.
15. **Mixing subscription cash outflows with unamortized pay-as-you-go usage:** Distorts comparisons during purchase/renewal months.
16. **Treating Split Bill as the official payment invoice:** It serves internal allocation and has latency.
17. **Filtering resource group in new Bill Details and concluding data is missing:** Resource group may live in Split Bill.
18. **Charging all shared NAT/CDT fees to one team:** Fails to reflect actual beneficiaries.
19. **Overlooking exhausted/expired resource plans:** Steady usage causes payable charges to jump.
20. **Optimizing a single bill line while raising TCO or hurting SLOs:** CDN, NAT, traffic tiers, and processing fees interact.
21. **Failing to record data sources and filters:** Makes next month's reconciliation irreproducible.
22. **Concluding data exfiltration solely from higher egress:** Requires log, audit, and investigative evidence.

## 17. Alibaba Cloud Reference Documentation

The documents below were checked at authoring time; pricing and rules vary by region, billing version, payment method, edition, and time:

- [Expenses and Costs — View and analyze bills](https://www.alibabacloud.com/help/en/user-center/bill-view): Monthly Bill, Bill Details, Split Bill, new versions, and bill latency.
- [Expenses and Costs — Billing overview](https://www.alibabacloud.com/help/en/user-center/product-overview/quickly-understand-alibaba-cloud-billing): how to read bills and aggregate by product/resource.
- [Expenses and Costs — New bill fields](https://www.alibabacloud.com/help/en/user-center/v2-version-bill-field-description): billable items, usage, discounts, and field changes.
- [Expenses and Costs — Split bill details](https://www.alibabacloud.com/help/en/user-center/splitting-bill): allocation by resource/tag and internal allocation purpose.
- [Expenses and Costs — Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown): amortization/resource-level cost in the new version.
- [Expenses and Costs — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label): enabling tags and data latency.
- [Expenses and Costs — Amortized cost](https://www.alibabacloud.com/help/en/user-center/amortized-cost): spreading upfront payments over time.
- [ECS — Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview): instances, disks, snapshots, images, and public bandwidth.
- [ECS — Public bandwidth billing](https://www.alibabacloud.com/help/en/ecs/public-bandwidth): static public IPv4 and pay-by-bandwidth/pay-by-traffic.
- [ECS — View billing details](https://www.alibabacloud.com/help/en/ecs/view-billing-details): pay-as-you-go items even on subscription ECS.
- [EIP — Billing](https://www.alibabacloud.com/help/en/eip/billing-overview): EIP data transfer, bandwidth, and configuration fees.
- [CDT — Billing overview](https://www.alibabacloud.com/help/en/cdt/billing-1): pay-as-you-go, metering direction, and supported product groups.
- [CDT — What is Cloud Data Transfer](https://www.alibabacloud.com/help/en/cdt/product-overview/what-is-cdt/): aggregating Internet fees, service upgrade distinctions, and regional rules.
- [CDT — Inter-region data transfer](https://www.alibabacloud.com/help/en/cdt/inter-region-data-transfers): CEN/peering/GA paths and inter-region billing.
- [NAT Gateway — Billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing): instance fee, CU fee, and separate EIP.
- [ALB — Billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules): ALB instance fee, LCU, and EIP Internet transfer.
- [OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview): storage, requests, Internet transfer, and value-added items.
- [OSS — Traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees): Internet/internal network, CDN-origin, and cross-region replication.
