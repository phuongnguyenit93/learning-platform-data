# Checking NAT, Firewalls, and the Return Path Through the Tunnel

An application host in the office `10.10.1.25` calls a cloud API `10.20.2.80:443` and gets `Connection timed out`. The VPN dashboard displays **IKE/Child SA established**, one side advertised BGP routes, DNS returned the right IP, and some packets even entered the tunnel. The on-call engineer plans to restart the VPN or open firewalls in both directions. Those signals **do not prove TCP replies can return to the exact client**: a NAT device may rewrite the source, a firewall may allow only the outbound direction, the cloud target may route replies out the Internet/another transit, or IPsec traffic selectors may exclude the **post-NAT** address.

This lesson belongs to the **VPN and Hybrid Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is practicing network diagnostics via **addresses, routing, TCP/UDP, IPsec, firewall state, packet captures, and logs**, pinpointing the first hop where packets stop instead of editing configurations by guesswork. The core principle is correlating **NAT + firewall + return path** as **one bidirectional transaction**, never treating a “green tunnel” as proof of healthy application connectivity.

> **Safety conventions:** All IPs below are lab data: host A in office `10.10.1.25`, host B in cloud `10.20.2.80`, VPN gateways A/B with example public IPs `198.51.100.10` and `203.0.113.20`, tunnel interfaces `vti0`/`vpn0`, SNAT prefix `172.30.10.0/24`. The two public addresses belong to **TEST-NET** documentation ranges, not real endpoints. Test only on authorized systems and sources/destinations; do not disable firewalls, delete SAs, flush conntrack, or change NAT, BGP, or production routes as an ad-hoc experiment. IPsec logs and configs may contain keys/certificates, internal identifiers, or sensitive metadata: collect only needed fields and never share secrets.

## 1. Learning Objectives and the “Two Directions, Four Vantage Points” Principle

After this lesson, you can:

1. Draw the path **client → source VPN gateway → tunnel link → target VPN gateway → server** together with the return path, identifying **NAT translation points** and **stateful devices**.
2. Separate the application's **inner packet/5-tuple** from the **outer packet** used for VPN transport, distinguishing IKE/ESP/NAT-T from real TCP connections.
3. Trace paths **pre/post SNAT and DNAT** and reverse translation within a session; verify routability of the **server-observed source address** back to the exact NAT device.
4. Distinguish **stateful firewalls** (established/related per real semantics) from **stateless ACLs/NACLs**, in both directions on ingress/egress and across different trust zones.
5. Read **route tables, policy routing, route precedence, BGP prefixes, IPsec selectors/Child SAs**, never concluding solely from `UP` or `BGP Established`.
6. Check cases of **traffic selectors, local/remote CIDR overlap, asymmetry, HA failover, session loss**, and tunnel path MTU/fragmentation.
7. Place measurements for **TCP SYN/SYN-ACK, UDP datagrams, ICMP, counters/flow logs** before and after the tunnel, matching NAT tuples in both directions.
8. Write an incident report containing **facts, hypotheses, counter-evidence, authorized tests, observation limits, and rollback**.

The minimum **four vantage points** for a flow are: **client source**, **source-side gateway**, **target-side gateway**, and **server destination**. If separate NAT/firewall/proxy appliances exist, add their corresponding measurement points. Always record **timestamp/timezone, source IP:port, destination IP:port, transport, interface/zone, and device**.

~~~mermaid
flowchart LR
    A["Client A\n10.10.1.25:52000"] --> F1["Firewall/NAT A\nSNAT if any"]
    F1 --> T1["VPN gateway A\nEncrypt / tunnel"]
    T1 --> WAN["Internet / private underlay\nouter tunnel packet"]
    WAN --> T2["VPN gateway B\nDecrypt / tunnel"]
    T2 --> F2["Firewall/NAT B\npolicy / DNAT if any"]
    F2 --> B["Server B\n10.20.2.80:443"]
    B -. "SYN-ACK / response: must return via proper state/route" .-> F2
    F2 -.-> T2
    T2 -.-> T1
    T1 -.-> F1
    F1 -.-> A
~~~

This diagram is a **logical model**: NAT may reside on the gateway itself, pre- or post-encryption depending on product pipeline, on a cloud appliance, or not exist at all; the return path may switch gateways upon HA/BGP rerouting. **Always verify processing order on the exact device** rather than assuming “NAT always precedes IPsec” across all vendors.

### Guiding Questions

- **What does A actually send and what does B see?** A may send `10.10.1.25:52000 → 10.20.2.80:443`, while B sees source `172.30.10.25:61000` after SNAT.
- **Which destination does return routing select?** B must reply to the **source observed in the received packet**, not necessarily knowing original A.
- **Which tuples does policy permit?** Inbound VPN zone and backend port `443`, reply to ephemeral port, stateful rules, and anti-spoofing.
- **Does the tunnel transport that exact flow?** An established SA does not prove local/remote selectors, routes, and firewalls are right for the investigated tuple.

## 2. Distinguishing VPN Control Plane from Application Data Plane

In standard site-to-site IPsec, the steps from tunnel establishment to serving HTTP are not uniform:

| Layer | Commonly seen signal | What it proves | What is not yet proven |
| --- | --- | --- | --- |
| **IKE** | IKE SA established, peers authenticated | Peer negotiation/identity and control channel reached per displayed info | Child SA carries the right prefixes and data packets pass |
| **IPsec/Child SA** | Child SA installed, SPI/algorithms | Security association can protect a suitable traffic set | Real flow's route/selectors and counters are right |
| **BGP** | Neighbor `Established` | BGP transport/adjacency session is up | Expected prefix is advertised, received, accepted **and installed in FIB** |
| **Routing/FIB** | Route toward tunnel/VTI/next hop | Intended next hop exists for a destination | Firewall permits, crypto selectors match, replies return |
| **NAT/Firewall state** | NAT rule match, session entry, ACCEPT counter | A packet/flow matched rules and may create translation/state | Client received reply or app processed cleanly |
| **Transport** | TCP SYN/SYN-ACK/ACK | A TCP handshake succeeded at the observation point | TLS/HTTP and all long-lived requests are healthy |
| **Application** | TLS handshake, HTTP 200/gRPC OK | One specific transaction succeeded | Other IP families/clients/ports/sizes/nodes also succeed |

**A tunnel can be UP while the data plane is DOWN** for a specific prefix or app. Common cases: return route chooses another path, policy selects wrong traffic selectors, SNAT changes source to an unpermitted prefix, receiver is not listening, or firewall lacks state after failover.

### Example of a Non-NAT TCP Flow

~~~text
Client A (office)                        Server B (cloud)
10.10.1.25:52000  -- SYN -------------> 10.20.2.80:443
10.10.1.25:52000  <- SYN-ACK ---------- 10.20.2.80:443
10.10.1.25:52000  -- ACK -------------> 10.20.2.80:443
                                   followed by TLS/HTTP
~~~

The **inner** packet preserves that 5-tuple if no NAT occurs. On the underlay, **outer ESP or UDP/4500** uses the **VPN peer gateway** addresses (e.g., `198.51.100.10 → 203.0.113.20`), **not** directly `10.10.1.25 → 10.20.2.80` in the outer IP header. A capture showing UDP/4500 between peers **does not confirm backend TCP/443 traversed it**, because keepalives and many other flows share it.

## 3. Four Tables That Must Align: Routing, Crypto Policy, NAT, and Firewall

For a VPN request, cross-check using the same **source, destination, port, protocol, direction, and timestamp**:

| Table/rule | Concrete question | Common trap |
| --- | --- | --- |
| **Route/FIB/PBR** | Which tunnel sends traffic to `10.20.2.80`? Where does the reply to the post-NAT source go? | Internet default route beats an **uninstalled** VPN route, or a more-specific return route diverges |
| **IPsec traffic selectors** | After this **platform's** NAT steps, do addresses belong to the Child SA's local/remote selectors? | Peer/IKE UP yet traffic lies outside protected prefixes |
| **NAT** | Which rule matches first, and what do source/dest/port become? Where is the reply mapping maintained? | Pre-crypto SNAT puts source outside selector; DNAT reaches backend yet reply bypasses NAT gateway |
| **Stateful firewall/ACL** | Inbound/outbound from which zone to which zone, pre- or post-NAT tuple, valid policy/state? | Outbound ACL allows while reply ephemeral port is denied, or failover loses session state |

### Longest-Prefix Match and Policy Routing

In standard routing, a **more specific prefix** takes precedence over a default route, yet route selection also depends on **policy routing tables, VRFs, routing metrics, rule priority, route distribution, BGP preferences, and SDN fabrics**. Do not conclude “having route `10.20.0.0/16` guarantees it enters the tunnel” if a `10.20.2.0/24` prefix via another firewall exists or a PBR rule overrides by source.

~~~text
Example on on-prem router:
Destination       Next hop
10.20.0.0/16      vpn0
10.20.2.0/24      transit-other
0.0.0.0/0         ISP-WAN

Target B = 10.20.2.80
→ /24 route is more specific than /16, not using vpn0 in this assumption.
~~~

**Inspect the effective forwarding path**, not just intended configs. On cloud, subnet/NIC/attachment route tables, BGP propagation, blackhole state, and security appliances can alter the outcome. Check the **packet's source address** too if PBR evaluates source/marks/VRFs.

## 4. A Bidirectional Flow and Which Addresses NAT Changes

Suppose A opens a TCP connection:

~~~text
Pre-SNAT at gateway A:
  TCP 10.10.1.25:52000 → 10.20.2.80:443

Post-SNAT at gateway A:
  TCP 172.30.10.25:61000 → 10.20.2.80:443

Server B sees:
  TCP src 172.30.10.25:61000, dst 10.20.2.80:443

Server B replies:
  TCP 10.20.2.80:443 → 172.30.10.25:61000

Gateway A (holding same NAT mapping/session) reverse-translates:
  TCP 10.20.2.80:443 → 10.10.1.25:52000
~~~

**Consequence:** With SNAT, the cloud/server return route must point to **`172.30.10.25` or the translated prefix**, not only `10.10.1.0/24`. The NAT device must sit on the return path and still hold the matching **session mapping** and firewall state. If replies take another VPN tunnel missing the stateful NAT node, the client can time out even though the server emitted SYN-ACK.

**SNAT ports do not necessarily change.** The example illustrates PAT with `52000 → 61000`, yet many devices preserve the source port when there is no conflict; record the **actual** tuple from conntrack/logs rather than assuming port translation always happens.

| Stage | Source IP:port | Destination IP:port | What to check |
| --- | --- | --- | --- |
| Client sends | `10.10.1.25:52000` | `10.20.2.80:443` | Socket, route/source selection |
| Post-SNAT | `172.30.10.25:61000` | `10.20.2.80:443` | NAT rule, translation/state, matching selector |
| Server receives | `172.30.10.25:61000` | `10.20.2.80:443` | Any backend firewall allowing translated source? |
| Server replies | `10.20.2.80:443` | `172.30.10.25:61000` | Route/cloud prefix → right VPN |
| Post-reverse NAT | `10.20.2.80:443` | `10.10.1.25:52000` | Mapping still alive, return via right device |

