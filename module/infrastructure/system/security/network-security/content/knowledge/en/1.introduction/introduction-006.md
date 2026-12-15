# How Does Network Security Differ from Network Performance?

Within the same network system, **network security** answers the question *"Who can access, is the data protected, and can the system withstand attacks?"*. **Network performance** answers the question *"How fast, reliably, and efficiently is data transmitted?"*. The two disciplines are closely related, yet have different goals, metrics, and troubleshooting methods.

For example, an API responding in 20 ms that lets strangers read customer data has **good performance but poor security**. Conversely, an encrypted and properly authenticated VPN connection can be **secure yet slow** due to long detour paths or an overloaded VPN server. A well-operated system must achieve both goals.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the goals of network security and network performance through concrete scenarios.
- Properly interpret metrics such as latency, throughput, packet loss, block events, and exposure level.
- Explain how network segmentation, firewalls, VPNs, IDS/IPS, DNS, Wi-Fi, and cloud services affect both security and performance.
- Identify which data to collect when a system exhibits both slowness and security alerts.
- Propose ways to balance performance with security requirements without sacrificing essential defenses.

## 1. Two Different Optimization Questions

### 1.1. Network Security: Protecting Assets Against Threats

In computer networks, "assets" can be data, accounts, APIs, endpoints, servers, DNS services, or customer-serving capability. Network security uses multi-layered defenses to reduce the risk of unauthorized access, eavesdropping, data modification, and service disruption.

Three foundational properties are commonly called the **CIA triad**:

| Property | Meaning | Network Example |
|---|---|---|
| **Confidentiality** | Only authorized subjects can read the information. | HTTPS/TLS encryption, VPNs, WPA2/WPA3 Wi-Fi protection, restricting access between network segments. |
| **Integrity** | Detect or prevent unauthorized modification of information. | TLS record authentication; DNSSEC helps validate the integrity and origin of signed DNS data. |
| **Availability** | The service continues serving legitimate users during incidents or attacks. | DDoS mitigation, rate-limiting anomalous traffic, link and infrastructure redundancy. |

Beyond CIA, a secure network also requires **authentication** of device/user identities, **authorization** based on least privilege, configuration management, and **event logging** for detection and investigation.

Core questions:

- Which users or devices are permitted to connect to this service?
- Where could an attacker eavesdrop, spoof, bypass authorization, or cause disruption?
- If one host is compromised, can lateral spread to other network zones be contained?
- Are intrusion alerts detected, analyzed, and handled in time?

**Note:** No single metric proves a network is "100% secure." A low alert count may mean few attacks—or that monitoring is not observing the right places.

### 1.2. Network Performance: Quality of Data Transport

Network performance measures the speed and stability of data exchange between network points under specific traffic, device, and routing conditions.

| Metric | What It Measures | Proper Interpretation |
|---|---|---|
| **Latency** | Transmission or response time; typically measured in ms. | `ping` RTT differs from full end-to-end HTTP response time. |
| **Throughput** | Amount of data actually delivered successfully per second. | Not identical to **bandwidth**, which is the nominal capacity of a link. |
| **Packet loss** | Percentage of packets failing to reach the destination during measurement. | Can stem from congestion, link errors, blocking policies, or measurement limits. |
| **Jitter** | Variation in latency across packets. | Especially affects voice, video conferencing, and real-time gaming. |
| **Connection/setup time** | Time spent on DNS lookup, TCP setup, and TLS handshake. | Useful when delays occur at connection establishment while app processing stays fast. |
| **Tail latency (p95/p99)** | 95%/99% of measurements have latency not exceeding the reported threshold. | Reveals experience at the tail of the distribution; requires enough samples under consistent conditions. |

Core questions:

- Why does loading a page take so long?
- Is the link experiencing congestion or packet loss?
- Which network node, DNS resolver, firewall, proxy, or application is adding latency?
- Do speed and stability meet the Service Level Objective (SLO)?

