# DNS amplification: traffic reflection mechanics and DDoS defense design

## 1. What is DNS amplification?

**DNS amplification** is a form of **Distributed Denial of Service (DDoS)** in which DNS infrastructure is abused to generate **reply volumes much larger than the triggering requests**, overwhelming a target system with excess data and degrading availability. The common pattern is **DNS reflection/amplification**: threat actors do not send all traffic directly to the victim; instead, DNS servers return responses to a **spoofed source IP address**.

To understand it accurately, separate two concepts:

- **Reflection:** response traffic from an intermediate server is directed to the victim instead of the true requester. Over UDP, this happens when the originating network permits **IP source address spoofing**.
- **Amplification:** the size or volume of the reply exceeds the size or volume of the request sent by the attacker, creating resource asymmetry.

These two phenomena often appear together yet are **not identical**. A DNS service can be flooded directly without reflection; conversely, DNS replies can be reflected via spoofing with minimal amplification. **DNS amplification DDoS** typically combines reflection, amplification, and numerous DNS responders to overwhelm link bandwidth or packet-processing capacity.

### Security objective impacted

Within the **CIA** triad (*Confidentiality, Integrity, Availability*), this attack primarily threatens **Availability**. A service protected by TLS, user authentication, and encrypted data still goes offline if its network link saturates.

**Example:** a web server remains healthy with low CPU utilization, yet the uplink ahead of the firewall is flooded with unsolicited UDP DNS responses unrelated to the web application. Legitimate users fail to load pages due to packet loss and rising latency. Resolving this demands controls **at the upstream/ISP or DDoS mitigation provider**, not extra web server capacity.

## 2. Essential DNS background

The **Domain Name System (DNS)** maps domain names to resource records such as IPv4/IPv6 addresses and operational metadata. DNS servers serve distinct roles and do not grant uniform access to everyone.

| Component | Typical role | Risk-assessment significance |
|---|---|---|
| **Stub resolver** | Client-side component sending queries to a configured resolver | Typical legitimate client query origin |
| **Recursive resolver** | Resolves names on behalf of clients using caching | If open to arbitrary Internet recursion, risks abuse |
| **Authoritative DNS server** | Provides authoritative answers for hosted zones | Must answer public queries for public domains; can be abused as a reflector |
| **Forwarder** | Forwards queries to an upstream resolver | Query access controls and upstream capacity affect abuse risk |
| **DNS cache** | Caches records per TTL to reduce repeated lookups | Reduces backend load, yet does not stop reflected responses |
| **DNS over UDP** | Datagram queries/responses, typically UDP/53 | Lacks a TCP-style connection handshake verifying the source |
| **DNS over TCP** | DNS over TCP streams, typically TCP/53 | Needs proper support; handshakes curb UDP-style spoofed reflection |
| **DoT/DoH** | Encrypted DNS over TLS/HTTPS per specification | Protects query privacy, does not automatically prevent all DoS |

DNS carries far more than `A` and `AAAA` records:

- `NS` identifies authoritative nameservers for a zone.
- `MX` specifies mail exchange servers.
- `TXT` carries text data used across various protocols and verifications.
- `CNAME` defines canonical name aliases.
- `DNSKEY`, `DS`, `RRSIG`, and related records support **DNSSEC**.

DNS message sizes vary by query type, record counts in the answer, EDNS(0), DNSSEC signatures, and server response behavior. **Not every DNS query produces a large response.**

### 2.1. Why UDP is involved

Traditional DNS queries favor UDP for low overhead and fast handling. UDP **does not establish a session via a mandatory handshake** prior to sending datagrams. Consequently, if a network lets packets carrying a **spoofed source IP** egress to the Internet, a DNS server receiving the packet sends its reply toward that spoofed IP.

A DNS server generally cannot tell from one isolated UDP datagram whether the source IP belongs to the actual sender. This is why source-address filtering at the **originating network** is critical. Still, UDP is not an "inherently malicious protocol"; most legitimate DNS resolution relies on it smoothly.

## 3. DNS reflection/amplification model

The **conceptual** diagram below shows the relationship between spoofed traffic emitters, intermediate DNS servers, and the impacted target. This is a defensive analysis model, **not instructions for generating attack traffic**.

```mermaid
flowchart LR
    A["Spoofed-IP traffic source"] -->|"DNS query with unverified source IP"| R1["DNS server A"]
    A -->|"Similar query"| R2["DNS server B"]
    A -->|"Similar query"| R3["DNS server C"]
    R1 -->|"DNS response"| V["Impacted network / service"]
    R2 -->|"DNS response"| V
    R3 -->|"DNS response"| V
    ISP["Originating network running source validation"] -. "Curbs IP spoofing" .-> A
    PRO["ISP / DDoS scrubbing / CDN"] -. "Sheds load upstream" .-> V
```

Role breakdown:

1. **Originating source:** generates packets bearing a source IP that does not match the true sender; primary defense is **source address validation** at this network.
2. **DNS reflector:** replies to the source IP inside the received datagram; may be a misconfigured resolver or a public authoritative server.
3. **Victim:** the IP or network receiving unsolicited DNS responses not initiated by its own applications.
4. **Intermediate transit:** carriers, gateways, and DDoS scrubbing tiers traversed by the traffic.

In this model, the victim does not need to operate a DNS service. An HTTPS-only website can still be the target of reflected UDP DNS traffic.

### 3.1. Differences from legitimate DNS queries

