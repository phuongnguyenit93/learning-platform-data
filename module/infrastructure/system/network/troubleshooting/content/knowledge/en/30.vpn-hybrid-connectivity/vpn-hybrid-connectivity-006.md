# Analyzing MTU, Fragmentation, and Large Data Transfers in VPNs

## 1. Scenario: VPN Connected, Large Data Transfers Still Stall

An office accesses a database over a site-to-site VPN. Small pings and TCP handshakes to HTTPS/443 succeed; the health endpoint returns HTTP 200. When backing up a 200 MB file, running a large-response query, or streaming gRPC, connections stall or time out. Operations plans to restart the VPN gateway or modify DNS, yet lacks evidence that the gateway or DNS is the cause.

~~~text
Source: 10.10.1.20  ->  Destination: 10.30.2.40
VPN: IPsec ESP tunnel over UDP/4500 (NAT-T)
Site A -> public underlay -> Site B

Small ICMP Echo: success
TCP SYN/SYN-ACK/ACK: success
GET /healthz (small body): HTTP 200
GET /export (large body): stalls, retransmits, eventually times out
Outer underlay IPv4 interface MTU: 1500 B
~~~

The same symptom can come from **tunnel encapsulation exceeding path MTU**, blocked ICMP *Fragmentation Needed/Packet Too Big* creating a **PMTUD black hole**, firewalls/NAT dropping fragments, or **application, proxy, gateway CPU/queue, or remote server** overload. A large ping timing out **alone** proves none of those causes.

This lesson belongs to the **VPN and Hybrid Connectivity** chapter of the **NETWORK_TROUBLESHOOTING** module. The emphasis is using real measurements to separate DNS, IP/routing, TCP, TLS, HTTP, and tunnels, analyzing packets/logs, and isolating the failing hop **before modifying configurations**.

### Learning Objectives

1. Distinguish **interface MTU, path MTU, effective inner/tunnel MTU, outer packet length, TCP MSS**, and application payload.
2. Compute basic overhead for IPsec ESP, NAT-T, WireGuard, and GRE, knowing when figures depend on cipher/encapsulation.
3. Explain IPv4 DF/Fragmentation Needed, IPv6 Packet Too Big, PMTUD, and packetization-layer PMTUD.
4. Use `ping`, `tracepath`, `ip route`, `ss -ti`, `tcpdump`, `curl`, and Windows diagnostic commands to probe across packet sizes.
5. Separate MTU black holes from packet loss, queueing, crypto CPU, rekeys, NAT state, TLS, and application timeouts.
6. Understand the effectiveness and **limitations** of TCP MSS clamping, especially for UDP/QUIC and stacked tunnels.
7. Govern tunnel MTU/MSS changes with approval, before–after measurements, rollback, and confidence reporting.

> **Safety:** IPs `10.10.1.20`, `10.30.2.40`, and RFC 5737 public addresses are examples. Run payload tests only on authorized endpoints/paths. Do not disable firewalls, permit all-ICMP, drop IPsec/mTLS, reset SAs, lower network-wide MTUs, or generate overload traffic. Pcaps can capture sensitive payloads/contents; restrict duration, snaplen, access rights, and retention.

## 2. MTU, PMTU, MSS: Three Distinct Length Levels

### 2.1. A 200 MB File Is Not One 200 MB IP Packet

TCP/HTTP splits data into segments/frames; MTU limits the size of an **IP packet on a hop**, not the total file size. Standard Ethernet has an **IP MTU of 1500 bytes**: do not add the 14-byte Ethernet header or FCS onto IP MTU as though they were the same metric.

| Concept | Practical definition | Example |
| --- | --- | --- |
| Interface IP MTU | Largest IP packet transmitted on that interface without IP fragmentation | Ethernet `mtu 1500` |
| Path MTU (PMTU) | Smallest MTU along a **unidirectional** IP path at measurement time | Underlay bottleneck 1480 |
| Inner/tunnel effective MTU | Original IP packet size safely encapsulated through the tunnel | Underlay 1500, overhead 60 => 1440 |
| TCP MSS | Maximum TCP payload advertised by a peer in SYN, excluding IP/TCP headers | Inner IPv4 MTU 1440 => MSS 1400 |
| Application/TLS payload | HTTP body/gRPC message/TLS record segmented by TCP | A 100 MB response |

MSS is not IP MTU. In IPv4/TCP without options, IP 20 + TCP 20 = 40 bytes; in typical IPv6/TCP, IPv6 40 + TCP 20 = 60 bytes. IP/TCP options, IPv6 extension headers, and tunnel padding must be accounted for separately; TCP offloading (TSO/GSO/GRO) can cause host captures to display **super-packets larger than wire MTU**.

### 2.2. Separating Inner and Outer Packets

~~~mermaid
flowchart LR
  A["Client app / TCP<br/>Inner IP packet"] --> B["VPN gateway<br/>Encrypt and encapsulate"]
  B --> C["Outer IP + UDP/ESP/GRE<br/>New packet size"]
  C --> D{"Underlay PMTU?"}
  D -->|Fits| E["Internet / provider WAN"]
  D -->|Exceeds| F["PTB / Fragment Needed<br/>or drop"]
  E --> G["Remote gateway decapsulates"]
  G --> H["Original inner IP<br/>to destination app"]
~~~

When the gateway encapsulates, outer packet length is normally larger than inner packet length. An **inner packet that fits a 1500-byte LAN MTU** can exceed a 1500-byte underlay MTU **after adding IPsec/WireGuard overhead**.

With effective overhead $H$:

$$
L_{\mathrm{outer}} = L_{\mathrm{inner}} + H_{\mathrm{tunnel}}
$$

$$
MTU_{\mathrm{inner,usable}} \leq PMTU_{\mathrm{underlay}} - H_{\mathrm{tunnel}}
$$

Both formulas hold only when measuring exact layers and actual encapsulation overhead. With stacked tunnels, padding, mixed IP families, or shifting ISP paths, inspect headers/counters and leave appropriate headroom.

### 2.3. One Direction Can Differ from the Return Direction

A→B and B→A can traverse **different ISPs, tunnel peers, SD-WAN paths, or underlay MTUs**. Request and response sizes also differ: uploads from A push large data A→B, while downloads from B pull large data B→A. A ping from A to B checks only small requests and B-generated replies, **proving neither symmetric PMTU nor large-download health**.

## 3. VPN Overhead: Which Layer Actually Increases Packet Size?

### 3.1. Basic Tunnel Packet Structure

~~~text
Inner packet:
  [Inner IPv4/IPv6 header][TCP/UDP header][Application bytes]

Outer packet:
  [Outer IP header][UDP if NAT-T/WireGuard][ESP/WG/GRE fields]
  [Encrypted/encapsulated inner packet][Padding/trailer/tag as applicable]
~~~

**ESP tunnel mode** inserts an outer IP header plus ESP fields, trailer, and crypto authentication; **ESP transport mode** protects the IP payload with a different layout. **NAT-T** inserts UDP (usually UDP/4500) so ESP traverses NAT/firewalls; overhead differs from native ESP IP protocol 50. GRE can stack atop IPsec, and SD-WAN often adds extra outer headers.

### 3.2. Illustrative Overhead Table and Notes

| Mechanism | Typical overhead to account for | Why no single fixed number applies |
| --- | --- | --- |
| ESP tunnel over IPv4 | Outer IPv4 + ESP fields + IV/padding/trailer/tag | Crypto transform, padding, AH/ESP options |
| ESP-in-UDP NAT-T | Same as ESP plus UDP header | Outer IPv4/IPv6, ciphers, ESP framing |
| ESP transport mode | ESP protects original IP packet payload | Not double-IP-header tunnel mode |
| WireGuard data packet outer IPv4 | IPv4 20 + UDP 8 + WG data framing/tag 32 = **60 B** | Excludes L2, outer options, tunnel stacking |
| WireGuard data packet outer IPv6 | IPv6 40 + UDP 8 + WG data framing/tag 32 = **80 B** | Extension headers, extra encapsulation |
| Basic GRE outer IPv4 | Outer IPv4 20 + GRE 4 = **24 B** | GRE key/sequence/checksum add bytes |
| GRE+IPsec+NAT-T | Sum of GRE, ESP, UDP, outer IP layers | Order/layers/padding vary |
| VXLAN overlay + VPN | VXLAN UDP + outer IP + inner L2 + VPN | Inner Ethernet/VLAN and tunnel stack |

The **60/80 B** WireGuard numbers apply to a single-layer *standard data packet* with options-free outer IPv4/IPv6. Never use this as a universal quota for all VPNs. For ESP, do not claim “every AES-GCM ESP has identical overhead”: cipher suite/IV/tag/padding and NAT-T mode determine actual bytes.

### 3.3. WireGuard Calculation Example Checking IP Family

Suppose underlay PMTU is **1500 B**, outer WireGuard IPv4, overhead **60 B**:

$$
MTU_{\mathrm{inner}} = 1500 - 60 = 1440\ {\rm B}
$$

If inner IPv4/TCP:

$$
MSS_{v4} = 1440 - 20 - 20 = 1400\ {\rm B}
$$

If inner IPv6/TCP yet **outer stays IPv4**:

$$
MSS_{v6} = 1440 - 40 - 20 = 1380\ {\rm B}
$$

If the outer header is **IPv6** with 80 B overhead on the same 1500 B underlay, inner MTU becomes **1420 B**, giving a typical inner IPv6/TCP MSS of **1360 B**. These numbers are theoretical calculations for a *single-layer data tunnel*, not a blanket recommended config for every host.

### 3.4. ESP NAT-T: Illustrative Calculation, Never Guess from Cipher Name

If a gateway has an actual effective overhead of `H=70 B` on a given packet over a 1500 B underlay PMTU, the inner packet should not exceed **1430 B** by subtraction. Yet `70` is only a **problem assumption**: verify transform/IV/tag/padding, outer IPv4 vs. IPv6, NAT-T, SA state, and stack implementation via documentation/captures/telemetry.

Do not confuse the Non-ESP Marker used to distinguish **IKE control traffic** on UDP/4500 with its presence in every ESP-in-UDP data packet. Do not add bogus overhead bytes to data merely from seeing port UDP/4500.

## 4. Fragmentation: When Packets Split and When They Drop

### 4.1. IPv4 Fragments When DF Is Unset

