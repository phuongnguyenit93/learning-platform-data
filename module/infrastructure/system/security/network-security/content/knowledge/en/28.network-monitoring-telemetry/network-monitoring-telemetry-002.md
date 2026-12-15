# Availability, Latency, Throughput, and Error Rate: Four Core Signals in Network Monitoring

## 1. Why Must All Four Signals Be Measured Together?

A service may return `200 OK` yet take 12 seconds; a link may reach 1 Gbit/s in a benchmark yet drop packets frequently; a monitoring system may report *up* while users in one region cannot resolve DNS. That is why **availability, latency, throughput, and error rate** must be measured together, along the **right experience boundaries and operational objectives**.

In the **Network Monitoring and Telemetry** chapter of the **SECURITY_NETWORK_SECURITY** module, these signals support both operations and security: identifying misconfigured network segmentation or false-positive firewall blocks, VPN/IDS/IPS-induced latency, DNS/TLS faults, cloud load balancers losing backends, or anomalous traffic flows degrading services. They can also signal configuration issues, load shifts, network faults, or denial-of-service attacks; **root cause cannot be concluded from a single chart**.

### Learning Objectives

After this lesson, learners will be able to:

1. Define the four signals and specify **measurement units, measured subjects, measurement boundaries, and time windows**.
2. Distinguish **endpoint availability**, network path *reachability*, and *successful user journeys*.
3. Analyze **DNS, TCP/QUIC, TLS, request, server, network, and queue** latency along with the difference between mean and p95/p99.
4. Distinguish **throughput**, **goodput**, packet rate, link utilization, bps/Bps, and the impact of retransmissions.
5. Design **error rates** with proper denominators, classify transport/DNS/TLS/HTTP/app errors, and avoid mistaking security denies for outages.
6. Calculate **SLIs, SLOs, error budgets**, evaluate burn rates, and set impact-based alert conditions.
7. Choose telemetry sources: **synthetic probes, passive metrics, logs, traces, NetFlow/IPFIX, packet captures, and cloud flow logs**.
8. Build safe metric dashboards/queries/alerts with **counters, gauges, histograms, PromQL**, controlling cardinality and missing data.
9. Perform **positive/negative tests** for both legitimate services and flows intentionally blocked by segmentation.
10. Write diagnostic runbooks and evidence-based case studies instead of guessing from correlation.

> **Practice scope:** Addresses such as `192.0.2.10`, `198.51.100.20`, `203.0.113.10` and domains `*.example.test` are for examples, not real resources to access. Only send probes or pull telemetry from networks, clusters, and systems you are authorized to access. Do not run high-volume load tests, broad scans, disable firewalls, or capture packets containing others' data for exercises. Formulas/queries are examples that must be adapted to actual labels, exporters, and policies.

## 2. Measurement Model: The Four Signals Say Different Things

| Signal | Primary Question | Common Representation | Easy-to-Misread Scenario |
|---|---|---|---|
| **Availability** | Does the service perform the required function when requested? | % success over time or per request | ICMP to node is OK while the API fails completely |
| **Latency** | How long does it take to get a result, especially for the slowest requests? | ms/s; p50, p95, p99; distribution | Low average while 1% of users wait a very long time |
| **Throughput** | How much data or work is completed per unit of time? | bit/s, B/s, packets/s, requests/s | 1 Gbit/s wire traffic while useful goodput is low |
| **Error rate** | How many requests/sessions/packets fail under the chosen definition? | % or errors/s, loss rate | HTTP 403 from correct policy counted as an app error |

A hypothetical example:

~~~text
System: api.example.test, measured from Region A clients over 5 minutes
Availability: 99.2% successful requests
p50 latency: 45 ms
p99 latency: 1,450 ms
HTTP 5xx error rate: 0.6%
Business throughput: 3,200 successful requests/s
Network egress: 720 Mbit/s
~~~

These figures **do not replace each other**. 99.2% successful requests can still include many slow requests breaching the SLO; 720 Mbit/s does not tell whether 3,200 RPS is high or low if payload sizes change. You must know the **denominator, traffic direction, time window, slice, protocol, and where the measurement was taken**.

### 2.1. Choose the Observation Boundary Before Setting Metrics

~~~mermaid
flowchart LR
    U["Client / user"] --> DNS["DNS resolver"]
    U --> LB["CDN / LB / WAF"]
    LB --> IN["Ingress / firewall"]
    IN --> API["Application Pod"]
    API --> DB["Database"]
    T["Telemetry"] -. "Probes, logs, metrics, traces and flows" .-> U
    T -. "Per hop" .-> LB
    T -. "Per hop" .-> API
    T -. "Per hop" .-> DB
~~~

*Client-facing end-to-end availability* differs from *backend availability*. When an API returns `503` from ingress due to missing endpoints, the backend host may still be running. Similarly, users can lose the ability to call a service due to DNS, VPN routes, TLS hostname mismatch, or ZTNA policy even though the server process and Kubernetes Pod are Ready.

### 2.2. Distinguishing Observations and Evidence

- **Metric:** sampled/aggregated quantitative data, well-suited for trends, SLOs, and alerts.
- **Log:** discrete events such as request status, DNS failure, firewall drop, authentication deny.
- **Trace:** traversal across multiple services, span durations, and context propagation.
- **Flow record:** connection/5-tuple statistics, bytes/packets, source/destination, and action depending on the source.
- **Packet capture:** actual packets at a specific point, useful when protocol-level evidence is needed, but high in cost, privacy impact, and sensitivity.

**No single data source observes every hop completely.** A reverse proxy may terminate TLS and open a new TCP connection, NAT alters IPs/ports, and the same error may be counted at both client and gateway. Correlation must use **UTC timestamps, request/trace IDs, identities, policy revisions, and direction**, not merely IP matching.

## 3. Availability: Functional Readiness, Not Just Host Liveness

Availability is the proportion of time or events during which **a function is deemed to serve requests properly**. Choosing this definition matters more than the `%` symbol itself.

### 3.1. Time-Based Availability

If we define two states, *available* and *unavailable*, over intervals:

\[
A_{\mathrm{time}}=\frac{T_{\mathrm{available}}}{T_{\mathrm{eligible}}}
=1-\frac{T_{\mathrm{unavailable}}}{T_{\mathrm{eligible}}}
\]

Where \(T_{\mathrm{eligible}}\) is total in-scope evaluation time per policy; do not arbitrarily exclude maintenance or provider outages if the SLO does not allow excluding them. If there are **unobservable** intervals, establish an explicit rule for handling *unknown* and track a **separate coverage metric** instead of silently counting it as *up*.

### 3.2. Request-Based Availability

When sufficient request observations exist:

\[
A_{\mathrm{request}}=\frac{N_{\mathrm{eligible\ and\ successful}}}
{N_{\mathrm{eligible}}}
\]

Example: out of 100,000 eligible HTTP requests, 99,600 succeed per business criteria, giving request-based availability of **99.6%**. This does not necessarily match time availability: a 5-minute outage during peak traffic can cause far more failed requests than 5 minutes during idle hours.

### 3.3. What Does Success Mean?

Common measurement levels:

| Measurement | When Useful | Cannot Prove |
|---|---|---|
| ICMP echo to node | Host/network path replies to ICMP per policy | HTTP API, TLS, database, or user login works |
| TCP connect to port | A listener or endpoint accepts connections | TLS certificate is valid or HTTP returns correct content |
| TLS handshake with hostname validation | Proves TLS peer is verified along test path | App/business function succeeds |
| HTTP `/health` or `/ready` | A health endpoint responds with expected status/body | Correctness of user-facing functions |
| Synthetic business transaction | A user journey can complete from test location | All users/regions/roles succeed |
| Real-user/real-request SLI | Experience of measured real traffic | Regions with no traffic or failures before instrumentation |

For DNS services, checking "UDP/53 reachable" does not prove **important names resolve accurately with valid responses**. For VPNs, a running tunnel daemon does not prove the **user→service flow** is permitted by routing/firewalls.

### 3.4. Distinguishing Legitimate Blocks from Outages

When a NetworkPolicy blocks an unauthorized Pod or ZTNA denies an unauthenticated user, that can be a **security policy success**, not a service outage. The SLI must define the **set of eligible clients/requests**:

~~~text
Eligible:
  authenticated business user with valid entitlement
  permitted source network/identity
  supported API/hostname/version

Excluded from application-availability denominator by policy:
  malicious scans, wrong credentials, unauthorized endpoint requests
  intentionally denied network paths

Still monitor separately:
  authentication failures, firewall denies, policy anomalies
~~~

Do not drop 4xx/timeouts just to make the SLO look better. If an authorized user receives `403` due to a policy regression, that **is an availability failure in the customer journey**. Classification must rely on identity, business case, and policy version, not just HTTP status code.

## 4. SLI, SLO, SLA, and Error Budget

A **Service Level Indicator (SLI)** is a measurement such as successful request ratio, latency below threshold, or DNS lookup success. A **Service Level Objective (SLO)** is the quantitative target for an SLI over a defined window. A **Service Level Agreement (SLA)** is a contractual commitment that may carry breach consequences; it is not synonymous with an internal SLO.

### 4.1. Availability SLO Example

~~~text
Service: api.example.test
SLI: eligible HTTPS GET requests succeeding and returning valid results
SLO: >= 99.9% over rolling 30 days
Window: 30 days, UTC
Scope: production, defined regions/clients
Unknown-data handling: measured separately + published rule
~~~

Over 30 days (30 × 24 × 60 = 43,200 minutes), the equivalent downtime budget for 99.9% is:

\[
B_{\mathrm{time}}=(1-0{,}999)\times43.200
=43{,}2\ \text{minutes}.
\]

At **99.95%**, the equivalent budget is **21.6 minutes/30 days**. This is a *time-based budget* when up/down intervals are properly defined, **not a guaranteed outage-minute equivalent for a request-based SLO**.

### 4.2. Request-Based Error Budget

With a 99.9% SLO and 2,000,000 eligible requests over 30 days:

\[
B_{\mathrm{requests}}=(1-0{,}999)\times 2.000.000=2.000
\]

That allows at most **2,000 failed eligible requests** before exhausting the request-based budget under the chosen success definition. If there are only 10,000 eligible requests, the budget is 10 failures. **Do not convert failed request counts directly into outage minutes** when traffic is uneven.

### 4.3. Burn Rate

Burn rate helps interpret how fast the error budget is being consumed:

\[
\mathrm{burn\ rate}=\frac{\mathrm{observed\ eligible\ error\ fraction}}
{1-\mathrm{SLO\ target}}
\]

If a 99.9% SLO allows a 0.1% error fraction, but the last hour records **1% of eligible requests failing**, the burn rate is **10×**. Under uniform request-weighted traffic, that rate consumes the budget ten times faster than the average allowed pace. Burn rate **does not directly prove** downtime duration in minutes.

Multi-window burn-rate alerts typically combine a **short window** for fast detection and a **long window** to limit noise. Choose thresholds based on SLO, budget loss, traffic volume, and response capability; avoid copying another service's thresholds without simulation.

## 5. Latency: Start and End Milestones Must Be Defined

**Latency** is the duration from a start milestone to an end milestone. A web request can include:

~~~text
DNS resolution
  + connection establishment (TCP or QUIC)
  + TLS handshake (when applicable)
  + request network transit
  + queueing at gateway/backend
  + server processing + downstream dependencies
  + response transmission
  + browser/client processing (if in SLI scope)
~~~

When reusing existing connections, **DNS/TCP/TLS setup may not occur on every request**; do not sum those components into a rigid equation for every transaction. Timers can overlap (HTTP/2 multiplexing, TLS handshake, redirects), and retries can generate extra requests along the path.

### 5.1. Milestones to Distinguish

| Latency Metric | Scope | Possible Causes |
|---|---|---|
| **DNS lookup time** | Request to resolver until response | DNS timeout, cache miss, upstream resolver |
| **TCP connect time** | SYN→connection established per client | Loss, RTT, firewall drop, overloaded accept queue |
| **TLS handshake time** | TLS session setup, cert verification | RTT, TLS policy, CA/cert issues, load |
| **Time To First Byte (TTFB)** | Request milestone to first response byte | Network, queue, backend processing |
| **Total request duration** | Client request start to response completion | Payload size, server time, retries, congestion |
| **Proxy upstream response time** | Time proxy interacts with backend per product | Pod/service/network path, backend latency |
| **Application handler duration** | Handler entry to processing finish per metric | CPU, locks, DB, queues, and dependencies |
| **TCP RTT** | Round-trip transport estimate | Path delay, queueing, measurement method |

