# Evaluating Return Traffic and Ephemeral Ports on the Return Path

A client initiates HTTPS to port **443**, sends a TCP SYN out of the internal network, and the gateway logs **ALLOW**. Yet the client still times out. One engineer argues "TCP/443 is open both ways so the firewall cannot be the cause"; another proposes opening all high ports from the Internet into the network. **Both claims lack evidence.** TCP connections normally start from a **client ephemeral source port**; replies from the server have **source port 443 but destination port set to the ephemeral port**, which NAT may have translated to yet another port. A **stateful** firewall can automatically permit matching session replies, whereas a **stateless** ACL must control both directions explicitly.

This lesson belongs to the **Firewall and Policies** chapter of **NETWORK_TROUBLESHOOTING**, focusing on evaluating **return traffic and ephemeral ports on the return path**. We connect symptoms to DNS, IP/routing, NAT/conntrack, TCP, UDP/QUIC, TLS, and HTTP; using packet captures, route lookups, and policy logs to pinpoint the failing boundary **instead of changing configurations by guesswork**.

> **Illustrative addresses:** `198.51.100.20`, `203.0.113.10`, and `192.0.2.80` belong to TEST-NET documentation ranges; `10.24.8.42` and `10.24.8.1` belong to a hypothetical lab network. The name `api.demo.example` is an example hostname. Never send probes to documentation IPs. Only inspect firewalls, traffic, and devices within authorized scope.

## 1. Learning Outcomes

Completing this lesson, you can:

1. Read the **5-tuple** of a TCP/UDP session in both directions, recognizing that **the reply packet's destination port is normally the client's dynamic source port**, not service port 443/53/50051.
2. Distinguish service ports, OS-chosen **ephemeral ports**, and PAT/NAT-assigned **translated ports**, understanding why they can differ.
3. Explain the difference between a **stateful firewall** (permitting replies matching valid state) and a **stateless ACL** (evaluating each packet by rule, direction, and order).
4. Locate rules in the **exact direction** on subnets, interfaces, security groups, network ACLs, host firewalls, NAT gateways, VPNs, or cloud firewalls.
5. Use **TCP SYN/SYN-ACK/ACK**, UDP requests/replies, conntrack, and flow logs to distinguish forward blocks, **return-path** blocks, lost state, asymmetric routing, and non-responding servers.
6. Evaluate real TCP/TLS/HTTP and UDP/QUIC/DNS flows, recognizing return-path MTU/ICMP issues.
7. Propose scoped verification and rollback without **unconditionally opening broad ephemeral ranges** or disabling firewalls.

## 2. Core Principle: One Session Has Two Directions and Inverted Port Pairs

Suppose internal client **C = 10.24.8.42** connects to server **S = 198.51.100.20**, HTTPS on TCP/443. The client chooses local port **51520**:

```text
FORWARD: C:51520  -> S:443   TCP
RETURN : S:443    -> C:51520 TCP
```

Without NAT, the reply to TCP SYN has an inverted 5-tuple:

| Field | Client → Server | Server → Client |
| --- | --- | --- |
| Source IP | `10.24.8.42` | `198.51.100.20` |
| Source port | `51520` (client ephemeral) | `443` (service) |
| Destination IP | `198.51.100.20` | `10.24.8.42` |
| Destination port | `443` | `51520` |
| Protocol | TCP | TCP |

**An “ALLOW destination TCP/443 outbound” rule describes only the packet the client sends.** On a stateful firewall, return packets can pass because they match created state; on a stateless ACL, an inbound policy for server **source TCP/443 → destination TCP/51520** is needed at the right boundary. Never write an inbound rule for "destination TCP/443" expecting SYN-ACK to enter the client, because **SYN-ACK's destination is not 443**.

### 2.1. TCP Handshake and Return Port Diagram

```mermaid
sequenceDiagram
    participant C as Client C:51520
    participant F as Firewall / router
    participant S as Server S:443
    C->>F: TCP SYN src=51520 dst=443
    F->>S: Forward SYN when policy allows
    S-->>F: TCP SYN-ACK src=443 dst=51520
    F-->>C: Forward reply if state/policy/route match
    C->>F: TCP ACK src=51520 dst=443
    F->>S: Forward ACK
    Note over C,S: Once established, TCP/TLS/HTTP continue in both directions
```

If SYN leaves but SYN-ACK **does not return to the client**, the cause could be a return firewall, **or** the server never received SYN, the server isn't listening, return routing is wrong, NAT mapping expired, capture ran on the wrong interface, or the server sent RST instead of SYN-ACK. Thus, **missing SYN-ACK on the client is insufficient to conclude the firewall blocked it**.

### 2.2. One Connection Does Not Mean One Request

HTTP/1.1 keep-alive, HTTP/2 multiplexing, and gRPC streaming can reuse one long-lived TCP connection for many requests. Request/response handling happens only after TCP/TLS succeeds. **Ephemeral ports belong to the transport connection/socket, not necessarily changing per HTTP request.** An HTTP error at 10:05 might travel over a TCP socket opened at 09:00; inspect conntrack/idle timeouts rather than only looking for SYNs at failure time.

## 3. Ephemeral Ports: Who Picks Them and Why Aren't They Fixed?

An **ephemeral port** is a source port automatically assigned by the OS when an application opens a new connection without binding a specific local port. Candidate ranges depend on OS, kernel, configuration, ports already in use, and application policies.

For instance, a client can open three sequential TCP connections to `S:443`:

```text
C:51520 -> S:443
C:51521 -> S:443
C:51588 -> S:443
```

All three destinations are TCP/443, yet **the destination ports of the three return flows differ**: 51520, 51521, and 51588. Protocols do not require incrementing ports by one on each new connection; OSes can pick randomly/pseudo-randomly, skip busy ports, and obey socket options.

### 3.1. Do Not Confuse Three Types of Ports

| Type | Example | Who Decides? | Firewall Implications |
| --- | --- | --- | --- |
| **Service listening port** | HTTPS TCP/443, DNS UDP/53 | Server/listener, app config | Client sends to dest 443/53; server receives here |
| **Client ephemeral source port** | TCP/51520, UDP/53121 | Usually chosen by client OS | Replies arrive at dest 51520/53121 if no NAT |
| **NAT/PAT translated port** | Public TCP/42017 or UDP/61003 | NAT allocator/policy | On WAN path, replies go to **translated destination port** |
| **Upstream proxy source port** | Proxy→backend `10.50.1.10:47821` | OS/proxy on new upstream connection | Separate flow from client→proxy; do not use client port to find backend replies |

**Never assume client ports always lie in 49152–65535.** Some OSes/apps use different ranges, sockets can bind explicitly, and NAT can translate ports into its own pool range. Inspect the **actual range** on the client and **observed ports** in packet captures; static policies must follow design, not accidental sample numbers.

### 3.2. The 0–65535 Range Does Not Mean Open Everything

Transport ports are 16-bit integers, yet a wide range is not automatically "safe" to open inbound. When writing **stateless ACL** rules, administrators must define network tier, direction, source/destination CIDR, **protocol, and the ephemeral destination port range** serving authorized applications. Broad rules increase attack surface; overly narrow or wrong ranges drop replies. Balance via telemetry, system requirements, stateful architecture, and security review.

## 4. Stateful Firewalls vs. Stateless ACLs: The First Question

Two systems may both display **ALLOW TCP/443**, yet handle reverse-direction packets very differently.

| Property | Stateful Firewall | Stateless ACL |
| --- | --- | --- |
| Tracks flows/connections? | Normally keeps a state table by protocol, tuple, and criteria | Typically does not rely on state from prior packets |
| When client sends valid outbound SYN | Can create state to permit matching replies | Only the outbound packet is checked by outbound rules |
| When server sends SYN-ACK to client | Can match reply against created state | Evaluated separately by inbound rules: source port 443, dest ephemeral port |
| When NAT/PAT is active | Can bind NAT translations with connection tracking | ACL has no automatic awareness of private↔public mapping |
| When state is lost mid-session | Reply may be treated as `INVALID` or out-of-state | Stateless rules still check only current packet fields |
| Can drop legitimate traffic? | Yes: missing state, asymmetry, policy, timeout, capacity | Yes: missing return rule, order/priority, CIDR/port mismatch |
| Always logs every packet? | No | No |

