# Optimizing NAT, Load Balancer, CDN, and Egress Costs on Alibaba Cloud

## 1. Learning Objectives and Real-World Problem

When applications move onto Alibaba Cloud, network bills can rise sharply even while ECS/ACK and RDS spend barely changes. Causes include an application inside a VPC sending excessive requests to the Internet through a NAT Gateway, an ALB churning new connections, large images served directly from OSS public endpoints, CDN repeatedly fetching uncached content from origin, or inter-region traffic crossing a billable link. Shrinking ECS instances without analyzing the byte path often misses the largest cost driver.

**Network cost optimization** means redesigning data paths, billing modes, caching, connections, and access controls to **lower measured total cost** while preserving latency, throughput, reliability, and security requirements.

This lesson belongs to the **Cost Management** chapter of module `CLOUD_PROVIDERS_ALIBABA`. The module spans accounts/RAM, VPC, ECS, OSS, databases, containers, serverless, monitoring, and cost control. This lesson focuses on four tightly coupled cost areas: **NAT Gateway, load balancers, CDN, and egress traffic**.

After this lesson, learners can:

1. Diagram data paths and locate charges by **product, direction, region, time, and billing unit**.
2. Separate Internet NAT Gateway charges from EIP/Cloud Data Transfer (CDT) charges, never confusing **CU** with **LCU**.
3. Understand ALB billing components and why connection churn, bytes, or rule evaluations drive up costs.
4. Compute cache hit ratio, origin fetch ratio, and CDN's impact on OSS/ALB and total delivery spend.
5. Select **OSS internal endpoints**, private connectivity, data transfer plans, and bandwidth modes per scenario.
6. Build baselines from Billing/Cost Analysis, CloudMonitor, SLS, and app telemetry, quantifying pre/post-optimization spend.
7. Propose changes backed by **SLOs, security, rollbacks, and caps**, verifying savings with real billing data.

**Running scenario:** the `commerce-saas` platform runs Spring Boot `order-api` on ACK, accessing OSS, RDS, and an external Internet payment gateway. Customers load images from CDN, dynamic APIs hit an ALB, and private pods reach partners via an Internet NAT Gateway. The task is cutting costs without exposing data, hurting latency, or causing downtime.

> **Pricing note:** Alibaba Cloud billing formulas vary by **date, region, edition, purchase mode, resource plans, and features**. USD prices in exercises are **mathematical assumptions**, not Alibaba Cloud quotes. Always verify against Billing/Cost Analysis, official Pricing pages, and live quotes at deployment time.

## 2. Mapping Data Paths and Fee Sources

```mermaid
flowchart TB
    U[Internet Client] -->|Images, JS, CSS| CDN[Alibaba Cloud CDN]
    CDN -->|Origin fetch on cache miss| OSS[(OSS bucket)]
    U -->|HTTPS API| ALB[Public ALB + EIP]
    ALB --> ACK[ACK: Spring Boot order-api]
    ACK --> RDS[(RDS private endpoint)]
    ACK -->|Same-region OSS internal endpoint| OSS
    ACK -->|HTTPS calling payment API| NAT[Internet NAT Gateway]
    NAT --> EIP[EIP / CDT]
    EIP --> PAY[Internet Payment API]
    M[CloudMonitor / SLS / Billing] -.-> CDN
    M -.-> ALB
    M -.-> NAT
    M -.-> EIP
```

This diagram shows **distinct flows**, not a claim that every packet traverses NAT, ALB, and CDN together. For example:

- Client calls `https://api.example.com/orders`: goes via **public ALB** to ACK pods, not through the Internet NAT Gateway by default.
- ACK pod calls an Internet payment API: goes via **NAT + EIP** when VPC route tables direct it there.
- Pod reads same-region OSS via **internal endpoint**: avoids the public EIP route along that configured internal path.
- Client fetches images from CDN: served by **CDN edge**, hitting OSS origin only on cache misses.

### 2.1. "Egress" Relative to Which Boundary?

| Vantage Point | What Is Egress? | Always Billed? |
| --- | --- | --- |
| Pod/container | Bytes leaving pod to dependency or client | No. May be intra-VPC/cluster traffic. |
| NAT Gateway | Traffic processed by NAT, both directions per meter | **CU** can meter total processed traffic, not just Internet outbound. |
| EIP/CDT | Bytes from EIP/cloud product to the Internet | Under pay-by-data-transfer, typically bills **outbound**; inbound per product rules. |
| ALB | Bytes/connections/rules processed by ALB | Drives **LCU**; public ALB also incurs EIP traffic. |
| CDN | Edge-to-end-user traffic, plus requests/value-added | Billed per CDN method; differs from direct EIP. |
| OSS | Bytes returned via public, CDN origin, or internal endpoints | Each path has distinct fees; same-region internal avoids OSS Internet outbound. |
| Cross-region | Bytes crossing regions/cloud networks | Separate fees via CEN/peering/CDT/GA depending on architecture. |

**Key lesson:** "2 TB network egress" is insufficient to estimate costs. You need **sender, receiver, regions, endpoint types, which product meters it, and which traffic direction is billed**.

### 2.2. Keeping Bill Groups Separate

| Group | Example Charges | Common Misinterpretations |
| --- | --- | --- |
| Internet NAT Gateway | Instance fee + CU by processed data; attached EIP bills separately | Treating CU as Internet outbound and overlooking EIP |
| ALB | Instance fee + LCU + public ALB EIP Internet transfer | Adding the 4 LCU dimensions as 4 independent fees |
| CLB/NLB | Separate pricing models by generation and config | Copying ALB pricing sheets onto NLB/CLB |
| CDN | Basic traffic/bandwidth + HTTPS requests and enabled add-ons | Checking CDN traffic while ignoring origin fetch, requests, and logs |
| OSS | Internet outbound, origin traffic, requests, storage, replication | Assuming CDN cache hits make OSS completely free |
| Internet data transfer | EIP/ECS/CDT or bandwidth modes | Mistaking inbound Internet traffic for billed outbound |
| Cross-region/CDN origin | Inter-region transfers, cross-region links, origin fetches | Assuming all private links are free |

## 3. Start from the Bill, Not from Guesses

Before changing routes, swapping NATs, or buying resource plans, align **financial data and engineering telemetry** over the exact same window.

### 3.1. Sources to Combine

