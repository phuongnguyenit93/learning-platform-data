# SYN flood

A **SYN flood** is a denial-of-service attack targeting the **TCP connection establishment process**. An attacker sends—or causes a system to receive—a large volume of connection initiation requests (**TCP SYN**), many of which never complete the handshake. Depending on configuration and the targeted point, this can fill incomplete-connection queues, exhaust state tracked by firewalls or load balancers, increase processing load, or congest network links. Consequently, legitimate users struggle to establish new sessions even when backend applications have not run out of CPU or memory.

**DDoS** (*Distributed Denial of Service*) refers to denial-of-service attacks originating from distributed sources. A SYN flood can come from a single source or many sources; only when distributed should it specifically be called a **DDoS SYN flood**. Within the **SECURITY_NETWORK_SECURITY** module, understanding SYN flood mechanics and mitigations informs firewall design, network segmentation, IDS/IPS, VPNs, DNS protection, wireless networks, cloud deployments, traffic monitoring, and resilient network architecture.

> This lesson focuses on **detection, mitigation, and defensive operations**. Examples use simulated metrics and logs; no instructions are provided for generating flood traffic against live systems.

## 1. Learning objectives

After this lesson, you can:

1. Accurately describe the TCP three-way handshake and where incomplete-connection states arise.
2. Explain why SYN floods affect backlogs, connection resources, and user availability.
3. Distinguish SYN floods from legitimate load spikes, service scans, network faults, and other DDoS types.
4. Recognize signals across TCP flags, SYN/ACK ratios, queues, retransmissions, firewalls/IPS, and system logs.
5. Compare SYN cookies, SYN proxies, rate limiting, source filtering, upstream protection, and host tuning.
6. Design defense-in-depth accounting for link load, appliance load, and service availability.
7. Build an incident response runbook and a non-disruptive testing plan for production safety.

## 2. TCP three-way handshake: essential foundations

TCP is a connection-oriented protocol. Before exchanging normal application data, two endpoints establish a session in **three steps**:

1. **SYN:** the client sends a connection initiation request to the server carrying initial TCP sequence parameters.
2. **SYN-ACK:** the server acknowledges the SYN and proposes its own server-side connection parameters.
3. **ACK:** the client acknowledges the server's response; the connection then transitions to an established state.

~~~mermaid
sequenceDiagram
    participant C as Legitimate Client
    participant S as TCP Server
    C->>S: SYN
    Note over S: Processes connection request
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: Connection established
    C->>S: Application data
~~~

In many TCP stacks, the server temporarily tracks incomplete requests while awaiting the final ACK. On Linux, connections waiting for handshake completion can appear in the **SYN-RECV** state. However, optimizations like SYN cookies or SYN proxies alter how much state is stored, so **you cannot deduce attack volume solely from one socket state count**.

### 2.1. Two queues that must not be conflated

In many TCP server implementations, two distinct queues exist:

- **Incomplete-request queue** (*SYN backlog*, request queue): holds state for connections still mid-handshake, managed by the TCP stack.
- **Completed-connection queue awaiting application pickup** (*accept queue*): holds connections that finished the handshake but have not yet been accepted by the application via `accept()`.

A classic SYN flood pressures the **incomplete** stage, yet a full accept queue, high CPU, file descriptor limits, firewall state tables, load balancers, or saturated bandwidth can also break connections. Never assume every "high SYN" event is simply a full SYN backlog.

### 2.2. TCP parameters and flags

| Component | Role |
| --- | --- |
| SYN | Requests sequence synchronization and connection setup |
| SYN-ACK | Initialization acknowledgment from the server |
| ACK | Acknowledges received TCP segments; the final ACK completes a standard handshake |
| SYN-RECV | State representing an incoming request awaiting completion on many stacks |
| ESTABLISHED | State indicating the TCP connection is established |
| Retransmission | Resending segments when expected acknowledgment does not arrive; rises on loss or server overload |
| Connection tracking | Flow-state table on firewalls/NATs, consuming resources independently of the TCP server |

**A TCP SYN is neither an HTTP request nor an application login.** Incomplete TCP connections generally never reach HTTP parsing. Consequently, an L7 WAF inspecting only HTTP requests is **not the primary line of defense** against a pure TCP-layer SYN flood.

## 3. How a SYN flood causes overload