When a genuine client requests resolution, the client/resolver holds **query context** and expects a matching reply. In reflection:

- The target host or network often has **no matching outbound DNS query**.
- Inbound traffic carries high volumes of DNS responses from diverse DNS server IPs.
- Response characteristics, timing, and volume diverge sharply from normal DNS usage.
- Replies may hit ports or IPs that the affected application **never uses for legitimate DNS**.

Never conclude from a single indicator. Busy legitimate resolvers also receive heavy response volumes during peaks, NAT complicates session correlation, and some internal services legitimately receive DNS traffic. Correlate **request history, flow metadata, resolver configs, and baselines**.

## 4. Amplification factor: measuring accurately

**Amplification factor (AF)** is the ratio of response to request size, and must always specify **which protocol layer's bytes are counted**. A simple DNS payload definition:

```text
AF_payload = DNS_response_payload_bytes / DNS_query_payload_bytes
```

If a DNS query carries a 70-byte payload and its reply carries a 1,400-byte payload:

```text
AF_payload = 1,400 / 70 = 20
```

These are **synthetic training numbers**, not fixed constants for DNS or forecasts for any specific incident.

### 4.1. Counting real bytes on the wire

DNS payload sizes alone understate real network bandwidth:

- **UDP headers** and **IP headers** add overhead.
- IPv4 and IPv6 header sizes differ; extension headers add more bytes.
- Link-layer framing (Ethernet, VLANs, tunnels) incurs additional overhead.
- EDNS(0) and protocol options alter datagram sizes.
- IP fragmentation splits large messages into **multiple packets**, raising packet rates and fragment-loss risks.
- Mirroring/NAT placement and measurement tools can count byte boundaries differently.

Therefore:

**DNS-payload AF ≠ IP-byte AF ≠ on-the-wire AF.**

Whenever stating a ratio, document the sample, byte definition, and time window. During DDoS response, prioritize **bps and pps at the congested link**, paired with actual router/firewall capacity and DNS logs.

### 4.2. Defensive quantitative example

Suppose an authorized lab measurement records inbound **DNS response traffic** averaging 1,000 packets/sec, each IP packet 1,400 bytes long:

```text
Approximate IP throughput
  = 1,000 packets/s × 1,400 bytes/packet × 8 bits/byte
  = 11,200,000 bits/s
  ≈ 11.2 Mbit/s
```

This unit conversion simply aids reading dashboards. In practice, add link-layer overhead for physical bandwidth, separate averages from bursts, and check whether links or packet processors are saturating.

**Distinguish:**

- **Bandwidth saturation:** total bps exceeds link capacity.
- **Packet-processing saturation:** pps exceeds device forwarding capacity, which can occur even below max bps.
- **State/resource exhaustion:** table, CPU, queue, or service limits are reached regardless of raw bandwidth.

A DNS amplification defense focused only on AF without evaluating **paths, bps, pps, and upstream absorption** misses the decisive factors.

## 5. Factors producing large DNS responses

Amplification potential depends on query/response encoding and DNS server configuration. Common factors include:

| Factor | Effect on size or behavior | Defensive evaluation needed |
|---|---|---|
| **Multiple records in answer** | Replies grow much larger than short queries | Legitimate record sets, zone hygiene, load levels |
| **DNSSEC** | Records/signatures like RRSIG and DNSKEY enlarge some responses | Keep DNSSEC validation; optimize sizes and sensible UDP limits |
| **EDNS(0)** | Lets client/server negotiate UDP payload sizes above legacy DNS caps | Advertised buffer size, fragmentation, TCP fallback |
| **Additional section** | Extra records lengthen responses | Authoritative config and compatibility needs |
| **Overly open recursive server** | Accepts external clients and fetches external data on their behalf | Recursion ACLs, client rights, rate limits, monitoring |
| **Public authoritative DNS** | Must answer diverse Internet queries, including legitimate large ones | Tuned RRL, DNS Cookies if supported, upstream capacity |

### 5.1. What role does EDNS(0) play?

**EDNS(0)** (RFC 6891) extends DNS via option mechanisms, including advertising the UDP payload size a receiver can accept. EDNS(0) enables modern DNS features, not DDoS. However, where networks permit spoofed source IPs, larger UDP replies raise receiver cost.

Safe design balances:

- Avoid advertising UDP sizes exceeding reliable path transport limits.
- Support **fallback and DNS over TCP** per operational requirements.
- Monitor **fragmentation/PMTU**, timeouts, and retry rates.
- Preserve compatibility with DNSSEC and legitimate large record sets.

**Never arbitrarily disable EDNS(0)** or block DNS over TCP, as doing so breaks legitimate name resolution, especially for DNSSEC and large answers.

### 5.2. DNSSEC: integrity protection, not a DDoS control

**DNSSEC** lets resolvers verify DNS data authenticity and integrity within the DNSSEC trust model. Cryptographic signatures and keys enlarge certain replies, impacting packet sizes.

However, **disabling DNSSEC to shrink amplification** directly sacrifices DNS integrity verification. The sound path combines authoritative hardening, source validation, RRL, DNS Cookies where appropriate, sensible UDP response policies, and upstream DDoS capacity. Never blame DNSSEC alone or strip integrity checks as a knee-jerk fix.

## 6. How open resolvers and authoritative servers differ

This distinction is fundamental when **hardening DNS infrastructure**.

### 6.1. Over-exposed recursive resolvers

