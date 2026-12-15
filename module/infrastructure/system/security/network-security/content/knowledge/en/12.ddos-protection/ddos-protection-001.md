# Volumetric denial of service

> **Chapter:** DDoS  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Context:** Network defense spanning segmentation, firewalls, VPNs, IDS/IPS, and connection authentication to DNS, Wi-Fi, cloud, traffic analysis, intrusion monitoring, and secure network architecture.  
> **Purpose:** Understand and defend against attacks that exhaust network transmission capacity, not provide instructions for generating attack traffic.

## 1. What is volumetric denial of service?

**Volumetric denial of service (bandwidth/volume-based DoS)** is a pattern of disrupting service availability by sending an excessive volume of traffic to one or more points along a network path, causing **bandwidth, packet forwarding capacity, or intermediate devices to become overloaded**. As a result, legitimate traffic experiences packet loss, prolonged queuing, timeouts, or fails to reach the application.

When traffic originates from **multiple distributed sources** in a coordinated manner, the attack is commonly called a **Distributed Denial of Service (DDoS)**. However, **volumetric** describes the **congestion mechanism**, whereas **distributed** describes the **source model**: a single sufficiently powerful source can also cause a volumetric DoS, and multiple sources can coordinate an application-layer attack without generating massive bandwidth.

For example, an enterprise hosts a web service behind an on-premises firewall. When an unwanted traffic volume exceeds the capacity of the office Internet link, the connection is already congested **before packets are inspected by the firewall**. Even if the office firewall drops 100% of the attack packets afterward, it cannot reclaim the link capacity already consumed upstream.

**Identifying characteristic:** the incident primarily involves the **serving capacity of the transmission link or network forwarding components**, not necessarily an application code bug or a slow database. Even so, many real-world attacks are **multi-vector**: simultaneously saturating bandwidth, exhausting firewall state tables, and generating high volumes of HTTP requests against the application.

### Learning Objectives

After this lesson, learners can:

1. Distinguish between volumetric DoS, protocol/state exhaustion, and application-layer DoS.
2. Explain the concepts of **bps, pps, packets dropped, link utilization, latency** and their relationship to bottlenecks.
3. Understand at a defensive level the mechanisms of multi-source traffic, source spoofing, reflection, and amplification.
4. Select appropriate mitigation layers: ISP/upstream, scrubbing, Anycast, CDN, cloud DDoS protection, ACLs, rate limiting, and monitoring.
5. Write an incident runbook covering detection, triage, mitigation coordination, recovery verification, and post-incident review.
6. Identify the limitations of firewalls, WAFs, IDS/IPS, segmentation, DNS, VPN, and cloud controls during a link saturation incident.

## 2. Positioning volumetric DoS among DoS categories

| Category | Commonly targeted resources | Typical signals | Prominent defensive controls |
|---|---|---|---|
| **Volumetric** | Links, upstream transit, bandwidth/packet forwarding | Sharp spike in bps/pps, queuing/drops, many sources/flows, link near saturation | Filtering **before the bottleneck**, scrubbing, Anycast, CDN, ISP/cloud mitigation |
| **Protocol/state exhaustion** | Connection tables, firewall state, NAT tables, TCP backlog, packet-processing CPU | Abnormal SYN/connection attempts, state near capacity, handshake failures | Stateful protections, SYN cookies/proxy by design, connection limits, upstream mitigation |
| **Application-layer (L7)** | Workers/threads, app CPU, database, cache, resource-intensive endpoints | Heavy HTTP requests or queries, rising API latency even at moderate bps | WAF, rate limiting by identity/path, caching, application optimization, quotas |

This is a **classification by primary bottleneck**, not mutually exclusive categories. For example, a massive volume of TCP SYN packets can both drive up bandwidth/pps and exhaust connection state tables. A small HTTP request can be very expensive on the backend without being volumetric in the sense of saturating a network link.

**Decision point:** find the **first bottleneck**. If upstream is already congested, a WAF or firewall sitting behind the link can barely help legitimate traffic get through; if the link is still clear while the API is overloaded, application-layer controls are more appropriate.

## 3. Mechanism of service disruption: from source to bottleneck

A legitimate request travels from the client through the ISP, edge, router, firewall, and load balancer to the application. Abnormally high traffic can overload any one of those segments.

~~~mermaid
flowchart LR
    L[Legitimate users] --> I[Internet / ISP]
    M[Multiple unwanted traffic sources] --> I
    I --> B{Upstream link / peering has capacity?}
    B -- No --> X[Drop / queue before firewall]
    B -- Yes --> R[Router / edge]
    R --> F[Firewall / load balancer]
    F --> A[Application]
    X -. Impacts .-> L
~~~

**Three resource levels** must be distinguished:

- **Bandwidth (bits/s):** the bit rate arriving at a link, port, or transit service. A large volume of bytes can fill transmission capacity.
- **Packet forwarding capacity (packets/s):** a device must receive, look up, and forward each individual packet. A very large number of small packets can overload CPU/ASICs or queues even when bps has not reached the theoretical ceiling.
- **Flow/state processing capacity:** connection tables, NAT, intrusion prevention, and DPI features can become a bottleneck before a network port reaches its nominal bandwidth.

A device advertised with "high" throughput is not guaranteed to handle every mix of **small packets, IPS/TLS inspection features, connection counts, or complex policies** at the same speed. Sizing should be based on specifications for the **actual workload and configuration** rather than port speed alone.

### 3.1. Why dropping traffic after the bottleneck does not restore bandwidth

~~~text
High-volume traffic source
    -> provider network / office Internet link [ALREADY CONGESTED]
    -> enterprise firewall [DROP]
    -> application
~~~