**Stateful does not mean “permit the entire return direction.”** Only packets determined by the device to belong to a **valid flow per state and policy** can be auto-permitted. Rules may differ across TCP, UDP, ICMP, IPv6, or special traffic; state can be lost due to timeouts, reboots, HA failovers, NAT rebinding, or traffic hitting another firewall.

**Stateless does not mean “incapable of security.”** It simply requires explicit per-direction/per-packet rules. A deployment may combine **stateless subnet ACLs** with **stateful instance firewalls/security groups**; each layer can block, so check **every policy point the packet traverses**.

### 4.1. Example Rules With and Without State

Suppose client subnet `10.24.8.0/24` is permitted to access HTTPS at `198.51.100.20:443`.

Conceptual **stateful egress policy**:

```text
ALLOW outbound TCP:
  source client-subnet
  destination 198.51.100.20/32
  destination port 443

Return traffic:
  permitted only when matching tracked established/related flow,
  subject to platform rules and existing state
```

Conceptual **stateless policy at the client-subnet boundary itself**:

```text
OUTBOUND: allow TCP from client-subnet to 198.51.100.20/32 destination 443
INBOUND:  allow TCP from 198.51.100.20/32 source 443
          to client-subnet destination <approved client ephemeral range>
```

Both snippets are **models**, not configuration commands you can paste into a product. On the server-subnet side, inbound usually requires **destination port 443**, while outbound reply usually has **source port 443 and destination client ephemeral range**. With NAT, ports and CIDRs at each point can be **pre- or post-translation**; never copy the same rule across boundaries.

### 4.2. Rule Order and Default Action Issues

Stateless ACLs on some platforms have **rule numbering/priority** and apply the first matching rule; other firewalls use rule chains/orders, implicit denies, or separate egress/ingress and deny precedence. Before concluding "ALLOW is present," verify:

- The rule is **enabled** and attached to the right interface/subnet/security domain.
- Which rule **actually matches before** ALLOW—is there an explicit or implicit deny?
- Is the protocol/address family TCP/UDP/ICMP, IPv4/IPv6, or generic?
- Do source/destination IPs/ports match the **direction and NAT side**?
- Does the rule use stateful tracking / established matching per platform?
- Are there other policies on the host, cloud, VPN, WAF, or egress gateway?

You cannot conclude from a screenshot of one rule line without knowing rule order and attachment point.

## 5. Policy Placement Dictates How Forward and Return Are Written

A network may have **client host firewalls**, **subnet ACLs**, **VPN/firewall gateways**, **cloud security groups**, and **server host firewalls**. The same packet crosses multiple layers, each seeing different fields.

```mermaid
flowchart LR
    C["Client<br/>10.24.8.42:51520"] --> HC["Client host firewall"]
    HC --> AC["Client subnet ACL"]
    AC --> N["NAT / VPN / stateful FW"]
    N --> AS["Server subnet ACL"]
    AS --> HS["Server host firewall"]
    HS --> S["Server<br/>198.51.100.20:443"]
```

For requests from C to S:

- **Client host outbound:** C:51520 → S:443.
- **Client subnet outbound ACL:** same tuple if not yet SNATed.
- **NAT gateway WAN egress:** public translated source port may change.
- **Server subnet inbound ACL:** source is public translated IP:port; destination S:443.
- **Server host inbound:** destination port 443 if server listens directly (unless DNAT/LB/proxy changes destination).

For replies:

- **Server host outbound:** source S:443 → NAT public IP:translated-port.
- **Server subnet outbound ACL:** same tuple at that boundary.
- **NAT gateway WAN inbound:** destination public IP:translated-port, needing conntrack reverse binding.
- **Client subnet inbound ACL:** destination C:51520 **post-reverse-NAT**.
- **Client host inbound:** destination ephemeral port 51520, though a stateful host firewall can recognize it as a reply to the outbound flow.

> **Never copy source/destination pairs directly from WAN logs into LAN rules.** NAT and proxies can alter fields mid-path. Redraw the tuple **at the exact point where the rule applies** before checking rule matches.

## 6. PAT/NAT: The Same Session Has Two Different Source Ports

Suppose the gateway performs SNAT/PAT on the client's flow:

```text
Client private TCP tuple:
  10.24.8.42:51520 -> 198.51.100.20:443

NAT translated TCP tuple on WAN:
  203.0.113.10:42017 -> 198.51.100.20:443

Server reply on WAN:
  198.51.100.20:443 -> 203.0.113.10:42017

Post-reverse-NAT back to LAN:
  198.51.100.20:443 -> 10.24.8.42:51520
```

| Policy Point | Packet Direction | Destination Port to Observe |
| --- | --- | --- |
| Client subnet egress | C → S | **443** |
| NAT WAN egress | Public-NAT → S | **443** |
| Server subnet ingress | Public-NAT → S | **443** |
| Server subnet egress | S → Public-NAT | **42017**, not 51520 |
| NAT WAN ingress | S → Public-NAT | **42017** |
| Client subnet ingress | S → C post-reverse-NAT | **51520** |

**This is pure NAT, not a TCP proxy.** If a proxy terminates TCP/TLS and opens a new upstream connection, TCP sequences/ports on the two legs belong to **two separate sockets**. Correlate via request IDs/traces and proxy upstream logs rather than forcing a "reverse NAT" of a proxy port onto the client socket.

### 6.1. Is NAT State Alive or Lost?

A valid conntrack entry lets the gateway translate replies back to the client; if the entry expires, is lost on failover, or the reply hits a **different NAT gateway**, packets may be treated as not belonging to any session. **Missing state** alone does not prove firewall misconfiguration: it could be NAT HA/state sync, timeout, asymmetric routing, or traffic bypassing the gateway.

Information to collect:

- Original 5-tuple and reply 5-tuple.
- Mapped public IP/port before and after failure.
- Conntrack state, timeout, namespace/zone, interface, NAT pool.
- Capture points for SYN/SYN-ACK or UDP request/reply.
- HA/failover logs, route changes, and firewall drop/reject reasons.

### 6.2. WAN Dynamic Ports Need Not Belong to the Client OS Range

The client may use ephemeral port 51520 while NAT picks 42017 from its pool. Port 42017 **is outside the client's local ephemeral range in this example**, yet it is still the valid destination port for **WAN replies**. A server-side stateless ACL permitting only destinations 49152–65535 can block replies to NAT port 42017 even though the client OS uses high ports. **Verify the real translated port range**, rather than just running `sysctl ip_local_port_range` on the client.

## 7. Firewall State for TCP: From SYN to FIN/RST

A stateful firewall can track TCP SYN, SYN-ACK, ACK, data, FIN, RST, and timeouts to identify flows. However, sequence/state checks and strictness vary by product/configuration.

| Stage | Packet and Direction | Key Indicators |
| --- | --- | --- |
| Connection open | C:ephemeral → S:443 **SYN** | Outbound rules and forward routing |
| Reply | S:443 → C:ephemeral **SYN-ACK** | State/return rule/route/translated port |
| Confirmation | C:ephemeral → S:443 **ACK** | TCP handshake finishes if both endpoints accept |
| Data exchange | Bidirectional ACK/data | Idle/state timeouts, retransmissions, session persistence |
| Connection close | FIN/ACK or RST | State cleanup, server/client/proxy action |

Some firewalls enforce policies dropping **out-of-state TCP segments** even when port rules appear open. This often occurs when:

- **Forward** traffic crosses firewall A and **return** traffic crosses firewall B without synchronized state.
- Failover loses the conntrack/session table.
- A TCP stream outlives the firewall's idle timer.
- The NAT binding changes external tuple while the client holds the old socket.
- An intermediate device resets or a proxy opens a new connection.

**A simple “ACK allowed” rule is not stateful connection tracking.** A stateless ACL can match TCP flags if supported, yet the ACK bit can appear in data packets outside genuine sessions; relying on ACK flags alone is neither secure nor proof a packet belongs to a valid flow.

### 7.1. Recognizing Three Distinct Outcomes

```text
Case A: SYN leaves client; server does not see SYN.
  -> Suspect forward path before server, or missing/wrong server capture.

Case B: Server sees SYN and sends SYN-ACK;
        NAT WAN sees SYN-ACK, but client does not see it.
  -> Suspect return-path policy/NAT/state/routing along WAN→client.

Case C: Client receives SYN-ACK, sends ACK, later TLS/HTTP times out.
  -> TCP handshake succeeded; investigate data/ACK, idle state,
     MTU, TLS, proxy, or application by timestamp.
```

