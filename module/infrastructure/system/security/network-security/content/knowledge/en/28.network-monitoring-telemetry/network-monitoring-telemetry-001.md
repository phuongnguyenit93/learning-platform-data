# Objectives of Network Monitoring: Seeing, Evaluating, and Protecting Network Systems

An online store has a website that still opens, yet customers cannot complete checkout. The server CPU dashboard looks normal, the firewall reports no errors, and support staff receive complaints that "the site is very slow." The fault could lie in DNS, the Internet path, connectivity to the payment service, packet loss between nodes, the TLS handshake, a proxy, the database, or the application itself. If operations only has a metric showing the device is "up," the team **does not know whether users can actually use the service**.

**Network monitoring** is the process of collecting, analyzing, correlating, and using data about infrastructure, links, connections, services, and traffic to answer operationally and security-relevant questions. Monitoring is not just drawing bandwidth graphs or checking whether an IP responds to `ping`: the goal is to **detect problems early, assess blast radius, support recovery, reduce intrusion risk, and improve architecture based on evidence**.

This lesson belongs to the **Network Monitoring and Telemetry** chapter of the **SECURITY_NETWORK_SECURITY** module. The content connects knowledge of network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, cloud, and containers with the ability to analyze traffic, identify threats, monitor intrusions, and build secure network architectures.

After this lesson, you will be able to:

1. Explain the **core objectives of network monitoring**: availability, quality, performance, security, troubleshooting, capacity, change validation, and compliance verification.
2. Distinguish between **monitoring**, **telemetry**, **observability**, **troubleshooting**, **detection**, and **incident response**.
3. Translate business objectives into verifiable **SLIs/SLOs, metrics, data sources, and alert thresholds**.
4. Choose the right vantage point: device, interface, route, flow, DNS/TLS, application, user, and security systems.
5. Explain when to use metrics, logs, traces, flow records, packet captures, synthetic probes, and passive observation.
6. Recognize blind spots in SNMP, NetFlow/IPFIX, sFlow, SPAN/TAP, cloud flow logs, and Kubernetes telemetry.
7. Design collection, storage, correlation, and alerting pipelines with security policies and data cost management.
8. Distinguish network incidents from DNS, TLS, application, identity, or database incidents through an investigation workflow.
9. Design lab exercises with positive/negative controls, assess data reliability, and build runbooks.

> **Convention:** All network names, IPs, hostnames, log entries, and illustrative figures in this lesson are hypothetical; they are not measurements from a real system. Commands may observe sensitive information and must only be used in a lab or authorized environment. Do not run scans, capture payloads, or modify monitoring configurations in production without approval and data scoping.

## 1. What Questions Does Network Monitoring Answer?

A useful monitoring program starts with **questions and actions**, not with installing software to draw dashboards.

### 1.1. Eight Objective Groups

| Objective | Question to Answer | Desired Outcome |
|---|---|---|
| **Availability** | Can users/applications reach the service? | Detect connectivity loss and restore with proper priority |
| **Performance** | Do latency, jitter, loss, and throughput meet requirements? | Stable quality and visibility into where degradation occurs |
| **Reliability** | Are connections flaky, timing out, retrying, or dependent on a single path? | Identify intermittent failures and single points of failure |
| **Security** | Is there policy-violating traffic, scanning, lateral movement, or exfiltration? | Detect suspicious behavior and support containment |
| **Troubleshooting/IR** | Where did the fault start, when, what is affected, and due to which change? | Reduce detection/diagnosis/recovery time |
| **Capacity** | Are links, firewalls, NAT, DNS, or proxies approaching overload? | Plan upgrades in a timely manner |
| **Change validation** | After a deploy/route/policy change, do allowed and forbidden flows still behave properly? | Detect regressions quickly |
| **Evidence/governance** | Is there evidence of connections, policies, and required events? | Audit, compliance, investigation, and improvement |

These groups are related but do not replace each other. A network link that is **still up** can have high latency; a **fast** connection can be carrying unauthorized data; many **denied** flows can prove a firewall is working properly, not necessarily that the system is failing.

### 1.2. E-Commerce Scenario

```mermaid
flowchart LR
    U["Customer"] --> DNS["DNS resolver"]
    U --> CDN["CDN / WAF / LB"]
    CDN --> WEB["Frontend"]
    WEB --> API["Orders API"]
    API --> DB["Database"]
    API --> PAY["Payment Partner"]
    WEB --> ID["Identity Service"]
```

Answering **"Is the website working?"** requires multiple observations:

- Does the domain resolve properly across multiple resolvers and user locations?
- Is the HTTPS handshake valid, and is the certificate unexpired?
- Do the CDN/LB/WAF forward requests to the frontend at the right endpoint?
- Can `frontend` call `orders-api`?
- Does the API have permission and network connectivity to the database/payment partner?
- How are error rates, latency, and retries changing?
- Do Firewalls/NetworkPolicies block **unauthorized flows** while permitting business flows?

An indicator like `router uptime = 100%` is not enough to conclude this entire chain is healthy.

### 1.3. Observation Must Lead to Decisions

```text
Business outcome
   ↓
Question / risk
   ↓
SLI or detection requirement
   ↓
Telemetry source / collection point
   ↓
Baseline / threshold / correlation
   ↓
Alert, investigation or capacity decision
   ↓
Action and post-action validation
```

If a metric does not lead to a specific decision, action, or explanation, review its collection/storage cost before adding it to a dashboard.

## 2. Monitoring, Telemetry, Observability, and Security Detection

### 2.1. Closely Related Concepts

| Term | Focus | Example |
|---|---|---|
| **Telemetry** | Data measured/emitted by the system | Interface counters, flow records, DNS logs, traces |
| **Monitoring** | Tracking state and comparing against conditions of interest | Alerting when packet loss > threshold over a window |
| **Observability** | Ability to infer internal state from external data | Finding latency root cause across route, gateway, app, and DB |
| **Troubleshooting** | Process of diagnosing and ruling out hypotheses | Comparing DNS, TCP handshake, TLS, and application response |
| **Security detection** | Detecting suspicious behavior/threat patterns | A web Pod suddenly calling many host management ports |
| **Incident response** | Organizing investigation, containment, remediation, and recovery | Isolating workload, revoking tokens, preserving flow evidence |

Telemetry is the **raw material**; monitoring is the **routine way of using it**; observability emphasizes **the ability to explain even unanticipated situations**. There is no guarantee that collecting lots of logs gives good observability: data lacking identity, timestamps, or coverage may still fail to answer the root cause.

### 2.2. Monitoring Can Be Active and Passive

- **Active monitoring:** the system proactively generates a small amount of test traffic such as DNS lookups, HTTP requests, TCP handshakes, synthetic transactions, route checks, or controlled latency measurements.
- **Passive monitoring:** observing real traffic and events from interfaces, flow exports, logs, packet captures, proxies, IDS/IPS, or application instrumentation.

The two approaches complement each other:

| Method | Strengths | Limitations |
|---|---|---|
| Active probe | Checks experience even when real traffic is low; suits SLOs at a measurement point | Probes do not represent all users/paths/IPv4/IPv6; may be rate-limited |
| Passive flows/logs | Reflects real workloads and traffic paths | Cannot see a path with **no traffic**; subject to sampling and blind spots |
| Combined | Probes detect degradation; flows/traces help trace root cause | Requires synchronized time, identity, and data alignment |

### 2.3. Four Distinct Monitoring Questions

A website returning `200 OK` on a synthetic probe **does not automatically prove**:

1. Every user can access it across all ISPs/countries.
2. Every business function such as checkout succeeds.
3. Every workload is permitted to call its intended targets.
4. Unauthorized sources are denied.

Therefore, monitoring must combine **positive checks** for valid paths, **negative checks** for security policies, and telemetry for investigation.

## 3. Availability Objective: Not Just Checking Whether a Device Is "Up"

### 3.1. Three Levels of Availability

| Observation Level | Question | Example Signals |
|---|---|---|
| **Device/interface** | Are the device, link, tunnel, and BGP neighbor still up? | Interface oper status, tunnel session, routing adjacency |
| **Connection path** | Can source A still reach destination B over the required protocol? | TCP connect, DNS lookup, mTLS handshake |
| **Service/user** | Is the end function working? | Login, search, checkout, success/latency SLI |

A device being `up` while the application is `down` is entirely possible. Conversely, a switch port going down may not cause user disruption if traffic has shifted to a redundant link.

### 3.2. Monitoring Must Observe from the Right Vantage Points

```mermaid
flowchart TB
    C1["Mobile network user"] --> S["HTTPS service"]
    C2["Office / VPN user"] --> S
    C3["Internal Pod"] --> S
    C4["Monitoring agent in DC"] --> S
```

If a probe placed inside the datacenter succeeds while mobile users fail due to DNS/CDN/ISP, a DC-only dashboard will show green. Choose **vantage points** aligned with important user groups and access paths:

- External/public Internet.
- Offices/branches, VPN, or ZTNA.
- Different regions/AZs/cloud VPCs.
- Kubernetes nodes/pods and internal applications.
- Backup paths and DR sites.

You do not need to probe every location on Earth; pick **risk-meaningful** vantage points and mark uncovered scope.

### 3.3. Health Checks Across Layers

```text
Ping / ICMP reply
    ≠ TCP listener accepted
    ≠ TLS handshake correct
    ≠ HTTP API succeeded
    ≠ Business transaction succeeded
```

ICMP may be blocked or rate-limited, so **a failed ping does not always mean the service is down**; a successful ping does not prove HTTPS is valid either. A controlled synthetic checkout is more valuable than `ping` for evaluating payment experience, but it must use **dummy transactions that do not generate real charges**.

### 3.4. Availability SLI

Example definition for an API service:

\[
\text{Availability SLI}
= \frac{\text{number of eligible requests with successful outcome}}
{\text{total number of eligible requests within SLI scope}}
\times 100\%.
\]

Clearly define **eligible requests**: which requests are excluded, and how user-cancelled requests, bots, health checks, retries, user-caused 4xx errors, and upstream errors are handled. Do not take a ratio from system A and compare it against system B's SLO with a different denominator.

Example: 99,900 requests evaluated as successful out of 100,000 in-scope requests ⇒ availability SLI = **99.9%**. This is an illustrative calculation, **not a real measurement**.

### 3.5. Downtime and Error Budget

If an availability SLO of 99.9% is set over a 30-day window using time-based measurement:

\[
30 \times 24 \times 60 \times (1 - 0{,}999) = 43{,}2\text{ minutes}.
\]

The figure of 43.2 minutes is the **theoretical time-based error budget over a 30-day window**; it is not automatically equivalent to a request-based SLO budget and does not account for other measurement exclusions. Monitoring must support evaluating **budget consumption/burn rate** according to the actual SLO definition.

### 3.6. Failover Reliability

A network with two Internet links, two BGP peers, or two VPN tunnels does not automatically fail over quickly or correctly:

- Track the state of each path and failover duration.
- Verify routing convergence and packet loss during transition.
- Measure backup path capacity when the primary path is lost.
- Identify shared failure modes: same ISP, power source, route controller, or firewall state.

**Availability through redundancy must be verified by approved testing**, not merely by a diagram with two arrows.

## 4. Performance Objective: Is Connection Quality Sufficient for the Application?

### 4.1. Core Metrics

| Metric | Meaning | Pitfall to Avoid |
|---|---|---|
| **Latency** | Time for a packet/request to arrive or complete | Confusing RTT with one-way delay |
| **Jitter** | Variation in latency over time | Treating average ping as sufficient for voice/video |
| **Packet loss** | Ratio of packets not arriving/not responded to under the measurement method | Inferring packet loss from ICMP rate-limiting |
| **Throughput** | Actual data transferred per unit of time | Confusing throughput with link capacity |
| **Utilization** | Load relative to defined interface speed | Using a 5-minute average and missing microbursts |
| **Errors/discards** | Frame errors, queue drops, buffer exhaustion | Lumping all counters into "network down" |
| **Retransmissions** | TCP re-sending segments due to ACK/timeout/fast recovery | Assuming every retransmission is due to congestion |
| **Connection setup** | DNS + TCP + TLS and app negotiation delay | Blaming the network when auth/server itself is slow |

### 4.2. VoIP/Video vs. API Example