A firewall can offload the **backend servers**, but the traffic has already consumed capacity on the link segment ahead of the firewall. To restore the ability to receive legitimate traffic, traffic must be **filtered, absorbed, or diverted** at an upstream point with sufficient capacity and an appropriate routing path.

### 3.2. Consequences for applications

- TCP handshakes fail or require repeated retransmissions.
- UDP responses are lost, disrupting real-time tasks.
- DNS, VPN, APIs, email, or other applications sharing the same link suffer cascading impacts.
- Health checks fail, causing load balancers or routing layers to trigger unintended failovers.
- Logs and telemetry may arrive delayed because the very network path sending logs is congested.

**Availability** is the directly impacted objective, but losing connectivity to IAM, DNS, backup, or SOC systems can make the incident substantially worse.

## 4. Traffic patterns commonly seen in volumetric DoS

Do not classify an incident from a single protocol alone. Observe **direction, bps, pps, source count, response state, target service, and overloaded resources**.

| Observed pattern | Why it can cause congestion | Points to verify |
|---|---|---|
| **UDP flood** | Large volume of datagrams toward a target/link; may span many ports and sources | Bps, pps, port distribution, whether traffic is accepted or dropped |
| **ICMP flood** | High volume of ICMP packets can consume link capacity or packet processing | Type/code, legitimate traffic needed for diagnostics/PMTU |
| **DNS reflection/amplification** | High volume of DNS responses sent to an address spoofed as the query source | Response-heavy DNS traffic, resolver activity, upstream spoofing controls |
| **Reflection via other UDP services** | Intermediate servers send responses to the victim based on spoofed source info | Protocol type, source addresses being reflectors, upstream filtering points |
| **High-intensity TCP traffic** | Can load bps/pps and state tables; some incidents lean toward protocol exhaustion | SYN/ACK ratios, conntrack, retransmits, backlog, and link utilization |
| **Many HTTP requests downloading large payloads** | Can load egress/origin and app; typically L7 but affects bandwidth | CDN cache, origin egress, URL/path, HTTP status, and request rate |

**Do not drop all ICMP as a knee-jerk reaction.** ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big supports Path MTU Discovery; Neighbor Discovery is required for IPv6 links. Filter by **type/code, source/destination, placement, and actual operational need** to avoid breaking legitimate networking.

## 5. Reflection, amplification, and source-address spoofing

These three concepts must be understood at a **defensive modeling level**, not as an attack-execution recipe.

**Source-address spoofing** occurs when an IP packet carries a source address that is not actually authorized for use on the originating path. In networks that allow traffic with spoofed source IPs to egress, a sender can cause other systems to send replies to the spoofed address.

**Reflection** is the redirection of reply traffic from an intermediate service toward a victim address, even though the victim never initiated the corresponding request. **Amplification** occurs when the volume of response traffic generated by the service is **significantly larger** than the triggering request under normal protocol/service behavior.

~~~mermaid
flowchart LR
    A[Source sending traffic with spoofed source IP] -->|Request to intermediate service| R[Responder service]
    R -->|Response to spoofed address| V[Victim / victim link]
    V --> X[Risk of ingress link congestion]
    N[Defensive controls] -. Egress anti-spoofing .-> A
    N -. Restrict responder service .-> R
    N -. Upstream filtering / scrubbing .-> V
~~~

**Signals to inspect:** response-heavy traffic, sources belonging to many intermediate servers, protocols/ports inconsistent with expected application flows, and a lack of correspondence between outbound queries and inbound responses in observed telemetry. However, **not seeing a query does not automatically prove reflection**: logs may be incomplete, paths may be asymmetric, or requests may traverse a path unseen by the sensor.

### 5.1. Multi-party defense

1. **Source network:** deploy **Source Address Validation / ingress filtering** to prevent packets with spoofed source IPs from leaving the network per RFC 2827 (BCP 38) and supplemental measures in RFC 3704 (BCP 84).
2. **Operators of potential responder services:** restrict unnecessary access, avoid exposing open services to arbitrary sources when unrequired; keep configurations and software updated.
3. **Target/victim network:** monitor abnormal traffic, coordinate with upstream or DDoS providers to filter before link saturation, and preserve out-of-band management and emergency communication paths.

For DNS, a **recursive resolver** should only serve authorized clients; never inadvertently operate an open resolver that can be abused. Public authoritative DNS must serve public queries according to its role and apply protections suited to that service type.

### 5.2. Limitations of IP-based blocking

A source IP observed in reflection traffic may belong to a **legitimate intermediate server**, not the party orchestrating the attack. Blocking all such IPs can block legitimate services. With IP spoofing or distributed botnets, short-lived IP lists also change rapidly. Decisions must rely on **protocol context, flow characteristics, customer policy, and upstream filtering capability**, not just source IP lists.

## 6. Measuring volumetric DoS: bps, pps, utilization, and service quality

### 6.1. Core metrics

| Metric | Unit | Question answered |
|---|---|---|
| **Ingress bitrate** | bits/s, Mbps, Gbps | How much data is entering the link/device? |
| **Packet rate** | packets/s, kpps, Mpps | How many packets must be processed per second? |
| **Utilization** | % of link capacity measured in the right direction | Which link segment is nearing saturation? |
| **Packet drop/discard** | packets/s or increasing counter | At which interface, queue, ACL, or pipeline are packets dropped? |
| **Error/retransmission** | packet errors, retransmits | Is packet loss or transmission error slowing TCP down? |
| **Connection attempts** | connections/s, SYN/s where relevant | Is there pressure on state tables or TCP handshakes? |
| **Concurrent states** | number of state/NAT table entries | Is firewall/load balancer capacity at risk of exhaustion? |
| **Service success rate** | % of successful requests/transactions | Can users still use the service? |
| **Latency and jitter** | ms, p95/p99 | How severely is legitimate access degraded? |