**TTFB does not always equal server processing time.** The client may experience DNS, TLS, TCP, network RTT, or proxy buffering before receiving the first byte.

### 5.2. End-to-End vs. Per-Hop

~~~mermaid
flowchart LR
    C["Client probe"] --> L["Load balancer"]
    L --> W["WAF / Ingress"]
    W --> A["API Pod"]
    A --> D["DB"]
    C -. "End-to-end duration" .-> A
    L -. "LB latency metric" .-> W
    W -. "Upstream duration" .-> A
    A -. "DB span" .-> D
~~~

Do not directly add all span durations in distributed tracing: spans can run **in parallel/nested**, and timers start/stop at different points. To locate bottlenecks, compare **critical path, wait/queue time, and response size** under the same request ID.

## 6. Averages, Percentiles, and Latency Distributions

For latency, the **mean** can hide a very slow experience for a subset of users. Suppose 990 requests complete in 30 ms and 10 requests take 3,000 ms. The mean is roughly **59.7 ms**, yet 1% of users suffer severe delay.

### 6.1. Statistical Measures

- **p50 (median):** roughly half of observations have latency at or below this value; indicates typical experience.
- **p95:** roughly 95% of observations do not exceed p95; reflects a broader tail.
- **p99:** roughly 99% of observations do not exceed p99; useful when slow tails impact customers, though **hard to estimate** at very low traffic.
- **Max:** largest observed latency; very sensitive to outliers and measurement errors.
- **Histogram:** counts of observations across buckets, supporting fractions below thresholds, distributions, and quantile estimation.
- **Average:** total duration divided by observation count; good for aggregate load, not a substitute for the tail.

Percentiles are only meaningful relative to **sample and time window**. Stating "p99 = 200 ms" without specifying whether it was measured at client/ingress/backend, which traffic, which region, and when is incomplete information.

### 6.2. Caution When Aggregating Percentiles

Do not take the **average of two Pods' p99s** to infer service-wide p99. One Pod might handle 10 requests and another 10,000 requests; averaging two p99s weights them wrongly. With Prometheus histogram buckets sharing identical semantics, you can **sum buckets** first and then estimate the quantile for total traffic. For client-side quantiles without compatible raw distributions/histograms, aggregation must follow the metric structure and deployment capabilities.

### 6.3. Tail Amplification

A user journey calling **5 services sequentially** can slow down whenever any single service has high tail latency. With parallel calls, total request latency typically depends on the **slowest branch**, not the average. Retries and hedging can reduce latency in some cases, but increase traffic, resource contention, and can backfire when a system is already overloaded.

~~~mermaid
flowchart TD
    REQ["User request"] --> A["Service A"]
    A --> B["Service B"]
    A --> C["Service C"]
    B --> JOIN["Result waits for slowest branch"]
    C --> JOIN
    JOIN --> RESP["Response"]
~~~

### 6.4. Coordinated Omission and Timeouts

A measurement harness that only sends a new request **after the previous response completes** can miss stalled periods, making latency under load **look better than reality**. Choose load/latency methodologies that account for **arrival schedules**, concurrency, timeouts, and unfinished requests. Timeouts must be counted in both the **latency SLI** (if the definition allows) and the **error/availability SLI**, rather than turning infinitely slow requests into ignored observations.

## 7. Throughput: Traffic, Completed Work, and Capacity Limits

**Throughput** describes the volume of information or units of work completed over a time interval. It can be expressed as:

- **Bits per second (bit/s, Kbit/s, Mbit/s, Gbit/s)** at an interface/link.
- **Bytes per second (B/s, MiB/s)** in applications, storage, or networks.
- **Packets per second (pps)** at an interface, firewall, or packet-processing appliance.
- **Requests/transactions per second (RPS/TPS)** in HTTP/APIs.
- **Successful business operations/s** such as confirmed orders.

### 7.1. Throughput Differs from Bandwidth/Capacity

**Bandwidth or link capacity** is the nominal capacity of a link per technology/configuration. Throughput is the **actual traffic** traversing or processed. A 1 Gbit/s link does not mean an application always achieves 1 Gbit/s, due to RTT, TCP congestion control, loss, CPU, crypto, queues, firewall throughput, and payload sizes.

\[
\mathrm{Average\ throughput}_{bps}
=\frac{8\times\Delta \mathrm{bytes}}{\Delta t}
\]

For example, if an interface records **600 MiB** transferred in 60 seconds, with MiB = \(2^{20}\) bytes:

\[
\frac{600\times2^{20}\times 8}{60}
\approx83{,}9\ \mathrm{Mbit/s}.
\]

Unit conversions must be explicit: **Mb (megabit)** differs from **MB (megabyte)**; in decimal, 1 MB/s equals 8 Mbit/s. Do not mix MiB and MB in capacity/billing calculations.

### 7.2. Throughput and Goodput

**On-wire throughput** includes Ethernet/IP/TCP headers, handshakes, retransmissions, keepalives, and protocol overhead. **Goodput** is typically **useful payload successfully received by the application per unit time**, excluding overhead/retransmitted data.

~~~text
Link-level observed throughput: 600 Mbit/s
TCP retransmissions + protocol overhead: significant
Successful payload goodput: 420 Mbit/s

Meaning:
  Do not conclude all 600 Mbit/s is useful data.
  Inspect retransmissions, MTU, MSS, loss, cwnd, and application bytes.
~~~

Two hypothetical numbers do not form a linear subtraction formula for all overheads. With encrypted traffic, application goodput requires appropriate instrumentation at the application/proxy; **flow logs** cannot accurately separate useful data from overhead on their own.

### 7.3. Link Utilization and Saturation

\[
\mathrm{Utilization}(\%)=
\frac{\mathrm{Observed\ bps}}{\mathrm{Effective\ link\ capacity\ bps}}\times100.
\]

With **900 Mbit/s** egress on a **1 Gbit/s** interface, average utilization is 90%. However, a 5-minute window averaging 50% can hide **microbursts** hitting nearly 100% for milliseconds, causing queueing/drops. Effective capacity may be constrained by **virtual NICs, QoS policers, security appliances, cloud bandwidth tiers, or CPU**, not just physical port speed.

### 7.4. Packet Rate Matters for Firewalls/IDS/IPS

Two traffic sources both at 500 Mbit/s can have very different packet rates if packet sizes differ. Firewalls, IDS/IPS, DDoS protection, and packet processors have limits on **pps, connections/s, concurrent sessions, and TLS handshakes/s**. A flood of small packets can exhaust CPU/conntrack while consuming only a fraction of bit/s capacity.

### 7.5. Traffic Increases Are Not Always Attacks

Traffic grows due to backups, batch processing, software rollouts, video, cache warming, or legitimate customers. Similarly, throughput drops can come from **proper autoscaling, lower user demand, policies blocking malicious sources, client congestion, or upstream bottlenecks**. Compare against time-based baselines, inventory, and other signals; do not label a single spike as DDoS.

## 8. Error Rate: Errors Require the Right Denominator and Semantics

Error rate is the proportion of **events failing criteria** over the **set of eligible events**:

\[
\mathrm{Error\ rate}=\frac{N_{\mathrm{errors}}}{N_{\mathrm{eligible\ events}}}\times100\%.
\]

In networked systems, "error" spans multiple layers:

| Layer | Examples | Interpretation |
|---|---|---|
| **DNS** | Lookup timeout, `SERVFAIL`, unexpected answer | Resolver/service discovery issue; `NXDOMAIN` can be valid for nonexistent names |
| **Transport** | TCP connection refused/reset, connect timeout, QUIC connection failure | Can be listener, ACL, route, loss, or overload |
| **TLS** | Handshake fail, invalid SAN/chain, trust/cipher mismatch | Separate from TCP reachability; some rejects are valid security policy |
| **HTTP** | 5xx, timeout, proxy 502/503/504 | Often suggests server/upstream failure, but verify status origin |
| **HTTP 4xx** | 400, 401, 403, 404, 429 | Can be client mistake, unauthorized request, or rate limiting working properly |
| **Application** | Valid HTTP 200 but wrong payload or transaction | Needs business correctness check |
| **Interface** | RX/TX errors, discards/drops, CRC, overruns per driver | Not identical to failed HTTP requests |
| **Packet loss** | Packets not received under probe/methodology | Not every loss breaks applications due to transport recovery |
| **Security enforcement** | Firewall deny, IDS/IPS block, WAF reject | Can be **correct policy** or **false positive** causing an outage |

### 8.1. Are 4xx Errors SLO Errors?

There is no fixed answer. A `401 Unauthorized` from a wrong user password may sit **outside** the availability SLI; a `403` to an entitled account due to a misconfigured policy may be a **critical outage**. A `429 Too Many Requests` may be contractually valid rate limiting, or a sign of insufficient capacity for authorized customers.

**Define success/error using the function's contract**; SLI documentation must explicitly state the treatment of 401/403/404/429, client disconnects, timeouts, retries, and requests denied by WAF/CNI.

### 8.2. Retries Can Make Metrics Diverge

A business transaction may send 3 HTTP attempts: attempt 1 times out, attempt 2 returns 503, attempt 3 succeeds. Then:

- **Attempt-level error rate:** 2/3 attempts failed.
- **User transaction availability:** 1/1 transaction succeeded, though possibly exceeding latency SLO.
- **Network/load footprint:** 3 attempts increased RPS/traffic toward the backend.

Do not mix attempt metrics at ingress/proxy with completed-user-journey metrics without distinct labels.

### 8.3. Error Rate and Traffic Volume

1 failure in 2 requests is **50%**, yet only two observations. 500 failures in 100,000 requests is **0.5%** with much greater absolute impact. Alerts should evaluate **rate, minimum samples/traffic, duration, and SLO impact**, avoiding pager storms during very low traffic.

### 8.4. Loss Rate Is Not HTTP Error Rate

If an ICMP probe loses 10/100 echo replies, loss in **that test** is 10%; do not infer that every TCP flow loses 10% or API errors are 10%. ICMP may be rate-limited/filtered while TCP operates normally; conversely, TCP/443 paths may be blocked while ICMP to the host still responds.

## 9. How Do the Four Signals Relate to Each Other?

A system often exhibits multiple signals simultaneously, yet **correlation does not prove causation**.

~~~mermaid
flowchart TD
    LOAD["Offered load / traffic pattern"] --> QUEUE["Queue/CPU/conntrack pressure"]
    QUEUE --> LAT["Tail latency rises"]
    QUEUE --> DROP["Packet drops / timeouts"]
    DROP --> ERR["Error rate rises"]
    ERR --> AV["Availability SLI drops"]
    QUEUE --> THR["Throughput may plateau then drop"]
    RETRY["Retries"] --> LOAD
    ERR --> RETRY
~~~

Common patterns:

| Combined Observation | Hypothesis to Test | Do Not Jump to Conclusion |
|---|---|---|
| Throughput ↑, latency ↑, drops ↑ | Saturation/queueing or traffic spike | Definitely under DDoS |
| Throughput ↓, error rate ↑, DNS errors ↑ | DNS outage or resolver policy | Backend server definitely dead |
| Interface bps low, RPS high, p99 ↑ | Small packets/pps limit, backend CPU, lock contention | 1 Gbit/s link has spare capacity so cannot be congested |
| Availability ↓ in one region only | Regional LB/DNS/route/VPN issue | Entire global service is down |
| 403 ↑ after firewall/mesh policy change | Authorization regression or scanners blocked | Every 403 is a bug |
| TLS handshake fail ↑, TCP connect OK | Certificate/CA/SNI/TLS config issue | Firewall is definitely the cause |
| p99 ↑, avg latency steady | Slow tail/queue or affected subgroup | Service is fine because average is low |
| Business throughput ↑, network bps ↓ | Smaller payloads, compression/cache, or path change | Definitely losing data |

### 9.1. Ask "Where Is the Observation Point?"

If **firewall drops** rise while **backend request error rate** does not, the firewall may be blocking invalid traffic **before it reaches the app**. If **client availability** drops while ingress requests stay flat, failures may occur **before ingress**: DNS, ISP, TLS, CDN, or inbound path. When comparing logs, separate blocked events from valid requests that never arrived.