VoIP can be sensitive to **jitter, one-way delay, and packet loss**. Transactional APIs can be sensitive to **p95/p99 request latency, timeouts, retries, and TLS handshakes**. Bulk backups care primarily about **throughput, congestion, and completion windows**.

Do not use a single `latency > 100 ms` threshold across all systems. Define **business SLOs**, protocols, paths, and baselines.

### 4.3. Reading Percentiles Correctly

An API has:

```text
Median latency (p50):   25 ms
p95:                   180 ms
p99:                   650 ms
Mean:                   80 ms
```

A good median does not rule out very slow requests in the distribution tail. When users report "intermittent freezes," p95/p99 distributions and correlated retries/timeouts can matter more than the average.

**Do not average the p95/p99 values of multiple instances as if that yields the system-wide percentile.** Aggregated percentiles require histograms/distributions with matching units and compatible buckets/schemas; also, client-side and server-side latencies can differ.

### 4.4. Throughput and Capacity

With a 1 Gbit/s interface and average inbound traffic of 600 Mbit/s:

\[
\text{Utilization}_{\text{avg}}
= \frac{600}{1000}\times100\%=60\%.
\]

However, 60% average utilization can still include **microbursts** that fill buffers and drop packets. Devices/exporters sampling at 1–5 minutes may fail to see short spikes. Combine queue drops, fine-grained telemetry when supported, and application symptoms.

### 4.5. RTT Differs from One-Way Latency

`ping` typically measures **round-trip time (RTT)**. Do not divide RTT by two and claim that as the actual one-way delay when the two directions have different routes or queues. Measuring one-way delay requires time synchronization and appropriate measurement tools; clock error and path asymmetry must still be accounted for.

### 4.6. TCP, UDP, and QUIC

- **TCP:** observe handshakes, retransmits, RTOs, resets, congestion window (if available), connection setup, and server latency.
- **UDP:** has no TCP handshake; the application must expose loss/jitter/sequence itself or use suitable measurements.
- **QUIC/HTTP/3:** typically runs over UDP/443 with most transport information encrypted; network flow records cannot read full HTTP semantics.

A firewall seeing increased UDP/443 traffic is not enough to conclude it is an attack or data exfiltration; service identity, endpoint, traffic profile, and additional signals are needed.

## 5. Security Objective: Seeing Unexpected Behavior and Supporting Response

Security monitoring is not simply "turn on IDS to get alerts." It requires describing **assets to protect, behaviors to detect, evidence sources, and corresponding actions**.

### 5.1. Specific Security Objectives

| Objective | Useful Signals/Telemetry | Actions Supported |
|---|---|---|
| Detect scanning/lateral movement | Unusually many targets/ports from the same workload | Investigate process, identity, and scope |
| Detect exfiltration | Egress to unapproved destinations, sudden data volume/pattern shift | Cross-check endpoint, proxy/IAM/app logs |
| Verify segmentation | Expected DENY and CNI/firewall rule verdicts | Confirm policy enforcement or find bypasses |
| Detect DNS abuse | Unusual queries, unfamiliar domains, rising NXDOMAIN/entropy | DNS/EDR correlation, review resolver |
| Detect authentication anomalies | VPN/ZTNA failures, mTLS errors, token misuse | Verify identity/session/issuer |
| Detect unauthorized infra changes | BGP route changes, allow-all firewall rules, new public LBs | Audit, risk assessment, rollback |
| Alert on degraded monitoring | IDS agent offline, missing flow exports, stale log pipeline | Restore telemetry, assess exposure |

**Do not infer an unfamiliar connection is malicious from IP or port alone.** A newly deployed application or backup job can also generate traffic outside baseline. Detection needs context, signal confidence, and verification.

### 5.2. Monitoring vs. IDS/IPS/NDR/SIEM

- **Network monitoring:** evaluates state, quality, behavior, reachability, and risk.
- **IDS:** detects intrusion patterns/signals; may rely on signatures, protocol anomalies, or behavior.
- **IPS:** in addition to detection, can enforce blocking at the deployment point.
- **NDR:** analyzes network telemetry to find anomalous behavior, lateral movement, or C2/exfiltration according to product capabilities.
- **SIEM:** centralizes/correlates events/logs from multiple sources, supporting rules/alerts/incident workflows.

They may share the same telemetry, but **good monitoring does not mean IDS/IPS covers every flow**. In particular, encrypted TLS/QUIC traffic reduces payload inspection capability without decryption and proper authorization.

### 5.3. Security Monitoring Must Know What Is Allowed

A flow from `frontend` to `database:5432` can be anomalous even if it is just a single connection. Conversely, a worker reading the DB thousands of times can be legitimate behavior.

```text
Asset inventory + allowed-flow matrix
         +
Observed network telemetry
         +
Workload / user identity
         +
Context (deploy, maintenance, business)
         ↓
Detection / investigation / action
```

Do not automatically train an allowlist purely from **all observed traffic**: if baseline traffic already included a scan, the system would legitimize it.

### 5.4. Proper Blocking Also Needs Monitoring

A `NetworkPolicy` or firewall block from an unauthorized source is a **signal that the control is working**, not necessarily an incident. Identify:

- Expected denies in positive/negative tests.
- Unexpected denies disrupting applications.
- Unexpected allows caused by broad policies or bypass paths.
- A source increasing its frequency of probing forbidden destinations.

**Alerting on failure of detection** is just as important as detection alerts: if a CNI flow exporter or IDS sensor stops working, zero alerts does not mean the network is safe.

## 6. Troubleshooting Objective: Shortening Time to Root Cause

### 6.1. Distinguishing Symptoms from Root Causes

When users report "the website is very slow," do not assume insufficient network bandwidth by default. Different conditions can produce identical symptoms:

| Symptom | Possible Root Causes | Distinguishing Signals |
|---|---|---|
| DNS lookup timeout | Resolver unreachable, policy blocking DNS, server overloaded | DNS request/response, resolver health, egress policy |
| TCP connection timeout | Route, firewall drop, packet loss, unresponsive listener | SYN/SYN-ACK, flow verdict, route, listener |
| TCP refused/reset | Service not listening, proxy/host returning RST, wrong port | TCP flags, service/host logs |
| TLS handshake failure | Certificate/CA/SNI/version/mTLS identity | TLS alert, proxy logs, certificate metadata |
| HTTP 502/503 | Gateway cannot reach upstream, endpoints unready, backend error | Gateway logs, EndpointSlice, upstream health |
| HTTP 401/403 | Authentication/authorization or WAF | Identity logs, gateway/app reason |
| HTTP 200 but slow | DB query, app lock, congestion, connection pool | Distributed trace, DB latency, network RTT |
| Failure in one region only | ISP/path/CDN/DNS/geography | Multi-vantage probes, traceroute/routing, CDN logs |

Monitoring helps narrow hypotheses and identify **the first failing step**, rather than changing multiple things at once and not knowing which change actually fixed the issue.

### 6.2. "The Network" Has Many Layers

```mermaid
flowchart TD
    A["Application reports timeout"] --> B{"Does target name resolve?"}
    B -- No --> D["DNS, resolver, policy, TTL/cache"]
    B -- Yes --> C{"Are route and reachability present?"}
    C -- No --> E["Interface, IP, route, firewall, NAT"]
    C -- Yes --> F{"Can TCP/QUIC/TLS be established?"}
    F -- No --> G["Handshake, port, cert, MTU, conntrack"]
    F -- Yes --> H{"Are app response and authorization correct?"}
    H -- No --> I["Proxy/app/DB/IAM logs, trace"]
    H -- Yes --> J["Latency distribution and intermittent failure"]
```

Each branch suggests data sources; not every test applies to every protocol. For example, UDP/QUIC does not use a TCP three-way handshake.

### 6.3. Reducing MTTR Is the Outcome, Not Dashboard Count

Measurable milestones:

- **Detection time:** from impact start until monitoring signals detect it.
- **Triage time:** from alert until scope and priority are determined.
- **Diagnosis time:** until a hypothesis has sufficient evidence and root-cause scope.
- **Containment/recovery time:** until impact is reduced or ended.
- **Verification time:** confirming service recovery and that no vulnerability was introduced.

MTTD/MTTR have different definitions across organizations; publish **start/end timestamps and measurement conditions**. Do not compare metrics between two teams when one measures MTTR from alert time and the other from first impacted user.

### 6.4. Monitoring Must Preserve Pre-Incident State

An incident may last only a few minutes. If:

- Metrics are only aggregated every 15 minutes,
- Logs have already rotated out,
- Flow exporters send records late or drop them,
- There is no pre-change topology/route/policy version,

then operations will struggle to trace the cause. Choose **sampling intervals, retention, timestamps, labels, change events, and aggregation** according to incident speed and investigation needs, within cost and privacy limits.

## 7. Capacity Objective: Predicting Bottlenecks Before Users Are Impacted

### 7.1. Do Not Monitor Bandwidth Alone

A firewall/proxy/VPN concentrator can be constrained by:

- Concurrent connections and connection setup rate.
- NAT/conntrack table capacity.
- CPU for TLS/IPsec encryption.
- Packets per second and small-packet overhead.
- Memory/queue/buffer limits.
- Session/license/tunnel limits.
- Logging/export throughput.
- DNS requests per second and cache hit ratio.
- Control-plane capacity such as BGP routes, policy updates, or CNI endpoint count.

An interface at only 40% bandwidth can still overload CPU processing small TLS connections.

### 7.2. A Capacity Planning Example

```text
Link nominal capacity:            1 Gbit/s
Current weekday peak:           700 Mbit/s
Growth estimate:                 10% / month
Business threshold for review:  80% sustained utilization
```

If growth is actually near 10%/month with no architectural change, next month's forecast is:

\[
700 \times 1{,}10 = 770 \text{ Mbit/s}.
\]

After two months:

\[
700 \times 1{,}10^2 = 847 \text{ Mbit/s}.
\]

Thus the 800 Mbit/s review threshold could be exceeded in about **two months** under these illustrative assumptions. However, capacity planning is not purely linear: traffic seasonality, traffic mix, compression, bursts, CDN caching, and application changes can make forecasts inaccurate.

### 7.3. Planning for Failover

Two 1 Gbit/s WAN links each carrying 700 Mbit/s at peak cannot necessarily survive **losing one link**: 1.4 Gbit/s of combined load cannot simply shift onto 1 Gbit/s without shedding or rate-limiting traffic.

Capacity monitoring should measure:

1. Normal load and peak load.
2. Headroom after losing one component (N-1) per design.
3. Latency/packet loss and application behavior in degraded state.
4. Recovery time, QoS prioritization, and rate limiting.

### 7.4. Detecting Trends and Saturation

Long-term graphs are useful for:

- Peak days/hours and seasonality.
- Sufficient/insufficient headroom across regions.
- Predicting port/link/firewall/NAT session exhaustion.
- Comparing before and after routing, CDN, compression, or network policy changes.
- Choosing to upgrade the right component instead of upgrading every device.

Do not rely solely on average throughput; when user complaints appear, check **p95/p99, burst windows, and drop metrics** as supported by exporters.

## 8. Data Source Map: What Can Each Telemetry Type Tell Us?

### 8.1. Six Key Data Families

| Type | Typical Data | Good at Answering | Insufficient to Answer |
|---|---|---|---|
| **Metrics** | Time-series counters, gauges, histograms | State and trends, SLOs, capacity | Who sent a specific request if labels/logs are missing |
| **Logs/events** | Syslog, firewall decisions, auth events | What happened, what error, policy changes | Full packet path if not collected at enough points |
| **Flow records** | Source/dest IP, port, protocol, bytes, timestamps | Who talked to whom, how much, when | Full payload, HTTP URL/JWT due to TLS encryption |
| **Traces** | Spans/calls across services | Which hop slowed the request down | Any packet dropped before instrumentation |
| **Packets/PCAP** | Headers and payload at capture point | Protocol-level timing/retransmission/handshake | Whole topology or plaintext when traffic is encrypted |
| **Synthetic probes** | DNS/TCP/TLS/HTTP/transaction tests | Which paths work from measurement vantage | Full user population and root cause from pass/fail alone |

**No single source is the "single source of truth" for every question.** Combine at least two independent types for high-criticality services.

### 8.2. Endpoint, Network, and Application Perspectives