Two measurement formulas:

~~~text
bitrate (bps) = delta(received_bytes) * 8 / observation_seconds
packet_rate (pps) = delta(received_packets) / observation_seconds

utilization (%) = observed_bps / effective_link_capacity_bps * 100
~~~

Read **counter deltas**, not cumulative byte counts since device boot, to compute rates. Account for counter wraps/resets and sampled data. On full-duplex links, **measure ingress and egress separately**; do not blindly sum both directions to claim a single direction is saturated.

### 6.2. Nominal bandwidth is not equivalent to application capacity

A link with a given nominal speed can still run into trouble earlier due to shaping/policing, packets-per-second limits, queues, MTU, firewalls, IPS, or provider policies. Conversely, high link utilization during a legitimate software update **does not by itself prove DDoS**.

To pinpoint the **bottleneck**, compare:

- Traffic at an interface or peer ahead of the suspected point versus traffic behind it.
- Drops/discards, CPU, queues, and session tables on routers/firewalls.
- Service SLIs: DNS resolution, TCP handshake, TLS handshake, API success.
- Metrics observed by the **ISP or cloud provider** before traffic reaches the enterprise.

### 6.3. Capacity assessment example

Suppose an office Internet link has a contracted effective capacity of **500 Mbps**, and the edge device shows inbound traffic rising past this level alongside packet drops and failing legitimate connections. That is a sign of **link congestion**, not direct proof of attack origin. Coordinate with the ISP to inspect upstream statistics, distinguish legitimate vs. unwanted traffic, and apply controls where sufficient capacity exists.

Do not conclude that "if the firewall drops 100% of bad packets, the service will recover on its own": if the link is already congested ahead of the firewall, packet drops at the firewall **do not resolve** the upstream bottleneck.

## 7. Incident identification: distinguishing DDoS from legitimate traffic spikes

A **flash crowd** (legitimate users accessing concurrently due to news, a campaign, or an event) can produce a traffic spike looking very similar to a DDoS graph. Other causes include routing incidents, link cuts, firewall misconfigurations, faulty deployments, or an internal batch job consuming excessive bandwidth.

| Signal | May lean toward volumetric attack | May result from legitimate activity / other faults |
|---|---|---|
| Inbound bps/pps several times above baseline | Unusual traffic from many sources to rarely used IPs/ports | Marketing campaign, update rollout, backup, or release |
| Link/drops increasing | Bandwidth or packet forwarding pushed to limits | Faulty interface, misconfigured QoS, scheduled congestion |
| Abnormal protocol/port distribution | Many packets hitting unused services | New application or misrouted configuration |
| Unusually many source IPs and ASNs | Distributed sources or reflectors | CDN/proxy, regional customer growth |
| Request success rate drops | Legitimate flows suffering packet loss/timeout | Origin error, DNS, TLS, database, or deployment |
| WAF logs no corresponding traffic | Traffic is below L7 or bypassing WAF | Missing logging, caching, TLS pass-through, or broken pipeline |

**Do not rely on geography, IP reputation, or a single statistical pattern** to declare all requests malicious. Validate with multi-source telemetry, recent changes, business schedules, and service health.

### 7.1. Establishing a baseline

A baseline should capture **hourly/daily/weekly rhythms**, promotional peaks, traffic by service, by zone/ASN, inbound/outbound splits, and normal latency. Alert thresholds should combine:

1. **Known resource limits:** link capacity, pps forwarding, session tables.
2. **Deviation from baseline:** sudden spikes or sustained elevation over an appropriate time window.
3. **Real impact:** connection errors, packet drops, and degraded user-facing SLIs.

Alerting solely on "high bps" creates many false positives; alerting solely on "slow application" may detect too late once upstream is already congested.

## 8. Telemetry sources and observability limits

### 8.1. On routers and links

- **SNMP/interface counters** or device APIs: inbound/outbound byte/packet rates, discards, errors.
- **NetFlow, IPFIX, sFlow**: flow characteristics, protocol, IP/port, traffic distribution; sFlow may be sampled.
- **QoS/queue stats**: queue depth, shaping/policing drops, congestion counters.
- **BGP/route status**: path anomalies, peering issues, traffic engineering, and route consistency.

**Metrics downstream of a congested upstream link may underreport actual attack volume** because part of the traffic was dropped earlier. In that situation, enterprise-only reports are insufficient; metrics from the ISP/cloud/DDoS provider are required.

### 8.2. On firewalls, WAFs, and IDS/IPS

- Firewall: allow/deny counts, conntrack usage, new connection rate, hardware drops.
- WAF: HTTP request rate, rule matches, final action, 403/429 responses, response latency; **does not see UDP/ICMP floods**.
- IDS/IPS/NDR: traffic anomalies where sensors have visibility; if a sensor sits behind a congested link, it may miss the full wave of traffic.
- DNS: query/response rates, query errors, resolver saturation, and authoritative/recursive serving health.

### 8.3. On hosts and user experience

- OS network counters, application metrics, latency, and error rates.
- **Synthetic monitoring** from multiple authorized networks/locations to test real service reachability.
- Client telemetry and VPN/SSO health if the service depends on them.

**Never look only at "server CPU is still low" to conclude there is no DDoS**: traffic may be dropping before reaching the server.

## 9. Safe observation commands on Linux and monitoring systems

The following commands are for **authorized state measurement and diagnostics on your own assets**. They do not generate flood traffic and do not replace ISP/upstream dashboards.

~~~bash
# Inspect traffic and errors on a Linux interface (adjust eth0 for your environment)
ip -s link show dev eth0

# Observe connection counts and socket states on the host
ss -s