A server or middlebox has a finite resource budget for handling TCP setup requests. When many SYNs arrive and a large share never complete the handshake, state entries, timers, SYN-ACK retransmissions, or ingress protections come under pressure. Once required resources run low, **new connections from legitimate users become slow, time out, or get rejected**.

~~~mermaid
flowchart TD
    A["High volume of TCP SYN requests"] --> B["Server / firewall / LB processes new connections"]
    B --> C{"Many incomplete sessions?"}
    C -->|Yes| D["Pressure on queues, state, CPU, or links"]
    C -->|No| E["Legitimate connections establish normally"]
    D --> F["SYN-ACK retransmissions / timeouts / drops increase"]
    F --> G["Legitimate users struggle to establish TCP"]
    D --> H["Enable/tune edge, upstream, or server defenses"]
    H --> I["Monitor success rate and side effects"]
~~~

Not every SYN consumes equal resources. Different stacks manage state, quotas, and timeouts differently; **SYN cookies** specifically reduce reliance on storing state for unverified connections. Actual impact also depends on ingress bandwidth, middlebox performance, and application load.

### 3.1. Distributed SYN floods and source IPs

In DDoS attacks, traffic arrives from many sources. Some attacks use spoofed source addresses (*source IP spoofing*); others use real devices completing or attempting connections. Therefore:

- A single source address is **insufficient grounds** to identify the orchestrator.
- Blocking individual IPs performs poorly when traffic spans thousands of IPs or shared networks.
- Per-IP limits can falsely block legitimate users sharing a NAT or proxy.
- Confirming a client can receive a SYN-ACK helps filter spoofed requests, yet does not prove client intent is benign.

### 3.2. Potential bottleneck points

| Point along the path | Resources under pressure | Observable signs |
| --- | --- | --- |
| Internet ingress link | Bandwidth, interface packet rate | Link utilization and packet drops rising |
| Router/firewall | CPU/ASIC, session tables, conntrack, queues | New flows/sec, state usage, drop counters |
| Load balancer / TCP proxy | New connection rates, state, CPU, and memory | Frontend TCP errors, latency, queues |
| TCP server | SYN backlog, handshake handling, retransmissions | SYN-RECV, syncookies, ListenDrops/overflows where exposed |
| Application | Accept queue or post-handshake processing capacity | TCP established yet application times out or slows down |

**If the ingress link saturates before packets reach the internal firewall**, tuning server parameters will not solve the outage. This is why DDoS architecture must include upstream providers and protections ahead of the bottleneck.

## 4. Distinguishing SYN floods from similar incidents

A SYN flood is a **transport/connection-state attack**. It differs from:

| Phenomenon | Nature | Difference from SYN flood |
| --- | --- | --- |
| HTTP request flood | Large volume of application requests reaching HTTP endpoints | Targets L7 processing capacity, not just TCP handshakes |
| UDP flood | Large volume of UDP datagrams | UDP has no TCP three-way handshake |
| Bandwidth saturation attack | Floods designed to fill link capacity | Can use any protocol; SYN floods may saturate links, though not necessarily |
| Port scanning | Probing multiple targets/ports to map services | Generates SYNs, but with distinct patterns, goals, and context |
| Legitimate traffic surge | Many real clients connecting during campaigns or peak hours | Most clients complete handshakes and issue valid app requests |
| Path/link faults | Packet loss, asymmetric routing, misconfigured firewalls | SYN-ACK or ACK packets may be lost without malicious actors |
| App-overloaded server/LB | TCP establishes cleanly, yet requests process slowly | Primary cause sits in DBs, thread pools, or business logic |

**A rising SYN chart alone never proves an attack.** The SOC must examine handshake completion ratios, source counts, destination spread, link health, change calendars, and application telemetry.

## 5. Key observable signals

To detect a SYN flood or handshake pressure, correlate:

- **SYN packets per second:** rate of SYN packets targeting a service.
- **New connection attempts/sec:** rate of connection initiation measured accurately at ingress.
- **Handshake completion ratio:** share of connections completing all three steps over a consistently defined window.
- **SYN-ACK retransmissions:** how often the server or middlebox resends replies.
- **SYN backlog / request queue:** utilization or queue-overflow events, where exposed by the stack.
- **TCP listen drops/overflows:** events tied to listener queue exhaustion, interpreted per OS semantics.
- **Firewall connection tracking:** state-table utilization, new flow rate, drops, and timeout breakdowns.
- **Real client connection health:** TCP connect success, TLS handshake success, HTTP availability, and external latency.
- **Infrastructure load:** CPU, memory, pps, bps, and NIC/router/LB/provider packet drops.