```mermaid
flowchart LR
    A["Client / Probe"] -->|"DNS, TCP, TLS, HTTP"| B["Firewall / Gateway"]
    B -->|"Flow / NAT / Policy"| C["Kubernetes / Host Network"]
    C -->|"CNI, TCP counters"| D["App / Proxy"]
    D -->|"Trace, DB/query logs"| E["Database"]
```

If a gateway sees an incoming request but the backend logs nothing:

- The gateway may have rejected it before forwarding.
- A route/NetworkPolicy may have dropped it between the gateway and the Pod.
- The app may lack the endpoint or instrumentation.

Determine **sensor placement** and distinguish whether missing events mean **no traffic occurred** or the sensor could not observe it.

## 9. Metrics: From Interface Counters to SLIs and Alerts

### 9.1. Counter, Gauge, and Histogram

| Type | Description | Example |
|---|---|---|
| **Counter** | Monotonically increasing value, resets on process/device restart | Octets received, packets dropped, request errors |
| **Gauge** | Current value that can go up or down | Active connections, CPU%, current BGP peers |
| **Histogram/distribution** | Distribution of observations across buckets/series | Request latency, packet size, connection setup time |

For counters, do not simply compute `counter_t2 - counter_t1` while ignoring **resets/wraps/counter discontinuities**. Use tools that handle resets/wraps and monitor exporter uptime. For histograms, bucket boundaries, sample counts, and label cardinality must be managed.

### 9.2. Example Converting Byte Counter to Bandwidth

Suppose the octet counter increases by 75,000,000 octets in 10 seconds:

\[
\text{bps} = \frac{75{,}000{,}000 \times 8}{10}
  = 60{,}000{,}000 \text{ bit/s} = 60 \text{ Mbit/s}.
\]

This is the **average over the 10-second window**, not an instantaneous peak. If the counter resets, the interface changes, wraps, or samples are missing, the calculation must handle those conditions appropriately.

### 9.3. PromQL-Style Time-Series Query Patterns

In a Prometheus system with compatible metrics available:

```promql
# Example average rate of inbound octets (in bit/s).
rate(ifHCInOctets[5m]) * 8
```

However, `ifHCInOctets` is an **SNMP MIB object** name; there is no guarantee an exporter names the metric identically or provides sufficient labels in a real environment. You may need an exporter-specific metric such as `ifHCInOctets{...}` or an appropriate transform. The query above only illustrates the principle of taking `rate` of a counter and converting octets → bits.

For HTTP error ratio, if per-service counters exist:

```promql
# Logic example; metric names and labels must match actual instrumentation.
sum(rate(http_requests_total{service="orders-api",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="orders-api"}[5m]))
```

**Protect against zero denominators**, missing data, or mismatched cardinality/sampling between metrics. An HTTP 5xx ratio alone does not mean a network failure; correlate gateway/DB/network telemetry.

### 9.4. Missing Metrics Are Also a Signal

When an exporter stops sending metrics, some dashboards may:

- Display the last value and look "fine."
- Display gaps or `no data`.
- Average only over still-reporting instances.
- Fail to trigger thresholds because the series vanished.

Monitoring should alert on **`up`/scrape errors, missing expected targets, exporter queue drops, and stale heartbeats**, distinguishing *a device truly down* from *the monitoring system losing visibility*.

### 9.5. Label Cardinality and Cost

Do not use unbounded `source_ip`, `request_id`, `user_id`, or `pod_uid` as labels on every time series: cardinality grows rapidly, consuming RAM/storage and degrading the reliability of Prometheus-like backends.

Keep stable grouping labels like `service`, `cluster`, `region`, `interface`, `policy_action`; place high-cardinality identifiers in logs/traces/flow storage with appropriate indexing and retention.

### 9.6. Time Synchronization

Metrics, logs, and flow records only correlate well when **clock skew is known and small enough** for the analysis goal. Use NTP/chrony/PTP as required; store timestamps with timezone/UTC and distinguish event-time vs. ingestion-time.

For example, a firewall delivering logs 90 seconds late does not mean the application request happened 90 seconds later. Failing to distinguish event timestamp from collector receipt timestamp produces an incorrect incident timeline.

## 10. Logs, Syslog, Events, and Configuration Changes

### 10.1. What Should a Useful Log Contain?

```json
{
  "timestamp": "2026-11-28T09:15:00Z",
  "device": "fw-edge-demo",
  "event_type": "network_policy_decision",
  "source": "192.0.2.10",
  "destination": "198.51.100.20",
  "protocol": "TCP",
  "destination_port": 443,
  "action": "DENY",
  "policy_id": "block-unapproved-egress",
  "collector_received_at": "2026-11-28T09:15:01Z"
}
```

This is an **illustrative schema** created for this article, not the default format of a specific firewall. Many devices do not log `policy_id`, do not retain source workload identity, or have NAT or different timestamp resolution.

### 10.2. Syslog and Structured Logs

Syslog is widely used to export events from routers, firewalls, switches, and Linux services; formats, severities, and transports vary widely. Quality depends on:

- Does the device emit the required events?
- Does the collector receive them over an appropriately protected transport?
- Are timestamps, device identity, and event fields normalized?
- Is there log loss/dropped messages when the collector is overloaded?
- Do event severities have consistent meaning across vendors?
- Retention, access control, encryption, and audit exports?

Do not assume **UDP syslog** guarantees delivery or confidentiality. When high reliability/security is needed, consider authenticated/encrypted transport as supported by source and collector, queue buffering, and disconnect testing.

### 10.3. Change Events Are as Important as Packet Events

In troubleshooting:

```text
09:00 new firewall policy applied
09:02 BGP neighbor flaps
09:03 DNS timeouts increase
09:04 HTTP 502 spike
```

This timeline is only a **causal hypothesis**; occurring around the same time does not prove the firewall change caused the BGP flap. Cross-check config diffs, affected paths, event logs, and confirming tests.

Collect:

- Firewall/ACL/NetworkPolicy changes.
- Route/BGP/SD-WAN changes.
- VPN/identity/MFA/session config changes.
- DNS resolver/zone/certificate/JWKS rotations.
- Kubernetes Deployment/Service/Ingress/EndpointSlice changes.
- Cloud SG/NSG/IAM/network attachment updates.

### 10.4. Do Not Log Secrets Just to "Have Enough Logs"

Do not log:

- Passwords, API keys, full bearer tokens, VPN pre-shared keys.
- Private certificates/keys, session cookies.
- Full application payloads or unnecessary PII.

Replace with verified identity references, policy-approved token issuer/audience metadata, request IDs, decision reasons, and policy versions. Also protect log backups and access to the SIEM/observability platform.

## 11. Flow Telemetry: NetFlow, IPFIX, sFlow, and Cloud Flow Logs

### 11.1. What Is a Flow Record?

A network flow is typically grouped by attributes such as **source IP, destination IP, source/destination port, protocol**, and may include interface, VRF, direction, NAT, sampling metadata, or observation domain.

```text
Flow:
  src_ip: 10.244.1.10
  src_port: 53122
  dst_ip: 10.244.2.20
  dst_port: 5432
  proto: TCP
  first_seen: 09:00:00.100Z
  last_seen: 09:00:04.900Z
  packets: 13
  bytes: 2380
```

Flow records **do not by default reveal the process, user, JWT principal, or SQL content**. In cloud/Kubernetes, enrich with Pod UID, service account, ENI/instance, and pre/post-NAT addresses where data can be obtained.

### 11.2. Distinguishing the Technologies

| Technology | Key Characteristics | Notes |
|---|---|---|
| **NetFlow** | Exports flow statistics from an exporter | Versions and fields vary; does not necessarily include payload |
| **IPFIX** | Open standard using templates/information elements | Depends on fields supported by exporter |
| **sFlow** | Typically samples packets alongside interface counters | Must understand sampling rate; do not treat samples as all traffic |
| **Cloud VPC/VNet flow logs** | Network data provided by cloud provider | Aggregation, action fields, and visibility vary by provider |
| **CNI flow visibility** | Flow metadata tagged with Pod/namespace/policy verdict when supported by CNI | Not enabled by default in every Kubernetes cluster |

**Flow export ≠ packet capture.** With flow export, it is difficult to analyze exact retransmissions/TLS alerts if fields do not contain them. Conversely, packet capture can be overly detailed and sensitive for trend/capacity needs.

### 11.3. Sampling and Data Loss

An sFlow exporter sampling 1 in 1,000 packets is not guaranteed to **observe a short 5-packet connection**. Flow exporters also have active/inactive timeouts, resource limits, and the risk of dropping exports under overload.

When asked "are we sure there is no traffic from Pod A to DB?":

- Not seeing a flow in **sampled flow data** does not conclusively prove zero traffic.
- A flow blocked by policy before the export point may not appear at a downstream sensor.
- Exporter/collector failure creates blind spots.
- NAT/encapsulation can make source/destination look different from expectations.

To prove a forbidden path is blocked, perform **controlled testing at the enforcement point with appropriate evidence**, not just rely on an absent flow record.

### 11.4. A Correlation Example

```text
09:10:01Z  CNI flow: frontend Pod UID=A → database Pod UID=B
09:10:01Z  Verdict: DROPPED (egress policy)
09:10:02Z  Runtime log: process attempted TCP connect
09:10:02Z  Application log: connection timeout
```

This is a **simulated data diagram**. It helps identify that the timeout is **indeed due to policy** rather than DB failure, but only if Pod UID/time/policy verdict are actually and accurately collected.

### 11.5. Attributing Flows to Workload Ownership

An IP can be reassigned to another Pod. A flow at 09:10 must be mapped to the Pod UID owning that IP **at 09:10**, not the Pod currently holding the IP. When NAT is present, mapping also needs node/NAT session/egress gateway state; when accessed through a gateway, the application caller may differ from the network source IP.

**Time, identity, and vantage point matter more than raw flow record volume.**

## 12. Packet Capture and Protocol Analysis: Use Only When Truly Needed

### 12.1. When Does PCAP Help?

Packet capture can assist in analyzing:

- TCP SYN/SYN-ACK/ACK, resets, retransmissions.
- DNS queries/responses when DNS is unencrypted and visible at the capture point.
- TLS handshake metadata/certificates depending on protocol version and visibility.
- ICMP errors, fragmentation, MTU/PMTUD issues.
- VLAN, tunnel encapsulation, routing/forwarding behavior.
- Broken custom protocols or devices returning malformed frames.

However, **encrypted traffic** generally does not expose application payload to someone with only a PCAP; with TLS 1.3 and QUIC, many fields previously visible in older versions are encrypted.

### 12.2. Where Should Captures Be Placed?

```text
Client ──[Capture A]──> Gateway ──[Capture B]──> Pod
                         |
                         +──[Capture C]──> External service
```

Capture A sees the client-side flow; Capture B sees the flow after proxy/NAT; Capture C may see the gateway identity rather than the original client. If the underlay uses VXLAN, capturing at a switch may show **outer node IPs/UDP tunnel** instead of inner Pod headers.

A single PCAP does not prove which hop dropped a packet if the capture point does not cover that path. Combine timestamps, route/NAT state, and logs.

### 12.3. Example Read-Only/Troubleshooting Commands in Lab

```bash
# Run only on an authorized machine/namespace with specific test traffic.
# Display interfaces/addresses/routing first without changing configuration.
ip -br address
ip route
ss -ltn

# Example bounded capture in lab; replace IFACE and real peer IP.
# -c stops after 20 packets, -s 96 limits snaplen to reduce payload capture.
# Can still expose sensitive metadata; requires authorization/approval.
sudo tcpdump -i IFACE -nn -c 20 -s 96 \
  'host 192.0.2.10 and tcp port 443'
```

**Note:** This is an illustrative command with a documentation IP; it will not help without appropriate lab traffic. `tcpdump` itself may require root/capabilities and be restricted in containers. Do not capture unauthorized user traffic, and do not capture full payloads/credentials to debug a simple L3/L4 fault.

### 12.4. SPAN/TAP, Offload, and Encrypted Overlays

SPAN/mirror ports can:

- Drop mirrored packets when mirrored traffic exceeds capacity.
- Miss traffic on other virtual switch/host paths.
- Record packets differing from what the app receives due to NIC offload/segmentation.
- See only outer tunnel traffic, without decrypting overlays.