# View OS protocol counters
nstat -az

# View routing table and egress path to an authorized test destination
ip route

# Collect a bounded packet sample on an owned interface,
# paying attention to access rights and sensitive data in packet captures.
sudo tcpdump -ni eth0 -c 100 'ip or ip6'
~~~

If the host runs Prometheus Node Exporter, illustrative interface queries include:

~~~promql
# Inbound bit/s rate; replace device with the actual interface name
rate(node_network_receive_bytes_total{device="eth0"}[5m]) * 8

# Inbound packets/s rate
rate(node_network_receive_packets_total{device="eth0"}[5m])

# Rate of packets dropped at the interface
rate(node_network_receive_drop_total{device="eth0"}[5m])
~~~

These metrics **depend on the exporter and device naming**; do not assume every environment exposes these exact metrics or permissions. A single flow can be counted across multiple hops, so do not sum all interfaces and call the total "unique system traffic." In cloud environments, use provider traffic and DDoS mitigation metrics along with flow logs where supported.

**Privacy note:** packet captures may contain IP addresses, unencrypted payloads, or sensitive metadata. Capture only within authorized scope, limit packet count/duration, protect captured files, and follow evidence retention/deletion procedures.

## 10. Multi-layered defense architecture against volumetric DoS

The order of defense should start at a **location capable of absorbing/filtering traffic before it causes congestion**:

~~~mermaid
flowchart LR
    I[Internet traffic] --> U[ISP / upstream mitigation]
    U --> S[Scrubbing or cloud DDoS protection]
    S --> E[Anycast edge / CDN / load balancer]
    E --> F[Firewall / ACL / IPS]
    F --> A[Origin / API / DNS service]
    E -. Edge metrics .-> O[SOC / NOC]
    F -. Flow logs .-> O
    A -. Availability metrics .-> O
    U -. Traffic / mitigation telemetry .-> O
~~~

| Layer | Protective capability | Limitations / considerations |
|---|---|---|
| **ISP/upstream filtering** | Processes or restricts traffic ahead of the enterprise ingress | Requires coordination procedures, policies, and service agreements |
| **Scrubbing center / DDoS protection** | Analyzes, drops unwanted traffic, and forwards "clean traffic" to the destination | Depends on capacity, diversion method, latency, and return path |
| **Anycast** | Distributes traffic across multiple points of presence via routing | Does not guarantee every PoP has enough capacity; BGP/routing may be asymmetric |
| **CDN/cache** | Absorbs requests and reduces origin load for cacheable content | Does not handle arbitrary UDP/ICMP; uncached APIs and origin bypass remain risks |
| **Network ACL/firewall** | Blocks unauthorized traffic to downstream subnets/assets | Placed behind a congested link, it cannot save upstream bandwidth |
| **WAF/rate limit** | Blocks abnormal HTTP/API requests and L7 abuse | Not the primary control for volumetric UDP/ICMP floods or upstream congestion |
| **IDS/IPS/NDR** | Detects abnormal patterns and assists response | Sensors have throughput limits, visibility constraints, and false positives/negatives |
| **Application infrastructure** | Caching, quotas, timeouts, graceful degradation, and scaling | Cannot substitute for network protection; scaling has cost and capacity limits |

### 10.1. Defense in depth does not mean every layer does the same job

A WAF may see HTTP requests after TLS termination, whereas an L3/L4 firewall sees IP/port/protocol. IDS/IPS observes its specific placement point. Segmentation, VPN, and IAM protect **origins and the management plane** from unauthorized access paths. To handle volumetric DoS, prioritize **upstream capacity** and then rely on the remaining layers to keep the environment stable.

## 11. Scrubbing centers and traffic diversion

**Scrubbing** is the process of routing traffic through high-capacity infrastructure to classify, drop, or throttle unwanted traffic and forward the remaining traffic to the target service.

There are two typical models:

- **Always-on:** traffic continuously traverses the protection infrastructure; advantageous for continuous detection/mitigation, in exchange for routing design requirements, cost, latency, and provider dependency.
- **On-demand:** traffic is diverted only when triggered by thresholds, alerts, or operational decisions; can lower normal-state costs, but requires managing **activation time, route convergence, and state**.

### 11.1. Items to verify before relying on scrubbing

1. **Diversion path:** route/BGP, DNS, or cloud-specific mechanisms; verify which traffic is diverted and who is authorized to trigger it.
2. **"Clean traffic" path:** protected link from scrubbing back to origin, potentially over a tunnel or private link; verify MTU, bidirectional routing, NAT, and anti-spoofing.
3. **IP/protocol scope:** does the provider protect the entire prefix, individual IPs/services, UDP/ICMP, or only HTTP?
4. **Source and identity preservation:** is the real client IP preserved across proxies/tunnels; could rate-limit rules inadvertently key on the scrubbing provider's IP?
5. **Application impact:** do health checks, session affinity, TCP connection resets, TLS, API gateways, or VPNs behave differently under rerouting?
6. **Limits and cost:** bps/pps capacity, fair-use policies, activation SLA, log retention, and telemetry access rights.
7. **Failure mode:** if the scrubbing provider or tunnel fails, is there an approved fallback plan?

Never treat "we have an anti-DDoS contract" as sufficient proof. Conduct **activation drills**, measure end-to-end, and verify legitimate traffic and rollback.

## 12. Defensive network traffic-engineering techniques

### 12.1. Upstream ACLs or traffic-characteristic filtering

When traffic clearly does not belong to any offered service, the NOC/ISP can design **filters by protocol, port, destination, or flow characteristics** close enough to the source or ahead of the congested link. Scope must be defined carefully, as blocking a common protocol can break legitimate applications.

### 12.2. Rate limiting and traffic policing

