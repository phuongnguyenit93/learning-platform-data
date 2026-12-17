# Evaluating Overhead Added by VPNs, Overlays, and Tunnels

## 1. Opening scenario and learning outcomes

A user connects to a VPN and accesses an internal API. Small `ping` packets succeed, DNS returns the right address, and TCP 443 completes its handshake, yet downloading a multi-MB file frequently hangs, and occasionally TLS handshakes or gRPC streams time out. Someone else on the LAN accesses it normally. A Kubernetes cluster using an overlay exhibits the same error only when sending large payloads; engineers increased timeouts and restarted services without improvement.

This group of symptoms often makes us suspect **MTU, encapsulation overhead, and Path MTU Discovery**, yet we must not jump to conclusions. VPNs/overlays/tunnels add headers, metadata, nonces, authentication tags, or an Ethernet layer onto the original packet. The same IP payload can **fit cleanly** over a regular link yet **exceed the limit** at a hop when wrapped inside another packet. If oversized packets cannot pass, path-notification ICMP is blocked, or endpoints fail to adjust sizes, traffic can "work for small packets, break for large packets."

This lesson belongs to the **MTU and Fragmentation** chapter of the **NETWORK_TROUBLESHOOTING** module. We apply a diagnostic mindset from symptoms and blast radius through DNS, IP/routing, TCP, TLS, UDP/QUIC, and HTTP, combining observation commands, packets, and logs to **isolate the cause instead of changing configuration by guesswork**.

After this lesson, you can:

1. Distinguish **link MTU**, **IP path MTU**, **tunnel/overlay inner MTU**, **underlay outer MTU**, **TCP MSS**, and application payload size.
2. List common overhead components for **GRE, VXLAN, Geneve, WireGuard, IPsec ESP/NAT-T, PPPoE**, VLANs, and stacked/nested tunnels.
3. Use the formula **max inner MTU ≈ underlay path MTU − per-layer overhead** with explicit assumptions; avoid double-counting L2 or omitting IPv6 headers/options/padding.
4. Distinguish IPv4 fragmentation and DF, IPv6 Packet Too Big, PMTUD, and packetization-layer PMTUD; understand why **blocked ICMP** creates an MTU black hole.
5. Inspect sizes using `ip link`, `ip route get`, `tracepath`, `ping -M do`, `ss -ti`, `tcpdump`, and appropriate Windows tools.
6. Diagnose impacts on TCP, TLS, HTTP, gRPC, UDP/QUIC, and Kubernetes overlays; understand the limits of MSS clamping.
7. Propose controlled verification/adjustments and report sizes clearly **at each encapsulation point**, rather than simply writing "MTU must be lowered".

> **Principle:** MTU 1500 on an interface does not mean an application can send 1500 bytes of **payload** over a tunnel. You must identify **which layer 1500 applies to, on which interface, along which path, and which headers will still be added to the packet**.

The IP addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation ranges; the hostname `api.example.com` and interface/pod names in examples do not denote live systems. Only run commands at authorized network points with bounded size/rate, without generating disruptive load.

## 2. Definitions before calculating overhead

**MTU (Maximum Transmission Unit)** is the maximum size an interface or link allows for a data unit at the **layer where that MTU is defined**. With standard IP over Ethernet, MTU 1500 usually refers to **total IP packet size**, consisting of the IP header and IP payload, **excluding** Ethernet headers and FCS. When encapsulating in a tunnel, the original IP packet becomes the **inner packet** inside a larger **outer packet**.

~~~text
Application
   ↓
TCP/UDP payload
   ↓
Inner IP packet: [Inner IP header | TCP/UDP header | app data]
   ↓   VPN / overlay encapsulation
Outer IP packet: [Outer IP header | UDP/GRE/ESP/... |
                  tunnel metadata | inner packet | tag/padding]
   ↓
Underlay L2 frame: [Ethernet header | Outer IP packet | FCS]
   ↓
Link and hops along the path
~~~

### 2.1. Quantities that are easily conflated

| Term | How to understand it | Do not equate with |
| --- | --- | --- |
| **Inner IP MTU** | Limit on IP packets that the app/OS can send via the logical tunnel/overlay interface | Pure TCP/UDP payload |
| **Outer/underlay IP MTU** | Limit on post-encapsulation IP packets on the underlay interface/path | Ethernet frame size on the wire |
| **Path MTU (PMTU)** | Smallest limit across the active IP path, which may be smaller than local MTU | Largest MTU among hops |
| **Encapsulation overhead** | Added headers, tags, padding, inner Ethernet, and metadata compared to the inner packet | A fixed constant identical for every VPN/tunnel |
| **TCP MSS** | TCP payload segment limit advertised/adjusted by peers during TCP setup | Total IP packet size or TLS record |
| **UDP payload length** | Application data inside a UDP datagram | Total IP length; UDP and IP headers remain |
| **L2 overhead** | Ethernet header, VLAN, FCS, preamble, etc. on a specific link | Bytes that must always be subtracted again from L3 IP MTU |
| **GSO/TSO/GRO size** | Large kernel/capture buffer before segmentation or after coalescing | An oversized frame actually sent on the wire |

### 2.2. Example without a tunnel

On an IPv4/Ethernet path with MTU 1500, assuming a basic 20-byte IPv4 header and basic 20-byte TCP header:

~~~text
1500-byte IP packet
  20-byte IPv4 header
  20-byte basic TCP header
1460-byte max TCP payload under the above assumptions
~~~

With a basic 40-byte IPv6 header and basic 20-byte TCP header, the corresponding number is **1440 bytes of TCP payload** before considering specific extension/header options. TCP options can make a packet's TCP header larger than 20 bytes; advertised MSS and how TCP packetizes also depend on the implementation.

With UDP over IPv4 without options, the maximum UDP payload in a 1500-byte IP packet (unfragmented) is `1500 − 20 − 8 = 1472 bytes`. Over IPv6 with a 40-byte base header, the figure is `1500 − 40 − 8 = 1452 bytes`. These are **UDP payload size examples**, not recommendations that applications should always emit datagrams that large.

## 3. Where does the overhead live?

A 1400-byte inner IPv4 packet when encapsulated can become a 1460-byte, 1480-byte, or larger outer IPv4 packet depending on the VPN/tunnel type. Each layer adds the exact bytes required by the protocol design:

~~~text
WireGuard example over outer IPv4/UDP (simplified):

[Outer IPv4 20]
[Outer UDP 8]
[WG transport data header 16]
[Inner IP packet ... may include padding]
[Authentication tag 16]

Basic overhead: 20 + 8 + 16 + 16 = 60 bytes
                (excluding padding/variation along real path)
~~~

Some mechanisms wrap **inner IP directly**; some overlays wrap **the entire inner Ethernet frame**. Therefore VXLAN does not only add UDP and VXLAN headers: it also includes an inner Ethernet header, even when applications send IP packets.

### 3.1. Overhead reference table, not production constants

The numbers below count only what is **added onto the inner IP packet size** in the stated minimal setup, with a basic 20-byte outer IPv4 or 40-byte outer IPv6 header. They exclude outer Ethernet/FCS, tunnel options, fragmentation, variable padding, special security associations, and nested wrappings outside the assumptions.

| Mechanism | Typical added components | Basic overhead | Ideal inner IP MTU when outer PMTU is 1500 |
| --- | --- | ---: | ---: |
| **GRE carrying inner IP over IPv4** | Outer IPv4 20 + basic GRE 4 | **24 B** | **1476 B** |
| **GRE carrying inner IP over IPv6** | Outer IPv6 40 + GRE 4 | **44 B** | **1456 B** |
| **VXLAN over outer IPv4/UDP**, no inner VLAN | Outer IPv4 20 + UDP 8 + VXLAN 8 + inner Ethernet 14 | **50 B** | **1450 B** |
| **VXLAN over outer IPv6/UDP**, no inner VLAN | Outer IPv6 40 + UDP 8 + VXLAN 8 + inner Ethernet 14 | **70 B** | **1430 B** |
| **Basic Geneve Ethernet overlay over IPv4** | Outer IPv4 20 + UDP 8 + Geneve base 8 + inner Ethernet 14 | **50 B + options** | **≤1450 B**, less with options |
| **Basic Geneve Ethernet overlay over IPv6** | Outer IPv6 40 + UDP 8 + Geneve base 8 + inner Ethernet 14 | **70 B + options** | **≤1430 B**, less with options |
| **WireGuard over outer IPv4/UDP** | Outer IPv4 20 + UDP 8 + data header 16 + AEAD tag 16 | **60 B + possible padding** | **≤1440 B**, before padding |
| **WireGuard over outer IPv6/UDP** | Outer IPv6 40 + UDP 8 + data header 16 + AEAD tag 16 | **80 B + possible padding** | **≤1420 B**, before padding |
| **IPsec ESP tunnel over IPv4**, e.g., AES-GCM | Outer IPv4 20 + ESP SPI/seq 8 + explicit IV 8 + min trailer 2 + tag 16 | **54 B + padding/variants** | **≤1446 B**, per assumptions |
| **IPsec ESP tunnel + NAT-T UDP** over IPv4, above example | Plus UDP encapsulation 8 | **62 B + padding/variants** | **≤1438 B**, per assumptions |