### NAT Inside vs. NAT Outside the Tunnel

- **Inside/inner SNAT or DNAT:** changes addresses/ports of the **application packet** before/after VPN processing; affects protected prefixes, backend routing, firewalls, and TLS hostname when using virtual addresses.
- **Outer/peer NAT:** changes the public endpoint of the VPN gateway itself, potentially triggering **IPsec NAT Traversal (NAT-T)** over UDP/4500; **does not imply** the app's inner source IP is NATed.
- **NAT at load balancer/proxy:** one external TCP connection and a separate backend TCP connection; the two 5-tuples cannot be stitched together by comparing ports mechanically.

Do not assume a device **always SNATs before checking selectors**: the order of route lookup, DNAT/SNAT, crypto policy, zone firewall, and xfrm varies across Linux/vendors/platforms. Inspect the **pipeline and pre/post capture points** on your assigned system.

## 5. SNAT, DNAT, No-NAT, and Reverse Translation in VPNs

The terms SNAT/DNAT describe **which field changes**, not whether the device sits on-prem, in the cloud, or beneath the tunnel. Read the **matching rule** and **translated tuple**.

### 5.1. No-NAT When Two Networks Have Disjoint CIDRs

~~~text
Office CIDR: 10.10.0.0/16
Cloud CIDR:  10.20.0.0/16

Client 10.10.1.25 → Server 10.20.2.80
  Tunnel protects traffic between these exact two prefixes
  Server sees source 10.10.1.25
  Cloud return route for 10.10.0.0/16 → VPN gateway
~~~

This is usually the easiest model to observe because servers and logs see real client addresses. However, omitting SNAT only works if **both sides route those prefixes and allow the original source**, with no CIDR overlap or other translation requirement. **A firewall NAT exemption/no-NAT rule** may be required to stop a default Internet NAT rule from accidentally matching VPN traffic; rule placement is product-specific.

**Common mistake:** A router has a general masquerade `10.10.0.0/16 → WAN public` applied to traffic routed out an external interface; VPN traffic meant for the tunnel gets rewritten to an address outside the crypto policy. The result: **IKE stays UP**, yet application TCP fails to match selectors or replies lack a valid route.

### 5.2. Source NAT to Solve CIDR Overlap or Policy Requirements

Suppose both companies use **`10.10.0.0/16`**, making source/destination indistinguishable by normal routing. An approved design may **translate one side to a non-overlapping virtual prefix**, such as:

~~~text
Real on-prem A:        10.10.1.25
Virtual source A:      172.30.10.25
Cloud B:               10.20.2.80

Cloud policy/route to virtual source:
  172.30.10.0/24 → VPN

Cloud backend receives source:
  172.30.10.25 (not 10.10.1.25)
~~~

**Note:** If both sides genuinely use `10.10.0.0/16`, cloud target `10.20.2.80` might itself be a **post-DNAT virtual address** for a real server `10.10.2.80`. Then you need **both source and destination translation** or dedicated routing/VRF design to solve CIDR overlap. One-way SNAT alone does not solve all overlap scenarios. Every virtual prefix must be IPAM-managed, advertised, and have a proper return route.

### 5.3. Destination NAT to Private Backend

~~~text
Client A calls virtual destination:
  10.10.1.25:52000 → 172.31.20.80:443

Cloud gateway DNATs to backend:
  10.10.1.25:52000 → 10.20.2.80:8443

Server B replies:
  10.20.2.80:8443 → 10.10.1.25:52000

Cloud gateway must restore session (reverse DNAT):
  Source 172.31.20.80:443 → Client A:52000
~~~

In this model, the backend cannot simply reply via **another path bypassing the DNAT gateway** if the client expects responses from `172.31.20.80:443`. Firewall state/NAT translation is tied to the device and flow; asymmetric return causes the client to reject mismatched tuples or security appliances to drop packets. Also verify **TLS SNI/hostname certificates** if DNS maps to a virtual destination.

### 5.4. Static One-to-One NAT Differs from a PAT Pool

| Type | What changes | Operational consequence |
| --- | --- | --- |
| **No-NAT / exemption** | Keeps inner packet source/destination | Needs bidirectional routes for original CIDRs |
| **Static SNAT 1:1** | `10.10.1.25 ↔ 172.30.10.25` by design | Server sees fixed virtual source; needs return route to virtual prefix |
| **PAT/dynamic SNAT** | Multiple clients share one/few virtual IPs via distinct ports | NAT state and port capacity/timeouts are critical |
| **DNAT** | Virtual destination → real backend | Return must restore virtual source and follow same session path |
| **Twice NAT** | Can translate both source and destination | Must match four sides: pre/post NAT in both directions |
| **Outer IPsec NAT-T** | Public VPN peer mapping via UDP/4500 | Completely separate from inner app SNAT/DNAT |

Do not treat default `0.0.0.0/0` masquerade as an acceptable VPN fix: it hides client source identity, breaks auditing, risks overlaps, and lets **TCP pass temporarily while IP-based identity/authentication breaks**.

## 6. Bidirectional Routing and Why Replies Fail to Return

A successful TCP connection requires both a **forward path** and a **return path**:

~~~text
Forward:
  A 10.10.1.25 → VPN A route → tunnel A/B → cloud route → B 10.20.2.80

Return without NAT:
  B 10.20.2.80 → route 10.10.1.0/24 via VPN B → tunnel → A

Return with SNAT A:
  B 10.20.2.80 → route 172.30.10.0/24 via VPN B
    → gateway A holds NAT mapping → A 10.10.1.25
~~~

**If B sees source `172.30.10.25`, the cloud having only `10.10.0.0/16 → VPN` is not enough.** The cloud may pick default Internet/NAT/another VPN for the reply, or drop it via anti-spoof/policy. Read routes to the **post-NAT source address** in the context of the **node/NIC/route table actually handling the reply**.

### 6.1. A Correct Route Can Be Overridden by a More Specific One

~~~text
Cloud route table (hypothetical):
  10.10.0.0/16     → VPN Gateway A
  10.10.1.0/24     → Firewall Appliance C
  0.0.0.0/0        → Cloud Internet Egress

Reply destination = 10.10.1.25
→ Picks 10.10.1.0/24 by longest-prefix match.
~~~

If appliance C has no inbound session state or onward route, the reply gets dropped. Similarly, policy-based routes (PBR), VRFs, or source-based rules can steer traffic elsewhere. **Do not delete a more specific route for a “quick test”** in production, because it may enforce another security or network design.

### 6.2. BGP Established Does Not Guarantee the Right Prefixes

A BGP session between VPN gateways can be `Established` while:

- Prefix `10.10.0.0/16` is **not advertised** due to an outbound filter.
- Cloud receives the prefix yet **does not import/propagate** it into the backend subnet's route table.
- The route has lower preference or a **more specific static route** picks another path.
- After NAT, the needed prefix is actually **`172.30.10.0/24`** yet only the original prefix is advertised.
- ECMP/multipath sends returns to a different VPN tunnel/gateway lacking NAT/conntrack state.
- BGP route exists while underlay IPsec selectors/data plane omit the target subnet.

To diagnose, read **advertised routes, received routes, accepted routes, and effective FIB/forwarding table** — each is a distinct step. Do not just screenshot `BGP Established`.

### 6.3. Asymmetry and Stateful Firewalls

~~~text
Forward: Client A → Firewall F1 → Tunnel T1 → Server B
Return:  Server B → Tunnel T2 → Firewall F2 → Client A

If F2 lacks state corresponding to the SYN that traversed F1,
F2 may drop SYN-ACK as unsolicited traffic.
~~~

Asymmetry is **not always broken** across all devices/networks (some dataplanes/stateless ACLs support it), yet **matters critically when NAT, stateful firewalls, anti-spoofing, session-based inspection, and per-tunnel IPsec state exist**. Check HA session synchronization and flow ownership before calling the return route broken.

## 7. Firewalls: Inbound Allow Does Not Automatically Permit Replies

Firewalls evaluate by **zone, interface, source/destination, translated address, port/protocol, state, user identity, application ID, or cloud security policy**. A single rule allowing port 443 is insufficient without knowing **which interface/zone** packets hit and whether rules match **pre- or post-NAT tuples**.

### 7.1. Stateful vs. Stateless Along the VPN Path

| Control type | Typical behavior | What must be checked |
| --- | --- | --- |
| **Stateful firewall** | Tracks TCP/UDP/ICMP sessions; replies for permitted sessions pass via state | Did SYN hit this device, does state exist, NAT mapping, timeout, HA sync |
| **Stateless ACL / cloud NACL** | Evaluates inbound/outbound rules independently | Allow both request packets and reply ephemeral ports in the right direction |
| **IPsec traffic selectors/policy** | Which traffic qualifies for protection/SA capture | Does it reflect **post-NAT** addresses per platform order? |
| **Host firewall** | Rules on endpoint or container/namespace | OS INPUT/OUTPUT and listen/response path |
| **Network ACL/cloud SG/NSG** | Provider/resource-specific semantics | Verify exact ENI/subnet/NIC/route zone and stateful behavior |
| **Application/proxy policy** | TLS/HTTP auth/WAF/gateway/mTLS | Has TCP established, who generated the HTTP/TLS error |

### 7.2. Why Ephemeral Ports Matter on the Return Path

~~~text
No-NAT TCP flow:
  Request: 10.10.1.25:52000 → 10.20.2.80:443
  Reply:   10.20.2.80:443   → 10.10.1.25:52000

For a stateless ACL:
  Forward: destination TCP/443 must be permitted.
  Return:  destination TCP/52000 must be permitted.
~~~

Do not confuse the reply's `source port=443` with the **destination port** checked by the client-side/egress stateless ACL. On a stateful device holding a valid TCP session, the response is permitted by state **without needing a rule for every ephemeral port**; however, this depends on vendor/zone/flow tracking, especially if replies hit **another device**. UDP protocols without TCP handshakes may also be tracked via timeouts/pseudo-state, differing from TCP semantics.

### 7.3. NAT, Firewall, and Crypto Order Differs by Product

Some platforms evaluate firewall policy on **original destination/source**, others show **translated tuples**, or the same product has pre- and post-NAT steps. Before attributing why a rule did not match:

1. Check the pipeline documentation for the **exact vendor/version/mode**.
2. Read packet captures at **ingress, egress, VTI/tunnel**, and NAT translations.
3. Check match counters/hit logs of the **exact rule**, not just rule presence in config.
4. Determine **when**, in which zone, and on original vs. translated tuple the flow dropped.
5. Note anti-spoofing, reverse path filtering (`rp_filter`), invalid state, and asymmetric return exceptions.

### 7.4. Opening Only the Application Port Is Not Enough for IPsec

Establishing IPsec on the underlay may need **IKE UDP/500**, **NAT-T UDP/4500**, or **ESP (IP protocol 50)** depending on NAT/implementation; some solutions use other transports. This is **traffic between VPN peers**, not backend TCP/443. A firewall might pass IKE while blocking the ESP/UDP 4500 data path. Conversely, IKE/SA UP and outer packets can be fine while inner TCP/443 is blocked inside the destination network.

