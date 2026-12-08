# Estimating Bandwidth and Data Transfer Costs in Alibaba Cloud VPC

When deploying applications on Alibaba Cloud, a system that performs well in a test environment can still hit network bottlenecks or generate a large bill once real users arrive. Two questions must be answered before moving a service into production: **how much bandwidth is required at peak load?** and **which products will traffic traverse, and where is it billed?**

This lesson belongs to the **VPC Networking Fundamentals** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. The concepts apply to applications running on ECS, ACK/containers, and Function Compute, connecting to RDS and OSS, distributing traffic via load balancers, accessing the Internet via NAT Gateway or EIPs, and connecting multiple VPCs/regions via VPC peering or Cloud Enterprise Network (CEN). A sound plan must simultaneously satisfy performance, scalability, observability, network access control, and cost governance.

> **Scope:** this lesson focuses on engineering estimation and **billable components**; hypothetical rates must not be treated as official Alibaba Cloud pricing. Prices, limits, free quotas, service types, and regional availability can change; always verify on the billing/pricing and product-creation pages for your exact account and region before approving a budget.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **bandwidth (Mbps/Gbps)**, **data transfer volume (GB/TB)**, **PPS**, latency, and concurrent connections, and convert units accurately.
2. Map data flows and identify **same-region internal**, **cross-VPC**, **inter-region**, and **Internet inbound/outbound** traffic.
3. Estimate average bandwidth, peak bandwidth, safety headroom, and monthly data transfer from load forecasts or measured telemetry.
4. Enumerate cost layers across **EIP, Internet NAT Gateway, ALB, CEN, VPC peering, OSS, and VPC Flow Logs** without double-counting any item.
5. Turn forecasts into a budget table with formulas, assumptions, and alert thresholds, and reconcile estimates against CloudMonitor, flow logs, and actual bills.

## 2. VPC Is a Private Network; Charges Do Not Arise Only from VPC

**Virtual Private Cloud (VPC)** is a region-isolated logical network. A VPC contains zone-bound **vSwitches**, route tables, security groups, network ACLs, and resources using private IPs. Creating a VPC, vSwitches, and many foundational network components may be free, yet **services running inside the VPC** carry their own pricing schedules.

~~~mermaid
flowchart TB
    subgraph Region["Region: ap-southeast-1 (Singapore)"]
      subgraph VPC["VPC orders-prod"]
        LB["Public ALB"]
        APP["ECS / ACK API"]
        DB["Private RDS"]
        NAT["Internet NAT Gateway + EIP"]
        APP -->|"private traffic"| DB
        LB -->|"private traffic"| APP
        APP -->|"SNAT outbound"| NAT
      end
      OSS["OSS: internal endpoint"]
      APP -->|"same-region internal"| OSS
    end
    USER["Internet Users"] -->|"HTTPS"| LB
    NAT -->|"Internet outbound"| EXT["Third-party API"]
    APP -.->|"VPC peering / CEN"| REM["VPC in another region"]
~~~

In this model, a single request may:

- Traverse a **public ALB**: ALB incurs instance/LCU fees; outbound Internet traffic may incur accompanying EIP fees.
- Travel from **API to RDS** over private IPs: same-region internal data transfer typically has no separate transfer fee, though **ECS and RDS** still incur compute, storage, and I/O fees per service.
- Travel from **ECS to OSS** using a **same-region internal endpoint**: incurs no OSS Internet outbound fee, yet still incurs OSS storage and request fees.
- Traverse **NAT Gateway to an external API**: incurs NAT Gateway fees plus EIP Internet outbound fees on the NAT's EIP.
- Travel to a **VPC in another region**: may incur CDT/inter-region transfer fees alongside interconnect and traffic-processing fees depending on VPC peering vs. CEN.

**There is no single blanket rule like "every byte inside a VPC is free."** Charges depend on the **actual path** and the **products processing the traffic**.

## 3. Distinguishing Transfer Volume from Transfer Rate

