# Protocol exhaustion in DDoS defense

**Protocol exhaustion** is a class of denial-of-service mechanisms in which a threat actor causes servers, network devices, or protective components to consume excessive **session state, memory, CPU, buffers, connection tracking tables, or handshake processing capacity**. As a result, legitimate connections cannot be established, become slow, are dropped, or lose sessions—even when total traffic in bits per second has not reached link saturation.

This is a core topic in the **DDoS** chapter of the **SECURITY_NETWORK_SECURITY** module. Understanding protocol exhaustion helps design defense-in-depth using network segmentation, firewalls, VPNs, IDS/IPS, load balancing, upstream traffic filtering, flow monitoring, and resilient network architecture. This lesson introduces mechanisms, observable signals, and controlled mitigation methods; all scenarios and figures serve as **defensive illustrations**, not instructions for generating disruptive traffic.

## 1. Learning objectives and core concepts

After this lesson, learners should be able to:

1. Distinguish **volumetric DDoS**, **protocol/resource exhaustion**, and **application-layer DDoS**, and recognize overlapping cases.
2. Explain why TCP handshakes, connection tracking, NAT, IP fragment reassembly, or TLS/QUIC handshakes can become resource bottlenecks.
3. Relate **inbound traffic, concurrent state counts, timeout durations, and processing limits** to locate bottlenecks.
4. Interpret signals from hosts, firewalls, load balancers, reverse proxies, cloud telemetry, and upstream providers.
5. Select defensive controls based on the **exhausted resource** rather than relying solely on bandwidth rates.
6. Design safe testing, response runbooks, and verification criteria confirming that services remain available to real users.

### 1.1. The difference between a packet and the state it creates

A network packet can be very small yet force a device to:

- Create an entry in a connection tracking or NAT table.
- Hold a slice of memory while waiting for a handshake to complete.
- Allocate buffers for fragmentation or reassembly.
- Parse the protocol, evaluate IDS/IPS rules, or update a session.
- Perform cryptographic operations while establishing a secure channel.
- Write logs, emit alert events, or synchronize state to an HA peer.

Attackers seek to make the **defender's processing or state-retention cost exceed the cost of generating requests**. However, not every form of protocol exhaustion relies on the same cost asymmetry; some cases primarily fill state tables through sheer numbers of concurrent sessions.

### 1.2. Comparing the three DDoS categories

| Category | Resources under pressure | Conceptual examples | Typical signals |
| --- | --- | --- | --- |
| **Volumetric** | Link bandwidth, packets-per-second at the perimeter | Reflection/amplification traffic or massive packet floods | Rising bps/pps, uplink near saturation, widespread packet loss |
| **Protocol exhaustion** | SYN backlog, connection/NAT tables, packet/handshake CPU, fragment buffers | Connection-establishment or state-holding requests exceeding capacity | State tables near capacity, queue overflows, handshake failures, session drops |
| **Application layer** | Threads, workers, app CPU, DB pools, API quotas, business resources | Syntactically valid HTTP requests with excessive processing cost | Rising RPS, elevated p95/p99 latency and app queues, 5xx/429 responses |

**Classification boundaries are not absolute.** A wave of TLS handshakes can overload proxy CPU (protocol-related) while increasing application resource usage. A massive traffic spike can saturate both links and connection tables simultaneously. Grouping exists to **choose measurements and mitigation layers**, not to force every incident into a single label.

## 2. Path overview: where resources can be exhausted

A typical Internet-facing service traverses multiple layers:

```mermaid
flowchart LR
    Legit["Legitimate clients"]
    Sources["Distributed traffic\nsources"]
    ISP["ISP / upstream\nanti-DDoS / scrubbing"]
    Edge["Router / ACL\nPps limits, CoPP"]
    FW["Firewall / NAT\nconntrack, session table"]
    LB["Load balancer / proxy\nSYN backlog, TLS"]
    App["Application\nworkers, queues"]
    DB[("DB / cache")]
    Obs["Flows / metrics / logs\nSIEM, NDR, tracing"]
    Legit --> ISP
    Sources --> ISP --> Edge --> FW --> LB --> App --> DB
    Edge -. "telemetry" .-> Obs
    FW -. "sessions/drops" .-> Obs
    LB -. "handshakes/CPU" .-> Obs
    App -. "errors/latency" .-> Obs
```

Components do not necessarily appear in this exact order across all architectures. Deployments may use CDNs/WAFs, cloud load balancers, direct server return, private links, or distributed firewalls. **The bottleneck may sit ahead of the observation point**: if the Internet link is already saturated, an internal server may not see most of the traffic causing the incident.

Questions to ask at each layer:

| Layer | Finite resources | Data to monitor |
| --- | --- | --- |
| Upstream / Internet edge | Bps, Pps, provider filtering capacity | Inbound/outbound Bps/Pps, drops, congestion, ISP notices |
| Router/switch control plane | Control CPU and queues for CPU-punted packets | Control-plane policing counters, exception packets |
| Firewall/NGFW | Session tables, NAT entries, inspection CPU, logging | Current sessions, new sessions/s, allocation failures, drops |
| Host TCP stack | SYN queue, accept queue, sockets, memory | SYN-RECV, ListenOverflows, ListenDrops, syncookie counters |
| Proxy/load balancer | Frontend/backend connections, TLS handshakes/s, threads/workers | Pending accepts, handshake failures, CPU, latency, backend health |
| UDP-aware gateway | Tracking timeouts/state and packet processing | Pps, pseudo-session counts, drops, application responses |
| Application and DB | Workers, request queues, connection pools | RPS, timeouts, saturation, p95/p99, active DB connections |

Defenders should measure **new state creation rate**, **total active states**, and **legitimate user failure rate** together.

## 3. TCP SYN and handshake state exhaustion

TCP typically establishes a connection via a **three-way handshake**:

```text
Client                          Server
  | ---------- SYN -----------> |
  | <------- SYN + ACK -------- |
  | ---------- ACK -----------> |
  |   Connection established    |
```

The server or intermediate device may need to store information about incomplete handshakes. If connection-opening requests arrive faster than they complete or age out via timeouts, resources allocated for **half-open** sessions come under pressure.