| Alibaba Cloud Source | Data to Extract | Purpose |
| --- | --- | --- |
| **Expenses and Costs → Cost Analysis** | Spend by product, region, billing item, instance ID, account, tag, day/month | Find which service is climbing |
| **Bill Details / Cost Details** | Actual line charges, timestamps, usage, rates/discounts, billing modes | Verify meters and billed amounts |
| **CloudMonitor** | NAT traffic, connections, EIP throughput, ALB metrics, ECS/ACK network | Find technical drivers behind usage |
| **CDN Console/analytics** | Edge traffic, requests, byte/request hit ratios, back-to-origin traffic, peak bandwidth | Quantify origin offload and CDN efficiency |
| **OSS usage/billing** | Public egress, origin traffic, requests, storage, versioning | Distinguish direct image downloads from CDN |
| **SLS and app logs** | URLs, status codes, object sizes, tenants/routes, user-agents, request IDs | Spot endpoints or clients causing abnormal traffic |
| **ActionTrail / IaC history** | Who created NAT/EIP/ALB/CDN rules or edited routes | Tie spend spikes to changes |

Cost Analysis has **update latency**, not real-time metering. 2026 Alibaba Cloud docs note Cost Analysis aggregates from finalized bills with roughly a one-day lag; current-month numbers may lag detailed bills further. Use CloudMonitor/CDN traffic metrics for live spike triage, then **reconcile against finalized bills**.

### 3.2. Per-Resource Analysis Template

```text
Window:       2026-11-01 → 2026-11-07 (explicit timezone)
Account:      <Alibaba Cloud account / cost center>
Region:       <ap-southeast-1 or actual region>
Environment:  production
Product:      NAT Gateway / ALB / CDN / EIP / OSS / CDT
Resource ID:  <instance or bucket/domain>
Billing item: <instance-hour / CU / LCU / data-transfer / request>
Usage unit:   <GiB / GB / GiB-month / LCU-hour / requests>
Quantity:     <actual value>
Unit price:   <per bill, including adjustments/discounts>
Amount:       <USD/VND, taxes and currency separated>
Business KPI: <successful orders, API requests, CDN GB served>
Owner:        <accountable team>
```

**Never sum metered bytes across layers to compute "unique system bytes."** One request is counted at ALB, EIP, and app NICs because it crosses multiple layers. When computing **cost**, distinct billable items do sum into the invoice total; when measuring "unique traffic," avoid counting the same bytes multiple times.

### 3.3. Allocating by Team/Tenant

Apply consistent tags/naming like `environment`, `team`, `service`, `cost-center`. Enable **Cost Allocation Tags** where supported to filter/allocate bills. Shared CDN domains, NATs, or ALBs serving multiple tenants need a **secondary allocation rule** from business requests/GB/traffic, because resource tags alone cannot tell which tenant drove load.

Example: an ALB shared across 3 teams should not split 1/3 each if one team drives 90% of transferred bytes; nor should LCU fees split purely by RPS if another team's persistent connections dominate the hourly LCU peak.

## 4. Internet NAT Gateway: Fees and Optimizations

**Internet NAT Gateway** lets private VPC resources reach the Internet via **SNAT** and expose VPC services via **DNAT**. NAT performs **network address translation**, not caching. Outbound requests still traverse the Internet and can incur fees at both the gateway and the EIP.

### 4.1. Separating Instance, CU, and EIP Fees

Per Alibaba Cloud NAT Gateway docs updated **26/10/2026**:

1. Internet NAT Gateways and VPC NAT Gateways currently incur an **instance fee** by lifetime and a **CU fee** by processed traffic/capacity.
2. Since **26/09/2025**, NAT Gateway CU is calculated from **hourly processed traffic**, no longer taking the maximum of new connections, concurrent connections, and data volume as older docs described. Always match rules to the bill's date.
3. Processed traffic for CU counts **both inbound and outbound traffic prior to NAT translation** per product rules; docs express the unit in **GiB** (1 GiB = 2^30 bytes), though occasionally "GB" appears in text.
4. EIPs attached to Internet NAT follow **their own billing**: public IP retention/config fees as applicable plus Internet outbound data transfer or bandwidth.
5. Some NAT models vary by resource plans or AZ redundancy; verify region, instance type, and plan offset scope.

**Conceptual** model over a window:

```text
C_NAT = instance_hours × P_NAT_instance_hour
      + processed_CU × P_NAT_CU

C_public_path = C_NAT
              + C_EIP_or_CDT_outbound
              + C_other_applicable_network_items
```

`processed_CU` must match Alibaba Cloud's exact meter and unit; never substitute `Internet outbound bytes` for `NAT processed bytes`. One flow can incur both **NAT processing CU** and **EIP Internet outbound**—two separate services billing distinct items, not duplicate billing.

### 4.2. SNAT/DNAT and Routing Mistakes That Inflate Bills

For `order-api` on ACK:

- Pods calling `https://api.payment.example` via NAT incur NAT processing plus EIP public outbound.
- Pods reading **same-region** OSS via public endpoints routed through NAT incur unnecessary gateway/egress fees.
- Customers calling public ALB do not hit the pod-outbound Internet NAT Gateway by default.
- Unused NAT gateways or stale DNAT rules keep accruing **instance fees while existing**, even with low traffic.

Map `source subnet → destination → route table → NAT/EIP → actual endpoint`. On ACK, check CNI, node/pod routing, and egress from sidecars, telemetry collectors, image pulls, and workers.

### 4.3. NAT Optimization Options

| Measure | Fees Reduced | Safety Preconditions |
| --- | --- | --- |
| Use OSS internal endpoint when caller and bucket share region | Public EIP/NAT traffic, OSS Internet egress on that path | Confirm internal endpoint is used, SDK/DNS/region match |
| Use internal/private endpoints for RDS, Tair, cloud APIs where supported | Public paths and unnecessary Internet hops | Network policies, RAM, service support |
| Consolidate or remove verified idle NATs | Instance fees | No dependent subnets/DR routes/DNATs; HA preserved |
| Cut wasteful polling and outbound retries | NAT processed CU, EIP traffic, connection load | Caching, backoff/jitter, SLO checks |
| Compress payloads / avoid shipping debug logs externally | Bytes processed by NAT and Internet outbound | Preserves correctness; check CPU/latency |
| Tune persistent vs. short connections | Connection churn, TCP/TLS overhead | Avoid unbounded open sockets exhausting resources |
| Buy NAT resource plans when steady | Effective rate of covered items | Region/scope, expiration, overage |
| Isolate high-spend environments/tenants | Easier chargeback and quota isolation | Avoid needlessly duplicating NATs and raising total cost |