### 9.2. Root-Cause Isolation Workflow

1. Confirm **user-visible impact**, measurement source, and time window.
2. Compare **eligible requests** against throughput, RPS, and request outcomes.
3. Slice by **client region, IPv4/IPv6 protocol, hostname, service, route, deployment revision**.
4. Find the first point along the request path where success/error/latency changes.
5. Correlate load, queues, CPU/memory, conntrack, drops, retransmissions, DNS/TLS.
6. Check recent changes: firewall/IDS policies, rollouts, BGP/routes, DNS records, certificates, VPNs, and scaling.
7. Run authorized **positive controls** and **negative controls** on the specific path.
8. Remediate with rollback readiness, then regression-check all four signals.

## 10. RED, USE, and Golden Signals in Network Operations

Common observability frameworks:

| Method | Acronym | Best Fit |
|---|---|---|
| **RED** | Rate, Errors, Duration | Request-serving services: ingress, API, DNS RPC, gateway |
| **USE** | Utilization, Saturation, Errors | Resources: NIC, CPU, disk, conntrack, VPN/firewall appliances |
| **Golden Signals** | Latency, Traffic, Errors, Saturation | Overall service health and capacity |
| **SLI/SLO** | Quality measurement and target | Deciding when to alert and prioritize fixes |

Mapping to this lesson's terms:

- **Availability:** outcome-based service success/uptime SLI.
- **Latency:** RED Duration / Golden Signal latency.
- **Throughput:** RED Rate, traffic, and resource throughput.
- **Error rate:** RED Errors, network discards/loss, app failures per semantics.
- **Saturation:** critical diagnostic signal even though not one of the four title names.

**Availability and error rate can look like two sides of the same coin** if SLI success is defined strictly by HTTP errors; however, they can diverge significantly when latency SLOs, no-traffic windows, pre-instrumentation blocked requests, business validation, or retries are involved.

## 11. Designing Telemetry: Active Probes and Passive Observations

### 11.1. Active Monitoring (Synthetic)

Synthetic monitors proactively generate requests or probes from **managed vantage points**, for example:

- DNS lookup for a controlled record and checking value/TTL or appropriate response.
- TCP connect/HTTPS handshake with hostname/SAN verification.
- HTTP GET to a lab endpoint, checking status, body marker, or business response.
- Calling a **non-destructive synthetic transaction** using a dedicated test account.
- Testing VPN/Zero Trust paths **from an authorized identity** to the exact target.

Advantages: works **even without real user traffic**, detects pre-ingress or single-region issues. Limitations: probes may not represent all OSes, ISPs, devices, tenants, accounts, or transactions; probes themselves can fail.

### 11.2. Passive Monitoring

Passive monitoring observes live traffic and systems:

- Reverse proxy/API counters, latency histograms, and request logs.
- Host NIC byte/packet counters, link errors/discards.
- TCP retransmissions, resets, RTT estimates, connection tracking utilization.
- DNS resolver query metrics, response codes, and latency.
- Flow records from VPC/VNet, firewalls, NetFlow/IPFIX, VPN gateways.
- Application/service mesh traces and ingress/controller logs.

Advantages: reflects real load and decomposes by service/user journey. Limitations: **blind spots when requests never reach the instrumented component**, sampling, rate limits, NAT/proxies, and sensitive data.

### 11.3. Why Combine Both?

~~~mermaid
flowchart LR
    SYN["Synthetic probes: client-side"] --> A["Availability + DNS/TLS/connect/total latency"]
    USER["Real users / clients"] --> R["Real-user / request observations"]
    R --> API["Ingress/API metrics + traces"]
    NET["NIC, firewall, flow logs"] --> FLOW["Throughput/loss/deny/route evidence"]
    A --> CORR["Correlation by time, host, region, route"]
    API --> CORR
    FLOW --> CORR
~~~

**A service with zero requests is not necessarily healthy.** Passive API success rate may have no denominator when all clients fail to connect due to DNS/global outages. Synthetic probes from multiple network vantage points detect *absence of arrivals*.

### 11.4. Multi-Vantage Probes

Choose vantage points representing:

1. Internet users in target regions/ISPs.
2. Internal users via proxy/VPN/Zero Trust.
3. In-cluster Pods calling Service/Pod IPs per allowed policies.
4. Service-to-service traffic across mesh or private endpoints.
5. OOB/management network points for administrative resources.

Each vantage has its **own identity and network path**. A monitor inside a VPC successfully calling an API over a private address does not prove Internet clients can reach the public hostname.

### 11.5. Monitoring the Monitoring System

A down collector is proof of neither service failure nor service health. Track:

- Scrape success and sample freshness/timestamps.
- Is the probe scheduler running and generating expected probes?
- Exporter, agent, OTLP collector queues, dropped batches, and backpressure.
- Time synchronization, clock skew, out-of-order data.
- Metrics backend ingestion rate, remote-write queue, dropped series.
- Trace/log collection coverage and sampling rates.

**Distinguish `DOWN`, `UP`, and `UNKNOWN/NO DATA`** by contract, display a coverage metric, and alert separately on loss of observability. Never convert missing samples into `0 errors`.

## 12. Metric Types: Counter, Gauge, Histogram, Summary

To build accurate dashboards/alerts, understand **data types and measurement units**.

| Metric Type | Example | Usage | Pitfalls |
|---|---|---|---|
| **Counter** | `http_requests_total`, `node_network_transmit_bytes_total` | `rate()`/`increase()` over window | Resets on process restart; never take naive differences |
| **Gauge** | Active connections, CPU usage, queue depth, link state | Current value or max/avg over time | Gauges can be missing/stale; not always summable |
| **Classic histogram** | `..._bucket`, `..._sum`, `..._count` | Percentiles/ratio under threshold from buckets | Buckets must share schema/units; `le` must be preserved |
| **Summary** | Client-calculated quantiles plus sum/count | Per-instance quantiles over a window | Cannot sum/average quantiles across instances |
| **Native histogram** | Native histogram type if supported by exporter/backend | Quantiles and aggregation per native semantics | Requires version/support; classic bucket formulas do not apply directly |

### 12.1. Counters and `rate()`

A counter like `node_network_receive_bytes_total` increases with total bytes received since process/device metric initialization. To get **average bytes/s** over a 5-minute window, use `rate(counter[5m])`, not raw counter values as throughput.

If the exporter restarts, counters may reset to 0; `rate()` handles **counter resets** across samples in the window appropriately. However, missing scrapes, label changes, or too few samples can still make results unreliable.

### 12.2. Cumulative Classic Histograms

For an HTTP duration metric, buckets:

~~~text
http_request_duration_seconds_bucket{le="0.05"}  350
http_request_duration_seconds_bucket{le="0.10"}  700
http_request_duration_seconds_bucket{le="0.25"}  940
http_request_duration_seconds_bucket{le="0.50"}  985
http_request_duration_seconds_bucket{le="+Inf"}  1000
~~~

These are **cumulative counts** (samples observed up to that boundary), not 350 requests in 0–50 ms and 700 in 50–100 ms. The `le=0.10` value includes requests under 50 ms.

In this example, 940/1000 requests have duration **≤250 ms**. If the latency SLO criterion is `≤250 ms`, you can use the **bucket success fraction** instead of relying solely on an estimated p95.

### 12.3. Histogram Quantiles Are Estimates

`histogram_quantile(0.99, ...)` on classic histograms returns an **estimate based on bucket boundaries and interpolation**, not necessarily the exact p99 of raw samples. If buckets are too coarse, p99 can drift significantly. Place buckets near **latency SLO thresholds** and critical tail ranges.

### 12.4. Cardinality and Labels

Relatively safe labels:

~~~text
service, environment, cluster, region, route_template,
http_method, status_class, interface, protocol, zone
~~~

Labels **that should not go directly into metric series** if values are nearly unique:

~~~text
raw_url_path with order-id, request_id, trace_id,
client_ip, user_id, session_id, unbucketed JWT subject,
src_ip/dst_ip 5-tuple on every flow
~~~

Unique values cause **cardinality explosions**, exhausting memory/ingestion and sometimes blinding the monitoring system right during an incident. Store high-dimensional details in **logs/traces/flow storage with quotas and access controls**, and aggregate metrics by route template or bounded dimensions.

## 13. PromQL Examples for Availability, Latency, Throughput, and Error Rate

The examples below assume a Prometheus-compatible backend with **illustrative** metric names/labels. Before applying them, check your real exporter: some use `code`, others `status`, `status_code`, or `response_code`. Not every cluster has `http_requests_total` or classic histograms with these names.

### 13.1. HTTP Request Rate (requests/s)

~~~promql
sum(rate(http_requests_total{job="api"}[5m]))
~~~

Computes **HTTP attempts/s** counted by instrumented API metrics over 5 minutes. If clients time out before reaching the API, those requests **are absent from the counter**; client/synthetic SLIs are required.

### 13.2. HTTP 5xx Error Rate

~~~promql
sum(rate(http_requests_total{job="api",code=~"5.."}[5m]))
/
sum(rate(http_requests_total{job="api"}[5m]))
~~~

Gives the 5xx ratio **over API-counted requests**, not all business transaction failures or firewall denies. If over 5 minutes there are **no requests** or the 5xx metric has never been emitted, the expression may return **no sample/NaN** rather than 0; handle missing numerators/denominators explicitly and monitor traffic/coverage separately.

One way to handle an unemitted 5xx series in global aggregation is:

~~~promql
(
  sum(rate(http_requests_total{job="api",code=~"5.."}[5m]))
  or vector(0)
)
/
sum(rate(http_requests_total{job="api"}[5m]))
~~~

**Only zero-fill the numerator** when the series does not yet exist; the denominator must still have real traffic. Never zero-fill the denominator to artificially turn no-traffic into a 0 error rate.

### 13.3. p99 Latency from Classic Histogram

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

Returns **estimated p99 in seconds** across all API observations matching the selector. Ensure buckets share the same observation/unit and `le` is preserved after aggregation. For p99 by `region` or `route`, include that label in `sum by (le, region, route)` and control cardinality.

### 13.4. Fraction of HTTP Requests Meeting Latency Objective

Assuming the histogram has bucket `le="0.25"`:

~~~promql
sum(rate(http_request_duration_seconds_bucket{job="api",le="0.25"}[5m]))
/
sum(rate(http_request_duration_seconds_count{job="api"}[5m]))
~~~

This is the **fraction of observed requests with duration ≤250 ms**, well-suited for latency SLIs. If the histogram only measures the server handler, it does not prove end-to-end client latency. Success definitions must decide how 5xx/timeouts are treated in latency vs. error objectives.

### 13.5. Network Throughput by Interface

~~~promql
8 * rate(node_network_receive_bytes_total{
  job="node",device="eth0"
}[5m])
~~~

Returns inbound throughput on interface `eth0` in **bit/s** over a 5-minute window. Across multiple nodes/instances, you can aggregate by node/cluster, but avoid summing ports at **both ends of the same link** when measuring real traffic; doing so **double-counts**.

~~~promql
8 * sum by (instance) (
  rate(node_network_transmit_bytes_total{
    job="node",device="eth0"
  }[5m])
)
~~~

NIC metrics can include many virtual/tunnel/loopback interfaces. Summing all interfaces can count the same packet multiple times across bridges/VPNs/tunnels. Define the **measurement point and RX/TX direction** before aggregating.

### 13.6. Interface Receive Error/Discard Rate

~~~promql
rate(node_network_receive_errs_total{
  job="node",device="eth0"
}[5m])
~~~

~~~promql
rate(node_network_receive_drop_total{
  job="node",device="eth0"
}[5m])
~~~

The unit is **events/s**, not "% HTTP requests." The exact meaning of `errs`/`drop` depends on the driver/exporter. To compute a ratio like dropped packets / received packets, verify packet counters for the same interface/direction, exporter semantics, and a nonzero denominator.

### 13.7. Synthetic Availability

With a blackbox exporter providing `probe_success` as 1/0 for collected probes:

~~~promql
avg_over_time(probe_success{
  job="https-probe",instance="https://api.example.test/health"
}[1h])
~~~