If an IPv4 packet exceeds the next-hop MTU, an IPv4 router can fragment **when DF=0** and policy/implementation allows. Each fragment carries an IPv4 header, Identification, offset/MF; non-initial fragments typically **lack TCP/UDP headers**, making it hard for stateless ACLs/firewalls/NATs to match full state.

~~~text
Original IPv4 packet 1500 B, DF=0
       |
       v  bottleneck link MTU 1400
IPv4 fragment 1: header + first portion, MF=1
IPv4 fragment 2: header + remaining portion, MF=0
       |
       v
Receiver needs all fragments and reassembles the datagram
~~~

Losing **one** fragment invalidates the entire datagram. Fragmentation increases packet count, memory/reassembly pressure, and policy drop probability; do not treat it as a stable substitute for PMTU.

### 4.2. IPv4 DF=1 and ICMP Fragmentation Needed

With **DF=1** and insufficient outgoing MTU, an IPv4 router normally does not fragment the packet; it drops it and usually generates **ICMPv4 Destination Unreachable, Type 3 Code 4** (*Fragmentation Needed and DF Set*) to the sender, possibly carrying *Next-Hop MTU*.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Bottleneck router
    participant G as VPN gateway
    S->>R: IPv4 packet 1480 B, DF=1
    Note over R: Outgoing MTU 1420 B
    R-->>S: ICMP Type 3 Code 4 (Next-Hop MTU=1420)
    S->>G: Retransmit / send smaller packet
~~~

If the oversized packet is on the **outer tunnel underlay**, the notice may return to the **VPN tunnel endpoint** rather than directly to the inner client. The gateway must adapt or reflect the limit to inner PMTU/MSS. ICMP may be filtered on the return path, NAT/anti-spoof may fail to translate quoted headers, or devices may rate-limit it.

### 4.3. Inner Fragmentation Differs from Outer Fragmentation

- **Inner fragmentation:** client/gateway splits an IPv4 packet on the internal network before encryption/encapsulation.
- **Outer fragmentation:** gateway emits a large outer IPv4 packet and the underlay splits it; peer must collect all outer fragments before decapsulation/decryption.
- **IPv6 outer:** intermediate routers never create IPv6 fragments; source/tunnel endpoints must choose valid sizes or fragment at source when needed.
- **Firewall/NAT:** non-initial outer fragments lack UDP/4500 headers and are easily dropped differently by stateful/ACL policies.
- **IPsec replay/reassembly:** where fragmentation occurs relative to ESP encryption/replay checks alters vendor counters and semantics; do not assume all devices behave identically.

### 4.4. UDP Suffers Fragment Loss Differently from TCP

UDP lacks default TCP retransmission. A large fragmented UDP datagram losing one fragment loses the entire datagram; QUIC has its own recovery/PMTU probing, whereas custom UDP apps may not. With TCP, repeated retransmissions can collapse throughput if packets perpetually exceed PMTU without feedback.

**Do not infer all UDP/443 QUIC failures are fragmentation**: NAT timeouts, UDP ACLs, HTTP/3 fallback, QUIC version/ALPN, or app bugs are all possible.

## 5. IPv6 Packet Too Big and Crucial Differences from IPv4

### 5.1. IPv6 Routers Do Not Fragment Oversized Packets

If an IPv6 packet exceeds the outgoing link, intermediate routers **do not fragment** as IPv4 does with DF=0; they drop it and emit **ICMPv6 Packet Too Big, Type 2**, carrying the MTU so the source can adjust. An IPv6 source may fragment using a Fragment header if necessary, yet **router fragmentation in transit is not part of IPv6**.

~~~text
Client IPv6 packet size=1500 B
          |
          v
Bottleneck IPv6 PMTU=1420 B
          |
          +--> router drops the oversize packet
          +--> ICMPv6 Packet Too Big Type 2, MTU 1420 B
          |
          v
Source or tunnel encapsulator adjusts packetization
~~~

Blocking all ICMPv6 breaks PMTUD, Neighbor Discovery, and vital network functions. Policy should allow **necessary ICMPv6 control messages** with proper sources/destinations and trust boundaries, rather than opening all-ICMP to the whole Internet arbitrarily.

### 5.2. Inner IPv6 and Outer IPv4 Are Two PMTU Domains

A VPN can carry **inner IPv6** inside **outer IPv4 ESP/NAT-T**, or vice versa. In captures, clarify:

- Which source/destination IPs are **inner**, and which are **outer**?
- Was PTB/Fragmentation Needed emitted on the **inner route** or **outer underlay**?
- Was the notice sent to the **inner client** or the **VPN endpoint**?
- Does fragmentation happen pre- or post-encryption?
- Do NAT/firewalls handle ICMP carrying the matching quoted original header?
- Does the outer IPv6 path cross any NAT64/dual-stack gateway?

An IPv4 DF ping to the **inner server** does not test IPv6 PTB on the outer WAN. Each direction A→B and B→A can also have a distinct PMTU.

### 5.3. IPv6 Minimum Link MTU Is Not a “Standard VPN Value”

IPv6 requires links to support a minimum IPv6 MTU of **1280 bytes** under the IP model, with special adaptation mechanisms if an underlying link is smaller. **Do not configure every tunnel MTU=1280** or assume IPv6 TCP MSS is always 1220 because of this. Account for outer/inner headers, tunnel effective MTU, PMTUD/PLPMTUD, and vendor/IPv6 path constraints.

## 6. PMTUD, PLPMTUD, and MTU Black Holes

### 6.1. Classical PMTUD

Traditional PMTUD follows the sequence:

1. Sender transmits packets sized by current interface/path MTU estimate (IPv4 DF or IPv6).
2. A path router generates ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big if needed.
3. Sender/tunnel endpoint receives PTB, validates it against the flow, and updates its PMTU estimate.
4. TCP stack or tunnel source shrinks segment/packet size for subsequent transmissions.
5. When topology/underlay routing shifts, PMTU can change; stale cache entries must refresh.

In VPNs there are **two PMTUD levels**: application/client adjusts inner packets and gateway/peer adjusts outer tunnel packets. If outer PTB never reaches the gateway or the gateway fails to shrink/reflect the limit to inner paths, clients keep sending inner packets that create oversized outer packets.

### 6.2. MTU Black Hole

~~~mermaid
flowchart TD
    A["Source sends large DF packet"] --> B["Tunnel encapsulates above underlay PMTU"]
    B --> C["Router drops outer packet"]
    C --> D["PTB blocked, lost or not acted upon"]
    D --> E["Source repeats oversized packets"]
    E --> F["Retransmissions, stall, timeout"]
~~~

**Black hole** means packets must shrink, yet the signal helping the sender shrink **never arrives or is never used effectively**. Typical symptoms: TCP 3-way handshake OK (small SYN), large TLS handshake or HTTP body stalls, asymmetric upload/download behavior, small pings OK yet repeated failure above a size threshold.

Do not mistake an ICMP Echo timeout for a black hole: ICMP Echo may be independently rate-limited by host/router/firewall, target may ignore large payloads, or probes may take another route. Stronger evidence includes a **reproducible size threshold, stalled TCP retransmissions/ACKs, missing ICMP PTB to sender, outer captures exceeding MTU, or matching drop counters**.

### 6.3. Packetization-Layer PMTUD (PLPMTUD)

PLPMTUD probes packet sizes at the transport/packetization layer and confirms delivery via ACKs/feedback rather than relying purely on ICMP. TCP and QUIC can implement probing/binary search depending on OS, version, and app; **do not assume every stack has sufficient probing enabled**.

~~~text
Base safe PLPMTU -> probe a larger packet
  if delivered/acknowledged: raise usable limit
  if not confirmed: return to safe size, probe with bounded retry
~~~

PLPMTUD helps when ICMP is filtered, yet congestion packet loss differs from oversize loss, so probing must avoid false positives. Permitting necessary ICMP PTB remains better network engineering than intentionally blocking it.

### 6.4. PMTU Varies by Flow and Time

ECMP, SD-WAN route selection, VPN failover, LTE/5G/PPPoE, cloud overlays, and varying ISP paths create per-**source, destination, protocol, IP family, and time** PMTU. Some TCP flows may take WAN A while others take WAN B. Lowering a fixed MTU based on one ping test can hurt network-wide throughput while still failing to fix new paths for some flows.

### 6.5. Separating a Size Threshold from Random Loss

| Observation | Points toward MTU issue | Could also be caused by |
| --- | --- | --- |
| All payloads below a threshold succeed repeatedly, above it fail | Strong when paired with packet captures | Size-based ICMP echo filtering, application size policy |
| SYN succeeds, large data retransmits continuously | Yes | Congestion, queue drops, firewall state |
| ICMP Type 3 Code 4 / IPv6 Type 2 reports low MTU | Strong if quoted packet matches flow | Route just shifted, forged/mismatched ICMP |
| No ICMP seen in one capture | Inconclusive | Wrong capture point, policy logging, capture packet loss |
| Canary lower MSS restores large transfer | Supports TCP packet-size limit | Concurrent retry/load shift, wrong MSS direction |
| Fails only on 4G remote VPN, Ethernet stable | Likely lower underlay MTU | CGNAT, UDP NAT, radio loss |
| Fails at all sizes including SYN | Unlikely MTU-only | SA down, route/ACL, DNS, app listener |
| HTTP returns 413/429/503 | Not direct MTU proof | Application limits/rate/backends |

## 7. Forming Falsifiable Hypotheses

State at least two hypotheses before touching VPN settings.

~~~text
H1: Outer ESP/NAT-T packet exceeds an underlay PMTU,
    and PMTUD feedback fails before reaching tunnel endpoint.
Expected: small packets pass, large DF traffic stalls;
          outer PTB seen at boundary or per-size drop counters;
          TCP retransmissions above consistent threshold.
Falsify: large packets of same size/route delivered reliably
         while backend application explicitly rejects larger objects.

H2: VPN gateway crypto CPU/queue drops under large-transfer load.
Expected: failures correlate with aggregate BPS/PPS/CPU/queue,
          not with a stable per-IP-packet-size threshold.
Falsify: low-load single flow reproducibly fails only above MTU-sized
         packets while crypto CPU/queues remain healthy.
~~~

A third hypothesis to rule out is **remote application/proxy policy**: HTTP 413 Payload Too Large is an explicit server response distinct from packet drops; HTTP 504 can be a backend timeout; TLS cert chain mismatch is never fixed by MSS clamping.