Never say "TCP/443 is open so TLS/HTTP must work": **TCP connect success tests only connectivity**, not certificates, SNI, proxy routing, HTTP status, or response body completion.

## 8. UDP, DNS, and QUIC: Return Paths Have No SYN-ACK

UDP is a datagram transport with no three-way TCP handshake. When a client sends:

```text
DNS query:    C:53121 → Resolver:53 UDP
DNS response: Resolver:53 → C:53121 UDP
```

Port **53121** is the DNS request's dynamic source port, and simultaneously **the DNS response's destination port**. Stateful firewalls typically use pseudo-flow/UDP conntrack timeouts to allow replies, though policies can check remote IP/port, idle time, and application state. Stateless ACLs must evaluate reply packets explicitly.

### 8.1. UDP Timeouts Easily Misread as Closed Ports

If a NAT/UDP mapping expires after idle silence, server packets sent to the old external port can be dropped even though outbound UDP/53 or UDP/443 rules still exist. Investigate:

- Was there a recent **corresponding request** when the server sent the reply?
- Did the external translated port change after idle silence?
- Did NAT/conntrack UDP timeouts, flow aging, or gateway HA change?
- Did the server use a different source IP/port than the request destination (multi-homed service)?
- Were return packets dropped by an unusual source/destination/port policy?

Never assume every UDP reply carries source port 53 or 443: **real services may use multiple endpoints or send referrals/redirects/new flows**. Inspect real 5-tuples and application design.

### 8.2. DNS Can Fall Back to TCP

When DNS responses truncate or policy/protocol requires it, clients/resolvers can re-query over **TCP/53**, while DNS-over-TLS uses TCP/853 and DNS-over-HTTPS uses HTTPS (TCP or QUIC depending on implementation). A rule allowing only UDP/53 can break cases needing TCP/53. Never propose opening all high TCP/UDP ports: confirm the **protocol, specific DNS target, and return direction**.

### 8.3. QUIC/HTTP/3 on UDP/443

A QUIC client can send UDP `C:53044 → S:443`; the server replies `S:443 → C:53044` or via another mapped NAT public port. QUIC has Connection IDs and NAT rebinding/path validation, so in some deployments **source IP/port can change** while the connection continues; in others, UDP state/migration/policies cause timeouts.

Do not use Wireshark `tcp.analysis.retransmission` to diagnose QUIC loss. QUIC 1-RTT packet numbers and ACKs are protected; inspecting loss/ACK/PTO/path validation requires **qlog/endpoint metrics** or authorized decryption. Flow logs showing UDP/443 ALLOWED do not prove an HTTP/3 handshake succeeded.

## 9. ICMP Replies Have No TCP/UDP Ports

Several essential network errors travel via **ICMP/ICMPv6**, which lack TCP/UDP source/destination port fields. For example:

- **ICMPv4 Time Exceeded (Type 11/Code 0):** TTL expired mid-path, critical for traceroute.
- **ICMPv4 Destination Unreachable Type 3/Code 4:** fragmentation needed with DF set, aiding Path MTU detection.
- **ICMPv6 Packet Too Big Type 2/Code 0:** IPv6 source needs next-hop MTU.
- **ICMPv6 Neighbor Discovery** supports address resolution and neighbor reachability for IPv6.

Do not "open ephemeral ports for ICMP": it **has no TCP/UDP ports**. Design ICMP policies by **Type/Code, source/destination, RELATED state when supported, and app/path requirements**. Blocking all ICMPv6 can break IPv6, and blocking PMTU messages can cause TCP/TLS/HTTP or QUIC to **pass small packets while hanging on large packets**.

### 9.1. A PMTU Black Hole Is Not a Firewall Blocking Reply Ephemeral Ports

If SYN/SYN-ACK/ACK work yet large HTTPS responses hang, do not rush to open inbound ephemeral ports. Check:

1. TCP MSS in SYN/SYN-ACK, IP packet sizes, tunnel/VPN MTU.
2. Whether ICMPv4 Frag Needed or ICMPv6 Packet Too Big reaches the source.
3. Whether TCP retransmissions correlate with **packet size**.
4. Pcaps on both sides of the firewall/tunnel and HTTP/TLS timing.

A **blocked return path** usually causes replies/ACKs not to reach the client even on small packets; a **PMTU issue** lets small packets pass while blocking large ones, though packet and ICMP evidence is still needed to conclude.

## 10. Host Firewalls, Subnet ACLs, and Cloud Policies: Do Not Lump Together

Cloud deployments often feature mechanisms like **stateful security groups** and **stateless network ACLs** at different scopes. That is a common pattern, **not a guarantee every cloud vendor uses the same names, semantics, or rule order**.

| Layer | Example Function | Checks Needed |
| --- | --- | --- |
| Client host firewall | Outbound TCP/443, established/related replies | Active rules, state tracking, process/service |
| Client subnet ACL | Egress to server TCP/443, inbound replies to ephemeral range | Direction, order, source CIDR, translated port if any |
| NAT/edge firewall | SNAT/PAT, flow state, VPN policy | Original/reply binding, translated tuple, state/timeouts |
| Server subnet ACL | Inbound TCP/443, outbound replies to client/NAT ephemeral | Inverted source/dest ports, exact CIDR/route |
| Server stateful SG | Inbound service TCP/443, return traffic auto-tracked if stateful | Correct attachment/ENI rules, tracked vs. untracked exceptions if platform has them |
| Server host firewall | Listener TCP/443, reply state | Inbound/outbound OS policies, conntrack/socket |
| WAF/L7 gateway | HTTP path/header/identity policies, status 403/401 | Can generate HTTP responses; distinct from L3/L4 firewalls |

### 10.1. Example Cloud Subnet with Two Stateless ACLs

Assume server app is in one subnet and client in another, with no proxy/NAT between them:

```text
Client subnet OUTBOUND:
  TCP src client subnet, dst server subnet, dst-port 443
Client subnet INBOUND:
  TCP src server subnet, src-port 443, dst client subnet, dst-port ephemeral

Server subnet INBOUND:
  TCP src client subnet, dst server subnet, dst-port 443
Server subnet OUTBOUND:
  TCP src server subnet, src-port 443, dst client subnet, dst-port ephemeral
```

With NAT, the server side must use the **public/NAT-translated source IP:port**; the client side post-reverse-NAT must use the **private client ephemeral port**. If an ACL supports only destination port matching and cannot match source ports in the product interface, rules must be expressed with supported fields and may require tighter ranges/CIDRs. **Never apply pseudocode as real configuration** without verifying cloud API/policy semantics.

### 10.2. A Stateful Server SG Can Still Have Replies Blocked Elsewhere

A server stateful SG permitting inbound TCP/443 can allow server replies for received flows, **yet** a stateless server subnet ACL can still deny outbound destination ephemeral ports, or a client-side firewall/NAT can drop returns. "SG allowed it" **does not prove the whole path allows it**.

Similarly, if a client egress firewall allows TCP/443 while an egress proxy terminates the connection and opens an upstream connection, the server sees **the proxy's source port**, not the client's. Investigate per connection/hop rather than matching ports across a proxy with NAT logic.

## 11. Boundary-by-Boundary Flow Evaluation Record

For each boundary, keep a minimal record:

```text
Time (UTC or offset):
Flow ID / request ID:
Observation point and interface:
Direction (ingress / egress):
IP family and protocol:
Source IP:port at THIS point:
Destination IP:port at THIS point:
Before/after NAT or proxy:
Matched rule ID / priority / action:
Tracked state / NAT binding (if applicable):
Packet evidence and next observed boundary:
```

### 11.1. When Logs Record ALLOW, Did the Packet Definitely Pass?

**Not necessarily.** An ALLOW log may describe:

- Security policy at one hook/hop accepting the packet.
- Time-aggregated flow logs rather than per-packet records.
- One device permitting while another upstream/downstream firewall still denies.
- Policy permitting the packet, yet **missing route/ARP/ND**, NAT binding, or listener.
- A log event in the forward direction while **the return path misses the same device**.

Prove the packet **appears in the next point's capture** or the next device records the flow; confirm service health only with an end-to-end response.