This illustrative value is the **fraction of collected probe samples** that succeeded in 1 hour, **not automatically time-weighted uptime** if probes are irregular or missed schedules. Track **probe count/scheduler coverage** separately and never treat a vanished series as "all good."

### 13.8. Missing Exporters and Lost Telemetry

~~~promql
up{job="node"} == 0
~~~

`up` reflects Prometheus's scrape of that target (0 when scrape fails, 1 when it succeeds), **not directly service business up/down**. When a target/metric **disappears from service discovery**, there may no longer be a series with `up=0`; use `absent()`/inventory-based expectations or an appropriate availability rule to detect *missing targets*.

### 13.9. Queries Do Not Replace SLO Definitions

The expressions above are only **calculations on measured data**. A real SLO must also specify the time window, traffic sources, tenant scope, justified exclusions, data completeness, sample volume, and ownership. Do not use a generic 5-minute query for all 30-day availability reports without defining aggregation and error-budget accounting.

## 14. Network-Layer Telemetry: Interfaces, TCP/QUIC, Firewalls, and Flows

### 14.1. Devices and Interfaces

A network dashboard should separate **uplinks, downlinks, physical/virtual NICs, tunnels, and service traffic**. Useful signals:

| Signal | Data to Collect | May Indicate |
|---|---|---|
| Link admin/oper state | Up/down, carrier transitions | Physical link outage or link flap |
| RX/TX bytes | Delta over time, by direction | Throughput bps and load shifts |
| RX/TX packets | Packet counters | pps, packet size distribution when combined with bytes |
| RX errors, CRC/FCS, overruns | Interface/driver diagnostics | Physical layer, buffer, or driver issues by type |
| RX/TX drops/discards | Drop counters with vendor semantics | Congestion, buffer pressure, QoS, or policy |
| Queue depth/queue drops | Switch/router/NIC queues | Microbursts/saturation, tail latency |
| Port speed/duplex/autoneg | Effective link settings | Mismatch or capacity cap |
| Link utilization | bps / effective capacity | Capacity planning, though insufficient to catch microbursts |
| CPU/memory/conntrack/session table | Firewall/VPN/load balancer appliances | Resource saturation before throughput hits line rate |

SNMP counters like **`ifHCInOctets`/`ifHCOutOctets`** are useful for high-capacity interfaces; use proper counter types/wrap handling, stable interface identities, and appropriate poll intervals. **`ifIndex` values can change after reboot/reconfiguration** depending on the device, so map interface description/identity in inventory instead of assuming `ifIndex` is immutable.

### 14.2. TCP Transport

TCP signals to inspect:

- **Estimated RTT/RTT variance** at sender/receiver as supported by tools.
- **Retransmitted segments** and timeout/recovery events.
- **Connection establishments, resets, refused/failed connects** by observation point.
- **Congestion window / receive window**, advertised window, and app stalls if available.
- **SYN backlog, accept queue, conntrack state count/exhaustion**.
- **MSS/MTU/Path MTU Discovery**, ECN when enabled and supported.

**Rising retransmissions do not by themselves prove packet loss at a specific device.** They can result from loss, out-of-order delivery, path changes, or sender/receiver behavior; combine per-hop queues/errors, authorized packet traces, and topology.

### 14.3. UDP/QUIC

With UDP, there are no TCP retransmission counters to rely on directly. **QUIC** runs over UDP but has its own implementation-specific loss recovery and RTT/congestion telemetry. A UDP packet drop on a firewall does not mean a user transaction failed; protocol/client metrics are needed. When a CDN or API uses HTTP/3, compare **HTTP/2/TCP vs. HTTP/3/QUIC** so a blended metric does not mask protocol-specific problems.

### 14.4. Firewall, IDS/IPS, and VPN

| Source | Metrics / Events | Scenarios Related to the 4 Signals |
|---|---|---|
| **Firewall** | Active/new sessions per sec, CPU, drops/denies, bytes, state table | Availability/latency drop due to conntrack or policy |
| **IDS/IPS** | Inspection throughput, queues, signature hits, drops, and inline/out-of-band mode | False positives can break valid traffic when inline |
| **VPN gateway** | Tunnel up, authenticated peers, bytes, rekeys, SA expiry, RTT/loss | Tunnel up still does not prove app path works |
| **ZTNA proxy** | Authorized sessions, decision latency, denies, connector health | Login success differs from target access authorization |
| **WAF/CDN** | Edge request rate, 4xx/5xx, challenges, cache hits, origin errors | Client path may fail before reaching backend |
| **Load balancer** | Healthy targets, active connections, backend latency, 5xx by origin | 502/503 may originate at LB/ingress |

**Security-deny metrics must have explicit label policies.** A `drop` from a valid deny differs from a `drop` due to congestion, malformed packets, or false positives. With an **out-of-band** IDS, a detection alert does not mean the IDS blocked the traffic.

### 14.5. Flow Telemetry: NetFlow/IPFIX/VPC Logs

Records typically describe **source/destination IP, protocol/ports, bytes/packets, start/end times, and sometimes actions**. They are good for top talkers, east–west, unusual egress, and path investigations, but:

- May be **sampled**, aggregated by window, or delayed in ingestion.
- NAT can alter source/destination across hops.
- A flow record **does not prove an HTTP request succeeded**.
- Cloud flow logs do not always record **every packet or every deny**, depending on provider/filters/aggregation.
- Looking only at post-NAT egress can lump many Pods/users under one public source IP.
- Flow records may contain sensitive network metadata requiring data governance.

In security monitoring, combine **flow identity mapping** (Pod UID, VM ID, security group, workload identity) with **request/identity logs**, rather than treating every IP as a single user.

## 15. DNS, TLS, VPN, Segmentation, and Cloud: Measuring End-to-End Within Scope

### 15.1. DNS Can Be a Single Point of Failure Before HTTP

A domain can involve multiple layers:

~~~text
Client resolver -> Recursive DNS -> Authoritative DNS -> answer
Client -> Returned CDN/LB IP -> TLS -> API
~~~

Monitor **resolution success, correctness, latency, SERVFAIL, timeouts, cache effectiveness, and regional slicing**. `NXDOMAIN` for a nonexistent name is valid under the DNS contract, not always a failure. With DNSSEC, a validation failure can yield SERVFAIL and hurt availability even though the DNS server responded.

### 15.2. TLS Authentication Failures Need Dedicated Visibility

TLS can fail due to expired certificates, wrong SANs, chain/CA trust, mTLS client certificates, SNI, version/cipher mismatches, or clock skew. Monitoring should distinguish:

1. Was the TCP/QUIC connection established?
2. Did the TLS handshake succeed under **client validation**?
3. Did the certificate identity match the **expected hostname**?
4. Did the HTTP/app request complete with valid content?

**Never use `curl -k` or disable hostname verification in production synthetic availability** just to turn metrics green. Doing so hides broken trust boundaries and prevents "up" from reflecting properly secured clients.

### 15.3. VPN Up Does Not Mean Services Are Reachable

A connected tunnel can still be blocked from reaching applications by routing/MTU/firewall/identity policies. Place an **authorized probe from the proper VPN/Zero Trust identity to the exact private service**, rather than using `ping tunnel gateway` to conclude the entire application is available. Network ACL denies against unauthorized sources are **expected outcomes** and must be tested separately.

### 15.4. Cloud Networking and Multi-Region

Cloud network metrics can come from:

- VPC/VNet flow logs, cloud firewalls/security groups.
- Internal/public load balancers, NAT gateways, transit gateways.
- Kubernetes CNI, ingress, service mesh, and egress gateways.
- Private endpoints, DNS resolvers, and managed service metrics.

**One healthy AZ/region does not prove the entire system is healthy.** Measure client failover routes, DNS TTL/cache effects, LB traffic weights, cross-zone bandwidth/egress, and policy consistency across IPv4/IPv6.

### 15.5. NetworkPolicy/ACL Allow and Deny Are Two Different Tests

~~~mermaid
flowchart TD
    A["Approved app / user"] --> G["Gateway / CNI / Firewall"]
    B["Unapproved source"] --> G
    G -->| "ALLOW per policy" | S["Backend Service"]
    G -->| "DENY per policy" | D["Policy decision logs"]
    S --> T["Availability + latency + errors"]
~~~

In segmentation testing, both are required:

- **Positive:** authorized source → service operates properly and meets SLO.
- **Negative:** unauthorized source → blocked **by the intended enforcement point**.

If the backend is down, both sources fail: that **does not** prove the firewall is enforcing properly. If the firewall accurately blocks 100 unauthorized probes, those should not be counted as 100 user-visible errors.

## 16. Sampling, Aggregation, Clocks, and Missing Data

### 16.1. Sampling Can Mislead

Suppose a packet flow collector samples **1 in 1,000 packets** or tracing saves only 10% of requests. You can observe trends on the sample set, but do not treat sample counts as **actual total events** without understanding the sampling algorithm, weights, and bias.

For tail latency, small random samples can **miss very slow requests**. For rare security denies, sampling may fail to capture enough forensic evidence. Sampling decisions must align with SLO measurement and data-retention policies.

### 16.2. Aggregation by Region, Tenant, and Protocol

Example:

~~~text
Region A: 990/1000 successful requests = 99.0%
Region B: 99900/100000 successful requests = 99.9%

Request-weighted global success:
  (990 + 99900) / (1000 + 100000)
  = 100890 / 101000 ~= 99.891%
~~~

The arithmetic mean **(99.0% + 99.9%)/2 = 99.45%** is not request-weighted global availability. Yet a global aggregate can also mask Region A being below SLO. Display **each important slice alongside the global view** rather than letting an average erase the impact on a smaller group.

### 16.3. Time and Synchronization

Logs/probes/metrics may record UTC, local timezones, or suffer clock drift. A trace with spans across hosts experiencing clock skew can make responses appear to occur before requests. Correlation workflows need:

- UTC-normalized timestamps and data-source offsets.
- NTP/clock synchronization as permitted by infrastructure.
- Clear distinction between ingest timestamp and event timestamp.
- Explicitly documented semantics for `5m`, `1h`, `30d` windows.
- Caution regarding flow log delays, collector queues, and eventual consistency.

### 16.4. Data Completeness Is Its Own Metric

Suppose 10 probes/minute are expected, but only 2 samples/minute arrive due to a scheduler fault. Even if both probes succeed, `avg(probe_success)=100%` **is insufficient evidence** that the service is available. Dashboards should show:

~~~text
Probe expected count per minute: 10
Probe collected count per minute: 2
Probe collection coverage: 20%
Probe success fraction of collected: 100%
Status of service SLI: INCONCLUSIVE / unknown per policy
Telemetry health: FAIL
~~~

Separate **service degradation** and **observability degradation** into independent alerts, because both affect operability.

## 17. Designing Dashboards by Audience and Operational Decision

A good dashboard must answer **"Is there a problem, where is it, who is impacted, and what should we do next?"** rather than cramming CPU, bytes, and status codes together.

### 17.1. Service Health Overview Dashboard

| Panel | Representation | Question |
|---|---|---|
| **Availability SLI** | 5m/1h/30d success fraction + coverage | Are user traffic and synthetic journeys being served? |
| **Latency** | p50, p95, p99 + share under SLO threshold | Which region/route has tail latency exceeding target? |
| **Throughput** | Eligible RPS, successful RPS, bps, pps | Is load rising or dropping due to errors? |
| **Error rate** | 5xx fraction, transport/TLS/DNS failures | Which layer is generating errors? |
| **Saturation** | NIC utilization, queue drops, CPU, connection tables | Is there a resource bottleneck? |
| **Traffic slices** | Region, tenant, service, IPv4/IPv6, protocol | Which cohort is affected? |
| **Recent changes** | Deploys, firewall/NetworkPolicy, DNS, certs, routes | Does the incident align with a change? |
| **Telemetry health** | Probe coverage, scrape up, collector lag | Is the data trustworthy and fresh? |

### 17.2. Network/Security Operator Dashboard

Add:

- Interface utilization, pps, and discards by **device/interface/zone**.
- Firewall **allow/deny** split by rule/intent, session table pressure.
- IDS/IPS **detect vs. block** distinguished; signature alert rates and false-positive investigation.
- NAT gateway throughput/connections/port exhaustion indicators per provider.
- VPN tunnels up, rekeys, bytes, RTT/loss to **approved application endpoints**.
- CNI/NetworkPolicy denies by **workload identity/namespace** when collectible.
- WAF/rate limiting and origin vs. edge error rates.
- Top talkers/top destinations with **cardinality/PII limits**, never exposing raw user identifiers.