| Quantity | Unit | What It Reflects | Used For |
| --- | --- | --- | --- |
| **Bandwidth / Throughput** | Mbps, Gbps | Bits transferred per second | Sizing EIP caps, ECS instances, ports, and inter-region links |
| **Data transfer volume** | GB, TB/month | Total bytes transferred in a billing period | Estimating pay-by-data-transfer, CEN volume, OSS egress |
| **Packet rate** | PPS (packets/second) | Packets per second | Identifying bottlenecks with small packets and high concurrency |
| **New connections** | Connections/second | New sessions opened per second | Sizing NAT/ALB and middleboxes |
| **Concurrent connections** | Active connections | Simultaneously open sessions | Evaluating state tables and LCUs |
| **Latency** | ms | Transit and processing delay | Assessing UX, timeouts, cross-zone/cross-region architecture |

**Bits vs. Bytes:** 1 Byte = 8 bits; 100 Mbps is **100 megabits per second**, not 100 megabytes per second. Sustained ideal transfer at 100 Mbps yields at most ~12.5 MB/s or **45 GB/hour** in decimal units, before subtracting protocol overhead and system limits.

**GB vs. GiB:**

- 1 GB (decimal) = 1,000,000,000 Bytes; 1 MB = 1,000,000 Bytes.
- 1 GiB (binary) = 1,073,741,824 Bytes; 1 MiB = 1,048,576 Bytes.
- Some services display GB while defining it as 2^30 Bytes. For instance, NAT Gateway docs describe 1 GB of processed traffic as 2^30 Bytes when metering CUs. **Use the exact convention published on each billing page**; avoid mixing GB and GiB when reconciling bills.

### 3.1 Basic Conversion Formulas

Using decimal conventions:

~~~text
Volume_GB = Total_bytes / 1_000_000_000

Average_Mbps = Volume_GB × 8_000 / Total_seconds

Volume_GB = Average_Mbps × Total_seconds / 8_000

Daily_GB_at_constant_B_Mbps = B × 86_400 / 8_000
~~~

Example: **200 GB sent outbound over 24 hours**:

~~~text
200 GB/day × 8_000 / 86_400 seconds
≈ 18.52 Mbps average
~~~

An **average rate of 18.52 Mbps does not mean a 20 Mbps pipe is sufficient**: traffic may concentrate heavily into a single hour, minute, or burst of seconds. Peak bandwidth and congestion tolerance dictate actual provisioning.

### 3.2 Application Payload vs. Wire Traffic

Business payload bytes can differ from bytes measured on a network interface due to HTTP/TLS/TCP/IP headers, handshakes, keep-alives, retries, retransmissions, health checks, and logs/metadata. Overhead ratios vary across video, images, compressed payloads, and tiny packets. Therefore:

1. Build an initial forecast from **business volume** (request rates, request/response sizes, sync volumes).
2. Add a multiplier for **overhead and retries** grounded in real measurements or explicitly stated assumptions.
3. Reconcile against **metrics of the exact billable resource**—such as EIP `InternetOut`, NAT processed traffic, ALB LCU, or CEN transit router traffic—since each product applies its own metering rules.

## 4. Classifying Paths to Determine Charges

| Data Flow | Example | Data Transfer Fee to Check | Other Potential Charges |
| --- | --- | --- | --- |
| Same VPC, same region via private network | ECS ↔ ECS, ECS → RDS | Typically **no separate intra-region transfer fee** | ECS/RDS compute/storage, instance caps & performance |
| Different zones, same region, via private network | ECS zone A → ECS zone B | Intra-region ECS traffic typically has no separate data transfer fee | Cross-zone instance bandwidth limits; intermediate services |
| ECS → OSS same region, internal endpoint | ECS reads OSS objects | No **OSS Internet outbound** fee | OSS requests, storage, data processing |
| ECS → OSS via public endpoint | ECS downloads objects over Internet | Check **OSS Internet outbound** fee and path | OSS requests, egress on other hops if any |
| **Same-region** VPC peering | VPC A ↔ VPC B | Creating and using same-region peering is **free** under current VPC policy | Source/target service charges |
| **Cross-region** VPC peering | Singapore ↔ Tokyo | **CDT** bills **outbound** volume per source region | Source/target service charges |
| CEN Enterprise Edition Transit Router | Multiple VPCs/regions | Hourly connection fees, per-GB data processing fees, and inter-region traffic/bandwidth fees | Connected resource charges |
| EIP pay-by-data-transfer | ECS serves responses to Internet users | Bills **Internet outbound GB**; inbound typically free | EIP configuration / retention fee if applicable |
| EIP pay-by-bandwidth | Port with reserved bandwidth | Bills **configured bandwidth** and duration rather than actual GB | Contract/plan-specific EIP charges if any |
| Internet NAT Gateway + EIP | Private workloads calling external APIs | NAT instance + **NAT CU for processed traffic** + **EIP outbound** | Other product charges along the path |
| Public ALB | Internet client → ALB → ECS | ALB instance + LCU + EIP/public Internet outbound | ECS, CDN/WAF if used |
| VPC Flow Logs / Traffic Mirroring | Observing ENI traffic | Log generation, log storage/analysis, or mirror session/traffic fees | Simple Log Service, analytics tools |