**How to read the table accurately:**

1. **GRE**: optional fields like key/sequence/checksum make headers longer; other GRE modes, GRE over IPsec, or IPv4 options add different overhead.
2. **VXLAN/Geneve**: 50/70 already includes **14-byte inner Ethernet**, excluding any VLAN tag inside the inner Ethernet frame (if present). Geneve options have variable length; do not always use 50/70 in production.
3. **WireGuard**: data packets have cryptographic overhead and possible padding/alignment, excluding underlying layers beneath the tunnel. The common **1420** figure is a conservative MTU choice for an outer IPv6 PMTU 1500 path, **not proof** every WireGuard path supports 1420.
4. **IPsec**: ESP overhead depends on transport/tunnel mode, algorithms, IV, padding, tags, NAT-T, and DF policy. Examples like 54/62 do not apply to every IPsec proposal. ESP-in-UDP NAT-T data packets do not automatically share the same 4-byte non-ESP marker used by some IKE/non-ESP traffic.
5. **Outer PMTU 1500** is an assumption, not always the actual underlay. If a hop has PMTU 1492/1400 or overlays are nested, recalculate from the **smallest limit along the path**.

### 3.2. Why must VLAN, PPPoE, and Ethernet be calculated differently?

An Ethernet frame on the wire has headers, FCS, and possibly a **4-byte VLAN tag**. If an Ethernet interface remains configured with **IP MTU 1500** and the link supports sufficiently large tagged frames, we **do not subtract 4 bytes again from the IP MTU**. VLANs increase L2 frame size; whether hardware accepts tagged frames is a separate question.

**PPPoE** typically consumes **8 bytes** inside an Ethernet frame payload for PPPoE + PPP. When the Ethernet payload capacity for a PPPoE link is 1500 without larger-frame support, the PPPoE session's IP MTU is usually **1492**. Some systems support IP MTU 1500 over PPPoE via larger L2 frames, so verify/measure actual config instead of always assuming 1492.

Other factors such as **MPLS labels, 802.1Q/QinQ, MACsec, and cloud encapsulation** also require separating outer IP size from actual frame size on each link. Do not add L2 overhead into L3 formulas when input path MTU is already measured at the IP layer and underlying L2 gear can carry the frames.

## 4. Effective inner MTU formula

Let:

- `P`: smallest **outer IP path MTU** from encapsulation point to decapsulation point, in bytes.
- `H`: total overhead bytes **added onto the inner IP packet** on that same path, computed for the exact outer IP family, tunnel options, and tags/padding.
- `M_inner`: size limit for the inner IP packet prior to encapsulation.

When not intending to fragment the outer packet:

~~~text
M_inner + H ≤ P

⇒ M_inner ≤ P − H
~~~

If overhead varies, use the **largest overhead across supported states** or a measured safety margin. A tunnel with multiple paths, peers, SAs, or ciphers does not necessarily have a single `H`.

### 4.1. GRE example

Underlay IPv4 PMTU 1500; pure GRE over outer IPv4, no options:

~~~text
Outer IP path MTU             = 1500
Outer IPv4 header             =   20
GRE base header               =    4
-------------------------------------
Max inner IP packet           = 1476
~~~

If outer IPv6 replaces outer IPv4 with no extension headers: `1500 − (40 + 4) = 1456`. If GRE adds key/sequence or traverses IPsec, subtract the actual extra overhead.

### 4.2. VXLAN Ethernet overlay example

Assume outer IPv4 path MTU 1500, basic UDP/VXLAN, untagged inner Ethernet:

~~~text
Outer IPv4 IP packet budget   = 1500
Outer IPv4 + UDP              =   28
VXLAN header                  =    8
Inner Ethernet header         =   14
-------------------------------------
Max inner IP packet           = 1450
~~~

This is why many VXLAN deployments over an underlay MTU 1500 set overlay interface/IP MTU around **1450**, assuming no extra encapsulation or options. If an inner IP MTU of 1500 is required, the outer underlay IP path must carry **at least around 1550** in the basic setup above, before other options/L2 factors. Do not merely set `ip link mtu 9000` on one VM and assume every switch/underlay hop supports jumbo frames.

### 4.3. WireGuard IPv4 and IPv6 example

Assume only a WireGuard UDP tunnel, outer IP PMTU 1500, no extra tunnels, before padding:

~~~text
WG over outer IPv4: 1500 − (20 + 8 + 16 + 16) = 1440
WG over outer IPv6: 1500 − (40 + 8 + 16 + 16) = 1420
~~~

The figures **1440/1420 are bounds derived from basic overhead**, not numbers to configure blindly on every system. If the same peer alternates between outer IPv4 and IPv6, if the WAN/VPN path has PPPoE or another tunnel, or if padding exists, choose MTU for the **most constrained case** and verify with real traffic.

### 4.4. Nested tunnels and PPPoE example

Assume the bottom link has an **IP path MTU of 1492** due to PPPoE. A lab setup runs a VXLAN Ethernet overlay **inside WireGuard outer IPv4/UDP**, with no VLAN, no Geneve/IPsec, and temporarily ignoring WG padding:

~~~text
Underlay outer IP PMTU        = 1492
WireGuard outer IPv4 overhead =   60 (basic)
VXLAN IPv4+UDP+VXLAN+Ethernet =   50 (basic)
-------------------------------------
Inner overlay IP upper bound  = 1382
~~~

`1382` is a **theoretical upper bound** under those exact assumptions, **not a verified safe configuration**. WireGuard padding, inner/outer IPv6 choices, VLAN tags, Geneve options, hops with lower MTUs, or other pipeline stages can lower it further. Measure the real path; in a lab you can pick a value **below the calculated bound** to test hypotheses, without turning that number into a global "standard MTU".

### 4.5. Which interface should carry which MTU?

~~~text
L3 underlay (eth0 / WAN):
  Outer IP packets must fit actual path MTU
          |
          v
VPN interface (wg0 / tun0 / xfrm):
  Inner IP packets constrained for VPN overhead
          |
          v
Overlay interface (vxlan0 / bridge / pod veth):
  Inner overlay IP packets leave room for overlay + VPN
          |
          v
Application TCP/UDP:
  Segment/datagram size must match known inner path
~~~

**Not every interface needs the exact same MTU.** For example, underlay 1500, WireGuard 1420, and VXLAN nested inside WireGuard may require an even smaller MTU. Identify the **actual encapsulation order**: VXLAN inside WireGuard differs from WireGuard inside VXLAN and may have different outer families/metadata.

## 5. How does TCP MSS relate to MTU?

TCP MSS is the maximum **TCP data** size in one segment that a peer advertises it can receive, usually computed as IP MTU minus minimum IP/TCP headers.

~~~text
Example inner IPv4 MTU 1420:
  IPv4 base header           20
  TCP base header            20
  Basic MSS               = 1380 bytes

Example inner IPv6 MTU 1420:
  IPv6 base header           40
  TCP base header            20
  Basic MSS               = 1360 bytes
~~~

**Do not treat MSS 1380 as the total length of the TCP packet.** A TCP segment carries IP/TCP headers plus TCP options, and the stack adjusts packetization to actual PMTU/options. The `SYN MSS option` is information **the receiver advertises to the other side about receivable segment size**, not a direct PMTU measurement of every hop.

### 5.1. MSS clamping at firewalls/VPN gateways

Some gateways adjust the MSS option in TCP SYN so both sides avoid sending data segments too large for a tunnel. This can be a compatibility measure when path MTU signaling is difficult, though keep in mind:

- MSS clamping **applies only to TCP**; it does not fix UDP, QUIC, ICMP, or other IP protocols.
- The value must account for **MTU in both directions**, outer family, encapsulation, and path changes.
- Existing connections do not change MSS merely because a gateway rule changed; test **new connections** per plan.
- A tunnel with multiple peers/paths may require dynamic calculation/PMTUD; setting MSS too low increases packet count, CPU, and overhead.
- Do not treat MSS clamping as a complete replacement for **PMTUD and required ICMP delivery**.

**Do not alter nftables/iptables TCPMSS rules on production** just to test a suspicion. First observe MSS in SYN, `pmtu/mss/advmss` at endpoints, and tunnel traffic; any changes require change control and rollback.

## 6. IPv4 fragmentation, DF, and IPv6 Packet Too Big

### 6.1. Where can IPv4 fragment?