### 1.3. Direct Comparison

| Perspective | Network Security | Network Performance |
|---|---|---|
| Primary goal | Prevent, detect, and respond to unauthorized access or malicious behavior. | Deliver fast, stable connectivity with efficient resource usage. |
| Focus areas | Identities, access permissions, data, attack surface, traffic flows. | Packets, links, queues, latency, bandwidth, and processing capacity. |
| Common risks | Eavesdropping, spoofing, lateral movement, service exploitation, DDoS. | Congestion, packet loss, suboptimal routing, overloaded devices, slow DNS or TLS setup. |
| Tools / controls | Segmentation, ACLs/firewalls, TLS/VPN, IDS/IPS, authentication, event monitoring. | Route optimization, load balancing, QoS, caching, capacity scaling, protocol tuning. |
| Evaluation evidence | Access control tests, alert analysis, configuration and exposure audits. | RTT, throughput, loss, jitter, DNS/TCP/TLS timings, p95/p99. |
| Undesired outcome | Unauthorized access or service brought down by an attack. | Legitimate users experience slowness, stutter, errors, or SLO breaches. |

**A critical intersection is availability.** Poor performance can render a service unusable even without an attack; meanwhile, a DDoS attack both undermines security availability and drives up latency while reducing legitimate throughput. Root causes must be investigated with evidence rather than guessed from a "slow network" symptom.

## 2. One Access Flow, Two Ways of Observing

Suppose an employee uses a browser to call an internal API over HTTPS:

```mermaid
flowchart LR
    C[Employee device] -->|1. Query domain name| D[DNS resolver]
    D -->|IP address| C
    C -->|2. HTTPS/TLS connection| G[Gateway / Firewall]
    G -->|3. Permitted flow| A[Internal API]
    G -.->|Allow/deny logs| M[Monitoring system]
    A -.->|Latency and errors| M
```

Viewed through a **security lens**, we ask whether DNS is trustworthy, whether the TLS certificate is validated, whether the user has permission to call the API, whether the firewall allows only necessary flows, and whether IDS/IPS detects suspicious behavior.

Viewed through a **performance lens**, we measure DNS resolution time, connection and TLS handshake time, gateway latency, API processing time, network path latency, and packet loss. A connection may be **permitted accurately by firewall policy** yet remain slow due to high CPU load. It can also be very fast while having overly broad allow rules.

Note: **TLS protects data in transit** and authenticates the server when certificates are properly checked; TLS by itself **does not determine** which user has permission to view a business record. Authorization must still happen at the appropriate layer.

## 3. How Do Security Controls Affect Performance?

A defense mechanism can add processing steps, overhead traffic, or an intermediary hop. Actual impact depends on configuration, hardware, deployment placement, and traffic type.

| Defense Layer | Security Contribution | Possible Performance Impact | How to Evaluate Properly |
|---|---|---|---|
| **Network segmentation, VLANs, ACLs, security groups** | Restricts paths and reachability; reduces lateral movement. | May add hops or inspection points; misconfigurations can cause timeouts. | Check permitted flow matrix, routing path, latency, and deny events. |
| **Firewalls** | Allows/blocks per policy; stateful firewalls track connection state. | Full connection tables, CPU overload, or poorly tuned rules/appliances cause bottlenecks. | Measure session count, drops, device resources, and latency before/after changes. |
| **TLS / HTTPS** | Encrypts and protects stream integrity; authenticates server via certificate. | TLS handshakes and encryption add cost, more noticeable on new connections or weak devices. | Measure TLS time separately, connection reuse rate, CPU, certificates, and handshake errors. |
| **VPN** | Protects traffic over the established tunnel, controls remote access. | Encapsulation/encryption overhead, MTU issues, detour routes, or overloaded VPN gateways. | Compare RTT, throughput, MTU, and gateway load in valid measurements. |
| **IDS / IPS** | IDS detects/alerts; inline IPS can block traffic. | IPS inspects payloads/metadata, potentially raising latency or false-blocking; passive IDS sits off-path. | Correlate alerts, false positives, drops, p95/p99, and resource usage. |
| **DNSSEC; DoT/DoH** | DNSSEC authenticates signed DNS data; DoT/DoH encrypts queries to the resolver. | Validation, encryption, or resolver choice can alter resolution times. | Measure DNS lookup time and verify the exact property requiring protection. |
| **Wi-Fi WPA2/WPA3** | Authenticates and encrypts wireless links per configured mode. | Performance also depends heavily on interference, weak signal, client density, and airtime. | Separate authentication issues from RSSI, retries, channel crowding, and signal quality. |
| **Cloud network controls** | Security groups, network ACLs, private subnets, private endpoints, and flow visibility shrink attack surface. | NATs, gateways, load balancers, zone placement, and routing can add cost or latency. | Inspect actual paths, cross-zone traffic, flow logs, errors, and p95/p99. |