### 11.2. When Logs Record DROP, What Exactly Should You Check?

Record **rule ID, direction, interface/zone, timestamp, 5-tuple, state/reason, action**. If it is a reply:

- Is the source IP the real server or an intermediate proxy/NAT?
- Is the source port the service port in this packet?
- **Does the destination port match the client ephemeral or mapped NAT port at the logging point?**
- Does a deny rule have higher priority than ALLOW?
- Does conntrack state report `INVALID`, `UNTRACKED`, no session, or policy reject?
- Does that packet belong to the failing connection/UDP exchange or background traffic?

A DROP rule may be **working per policy** on out-of-session packets or untrusted sources. The goal is separating **policy false positives** from traffic meant to be blocked, not bypassing the firewall.

## 12. Check Forward and Return Routes Before Blaming Policy

Firewalls and routing depend on each other. If a server receives SYN and sends SYN-ACK yet **emits it out a different interface**, packets may bypass the firewall holding state or hit a different subnet ACL.

```mermaid
flowchart LR
    C["Client"] --> F1["Firewall A<br/>holds forward state"]
    F1 --> S["Server"]
    S -. "Reply takes different route" .-> F2["Firewall B<br/>has no state"]
    F2 -. "May drop" .-> C
```

**Asymmetric routing** does not automatically break pure L3 routers, yet can cause **stateful firewalls/NATs** to drop because replies enter a device lacking flow state. In HA setups, failover can also preserve a public VIP without **synchronizing state**.

Before changing firewall rules:

1. Verify real routes/FIB on client, server, gateways, and relevant VRFs/tenants.
2. Record **ingress interface** of forward packets, **egress interface** of replies, and public/private tuples.
3. Check failover/ECMP/BGP/PBR and route timestamps.
4. Inspect state sync/conntrack on the return-path device.
5. Prove the **exact flow** dropped for missing state, rather than relying on traceroute asterisks `*`.

## 13. Distinguishing Four Ways Replies Get Disrupted

| Measurement Result | Minimal Interpretation | Confirmation Step |
| --- | --- | --- |
| **Silent DROP** at firewall | Device discards packet; client usually sees retransmits/timeout | Exact rule ID, packet/flow counters, two-sided pcaps |
| **REJECT/ICMP unreachable** | Device may actively deny and send ICMP per protocol/policy | ICMP Type/Code and quoted original packet |
| **TCP RST** | An endpoint or middlebox sent TCP reset | Source/SEQ/TTL context, server/proxy/firewall logs |
| **Server sends no reply** | Listener/app may not reply or packet never reached server | Server inbound capture and socket/service logs |

Never assume **RST is always from the firewall**; the server can emit RST for a closed port or missing socket. Nor assume **timeout is always firewall DROP**: wrong routing, busy server, SYN backlog, another ACL, lost return ACK, or missing packet captures can all cause timeouts.

### 13.1. HTTP-Layer Errors Differ Completely from Transport Replies

HTTP 401/403/404/502/503/504 are generated by HTTP-handling components like apps, WAFs, CDNs, proxies, or gateways. An L3/L4 firewall **does not craft HTTP 403** from a packet DROP. If the client receives HTTP 403, at least one HTTP-speaking component could respond; trace the source via request IDs/edge/WAF/authorization logs rather than tweaking ephemeral ports.

## 14. An HTTPS Verification Chain Without Modifying Config

### 14.1. Separate Four Milestones

Suppose the client uses `curl`:

```text
DNS result / selected peer
  ↓
TCP SYN/SYN-ACK/ACK
  ↓
TLS ClientHello/ServerHello/certificate
  ↓
HTTP request → response status/body
```

- **DNS fails** before obtaining an IP/connection: no evidence yet regarding TCP/443 return rules.
- **TCP connect timeout**: check outbound SYN and SYN-ACK reverse path.
- **TCP established, TLS error**: check TLS SNI, certificate, version, ALPN, mTLS, and packet loss during handshake.
- **HTTP status received**: check response origin at edge/gateway/backend and L7 policies; do not assume ephemeral ports are blocked if a response arrived.

### 14.2. Test Both Small Requests and Large Responses

A path may pass the TCP handshake and small HTTPS requests while failing large responses due to **PMTU/ICMP**, TCP retransmissions, idle state timeouts, TLS record fragmentation, or HTTP/proxy issues. Conclude return ephemeral ports are blocked only if **captures prove matching return packets reached the boundary and were dropped by policy**.

Practice using authorized lab endpoints: keep hostname, peer IP, HTTP version, auth scope, and method consistent; record request IDs and timing. If the server/proxy fronts multiple backends, know which backend handled the session.

## 15. Directional Policy Pitfalls

| Misconception | Why Wrong | Correct Reading |
| --- | --- | --- |
| “Opening outbound dst TCP/443 covers both ways” | Stateless ACLs still check inbound replies to ephemeral dst | Check statefulness and reverse rules at each boundary |
| “SYN-ACK to client has destination 443” | 443 is the server reply's **source port** | Destination is client ephemeral or mapped NAT port |
| “Open server inbound port 51520” | Server listens on 443, not client's port | Server inbound dst 443; server outbound reply dst client port |
| “Client OS ephemeral is 49152–65535 so WAN only needs that” | NAT/PAT can translate to a different port | Read translated WAN tuple |
| “Cloud SG ALLOW proves subnet ACL doesn't block” | SG and ACL are separate policy layers | Check each layer and corresponding direction |
| “Use TCP ACK flag instead of stateful firewall” | ACK does not prove a real connection | Use flow tracking / proper ACL policies |
| “Broad inbound ephemeral rules are safe” | Expands attack surface, may allow wrong sources/protocols | Least privilege by context and telemetry |
| “UDP replies always act like TCP SYN-ACK” | UDP has no handshake | Use UDP tuples/conntrack/timeouts |
| “Firewall log ALLOW means end-to-end success” | Covers only one hop's action | Capture next point and check service logs |
| “No reply at client means firewall drop” | Server/routing/NAT/capture could cause it | Capture server egress and next boundary |
| “ICMP Packet Too Big has an ephemeral port to open” | ICMP uses no TCP/UDP ports | Type/Code + related policy |
| “gRPC HTTP/2 200 always succeeded” | Can carry non-zero `grpc-status` | Read trailers and app logs |

## 16. Linux: Reading Ephemeral Ranges, State, and Directional Policies

Commands are **read-only** on authorized machines/routers, inside the right network namespace. Not all cloud firewalls or NATs use Linux conntrack.

### 16.1. Port Ranges and Active Sockets

```bash
sysctl net.ipv4.ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
ss -tn
ss -tin
ss -uan
ip -br addr
ip -4 route get 198.51.100.20
ip -4 route show table all
ip -6 route show
ip -4 rule show
```

`ip_local_port_range` is the range the Linux kernel normally uses to auto-assign local ports, **not a NAT gateway's translated port range**. Apps can bind custom ports. `ss` is a point-in-time snapshot; short-lived sockets may vanish before the command runs. With containers/VMs, identify the right network namespace and where NAT actually occurs.

### 16.2. Inspecting Rules and Conntrack Without Disrupting Flows

```bash
sudo nft -a list ruleset
sudo iptables -S INPUT
sudo iptables -S OUTPUT
sudo iptables -S FORWARD
sudo iptables -t nat -S
sudo conntrack -L -p tcp
sudo conntrack -L -p udp
sudo conntrack -L -s 10.24.8.42
sudo conntrack -S
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

For routers forwarding packets, traffic normally hits FORWARD/NAT hooks; local sockets hit INPUT/OUTPUT. Bridges, eBPF, hardware offload, or other policies may not appear in the iptables compatibility layer. Check rule order, hook/priority, counters, interfaces, and addresses **on the exact NAT side**. Conntrack entries contain original/reply tuples, states, timeouts, zones, and NAT fields; missing entries in the inspected table may reflect wrong namespace/zone or external gateway NAT.

**Never run `conntrack -F`, `conntrack -D`, `iptables -F`, `nft flush ruleset`, or `sysctl -w` to test on production.** They can wipe state/rules and cause wide outages.

## 17. Windows: Local Ports and Windows Defender Firewall

```powershell
netsh int ipv4 show dynamicport tcp
netsh int ipv4 show dynamicport udp
netsh int ipv6 show dynamicport tcp
netsh int ipv6 show dynamicport udp