In IPv4, routers **can** fragment packets exceeding the outgoing link MTU **if the packet permits fragmentation** and the device/system handles it. When the **DF (Don't Fragment)** bit is set, routers must not fragment; they must discard oversized packets and normally emit **ICMP Destination Unreachable, Fragmentation Needed** (Type 3, Code 4), optionally including hop MTU.

~~~text
IPv4 datagram 1500, DF=1
        |
        v
Hop only has IP MTU 1400
        |
        +--> Drop 1500 datagram
        +--> ICMPv4 Type 3 Code 4 "Fragmentation Needed"
             returns to sender (if path and policy permit)
        |
Sender updates PMTU and sends smaller packets
~~~

When DF is cleared, some IPv4 hops can split datagrams into fragments. Yet **fragmentation is not a safe default workaround**: fragments can be filtered, losing one fragment ruins the entire datagram, processing/reassembly overhead increases, and many networks/tunnels prohibit or limit fragmentation for security/performance.

### 6.2. IPv6 has no router fragmentation

In IPv6, **intermediate routers do not fragment** packets to fit the next link. If a packet exceeds MTU, the router must drop it and send **ICMPv6 Packet Too Big (Type 2, Code 0)** to the source per protocol rules and policy. The source may use an IPv6 Fragment extension header when fragmentation is genuinely needed via proper mechanisms.

IPv6 requires links to handle a minimum MTU of **1280 bytes at the IPv6 layer**, unless an underlying layer provides corresponding adaptation/fragmentation. If tunnel calculations yield an **inner IPv6 MTU below 1280**, do not simply configure the IPv6 interface under 1280 and assume IPv6 works normally; inspect adaptation design, underlay PMTU, and overhead.

### 6.3. Do not equate "no fragments seen" with "healthy path"

A path MTU black hole can happen because packets have DF set or IPv6 routers do not fragment, and notification ICMP is blocked. Oversized packets are then **dropped**, leaving no fragments on the receive side to count. In another case, packets are fragmented yet policy blocks **non-initial fragments**, preventing the application from receiving the datagram even though some fragments arrive.

## 7. PMTUD, PLPMTUD, and "MTU black holes"

**Path MTU Discovery (PMTUD)** seeks the packet-size limit along a path. In traditional IP, receiving ICMP Fragmentation Needed/Packet Too Big lets endpoints reduce their recorded PMTU. **Packetization Layer PMTUD (PLPMTUD)** is where transport/application layers use probes and delivery signals to detect limits without relying solely on ICMP.

~~~text
1) Client sends small request → succeeds
2) Client sends large packet over VPN → underlay hop drops packet
3) Hop emits ICMP PTB to outer/tunnel sender
4) If ICMP is received/processed → endpoint adjusts PMTU
5) If ICMP fails to arrive or is untrusted/unhandled:
   sender keeps sending oversized packets → retransmits/timeout
~~~

### 7.1. What symptoms do MTU black holes have?

| Sign | Why it suggests MTU/PMTUD | Other possible causes |
| --- | --- | --- |
| DNS, small ping, TCP SYN OK; large HTTPS transfer hangs | Small packets fit, large packets/responses do not fit tunnel | Proxy timeout, slow backend, rate limit, TLS/certificate |
| Upload fails in one direction, download succeeds | PMTU/route/NAT/policy may be **asymmetric** | Application upload limit, WAF, storage |
| Fails only when VPN is on, works on LAN | VPN adds encapsulation overhead | VPN split DNS, ACL, MTU, route, proxy |
| Only pods over overlay fail on large payloads | VXLAN/Geneve/WG overhead reduces inner MTU | CNI policy, service routing, offload, CPU |
| Lowering TCP MSS helps, UDP still fails | TCP segments shrink, UDP is unaffected by MSS | UDP-specific firewall/NAT/rate limiting |
| ICMP PTB appears alongside retransmissions | Evidence packets exceed hop PMTU | Endpoint fails to update PMTU, spoofed/mismatched ICMP |
| ICMP PTB absent in capture | May be blocked or wrong observation point | No MTU bottleneck, ICMP rate limit, capture drops |

**A successful small ping does not confirm the path for large packets.** Conversely, a large ping timing out **does not by itself prove MTU**: ICMP echo may be blocked by the target or firewall, rate-limited, or routed differently from production TCP/UDP.

### 7.2. Error ICMP paths must also be permitted

ICMPv4 Type 3 Code 4 and ICMPv6 Type 2 need to reach the **exact source of the outer packet** (sometimes the VPN/tunnel gateway rather than the internal app client). If an organization uses stateful firewalls, policies normally need to permit valid ICMP errors classified as **RELATED**, or equivalent rules per design. You do not need to open **all ICMP from all sources** indiscriminately, nor should you block all ICMP assuming it is only for ping.

ICMP PTB can be spoofed or mismatched with flows; endpoints must validate per stack/protocol. When seeing unusual PMTU drops, collect full quoted packets and logs instead of blindly blocking all PTBs.

### 7.3. Tunnel endpoints can handle PMTU on behalf of applications

A VPN packet may originate from an app in the **inner network**, then get encapsulated by a gateway. If the underlay reports PTB for the outer packet, the encapsulating device must handle it appropriately: lowering tunnel MTU, relaying PMTU info inward when needed, or adjusting encapsulation. Therefore diagnosis must measure at **tunnel ingress, tunnel egress, and underlay path**; inner applications may never directly see outer-path ICMP.

## 8. End-to-end calculation example from client to container

A simulated architecture:

~~~text
Laptop
  app TCP/IPv4
       |
       v
WG VPN interface (inner IPv4)
       |
       v
WG outer IPv4/UDP over WAN with PPPoE
       | underlay PMTU 1492 (assumed verified)
       v
VPN gateway
       |
       v
Kubernetes VXLAN overlay over underlay IPv4 MTU 1500
       |
       v
Backend pod
~~~

Key point: **do not automatically subtract 60 + 50 from a single MTU** if WireGuard and VXLAN are **two sequential segments where one tunnel terminates before the overlay begins**. Determine whether packets are actually wrapped **simultaneously** by both layers on the same hop.

### Case A — two sequential segments, not nested over the same underlay

~~~text
Laptop → VPN gateway segment:
  Underlay PMTU 1492 − basic WG IPv4 overhead 60
  ⇒ inner packet upper bound ~1432 (before padding)

Gateway → backend segment via IPv4 VXLAN:
  Underlay PMTU 1500 − VXLAN Ethernet overhead 50
  ⇒ inner IP MTU ~1450

If the same inner IP packet traverses both segments:
  End-to-end limit ≤ min(1432, 1450) = 1432
  (before padding and optional overhead)
~~~

### Case B — VXLAN *riding inside* WG over the same underlay

~~~text
Underlay PMTU                    1492
Basic WG outer IPv4 overhead       60
VXLAN outer IPv4 overhead          50
-------------------------------------
Inner IP MTU upper bound         1382
~~~

**The two results 1432 and 1382 differ because the encapsulation architectures differ**, not because someone subtracted wrong. Draw the exact packet nesting at each hop, inspect tunnel interface MTUs and outer families, and check real packets. Operations teams often miss this when hearing "VPN + Kubernetes overlay" and arbitrarily subtracting every overhead.

### 8.1. Per-hop MTU budget table

| Segment | Incoming L3 PMTU | Layers actually added on segment | Modeled inner IP limit |
| --- | ---: | --- | ---: |
| WAN with PPPoE | 1492 | WG outer IPv4/UDP ≈60 B + padding | ≤1432 B |
| Data center underlay | 1500 | VXLAN outer IPv4/UDP/inner Ethernet ≈50 B | ≤1450 B |
| If VXLAN rides inside WG on WAN | 1492 | WG ≈60 B + VXLAN ≈50 B + padding | ≤1382 B |
| If outer IPv6 replaces IPv4 | Depends on PMTU | Outer header grows by 20 B per changed layer | Bound drops by 20 B/layer |

Numbers in the table are **bounds from simplified assumptions**. With special layers, IPsec padding, tunnel options, outer IP extension headers, fragmentation policies, or underlying MPLS/cloud fabrics, measure rather than treating them as universal config values.

## 9. Linux tools: inspecting both underlay and tunnel MTU

### 9.1. Identify routes, interfaces, and current MTU

~~~bash
# Local interfaces and MTUs reported by the OS
ip -br link
ip -d link show

# Example interfaces: if present in real environment
ip -d link show dev eth0
ip -d link show dev wg0
ip -d link show dev vxlan0

# Identify route for authorized test destination IP
ip -4 route
ip -4 route get 198.51.100.20
ip -6 route

# Read interface counters
ip -s -s link show dev eth0
~~~

**Read the exact scope:** MTU on `wg0` is the MTU for **inner IP packets** handed to WireGuard; MTU on `eth0` may describe underlay outer IP; MTU on `vxlan0` relates to overlay traffic. Inside a container/pod, `eth0` is a **veth inside the network namespace**, not identical to the node's physical `eth0`.

If `ip -d link show dev wg0` returns nothing because the interface does not exist, do not assume VPN is unused: it may have another name, be managed by a userspace client, or live in a different namespace/VM.

### 9.2. Inspect TCP path metrics

~~~bash
# TCP socket info and TCP_INFO when supported by kernel/tool
ss -tin

# Restrict to identified endpoint address/port
ss -tin 'dst 203.0.113.20'