Do not conclude "adding security always slows the network":

- Modern TLS often adds negligible overhead compared to application processing time, especially when connections are reused.
- Blocking a DDoS wave or rate-limiting abusive traffic can **improve performance for legitimate users**.
- An overloaded or misconfigured firewall or IPS can degrade performance even when no attack is occurring.
- Caching, QoS, and load balancing improve performance, yet **do not replace** authentication, authorization, or encryption.

Engineering decisions should weigh both **risk reduction** and **measured cost** to legitimate users.

## 4. Looking at Symptoms: Slowness Does Not Mean Under Attack

### Scenario A — Fast but Insecure

An internal API has a p95 of just 35 ms, yet an unauthorized user can call a data export endpoint because permission checks are missing. Every performance metric looks great, but **confidentiality** is broken. The primary fix is correcting authorization and testing unauthorized access; adding bandwidth solves nothing.

### Scenario B — Secure but Poor Experience

An employee connects over VPN with proper authentication, valid TLS, and accurate firewall rules. However, remote queries detour through an overloaded gateway, driving up RTT and p95. Operations must measure the path, gateway capacity, MTU, and resources, then adjust routing or scale infrastructure within policy. Do not disable encryption or skip authentication to "fix speed."

### Scenario C — DDoS Impacts Both

A public service receives an unusual request flood that exhausts connection resources; legitimate users hit timeouts. From a security view, this may be an **availability** attack; from a performance view, completed legitimate connections drop and tail latency climbs. Verify sources, traffic patterns, request validity, and the exhausted resource before applying rate limits, filters, or DDoS mitigation. Overly broad blocking can cause **false positives**, locking out real users too.

### Scenario D — Misconfiguration Mistaken for a Network Outage

After updating a firewall rule, one group of users can no longer reach the application. The app still responds quickly to permitted users, while the other group times out. This is first an **access policy or routing** issue—you cannot conclude the app server is slow solely from client timeouts. Check deny logs, routing paths, and configuration changes around the exact incident timestamp.

| Initial Observation | Possibilities to Check | Useful Evidence |
|---|---|---|
| RTT or packet loss rises across multiple destinations simultaneously | Congestion, routing fault, hardware/Wi-Fi issue; possibly attack traffic. | Utilization, retransmissions, interface errors, Wi-Fi retries, traffic over time. |
| HTTP is fast but unauthorized users can read data | Authentication/authorization or segmentation flaw. | Permission tests, access logs, network rules, and data flows. |
| Sudden slowness right after enabling inline IPS | IPS processing capacity, rules, false blocking, or traffic shift. | Before/after p95, CPU, sessions, alerts, drops, and valid traffic tests. |
| Delay before TCP connection starts | DNS resolution, routing path, network setup. | DNS lookup time, TCP connect time, resolution or routing errors. |
| Delay during TLS step or certificate errors | TLS handshake, certificate, version/cipher config, or device load. | TLS timing, certificate validation errors, endpoint config, and CPU. |
| Sharp spike in unusual requests alongside error rate | Bot traffic, DDoS, or legitimate campaign causing load burst. | Source distribution, request patterns, security logs, 429/5xx, connections, and capacity. |