Do not automatically open `UDP/500, UDP/4500, ESP` to all Internet sources; allow only **exact peer CIDRs and required features** per architecture. **AH (IP protocol 51)** and other IPsec variants have different NAT constraints; do not assume they are needed/supported. For WireGuard/OpenVPN/SD-WAN, ports, handshakes, and encapsulation differ — verify the actual technology rather than applying IPsec formulas.

## 8. Route-Based vs. Policy-Based IPsec: Selectors Are Not Routes

Two IPsec site-to-site VPNs can have very different forwarding models:

| Model | Common traffic selection | Symptoms/evidence to verify |
| --- | --- | --- |
| **Policy-based IPsec** | Defines local/remote protected subnets or traffic selectors; matching traffic is encrypted | Do selectors cover the right prefix **after NAT**? Does the SA select right protocol/port? |
| **Route-based IPsec / VTI** | Route/FIB directs inner packets into a virtual tunnel interface; IPsec protects per SA/VTI config | Are route/interface/VRF right, VTI up, counters rising? Selector may be broad like `0.0.0.0/0` without routing all traffic through the tunnel |
| **Cloud managed VPN attachment** | Route propagation/static routes + cloud SDN/attachment + IPsec peers | Accepted BGP routes, subnet route association, tunnel/attachment state, cloud firewall |

A route-based tunnel with broad traffic selectors **does not remove** the need for routes, firewall/NAT, and traffic policies. A policy-based tunnel with accurate selectors **does not guarantee** the server returns over the same tunnel; routing and platform integration still govern.

### 8.1. Pre- and Post-NAT Selectors Must Be Checked per Device

Example:

~~~text
Intent:
  Original office source:  10.10.1.25
  SNAT office source:      172.30.10.25
  Cloud destination:       10.20.2.80

Hypothetical Child SA traffic selector:
  Local  10.10.0.0/16
  Remote 10.20.0.0/16

If IPsec matching evaluates translated source 172.30.10.25,
  172.30.10.25 ∉ 10.10.0.0/16
  → flow may not be protected under that Child SA.
~~~

Do not edit selectors to `0.0.0.0/0` to “allow everything”: that can pull unintended traffic into the tunnel or conflict with other VPNs. Compare local/remote protected networks **on both peers**, along with NAT order, crypto ACLs, negotiated selectors, and SA counters.

### 8.2. Multiple Child SAs or Overlapping Selectors

A peer may establish multiple Child SAs for different CIDRs/protocols. If BGP routes change while SA selectors cover only old networks, some destinations work and others drop even while `IKE SA established` persists. With **overlapping selectors**, devices may choose an SA by policy/priority unexpectedly; verify packet, SPI/counter, and selector associations per vendor docs.

### 8.3. Route-Based Interface UP Does Not Prove the Data Plane

Interface `vti0`/`ipsec0` being `UP` is a network interface/SA-attachment property; it can still happen that:

- The target route selects another interface due to FIB/PBR/VRF.
- The Child SA expired/failed rekey or has mismatched selectors.
- A firewall drops packets before entering VTI or after decryption.
- Outer ESP/UDP 4500 is dropped by the underlay.
- The return route to the post-NAT source chooses another tunnel.
- MTU is too large, causing outer fragments/PTB to be blocked.

Do not diagnose solely from `ip link show vti0`. Read counters **per flow/time window** and verify packets at both ends of the tunnel.

## 9. IKE, ESP, and NAT Traversal Do Not Mean Application NAT

### 9.1. Layers in Site-to-Site IPsec

~~~text
Inner application packet (no SNAT):
  IPv4 src=10.10.1.25 dst=10.20.2.80, TCP src=52000 dst=443

Outer transport without NAT-T (ESP tunnel mode model):
  IPv4 src=198.51.100.10 dst=203.0.113.20, IP protocol ESP (50)
  ESP encapsulates encrypted inner traffic

Outer transport NAT-T:
  IPv4 src=198.51.100.10 dst=203.0.113.20, UDP dst=4500
  UDP-encapsulated ESP payload
~~~

In NAT-T, an external NAT may change the **outer peer public source IP/UDP port**, yet that **does not change `10.10.1.25` inside the inner TCP packet**. To prove inner NAT, inspect **decrypted packets or translation tables/application logs**, not just outer UDP/4500 captures.

### 9.2. Three Traffic Types to Separate on the Peer Link

| Packet type | Common appearance | Does not prove |
| --- | --- | --- |
| **IKE negotiation** | UDP/500 and/or UDP/4500, SA establishment/rekey logs | App TCP/443 was carried by the tunnel |
| **ESP data** | IP protocol 50 or UDP-encapsulated ESP on 4500 | Inner packet reached backend or reply returned |
| **NAT keepalive/DPD** | Small UDP packets between peers, vendor-specific keepalive/liveness | Application payload is crossing the tunnel |

Depending on NAT, firewalls, and implementation, IKE may use UDP/4500 even when separate native ESP is unseen. Some platforms use IPsec over TCP or another transport; **do not treat UDP/4500 as the sole condition**. Because ESP is encrypted, standard outer captures show only peer IPs, SPI/sequence/size; inner contents must be inspected on the decrypted side via authorized means.

### 9.3. Rekey, DPD, and HA

During a Child SA rekey, **old and new SAs may coexist across the transition**; brief packet loss is not automatically a firewall/NAT error. DPD/liveness signals peer reachability per a specific mechanism, not backend routing health. During failover between peer gateways, NAT state/session ownership can move; **open TCP connections may drop even after the new tunnel is up and BGP converged**.

To conclude a fault occurred due to rekey/HA, align timestamps of **IKE events, Child SA SPI/counters, NAT translations, BGP/route changes, and TCP retransmissions**, rather than correlating events merely because they happened “around that time”.

## 10. CIDR Overlap, VRF, and Twice NAT in Hybrid Networks

Connecting two organizations that reused the same CIDR is common. Suppose both networks use `10.10.0.0/16`:

~~~text
Office A:   user app = 10.10.1.25
Cloud B:    real API = 10.10.2.80
Routing at both sites contains local 10.10.0.0/16
~~~

If the office app calls `10.10.2.80`, the router may treat it as a **local LAN address** and never send it to the VPN. Even with flawless IPsec peers, **local overlap routing** can prevent inner traffic from ever entering the tunnel.

### 10.1. Managed Virtual Prefixes Design

Example of a twice-NAT design:

~~~text
Real office source:         10.10.1.25
Translated office source:   172.30.10.25

Real cloud backend:         10.10.2.80
Virtual cloud destination:  172.31.20.80

Client A calls virtual destination 172.31.20.80:443.
At selected NAT stages:
  10.10.1.25 → 172.30.10.25 (SNAT)
  172.31.20.80 → 10.10.2.80 (DNAT)

Server B sees:
  172.30.10.25:translated-port → 10.10.2.80:443

Return must traverse compatible NAT state to map:
  10.10.2.80 → 172.31.20.80
  172.30.10.25 → 10.10.1.25
~~~

This is a **logical model**; it does not promise NAT stages sit on one gateway, occur in a fixed order, or translate at a specific hop. The design requires **non-overlapping virtual addresses, DNS/routing to the virtual destination, return routing to the virtual source, IPsec selectors for translated prefixes**, and matching stateful firewall policies. If both sides independently NAT the same flow, coordinate mapping/ownership so reply packets reverse-translate properly.

### 10.2. One Direction “Working by Real IP” Does Not Prove Overlap Is Solved

A cloud host may reach `10.10.1.25` because cloud routing chooses a VPN, while the office calling `10.10.2.80` hits a local route. **Directional asymmetry is not necessarily a firewall**; a local connected prefix can outrank the VPN route. Check `ip route get` with source/destination at each site, real/virtual DNS answers, selectors, and NAT tables.

### 10.3. VRF/Policy-Based Routing Instead of NAT?

VRFs and segmentation separate routing contexts with identical CIDRs on some platforms. However, applications still need to know **which endpoint address/namespace** to target or use an explicit proxy/identity mapping; VRFs do not make two hosts with the same IP globally unique across the hybrid fabric. Verify **VRF membership, route leaking, firewall zones, DNS, and target selection**, never treating VRF as a design-free fix.

## 11. Clouds and SD-WAN: Same Principles, Different Objects

A cloud-managed VPN performs many steps in the SDN plane, so a packet capture on a guest VM **does not show the full gateway/crypto path**. With managed VPNs, combine route tables, attachment/policy/flow logs, and VPN service telemetry.

| Model | Components to cross-check | Commonly missed faults |
| --- | --- | --- |
| **AWS Site-to-Site VPN** via VGW/TGW | VPN connection/tunnels, BGP/static routes, TGW route table associations/propagations, VPC subnet routes, SG/NACL, customer gateway NAT | BGP learned route missing in relevant VPC/TGW forwarding; translated source not propagated |
| **Google Cloud HA VPN/Cloud Router** | VPN tunnel state, Cloud Router BGP sessions/advertisements, VPC dynamic routing, firewall, VM NIC/source IP, appliance policy routing | BGP established yet dynamic route/filter/region scope misses subnet/backend |
| **Azure VPN Gateway/Virtual WAN** | Connection/tunnel, BGP peer/learned routes, VNet UDR/effective routes, NSG, hub route intent/firewall, NIC return path | Route to VPN works yet return picks different NVA/Virtual WAN hub; policy or NAT state lost |
| **SD-WAN appliances** | Overlay path steering, SLA classes, NAT/firewall sessions, route preference, symmetry/HA sync | Forward uses link A, return uses link B without shared state |
| **WireGuard / OpenVPN / proprietary tunnel** | Crypto/peer AllowedIPs/routes, UDP/TCP port, firewall, source NAT/return route | Tunnel keepalive/handshake OK yet peer routes or source policy wrong |

This is a **conceptual checklist**, not claiming every SKU/version/cloud region exposes identical fields/features. On managed VPNs, some gateways prohibit direct packet capture; **do not deploy unauthorized appliances/privileged probes** to bypass that restriction.

### Path Breakdown to Trace on Cloud

~~~text
On-prem app → on-prem LAN firewall → customer gateway/VPN peer
    → encrypted transit → cloud-managed VPN endpoint
    → cloud attachment / transit / VPC-VNet route table
    → cloud subnet policy → VM/Pod backend

Reply:
VM/Pod backend → cloud subnet effective route
    → attachment / cloud VPN peer → encrypted transit
    → customer gateway / NAT state / LAN firewall → on-prem app
~~~

**If no cloud VM packet capture exists yet flow logs report ACCEPT**, that is still evidence only at the supported log point. Do not conclude the app received TCP data or replies exited the VPN tunnel. State the **level** clearly: route configured, BGP accepted, dataplane counters, flow observed, TCP established, and application outcome.

## 12. Read-Only Diagnostic Commands: Routing, Sockets, NAT, and SAs

The following commands illustrate Linux, strongSwan, and common utilities. **Not every appliance/VM has all binaries**; interface names, log paths, and IPsec representations vary by vendor/kernel. First confirm **exact system, namespace/VRF, access privileges, timestamp, and IP/port pair**. Run only on authorized environments; never copy full logs containing secrets.

### 12.1. On Client A: Sockets, Source, and Actual Route