### 5.1. Caution regarding SYN/ACK ratios

Seeing more SYNs than ACKs is a useful clue, not conclusive proof of an attack. TCP performs retransmissions, ACKs may traverse an asymmetric return path, sensors may drop mirrored packets, or sensors may only observe one direction. Furthermore, when SYN cookies or SYN proxies operate, server state counts no longer reflect raw initial requests.

**Always clarify the vantage point:** Internet perimeter, behind the load balancer, or on the origin host? Traffic already vetted by a proxy shows very different characteristics than raw Internet traffic hitting a server directly.

### 5.2. Indicator matrix: never conclude from one metric

| Signal | Hypothesis to examine | Additional checks |
| --- | --- | --- |
| SYN/sec spikes while established/sec stays flat | Many requests failing to complete | SYN-ACK/ACK flows, link faults, link and LB load |
| SYN-ACK retransmissions rise | Server missing client ACKs | Packet loss, routing, timeouts, source traffic |
| Syncookies triggering frequently | Pressure on SYN handling or activation policy | Backlog/queue counters, load timing, kernel settings |
| SYN-RECV counts rise | Many connections waiting to finish on stateful stack | Age, sources, completion percentage; note syncookies |
| Connection tracking near exhaustion | Firewall/NAT holding excessive state | State types, timeouts, rules, device capacity |
| HTTP requests stay low while TCP connect timeouts jump | Issue likely sits below the application layer | Diagnose edge/L4 before tuning WAF rules |
| High bps without unusually high pps | Link congested by large packets or other traffic | Protocol breakdown and link utilization |

## 6. Multi-layered defense architecture

A TCP service defense model spans upstream, edge, TCP protection, and application safeguards:

~~~mermaid
flowchart LR
    U["Internet / users"] --> P["ISP / upstream DDoS mitigation"]
    P --> E["Edge router + firewall"]
    E --> S["SYN proxy or TCP protection where suited"]
    S --> L["Load balancer"]
    L --> A["Web / API servers"]
    A --> D[("Database")]
    P -. "Flow / attack telemetry" .-> M["SOC / observability"]
    E -. "Counters / deny logs" .-> M
    S -. "Handshake metrics" .-> M
    L -. "Availability / error logs" .-> M
    A -. "Application logs" .-> M
~~~

Not every architecture requires separate physical boxes for each stage. CDNs, cloud load balancers, or managed DDoS services often combine multiple roles. **The design goal is intercepting pressure ahead of the most easily exhausted resource** while keeping legitimate connections flowing.

### 6.1. Layer responsibilities

| Layer | Primary role | Limitations |
| --- | --- | --- |
| Upstream/ISP/scrubbing | Absorbs or filters traffic before it hits subscriber links | Depends on service tier, placement, routing, and activation |
| Edge routers and firewalls | Exposes only necessary services; enforces source/policy filters | Internal firewalls struggle once upstream links saturate |
| SYN cookies/SYN proxy | Offloads handshake state or validates handshake completion | Does not substitute for bandwidth or app-layer authorization |
| Load balancer | Distributes connections and manages backend load | Load balancers themselves have finite resource limits |
| IDS/IPS | Detects or blocks matching patterns and emits logs | Must sit inline at high capacity and be tuned against false positives |
| WAF | Controls HTTP risk once connections reach L7 parsing | Not the primary control for incomplete TCP SYN floods |
| Server & application | TCP tuning, timeouts, quotas, performance, app safeguards | Cannot unblock a saturated upstream link |

## 7. Core mitigation controls

### 7.1. SYN cookies

**SYN cookies** let a TCP server **avoid allocating state for uncompleted connections** by encoding essential parameters into the initial sequence number returned in the SYN-ACK and validating it if the final ACK arrives.

Conceptually:

1. Server receives SYN.
2. When triggered by policy or queue thresholds, the server generates a cookie-encoded SYN-ACK without storing per-SYN pending state normally.
3. If the client sends a valid final ACK, the server verifies the cookie and instantiates the connection.