### 17.3. Service Owner Dashboard

Service owners need success rates, p95/p99, retries/timeouts, dependency latency, error code classes, and user-visible impact. Not every application engineer needs access to **all firewall logs containing customer IPs**, TLS secrets metadata, or management networks. Share dashboards with **least-privilege data access**.

### 17.4. Do Not Mistake Green for Policy

A dashboard can be green because:

- Probes only traverse a healthy region.
- Requests are blocked before ingress, so the API sees no errors.
- An exporter dropped data and the query auto-zero-filled.
- WAF rightly blocked bots, yet legitimate users in one tenant were affected.
- `status=200` but the response body is wrong.
- Average latency is OK while p99 severely breaches threshold.

Every key panel should include a **link or description of the SLI definition, data source, sample volume, and data freshness**. Colors/thresholds are presentation aids, not guarantees of quality.

## 18. Alerts: Alerting on Impact, Not Just Raw Thresholds

### 18.1. What Does an Actionable Alert Need?

An alert should specify:

1. **Affected service or region**, not just an anonymous host.
2. **User-facing symptom** or SLO/budget risk.
3. **Time/window and severity**, with noise-control thresholds.
4. **Evidence/links** to dashboards, metrics, logs, traces, and change history.
5. **Owner, escalation, and runbook**, with approved rollback/mitigation.
6. **Data completeness**, never reporting "service OK" when monitoring loses samples.

### 18.2. Lab 5xx Ratio Alert Example

~~~yaml
# SAMPLE PROMETHEUS ALERT RULE; untested on real infrastructure.
# Metric names/labels job, code, and traffic threshold must be verified.
groups:
  - name: example-api-alerts
    rules:
      - alert: ApiHigh5xxRatio
        expr: |
          (
            (
              sum(rate(http_requests_total{job="api",code=~"5.."}[5m]))
              or vector(0)
            )
            /
            sum(rate(http_requests_total{job="api"}[5m]))
          ) > 0.02
          and
          sum(increase(http_requests_total{job="api"}[5m])) > 200
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High API 5xx ratio over 5-minute window"
          description: "Check client impact, backend health, ingress, recent changes."
~~~

The **`>200 requests in 5m`** traffic condition is only an example. For very low-traffic APIs, accurate alerting may require **synthetic checks or per-transaction alerts** instead of a large sample floor. This rule also **does not replace burn-rate alerts** for long-term SLOs and does not monitor errors occurring before API instrumentation.

### 18.3. Burn-Rate Alerts for Error Budgets

Suppose a request-based SLO is **99.9%**. Let the error fraction of a window be \(e\), and burn rate \(e/0{,}001\). You can design a **multi-window strategy**:

~~~text
Example goal:
  Long window: 1h or 6h to detect sustained budget burn.
  Short window: 5m or 30m to confirm the condition is still active.

Trigger:
  Long-window burn > approved threshold
  AND short-window burn > matching threshold
  AND sufficient samples/coverage

Owner:
  Service team / on-call with verified runbook
~~~

No single pair of thresholds fits all services; policy must consider **SLO target, 30-day window, urgency, traffic patterns, and noise tolerance**. Even a low 5xx metric can trigger a serious burn rate when the SLO is very strict.

### 18.4. Loss of Visibility Must Also Alert

If a scrape target fails (`up=0`), synthetic probes stop running, or the OTLP collector drops batches, dashboards may lack enough evidence to evaluate the SLI. Create a separate **telemetry outage** alert rather than defaulting to `0 error rate`. When a ratio rule returns no data, display **UNKNOWN** and inspect collector/probe/scrape health.

### 18.5. Alert Tuning to Avoid Incident Fatigue

- `for` duration to avoid paging on brief non-actionable spikes.
- **Minimum traffic/sample** floor or synthetic evidence.
- Deduplication, grouping by service/region, inhibition when an upstream root cause is clear.
- Avoid firing 100 alerts when a single DNS resolver fault breaks multiple services.
- Prioritize **user impact** over harmless CPU spikes.
- Security-specific alerts for **IPS false positives** or policy denies affecting legitimate sources.
- Distinguish **information vs. warning vs. paging**, with clear ownership and follow-up.

### 18.6. When Not to Alert Solely on Link Utilization

A link at 75% average utilization may be fine; a link at 40% average with microbursts/queue drops may cause poor p99 latency. Alerting on **utilization + queues/drops + latency + error/SLO impact** is more reliable than a standalone bandwidth threshold. For capacity planning, inspect daily/weekly percentiles, forecasts, and traffic distribution across multiple links.

## 19. Safe Lab: Measuring HTTP/TLS and Correlating Network Telemetry

This lab **does not generate heavy synthetic load**. It uses only an HTTPS test endpoint you control (e.g., `https://api.lab.example.test/health`) and **read-only** observation commands on a Linux lab host. If example hostnames/IPs do not exist, do not run commands verbatim and treat those errors as real network test results.

### 19.1. Objectives

1. Measure DNS, TCP connect, TLS handshake, TTFB, and total HTTP time.
2. Validate certificate hostname; never use `--insecure` or skip CA verification.
3. Distinguish HTTP status from transport errors.
4. Compare client metrics against ingress/API latency and NIC bytes/pps over time.
5. Analyze one allowed route and one prohibited route under network policy **in an authorized private lab**, without port scanning or probing unauthorized firewalls.

### 19.2. A Bounded `curl` Request

~~~bash
# Run ONLY after replacing hostname with an owned HTTPS lab endpoint.
# Sends one real request; does not modify network config.
curl --silent --show-error \
  --output /dev/null \
  --connect-timeout 3 \
  --max-time 10 \
  --write-out \
  'code=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s remote=%{remote_ip}\n' \
  https://api.lab.example.test/health
~~~

**These milestones are usually elapsed times from request start**, not independent durations you can simply add up. For instance, `time_connect` is the timestamp when connect completes in curl's sequence, `time_appconnect` when SSL/TLS connection finishes; across proxies, HTTP/2 multiplexing, or connection reuse, interpretation depends on the exact request.

To estimate the duration **of a single stage**, you can take differences between sequential milestones in a specific test case, such as `time_appconnect - time_connect`, but do not treat that formula as exact TLS latency in every protocol/connection context.

### 19.3. Checking Certificate Identity

~~~bash
# ONLY against a lab endpoint. Opens one TLS connection and exits.
openssl s_client \
  -connect api.lab.example.test:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -verify_return_error \
  -brief < /dev/null
~~~

`-verify_hostname` checks the specified hostname against the certificate per OpenSSL's implementation; `-verify_return_error` stops/reports failure when validation fails. Private PKIs require an **approved** CA trust/bundle; never bypass TLS verification just to get a passing latency figure.

### 19.4. Observing Host Interface Counters

~~~bash
# Read-only on a Linux lab VM with iproute2.
ip -s link show
ip -br address
ip route

# Read-only TCP socket summary; does not alter network state.
ss -s
~~~

Record **before/after timestamps**, device name, and RX/TX bytes/packets/errors/drops. Because counters include **all traffic on the interface**, a single brief curl request will barely change them if the host is busy. Comparing exact flows requires authorized instrumentation/flow telemetry rather than inferring from a multi-tenant host's aggregate NIC counters.

### 19.5. Conditional Protocol Path Checks

~~~bash
# Only when authorized to measure a specific lab hostname.
# A DNS query goes to the lab machine's configured resolver.
dig +time=2 +tries=1 api.lab.example.test A
dig +time=2 +tries=1 api.lab.example.test AAAA
~~~

Read **rcode, answer, TTL, latency** per resolver. If `AAAA` does not exist in an IPv4-only design, that can be a valid result. Do not force every missing record into `DNS failure` without checking the DNS contract.

### 19.6. Recording Results by Layer

~~~yaml
experiment_id: METRICS-HTTP-LAB-01
environment: controlled-test-endpoint
time_utc: pending
source:
  region: lab-region-a
  identity: authorized-test-client
  network_path: lab-internet-or-private
destination:
  hostname: api.lab.example.test
  protocol: HTTPS
  path: /health
observations:
  dns_seconds: pending
  tcp_connect_seconds: pending
  tls_handshake_milestone_seconds: pending
  ttfb_seconds: pending
  total_seconds: pending
  http_status: pending
  certificate_validation: pending
  nic_rx_tx_delta_bytes: pending
  backend_handler_duration: pending
  ingress_request_id: pending
conclusion: pending-correlation
~~~

**Never fill unmeasured fields with guessed values.** Verify request IDs, timestamps, source vantage, and label mappings when joining client telemetry with server metrics.

### 19.7. Proper Negative-Path Testing

If a lab firewall/NetworkPolicy already blocks `unapproved-client → internal-api`, run **authorized** verification:

- Use **approved-client** to call the same endpoint: API health/response is OK.
- Use **unapproved-client** to call the endpoint: denied.
- Collect the **firewall/CNI deny log** for that source/target and timestamp.
- Do not mark a timeout as PASS without knowing whether policy blocked it or the service was down.
- Do not include unauthorized probes in the eligible-user availability SLI.

### 19.8. Expected Lab Outcomes

The lab verifies **measurement methods and failure-layer separation**, not a universal "20 ms baseline" for production. A DNS/TLS error is real for the tested endpoint, yet represents only the tested **vantage, timestamp, and protocol**.

## 20. 40-Case Test Matrix for the Four Signals and Telemetry

The following tests are **designed for authorized environments**, not executed results. They verify **measurement correctness**, not only service availability; each test must specify source vantage, path, window, expected success/error, and evidence.

| Test ID | Scenario / Objective | Data and Test | Expectation |
|---|---|---|---|
| **AVL-01** | Probe to healthy service | Synthetic HTTPS with hostname validation | Succeeds per contract |
| **AVL-02** | Backend app down while node ping OK | Lab app health vs. ICMP | App availability fails even though ICMP is up |
| **AVL-03** | DNS failure before ingress | Client DNS/probe; ingress request counter | Client fails; ingress may record zero requests |
| **AVL-04** | One region loses route | Multi-region synthetic probes | Failing region is visible even if global traffic stays high |
| **AVL-05** | Eligible user hit by policy deny | Identity-aware test after policy change | Properly counts as user-visible availability failure |
| **AVL-06** | Unauthorized source properly denied | NetworkPolicy/firewall negative control | Valid denies excluded from eligible-user denominator |
| **AVL-07** | No traffic / no data | Disable probe scheduler **in lab only** or simulate gap | UNKNOWN/coverage alert, not false UP |
| **LAT-01** | DNS latency rises | Resolver metrics + client curl/dig | Clearly isolates DNS timing |
| **LAT-02** | Slow TLS handshake | TLS milestone + edge/server metrics | Separates TLS from app processing |
| **LAT-03** | Normal p50 but high p99 | Histograms and client timings | Tail latency triggers alert |
| **LAT-04** | Service-wide p99 | Aggregate compatible buckets before `histogram_quantile` | Do not average per-Pod p99s |
| **LAT-05** | Fast app handler, slow response | Client total vs. ingress upstream vs. payload | Separates network/proxy/transfer |
| **LAT-06** | Operation times out past threshold | Synthetic request with max-time | Timeout recorded in error/availability |
| **LAT-07** | Specific L7 route/region has tail | Route template/region labels, tracing | Affected slice not hidden by aggregate |
| **THR-01** | Interface RX throughput | `rate(bytes_total[window]) × 8` | bit/s with accurate direction and units |
| **THR-02** | Byte counter reset | Exporter restart in lab/sample trace | `rate` does not produce false negative spikes |
| **THR-03** | Throughput vs. goodput | On-wire counters + app delivered bytes | Retransmissions not treated as useful payload |
| **THR-04** | NIC bps and requests/s | Same window, response payload sizes | Do not infer RPS from bps without payload distribution |
| **THR-05** | Packet-rate saturation | pps + conntrack/CPU/queue metrics | Overload visible before bandwidth saturates |
| **THR-06** | Microbursts | Short-window queue drops vs. 5m averages | Drops not ignored due to low average |
| **THR-07** | Double counting tunnels/bridges | Compare per-interface topology and aggregate | Same flow not summed twice across interfaces |
| **ERR-01** | HTTP 5xx numerator/denominator | Request counters by status/total | Accurate ratio and clear sample volume |
| **ERR-02** | Valid policy 401/403 | Security logs + request eligibility | Not automatically counted as app outage |
| **ERR-03** | Valid user gets 403 due to regression | Positive auth test + policy revision | Counted in user-facing failure SLI |
| **ERR-04** | Client retries | Attempts vs. logical transactions | Do not mix request errors with journey success |
| **ERR-05** | TCP reset vs. TLS failure | Transport/TLS logs with right source | Identifies failing layer |
| **ERR-06** | DNS NXDOMAIN vs. SERVFAIL | Valid/nonexistent queries in lab | DNS contract defines success |
| **ERR-07** | 50% error rate from two requests | Traffic floor/coverage | Do not page on tiny sample without context |
| **SEC-01** | IDS alerts without inline block | Sensor mode + packet/path logs | Detection differs from enforcement |
| **SEC-02** | IPS blocks legitimate source | Positive control + rule log | False positive detected |
| **SEC-03** | VPN tunnel up yet API unreachable | Synthetic app check from approved VPN identity | Do not equate VPN up with service available |
| **SEC-04** | WAF blocks surge during scan | WAF actions + eligible app traffic | Denied bots not counted as service errors |
| **SEC-05** | Firewall conntrack exhaustion | Active sessions, new connections/s, drops | Separates saturation from policy deny |
| **SEC-06** | IPv6 path bypass or failure | IPv4/IPv6 reachability/policy tests | Both stacks enforce same policy intent |
| **SEC-07** | Unauthorized Pod calls DB | Positive/negative CNI policy test | Denied by intended PEP with healthy backend |
| **OBS-01** | Prometheus scrape fails | `up`, expected-target inventory | Lost telemetry detected |
| **OBS-02** | Low probe coverage | Expected vs. collected probes | UNKNOWN, not fake 100% |
| **OBS-03** | High-cardinality metrics | Label audit/ingestion budget test | Avoid raw user_id/trace_id metrics |
| **OBS-04** | Flow log sampling | Sample config and packet/flow evidence | Samples not treated as total traffic |
| **OBS-05** | Cross-hop timestamp alignment | UTC request ID/trace correlation | Do not misorder events due to clock skew |