### 3.1. SYN backlog, accept queue, and TCP states

Distinguish the following concepts:

- **SYN backlog/request queue**: structure managing incoming TCP connection requests awaiting handshake completion, depending on OS implementation.
- **Accept queue**: connections that have completed the handshake but whose application process has not yet accepted them via `accept()`.
- **SYN-RECV**: server-side TCP state waiting for the final step of the handshake.
- **ESTABLISHED**: the TCP handshake has completed, though the application service has not necessarily processed a request successfully.
- **TIME_WAIT**: state associated with closing a TCP connection, **not equivalent** to half-open SYN connections.

An application calling `accept()` slowly can fill the accept queue even when all clients are legitimate. A server holding many long-lived connections can run out of file descriptors or memory **without a SYN flood**. During investigation, identify **which queue, which state type, and which device** is constrained.

### 3.2. When the final handshake step does not arrive

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Firewall / Proxy
    participant S as Server
    C->>P: SYN
    P->>S: SYN (if permitted)
    S-->>P: SYN+ACK
    P-->>C: SYN+ACK
    Note over S: Handshake state may have to be retained for a timeout period
    Note over C,S: If final ACK does not arrive/get processed, waiting state may persist
    Note over S: Too many pending states can cause queue pressure
```

This diagram illustrates the pressure mechanism, **not proof that a SYN lacking an ACK is an attack**. Incomplete handshakes can also stem from packet loss, asymmetric routing, client network transitions, misconfigured filters, or return-path failures.

### 3.3. Relevant mitigation controls

| Control | Meaning | Limitations / conditions |
| --- | --- | --- |
| **SYN cookies** | Reduces the need to store state for some incomplete TCP handshakes under queue pressure | Depends on stack, TCP options, and config; does not cure all DDoS |
| **SYN proxy** | Edge device verifies handshake completion before forwarding the connection inward | Requires sizing, state handling, and compatibility testing; the proxy itself can bottleneck |
| **Evidence-based backlog/timeout tuning** | Increases headroom and reduces unnecessary state retention | Does not replace source filtering; overly aggressive timeouts can break slow/legitimate networks |
| **Reasonable edge rate limiting** | Caps session-creation pressure toward a target/zone | Exercise caution around shared NATs and legitimate traffic surges |
| **Upstream DDoS protection** | Blocks/scrubs before links or edges overload | Depends on ISP/scrubbing capacity and traffic diversion paths |
| **Bidirectional visibility** | Distinguishes handshake failures from packet loss/routing | Requires multi-point capture/logs when paths are asymmetric |

**SYN cookies protect one specific resource type**; they do not resolve full upstream NAT tables, TLS CPU exhaustion, or bandwidth congestion. Likewise, increasing backlog only delays exhaustion if incoming load continues to exceed capacity.

## 4. Connection tracking and NAT table exhaustion

**Connection tracking (conntrack)** records network flows to support stateful firewalls, NAT, or traffic analysis. Typically, an entry maps to a **5-tuple** (source/destination IP, source/destination port, and protocol) along with state, direction, NAT, and timeout metadata.

Each entry consumes memory and lookup resources. As entries approach the platform limit, the device may fail to allocate state for new legitimate connections; logs may show **table full, allocation failure, early drop**, or equivalent platform-specific messages.

### 4.1. Approximate relationship: creation rate and lifetime

In steady state under suitable conditions, **Little's law** provides an approximation:

\[
N \approx \lambda \times W
\]

Where:

- \(N\): average number of concurrent states.
- \(\lambda\): new flows/sessions admitted per second.
- \(W\): average time a state is retained, in seconds.

**Illustrative example:** a device sees 1,000 new flows/second and retains each state for 30 seconds on average:

\[
N \approx 1{,}000 \times 30 = 30{,}000\ \text{entries}
\]

If the average timeout doubles to 60 seconds under similar load, average entries can approach **60,000**. This explains why **arrival rate and state retention duration jointly drive session-table pressure**.

This is **not an exact predictive formula for every firewall**. Real traffic mixes multiple timeout classes, NAT translations, retransmissions, eviction policies, fluctuating load, and non-linear CPU/memory limits. Engineering thresholds must rely on actual measurements and vendor behavior.

### 4.2. UDP can also fill state tables

UDP **does not perform a connection handshake like TCP**. However, stateful firewalls/NATs can create **pseudo-sessions** from UDP packets to track return paths, apply policies, or maintain NAT mappings.

Consequently, "UDP connection exhaustion" on a dashboard usually refers to **exhausting UDP flow-tracking tables** on a middlebox, not UDP natively having TCP-like connections.

Key distinctions:

- Datagrams from many address/port pairs can create numerous entries if tracking policies permit them.
- UDP timeouts differ from TCP and may transition before/after seeing a reply packet.
- DNS, VoIP, gaming, QUIC, and telemetry generate legitimate UDP traffic that must be evaluated separately.
- Blindly disabling tracking can break NAT, firewall policies, or logging.
- Increasing conntrack limits without checking memory/CPU headroom can shift the bottleneck elsewhere.

### 4.3. NAT and source port limits

A NAT gateway can hit limits on **mapping storage, available ephemeral ports per public IP, new sessions/second**, or cloud platform quotas. Do not confuse NAT port exhaustion with SYN backlog exhaustion on a web server.

For example, many office users sharing one NAT IP toward an external service can trigger **per-source-IP** rate limits on a WAF or NGFW if they open many legitimate sessions. Account for actual user counts behind NATs and inspect translation logs.

## 5. IP fragmentation and reassembly pressure

At the IP layer, datagrams may arrive as **fragments**. Tracking or reassembling fragments requires buffer memory and wait timers. Systems performing reassembly can face memory/CPU pressure if forced to hold too many incomplete fragment chains.

### 5.1. IPv4 vs. IPv6 differences

- **IPv4:** fragmentation may occur at the source or intermediate routers depending on DF flags and MTU; receiving hosts or inspecting middleboxes may have to process fragments.
- **IPv6:** intermediate routers **do not fragment packets**; sources use the Fragment extension header when needed, making Path MTU Discovery critical.
- **Firewall/IPS:** may need fragment awareness to prevent inconsistent rule evaluation; different platforms handle reassembly differently.
- **Applications/tunnels:** VPNs, encapsulation, and effective path MTU can create special packet conditions requiring handling.

### 5.2. Signals and mitigations

| Signal | Possible meaning | Points to verify |
| --- | --- | --- |
| IP fragment queue/memory rising | Many fragments awaiting reassembly | MTU, tunnels, traffic sources, fragment timeouts |
| Reassembly timeouts increasing | Missing fragments prevent packet reconstruction | Packet loss, reordering, misconfigured filters, abnormal traffic |
| Drops from fragment policy | Filtering rules rejecting fragmented traffic | Impact on legitimate applications and dependent protocols |
| Middlebox CPU spike during high fragments | High parsing/reassembly overhead | Device patches, offload status, inspection profiles, baseline |

**Never drop all fragments or ICMP impulsively.** Blocking ICMP needed for PMTUD—especially ICMPv6 Packet Too Big—can cause MTU black-holes and break legitimate connections. Configure policies based on testing, monitoring, and system requirements.

## 6. TLS handshakes and computational pressure

For HTTPS, establishing a new connection typically involves a **TLS handshake**, parameter negotiation, and cryptographic operations. Exact cost varies with TLS version, cipher suite, key exchange algorithm, hardware acceleration, session resumption, and proxy load-balancing behavior.

If too many new handshakes arrive, **reverse proxy, load balancer, or WAF CPU** can bottleneck before requests even reach the application. This represents resource exhaustion at the protocol/security-establishment layer, often overlapping with application-layer DoS.

### 6.1. Connection rate vs. request rate

A single HTTPS connection can carry multiple requests via **HTTP keep-alive**, HTTP/2 multiplexing, or HTTP/3; conversely, high volumes of short-lived connections generate disproportionately many handshakes per request.

Monitor separately:

| Metric | Role |
| --- | --- |
| **New TCP connections/s** | Pressure on socket creation and TCP state |
| **TLS full handshakes/s** | Cryptographic load, especially when resumption is unused |
| **TLS resumed handshakes/s** | Degree of security session state reuse |
| **Concurrent TLS connections** | Memory/FD/session pressure |
| **HTTP requests/s** | Request-processing load on proxies/apps |
| **TLS handshake failures and causes** | Network faults, client configs, certificates, or overload |
| **CPU, queue length, p95/p99 latency** | Identifying saturation and user impact |

A surge of **TLS alerts** does not automatically prove DDoS. Expired certificates, CA errors, client upgrades, or cipher mismatches can also spike handshake failures.

### 6.2. TLS-layer mitigations

- Choose supported, well-optimized TLS configurations and keep software and cryptographic libraries patched.
- Enable **session resumption** or connection reuse aligned with security policies and application patterns.
- Terminate TLS on infrastructure with adequate CPU/acceleration and scaling mechanisms.
- Combine **connection rate controls** with health/state signals rather than strict per-IP hard blocks.
- Use upstream/CDN/reverse proxies to absorb eligible connections; **protect origins** from direct bypass traffic.
- Test the impact of **TLS inspection** on NGFWs/WAFs: decryption consumes significant protective-device resources as well.
- Protect quotas, memory, file descriptors, and service pools while monitoring legitimate rejection errors.

**Connection tuning does not replace lower-layer protections.** If the Internet uplink is saturated, server-side TLS tuning cannot bring packets through.

## 7. QUIC, HTTP/3, and UDP/handshake pressure

**QUIC** runs over UDP and integrates connection security with **TLS 1.3**. Its connection setup, session identifiers, and transport controls differ from TCP. Consequently, analyzing an **HTTP/3 over UDP/443** service cannot rely solely on **TCP SYN-RECV** metrics.

Potential pressure points include:

- Processing Initial packets and **TLS handshakes** on the QUIC server.
- Memory/state keyed by **connection IDs** or path metadata.
- CPU for cryptography, packet processing, and retransmission handling.
- Pseudo-sessions or NAT mappings on upstream stateful firewalls.
- Pps/CPU limits at the UDP ingress point before reaching the application.

QUIC includes **address validation** (e.g., tokens/Retry) and **amplification limits prior to peer address verification** by specification. These reduce certain risks, yet **do not guarantee immunity to DoS** and must be properly implemented and tested.

When mitigating, verify how both **UDP/443 and TCP/443** are used. Never blindly block UDP/443 in production based on a single traffic observation; forcing fallback to HTTP/2 can affect performance, features, or client experience. Choosing not to serve HTTP/3 is an architectural decision requiring testing and validated fallback.

## 8. DNS, ICMP, and control-plane resource pressure

Not all protocol exhaustion happens on web servers.

### 8.1. DNS infrastructure

Authoritative DNS and recursive resolvers can experience pressure on **query processing, sockets/workers, caches, recursion state, upstream latency, or connection limits**. High volumes of queries for non-existent domains create very different load profiles than cached lookups.

Distinguish between:

- **DNS query overload:** the processing capacity of the DNS server/resolver is exceeded.
- **DNS reflection/amplification:** reflected traffic saturates the victim's network, usually classified as **volumetric** rather than exhausting the victim's resolver state.
- **DNS cache miss pressure:** uncached queries drive heavy load onto upstream servers and workers.
- **DNS over HTTPS/TLS:** adds HTTP/TLS termination overhead at the decryption boundary.

Mitigate according to server role—such as caching, calibrated rate limiting, capacity headroom, Anycast for authoritative DNS, and provider coordination. **Response Rate Limiting (RRL)** is commonly discussed for protecting authoritative DNS from certain amplification scenarios; avoid blindly applying the same mechanism to recursive resolvers serving authorized clients.

### 8.2. ICMP and router/firewall control-plane CPU

Network devices sometimes punt packets to the **control plane** to handle exceptions, errors, or management protocols. When punted packet rates exceed CPU capacity, control and management responsiveness can degrade.

**Control Plane Policing (CoPP)** or equivalent controls protect device CPUs, but essential traffic must be carefully classified: routing protocols, management, BFD (if used), ARP/ND, operational ICMP/ICMPv6, and legitimate exception packets. **Blocking all ICMP or Neighbor Discovery can break networking**, particularly in IPv6.

## 9. Why Mbps/Gbps alone is never enough

Different metrics measure different resources:

| Metric | Symbol | Question answered |
| --- | --- | --- |
| **Bits/s** | Bps | Is the transmission link saturated? |
| **Packets/s** | Pps | Can the device keep up with the packet count? |
| **Connection/session setups/s** | CPS or new sessions/s | Can the system allocate state fast enough? |
| **Concurrent sessions** | N | Is the table approaching its active entry limit? |
| **Half-open TCP states** | SYN-RECV or related counters | Is there TCP handshake pressure? |
| **TLS/QUIC handshakes/s** | H/s | Is cryptographic setup capacity exhausted? |
| **Fragment/reassembly states** | Entries/bytes | Is packet reassembly memory under pressure? |
| **CPU / memory / FD utilization** | % / count | Which component is running out of resources? |
| **Legitimate success rate / latency** | % / ms | How badly are real users affected? |

### 9.1. Illustrative comparison data

Suppose two snapshots are captured on the same firewall:

| Metric | Normal baseline | During incident |
| --- | ---: | ---: |
| Throughput | 450 Mbps | 520 Mbps |
| Packet rate | 70,000 Pps | 350,000 Pps |
| New sessions | 2,000/s | 22,000/s |
| Active sessions | 80,000 | 490,000 |
| Configured session capacity | 600,000 | 600,000 |
| New session allocation failures | 0/s | 800/s |
| Legitimate TCP/TLS success rate | 99.8% | 78% |

These numbers are strictly illustrative. **Bandwidth rose modestly**, yet Pps, session counts, and allocation failures surged. A reasonable hypothesis is **protocol/session exhaustion on the firewall**; verify configuration, actual hardware headroom, protocol mix, and return-path impacts before concluding. Never judge from a single metric alone.

Conversely, if the Internet link hits 100% utilization and the upstream router drops traffic ahead of the firewall, **increasing firewall session capacity will likely not help**. Whichever resource saturates first dictates the strategy.

### 9.2. Baselines and peak capacity

Calibrate thresholds using:

- Daily/weekly cycles and peak traffic windows.
- Marketing campaigns, payroll cycles, maintenance windows, releases, or major events.
- Distribution by source network, zone, protocol, application, and destination.
- Cloud auto-scaling events, HA failovers, or route shifts.
- Both new sessions/s **and** concurrent sessions; streaming services look very different from short-lived APIs.
- Latency increases, legitimate user error rates, queue depths, and recovery times.

Tune thresholds to detect **abnormal deviations from legitimate behavior**, rather than applying a single hardcoded figure to every service.

## 10. Detecting protocol exhaustion across multiple evidence sources

### 10.1. Metrics to collect from Linux hosts

**Read-only** examples for systems you are authorized to administer:

```bash
# Socket state summary and TCP statistics
ss -s