**Strengths:** prevents state exhaustion from SYN-only traffic that never completes handshakes. **Limitations:** does not reduce total packets hitting the link and still consumes processing CPU; exact encoding, supported TCP options, and trigger thresholds vary by OS/stack. Never assume leaving SYN cookies on or enlarging backlogs solves every situation.

### 7.2. SYN proxy

A **SYN proxy** terminates initial client handshakes on an intermediate appliance. Only after the client demonstrates handshake completion per policy does the proxy establish or forward a connection to the backend server.

**Strengths:** shields backends from unverified connection attempts, especially alongside perimeter filtering. **Tradeoffs:** the proxy itself consumes resources and must handle state, throughput, failover, NAT, and protocol compatibility. Completing a TCP handshake does not prove a client is legitimate, and a SYN proxy never replaces L7 controls.

### 7.3. Rate limiting and connection limiting

Limits can target **SYN rate**, new session rate, concurrent sessions, or per-service/destination load depending on platform features. These are effective controls when grounded in accurate baselines.

**Never enforce one arbitrary threshold across all services.** False-positive triggers frequently include:

- Many users sharing a NAT, such as university dorms or mobile carrier gateways.
- Promotional surges creating legitimate bursts of logins/connections.
- Load balancer health checks and deployment waves.
- Packet loss on client or carrier links triggering SYN retransmissions.

Track handshake completion ratios and connection states, favor destination-focused policies, and evaluate real drop/challenge/proxy behavior. Source IP alone is a weak signal, not reliable identity proof.

### 7.4. Upstream protection and distributed routing

Once flood volume exceeds Internet link bandwidth, **inside-the-datacenter controls cannot clear an already saturated pipe**. Options include ISP/cloud DDoS protection, scrubbing centers, or distributed routing like Anycast where appropriate.

**Anycast** disperses traffic across multiple points of presence via network routing, yet does not distinguish good from bad requests on its own. It must pair with filtering, capacity planning, and traffic engineering.

Emergency blackholing or diversion may be used by carriers, yet **blackholing a target also drops legitimate users**. Invoke only per runbooks and operational agreements after weighing business risk.

### 7.5. Source address validation and anti-spoofing

Source validation practices like **source address validation / ingress filtering** curb IP source spoofing. Mechanisms such as uRPF work well in suitable topologies, provided asymmetric routing and valid exceptions are accounted for.

**The victim organization cannot eliminate spoofing across the Internet alone**; effectiveness depends on intermediate and originating networks enforcing source validation. It complements filtering, DDoS scrubbing, and connection authentication.

### 7.6. Tuning TCP backlogs and resources

Tuning backlogs, timeouts, and listener capacity provides **headroom** within host limits. However:

- Enlarging queues without curbing traffic pressure increases memory/state consumption.
- Optimal values vary across OSes, app listeners, load balancers, NICs, kernels, and traffic profiles.
- Backlog exhaustion may not be the only bottleneck.
- Always test changes, monitor counters, and prepare rollback steps.

**Never treat raising backlogs or enabling SYN cookies as a silver bullet** for DDoS capable of saturating uplinks, firewalls, or load balancers.

## 8. Vendor-neutral defensive policy template

The following YAML is a **conceptual policy specification**, not ready-to-load configuration for a router, firewall, Linux kernel, or cloud provider:

~~~yaml
synFloodDefense:
  service: customer-api
  owner: platform-and-security
  protectedEndpoint: public-tcp-service
  baseline:
    collect:
      - syn_packets_per_second
      - completed_tcp_handshakes_per_second
      - handshake_completion_ratio
      - tcp_retransmissions
      - syn_queue_pressure
      - firewall_connection_state_usage
      - client_connection_success_rate
    compareBy:
      - hour_of_day
      - service_release_or_campaign
  controls:
    upstreamMitigation:
      enabled: true
      trigger: validated-traffic-and-capacity-risk
    tcpProtection:
      synCookies: platform-reviewed
      synProxy: enable-only-if-tested
    connectionPolicy:
      action: adaptive-protection
      thresholds: based-on-baseline-and-capacity
      avoidBlindGlobalSourceIpBlocks: true
  operations:
    detectionModeBeforeBlock: true
    contact: on-call-security-and-network
    recordChangesAndRollback: true
    protectSensitiveLogFields: true
    verifyLegitimateClientSuccess: true
~~~