Get-NetTCPConnection |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess

Get-NetUDPEndpoint |
  Select-Object LocalAddress,LocalPort,OwningProcess

Get-NetFirewallRule -Enabled True -Direction Outbound |
  Select-Object DisplayName,Name,Action,Profile,Direction

Get-NetFirewallRule -Enabled True -Direction Inbound |
  Select-Object DisplayName,Name,Action,Profile,Direction
```

`Get-NetTCPConnection` can list multiple sessions to remote port 443 with varying local ephemeral ports. `Get-NetUDPEndpoint` does not provide full remote UDP tuples/NAT bindings on every platform. Windows firewall rules also depend on profile, application/service, interface, and address filters; one `Action=Allow` line does not guarantee packets match.

```powershell
# For a specific rule identified from logs/policy
$rule = Get-NetFirewallRule -Name 'Example-Rule-Name' -ErrorAction SilentlyContinue
if ($null -ne $rule) {
  Get-NetFirewallPortFilter -AssociatedNetFirewallRule $rule
  Get-NetFirewallAddressFilter -AssociatedNetFirewallRule $rule
}

Test-NetConnection api.demo.example -Port 443 -InformationLevel Detailed
curl.exe -sS -o NUL --connect-timeout 3 --max-time 12 -w 'peer=%{remote_ip} http=%{http_code} total=%{time_total}s\n' 'https://api.demo.example/health'
```

`Test-NetConnection` confirms TCP connect to the test peer only—**not TLS/certificate/HTTP**. If the client uses a proxy, the tool's remote IP may be the proxy. Never disable host firewalls or endpoint security to "prove" a hypothesis without approval.

## 18. Curl: Separating DNS, TCP, TLS, and HTTP

```bash
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} http=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

The `curl -w` timings are **cumulative milestones**, not additive intervals. `http_code=000` usually means no HTTP response arrived; check exit codes and stderr to separate DNS, TCP, TLS, and timeout. `curl -I` sends HEAD, which can differ from GET in routing/caching/policy. Test GET only on authorized endpoints; never send repeated POSTs to production to probe rules.

```bash
# When authorized to test both address families at the endpoint
curl -4 -sS -o /dev/null -w 'peer=%{remote_ip} http=%{http_code}\n' \
  'https://api.demo.example/health'
curl -6 -sS -o /dev/null -w 'peer=%{remote_ip} http=%{http_code}\n' \
  'https://api.demo.example/health'
```

One successful IPv4 flow does not prove IPv6 routing/firewall/Neighbor Discovery/Packet Too Big work. Do not alter Host, skip TLS checks with `-k`, or bypass managed proxies just to get "200" without authorization; doing so changes the path/policy under investigation.

## 19. Tcpdump: Capturing Four Points of a TCP Session

Packet captures have value only when placed on the **right interface and right NAT side**. The following examples are for Linux systems with observation privileges—substitute interface names/addresses per real topology:

```bash
# Client: sees private source and socket's ephemeral port
sudo tcpdump -i eth0 -nn -s 0 -w client.pcap \
  'host 198.51.100.20 and tcp port 443'

# NAT gateway LAN: pre-SNAT and post-reverse-NAT
sudo tcpdump -i lan0 -nn -s 0 -w nat-lan.pcap \
  'host 10.24.8.42 and host 198.51.100.20 and tcp port 443'

# NAT gateway WAN: sees translated public port (may not be 51520)
sudo tcpdump -i wan0 -nn -s 0 -w nat-wan.pcap \
  'host 198.51.100.20 and tcp port 443'

# Server side, only when authorized and on the real service port
sudo tcpdump -i eth0 -nn -s 0 -w server.pcap \
  'tcp port 443'
```

If the network DNATs to another port or a reverse proxy terminates TCP/TLS, server-side filters must match the **post-translation connection and port**, not hardcoded 443. With cloud CNI, veth, overlays, VPNs, hardware offload, or multi-WAN, a capture point may see packets pre-NAT, post-NAT, or encapsulated. **Not seeing a packet does not automatically mean the firewall dropped it.**

### 19.1. Correlating the Same Packet Across Both Sides of NAT

With L3/L4 NAT **that does not terminate TCP**, TCP SEQ/ACK and transport payload generally match across the IP/port translation; correlate via timestamps, flags, SEQ/ACK, payload length, and NAT translation logs. NAT updates checksums when addresses/ports change. If a TCP/L7 proxy opens a new upstream socket, **SEQ/ACK and ports need not match**; use proxy connection IDs, HTTP request IDs, or distributed traces.

### 19.2. Four-Boundary Matrix

| Client pcap | NAT LAN | NAT WAN | Server pcap | Priority Hypothesis |
| --- | --- | --- | --- | --- |
| SYN present | No SYN | No SYN | No SYN | Client host/subnet egress, L2/route, or wrong capture |
| SYN present | SYN present | No SYN | No SYN | Route/NAT/egress firewall or wrong capture point |
| SYN present | SYN present | SYN present | No SYN | WAN/ISP/cloud ingress or incomplete server capture |
| SYN present | SYN present | SYN present | Receives SYN, sends SYN-ACK | Begin tracing **return SYN-ACK** |
| No SYN-ACK | No SYN-ACK | SYN-ACK present | Server sent | Reverse NAT/state/ACL/route WAN→LAN |
| No SYN-ACK | SYN-ACK post-NAT | SYN-ACK present | Server sent | Client subnet/host/NIC or client capture |
| SYN-ACK seen, ACK sent | Both ways complete | Both ways complete | Server sees ACK | TCP handshake passed; check TLS/HTTP/data |

**Limitations:** capture clocks may skew; SPAN mirrors can drop under overload; `tcpdump` can drop packets, use overly narrow filters, or be affected by GSO/GRO/TSO offload. An "incorrect" checksum in an outbound capture can be checksum offload, not proof of wire corruption.

### 19.3. Capture Only as Much Data as Needed

`-s 0` can capture sensitive payloads (tokens/cookies if plaintext). Bound time windows, IPs/ports, storage locations, access permissions, and deletion policies. If shrinking snaplen, keep enough bytes for L2/VLAN/IP/TCP/UDP/ICMP headers and options needed for reading; never truncate and then claim the packet lacked information.

## 20. Wireshark: Confirming Inverted Ports and ACKs

```text
# Each line is a separate display filter
tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
ip.addr == 10.24.8.42 && tcp.port == 443
ip.addr == 198.51.100.20 && tcp.port == 443
ip.addr == 203.0.113.10 && tcp.port == 443
tcp.stream == 3

# UDP/DNS/QUIC/ICMP
udp.port == 53
udp.port == 443
dns
quic
icmp
icmpv6
```

These are **display filters**, not tcpdump capture filters. `tcp.stream == 3` is an index within **one single capture file**; that number has no meaning across other capture files.

Inspect SYN-ACK and record source IP:port, destination IP:port, flags, timestamp, and capture interface. Correlate with the corresponding SYN, ACK number, and original/translated tuple; if SYN-ACK appears on NAT WAN yet not on the client, prioritize reverse translation/ACL/state/return route rather than reading a lone port number out of flow context.

**Wireshark TCP Retransmission is a heuristic** over packets the tool observed, not a packet-drop log. Return ACKs may be lost, packets may reorder, or captures may miss frames. Compare sent packets and ACKs on both ends before concluding.

## 21. Reading Flow Logs: Forward ALLOW Does Not Prove Return ALLOW

Suppose logs from a **client-subnet stateless ACL** show:

```text
2026-12-08T10:15:22+07:00
direction=EGRESS action=ALLOW rule=acl-client-100
src=10.24.8.42 src_port=51520
dst=198.51.100.20 dst_port=443 proto=TCP flags=SYN

2026-12-08T10:15:22+07:00
direction=INGRESS action=DENY rule=acl-client-140
src=198.51.100.20 src_port=443
dst=10.24.8.42 dst_port=51520 proto=TCP flags=SYN,ACK
```

These two log lines **do not contradict**. The outbound SYN request is allowed; the inbound SYN-ACK reply is denied by another rule because of **destination port 51520**. If server/gateway captures confirm the same session and timestamp, this gives strong evidence to inspect the client-subnet return ACL. An inbound policy matching "destination TCP/443" will not match this SYN-ACK.