# If tracepath exists on Linux, observe pmtu and hops if path permits
tracepath -n 198.51.100.20
~~~

Some `ss -ti` versions show fields like `pmtu`, `mss`, `advmss`, RTT, and per-socket retransmissions. Do not equate `advmss` with path MTU measured across the entire VPN: they are TCP/kernel values at a **point and instant**, affected by MSS options, routes, and connection state.

`tracepath` generally uses probes and ICMP messages to infer PMTU. Results can be incomplete when routers block ICMP, tunnels/proxies/NAT alter paths, or networks use ECMP. Do not infer from `no reply` that the hop is where MTU is blocked.

### 9.3. Check offload to read captures accurately

~~~bash
# Read-only NIC/driver offload features if supported
ethtool -k eth0
~~~

GSO/TSO can make a **pre-segmentation** capture show packets larger than MTU; GRO/LRO can merge received packets into large buffers. **Do not treat packet lengths shown in a host pcap as actual frame sizes on the wire** while offload is active. Read offload config, interface counters, and captures at another point together. Do not turn off production offload just to "make pcaps look nicer".

### 9.4. WireGuard and IPsec: checking tunnel path details

~~~bash
# If using WireGuard with read permissions; output contains sensitive peer IPs/metadata
sudo wg show
ip -d link show dev wg0

# Linux IPsec XFRM policies/states (may contain sensitive metadata)
sudo ip xfrm policy
sudo ip xfrm state
~~~

`wg show`, `ip xfrm state`, and some IPsec configs can expose peer endpoints, SPIs, crypto parameters, and sensitive info. Only extract MTU/outer family, tunnel path, SA mode, and algorithms as needed—**never** put keys or full state into tickets. A WireGuard peer showing online/recent handshake **does not** prove large data packets traverse cleanly.

## 10. Size probing with ICMP: remember to add headers

### 10.1. Linux IPv4: DF ping

On Linux using `iputils ping`, `-M do` selects non-fragmenting IPv4 PMTUD strategy; `-s` is the **ICMP Echo payload** size (excluding IPv4 and ICMP headers). With a basic 20-byte IPv4 header and 8-byte ICMP Echo header:

~~~text
IPv4 packet total size ≈ ping -s value + 28 bytes

To test 1500-byte IPv4 packet:  ping -s 1472
To test 1492-byte IPv4 packet:  ping -s 1464
To test 1420-byte IPv4 packet:  ping -s 1392
To test 1380-byte IPv4 packet:  ping -s 1352
~~~

Examples **only toward authorized test targets**:

~~~bash
# Short probe on IPv4 underlay path expected at 1500
ping -4 -M do -c 3 -W 2 -s 1472 198.51.100.20

# Probe across inner IPv4 tunnel expected at MTU 1420;
# verify real route actually traverses the right tunnel
ping -4 -M do -c 3 -W 2 -s 1392 203.0.113.20

# Inspect route before interpreting
ip -4 route get 203.0.113.20
~~~

**Do not misread results:**

1. `message too long`/`Frag needed and DF set` occurring **locally at the sender** may only prove **local interface MTU/path cache** constrained it, not that a remote hop dropped it.
2. Small pings replying while large ones time out **suggests** a size-dependent failure; it could also be ICMP filters, rate limits, Echo size policies, or different routes.
3. Probing the outer underlay IP of the **VPN gateway** vs. the inner IP of the **service** tests **two different paths**. The outer address may block Echo via firewall even while the UDP VPN works.
4. Do not send bursts of large pings or floods. Keep size probes short and timestamped, and only when the target permits ICMP Echo.
5. With tunnels/encapsulation that vary by packet size, theoretical bounds and pass/fail may differ by several bytes or more; run bounded small tests and account for padding/routes.

### 10.2. IPv6: no IPv4-equivalent DF flag

IPv6 routers do not fragment, so do not use `ping -M do` as a direct transfer of IPv4 reasoning. With Linux IPv6 ping, Echo payload size adds **40-byte basic IPv6 header + 8-byte ICMPv6 Echo header**:

~~~text
Basic IPv6 packet total size ≈ ping -s value + 48 bytes

MTU 1500 → example max Echo payload 1452
MTU 1420 → example max Echo payload 1372
MTU 1280 → example max Echo payload 1232
~~~

~~~bash
# Short ICMPv6 Echo probe, authorized targets only
ping -6 -c 3 -W 2 -s 1372 2001:db8::20
~~~

If IPv6 extension headers/different tunnels exist or routers do not reply to Echo, that addition does not verify the real path. In particular, **ICMPv6 Packet Too Big** is critical for PMTUD; inspect those notices and return paths, not just Echo replies.

### 10.3. Windows: IPv4 DF ping and interface MTU

~~~powershell
# IP interfaces and MTUs reported by OS
Get-NetIPInterface |
    Sort-Object InterfaceAlias, AddressFamily |
    Format-Table InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# Additional way to view IPv4 interfaces via netsh
netsh interface ipv4 show subinterfaces

# Windows ping: -f sets DF on IPv4; -l is payload bytes
ping -4 -f -l 1472 198.51.100.20
ping -4 -f -l 1392 203.0.113.20

# IPv6 ping: no IPv4-like DF toggle
ping -6 -l 1372 2001:db8::20
~~~

Different Windows versions, drivers, and VPN apps can present different virtual interface MTUs. Record **InterfaceAlias, NlMtu, route, and remote IP**. `Test-NetConnection -Port 443` verifies basic TCP connectivity, **not** PMTU or tunnel overhead.

## 11. Observing ICMP Fragmentation Needed / Packet Too Big

### 11.1. Capturing the two key message types

~~~bash
# Capture up to 100 IPv4/ICMPv6 ICMP packets within authorized scope
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 100 \
  '(icmp or icmp6)'

# Observe only ICMPv4 to/from illustrative tunnel gateway
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 100 \
  'icmp and host 198.51.100.20'

# If on a specific IPv6 interface
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 100 'icmp6'
~~~

Look for:

- **IPv4**: ICMP Type 3 Code 4, "fragmentation needed", and next-hop MTU when present.
- **IPv6**: ICMPv6 Type 2 Code 0, "packet too big", reported MTU.
- **ICMP source IP** (emitting router/hop or device), **ICMP destination IP** (tunnel gateway or client), and enough quoted original IP packet content to match the flow.
- Timing of notices relative to TCP retransmissions, failed UDP datagrams, and request timeouts.

**ICMP does not necessarily appear on the same interface as inner packets.** If an outer flow runs from VPN gateway to peer, notices may return to the gateway; captures on the laptop inside the tunnel will not see them. If ICMP is rate-limited, filtered, or captured at the wrong spot, "no PTB seen" is merely **missing evidence**, not proof that no PMTU limit exists.

### 11.2. Safely bounded captures of both inner and outer packets

~~~bash
# Example observing inner traffic on wg0, headers only and low packet count
sudo tcpdump -ni wg0 -tttt -s 160 -c 80 \
  'host 203.0.113.20 and tcp port 443'

# Observe outer WireGuard UDP on underlay interface (common port 51820,
# though actual port may differ; verify configuration first)
sudo tcpdump -ni eth0 -tttt -s 160 -c 80 \
  'host 198.51.100.20 and udp port 51820'
~~~

On `wg0` you see **inner IP packets** before/after decapsulation; on `eth0` you see encrypted **outer UDP packets**. You cannot match every packet 1:1 from payload alone because VPN encrypts and sends handshakes/keepalives. Use timestamps, packet sizes, counters, authorized SPI/flow metadata, and short test windows.

**Privacy:** Do not capture raw pcaps/traces containing user payloads, VPN peer metadata, secrets, or out-of-scope flows. Use small snaplens, host/port filters, packet limits, approved storage, and redact addresses/identifiers in reports.

## 12. TCP, TLS, HTTP, and gRPC: MTU symptoms differ from app bugs

### 12.1. Why does TCP SYN work while TLS handshake hangs?

TCP SYN and SYN-ACK are usually small, whereas TLS handshakes can carry **certificate chains**, extensions, and large data flights. If TCP segments or datagrams along the path are framed above PMTU without proper MTU feedback, the handshake phase can stall, retransmit, or time out.

However, TLS handshake failures can also come from **untrusted CAs, wrong SNI, incompatible protocol/cipher, or mTLS**. If logs show a clear TLS alert from the peer and certificate validation failed, fix that TLS issue instead of lowering MTU prematurely.

### 12.2. Small downloads succeed, large downloads hang

A small HTTP GET or `/health` 200 tests only part of the path. To distinguish, measure the **exact URL/host/SNI**, source, HTTP version, and response size using a safe GET test endpoint.

~~~bash
# Measure TCP/TLS/HTTP from authorized client; do not inspect raw payload
curl -sS -o /dev/null \
  --connect-timeout 4 --max-time 20 \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect} tls=%{time_appconnect} firstbyte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/download-test
~~~