**Never replace NAT by slapping public EIPs onto every private pod** without weighing EIP fees, security posture, auditability, and operational complexity. Dropping NAT can inflate EIP bills and security risk.

### 4.4. Hypothetical NAT CU Example

In one hour, NAT processes **60 GiB outbound** and **40 GiB inbound** (per processing meter):

```text
NAT processed traffic = 60 + 40 = 100 GiB
NAT CU in this simplified example ≈ 100 CUs
```

Estimated CU fee equals `100 × price_per_CU` for that rate and tier. **Do not** compute 60 CUs merely because "egress" colloquially means outbound. Meanwhile, the pay-by-data-transfer EIP bills outbound independently and may not equal exactly 60 GiB due to packet/path/metering differences.

## 5. EIP, Internet Shared Bandwidth, and Cloud Data Transfer

### 5.1. EIP Billing Modes

Elastic IP Address (EIP) supplies a public IPv4 attachable to supported ECS, NAT, or load balancers. Common options:

- **Pay-by-data-transfer:** bills by **outbound Internet data transfer**; inbound Internet is normally free under EIP outbound metering. May also incur **EIP configuration/retention fees** depending on binding status/resource type.
- **Pay-by-bandwidth:** bills by configured bandwidth capacity and duration, plus retention fees if applicable; suited to steady traffic near a cap.
- **Internet Shared Bandwidth:** pools public bandwidth across supported EIPs; evaluate billing modes and concurrent peaks.
- **Cloud Data Transfer (CDT):** consolidates data transfer billing across eligible products; it is not a physical bandwidth booster.

Verify against the **exact instance/billing mode**. 2026 CDT docs describe regional free quotas and tiered pricing for eligible products/regions, yet never assume every account/instance gets the same free tier or can switch modes freely. Upgrading certain products to CDT **may be irreversible** under current rules; review before switching.

### 5.2. Choosing Pay-by-Data-Transfer vs. Pay-by-Bandwidth

| Traffic Pattern | Option to Evaluate | How to Assess |
| --- | --- | --- |
| Low, bursty traffic | Pay-by-data-transfer | Total GB, tiers, quotas; avoid paying for idle bandwidth |
| Steady traffic near a consistent peak | Pay-by-bandwidth or Shared Bandwidth | Committed bandwidth cost vs. actual GB, SLA, caps |
| Multiple EIPs with staggered peaks | Shared Bandwidth often helps | Measure **concurrent** aggregate peak, not sum of individual maxes |
| Many eligible products in one region | CDT tiered pricing/resource plans | Check support/metering, mode switch, deduction rules |
| Mostly internal/VPC traffic | Fix private routing before sizing EIP | Never pay Internet fees for intra-cloud traffic |

### 5.3. Traffic Direction: Do Not Confuse

Suppose a client uploads 1 GiB **from Internet into ECS** via EIP, and ECS returns a 100 MiB response. Under EIP pay-by-data-transfer, EIP outbound metering normally counts **the 100 MiB sent out**, not 1.1 GiB. Yet that request still creates load elsewhere (storage, NAT processed CU if passing NAT).

**Exception:** certain CDN, GA, and cross-region services meter "dominant direction" or special rules—never apply "only outbound bills" blindly to every Alibaba Cloud network SKU.

### 5.4. CDT Is Not a Network Gateway

Cloud Data Transfer **meters and bills traffic per policy**; it does not create a new network path replacing Internet NAT or ALB. Switching to CDT alters billing mechanics for eligible services without reducing bytes sent by your app or fixing security bugs.

2026 CDT docs note:

- Internet transfers aggregate by region/eligible product group under tiered rules.
- Cross-region transfers are billed separately and do not automatically use Internet tiers.
- Pay-by-bandwidth instances do not automatically consume pay-by-data-transfer free Internet quotas.
- Once a service upgrades/enables CDT billing, reverting may be restricted.

Projects using multiple NATs/EIPs/ECS/CLBs must trace **Product → Billing item → Mode** rather than reacting solely to the CDT label on the bill.

## 6. ALB: Instance Fee, LCU, and Internet Egress

**Application Load Balancer (ALB)** is a Layer 7 HTTP/HTTPS load balancer supporting rich routing rules. Pay-as-you-go ALB billing per docs updated **20/08/2026** has three components:

1. **Instance fee** by edition and active hours.
2. **Load Balancer Capacity Unit (LCU) fee** by hourly resource consumption.
3. **Internet data transfer fee** via attached EIP for **public ALBs**. Private ALBs skip public Internet transfer fees while still incurring instance and LCU fees.

### 6.1. How LCU Works: Maximum Dimension, Not Sum of Four

ALB evaluates LCU across four dimensions:

- **New connections:** new connections per second.
- **Concurrent connections:** active concurrent connections.
- **Processed data:** bytes processed by ALB.
- **Rule evaluations:** routing rule evaluations per product formula.

Model:

```text
LCUs_for_an_hour = max(
  normalized_new_connections,
  normalized_concurrent_connections,
  normalized_processed_bytes,
  normalized_rule_evaluations
)

C_ALB_hour = instance_fee_hour
           + LCUs_for_an_hour × LCU_price_per_hour
           + public_EIP_Internet_egress_fee_if_applicable
```

**Do not sum** `LCU_new + LCU_concurrent + LCU_bytes + LCU_rules` as four additive charges. The highest single dimension sets LCU for that hour in this model; optimizing a non-dominant dimension **may leave LCU charges unchanged**.

Example hour with `LCUs_new = 4`, `LCUs_concurrent = 6`, `LCUs_bytes = 3`, and `LCUs_rules = 2`:

```text
Billable ALB LCUs for the hour = max(4, 6, 3, 2) = 6
```

Cutting new connections from 4 to 2 while concurrent connections stay 6 leaves billable LCUs at **6**. To cut bills, identify which dimension dominates each hour rather than guessing from one aggregate counter.

### 6.2. Optimizing the Dominant Dimension

| Dimension / Fee | Why It Rises | Investigation / Optimization |
| --- | --- | --- |
| New connections | Clients constantly open new TCP/TLS connections; keep-alive disabled | Check keep-alive/HTTP2, timeouts, connection pooling, bot traffic |
| Concurrent connections | WebSockets, streaming, long idle timeouts, sticky sessions | Tune idle timeouts to match SLOs and real app needs |
| Processed bytes | Oversized payloads, uncompressed responses, images flowing through API | Enable safe compression; offload static assets to CDN/OSS |
| Rule evaluations | Proliferating listener/path/header rules and complex regex matching | Consolidate rules, purge dead rules, check precedence and security |
| Instance fee | Idle ALBs, uncleaned preview/test ALBs | Inventory ALBs by owner; clean up after approval |
| Public Internet egress | Heavy API payloads, bot scraping, file downloads proxied via ALB | Trim payloads, cache valid content, serve static files via CDN |