The same session on **NAT WAN** may show:

```text
SYN:     203.0.113.10:42017 -> 198.51.100.20:443
SYN-ACK: 198.51.100.20:443 -> 203.0.113.10:42017
```

Searching WAN logs for port **51520** may find nothing because NAT used **42017**. Checking the client host firewall for port **42017** would also be wrong because post-reverse-NAT the client receives on 51520.

### 21.1. Bounded Meaning of Actions

| Action/Status | Minimum Evidence Supported | What Is Not Proven |
| --- | --- | --- |
| ACCEPT/ALLOW | Policy at logging point permitted traffic per platform definition | End-to-end TCP/TLS/HTTP succeeded |
| REJECT/DENY/DROP | A policy denied packet/flow at that hop | That the rule is wrong or should be widened unconditionally |
| INVALID/NO_STATE | Stateful tracker lacked valid state | That the packet is malicious; could be failover/asymmetric routing |
| NO_ROUTE | Forwarding path missing on that device | That a port needs opening |
| RESET | Close/reset event per product's logging | Which backend or firewall generated the reset |

Some cloud flow logs use sampling/aggregation and record only source/destination/port/allow-reject over an interval, **without per-packet records or TCP flags**. If logs lack detail, never fabricate ports/flags/reasons. Cross-check timestamps, interface/zone, routes, IP family, and other measurement points.

## 22. Decision Tree for Tracing Forward and Return Paths

```mermaid
flowchart TD
    A["Client times out or application fails"] --> B["DNS, peer IP, source ephemeral port"]
    B --> C{"Client sends SYN/UDP datagram?"}
    C -->|No| D["Socket / route / client egress firewall"]
    C -->|Yes| E{"Server/ingress receives packet?"}
    E -->|No| F["Forward: ACL / NAT / WAN / route"]
    E -->|Yes| G{"Server emits reply?"}
    G -->|No| H["Server listener / host firewall / app"]
    G -->|Yes| I{"Reply reaches NAT WAN / return gateway?"}
    I -->|No| J["Server subnet outbound ACL / route / WAN"]
    I -->|Yes| K{"Reply reverse-NATed to client subnet?"}
    K -->|No| L["Conntrack / HA / NAT / return policy"]
    K -->|Yes| M["Client subnet ACL / host firewall / TCP TLS HTTP"]
    D --> N["Gather evidence, verify exact flow and conditions"]
    F --> N
    H --> N
    J --> N
    L --> N
    M --> N
```

Each step must have a **specific observation point**:

| Question | Where to Measure | What to Record |
| --- | --- | --- |
| Did client send transport request? | Client socket/NIC | Local IP:ephemeral, remote IP:service, protocol, SYN/UDP |
| Did client egress allow it? | Host/subnet egress | Rule ID, outbound tuple, timestamp |
| Did NAT create a mapping? | LAN/WAN gateway | Original/reply tuples, public IP/port |
| Did server receive request? | Server ingress | Pcap, listener, firewall |
| Did server send reply? | Server egress | SYN-ACK or UDP response, source/dst |
| Server outbound policy? | Server subnet ACL | Client/NAT ephemeral destination |
| Did reply reach right gateway? | NAT WAN ingress | Public destination port, return route |
| Did NAT reverse properly? | NAT LAN egress | Private destination port and conntrack state |
| Did client receive packet? | Client subnet/host | Inbound ACL, socket/capture |
| Did app return result? | Client/edge/server logs | TCP/TLS/HTTP/gRPC status and latency |

An effective method is locating the **last point that directly observed the packet** and the **first point that did not after ruling out bad captures/filters**. Never read one forward-path ALLOW log and assume the entire round trip is open.

## 23. Scenario A — Stateless ACL Blocks SYN-ACK at Client Subnet

**Hypothetical data:** Client `10.24.8.42:51520` sends SYN to `198.51.100.20:443`. Egress ACL allows TCP dst 443; server receives SYN and sends SYN-ACK. NAT gateway forwards the packet back to the LAN, but the client-subnet ingress ACL logs DENY for `src=S:443, dst=C:51520`. Client continuously retransmits SYN.

**Conclusion:** Evidence shows **replies are blocked at client-subnet ingress**, not that the server "is not listening on port 443." The policy owner should review allowed source CIDRs, the real ephemeral destination port range, priorities, and rule associations; **do not open inbound destination TCP/443 on the client** expecting SYN-ACK to match.

**Authorized post-change check:** client pcap sees SYN-ACK and corresponding ACK, ACL logs stop showing DENY for that flow, and TLS/HTTP to the real endpoint succeed. Also confirm the new rule does not accidentally allow unintended inbound traffic.

## 24. Scenario B — Server-Subnet Outbound Lacks Translated Port

**Hypothetical data:** Server `S:443` receives SYN from NAT `203.0.113.10:42017` and sends SYN-ACK to destination port **42017**. The server's stateful security group allows the reply, yet a **stateless outbound subnet ACL** allows only TCP destination 49152–65535. Packets to 42017 are denied.

**Conclusion:** The return ACL on **server-subnet outbound** does not match the session's mapped NAT port; **the client's ephemeral range (e.g., source 51520)** does not determine which WAN port the server must reply to. Measure the actual NAT range/tuples, protocol, source/destination CIDRs, and rule order before proposing policy changes.

**Verification:** server outbound ACL logs explicitly show drops to port 42017; after an approved change, the client receives SYN-ACK. If the platform has both stateful rules and multi-layer policies, open ACLs only within the required scope rather than applying broad ranges from all IPs.

## 25. Scenario C — HA Failover Keeps VIP but Loses Connection State

**Hypothetical data:** A TCP session is established via firewall A. After failover, firewall B owns the same public VIP yet **lacks the old conntrack entry**. B logs `NO_SESSION`/`INVALID` upon receiving replies to the prior mapped port. New TCP connections work while old sessions time out.

**Conclusion:** Suspect missing HA state synchronization or return paths hitting a stateless/untracked device. **Keeping the same public IP does not guarantee preserving TCP/NAT sessions.** Verify state tables, original/reply tuples, HA logs, packets on A/B, and TCP ACKs on the client. Never open all inbound ephemeral ports to mask lost state.

**Verification:** if the architecture requires session continuity, test an **already-established connection across failover** in lab; inspect packets across failover and app completion. Testing only with new connections does not prove existing flows survive.

## 26. Scenario D — Asymmetric Routing Across Two Stateful Firewalls

**Hypothetical data:** Client→server traverses firewall A, creating state. ECMP/BGP/PBR sends server→client through firewall B; B does not share state and logs dropping the reply as `out_of_state`, even though the server genuinely sent SYN-ACK.

**Conclusion:** Interaction between **return routing** and **stateful firewalls** likely drops replies. It is not necessarily a down TCP/443 service or wrong server inbound rule. Capture routes/FIB and pcaps in both directions, logs from A/B at matched timestamps, state sync, and gateway ownership.

**Do not do:** add a rule allowing all packets with the TCP ACK bit on B. The ACK bit does not prove a valid flow, and loosening policy may violate security requirements.

## 27. Scenario E — DNS Query Permitted, UDP Response Does Not Return

**Hypothetical data:** C sends UDP source 53121 to resolver `192.0.2.80:53`; server replies UDP source 53 to C:53121. Client-subnet ingress ACL allows only **UDP destination 53**, so the reply fails to match.

**Conclusion:** The response's source port was confused with its destination port. For stateless ACLs, define return rules matching **resolver source, client ephemeral destination range, and UDP**. For stateful firewalls, check UDP conntrack/timeouts and source peers.

**Variant:** the resolver returns a truncated response and the client retries over TCP/53; permitting only UDP/53 fails here. If the client uses DoH/DoT, inspect the actual protocol/port instead of assuming DNS is always UDP/53. Post-fix, verify DNS replies and resolution before testing HTTPS/TLS.

## 28. Scenario F — HTTP/3-Only Fails, HTTP/2 Fallback Works

**Hypothetical data:** An HTTP/3 client sends QUIC UDP/443 from source 53510, PATed to public port 62001. Edge sends a UDP response to 62001, yet the client-side gateway lacks matching UDP state/return rules; the browser falls back to HTTP/2 TCP/443 and loads the page.