An internal resolver meant for employees or workloads that accepts **recursive queries from the entire Internet** unintentionally is called an **open resolver**. It creates an abuse surface and lets enterprise DNS resources fuel reflected traffic.

Priority controls:

1. Explicitly define **which clients may use recursion**.
2. Enforce restrictions via ACLs, firewalls, network policies, and auth where supported.
3. Separate internal resolvers from public authoritative services so public policies never enable Internet-wide recursion.
4. Log queries appropriately, cap resources, and monitor abnormal egress traffic.
5. Audit both IPv4 and IPv6 across public/private interfaces and every region/node.

Conceptual configuration intent:

```text
Recursive DNS serves:
  - managed internal subnets
  - approved VPN clients / private paths

Recursive DNS rejects:
  - arbitrary unauthorized Internet sources

Authoritative DNS for public domains:
  - must answer legitimate public queries by design
  - protected by controls suited to authoritative roles
```

### 6.2. Public authoritative servers are not "open resolvers"

Authoritative nameservers for public domains **must answer queries from networks across the Internet**. Blocking unknown sources breaks domain resolution for external users.

Therefore, **never apply an "allow internal subnets only" policy** to public authoritative DNS. Instead, evaluate **reflection exposure, rate limiting, Anycast/availability, upstream IP protection, and logging**. Serving public authoritative zones does not require **recursion**; keep those two roles and control sets strictly separate.

| Attribute | Internal recursive resolver | Public authoritative DNS |
|---|---|---|
| Function | Resolves external domains for clients | Serves authoritative answers for owned zones |
| Authorized users | Approved internal clients | Any resolver/client looking up public domains |
| Key controls | Recursion ACLs and firewalls | RRL, capacity headroom, Anycast, abuse monitoring |
| Common mistake | Leaving recursion open to all Internet IPs | Blocking public queries, making websites unreachable |
| Logging | Tracks client usage and resolver behavior | Tracks query/response rates per node, rps, bps/pps |

## 7. Foundational defense: stopping source IP spoofing

**Source Address Validation (SAV)** and **ingress filtering** following **BCP 38 / RFC 2827** block packets bearing invalid source IPs from leaving or entering an authorized boundary. This removes a core prerequisite for **UDP reflection**.

Basic logic:

```text
Customer network A is assigned valid address ranges
        |
        v
Edge router: verify packet source belongs to permitted ranges
        |
        +-- Valid source: forward per routing/policy
        |
        +-- Unauthorized source: drop
```

**Why enforce at the originating network?** Once a spoofed UDP packet reaches the Internet and hits an intermediate DNS server, the downstream victim cannot make the originating network "recall" it. Victims still need upstream mitigation, while **origin-side filtering** curbs reflection at its source.

### 7.1. BCP 38, BCP 84, and uRPF

- **BCP 38** defines edge filtering principles for invalid source addresses.
- **BCP 84 / RFC 3704** covers ingress filtering in complex multihomed networks.
- **Unicast Reverse Path Forwarding (uRPF)** checks whether a valid return route exists for a packet's source IP; **strict** and **loose** modes behave differently.

**Never blindly enable strict uRPF** across asymmetric routing, multihoming, or policy-routed networks: legitimate packets arriving on an interface differing from the best return route will be falsely dropped. Design around topology, routes, prefix delegations, tunnels, and false-positive risk.

### 7.2. Multi-party coordination roles

| Participant | Appropriate responsibility |
|---|---|
| ISP/access network | Filter invalid customer source IPs wherever feasible |
| Enterprise network operator | Enforce egress/source validation on managed subnets and gateways |
| Cloud provider | Platform-level anti-spoofing per service; customers still audit permitted configs |
| DNS operator | Disable unneeded recursion, cap responses/rates, monitor anomalies |
| DDoS target owner | Provision upstream mitigation, detect early, trigger response |
| SOC/SRE/Network teams | Correlate network, DNS, and business metrics; verify mitigation efficacy |

No single organization can enforce SAV across the entire Internet. Defending against DNS reflection/amplification therefore relies on **ecosystem coordination** and defense at multiple layers.

## 8. Response Rate Limiting (RRL) and DNS Cookies

### 8.1. Response Rate Limiting on authoritative DNS

**DNS Response Rate Limiting (RRL)** throttles repetitive or abnormal response patterns per the DNS server's capabilities. On authoritative servers, it limits abuse for generating heavy repeated replies.

Key points:

- RRL evaluates **responses**, not merely a naive "N requests/sec per IP" rule.
- Many implementations support **slip/truncation** under pressure, nudging legitimate clients to retry over TCP.
- Grouping and rate rules vary by **DNS implementation**; no single set of defaults fits every deployment.
- When major legitimate resolvers share IPs or send high traffic, overly tight limits cause **false positives and resolution failures**.
- RRL on your authoritative server curbs replies emitted by your server, **not reflected traffic sent to a victim from other Internet DNS servers**.

A sound rollout collects **query/response baselines**, enables observe/log-only mode where supported, tests legitimate resolvers, and tracks timeouts, TCP retries, error rates, and latency before enforcing strict limits.

### 8.2. DNS Cookies

**DNS Cookies** (RFC 7873) provide a lightweight cookie mechanism helping DNS servers verify client/server continuity and reduce certain spoofed-source risks. Where supported by both sides, cookies add a protocol-level signal of **source continuity**.

However:

- DNS Cookies are not user authentication like passwords or TLS certificates.
- Client and server support and implementations vary.
- Behavior must remain compatible with legitimate clients and fallback paths.
- Enabling DNS Cookies never guarantees immunity to all reflection, flooding, or DoS.