**Three common points of confusion:**

1. **Same-region VPC peering** and **CEN Enterprise Edition** are **two distinct products**. Same-region peering is free, whereas CEN Enterprise Edition transit routers can charge connection and data-processing fees even when VPCs share the same region.
2. Free **Internet inbound** on pay-by-traffic EIPs does **not** mean **all bytes entering NAT** are free: NAT meters CUs on processed traffic across both inbound and outbound directions.
3. **Private IPs/internal endpoints** avoid certain Internet transfer charges, yet flows passing through ALB, NAT, CEN, or other services still incur fees per each product's rules.

## 5. Step-by-Step Bandwidth Estimation from Application Load

A reliable estimate begins with a **list of flows**, rather than picking one aggregate Mbps number for the entire VPC.

### Step 1 — Build a Traffic Matrix

Record these fields per flow:

| Field | Purpose |
| --- | --- |
| Source / destination | Sending and receiving services, VPC, account, region, zone |
| Endpoint / path | Private IP, internal endpoint, public EIP, NAT, ALB, peering, CEN |
| Data direction | Separate outbound and inbound, especially where billing is unidirectional |
| Workload driver | Requests/sec, object counts, file sizes, replication frequency |
| Average payload | Request and response sizes, compression or cache hit rates |
| Peak shape | Peak-to-average ratio, busy hours, short bursts |
| Growth | User, request, and data growth rates |
| Billing meter | Outbound GB, provisioned Mbps, NAT CU, ALB LCU, connection hours |
| Evidence | CloudMonitor metrics, traffic logs, bill line items, app stats |

Do not blindly multiply all traffic by node count: account for **load balancing** splitting traffic, **fan-out** amplifying traffic, and **replication** adding extra streams.

### Step 2 — Calculate Volume from Workloads

Suppose an API serves **1,000,000 requests/day**, with an average outbound response size of **200 KB** (decimal convention: 1 KB = 1,000 Bytes), excluding protocol overhead.

~~~text
Daily Internet outbound
 = 1,000,000 requests/day × 200 KB/request
 = 200,000,000 KB/day
 = 200 GB/day

30-day Internet outbound
 = 200 × 30 = 6,000 GB ≈ 6 TB (decimal)
~~~

If each upload request averages 1 KB, app inbound is **1 GB/day**; that does not offset the 200 GB outbound under outbound-metered EIP billing. If a CDN caches 70% of responses, only 30% hit the origin—**though CDN and origin charges must then be added per actual product pricing**.

### Step 3 — Derive Bandwidth from Volume

~~~text
Average Mbps = 200 × 8,000 / 86,400 ≈ 18.52 Mbps

Assumed Peak Mbps = Average Mbps × 8
                  ≈ 148.15 Mbps

Target Mbps with headroom = Peak Mbps × 1.25
                          ≈ 185.19 Mbps
~~~

In this example, you might **evaluate roughly 200 Mbps as a starting configuration** for the outbound pipe, subject to resource caps and billing mode. The **8× peak factor** and **25% headroom** are **exercise assumptions** and must be calibrated against actual P95/P99 telemetry, bursts, and disruption tolerance. Entering `200` in a config field does not guarantee 200 Mbps throughput: verify ECS instance limits, EIP, NAT, ALB, routes, and remote receiver limits.

### Step 4 — Check Every Bottleneck Along the Path

**Actual application throughput is bounded by the weakest link on the path**:

~~~text
Actual throughput ≤ min(
    sender limit,
    ECS baseline/burst network bandwidth,
    PPS and connection limits,
    NAT / ALB / EIP / route caps,
    inter-region limits if any,
    receiver limit,
    real network conditions
)
~~~

- ECS instances have **network baseline/burst bandwidth** and PPS limits per instance type; summing multiple ENIs remains bounded by the instance's cap.
- Small packets generate far more PPS than the same byte volume sent in large packets. Services with many tiny requests can hit PPS/connection limits **before** saturating Mbps.
- Cross-zone links can have different bandwidth traits than same-zone links; cross-region links add latency and connection constraints.
- High RTT, TCP window limits, stream concurrency, connection caps, retries, and app processing delays can all push real throughput below nominal bandwidth ratings.

### Step 5 — Forecast Growth and Worst-Case Scenarios

Model at least three scenarios:

| Scenario | Load Level | What to Calculate |
| --- | --- | --- |
| **Base** | Current average traffic | Monthly charges and typical hourly bandwidth |
| **Peak** | Busy hours, campaigns, batch/sync jobs | Peak Mbps/PPS/connections and throttling risk |
| **Growth** | 1.5× or 2× future traffic | Projected charges, limits, and when scaling is needed |

When stating growth rates, document them explicitly as business assumptions. **Never substitute a monthly average for 1-minute or sub-minute peak measurements.**

## 6. Cost Models: From Data Flows to Bill Line Items

### 6.1 EIP and Internet Egress

Under **EIP pay-by-data-transfer**, basic transfer fees usually apply to **outbound GB**, while inbound is free. Rates vary by region, line type, CDT, network tier, and traffic plans. EIPs can also incur **address configuration/retention fees** depending on association state and purchase mode.

~~~text
EIP_pay_by_traffic
  = Internet_outbound_GB × EIP_outbound_rate_USD_per_GB
  + Other_EIP_fees_if_applicable

EIP_pay_by_bandwidth
  = Provisioned_bandwidth × Bandwidth_unit_price × Billed_duration
  + Other_EIP_fees_if_applicable
~~~

**Pay-by-data-transfer:** worth evaluating when traffic fluctuates sharply; the EIP's peak bandwidth setting is a **ceiling**, not a guarantee of sustained throughput. **Pay-by-bandwidth:** suits steady demand or guaranteed bandwidth per product rules; charges accrue even when actual traffic drops low.

**Purely hypothetical calculation practice**, not a quote:

~~~text
Internet outbound = 6,000 GB/month
Illustrative rate = 0.05 USD/GB

Illustrative volume cost = 6,000 × 0.05 = 300 USD/month
                           (excludes EIP retention, ALB, NAT, tax, discounts)
~~~

Never plug `0.05 USD/GB` directly into real quotes. For pay-by-bandwidth, pull **regional per-Mbps pricing and billing cycles** and compute independently for comparison, accounting for bandwidth guarantees as well.

### 6.2 Internet NAT Gateway: Three Cost Layers That Can Appear

Internet NAT Gateway handles SNAT/DNAT for workloads needing public network access. The updated NAT Gateway model bills an **hourly instance fee** and a **capacity unit (CU) fee by processed volume**, while **bound EIPs are billed separately**.

~~~text
NAT_total
  = NAT_instance_hours × NAT_instance_rate_USD_per_hour
  + Total_NAT_processed_GB × NAT_CU_rate_USD_per_CU
  + EIP_Internet_outbound_GB × EIP_rate_USD_per_GB
  + Other_EIP_fees_if_applicable
~~~

Under current policy, CUs are metered on **inbound + outbound traffic processed by NAT**, converted to GB per documentation—do not use outbound Internet alone to estimate CUs. For example, if a NAT handles **300 GB outbound** and **150 GB inbound** in a month, processed traffic for CU estimation is **450 GB**, while outbound through the EIP is **300 GB**. These two charges are **not a "double-billing bug"**: NAT bills for connection/packet translation while the EIP bills for Internet egress. Ensure NAT type and DR mode match the pricing schedule used.

Note: if an ECS has its own EIP or public IP and routes directly, traffic may **bypass** NAT Gateway SNAT. Include only flows that actually traverse NAT in NAT estimates.