`time_connect`/`time_appconnect`/`time_starttransfer` are typically **cumulative milestones from request start**, not isolated durations of each phase. `http=000` requires reading exit code and stderr to confirm no HTTP response arrived. Do not generate overly large test files or spam production requests.

### 12.3. MSS clamping helps TCP but does not fix the entire VPN

If after an approved MSS change **large TCP transfers** work, that is evidence packetization was involved; it still does not prove which hop was the culprit without captures/PTB. And **large UDP/QUIC datagrams** can still fail since they do not use TCP MSS. Measure using the application's actual protocol.

### 12.4. HTTP/2 and gRPC streams

HTTP/2 can multiplex many streams over one TCP connection; TCP retransmissions/PMTU issues can impact multiple RPCs simultaneously. A stalled long gRPC stream is not automatically flow-control: compare TCP retransmissions, `pmtu/mss`, per-stream deadlines/`grpc-status`, proxy timeouts, and backend metrics. Without retransmissions/ICMP, the bottleneck may be HTTP/2 flow control, backend workers, or load balancers.

### 12.5. TLS record size is not directly Ethernet MTU

TLS records hold encrypted app data with overhead and are **segmented by TCP into multiple segments** fitting PMTU/MSS. Do not take a 16 KB TLS record size and conclude Ethernet frames must carry 16 KB. Likewise, a multi-MB HTTP buffer does not cross the wire in one packet; examine IP/TCP packetization.

## 13. UDP/QUIC and MTU: no TCP MSS to lean on

UDP datagrams must fit the path MTU or use appropriate fragmentation/reassembly (which carries many limits). With multi-layer VPNs/overlays, an inner UDP payload that is "safe" on LAN can produce an oversized outer datagram.

### 13.1. How does QUIC differ from plain UDP?

QUIC uses UDP yet builds its own transport layer with packetization, ACKs, loss recovery, congestion control, and datagram/path size discovery. Many implementations use **DPLPMTUD/PMTU probing**. **Do not** apply TCP MSS clamping expecting QUIC to cap its packets.

In QUIC version 1, client Initial packets must be sent in UDP datagrams padded to **at least 1200 bytes of UDP payload** per protocol rules. A tunnel path supporting ICMP/outer PMTU large enough for a basic 1200-byte UDP payload is critical; for example, IPv6/UDP without extensions adds `40 + 8 = 48 bytes` at the **same-hop IPv6 layer**, before outer VPN layers.

**Caution:** 1200 here is not "IP MTU 1200" or "total Ethernet frame 1200". It is the requirement for **UDP payload datagram size** at the QUIC sending interface, which may contain QUIC packets. Specific server/client conditions, QUIC versions, and probing must be measured via endpoint telemetry.

### 13.2. Separating QUIC errors from UDP firewall blocks

| Phenomenon | Hypotheses to separate |
| --- | --- |
| Zero UDP 443 datagrams received | UDP 443 firewall/NAT/LB, routing, listener; no need to assume MTU yet |
| 1200-byte UDP payload QUIC Initial fails, smaller datagrams arrive | PMTU/encapsulation or size-based filter; measure outer/inner |
| QUIC handshake succeeds, large data transfer is slow | Packetization/PMTU, loss recovery, congestion control, flow control, backend |
| TCP 443 good, QUIC UDP 443 fails | Two transports have different policies/paths; not automatic proof of MTU |
| QUIC loss events rise, kernel UDP socket shows no drops | Drops may occur on underlay/path or loss inference; inspect RTT/ACK/path, do not blame kernel |

Inspect logs/quic qlogs when permitted: current path, max datagram size, PMTU probes, ACK/loss, RTT, pacing, and connection migration. QUIC captures encrypt most payloads; you do not need to decrypt user data to observe **outer datagram sizes** on interfaces.

### 13.3. Watch out for large application-emitted datagrams

An app emitting a 1400-byte UDP payload still creates an ~1428-byte IPv4 packet, and WireGuard outer IPv4 adds ~60 bytes, pushing the outer packet to ~1488 bytes (before padding/options). If actual underlay PMTU is 1460, packets exceed limits even though the inner app thought it was under 1500. Payload tuning must rely on real path/tunnel budgets, not a 1500 number from another interface.

## 14. Cloud, Kubernetes CNI, and overlay data planes

In Kubernetes, a pod may have `eth0 MTU 1450` while the node has `eth0 MTU 1500` due to a VXLAN overlay. However:

- **Container interface MTU** reflects the local limit set by the CNI, and does not prove the outer IP path to another node also has PMTU 1500.
- **ClusterIP services** do not necessarily traverse an interface named like Pod IPs; the dataplane may use iptables, IPVS, eBPF, or another overlay/VTEP.
- **Node-to-node MTU** may differ from same-node pod-to-pod, especially across site-to-site VPNs, hybrid links, cloud peering, or stacked overlays.
- **Cloud jumbo MTU** applies only if the **entire specific path** supports it; internet/VPN/LB or virtual appliances may be smaller.
- CNIs like VXLAN, Geneve, IP-in-IP, or encrypted overlays have different overheads; do not assume every pod shares a 50-byte offset.

### 14.1. Pod-to-pod comparison matrix by location

| Path | Layers potentially encountered | Question |
| --- | --- | --- |
| Pod A → Pod B **same node** | veth/bridge or eBPF local routing | Does it cross inter-node VXLAN/tunnel? Do not assume |
| Pod A → Pod B **different nodes** | CNI encapsulation, node uplink, fabric | Are node outer MTU and overlay MTU compatible? |
| Pod A → Service VIP → Pod B | Service translation + CNI | Which backend was picked? DNAT or proxy? |
| Pod A → remote site via VPN | CNI + routing + VPN, sequential or nested | At which hop are layers wrapped simultaneously? |
| Pod A → public HTTPS via egress gateway | NAT, proxy, WAN, TLS | Do app→proxy and proxy→server have different PMTUs? |

**A passing same-node pod-to-pod test does not validate the cross-node overlay**, because packets may skip node-to-node outer encapsulation.

### 14.2. Read-only Kubernetes observation commands

~~~bash
# Demo namespace and pod IDs are illustrative only
kubectl get pods -n demo -o wide
kubectl get nodes -o wide
kubectl get svc -n demo
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api

# If image includes iproute2, check MTU/routes inside pod
kubectl exec -n demo client-abc123 -c app -- ip -br link
kubectl exec -n demo client-abc123 -c app -- ip route

# If pod has ping and testing is permitted
kubectl exec -n demo client-abc123 -c app -- \
  ping -4 -M do -c 3 -W 2 -s 1392 203.0.113.20
~~~

Minimal images lacking `ip`/`ping` do not indicate a network fault. Use app/CNI telemetry or approved debug-pod workflows. Do not grant `privileged`/`NET_ADMIN` casually to run tests, and do not change CNI node MTUs en masse after one failed test.

### 14.3. Geneve options and encrypted overlays

The Geneve base header is 8 bytes yet allows **variable-length options**, so using VXLAN's fixed 50 bytes for Geneve is wrong when the dataplane actually uses options. An encrypted overlay may add IPsec/WireGuard/other encryption; identify **outer IP family**, option lengths, and encapsulation order. If traffic crosses an overlay and then a site-to-site VPN **on a separate segment**, compute PMTU per segment rather than stacking every overhead onto one packet.

## 15. Specific VPNs: WireGuard, IPsec, GRE, OpenVPN

### 15.1. WireGuard

Points to inspect:

- `wg0` interface MTU, route toward the **outer peer endpoint** and **inner destination**.
- Outer IPv4 or IPv6 and per-direction PMTU limits; UDP source/dest ports and NAT.
- Whether encapsulated data is padded at tested sizes; whether tunnels are nested.
- A recent peer handshake only shows control/transport works to a point, **not that large inner packets are delivered**.
- If a peer roams between IPv4 and IPv6 or switches WANs, effective MTU can change.

**Do not** simply set `MTU=1420` on every WireGuard interface and consider it solved. Verify outer PMTU, overhead, inner IPv4/IPv6, routes, and real PMTUD.

### 15.2. IPsec ESP, NAT-T, and modes

IPsec has **transport mode** and **tunnel mode** with different outer IP header additions; NAT-T can add UDP encapsulation. ESP encryption/authentication algorithms, IVs, padding, and integrity tags change overhead.

~~~text
Illustrative tunnel ESP example over outer IPv4 with hypothetical AES-GCM:
  Outer IPv4 header         20
  ESP SPI + Sequence         8
  Explicit IV                8
  Minimum ESP trailer        2
  Authentication tag        16
  ----------------------------
  Basic overhead            54 bytes + padding

If adding NAT-T ESP-in-UDP:
  Additional UDP header      8
  ----------------------------
  Basic overhead            62 bytes + padding
~~~

These formulas **are not fixed for every SA**. With AES-CBC/HMAC, other AES-GCM variants, outer IPv6, IP options, TFC padding, or multiple encapsulations, inspect the real cipher/mode/SA; do not infer from the word "IPsec" that overhead is always 62.