## 8. Measuring IPv4 DF by Size: Ping Bytes Are Not MTU

### 8.1. ICMPv4 Echo Payload Formula

With a standard 20-byte IPv4 header and 8-byte ICMPv4 Echo header:

$$
L_{\mathrm{IPv4\ packet}} = L_{\mathrm{ICMP\ data}} + 28\ {\rm B}
$$

To build an IPv4 packet of **1500 B** total length, ICMP data needs **1472 B** if there are no IPv4 options. To test **1400 B MTU**, payload is **1372 B**.

### 8.2. Linux Ping with DF

~~~bash
# Example on an authorized lab endpoint; -M do requests IPv4 DF
ping -4 -n -c 4 -M do -s 1372 10.30.2.40

# Controlled stepping; payload 1472 -> 1500 B IPv4 packet
ping -4 -n -c 4 -M do -s 1472 10.30.2.40

# Check route/IP family and interface before testing
ip -4 route get 10.30.2.40
ip -br link
~~~

Linux `ping -s` specifies **ICMP data bytes**, excluding IPv4+ICMP headers. `-M do` forbids fragmentation and pairs well with PMTU checks, though behavior depends on kernel/version/permissions and local PMTU cache. If the command prints **`message too long, mtu=...`** locally on the client, the packet was rejected **before leaving**, not dropped by a downstream bottleneck router.

### 8.3. Windows DF Ping and Payload Size

~~~powershell
# IPv4 example only; -f sets DF, -l is ICMP data size
ping.exe -4 -f -l 1372 -n 4 10.30.2.40
ping.exe -4 -f -l 1472 -n 4 10.30.2.40

# Read-only commands to inspect routes and IP interfaces
route print -4
Get-NetIPInterface -AddressFamily IPv4 |
  Select-Object InterfaceAlias, InterfaceIndex, NlMtu, InterfaceMetric
~~~

Windows `ping -n 4` sends **4 requests**, unlike Linux `ping -n` which requests numeric output. Never use `-f` with IPv6 as if IPv6 had an IPv4 DF bit. Read **Packet needs to be fragmented but DF set** vs. **Request timed out** accurately: only the former directly indicates PMTU feedback (or local check) for that probe; timeouts remain ambiguous.

### 8.4. Controlled Binary Search for Size in an Authorized Environment

Controlled test example:

~~~text
IPv4 ICMP data=1372 (total 1400): 4/4 replies
IPv4 ICMP data=1412 (total 1440): 4/4 replies
IPv4 ICMP data=1452 (total 1480): 0/4 replies
IPv4 ICMP data=1432 (total 1460): 4/4 replies
IPv4 ICMP data=1442 (total 1470): 0/4 replies
~~~

In this test, the **observed ceiling for ICMP Echo** sits around 1460–1470 B (not narrowed to the single byte yet). You still cannot declare PMTU=1460 with certainty because of ICMP filtering, asymmetric reply sizes, rate limits, and packet capture coverage. For RCA, correlate with **inner/outer ESP packet sizes and TCP data stalls**.

### 8.5. Check Both Directions and the Exact Source Network Namespace

Remote-access clients can use full-tunnel or split-tunnel, have multiple NICs/Wi-Fi/VPN, and rewrite source IPs per policy. Running ping from an admin laptop **differs** from the user's VPN path. On site-to-site VPNs, a probe from the gateway control plane might use a **source address outside interesting traffic/traffic selectors**, bypassing the tunnel. Always confirm actual route, source interface/IP, tunnel selectors, and captures showing the probe **actually traverses the failing tunnel**.

## 9. Tracepath, Route, and PMTU Cache: Observe Without Blind Editing

### 9.1. Linux `tracepath`

~~~bash
# Many distros include tracepath; not installed everywhere
tracepath -n 10.30.2.40

# Read effective route and interface MTU
ip route get 10.30.2.40
ip -d link show
ip -4 route show
ip -6 route show
~~~

`tracepath` can discover PMTU via UDP probes and ICMP errors; data may be incomplete due to firewalls/proxies, ICMP rate-limiting, differing server replies, or asymmetric routes. A `pmtu 1400` output hints at **that probe's path**, not proving both TCP/tunnel directions share that MTU.

### 9.2. Socket State and TCP PMTU

~~~bash
# Filter specific session if authorized; local socket matching real workload
ss -tni dst 10.30.2.40
ss -ti state established

# Kernel network statistics if authorized and tool exists
nstat -az | grep -E 'TcpRetransSegs|IpFragFails|IpReasmFails|Icmp'
~~~

`ss -i` may show `pmtu`, `mss`, `rtt`, `retrans`, and congestion metrics depending on kernel/socket; **match the exact socket 5-tuple**. Note paths from containers through nodes can cross another tunnel, and `nstat` counters are cumulative per netns/node, requiring **windowed deltas**; zero does not rule out an off-host VPN appliance.

### 9.3. Do Not Trust PMTU Caches Unconditionally

PMTU can be cached per destination/path and become stale after VPN failover, reconnect, or SD-WAN route shifts. Still, the cache is **useful evidence**. Do not flush route/PMTU caches or restart the VPN before recording socket state, routes, counters, and timestamps. A reconnect succeeding after a reset **proves nothing** if it simultaneously refreshed SAs, DNS, routes, and application sockets.

## 10. TCP MSS Clamping: When It Helps and When It Masks Faults

### 10.1. MSS Advertised in TCP SYN

During the TCP handshake, each endpoint can advertise an **MSS option** telling the peer the maximum **TCP data segment** payload it wishes to receive. Along a VPN path, a router/firewall can lower the advertised MSS inside SYN/SYN-ACK (**MSS clamping**) so both senders emit TCP packets small enough for the tunnel's effective MTU.

~~~mermaid
sequenceDiagram
    participant A as Site A client
    participant G as VPN gateway
    participant B as Site B server
    A->>G: SYN MSS=1460
    Note over G: Inner MTU ~1400 -> target MSS ~1360
    G->>B: SYN MSS=1360 (clamped)
    B->>G: SYN-ACK MSS=1460
    G->>A: SYN-ACK MSS=1360 (clamped if needed)
    A->>G: ACK; later data sized accordingly
~~~

**Example describes intentional configuration only:** not every VPN gateway clamps both SYN and SYN-ACK, and not every route needs the same target. MSS in A's SYN limits payloads **B sends to A**; MSS in B's SYN-ACK limits payloads **A sends to B**. Therefore direction and where the rule applies **matter critically**.

### 10.2. How Are MSS and MTU Calculated?

With **inner IPv4 MTU 1400**, 20-byte IPv4 header and 20-byte TCP header without options, theoretical max MSS is **1360**. With **inner IPv6 MTU 1400**, 40-byte IPv6 header + 20-byte TCP header, typical MSS is **1340**. If TCP/IP options/extensions or other encapsulations apply, effective data segments can be smaller or stacks adjust packetization.

### 10.3. When MSS Clamping Typically Helps

- **New** TCP connections from clients/servers crossing a tunnel whose inner MTU is lower than LAN MTU;
- The gateway knows effective path MTU and can adjust **SYN/SYN-ACK before the TCP session establishes**;
- Apps use TCP/HTTPS/gRPC without requiring jumbo packets beyond the limit;
- Underlay ICMP PMTUD is unreliable, requiring a *controlled workaround* while fixing the root cause;
- Both directions are evaluated separately and non-VPN traffic is unaffected.

### 10.4. MSS Clamping Does Not Fix All Traffic Types

| Traffic/scenario | Does MSS clamp help? | Why |
| --- | --- | --- |
| **New** IPv4/IPv6 TCP session via gateway | Possibly | SYN option sets receive MSS |
| **Existing** TCP session | Does not alter negotiated option | Needs new session or transport PMTUD |
| UDP apps/video/QUIC | **No** | No TCP SYN/MSS option |
| Large ICMP Echo | No | No TCP MSS |
| Outer IPsec ESP over WAN | Only indirectly for inner TCP | Outer IKE/ESP/UDP packetization differs |
| BGP/TCP inside tunnel | Possibly | Yet BGP/control-plane routes may have separate policies; check source |
| End-to-end TLS over TCP | Possibly at TCP layer | TLS encryption does not hide TCP SYN options |
| TCP already encrypted **inside another tunnel** before clamp | Likely no | Outer rule cannot see inner TCP SYN |
| TCP options/IPv6 extensions/GRE stacking | Needs recalculation | Static MSS clamp may still be too large |

### 10.5. Verify Clamping by Packet Capture, Not Just Reading the Rule

~~~bash
# Only in lab/authorized capture points; bound packet count
sudo tcpdump -ni eth0 -tttt -vv -c 30 \
  'tcp[tcpflags] & tcp-syn != 0 and host 10.30.2.40'
~~~

Read the **SYN MSS option** on the LAN before the gateway and after the clamping point (where inner TCP SYN is visible) to confirm whether MSS actually changed. Captures on encrypted ESP underlays **cannot inspect inner MSS**. Never apply low MTU + MSS clamp + VPN reset + firewall edit simultaneously and guess which rule fixed it.

### 10.6. Cost of Clamping MSS Too Low

A very low MSS increases packet counts, interrupt/crypto overhead, and throughput/PPS pressure, potentially raising CPU. Set values based on **measured effective PMTU + headroom** scoped to the exact tunnel, rather than “MSS 1200 site-wide” without verification. An unusually low PMTU may indicate a broken ISP/PPPoE/overlay requiring repair instead of permanent clamping.

## 11. Four-Point Capture: Inner and Outer Cannot Be Matched by Port Alone

### 11.1. Placing Points P1–P4

~~~mermaid
flowchart LR
    C["P1 Client LAN<br/>inner TCP/IP"] --> A["P2 VPN gateway A<br/>inner + outer egress"]
    A --> W["Underlay WAN / ISP<br/>PTB sources"]
    W --> B["P3 VPN gateway B<br/>outer ingress + decapsulate"]
    B --> S["P4 Server LAN<br/>inner TCP/IP"]
~~~

On cloud managed VPNs, you may **lack access to P2/P3 inside the gateway**. Substitute provider VPN tunnel metrics/flow logs, authorized cloud VM/subnet packet mirroring, and on-prem gateway captures. Do not assume `tcpdump` on a cloud VM sees outer IPsec packets handled by a managed VPN service.