Rate limiting can help when unwanted traffic is relatively distinct and the **policing point still has sufficient processing capacity**. However, policing immediately behind an already saturated link does not cure upstream congestion; thresholds set too low may favor attackers over real users or generate false positives.

Do not apply one static threshold across all services, because DNS, VPN, API, streaming, and software-update traffic have very different profiles.

### 12.3. BGP Flow Specification and upstream policies

**BGP Flow Specification (FlowSpec)** can distribute traffic filtering rules across authorized routers/domains per RFC 8955 (IPv4) and related mechanisms. This is an **operational tool for network operators/owners**, not an arbitrary block command broadcast to the Internet. Deployment must control **policy acceptance sources, validation, propagation scope, actions, and rollback**, because an erroneous policy can cause widespread service disruption.

### 12.4. Remote Triggered Black Hole (RTBH)

**Blackholing** intentionally drops traffic toward a specific destination/prefix upstream or at a configured point. It can protect the **rest of the infrastructure** when bad traffic cannot be separated from good traffic, but it **also drops legitimate traffic to the blackholed destination**. Thus RTBH is a **high-tradeoff damage-containment measure**, not a way to restore availability for the targeted service.

When considering a blackhole: define the IP scope, business impact, approver, withdrawal criteria, time limit, and how service health will be verified after removing the blackhole.

## 13. DNS, UDP services, and shared infrastructure availability

### 13.1. DNS is both a dependency and a target

When authoritative DNS or recursive resolvers become overloaded, users may be unable to reach systems even while web origins remain healthy. DNS is also one of the protocols that can be abused in reflection/amplification if services and source networks are insecurely configured.

Appropriate measures may include:

- **Authoritative DNS:** deploy distributed/Anycast infrastructure with appropriate upstream protection; monitor response rate, error rate, query latency, and multi-region availability.
- **Recursive DNS:** restrict authorized clients; avoid unintended open resolvers and monitor anomalies.
- **DNS Response Rate Limiting (RRL)** on supporting products suited to authoritative roles can reduce certain abuse patterns; evaluate false positives and legitimate DNS traffic.
- **DNS security and routing changes:** manage records, TTLs, and DNS/CDN migration procedures, keeping in mind that **DNS failover does not automatically ensure** traffic is filtered or the origin is no longer publicly exposed.

### 13.2. Do not break network control protocols while filtering

During UDP/ICMP incidents, operators may be tempted to block all UDP or ICMP. That can break **DNS, UDP-based VPNs, real-time applications, Path MTU Discovery, and IPv6 functions**. Policies must be based on service, source/destination, interface, ICMP type/code, and state, coordinated with application owners.

## 14. Cloud, CDN, VPN, and network segmentation in DDoS defense

### 14.1. Internet-facing services in the cloud

Cloud platforms can provide distributed edges, DDoS protection services, load balancing, and logs. However, **verify the exact protection scope**: public IP/hostname, protocol, region, network tier, resource type, and real traffic scenarios. Never assume a resource "in the cloud" automatically has DDoS protection across every path.

When placing a website behind a CDN/WAF:

- Block **direct-to-origin traffic** via security groups/ACLs, private networking, and edge-to-origin authentication where feasible.
- Ensure **all public hostnames and IPv4/IPv6 addresses** requiring protection pass through the intended control point.
- Measure **upstream traffic and origin traffic** separately to quantify how much is absorbed at the edge.
- Account for non-HTTP traffic—such as VPN, DNS, UDP services, or proprietary protocols—since they may bypass the CDN.

### 14.2. VPN and partner connections

A VPN gateway can be impacted if its public IP or upstream link is congested. An encrypted tunnel **does not inherently protect against volumetric DoS**, and simply increasing licensed VPN client capacity will not fix an upstream link issue. Consider redundant access paths, identity/MFA controls, restricting access to management subnets, DDoS resilience of VPN endpoints, and out-of-band communication procedures.

### 14.3. Segmentation, Wi-Fi, and internal networks

Subnet segmentation, VLANs, ACLs, and microsegmentation help **contain blast radius** and prevent lateral movement, but they **do not reclaim saturated Internet bandwidth**. Inside a LAN, a high-volume internal source can also congest uplinks, Wi-Fi airtime, or switches; apply NAC, QoS, source-device detection, and access/distribution-layer policies.

If evidence indicates the source lies inside the internal network, investigate endpoints/IoT, guest Wi-Fi, and switching loops or broadcast misconfigurations before assuming an Internet DDoS.

## 15. Reference architecture and responsibility matrix

Assume an enterprise operates a **public website, API, authoritative DNS, and administrative VPN**. Internet ingress to the data center has limited capacity, while web services can sit behind a CDN/WAF and VPN traffic goes to a dedicated gateway.

~~~mermaid
flowchart TB
    U[Internet users] --> I[ISP / Upstream]
    T[Abnormal traffic] --> I
    I --> S[Upstream scrubbing / DDoS provider]
    S --> C[Anycast CDN + WAF for Web/API]
    S --> G[Appropriate DNS/VPN protection path]
    C --> F[Cloud / DC network policy]
    F --> W[Private Web/API origin]
    F --> D[(Private database)]
    G --> V[VPN gateway / Authoritative DNS]
    V --> M[Management network with IAM / MFA]
    I -. Link metrics .-> N[NOC / SOC]
    S -. Mitigation event .-> N
    C -. WAF events .-> N
    F -. Flow logs .-> N
    W -. Availability metrics .-> N
    V -. Service metrics .-> N
~~~

This diagram is an **architectural illustration**, not an implication that DNS and VPN share the exact same filtering infrastructure: each service must be protected according to its protocol, addressing, and actual contracts.