A TAP suits certain tasks but also only observes **the physical link where it is placed**. Record capture coverage/quality, packet loss, and privacy controls instead of treating PCAP as the whole network picture.

### 12.5. When Not to Use PCAP

If the goal is calculating weekly bandwidth trends, SNMP/interface metrics or flow records are usually better suited. If you need to verify who edited a firewall rule, **configuration audit logs** are more useful than packet payloads. If you need to know whether an unauthorized user read an order, **application authorization logs** are more useful than L3 capture.

Choose **the minimal data source sufficient to answer the question**, reducing overhead and privacy risk.

## 13. Telemetry Collection Architecture: From Source to Action

### 13.1. Typical Components

```mermaid
flowchart LR
    D["Routers / Firewalls / VPN / Wi-Fi"] --> C["Collectors / Exporters"]
    N["Cloud / VPC / Kubernetes CNI"] --> C
    A["Application / DNS / Proxy / Mesh"] --> C
    C --> Q["Buffer / Transport / Normalize"]
    Q --> T["Metrics TSDB"]
    Q --> L["Log / Flow Storage"]
    Q --> R["Trace Storage"]
    T --> S["Dashboards / Rules"]
    L --> S
    R --> S
    S --> I["Triage / Automation with guardrails"]
    I --> F["Incident + Improvement Feedback"]
```

Not every product requires all components; some environments use managed services or direct collectors. The diagram highlights the stages of responsibility:

1. **Instrumentation/source:** who generates the data and where?
2. **Collection:** pull/scrape, push/export, agent, gateway, cloud service, or span instrumentation?
3. **Transport:** does the data have security and delivery controls sufficient for the objective?
4. **Processing:** normalize units, timestamps, identity, redaction, enrichment, sampling.
5. **Storage:** retention, cost, query performance, access control.
6. **Analysis:** SLOs, dashboards, detections, anomaly/correlation.
7. **Action:** alerts, tickets, on-call, incident response, change validation.

**A pipeline that looks complete on a diagram but has no one responsible for handling alerts still fails the monitoring objective.**

### 13.2. Push, Pull, and Streaming

| Mode | Example | Trade-offs |
|---|---|---|
| **Pull/scrape** | Prometheus scraping exporter endpoints | Easy to know which target failed to scrape; requires network reachability to targets |
| **Push/export** | Syslog, NetFlow/IPFIX, OTLP export | Fits where collector cannot pull; requires buffering and queue metrics |
| **Streaming telemetry** | Device gNMI/subscription or event stream | Lower latency than polling in suitable cases; depends on vendor/transport |
| **Cloud managed export** | Flow logs/audit events delivered to log/storage service | Can be delayed/aggregated; platform-specific configuration |

Monitoring needs to evaluate **data freshness**: data may arrive minutes after an incident, or metrics from a device may be lost while the device is offline. Distinguish *event time* from *data receipt time*.

### 13.3. Polling and Streaming Have Different Limitations

Polling SNMP/interface counters every 60 seconds may suffice for trends but will not accurately show millisecond microbursts. Faster streaming/event-driven data can help, but increases traffic, cardinality/storage, and processing demands.

Choose intervals based on:

- Required detection time.
- Rate of signal change.
- Exporter/device and management network capacity.
- Storage cost.
- Data sensitivity.
- Measurable real limits on sampling/drops.

Do not reduce scrape intervals for all interfaces to one second without knowing whether collectors/devices can handle the load.

### 13.4. Resilience of the Monitoring System

If the network suffers an outage, monitoring can **lose the very link it is observing**. Consider:

- Is the collector in the same failure domain as the monitored target?
- Is there local buffering/spooling and backpressure when upstream is lost?
- Can queues fill up and drop events?
- Are there redundant collectors/receivers for critical sites?
- Is there out-of-band management/monitoring for edge devices?
- Is there detection when an exporter/sensor stops sending?

Do not place **all monitoring and alerting solely inside the same cluster** if losing the cluster simultaneously prevents alerts from being sent. Use external synthetic monitoring/managed endpoints and a separate monitoring plane as appropriate.

### 13.5. Identity and Topology Data

A collector recording `source_ip=10.244.1.15` has much higher investigative value when enriched:

```text
time → Kubernetes Pod UID → namespace → service account
     → node/AZ → service owner → policy version
```

However, enrichment is only reliable if **accurate at the event timestamp** and from protected data sources. Pod IP reuse, cloud ENI reattachment, NAT, and proxies can create wrong mappings if only current snapshots are used.

### 13.6. Sampling, Aggregation, and Storage Tiering

A design typically balances:

- High-resolution metrics over a short window for troubleshooting.
- Downsampled metrics for long-term trends.
- Flow records stored at granularity and retention suited for investigation.
- Structured logs sufficient to distinguish security/operational events.
- Trace sampling tuned by errors, latency, or service importance.
- PCAP stored only on a targeted basis, for short durations, with strict access control.

Once downsampled/aggregated, do not claim you can still accurately answer "every packet" or "which exact request" when raw data has been discarded.

## 14. Layer-by-Layer Monitoring: Layer 1 to Layer 7 and Control Plane

### 14.1. OSI/TCP-IP Is a Diagnostic Map, Not a Rigid Taxonomy for Every Fault

| Layer/Scope | Monitoring Points | Example Metrics/Events |
|---|---|---|
| Physical/link | Optical, Ethernet, Wi-Fi radio, interface | Link up/down, CRC/errors, signal quality, retransmissions |
| L2 switching | VLAN, STP, MAC/ARP/ND | MAC flaps, loops, broadcast storms, ARP anomalies |
| L3 routing | IP, routes, BGP/OSPF, VRF, VPN tunnel | Adjacency changes, route withdrawals, reachability |
| L4 transport | TCP/UDP/QUIC, NAT/firewall sessions | SYN failures, RTT, retransmits, session exhaustion |
| L5–L7 service | DNS, TLS, HTTP, gRPC, application | Lookup time, cert errors, 4xx/5xx, p95 latency |
| Control plane | Config, IAM, policies, CNI controllers | Route/policy changes, certificate rotation, controller health |

A single incident can manifest across multiple layers: for example, a route change causes TCP timeouts, the gateway returns HTTP 503, and the application SLO drops. Good monitoring connects these pieces of evidence instead of opening three separate incidents.

### 14.2. Characteristics of BGP/OSPF/VPN

Monitor:

- Neighbor/adjacency state changes, flapping, and reset times.
- Prefix counts, received/advertised routes, and anomalous route changes.
- Next hop/reachability, route selection, and route convergence.
- VPN tunnel establishment, rekey failures, latency/loss.
- BGP policy/filtering and changes to advertised prefixes where observable.

**A BGP session being `Established` does not prove traffic is routed properly to every application.** A prefix might not be imported, the next hop may be unreachable, a prefix may be leaked, or a firewall may be blocking it. Verify routes/paths alongside synthetic service tests.

### 14.3. Load Balancers and Proxies

Load balancer monitoring requires:

- Healthy/unhealthy upstream endpoints.
- Queued/active connections, retries, backend selection.
- TLS handshake successes/failures.
- HTTP 502/503/504 and backend error rates.
- Latency split between **client → gateway** and **gateway → backend**.
- Policy/WAF decisions and certificate expiry.

An HTTP `503` at a load balancer may be due to **zero healthy backends**; it is not necessarily an Internet path issue. Check backend health and Service/EndpointSlice evidence.

### 14.4. DNS, DHCP, and IP Address Management

Objectives:

- DNS response success/latency, SERVFAIL/NXDOMAIN by domain and source.
- Recursive resolver health, upstream dependencies, DNSSEC validation status where available.
- DHCP lease allocation success/failure, exhausted address pools.
- Duplicate IPs, ARP/ND anomalies, IP conflicts, and address churn.
- Resolver policy changes and unusual query destinations.

**NXDOMAIN is not inherently an error or an attack**: an application may query a nonexistent name due to misconfiguration, search suffixes, or legitimate probing. Evaluate frequency/baseline, source, and critical services.

### 14.5. Network Access Control and Wi-Fi

Wi-Fi monitoring needs to look beyond "the AP is still online":

- Client association/authentication failures, RADIUS/802.1X/EAP outcomes.
- Signal strength (RSSI), SNR, airtime utilization, channel interference.
- Retransmission rate, roaming/handoff time, and client disconnects.
- DHCP/DNS from the client after association.
- SSID/VLAN segmentation, guest isolation, and rogue AP alerts per system.

Good RSSI when a client cannot obtain a DHCP lease will make users feel "Wi-Fi isn't working." Monitoring must connect **radio → 802.1X → DHCP → DNS → application**.

### 14.6. Firewall, IDS/IPS, and WAF

Observe:

- Allow/deny by policy, source/destination/workload.
- Session table/NAT capacity, packet drops, CPU, and failover.
- IPS signature/anomaly alerts, false positives, rule tuning.
- WAF rule triggers, block/challenge rates, backend impact.
- Rule changes, policy disable/override, certificates, and logging gaps.

**A high volume of firewall denies does not mean the system is compromised.** It may be Internet scanners, malformed retries, or legitimate traffic blocked due to a change; distinguish by path, source identity, asset criticality, and application-layer evidence.

## 15. Hybrid, Cloud, and Kubernetes: Monitoring in Distributed Environments

### 15.1. The Data Plane Is More Distributed

A request may traverse:

```text
Branch Wi-Fi
   → SD-WAN / VPN
   → Cloud gateway / transit hub
   → Cloud firewall / load balancer
   → Kubernetes Service VIP / CNI
   → Service mesh proxy
   → Application / managed database
```

Each hop has a different owner, technology, and telemetry source. To locate an end-to-end fault, you need a **service dependency topology map**, not just a physical network diagram.

### 15.2. Cloud Networking

In AWS/Azure/GCP or equivalent platforms, sources typically include:

- VPC/VNet flow logs according to provider capabilities and scope.
- Cloud firewall/SG/NSG policy configs + events.
- Transit/peering/VPN route and connection health.
- Managed Load Balancer metrics/logs.
- IAM/control-plane audit logs for network changes.
- Private endpoint/managed database connection metrics.
- Synthetic probes across multiple regions and network paths.

Do not assume cloud flow log products share **the same fields, sampling, aggregation, delivery latency, or meaning of `ACCEPT/REJECT`**. Read provider semantics and cross-check with packet/connection tests when needed.

### 15.3. Kubernetes Monitoring

For Kubernetes:

```text
Kubernetes API:
  Pod/Node/Deployment/Service/EndpointSlice state

CNI:
  Pod-to-Pod flow metadata and NetworkPolicy verdict (if supported)

Node:
  Interface, route, conntrack, CPU, packet drop counters

Service mesh/ingress:
  mTLS/authz decisions, HTTP/gRPC requests, upstream metrics

Application:
  Business SLI, traces, logs, IAM/DB errors
```

**Pod IPs change frequently.** When tracing a flow from 08:05, map IP → Pod UID **at 08:05**, not whichever Pod currently uses that address. Service VIPs and NAT can also cause an observer to see the node IP instead of the Pod IP.

### 15.4. Is NetworkPolicy Actually Blocking?

A `default-deny-all` policy existing in the Kubernetes API only states that the object was stored. If the CNI does not enforce it or another policy broadly allows traffic, an unauthorized source can still connect.

Monitoring objectives here:

1. **Coverage:** which CNI nodes/endpoints have policy enforcement active?
2. **Intended ALLOW:** does frontend → orders work?
3. **Intended DENY:** is frontend → database blocked **at the policy**?
4. **Bypass:** are direct Pod IPs/hostNetwork/NodePort/IPv6/public routes unexpectedly open?
5. **Availability:** are DNS, metrics, ingress, and mTLS affected when tightening policies?

Do not conclude a policy is working just because a negative `curl` times out; the target may not be listening or DNS may be wrong. Require a **positive control and CNI verdict** when supported.

### 15.5. Service Mesh and Identity

A service mesh can emit:

- Source/destination service/namespace.
- mTLS peer principal/trust domain.
- HTTP status, latency, retries, and request routing.
- AuthorizationPolicy decisions.
- Certificate expiration and issuance/rotation issues.

However, it only sees flows **passing through the mesh-managed datapath**. A Pod without a sidecar/waypoint or a direct host/NodePort path may not appear in L7 mesh logs. Combine CNI/host/cloud logs and verify coverage.