**`based-on-baseline-and-capacity`** means thresholds must come from real measurements and product documentation. Policy descriptions do not enforce themselves; translate them into tested platform configs while ensuring management interfaces remain tightly protected.

## 9. Detection on firewalls, IDS/IPS, and servers

### 9.1. On firewalls and network sensors

Collect traffic metrics by **destination and service**: SYN rate, new flow rate, rule drops, state-table utilization, ISP filtering telemetry, and IPS events. Any "SYN flood suspected" alert should cite exact metrics and observation points.

Sensors seeing only one direction of flow cannot accurately compute handshake completion ratios. Where NAT or load balancers rewrite sources/destinations, correlate matching logs to avoid double-counting or misattribution.

### 9.2. On TCP servers

On supporting operating systems, monitor counters covering:

- Sockets awaiting handshake completion and trends over time.
- Listen overflow/drop events tied to backlogs.
- SYN cookies sent/received/failed as defined by the implementation.
- TCP retransmissions, timeouts, and connection setup failures.
- CPU, IRQ load, memory, NIC drops, and listener health.

Exact counter names, update timing, and semantics vary across OSes. **Emitting SYN cookies does not automatically prove an attack**: legitimate bursts or under-sized backlogs can trigger them too.

### 9.3. On load balancers and applications

Track connection success rates, TLS setup times, and frontend/backend errors. When users cannot complete TCP handshakes, HTTP logs may **not climb noticeably** because requests never reach the application layer.

Probing service health from multiple external networks helps isolate local outages, single-ISP issues, and global incidents.

## 10. Simulated data: reading an incident timeline

Suppose a TCP service logs metrics at the same ingress point over one-minute windows. The figures below are **strictly synthetic for learning analysis**, not real system measurements or universal detection thresholds:

| Timestamp | New SYN/s (est.) | Completed handshakes/s | Completed / SYN (est.) | Legitimate client connect success |
| --- | ---: | ---: | ---: | ---: |
| 09:00 (normal) | 400 | 380 | 95% | 99.9% |
| 09:05 (higher load) | 620 | 570 | 91.9% | 99.7% |
| 09:10 (anomalous) | 5,000 | 420 | 8.4% | 73% |
| 09:15 (under-mitigated) | 7,200 | 390 | 5.4% | 48% |
| 09:20 (post simulated defense) | 4,800 | 410 | 8.5% | 96% |

**Interpretation:** from 09:10 onward, SYN arrivals jump sharply without a matching rise in completed handshakes, while legitimate connections fail heavily. This signals connection pressure or network impairment requiring investigation; **it does not yet pinpoint attack sources or exact mechanisms**.

At 09:20, the completion ratio measured against **total pre-filter SYNs** stays low, yet legitimate client connectivity rebounds. This happens when an intermediate filter drops unwanted SYNs before they reach the backend. Always clarify **pre- vs. post-filter measurement points**: never compare counters from different points directly or rely on raw ratios as the sole KPI.

### 10.1. Example summary log

~~~json
{
  "timestamp": "2026-11-28T09:15:00+07:00",
  "service": "customer-api",
  "measurement_point": "edge-ingress-before-filtering",
  "window_seconds": 60,
  "syn_attempts_per_second_estimate": 7200,
  "completed_handshakes_per_second_estimate": 390,
  "client_connect_success_percent": 48.0,
  "firewall_state_pressure": "elevated",
  "tcp_retransmission_trend": "increasing",
  "classification": "possible-syn-flood-or-network-impairment",
  "status": "investigating",
  "note": "Synthetic training data, not a real incident"
}
~~~

This sample log expresses measurements and an **investigative hypothesis**. Never label an event "confirmed attacker" or "blocked attack" without reconciling sources, observation points, defense impact, and service status.

## 11. SYN flood incident response procedure

An actionable runbook specifies owners, activation triggers, traffic diversion steps, success criteria, and return-to-normal paths.

### Phase 1 – Verification and impact assessment

1. Record timestamp, affected service, public endpoints, zones, IPs/VIPs, and impacted user regions.
2. Inspect firewall/IPS/ISP alerts alongside SYN rates, handshakes, retransmissions, link utilization, and API health.
3. Rule out recent deployments, network faults, DNS errors, or legitimate traffic surges.
4. Locate the primary bottleneck: link, firewall conntrack, LB, TCP server, or application.