# Count TCP connections currently in SYN-RECV at the time of inspection
ss -Htan state syn-recv | wc -l

# Kernel counters (exact metric names depend on kernel/distribution)
nstat -az | grep -E 'Syncookies|ListenOverflows|ListenDrops'

# Inspect relevant settings WITHOUT modifying the system
sysctl net.ipv4.tcp_syncookies
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog

# Check packet/drop statistics on an administered interface
ip -s link show dev eth0
```

**Limitations of these commands:**

- Counters are usually **cumulative**; measure deltas over an interval rather than concluding from a single snapshot.
- Instantaneous SYN-RECV counts do not capture full arrival rates or timeouts, and SYN cookies alter how state is stored.
- Sysctl keys, kernel counters, and paths vary by OS platform.
- Some tools may not be preinstalled; never alter security settings solely to take a measurement.
- Hosts behind a proxy may only see connections from the proxy, not the original end clients.

### 10.2. Observing connection tracking where authorized

On Linux systems running `nf_conntrack`, if deployed:

```bash
# Inspect current entry count and limit (read-only)
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max

# If conntrack-tools are installed and privileges permit:
sudo conntrack -S
```

**`nf_conntrack` is not enabled by default in all architectures.** A server not performing stateful NAT/firewalling may lack the module or counters. Approaching 100% count/max indicates pressure; confirming the cause still requires **allocation/drop counters, state distributions, CPU/memory, and firewall logs**.

### 10.3. Safe, bounded packet capture

When path verification is needed, capture a **small, filtered sample** on an authorized host:

```bash
# Illustrative capture of at most 200 SYN packets on a verified interface
sudo tcpdump -ni eth0 -c 200 \
  'tcp port 443 and (tcp[tcpflags] & tcp-syn != 0)'
