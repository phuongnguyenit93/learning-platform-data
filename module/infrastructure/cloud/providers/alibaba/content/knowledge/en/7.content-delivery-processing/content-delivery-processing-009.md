# Monitoring Cache Hit Ratio, Origin Traffic, and CDN Costs

An e-commerce website may deliver millions of product images, JavaScript/CSS bundles, or application installers daily. If every request reaches the origin server (**origin**) running on ECS, OSS, or another backend, the origin easily saturates, distant users suffer high latency, and data transfer costs climb. **Alibaba Cloud CDN (Content Delivery Network)** caches content copies at **Points of Presence (POPs)** near users to cut origin queries. However, merely turning on CDN only provides the caching mechanism; real effectiveness must be measured via **cache hit ratio**, **origin traffic**, HTTP errors, latency, and **both CDN and origin billing**.

This lesson belongs to the **Content Delivery and Processing** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. While building, securing, scaling, and operating Alibaba Cloud applications—spanning RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration—learners must separate delivery performance from underlying infrastructure costs. Throughout this lesson, the running scenario uses domain `static.example.com` serving product images from an OSS bucket via Alibaba Cloud CDN.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the **client → L1 POP → L2 POP → origin** flow and distinguish cache hit, cache miss, cache refresh, and prefetch.
2. Accurately compute **request hit ratio** and **byte hit ratio**, and explain why the two diverge when object sizes vary.
3. Read **Resource Monitoring** and **Real-time Monitoring** to track client traffic/bandwidth, back-to-origin traffic/bandwidth, QPS, and HTTP status codes.
4. Inspect caching of a URL with `curl`, `X-Cache`, and `Age`, distinguishing an L1 MISS from an actual origin fetch.
5. Diagnose rising origin traffic: short TTLs, origin `Cache-Control`, fragmented cache keys, query parameters, new URLs, purge/prefetch, and `Range` downloads.
6. Separate **CDN outbound fees** from **origin egress fees**—especially with OSS origins—and build cost estimates including HTTPS requests, logs, and add-on features.
7. Design dashboards, alert thresholds, remediation workflows, and before/after optimization tests without ever caching private data.

## 2. Which Hops Does a CDN Actually Transfer Data Across?

Alibaba Cloud CDN operates a tiered POP hierarchy:

- **L1 POPs** sit close to users and serve incoming requests directly.
- **L2 POPs** act as an intermediate cache tier; when L1 lacks an object, certain paths check L2 first.
- **Origin** is the authoritative source: an **OSS** bucket, **ECS/Nginx** server, IDC host, or other supported origin type.

~~~mermaid
flowchart LR
    U["User / Client"] -->|"1. HTTPS request"| L1["CDN L1 POP"]
    L1 -->|"If L1 MISS"| L2["CDN L2 POP"]
    L2 -->|"If L2 MISS"| O["Origin OSS / ECS"]
    O -->|"Origin response / egress"| L2
    L2 -->|"Relay content to L1"| L1
    L1 -->|"2. Client delivery / CDN outbound"| U
    L1 -. "Cache HIT: serve directly" .-> U
    L1 -. "Monitoring / access logs" .-> M["CDN Console / SLS"]
    O -. "Origin metrics / bill" .-> B["OSS/ECS/IDC monitoring & billing"]
~~~

The diagram depicts a logical flow: on any individual request, a POP may retrieve content from its local cache, an intermediate POP tier, or the origin depending on active policies and enabled features.

### Three Cases and Their Cost Implications

| Case | What Happens | Data to User | Does Origin Send Payload? |
|---|---|---|---|
| **L1 HIT** | L1 holds a valid object | L1 → client | Normally no |
| **L1 MISS, L2 HIT** | L1 lacks object, L2 has it cached | L2 → L1 → client | No need to re-fetch object from origin |
| **Both L1 and L2 MISS** | POP must query the origin | Origin → POP → client | Yes, generates origin traffic |

Key takeaway: **`X-Cache: MISS` at the client usually reflects L1 cache only; it does not prove the request reached the origin**. Alibaba Cloud notes that the hit ratio shown in the CDN Console reflects the L1 tier, whereas an L1 MISS may still HIT at L2. To verify real origin load, inspect **Back-to-origin Data Transfer/Bandwidth** or origin-side telemetry.

### Client Traffic vs. Origin Traffic

**Client outbound traffic** (also called *CDN outbound*) is the data POPs send to end users. It forms the primary billing basis in **pay-by-data-transfer** CDN plans.

**Back-to-origin traffic** is the data **the origin sends to CDN POPs** when POPs must fetch fresh content. It is a critical metric for origin load and origin egress cost. Alibaba Cloud CDN **does not charge a separate CDN fee for origin-fetch traffic**; however, that does not make the source free. When OSS is the origin, OSS can bill **back-to-origin traffic**; when ECS/IDC is the origin, network egress or carrier circuits may bill you.

## 3. Two Ways to Measure Cache Hit Ratio

Looking at a single "Hit Rate" number is insufficient. Alibaba Cloud CDN reports both **byte hit ratio** and **request hit ratio**.

### 3.1. Request Hit Ratio: Share of Requests Served from Cache

\[
H_{\text{request}} = \frac{R_{\text{hit}}}{R_{\text{total}}}\times 100\%
\]

Where:

- `R_hit` is the number of requests recorded as **HIT** at the cache tier per the service's measurement definition.
- `R_total` is total requests within the measured scope over the same window.
- The denominator must be non-zero; when traffic is zero, display **N/A** instead of treating hit ratio as 0%.

Suppose a domain receives **1,000,000 requests**, of which **880,000 are HIT**:

\[
H_{\text{request}}=\frac{880\,000}{1\,000\,000}\times100\%=88\%
\]

This metric helps evaluate **how often cache misses must be handled**. It reveals neither whether misses involve tiny or huge files, nor the exact fraction of requests hitting the origin when L2 caching, request coalescing, or Range fetches participate.

### 3.2. Byte Hit Ratio: Share of Data Saved from Origin

Per Alibaba Cloud CDN's formula:

\[
H_{\text{byte}} =
\frac{B_{\text{edge-to-client}}-B_{\text{origin-to-POP}}}
{B_{\text{edge-to-client}}}\times 100\%
\]

Where:

- `B_edge-to-client`: total **bytes POPs sent to clients** in the measured scope.
- `B_origin-to-POP`: total **bytes the origin returned to POPs** for content fetches.
- Use identical units, domains, and time windows when comparing.

Suppose POPs deliver **1,200 GB** to visitors while the origin sends only **300 GB** to POPs:

\[
H_{\text{byte}} =
\frac{1\,200-300}{1\,200}\times100\%=75\%
\]

Alibaba Cloud regards **byte hit ratio as a primary metric** when evaluating cache efficiency because it ties directly to the volume of data pulled from the origin.

> **Interpretation caveat:** the formula above is a product statistical convention; do not assume a strict 1:1 relationship between CDN object bytes and origin traffic. Partial Range downloads, refresh/prefetch jobs, multi-tier caches, error traffic, and mixed request types can make numbers counterintuitive—even causing origin bytes to exceed edge bytes over short windows. Always verify the dataset boundaries and aggregation rules.

### 3.3. Why Can Request Hit Ratio Be High While Byte Hit Ratio Is Low?

Consider two content groups in one interval:

| Group | Total Requests | HIT Requests | POP → Client Data | Origin → POP Data |
|---|---:|---:|---:|---:|
| Small CSS/icons | 900,000 | 855,000 | 90 GB | 9 GB |
| Large videos/files | 100,000 | 25,000 | 910 GB | 491 GB |
| **Total** | **1,000,000** | **880,000** | **1,000 GB** | **500 GB** |

Computing both ratios:

\[
H_{\text{request}}=88\%, \qquad H_{\text{byte}}=50\%
\]

The app achieves **88% request HIT** yet still fetches **half of its total data** from the origin because large files suffer high miss rates. Optimizing tiny icons further might raise request HITs while barely improving origin egress costs.

The reverse also occurs: a few huge cached files yield **high byte hit**, while floods of small uncacheable dynamic API calls yield **low request hit**. Dashboards must track **both ratios** and break down by URL/content type when needed.

### 3.4. Back-to-Origin Rate Is Not Necessarily `100% - request hit ratio`

Two *back-to-origin rate* definitions exist:

\[
R_{\text{origin-request}}=\frac{\text{requests POP sends to origin}}{\text{requests clients send to POP}}
\]

\[
R_{\text{origin-byte}}=\frac{B_{\text{origin-to-POP}}}{B_{\text{edge-to-client}}}
\]

In a simple single-tier cache, origin misses approximate `1 - HIT`. In a tiered CDN, one client request can trigger **multiple** origin subrequests or **zero** origin fetches thanks to L2 caching. Never use `1 - H_request` as a literal proxy for origin requests. Read **origin request**, **origin traffic**, and origin-side metrics directly.

## 4. What to Monitor in the Alibaba Cloud CDN Console

The service provides **Resource Monitoring** for longer-term trends and **Real-time Monitoring** for near-real-time fluctuations, plus **Resource Usage Query / Usage Overview** for reconciling billable usage.

### 4.1. Core Metrics to Watch

| Console Metric | Unit | Question Answered |
|---|---|---|
| **Data Transfer of Requests** | GB, TB over window | How much data did POPs deliver to users? |
| **Bandwidth of Requests** | Mbps/Gbps over time | What are peak/burst user-serving bandwidths? |
| **Requests and QPS** | Requests, req/s | Are request volumes growing or spiking? |
| **Byte hit ratio** | % | How much origin data transfer did CDN save? |
| **Request hit ratio** | % | What share of requests were satisfied from cache? |
| **Back-to-origin Data Transfer** | GB/TB | How much data did the origin send to CDN? |
| **Back-to-origin Bandwidth** | Mbps/Gbps | Is origin egress nearing capacity limits? |
| **HTTP status codes at edge** | Ratio/count of 2xx, 3xx, 4xx, 5xx | Where and when are users seeing errors? |
| **Origin-fetch HTTP status codes** | 2xx, 3xx, 4xx, 5xx | Is the origin returning 403/404/5xx on POP fetches? |

**Bandwidth** is transfer rate at a point in time; **traffic / data transfer** is cumulative volume transferred over an interval. Never substitute an instantaneous Mbps spike for billed GB totals.

### 4.2. Resource Monitoring: Trends and Regional Breakdowns

Hands-on workflow:

1. Sign in to the **Alibaba Cloud CDN Console** with a RAM user/role authorized to view domains and metrics.
2. Open **Resource Monitoring** and select accelerated domain `static.example.com`.
3. Select a time range **containing traffic** (e.g., 24 hours or 7 days) and an appropriate granularity.
4. Review **Data Transfer/Bandwidth of Requests**, **Back-to-origin Data Transfer/Bandwidth**, **Requests**, **Hit Rate**, and **HTTP Status Codes** sequentially.
5. Record baseline values before and after TTL updates, new build deploys, purges, or marketing campaigns.
6. Across multiple domains, compare static domains separately from API domains rather than aggregating everything together.