### 11.2. Inner TCP and ICMP Capture

~~~bash
# Pick exact interface/netns; example eth0 on authorized client
sudo tcpdump -ni eth0 -tttt -vv -s 160 -c 150 \
  '(host 10.30.2.40 and tcp port 443) or icmp or icmp6'
~~~

Look for:

- SYN/SYN-ACK MSS, ACK progression, advertised window, SACK if present;
- TCP retransmissions, on-wire segment size, out-of-order, duplicate ACKs;
- IPv4 DF flag, total length, IPv4 MF/fragment offset;
- ICMPv4 Type 3 Code 4, ICMPv6 Type 2, quoted packet headers/MTU;
- TCP resets/FINs and direction they appear in;
- Local capture drops/snaplen, NIC offload/segmentation artifacts.

`tcpdump -i any` can record duplicates across `lo`/veth/overlays; a frame “longer than MTU” in a host capture can be a TSO/GSO artifact. To verify **wire packets**, check off-host captures, offload counters, and driver details; do not disable production offloads recklessly.

### 11.3. Outer Tunnel Capture

~~~bash
# On authorized gateway underlay interface, matching exact outer peer IPs
sudo tcpdump -ni wan0 -tttt -vv -s 160 -c 200 \
  '(host 198.51.100.10 and host 203.0.113.20) and (udp port 4500 or udp port 500 or ip proto 50 or icmp or icmp6)'
~~~

- UDP/500 is typically IKE negotiation, UDP/4500 for NAT-T; native ESP uses **IP protocol 50**, not TCP/UDP port 50.
- Outer IPv6 ESP needs an IP-family/extension-compatible filter; `ip proto 50` in the example BPF is primarily IPv4.
- Filtering on both peer IPs **misses PTB from intermediate routers** because the PTB source is the router, so run a **separate capture for ICMP to the local peer**.
- Never assume WAN interface `wan0` exists; replace with a verified interface.
- Outer UDP/4500 payloads are encrypted, hiding inner HTTP/TCP sequence numbers from normal pcaps.

### 11.4. Capturing ICMP PTB Without Over-Filtering Source Router

~~~bash
# On gateway WAN: ICMP messages usually come from intermediate router IPs
sudo tcpdump -ni wan0 -tttt -vv -s 200 -c 100 \
  'icmp or icmp6'
~~~

If ICMP Fragmentation Needed/PTB appears, inspect the **quoted inner/original outer headers**, MTU value, and alignment with test traffic timestamps. Spoofed/unrelated PTB can exist, so validate the flow before trusting PMTU cache updates. **Absence of PTB in a pcap** may mean routers did not emit it, ACLs blocked it, capture point/filter was wrong, or packets did not exceed PMTU — not automatic proof ICMP is blocked.

### 11.5. Correlating Pre- and Post-Encryption Packets

Inner client packets may look like:

~~~text
P1: 10.10.1.20:51324 -> 10.30.2.40:443  TCP seq X, size 1360
P2: 198.51.100.10:4500 -> 203.0.113.20:4500  ESP-in-UDP encrypted
P3: same outer peer flow arrives at VPN B (possibly NAT translated)
P4: 10.10.1.20:51324 -> 10.30.2.40:443  TCP seq X, size 1360
~~~

**From P1 to P4:** after decapsulation, the same inner flow usually preserves TCP sequence numbers to verify delivery, except across proxies/NAT intermediaries that open new TCP sessions. **At P2/P3:** encryption hides TCP seq; use timestamps, VPN SA SPI/ESP sequence (if visible), packet lengths, volume/counters, and SA metrics. If the path includes a TCP proxy, SACK, retries, or NAT/TCP termination, sequences will not match across the proxy.

### 11.6. Checking Reassembly and Fragment Policy

On routers/gateways, inspect specific counters:

- IP fragments received, fragmented datagrams, reassembly failures/timeouts;
- Drops due to non-initial fragments/ACLs/anti-spoof, state tracking;
- ESP replay/authentication failures, invalid packets, SA mismatches;
- UDP/4500 NAT-T state/timeouts/rebinding;
- Packet-too-big/DF-triggered drops, output errors, tunnel encapsulation errors;
- WAN interface MTU, tunnel effective MTU, and NIC drops;
- Crypto CPU/accelerator queues, BPS/PPS, packet buffer exhaustion.

Counter names vary by device/vendor and are **cumulative**, requiring **windowed deltas**. ESP replay errors/ICV failures must not be automatically blamed on MTU; they can stem from SA/crypto/NAT/reordering and need separate investigation.

## 12. Site-to-Site VPN, Remote-Access, and Hybrid Cloud Models

### 12.1. Site-to-Site Policy-Based vs. Route-Based

**Policy-based VPNs** use traffic selectors/local-remote CIDRs to decide encrypted flows; **route-based VPNs** usually use tunnel interfaces/VTIs and routing/BGP to remote networks. Both incur IPsec encapsulation overhead and underlay PMTU limits, yet:

- A gateway probe using a source IP outside selectors may **bypass the tunnel**;
- Outbound to server may take VPN A while return takes VPN B with a different MTU;
- BGP failover/ECMP may pick a new tunnel after TCP sessions established;
- A displayed VTI interface MTU does not by itself declare the real underlay PMTU;
- GRE/BGP/MPLS/SD-WAN overlays can stack additional overhead.

Before running DF pings or adjusting MSS, record the **selected source IP/interface, destination prefix, effective route, tunnel/SA, and peer** for the flow.

### 12.2. Remote Access: Split-Tunnel and Full-Tunnel

Remote VPN clients may use Wi-Fi/Ethernet/4G/IPv6, CGNAT, captive portals, split DNS resolvers, and policy routing:

- **Split-tunnel:** only corporate CIDRs use VPN; Internet SaaS goes direct;
- **Full-tunnel:** Internet traffic may hairpin through the corporate gateway and NAT out;
- **Per-app VPN:** only specific applications or sockets enter the tunnel;
- **Always-on VPN:** network switching/rekeying can change outer routes/PMTU while apps hold TCP sockets.

`ping -M do` to Google/Public DNS does not necessarily measure the **corporate VPN path**. To reproduce, test the **real target** and verify source/routing. A laptop with direct IPv6 and IPv4 VPN can also send tests for the two IP families over different paths.

### 12.3. Hybrid Cloud: IPsec VPN to a Cloud Gateway

~~~mermaid
flowchart LR
    A["On-prem app / LAN"] --> G["On-prem VPN peer"]
    G --> I["ISP public underlay"]
    I --> C["Cloud VPN gateway<br/>managed service"]
    C --> R["VPC/VNet virtual routing"]
    R --> V["VM/Pod/private service"]
~~~

Cloud managed VPNs may impose **effective MTU/tunnel interface constraints**, MSS clamp limits, or per-flow/throughput caps differing from on-prem gear. Do not assume shell access for captures on the cloud gateway; rely on provider tunnel status/logs, VM-side captures, cloud flow logs, and on-prem gateway counters. Cloud routing/BGP can also switch next hops independently of PMTUD.

### 12.4. NAT-T, UDP 4500, and Underlay Changes

NAT-T allows ESP through NAT devices via UDP encapsulation. A remote client switching from Wi-Fi to LTE can change its NAT public source IP:port, causing the VPN peer to re-establish session/SA; underlay PMTU and UDP filtering can shift too. If errors occur **precisely upon network switches** rather than at a packet-size threshold, check NAT mapping/rekey/DPD/keepalives and SA logs rather than assuming MTU.

### 12.5. Overlapping Private CIDRs and Asymmetric Routing

Two sites reusing `10.0.0.0/8` or overlapping subnets may require inside-tunnel NAT or route translation; return packets can route to the wrong site, showing one-way SYN success while data streams fail. Verify **original and translated inner addresses, traffic selectors, route tables, anti-spoofing, and firewall state** before assuming fragmentation.

## 13. HTTPS, TLS, HTTP/2, and gRPC with Large Payloads

### 13.1. TCP Connect OK Does Not Prove Large Transfer OK

TCP SYN and SYN-ACK are small and usually pass low-MTU paths cleanly. TLS handshakes carry longer certificate chains, ALPN, and client-auth messages; depending on TCP segmentation, even TLS handshakes can hit an MTU black hole. A small HTTP 200 response does not prove large uploads/downloads work; measure **the exact request size and data direction**.

### 13.2. Measuring Curl Timings Without Mis-Adding

~~~bash
# Authorized lab URL, containing no tokens
curl -sS --connect-timeout 3 --max-time 20 -o /dev/null \
  -w 'ip=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://internal.example.test/healthz'
~~~