### Phase 2 – Protecting ingress and services

1. If uplinks risk saturation, engage ISP/cloud DDoS protection upstream.
2. Enable or adjust SYN cookies, SYN proxy, or connection limits **using tested, supported configurations**.
3. Increase visibility into rule drops, queue status, legitimate connection errors, and protective appliance load.
4. Avoid changing too many policies at once; record timestamps, approvers, and rollback plans for each change.
5. If traffic must be diverted or heavily throttled, prioritize essential services per business continuity plans.

### Phase 3 – Verifying legitimate users

1. Test TCP connect success and latency from external network vantage points.
2. Monitor TLS handshake rates, legitimate API requests, and application user errors.
3. Correlate findings with IPS/firewall logs and recent policy changes.
4. Watch for shared NAT/proxy user groups hitting false-positive rate limits.

### Phase 4 – Recovery and lessons learned

1. Step down emergency controls gradually once risk subsides, following change approval.
2. Verify routing, policies, HA state, and temporary exceptions return to target baselines.
3. Archive evidence, impact metrics, response timestamps, and service outcomes.
4. Update baselines, capacity plans, DDoS support contracts, drill scenarios, and hardening backlogs.

**Never disable logging or open allow-all rules** to "boost performance" while root cause remains unclear. Cutting visibility or relaxing network boundaries erases evidence and introduces new risks.

## 12. False positives, false negatives, and business impact

Effective SYN flood defense does not just trim SYNs reaching the backend; it must **keep legitimate users connected**.

| Risk | Example | Consequence | Mitigation |
| --- | --- | --- | --- |
| False positive | Mobile users behind shared carrier NAT hit per-IP limits | Legitimate logins/connections fail | Combine signals; use destination/load-aware thresholds and handshake ratios |
| False positive | Product launch triggers sudden new connections | System blocks real customers | Seasonal/event baselines; release notifications |
| False negative | Distributed sources stay below per-IP thresholds | Aggregate pressure still exceeds target capacity | Track per-service aggregates and upstream telemetry |
| False negative | Alternate path bypasses protective point | Backend still receives unwanted SYNs | Inventory all public endpoints, tunnels, and IPv6 paths |
| Defense outage | SYN proxy or LB overloads | Protective tier becomes the new bottleneck | Capacity sizing, HA, alerts, testing |
| Data mismatch | Comparing pre- and post-filter counters as identical | Faulty diagnosis | Label measurement points and timestamps explicitly |

**There is no universal "SYN flood threshold" for all networks.** 1,000 SYN/sec is routine on a major service yet overwhelming for a small appliance; judge using capacity, baselines, and real impact.

## 13. Deployment notes for IPv6, VPN, Wi-Fi, and cloud

### 13.1. IPv6 and dual-stack networks

SYN floods can target TCP over **IPv4 or IPv6**. If firewalls and DDoS protections only cover IPv4, IPv6 endpoints become an unguarded path. Audit AAAA records, IPv6 routes, edge policies, VIPs, and SYN protection parity across both address families.

### 13.2. VPN

VPN tunnels can carry TCP traffic inside encrypted encapsulations. Outside the tunnel, perimeter devices only see the outer VPN transport protocol, not inner service SYNs. Inspecting and limiting inner SYN traffic must happen **after decryption or at the inner endpoint**.

VPN gateways themselves can also suffer TCP connection pressure if running TCP-based VPN ports; distinguish outer VPN ingress risks from inner tunneled application risks.

### 13.3. Wireless and IoT networks

IoT devices or guest Wi-Fi clients can generate heavy connection bursts due to software bugs or compromise. Segmenting Wi-Fi/IoT, blocking routes to management zones, and enforcing gateway limits shrink blast radius. However, an Internet-perimeter IPS misses east-west traffic inside the same local segment.

For internal traffic anomalies, examine DHCP/NAC records, device identities, switch ports, or access point logs before blaming external IPs.

### 13.4. Cloud and CDN

Cloud load balancers, CDNs, Anycast, and managed DDoS services absorb much pressure before traffic hits origin servers. Know **where TCP terminates**: SYN metrics on an origin behind a proxy do not reflect raw Internet SYN arrival rates.

Never treat a subnet or security group as proof of DDoS immunity. Security groups regulate reachability; large-scale DDoS defense demands capacity, observability, and upstream infrastructure support. Protect cloud administrative access and mitigation toggles with strict IAM and audit logging.