Per Resource Monitoring docs updated August 2026, in the Console:

| Granularity | Max Query Span per Request | Console Historical Retention | Expected Delay |
|---|---|---|---|
| **5 minutes** | 3 days | 90 days | ~15 minutes |
| **1 hour** | 31 days | 90 days | ~4 hours |
| **1 day** | 90 days | 90 days | ~04:00 the next day |

API retention may differ from Console retention; verify limits for the **exact API and granularity** rather than assuming infinite history on every dashboard.

### 4.3. Real-Time Monitoring: Catching Near-Real-Time Spikes

Open **Real-time Monitoring**, filter by domain and the last 1 hour to view **bandwidth, traffic, requests/QPS, back-to-origin metrics, cache hit**, and error codes. Cache-hit-ratio optimization docs note a **1-minute** sampling window with roughly **3-minute** delay for real-time metrics—so this is near-real-time telemetry, **not packet-by-packet live logs**.

A cache policy update also takes several minutes to propagate to POPs, plus metric aggregation lag. When running before/after comparisons, wait until changes have fully propagated.

### 4.4. Monitoring Differs from Billing

Alibaba Cloud highlights an important distinction:

- **Resource/Real-time Monitoring** typically aggregates geography by **client IP address or ISP**.
- **Usage/Billing** aggregates by **POP location and billing region** according to billable traffic/bandwidth rules.
- **CDN access logs** record application-layer payload/response sizes, whereas network-layer billed traffic also includes TCP/IP headers, retransmissions, and network overhead.

Therefore, **never expect Resource Monitoring charts, SLS log sums, and billed GB on invoices to match down to the exact byte**. For financial reconciliation, use **Usage Overview / Billing Details** broken down by account, domain, billing region, and billable item.

## 5. Inspecting Cache Hit Behavior on a Single URL via HTTP Headers

Aggregate ratios do not tell you **which URLs are missing**. Start with a real object, such as:

`https://static.example.com/images/products/item-101.v3.webp`

Use a domain and test object owned by your lab. Ensure the accelerated domain's DNS record CNAMEs to the CDN target; if DNS still points straight to OSS/ECS origin, all cache measurements are invalid.

### 5.1. Checking DNS and Cache Headers

~~~bash
# Run only on an accelerated domain you are authorized to test
nslookup static.example.com

# Use GET to inspect caching, discarding body while printing response headers
curl -sS -D - -o /dev/null \
  "https://static.example.com/images/products/item-101.v3.webp"

# Repeat GET on the same URL after a suitable pause
curl -sS -D - -o /dev/null \
  "https://static.example.com/images/products/item-101.v3.webp"
~~~

CDN docs recommend **GET** when testing cache status: **HEAD** requests (`curl -I`) may bypass body-caching logic in some setups.

| Header | How to Interpret |
|---|---|
| `X-Cache: HIT` | This request hit at the cache layer reported by the header |
| `X-Cache: MISS` | Missed at L1; does not prove the origin returned the body |
| `Age` | Age of cached object in seconds; interpret alongside HIT/MISS |
| `X-Swift-CacheTime` | Total object TTL per CDN header where emitted |
| `Cache-Control` | Origin/response cache directives; inspect `public`, `private`, `no-store`, `max-age` |
| `ETag`, `Last-Modified` | Version validation metadata when implemented |
| `Content-Type`, `Content-Length` | Object MIME type and size, useful for grouping |

Simulated first-request response:

~~~http
HTTP/2 200
content-type: image/webp
cache-control: public, max-age=86400
x-cache: MISS
age: 0
content-length: 245760
~~~

Simulated follow-up response from a POP holding the cached object:

~~~http
HTTP/2 200
content-type: image/webp
x-cache: HIT
age: 42
x-swift-cachetime: 86400
content-length: 245760
~~~

These are **illustrative outputs**, not captured from a live account. A CDN has many POPs and tiers; consecutive requests from different locations can hit different POPs, so a second request is not guaranteed to HIT everywhere.

### 5.2. Spotting Unexpected Caching Behavior

If `X-Cache` is missing, verify DNS, HTTP redirects, and which host actually served the request. If responses carry `Cache-Control: no-store`, personal content types, or user cookies, **never force-cache them** just to inflate hit ratios. If URLs contain `?token=...`, `?timestamp=...`, or tracking parameters, inspect **cache keys** and authorization before stripping parameters.

**Never paste URLs containing signed tokens or personal data into shared screenshots or logs.** Test with a public, versioned asset instead.

## 6. Gathering Request-Level Detail from CDN Access Logs

**Offline logs** let you download raw request logs for historical investigation; **real-time log delivery** streams logs to **Simple Log Service (SLS)** for near-instant querying. Enable real-time delivery when building per-URL/content-type dashboards or debugging misses quickly, while budgeting for **log delivery and SLS fees**.

### 6.1. Log Fields That Pinpoint Causes of MISSes

Per 2026 real-time log documentation, common fields include:

| Field (Real-Time Log) | Interpretation |
|---|---|
| `domain` | Accessed accelerated domain |
| `hit_info` | `HIT` or `MISS` at L1, **excluding certain dynamic/live requests** |
| `response_size` | Edge response size |
| `request_time` | Response duration in milliseconds |
| `return_code` | HTTP status code returned to client |
| `content_type` | Content MIME type |
| `unixtime` | Request Unix timestamp |
| `uuid` | CDN request trace/request ID |
| `user_agent` | Client user-agent string |

Additional fields such as URI/path, HTTP method, source region, and client IP depend on log format and enabled options. **Never estimate origin bytes by summing `response_size` on `MISS` rows**: that measures bytes **edge sent to clients**, whereas L1 MISSes can HIT at L2, and Range requests or prefetching produce different origin volumes.