### 6.3 Application Load Balancer (ALB)

Public ALB commonly incurs **instance fees**, **load balancer capacity unit (LCU) fees**, and **Internet outbound via EIP**. Private ALBs still incur instance + LCU fees even without public Internet transfer.

~~~text
ALB_total
  = Σ(hourly_instance_fee)
  + Σ(hourly_LCUs × LCU_rate)
  + Internet_outbound_via_EIP × EIP_rate
~~~

One ALB LCU is determined by the **maximum** across four dimensions within a billing hour: new connections/sec, concurrent connections, processed bytes, and rule evaluations. Do not simply divide total GB by a constant or sum all four dimensions together. Workloads with many small connections or complex routing rules can consume high LCUs despite modest throughput.

### 6.4 VPC Peering and CEN

**Same-region VPC peering:** under current billing, creating and using peering is free even across accounts, though resources on both ends retain their own charges.

**Cross-region VPC peering:** outbound traffic across peering is billed via **Cloud Data Transfer (CDT)** by region and service level. With bidirectional traffic, estimate **outbound generated on each side**.

**CEN Enterprise Edition Transit Router:** charges include:

- **Connection fee:** attachment/connection count × active hours.
- **Data processing fee:** inbound GB entering the transit router per billing policy; if traffic traverses multiple transit routers, check metering at each hop.
- **Inter-region fee:** choose **pay-by-data-transfer** via CDT or a **bandwidth package** with allocated Mbps and subscription term, per supported modes.

~~~text
CEN_connection = Σ(attachment_count × billable_hours × rate_per_hour)

CEN_processing = Σ(processed_inbound_GB_at_TR × rate_per_GB)

CEN_inter_region_data
  = Σ(outbound_GB_per_region × CDT_rate_by_region_and_service_level)

Or: CEN_inter_region_bandwidth
  = Bandwidth_package / allocated_bandwidth_cost (per contract)
~~~

Do not add **both pay-by-traffic and bandwidth package fees** for the same connection under the same billing selection. Pull actual connection settings to identify the exact formula. CEN and VPC peering serve different network requirements; **compare capabilities, operational complexity, and total cost**, not just per-GB unit price.

### 6.5 OSS, Logs, and Related Services

- **OSS:** same-region access over an internal endpoint incurs no **OSS Internet outbound** transfer fee; storage, requests, and enabled features still apply. Public downloads, CDN origin pulls, or cross-region replication have separate line items.
- **VPC Flow Logs:** can incur log generation, Simple Log Service (SLS), and NIS Traffic Analyzer fees depending on storage/analytics choices. Log volume grows with traffic and interface count, so budget logging explicitly.
- **Traffic Mirroring:** may charge per mirror source-hour and processed traffic volume depending on active free-tier terms.
- **VPN Gateway, Express Connect, Cloud Firewall, CDN, WAF, and integrated services:** if genuinely on the data path, include their respective cost lines; never infer them from VPC or EIP prices.

## 7. Combined Example: Network Budget for the Orders App

An **orders** system runs in **Singapore (ap-southeast-1)** with 1 public ALB, 3 API ECS instances, 1 private RDS, 1 same-region OSS bucket, 1 Internet NAT Gateway serving outbound calls to a third-party API, and VPC peering from Singapore to a Tokyo VPC. Volumes below are **30-day monthly assumptions**, not Alibaba Cloud default capacities or prices.

| Flow ID | Source → Destination | Monthly Volume | Path | Cost Items to Include |
| --- | --- | ---: | --- | --- |
| F1 | API → Internet users | **6,000 GB outbound** | Public ALB → EIP | ALB instance, LCU, EIP Internet outbound |
| F2 | API ECS ↔ RDS | **3,600 GB bidirectional total** | Same-region private IP | No separate ECS internal transfer fee; ECS/RDS have own fees |
| F3 | ECS → OSS | **3,000 GB object reads** | Same-region internal OSS endpoint | No OSS Internet outbound; check OSS requests/storage |
| F4 | ECS → External partner API | **300 GB outbound + 150 GB inbound** | Internet NAT → EIP | NAT hours + **450 GB processed CU** + **300 GB EIP outbound** |
| F5 | Singapore VPC → Tokyo VPC | **300 GB outbound** | Cross-region VPC peering | CDT inter-region outbound; omit CEN since not traversing CEN |
| F6 | ECS/ENIs → SLS | **20 GB logs/month** | VPC Flow Logs | Log generation, SLS ingestion/storage per plan and policy |