## 14. Relationship with IDS/IPS, firewalls, WAFs, and segmentation

- **Firewalls/ACLs:** expose only necessary TCP ports and restrict sources/destinations by business need. Because public services must accept new client connections, open port rules alone do not stop SYN floods.
- **IDS:** alerts on rising SYN rates, incomplete connections, or correlated patterns. Passive SPAN-fed sensors may miss bidirectional state and cannot actively block.
- **IPS:** can block or throttle traffic when placed inline with adequate capacity; requires careful tuning to prevent dropping legitimate users.
- **WAF:** valuable for HTTP threats post-connection; not the main tool for floods that never finish TCP handshakes.
- **Network segmentation:** stops guest/IoT devices from reaching data or management zones directly, shrinking internal attack paths.
- **Application authentication:** still essential once connections finish; SYN cookies/proxies do not enforce data authorization.
- **Centralized observability:** fuse flow logs, firewall/IPS counters, host metrics, TLS, and HTTP monitoring to gauge true impact.

SYN floods are mitigated effectively by **placing defensive capacity at the right bottleneck**, not merely adding an IDS signature or upgrading server hardware.

## 15. Safe defensive testing and drills

To validate resilience, use isolated test environments, synthetic data, or drills authorized by infrastructure owners and providers. **Never self-inflict floods across the Internet or production**, as doing so disrupts services and shared provider infrastructure.

### 15.1. Non-flood test suite

| ID | Safe method | Goal |
| --- | --- | --- |
| T-01 | Analyze synthetic TCP logs spanning normal and anomalous periods | Practice spotting indicators suggesting a SYN flood |
| T-02 | Audit configs, docs, and read-only counters | Verify SYN cookies/proxy or defense policies are evaluated |
| T-03 | Run low-rate planned legitimate client checks | Confirm availability remains intact after policy changes |
| T-04 | Simulate DDoS escalation steps in a tabletop exercise | Validate NOC, SOC, and ISP/cloud handoffs |
| T-05 | Audit IPv4/IPv6 routes, public VIPs, CDNs, and VPNs | Uncover policy bypass paths |
| T-06 | Rehearse HA failover in an authorized representative environment | Validate redundancy and rollback steps |
| T-07 | Compare pre- and post-load-balancer logs from existing telemetry | Avoid misreading mismatched vantage points |

### 15.2. Pre- and post-change checklist

Before enabling or tuning any SYN-flood control:

1. Identify service owners, zones, public VIPs, and potentially impacted assets.
2. Snapshot baseline TCP connect success, latency, request success, pps, bps, and queue counters.
3. Document current mode, proposed change, approval ticket, and rollback plan.
4. Confirm ISP/cloud provider or load balancer policies do not conflict.
5. Assign who monitors real user health and who executes changes.

After the change, check legitimate connections, error rates, block logs, edge/LB/server utilization, and impact on shared-NAT user groups. Dropping SYNs to the server while breaking real customers does not fulfill availability goals.

### 15.3. Drill record template

~~~yaml
exercise:
  id: SYN-DEFENSE-TABLETOP-004
  environment: isolated-lab-and-synthetic-telemetry
  activity: detection-and-incident-response-drill
  participants:
    - soc
    - noc
    - application-owner
  successCriteria:
    - detect-abnormal-handshake-trend
    - distinguish-link-saturation-from-server-queue-pressure
    - identify-upstream-escalation-contact
    - preserve-legitimate-client-connectivity
    - document-change-and-rollback-decisions
  prohibitedActions:
    - unapproved-production-load-generation
    - external-network-flooding
  evidence:
    - metrics-at-labeled-measurement-points
    - incident-timeline
    - decisions-and-approvals
~~~

## 16. Integrated scenario: API struggling to establish connections

An e-commerce platform serves a public API behind a CDN/load balancer. Operators observe a sharp drop in client success rates. Firewalls report rising SYN counts toward the VIP; application logs show no corresponding spike.

### 16.1. Initial hypotheses

- SYN pressure is preventing connections from completing.
- Packet loss or routing issues are dropping SYN-ACK/ACK packets.
- Load balancer or firewall state tables are exhausting.
- A legitimate traffic surge increased new connections, overloading the backend.
- A recent firewall, TLS, or routing change degraded connection success.