### 6.2. Illustrative SLS Queries

Assume your Logstore has real-time delivery active and indexes enabled for `hit_info`, `response_size`, `domain`, and `return_code`. Inspect a few records in **Raw Logs** first to verify exact field names, and filter to your analysis time range.

**Count HIT vs. MISS requests:**

~~~sql
*
| SELECT hit_info, count(*) AS requests
  FROM log
  GROUP BY hit_info
  ORDER BY requests DESC
~~~

**HIT ratio among requests carrying `hit_info` of HIT or MISS:**

~~~sql
*
| SELECT
    count_if(hit_info = 'HIT') AS hits,
    count_if(hit_info = 'MISS') AS misses,
    100.0 * count_if(hit_info = 'HIT')
      / nullif(count_if(hit_info IN ('HIT', 'MISS')), 0) AS hit_percent
  FROM log
~~~

This figure can **differ from the domain's official request hit ratio** because it includes only rows with `hit_info` in SLS, subject to sampling/delivery, L1 scope, and content classification. Use official Console/API metrics for top-level reporting, and use SLS logs to pinpoint **which URLs cause MISSes**.

**Filter HTTP 5xx errors at the edge:**

~~~sql
*
| SELECT return_code, count(*) AS requests
  FROM log
  WHERE try_cast(return_code AS bigint) >= 500
  GROUP BY return_code
  ORDER BY requests DESC
~~~

**Total recorded edge response bytes by cache status (not origin bytes):**

~~~sql
*
| SELECT hit_info,
         sum(try_cast(response_size AS bigint)) AS edge_response_bytes
  FROM log
  GROUP BY hit_info
~~~

Before running SQL in production, verify support for `count_if`, `try_cast`, Logstore/index permissions, and SLS Query version; substitute `sum(CASE WHEN ... THEN 1 ELSE 0 END)` if needed. Exact column names depend on your active log schema.

### 6.3. Choosing Logs, Monitoring, or Origin Access Logs

- **Resource Monitoring:** unified official CDN trends, ideal for dashboards.
- **Real-time logs/SLS:** identifies exact URLs, content types, queries, status codes, or clients driving MISSes.
- **OSS request metrics / ECS Nginx access logs:** verifies requests actually reaching the origin, origin status codes, and real origin egress.
- **Billing/Usage:** confirms actual billed amounts, billable items, and regions.

No single source answers every question. Seeing an edge `MISS` with no matching OSS log entry at the same timestamp is completely normal when L2 served the request.

## 7. Origin Traffic: Observing Real OSS and ECS Load

### 7.1. When OSS Is the Origin

For OSS objects, three traffic legs exist:

~~~mermaid
flowchart LR
    USER["Client"] -->|"GET"| EDGE["CDN L1/L2"]
    EDGE -->|"Miss: origin fetch request"| OSS["OSS bucket origin"]
    OSS -->|"Origin bytes: may be billed by OSS"| EDGE
    EDGE -->|"CDN outbound bytes: billed by CDN"| USER
~~~

Track **OSS back-to-origin traffic** in OSS telemetry and bills in addition to **CDN origin traffic** in the CDN Console. Alibaba Cloud CDN and OSS bill **independently**.

OSS/CDN docs updated October 2026 explain that when an origin is configured accurately as type **OSS Domain**, OSS identifies CDN back-to-origin traffic and can apply **preferential back-to-origin pricing** subject to regional/plan rules. Misconfiguring the origin as a generic **Origin Domain Name** can cause OSS to bill standard Internet outbound rates without the preference.

Verify **Origin Server Type**, bucket/region, hostname, bucket permissions, and applicable pricing before optimizing. For private buckets, configure the **Alibaba Cloud-supported private origin access mechanism**—never make a bucket public just so the CDN can read it.

### 7.2. When ECS, ALB, or IDC Is the Origin

If Nginx on ECS serves as origin, CDN MISSes generate:

- **Origin outbound traffic** through EIP/NAT/gateway depending on routing.
- Increased request count and I/O on ECS/ALB.
- Higher CPU, disk throughput, connection pool usage, and `5xx` errors under peaks.
- Network/origin infrastructure charges per service billing models.

Dropping origin traffic does not immediately slash fixed ECS bills: instance sizes, counts, disks, and ALBs still incur baseline charges. CDN optimization lowers load and enables reducing scale/capacity over time based on real measurements.

### 7.3. Calculating Throughput and Capacity

Suppose CDN reports **450 GB of origin traffic** over 24 hours. Average bandwidth is roughly:

\[
450 \times 8 \times 10^9 / 86400 \approx 41.7\,\mathrm{Mbps}
\]

Using decimal GB. That average **masks peak bandwidth**: all traffic might burst into a 10-minute window, overwhelming ECS or origin uplinks. Always inspect time-series **Back-to-origin Bandwidth** and origin scaling headroom.

An SRE team should monitor **origin GB/day**, **peak Mbps**, **origin req/s**, **origin 5xx**, **latency**, and both cache hit ratios together. If byte hit drops while origin bandwidth jumps, check whether large files recently expired or were purged in bulk.

## 8. Reading a CDN Bill: Never Confuse Traffic, Requests, and Add-On Features

Per Alibaba Cloud CDN Billing Overview (updated October 2026), primary billable items are:

| Component | Unit / Basis to Verify | Billing Party |
|---|---|---|
| **CDN outbound data transfer** | GB/TB sent from POPs to clients, per billing region | CDN basic service (traffic mode) |
| **CDN peak bandwidth** | Bandwidth per selected billing rule, replacing traffic billing in basic service | CDN basic service (bandwidth mode) |
| **HTTPS requests for static content** | Static HTTPS request count per product rules | CDN value-added service |
| **QUIC requests for static content** | QUIC request count per product rules | CDN value-added service |
| **Real-time log delivery** | Log volume delivered per product rules | CDN/SLS per item |
| **Origin fetch from OSS** | GB returned from origin to POP (plus OSS request/storage fees) | OSS |
| **Origin egress from ECS/IDC** | GB/bandwidth per network path and contract | ECS/EIP/ISP/carrier per architecture |

**Default billing:** CDN basic service defaults to **pay-by-data-transfer** (post-paid), with **pay-by-peak-bandwidth** selectable where supported. Prepaid resource plans can offset eligible items, subject to region, applicability, and expiry rules—**a CDN traffic plan does not offset OSS back-to-origin fees or HTTPS request charges**.

**CDN and DCDN/ESA do not share identical price books.** If an accelerated domain runs on DCDN or Edge Security Acceleration, review that product's specific pricing and bills separately.

### 8.1. Budget Formula Without Fabricating Unit Prices

Under pay-by-data-transfer, estimate:

\[
\begin{aligned}
C_{\mathrm{total}} \approx&
\sum_r (D_{\mathrm{cdn},r}\times P_{\mathrm{cdn},r})\\
&+ D_{\mathrm{origin}}\times P_{\mathrm{origin}}\\
&+ N_{\mathrm{https}}\times P_{\mathrm{https}}
+ C_{\mathrm{log}} + C_{\mathrm{other}}
\end{aligned}
\]

Where `r` is the **billing region**, `D_cdn,r` is client-delivered traffic in that region, `D_origin` is origin-to-POP traffic, and `N_https` is billable HTTPS requests. Look up every unit price `P` from **current published pricing or your contract**—never apply a Singapore unit rate globally to users across other regions.

If an account uses **peak-bandwidth billing**, replace the basic traffic term with the matching bandwidth formula. Never add **both basic billing modes** together for the same usage as if billed twice for traffic and peak bandwidth simultaneously.

### 8.2. Scenario Budget Example

Suppose a CDN delivers **12 TB/month** to clients with **3 TB** fetched from an OSS origin. The business evaluates a cache-policy optimization lowering origin fetch to **1.8 TB** while client delivery stays flat.

| Metric | Before Optimization | After Optimization (Hypothetical) |
|---|---|---|
| CDN outbound to clients | 12 TB | 12 TB |
| OSS → CDN origin traffic | 3 TB | 1.8 TB |
| Byte hit ratio per formula | 75% | 85% |
| Origin traffic reduction | — | 1.2 TB (40%) |
| Basic CDN fee (fixed outbound) | Depends on rate/mode | **Does not drop solely from higher hit ratio** |
| OSS back-to-origin per-GB fee | Depends on OSS rate | Likely drops with 1.2 TB saved fetches |
| HTTPS request/log fees | Depends on request/log volume | Roughly unchanged |

This example highlights an often-overlooked reality: **CDN outbound to users is billed separately**, so raising cache hit ratios cuts **origin cost and origin load**, rather than **shrinking the volume of content sent to clients**. Cutting CDN outbound requires compression, modern image formats, smaller bundles, or eliminating unnecessary requests.

### 8.3. Why Do Billing and Logs Diverge?

Alibaba Cloud notes that network-layer billed traffic can **exceed** access-log byte sums due to TCP/IP headers, retransmissions, and measurement differences. Regional billing attribution also differs from client-IP dashboards. To reconcile:

1. Confirm **account UID**, CDN/DCDN product type, and billing cycle.
2. Open **CDN Usage Overview** filtered by **billable item + billing region + domain + time range**.
3. Cross-check **Billing Details** over the exact same account, window, and billing rules.
4. Inspect the **OSS bill** (origin egress, requests, storage) when OSS is the origin.
5. Account for measurement rules, rounding, regional mapping, billing lag, and value-added charges.

Per October 2026 billing docs, CDN bills typically finalize **3–4 hours** after a billing cycle closes. Never conclude "no charges occurred" before billing settlement finishes.

## 9. Common Causes of Low Hit Ratio and High Origin Traffic

### 9.1. Short TTL or Unmatched Cache Rules

When TTL is too short, cached objects expire quickly and POPs repeatedly revalidate/re-fetch. Check:

- Whether accelerated domain rules match the exact **directory or file suffix**.
- **Priority** between broad rules like `/` and specific rules like `/images/`.
- Whether the origin emits `Cache-Control: no-cache`, `no-store`, `max-age=0`, or `Pragma: no-cache`.
- Whether objects are being **refreshed/purged** before TTL expiry.
- Whether CDN config changes finished deploying to POPs.

**Never set high TTLs blindly.** Personalized HTML, carts, tokens, and user-data APIs may require `private`/`no-store`. Long TTLs belong only on public resources with clear update strategies.

### 9.2. Cache Key Fragmented by Query Strings

The following URLs may point to **the exact same image**:

~~~text
/images/a.webp?utm_source=email
/images/a.webp?utm_source=social
/images/a.webp?utm_source=ads
~~~

If the CDN retains all query parameters in the **cache key**, three URLs become three distinct cached objects, dropping hit ratio and raising origin fetches. Configure **Ignore URL Parameters** or **Custom Cache Key** to strip tracking parameters that do not affect content.

**Risk:** if `?size=small` and `?size=large` return different bytes, stripping `size` from the cache key serves the wrong object. If `?token=...` enforces authorization, misconfiguring ignore rules can leak private files across users. Classify all parameters before altering rules.