### 7.1 Symbolic Unit-Price Worksheet

Let unit prices be retrieved from the billing page for the exact account:

| Variable | Unit and Meaning |
| --- | --- |
| P_eip_alb | USD/GB outbound for the ALB-attached EIP |
| P_eip_nat | USD/GB outbound for the NAT-attached EIP |
| P_nat_hour | USD/hour for NAT instance |
| P_nat_cu | USD/CU for NAT processing |
| P_alb_hour | USD/hour for ALB instance |
| P_alb_lcu | USD/LCU/hour |
| P_cdt_sg_jp | USD/GB outbound CDT Singapore → Tokyo, selected service level |
| P_flowlog, P_sls | Appropriate log unit prices after free tiers/packages |

~~~text
EIP_ALB_cost = 6,000 × P_eip_alb + EIP_misc_ALB

ALB_cost     = 720 × P_alb_hour
             + Σ_t(LCU_t × P_alb_lcu)

NAT_cost     = 720 × P_nat_hour
             + 450 × P_nat_cu
             + 300 × P_eip_nat
             + EIP_misc_NAT

Inter_region_peering_cost = 300 × P_cdt_sg_jp

Log_cost     = Billable_flowlog_GB × P_flowlog
             + Billable_SLS_units × P_sls

Total_estimate = EIP_ALB_cost + ALB_cost
               + NAT_cost + Inter_region_peering_cost
               + Log_cost
               + OSS_request_storage_and_other_service_fees
~~~

**Important:** 720 hours assumes continuous 24/7 operation for 30 days. If resources start/stop mid-hour, round according to the product's **exact billing cycle**. LCUs must be calculated **hourly** from metrics and cannot be deduced accurately from 6,000 GB outbound alone. If CDN, WAF, or bandwidth plans are enabled, update the worksheet accordingly to avoid omissions or double counting.

### 7.2 Double-Counting Check

For F1, **6,000 GB exits once via the ALB-attached EIP**; do not add another 6,000 GB to ECS EIPs not on that path. For F4, **450 GB** is NAT-processed traffic (both directions) while **300 GB** is EIP Internet outbound; these are **two separate billing meters** belonging on two cost rows. For F5, because **VPC peering** is used, do not add **CEN attachment/processing fees**. For F3, if the SDK properly targets the **same-region internal OSS endpoint**, do not add a 3,000 GB OSS Internet egress row.

## 8. Measuring Actual Traffic and Reconciling Forecasts

Request-based math is only a starting estimate. Before production, measure at the **same network layer and billing granularity** you will pay on.

| Data Source | What It Shows | Usefulness |
| --- | --- | --- |
| **CloudMonitor ECS** | Network in/out rate, packets/s, CPU, connections, or instance-supported metrics | Pinpoints host bottlenecks and hourly peaks |
| **CloudMonitor EIP** | Internet inbound/outbound bandwidth and transfer volume | Reconciles billable Internet transfer |
| **NAT Gateway metrics/CU** | Processed volume, connections, CUs over time | Forecasts instance/CU fees and separates from EIP |
| **ALB metrics / LCU** | New connections, concurrency, throughput, rule evaluations | Identifies which dimension drives LCUs |
| **CEN / CDT metrics** | Attachment, transit router, and inter-region traffic | Checks source regions and outbound direction |
| **VPC Flow Logs** | Recorded IP, port, action, bytes/packets | Identifies "who talks to whom" and anomalous flows |
| **Billing / Cost Management** | Usage quantity, product, billable item, region, date/hour | Reconciles forecasted fees against real bills |
| **Application logs** | RPS, response sizes, retries, cache hits, replication | Explains why traffic ran higher or lower than expected |

**Recommended reconciliation workflow:**