~~~bash
# Read-only:
date -Is
ip -br address show
ip -4 rule show
ip -4 route show table main
ip -4 route get 10.20.2.80
ss -nto

# One request to an authorized service, time-bounded:
curl -v --connect-timeout 3 --max-time 10 \
  https://api.internal.example.test/health
~~~

`api.internal.example.test` is an illustrative name; there is no live endpoint in this lesson. If DNS returns an IP other than `10.20.2.80`, **stop assuming the old destination** and inspect split-horizon DNS/service discovery. `ip route get` on the client may show only the **LAN default gateway**, insufficient to see routing on the on-prem router; read routes on gateway A and cloud B separately.

**Note on `curl`:** TLS certificate hostnames must match the real FQDN. Never add `-k` to hide SAN/CA errors; `--connect-timeout` is the tool's limit, **not** a VPN/firewall timer. If the client uses an HTTP proxy, it may connect to the proxy instead of the backend directly; record `HTTPS_PROXY`/`NO_PROXY` and the real source tuple.

### 12.2. On Linux Gateway A: Route/PBR and Counters

~~~bash
# Only if authorized on the right Linux gateway/network namespace:
date -Is
ip -br link show
ip -4 rule show
ip -4 route show table all

# Check expected route to cloud/backend:
ip -4 route get 10.20.2.80

# Test from different source if PBR depends on source:
ip -4 route get 10.20.2.80 from 10.10.1.25

# If a VTI tunnel interface named vti0 exists:
ip -s link show dev vti0
~~~

`ip route get ... from 10.10.1.25` simulates kernel lookup and **does not replicate every forwarding rule on a gateway**, especially when the source is outside the namespace/VRF or involves `iif`, fwmarks, conntrack marks, or vendor fast paths. A `Network is unreachable` error from lookup may simply mean the source is invalid in that test context. For faithful forwarding lookup, use the **exact ingress interface/VRF/mark** per device policy and verify with counters/real packets.

### 12.3. NAT/Firewall Rules and Conntrack (Handle Sensitive Data Carefully)

~~~bash
# Read-only and only when authorized; output can be very sensitive:
sudo nft -a list ruleset

# Or on older iptables systems:
sudo iptables -t nat -S
sudo iptables -S

# If conntrack-tools is installed, read the relevant flow:
sudo conntrack -L -p tcp --orig-src 10.10.1.25 \
  --orig-dst 10.20.2.80
~~~

Reading `conntrack` at one instant is a **snapshot**; sessions may have timed out/evicted or been offloaded out of the expected table. It may show original/reply tuples per kernel and NAT semantics; verify the right flow/namespace/zone rather than concluding packets never passed just because the tuple is absent. `nft`/`iptables` provide rule counters, yet aggregate counters do not prove a specific request if other traffic also matches.

**Do not run** `conntrack -F`, `iptables -F`, `nft flush ruleset`, `ip route replace`, `ip link set mtu`, or reset IKE/IPsec SAs in a read-only workflow. They can disrupt multiple tenants/flows and destroy investigative evidence.

### 12.4. Inspecting IPsec/IKE State Safely

~~~bash
# Some strongSwan systems have swanctl:
sudo swanctl --list-sas

# When authorized to read logs over a narrow window (unit name depends on distro):
sudo journalctl --since '2026-12-08 10:00:00' \
  --until '2026-12-08 10:05:00' --no-pager
~~~

Timestamps are **examples to replace with the real incident window**. `swanctl` may be absent, service units/log sources may differ, or output may include peer identities/PSK-related metadata; extract only **SA status, SPI, selectors, and byte/packet counters** as appropriate. **Avoid dumping full `ip xfrm state`/configs into tickets**: depending on configuration, it can expose **sensitive key material/crypto parameters**. Use redacted/counter views per organizational security guidance.

An SA's counters incrementing does not prove A→B incremented them: multiple sessions can share one SA. Combine **packet timestamps/inner tuples, SA selectors, SPI/counters, and outer peer captures** instead of expecting one aggregate metric to prove app traffic.

### 12.5. On Server B: Listener and Return Path to Actual Source

~~~bash
# On the exact host B or namespace running the API process:
date -Is
ip -br address show
ss -lnt
ip -4 rule show

# NO-NAT case: server replies to original source 10.10.1.25
ip -4 route get 10.10.1.25

# Gateway A SNAT case: server actually sees source 172.30.10.25
ip -4 route get 172.30.10.25
~~~

**Frequently missed detail:** both `route get` calls may return the **same default gateway** inside guest B, while the **cloud subnet effective route/NIC/firewall attachment** behind it differs. For managed VPNs, inspect the **actual cloud VPC/VNet route table association**, route propagation, and tunnel attachment, not just commands inside the guest.

## 13. Four-Stage Packet Capture: Pre-NAT, In-Tunnel, Post-NAT, and Return

When configuration outputs cannot explain the timeout, observe **one authorized transaction** with **timestamps and narrow BPF**. Every capture must state **which interface, pre- or post-NAT, and inner or outer traffic**; two captures “having different source IPs” can be completely right due to translation.

### 13.1. Capture Points and Expected Packets

| Point | Outbound packet (example with SNAT A) | Return packet to expect |
| --- | --- | --- |
| **Client A/LAN pre-NAT** | `10.10.1.25:52000 → 10.20.2.80:443 SYN` | `10.20.2.80:443 → 10.10.1.25:52000 SYN-ACK` |
| **Post-SNAT A, pre-encrypt** | `172.30.10.25:61000 → 10.20.2.80:443 SYN` | `10.20.2.80:443 → 172.30.10.25:61000 SYN-ACK` |
| **A/B outer WAN** | ESP or UDP/4500 between public peer addresses | Outer ESP/UDP 4500 from B to A |
| **Post-decrypt B, pre-backend** | `172.30.10.25:61000 → 10.20.2.80:443 SYN` | `10.20.2.80:443 → 172.30.10.25:61000 SYN-ACK` |
| **Server B** | Server sees translated source if SNAT is active | Does server actually emit SYN-ACK/HTTP response? |

If DNAT/twice NAT is present, add **virtual destination and real backend** columns rather than treating the tuples above as fixed for every design. A **layer-7 proxy** creates a second TCP connection with completely different sequence numbers/ports, requiring request IDs or proxy logs to correlate.

### 13.2. Capturing Inner TCP at Source and Destination

~~~bash
# At LAN/host A, if interface is verified and authorized:
sudo tcpdump -ni eth0 -s 200 -c 120 \
  'host 10.10.1.25 and host 10.20.2.80 and tcp port 443'

# On VTI interface pre-encrypt or post-decrypt if platform exposes it:
sudo tcpdump -ni vti0 -s 200 -c 120 \
  'tcp and host 10.20.2.80 and port 443'

# At cloud VM/backend B:
sudo tcpdump -ni eth0 -s 200 -c 120 \
  'tcp and host 172.30.10.25 and port 443'
~~~

Names `eth0` and `vti0` are illustrative; some platforms do not expose decrypted packets on such tunnel interfaces or use hardware offloading. If the source IP at B is actually `10.10.1.25` (no-NAT), filtering `172.30.10.25` **will drop every packet**; set capture filters to the **verified original/translated tuple**.

### 13.3. Capturing Outer IPsec on WAN

~~~bash
# Verified WAN interface; example filter:
sudo tcpdump -ni wan0 -s 180 -c 150 \
  '(host 198.51.100.10 or host 203.0.113.20) and (udp port 500 or udp port 4500 or esp)'
~~~

From an outer pcap you see **UDP/500, UDP/4500, ESP, byte/packet counts, outer IPs, and direction**, not encrypted inner TCP/443 in the clear. Outer NAT routers may change outer peer IP/port; other appliances use direct ESP, vendor transports, or offload. **Absence of ESP** does not mean the VPN carries no data if data is UDP/4500-encapsulated.

### 13.4. Diagnosing TCP SYN/SYN-ACK at Four Points

~~~text
P1 client A:  SYN out                  [yes]
P2 gateway A pre-encrypt: SYN          [yes, post-NAT]
P3 cloud B post-decrypt: SYN           [yes]
P4 server B: SYN                       [yes]
P4 server B: SYN-ACK reply             [yes]
P3 cloud B: SYN-ACK into tunnel        [no]

First investigation direction:
  Route from server to post-NAT source,
  cloud firewall/subnet policy and return forwarding,
  SYN-ACK source/dst IP/port.
Do not prioritize resetting IKE SA because outbound already reached server.
~~~

Another case:

~~~text
P1: SYN out [yes]
P2: SYN pre-encrypt [yes]
P3: SYN post-decrypt [no]

First investigation direction:
  route/selector choosing SA, outer ESP/UDP4500, IPsec counters,
  gateway/cloud attachment, anti-replay/policy,
  and which device may drop after encryption.
~~~

**Do not turn “packet not seen” into absolute proof** if the capture point was wrong, the filter mismatched NAT tuples, snaplen was short, captures dropped packets, clocks skewed, or packet offload/fast-path bypassed the hook. Verify interfaces, counters, and run a single authorized transaction to minimize noise.

### 13.5. Flow Logs, NAT Logs, and Packet Drops

| Source | Useful data | Limitations |
| --- | --- | --- |
| **NAT session table** | Original/translated tuples, mapping timeout/state | May omit offloaded/expired sessions or use a different table/zone |
| **Firewall traffic log** | Rule ID, source/destination/zone, pre/post-NAT, accept/drop reason | Logs may be sampled or formatted vendor-specifically |
| **IPsec SA counters** | In/out bytes/packets, selectors, peer state | Aggregate counters do not isolate flow A if multiple flows share SA |
| **BGP route monitoring** | Prefixes advertised/received/selected, next hop | Accepted route does not prove packets get through |
| **Cloud VPC/VNet flow log** | Per-interface flow tuple, action, byte count | ACCEPT does not prove TCP/HTTPS; has gaps/sampling |
| **Host pcap** | SYN/SYN-ACK/RST, retransmissions, MTU/ICMP | Offload, drops, BPF, and capture placement limits |
| **App logs/tracing** | Request ID, TLS/HTTP/gRPC codes, dependency latency | Absent if packets never reach app; sampling may skip |

### 13.6. ICMP Must Not Be Ignored

A router along the tunnel path can emit **ICMP Destination Unreachable**, **ICMP Fragmentation Needed** (IPv4 type 3/code 4 when DF is set), or **ICMPv6 Packet Too Big**. Systems may report `Host unreachable` due to route/tunnel policy rather than the server app failing; ICMP may also be rate-limited by firewalls. Capture ICMP concurrently when symptoms appear only on large packets or unrouted paths. Do not use a passing small ping as proof all TCP data passes the VPN.

## 14. MTU, MSS, and Timeouts That Look Like Firewall/NAT

VPNs add **outer IP/ESP/UDP/4500, authentication tags, padding**, and possibly GRE/VXLAN, PPPoE, or lower-layer encryption. Packet sizes can exceed the underlay **path MTU** even when inner packets fit Ethernet/LAN MTU. That produces a misleading symptom: **small TCP SYN succeeds, yet large HTTP requests/responses retransmit or large-payload TLS handshakes stall**.

### 14.1. An Illustrative Calculation, Not a Config Value