| Zone / component | Role | Owner and required telemetry |
|---|---|---|
| **ISP/upstream** | Observes traffic ahead of ingress and applies filtering/diversion per agreement | NOC + ISP: bps/pps, peering, activation time |
| **Scrubbing / DDoS provider** | Absorbs/filters traffic and forwards clean traffic | Network Security + provider: pre/post traffic, mitigation actions |
| **CDN/WAF** | Serves cached content and mitigates HTTP request abuse | AppSec/SRE: edge requests, final WAF actions, origin hits |
| **Firewall/VPC/subnet** | Prevents direct-origin access and enforces network zones | Network/SecOps: routes, ACLs, flow logs, NAT |
| **Web/API/DNS/VPN** | Delivers legitimate functionality, authn/authz, and availability | Service owner/SRE: error rate, latency, health, dependencies |
| **SOC/IR** | Correlates signals, drives incident decisions, preserves evidence | SOC/Incident commander: timeline, tickets, decisions |

### 15.1. Measurable design objectives

Instead of merely writing "has DDoS protection," specify:

- Which **services/public IPs/hostnames** are covered within protection scope.
- Which **traffic types/protocols** are protected and which are unsupported.
- Expected bottlenecks and **measurement points** for both enterprise and provider.
- Contracted diversion/activation times (if any), impact on user SLIs, and rollback paths.
- Who has authority to coordinate with the ISP, modify DNS/routing, alter WAF policies, or approve a blackhole.
- Alert thresholds and criteria for ending mitigation based on operational data.

## 16. Volumetric DDoS response runbook

### Phase 0 — Pre-incident preparation

1. **Inventory:** public IPs, organization-owned ASNs/prefixes, DNS, CDN, WAF, VPN, ISPs, cloud resources, BGP/routes, circuits, and dependency maps.
2. **Baselines and alerts:** bps/pps/drops/errors/SLIs per service and link, including legitimate peak hours.
3. **Emergency contacts:** SOC/NOC/SRE, ISP, DDoS provider, incident management, and personnel authorized to change routing/blackhole.
4. **Protection posture:** confirm always-on vs. on-demand, which services are covered, activation procedures, and log retention.
5. **Safe testing:** tabletop exercises or provider-approved tests without self-generating congestion traffic.
6. **Service continuity options:** caching, status page, out-of-band communication channels, critical-feature prioritization, and tested fallbacks.

### Phase 1 — Detection and confirmation

Confirm an **availability incident** (user timeouts, DNS errors, VPN connection failures), then inspect **upstream + interface + service** data. Correlate start time with system changes, business campaigns, media events, or ISP faults.

**Minimum evidence:** timeframe, affected IPs/services, inbound bps/pps across measurement points, drops/latency, protocol distribution, and legitimate transaction failure rate. If upstream telemetry is missing, document the gap and request provider assistance.

### Phase 2 — Triage and bottleneck identification

| Question | If "Yes" | Response direction |
|---|---|---|
| Is the link/ISP saturated ahead of the firewall? | High bps/pps/drops confirmed upstream | Activate filtering/scrubbing **before the bottleneck** |
| Is the link fine, but firewall state tables are exhausted? | Abnormal conntrack/NAT/state metrics | Adjust state protections, offload traffic, and coordinate upstream |
| Is the link fine, but the API is overloaded? | HTTP request/CPU/database latency spikes | WAF/API rate limiting, caching, and application tuning |
| Is DNS unresponsive? | Authoritative/recursive DNS failing or overloaded | Coordinate with DNS provider/Anycast, check resolvers and dependencies |
| Is an internal subnet/Wi-Fi congested? | LAN uplink/airtime overused | Isolate internally, apply NAC/QoS, and address the source |

**Note:** a single incident may match multiple rows simultaneously; prioritize actions relieving the highest-impact bottleneck without neglecting other layers.

### Phase 3 — Mitigation coordination

1. Provide the ISP/DDoS provider with **timestamps, target assets, observed metrics, and impact level**, not just "we are under DDoS."
2. Activate or tune **scrubbing/edge filtering** per runbook and contract, ensuring legitimate traffic retains a valid path.
3. When filtering by protocol/destination, assess affected **legitimate services** (DNS, required ICMP, UDP VPN, APIs, health checks).
4. For web services, use WAF/CDN/rate limiting **if** traffic reaches the HTTP edge; do not treat them as substitutes for upstream filtering.
5. When applying routing changes or blackholing, require **proper authorization**, minimal scope, and a rollback plan.
6. Preserve management paths and monitoring; keep the incident channel updated so teams do not push conflicting changes simultaneously.

### Phase 4 — Effectiveness verification and recovery

Compare **pre/post-mitigation traffic**, filtering effectiveness, packet drops, latency, error rates, DNS/VPN availability, and real user experience. Do not declare the incident resolved simply because bps dropped on the enterprise interface: legitimate traffic might have been blocked too.

Once traffic stabilizes over an appropriate observation window, progressively withdraw emergency policies, route changes, or blackholes; keep monitoring for **rebound**, ensuring routing, DNS, ACLs, and logging return to the desired baseline state.

### Phase 5 — Post-incident review

Document the timeline, evidence sources, impact scope, decisions made, mistakes/false positives, costs, and residual risks. Update playbooks, threat models, alert thresholds, capacity plans, and drills. Explicitly record **which emergency configurations remain active** so they do not become long-term weaknesses.

~~~mermaid
flowchart TD
    A[Availability and traffic alert] --> B[Compare baseline and recent changes]
    B --> C{Where is the primary bottleneck?}
    C -- Upstream / link --> D[ISP / scrubbing / pre-link filtering]
    C -- Firewall state --> E[State protections + legitimate source controls]
    C -- HTTP / API --> F[CDN / WAF / API quotas]
    C -- LAN --> G[NAC / QoS / internal remediation]
    D --> H[Measure user SLIs and post-mitigation traffic]
    E --> H
    F --> H
    G --> H
    H --> I{Availability restored without collateral blocks?}
    I -- No --> C
    I -- Yes --> J[Withdraw emergency policies + postmortem]