Do not jump straight to "under DDoS" from high SYN counts alone.

### 16.2. Evidence to correlate

The NOC checks upstream link utilization and interface drops. Network teams inspect SYN/sec, state usage, and edge policy drops. Platform engineers check frontend/backend connection success and SYN cookie events. App teams examine TLS/HTTP errors, latency, and recent releases.

If uplinks are saturated, escalate upstream first. If links have headroom while servers struggle with incomplete connections, apply TCP-layer mitigations per approved runbooks. If most handshakes complete yet API calls still fail, investigate backend and application tiers rather than tweaking SYN protections.

### 16.3. Confirming recovery

After controlled mitigations, do not stop at counting dropped packets. Verify **real users across multiple networks connect cleanly**, latency and errors fall, security logs stay intact, and shared-NAT clients are not falsely blocked.

**Lesson:** infrastructure counters locate bottlenecks; legitimate user connectivity confirms whether defense actually succeeded.

## 17. Self-check questions

1. What are the three steps of a TCP handshake? What does a server wait for after sending SYN-ACK?
2. Why can a SYN flood disrupt service even when HTTP request volume stays low?
3. How do the SYN backlog and accept queue differ? Do SYN cookies eliminate every TCP bottleneck?
4. How does a SYN proxy differ from SYN cookies in placement and how it offloads backends?
5. If an uplink saturates ahead of the internal firewall, where should mitigations focus first?
6. Why can per-IP rate limiting hurt legitimate users behind NAT?
7. Why shouldn't you declare an attack solely from rising SYN-ACK retransmissions?
8. Why is enabling SYN-flood policies only on IPv4 insufficient for a dual-stack service?
9. How do IDS/IPS, firewalls, and WAFs play distinct roles in SYN flood defense?
10. Why can SYN logs ahead of a CDN/load balancer differ drastically from SYN logs on an origin host?

**Hints:** (1) SYN, SYN-ACK, ACK; (2) connections never reach HTTP; (3) queue awaiting ACK vs. queue awaiting app accept(), cookies only alleviate one state tier; (4) proxy terminates handshakes mid-path, cookies reduce state on the server; (5) upstream/ISP/cloud mitigation; (6) many users share one IP; (7) network loss also drops ACKs; (8) IPv6 paths remain exposed; (9) connection filtering, traffic detection/prevention, and HTTP protection; (10) TCP terminates/filters at different points.

### Design exercise

Draft a defense plan for a public API fronted by a **firewall, load balancer, two application hosts, cloud connectivity, and an administrative VPN**:

1. Diagram the TCP path from users to connection termination, marking where NAT or proxies rewrite source/destination addresses.
2. List at least **five metrics** distinguishing floods from legitimate load, stating the measurement point for each.
3. Specify when to choose upstream mitigation, SYN cookies, SYN proxies, or connection limits, along with their tradeoffs.
4. Propose two non-flood validation checks and two stop conditions for an authorized load drill.
5. Outline a brief runbook covering detection, verification, role assignment, mitigation, user validation, and rollback.
6. Describe how to prevent IPv6, management networks, and VPN paths from bypassing intended controls.

A strong plan **ties every control to a specific bottleneck, cites measurable evidence, and avoids breaking legitimate user connectivity**.

## 18. Key takeaways

- **SYN floods pressure TCP setup** via large volumes of SYNs that never finish the handshake; they may be single-source DoS or distributed DDoS.
- **SYN backlog is not the only point that can overload.** Links, firewall conntrack, load balancers, CPU, accept queues, and applications each have distinct limits.
- **One SYN spike does not prove an attack.** Correlate completion ratios, retransmissions, resource usage, paths, and real client health.
- **SYN cookies and SYN proxies address handshake pressure differently**, and neither substitutes for upstream bandwidth defense or app authz.
- **Rate limits and block rules must fit each service, baseline, and user impact**, avoiding collateral damage to shared NAT users.
- **Effective defense requires layers:** ISP/cloud mitigation, edge firewalls, TCP protections, IDS/IPS, observability, and resilient applications.
- **Never overlook IPv6, VPNs, Wi-Fi/IoT, cloud/CDN, and alternate paths**, as visibility and filtering points differ across them.
- **Success means keeping legitimate users served** backed by trustworthy logs and metrics, not merely maximizing dropped packets.