### 9.3. Mutable Objects Without Versioning

If `/logo.png` changes at the origin while its cache TTL remains long, POPs continue serving the old file. The preferred strategy for static assets is **versioning object names or paths**, e.g., `/assets/app.9f31b2.js`. On deploy, the new URL pulls fresh content cleanly while the old version stays cached without requiring broad purges.

Use **purge/refresh** for urgent in-place updates, keeping in mind it can spike origin fetches right after invalidation. **Prefetch/preheat** warms caches before campaigns or launches, yet prefetch itself pulls from the origin—throttle batches to avoid overwhelming the origin.

### 9.4. Large Files and Range Origin Fetch

Videos, installers, or archives spanning hundreds of megabytes are often requested via `Range`. If a client requests only the first 5 MB of a 2 GB file while the POP downloads the entire 2 GB from origin, origin bytes far exceed edge bytes served.

**Range origin fetch** lets POPs fetch only required byte ranges where supported by origin and CDN. Before enabling, verify:

- The origin supports HTTP `Range` and returns valid `206 Partial Content`.
- Cache rules, `ETag`/`If-Range`, compression, and app logic are compatible.
- Video seek / small-range request rates and net post-change impact.
- Do not assume Range always cuts request counts: it can increase **origin subrequests** while cutting transferred bytes.

### 9.5. Dynamic or Personalized Resources

APIs like `/cart`, `/checkout`, or `/account` return user-specific payloads. Trying to boost hit ratio by share-caching these causes **cross-account data leaks**—a critical security breach.

For dynamic content, other edge acceleration features may optimize transport; never force caching by default. Partition domains and paths cleanly, for example:

| Path | Trait | Cache Suggestion |
|---|---|---|
| `/assets/*.js` with hashed filenames | Immutable post-build | Long TTL, versioned URLs |
| `/images/products/*.webp` | Public images updated by version | TTL aligned with update cadence |
| `/catalog/public.json` | Scheduled public data | Short-medium TTL, controlled invalidation |
| `/api/cart` | Per-user data | No shared cache |
| `/auth/token` | Credentials/tokens | No shared cache; redact secrets from logs |
| `/video/episode-01.mp4` | Large file with Range | Appropriate TTL, evaluate Range fetch |

## 10. Investigation Playbook: Hit Ratio Drops After a Release

**Scenario:** domain `static.example.com` normally runs at 88% byte hit ratio and 150 GB/day origin traffic. After a frontend release, byte hit drops to ~68.5% and origin traffic jumps to 410 GB/day while user traffic grew only 10%.

### Step 1 — Lock Down Metric Scope

Record the **release timestamp in UTC**, domain, account, billing/monitoring region, and granularity. Compare equivalent **pre-release** and post-release time windows rather than comparing off-peak hours to peak hours.

### Step 2 — Break Down Client Traffic vs. Origin

| Metric | Before | After | Question |
|---|---:|---:|---|
| Byte hit ratio | 88% | 68.5% | Which large files are newly missing? |
| Client traffic | 1,250 GB/day | 1,300 GB/day | Did real user demand jump significantly? |
| Origin traffic | 150 GB/day | 410 GB/day | Did TTL, cache key, or purges change? |
| Origin HTTP 5xx | 0.2% | 1.5% | Are MISSes overloading the origin? |
| Request QPS | 500 avg | 550 avg | Gradual growth or sharp hourly spikes? |

Numbers are hypothetical. Before: `(1250 - 150) / 1250 = 88%`; after: `(1300 - 410) / 1300 ≈ 68.5%`. **If another dashboard reports 63%** for the same period, check scopes, sampling, time windows, units, and calculation formulas rather than forcing numbers to match. Never treat sample tables as real billing or telemetry.

### Step 3 — Verify Domain and Cache Headers

Run `nslookup` and `curl` GET against both an old and a new asset. Inspect `X-Cache`, `Age`, `Cache-Control`, and `Content-Length`. If the new release emitted new hashed filenames, a temporary MISS increase is normal while caches populate.

### Step 4 — Group MISSes by Pattern

Open CDN access logs/SLS and identify:

- Paths/extensions generating the highest MISS counts.
- Large, heavily accessed objects.
- Query strings injecting `cache_bust` or timestamps on every request.
- Unintended `Cache-Control: no-store` from the origin.
- Elevated `404`/`5xx` counts returned by the origin.
- Whether an automated purge/refresh fired across broad paths right after deploy.

### Step 5 — Form Hypotheses and Apply Minimal Changes

| Signal | Hypothesis | Safe Validation |
|---|---|---|
| New hashed JS/CSS MISS heavily for 1–2 hours | Cold cache post-release | Prefetch hot assets and let caches warm |
| Same image gets thousands of `utm_*` variants | Fragmented cache key | Strip tracking params only, retain content params |
| Static images emit `no-store` | Misconfigured origin cache header | Fix origin cache headers for **public assets**; canary test |
| Videos pull excessive origin GB | POP fetches full file for small Range | Check `206` support and Range origin fetch |
| High MISS plus rising origin 5xx | Overloaded origin | Measure capacity/request patterns; apply prefetch or proper caching |
| High `HIT` yet users still see slowness | Bottleneck is no longer cache | Check network, TLS, asset sizes, DNS, browser waterfall |

### Step 6 — Re-Measure and Assess Cost Impact

After adjusting rules, wait for POP propagation and monitoring lag. Compare **byte hit, request hit, origin GB, peak origin Mbps, edge 5xx, latency, CDN usage, and OSS egress** over matched domains and windows—never declare victory from one URL hitting cache.