Verify **DNS software support** and monitor client errors before and after changes. For critical authoritative DNS, DNS Cookies work best as a **supplementary control** alongside RRL, Anycast, and upstream mitigation.

### 8.3. Role of DNS over TCP

DNS over **TCP** includes a connection handshake, avoiding the single-datagram UDP reflection risk toward spoofed IPs. TCP also supports large answers and truncated-response retries per DNS standards.

Still, **do not force all DNS onto TCP expecting all DoS to vanish**: TCP carries state overhead and distinct exhaustion risks. Size timeouts, connection caps, state protections, and capacity appropriately. The goal is **standards-compliant, resilient DNS** while curbing spoofing and unbounded replies.

## 9. Anycast, DNS CDNs, and distributed capacity

**Anycast** lets multiple points of presence (PoPs) advertise the same IP address via routing. For large authoritative DNS, Anycast spreads queries across locations and reduces single points of failure.

Potential benefits:

- Distributes legitimate queries and portions of anomalous traffic topologically.
- Limits regional outage impact when PoPs have proper capacity and routing health.
- Pairs well with scrubbing/mitigation close to traffic origins.

**Key limitation:** Anycast does not make total attack traffic disappear. Individual PoPs can still overload, routing shifts occur, and a **victim receiving reflected replies** gains no protection simply because third-party DNS reflectors use Anycast. Distinguish three separate goals:

1. **Protecting your own authoritative DNS from direct DDoS.**
2. **Preventing your authoritative DNS from being abused as a reflector.**
3. **Protecting your other services receiving reflected DNS traffic from the Internet.**

These goals are related yet have **different traffic paths, owners, and controls**.

## 10. Protecting networks/services receiving reflected DNS traffic

When an enterprise website, API, or IP block becomes the **recipient of unsolicited DNS responses**, adding app CPU cannot clear a saturated network link.

### 10.1. Priority order by bottleneck

| Situation | Signals | Priority controls |
|---|---|---|
| **Internet uplink saturated** | Packet loss; WAN bps at/above capacity | ISP, upstream mitigation, scrubbing, approved route diversion |
| **Firewall/router pps overloaded** | Rising CPU/data-plane drops even below max throughput | Early upstream filtering, capacity/policy tuning per vendor |
| **Unsolicited UDP DNS hitting non-DNS hosts** | Heavy inbound DNS replies with no matching queries | Contextual upstream/edge filtering; watch for collateral drops |
| **Enterprise DNS resolver overloaded** | Rising resolution latency, timeouts, queue/cache pressure | Resolver sizing, recursion ACLs, rate controls, redundancy |
| **Primary authoritative DNS attacked** | Query rate spikes, external SERVFAIL/timeouts | Anycast/DNS provider, RRL, DDoS mitigation, multi-region health checks |
| **API/web still failing after traffic drops** | Backend saturation, retry storms, lingering queues | Service recovery, backpressure, dependency checks |

**Rule:** if traffic saturates the **network link ahead of the firewall**, internal firewall drops act **too late** to save the uplink. Engage the ISP/DDoS provider to absorb or shed traffic **before the saturation point**.

### 10.2. Filtering unsolicited DNS responses

For targets that **never need direct DNS responses**, filters can drop improper UDP/53 traffic based on placement and verified evidence.

However, **never apply a blanket enterprise-wide block on all UDP/53** if the network hosts resolvers, authoritative servers, or legitimate DNS clients. Do not assume DNS responses always match one rigid port pairing along every path; check resolver endpoints, NAT, protocols, and actual topologies.

Clean segmentation policies distinguish:

- **HTTPS-only web/API zones:** expose no inbound DNS services unless required.
- **Authorized resolvers:** accept queries solely from authorized clients; permit matching replies via stateful rules and proper topology.
- **Public authoritative DNS:** permit public Internet queries backed by load tolerance and rate controls.
- **Monitoring/provider networks:** define explicit, owned exemptions and measure impact.

Blocking the source IPs of nameservers labeled "attackers" rarely scales: many reflectors are **legitimate abused servers**, and broad blocks break real name resolution.

### 10.3. Scrubbing, RTBH, and FlowSpec

Carriers and DDoS mitigation providers may offer:

- **Traffic scrubbing:** diverts traffic through high-capacity filtering infrastructure and forwards clean traffic onward.
- **Remote Triggered Black Hole (RTBH):** routing control dropping all traffic toward a prefix; shields other infrastructure yet **renders the blackholed target unreachable**.
- **BGP FlowSpec:** distributes granular flow-filtering rules in supported, carrier-approved environments.

Never treat RTBH/FlowSpec as casual self-service switches. Evaluate **impact scope, routing authority, duration limits, rollback triggers, and upstream verification**.

## 11. Hardening enterprise DNS resolvers and authoritative servers

### 11.1. Recursive resolver checklist

- Recursion restricted strictly to **authorized clients** across both IPv4/IPv6 and valid interfaces.
- No unintended public recursion or administrative DNS endpoints exposed.
- **Rate/connection safeguards**, resource caps, and proper logging enabled.
- Caching, timeouts, upstream forwarders, and DNS over TCP working reliably.
- Redundancy and monitoring active across multiple subnets/zones.
- Zone/config change permissions restricted and admin accounts audited.
- Configurations verified across **every node and region**, not just primaries.

### 11.2. Authoritative DNS checklist