~~~text
Assume:
  Underlay path MTU between VPN peers = 1500 B
  Actual packet IPsec/NAT-T overhead = 80 B (hypothetical example)
  Inner IP packet attempted = 1450 B

Outer required size ≈ 1450 + 80 = 1530 B > 1500 B
Simple model inner ceiling ≈ 1500 - 80 = 1420 B
~~~

**80 B is only an example assumption**, not a fixed IPsec overhead. ESP padding, ICV/tag, mode, outer IPv4/IPv6, NAT-T, vendor offload, and extra encapsulations all change overhead. Before concluding, establish the **true underlay PMTU**, not just NIC MTU, and **wire packet** lengths at the right point.

### 14.2. TCP MSS Does Not Protect UDP/QUIC

The TCP MSS option advertised in SYN helps bound TCP payload segments; some VPN appliances use **MSS clamping** to avoid oversized TCP packets. However:

- MSS clamping **does not affect UDP/QUIC, UDP DNS, ICMP, or some encapsulated traffic**.
- TCP handshake success does not prove DATA over the same route/PMTU will succeed.
- TCP segmentation offload (TSO/GSO) can make host pcaps show logical packets larger than wire MTU.
- IPv4 **Fragmentation Needed** and IPv6 **Packet Too Big** must be permitted and processed cleanly along the datapath. IPv6 routers do not fragment forwarded packets.
- Tunnel routes can vary across peers or AZs; do not infer PMTU from one test in the same site alone.

### 14.3. Choosing Discriminating Measurements

| Symptom | Check first | Do not conclude yet |
| --- | --- | --- |
| SYN/SYN-ACK fails even on small packets | Route, crypto selectors, firewall, server listener, and return path | MTU is definitely low |
| SYN completes, large TCP DATA retransmits | TCP MSS/PMTU, ESP overhead, ICMP feedback, server processing | Firewall definitely drops all traffic |
| Small HTTP OK, large gRPC message fails | PMTU/MSS, HTTP/2 flow control, application size limits | Raising all timeouts will fix it |
| TCP OK, large UDP/QUIC fails | UDP datagrams/fragmentation, IPsec overhead, policy | MSS clamp suffices for UDP |
| V4 OK, V6 fails even on small packets | IPv6 routes, selectors, NDP, v6 firewall/return path | V6 PTB is the sole cause |
| Tunnel peers reachable, traffic fails only after rekey | SA/counters/route changes, anti-replay, HA state | Only need to raise MTU |

A DF `ping` test with stepping payloads (when authorized) can give a **clue to the MTU threshold**, yet **never replaces a TCP/UDP transaction between the exact source/destination**. Rate-limited or blocked ICMP Echo can coexist with healthy TCP/443. When measuring packet sizes, change one variable at a time and avoid heavy load probes in production.

## 15. Decision Tree: Finding the First Hop Where Packets Stop Progressing

~~~mermaid
flowchart TD
    A["Client A times out to B:443 via VPN"] --> B["Exact source/dst, port, time,\noriginal vs. translated addresses?"]
    B --> C["Check route/PBR and NAT at A"]
    C --> D{"Does SYN enter crypto/tunnel under right SA?"}
    D -- "No" --> E["Route, no-NAT/SNAT rule,\nselectors, zone firewall"]
    D -- "Yes" --> F{"Does B gateway decrypt/receive inner SYN?"}
    F -- "No" --> G["Underlay ESP/NAT-T, SA counters,\nanti-replay, attachment/crypto policy"]
    F -- "Yes" --> H{"Does server B receive SYN?"}
    H -- "No" --> I["Cloud subnet/host firewall,\nDNAT, backend route"]
    H -- "Yes" --> J{"Does B emit SYN-ACK?"}
    J -- "No" --> K["Listener, reject/local policy,\nbackend state"]
    J -- "Yes" --> L{"Does reply return via tunnel to stateful gateway?"}
    L -- "No" --> M["Route to post-NAT source, BGP,\nPBR/VRF, stateful asymmetric path"]
    L -- "Yes" --> N{"Does A reverse-NAT and client receive reply?"}
    N -- "No" --> O["NAT mapping timeout, failover,\nLAN firewall/return path"]
    N -- "Yes" --> P["TLS/HTTP/gRPC and DATA-size/PMTU"]
    E --> Q["Record evidence and next check"]
    G --> Q
    I --> Q
    K --> Q
    M --> Q
    O --> Q
    P --> Q
~~~

### 15.1. Follow the Decision Tree by Evidence, Not Assumption

If B already received SYN and sent SYN-ACK, the hypothesis “IKE is not up” is inadequate because **at least one packet already got through**; pivot to **return path, NAT state, egress NACL, and TCP response capture**. If A sent SYN yet it is absent before encryption, prioritize A's route/PBR/firewall/no-NAT rules. If TCP establishes yet TLS certificate fails, do not edit IKE/routes.

### 15.2. The “First Drop Point” Rule

Turn each hop into a testable statement:

~~~text
H1: A sent SYN to the right real/virtual destination.
H2: NAT/firewall A accepted translated SYN on the right 5-tuple.
H3: Tunnel A encrypted packet into Child SA with right selectors.
H4: Tunnel B decrypted packet and forwarded to backend network.
H5: B actually received SYN and emitted SYN-ACK.
H6: Reply routed toward destination seen post-NAT.
H7: Reply traversed matching NAT/firewall state.
H8: A received SYN-ACK and TCP established.
H9: TLS/HTTP returned valid application result.
~~~

Mark **PASS/FAIL/UNKNOWN** for each H with tool and timestamp. **UNKNOWN must never be turned into FAIL** merely for lack of packet capture or log access. If two captures disagree, check pre/post-NAT BPF filters, hardware offloading, and clock skew before locking root cause.

### 15.3. Identical TCP Timeout Has Multiple Causes

| Last observed point | Important possibilities | Strong counter-evidence |
| --- | --- | --- |
| A routes to ISP instead of tunnel | FIB/PBR or missing advertised route | Effective route picks tunnel interface with exact source/mark |
| A pre-crypto has SYN, B sees nothing | SA selector/outer ESP/UDP 4500/underlay | Outer packets reach B and B decrypt counters match flow |
| B gateway gets inner, server sees nothing | Cloud subnet firewall, DNAT/backend route | Server pcap sees SYN with right translated tuple |
| Server sees SYN, no SYN-ACK | Backend listener/host policy | Server pcap sees SYN-ACK, proving emission |
| Server emits SYN-ACK, client gets nothing | Return route/ACL/state/NAT | Reply capture spans hops and client receives it |
| TCP OK, TLS/HTTP fails | Certificate/SNI/ALPN, proxy/app/dependency | TLS/HTTP logs show data-phase network cause (PMTU) |

**Do not mass-reset tunnels**, as that destroys SAs/NAT sessions, alters state without finding the cause, and widens blast radius across services. Evidence-gathering remains valuable even if owners later decide on a controlled failover/rekey.

## 16. Twelve NAT, Firewall, and Return-Path Diagnostic Cases

### Case A — SNAT Succeeds, Cloud Lacks Route Back to Translated Prefix

**Symptom:** Client `10.10.1.25` calling server `10.20.2.80:443` times out. Post-decrypt cloud capture and server see SYN from source `172.30.10.25`; server emits SYN-ACK. Both VPN peers show SAs established.

~~~text
Client original source:    10.10.1.25
Gateway A SNAT source:     172.30.10.25
Server received source:    172.30.10.25
Cloud return route:        10.10.0.0/16 → VPN (present)
Cloud return route:        172.30.10.0/24 → missing
Reply destination:         172.30.10.25
~~~

**Evidenced conclusion:** Cloud must route the **translated source prefix** back to the right VPN/NAT gateway. A route to the original office CIDR does not handle post-SNAT replies. Measure effective routes on subnet B, route advertisements/propagation, selectors, and SYN-ACK packets before fixing; do not use IKE status as return-path proof.

### Case B — Internet Masquerade NAT Accidentally Catches VPN Traffic

**Symptom:** After deploying a broad masquerade rule, VPN remains UP yet office→cloud traffic times out. NAT logs show internal source `10.10.1.25` rewritten to public/WAN IP `198.51.100.10` instead of preserved or placed in the intended VPN pool.

**Explanation:** An Internet NAT rule lacking proper scope or no-NAT exemption can match inner VPN traffic. If selection/routing/firewalls expect `10.10.0.0/16` while post-NAT packets carry the WAN address, Child SAs fail to match or the cloud lacks a return route. Inspect **rule hits, translated tuples, NAT order, and selectors**; do not widen all prefixes in the VPN to “fix”.

### Case C — IPsec Selectors Exclude Post-SNAT Source

**Symptom:** Route selects the tunnel and firewall permits TCP/443, yet Child SA counters for the flow do not rise while IKE is established and other traffic works.

~~~text
Local Child SA protected source: 10.10.0.0/16
Remote protected target:         10.20.0.0/16
Traffic source after SNAT:       172.30.10.25
Target:                          10.20.2.80
~~~

**Explanation:** If the device evaluates selectors against the translated tuple, `172.30.10.25` falls outside `10.10.0.0/16`. Read negotiated selectors **on both sides**, real NAT/crypto order, counters, and flow captures. Do not change selectors to `0.0.0.0/0` on a policy-based tunnel, which can leak unintended traffic.

### Case D — DNAT Reaches Backend, Reply Bypasses NAT Gateway

**Symptom:** A calls virtual `172.31.20.80:443`. Cloud gateway DNATs to `10.20.2.80:8443`; server receives SYN and sends SYN-ACK. Client times out; server return route selects another transit/firewall bypassing the gateway holding DNAT state.

**Explanation:** Reverse DNAT must traverse the **matching stateful translation path** so the client sees replies from the virtual destination/port. If server replies bypass the NAT node, responses carry a mismatched source or are dropped by stateless/stateful firewalls. Inspect routes to the real/translated client source, DNAT mappings, and TCP 5-tuples across points; do not merely open more backend ports.

### Case E — Stateless NACL Permits Request, Blocks Ephemeral Reply

**Symptom:** Cloud server sees SYN and emits SYN-ACK. Stateful security group permits inbound TCP/443 from office VPN. However, NACL ingress allows TCP/443 while NACL egress allows only TCP destination port 443.

~~~text
Client SYN:     10.10.1.25:52000 → 10.20.2.80:443
Server SYN-ACK: 10.20.2.80:443 → 10.10.1.25:52000
Reply destination port = 52000 (client ephemeral port)
~~~

**Explanation:** A stateless ACL must permit **reply TCP destination port 52000** and the return CIDR. In AWS NACLs, rule ordering, both ingress/egress, and subnet association matter; stateful SGs do not make NACLs stateful. If SNAT/PAT is used, check the real **translated** reply port; do not blindly open all ephemeral ports or declare a cause without drop logs/captures.

### Case F — HA Failover Loses NAT Session State

**Symptom:** After failing over from VPN/firewall F1 to F2, many open TCP sessions drop; new TCP connections mostly succeed. Both new IKE/Child SAs and BGP peers are UP.

**Evidence:** NAT mapping `10.10.1.25:52000 ↔ 172.30.10.25:61000` existed only on F1. F2 receives reply `10.20.2.80:443 → 172.30.10.25:61000` without state/mapping to reverse-translate it.