## 5. Diagnostic Workflow Combining Security and Performance

**Step 1 — Define the target and success criteria.** Specify the flow under analysis (e.g., employee laptop → internal API), affected users, start time, error types, and goals such as p95 latency or success rate. Also define expected access rights and data sensitivity.

**Step 2 — Measure the request path.** Break down at minimum DNS lookup, TCP connect, TLS handshake, time to first byte (TTFB), and total time. Check RTT, packet loss, retransmissions, bandwidth utilization, and resource load at intermediate hops. Measure multiple times under consistent conditions; a single measurement is inconclusive.

**Step 3 — Correlate security signals.** Check firewall allow/deny logs, auth logs, connection counts, IDS/IPS alerts, rate-limit events, and changes to rules, endpoints, or routes. A policy-dropped packet may represent proper protection or a misconfiguration; check the sender and intended permissions.

**Step 4 — Separate root causes.** Place hypotheses side by side: congestion loss, overloaded IPS, broken DNS, deny policy, or malicious requests exhausting resources. Use timestamped evidence to rule out each hypothesis.

**Step 5 — Adjust carefully and re-measure.** Fix misconfigurations, tune rules, scale capacity, or optimize routing sensibly. For defenses capable of false blocking, test with valid traffic in an authorized environment and monitor both performance and security after changes.

### Measurement Example with `curl`

On a machine with `curl`, you can time each phase of an HTTPS request to **an endpoint you are authorized to test**:

```bash
curl -sS -o /dev/null \
  -w 'DNS=%{time_namelookup}s TCP=%{time_connect}s TLS=%{time_appconnect}s TTFB=%{time_starttransfer}s TOTAL=%{time_total}s HTTP=%{http_code}\n' \
  https://example.com/
```

In the output:

- `time_namelookup`: cumulative time until name resolution completes.
- `time_connect`: cumulative time until TCP connection setup completes.
- `time_appconnect`: cumulative time until the TLS handshake completes (for direct HTTPS connections).
- `time_starttransfer`: cumulative time until the first byte is received.
- `time_total`: total time for the request.

These values are **measured from the start of the request**, not independent intervals to add together. For example, to estimate the TLS handshake portion from appropriate timestamps, compute `time_appconnect - time_connect`; to estimate time after TLS until the first byte, compute `time_starttransfer - time_appconnect`. Results also depend on proxies, connection reuse, DNS caching, and client connection setup behavior.

**Timing measurements do not prove a connection is secure.** Separately verify HTTPS, certificate validation, configuration, and access policies; never pass certificate-bypass flags like `curl -k` to make tests "faster" or evade TLS errors.

### Tying Measurements to a Scenario

Suppose an API's p95 jumps from **120 ms to 260 ms** after an IPS configuration change (hypothetical numbers). The operations team can:

1. Compare p95, error rate, traffic volume, and block rate before/after the change during comparable hours and load.
2. Check which alerts correspond to valid flows, false-positive volume, and IPS appliance load.
3. Determine whether the cause is overloaded inline inspection, an over-blocking rule, or an independent traffic surge.
4. Tune rules or appliance capacity in a controlled test environment; re-verify both detection rate and p95 before rollout.

Merely because two events happen close in time does not prove the IPS caused the slowdown. Compare measurement conditions and other concurrent changes.

## 6. Threat Modeling and SLOs: Putting Both Goals into One Design

**Threat modeling** identifies assets to protect, potential attackers, entry points, trust boundaries, impacts, and mitigations. An **SLO (service level objective)** defines measurable availability and latency targets, such as request success rate and p95. The two practices complement each other.