- Public zones serve over UDP and TCP per specification.
- Public recursion disabled unless explicitly required.
- **RRL or suitable response controls** tuned for authoritative workloads.
- DNSSEC and EDNS(0) properly configured; fragmentation/TC/TCP fallback validated.
- Redundancy/Anycast or DDoS-resilient DNS provider aligned with risk level.
- Telemetry covering **node, zone, query type, response size, bps, pps, and latency**.
- Detection for **abnormal egress response volumes** and ISP escalation paths.
- Operational owners, runbooks, and pre-change validation before broad rollout.

### 11.3. Common configuration misconceptions

| Misconception | Why it is wrong | Proper approach |
|---|---|---|
| "Open resolvers and public authoritative DNS are the same." | Recursion and authoritative hosting are distinct roles | Restrict recursion while serving legitimate authoritative queries |
| "Blocking UDP/53 completely is safe." | Breaks legitimate DNS; TCP fallback and multiple paths matter | Filter by role, source, destination, and policy |
| "Disabling DNSSEC stops DDoS." | Sacrifices data integrity while third-party reflection persists | Keep DNSSEC; fix spoofing and mitigation |
| "Enabling RRL removes the need for ISP help." | RRL only throttles your server, not inbound Internet floods | Maintain upstream DDoS mitigation |
| "Anycast prevents all congestion." | Load still exists and routing can concentrate traffic | Monitor PoPs and plan capacity |
| "DNS Cookies stop all spoofed requests." | Client/server adoption and compatibility vary | Use as an additional defense layer |

## 12. Monitoring to detect DNS amplification

The detection challenge is identifying **reflection signals**, not merely counting DNS packets. Separate contexts for **victim**, **abusable DNS reflector**, and **directly flooded DNS service**.

### 12.1. Victim-side telemetry

| Signal | What to inspect | Limitations |
|---|---|---|
| Unusual spike in inbound UDP bps/pps | Network resource pressure | Does not automatically prove DNS amplification |
| Diverse source IPs sending DNS replies | Consistent with reflection hypothesis | Nameserver IPs may be legitimate third-party DNS |
| DNS replies lacking pending outbound queries | Target receiving unexpected responses | Requires reliable resolver logs or stateful/packet context |
| Frequent UDP source port 53 | Common sign of DNS responses | Port alone proves nothing; NAT/tunnels alter ports |
| Rising firewall drops/interface discards | Appliance or link congestion | Could stem from link faults or other traffic shifts |
| Multi-region ping/API probes failing | Measures user impact | Ping does not replace application SLOs |
| DNS and API latency rising together | Shared uplink possibly impacted | Correlate timestamps and multi-layer telemetry |

**Important:** DNS reflection can strike IPs running no DNS services. Those inbound replies mean nothing to the target app. Yet if the target is a resolver or authoritative server, carefully separate legitimate traffic before filtering.

### 12.2. Telemetry on potentially abusable DNS servers

- **Query and response** ratios by source, zone, record type, RCODE (NOERROR, NXDOMAIN, etc.), and size.
- **Response-bytes to query-bytes** ratio and shifts in response size distributions.
- Rates of large responses, UDP fragmentation, truncated responses, and TCP retries.
- Source IP volume/diversity vs. historical baselines, noting **IPs can be spoofed**.
- Outbound UDP egress toward non-client networks tracked via NetFlow/flow logs.
- DNS CPU/memory, cache hit ratio, queues, packet loss, and parsing errors.
- Impact of RRL/cookies: throttled reply rates, query timeouts, legitimate client errors.

Public authoritative servers **naturally serve vast client populations**; counting unique source IPs alone never proves an attack. Rely on **baselines across time, query type, size, and resource load**.

### 12.3. Where to collect telemetry

```mermaid
flowchart LR
    I[Internet / ISP] --> E[Edge / DDoS provider]
    E --> F[Firewall / Router]
    F --> S[Services / DNS / API]
    M1[ISP bps/pps + drops] -.-> I
    M2[Flow logs + mitigation events] -.-> E
    M3[Firewall counters / traffic samples] -.-> F
    M4[DNS query logs + service health] -.-> S
    M5[External synthetic monitoring] -.-> S
    SOC[SOC / Incident coordination] <-->|"Time correlation"| M2
    SOC <-->|"Impact correlation"| M4
    SOC <-->|"Service coverage"| M5
```

If an uplink saturates ahead of the firewall, an **internal** sensor may see minimal traffic and even stop firing alerts. **ISP/edge metrics** are often the only reliable source to gauge true inbound scale.

## 13. Distinguishing DNS amplification from other phenomena

| Phenomenon | Where pressure appears | Distinguishing signals |
|---|---|---|
| **DNS reflection/amplification** | Target receives unwanted DNS responses | Diverse DNS sources, large inbound replies, missing matching queries |
| **Direct DNS query flood** | Resolver/authoritative DNS swamped by queries | Inbound queries spike; server CPU/pps/timeouts rise |
| **Water torture / random-subdomain attack** | Authoritative and resolver tiers strained resolving unique names | Floods of non-existent or randomized names; plummeting cache hits |
| **Legitimate traffic surge** | App or DNS scales with real user demand | Correlates with business events, valid sessions, and completion rates |
| **Resolver retry storm** | Clients/resolvers retry on upstream failure | Retries track timeouts, DNS errors, and network changes |
| **DNSSEC/EDNS/MTU faults** | Resolution times out or fragments without attack | Errors cluster by response type, path, and TCP fallback |
| **Non-DNS UDP flood** | Links/hosts receive abnormal UDP traffic | Payloads lack DNS structure or unrelated ports/protocols |