**Connection tuning must not break SLOs.** Overly aggressive timeouts increase new-connection churn; overly long timeouts hold concurrent connections. Base edits on the dominant meter and monitor p95 plus TLS/connection errors post-rollout.

### 6.3. ALB Resource Plans and Reserved LCUs

Alibaba Cloud offers **ALB resource plans** offsetting instance and LCU fees per product terms; they **do not offset EIP Internet data transfer**. Reserved LCU configurations follow specific rules: pre-reserved LCUs are not offset by resource plans, and plans offset only overage beyond reserved capacity where supported.

Do not buy an ALB resource plan blindly just because ALB-related spend is high: check first whether the cost sits in **LCU/instance** or **Internet egress**. If EIP dominates, an ALB resource plan won't fix it.

### 6.4. ALB, NLB, and CLB Do Not Share One Pricing Sheet

| Product | Typical Traffic | Billing and Optimization Notes |
| --- | --- | --- |
| **ALB** | L7 HTTP/HTTPS, header/path routing | Instance + LCU + EIP egress; LCU takes max of four dimensions |
| **NLB** | L4 TCP/UDP/TLS | Separate LCU/network specs; consult NLB docs |
| **CLB** | Legacy TCP/UDP/HTTP/HTTPS | May bill instance, LCU or spec, public IP, bandwidth/data transfer by mode/vintage |

Migrating CLB to ALB or NLB solely because it "sounds cheaper" risks dropping features, altering health checks, changing public IPs/DNS, or causing downtime. Compare **total cost and functional parity**, run canaries, and keep rollback paths.

### 6.5. ALB in ACK and Leaked Resources

Kubernetes Services/Ingresses and ACK controllers may create or bind ALBs/CLBs depending on config. When deleting Deployments/Ingresses, verify whether load balancers, listeners, server groups, EIPs, and DNS records were freed or remain shared by other workloads. Never delete an ALB just because "no pods matched" if multiple namespaces share it.

Packing many services onto one shared ALB saves instance fees at the cost of **blast radius**, coupled routing rules, shared LCU limits, and harder cost allocation. Balance isolation against total spend.

## 7. CDN: Optimizing Content Delivery, Not Just Turning On Cache

**Content Delivery Network (CDN)** caches eligible content on edge POPs close to users. On cache hits, edges respond without touching origin, lowering latency and origin load. On cache misses or expirations, edges fetch from OSS/ALB/ECS origins.

### 7.1. What Makes Up a CDN Bill?

Per Alibaba Cloud CDN docs updated **19/10/2026**:

- **Basic service:** billed by edge outbound data transfer or peak bandwidth depending on billing method/region and purchase option.
- **Value-added services:** HTTPS requests, QUIC, real-time log delivery, and enabled add-ons. Never assume "CDN only bills per GB."
- **Resource plans:** offset only eligible usage types; excess or expired usage reverts to pay-as-you-go.
- **DCDN/Edge Security Acceleration:** separate pricing for dynamic acceleration; never apply static CDN tables to DCDN.

**Origin traffic:** with an OSS origin, CDN fetches from OSS can incur **OSS origin traffic fees** alongside CDN edge fees. With ALB/ECS origins, check path and outbound metering. Cache hits reduce origin load without making CDN edge delivery free.

### 7.2. Two Cache Hit Ratios

```text
request_hit_ratio = cache_hit_requests / total_CDN_requests

byte_hit_ratio ≈ (edge_bytes - origin_fetch_bytes) / edge_bytes
```

Per Alibaba Cloud, **byte hit ratio** is critical for measuring origin-offload effectiveness. The simplified second formula requires matching meters, identical windows, and adjustments for prefetching, byte-ranges, compression, tiered caching, or platform reporting definitions. Request hit ratio and byte hit ratio **are not identical**: 9 out of 10 tiny requests hitting cache alongside 1 large video miss still pushes most bytes to origin.

Example: CDN delivers 2,000 GB to clients while fetching 400 GB from origin; byte hit ratio is roughly `(2,000 - 400)/2,000 = 80%`. Raising it to 95% under the same traffic theoretically cuts origin fetch to `2,000 × 5% = 100 GB`, saving roughly **300 GB**. The 2,000 GB CDN edge delivery fee **does not drop** if client downloads stay flat; savings accrue mainly on origin fees, backend compute, and origin network hops.

### 7.3. Causes of Low Cache Hit Ratio

| Cause | Consequence | Fix |
| --- | --- | --- |
| TTL too short; files expire rapidly | Heavy origin fetches | Tune `Cache-Control`/TTL to content lifecycle |
| Images requested with random query strings | Fragmented cache keys for identical content | Normalize cache keys if safe and content matches |
| Non-immutable URLs; frequent purges | Higher misses and origin cost | Use content-hashed filenames for static assets |
| `no-store` or cache-blocking headers | POPs skip caching per policy | Relax restrictions only for genuinely public assets |
| Varying on `Cookie` or `User-Agent` excessively | Cache fragmentation | Reduce variants only without leaking personalized content |
| Per-user signed URLs/tokens | Hard to share cached objects | Handle auth at edge/origin with safe cache keys |
| Bots/scrapers/malware floods | Pointless CDN requests/bytes | Apply WAF/rate limits/anti-bot per policy |
| Dynamic/personalized payloads | Wrong caching risks data leaks | Let origin serve or use thoroughly tested edge rules |

**Never raise TTLs blindly.** Origin bills drop while users see stale prices/inventory, deleted images, another tenant's data, or sensitive leaks. Classifying **public static** vs. **private/user-specific** assets is mandatory.

### 7.4. Cache Policy Guidelines by Asset Type

| Asset | Typical Appropriate Caching | What to Protect |
| --- | --- | --- |
| Content-hashed JS/CSS | Long TTL, immutable versions | Builds emit new filenames on every release |
| Public logos/product images | Moderately long TTL + purge/version on updates | Publish permissions and freshness |
| Non-sensitive catalog APIs | Short controlled TTL, keyed safely | Stale pricing/inventory |
| User carts/orders | Never shared-cache blindly across users | AuthN, AuthZ, and tenant isolation |
| Signed file downloads | Follow URL-signing and security-reviewed cache key policy | Never serve unauthorized users from edge |
| Rapidly changing live data | Consider DCDN or bypass cache | Freshness and corresponding service fees |