### 20.1. PASS / FAIL / INCONCLUSIVE

**PASS:** measurement source and definition are valid, data is sufficient, and results match expectations **with evidence from the exact enforcement/observation point**. For example, an authorized client accesses the API successfully, an unauthorized Pod is denied by NetworkPolicy, and logs confirm the specific rule denied it.

**FAIL:** a user-facing event fails yet reports healthy; 403 is misclassified; lost measurement data causes dashboards to show 0 errors; byte counters use wrong units; or an unauthorized path is permitted despite policy requiring deny.

**INCONCLUSIVE:** the endpoint does not exist, the test uses wrong DNS, the target is down, samples/coverage are insufficient, trace/request mapping is missing, or a test from an unauthorized source is blocked at a different layer than the one being verified.

### 20.2. Test Evidence Template

~~~yaml
test_id: LAT-03
environment: authorized-monitoring-lab
time_utc: pending
service: api.lab.example.test
vantage: client-region-a
observation_window: 5m
protocol: HTTPS
eligibility: authenticated-read-only-health-test
expected:
  latency_metric: end-to-end
  percentile: p99
  threshold_ms: 500
  sample_coverage: sufficient-for-policy
evidence_required:
  - synthetic-request-timings
  - certificate-validation-result
  - request-count-and-timeout-count
  - app-or-ingress-histogram-buckets
  - request-id-time-correlation
result: pending-execution
~~~

Do not record passwords, tokens, session cookies, or user content in evidence. **This document does not claim all 40 tests have been executed.**

## 21. Case Study 1 — Firewall/IPS Update Blocks Legitimate Users

### 21.1. Hypothetical Context

An enterprise runs a public HTTPS API behind a CDN/WAF, inline firewall IDS/IPS, and ingress controller. A new rule update is deployed to stop a class of malicious traffic. After deployment:

~~~text
Synthetic from region A: success 100%
Synthetic from region B: success 85%
Backend pod health: ready
API application 5xx rate: virtually unchanged
Ingress request volume from region B: dropped
Firewall deny counters: surged on the new rule
User support tickets: login/API timeouts in region B
~~~

These figures are **hypothetical for learning**, not a real incident. Looking only at backend health and 5xx rate, dashboards might report "service healthy." However, traffic is being blocked **before ingress**, so API counters never see the failed attempts.

### 21.2. Diagram and Four Signals

~~~mermaid
flowchart LR
    A["Users region A"] --> CDN["CDN"]
    B["Users region B"] --> CDN
    CDN --> FW["Firewall / inline IPS"]
    FW --> ING["Ingress"]
    ING --> API["API"]
    FW -. "Rule denies rise" .-> DEN["Policy logs"]
    B -. "Client failures" .-> SYN["Regional synthetic monitoring"]
~~~

| Signal | Visible at Backend Only | Needed at Client/End-to-End |
|---|---|---|
| Availability | Pods Ready, requests reaching API succeed | Many Region B requests never reach API |
| Latency | App handler virtually unchanged | Client connect timeouts or total duration rise |
| Throughput | Ingress RPS drops in one region | Legitimate offered traffic still exists; firewall denies surge |
| Error rate | App 5xx stays low | Client transport failures/timeouts rise; IPS denies tracked separately |

### 21.3. Evidence-Based Investigation

1. Confirm the **exact timestamp** of rule deployment and Region B error rate.
2. Compare synthetic probes in A/B, DNS/TLS, and frontend LB health to isolate the layer.
3. Inspect **firewall allow/deny counters and rule IDs**; do not assume all denies are false positives.
4. Sample **approved client identities/request IDs** from B and compare against policy.
5. Run a positive control from an approved Region B client to the **same route**; if denied, verify the matching policy.
6. Test a negative control from an intended-blocked source/traffic in the lab without reproducing malicious payloads outside controlled environments.
7. Apply a narrow rule fix or approved rollback; do not disable the entire IPS because of one false positive.
8. Verify **legitimate Region B success** recovers while intended unauthorized denies remain active.

### 21.4. Why HTTP 5xx Alone Is Insufficient

A firewall DROP before TLS handshake prevents requests from **becoming HTTP 5xx at the API**. An IPS may block the TCP connection or return a separate block response. If the SLI relies solely on `http_requests_total{job="api"}`, both the denominator and errors **omit connections blocked prior to ingress**.

### 21.5. Expected Before/After Outcomes

~~~text
BEFORE (lab scenario):
  Region A eligible client success: normal
  Region B eligible client success: degraded
  Firewall rule deny on legitimate B traffic: present
  Backend 5xx: not necessarily elevated

AFTER (desired, pending validation):
  Eligible region B traffic: ALLOW + correct TLS/API result
  Unauthorized traffic matching intended security rule: DENY
  Regional synthetic coverage: sufficient
  Availability, latency, error rate and throughput: within defined SLO
  Evidence: changed rule ID, request/time correlation, approval, rollback
~~~

**Lesson:** A security control can block real attackers while also causing **false positives that disrupt legitimate users**. Monitoring must measure on **both sides of the PEP**, combining end-to-end availability with firewall/IPS telemetry.

## 22. Case Study 2 — Average Link Has Headroom Yet p99 and Error Rate Rise

### 22.1. Hypothetical Context

A cluster sends API traffic through a shared egress firewall/NAT to a partner. The link's nominal capacity is **1 Gbit/s**. A 5-minute dashboard shows:

~~~text
Link TX average throughput: 430 Mbit/s
API average latency: 65 ms
API p99 latency: 2,800 ms
Transport timeouts: increased
Firewall session creation/sec: spikes
NIC/queue drops: short bursts
Packet rate: high, mostly small packets
TCP retransmissions: elevated on affected flows
Business goodput: lower than expected
~~~

Operations might think the link is only at 43% and thus **cannot be congested**, or that rising throughput means **DDoS**. Both conclusions lack evidence. A device can hit limits in **pps/conntrack, inspection CPU, or queue microbursts** even when average bit/s is well below line rate.

### 22.2. Explaining the Signals

~~~mermaid
flowchart TD
    A["Burst of many small connections"] --> P["High pps / sessions per sec"]
    P --> F["Firewall processing + queue pressure"]
    F --> DROP["Microburst drops / transport retransmissions"]
    DROP --> TAIL["p99 latency increases"]
    DROP --> ERR["Timeout/error rate increases"]
    RETRY["Client retries"] --> P
    TAIL --> RETRY
    FLOW["5m average bps still below link capacity"] -. "Masks microbursts" .-> F
~~~

| Signal | What Is Observed | Meaning to Verify |
|---|---|---|
| Availability | Some transactions do not complete | Are user journeys failing or only individual HTTP attempts? |
| Latency | Very high p99, low avg | Queueing, retries, or slow subgroup/hop |
| Throughput | Avg 430 Mbit/s, lower goodput | Low bps does not rule out pps/CPU/queue saturation |
| Error rate | Transport timeouts rising | Measure at client and firewall, not just HTTP 5xx |

### 22.3. Analysis Workflow

1. Confirm the **exact interface** and real capacity of the firewall/NAT instance/cloud tier.
2. Compare **pps, new connections/s, active sessions, CPU, queue depth/drops, NAT port utilization**.
3. Shift from 5-minute averages to **resolution capable of catching bursts**, avoiding overly heavy queries on the metrics backend.
4. Slice traffic by **authorized source, destination, protocol, and payload distribution**; check backups/batches/rollouts/retries.
5. Compare client p95/p99 with backend/egress timings, TCP retransmissions, and flow logs at exact timestamps.
6. Check whether security policies, rate limits, TLS inspection, and IDS/IPS modes introduce bottlenecks or false positives.
7. Determine **legitimate vs. anomalous traffic** using inventory/change schedules and security evidence; do not auto-label DDoS.
8. Mitigate via capacity management, queue/connection controls, or application backoff under change control; do not blindly turn off inspection.
9. After fixing, verify **goodput, p99, error rate, retransmissions, queue drops, and user SLI**.

### 22.4. An Important Counterexample

If traffic **consists solely of a large-data batch job** with low pps, the effect could stem from application/database processing rather than firewall pps. The exact same bps chart **does not confirm** the cause. Compare packet sizes, service traces, queueing, and host/cloud data; prioritize falsifiable hypotheses.

### 22.5. Completion Criteria

~~~text
Desired (not yet measured):
  p99 latency under service SLO
  Eligible request success rate meets availability objective
  Error rate and timeouts within defined tolerance
  Firewall queue drops and retransmissions explained/reduced
  Throughput and business goodput reported separately
  Security enforcement remains active and correct
  Capacity/action owner, monitoring and rollback documented
~~~

**Lesson:** Average throughput **does not fully reflect saturation**. Combine pps, queue drops, tail latency, and real-user error rates to understand the incident.

## 23. Layer-by-Layer Troubleshooting of the Four Signals

### 23.1. Symptom and Evidence Source Table