If rollback is required, preserve old rule configs and document cache-freshness impacts. Double-check that sensitive paths were never flipped to `public` or mixed into shared keys.

## 11. Designing Dashboards, SLOs, and Alerts

Different workloads have different caching targets. Image-heavy static sites target high byte hit ratios; dynamic APIs requiring `no-store` legitimately show low hit ratios. **Never apply a blanket 90% threshold to every accelerated domain.**

### 11.1. Recommended Dashboard Layout

| Dashboard Row | Metrics | Breakdown Dimensions |
|---|---|---|
| **Cache** | Byte hit ratio, request hit ratio | Domain, time, content type |
| **Traffic** | CDN outbound GB, edge Mbps/QPS | Domain, client region/carrier |
| **Origin** | Origin GB, peak Mbps, origin fetch status codes | Origin type/domain, time |
| **Quality** | Edge 4xx/5xx, origin 4xx/5xx, latency | Domain, URL groups |
| **Cost** | CDN basic usage, HTTPS requests, real-time logs, OSS origin egress | Account, billing region, product |
| **Data quality** | Metric freshness, SLS delivery lag, missing logs | Pipeline source |

### 11.2. Change- and Baseline-Driven Alerts

Useful alerts include:

- **Byte hit ratio drops significantly below baseline for 15–30 minutes**, provided traffic volume is high enough to be statistically meaningful.
- **Origin bandwidth exceeds 70–80% of validated capacity** across multiple consecutive windows.
- **Origin-fetch 5xx rises** alongside QPS/origin bytes—catching upstream failures before edge 5xx surges.
- **Sudden spikes in CDN outbound GB or HTTPS requests** to spot campaigns, bot traffic, or client bugs.
- **CDN/OSS costs approaching budget caps** or resource plans nearing exhaustion.
- **Delayed or empty monitoring data** while traffic remains active, indicating metric/log pipeline issues.

Percentage thresholds above are design examples, **not official defaults**. Factor in seasonality, regional traffic shifts, metric lag, and comparison windows. A one-minute hit-ratio dip during low traffic does not warrant a critical page.

### 11.3. Usage Caps and User Availability Risk

CDN supports **traffic caps, bandwidth caps, and HTTPS request caps** to prevent runaway bills. Per Alibaba Cloud docs, once a threshold trips, the accelerated domain can be **taken offline** until the configured re-enable time. Because this is a **cost guardrail with direct availability impact**, never enable caps without an escalation plan, clear ownership, and business sign-off on taking the domain offline.

## 12. Safe Operations: Caching vs. Private Data

Cache optimization is simultaneously a performance problem **and** a data-isolation problem. One misconfigured rule can expose User A's response to User B.

**Control checklist:**

1. Classify URLs into public static, public dynamic, private dynamic, and authenticated content.
2. Never override `Cache-Control: private` / `no-store` on user-specific data without a verified cache-key and authorization architecture.
3. Audit cookies, `Authorization` headers, query tokens, and signed URLs so authenticated responses never enter a shared cache key.
4. Enforce least-privilege RAM/STS for operators managing CDN and OSS origins; keep buckets private using supported CDN origin-fetch authorization.
5. Minimize logging client IPs, query tokens, user agents, and sensitive payloads; enforce retention and access controls on SLS.
6. Audit all changes to cache rules, TTLs, refresh/prefetch, and origins via ActionTrail or change management.
7. Evaluate hotlink protection, URL signing, DDoS/WAF, or edge security services aligned with architecture and threat requirements.

**Never turn on "Ignore no-cache headers from origin" domain-wide** to chase higher hit ratios. While helpful for misconfigured public static assets, it is dangerous if the domain ever serves private responses.

## 13. Comprehensive Lab: Before-and-After Cache TTL Measurement

**Lab context:** product images reside in an OSS bucket delivered by Alibaba Cloud CDN via `static.example.com`. Operations wants to lower origin traffic while ensuring image updates appear on schedule.

**Prerequisites:** an existing accelerated domain with permissions to view CDN monitoring and OSS usage. Rule-editing permissions are needed only if configuration changes are authorized; creating new domains/CDN/OSS/SLS resources can incur charges, so analysis may also use simulated datasets.

### Part A — Capture Baseline

In **Resource Monitoring**, record metrics for the same domain and 24-hour window:

| Metric | Before | After Optimization |
|---|---|---|
| Total CDN requests | … | … |
| Request hit ratio | … | … |
| Byte hit ratio | … | … |
| Client data transfer (GB) | … | … |
| Origin data transfer (GB) | … | … |
| Peak origin bandwidth (Mbps) | … | … |
| Edge HTTP 5xx (%) | … | … |
| Origin HTTP 5xx (%) | … | … |
| CDN usage / billable region | … | … |
| OSS origin egress (GB) | … | … |

Inspect **Real-time Monitoring** around the test hour and verify data retention. If working with simulated numbers, compute ratios using Section 3 formulas.

### Part B — Inspect Representative URLs

Pick **two public objects**: one hot image and one rarely accessed image. Run GET via CDN to record `X-Cache`, `Age`, cache headers, and response sizes. Confirm the DNS CNAME resolves to CDN and verify which TTL rule matches.

### Part C — Propose or Apply Optimization

Assume images currently use a **60-second** TTL despite actually being versioned and changing only on deploys. Propose **24 hours** or longer per company freshness policy, scoped strictly to a test image prefix while leaving dynamic API rules untouched.

If authorized to edit lab rules, update the TTL for `/images/products/`, verify **config status Success**, and avoid domain-wide purges. For versioned images, publish new versioned URLs instead of flushing caches globally.