### 7.5. CDN Is Not Always Cheaper Than Direct Serving

For tiny files, sparse users, and high miss rates, CDN adds edge/request fees while origin still serves most content. For popular static files, CDN typically cuts origin bytes and backend load. Base decisions on **total cost**:

```text
C_static_with_CDN =
  C_CDN_edge_delivery
  + C_CDN_value_added
  + C_origin_fetch
  + C_origin_requests_and_storage
  + C_other_applicable_network_charges

C_static_direct =
  C_origin_public_egress
  + C_origin_requests_and_storage
  + C_other_direct_path_charges
```

Never add origin bytes into CDN edge bytes as if they were one usage pool. They are two separate hops metered by distinct products; track them separately when summing bills and measuring savings.

## 8. Architectural Egress Optimization: Private Endpoints and Region Placement

### 8.1. Same-Region OSS Internal Endpoints

Alibaba Cloud provides internal OSS endpoints shaped like:

```text
oss-<region-id>-internal.aliyuncs.com
<bucket-name>.oss-<region-id>-internal.aliyuncs.com
```

For example, an ECS/ACK app in `cn-hangzhou` accessing a same-region bucket via `oss-cn-hangzhou-internal.aliyuncs.com` avoids **OSS outbound Internet traffic fees** on that path per OSS docs, though request/storage and operation fees still apply.

With `order-api` and OSS both in `ap-southeast-1`, configure the matching internal SDK endpoint **where supported by that network path**. Do not just change the string and assume optimization worked: verify DNS resolution, route tables, security policies, SDK signing, bucket region, and live traffic metrics.

**Never point an out-of-region client at one region's internal endpoint expecting a free route.** Per OSS docs, internal endpoints target cloud resources within the same region; cross-region/public calls follow different rules and will likely fail.

### 8.2. Verifying SDK and Connectivity

A **conceptual** Spring Boot configuration (not standard auto-configuration for every OSS SDK):

```yaml
app:
  oss:
    region: ap-southeast-1
    # Use same-region internal endpoint for Alibaba Cloud workloads in the same region.
    endpoint: https://oss-ap-southeast-1-internal.aliyuncs.com
    bucket: commerce-static-private
```

Initialize the OSS client with these values per your SDK version. Prefer **RAM roles/STS** for pods/ECS instead of hardcoded AccessKeys; keep buckets private with prefix-scoped permissions. Never make buckets public-read merely to bypass NAT.

After changing, verify:

1. Read/write OSS API calls succeed with proper permissions and zero `AccessDenied`.
2. DNS resolves the endpoint to an internal route rather than leaking through a public proxy.
3. NAT/EIP traffic drops on that OSS path without CloudMonitor network errors.
4. Latency and error rates stay flat or improve on representative object sizes.
5. Alerts fire if anything falls back to public endpoints, flagging both **cost and security path** changes.

### 8.3. Cross-Region and Multi-AZ

Same-region private endpoint traffic differs from Internet egress; however, cross-region replication, VPC peering/CEN, or Global Accelerator carry their own fees. Never treat every private IP as "free" in every topology.

Never split application and data across two regions just because ECS looks cheaper in one. Total cost must weigh:

- App compute and managed database/storage in each region;
- cross-region transfer and backups/replication;
- request latency and business throughput;
- Internet egress and CDN origin fetches;
- availability/DR, data residency laws, and operational overhead.

**Balance point:** same-region co-location cuts latency and egress, yet never sacrifice DR, data residency, or HA just to shave a few percent off networking.

## 9. Data Path Checklist by Use Case

| Flow | Path to Evaluate | Fees to Verify | Common Risks |
| --- | --- | --- | --- |
| Client → public `order-api` | HTTPS via ALB/WAF, private ACK backend | ALB instance/LCU + public EIP/CDT, WAF | Exposing pods/ECS directly to "skip ALB" |
| ACK Pod → same-region RDS | RDS private endpoint, SG/RAM/DB auth | RDS/network per SKU; avoid public egress | Using public RDS endpoint or poor AZ placement |
| ACK Pod → same-region OSS | OSS internal endpoint, private IAM | OSS requests/storage; avoid public outbound | SDK defaulting to public endpoint |
| ACK Pod → Internet payment API | NAT + EIP or approved egress design | NAT instance/CU, EIP outbound/CDT | Retry storms, bandwidth bloat, missing allowlists |
| Client → static files | CDN → OSS origin | CDN edge + requests + OSS origin traffic | Low hit ratio, accidentally caching private files |
| User-specific file downloads | Backend AuthZ / short-lived signed URLs | ALB/EIP or OSS/CDN per policy | CDN cache leaks, overly long signed URLs |
| Cross-region DR replication | Service-supported links, planned regions | Cross-region traffic, replication/storage | Assuming private links are free |
| Logs/telemetry export | SLS/ARMS/private endpoints where supported | Ingest/index/storage/network per tier | Shipping verbose debug logs over NAT to external tools |

## 10. Quantitative Model for Total Network Spend

To compare designs cleanly, sum non-overlapping billable items over **one period** (e.g., one month):

```text
C_total_network =
  C_NAT_instance + C_NAT_processed_CU
  + C_NAT_EIP_or_CDT
  + C_ALB_instance + C_ALB_LCU
  + C_ALB_public_EIP_or_CDT
  + C_CDN_basic + C_CDN_value_added
  + C_OSS_origin_or_public_egress
  + C_cross_region_and_other_network
```

This is a **decomposition framework**, not an official pricing formula. If usage bills under CDT, do not add a duplicate "hypothetical" EIP line for **the same meter**. Conversely, NAT CU and EIP outbound are **two distinct billable items** when a flow passes through both.

### 10.1. Hypothetical Monthly Example

Assume these billable items with synthetic unit rates solely for calculation practice, representing no specific region or date:

| Item | Hypothetical Usage | Hypothetical Unit Price | Hypothetical Cost |
| --- | ---: | ---: | ---: |
| NAT instance | 730 hours | USD 0.04/hour | USD 29.20 |
| NAT processed CU | 1,500 CU | USD 0.03/CU | USD 45.00 |
| NAT EIP outbound | 500 GB | USD 0.09/GB | USD 45.00 |
| ALB instance | 730 hours | USD 0.02/hour | USD 14.60 |
| ALB LCU | 1,200 LCU-hours | USD 0.008/LCU-hour | USD 9.60 |
| ALB public EIP egress | 700 GB | USD 0.09/GB | USD 63.00 |
| CDN edge outbound | 2,400 GB | USD 0.04/GB | USD 96.00 |
| CDN HTTPS requests | 10,000,000 requests | USD 0.005/10,000 requests | USD 5.00 |
| OSS origin fetch | 400 GB | USD 0.02/GB | USD 8.00 |
| **Hypothetical Total** | | | **USD 315.40** |