```

Never leave captures running indefinitely or share full pcaps indiscriminately. Record **interface, timestamp, filter, capture packet loss, traffic direction, and authorization**. SYN retransmissions can happen on lossy legitimate paths; correlate them with session/queue counters and additional vantage points.

### 10.4. Firewall, load balancer, and upstream logs

| Source | High-value telemetry | Limitations |
| --- | --- | --- |
| Firewall/NGFW | New sessions/s, active entries, state allocation failures, rule actions, zones | Logs may be sampled, aggregated, or delayed |
| NAT gateway | Port allocation/mapping, session limits, packet drops | Not all platforms expose granular drop reasons |
| Reverse proxy/LB | Accept queues, connection errors, handshake failures, upstream pools | Backend failures can produce similar symptoms |
| Cloud flow logs | Relative Bps/Pps, accept/reject, addresses/ports/protocols | REJECT does not name the specific rule; varies by provider |
| ISP/scrubbing | Uplink utilization, traffic mix, filtering outcomes | May see traffic volumes that never reach your gear |
| App/DB | Successful requests, timeouts, 5xx/429, pool usage | Cannot observe requests dropped ahead of the app |

In cloud environments, metrics and log schemas vary across providers. Never treat statistics from one component as proof of what happened on another.

## 11. Distinguishing DDoS from legitimate incidents

**Load spikes are not automatically attacks.** Similar pressure can arise from:

- Legitimate user surges following product launches or marketing campaigns.
- New application versions opening many short-lived connections instead of reusing pooled ones.
- Aggressive client retry loops when a backend slows down.
- Routing failures preventing SYN-ACK or final ACK packets from returning, growing backlogs without malicious intent.
- Timeouts or conntrack limits sized too low for new demand.
- HA failovers dumping all sessions onto an under-sized standby node.
- Mass DNS cache expirations or upstream resolver faults.
- TLS certificate/cipher rollouts triggering widespread handshake failures.

### 11.1. Quick decision matrix

| Observation | Priority hypothesis | Supporting evidence needed |
| --- | --- | --- |
| Link at 100%, firewall sees few packets | Upstream congestion/volumetric DDoS or provider fault | ISP telemetry, interface counters, traffic direction |
| SYN-RECV/ListenOverflows rising, moderate Bps | TCP handshake queue pressure | Bidirectional captures, SYN/ACK ratio, app accept queue |
| Conntrack count/max near limit, many allocation fails | Session exhaustion | State types, NAT mappings, growth sources, CPU |
| High proxy CPU, rising TLS full handshake rate | TLS handshake pressure | CPU profile, resumption rate, TLS errors, WAF logs |
| 5xx spikes while network/session metrics look healthy | App/DB/backend overload | Worker/DB pools, deployments, latency, error traces |
| Legitimate NAT group blocked by per-IP threshold | Rate-limiting false positive | User counts behind NAT, campaign schedule, rule hits |
| Fragment queues rising after tunnel MTU changes | Path MTU/fragment handling issue | MTU/PMTUD, IPv4/IPv6, interface drops |

Confidence rises when **client symptoms, resource counters, policy actions, and path telemetry** align chronologically.

## 12. Defense in depth: offloading at the right point

A protective strategy should span **prevention, detection, response, and recovery**:

```mermaid
flowchart TD
    Traffic["Traffic arriving at service"]
    Up{"Is uplink/edge\nsaturated?"}
    ISP["Engage ISP / scrubbing\nAnycast/CDN if appropriate"]
    Edge["Edge ACL / protocol validation\ntested rate controls"]
    State{"Are sessions/handshakes\nnearing exhaustion?"}
    Proxy["SYN proxy/cookies,\nconnection controls, scale"]
    L7["WAF/HTTP rate limits\napplication safeguards"]
    Good["Monitor legitimate user\nsuccess rate"]
    Traffic --> Up
    Up -- Yes --> ISP --> Edge
    Up -- No --> Edge
    Edge --> State
    State -- Yes --> Proxy --> L7
    State -- No --> L7
    L7 --> Good