~~~

## 17. Two classic analysis scenarios

### Scenario A — Data center website congested ahead of the firewall

**Symptom:** website, internal DNS, and VPN all time out; application CPU is low; firewall logs rise, yet the enterprise interface only measures a capped inbound rate. The ISP reports a massive traffic spike toward the public prefix with drops on the upstream link.

**Analysis:** multiple services are impacted together and the bottleneck sits ahead of the firewall. Changing firewall rules at the data center may offload servers, but it will not free the link. Coordinate with the ISP/DDoS provider to filter/divert upstream; verify the clean-traffic return path to the data center, especially return routing and MTU if tunnels are used.

**Recovery criteria:** users across different networks can reach the service; link packet drops subside; DNS/VPN checks pass; the system is not mistakenly blackholed; service SLIs recover.

### Scenario B — Product launch mistaken for DDoS

**Symptom:** CDN and origin receive heavy traffic, request rates surge in line with a launch event, and some APIs slow down. However, upstream links still have headroom; authenticated request success rate is high, and business metrics grow proportionally.

**Analysis:** likely a **flash crowd** combined with a backend bottleneck rather than a volumetric DDoS. Inspect origin capacity, cache hit ratio, connection pools, and databases; adjust caching and customer quotas while avoiding broad blocks on geographic regions or NAT IPs serving real users.

**Lesson:** prioritize **evidence of source, bottleneck, and impact** over a sudden spike on a traffic chart.

### Scenario C — WAF reports no anomalies while DNS stops working

**Symptom:** API and website become unreachable by domain name in several regions; WAF logs show low request volumes, and the origin and database are healthy. Authoritative DNS records a sharp surge in query volume and errors.

**Analysis:** an HTTP WAF does not see DNS traffic. Check authoritative DNS, DNS provider/Anycast, service-specific rate limiting, and upstream capacity. Once DNS is protected, verify both IPv4/IPv6, multiple regions, and TTL/caching rather than assuming silence in WAF logs means no incident exists.

## 18. Testing and drills without generating real attacks

**Never self-generate floods, test amplification/reflection against public services, or "stress test" provider networks without explicit authorization.** Defensive designs can be validated far more safely:

1. **Tabletop exercises:** simulate bps/pps telemetry, alerts, and scenarios where the ISP requests a blackhole decision.
2. **Configuration reviews:** verify asset scope, routing, scrubbing contracts, origin ACLs, log sources, and contact lists.
3. **Failover in test environments:** validate authorized failover paths, checking DNS, tunnels, MTU, API latency, and rollback.
4. **Bounded traffic replay in an isolated lab:** use small, synthetic/approved traffic only to verify parsers, dashboards, alerts, and rules without creating real congestion.
5. **Synthetic availability checks:** run from organization-controlled vantage points at safe frequencies to verify user paths.
6. **Log-pipeline failure drills:** verify whether NOC/SOC detect telemetry loss and know how to obtain alternate metrics from the ISP/provider.

### Defense verification matrix

| Test | What must be proven | Evidence |
|---|---|---|
| T-01 | Correct assets/public IPs are within anti-DDoS scope | Provider scope, inventory, architecture |
| T-02 | Mitigation contacts can be reached and activated by authorized staff | Contact list, ticket rehearsal, response time |
| T-03 | Dashboards display pre- and post-filtering traffic | ISP/scrubbing and origin metrics |
| T-04 | Origin cannot be reached directly bypassing intended paths | Routes, firewall policies, authorized reachability tests |
| T-05 | Blocking a risky protocol does not break required DNS/VPN/ICMP | Dependent app list and allow/deny test results |
| T-06 | Emergency route/policy rollback plan exists | Drill records, configs, and owners |
| T-07 | SOC detects log loss or ingestion lag | Telemetry coverage dashboard, alert tests |
| T-08 | After mitigation, legitimate services recover | Synthetic availability, error rates, latency, DNS/VPN tests |
| T-09 | Operations team knows when **not** to blackhole | Business-impact scenarios and approval decisions |
| T-10 | Post-incident review produces trackable improvement actions | Improvement tickets, owners, completion criteria |

## 19. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "A strong firewall prevents volumetric DoS." | If the upstream link saturates before the firewall, filtering/absorption is needed **upstream**. |
| "A WAF solves all DDoS." | WAFs mainly inspect HTTP/L7; volumetric UDP/ICMP and ISP congestion require corresponding network capacity. |
| "A sudden traffic spike is definitely an attack." | It could be a flash crowd, backup, batch job, or routing issue; check baselines and impact. |
| "If bps hasn't reached port speed, the network isn't congested." | Devices can exhaust pps, state, or queue limits, or hit QoS/policing caps. |
| "Blackholing will restore the service." | Blackholing drops legitimate traffic to the target too; it is a damage-containment tradeoff. |
| "Blocking all ICMP/UDP is safer." | Can break DNS, VPN, PMTUD, and IPv6; evaluate protocols/types by operational need. |
| "Low firewall logs mean low attack traffic." | Upstream may drop traffic before the sensor; obtain ISP/provider telemetry. |
| "Every source IP in a reflection incident is an attacker." | Many IPs belong to reflectors; understand source spoofing models. |
| "If DNS points to a CDN, the origin is automatically protected." | Origin IPs/routes/hostnames can be reached directly; enforce network/origin policies. |
| "DDoS absorbed means users have no errors." | Measure legitimate success rate, false positives, latency, and dependency health. |
| "Being in the cloud guarantees full DDoS protection." | Protection level depends on resource type, protocols, service tier, and proper configuration. |
| "Server-side rate limiting saves a saturated Internet uplink." | Limiting behind the link does not reclaim capacity already consumed upstream. |