Here **NAT CU** comes from NAT processed traffic (covering metered directions), while EIP outbound is a separate meter. 730 hours is a monthly approximation. Never apply these synthetic factors to real bills; actual cycles, rounding, GB vs. GiB units, taxes, discounts, reservations, and resource plans differ.

### 10.2. Why Picking the Right Lever Matters

Suppose we want to lower `C_total` below USD 315.40/month. Consider three strategies:

1. **Trim NAT path:** move internal OSS traffic to internal endpoints, cutting processed CU and potentially EIP outbound; measure actual flow bytes first.
2. **Cut ALB LCU:** works only if you target the dominant dimension, such as bytes or new connections.
3. **Boost CDN hit ratio:** cuts origin fees and backend load, yet **rarely lowers edge outbound fees** when user downloads stay constant.

Never add "save 20% NAT + 20% CDN + 20% EIP" against one combined baseline. Calculate **each bill line's delta** as traffic shifts, then re-sum the new total.

### 10.3. CDN Improvement Example

Suppose CDN still delivers **2,000 GB/month**, changing only origin fetch rate:

```text
Initial origin traffic:         2,000 × 20% = 400 GB
Post-optimization origin:       2,000 ×  5% = 100 GB
Origin traffic saved:           400 - 100 = 300 GB

Assumed origin rate:            0.02 USD/GB
Estimated origin savings:       300 × 0.02 = 6 USD
```

If better caching also cuts origin CPU/DB queries, extra savings may follow—count them only when **proven by telemetry or actual bills**. If content is mostly uncacheable or purged constantly, savings may not materialize.

### 10.4. Choosing the Right KPI: Cost per Business Outcome

Total network spend naturally rises as a business grows. Track efficiency ratios instead:

```text
Network cost per 1,000 successful orders
  = C_network_allocated_to_orders / successful_orders × 1,000

NAT processed GiB / 1,000 external API calls
ALB LCU-hours / 1,000,000 HTTP requests
CDN origin GiB / CDN edge GiB
OSS public egress GiB / downloaded content GiB
```

Splitting shared ALB/CDN/NAT costs onto orders requires clear rules; do not dump 100% of CDN marketing-image bytes onto order-creation APIs if those APIs don't trigger them.

## 11. Optimizing via Application and Protocol Changes

Not every fix requires changing cloud resources. For Spring Boot and frontends:

### 11.1. Trim Payloads Where It Counts

- Paginate, project fields, and drop unused JSON fields to shrink ALB/EIP outbound.
- Compress JSON/HTML/text sensibly; avoid re-compressing already-compressed JPEG/AVIF images or tiny payloads where CPU overhead exceeds bandwidth saved.
- Use right-sized formats, responsive images, and lazy loading to avoid wasted CDN edge and origin bytes.
- Set proper cache headers and content-hashed filenames for static assets to avoid mass purges.
- Avoid shipping full debug logs/traces across NAT to external Internet services; use regional private observability pipelines where valid.

### 11.2. Connection Reuse and Timeouts

- Backend HTTP clients should use connection pooling and keep-alive with bounded **max connections** and idle timeouts.
- Pair HTTP/2 on ALB/edge where supported without assuming it always cuts bills: LCU and CPU impacts depend on traffic shape.
- Eliminate unbounded synchronous retries; use exponential backoff/jitter and timeout budgets.
- Track `newConnections`, `activeConnections`, latency, and errors per rollout step; shrinking one dimension can inflate another.

### 11.3. Cache at the Right Layer

| Cache Tier | Fits | Avoid |
| --- | --- | --- |
| Browser cache | Versioned assets, stable public content | Sensitive data or assets needing instant revocation |
| CDN edge cache | Images/JS/CSS and policy-safe public APIs | Unpartitioned per-user or per-tenant content |
| App cache/Tair | Metadata/configs and read-heavy queries | Keying private results without tenant identifiers |
| Database query tuning | Fewer queries and smaller result sets | Caching over stale state or skipping needed indexes |

Egress cuts must pair with **security review**. Stripping a query parameter from a cache key to boost hit ratios can hand two tenants the exact same file despite differing tokens.

## 12. Production-Safe Verification Workflow

### Step 1 — Baseline Over a Representative Load Cycle

Collect daily/hourly bills, time-zone-aligned metrics, and business traffic. Record weekday, weekend, and campaign peaks. Separate prod, staging, and sandbox; check for lingering test ALBs/EIPs/NATs/CDNs.

### Step 2 — Map Network/Data Flows

For every `source → destination` flow, note:

- VPC/subnet, DNS endpoint, route table, NAT/EIP/ALB/CDN path.
- Region/AZ and directional byte volume.
- SSL/TLS, IAM, and data sensitivity.
- Billing product/item and owner.

Where technical telemetry is missing, use CloudMonitor/SLS/VPC flow logs within authorized scope—do not leave full-traffic logging on indefinitely, as ingestion/index/storage fees add up.

### Step 3 — Rank the Top 3 Cost Drivers

E.g., `public EIP outbound`, `NAT processed CU`, and `CDN back-to-origin`. Prioritize by:

```text
Expected monthly savings
÷ implementation effort + operational risk
```

Treat this as prioritization thinking, not an exact scalar formula. Document assumptions, confidence, owners, and security/SLO impacts.

### Step 4 — Design One Small Change

For instance, switch `order-api` from the public OSS endpoint to the same-region internal endpoint in one staging namespace first, setting guardrails on 5xx, latency, DNS, permissions, and NAT traffic alongside a rollback config.

### Step 5 — Canary and Observe

Expand only after confirming: APIs succeed, zero `AccessDenied`, latency stays flat, and NAT/EIP/OSS meters shift as predicted. For CDN caching, measure byte/request hit ratios on the same asset group alongside origin error rates.

### Step 6 — Reconcile Bills and Iterate

Wait for finalized billing per product latency. Compare identical traffic mixes or normalized `cost/GB`, `cost/request`, and `cost/business event`. If spend dropped solely because traffic fell, do not claim engineering savings. Queue the next action item.