```

This flowchart depicts prioritization logic. Non-HTTP services may not use WAFs or CDNs. Multiple controls often run in parallel depending on severity and architecture.

### 12.1. At the ISP/upstream and Internet edge

- Provision and test DDoS response procedures with ISP/scrubbing providers prior to incidents.
- Use **Anycast or geographic distribution** where supported by the service and provider; do not assume Anycast automatically neutralizes all attacks.
- Ensure upstream layers can handle traffic before it hits smaller links.
- Apply ACLs/filters by protocol and target asset cautiously.
- Enforce source validation at originating networks per **source address validation / BCP 38**; receiving networks cannot unilaterally stop spoofing across the Internet.
- If using **BGP diversion, blackholing, or FlowSpec**, establish approval workflows, strict scope limits, rollback mechanisms, and impact assessments. **Blackholing a destination** protects surrounding infrastructure but may render the target service unreachable to users.

### 12.2. At firewalls, NGFWs, and NATs

- Monitor session capacity, new sessions/s, allocation failures, memory, and CPU.
- Enforce **default-deny** policies in zones not offering public services; avoid exposing unnecessary ports.
- Calibrate timeouts by protocol/application—neither holding dead entries too long **nor** cutting legitimate idle sessions.
- With NAT, watch port pools and state mappings alongside firewall rules.
- Optimize logging: unthrottled verbose logging under load can overwhelm disk/CPU/collectors; use appropriate sampling/aggregation while preserving critical events.
- Design HA with session synchronization and consistent return paths; **the surviving node must sustain real-world load** during failover.

### 12.3. At hosts, load balancers, and proxies

- Enable **SYN cookies/SYN proxy** where supported and compatible with the stack and topology.
- Tune accept queues, backlogs, and FD limits based on measurement and actual capacity.
- Reuse connections judiciously and bound pending connections/handshakes per service or tenant where supported.
- Scale TLS/QUIC termination tiers and standardize proxy-to-backend connections.
- Separate public endpoints from management interfaces; shield control planes and admin portals from unnecessary Internet exposure.
- Use health checks, timeouts, and circuit breakers to prevent cascading backend overload.

### 12.4. At the application layer

Even when protocol exhaustion is suspected, applications still need:

- Rate limiting keyed by **user, token, session, or resource** once reliable identity exists.
- Bounded queues/bulkheads, admission control, timeouts, and backpressure.
- Caching for cacheable content to keep unnecessary load off databases.
- Tracking of **legitimate user latency/success rate** and business transactions.
- Clear differentiation between 429, 503, timeouts, and network-level drops.
- Prepared status pages or degraded fallback modes where applicable.

**Relying solely on source IP** risks collateral blocks when users sit behind CGNAT, corporate VPNs, or shared proxies. Conversely, relying purely on application identity cannot block traffic exhausting resources prior to authentication.

## 13. Rate limiting and SYN protection: no single universal threshold

Thresholds such as "max X connections/sec per IP," "Y concurrent sessions," or "Z seconds timeout" must come from baselines and system design. A login endpoint, streaming API, DNS resolver, and file-download proxy have vastly different profiles.

### 13.1. Choosing the limiting key

| Limiting target | Strengths | Risks if applied blindly |
| --- | --- | --- |
| Source IP | Easy to enforce at edge before auth | Many users share NAT; spoofing skews counts |
| Source prefix/network | Less tied to single IPs | Can impact large enterprises or ISPs |
| Destination IP/port | Protects a specific stressed service | Blocks legitimate traffic if set too low |
| New TCP sessions/s | Aligns closely with handshake pressure | Apps with legitimate connection churn may break |
| Concurrent connections | Protects memory/FD/session capacity | Long-lived connection apps need separate limits |
| TLS handshakes/s | Protects cryptographic CPU | Does not fully reflect resumed sessions or QUIC |
| User/token/tenant | Business-fair allocation | Only viable after trusted authentication |
| Cost-based quota | Quantifies real request resource cost | More complex to measure and implement |

**When tightening limits, do not measure only dropped packets.** Measure the **percentage of legitimate connections established and completing tasks**, because an overly aggressive block policy can make drop charts look "successful" while locking out real users.

### 13.2. Illustrative pseudopolicy (not device configuration)

```yaml
policy_id: "PROTOCOL-PROTECTION-WEB-EXAMPLE"
scope:
  destination: "web-public-service"
  protocols: ["tcp/443", "udp/443-if-http3-enabled"]