**Explanation:** Tunnel UP and route convergence do not guarantee **existing stateful sessions** survive. Check HA state synchronization, NAT pool ownership, path symmetry, session timeouts, and timeline. Apps need safe reconnect/retry; do not call every post-failover disruption “BGP hasn’t converged” when routes are already right.

### Case G — BGP Established, Translated Prefix Not Advertised

**Symptom:** Cloud VPN BGP session reports Established, cloud VPC learns `10.10.0.0/16` yet lacks route `172.30.10.0/24`; backend sees only the post-SNAT source in the second prefix.

**Explanation:** Inspect **advertised → received → accepted/selected → propagated/effective FIB**, not adjacency alone. A prefix, route filter, route-table import, or more-specific route override may be involved. Check cloud subnet/backend return lookup before proposing advertisement edits; never default-route all traffic into VPN to fix one missing prefix.

### Case H — CIDR Overlap Keeps SYN Out of Tunnel

**Symptom:** Office and cloud both use `10.10.0.0/16`. Office A sends to real cloud backend `10.10.2.80`, yet gateway A does not put the flow onto the protected VPN path; `ip route get` chooses connected LAN.

**Explanation:** Local routes for overlapping CIDRs can outrank the VPN path. Design **virtual prefixes, twice NAT, or VRF/routing contexts** with matching DNS/identity; verify routes to the **virtual destination** rather than forcing firewalls for a target viewed as local. IKE UP cannot resolve IP ambiguity.

### Case I — IKE Works, ESP/NAT-T Data Never Reaches Peer

**Symptom:** IKE keepalives respond and Child SAs are installed, yet outer capture at A shows ESP or UDP/4500 data packets while B sees none of them; tunnel byte counters do not reflect the expected transaction.

**Explanation:** Underlay ACLs, peer NAT mappings, VPN gateway security settings, or MTU/fragment policies can block the **IPsec data path** while IKE control stays alive. Check exact protocol (ESP IP 50, UDP/4500-encapsulated ESP, or vendor mode), pre/post-outer-NAT peer addresses/ports, packet sizes, and capture completeness. Do not assume opening only UDP/500 suffices.

### Case J — Small Healthcheck OK, Large HTTPS/gRPC Payload Times Out

**Symptom:** TCP SYN/SYN-ACK and small requests cross VPN cleanly; large responses retransmit. Tunnel uses NAT-T and an underlay hop has low PMTU; logs/captures suggest **ICMP Fragmentation Needed or IPv6 Packet Too Big** is not reaching and being acted on by the sender.

**Explanation:** Candidate PMTUD black hole; inspect inner/outer packet sizes, IPsec/UDP encapsulation overhead, TCP MSS, ICMP feedback, and hop drops. **Do not raise all timeouts** before understanding packet loss. Distinguish slow server responses, HTTP body limits, or congestion if ACKs/traces show data arrives cleanly.

### Case K — DNS Switched to Virtual IP Outside Route/Selector

**Symptom:** After a deploy, internal DNS `api.partner.example.test` switched from real `10.20.2.80` to virtual `172.31.20.80`. VPN crypto selectors/routes cover only `10.20.0.0/16`; client SYN to the virtual IP follows the ISP default.

**Explanation:** Endpoint DNS **changes require matching route/crypto policy/DNAT**. Record the DNS answer from the exact client, route to the virtual destination, NAT placement, selectors, and cache TTL. Do not revert DNS to the old IP before confirming the NAT virtual-address and backend contract.

### Case L — TCP/TLS OK, gRPC Deadline Caused by Backend Dependency

**Symptom:** Client/server captures prove TCP handshake, TLS, and bidirectional data ACKs over VPN. A gRPC method querying a database takes 3 seconds and returns `DEADLINE_EXCEEDED`; simple gRPC health still passes.

**Explanation:** For the tested transaction, NAT/firewalls/routes carried TCP/TLS properly; the cause is likely **server, DB, upstream, HTTP/2 flow control, deadlines, or retry logic**. Check request traces, backend logs, TCP retransmissions/zero windows, and dependency latency. If large TCP DATA packets are lost, return to PMTU; if TCP is clean and the DB is slow, do not reset the tunnel.

### Quick Triage Table

| Case | Prominent evidence | First layer to inspect |
| --- | --- | --- |
| A | Translated source lacks return route | Return route/cloud propagation |
| B | Internet NAT rule matches VPN traffic | NAT exemption/order |
| C | Post-NAT source outside protected selector | IPsec policy/Child SA |
| D | DNAT works outbound, reply bypasses state | Reverse DNAT/asymmetric route |
| E | Server emits SYN-ACK to ephemeral port, NACL denies | Return stateless ACL |
| F | HA failover drops old session mappings | NAT/conntrack HA state |
| G | BGP UP yet translated prefix missing | BGP/route import |
| H | CIDR overlap: SYN goes to LAN instead of tunnel | Addressing/routing/twice NAT |
| I | IKE OK, outer ESP/UDP 4500 data missing | Underlay/crypto transport |
| J | Small packets pass, large DATA retransmits | MTU/MSS/PMTUD |
| K | Virtual DNS IP missing from route/selector | DNS → route → NAT/crypto |
| L | TCP/TLS OK, deadline at application | gRPC/L7 dependency |

## 17. 14-Step Investigation Process from Symptom to Evidence

1. **Define the failure in packet and business terms.** Which source A, which FQDN/real/virtual IP, TCP/UDP transport, port, time, HTTP/gRPC status, frequency, one subnet or many?
2. **Lock exact environment and access scope.** On-prem site/VRF, VPN peers, cloud account/region/VPC/subnet, NAT/firewall owner, tunnel ID, active HA node; avoid mixing prod/staging or another site's tunnel.
3. **Verify DNS and endpoint.** What IP does the client actually resolve — split-horizon or virtual IP? If the target changed, which routes/selectors/NAT must cover it?
4. **Write the original 5-tuple.** `src A:ephemeral → dst B:servicePort, protocol`; use logs/client sockets for the **actual source IP**. Never assume which IP a multi-NIC host picks.
5. **Determine NAT translations.** Read original→translated source/destination/ports at every NAT node, hit counters/mapping state; separate inner NAT from outer NAT-T.
6. **Check outbound routing.** On client and gateway A, effective FIB/PBR/VRF to real/virtual target; BGP selected route, gateway/tunnel attachment.
7. **Check SA/crypto selection.** Route-based or policy-based? Do traffic selectors and negotiated Child SAs cover the **tuple at the exact matching stage**, and do crypto counters change on a probe?
8. **Check tunnel underlay.** Outer peer IPs, IKE/ESP/NAT-T packets, firewall/ISP/cloud ACLs, SA SPI/counters; capture if permitted. Never stop at IKE established.
9. **Verify B receives inner packet.** Gateway B post-decrypt → cloud attachment/VPC route/NACL/SG → server host listener. Find the first hop where SYN disappears.
10. **Verify whether server actually replies.** SYN-ACK, RST, or silence? If TCP establishes, move to TLS/HTTP/gRPC. For UDP, check datagram responses/app logs instead of TCP flags.
11. **Check return route from server to observed source.** No-NAT: `10.10.1.25`; SNAT: `172.30.10.25`; DNAT: return must pass DNAT state. Inspect BGP/route import, next hop, and return policies.
12. **Check reverse firewall state/NAT.** Return stateless ACLs and ephemeral ports, HA session synchronization, state timeouts, anti-spoof/`rp_filter`. Match original/reply tuples at both ends.
13. **Rule out confounding variables.** MTU/PMTUD affecting only large packets; DNS cache/proxies; app read/DB latency; capture filters/offloads/drops, clock skew, or disabled flow logs.
14. **Propose approved change and re-measure.** Describe root cause with counter-evidence, owner/blast radius/rollback; test from **exact A to exact B/port**, both new and existing sessions, per IP family/size/route as relevant, error rate, and business outcome.

### 17.1. Checklist Defining Proof Levels

| Status | Interpretation and action |
| --- | --- |
| **CONFIRMED** | Matching packet/counter/log/route evidence for the same flow and time; refutes competing hypotheses |
| **SUPPORTED HYPOTHESIS** | Multiple facts align yet one key capture, route, or counter is missing |
| **NOT OBSERVED** | Packet not seen in a specific window/point; does not prove packet never existed |
| **UNVERIFIED / PERMISSION GAP** | Lacking permission to read state/logs or missing tool; document exact gap |
| **NOT APPLICABLE** | E.g., no application NAT along a verified path; do not generalize to other flows |

### 17.2. Do Not Confuse Application Error Types