**Conclusion:** HTTP/2 succeeding **does not prove return UDP/QUIC is permitted**. Inspect UDP flow logs, NAT mappings, UDP idle timers, two-sided packet captures, and QUIC qlog/handshakes if available. Never use TCP retransmission events to infer QUIC packet loss. Confirm the client/curl build actually supports HTTP/3 when using `--http3-only` as a control.

**Verification:** test HTTP/3-only against an authorized endpoint, recording HTTP version/peer, two-way UDP, and handshake outcome; compare the same URL with HTTP/2/TCP. Never modify policies just upon seeing UDP traffic without knowing whether it is valid QUIC service traffic.

## 29. Scenario G — NAT Changes Public Source Port While Old TCP Socket Runs

**Hypothetical data:** Client private socket `10.24.8.42:51520 → S:443` is established. NAT initially uses `203.0.113.10:42017`; after WAN failover, the flow continues exiting as `203.0.113.11:49602` without the client **sending a new SYN**. The server only has the old socket bound to the previous public endpoint.

**Conclusion:** A mid-session change in the NAT/PAT translated tuple is a strong hypothesis for why segments/ACKs are no longer processed as the old TCP connection. Inspect state lifecycle, routing, firewall HA, and server pcaps; TCP retransmissions only indicate missing ACKs and do not identify where packets dropped.

**Distinction:** if the client **opens a new TCP connection** with a new local port and the gateway assigns a new mapped port, that can be normal behavior. Do not call every port change a fault.

## 30. Scenario H — Client Receives HTTP 403 from WAF After Egress IP Changes

**Hypothetical data:** WAN failover changes the egress public IP; TCP handshake/TLS succeed, and the app receives HTTP 403. WAF logs show an IP allowlist rule denying the new public source, matching the request ID.

**Conclusion:** HTTP/WAF policy generated a response; at least the packets needed to deliver HTTP 403 **reached the client**, so there is no basis to claim replies were blocked at ephemeral ports for that request. The issue may be the changed source IP triggering WAF policy. Escalate to security to verify egress inventory and rules rather than opening ephemeral ranges or disabling WAF.

## 31. Scenario I — TCP Handshake Works, Large TLS/HTTP Transfers Hang

**Hypothetical data:** SYN/SYN-ACK/ACK work and small HTTP responses work. Over VPN, large responses retransmit; a device emits **ICMPv4 Fragmentation Needed Type 3/Code 4**, yet a return firewall filters those messages. For IPv6, the counterpart is **ICMPv6 Packet Too Big Type 2/Code 0**.

**Conclusion:** Suspect a PMTU black hole rather than claiming "all TCP replies to dynamic ports are blocked." Correlate **ICMP quoted original packets**, reported MTU, tunnel overhead, TCP MSS, retransmission timestamps, and two-sided captures. Do not apply IPv4 DF behavior to IPv6. MTU/MSS or ICMP policy changes must be performed only by the network owner with verification.

## 32. Scenario J — Reply Clears Subnet ACL, Blocked by Host Firewall

**Hypothetical data:** Server sends SYN-ACK to the NAT mapped port; NAT WAN receives and reverses it to client port 51520. The client-subnet ingress ACL logs ALLOW for that packet, yet Windows host firewall logs a drop due to mismatched profile/process/rule scope.

**Conclusion:** The problem lies in the host firewall, not NAT WAN or the subnet ACL. Verify exact local port, process, network profile, firewall logs, and state; modify only the specific approved rule. Then confirm SYN-ACK reaches the **TCP socket** and TLS/HTTP requests complete, not just the NIC.

## 33. Next-Check Selection Matrix

| Observation | Bounded Conclusion | Next Check Source |
| --- | --- | --- |
| Client sees SYN sent, server does not | Forward loss boundary not yet isolated | Host egress, subnet ACL, NAT, WAN, server pcap |
| Server receives SYN and emits SYN-ACK | Server generates reply; trace return path | Server outbound ACL and WAN |
| Server subnet outbound DENYs dst port 42017 | Reply blocked at server boundary | Mapped NAT range, rule order, CIDR |
| NAT WAN receives SYN-ACK to 42017, LAN does not | Suspect reverse NAT/state/filter or bad capture | Conntrack original/reply, NAT policy |
| NAT LAN sends SYN-ACK to 51520, client misses it | Suspect client subnet/host path | Ingress ACL, host firewall, NIC |
| Client receives SYN-ACK and sends ACK, TLS fails | TCP handshake completed | SNI/ALPN/cert, proxy, MTU, packet loss |
| Stateful FW logs INVALID after failover | Missing state/context is plausible | HA state sync, asymmetry, timeout |
| DNS UDP response denied for dst 53121 | Client return ACL may be blocking | Resolver source, UDP rules/state |
| HTTP/3-only fails, HTTP/2 TCP works | Path/protocol differs | UDP flow, QUIC listener/qlog, NAT |
| WAF logs HTTP 403 matching request ID | L7 policy generated response | Rule/identity/source IP at WAF |
| Large packets hang, ICMP PTB denied | PMTUD is suspect | Tunnel MTU, ICMP, packet sizes, MSS |
| Cloud flow log ACCEPT yet client times out | One boundary allowed | Verify next point and return direction |
| Traceroute shows `*` mid-path, later hops reply | Control-plane ICMP may be restricted | Do not infer forwarding loss; test real service |

## 34. Lab Practice: Mapping Forward and Return Port Tables

### 34.1. Authorized Test Model

In an isolated lab with client `C=10.24.8.42`, server `S=198.51.100.20`, and public NAT gateway `203.0.113.10`, the client opens TCP from local port 51520 to `S:443`; NAT uses translated port 42017. There is a stateless ACL on the client subnet and an ACL on the server subnet. **Do not disable firewalls, delete conntrack, or open broad rules.**

Fill in the table **using tuples visible at each boundary**:

| Boundary | Direction | Source IP:port | Destination IP:port |
| --- | --- | --- | --- |
| Client subnet | Outbound | ? | ? |
| Server subnet | Inbound | ? | ? |
| Server subnet | Outbound | ? | ? |
| Client subnet | Inbound | ? | ? |

**Illustrative solution:**

| Boundary | Direction | Source IP:port | Destination IP:port |
| --- | --- | --- | --- |
| Client subnet | Outbound | `10.24.8.42:51520` | `198.51.100.20:443` |
| Server subnet | Inbound | `203.0.113.10:42017` | `198.51.100.20:443` |
| Server subnet | Outbound | `198.51.100.20:443` | `203.0.113.10:42017` |
| Client subnet | Inbound | `198.51.100.20:443` | `10.24.8.42:51520` |

**Conditions:** this topology assumes NAT sits between the two subnets and ACLs evaluate pre/post-NAT as tabulated. With cloud private link, reverse proxies, DNAT, or multi-layer NAT, real tuples **may differ**. Never paste an illustrative table as rules on a real system without confirming policy placement.

### 34.2. Non-Destructive Verification Workflow

1. Record local ephemeral source port, server IP:service-port, protocol/IPv4/IPv6, and timestamp.
2. Capture TCP SYN/SYN-ACK simultaneously on client, NAT LAN/WAN, and server if authorized.
3. Record original/reply conntrack mappings and matched ACL rules/counters.
4. If the server sends no SYN-ACK, check listeners/host firewalls and server capture before claiming replies are blocked.
5. If replies leave the server and stop at the server outbound ACL, record the mapped destination port; if they reach NAT yet miss the LAN, check reverse NAT/state.
6. If replies reach the client subnet yet miss the TCP socket, inspect the client host firewall.
7. Only with approval, adjust a narrowly scoped rule with rollback, then retest the **same endpoint and flow type**.
8. Test a new connection with a different ephemeral port to ensure the rule didn't accidentally open only a single port.
9. Confirm final DNS/TCP/TLS/HTTP or UDP/QUIC results rather than stopping at an ALLOW log.

Never test by temporarily setting "allow all TCP/UDP 0–65535 from Internet" or shutting down firewalls: that alters too many variables, creates security exposure, and yields unreliable root-cause evidence.

## 35. Practice Tests with Solutions

### Problem 1 — Destination Port of TCP SYN-ACK?

Local client `C:51520` connects to `S:443` without NAT. **Answer:** SYN-ACK goes from source port 443 to destination port 51520. Client-side inbound stateless ACLs must check destination 51520, not destination 443.