observability:
  - "new_connections_per_second"
  - "concurrent_connections"
  - "handshake_success_ratio"
  - "firewall_session_allocation_failures"
  - "legitimate_user_success_rate"
controls:
  tcp_syn_protection: "enabled-when-supported-and-tested"
  connection_rate_policy: "based-on-service-baseline"
  udp_quic_policy: "separate-evaluation-if-applicable"
  upstream_mitigation: "engage-before-link-saturation"
  logging: "aggregate-when-necessary-to-preserve-capacity"
change_management:
  owner: "Network Security + SRE"
  review: "after-traffic-pattern-or-release-change"
  rollback: "documented-and-tested"
```

**Do not copy this template into a router or firewall.** Values are intentionally policy-level, not vendor syntax or operational thresholds.

## 14. Protocol exhaustion incident response runbook

A runbook should support rapid decisions while safeguarding legitimate traffic.

### Phase A — Triage: verify impact

1. Record **start time**, affected services/zones, and severity of legitimate user failures.
2. Confirm whether failures manifest as connection timeouts, TLS failures, HTTP 503, DNS timeouts, or packet loss.
3. Check routing, recent deployments/config changes, HA status, and provider notices to avoid misclassifying operational faults as DDoS.
4. Inspect Bps/Pps, sessions/s, concurrent sessions, queue states, CPU/memory, and link utilization.
5. Prioritize **data paths experiencing actual saturation**.

### Phase B — Pinpoint the exhausted resource

- **Uplink saturated?** Engage ISP/upstream; host TCP tuning will not reduce packets clogging the wire ahead of it.
- **SYN queue/handshakes overloaded?** Check listen/backlog/cookies counters and SYN proxy design.
- **Firewall conntrack/NAT full?** Check state types/timeouts, allocation failures, NAT capacity, and policy scope.
- **Proxy TLS/QUIC CPU high?** Inspect full handshakes, crypto CPU, resumption, queues, and HTTP/3 modes.
- **App/DB is the true bottleneck?** Do not restrict remediation to network tools; coordinate with application owners.

### Phase C — Activate approved mitigations

- Apply provider scrubbing/profiles targeting the affected services and protocols.
- Enable or adjust pre-tested SYN protection or connection admission controls.
- Apply targeted limits by destination, protocol, action, and context; avoid immediate blanket blocks.
- Scale bottlenecked components if architecture permits, without treating scaling as the sole fix.
- Protect critical logs/telemetry and management paths; guard against logging overload.
- Record **decision-maker, timestamp, policy version, scope, and rollback plan** for every change.

### Phase D — Verification

Use **before/after** comparisons across the same observation frame:

| What must be proven | Evidence |
| --- | --- |
| Target resource pressure relieved | Queue/conntrack/CPU/fragment metrics drop and stabilize |
| Links unburdened or scrubbed | Uplink utilization, provider filtering, packet loss |
| Legitimate users recovered | TCP/TLS handshake success, API success, p95/p99 latency |
| Essential flows unblocked | VPN, DNS, auth, monitoring, and core workflows tested |
| No new faults introduced | HA/session sync, routing, application/DB error rates |
| Investigation capability intact | Logs and trace IDs still flowing; retention maintained |

### Phase E — Recovery and postmortem

Once traffic returns to normal, step down temporary emergency controls prone to false positives via change control. Retain validated permanent improvements. Compile a timeline, detection gaps, effective alert signals, telemetry blind spots, business impact, and capacity-hardening plans.

Do not publish or retain sample captures containing PII, access keys, cookies, or private payloads beyond approved investigative requirements.

## 15. Four typical diagnostic scenarios

### 15.1. Case A — Website timeouts, rising SYN-RECV

**Context:** a public website sees rising TCP connection failures. Link bandwidth still has headroom, yet the proxy or host shows elevated SYN-RECV states and rising listen overflows.

**Initial assessment:** TCP handshake processing resources are likely under pressure.

**Supporting evidence to correlate:**

- Legitimate clients report slow connections or timeouts.
- Host/proxy shows abnormal shifts in SYN queue/overflow counters.
- Firewall/upstream shows elevated packet/session rates targeting the service.
- Scoped packet captures show incomplete handshakes across several flows.
- Rule out routing/return-path issues or deployments filling the accept queue.

**Mitigation:** deploy appropriate SYN protection at the right tier, balance load, and engage upstream filtering if needed. Never enable sweeping handshake-altering features without a test plan.

**Success criteria:** new legitimate connections establish reliably, queue pressure drops, the website serves valid responses, and major false positives are avoided.

### 15.2. Case B — Firewall session table near capacity at moderate Mbps

**Context:** the firewall reports active sessions near its limit alongside allocation failures; backend servers see only a fraction of requests.

**Initial assessment:** state/NAT table capacity is the limiting factor, not bandwidth.

**Evidence:** rising new-session rates, numerous short-lived or pending flows, drops mapped to the specific zone/target, RAM/CPU and policy counters verified. Determine whether those flows are legitimate or abnormal.

**Mitigation:** drop unnecessary traffic at the edge, audit protocol timeouts, adjust capacity using real measurements, and review scaling/HA headroom. Never raise max entry limits while ignoring memory and lookup latency.

**Success criteria:** allocation failures subside, legitimate connection completion recovers, and unrelated services behind the same firewall remain healthy.

### 15.3. Case C — High TLS CPU after an application change

**Context:** full TLS handshakes/s surge and proxy CPU spikes, yet link saturation and SYN-RECV counts remain unremarkable.

**Competing hypotheses:** handshake DDoS, a buggy client release breaking connection reuse, certificate/config changes breaking session resumption, or autoscaling/failover concentrating traffic.

**Checks:** compare full vs. resumed handshake ratios, client versions, release timelines, handshake errors, crypto CPU, and traffic legitimacy. Never declare an attack before ruling out application changes.

**Mitigation:** enforce connection admission controls, validate TLS/resumption configs, scale TLS termination, and apply targeted blocks if abnormal traffic is confirmed.

### 15.4. Case D — UDP/443 spike with declining HTTP/3 success

**Context:** an application enables HTTP/3 and the firewall logs rising UDP pseudo-sessions; users report sessions falling back to HTTP/2 or stalling.

**Points to verify:** QUIC connection/handshake states, UDP NAT timeouts, packet loss, address validation, legitimate traffic share, and browser vs. proxy behavior. Browser updates alone can shift UDP/443 ratios.

**Mitigation:** tune QUIC/UDP paths per actual support and policy, address conntrack pressure, and verify TCP/443 fallback. Do not treat all UDP/443 as malicious or block it globally without measuring impact.

## 16. Defense in cloud, CDN, and hybrid networks

Protocol exhaustion DDoS in cloud environments can target **load balancers, NAT gateways, virtual firewalls, instance networking, DNS services, or reverse proxies**. Provider-managed components expose different telemetry and controls than on-premises hardware.

| Component | What to know | Design controls |
| --- | --- | --- |
| **Cloud load balancer** | Connections/s, active connections, TLS handshakes, target health, quotas | Scale within platform limits, health checks, multi-region design |
| **Cloud NAT** | Mapping/port allocation/packet drops, egress IP counts | Reduce unnecessary connections, tune timeouts, split workloads if needed |
| **Virtual firewall/NGFW** | Stateful session capacity, throughput with IPS enabled, scaling model | Capacity testing, HA, route symmetry |
| **CDN/WAF** | Which HTTP/HTTPS endpoints are covered, HTTP/3, TLS termination, origin restrictions | Edge filtering, prevent direct origin bypass |
| **Anycast DNS** | Query distribution, authoritative vs. recursive considerations | Capacity, caching, and role-appropriate anti-abuse policies |
| **Hybrid VPN** | Tunnel endpoints, IPsec/IKE state, routes, bandwidth | Restrict management access, monitor tunnels and failover |

**CDNs do not automatically protect every port or protocol.** SSH, UDP gaming, or VPN endpoints exposed on separate public IPs require independent evaluation and protection. On VPN/IPsec gateways, control traffic such as IKE carries its own processing cost; constrain sources, enforce authentication, and size endpoints without locking out legitimate users.

DDoS incidents create blast radius effects: a full state table on a cloud firewall can disrupt unrelated internal east-west traffic, an overloaded NAT gateway can break outbound API calls, or excessive logging can swamp storage/collectors. Segregating resources by zone and workload shrinks the **blast radius**.

## 17. Safely testing resilience against protocol exhaustion

You do not need to generate destructive Internet floods to verify system readiness. Inside **authorized lab/staging environments**, evaluate systems using controlled load tests, capacity tests, and safe fault injection.

### 17.1. Test planning

- **Scope:** strictly approved targets, services, accounts, and time windows.
- **Objective:** measure connection setup, session tables, queues, TLS CPU, or failover limits **without causing unplanned disruption**.
- **Guardrails:** define maximum load, duration, step-up increments, and stop criteria.
- **Data:** use valid test clients/accounts and lightweight requests, avoiding unnecessary real data.
- **Observability:** collect metrics from authorized load generators, networks, firewalls, proxies, applications, and clients.
- **Rollback:** retain authority to abort the test, revert policies, and verify recovery.
- **Coordination:** notify SOC/SRE, network teams, and providers if tests could hit quotas or trigger anti-DDoS alerts.

**Commands for generating SYN floods, connection storms, or table-exhaustion traffic are omitted here.** This lesson focuses on defensive measurement and governance; load generation requires appropriate testing tools, isolated environments, and explicit authorization.

### 17.2. Recommended test cases

| Test ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | Legitimate traffic ramped up to projected peak | Service meets success/latency SLOs |
| T02 | Controlled backlog pressure simulated in lab | Early alerts fire; handshake protections engage as designed |
| T03 | Session table approaches simulated warning threshold | Alerts fire prior to allocation failures; other workloads remain unaffected |
| T04 | Concurrent TCP and QUIC/HTTP3 testing | Policies behave properly for both TCP/443 and UDP/443 |
| T05 | Return-path/link loss simulated in lab | Operators distinguish route failure from protocol exhaustion |
| T06 | HA node failover under legitimate load | Surviving node sustains load and logging remains healthy |
| T07 | Rate-limit threshold adjustments tested with users behind NAT | Legitimate users avoid excessive false-positive blocks |
| T08 | Cutover to upstream mitigation/scrubbing per runbook | Diverted path works cleanly and users stay served |
| T09 | Tunnel/MTU configs tested with legitimate traffic | No unintended PMTUD/fragmentation failures |
| T10 | Policy restoration and emergency-control teardown | SLOs and protection state return to baseline |

### 17.3. Stop criteria

Halt testing immediately if **any** defined threshold is breached: legitimate error rate exceeds SLO, CPU/memory/queues near safety limits, packet drops appear outside test scope, logging/monitoring degrades, third parties are affected, or an incident lead requests a stop. Then verify system health and archive before/after metrics.

## 18. Metrics for evaluating mitigation effectiveness

Reporting **"blocked X million packets"** does not prove defense succeeded. Evaluate across three dimensions:

### 18.1. Resource effectiveness

- Perimeter link utilization and packet drops.
- New sessions/s, active sessions, and allocation failure rates.
- SYN/accept queues, sockets/FDs/memory, and kernel drop counters.
- TLS/QUIC handshake rates, success, and CPU load.
- Fragment/reassembly entries and timeouts where relevant.
- HA health, session sync, and logging pipeline stability.

### 18.2. Effectiveness for legitimate users

- TCP/TLS/QUIC handshake success rate across legitimate client probes.
- API transaction completion rate, HTTP status codes, and p95/p99 request latency.
- Number of users/partners falsely blocked, especially behind shared NATs.
- Continuity of essential services such as DNS, auth, VPN, management, and monitoring.
- Mean time to detect (MTTD), mean time to mitigate (MTTM), or time to SLO recovery, with clear measurement definitions.

### 18.3. Detection quality

- Monitoring coverage across assets and protocols, including IPv6 and UDP.
- Share of alerts tied accurately to exhausting resources.
- False positives triggered by legitimate spikes or deployments.
- Latency in receiving upstream provider telemetry.
- Backlogged temporary emergency rules and review expiration tracking.
- Share of incidents with complete timelines/metrics for post-incident learning.

**Never optimize a single metric in isolation.** Dropping session counts to zero by closing all connections makes a graph look "clean" while rendering the service useless.

## 19. Common misconceptions

| Misconception | Why it is wrong | Accurate understanding |
| --- | --- | --- |
| "DDoS must consume massive Gbps." | Sessions/CPU/queues can exhaust long before link saturation | Measure Pps, CPS, concurrent states, CPU, and error rates |
| "SYN timeouts prove a SYN flood." | Routing, packet loss, and client errors also cause timeouts | Correlate captures, queue counters, and multi-point logs |
| "SYN cookies stop all DDoS." | They only protect part of TCP handshake state | Combine upstream, conntrack, TLS, and application controls |
| "UDP is connectionless so firewalls can't fill up." | Stateful NAT/firewalls create pseudo-sessions | Monitor UDP conntrack timeouts and table capacity |
| "Just increase `nf_conntrack_max`." | Can exhaust RAM/CPU and raise lookup latency | Do capacity planning, tune timeouts, and filter before bottlenecks |
| "Adding bandwidth cures protocol exhaustion." | Backlogs/FDs/CPU can still bottleneck | Remediate the actual constrained resource |
| "Blocking all ICMP/fragments is safe." | Breaks PMTUD and legitimate traffic | Filter per standards and test IPv4/IPv6 |
| "Per-IP rate limiting is always fair." | CGNAT/VPNs multiplex many real users | Use richer context and monitor false positives |
| "A CDN protects every protocol automatically." | Services outside the CDN remain exposed | Inventory public paths, ports, and protocols |
| "Flow log REJECT definitely means DDoS." | Can reflect normal policy denials or misconfigurations | Inspect baselines, rules, routes, and impact |
| "Disabling logs during an incident is fastest." | Destroys verification and forensic visibility | Use prioritized logging or safe sampling |
| "Mitigation succeeded because drops rose." | Legitimate users may be getting dropped too | Measure SLOs, success rates, latency, and user reports |
| "Unlimited autoscaling withstands any DDoS." | Quotas, budgets, edges, and DBs still have limits | Combine admission control, upstream defense, and cost guardrails |
| "Blackholing has no side effects." | The blackholed target loses service availability | Use only when impact is accepted and recovery is planned |

## 20. Operational checklist for protocol exhaustion defense

- [ ] Maintain an inventory of public assets, IPs/ports/protocols, owners, SLAs/SLOs, and real traffic paths.
- [ ] Map locations of firewalls/NAT, proxies, VPN endpoints, cloud LBs, WAFs, and upstream protection points.
- [ ] Maintain baselines for Bps, Pps, new sessions/s, concurrent sessions, handshake rates, and success rates.
- [ ] Configure dashboards/alerts for SYN queues, conntrack, NAT allocations, TLS/QUIC, and CPU/memory.
- [ ] Account for IPv4/IPv6, TCP/UDP, return paths, and internal flows bypassing the edge.
- [ ] Configure and test SYN cookies/SYN proxy/connection admission controls where applicable.
- [ ] Calibrate rate-limit thresholds to each service, NAT realities, and legitimate traffic.
- [ ] Tune session table timeouts and capacities from measurements rather than guesswork.
- [ ] Ensure fragment/ICMP policies preserve PMTUD, Neighbor Discovery, and legitimate tunnels.
- [ ] Establish separate protection plans for control planes, DNS, VPNs, and administrative services.
- [ ] Test upstream/scrubbing workflows and provider contacts prior to incidents.
- [ ] Credit CDNs/WAFs strictly for the protocols they actually handle.
- [ ] Test HA under full legitimate load on one surviving node, verifying routing and session sync.
- [ ] Ensure logs, metrics, and scoped packet captures remain retrievable during incidents.
- [ ] Maintain runbooks with clear decision authority, activation criteria, impact notes, and rollback steps.
- [ ] Verify changes against both protected paths and legitimate user journeys.
- [ ] Alert on resource exhaustion before SLO breach and prepare graceful degradation options.
- [ ] Separate observed facts, hypotheses, and confidence levels in incident reports.
- [ ] Secure, sanitize, and retain log data per policy.
- [ ] Assign owners, expiration dates, and post-incident reviews to all emergency rules and exceptions.

## 21. Summary

**Protocol exhaustion** exploits limits on **state, queues, sessions, buffers, CPU, or connection setup capacity** in network stacks and protective appliances. It can render services unavailable even when transmission links are unsaturated. Key mechanisms include **TCP SYN/accept backlog pressure, firewall/NAT conntrack exhaustion, IP fragment reassembly pressure, and TLS/QUIC handshake overload**; DNS, control planes, and cloud components can become bottlenecks as well.

Effective defense starts by **measuring the exact resource being exhausted**, distinguishing legitimate traffic from abnormal behavior, and enforcing controls where capacity still exists. Combine **upstream DDoS protection, SYN/state controls, firewalls/NGFWs, TLS/QUIC tuning, segmentation, multi-source monitoring, HA, and response runbooks**. The ultimate yardstick is not packets dropped, but **preserving service availability, access policies, and legitimate user experience at approved levels** even under elevated load.