| User-visible error | Reasonable direction | Do not infer absolutely |
| --- | --- | --- |
| `No route to host` | Kernel route/ICMP unreachable, policy reject | IKE is definitely DOWN |
| `Connection timed out` | Lost SYN/SYN-ACK or client API app timeout | NAT is definitely broken |
| `Connection refused` | TCP RST/reject from backend/middlebox | DNS is wrong |
| TLS certificate mismatch | SNI/SAN/CA/virtual host identity | VPN selectors are wrong |
| HTTP `502/503/504` | Proxy/upstream/health/app timeout | ESP is blocked |
| gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED` | Transport/proxy/backends/deadline; need traces and TCP | All share one routing cause |

When logs state only “VPN tunnel UP”, record it as **control-plane status**. When `curl` from the VPN gateway itself succeeds yet a LAN client fails, note **different source IP and firewall zone**; gateway tests are not equivalent to forwarded LAN traffic.

## 18. Controlled Practice: Checking a VPN Connection Without Changing Configs

**Hypothetical lab context:** Client A `10.10.1.25` calls server B `10.20.2.80:443`. Gateway A may SNAT to `172.30.10.25`; gateway B receives over IPsec. Technician has read/observe permissions only. Goal is completing the matrix of **original tuple, translated tuple, forward/return routes, SAs, firewalls, TCP response, and application** without modifying firewalls/NAT or restarting VPN.

### Phase 1 — Lock Source, Destination, and Measurement Points

~~~text
Client A: host/OS, subnet/VLAN, actual source IP, source port, timestamp.
Destination: DNS answer, original/virtual/real target IP, service port, protocol.
Gateway A: device/VRF, LAN/WAN/VTI interfaces, NAT owner, SA peer.
Gateway B: cloud/VPN connection ID, route table/attachment, firewall owner.
Server B: real IP/port, OS/container listener, return gateway.
Security: exact partner/source allowlist and permission to test.
~~~

Successful practice does not require reading SA secrets; view only **fields needed to prove** the flow. When managed API gateways/cloud gateways forbid interface capture, mark `UNKNOWN` rather than fabricating data.

### Phase 2 — Linux Client: Source, DNS, TCP, and Route

~~~bash
# Read-only commands:
date -Is
ip -br address show
ip -4 route get 10.20.2.80
ss -nto

# Illustrative name; replace with authorized domain:
getent ahosts api.partner.example.test
curl -v --connect-timeout 3 --max-time 10 \
  https://api.partner.example.test/health
~~~

To preserve hostname/TLS SNI while testing a specific virtual IP per test plan:

~~~bash
# Do not run against unauthorized hosts/resources:
curl -v --connect-timeout 3 --max-time 10 \
  --resolve api.partner.example.test:443:172.31.20.80 \
  https://api.partner.example.test/health
~~~

**Do not use `--insecure/-k`** to mask certificate errors; `--resolve` overrides DNS for `curl` while keeping the URL hostname for Host/SNI and verification. If the FQDN uses split DNS, note the resolver/client vantage clearly; if the app uses an HTTP proxy, recognize the proxy opens the real connection.

### Phase 3 — Windows Client: Route and TCP (If Operating Windows)

~~~powershell
# PowerShell on assigned Windows client:
Get-Date
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Resolve-DnsName api.partner.example.test
Test-NetConnection -ComputerName api.partner.example.test -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
~~~

`Test-NetConnection` tests reachability per its method (TCP connect for TCP ports), **not confirming TLS SAN/HTTP 200**. PowerShell cmdlets may vary across Windows editions/policies; do not mistake a missing cmdlet for a VPN failure. For exact source IP or proxy/PBR verification, inspect endpoint/host routes/connections and packets/logs.

### Phase 4 — Gateway A: Verify Route and NAT Rules

~~~bash
# Only on authorized Linux gateway, check right route/VRF:
ip -4 rule show
ip -4 route show table all
ip -4 route get 10.20.2.80

# Read-only NAT/firewall snapshot (may be sensitive):
sudo nft -a list ruleset

# With conntrack-tools when authorized and flow uses original IP:
sudo conntrack -L -p tcp --orig-src 10.10.1.25 \
  --orig-dst 10.20.2.80
~~~

Cross-check **original src/dst, translated src/dst/port, state timeout, zone, and rule hits**. If no entry appears, ask whether the flow was offloaded/expired, whether packets crossed this device/namespace, or whether logging samples; **do not reset conntrack** to see what happens.

### Phase 5 — Gateway Peers: Read SAs and Outer Flow

~~~bash
# When using strongSwan, view status/counters only:
sudo swanctl --list-sas

# On verified WAN interface, bound packet/capture count:
sudo tcpdump -ni wan0 -s 180 -c 120 \
  '(udp port 500 or udp port 4500 or esp)'
~~~

Seeing IKE/UDP 4500 alone is insufficient; determine **data bytes/packets**, peer IP/port, selectors, SPIs, and whether B decrypted packets. Note outer NAT source/destination if a peer sits behind ISP NAT. Never publish `ip xfrm state` with keys/crypto parameters. If a managed gateway disallows capture, use provider counters/tunnel logs per access permissions.

### Phase 6 — Cloud B: Route for Translated Source and Policy

~~~text
If A has no SNAT:
  Return destination = 10.10.1.25
  Route expected prefix = 10.10.0.0/16 → VPN attachment

If A has SNAT:
  Return destination = 172.30.10.25
  Route expected prefix = 172.30.10.0/24 → VPN attachment

Items to inspect:
  Effective subnet/NIC route, BGP selected/propagated prefix;
  Security group/NSG/VPC firewall and stateless NACL;
  Backend port 443 (or configured backend targetPort);
  Traffic source CIDR, protocol, and reply ephemeral ports.
~~~

On Linux server B if authorized:

~~~bash
date -Is
ss -lnt
ip -4 route get 10.10.1.25
ip -4 route get 172.30.10.25

# If capturing on the right interface:
sudo tcpdump -ni eth0 -s 200 -c 120 'tcp and port 443'
~~~

The two `route get` commands represent **two hypothetical scenarios**, not implying the server receives both sources simultaneously. If guest routing shows only the cloud default gateway, inspect **cloud effective routes** for the subnet/attachment; do not take guest routing as proof traffic crossed the VPN.

### Phase 7 — Correlating SYN, SYN-ACK, and Reverse NAT in a Table

| Vantage point | Outgoing SYN | Returning SYN-ACK | Bounded conclusion |
| --- | --- | --- | --- |
| Client A | ? | ? | Did client emit/receive packets? |
| Gateway A pre-NAT | ? | ? | Original tuple present on LAN? |
| Gateway A post-NAT/pre-encrypt | ? | ? | Translated tuple and reverse mapping? |
| WAN A/B encrypted | ? | ? | Outer data leaving/reaching peers? |
| Gateway B post-decrypt | ? | ? | Inner flow present in cloud? |
| Server B | ? | ? | Did listener receive and reply? |

Replace `?` with **PASS/FAIL/UNKNOWN + timestamp/source evidence**, without guessing. If SYN reached the server yet SYN-ACK did not reach gateway B, check B's routing/policies before deleting SAs. If SYN-ACK reached gateway A yet client missed it, check reverse NAT, LAN firewall/routing, and session ownership.

### Phase 8 — Write the Report, Never “Fix” by Blind Config Changes

At lab completion, write three statements:

1. **Fact:** “SYN from A was SNATed to `172.30.10.25:61000`, B received it and replied SYN-ACK to that address.”
2. **Hypothesis:** “The cloud return route for `172.30.10.0/24` is missing/unpropagated, so replies never enter the tunnel” — **only once supporting route evidence is collected**.
3. **Next check and owner:** “Ask cloud network owner to inspect effective routes/BGP export/import and drop counters; after approved change, re-test TCP/TLS/HTTP from the same client, confirm reverse NAT, and confirm no unintended CIDRs were opened.”

If lacking permission to read a hop, write **“insufficient data”** and specify what must be retrieved; never attempt to work around permissions using privileged containers or disabling security policies.

## 19. Self-Assessment and Exercises with Answers

### 19.1. Quick Questions

| Question/fact | Answer and rationale |
| --- | --- |
| IKE SA `Established` | **Does not prove** backend traffic crosses VPN |
| Child SA installed | Does not prove selectors match **translated flow** or return route |
| BGP neighbor `Established` | Does not prove needed prefix is advertised/imported into FIB |
| Gateway interface `vti0 UP` | Does not prove route/PBR steers flow into `vti0` |
| VPN gateway pings peer public IP cleanly | Proves only one ICMP path/probe; does not confirm ESP/UDP 4500 data |
| Outer UDP/4500 packets present | May be NAT-T/keepalives; does not prove inner TCP/443 reached backend |
| Inner source A = `10.10.1.25`, SNATed to `172.30.10.25` | B sends reply to **`172.30.10.25`** per session |
| SNAT translates source port `52000→61000` | Server reply must address translated port **61000** |
| Cloud has only route `10.10.0.0/16` | Insufficient if server sees source **`172.30.10.25`** |
| SNAT applies only outbound | Reply needs **reverse NAT mapping**; cannot bypass stateful gateway |
| DNAT `172.31.20.80→10.20.2.80` | Return must restore the exact **virtual source** client expects |
| Stateful SG allows SYN | Reply is normally permitted by session; still verify routes/NACLs |
| Stateless ACL inbound allows TCP/443 | Does not guarantee outbound reply to ephemeral client destination port |
| Same CIDR at both sites | Local route may beat VPN; needs proper addressing/VRF/twice NAT |
| `0.0.0.0/0` selectors on route-based VPN | **Does not automatically force** all flows into tunnel; route/policy still governs |
| Public peer NAT-T UDP/4500 | **Distinct from** SNATing inner client IP |
| IKE UDP/500 passes | ESP/NAT-T data can still be blocked by firewalls |
| NAT rule hit counter increments | Does not prove reverse mapping or client receipt of reply |
| Cloud flow log `ACCEPT` | Does not confirm TCP handshake/TLS/HTTP succeeded |
| Server gets SYN, sends no SYN-ACK | Check listener/host policy before blaming return route |
| Server sends SYN-ACK, A gets nothing | Check return FIB/ACL/NAT state/tunnel |
| Gateway A gets post-NAT reply, client gets nothing | Check reverse translation and LAN/firewall forwarding |
| Two HA firewalls lack conntrack sync | Existing sessions can drop after failover despite UP tunnels |
| TCP handshake works, large payload stalls | Suspect PMTUD/MSS or application; gather packet evidence |
| TCP works after MSS clamp, large UDP fails | Expected; MSS clamp does not resize UDP datagrams |
| IPv4 works, IPv6 fails | Check v6 routes/selectors/firewalls/ICMPv6; do not default to blaming DNS |
| DNS virtual destination changed after deploy | May require updated route/crypto selectors/DNAT |
| `ip route get` inside guest B picks cloud default gateway | Does not state cloud subnet effective next hop to on-prem source |
| Linux `conntrack -L` shows no flow | Flow may have expired/offloaded/used another zone; insufficient to say packet never existed |
| Gateway A `curl` to B OK while LAN client fails | Different source/zone/forwarded path; does not prove LAN works |
| TCP/TLS OK, gRPC DEADLINE_EXCEEDED | Check L7 tracing/dependencies; do not default to NAT |
| Capture misses SYN | Verify exact interface, pre/post-NAT BPF, time window, drops/offload |

### Exercise A — Reconstructing the 5-Tuple Across SNAT/PAT

**Prompt:** A `10.10.1.25:52000` calls B `10.20.2.80:443/TCP`. Gateway A translates source to `172.30.10.25:61000`. Write the server-seen request, the server reply, and the reply after reverse NAT back to A.

**Answer:**

~~~text
Original A → gateway:
  10.10.1.25:52000 → 10.20.2.80:443

Translated request B sees:
  172.30.10.25:61000 → 10.20.2.80:443

Server B reply:
  10.20.2.80:443 → 172.30.10.25:61000

After reverse NAT at gateway A:
  10.20.2.80:443 → 10.10.1.25:52000
~~~

If the cloud cannot route `172.30.10.25` back to the VPN, reverse NAT never gets a chance to run. If gateway A failed over without synced mappings, replies can also drop upon reaching site A.

### Exercise B — BGP Established, Return Route Missing

**Prompt:** VPN BGP neighbor is Established. On-prem SNATs `10.10.0.0/16` to `172.30.10.0/24`. Cloud learned only `10.10.0.0/16`. Server sees source `172.30.10.25` and SYN-ACK never reaches A. Should you point the cloud default route to the tunnel?

**Answer:** **No.** You need an effective route for the **translated source prefix `172.30.10.0/24`** via VPN, aligned with selectors/firewalls. Inspect BGP advertised/received/accepted prefixes, import/propagation into the right cloud subnet route table, and route snapshot for `172.30.10.25`. Changing the default route has a huge blast radius and can violate egress policy; propose only a controlled prefix route after verification.

### Exercise C — Stateless NACL and Reply Ephemeral Port

**Prompt:** Client TCP `10.10.1.25:54000` to server `10.20.2.80:443`. Stateful SG/backend firewall allows inbound TCP/443; cloud subnet stateless ACL inbound allows destination port 443 and outbound allows only destination port 443. Server sent SYN-ACK.

**Answer:** SYN-ACK returns to `10.10.1.25:54000`, so the **outbound ACL must evaluate destination port 54000** for the right source/destination CIDR, protocol, and rule priority. Stateful SGs do not make NACLs stateful. If SNAT/PAT is active, evaluate the **translated** ephemeral port at the rule boundary. Propose opening only the required range per design and approval, never all-all.

### Exercise D — Return Bypass After DNAT

**Prompt:** A calls virtual `172.31.20.80:443`; cloud gateway DNATs to real `10.20.2.80:8443`. Server routes replies to A via another cloud NAT lacking DNAT state. A never gets SYN-ACK.

**Answer:** Replies must traverse a **path holding the matching reverse DNAT/NAT state** so the client sees source `172.31.20.80:443`. Inspect backend return FIB and source/destination 5-tuples on servers/gateways, plus HA session sync if applicable. Do not fix by exposing TCP/8443 on the public Internet or altering TLS hostnames.

### Exercise E — CIDR Overlap and Two Kinds of Virtual Addresses

**Prompt:** Office A and Cloud B both use `10.10.0.0/16`. Office app is `10.10.1.25`; real cloud API is `10.10.2.80`. NAT design provides virtual source `172.30.10.25` and virtual destination `172.31.20.80`. Which address should A call, and which source should server B see?

**Answer:** Under the illustrative design, A calls **virtual destination `172.31.20.80`**, not the real IP that could look local. Gateway(s) map **source `10.10.1.25→172.30.10.25`** and **destination `172.31.20.80→10.10.2.80`**, so B sees source `172.30.10.25`. Replies must return through compatible NAT states, routes to virtual prefixes, and corresponding crypto selectors. SNATing A alone is insufficient if the destination still overlaps the office's local CIDR.

### Exercise F — IKE UP, Yet Application Data Never Arrives

**Prompt:** Monitor shows IKE established; `tcpdump` on WAN A sees UDP/500 keepalives and UDP/4500 data, while WAN B sees UDP/500 but no UDP/4500 data in the test window. B sees no inner SYN.

**Answer:** Investigate **underlay firewall/ACL/NAT mapping/UDP 4500 path**, peer IP/ports, and packet capture completeness; also check tunnel MTU if data packets are large. Successful IKE control traffic **does not prove** ESP/NAT-T data delivery. Do not reset tunnels or open UDP/4500 to all Internet sources by guesswork; check only relevant peers and policies.

### Exercise G — HA Failover and Stateful NAT Mapping

**Prompt:** Tunnel A actively switches F1→F2. Apps open new TCP connections cleanly, yet TCP sessions established before failover all time out; peer SAs and routes recovered. Can you conclude cloud policy denies all traffic?

**Answer:** **No.** Working new flows are strong counter-evidence against an all-deny hypothesis. Prioritize **NAT/conntrack state synchronization**: whether F2 holds original/reply mappings of old sessions, whether return paths traverse F2, and whether apps reconnect. HA design may accept dropping old sessions while restoring new ones, yet impact must be measured and safe retries designed rather than resetting the whole network.

### Exercise H — Small TCP Works, Large gRPC Fails

**Prompt:** A calls API B over IPsec. TCP SYN/SYN-ACK complete; healthcheck HTTP/200. A large gRPC response hits retransmissions; WAN NIC MTU is 1500, VPN adds outer overhead, and tunnel MTU is unverified. On-call wants to edit the TCP/443 firewall rule.

**Answer:** No evidence TCP/443 firewall blocks all traffic. Inspect **inner vs. outer packet sizes, underlay path MTU, MSS, ICMPv4 Fragmentation Needed or ICMPv6 PTB, ESP/NAT-T encapsulation, and two-node packet captures**. Also rule out HTTP/2 flow control/DB processing; if TCP ACK/retransmissions look normal, do not blame MTU. **MSS clamping does not fix all UDP/QUIC traffic.**

### Exercise I — Gateway Can Call Itself, LAN Client Fails

**Prompt:** Engineer SSHes into VPN gateway A and `curl https://api.partner.example.test` succeeds. LAN client `10.10.1.25` using the same URL times out. Tunnel status is UP. Is the client app broken?