**DF policy** in IPsec can be set to copy/clear/set depending on the product; fragmentation may occur pre- or post-encapsulation by design. Therefore seeing fragments on the underlay capture does not prove the app emitted fragmented inner IP.

### 15.3. GRE and options

Basic GRE is 4 bytes, basic outer IPv4 20 bytes giving the 24-byte example. Yet GRE key/sequence/checksum and IPv4 options increase overhead. GRE is often used to carry routed traffic and may be **further protected by IPsec**; then account for both layers in exact order and position.

### 15.4. OpenVPN and userspace VPNs

OpenVPN over UDP/TCP, DTLS/TLS-based VPNs, and commercial VPN clients have varying framing, encryption, authentication, sequence/packet IDs, TLS/DTLS records, and options. Do not assume one universal constant overhead from the name "OpenVPN". VPNs over **TCP** also suffer head-of-line blocking and retransmission/latency interactions distinct from UDP VPNs; MTU still needs checking on exact inner/outer paths.

When exact header/crypto overhead is unknown, measure **outer packet lengths** via authorized captures, read tunnel session config, and compare against inner lengths using an identifiable lab probe. Do not export private keys or sensitive raw logs just to compute the difference.

## 16. Directional diagnostic problem: where is the real bottleneck?

~~~text
Application fails on large packets with VPN/overlay enabled
                   |
                   v
       Identify client, URL/IP, port, and protocol
                   |
                   v
       Do small requests/datagrams succeed?
          | No → DNS, route, firewall, listener,
          |      TLS/auth/proxy before suspecting MTU
          | Yes
          v
       Does failure depend on packet size?
          | Unclear → bounded measurement, same path comparison
          | Yes
          v
       Draw inner/outer encapsulation per hop
          | Local area: low tunnel MTU / local EMSGSIZE?
          | WAN area: low outer PMTU hop / ICMP PTB?
          | Overlay area: VTEP/underlay jumbo mismatch?
          v
       Observe packets at tunnel ingress and underlay
          | Inner does not leave → local route/MTU/kernel/app
          | Outer exceeds MTU → encaps/PMTUD/tunnel config
          | Outer leaves, misses peer → path/ACL/PTB
          | Outer hits peer, inner lost → decap/reassembly/policy
          v
       Correlate TCP MSS or UDP/QUIC packetization
          | TCP only → MSS/PMTUD
          | UDP/QUIC → datagram size, DPLPMTUD, firewall
          v
       Pick falsifiable hypotheses and safe verification tests
~~~

### 16.1. First confirm the exact failure class

These errors can also depend on payload size yet **are not MTU**:

- HTTP `413 Payload Too Large` from proxy/app policy.
- TLS handshake alerts, invalid CAs, or mTLS certificate requirements.
- Backend file upload limits, reverse proxy buffering, and request timeouts.
- gRPC max receive message size or flow-control windows.
- UDP app parser rejections, checksum errors, full kernel socket receive buffers.
- CPU/memory/backpressure, disk/DB queues, or WAF blocking large bodies.

If a clear **HTTP 413** arrived from a reverse proxy, packets traveled far enough for the application layer to decide; do not rush to reduce tunnel MTU. If packet loss/retransmissions and ICMP PTB occur together, that is much stronger evidence for a PMTU issue.

## 17. Practical scenarios with solutions

### Scenario A — WireGuard VPN over outer IPv6, LAN over IPv4

**Simulated context:** A laptop on direct LAN with IP MTU 1500 downloads files smoothly. Over WireGuard, the outer peer uses **IPv6**, underlay PMTU is 1500; the tunnel interface is configured with inner MTU 1440. Large packets over VPN hang.

**Evidence:** `ip -d link` shows WG MTU 1440; observed outer packet sizes can exceed 1500 at certain sizes; matching ICMPv6 PTB or underlay drops; small inner probes are fine.

**Assessment:** With WG outer IPv6, basic overhead is ~80 bytes before padding; theoretical inner bound is ~**1420** at outer 1500. MTU 1440 may exceed the budget. Verify real padding/route/underlay, evaluate an appropriate inner MTU via approved change, and re-measure TCP and UDP over the **exact IPv6 peer**. Do not assume 1420 is mandatory for all WireGuard setups.

### Scenario B — Inter-node VXLAN with only one small underlay PMTU path

**Simulated context:** Pod A and Pod B on the same node run fine; when B is on another node, large-payload traffic hangs. CNI uses IPv4 outer VXLAN. Node A reaches Node B over an underlay segment with IP PMTU 1450.

**Evidence:** Overlay pod MTU 1450 was calculated assuming a 1500 underlay; on path A→B only 1450-byte outer IP packets fit. Outer VXLAN adds ~50 bytes over inner IP packets; small probes pass, large probes exceed the limit or trigger ICMP Fragmentation Needed.

**Assessment:** Outer PMTU 1450 leaves only ~**1400** for inner IP in basic IPv4 VXLAN, not 1450. Verify path/routing and whether lowering overlay MTU/rerouting or increasing underlay capacity is appropriate. Do not edit app payloads in every pod before identifying the failing node/path.

### Scenario C — IPsec NAT-T adds overhead after a network change

**Simulated context:** Site-to-site IPsec worked before one peer moved behind a NAT gateway. Afterward, ESP-in-UDP NAT-T is active; some large transfers or UDP apps fail.

**Evidence:** Logs confirm NAT-T UDP encapsulation is present; outer packet sizes grew compared to before; an underlay hop has a smaller MTU; ICMP PTB fails to return to the tunnel endpoint.

**Assessment:** NAT-T can add an **8-byte** UDP header onto ESP traffic and alter packet size, though total overhead still depends on SA, cipher/IV/padding, and mode. Check actual ESP SAs, MTU/DF/fragmentation policy, NAT state, and ICMP paths; do not hardcode "IPsec always adds 62 bytes" for all sessions.

### Scenario D — TCP works via MSS clamping, QUIC UDP still times out

**Simulated context:** The gateway applied MSS clamping in a change plan. Large TCP HTTPS/HTTP2 transfers improved, yet HTTP/3 QUIC over UDP still times out on large payloads.

**Evidence:** Lower TCP SYN MSS and fewer retransmissions; QUIC qlog/telemetry shows UDP datagrams exceeding effective path PMTU and failing PMTU probes; insufficient ICMP PTB reaching the endpoint.

**Assessment:** **MSS clamping has no effect on QUIC**. Inspect DPLPMTUD/UDP max datagram size, outer/inner MTU, QUIC path, and UDP policies. Do not conclude the entire tunnel is fixed because TCP works.

### Scenario E — Large ping times out yet MTU is not the cause

**Simulated context:** `ping -M do -s 1472` receives no Echo Reply from a public API; however, large TLS/HTTP downloads over TCP from the same client complete with no abnormal retransmissions.

**Evidence:** Endpoint firewall blocks ICMP Echo or limits Echo size while allowing TCP; `tracepath`/PTB captures show no PMTU threshold crossed in the app flow.

**Assessment:** **Failing pings alone cannot conclude a PMTU black hole**. Measure real TCP/TLS, interface routes, ICMP policies, and safe size-dependent tests. Do not lower MTU just to make Echo pings pass a device blocking ICMP.

### Scenario F — Outer packet sized right yet fragmented after IPsec

**Simulated context:** An IPsec tunnel clears DF on outer IPv4 per active policy and permits fragmentation. Large UDP datagrams are encapsulated and outer IPv4 fragments on the underlay; only some fragments reach the peer.

**Evidence:** Capture before the firewall shows multiple fragments sharing the same Identification; receive side lacks non-initial fragments or logs reassembly failures; UDP socket fails to receive full datagrams.

**Assessment:** The fault lies in **fragment delivery/reassembly**, not solely TCP MSS. Inspect fragmentation strategy, fragment ACLs/NAT, PMTU signaling, and packet sizing; avoid enabling unrestricted fragment permits or altering security policy without review.

### Scenario G — Two sequential tunnels have overheads mistakenly summed

**Simulated context:** User VPN terminates at a gateway; from the gateway, traffic routes into VXLAN to a pod. Engineering summed WG + VXLAN overhead and lowered inner VPN MTU by 110 bytes below WAN PMTU without checking topology.

**Evidence:** Capture at the VPN gateway shows the **WG outer packet is decapsulated before VXLAN encapsulation begins**, so no packet carries both headers on the WAN simultaneously. The VPN segment PMTU and VXLAN segment PMTU have separate limits.

**Assessment:** Take the **min of effective segment MTUs** for sequential paths rather than subtracting total overhead of tunnels that are not nested on the same hop. Over-lowering MTU raises packets/s and unnecessary overhead; tune at actual encapsulation boundaries.

### Scenario H — Docker container MTU is right yet host-side VPN is too large

**Simulated context:** App container `eth0 MTU 1500` and HTTP server return 200 on small data. The host sends container traffic over VPN/IPsec beneath a 1492 WAN PMTU; large-body requests stall.