`time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are usually **cumulative timestamps from transfer start**, not independent durations to add together. With HTTP/2 connection reuse and proxies, some fields can be zero or mean something different. Read `remote_ip` carefully: with an HTTP proxy, the remote TCP peer is the proxy.

### 13.3. Safe, Controlled Large-Transfer Tests

Use a **team-owned read-only test target** at authorized sizes; never pull huge files from third-party services. Compare:

~~~text
Test A: GET /healthz (1 KiB), same DNS/IP/Host/SNI, HTTP 200
Test B: GET /test-object (64 KiB), same path, repeat 5 times
Test C: GET /test-object (4 MiB), same path, repeat 5 times
Test D: reverse-direction controlled upload with allowed endpoint
Record: bytes transferred, duration, HTTP code, TCP retransmissions,
        inner packet sizes, tunnel counters, PTB observations
~~~

**Large request bodies** and **large response bodies** test opposite directions; proxies can buffer/chunk/rate-limit and alter packetization. HTTP `413 Payload Too Large` is a policy-level response, not an MTU drop signal for that request.

### 13.4. HTTP/2/gRPC and Long-Lived Streams

gRPC and HTTP/2 multiplex streams over one TCP connection: large streams can hit deadlines due to TCP drops, or due to **HTTP/2 flow control, stream windows, backend queues, proxy retries, or server deadlines**. A failed 1472-byte `ping` does not prove gRPC hit an MTU limit if TCP uses a smaller MSS. Correlate:

- Client deadlines, retries, and request/trace IDs;
- TCP `ss -ti` pmtu/mss/retrans/RTO;
- Proxy upstream connect/TTFB/stalls;
- VPN reassembly/DF/PTB counters;
- Backend CPU/DB waits, HTTP/2 flow-control metrics.

### 13.5. TLS Certificate and Auth Failures Differ from PMTU

If TLS explicitly returns `certificate verify failed`, `unknown ca`, expired cert, SNI mismatch, or mTLS principal denied, that is TLS/trust evidence; **do not disable verification via `curl -k`** and do not adjust MSS merely because the failure happens after TCP connect. However, a TLS handshake *timeout* on a large flight can be MTU, requiring capture to separate from a TLS alert/reject.

## 14. UDP, QUIC, and Large Streaming: MSS Clamping Does Not Apply

### 14.1. UDP Datagrams Can Exceed Effective MTU

A UDP app can emit datagrams whose inner IP packet exceeds the tunnel's effective MTU. If IPv4 DF=0, IP fragmentation may happen; if routers drop fragments or receivers fail reassembly, the whole datagram is lost. With IPv6, senders/packetizers must choose valid sizes and respond to PTB. **UDP has no TCP MSS**, so MSS clamping cannot help.

### 14.2. QUIC Datagrams and PLPMTUD

QUIC typically handles loss recovery and PMTU probing at the UDP packetization layer; HTTP/3/QUIC also has different encryption/transport mechanics than HTTP/2/TCP. If QUIC fails while HTTPS/TCP works, check:

- Network ACL/NAT/UDP idle timeouts;
- QUIC version/handshake and ALPN;
- Path MTU/Packet Too Big, padded/probe packets;
- NAT rebinding and connection migration;
- Proxy/VPN tunnel UDP support policy;
- HTTP/2 fallback as a sign of a different path, not a DNS fix.

Do not assume **QUIC UDP/443** shares the same source/proxy/NAT state as TCP/443. If an app uses a UDP VPN underlay and inner QUIC UDP, there are **two UDP layers** with separate overhead and fragmentation behavior.

### 14.3. DNS, Syslog, and Other UDP Protocols

Large UDP DNS responses may set the TC bit and fall back to TCP/53 per resolver, or apps use EDNS0 sizing; do not assume all DNS failures are MTU. UDP syslog/video/custom protocols may or may not segment at the app layer. When a UDP datagram fails, inspect size, fragmentation, reassembly counters, and app acknowledgement/timeout semantics.

## 15. Handling ICMP PTB Through Firewalls and VPNs

### 15.1. Allow Exact Control Messages, Never Open Everything

IPv4 PMTUD needs ICMP Type 3 Code 4; IPv6 needs ICMPv6 Type 2. Many stateful firewalls must permit ICMP errors **related to established flows** back to the source/tunnel peer; NAT may need to inspect quoted original headers and mappings. Blocking all ICMP creates PMTUD black holes even when TCP/443 is permitted.

**Do not add an “allow all ICMP from Internet” rule** as a default debug step; design least privilege by zone, interface, validated ICMP error association, source/destination, and anti-spoofing. On some appliances, tunnel MTU is managed automatically and ICMP is not the sole verification signal.

### 15.2. Two PTB Feedback Paths

~~~text
Inner path too big:
Client -> inner router -> PTB returned to client

Outer underlay path too big:
Gateway A -> ISP router -> PTB returned to Gateway A outer IP
                                      |
                                      v
                  Gateway adapts outer PMTU / reflects inner limit
~~~

If the gateway does not reflect outer PTB to the inner path, **inner clients can keep sending packets creating oversized outer frames**. If PTB reaches the gateway yet gets dropped by a local firewall, cloud policy disallowing ICMP, or wrong NAT routing, fix the exact hop.

### 15.3. Do Not Infer from One Zero Counter

A gateway reporting `ICMP Frag Needed sent=0` does not rule out outer PMTU issues if the ISP must emit PTB, the gateway does not log it, counters reset, or capture filters missed it. Check **DF drops, PTB received, fragment/reassembly counters, effective tunnel MTU, TCP retransmissions, and actual packet lengths** concurrently; know vendor counter semantics and time windows.

## 16. Decision Diagram: Finding the First Failing Packet Boundary

~~~mermaid
flowchart TD
    A["Large transfer over VPN stalls"] --> B["Source, destination, route, SA, direction, protocol"]
    B --> C{"Small packet and TCP/HTTP baseline OK?"}
    C -->|No| D["DNS, route/selector, SA, firewall, listener"]
    C -->|Yes| E{"Packet-size threshold is repeatable?"}
    E -->|No| F["Congestion, crypto CPU, queue, backend"]
    E -->|Yes| G["Inner MTU, outer overhead, MSS, DF/PTB tests"]
    G --> H{"PTB/Fragmentation Needed for actual flow?"}
    H -->|Yes| I["Did endpoint receive and act on PTB?"]
    H -->|No or unknown| J["Underlay capture, ACL/filter coverage, gateway counters"]
    I --> K["Measure outer size and drop/reassembly point"]
    J --> K
    D --> L["Competing hypotheses and falsifying tests"]
    F --> L
    K --> L
    L --> M["Approved targeted change, canary, rollback, retest"]
~~~

Do not interpret “no ICMP seen” as proof **no ICMP existed** when capture/logging coverage is incomplete. In IPsec, outer PMTU issues can sit at an ISP/router before the tunnel peer, while inner errors can sit on LAN/cloud routes after decapsulation.

### 16.1. Order of Checks in a Real Incident

1. **DNS/IP/route:** did the app pick the right FQDN, IP family, source IP, VPN route, and traffic selector?
2. **VPN state:** SA/tunnel alive, rekeys, BGP route, peer/tunnel ID matching the flow?
3. **Small L4:** did TCP SYN/SYN-ACK, UDP handshake, and small app probe succeed?
4. **Size boundary:** is there a repeatable packet/data-direction threshold?
5. **Inner/outer:** actual IP MTU, advertised MSS, encapsulation overhead, outer WAN PMTU?
6. **Feedback:** did ICMP Type 3 Code 4 / ICMPv6 Type 2 reach sender/tunnel endpoint?
7. **Loss location:** source/peer WAN packets and fragment/reassembly/drop counters?
8. **Application:** do HTTP 413/429/503, TLS errors, proxy queues, or crypto CPU explain it better?
9. **Post-verification:** change one narrow-scoped variable and re-measure large transfers as before.

### 16.2. Stop Conditions

If the app lacks a route to the remote subnet or IPsec traffic selectors omit the flow, **do not jump to MTU**. If an HTTP proxy explicitly returns 413 Payload Too Large, **do not alter MSS**. Only when size thresholds and PTB/drop evidence are clear, pivot to PMTUD/inner MTU and fix only the exact hop.

## 17. Quick Diagnostic Table

| Signal | Hypothesis | Specific check |
| --- | --- | --- |
| Local `ping -M do` returns `message too long` | Local interface/PMTU cache | `ip route get`, tunnel interface MTU, did any packet leave host? |
| Large DF ping times out, small OK | PMTU black hole **or** ICMP filter | TCP retrans/packet sizes, gateway PTB/captures |
| ICMPv4 Type 3 Code 4 reports smaller MTU | IPv4 PMTUD feedback | Quoted packet/flow, gateway adaptation |
| ICMPv6 Type 2 denied | IPv6 PMTUD black hole | IPv6 firewall policy, sender PMTU update |
| First fragment arrives, trailing fragment lost | Outer/inner fragment filtering | IPv4 MF/offset, ACL, reassembly counters |
| TCP MSS 1460 inside 1400-MTU tunnel | TCP packets may be oversized | Both-direction SYNs, actual TCP segments |
| MSS clamp works yet UDP fails | TCP-only workaround | UDP datagram sizes and MTU per tunnel |
| Only B→A download stalls | Reverse-direction MTU/policy | B→A MSS, outer PTB, gateway B counters |
| ESP replay/ICV errors rise | SA/auth/reordering, not automatically MTU | Peer SA logs, crypto errors, and fragments |
| Large transfer stalls at high crypto CPU | Throughput/PPS/queue, not pure PMTU | Gateway CPU, queues, no fixed size threshold |
| TCP connects yet TLS cert verify fails | TLS trust/SNI | TLS error/certificate chain, not MSS |
| HTTP 413 from proxy | App/proxy size limit | HTTP status, proxy access log, body policy |
| Fails only on 4G mobile | Underlay PMTU/CGNAT/NAT-T policy | Same VPN peer, source context, and outer capture |
| Only after BGP failover | Asymmetric tunnel/route/PMTU | Before/after route/tunnel ID, per-direction tests |
| Host capture sees 64 KB TCP packet on 1500-MTU NIC | GSO/TSO offload artifact | Wire capture, NIC offload counters |

## 18. Ten Controlled Diagnostic Cases

### Case A — IPsec NAT-T: Large HTTPS Download Stalls While Health Is OK

**Symptom:** Site-to-site VPN is up, HTTP `/healthz` returns 200, downloading a 100 MB report times out; small uploads work.

**Evidence:** TCP from server to client retransmits on large segments; outer B→A path has a 1440-byte bottleneck PMTU, and ESP+NAT-T overhead pushes 1500-byte inner packets over underlay limits. Router emits ICMP Fragmentation Needed, yet policy blocks PTB back to gateway B. Gateway counters show DF drops concurrently.

**Conclusion:** Likely **outer B→A PMTUD black hole**, with no basis to edit DNS. Fix least-privilege ICMP policy and effective tunnel MTU; if TCP MSS clamping is also approved, inspect SYN/MSS both ways and re-test transfer.

### Case B — WireGuard Remote Access Over 4G Has Lower PMTU Than Ethernet

**Symptom:** User on WireGuard works fine on office Ethernet, yet long uploads stall over LTE.

**Evidence:** Single-layer outer IPv4 data overhead is ~60 B; LTE/CGNAT underlay PMTU is smaller than Ethernet's. Current inner MTU is high, large UDP-encapsulated packets fail to reach the peer, PTB is unused; small HTTP/2 stays OK.

**Conclusion:** Measure **LTE outer PMTU**, then pick a canary VPN interface MTU with headroom and re-test from the mobile network. Also rule out UDP NAT timeouts/radio loss; do not alter Ethernet MTU machine-wide.

### Case C — Large DF Ping Fails While Large TCP Download Is Healthy

**Symptom:** `ping -M do -s 1472` times out; support concludes tunnel MTU is broken.

**Evidence:** TCP session uses MSS 1300 and transfers 1 GB smoothly with no rise in retransmissions; firewall drops large Echo Requests or target ignores them. No correlated VPN PTB/fragment drops.

**Conclusion:** **No evidence MTU is breaking the application.** ICMP Ping may face separate policies; do not lower MSS solely because ping failed.

### Case D — GRE-over-IPsec Adds Overhead After Rollout

**Symptom:** Before rollout, GRE over WAN worked; after adding IPsec/NAT-T, large replication stalls.

**Evidence:** Inner MTU was left unchanged even though new outer headers add GRE + ESP + UDP/IP + padding; WAN DF drops rise, matching gateway PTB counters and outer packet lengths.

**Conclusion:** Sum **all encapsulation layers**, verify actual path effective MTU, and allow valid PTB. MSS clamping shrinks TCP packets yet UDP needs separate packetization; never subtract only GRE's 24 B and ignore ESP.

### Case E — Inner IPv6 PMTUD Fails While Outer IPv4 Tunnel Is Healthy

**Symptom:** IPv4 API works over VPN; an IPv6 gRPC endpoint stalls on large streams.

**Evidence:** Outer IPv4 ESP is healthy, yet an IPv6 router after decapsulation emits ICMPv6 Packet Too Big Type 2 that gets blocked by an inner firewall. Sender keeps sending oversized packets; IPv4/TCP never traverses that IPv6 hop.

**Conclusion:** **Inner IPv6 PTB path** fault. Fix valid allow policy and confirm sender shrinks packets; do not disable IPv6 or edit all IPv4 IPsec MSS.

### Case F — TCP MSS Clamp Placed in the Wrong Direction

**Symptom:** After clamping, A→B upload recovers yet B→A download still retransmits.

**Evidence:** Gateway modifies advertised MSS only in **SYN-ACK from B**, capping A→B sends; MSS inside **SYN from A** stays 1460, so B sends large segments to A. Pre/post-clamp SYN/SYN-ACK captures prove it.

**Conclusion:** **Wrong MSS clamping direction.** Apply the rule on the right handshake direction under approval and test new sessions; do not expect it to fix open connections or UDP.

### Case G — Outer IPv4 Fragments Blocked by Firewall

**Symptom:** Low-MSS TCP is fine, yet large UDP video datagrams drop across VPN.

**Evidence:** Outer IPv4 fragments on WAN; the first fragment carrying UDP/4500 reaches the peer, while non-initial fragments lacking L4 headers are dropped by ACL/fragment policy. Peer reassembly failures rise in the same window.

**Conclusion:** **Fragment policy/PMTU/UDP packetization** issue. MSS clamp does not fix UDP. Do not permit all fragments across the Internet blindly; apply size bounds or rules scoped to exact peering/SA.

### Case H — Crypto CPU Bottleneck Masquerading as MTU Issue

**Symptom:** VPN backups slow down during peak hours while small pings usually look good.

**Evidence:** Under high load, even 1000–1200 B packets drop, gateway crypto CPU/accelerator queues saturate, and there is no consistent size threshold; low-load PMTUD/ICMP feedback still works.

**Conclusion:** **Throughput/PPS/crypto capacity**, where lowering MTU can raise packet counts and worsen load. Measure gateway CPU/PPS/BPS, queueing, and capacity, adjusting resources with approval.

### Case I — Hybrid Cloud BGP Failover Shifts to Lower-MTU Tunnel

**Symptom:** On-prem uploads to cloud VM work, while cloud→on-prem downloads fail after BGP failover.

**Evidence:** B→A return route shifted to tunnel 2 with lower underlay PMTU/selector/policy; cloud VM TCP retransmits only on the return flow. Pings from gateway management IP still use tunnel 1 because of different source routing.

**Conclusion:** Measure **exact per-flow route/tunnel ID and unidirectional B→A**, plus PTB/quotas/policies on tunnel 2. Never use gateway management ping to certify the application path.

### Case J — HTTP 413 Mistaken for Fragmentation Fault

**Symptom:** 1 MB POST succeeds, 50 MB POST is rejected; staff plan to tune VPN MSS.

**Evidence:** Client receives HTTP 413 Payload Too Large, proxy logs show a 10 MB request-body limit, and TCP retrans/ESP drops are normal.

**Conclusion:** **Application/proxy policy**, not a packet-size MTU drop. Raising body limits requires contract/security approval, not network tuning.

### 18.1. Two Faults Can Coexist

A VPN path can suffer both a PMTUD black hole on oversized outer packets and high crypto CPU under multi-flow load. Break observations down by **source/dest, direction, tunnel, packet size, request ID, and time window**. A passing canary MSS for one TCP flow does not prove all apps/UDP/routes are fixed.

## 19. Ten Practice Exercises and Worked Solutions

### Exercise 1 — Computing Inner MTU and TCP MSS for WireGuard

**Prompt:** Underlay IPv4 PMTU is 1480 B. Single-layer WireGuard UDP data over outer IPv4 adds 60 B overhead; inner traffic is IPv4/TCP without options. Calculate inner MTU and max MSS per model.

**Solution:**

$$
MTU_{\mathrm{inner}}=1480-60=1420\ {\rm B}
$$

$$
MSS_{\mathrm{inner\ IPv4/TCP}}=1420-20-20=1380\ {\rm B}
$$

These are **theoretical numbers for the measured path**; deployment requires verifying outer encapsulation, variable PMTU, and headroom. Do not apply 1380 by default to all ESP VPNs or when outer transport is IPv6.

### Exercise 2 — Converting Linux/Windows Ping Payload to IP Packet Size

**Prompt:** Linux `ping -4 -M do -s 1402` and Windows `ping.exe -4 -f -l 1402`. Assume 20 B IPv4 header and 8 B ICMP header. How long is the IPv4 packet?

**Answer:** $1402+20+8=1430$ B. Flags `-s` on Linux/`-l` on Windows here set **ICMP data** length, not MTU. If replies fail, check local `message too long`, peer Echo policy, and PTB/captures; do not declare path PMTU=1429 from a single timeout.

### Exercise 3 — Separating Outer IPv6 and Inner IPv6

**Prompt:** Underlay PMTU 1500 B, WireGuard data outer IPv6 overhead 80 B, inner IPv6/TCP typically 40 B IPv6 header and 20 B TCP header. Compute inner MTU and TCP MSS.

**Solution:** $1500-80=1420$ B inner MTU; $1420-40-20=1360$ B MSS. If outer IPv4 (60 B overhead) carries inner IPv6, inner MTU becomes 1440 and MSS 1380 B. **Outer and inner families are two independent variables.**

### Exercise 4 — Computing IPv4 Fragment Sizes

**Prompt:** Total IPv4 packet 1500 B, 20 B header, DF=0, crossing a 1400 B MTU link, no IPv4 options. How many fragments if the router splits maximally and validly?

**Solution:** Original payload $1500-20=1480$ B. Non-final fragments must carry a payload multiple of 8: $\lfloor(1400-20)/8\rfloor\times8=1376$ B. Fragment 1 is $1376+20=1396$ B, MF=1; fragment 2 payload is $1480-1376=104$ B, total $104+20=124$ B, MF=0. **Two fragments**, both required for reassembly; losing fragment 2 drops the whole datagram. Example omits IP options.

### Exercise 5 — Avoiding Wrong IPsec NAT-T Overhead Assumptions

**Prompt:** Underlay PMTU 1460 B, one sampled ESP NAT-T packet measures ~70 B overhead. Inner IPv4/TCP without options. Compute preliminary target sizes.

**Answer:** Inner packet $\leq1460-70=1390$ B, preliminary MSS $\leq1390-40=1350$ B. **70 B is a sample hypothetical measurement** that varies with padding/transform, outer IP family, and tunnel stacking. Verify real SAs/gateways/captures and headroom rather than rigidly clamping all IPsec flows.

### Exercise 6 — Stating Exact MSS Clamp Direction

~~~text
Client A -> Server B: SYN advertised MSS 1460
Server B -> Client A: SYN-ACK advertised MSS 1320
A uploads to B: OK
B downloads to A: stalls when packets are large
~~~

**Question:** Which option dictates the maximum payload B can send to A?

**Answer:** The MSS advertised in **A's SYN** limits TCP payloads B sends to A. B's 1320 MSS in SYN-ACK limits A sending to B. If path B→A has a small inner MTU, verify/adjust A-advertised MSS in the right direction with approval. Already established TCP sessions do not renegotiate MSS from rule edits.

### Exercise 7 — Why PTB Does Not Reach the Application

~~~text
WAN gateway A sends ESP-in-UDP outer packet 1490 B
ISP outgoing link MTU 1430 B
Router emits ICMP IPv4 Type 3 Code 4 to public outer source
Client inner IP 10.10.1.20 never sees this ICMP
~~~

**Answer:** PTB responds to the **outer packet** and goes to the **public source/tunnel endpoint**, not straight to the inner client. The gateway must receive it, adjust outer packetization/inner MTU, or reflect the limit; inspect WAN ACL/NAT/PTB and tunnel interface rather than expecting clients to see raw ISP ICMPv4 before calling PMTUD functional.

### Exercise 8 — Distinguishing Size Black Hole from Crypto Overload

**Scenario A:** Low load; packets <= 1360 B OK, packets > 1400 B consistently drop, WAN PTB filtered; heavy TCP retransmissions.

**Scenario B:** Both 1000 B and 1400 B packets drop at 95% crypto CPU; low load works cleanly.

**Answer:** A supports a **PMTU threshold/black hole**, needing outer MTU/PTB evidence. B supports **gateway throughput/CPU/queue**, where lowering MTU increases PPS and worsens load. Never classify both identically just because large files fail.

### Exercise 9 — Picking the Right Capture Layer

**Prompt:** Inner TCP flow `10.10.1.20:53000→10.30.2.40:443`, outer VPN flow `198.51.100.10:4500→203.0.113.20:4500`; engineer filters `tcp port 443` on the WAN physical NIC and sees zero packets.

**Answer:** WAN sees only **encrypted ESP-in-UDP outer** traffic; inner TCP port 443 is hidden. Capture outer UDP/4500 and ICMP PTB on WAN, and inner TCP/443 on LAN/VM. Correlate timestamps, tunnel SPI/seq/counters, and inner TCP retransmissions instead of claiming “no VPN traffic” from a wrong-layer filter.

### Exercise 10 — Designing a Non-Disruptive Enterprise Test

A site-to-site IPsec VPN connects on-prem to cloud. Health API HTTP 200, 50 MB report download times out, two tunnels exist with BGP failover, and a user wants to drop MTU on all interfaces right away.

**14-step solution:**

1. Record incident time, source IP/namespace, URL, actual server IP/port, and HTTP direction.
2. Verify DNS/Host/TLS status and app proxy path.
3. Read routing/traffic selectors/BGP tables and **actual selected tunnel** for A→B and B→A.
4. Collect gateway IKE/SA status, rekey events, crypto CPU, and interface counters.
5. Record actual inner/outer MTUs and encapsulation layers (ESP/NAT-T/GRE, IPv4/6).
6. Read TCP SYN/MSS both ways and `ss -ti` retrans/RTO on the exact socket.
7. Reproduce small and medium GETs against the same endpoint/source/time.
8. Run authorized stepping DF/PMTUD probes, recording both timeouts and explicit PTB.
9. Capture inner TCP at source and server with bounded snaplen/count.
10. If permitted, capture outer ESP/UDP and ICMP on both tunnel peers.
11. Compare gateway PTB/DF/fragment/reassembly counter deltas in the window.
12. Form H1 (MTU black hole) and H2 (backend/crypto queue) with falsifying checks.
13. Propose a scoped canary MTU/MSS/ICMP rule **only after** approval/rollback; never change site-wide.
14. Re-measure download, upload, 10+ transfer samples, TCP retrans, proxy/app latency, and other UDP traffic.

**Fails** if one merely writes “ping it, clear SA, disable firewall, set MTU 1300 on all VPNs”.

## 20. Supplementary Tools and Observation Limits on Windows/Hybrid Cloud

### 20.1. Windows Commands for Interface MTU, Route, and TCP

~~~powershell
# Read-only commands, run on exact failing VPN host/source
Get-NetIPInterface |
  Select-Object InterfaceAlias, InterfaceIndex, AddressFamily, NlMtu, InterfaceMetric, ConnectionState

Get-NetRoute -AddressFamily IPv4 |
  Select-Object InterfaceIndex, DestinationPrefix, NextHop, RouteMetric

Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess

Test-NetConnection -ComputerName internal.example.test -Port 443 -InformationLevel Detailed
~~~

`Test-NetConnection -Port` proves TCP connect in the test context, **not large-data PMTU/TLS/HTTP**. For built-in Windows tracing, check version/capability/permissions before collecting ETW: e.g., `netsh trace show scenarios` and `pktmon help` are discovery commands; starting a capture generates ETL/pcap files that can hold sensitive data and require admin rights, needing approval, time/size limits, and stopping trace after reproduction.

### 20.2. Linux Commands for Tunnel/Link, SA, and Route

~~~bash
# Read-only interface/link/route per exact host/netns
ip -d link show
ip -4 route get 10.30.2.40
ip -6 route show
ss -tni dst 10.30.2.40

# If administering Linux IPsec XFRM and authorized: read-only
sudo ip xfrm state list
sudo ip xfrm policy list
~~~

`ip xfrm state` can display peer addresses, SPIs, algorithms, and keys/security metadata depending on OS/privilege; **never copy raw output into public tickets**. With strongSwan/Libreswan or vendor gateways, check SA state and counters via their tools; do not assume a Linux server having no XFRM SA means the whole site has no IPsec if the tunnel terminates on an appliance/cloud gateway.

### 20.3. Cloud Managed VPNs Lack `tcpdump` Inside the Gateway

On cloud-provider managed VPNs, data comes from tunnel status, route/BGP events, byte/packet/error counters, provider logs, and cloud VM captures. **Do not assume VM packet mirroring shows outer ESP**: when encryption terminates in the managed service, VMs normally see inner traffic only. Pair on-prem WAN captures with cloud-side VM app/transport evidence and tunnel metrics in the same UTC window.

### 20.4. Docker/Kubernetes Pods Over Hybrid VPN

A Pod/VM may have an inner overlay MTU (CNI VXLAN/Geneve), node SNAT/routing, and site-to-site IPsec at the next hop. A 1500-byte Pod overlay IP packet may stack **overlay UDP + cloud VPN ESP/NAT-T**, exceeding the underlay. Do not default to lowering Pod MTU if cloud CNI already manages packetization. Pick Pod `veth`, node underlay, and on-prem gateway points with the CNI/platform owner, noting **inner/outer at each layer**. Passing Kubernetes Service ClusterIP health still does not prove large cross-VPN data paths.

## 21. Troubleshooting Workflow Within a Controlled Window

### Phase 1 — Preserve Evidence Before Changes

Record exact error, business impact, request direction, source/target IP, route/tunnel, BGP/SA state, MTU/MSS, counters, CPU, and **UTC/timezone timestamps**. For remote-access clients, note Wi-Fi/4G, VPN adapter, and public underlay route; for site-to-site, note tunnel peer/selector/VTI.

### Phase 2 — Find the Packet Size Threshold

Select an authorized test server/endpoint, test small ICMP and large DF, stepping through several sizes; avoid unbounded floods. Concurrently measure large TCP transfers and retransmissions to rule out separate ICMP blocking. For IPv6, test ICMPv6 PTB separately. **Do not assert MTU from a single timeout.**

### Phase 3 — Compare Directions and Boundaries

Place P1 source inner, P2 source gateway WAN, P3 peer WAN, and P4 destination inner (substituting provider metrics for managed services). Compare packet lengths, PTB, fragments, TCP ACKs/retrans, and gateway counters; verify missing points and coverage. When L7 proxies open new connections, correlate by request ID rather than matching TCP sequences across the proxy.

### Phase 4 — Separate Congestion, Crypto, PMTU, and Application

Consistent MTU size thresholds/DF PTB/drops differ from crypto CPU saturation (failing at all sizes under heavy load). HTTP 413/429/503 differ from silent timeouts; TLS certificate verify failures differ from PTB. Check routes and app error strings first. Pinpoint the **last hop confirmed receiving the flow** and **first hop with failure evidence**.

### Phase 5 — Minimal Remediation, Then Retest Both Directions

With approval, pick one targeted change: PTB allowance, effective tunnel MTU, scoped TCP MSS clamp, UDP app datagram sizing, overlay reconfiguration, or gateway capacity/policy. Run with canary and rollback; re-measure with the same source/route/protocol/Host/SNI, file size, and load. If the change causes an SA restart/reconnect, record it as a **confounding variable** limiting causal certainty.

## 22. Changing MTU, MSS, ICMP, and Fragmentation: Evidence-Driven Choices

### 22.1. Remediation Decision Matrix

| Verified evidence | Priority option to evaluate | Risks and conditions |
| --- | --- | --- |
| Inner effective MTU exceeds underlay PMTU minus VPN overhead | Adjust **tunnel interface MTU** or packetization at exact point | Affects multiple flows, throughput/PPS, IPv6 minimum, and rollback |
| TCP SYN advertises MSS too high for inner path | **Scoped TCP MSS clamping** by direction and tunnel | New TCP sessions only, does not fix UDP; account for IPv4/IPv6 |
| Valid ICMP PTB blocked by firewall | Allow **related ICMP Frag Needed / Packet Too Big** on exact trust boundary | Never open all ICMP; enforce anti-spoof, quoted-flow validation |
| UDP app datagrams oversized | Lower UDP datagram payload or use app-layer segmentation/PLPMTUD | App impact, throughput, loss/reordering |
| Outer fragments dropped by ACL/NAT | Avoid outer fragmentation via valid MTU, or fix exact fragment policy | Never open arbitrary fragments to entire Internet |
| GRE+ESP+overlay stack adds overhead | Tune **full-stack** effective MTU, not just one tunnel | Align both directions, overlay/underlay, PMTU |
| Gateway crypto CPU/PPS saturated | Capacity, crypto offload, queueing/shaping, traffic distribution | Lower MTU can raise PPS |
| SA rekey/DPD/NAT-T idle state fault | Investigate timers/peers/SA compatibility | MTU/MSS clamping does not fix rekeys |
| HTTP proxy 413/429/503 | HTTP/backend policy/capacity, application | Do not alter VPN just for large bodies |
| Inner IPv6 PMTUD blocked | ICMPv6 PTB allowance and route verification | Never disable all IPv6/ND |
| Asymmetric tunnel routing/PMTU | Route/BGP/SD-WAN path + per-direction MTU | Avoid unplanned failover/downtime |

**MSS clamping can be a mitigation, not automatic proof of root cause.** A new MSS rule affects only new TCP sessions; it can mask blocked PTB while UDP keeps failing. Maintain a plan to fix PMTUD/underlay properly.

### 22.2. Do Not Perform These as First Checks

~~~text
Do not perform without approved change and evidence preservation:
- Set MTU=1200 on all corporate interfaces
- Disable all firewalls/ICMP filtering
- Ignore IPv6 PMTUD or disable IPv6 enterprise-wide
- Clear/restart all IPsec SAs or VPN tunnels
- Flush conntrack/state tables
- Restart all SD-WAN/VPN gateways during production
- Disable encryption, authentication or replay protection
- Turn off NIC offloading globally to “fix oversized pcap packets”
- Force packet fragmentation without examining middlebox policies
- Run unlimited ping floods or transfer huge datasets to SaaS
~~~

These actions alter routes, SAs, PMTU caches, TCP sessions, and firewall state at once, making “it started working after reset” **incapable of proving the cause**.

### 22.3. Specific Change Conditions and Rollback

Before every remediation, document:

- Owners of tunnel, WAN, firewall, and application; security approver;
- Affected source/destination/traffic selectors/VPN peer and **transmission direction**;
- Current effective inner/outer MTU and MSS; extra overhead from GRE/VXLAN/ESP/NAT-T;
- Whether IPv6/UDP/QUIC/gRPC/voice traffic traverses it;
- Whether IPsec SA reconnect risks BGP flaps/HA failover/connection drops;
- Before/after metrics: packet-size threshold, retransmissions, PTB, fragments/reassembly, file transfer goodput, HTTP errors/latency, CPU/PPS;
- Canary scope and abort/rollback triggers;
- Impact on other services sharing the VPN gateway with different MTUs/protocols.

A good change does not need to “turn the whole network green” at once; it verifies **one hypothesis** with repeatable checks.

### 22.4. Measuring Before and After Under Identical Conditions

~~~text
BEFORE:
  UTC time window / local offset:
  source IP/interface, destination IP and TCP/UDP port:
  route/SA/tunnel ID, underlay outer peer and ISP:
  inner/outer IP families and MTUs, gateway overhead:
  TCP SYN MSS both directions:
  accepted DF ICMP sizes and exact error strings:
  packet captures PTB/fragment/reassembly/retrans:
  HTTPS/gRPC object sizes, status, p50/p95/p99/throughput:

CHANGE:
  owner, approval, exact object/rule/value:
  expected impact and rollback path:
  incidental SA restart/route change, if any:

AFTER:
  same source/tunnel/destination/protocol/load:
  new TCP sessions and both directions:
  large TCP upload/download, UDP app test:
  PTB, drop/reassembly, packet sizes, retrans:
  gateway crypto CPU, PPS/BPS, app success:
  unexpected changes to other applications:
~~~

If the CDN/server target, ISP route, or BGP tunnel changed between the two windows, record it as a **confounding variable**; do not claim lowering MSS caused the improvement if traffic actually shifted to a different WAN path.

## 23. Twenty-Five Common Misconceptions in VPN MTU Investigations

| Misconception | What must actually be checked |
| --- | --- |
| “Small ping succeeds means VPN data path is fine.” | Check exact packet size, app protocol, and direction |
| “One large ping timeout proves MTU equals threshold minus 1.” | ICMP filtering/rate-limit/local PMTU and captures |
| “`ping -s 1400` is a 1400 B IP packet.” | ICMPv4 normally adds 20 B IPv4 + 8 B ICMP |
| “MTU 1500 means TCP MSS 1500.” | IPv4/TCP typically has MSS 1460 before tunnel overhead |
| “A 100 MB file needs a 100 MB packet.” | TCP segments app data into many packets |
| “WireGuard overhead is 60 B across all protocols/paths.” | Outer IPv4/IPv6 and layer stacking change overhead |
| “ESP NAT-T overhead does not depend on cipher/padding.” | Check transform, IV/tag/trailer, outer family |
| “IPsec ESP is TCP/50.” | Native ESP is IP protocol 50; NAT-T usually UDP/4500 |
| “IKE UDP/500 is up so large ESP data passes.” | Control/data paths and packet sizes differ |
| “IPv6 routers fragment oversized packets like IPv4.” | IPv6 routers emit PTB; sources handle fragmentation |
| “Blocking all ICMP is safe security with no data impact.” | PMTUD/ND can break |
| “Outer PTB must reach the inner client untouched.” | Outer PTB goes to VPN gateway, needing adaptation/reflection |
| “One tunnel MTU value is the real PMTU of all underlay flows.” | ISP/ECMP/SD-WAN and direction can vary |
| “Upload OK means download must be OK.” | A→B/B→A asymmetric routes/PMTU/MSS |
| “MSS in B's SYN determines how much data B sends.” | MSS in A's SYN limits what B sends to A |
| “MSS clamp fixes UDP video and QUIC.” | UDP has no TCP SYN/MSS |
| “A new clamp rule fixes all established sessions.” | MSS option is negotiated at handshake; test new TCP sessions |
| “Lower MTU is always safer and faster.” | Increases PPS/CPU/overhead, lowers efficiency |
| “64 KB packet in host tcpdump means 64 KB wire MTU.” | GSO/TSO/GRO offload artifact |
| “WAN capture misses TCP/443 means no app traffic.” | Outer ESP/UDP encrypts inner packets |
| “First fragment arriving means whole UDP datagram arrives.” | Reassembly requires every fragment |
| “ESP replay failure is always MTU.” | SA/reordering/replay/crypto can also cause it |
| “Rising TCP retransmissions are always MTU.” | Congestion, queues, packet loss, server ACK path |
| “HTTP 413 is a NAT/MTU error.” | HTTP proxy/application body limit |
| “VPN gateway CPU at 100% — lowering MTU will help.” | Packets/sec and crypto cost can rise |
| “Error disappeared after VPN restart means PMTU is fixed.” | Routes/SAs/NAT/caches/flows also reset |
| “MSS clamping works means PTB needs no fixing.” | UDP/IPv6/control plane may still rely on PTB |
| “Managed cloud VPN lets you tcpdump outer ESP from any VM.” | Managed gateway data plane runs outside the VM |
| “VPN route to a prefix means probes from any source use it.” | Selectors, source route/policy, split tunnel |
| “A few HTTP 200s after a change prove large transfers are fixed.” | Need large payloads, both directions, replicas, and reliability |

## 24. Deliverable MTU/Fragmentation Investigation Report Template

~~~text
INCIDENT ID, severity, owner, UTC/local time window:
Exact user symptom, business impact, first-bad/last-good:
Application type, URL/Host/SNI, protocol TCP/UDP/QUIC/gRPC:
Client/source IP, interface/netns/VPN type, access ISP:
Destination IP, route/selector and exact tunnel/SA ID:
Site-to-site or remote-access; split vs. full tunnel:
Path and return-path BGP/SD-WAN route/ISP and recent changes:
Inner IPv4/IPv6 and outer IPv4/IPv6, source/destination tuple:
Inner interface MTUs; outer underlay PMTU each direction:
Encapsulation: ESP transport/tunnel, NAT-T, GRE, WG, overlay:
Cipher/ESP overhead including variable pad/tag if known:
Calculated effective inner MTU and measured thresholds:
TCP SYN and SYN-ACK MSS at both sides, clamp rules/scope:
Linux/Windows ping command, payload and total IP length:
Exact result: reply, local too-long, PTB or timeout:
IPv4 DF, fragmentation MF/offset, IPv6 PTB Type 2:
Inner captures client/server: timings, ACK/retrans/RTO:
Outer captures WAN peers: ESP/UDP sizes, PTB, fragments:
Capture interface/namespace, filters, snaplen/drops:
Gateway stats: DF/PMTU drop, reassembly, ESP replay/ICV:
Tunnel health: SA state/DPD/rekey, route/BGP transitions:
Gateway CPU/crypto queue/PPS/BPS, NIC drops and load:
TLS cert/HTTP status, proxy limits, app backend logs:
Small HTTP and large HTTP transfer outcomes each direction:
UDP/QUIC packet-size results, not inferred from TCP MSS:
Clock synchronization, logging/permission/sampling limitations:
Last confirmed good boundary and first failing boundary:
Hypothesis H1; supporting and falsifying tests:
Hypothesis H2; supporting and falsifying tests:
Conclusion VERIFIED / LIKELY / UNKNOWN and missing evidence:
Proposed change, owner, approval, canary/rollback/impact:
Before/after same path/protocol/load/size, sample counts:
Follow-up owner, monitoring, storage/redaction/retention:
~~~

### 24.1. Example of a Strongly Evidenced Conclusion

> “During 09:31–09:38 UTC, HTTPS download traffic from Site B to Site A over IPsec NAT-T tunnel #2 showed rising TCP retransmissions when inner packets crossed a threshold. WAN capture at gateway B showed outer packets exceeding underlay PMTU and the router emitting ICMP Fragmentation Needed Type 3 Code 4, yet the appliance did not effectively use the feedback to adjust packetization. After updating the ACL to permit valid PTB in a canary and re-measuring the exact tunnel, large downloads and TCP retransmissions recovered. Conclusion: **direct evidence of outer PMTUD failure**; UDP/IPv6 flows still need verification before widening the change.”

### 24.2. Example When Evidence Is Still Insufficient

> “Small HTTP is OK and large HTTP times out, yet pcaps exist only on the client, with no WAN capture or gateway fragment/DF counters; large ICMP Echo timed out. We cannot yet distinguish a PMTUD black hole, proxy application timeout, and gateway crypto load. Conclusion: **LIKELY MTU-related but UNVERIFIED**. Next step: collect exact SA/tunnel routes, gateway underlay PTB/counters, and server-side TCP traces in the same window; do not change network-wide MTU yet.”

An honest report explicitly names sources **not yet measured**. Naming a tool does not substitute for strength of evidence.

## 25. Summary: Inspect the Packet Path Before Tuning Tunnel MTU

- **MTU limits hop-by-hop IP packets, MSS limits TCP payloads**, while large files are segmented across many packets. Separate interface MTU, path MTU, and effective inner/outer tunnel MTU.
- **VPN encapsulation adds overhead**: ESP, NAT-T, WireGuard, GRE, and stacked overlays must be computed for the real architecture, never assuming one fixed number across all ciphers/outer IP families.
- **IPv4 DF=1 needs ICMP Fragmentation Needed when oversized**; IPv6 routers use **ICMPv6 Packet Too Big** and do not fragment in transit. Blocking required control messages creates **PMTUD black holes**.
- **Size-stepped DF ping is a conditional check**, insufficient alone. Linux/Windows payload sizes must add IP+ICMP headers, and you must verify whether packets actually left the source.
- **Inner/outer captures differ**: WAN sees encrypted ESP/UDP and hides TCP/HTTP; evaluate fragments/reassembly, PTB, and exact tunnel peers. Offloading can make host captures look oversized.
- **TCP MSS clamping can shrink packets for new TCP sessions** if applied to the right direction and tunnel; it does not handle UDP/QUIC or ICMP and does not fix all underlay PMTU causes.
- **Inspect both directions and exact source/route/SA**, especially with BGP failover, 4G remote-access VPN, GRE-over-IPsec, and hybrid cloud managed gateways.
- **Large transfer failure is not automatically MTU**: crypto CPU/PPS, queue drops, SA rekeys, NAT idle timeouts, TLS certificates, HTTP 413/429/503, and backend timeouts can all look similar.
- **Remediation must be narrow, with approval, canary, rollback, and before/after measurements**. Never reset VPN, disable firewalls, or drop site-wide MTU by guesswork.
- **State confidence level** and missing evidence sources: captures, PTB, retransmissions, IPsec counters, HTTP timings, route/tunnel timelines, and logging limitations.

**Final principle:** before editing VPN MTU or MSS, answer **“how large is the inner packet, what encapsulation overhead is added, what is the outer path MTU, in which direction, and which PTB/fragment/reassembly notices or TCP retransmissions at which boundary prove the failure?”**. Only once the first failing boundary is established should you apply the exact change and prove effectiveness across large payloads, both directions, and all relevant protocols.