## 13. Monitoring, Budgets, and Preventing Cost Spikes

### 13.1. Actionable Alerts

| Alert | Probable Causes | First Response |
| --- | --- | --- |
| NAT processed bytes jumped 3× in 1 hour | Retry storm, public OSS pulls, log exports | Identify source subnet and destination; check recent deploys |
| EIP/CDT outbound surged | Large API responses, bots, data exports | Cross-check ALB/OSS/CDN and access logs |
| ALB LCUs rose while RPS stayed flat | Keep-alive/WebSocket concurrency, new-connection churn, rule edits | Identify dominant LCU dimension |
| CDN hit ratio plunged | Short TTLs, purges, URL churn, query-string fragmentation | Check CDN rules, origin cache headers, and deploys |
| CDN requests/HTTPS fees jumped | Bots, polling clients, cache revalidation | Check user-agents/IPs/rates and WAF rules |
| OSS Internet outbound climbed | Clients bypassing CDN or backend using public endpoint | Check Referer/access logs and SDK endpoints |
| Spend climbed while metrics stayed flat | Billing lag, expired resource plan, idle resources, mode switch | Inspect Bill Details and ActionTrail |

Combine Expenses and Costs **budget alerts** with near-real-time **traffic/usage alerts**. Bills cannot drive live incident response; CloudMonitor surfaces throughput spikes well before spend hits Cost Analysis.

### 13.2. Tagging and Hygiene

Bake these into IaC/CI:

1. Every NAT, EIP, ALB, and CDN domain carries owner, environment, and cost center.
2. Clean up temporary preview/test ALBs, EIPs, rules, and NATs post-test.
3. Periodically audit **unbound EIPs** and retention/config fees without deleting approved DR assets.
4. Set usage quotas/alerts to catch leaked keys or abusive traffic.
5. Separate production and non-production bills so test waste never hides.
6. Review resource plans before expiration, tracking covered meters and remaining usage.

### 13.3. Security Risks from Bad Optimizations

**Reject** shortcuts such as:

- Making a private invoice bucket public-read just to make CDN caching easier.
- Stripping WAF/ALB auth/SSL or exposing APIs directly on ECS to save ALB instance fees.
- Exposing private RDS over uncontrolled public endpoints.
- Sharing one cache key across tenants or omitting auth headers from user-specific cache keys.
- Turning off mandatory security/audit logs to save SLS ingestion fees.
- Removing NAT/ALB redundancy or collapsing multi-AZ backends into one AZ against HA SLOs.

Quality optimization cuts **non-value spend** while upholding reliability, security, and traceability.

## 14. Lab Exercise: Pinpointing the Most Expensive Network Path

**Lab context:** `order-api` runs on private ACK, public assets serve via CDN/OSS, public APIs enter via ALB, and external payment calls exit via NAT/EIP. Never generate synthetic load against live production systems without authorization and caps.

### Part A — Gather Data Sources

1. Pick an account/region and a representative 7-day window; use synthetic numbers if lacking real billing access.
2. Collect NAT instance-hours, CU processed GiB, EIP outbound GiB, ALB instance-hours/LCU/egress, CDN edge GB/HTTPS requests, and OSS origin GB.
3. Separate traffic for `order-api` payment calls, internal/public OSS access, customer image loads, and JSON APIs.
4. Cross-check figures in Bill Details or Cost Analysis, saving sanitized exports without credentials.

### Part B — Build Diagram and Cost Matrix

Map exact paths:

```text
Client ──HTTPS API──> Public ALB ──> ACK order-api ──> RDS private
                                     │
                                     ├──> OSS internal (same region)
                                     └──> NAT + EIP ──> Payment API Internet

Client ──static files──> CDN edge ──origin miss──> OSS
```

Label billable products on **each arrow**, keeping client → ALB traffic out of "NAT processed CU" when NAT isn't on that path.

### Part C — Quantitative Exercises

Using Section 10.1's table, answer:

- What share comes from NAT, EIP, ALB, CDN, and OSS origin?
- How many origin GB are saved if CDN delivery stays 2,000 GB while byte hit ratio rises from 80% to 95%?
- If one LCU dimension drops to 2 while the largest dimension stays 6, does hourly ALB LCU drop?
- If NAT is removed and apps get direct public EIPs instead, which charges vanish and which remain?
- If the OSS bucket sits in a different region from the app, why can't it use a same-region internal endpoint as modeled?

### Part D — Controlled Lab Changes

1. With a same-region test bucket, point `order-api` at the OSS internal endpoint; test GET/PUT with an authorized role and measure latency.
2. Compare NAT/EIP traffic before/after under identical load, confirming no unintended route shifts.
3. For non-sensitive public lab assets on CDN, raise TTLs or switch to content-hashed filenames, measuring byte/request hit ratios and origin traffic.
4. Adjust payload size or connection reuse on a test API, observing response size and ALB LCU dimensions.
5. Never deploy any change to production without review, rollback plans, and traffic caps.

### Part E — Acceptance Report Template

```text
SERVICE_NAME:                    CLOUD_PROVIDERS_ALIBABA
Lesson:                          Optimizing NAT, Load Balancer, CDN, and Egress
Region/account:                  <...>
Analysis period/timezone:        <...>
Traffic use case:                <API / static / payment / OSS>
NAT instance hours / processed:  <... / ... CU>
NAT EIP outbound:                <... GiB>
ALB instance / LCU / EIP:        <... / ... / ...>
CDN edge bytes / requests:       <... / ...>
CDN byte hit / request hit:      <... / ...>
Origin fetch bytes:              <...>
OSS public / internal:           <endpoint, measured usage>
CDT/EIP billing mode:            <...>
Baseline cost:                   <...>
Change + rollback:               <...>
Before/after technical metrics:  <...>
Before/after finalized bill:     <...>
Latency / 5xx / security:        <PASS/FAIL + evidence>
Cost per business event:         <...>
Residual risk and owner:         <...>
```

**Passing criteria:** distinguish meters cleanly, cite bill sources, avoid double-counting NAT/EIP, demonstrate one change shrinking bytes or the dominant LCU dimension, calculate savings accurately, prove zero app/security regressions, and reconcile finalized post-change bills.

## 15. Network Cost Optimization Checklist