## 20. Readiness and operations checklist

- [ ] Assets classified: websites/APIs, DNS, VPN, public IPs/prefixes, ISPs/circuits, cloud, and dependencies.
- [ ] Traffic path diagrammed with **bottlenecks** identified before/after firewalls, CDNs, and scrubbing.
- [ ] **bps, pps, drops, state, errors, and user-facing availability** monitored per service.
- [ ] Baselines established covering peak hours and legitimate business events.
- [ ] Telemetry available from **ISP/upstream**, not solely internal servers or firewalls.
- [ ] Provider contact and mitigation activation procedures aligned with contracts.
- [ ] Correct IP/protocol/region scope and DDoS provider capacity verified.
- [ ] Upstream filtering, scrubbing, Anycast/CDN mechanisms, and activation triggers documented.
- [ ] BGP/policy runbooks maintained by authorized staff; blackholes used only with full impact awareness.
- [ ] Origin bypass prevented via routing, security groups/ACLs, connection authentication, and IPv4/IPv6 checks.
- [ ] Essential DNS, VPN, ICMP/ICMPv6, health checks, and support services preserved.
- [ ] WAF/rate limiting combined for HTTP abuse without treating them as upstream mitigation replacements.
- [ ] DNS, IDS/IPS, firewall, VPN, and cloud monitoring correlated with user experience metrics.
- [ ] Out-of-band communication, rollback, and emergency policy withdrawal plans in place.
- [ ] Recovery criteria based on **successful legitimate traffic**, not merely reduced traffic volume.
- [ ] Residual risk assessment, approval authority, and post-incident actions defined.
- [ ] Safe drills conducted without generating real congestion traffic or abusing third-party systems.

## 21. Self-check questions

**1. What distinguishes volumetric DoS from application-layer DoS?**  
Volumetric DoS targets traffic transmission/forwarding capacity (bps/pps) as the main bottleneck; application-layer DoS can overload CPUs, workers, databases, or business logic with relatively modest request rates.

**2. Why can't an office firewall recover an already saturated Internet uplink on its own?**  
Because unwanted traffic has already consumed bandwidth on the upstream segment before reaching the firewall. Traffic must be filtered, diverted, or absorbed ahead of the bottleneck.

**3. How do bps and pps convey different information?**  
bps measures bit rate; pps measures how many packets must be processed per second. High pps of small packets can overload devices even before bps hits nominal limits.

**4. How do reflection and amplification relate to spoofing?**  
When packets with spoofed source addresses can leave a network, intermediate services send replies toward the victim. Amplification makes response volume larger than the request. Defenses include source-address validation, restricting abusable services, and upstream filtering.

**5. If a WAF logs few requests while users cannot reach the service, what should you check?**  
Check DNS, VPN, upstream links, packet drops, routing, cloud/CDN, logging coverage, and non-HTTP traffic; a WAF only sees requests that traverse and are logged by it.

**6. Should RTBH be viewed as service recovery or damage containment?**  
Primarily **damage containment**, because blackholing drops legitimate traffic to the target as well. It requires owner approval, minimal scope, and a withdrawal plan.

**7. Is a sharp spike on an inbound traffic graph enough to conclude a DDoS attack?**  
No. Verify legitimate changes, baselines, traffic distribution, bottlenecks, routing paths, and impact on user SLIs.

**8. Why shouldn't all ICMPv6 be blocked to stop volumetric traffic?**  
ICMPv6 carries messages essential to IPv6, such as on-link Neighbor Discovery and Packet Too Big for PMTU. Over-blocking breaks legitimate connectivity.

**9. What measure helps prevent your own network from being abused as a source of spoofed-address traffic?**  
Source Address Validation / anti-spoofing at the network edge per BCP 38/BCP 84, combined with proper routing and authorized prefix/source policies.

## 22. References

- [RFC 4732 — Internet Denial-of-Service Considerations](https://www.rfc-editor.org/rfc/rfc4732): characteristics and architectural considerations for maintaining service availability under DoS.
- [RFC 2827 / BCP 38 — Network Ingress Filtering](https://www.rfc-editor.org/rfc/rfc2827): preventing traffic carrying spoofed source addresses.
- [RFC 3704 / BCP 84 — Ingress Filtering for Multihomed Networks](https://www.rfc-editor.org/rfc/rfc3704): extending source-address validation for multihomed networks.
- [RFC 5358 — Preventing Use of Recursive Nameservers in Reflector Attacks](https://www.rfc-editor.org/rfc/rfc5358): configurations reducing open recursive DNS abuse risk.
- [RFC 8955 — Dissemination of Flow Specification Rules](https://www.rfc-editor.org/rfc/rfc8955): BGP FlowSpec for IPv4 and operational prerequisites.
- [RFC 8201 — Path MTU Discovery for IPv6](https://www.rfc-editor.org/rfc/rfc8201): requirements for ICMPv6 Packet Too Big and PMTU.
- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): organizing incident response and continuous improvement.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): governing, protecting, detecting, responding to, and recovering from cybersecurity risks.

**Key takeaway:** Volumetric DoS is a problem of **link availability and traffic-processing capacity**, not simply "bad" packets a firewall can drop. Effective defense starts by **identifying the bottleneck**, measuring **bps/pps and user experience**, coordinating **ISP/upstream, scrubbing, and cloud/edge**, closing bypass paths to the origin, and verifying that **legitimate traffic actually recovers** after every mitigation decision.