Accurate classification matters because **inbound reflected DNS replies** and **direct query floods against authoritative DNS** require different mitigations. Blocking all DNS can mask symptoms on one interface while blinding real customers.

## 14. Threat modeling: shielding victims and curbing reflector roles

In network threat modeling, evaluate **attack mechanics**, **impacted assets**, and **control placement** together.

### 14.1. Illustrative architecture

Assume an enterprise operates:

- Web/API behind a CDN and load balancer.
- Authoritative DNS hosted by a managed DNS provider.
- Internal recursive DNS serving employees over VPN.
- An office Internet link plus private connectivity between office and cloud.

```mermaid
flowchart TB
    C[Internet users] --> D[Public authoritative DNS]
    C --> W[CDN / WAF]
    W --> A[Origin API]
    E[Employees/VPN] --> R[Internal recursive DNS]
    R --> D
    U["Unsolicited UDP DNS replies from Internet"] -.-> I[ISP / WAN edge]
    I --> F[Office firewall]
    F --> A
    I -. "Upstream mitigation" .-> P[DDoS provider]
```

This graph illustrates **functional paths and impact hypotheses**, not a concrete production topology. If websites sit completely behind a CDN, origin exposure and office-link roles differ significantly. Always verify live paths before recommending controls.

### 14.2. Scenario matrix

| Scenario | Assumed weakness | Impact | Primary defense | Evidence to check |
|---|---|---|---|---|
| Office receives reflected UDP DNS | Small uplink, no upstream defense | Internal VPN/APIs lose connectivity | ISP scrubbing, early filtering, redundant links | WAN bps/pps, packet drops, synthetic checks |
| Internal resolver opens public recursion | Misconfigured ACL or firewall exposing UDP/TCP DNS | Server abused, consuming resources and egress | Restrict recursion to scope, ACLs, logging | Effective IPv4/IPv6 configs, query ACL logs |
| Authoritative server abused as reflector | Large UDP replies without rate checks | Elevated egress and reflection involvement | RRL/cookies where suited, Anycast operations | Response size/rate, legitimate resolver impact |
| Authoritative DNS hit by direct query flood | DNS provider lacks capacity/HA | Users unable to resolve domain | DDoS-resilient DNS provider, Anycast, health tests | Multi-region lookup latency, provider telemetry |
| DNSSEC/EDNS misconfigured after hardening | Broken TCP fallback or bad MTU | Legitimate users fail resolution | Fix config, test large UDP/TCP answers | DNSSEC validation, truncated/TCP retry tests |
| Mitigation blocks legitimate traffic | Over-broad filter criteria | Service stays broken even as DDoS drops | Canary/rollback, owner approval | False-positive metrics and SLOs |

Under STRIDE, the dominant category is **Denial of Service**, yet designs also intersect source spoofing, DNSSEC data integrity, observability, and auditing. Assess **residual risk**, since external networks may still lack SAV.

## 15. DNS amplification DDoS response playbook

Procedures must be prepared **before** incidents occur, with upstream dashboard logins, NOC/SOC phone trees, and pre-approved actions ready.

### Phase A — Detection and scoping

1. Confirm user impact via web/API, VPN, DNS synthetic monitoring, latency, transaction success, and support tickets.
2. Check **ISP/edge bps and pps**, drop locations, link headroom, and firewall/router health.
3. Inspect DNS traffic: inbound **responses** vs. inbound **queries**, UDP vs. TCP, sources/destinations, packet-size distribution, and onset timing.
4. Identify whether the affected target is a **web/API IP**, authoritative DNS, resolver, or shared link.
5. Check adjacent events: route changes, DNS provider shifts, firewall edits, legitimate surges, or app bugs.

### Phase B — Mitigating at the effective point

1. If the WAN link is saturating, **engage the DDoS provider / upstream ISP** per runbook and supply verified traffic data.
2. Apply filters scoped to the **right targets and protocols**, avoiding broad drops that break legitimate recursive/authoritative DNS.
3. If an enterprise resolver is being abused, **urgently lock recursion to authorized clients** across all IPs and instances.
4. If authoritative DNS participates in reflection, evaluate RRL, DNS Cookies, and provider capacity without breaking DNSSEC/TCP resolution.
5. If authoritative DNS is the **direct victim**, coordinate Anycast, scrubbing, fallbacks, and multi-region health checks with the DNS provider.
6. Monitor **false positives, bps/pps, DNS resolution success, and API SLOs** right after every change; roll back if approved traffic breaks.

### Phase C — Recovery and investigation

- Confirm traffic dropped **ahead of the bottleneck**, not merely at the internal firewall.
- Verify resolvers serve authorized clients, authoritative servers answer over **UDP and TCP**, and DNSSEC signatures validate if enabled.
- Watch queues, state tables, retry storms, caches, and apps for lingering post-congestion faults.
- Archive timelines, network metrics, sanitized DNS logs, policy diffs, and ISP/provider decisions.
- Document business impact, detection time (**MTTD**), recovery time (**MTTR**), and gaps to fix before the next event.

### Responsibility assignment