**Answer:** **No evidence yet.** Gateway-originated flows use a **different source IP/zone/routing/firewall chain than forwarded LAN traffic**; they may skip SNAT/crypto selectors differently. Record source 5-tuples of both attempts, client route/PBR, gateway LAN ingress/firewall, NAT match/translation, and return route for the **client translated source**. Conclude client app fault only after proving the data path/transport to the exact backend works and client logs show a specific app error.

### Exercise J — Proving the Fix Without Weakening Security

**Prompt:** Owner approved fixing the cloud route for `172.30.10.0/24` to the VPN, without widening firewalls. What measurements verify Case A is resolved?

**Answer:**

1. Read effective routes on the backend subnet/attachment: `172.30.10.25` picks the right VPN and is not overridden by a more specific prefix.
2. Compare Client A original SYN with gateway A translated SYN; server B receives exact source **`172.30.10.25`** and replies to the translated port.
3. Observe SYN-ACK returning to the gateway holding the NAT mapping and reverse-NATing to `10.10.1.25:originalPort`.
4. Verify TCP handshake, TLS hostname/CA, and business HTTP/gRPC from the **exact failing LAN client**.
5. Verify deny/allow security rules still hold for **unauthorized** sources, with no leaked routes or unintended CIDR exposure.
6. Monitor new sessions, failover/long-lived sessions if relevant, error rate/p95, and rollback readiness.

A passing TCP test from gateway A **never substitutes** for testing from the LAN client; a valid route table never substitutes for captures/application transactions.

## 20. Report Template, Conclusion Standards, and Takeaways

### 20.1. Hybrid VPN Incident Report Template

~~~text
Incident ID, investigator, timestamp and timezone:
Verbatim symptom, business transaction, error rate, p95/p99:
Source endpoint name, OS, LAN IP, actual source port/protocol:
DNS FQDN, resolver, real/virtual destination IP and port:
On-prem site/VRF, gateway A, active HA node, LAN/WAN/VTI interfaces:
Cloud account/project/subscription, region, VPN connection/tunnel IDs:
Gateway B, VPC/VNet subnet/NIC/ENI, backend server/private IP:
Inner original 5-tuple:
Inner translated 5-tuple at each NAT stage:
Outer VPN peer tuple pre/post outer NAT-T mapping:
No-NAT / SNAT / PAT / DNAT / twice NAT rule, zone and rule hits:
NAT session mapping, timeout, original/reply tuples, state ownership:
Outbound route/PBR/VRF to real/virtual destination:
IPsec Child SA selectors, established state, SPI and counters (redacted):
BGP advertised/learned/selected/propagated prefixes, effective FIB:
Cloud subnet effective route to server-observed source:
Firewall/ACL SG/NSG/NACL rules, both directions, ephemeral ports:
Backend OS/container process listener, target protocol/port:
Reverse route, asymmetric flow/HA session synchronization if present:
PMTU/MSS, IPv4 ICMP Fragmentation Needed, IPv6 PTB if relevant:
Packet capture A-client, A-NAT/VTI, A/B outer, B-decrypt, server:
TCP SYN/SYN-ACK/RST/ACK, retransmits, UDP datagrams and ICMP errors:
Flow logs/NAT logs/SA counters, sampling/coverage/time window:
TLS hostname/SNI/certificate and HTTP/gRPC response/request ID:
Limitations: capture drops, offload, clock skew, missing access/tools:
Proven facts (fact) and corresponding source/timestamp:
Hypotheses, counter-evidence and items unable to verify:
Next authorized check, owner, expected impact:
Approved change, blast radius, rollback:
Post-change: A→B and reply, TCP/TLS/HTTP, UDP/size/IPv6 if relevant:
Monitor session resilience, failover, route stability, security policy:
~~~

### 20.2. Example Timeline Table for a Missing Return Path

| Hypothetical time | Vantage point | Evidence | Conclusion limit |
| --- | --- | --- | --- |
| **10:00:00.000** | Client A | SYN `10.10.1.25:52000 → 10.20.2.80:443` | A attempted connect; arrival at B not yet known |
| **10:00:00.010** | Gateway A/NAT | SNAT to `172.30.10.25:61000` | NAT mapping applied per log/flow |
| **10:00:00.035** | Gateway B post-decrypt | SYN source `172.30.10.25` | Inner packet crossed tunnel in one direction |
| **10:00:00.045** | Server B | SYN in and SYN-ACK emitted | Server attempted to reply |
| **10:00:00.060** | Cloud route analysis | No effective VPN route for `172.30.10.0/24` | Hypothesis of missing return prefix supported |
| **10:00:03.000** | Client A | Connect timeout | A did not finish TCP within tool window |

**Do not subtract timestamps directly between nodes** to measure one-way latency unless clocks are synchronized. Route analysis is a **configuration snapshot**, not a packet trace; a stronger root-cause proof requires checking actual routes, SYN-ACK at cloud egress, ACLs/logs at the drop point, and refuting alternate paths.

### 20.3. Incident Closure Criteria

An incident should only be considered **technically resolved** when:

1. **Real source and destination match:** LAN client, real/virtual FQDN/IP, port, and protocol — not just an ad-hoc gateway test.
2. **NAT aligned in both directions:** original/translated tuples, session state, reverse NAT, and appropriate stateful device.
3. **Bidirectional routes align:** outbound route to destination and return route to **server-observed source**, including effective cloud routes/BGP/PBR/VRF.
4. **IPsec data plane and policy align:** Child SA selectors/mode, relevant packets/counters, outer ESP/NAT-T per exact peer — not just IKE UP.
5. **Firewall rules match exact scope:** exact zone/source/dst/port/protocol, stateless ephemeral replies and HA state, never `all-all`.
6. **L4/L7 operate cleanly:** TCP/UDP flows and business TLS/HTTP/gRPC transactions succeed from the right source; size-dependent traffic verified if PMTU was involved.
7. **Stability and security remain intact:** new + long-lived sessions, failover/route convergence if relevant, error rate and latency; no CIDR leakage or unintended access for unauthorized sources.
8. **Transparent limitations:** unreadable devices/logs explicitly documented; never claim “end-to-end verified” from a route/SA snapshot alone.

### 20.4. Key Takeaways

**VPN tunnel UP does not mean the application is connected.** IKE, Child SA, and BGP are control/routing layers separate from the TCP/gRPC data plane. A packet can **enter the right tunnel** yet fail to reach the server due to firewalls or DNAT, or reach the server yet fail to return because the post-SNAT source route is unadvertised, a stateless ACL blocks ephemeral ports, or HA lost NAT state.

**Always track four pairs of facts:** *(1)* **pre-NAT** source/destination addresses, *(2)* **post-NAT** 5-tuple seen by the server, *(3)* **routes/crypto selectors and firewalls** per direction, and *(4)* **SYN/SYN-ACK or responses** observed at each hop. Never confuse outer peer NAT-T with inner application NAT; never assume NAT precedes crypto on every appliance; never let a BGP adjacency UP replace checking actual FIB prefix installation.

For a hybrid VPN failure, the reliable diagnostic path is **verify source/destination and DNS → outbound route/PBR/VRF → original/translated NAT tuples → IPsec selectors/outer tunnel → firewall and backend listener → return route to post-NAT source → reverse NAT/state → TCP/TLS/HTTP/gRPC and PMTU as needed → check counter-evidence → approved change and re-measurement**. Without time-aligned evidence on the exact flow, **never reset tunnels, open firewalls, flush conntrack, change NAT pools, or add routes by guesswork**.