### Problem 2 — Distinguishing Client Port vs. NAT Port

NAT translates C:51520 to public :42017. **Answer:** WAN replies go to public port 42017; after reverse NAT, LAN replies go to C:51520. Two ACLs at two boundaries can see **two different destination ports**.

### Problem 3 — Does Stateful Require Explicitly Opening Inbound Ephemeral Ports?

A stateful firewall allows client outbound TCP/443. **Answer:** with valid state, replies matching the connection can be auto-permitted depending on platform/policy; opening all ephemeral ports is unnecessary. Still, another stateless ACL on the path can deny, and lost state/failover can drop replies.

### Problem 4 — Client Egress ALLOW Yet Still Times Out

Server emits SYN-ACK, client does not receive it. **Answer:** continue tracing the return path: server egress→WAN→NAT→client ACL→host. An outbound ALLOW does not guarantee inbound replies.

### Problem 5 — Server ACL Has Wrong Port Range

Server egress allows only TCP destination 49152–65535; NAT mapped destination is 42017. **Answer:** replies can be blocked at the server ACL; opening client inbound dst 443 will not solve it. Identify the actual translated port range and policy scope.

### Problem 6 — UDP DNS

C sends UDP 53121→53; resolver replies 53→53121; client inbound ACL permits only dst UDP/53. **Answer:** policy fails to match the reply because destination port is 53121. If stateless, a valid return rule is needed; if stateful, check UDP mappings/idle timers.

### Problem 7 — Failover Does Not Preserve TCP State

After failover the VIP stays the same, yet firewall B logs NO_SESSION and old flows time out while new flows work. **Answer:** suspect missing HA state sync or asymmetric return routing rather than concluding ephemeral ports were blocked by ACLs. Check original/reply conntrack and HA logs.

### Problem 8 — Port Changed, Not Broken

Client opens a **new** TCP connection using local port 51777, NAT picks 43019, HTTPS returns 200. **Answer:** a new port is normal. To claim mid-session NAT remapping, you must prove **the same old socket sent no new SYN** while its translated tuple changed.

### Problem 9 — Is HTTP 403 a Lost SYN-ACK?

Client receives HTTP 403 and WAF logs denying a new source IP. **Answer:** not proof of lost SYN-ACK; HTTP 403 reached the client for that request. Investigate L7 WAF/identity/egress-IP policies.

### Problem 10 — IPv6 Packet Too Big

Router emits ICMPv6 Type 2/Code 0 for large packets, yet firewall drops it. **Answer:** check PMTUD and ICMPv6 return policy; ICMPv6 has no TCP ephemeral destination port. Do not open TCP/51520 to fix ICMPv6.

### Problem 11 — HTTP/3 Over UDP/443

HTTP/3-only times out while HTTP/2 TCP works. **Answer:** insufficient to conclude the backend is down; check UDP return policies, NAT UDP timeouts, QUIC listeners, client/server qlogs, and MTU. TCP success does not disprove UDP failure.

### Problem 12 — SYN-ACK Reaches NIC, Misses Socket

Client NIC pcap sees SYN-ACK, Windows host firewall logs DROP per profile rule. **Answer:** check host firewall/process/profile; do not alter WAN ACLs when replies already cleared NAT/subnet.

### Problem 13 — gRPC Reports Error Despite HTTP 200

gRPC HTTP/2 returns `:status=200` and trailers `grpc-status=7`. **Answer:** RPC `PERMISSION_DENIED`; the reply already reached the gRPC layer. Diagnose authorization/service logs instead of opening inbound ephemeral ports.

### Problem 14 — Capture Misses Reply After Failover

An engineer captures only on WAN-A while new routing uses WAN-B. **Answer:** capture coverage is incomplete; check routes/VRF and capture WAN-B, correlating conntrack/flow logs before claiming packet drops.

### Problem 15 — What Counts as Successful Verification?

After changing an ACL, one new TCP connect succeeds. **Answer:** if the goal is restoring long-lived connections or specific UDP traffic, you must still test the **exact flow type**, endpoint, source/network path, NAT state, and HTTP/gRPC result; verify the rule isn't overly broad and has rollback and matching logs.

## 36. Diagnostic Report and Handoff Criteria

```text
Incident ID / ISO 8601 timestamp and timezone:
Client/source IP/interface/VPN/site/region:
DNS A/AAAA, actual peer IP, TLS/HTTP protocol and response:
Client socket local IP:ephemeral port / remote IP:service port:
Client dynamic port range, actual socket/packet port:
NAT/PAT public IP:mapped port, original/reply tuple:
Each policy point: client host/subnet, NAT, server subnet/host:
Stateful or stateless at each point; rule priority and attachment:
TCP SYN/SYN-ACK/ACK or UDP request/reply timestamps:
Packets at client, NAT LAN, NAT WAN, and server:
Server egress ACL action, mapped ephemeral destination:
Client ingress ACL action, private ephemeral destination:
Conntrack state/timeout/HA sync/asymmetric return route:
IPv4/IPv6, ICMP PTB/Frag Needed if applicable:
Firewall ACCEPT/DENY/INVALID and rule IDs:
Capture filter/offset/offload, sampling, and missing data:
TLS handshake, HTTP/gRPC status, retries, and latency:
Last boundary seeing reply, first boundary missing it:
Supported hypotheses and unexcluded hypotheses:
Policy owner, authorized change, rollback:
Retest results on same endpoint, flow, protocol:
```

**Good conclusion:**

> “Client `10.24.8.42:51520` sent SYN to `198.51.100.20:443`; server received it and emitted SYN-ACK. NAT WAN received reply `S:443 → 203.0.113.10:42017` and reversed it to `10.24.8.42:51520`. The client-subnet stateless ACL logged DENY for the TCP destination 51520 reply under rule `acl-client-140` at the same timestamp. No SYN-ACK appeared on the client. Current evidence isolates the block to client-subnet ingress; the owner needs to review return-traffic policy for valid sources/destinations, then retest TLS/HTTP.”

**Unsubstantiated conclusion:** “The network blocks HTTPS because the firewall hasn't opened high ports; just allow all 1024–65535 from every IP.” This statement fails to identify direction, flow, stateful/stateless behavior, NAT, routes, logs, or security requirements.

## 37. Conclusion and Completion Checklist

An investigation into **return traffic and ephemeral ports on the return path** meets quality standards when:

1. **Exact session:** source/client IP:ephemeral port, destination/service IP:port, TCP/UDP/QUIC, timestamp, and socket/connection ID if available.
2. **Exact two tuples:** request and reply at each boundary, including NAT/PAT translated public ports and post-reverse-NAT private ports.
3. **Exact statefulness:** which firewalls auto-permit return state, which ACLs evaluate packets per direction, and whether conntrack/HA state persists.
4. **Exact direction:** on client ingress, replies normally target ephemeral ports; on server egress, replies normally target **client/NAT ephemeral ports**. Verify source CIDR, priority, attachment, and IP family.
5. **Exact path:** document return routes, VRF/ECMP/HA, and which firewall/NAT owns state; avoid blaming the wrong device.
6. **Exact protocol:** TCP has SYN/SYN-ACK, UDP has no TCP handshake, QUIC has its own migration/loss behavior, and ICMP/ICMPv6 have no TCP/UDP ports.
7. **Exact application layer:** separate TCP connect from TLS and HTTP/gRPC status; 401/403/404 do not prove L3/L4 firewall drops.
8. **Evidence-backed:** packet captures, flow log rule IDs, conntrack, timestamps, potential capture gaps, and untested hypotheses.
9. **Safe:** never disable firewalls, flush state, or open broad ephemeral ranges unconditionally; all changes go through policy owners with least privilege and rollback.
10. **Re-measured:** confirm return packets, TCP/UDP/QUIC state, TLS, and app outcomes using the **exact original failing flow** or equivalent control conditions.

Core takeaway: **the forward destination service port becomes the source port on the return path; the reply's destination port is the client's ephemeral port or NAT-translated port**. Only by identifying the exact 5-tuple, policy enforcement points, stateful/stateless mechanisms, NAT bindings, and return path do you have grounds to state where a firewall is blocking. This is **NETWORK_TROUBLESHOOTING** in practice: measure packets and logs boundary by boundary, isolating root causes instead of changing policies on guesswork.