1. Collect at least one representative load cycle covering peak hours and background jobs; seasonal apps require longer observation.
2. Separate **inbound / outbound**, **public / private**, **same-region / inter-region**, and **per account / region / product**.
3. Inspect 1-minute, 5-minute, hourly, and monthly trends; compute median, P95/P99, peaks, and spike timestamps.
4. Investigate drivers of variance: retry loops, cache misses, batch exports, duplicate syncs, health checks, or traffic routed via two public EIPs despite being in the same region.
5. Reconcile bill usage quantities against metrics; resolve GB/GiB unit differences, fixed-hour fees, free tiers, discounts, and metering timestamps.
6. Document updated assumptions, refresh forecasts, and configure alerts when traffic or costs cross justified thresholds.

**Flow Logs are not an infinitely free meter.** Enable only the scopes, storage, retention, and analytics destinations needed so telemetry costs do not balloon alongside traffic.

## 9. Optimizing Bandwidth and Costs Safely

### 9.1 Keep Traffic Intra-Region Where Sensible

- Co-locate frequently communicating services in the **same region**, using **private IPs and internal endpoints** when supported.
- For OSS, ECS/ACK/Function Compute apps in the same region should use the **OSS internal endpoint** instead of the public endpoint to avoid OSS Internet outbound charges.
- When same-region VPCs need simple connectivity, evaluate **VPC peering**; when needing many networks, central route governance, and complex policies, evaluate CEN alongside attachment/processing costs.
- **Do not cram all components into a single zone solely to save network costs** if HA requires multi-zone. Budget for cross-zone performance, availability, and incident resilience.

### 9.2 Reduce Bytes Transferred

- Enable Gzip/Brotli or suitable binary formats for text payloads; balance compression ratios, CPU, and latency.
- Use app/CDN caching where data policies permit; **include CDN egress/origin fees**.
- Paginate and filter API response fields; avoid returning large payloads when clients use only a slice.
- Batch small payloads sensibly and eliminate redundant replication; prefer incremental sync over hourly full exports.
- Optimize OSS uploads/downloads for object size, retries, and transfer patterns; avoid cross-region jobs repeatedly copying unchanged data.

### 9.3 Pick Billing Methods Matched to Traffic Shape

| Workload Profile | Option to Evaluate | What to Verify |
| --- | --- | --- |
| Spiky Internet traffic | EIP pay-by-data-transfer | Actual outbound GB, peak cap, non-guaranteed throughput risk |
| Sustained, predictable high peaks | EIP pay-by-bandwidth or suitable plans | Fixed hourly/monthly cost, commitments, scaling flexibility |
| Many private workloads calling Internet | NAT Gateway + EIP | Bidirectional NAT processed CUs, active hours, EIP outbound |
| Many users downloading static files | CDN + OSS origin per caching strategy | Cache hit ratio, CDN fees, OSS origin fees, content security |
| Frequent inter-region flows | VPC peering or CEN per topology | CDT outbound, connection/processing, bandwidth packages, regions |
| Network incident visibility | Selective Flow Logs | Log volume, SLS storage, retention, and sampling |

Cutting costs by turning off middleboxes can break NAT egress, load balancing, or observability. Adjust configurations only with **path diagrams, security reviews, fault tests, and rollback plans**.

## 10. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Dividing monthly GB evenly to pick Mbps | Insufficient bandwidth at peak hours | Use short-window peak/P95/P99 + headroom |
| Confusing 100 Mbps with 100 MB/s | Off by 8× | Convert bits/bytes using consistent formulas |
| Assuming all VPC traffic is free | Misses NAT, ALB, CEN, and log charges | Build matrices by **actual processing product** |
| Assuming VPC peering and CEN cost the same | Misestimates attachment/processing fees | Separate topology from billing model |
| Assuming Internet inbound always costs money | Overestimates pay-by-traffic EIPs | Check each product's outbound/inbound metering |
| Counting only outbound for NAT CUs | Underestimates bidirectional processing fees | Meter bidirectional NAT traffic per CU docs |
| Counting the same outbound stream across multiple EIPs | Overestimates bill | Trace routes to identify the exact exit EIP |
| Using public OSS endpoint from same-region ECS | Generates unnecessary OSS Internet outbound | Verify DNS and internal OSS endpoints |
| Treating pay-by-traffic EIP peak cap as guaranteed | Throttling or throughput drop risk | Distinguish cap from guaranteed bandwidth |
| Omitting requests, LCUs, uptime hours, logs | Actual bill exceeds forecast | Budget every billable item and billing cycle |
| Inspecting only hourly averages | Misses bursts causing congestion | Track 1-minute/1-second peaks and connection counts |