| Role | Responsibilities |
|---|---|
| Incident commander / SRE | Align business priorities, authorize mitigation activations |
| Network/NOC | Locate bottlenecks, engage ISP/upstream, manage routing/filters |
| DNS operations | Distinguish recursive/authoritative, tune RRL/ACLs, test DNSSEC/EDNS |
| SOC | Analyze indicators, preserve evidence, coordinate investigation |
| Cloud/platform | Inspect ingress, VPC, load balancers, private paths, capacity |
| Product/support | Communicate service status and track customer impact |

## 16. Safe testing and validation in authorized environments

**Never generate reflected traffic toward third parties, spoof source IPs on the Internet, or run live floods.** Valid non-disruptive checks still verify nearly all critical defensive controls.

### 16.1. Safe validation checks

- **DNS config review:** is recursion accidentally enabled on authoritative servers? Do ACLs cover both IPv4 and IPv6?
- **Authorized query-access checks:** test from lab clients that resolvers answer authorized sources and reject unauthorized test sources.
- **DNSSEC/EDNS/TCP fallback checks:** query owned domains comparing normal vs. valid large responses, checking timeouts and TC flags where relevant.
- **Monitoring checks:** simulate mild lab DNS growth within approved bounds or replay benign PCAPs to verify pipelines and alerts.
- **ISP runbook drills:** rehearse handing off incident metadata, scrubbing activation authority, rollback steps, and contacts.
- **BCP 38 audits:** review source-validation configs, prefixes, and multihomed paths on managed routers; never prove it by emitting spoofed packets onto the Internet.
- **Collateral-block checks:** ensure internal resolvers, public authoritative zones, IPv6, TCP fallback, and VPN users continue operating cleanly.

### 16.2. Example read-only DNS inspection commands

The commands below are **read-only** for domains/resolvers your organization authorizes testing. They inspect response behavior without reflecting traffic at victims.

```bash
# Inspect normal answer details for an illustrative domain
dig example.com A

# Verify TCP query functionality
dig +tcp example.com A

# Inspect a DNSSEC query against an authorized domain
dig +dnssec example.com DNSKEY

# Query an authorized lab/operations resolver rather than arbitrary public servers
dig @192.0.2.53 example.com A
```

**Note:** `192.0.2.53` belongs to the RFC 5737 documentation block and is an **illustrative address**, not a live configured resolver. Substitute a resolver you control and send only small, authorized query counts. Never treat one successful `dig` as proof all DNS works globally; verify availability across **multiple vantage points**, times, and record types.

### 16.3. Reviewing counters and logs

An acceptance validation table might include:

| Test case | Expected outcome | Evidence |
|---|---|---|
| Internal client queries recursive resolver | Valid answer returned | DNS logs + lookup output |
| Out-of-allowlist lab client attempts recursion | Rejected per policy | ACL/response/log; no flood needed |
| External client resolves public authoritative zone | Succeeds over UDP and TCP as needed | External DNS checks |
| Valid DNSSEC query | Validates cleanly on supporting resolver | DNSSEC validation result |
| RRL enabled/tuned | Curbs abnormal repeated replies under approved tests while serving real resolvers | Rate counters + latency/errors |
| WAN route fails over | Monitoring and provider escalation paths stay intact | Runbook/synthetic tests |
| Misconfigured source validation in lab | Alert or policy check flags deviation | Router config + policy audit |
| Upstream mitigation rehearsed | Approvers and rollback path verified | Tabletop minutes |

High-volume load testing, if genuinely needed to verify provider capacity, must engage **contracted testing partners under dedicated approvals and scope**. Never bounce DNS reflection across the Internet to test capacity.

## 17. Hypothetical realistic scenario: non-DNS API receives DNS responses

**Context:** an enterprise payment API runs over HTTPS. Telemetry shows:

- Legitimate API request success drops during the same window.
- Inbound WAN UDP traffic spikes sharply; most packets resemble DNS responses.
- Numerous source IPs belong to DNS servers across external networks.
- API server CPU stays normal, yet the edge router logs packet drops.

**Primary hypothesis:** a DNS reflection/amplification wave is exhausting network capacity, blocking user access to the API even though application CPU is idle.

### 17.1. Verify before jumping to conclusions

1. Confirm whether the API host runs any DNS services; verify internal resolvers do not share the targeted IP.
2. Correlate WAN, firewall, flow metadata, and synthetic monitoring to lock down onset time and bottleneck.
3. Verify whether packets are **unsolicited DNS responses** rather than legitimate queries.
4. Check recent routing, DNS, provider, or marketing changes that might shift traffic.
5. Confirm with the ISP whether upstream sees the same pattern ahead of the firewall.

### 17.2. Appropriate actions

Because bandwidth is congested **ahead of the router/firewall**, prioritize contacting the DDoS provider/ISP to apply validated upstream mitigations. Afterward, re-measure **WAN bps/pps**, packet drops, and **payment transaction success rate**. Adding a UDP drop rule solely on the internal firewall still forces the router and uplink to ingest the flood.

### 17.3. What not to do

- **Do not** blanket-block all source DNS servers across the Internet, as many are abused legitimate resolvers.
- **Do not** disable DNSSEC on your domain mistaking it for the root cause.
- **Do not** scale web/API workers indefinitely when the WAN link is the bottleneck.
- **Do not** declare the incident over simply because an internal dashboard goes quiet; sensors may have lost telemetry due to congestion.
- **Do not** skip verifying real customer DNS resolution after policy updates.

**Lesson:** analyze **where traffic congests** and the **reflection path**, rather than watching application CPU alone.

## 18. Common misconceptions