| Symptom | Hypothesis | What to Check |
|---|---|---|
| Synthetic fails while API request success looks good | DNS/CDN/TLS/network before API | Regional probes, DNS resolver, ingress requests |
| ICMP up while HTTPS fails | Port 443/TLS/app/routing differs from ICMP | TCP connect, TLS SAN/CA, HTTP health |
| Sudden TLS handshake failures | Cert expiry/SAN, SNI, CA trust, clock | Client TLS errors, cert inventory, rollouts |
| p99 rises while p50 is stable | Slow tail, overloaded subgroup/queue/retries | Per-route/region histogram buckets, traces |
| p99 unchanged after app optimization | Bottleneck outside app or coarse histogram buckets | Client total, proxy upstream, buckets, payload |
| Error rate 0 yet customers report outage | Missing ingress arrivals, no data, wrong eligibility | Synthetic checks, traffic counters, probe coverage |
| 5xx spikes after deployment | App bug, endpoint/readiness, gateway upstream | Changes, Service/EndpointSlice, app logs |
| HTTP 403 spikes after policy update | Firewall/WAF/mesh authz regression or valid deny | Client identity, rule ID, positive control |
| HTTP 429 rises during high traffic | Active rate limiting or legitimate overload | Contract, eligible user RPS, rate-limit logs |
| DNS `SERVFAIL` rises | Resolver/upstream/DNSSEC validation | Resolver rcode, latency, zone changes |
| `NXDOMAIN` rises | Client typos/scans or legitimate missing records | Query names/contracts, DNS changes |
| High link utilization | Capacity saturation or legitimate batch | Interface capacity, bps/pps, queue drops |
| Low link utilization yet high latency | CPU/pps/conntrack, microbursts, app queue | CPU, pps, drops, traces |
| Receive errors rise | Physical link, driver/NIC issue | CRC/FCS, device logs, carrier state |
| Network retransmissions rise | Loss/congestion/reorder/route change | RTT variance, queues, per-hop evidence |
| VPN tunnel up yet app unreachable | Route, split tunneling, DNS, ACL, MTU | Approved synthetic app flow, tunnel and firewall logs |
| Large cross-region HTTPS responses hang | PMTUD/MTU, overlay/VPN overhead, proxy body limit | Interface MTU, ICMP PTB, request size |
| IPv4 OK while IPv6 fails | Different AAAA/IPv6 route/firewall | IPv4/IPv6 probes, DNS, LB listeners |
| Cloud LB 503 while Pods Ready | Service endpoints, unhealthy targets, wrong port | LB health, EndpointSlice, Pod listeners |
| IDS alerts spike with no blocks | Passive sensor mode or detection-only | Sensor configuration, inline policy |
| WAF denies rise while backend errors fall | Bots properly blocked or false positives | Verified client eligibility, WAF rules, and user probes |
| NIC bytes rise while successful RPS drops | Retries, larger payloads, overhead, attack/batch | Business RPS, bytes, retrans, request size |
| Probe success always 100% despite few samples | Scheduler/exporter down, zero-filled query | Expected count, scrape freshness, no-data alerts |
| Error rate ratio looks strangely large/small | Wrong counter labels, missing numerator, tiny denominator | Raw series, rate window, sample counts |
| Service p99 computed from average Pod p99 | Wrong aggregation method | Histograms/raw durations with weights |
| Logs across hops out of order | Clock skew, delayed ingestion, async records | UTC, clock sync, event vs. ingest timestamps |
| Monitoring backend CPU high on traffic spike | High-cardinality labels/log ingestion overload | Series cardinality, dropped batches, queues |

### 23.2. Short User-Oriented Investigation Runbook

1. **Identify the event:** hostname, API/port, region, eligible clients, error type, and UTC window.
2. **Verify telemetry health:** are probes/scrapes/logs/traces complete?
3. **Measure user-visible availability:** synthetic + real requests, not just node health.
4. **Classify failure layer:** DNS → connect/TLS → ingress/WAF → service/network → app/dependency.
5. **Determine p95/p99 and timeouts:** is there tail latency or uncompleted requests?
6. **Compare offered traffic vs. successful throughput:** RPS, bps, pps, goodput, queue/conntrack.
7. **Inspect drops/denies/5xx:** which exact PEP/driver/proxy emitted each?
8. **Correlate nearby changes:** rollouts, certificates, DNS, firewall/IDS/NetworkPolicy, cloud routes, scaling.
9. **Run controlled tests:** allowed client is served; unauthorized client is properly denied.
10. **Remediate with rollback readiness:** confirm SLI recovers and security policies were not unintentionally widened.

### 23.3. Cases That Must Be Recorded as INCONCLUSIVE

- No synthetic probes exist when all users lose DNS.
- Insufficient request volume to estimate p99 reliably.
- Counter resets or metric label changes break ratios.
- Packet captures were taken after the incident when target traffic had stopped.
- CNI/firewall logs are sampled with an unknown rate.
- A test connection failed because the backend was down or blocked at a layer other than the target PEP.

In these situations, **do not mark a security control PASS or FAIL** due to lack of evidence; record the confidence level, missing data needed, and accountable owner.

## 24. Runbook for Deploying SLO-Based Four-Signal Monitoring

### Step 1 — Select the Service and Define "Served"

Before enabling collectors, document clearly:

~~~yaml
# POLICY-AS-INTENT TEMPLATE, not a Kubernetes-applicable configuration.
service: orders-api
owner: application-and-network-oncall
environment: production
frontend_hostname: api.example.test
eligible_clients: authenticated-users-with-approved-access
measurement_perspectives:
  - external-client-region-a
  - external-client-region-b
  - approved-private-network-client
  - ingress-proxy
  - application-handler
availability_sli:
  success: correct-http-and-business-outcome
  excludes:
    - unauthorized-probe-traffic
    - explicitly-rejected-security-policy-traffic
  no_data: unknown-with-coverage-alert
latency_sli:
  boundary: client-request-to-completed-response
  target_ms: 500
  target_fraction: 0.99
availability_slo:
  target_fraction: 0.999
  rolling_window: 30d
throughput:
  primary: successful-transactions-per-second
  supplemental: bytes-per-second-and-packets-per-second
error_rate:
  numerator: eligible-transaction-failures
  denominator: eligible-transactions
security_controls:
  - firewall-deny-observed-separately
  - tls-validity-required
  - networkpolicy-deny-tests-maintained
~~~

This is a **statement of intent**; target numbers are examples for review. Each service must specify user segments, transaction types, timeouts, retry semantics, and what counts as a **business failure**.

### Step 2 — Map the Data Path and Choose Measurement Points

~~~mermaid
flowchart TD
    U["Client / synthetic vantage"] --> DNS["DNS / TLS front door"]
    DNS --> LB["LB / WAF / firewall"]
    LB --> API["Ingress / API"]
    API --> DEP["Dependencies"]
    P1["Client-side probes"] -. "Availability + full latency" .-> U
    P2["Edge/network logs + counters"] -. "Throughput, policy denies, errors" .-> LB
    P3["Application histograms + tracing"] -. "Handler and dependency latency" .-> API
    P4["Collectors / metric backend"] -. "Completeness + retention" .-> DEP
~~~

Place at least one measurement **before potential traffic-dropping points** like DNS/CDN/firewalls, and one **after those points** to tell when failures never reach the backend. For private services, pick an authorized vantage representing VPN/ZTNA/network segmentation.

### Step 3 — Choose Metrics, Labels, and Data Ownership

| Signal | Core Metrics | Minimum Dimensions |
|---|---|---|
| Availability | Successful eligible requests/total, synthetic probe_success | Service, region, environment, transaction class |
| Latency | Classic/native histogram durations, client timings | Service, route template, region/protocol |
| Throughput | RPS, business success/s, NIC bytes/s, packets/s | Service, workload/instance, device, direction |
| Error rate | 5xx/timeout/TLS/DNS/app error classes | Service, error layer, region, relevant route |
| Saturation/health | Queues, drops, CPU, conntrack, telemetry coverage | Network device, zone, collector/target |

Control **label cardinality**, excluding secrets and user data from metrics. Traces/logs need appropriate sampling/retention, pseudonymization, and role-based access.

### Step 4 — Establish Metric Integrity

- Standardize units: **seconds vs. milliseconds, bytes/s vs. bit/s, decimal vs. binary**.
- Only apply `rate()` to valid counters with sufficient scrape samples; monitor resets and target churn.
- Place histogram buckets around real latency thresholds; never average precomputed percentiles.
- Define behavior for **no traffic, missing data, partial region coverage, and sampling**.
- Ensure UTC timestamps and trace/request IDs can correlate.
- Avoid double counting when network traffic traverses bridges, tunnels, and LBs.

### Step 5 — Configure SLOs, Alerts, and Runbooks

1. Choose a meaningful rolling SLO window (e.g., 30 days).
2. Define time- vs. request-based budgets without mixing formulas.
3. Implement **burn-rate alerts** for user impact, paired with minimum volume or synthetic evidence.
4. Add alerts for missing telemetry, certificate expiry, queue drops, and policy false positives.
5. Page only when actionable, with an owner and runbook; route long-term capacity to tickets/planning.
6. Link alerts to the **change/release/firewall/DNS/cert timeline**.

### Step 6 — Test Metrics and Paths

In an authorized lab or canary:

~~~text
Positive:
  Legitimate HTTPS request from region A : PASS
  Legitimate HTTPS request from region B : PASS
  Approved VPN/Pod identity -> private service : PASS
  Certificate verification by client: PASS

Negative:
  Wrong TLS hostname/cert: detected as TLS failure
  Unapproved source -> protected service: DENY by intended PEP
  Controlled backend failure: reflected in client availability
  Missing synthetic samples: coverage alert, not false green

Performance:
  Low-volume request timings tracked correctly
  Interface counter reset handled
  p99 histograms computed from compatible buckets
  RPS and bps treated as different metrics
~~~

Do not generate production load or take systems down just to demonstrate faults; use controlled fault injection in a lab if needed and approved. **A negative test only passes when the intended enforcement layer has evidence**, not just because curl timed out.

### Step 7 — Canary, Monitor, and Rollback

~~~mermaid
flowchart TD
    D["Define SLI and traffic eligibility"] --> P["Select vantage/collectors/labels"]
    P --> I["Instrument clients, edges, API and network"]
    I --> V["Validate sample coverage + math + privacy"]
    V --> T["Lab positive/negative tests"]
    T --> G{"Metrics correct and actionable?"}
    G -- "No" --> F["Fix definitions/instrumentation"]
    F --> V
    G -- "Yes" --> C["Canary dashboards/alerts"]
    C --> O["Observe alert noise and SLO impact"]
    O --> R{"Blind spots or regression?"}
    R -- "Yes" --> F
    R -- "No" --> A["Roll out + periodic review"]
~~~

Monitoring infrastructure also has resource limits: collector CPU/memory, queue overflow, network egress charges, high cardinality, and traces containing secrets. Rollback can mean **turning off an overloaded collector/exporter or reducing sampling** while preserving minimal user-impact probes and security logs under change control.

### Step 8 — Periodic Review

Review SLO trends, error budget burn, false-positive alerts, service ownership, telemetry costs, blind spots, and topology changes. A change in CDN, service mesh, Kubernetes CNI, IPv6 routes, or firewall rules can alter **observation points** and **SLI denominators** even without application code changes.

Each review should answer:

- Are any legitimate users/regions/identities outside probe coverage?
- Are any requests blocked before reaching application metrics?
- Are legitimate policy denies being counted as errors on dashboards?
- Is any data source missing while the service still displays 100%?
- Can on-call act effectively on SLOs/alerts?
- Is any sensitive telemetry collected beyond actual need?

## 25. Practice Exercises and Suggested Answers

### Exercise 1 — Distinguishing Availability

A server responds to 100% of ICMP pings, but `/v1/orders` returns 503 for an hour. Can you report 100% API availability?

**Hint:** No. ICMP proves the host/network responds to that probe, not that the business endpoint works. Use an eligible request/synthetic transaction SLI.

### Exercise 2 — Request-Based Availability

In a window, the system receives 50,000 eligible requests, and 49,500 succeed. Compute request-based availability and error fraction.

**Answer:** Availability \(49.500/50.000=99\%\); error fraction \(500/50.000=1\%\). The two ratios sum to 100% only if success/error definitions partition all eligible requests.

### Exercise 3 — Time Error Budget

How much downtime budget does a 99.9% time-based SLO allow over 30 days (43,200 minutes)?

**Answer:** \(0{,}1\%\times43.200=43{,}2\) minutes. Do not use this number as a request-based budget when traffic varies.

### Exercise 4 — Request Error Budget

A service has a 99.95% request-based SLO and 200,000 eligible requests. What is the maximum equivalent number of failed requests?

**Answer:** \(200.000\times0{,}0005=100\) requests.

### Exercise 5 — Burn Rate

A 99.9% SLO permits a 0.1% error fraction, yet 2% of eligible transactions fail in a short window. What is the burn rate?

**Answer:** \(2\%/0{,}1\%=20\times\). Evaluate volume/window/impact before deciding severity.

### Exercise 6 — Average vs. p99

An API has 50 ms average latency but p99 reaches 2,000 ms. Can users still experience severe issues?

**Hint:** Yes. The slowest 1% of requests can impact sensitive operations, especially when a transaction depends on multiple services.

### Exercise 7 — Aggregating p99

Two Pods have p99 latencies of 100 ms and 900 ms with different traffic volumes. Can you take the average of 500 ms as the service-wide p99?