- [ ] Inventoried NATs, EIPs, ALB/NLB/CLBs, CDN domains, and OSS buckets by owner/region.
- [ ] Diagrammed source-destination flows and public/private paths for major workloads.
- [ ] Separated NAT processed CU from EIP/CDT Internet outbound.
- [ ] Used ALB's max-dimension LCU model and identified the dominant dimension before tuning.
- [ ] Measured CDN byte hit ratio and origin fetch across identical windows.
- [ ] Cached public static content properly while keeping private data out of shared caches.
- [ ] Used OSS internal endpoints only when caller/bucket share a supported region, verifying DNS/network.
- [ ] Audited resource plans and billing modes for scope, quota, and expiry.
- [ ] Accounted for cross-region replication and transit fees rather than assuming free.
- [ ] Applied tags, cost centers, or allocation rules for shared resources.
- [ ] Enabled traffic-spike alerts alongside budget/cost anomaly alerts.
- [ ] Validated SLOs, security, rollbacks, and finalized bills for every change.
- [ ] Audited stale preview/test ALB/EIP/NAT/CDN rules for cleanup.

## 16. Common Mistakes

1. **Adding NAT CU and Internet outbound GiB as two independent traffic volumes:** they are two distinct **meters** potentially observing the same path under different rules.
2. **Assuming NAT CU still equals `max(new connections, active connections, bytes)`:** current NAT docs switched to processed traffic starting 26/09/2025.
3. **Reading only NAT instance fees while ignoring EIP/CDT and processed CU:** severely underestimates outbound path costs.
4. **Summing all four ALB LCU dimensions:** ALB bills the hourly maximum, not the sum of all four.
5. **Buying an ALB resource plan hoping to cut EIP data transfer:** the plan does not cover that Internet transfer charge.
6. **Applying ALB tables to CLB/NLB:** products and billing modes differ.
7. **Caching private data in CDN:** risks exposing other users'/tenants' data.
8. **Thinking higher cache hit cuts CDN edge GB:** client-downloaded edge bytes stay flat; savings happen at origin.
9. **Treating ETag as a universal security checksum:** ETag is not always an MD5 across upload modes; use proper integrity checksums.
10. **Switching OSS public URLs to "internal" domains for Internet clients:** internal endpoints are unreachable outside matching cloud regions/networks.
11. **Assuming all private/cross-region connections are free:** pricing varies by network product and region.
12. **Checking stale Cost Analysis 5 minutes after a fix:** bills lag; verify live traffic metrics immediately and reconcile bills later.
13. **Picking pay-by-bandwidth from a single peak spike:** weigh sustained duration and total volume, not a one-minute burst.
14. **Consolidating all ALBs/NATs solely to save instance fees:** increases blast radius, coupling, and bottlenecks.
15. **Turning off logs/audits or dropping WAF to save money:** security/compliance losses outweigh savings.
16. **Leaving test resources behind:** EIP retention and ALB/NAT instance fees keep ticking.

## 17. Self-Check Questions

1. Why is knowing total `2 TB network egress` insufficient to estimate a bill?
2. Which NAT Gateway charges exist alongside EIP Internet transfer?
3. Since 26/09/2025, what factor determines NAT CU in current documentation?
4. If NAT processes 60 GiB outbound and 40 GiB inbound, roughly how many processed CUs apply under the simplified model?
5. How does EIP pay-by-data-transfer differ from pay-by-bandwidth for traffic with brief spikes?
6. Is CDT a network gateway or a billing service? Should you assume every product receives CDT quotas?
7. An ALB hour records 4, 6, 3, and 2 LCUs across its four dimensions. How many LCUs are billed for that hour?
8. Why might cutting new connections fail to cut ALB bills if concurrent connections remain the largest dimension?
9. With CDN serving 2,000 GB and fetching 400 GB from origin, roughly what is the byte hit ratio?
10. When byte hit ratio climbs from 80% to 95% at constant edge traffic, which costs drop and which stay flat?
11. Why should same-region OSS access use internal endpoints where supported, and which OSS fees remain?
12. If an app in `ap-southeast-1` reads an OSS bucket in another region, can it use a same-region internal endpoint for free transfer?
13. Why must two tenants' private requests never share one CDN cache key?
14. How do Cost Analysis and CloudMonitor differ when diagnosing a one-hour spend spike?
15. If an optimization cuts bills by 15% while HTTP 5xx climbs from 0.1% to 3%, what is your verdict?
16. Propose three changes for a system serving public images via ALB, pods pulling OSS over public endpoints, and low CDN hit ratio.

## 18. Official References to Verify Against

Use these sources to check mechanics, billing scopes, and support for your **target region and deployment date**. Never treat synthetic lesson unit rates as live pricing:

- [Alibaba Cloud — NAT Gateway billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing): instance fees, CU processed traffic, and separate EIP billing.
- [Alibaba Cloud — ALB billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules): instance fees, four-dimension LCU, and Internet egress.
- [Alibaba Cloud — ALB billing overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/billing-overview): billing modes and resource plans.
- [Alibaba Cloud — ALB resource plans](https://www.alibabacloud.com/help/en/slb/application-load-balancer/introduction-to-alb-resource-plans): deduction scope excluding Internet data transfer.
- [Alibaba Cloud — CDN billing overview](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-overview): basic and value-added billing.
- [Alibaba Cloud — Improve CDN cache hit ratios](https://www.alibabacloud.com/help/en/cdn/use-cases/increase-the-cache-hit-ratios-of-alibaba-cloud-cdn): byte/request hit ratios, caching, and origin load.
- [Alibaba Cloud — OSS traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees): Internet outbound, CDN origin traffic, and internal endpoints.
- [Alibaba Cloud — OSS access domains and network](https://www.alibabacloud.com/help/en/oss/user-guide/access-and-network-overview): same-region private/internal endpoints.
- [Alibaba Cloud — EIP billing FAQ](https://www.alibabacloud.com/help/en/eip/billing-faq): Internet inbound/outbound and IP retention fees.
- [Alibaba Cloud — CDT billing](https://www.alibabacloud.com/help/en/cdt/billing-1): eligible products, Internet and cross-region transfer.
- [Alibaba Cloud — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/): analyzing by resource/billing item and billing data lag.
- [Alibaba Cloud — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label): tagging and cost allocation.

**Key takeaway:** optimizing NAT, load balancer, CDN, and egress costs starts from **byte paths and billed meters**. NAT bills **instance + processed CU**, EIP/CDT meters **Internet traffic** by mode, ALB bills **instance + LCU + public EIP**, and CDN bills **edge delivery + add-ons** alongside potential **OSS/ALB origin traffic**. Same-region internal endpoints, safe caching, connection reuse, and aligned billing modes cut spend—verified only through **baselines, passing SLOs/security, and reconciled post-change bills**.