1. **"DNS amplification only hits targets running DNS."** Any IP/network can receive reflected DNS replies.
2. **"Open resolvers and public authoritative servers are identical."** Recursion serves authorized clients; authoritative servers answer public domain lookups.
3. **"Blocking DNS on the firewall is sufficient."** If the uplink saturates before the firewall, shed load upstream.
4. **"UDP is inherently dangerous."** UDP powers countless legitimate apps; reflection stems from source spoofing and reply asymmetry.
5. **"AF is a fixed number for DNS."** It varies with records, EDNS, DNSSEC, measurement layers, and overhead.
6. **"Stopping spoofed IPs at the victim is enough."** Meaningful anti-spoofing requires SAV at originating networks; victims need upstream mitigation.
7. **"Turning on RRL stops all DNS DDoS."** RRL only protects one specific server; it cannot scrub the Internet and can cause false positives.
8. **"DNSSEC enlarges replies, so turn it off."** DNSSEC secures data authenticity; never sacrifice this security objective lightly.
9. **"Anycast multiplies capacity infinitely."** Each PoP and link remains finite, and routing can concentrate load.
10. **"Blocking TCP/53 prevents amplification."** DNS relies on TCP in legitimate scenarios; blocking breaks large answers and DNSSEC.
11. **"High DNS response counts prove an attack."** Legitimate resolvers also receive heavy replies; check query history, baselines, and business impact.
12. **"DDoS is measured strictly in Gbps."** Pps, drops, state exhaustion, and SLOs matter just as much.
13. **"Cloud auto-scales, so DDoS can't hurt us."** Uplinks, provider quotas, dependencies, and bills still constrain systems.
14. **"Live reflection testing on the Internet is necessary."** Config audits, safe lab checks, and authorized drills validate nearly all controls.

## 19. Self-check questions and exercises

**Q1.** Explain how **reflection** and **amplification** differ. Which risks does an internal DNS resolver accepting recursion solely from approved subnets mitigate, and which remain open?

**Q2.** Why must originating networks deploy **BCP 38 / source address validation** rather than expecting victims to filter everything?

**Q3.** A public authoritative DNS server answers diverse Internet clients. Why is blocking queries outside corporate IP ranges the wrong approach?

**Q4.** How do EDNS(0), DNSSEC, and DNS over TCP relate to response sizes and resolution reliability? Why shouldn't they be blindly disabled?

**Q5.** When a DDoS saturates the WAN link ahead of the firewall, what are the limits of firewall drop rules? Explain the roles of the ISP, scrubbing, and metrics to verify.

**Q6.** Name at least four telemetry sources helping distinguish **DNS reflection against an API** from a **direct DNS query flood against authoritative DNS**.

**Q7.** How can RRL trigger false positives for legitimate recursive resolvers? Which metrics should you monitor after enabling it?

**Q8.** A team reports "DNS amplification factor = 20" without stating measurement details. What questions should be asked before using that figure for capacity planning?

**Exercise 1 — Threat model:** design a diagram for an organization operating public authoritative DNS, private recursive DNS, CDN/WAF, an API, an office network, VPN, and an ISP. Define at least **four scenarios**, separating DNS **abused as a reflector**, DNS **hit by a query flood**, and **an application receiving reflected DNS responses**. For each scenario list: assets, trust boundaries, bottlenecks, log sources, defenses, owner, and residual risks.

**Exercise 2 — Hardening checklist:** build an audit checklist covering recursion ACLs, IPv4/IPv6, firewalls, EDNS/DNSSEC/TCP fallback, RRL, and monitoring for an organization-owned lab DNS server. Do not run high-volume queries or emit spoofed packets onto the Internet.

**Exercise 3 — Tabletop response:** assume the CDN/WAF reports the API is healthy, yet the office WAN drops offline under heavy DNS responses. Draft a first-30-minute timeline by **role**: who detects, who calls the ISP, who checks for false-positive legitimate blocks, who approves route shifts, and who updates users.

## 20. Summary

**DNS amplification** exemplifies DDoS built on **DNS reflection** and **request/response size asymmetry**. A key enabler is the ability to emit spoofed-source UDP packets from permissive originating networks, allowing DNS servers to be abused to send large replies toward unintended targets. Defenders must therefore evaluate **the DNS protocol, routing, source validation, authoritative vs. recursive roles, and congestion points** together.

Effective defense layers complementary controls: **BCP 38/BCP 84** to curb spoofing, **strict recursion scoping** on internal resolvers, properly tuned **RRL/DNS Cookies/EDNS and TCP fallback** on DNS servers, **Anycast and resilient DNS providers**, plus **upstream ISP/CDN/scrubbing** when victims face link saturation. Monitoring must combine bps, pps, packet drops, DNS query/response logs, flow metadata, and **legitimate user SLOs**.

The objective is not merely shrinking suspicious traffic graphs, but ensuring **legitimate DNS continues working, applications recover, and security changes never cause a new outage**.

**Further reading:** RFC 2827 / BCP 38 (*Network Ingress Filtering*); RFC 3704 / BCP 84 (*Ingress Filtering for Multihomed Networks*); RFC 5358 (*Preventing Use of Recursive Nameservers in Reflector Attacks*); RFC 6891 (*Extension Mechanisms for DNS (EDNS(0))*); RFC 7873 (*Domain Name System (DNS) Cookies*); RFC 7766 (*DNS Transport over TCP – Implementation Requirements*); RFC 4732 (*Internet Denial-of-Service Considerations*); authoritative DNS vendor documentation on Response Rate Limiting and DDoS mitigation.