**Evidence:** Docker bridge and container inner packets fit 1500; encrypted outer packets on WAN occasionally exceed PMTU; host logs show local `EMSGSIZE` or matching PTB.

**Assessment:** Container MTU does not reflect outer tunnel budgets. Correlate route/veth/host NAT/VPN interfaces and fix PMTUD/inner MTU at the right spot rather than opening more TCP ports or raising app timeouts first.

### Scenario I — PMTU black hole because ICMP returns to the wrong point

**Simulated context:** A router between two VPN peers has MTU 1400. The outer sender keeps sending 1450 DF=1 packets, the router emits ICMPv4 Fragmentation Needed, yet a firewall blocks ICMP returning to the VPN gateway.

**Evidence:** Capture at the authorized router/firewall shows ICMP Type 3 Code 4 with next-hop MTU 1400, yet the VPN gateway never receives it; sender repeats large packets and tunnel apps time out.

**Assessment:** Evidence supports **blocked PMTU signaling on the return path**. Fix valid ICMP error policy, tunnel gateway PMTU handling, and packetization per design; do not open all ICMP from the Internet or alter all host MTUs before locating the exact enforcement point.

## 18. Test matrix and how to present evidence

A solid investigation needs at least **two observation points**, within the same time window and on the same traffic type:

| Test | Source → Dest | Path | Measured sizes | Observed result | Distinguishing goal |
| --- | --- | --- | --- | --- | --- |
| T1 | Laptop → VPN peer | Outer underlay | Small/large IPv4 DF Echo, if endpoint allows | Pass/fail/PTB | Underlay PMTU to outer peer |
| T2 | Laptop → internal service | Inner VPN | Small/large inner IPv4 DF Echo, if service allows | Pass/fail/local EMSGSIZE | Tunnel interface MTU and inner PMTU |
| T3 | Node A → Node B | CNI underlay | Outer overlay packet lengths/PTB | Reachability, ICMP | Node-to-node underlay |
| T4 | Pod A → Pod B other node | Overlay | Inner IP size and app requests | Success/fail | Effective overlay MTU |
| T5 | Client → API | HTTPS/TCP | Small/large TLS + HTTP responses | Latency, retransmits, HTTP codes | Size-dependent fault in TCP vs. backend |
| T6 | Client → HTTP/3 endpoint | QUIC/UDP | UDP datagram/path MTU metrics | ACK/loss/probes | UDP/QUIC path vs. TCP |
| T7 | Same client, bypassing VPN validly per design | Direct | Same app request | Compare results and routing | Is VPN path involved? |

**Do not ignore confounding variables:** T7 can change DNS/proxy/source IP/egress route, so a different outcome **does not prove** overhead alone was the cause. Similarly, T1 and T2 use two different destinations; one passing does not replace the other.

### 18.1. Example of recording two IPv4 DF tests

~~~text
Timestamp: 2026-12-08 11:00:00 +07:00
Source: client C, inner route via wg0, outer peer IPv4
Local MTU: eth0 1500, wg0 1420
Outer path MTU: not yet verified end-to-end

T1: ping -4 -M do -s 1364 inner destination → PASS
     Inner IPv4 length = 1364 + 28 = 1392

T2: ping -4 -M do -s 1392 inner destination → FAIL
     Inner IPv4 length = 1392 + 28 = 1420

Suspected: loss begins in range (1392, 1420] inner bytes.
Not yet ruled out: ICMP Echo policy, WG padding, route change,
                   outer PMTU, and a size-based firewall hop.
Next: measure more size points in lab, capture PTB at
      tunnel gateway, and capture outer packet sizes.
~~~

This is **hypothetical data**. "PASS 1392, FAIL 1420" does not prove **PMTU is exactly 1392**; it only marks an observed range under those conditions and traffic type. Avoid reporting "MTU 1392" when 1392 was actually the **total inner IP probe size**, not a precisely measured configured MTU.

### 18.2. Separating packet-size errors from application-size errors

A 100 KB HTTP body can be split into many small TCP segments; a 1 KB body can span multiple TLS/TCP packets depending on the stack. Conversely, a 1400-byte UDP datagram usually goes out as one UDP datagram from the app. Thus "1 MB file succeeds, 2 MB file fails" does not correspond to a 1 MB/2 MB MTU threshold. You need packet/segment sizes or PMTUD evidence, not just total file size.

## 19. Diagnostic mistakes to avoid

1. **Treating Ethernet MTU 1500 as 1500 bytes of TCP/UDP payload.** IP/transport headers consume part of the budget.
2. **Subtracting outer Ethernet 14/FCS 4 from a measured IP MTU** when the L2 link already supports the frames; distinguish measurement layers.
3. **Forgetting 14-byte inner Ethernet in VXLAN/Geneve Ethernet mode.** IP-only GRE does not share VXLAN Ethernet overlay framing.
4. **Assuming WireGuard always has exactly 60 bytes of overhead.** Outer IPv6, padding, and nested tunnels change the budget.
5. **Assuming IPsec NAT-T always adds one fixed constant.** SA mode, cipher, tag, padding, and IPv6 determine it.
6. **Summing overheads of two sequential tunnels as if nested.** Draw decapsulation boundaries on each segment.
7. **Claiming 4-byte VLANs always cut IP MTU by 4.** L2 frame capacity and IP MTU are separate concepts.
8. **Seeing small pings pass and declaring PMTU fine.** Must test size-dependent traffic.
9. **Seeing large pings time out and concluding PMTU.** ICMP Echo policy/routes can differ from real traffic.
10. **Blocking all ICMP thinking it is only for ping.** PMTUD requires valid Fragmentation Needed/Packet Too Big.
11. **Lowering MSS and concluding UDP/QUIC is fixed.** MSS only governs TCP.
12. **Seeing a large TLS record and calling it an oversized Ethernet frame.** TCP packetizes records into segments.
13. **Seeing >MTU packets in a pcap and assuming jumbo frames on the wire.** GSO/TSO/GRO offloads distort captures.
14. **Testing same-node pods and concluding cross-node overlay works.** That path may skip CNI encapsulation.
15. **Lowering all VM/pod MTUs to fix one broken path.** Wastes bandwidth/CPU and masks routing/ICMP policies.
16. **Changing MTU, MSS, firewall, VPN cipher, and timeouts simultaneously.** Loses ability to isolate which variable caused the change.
17. **Ignoring IPv6.** Basic outer IPv6 headers are 20 bytes longer than IPv4, and IPv6 routers do not fragment.
18. **Blaming MTU for every HTTP 413/gRPC flow-control error.** Must prove the fault sits at IP/transport layers.

## 20. Repeatable investigation workflow

### Step 1 — Lock down the exact symptom

Record client/server, app, URL/hostname, protocol and transport (TCP, UDP, QUIC), data size, timestamp, VPN connection type, and affected user/site/node scope. Confirm whether **small works / large fails** genuinely reproduces under identical conditions.

### Step 2 — Draw the inner–outer path

Trace source app → virtual interface → tunnel ingress → underlay router(s) → tunnel egress → overlay/node/pod → service. At each point record **IP version, tunnel mode, MTU, NAT, encryption, and points of encapsulation/decapsulation**. Only sum overheads of layers **simultaneously wrapping the same packet on that hop**.

### Step 3 — Collect read-only configuration

`ip -br link`, `ip -d link`, `ip route get`, tunnel peer/SA mode, underlay WAN MTU, CNI/node MTU, Linux `ss -ti`, or Windows `Get-NetIPInterface`. If a tool is missing, record "unobserved" rather than assuming MTU 1500.

### Step 4 — Compute budget, state assumptions

From the **smallest verified underlay PMTU per segment**, subtract overhead matching outer IP family and tunnel options. If path MTU is unknown, do not treat "1500" as fact: state an **assumed model** and design measurements to verify it.

### Step 5 — Test bounded packet sizes

If the endpoint permits, run a few IPv4 DF / IPv6 ICMP Echo size probes, recording payload, total IP size, and route. Use safe GET/health and test-data GET app traffic to see small/large divergence. Avoid ping floods, port scans, or huge downloads.

### Step 6 — Find PTB and packet drop points

Run bounded inner/outer captures, looking for ICMPv4 Type 3 Code 4 / ICMPv6 Type 2 Code 0, local `EMSGSIZE`, large packets failing to reach peers, and fragment/reassembly errors. Compare timestamps at **both tunnel gateway and endpoint** to separate local drops, underlay drops, blocked ICMP, and app policies.

### Step 7 — Correlate by transport

TCP: SYN MSS, `ss` PMTU, retransmissions, TLS/HTTP results. UDP/QUIC: datagram sizes, endpoint PMTU probes, loss metrics, and socket drops. Do not use a passing TCP test to rule out UDP 443 or vice versa.

### Step 8 — Propose and verify

Pick falsifiable hypotheses: tunnel interface MTU too high, low underlay hop, insufficient VLAN/L2 frame size, blocked PMTUD ICMP, overlay options raising overhead, or unrelated app bugs. If changes are needed, follow change control, adjust **one place/variable**, re-measure on the same path, and keep a rollback. Conclude when evidence shows **at which layer packets were oversized/dropped and how recovery works**.