### 15.6. Managed Services and Responsibility Boundaries

With a managed database or SaaS API, operations may not have packet captures inside the provider. Use:

- Client-side connection/DNS/TLS metrics.
- Managed service status, connection error logs, and service metrics.
- Cloud network flow/endpoint logs when available.
- Synthetic transactions and app traces.
- Provider incident status and support evidence if needed.

Do not conclude **the provider is at fault** from a single timeout before ruling out routes, SG/NSG, DNS, and client configuration.

## 16. From Metrics to Alerts: Thresholds, Baselines, and Prioritization

### 16.1. A Good Alert Requires Clear Actionability

A rule needs more than a threshold:

```text
What:            symptom / SLI / policy condition
Who:             affected service / owner / on-call
Where:           site, region, namespace, network path
Severity:        user impact or security risk
Since:           timestamp and duration window
Evidence:        relevant metrics/log links and change events
Runbook:         first checks and safe remediation
Escalation:      when/who if unresolved
Recovery:        when to close and what to re-test
```

If an alert only says `interface utilization 80%`, on-call does not know what to do. A better alert is "primary + backup WAN no longer have enough failover capacity for checkout SLO."

### 16.2. Static Thresholds vs. Dynamic Baselines

| Approach | When to Use | Risk |
|---|---|---|
| Static threshold | Clear technical limits: interface down, cert nearing expiry | Poor fit for traffic seasonality |
| Time-of-day/week baseline | Traffic with seasonal/periodic patterns | Baseline can learn malicious behavior |
| Rate-of-change | Sudden spike/drop over a few minutes | Deploys/backups can cause false positives |
| SLO/error budget | Tied directly to user impact | Requires accurate SLI/denominator |
| Correlated signals | E.g., loss + errors + user latency | Complex; requires time/identity alignment |

For security, a single connection to a highly sensitive admin endpoint may warrant an alert even without crossing a statistical threshold. Conversely, many denied port scans from the Internet do not necessarily need to wake on-call every time.

### 16.3. Multi-Window Thresholds

A common design uses:

- **Fast burn:** severe degradation over a short window.
- **Slow burn:** small errors persisting over time.
- **Capacity trend:** forecasting future threshold breach.
- **Sudden anomaly:** route/policy change or sudden traffic surge.

Windows must match SLOs, business impact, and response speed. Do not use a fixed 5-minute window for every alert.

### 16.4. Avoiding Alert Fatigue

Common noise sources:

- One router going down generates 200 interface/device alerts.
- A backup link fails without user impact, yet pages the whole company.
- DNS NXDOMAIN increases due to benign search suffix behavior.
- Firewall denies from Internet scanners trigger individual pages.
- Temporary exporter data loss causes thresholds to evaluate incorrectly.
- Teams run maintenance without change context.

Reduce noise using **deduplication, dependency-aware grouping, severity routing, maintenance windows, hysteresis, suitable `for` durations, and incident ownership**. However, do not suppress critical security alerts solely because they occur during a maintenance window; require approval and audit rules.

### 16.5. Impact-Based Severity Classification

Example:

| Scenario | Suggested Severity | Why |
|---|---|---|
| Checkout unreachable in most regions | Critical | User-facing business function down |
| Primary WAN lost but backup stable | Warning/High depending on headroom | Loss of redundancy, not necessarily an outage |
| Database management port exposed to Internet | Critical security | Exposed high-value control surface |
| An unused interface has errors | Low | No service impact |
| Security flow telemetry lost in production | High | Loss of detection and investigation capability |
| TLS certificate due to expire in 14 days | Warning/Planning | Time remaining to remediate before impact |

This is **illustrative**, not a universal severity scale. Use the organization's impact, urgency, exposure, SLO, and risk model.

### 16.6. Alerts Must Self-Verify on Recovery

Recovery is not merely a metric dropping below threshold. Verify:

1. User-facing SLIs/transactions are working.
2. Critical links/routes/peers have stabilized.
3. Failover/headroom still meets expectations.
4. Logs/metrics have returned; the dashboard is not green due to missing data.
5. Security negative tests were not opened up during remediation.

### 16.7. A Contextual Alert Example

```yaml
# HYPOTHETICAL PSEUDOCODE, not a valid Alertmanager/Prometheus schema.
alert_name: checkout_connectivity_degraded
service: checkout
condition:
  synthetic_success_ratio_below: 0.98
  window: 5m
  minimum_samples: 20
correlation:
  - dns_resolution_latency
  - ingress_5xx_rate
  - upstream_connect_failures
  - vpn_and_bgp_health
notify: oncall-checkout
runbook: "Identify first failed layer and compare last network change"
```

Do not use pseudocode to create real alerts without translating it to your actual tool/schema and testing it with data. `minimum_samples` matters because a 50% rate from 2 requests has very different operational confidence than 50% from 10,000 requests.

## 17. Designing Dashboards for Decision-Makers

### 17.1. Dashboard Tiers

| Audience | Question | Useful Widgets/Metrics |
|---|---|---|
| Business/SRE | Is the user's service healthy? | Success rate, p95/p99, regional synthetic SLO |
| Network team | Which path/link/routing is failing? | Interface drops, BGP/VPN, path tests, queue utilization |
| Security/SOC | Is there policy-violating behavior? | Unexpected egress, deny anomalies, IAM/policy changes |
| Platform/Kubernetes | Are node/CNI/service networking healthy? | CNI health, EndpointSlices, DNS, pod flows |
| Capacity planners | When will headroom or N-1 be exceeded? | Peaks, percentiles, growth, sessions, forecast |
| Incident commander | Who is impacted, when, what changed? | Incident timeline, affected services, status/owner |

### 17.2. Avoiding "Many Charts, Few Answers" Dashboards

A dashboard containing only:

```text
Router CPU | Link Mbps | Ping RTT | Generic error count
```

does not reveal **where checkout is failing**. Add:

```text
Checkout success + regional probes
DNS resolution success/latency
Ingress gateway 5xx / backend healthy endpoints
Orders API upstream connect/TLS errors
Payment partner connection success
Network drop/policy verdict on affected path
Recent route/SG/NetworkPolicy changes
```

If multiple sources require separate dashboards, link them by **service identity, time range, and incident ID**.

### 17.3. Should "Golden Signals" Be Applied Literally?

The four commonly cited signals are **latency, traffic, errors, saturation**. They are a good starting point for services, but network security also needs:

- Policy allow/deny and forbidden-path tests.
- Route/peer changes and exposure.
- Identity/TLS/mTLS failures.
- Flow export and sensor coverage.
- Unexpected east–west destinations.
- Incident evidence completeness.

**Do not treat the four golden signals as a complete security checklist.**

### 17.4. Topology and Service Dependency Graph

An effective map should distinguish:

- **Physical topology:** ports, optics, switches, WAN links, data centers.
- **Logical network topology:** subnets, VLANs, VRFs, VPCs/VNets, routes, VPNs, SGs.
- **Service topology:** frontend → API → DB/partner identity.
- **Policy topology:** where traffic passes through firewalls/NetworkPolicies/mesh/gateways.

With physical topology alone, you cannot see an HTTP request stuck at JWT authentication. With a service map alone, you cannot see a saturated WAN link. Combine them according to investigative needs.

## 18. Twelve Scenarios Showing Different Monitoring Objectives Need Different Data

### Scenario A — Ping Succeeds but Website Is Unreachable

**Context:** NOC sees 10 ms ICMP RTT and zero switch/router interface errors; users report HTTPS timeouts.

**Hypotheses:** DNS failure, TCP/443 blocked, expired TLS certificate, ingress gateway has no healthy endpoints, or backend overloaded. ICMP path may also differ from HTTPS path.

**Sources to inspect:** Domain DNS probes; TCP connect success; TLS validation; gateway response codes; backend health; route/firewall/NAT logs.

**Objective:** Detect **service availability**, not just device availability. Fix the root cause at the first failing step rather than upgrading links without bottleneck evidence.

### Scenario B — Video Call Stutters Despite Low Average Bandwidth

**Context:** Average WAN utilization is 35%, yet calls experience audio jitter and frozen video.

**Hypotheses:** Jitter, packet loss, microbursts, Wi-Fi contention, roaming, or QoS mismatch; could also be an app/video codec bug.

**Sources to inspect:** RTP/RTCP/app QoE metrics if available, queue drops, wireless retries/RSSI/SNR, probe jitter/loss by vantage, interface bursts.

**Objective:** Measure **performance according to application needs**. Do not treat 35% bandwidth as proof of a healthy link.

### Scenario C — BGP Established Yet a Service Loses Connectivity

**Context:** VPN and BGP neighbors report healthy, but a branch office cannot reach an internal API.

**Hypotheses:** A prefix was filtered/withdrawn, wrong next hop, asymmetric route, firewall block, or DNS pointing to the wrong VPC.

**Sources to inspect:** Routing tables/effective routes, advertised/received prefixes, BGP changes, per-destination synthetic TCP/TLS tests, firewall denies.

**Objective:** Monitor **actual path availability**, not just control-plane state.

### Scenario D — DNS Query Timeouts After Enabling Default-Deny

**Context:** A Kubernetes namespace receives a default-deny egress policy, and applications start hitting `lookup timeout`.

**Hypotheses:** Missing allow for UDP/TCP 53, resolver is NodeLocal DNSCache instead of CoreDNS Pod, or CNI handles the assumed DNS path differently.

**Sources to inspect:** Source Pod `/etc/resolv.conf`, resolver IP, DNS query logs, CNI flow verdicts, NetworkPolicy changes, Service endpoints.

**Objective:** Monitoring supports **change validation** and lowers MTTR. Do not remove all deny rules when only the approved resolver needs to be permitted.

### Scenario E — Firewall Logs Full of "DENY" Yet Checkout Is Healthy

**Context:** Blocked flows toward the database spike sharply; checkout 5xx does not rise.

**Hypotheses:** Scheduled negative security tests, a misbehaving workload in a retry loop, or genuine scanning/lateral movement.

**Sources to inspect:** Source Pod UID/process, expected test schedule, destination DB identity, flow verdict, EDR/runtime events, and application logs.

**Objective:** Distinguish **security control success** from threats or availability incidents; do not page every on-call engineer solely because deny counts increased.

### Scenario F — One Cluster Node Has No Flow Logs

**Context:** Dashboard flow counts drop after node autoscale; user-facing metrics remain healthy.

**Hypotheses:** CNI/flow exporter not yet enrolled, missing permissions, agent crash, or full log pipeline queue.

**Sources to inspect:** Node inventory, DaemonSet/CNI endpoint coverage, exporter health, collector ingestion counts, queue/drop metrics.

**Objective:** Monitor **the monitoring system itself**. Do not treat a drop in flow count as attack traffic disappearing.

### Scenario G — API Is Slow While Network RTT Is Normal

**Context:** Synthetic TCP RTT is 8 ms, while HTTP p99 reaches 2 seconds.

**Hypotheses:** Slow DB query, thread pool/connection pool exhaustion, upstream retries, JWT issuer call, GC/CPU, or server queue.

**Sources to inspect:** Request traces, HTTP latency histograms, DB metrics, proxy upstream timing, runtime logs, and network loss.

**Objective:** Network monitoring must help **reasonably rule out network faults**, rather than blaming every slowdown on packet loss.

### Scenario H — A Wi-Fi Client Has Strong Signal but Cannot Access the Network

**Context:** The AP shows good RSSI, yet several devices have no Internet access.

**Hypotheses:** 802.1X/EAP authentication failure, RADIUS reject, DHCP exhaustion, captive portal, DNS, or VLAN ACL.

**Sources to inspect:** AP association states, RADIUS logs, DHCP pool/lease events, gateway route/DNS tests from the client VLAN.

**Objective:** Track **end-to-end access experience**, not just radio signal strength.

### Scenario I — Firewall NAT Sessions Exhausted Before Interface Saturates

**Context:** Throughput is ~40% of nominal capacity, yet users begin failing TCP connection setup.

**Hypotheses:** Conntrack/session limit, port exhaustion, excessive short-lived requests, DDoS, or leaked connections.

**Sources to inspect:** Active sessions, session setup rate, NAT pool metrics, drop reasons, TCP SYN failures, source patterns.

**Objective:** Capacity monitoring must cover **stateful resources**, not just Mbps.