Example: designing a payment API in the cloud.

| Design Question | Security Requirement | Performance / Operational Requirement |
|---|---|---|
| Who can access? | Only authenticated and authorized clients; database not publicly exposed. | Legitimate traffic is not false-blocked; request success rate meets target. |
| How is data transmitted? | HTTPS/TLS, certificate verification, restrict flows across appropriate segments. | Handshake and total latency stay within SLO bounds. |
| What happens under traffic spikes? | Risk-based rate limiting, abuse detection, DDoS protection. | Maintain service capacity for valid users under expected load. |
| How are anomalies detected? | Collect access logs, flow logs, alerts; govern log read permissions and retention. | Track p50/p95/p99, throughput, error rate, CPU, memory. |
| What if one network zone is compromised? | Segmentation, restricted privileges, and restricted inter-zone paths. | Ensure valid flows continue operating over redundant paths and components. |

An example of **hypothetical acceptance criteria**, which must be tailored to the real product:

- The application accepts only approved network flows; unauthorized flows are denied and logged appropriately.
- p95 latency for valid requests is below 200 ms under a defined load test.
- False-positive rejection rates for legitimate users are measured, analyzed, and kept below thresholds set by operations.
- Under controlled abnormal traffic testing, the system both protects resources and tracks impact on valid requests.

Never trade away core requirements like proper authentication or data protection for a few milliseconds. If a security layer pushes the system past its SLO, inspect its implementation, capacity, and placement while keeping the risk-reduction goal intact.

## 7. Common Misconceptions

**"The API uses HTTPS, so it is secure."** HTTPS protects the transport channel and authenticates the server when configured properly, yet does not replace authorization, input safety, key protection, or network configuration.

**"The firewall blocks bad packets, so every slow connection is caused by the firewall."** Measure appliance load, drops, session counts, and routing paths. DNS, Wi-Fi, backends, or transit links can all be the culprit.

**"IDS and IPS are the same."** IDS primarily observes and alerts; inline IPS has the ability to block. Consequently, their direct impact on live traffic differs.

**"A high-bandwidth network will have low latency."** Bandwidth describes transmission capacity; latency also depends on distance, queuing, routing, handshakes, and processing at each node.

**"DNSSEC encrypts DNS queries."** DNSSEC verifies the authenticity/integrity of signed DNS data; DoT and DoH encrypt queries on the transport path to their respective resolvers. They solve different properties.

**"Blocking more is always safer."** Over-blocking can destroy availability for legitimate users. Effective policies rely on risk, access requirements, and evidence, with false-positive tracking.

## 8. Self-Check

1. An API responds in 15 ms yet allows an unauthorized account to view other people's data. Is this a security or performance issue? Which property is affected?
2. After moving users onto a VPN, throughput drops noticeably. Name three things to measure before declaring a root cause.
3. An application is slow and shows numerous IPS alerts. Why are these two observations alone insufficient to conclude an attack is underway?
4. During a DDoS event, is availability a security goal or a performance goal? Explain why both teams must collaborate.
5. Why is `time_appconnect` in `curl` insufficient to conclude a connection has proper access authorization?

**Answer hints:** (1) Security: missing access control, affecting confidentiality; (2) RTT/routing path, VPN gateway load, MTU/packet loss, or encryption CPU utilization; (3) Must correlate traffic patterns, sources, rules, false positives, and appliance performance; (4) Both: defending against malicious actors while maintaining service quality for valid users; (5) TLS handshake timing does not verify API authorization logic.

## Conclusion

**Network security governs what is permitted on the network and resilience against threats. Network performance measures how fast and reliably those exchanges execute.** A sound network architecture manages segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, and cloud infrastructure alongside latency, throughput, packet loss, and availability. When incidents arise, measure each layer accurately and correlate security logs with performance metrics to pinpoint the real root cause.