### Part D — Re-Measure

Wait for caches to warm and Monitoring metrics to settle; compare against a time window with matching traffic patterns. Interpret results:

- **Byte hit rises, origin GB drops, client GB stays flat:** origin egress savings achieved.
- **Request hit rises while byte hit stays flat:** investigate large files.
- **Origin 5xx drops while edge 5xx rises:** investigate POP/routing/WAF/other app errors.
- **Bill hasn't changed yet:** check billing lag, cycle boundaries, billing mode, resource plans, unchanged CDN outbound, or pending OSS updates.

### Part E — Write an Evidence-Backed Conclusion

Report template:

~~~text
Domain: static.example.com
Window baseline / comparison: [UTC start, UTC end]
Content scope: /images/products/ (public, versioned)
Change: cache TTL 60s -> 24h
Byte hit ratio: ...% -> ...%
Request hit ratio: ...% -> ...%
Origin data transfer: ...GB -> ...GB
Client data transfer: ...GB -> ...GB
Origin error rate: ...% -> ...%
Validation: X-Cache, Age, OSS usage, CDN Usage Overview
Cost impact: estimated origin egress reduction using current OSS price
Risks: stale objects, personalization, cache-key changes
Rollback: restore old rule and verify after propagation
Owner and change ticket: ...
~~~

**Completion criteria:** learners calculate both hit ratios, explain why **origin traffic differs from CDN outbound**, prove cache behavior with GET requests and logs, never cache private data, estimate two-sided costs, and explain gaps among Monitoring, Logs, and Billing.

## 14. Self-Assessment Questions

1. Why does `X-Cache: MISS` not guarantee the object was just fetched from OSS?
2. A domain shows 90% request HIT yet only 40% byte hit. Which group of objects should you inspect first?
3. Why might a 50% drop in origin traffic **not** cut CDN outbound fees by 50%?
4. When Resource Monitoring GB differs from Billing Details, which scopes and measurement layers explain the gap?
5. If public images are fragmenting cache under `?utm_source`, how should you adjust the cache key without breaking meaningful query parameters?
6. The CDN is caching `/api/cart` containing per-account data. What must you stop or fix before optimizing HITs further?
7. Why can raising TTL improve byte hit while risking stale content? How do versioned asset URLs solve this?
8. When downloading only 5 MB from a 2 GB video, why can Range origin fetch cut origin traffic?
9. Origin HTTP 503 rises alongside origin bandwidth while L1 HIT drops. How do you distinguish a cache-policy issue from an origin-capacity issue?
10. When using OSS as origin, why verify `Origin Server Type = OSS Domain` and check OSS bills too?
11. If you enable real-time logs for a week of analysis, which new cost items can appear?
12. If a traffic cap takes a domain offline, what business risks must be evaluated beforehand?

## 15. Official Reference Documentation

The resources below reflect Alibaba Cloud CDN guidance published or updated in 2026. Menu names, quotas, retention, billing regions, and unit rates are subject to change; verify against your specific account, product, region, and contract before production rollout.

- [CDN – Increase the cache hit ratio](https://www.alibabacloud.com/help/en/cdn/use-cases/increase-the-cache-hit-ratios-of-alibaba-cloud-cdn): request/byte ratios, real-time monitoring, causes of MISSes, cache TTL, query params, Range, and prefetch.
- [CDN – Resource Monitoring](https://www.alibabacloud.com/help/en/cdn/user-guide/resource-monitoring): traffic, bandwidth, requests, cache hit, origin fetch, status codes, granularity, and delay.
- [CDN – Real-time Monitoring](https://www.alibabacloud.com/help/en/cdn/user-guide/real-time-monitoring): near-real-time charts, QPS, and origin traffic.
- [CDN – Cache overview](https://www.alibabacloud.com/help/en/cdn/user-guide/what-is-caching): L1/L2/origin hierarchy, TTL, and cache keys.
- [CDN – Cache troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/cache-troubleshooting): CNAME checks, GET `curl`, `X-Cache`, `Age`, diagnosing broken caching.
- [CDN – Real-time log fields](https://www.alibabacloud.com/help/en/cdn/user-guide/fields-in-real-time-logs): `hit_info`, `response_size`, `return_code`, and SLS fields.
- [CDN – Offline logs](https://www.alibabacloud.com/help/en/cdn/user-guide/offline-logs-quick-start): downloading logs and interpreting L1 HIT/MISS.
- [CDN – Billing overview](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-overview): billable items, billing methods, CDN outbound vs. origin traffic, billing regions.
- [CDN – Billing of basic services](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-rules-of-basic-services): pay-by-data-transfer, pay-by-peak-bandwidth, and usage/log discrepancies.
- [CDN – Billing of OSS content acceleration](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-of-oss-content-acceleration): three traffic legs, OSS back-to-origin charges, and resource plans.
- [CDN – Accelerate OSS resources](https://www.alibabacloud.com/help/en/cdn/use-cases/accelerate-the-retrieval-of-resources-from-an-oss-bucket-in-the-alibaba-cloud-cdn-console): origin config, caching, caps, alerts, and costs.
- [OSS – Traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees): OSS traffic fee classification, `CdnOut` code, and Internet traffic.
- [CDN – Real-time log delivery to SLS](https://www.alibabacloud.com/help/en/cdn/user-guide/overview-1): collecting request logs and delivery fees.

**Operational principle:** measure both **request hit and byte hit**, analyze **origin bytes and origin errors**, verify **cache keys/TTLs/headers** per content group, and reconcile **CDN Usage/Billing alongside origin fees**. Every optimization must preserve content correctness, data privacy, observability, and budget guardrails.