**Answer:** No. Use raw observations or aggregate compatible histogram buckets before estimating the percentile; do not average per-Pod p99s.

### Exercise 8 — TTFB vs. Server Time

Client TTFB is 700 ms, while backend handler duration is 70 ms. Can you conclude the backend spent 700 ms processing?

**Hint:** No. Check DNS, connect/TLS, network, proxy queues, edge caches, upstream, and measurement milestones.

### Exercise 9 — Calculating Throughput

An interface records 30,000,000 bytes received over 10 seconds. What is the average receive throughput in Mbit/s using decimal units?

**Answer:** \(30.000.000\times8/10=24.000.000\) bit/s = **24 Mbit/s**.

### Exercise 10 — Throughput vs. Goodput

NIC TX is 500 Mbit/s, yet the application only completes 280 Mbit/s of payload. Does this automatically mean 44% packet loss?

**Answer:** No. The gap can include protocol headers, retransmissions, encryption overhead, workload/measurement boundaries, and app behavior. Investigate specifically.

### Exercise 11 — Packet Rate

A firewall has not hit its Gbit/s limit, yet CPU and connections/s are very high and p99 increases. Could this be saturation?

**Hint:** Yes. Limits on pps, TLS handshakes/s, conntrack, or inspection CPU can be reached before bit/s limits.

### Exercise 12 — Error Rate on Small Samples

In 5 minutes there are only 2 requests, and 1 fails. Should a 50% error rate immediately trigger 24/7 paging?

**Hint:** Not based on ratio alone. Consider context, synthetic SLIs, error budget, user impact, minimum samples, and transaction type; a critical transaction might still warrant a dedicated alert.

### Exercise 13 — HTTP 403

A WAF rejects 2,000 requests from unauthorized bots. Should all of them be counted as business availability failures?

**Answer:** Not by default. This may represent successful enforcement; track security denies separately. Still, monitor for false positives where legitimate users are denied.

### Exercise 14 — HTTP 200 with Wrong Data

An API returns HTTP 200, yet the order payload contains wrong values. Should that request be counted as a success based solely on HTTP status?

**Hint:** Not if the SLI defines correctness; semantic/business validation is needed rather than HTTP status alone.

### Exercise 15 — Counter Rate

Why shouldn't `node_network_receive_bytes_total` be used directly as bytes/s?

**Answer:** It is a cumulative counter. Use `rate(...[5m])` or deltas over a time window, handling resets and missing samples.

### Exercise 16 — Histogram

A histogram has 940/1,000 observations in bucket `le="0.25"` and total count 1,000. What percentage have duration ≤250 ms?

**Answer:** **94%**, assuming count/bucket share the same population and window.

### Exercise 17 — Missing Telemetry

Probes are scheduled 10 times/minute, but only 2 are collected, both succeeding. Can you report 100% uptime?

**Hint:** You can only say 100% of **collected probes** succeeded at 20% coverage. Whether the SLI is reliable or UNKNOWN depends on policy; alert on telemetry loss.

### Exercise 18 — Retry Accounting

A transaction triggers three HTTP attempts: timeout, 503, then 200. What are the attempt error fraction and transaction success?

**Answer:** Attempt-level failure 2/3 ≈66.7%; transaction-level success 1/1 if the transaction truly succeeded per contract. Latency may still breach SLO.

### Exercise 19 — DNS and IPv6

A resolver returns a valid A record, while `AAAA` does not exist in an IPv4-only system. Is this always a DNS failure?

**Hint:** No. Check the DNS contract; only if IPv6 is mandated as required does missing AAAA/IPv6 reachability become an issue.

### Exercise 20 — Active/Passive

Backend request success = 100%, yet synthetic probes from Region B fail completely. What should you inspect?

**Hint:** DNS, CDN/LB, firewall/IPS, TLS, IPv6, regional routes, and telemetry coverage. Requests failing before the backend do not enter the application denominator.

### Exercise 21 — NetworkPolicy

A Pod outside the allowlist cannot connect to the DB, while the DB Pod is currently Down. Can you mark NetworkPolicy DENY as PASS?

**Answer:** No. A positive control from an authorized source and CNI/firewall evidence proving policy denial are required.

### Exercise 22 — SNMP/Flow Logs

A dashboard sums bytes from the physical NIC, bridge, and overlay tunnel on the same host. Why might total traffic be inflated?

**Hint:** The same packet traverses multiple interfaces/layers and gets counted multiple times; define a single canonical measurement point.

### Exercise 23 — Security Alert

IDS signature hits spike, but the appliance runs out-of-band. Can you claim the IDS blocked 100% of suspicious packets?

**Answer:** No. Passive detection and inline enforcement differ; verify sensor mode, network controls, and logged actions.

### Exercise 24 — Multi-Region SLO

A small region has 90% availability while a large region has 99.99%; the global weighted SLI still meets target. Should the small region's outage be ignored?

**Hint:** No. A global SLO can mask severe impact on one user cohort. Use per-region SLOs/alerts and track customer impact.

### Exercise 25 — Comprehensive Design

Design a dashboard for an HTTPS system comprising **DNS, CDN/WAF, VPN/private endpoint, Kubernetes ingress, API, and DB**. Choose at least:

- 2 availability metrics,
- 3 latency distributions/milestones,
- 3 throughput/capacity metrics,
- 3 error/security-deny metrics,
- 1 telemetry coverage metric,
- 4 positive/negative tests.

**Hint:** Synthetic HTTPS success by region, eligible transaction SLI; client total/p99, TLS handshake, API histogram; ingress RPS, link bps, pps; 5xx, DNS SERVFAIL/TLS failures, separated firewall/WAF denies; expected-vs-collected probes; approved HTTPS client success, unauthorized Pod blocked, wrong TLS cert detected, and DNS failure reflected. Tag every metric with **owner, unit, window, label dimensions, and data source**.

## 26. Checklist for Implementing Availability, Latency, Throughput, and Error Rate

### 26.1. Definitions and Measurement

- [ ] **Resources, owners, eligible users/clients, geography, protocols, and measurement boundaries** are selected.
- [ ] Availability SLI reflects **real functionality**, not just node ping or open ports.
- [ ] **Time-based availability** and **request-based success** are distinguished, with maintenance exclusion/inclusion defined per contract.
- [ ] Latency has clear **client, proxy, application, and dependency** milestones, with p50/p95/p99 or fraction-under-threshold.
- [ ] Methods handle **timeouts, unfinished requests, retries, and coordinated omission**.
- [ ] Throughput distinguishes **bits/s, bytes/s, packets/s, requests/s, and business goodput**.
- [ ] **Link capacity, utilization, saturation, and actual throughput** are not conflated.
- [ ] Error rates define **denominators and eligible events**; 4xx, DNS errors, and transport/TLS errors are classified.
- [ ] Legitimate policy denies are **tracked separately** from user-facing errors; false positives have tests.
- [ ] **SLIs/SLOs/error budgets/windows** are chosen with accurate burn-rate and impact interpretation.

### 26.2. Telemetry Coverage and Data Quality

- [ ] **Synthetic probes at critical vantages** are combined with passive request metrics for real traffic.
- [ ] Observation points exist **before and after DNS/CDN/LB/firewall/ingress** as needed for investigation.
- [ ] Endpoints restricted to private VPN/ZTNA access are tested from the proper **authorized identity**.
- [ ] Coverage spans IPv4/IPv6 where supported, regions/AZs, ingress classes, and key user journeys.
- [ ] DNS/TLS probes verify **response correctness and certificate hostnames**, never disabling validation.
- [ ] Collectors/exporters, schedulers, probe coverage, scrape freshness, and dropped telemetry are measured separately.
- [ ] No data/unknown displays accurately; **lost telemetry is never turned into 0 errors or 100% uptime**.
- [ ] Metric counters use `rate()`/`increase()` with clear **reset semantics**, sampling, and scrape windows.
- [ ] Classic histograms place buckets around SLO thresholds and **aggregate before computing percentiles**.
- [ ] Per-instance or per-region p99s are never averaged without compatible distributions/weights.
- [ ] Metric labels avoid **raw URL/user ID/IP/trace ID** that cause high cardinality and data exposure.
- [ ] Logs/traces/flow telemetry enforce **retention, access controls, sampling, privacy redaction, and cost limits**.
- [ ] UTC timestamps, request/trace IDs, and source/destination identities correlate across hops.

### 26.3. Network and Security Instrumentation

- [ ] Interface counters are bound to the **exact NIC/tunnel/link/direction**, avoiding double counting.
- [ ] **pps, queue drops, conntrack, crypto/inspection CPU, and session creation rates** are measured, not just Mbps.
- [ ] Packet errors/discards, loss, retransmissions, and HTTP request failures are kept distinct.
- [ ] Firewall/IDS/IPS events separate **detection-only, intentional deny, unexpected drop, and false positive**.
- [ ] NetworkPolicies/ACLs are tested for both **approved allow** and **unapproved deny**.
- [ ] VPN tunnel health does not replace **application synthetic checks from tunnel identity**.
- [ ] DNS `SERVFAIL`, timeouts, NXDOMAIN, and DNSSEC validation are handled per contract.
- [ ] TLS certificate expiry/SAN/chain/SNI/mTLS trust errors have dedicated metrics/alerts.
- [ ] Cloud NAT/LB/flow logs are interpreted according to **sampling, NAT, and provider semantics**.
- [ ] Application metrics are not treated as complete when traffic can fail **before ingress**.
- [ ] Under egress restrictions or zero trust, dashboards do not count **unauthorized probes** as application outages.

### 26.4. Alerts and Operations

- [ ] At least one **user-impact/SLO burn** alert exists with an owner, severity, and runbook.
- [ ] Error rate alerts consider **request volume, time window, noise control, and impact**.
- [ ] Telemetry outages have dedicated alerts rather than indiscriminate zero-filling.
- [ ] Dashboards display SLIs, p95/p99, throughput, error layers, **saturation**, and recent changes.
- [ ] Breakdowns by **region, protocol, service, route template, and network policy zone** are available where helpful.
- [ ] Logic prevents alert storms from a single DNS/CDN/LB or collector outage root cause.
- [ ] Changes to **firewalls, IDS/IPS, VPNs, DNS, certs, CNI/NetworkPolicy, and ingress** are linked to the timeline.
- [ ] Every fix includes **positive/negative regression tests** without loosening firewall/mesh permissions just to "turn the dashboard green."
- [ ] Canary/rollback and periodic reviews cover instrumentations, collectors, SLO definitions, and test coverage.

**Conclusion:** availability answers **whether the service works**, latency answers **how fast it serves**, throughput answers **how much work or data is completed**, and error rate answers **how many events fail criteria**. For these four signals to provide reliable evidence for network security and operations, define **the right users/paths, error layers, denominators, and measurement sources**; combine synthetic and passive telemetry, measure saturation, handle no-data/sampling explicitly, and test both allowed and blocked traffic. A green dashboard is only trustworthy when **data is complete and security enforcement remains intact**.

### References and Further Reading

- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): the four Golden Signals, alert quality, and monitoring methodology.
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): SLIs, SLOs, choosing indicators, and interpretation.
- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): metric definitions, windows, and error-budget accounting.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): burn rate, multi-window alerting, and reducing alert noise.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): counter, gauge, histogram, and summary.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histograms, quantile aggregation, and SLO thresholds.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `avg_over_time`, `absent`.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): rule syntax, `for`, and alert annotations.
- [Prometheus Blackbox Exporter](https://github.com/prometheus/blackbox_exporter): active HTTP, DNS, TCP, and ICMP probes.
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/): metrics instrumentation and aggregation concepts.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): distributed tracing and request correlation.
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/): collecting, processing, and exporting telemetry.
- [RFC 7011 — IP Flow Information Export (IPFIX)](https://www.rfc-editor.org/rfc/rfc7011): flow record export protocol.
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293): TCP semantics and recovery-related context.
- [RFC 9000 — QUIC](https://www.rfc-editor.org/rfc/rfc9000): transport over UDP, connection, and path behavior.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake and TLS channel.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): verifying TLS endpoint hostname/identity.
- [NIST SP 800-137 — Information Security Continuous Monitoring](https://csrc.nist.gov/pubs/sp/800/137/final): risk-based continuous observation.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident response guidance in security risk management.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): structured logs, privacy, and protecting audit events.