### Scenario J — SG Change Exposes Database to Another Environment

**Context:** A Terraform change opens inbound TCP/5432 to a broad CIDR. Application health does not change.

**Risk:** The system remains available, yet **security posture degrades**.

**Sources to inspect:** Cloud IAM/config audit, effective SG/NSG rules, Dev → Prod DB flow tests, and DB authorization logs.

**Objective:** Detect **unintended reachability** and verify policies with negative tests instead of waiting for an application failure to alert.

### Scenario K — Users in One Region Fail While Internal Synthetic Probe Is Green

**Context:** Office and internal probes are normal, while users on a particular ISP/region hit HTTPS handshake timeouts.

**Hypotheses:** CDN/edge route, DNS resolver differences, peering issue, Internet path packet loss, or certificate chain from a specific edge node.

**Sources to inspect:** Synthetic probes from different regions/ISPs, DNS answers, TLS certificates, CDN access logs, external BGP/route state where observable.

**Objective:** Availability monitoring must place vantage points corresponding to **who actually uses the service**.

### Scenario L — Many Requests Return 403 After Gateway Migration While Network Is Reachable

**Context:** TCP/TLS and mesh mTLS succeed; clients receive HTTP 403 when calling the API.

**Hypotheses:** Wrong JWT audience/scope, overly strict AuthorizationPolicy, source principal shifted to gateway, or app rightly rejecting unauthorized users.

**Sources to inspect:** Gateway/proxy authorization decisions, peer principal, **verified** JWT verification outcome, request path/method, application audit.

**Objective:** Separate **network connectivity** from authentication/authorization; do not disable TLS or firewalls to fix authorization errors.

### 18.13. Mapping Scenarios to Questions

| Scenario | Primary Objective | Priority Signals |
|---|---|---|
| A, K | Service availability / regional coverage | Multi-vantage DNS/TCP/TLS/HTTP probes |
| B, G | Quality of experience | Jitter/loss, app latency histograms, traces |
| C, D | Path/change validation | BGP/route/policy changes + targeted probes |
| E, J, L | Security and authorization | Flow verdicts, IAM/config audit, auth logs |
| F | Telemetry reliability | Exporter/collector health, missing targets |
| H | User access experience | Wi-Fi/RADIUS/DHCP/DNS chain |
| I | Capacity planning | NAT sessions, connection setup, drop reasons |

**Key takeaway:** The "monitoring objective" determines **measurement methods and context**, not merely which device has an exporter installed.

## 19. Lab: Designing Service Monitoring and Verifying Incident Detection

### 19.1. Practical Objectives

The lab illustrates a system with a test client, lab DNS resolver, lab HTTP API, simulated gateway/firewall, and a log/metric collection system. An authorized sandbox environment may be used without creating a public service.

Upon completion, the learner should produce:

- A list of **business/network/security questions** to answer.
- For each question: **SLI/metric, source, vantage point, and expected healthy behavior**.
- A test report covering **ALLOW and DENY**, plus a negative control for sensor data loss.
- A dashboard/runbook describing recovery capability.

### 19.2. Model

```text
            [Client lab]
                |
             [DNS]
                |
       [Policy-aware Gateway]
                |
            [Orders API]
                |
         [Mock Database]

Monitoring:
  synthetic DNS/TCP/TLS/HTTP probes
  gateway allow/deny logs
  interface/flow telemetry if available
  application latency and error counters
  telemetry collector health
```

The **Mock database** only needs to be a test listener in an isolated lab. Do not use production databases, payment services, or production bearer credentials.

### 19.3. SLI Definition Table

| ID | Question | Measurement | Illustrative Threshold/Scope |
|---|---|---|---|
| AV-01 | Is the API callable? | `GET /ready` from lab client | >=99% synthetic success in lab window |
| AV-02 | Does DNS still resolve? | Query API hostname at approved resolver | Response success per test records |
| AV-03 | Is TLS identity valid? | Verified HTTPS handshake | Valid cert/hostname/trust chain |
| PF-01 | Is the API fast? | Request latency histogram | p95 <= 300 ms for lab baseline |
| PF-02 | Is the network path stable? | Latency/loss probe from lab client | Matches verified baseline |
| SEC-01 | Can unauthorized client reach DB? | Restricted TCP connection test | Expected DENY at enforcement |
| SEC-02 | Did gateway change policy? | Config/IAM audit log | Alert with owner/policy diff |
| TEL-01 | Is telemetry still working? | Exporter heartbeat + ingest freshness | No missing expected updates |

Thresholds like AV-01/p95 are **illustrative lab values**, not recommended standards for all applications. In practice, agree on SLI definitions, denominators, sampling intervals, and error budgets.

### 19.4. Non-Modifying Verification Commands

Run only in an authorized lab with real hostnames/IPs, never on unauthorized systems:

```bash
# 1. Identify current routes and DNS resolver.
ip -br address
ip route
cat /etc/resolv.conf

# 2. Query lab record; replace hostname with test environment's hostname.
dig orders.lab.example.test A +time=2 +tries=1

# 3. Measure basic HTTPS phases.
# Replace with real FQDN; TLS trust chain must be valid; do not use -k.
curl --max-time 8 --silent --show-error \
  --output /dev/null \
  --write-out 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} total=%{time_total} status=%{http_code}\n' \
  https://orders.lab.example.test/ready
```

`%{time_*}` variables in `curl` are **timestamps measured from request start**, not individual stage durations on their own. For example, to estimate TLS handshake interval, inspect the difference `time_appconnect - time_connect` in the context of a newly established request/connection and factors like proxies/QUIC; do not interpret them as absolute one-way latency.

`orders.lab.example.test` is an **example hostname**; this lesson does not create real DNS records/APIs. Without a lab, do not execute the command and conclude an unresolved name means "network down."

### 19.5. Flow Tests and Sensors

If the environment has real segmentation policies:

```text
Positive control:
  Authorized client → Orders API TCP/443: ALLOW
  API server listener healthy: YES

Negative test:
  Unauthorized client → Mock DB TCP/5432: DENY

Sensor control:
  A labeled, permitted test flow appears in expected flow logs
  Exporter status and collector freshness are healthy
```

If you **do not see the negative flow** at the collector, that is not automatically a PASS: packets could be blocked before the sensor, or the exporter could be dropping data. Proving DENY requires checking **enforcement events/flow verdicts** at the proper point and a **positive test** to the same destination/port from an authorized source.

### 19.6. 24-Case Test Matrix

| Code | Scenario | Expected Outcome or Evidence |
|---|---|---|
| **NM-01** | Valid API HTTPS request | Success, latency log, and request ID |
| **NM-02** | DNS lookup of approved name | Resolver response recorded |
| **NM-03** | DNS lookup of nonexistent name in lab zone | NXDOMAIN distinguished from timeout |
| **NM-04** | API test server shut down in lab | Availability alert, unready backend evidence |
| **NM-05** | TLS certificate mismatch on test endpoint | Handshake fails; verification not disabled |
| **NM-06** | Unlistened TCP port in lab | Refused/reset distinguished from policy drop |
| **NM-07** | Test authorized flow through gateway | ALLOW log and valid response |
| **NM-08** | Test forbidden flow to mock DB | DENY evidence and positive control |
| **NM-09** | Change policy to permit unauthorized flow in lab | Detection of unexpected ALLOW |
| **NM-10** | Controlled simulated packet loss/jitter | Quality SLI reflects degradation |
| **NM-11** | HTTP latency increase via app sleep in lab | App trace shows server delay, not blamed on link |
| **NM-12** | DNS resolver changes record/TTL in lab | Probe detects endpoint change as appropriate |
| **NM-13** | Interface octet counter reset on simulated device | Rate computation does not report negative traffic |
| **NM-14** | Exporter stops sending in lab | Monitoring reports missing telemetry, not healthy |
| **NM-15** | Simulated collector queue full | Drop/lag alert, not pretending all logs arrived |
| **NM-16** | Low-rate flow exporter sampling | Report notes limitation on short flows |
| **NM-17** | Long-running TCP connection in lab | Distinguish active/inactive flow export delays |
| **NM-18** | Pod IP reassigned after restart in lab | Historical UID/IP maps to exact event timestamp |
| **NM-19** | Route change in sandbox with approval | Route change appears in timeline; path tests reflect it |
| **NM-20** | Synthetic probes at two vantage points | Identify local vs. shared-path failure |
| **NM-21** | IPv4 works but IPv6 fails in dual-stack lab | Monitoring reports distinct coverage |
| **NM-22** | Wi-Fi test client 802.1X auth failure in lab | Distinguish radio from RADIUS/DHCP |
| **NM-23** | Security flow from unusual source (approved synthetic event) | Detection correlated with owner/context, no wrong auto-block |
| **NM-24** | Runbook incident drill, rollback, and recovery | SLO + policy DENY + telemetry all verified |

**NM-04, NM-09–NM-12, NM-14–NM-24** may require fault injection or special privileges. Execute only in an approved isolated lab; never cause real outages or capture real user traffic. If not feasible, record `NOT RUN`; never mark PASS by assumption.

### 19.7. Test Report Template

```text
Test ID: NM-08
Purpose: Confirm unauthorized client cannot reach mock DB
Environment: approved lab
Source identity: <verified-client-identity>
Destination: <approved-mock-db-ip>:5432

Expected:
  Unauthorized → Mock DB = DENY
  Authorized → Same Mock DB = ALLOW

Required evidence:
  [ ] Listener healthy at test time
  [ ] Source and destination verified
  [ ] Enforcement point and policy version
  [ ] Connection result + relevant policy verdict
  [ ] Flow exporter/collector healthy
  [ ] Timestamps and time synchronization

Result: PASS / FAIL / INCONCLUSIVE
Analyst/owner:
Observations:
Cleanup:
```

### 19.8. What Makes a Lab Summary Report Valuable

The report should answer:

1. Which monitoring objectives were measured?
2. Which legitimate flows were proven to work?
3. Which policy-violating flows were proven to be blocked?
4. Did any sensor/metric lack sufficient coverage or data freshness?
5. Which dashboards/alerts actually helped distinguish network faults from app/auth faults?
6. Where do thresholds, logs, identity enrichment, or runbooks need improvement?

The ultimate goal is not "having 24 tests," but **a repeatable chain of evidence** from hypothesis to decision and action.

## 20. Runbook: Responding When Network Monitoring Detects an Incident

### 20.1. Do Not Start by Changing Configuration

When an alert fires, a simple workflow can be:

1. **Verify the signal:** which metric/log triggered the alert? Is the data fresh and the collector healthy?
2. **Determine scope:** which services, user groups, locations, regions/AZs, sites, namespaces, and dependencies are affected?
3. **Assess severity:** availability/SLO, security exposure, sensitive data, and urgency.
4. **Build timeline:** when did errors start; were there deploy/route/policy/CA/JWKS/IAM changes?
5. **Locate first failing step:** DNS, route, TCP/TLS, gateway, application, DB, or auth.
6. **Verify hypothesis:** use synthetic probes, flow verdicts, logs, traces, and appropriate positive controls.
7. **Contain/restore:** smallest approved change, with rollback plan and evidence.
8. **Verify recovery:** user SLO + security negative tests + collector health.
9. **Postmortem:** root cause, missing signals, alert tuning, policy/design improvements.

For security events with suspected intrusion, evidence preservation and IR authority may take priority before changes that erase logs. For severe outages, runbook-guided service restoration may need to proceed in parallel with investigation.

### 20.2. Handling Flowchart

```mermaid
flowchart TD
    A["Network / service alert"] --> B{"Telemetry fresh, sensor healthy?"}
    B -- No --> C["Investigate monitoring pipeline + independent probes"]
    B -- Yes --> D["Assess user impact and security risk"]
    C --> D
    D --> E{"Expected / maintenance / test?"}
    E -- Yes --> F["Validate owner, scope, then tune alert with audit"]
    E -- No --> G["Locate first failing layer, correlate change"]
    G --> H{"Network, security policy, TLS, or app?"}
    H --> I["Collect evidence and use targeted runbook"]
    I --> J["Approved containment / recovery"]
    J --> K{"Positive + negative + telemetry tests pass?"}
    K -- No --> G
    K -- Yes --> L["Close incident, review detection gap"]
```