## 11. Practice Exercise

**Context:** a team deploys an ordering service in Alibaba Cloud Singapore. The API serves 1,000,000 requests/day with an average Internet response size of 200 KB. Peak traffic is 8× average, with 25% desired headroom. The backend also reads 60 GB/day from same-region OSS and exchanges 100 GB/day internally with RDS. A private job calls a partner over Internet NAT Gateway with 10 GB/day outbound and 5 GB/day inbound. At month end, a sync job replicates 300 GB from Singapore to Tokyo over VPC peering.

**Tasks:**

1. Compute total **Internet outbound GB** for the API over a 30-day month; calculate **average, peak, and target Mbps** under these assumptions.
2. Identify which flows should use **internal endpoints/private IPs** and which traverse **public ALB/EIP**, NAT, and VPC peering.
3. Compute monthly **NAT processed GB** and **EIP outbound GB** for the partner API job. Explain why the two numbers differ.
4. Build a symbolic cost table using unit-price variables for ALB, EIP, NAT, and cross-region VPC peering. Do not treat assumed rates as official prices.
5. Suppose peak-hour metrics show actual peak is **12× average** instead of 8×; recalculate target Mbps while keeping 25% headroom.
6. Name at least three metrics and one billing source to collect for validating the forecast, and propose cost-reduction measures that preserve required HA.

### Self-Check Calculation Hints

~~~text
30-day API Internet outbound = 1,000,000 × 200 KB × 30 = 6,000 GB

Average rate = 200 × 8,000 / 86,400 ≈ 18.52 Mbps

8× Peak = 18.52 × 8 ≈ 148.15 Mbps
Target with 25% headroom = 148.15 × 1.25 ≈ 185.19 Mbps

30-day NAT processed = (10 + 5) × 30 = 450 GB
30-day EIP NAT outbound = 10 × 30 = 300 GB

12× Peak = 18.52 × 12 ≈ 222.22 Mbps
Target with 25% headroom = 222.22 × 1.25 ≈ 277.78 Mbps
~~~

**Operational takeaway to verify yourself:** volume drives GB-based charges; peak drives required network capacity; latency, PPS, connection limits, and product caps can form separate bottlenecks. Actual bills depend on every product along the path, region, and billing policies.

## 12. Alibaba Cloud Reference Documentation

The pages below serve as references for **billing rules**, **network limits**, and **metering sources**; verify update dates and active rates before preparing real budgets:

- [VPC billing](https://www.alibabacloud.com/help/en/vpc/vpc-product-billing) — free components, VPC peering fees, Flow Logs, and Traffic Mirroring.
- [ECS network bandwidth](https://www.alibabacloud.com/help/en/ecs/user-guide/network-bandwidth) — baseline/burst limits, internal bandwidth, cross-zone transfer traits.
- [ECS: Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones) — impact of regions/zones on private connectivity.
- [EIP billing overview](https://www.alibabacloud.com/help/en/eip/billing-overview) and [Pay-as-you-go EIP](https://www.alibabacloud.com/help/en/eip/pay-as-you-go/) — pay-by-traffic and pay-by-bandwidth modes.
- [Internet NAT Gateway billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing) — instance fee, CUs, and separate EIP fees.
- [ALB billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules) — instance, LCU, Internet transfer.
- [CEN billing overview](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules) — connection, processing, cross-region fees.
- [CDT inter-region data transfer](https://www.alibabacloud.com/help/en/cdt/inter-region-data-transfers) — outbound traffic by region and service level.
- [OSS traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees) — Internet/internal egress, CDN origin, cross-region replication.
- [VPC Flow Logs](https://www.alibabacloud.com/help/en/vpc/vpc-flow-logs) — using flow logs to analyze traffic and pinpoint cost drivers.
- [ECS network performance tests](https://www.alibabacloud.com/help/en/ecs/user-guide/best-practices-for-testing-network-performance) — measuring network bandwidth, PPS, and latency.