## 21. Technical report template

~~~text
Incident/affected users/sites/nodes: ...
Timestamp, timezone, small/large operations: ...
App, TCP/UDP/QUIC protocol, URL, and actual target IP: ...
Source IP, DNS A/AAAA, proxy/VPN, routing: ...
Underlay local interface and L3 MTU: ...
Outer peer IP family/route and path MTU measurements: ...
Tunnel type/version/mode, crypto framing, options: ...
Overhead breakdown per encapsulation layer: ...
Inner/tunnel/overlay interface MTUs: ...
Nesting order: which tunnel rides inside which tunnel? ...
Which sequential segment has the bottleneck? ...
Client/server MSS, TCP pmtu/retransmits if available: ...
UDP/QUIC max datagram size/probes/loss if available: ...
Probes: payload size, total IP size, DF/IPv6, outcome: ...
ICMP PTB: source, type/code, next-hop MTU, quoted flow: ...
Ingress/underlay/egress captures: packet sizes/fragments/drops: ...
NIC offloads and capture locations: ...
Proven cause, competing app-level checks: ...
Data limitations and uneliminated hypotheses: ...
Minimal change plan, owner, rollback, and verification: ...
~~~

Do not include VPN private keys, IPsec secrets, certificate private keys, API tokens, cookies, or pcaps containing user payloads in tickets. IP/peer details, SA/crypto profiles, and topology can be sensitive; share only within authorized scopes. Notes like "outer MTU 1500, inner 1420" must include **outer IP family and tunnel type**, rather than being stated as universal rules.

## 22. Self-check questions

**Question 1.** Does Ethernet/IP MTU 1500 mean TCP can send 1500 bytes of payload in one segment?

**Answer:** No. MTU 1500 on standard Ethernet refers to the **entire IP packet**. TCP/IPv4 with minimum headers has a basic MSS of 1460; TCP/IPv6 basic 1440, before options and actual path limits.

**Question 2.** VXLAN over IPv4 outer PMTU 1500 carries an inner Ethernet frame without a VLAN tag. What is the basic inner IP MTU?

**Answer:** `1500 − (20 outer IPv4 + 8 UDP + 8 VXLAN + 14 inner Ethernet) = 1450 bytes`, excluding extra options/tags/layers.

**Question 3.** Why does WireGuard over outer IPv6 usually have an inner MTU bound 20 bytes lower than outer IPv4?

**Answer:** A basic IPv6 header is 40 bytes instead of basic IPv4's 20 bytes. With identical basic UDP/WG headers, outer IPv6 overhead increases by 20 bytes. Padding and real paths also affect it.

**Question 4.** A PPPoE WAN has an effective IP PMTU of 1492; WireGuard over IPv4 has ~60 bytes basic overhead. What is the theoretical inner IP bound?

**Answer:** `1492 − 60 = 1432 bytes`, **before padding** and other layers; measure to pick a safe MTU.

**Question 5.** WireGuard VPN terminates at a gateway, and after the gateway VXLAN runs to the pod. Should you automatically compute 1492−60−50 as end-to-end MTU?

**Answer:** No if the two layers are **sequential, not wrapping the same packet simultaneously on one hop**. Calculate the inner limit per segment and take the smallest, e.g., min(1432, 1450) = 1432 before variable overhead.

**Question 6.** Linux IPv4 ping `-M do -s 1392` has what total IPv4 packet size, assuming basic headers?

**Answer:** `1392 + 8 ICMP + 20 IPv4 = 1420 bytes`. It is not a "1392-byte IP packet ping".

**Question 7.** Can an IPv6 router fragment oversized packets on its own like some IPv4 routers?

**Answer:** No. IPv6 routers do not fragment; when a packet exceeds MTU, they emit ICMPv6 Packet Too Big so the source adjusts.

**Question 8.** Which ICMPv4 type/code usually reports that an IPv4 DF packet exceeds hop MTU?

**Answer:** Type 3 Code 4, Destination Unreachable — Fragmentation Needed. For IPv6 it is ICMPv6 Type 2 Code 0.

**Question 9.** Does TCP MSS clamping fix oversized UDP/QUIC datagrams?

**Answer:** No. MSS applies to TCP; UDP/QUIC needs packetization/PMTUD/DPLPMTUD and proper tunnel MTU.

**Question 10.** `ss -ti` shows `pmtu` for one TCP socket. Does that prove all VPN peers share the same PMTU?

**Answer:** No. That is a metric in the context of one socket/path/kernel at measurement time; each peer, direction, route, and transport can differ.

**Question 11.** Why do pcaps on Linux sometimes show packet lengths larger than the interface MTU while the network still works?

**Answer:** GSO/TSO before segmentation and GRO/LRO after coalescing can make captures show buffers larger than wire frames. Check offload and capture point.

**Question 12.** Browser receives HTTP 413 on a large upload. Should you conclude an MTU black hole?

**Answer:** No. HTTP 413 is an app/proxy-layer response about content size. Check HTTP/backend policy rather than lowering MTU.

**Question 13.** Does an ESP NAT-T tunnel always add exactly 62 bytes of overhead?

**Answer:** No. 62 bytes is only an outer IPv4 example with a hypothetical AES-GCM ESP setup, before padding. Mode, IV, cipher/auth tag, outer family, and options alter it.

**Question 14.** What problem can blocking all ICMP cause for a VPN?

**Answer:** ICMP Fragmentation Needed and ICMPv6 Packet Too Big may fail to reach the tunnel sender, breaking PMTUD and causing large packets to repeat/drop. Permit valid messages per policy rather than opening endlessly.

**Question 15.** Large pings time out, yet large HTTP transfers work fine. Should you claim MTU is too low?

**Answer:** No. ICMP Echo may be blocked/rate-limited; check real apps, routes, PMTUD/captures, and TCP retransmissions.

**Question 16.** Pod A→Pod B on the same node works, across nodes fails. What needs checking?

**Answer:** Cross-node CNI encapsulation (VXLAN/Geneve/IP-in-IP), underlay path MTU, node MTU, options/encryption, ICMP PTB, and pod MTU; same-node traffic may bypass the outer tunnel.

**Question 17.** Outer underlay MTU is 1500, yet VXLAN overlay wants to maintain inner IP MTU 1500. Roughly how much outer IP budget is needed in basic IPv4 VXLAN?

**Answer:** `1500 + 50 = 1550 bytes` outer IP PMTU, before VLAN/options/extra layers; also verify L2 fabric/other hops support the corresponding frames.

**Question 18.** Does a 1200-byte UDP payload QUIC Initial datagram equal a 1200-byte outer IP packet?

**Answer:** No. There are still UDP/IP headers and VPN/overlay layers; 1200 is the UDP payload size required by QUIC for client Initial datagrams in the relevant context.

**Question 19.** Why might lowering tunnel MTU without checking the reverse path fail to resolve the issue?

**Answer:** PMTU can be asymmetric by direction, return paths may traverse different NAT/routes, and proxies have separate protocols/paths; check sizes in both directions and ICMP PMTUD behavior.

**Question 20.** When calculating overhead, should you add 4-byte Ethernet FCS and 4-byte VLAN at every tunnel layer even when the input is L3 path MTU?

**Answer:** Not automatically. L3 path MTU is already the IP budget at the hop, while Ethernet/VLAN/FCS are L2 framing; verify real frame capacity and avoid double-counting when the link already supports the stated L3 MTU.

## 23. Comprehensive practice lab

In an **authorized lab network**, pick a VPN or overlay where both the **inner interface** and **outer underlay interface** are observable. Build a table containing interface, IP family, OS-reported MTU, verified path MTU, tunnel protocol/options, base overhead, and modeled unfragmented inner transmittable size.

Design four safe tests: (A) small/large inner IPv4 DF Echo with proper header arithmetic; (B) outer IPv4/IPv6 Echo probes to the tunnel endpoint if allowed; (C) small/large test-data HTTP GET and TCP `ss -ti`/retransmissions; (D) compare TCP with a telemetry-enabled UDP/QUIC flow if the lab supports it. Record timestamps, peers, routes, and **which layer sizes are computed at**.

Then change **one assumption** in the lab, such as outer IPv4→IPv6, underlay PMTU 1500→1492, increased VXLAN options, or adding a genuinely nested tunnel. Recalculate the inner upper bound and compare against probe/capture results; if they differ, explain whether padding, offload, blocked ICMP, policy, or topology mismatch from the diagram caused it.

Results pass when the learner distinguishes **per-layer overhead**, **smallest path MTU**, **fragmentation/PMTUD**, and **TCP MSS vs. UDP/QUIC**, and presents **two competing hypotheses along with a test capable of falsifying each**. The final report must state what was observed, what remains unverified, and a minimal change plan with verification/rollback—without disabling firewalls, generating flood traffic, or changing MTUs wholesale in production.