This is a general decision diagram. Some urgent events like an exposed public admin port may require **immediate** containment under approved authority and runbooks before full root cause is established.

### 20.3. Runbook A — Network Path Outage

```text
Signal:
  Synthetic DNS/TCP/HTTPS success declines
  Gateway 5xx increases

Check:
  1. Compare multi-vantage probes.
  2. DNS resolution and effective route per vantage.
  3. Firewall/CNI/LB policy and recent changes.
  4. Backend listeners and healthy endpoints.
  5. TLS and app authorization evidence.

Action:
  Correct only validated failing component.

Recovery:
  User transaction SLI recovers.
  Critical routes and backups healthy.
  Security DENY tests still pass.
```

### 20.4. Runbook B — Suspected Lateral Movement

```text
Signal:
  Web workload unexpectedly connects to many internal ports
  or attempts restricted DB/admin destinations.

Check:
  1. Source workload identity and event-time Pod/VM mapping.
  2. Process/runtime context; planned jobs/deploys.
  3. Destination classification and exact flow verdict.
  4. Identity/token/ServiceAccount privilege changes.
  5. Successful app/DB actions and possible exfil paths.

Containment:
  Restrict affected identity/flows under IR authority.
  Preserve evidence and rotate compromised credentials as needed.

Recovery:
  Forbidden connections fail at intended enforcement point.
  Legitimate critical flows still work.
  Logs and detections remain operational.
```

Do not automatically treat an anomaly as a severe incident without verification, but do not wait for full packet payloads either if evidence indicates clear exploitation risk. Security response must match risk, timing, and responder authority.

### 20.5. Runbook C — Telemetry Data Loss

```text
Signal:
  Expected exporters no longer report
  Freshness of flow data exceeds objective
  Collector queue drops increase

Check:
  1. Devices/pods still exist? Are source clocks correct?
  2. Exporter/service health and network path to collector.
  3. Credentials/TLS permissions and rotations.
  4. Backpressure, storage quota, ingest service saturation.
  5. Collector failover and buffer retention.

Action:
  Restore collection safely; do not mark zero events as healthy.

Recovery:
  Expected targets/fields return.
  Freshness and data quality pass verification.
  Gaps in security visibility are documented.
```

### 20.6. Runbook D — Alert Storm After Change

```text
Signal:
  Hundreds of interface, gateway or app alerts appear at once.

Check:
  1. Are these children of one shared dependency outage?
  2. Did collector fail, causing no-data alerts?
  3. Was there an approved change/deploy?
  4. Are critical business/security SLOs actually affected?

Action:
  Group correlated alerts; preserve high-confidence security signals.
  Use root-cause-oriented incident owner and actionable runbook.

Recovery:
  Root issue fixed and dependent alarms resolved.
  Alert grouping tuned without suppressing future real incidents.
```

### 20.7. Runbook E — Capacity Risk

```text
Signal:
  NAT sessions approach limit;
  or queue drops/latency grow at peak.

Check:
  Trend vs seasonality and known traffic changes.
  Throughput, pps, concurrent connections, TLS CPU.
  Failover/N-1 headroom and traffic asymmetry.

Action:
  Capacity remediation by owner: optimization, limit/retry tuning,
  scaling, routing or planned upgrade.

Recovery:
  Saturation and errors reduced, business SLI meets target,
  fallback capacity validated.
```

### 20.8. Security and Availability Incidents Can Conflict

For example, an egress firewall blocks a legitimate partner API due to a faulty policy while also blocking many unauthorized destinations. Opening **the entire Internet on TCP/443** might restore business traffic, but destroys segmentation.

The runbook should:

- Identify the exact approved partner endpoint and identity.
- Choose the minimal allow rule or monitored egress proxy.
- Record expiration/owner/audit for any exception.
- Re-run the **positive test** to the partner and **negative tests** to unauthorized destinations.
- Monitor user-facing SLIs and policy telemetry after the change.

### 20.9. Incident Note Template

```text
Incident ID:
Start time (event vs detection):
Affected users/services/regions:
Business SLI and security exposure:
Initial alert / data freshness:
First failing layer:
Evidence sources and limitations:
Relevant changes / policy versions:
Root-cause hypothesis and verification:
Containment / recovery action:
Positive recovery checks:
Negative policy regression checks:
Telemetry health after recovery:
Outstanding issues / owners / due dates:
```

Reporting "alerts have cleared" is insufficient if the cause was **the exporter stopping data delivery**, or the app resumed working because someone added an unapproved allow-all rule.

## 21. Data Quality, Telemetry Security, and Common Pitfalls

### 21.1. Monitoring Is Also a System That Must Be Protected

Collectors, dashboards, log stores, and alert rules can expose:

- Internal IPs, topology, security group/rule IDs.
- Usernames, service accounts, application paths.
- Personal data in request URLs or payloads.
- Indicators of asset locations/counts.
- Evidence related to incidents/credentials.

Requirements:

- Least-privilege RBAC/service accounts.
- TLS or equivalent transport protection.
- Secrets management for SNMPv3, exporter credentials, cloud IAM, collector tokens.
- Encryption at rest and log access auditing.
- Retention/data minimization, redaction, and deletion policies.
- Separation of access between aggregate dashboards and raw packet/security logs.

Do not store full traffic payloads just to draw bandwidth charts.

### 21.2. SNMP Security

For SNMP, use authentication and encryption where supported by the environment, typically **SNMPv3 authPriv** within a trusted management network. SNMPv1/v2c community strings do not provide the security of authenticated/encrypted credentials; never publish community strings or expose SNMP to the Internet.

Monitor:

- Who has permission to query/export?
- Collector ↔ device paths and management ACLs.
- Any device CPU/resource impact from polling?
- Any exporter/authentication failures and data loss?

### 21.3. Data Quality Is a Metric

| Aspect | Question to Track |
|---|---|
| **Completeness** | How many assets/interfaces/workloads have sensors? |
| **Freshness** | How long after real-time do events arrive? |
| **Accuracy** | Are units/timestamps/counters normalized properly? |
| **Coverage** | Does the sensor see the full path or only part of the traffic? |
| **Identity** | Are flows mapped to the right source workload at event time? |
| **Consistency** | Do systems use the same service/region labels? |
| **Integrity** | Can events be modified/deleted or lost in transit/storage? |
| **Privacy** | Is sensitive data collected beyond what is needed? |

A dashboard cannot be more trustworthy than the data sources and transformations that feed it.

### 21.4. Two Examples of Data Misinterpretation

**Example 1:** `0 denied flows` after a firewall change → "nobody is trying unauthorized access."

Wrong if the sensor is offline, export sampling is aggressive, or drops happen before the observation point.

**Example 2:** "Average ping RTT is 5 ms" → "website load time is 5 ms."

Wrong because DNS, TCP/TLS, HTTP, gateway, application, DB, and content size have not been accounted for.

### 21.5. Common Operational Mistakes

| Misconception | Reality |
|---|---|
| "Monitoring = ping" | Ping is just one L3/ICMP signal from one vantage point. |
| "Device is up so service is up" | Service may fail on DNS/TLS/backend/auth. |
| "No alerts = no incidents" | Sensor coverage/freshness and rule logic may be lacking. |
| "More metrics is always better" | Cardinality, cost, and noise can reduce reliability. |
| "Measuring bandwidth is enough for performance" | Must examine loss/jitter/latency/queue/pps/sessions. |
| "Average of instance p95s = fleet p95" | Percentiles cannot be arbitrarily added or averaged. |
| "NetFlow tells you the HTTP payload" | Flow metadata generally lacks application payload. |
| "No sample seen means no packet existed" | Sampling/collection gaps lose visibility. |
| "PCAP on one interface shows the whole network path" | Covers only a specific vantage point and encapsulation. |
| "Cloud ACCEPT means user is allowed by the app" | Network permission differs from IAM/app authorization. |
| "An HTTP 403 is always the firewall" | 403 is often L7 auth/policy; verify the component source. |
| "DNS NXDOMAIN is always an attack" | Many legitimate/misconfiguration causes exist. |
| "BGP Established means all routes are right" | Prefixes/next hops/filtering can still be wrong. |
| "Losing IPv4 means total service outage" | Dual-stack can behave differently by address family. |
| "Private subnets don't need egress monitoring" | NAT/proxies/private endpoints/IPv6 still create paths. |
| "Having a Kubernetes NetworkPolicy means it enforces" | CNI support and traffic paths must be verified. |
| "A timeout proves a security DENY" | Could be DNS/route/listener; requires a positive control. |
| "Losing an exporter just leaves an empty dashboard" | Also creates a blind spot for detection/incident evidence. |
| "Severity = highest counter value" | Must base on business/security impact and response urgency. |
| "Turn off logs to boost performance" | Can blind detection/investigation; use optimization/guardrails instead. |

### 21.6. Data Minimization and Forensic Readiness Do Not Conflict

Forensic readiness can be achieved with **right and sufficient metadata**: timestamps, workload identity, flow actions, service endpoints, policy/version, request IDs, and protected audits. Not every incident needs payload capture. When deep PCAP is needed, obtain approval, restrict target/time/snaplen, and protect chain of custody per process.

### 21.7. Do Not Auto-Remediate the Network on an Ambiguous Alert

Useful automation includes:

- Creating tickets with evidence/context.
- Running additional approved low-rate synthetic probes.
- Correlating change logs and topology.
- Suggesting tested rollbacks.

However, auto-blocking sources, flushing routes, restarting CNI, or opening firewalls based on an uncertain anomaly can cause outages or new vulnerabilities. Actions changing policies/routing/credentials must have **trusted data sources, scope, authorization, and rollback** commensurate with the risk.

## 22. Review Questions and Guided Answers

### Question 1. What is the core objective of network monitoring?

**Guidance:** Know whether services/networks are available, meeting quality targets, operating according to policy, exhibiting anomalous risk, and preserving sufficient evidence to detect, recover, plan, and improve—not just checking whether an IP answers ping.

### Question 2. How does telemetry differ from monitoring and observability?

**Guidance:** Telemetry is measured data; monitoring uses signals to track conditions of interest; observability enables inferring state and root causes from combined data, including issues without a dedicated pre-written alert.

### Question 3. Why can routers and switches all be up while an application is down?

**Guidance:** DNS, specific routes, firewalls, TLS certificates, load balancer upstreams, app/DB authorization, or backends can fail even when interfaces are up.

### Question 4. Why are synthetic probes needed at multiple vantage points?

**Guidance:** Because users traverse different Internet paths/ISPs/CDNs/regions/VPNs; an internal probe does not represent all paths.

### Question 5. Does a 99.9% availability SLI automatically equal 43.2 minutes of downtime in 30 days?

**Guidance:** Only equivalent if the SLO is defined on a time-based ratio over 30 days under matching assumptions. For request-based SLIs, the formula and denominator differ.

### Question 6. How do packet loss, RTT, and jitter differ?

**Guidance:** Loss is packets dropped/unanswered per the measurement; RTT is round-trip time; jitter reflects delay variation. Measurement methods and impact vary by application.

### Question 7. Does a 10 ms ping RTT prove an HTTPS request takes only 10 ms?

**Guidance:** No. HTTPS also includes DNS, TCP/TLS, proxies, backend processing, and response transmission; ping may also take a different path.

### Question 8. Why can 35% average utilization still cause slowness?

**Guidance:** Microbursts, queue drops, congestion, PPS/session limits, Wi-Fi retransmissions, or application issues can degrade experience.

### Question 9. Why is the average of two instances' p99 not the system-wide p99?

**Guidance:** Percentiles depend on the distribution of observations; combine compatible histograms/samples rather than averaging percentiles.

### Question 10. How should an SNMP interface counter be processed to compute bps?

**Guidance:** Take the octet delta over time and multiply by 8; handle counter resets/wraps, missing samples, and time intervals. Never use absolute octet values as throughput.

### Question 11. Do metrics, logs, and flows answer the same questions?

**Guidance:** Metrics excel at trends/SLOs; logs excel at events/decisions; flows show who connected to whom, volumes, and timing. Combine with traces/PCAP depending on the question.

### Question 12. How do NetFlow/IPFIX and packet capture differ?

**Guidance:** Flow records are generally metadata/counters/timestamps of grouped connections; PCAP contains packet bytes at the capture point. Flows do not provide full payload by default, and PCAP does not automatically decrypt TLS/QUIC.

### Question 13. Why does not seeing a flow in sampled sFlow fail to prove the flow didn't exist?

**Guidance:** Sampling can skip every packet of a short flow; exporters/collectors can also have gaps, and packet paths can bypass the sensor.

### Question 14. Will a PCAP on a VXLAN underlay definitely show Pod IPs?

**Guidance:** No. It may only show outer node IP/UDP tunnels; pick the right capture point and understand encapsulation/visibility.

### Question 15. Why is time synchronization needed across firewall, DNS, app, and CNI logs?

**Guidance:** To reconstruct causal/transition timelines and map IP/Pod UID at event time; clock skew or ingestion delay can lead to wrong conclusions.

### Question 16. Does "zero security alerts" suffice to prove no intrusion occurred?

**Guidance:** No. Sensors may be offline, policies may not cover the traffic, rules may miss the behavior, or collectors may drop data. Coverage/freshness monitoring is required.

### Question 17. Is a firewall logging 10,000 denied flows per minute always an incident?

**Guidance:** No. It could be Internet scans or negative tests. Assess source, destination, asset criticality, pattern, identity, and context.

### Question 18. Why must capacity monitoring measure NAT sessions and PPS in addition to Mbps?

**Guidance:** Stateful devices can exhaust session tables/ports or packet-processing CPU before link bandwidth fills.

### Question 19. Does a BGP peer in `Established` state guarantee API reachability?

**Guidance:** No. Prefix filtering, next hops, route specificity, firewalls, or DNS/apps can still fail; targeted path/service probes are needed.

### Question 20. When Wi-Fi RSSI is strong but a client cannot access the network, what should you check?

**Guidance:** RADIUS/802.1X, DHCP leases, VLAN segmentation, DNS, and gateway paths; signal strength alone is insufficient.

### Question 21. Are `RequestAuthentication`/mTLS or NetworkPolicy data the same as flow logs?

**Guidance:** No. CNI NetworkPolicy controls L3/L4; mesh mTLS authenticates peers and L7 authorization decides HTTP requests; flow logs generally do not know JWTs/users unless enriched.

### Question 22. Why should an HTTP 403 not be treated as a network timeout?

**Guidance:** 403 is an L7 response typically reflecting an authorization/policy decision; network transport reached the responding component. Identify which gateway/proxy/app generated the response.

### Question 23. What does it mean when a flow exporter drops offline and the dropped-connections chart falls to 0?

**Guidance:** It may indicate missing data rather than improved security; health/freshness alerts and independent probes are required.

### Question 24. Why can a post-NAT source IP be misleading during investigation?

**Guidance:** Many workloads share one NAT IP, and Pod IPs are reused. Identity/UID, NAT sessions, and timestamps must be mapped.

### Question 25. Can a 5-minute measurement window detect every microburst?

**Guidance:** No. Long windows can mask very short peaks; track queue drops and higher-frequency telemetry if genuinely needed and supported by the device.

### Question 26. When should packet capture be used instead of flow logs alone?

**Guidance:** When inspecting protocol handshakes/packet ordering/retransmissions/MTU at a specific measurement point; bound time/targets/metadata for privacy and overhead.

### Question 27. Which metrics help monitor the telemetry pipeline itself?

**Guidance:** Collector/exporter health, missing targets, queue depth, drops, ingest lag, freshness, clock skew, data quality, and storage quotas.

### Question 28. Why does a negative security test need a positive control?

**Guidance:** A connection timing out because the server is not listening does not prove a firewall deny. Confirm the destination works from an authorized source and inspect the policy verdict where available.

### Question 29. If a backup link goes down while traffic fails over cleanly, should an alert fire?

**Guidance:** Alerting on loss of redundancy/N-1 capacity may be warranted even without an outage; severity depends on headroom and business risk.

### Question 30. Besides flow logs, what is needed to identify whether a policy change caused an incident?

**Guidance:** Change/audit timeline, effective routes, policy versions, deployment metadata, service SLIs, and before/after traffic tests. Temporal correlation alone does not prove causation.

### Question 31. Why do TLS 1.3/QUIC make packet monitoring harder?

**Guidance:** Much handshake/application information is encrypted, especially QUIC over UDP; endpoint/proxy traces, connection metadata, and identity-aware telemetry are needed.

### Question 32. In capacity planning, what does N-1 headroom mean?

**Guidance:** The system retains sufficient capacity when losing one critical component under the defined failure scenario; this includes sessions, CPU, QoS, and business SLOs, not just nominal throughput.

### Question 33. Why shouldn't request ID be used as a Prometheus label for every request?

**Guidance:** High-cardinality series consume excessive resources and can degrade monitoring; put request IDs in logs/traces and use stable grouping labels for metrics.

### Question 34. To evaluate whether network monitoring is successful, what must be demonstrated?

**Guidance:** Signals align with business/security goals, have coverage/freshness, accurately detect/infer incidents, support recovery, capacity planning, and both ALLOW/DENY tests; alerts have owners/runbooks and feedback drives improvement.

## 23. Checklist for Building an Effective Network Monitoring Program

### 23.1. Objectives and Risk

- [ ] Every critical service has an owner, user journeys, and appropriate business SLOs.
- [ ] Availability, performance, security, incident response, capacity, and change-validation objectives are defined.
- [ ] SLIs and denominators are clear; it is known whether data is measured by time, requests, or connections.
- [ ] Device "up," path reachability, and actual business transaction success are distinguished.
- [ ] Asset inventory, data classification, and critical paths to monitor exist.
- [ ] Threat models cover lateral movement, unexpected egress, DNS abuse, public exposure, and credential misuse.
- [ ] Security monitoring evaluates **policy effectiveness**, not just IDS alert counts.

### 23.2. Coverage and Vantage Points

- [ ] Physical, logical network, and service dependency topologies exist with clear owners.
- [ ] Probes are placed from key Internet/ISP/branch/VPN/ZTNA/region/AZ/Kubernetes paths.
- [ ] North–south and east–west observation is designed, not just Internet gateways.
- [ ] Sensor placement relative to NAT, LB, CNI, tunnels/overlays, and service mesh is identified.
- [ ] Both IPv4 and IPv6 are monitored in dual-stack systems.
- [ ] DNS, TLS, TCP/UDP/QUIC, routing/BGP/VPN, Wi-Fi, and application layers have signals matching needs.
- [ ] Paths bypassing current sensors/proxies are known.
- [ ] Cloud managed services/private endpoints and external partner APIs have appropriate client/endpoint monitoring.

### 23.3. Telemetry and Data Quality

- [ ] Correct metrics, logs, flows, traces, packet captures, and synthetic probes are chosen per question.
- [ ] Interface counters are properly converted to rates, handling resets/wraps/missing samples.
- [ ] Histograms/percentiles are aggregated properly without arbitrarily averaging p95/p99.
- [ ] Sampling/flow export timeouts and packet drops are documented as coverage limitations.
- [ ] Exporter/collector health, scrape success, ingestion lag/freshness, and queue/drop alerts exist.
- [ ] Time is synchronized, storing both event time and ingestion time where needed.
- [ ] Pod UID/IP, node/VM/NAT binding history exists for accurate point-in-time correlation.
- [ ] Log normalization preserves source/destination identity, protocol/port, action, policy version, and error classification where supported.
- [ ] Data retention, downsampling, storage cost, and query performance are controlled.
- [ ] "No logs" is never assumed to mean "no traffic" when sensors may drop data.

### 23.4. Availability and Performance

- [ ] DNS lookup, TCP connection, TLS handshake, HTTP/gRPC, and business success are tracked along real user paths.
- [ ] Per-region/per-vantage availability and latency checks cover critical user groups.
- [ ] p50/p95/p99, timeouts, retries, queue drops, loss, and jitter are tracked as suited to the application.
- [ ] Throughput, link utilization, pps, concurrent sessions, NAT capacity, and TLS/IPsec CPU are tracked.
- [ ] Headroom is known under normal and failover/N-1 scenarios.
- [ ] BGP neighbors, prefixes/next hops, and actual service reachability are tracked, not just session state.
- [ ] Alerts exist for cert expiry, DNS resolver failures, and healthy backend endpoint counts.
- [ ] Capacity trends and forecasts state assumptions clearly without ignoring seasonality/microbursts.

### 23.5. Security, Segmentation, and Identity

- [ ] An approved flow matrix exists to distinguish unexpected east–west/egress from valid traffic.
- [ ] Firewall/CNI/NetworkPolicy/SG/WAF/IDS events are linked to service/workload identity where feasible.
- [ ] Positive traffic tests verify allowed flows and negative tests verify flows that must be blocked.
- [ ] Negative tests include positive controls and policy enforcement verdicts where supported.
- [ ] Alerts cover allow-all policy changes, exposed public origins, hostNetwork/NodePort, or anomalous routing/peering.
- [ ] mTLS peer identity and JWT/auth policy failures are tracked at the proper L7 point when using a service mesh.
- [ ] Post-NAT source IPs are not assumed to be full user/workload identities.
- [ ] IAM/RBAC permissions to modify network/policies are controlled and changes are audited.
- [ ] An IR process exists for credential compromise, lateral movement, and exfiltration over allowed flows.

### 23.6. Alerting and Operations

- [ ] Each critical alert has an owner, severity, impact, runbook, and escalation path.
- [ ] Alert rules distinguish user-impacting failures from degraded redundancy and expected denies.
- [ ] Static/dynamic thresholds, multi-window evaluation, and minimum sample sizes are configured appropriately.
- [ ] Related alarms are deduplicated/grouped to reduce noise without suppressing critical security signals.
- [ ] Maintenance/change context and authorized post-deploy validation are integrated.
- [ ] MTTD/MTTR measurement start points are defined and tracked across real incidents.
- [ ] Upon remediation completion, SLOs **and security negative regressions** are verified.
- [ ] Alternative/out-of-band telemetry paths exist during primary network/site outages.
- [ ] Collector/agent failure tests and blind-spot detection procedures exist.

### 23.7. Privacy and Security of the Monitoring System

- [ ] SNMPv3/authenticated+encrypted management transport is used where appropriate; SNMP access is restricted to management networks.
- [ ] Collector/exporter/API credentials are securely managed, rotated, and audited.
- [ ] Logs/traces do not contain raw bearer tokens, passwords, private keys, or unnecessary PII.
- [ ] PCAPs require approval and are bounded by time/target/snaplen and access control.
- [ ] Storage/transport protect data via appropriate encryption/RBAC/retention.
- [ ] Dashboards/log APIs are never left public or granted excessive access.
- [ ] Monitoring changes are versioned/reviewed; lost logs/exports are never treated as safe.

### 23.8. Quick Decision Table: What to Measure?

| Practical Question | Measure First | Supporting Evidence |
|---|---|---|
| "Is the website working?" | Multi-vantage HTTPS/business probes | DNS/TLS/LB/backend logs |
| "Why is the app slow?" | End-to-end p95/p99 and traces | RTT/loss/queue/DB/proxy metrics |
| "Wi-Fi shows connected but no network?" | Association + 802.1X + DHCP + DNS | Client-path probes and gateway logs |
| "Is the backup path still healthy?" | Route/peer state + failover SLI | N-1 capacity, synthetic traffic |
| "Is there lateral movement?" | Unexpected source→destination flows | Runtime, identity, policy verdict, app audit |
| "Was egress widened without authorization?" | Policy/config audit + negative tests | NAT/proxy/IPv6 path monitoring |
| "Is enabled default-deny taking effect?" | CNI policy state + denied test | Positive control and alternate path checks |
| "Did we lose telemetry?" | Collector/exporter freshness | Independent probes and expected target inventory |
| "When must we upgrade links/firewalls?" | Saturation trends, pps, session headroom | Peak/failover forecast, user SLI |
| "Has the incident fully recovered?" | Business SLO recovered | Security negative tests, monitoring health |

**Remember:** The goal of network monitoring is not to produce as many charts as possible. An effective program must **measure availability and quality from the user's perspective, detect security risks, support root-cause analysis, forecast capacity, and validate changes**. Data must have clear observation scope, sufficient freshness, accurate binding to identity and network paths, proper protection, and lead to action. Knowing **what must work, what must be blocked, who is responsible, and what evidence proves the outcome** turns network monitoring into the foundation of operations and secure network architecture.
