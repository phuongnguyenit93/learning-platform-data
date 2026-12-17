# Correlating MSS, Packet Sizes, and Paths Before Adjusting MTU

An HTTPS service over VPN shows a very characteristic pattern: DNS replies normally, small `ping` packets succeed, TCP completes its handshake, and even a short HTML page returns 200; yet large report downloads, uploads, or TLS handshakes on certain clients hang and time out. An operator plans to drop MTU on every server from 1500 to 1400. **That is a premature change**: the exact same symptom can come from Path MTU Discovery (PMTUD) missing required ICMP, advertised MSS mismatched with tunnel layers, asymmetric routing, packet loss, TCP receiver window, middleboxes, or a slow application.

This lesson belongs to the **MTU and Fragmentation** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is to **correlate per-interface MTU, directional Path MTU, MSS in TCP SYN/SYN-ACK, actual IP packet lengths, and encapsulation layers**, then use packets, counters, and logs to distinguish possibilities. Only when size limits or PMTUD failures are evidenced should MTU/MSS adjustments be considered under change control.

## 1. Learning outcomes

After this lesson, you can:

- Distinguish **L2 frame size**, **interface/link MTU**, **IP packet length**, **Path MTU (PMTU)**, **TCP MSS**, and **application data size**.
- Calculate typical IPv4, IPv6, and ICMP/TCP payload sizes; read bidirectional MSS in SYN/SYN-ACK without inferring MSS from a single ping.
- Explain **IPv4 fragmentation/DF**, **ICMP Destination Unreachable — Fragmentation Needed**, and **ICMPv6 Packet Too Big**, as well as the consequences when those messages do not return to the source.
- Determine PPPoE, tunnel/VPN/VXLAN overhead and underlay/overlay MTU constraints; avoid subtracting overhead at the wrong layer.
- Use `ip link`, `ip route`, `ss -ti`, DF `ping`, `tracepath`, `tcpdump`, `curl`, and Windows tools to gather evidence.
- Spot traps from **GSO/TSO/GRO**, NAT/proxies, ECMP, differing path directions, large TLS records, and captures taken at the wrong point.
- Plan before/after tests and select the right measure: fixing PMTUD/ICMP policy, adjusting tunnel MTU, or scoped MSS clamping, rather than lowering all MTUs by guesswork.

## 2. Three frequently confused quantities: MTU, PMTU, and MSS

### 2.1. Link/interface MTU is the network-layer packet limit on a single hop

In common Ethernet configurations, **MTU 1500 bytes** means a Layer 3 **IP packet** of at most 1500 bytes carried inside the payload of a standard Ethernet frame. It does **not** mean total bytes on the wire (including Ethernet header, FCS, VLAN tags, preamble, inter-frame gap) equal only 1500.

When an IP packet traverses multiple links, each link may have its own MTU. On Linux, the LAN interface has MTU 1500 while the VPN/tunnel interface has MTU 1420; a 1500-byte IP packet can traverse the LAN, yet may not cross that tunnel without proper handling.

**MTU is not:** total HTTP response size, TLS record size, TCP receive buffer size, or the maximum bytes an app may pass to a single `send()` call. TCP can split an application byte stream into many valid segments.

### 2.2. Path MTU is the limit of a path in one direction

**Path MTU (PMTU)** is the largest IP packet size that can travel from a **specific source** to a **specific destination** along the selected path without in-path fragmentation (under the conditions and mechanisms considered). Generally:

\[
\mathrm{PMTU}_{A\rightarrow B}
=\min(\mathrm{MTU\ of\ IP\ hops\ along\ path}_{A\rightarrow B})
\]

This is a mental model, not a guarantee that every router reports identical MTUs or paths stay static. **Forward and return routes can differ**; ECMP, VRF, VPNs, load balancers, policy routing, and network changes can make `PMTU(A→B)` differ from `PMTU(B→A)`.

Furthermore, **encapsulation changes where you must measure**: a tunnel's inner IP packet sits inside the payload of an outer IP packet; the outer path MTU limits the inner packet size that can be carried.

### 2.3. TCP MSS is the TCP data limit of one receiving side

**TCP Maximum Segment Size (MSS)** is the maximum number of **TCP data bytes** an endpoint advertises it is willing to receive in one TCP segment, excluding TCP and IP headers. MSS is advertised via a **TCP option in the SYN packet**. In a typical handshake:

- MSS in **client SYN** indicates the TCP data segment size **the client wants to receive** from the server.
- MSS in **server SYN/ACK** indicates the TCP data segment size **the server wants to receive** from the client.
- Each sender must still respect **PMTU in its sending direction**, TCP options, kernel/policy, and other constraints; **advertised MSS does not guarantee all subsequent packets are that exact size**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Route / tunnel / firewall
    participant S as Server
    Note over C: Local MTU 1500
    C->>N: SYN, MSS=1460 (client advertises)
    N->>S: SYN, MSS=1460 (if unmodified)
    Note over S: Server learns client's receive limit
    S-->>N: SYN/ACK, MSS=1460 (server advertises)
    N-->>C: SYN/ACK, MSS=1460
    C->>N: ACK
    N->>S: ACK
    Note over C,S: Each direction checks peer MSS + sending PMTU
~~~

If a VPN gateway lowers MSS in SYN, the value seen at the server **can differ from the client capture**. That may be intentional **MSS clamping**, or it may come from an unintended middlebox. To confirm, capture SYN before and after the device, recording exact 4-tuples and timestamps.

## 3. Table distinguishing sizes across layers

| Term | Unit/object | Example | What must not be inferred |
| --- | --- | --- | --- |
| Ethernet MTU | IP packet bytes fitting in Ethernet payload | 1500 | Not total frame bytes on the wire |
| IPv4 total length | Entire IP datagram including IPv4 header and payload | 1500 | Not TCP data length |
| IPv6 payload length | Part after IPv6 base header, may include extension headers | 1460 when total IPv6 packet is 1500, no jumbo payload | Do not mistake for total IP packet |
| PMTU | IP packet limit on measured path, one direction | 1450 in illustrative overlay | Not necessarily equal to client interface MTU |
| TCP MSS advertised | Max TCP data announced by **receiver** | Common 1460 on IPv4/MTU1500 | Not a bidirectional PMTU measurement |
| TCP segment | TCP header + TCP payload | 20 + 1460 without TCP options | Excludes IPv4/IPv6 headers when referring strictly to TCP segment |
| ICMP Echo data | Echo Request payload | 1472 on IPv4 usually builds 1500 IP packet | Not TCP MSS |
| TLS record / HTTP body | Application/encryption-layer data | 16 KiB or multiple MB | Does not require an equally large IP packet |

**Common trap:** on IPv4 without options, a 1500-byte IP packet carries a 20-byte TCP header and at most 1460 bytes of TCP data. On IPv6 without extension headers, a 1500-byte IP packet carries a 40-byte IPv6 base header and 20-byte TCP header, so TCP data is normally 1440. If a TCP packet **carries TCP options**, the header exceeds 20 bytes; the sender must shrink data so **total IP packet stays within PMTU**, even if advertised MSS was 1460/1440.

## 4. Formulas and pre-measurement calculation examples

### 4.1. Basic IPv4 TCP

In the case of **20-byte IPv4 header + 20-byte TCP header, no options**:

\[
\mathrm{IP\ packet\ length} = 20 + 20 + \mathrm{TCP\ data}
\]

\[
\mathrm{Max\ TCP\ data\ at\ PMTU}\ 1500=1500-20-20=1460\ \mathrm{bytes}.
\]

With TCP timestamp options or other TCP options present in **data packets**, the TCP header exceeds 20 bytes, so data per packet at the same PMTU must be smaller. If the IP header carries options, overhead increases too.

### 4.2. Basic IPv6 TCP

In the case of **40-byte IPv6 base header + 20-byte TCP header, no extension headers/options**:

\[
\mathrm{Max\ TCP\ data\ at\ PMTU}\ 1500=1500-40-20=1440\ \mathrm{bytes}.
\]

IPv6 routers **do not fragment** oversized packets in transit. The source must choose sizes fitting PMTU; packets exceeding a hop MTU can trigger ICMPv6 Packet Too Big. IPv6 has a standard minimum link MTU of 1280 bytes (barring special lower-layer adaptation); tunnels reducing effective MTU must be designed so IPv6 still operates properly, without arbitrarily dropping an IPv6 interface below 1280.

### 4.3. ICMP Echo payload is not MSS

For standard ICMP Echo without IP options:

| Measurement | IP header | ICMP Echo header | Echo data | Total IP packet |
| --- | ---: | ---: | ---: | ---: |
| IPv4 MTU 1500 | 20 | 8 | **1472** | 1500 |
| IPv4 MTU 1492 | 20 | 8 | **1464** | 1492 |
| IPv4 MTU 1450 | 20 | 8 | **1422** | 1450 |
| IPv6 MTU 1500 | 40 | 8 | **1452** | 1500 |
| IPv6 MTU 1280 | 40 | 8 | **1232** | 1280 |

These calculations are **models without extension headers or IP options**. `ping -s` in many Linux iputils builds specifies **Echo data size**, not the whole IP packet; Windows `ping -l` also specifies payload data. Even with matching payload sizes, probes and protocols may take **different ECMP/ACL paths** than app TCP/443, so passing pings only supplement PMTU investigation.

### 4.4. Specific encapsulation example: VXLAN over IPv4

Suppose a simple L2 VXLAN tunnel runs over **outer IPv4 MTU 1500**, ignoring VLAN tags, IP options, or extra headers:

~~~text
Outer IPv4 header         20 B
Outer UDP header           8 B
VXLAN header               8 B
Inner Ethernet header     14 B
--------------------------------
Overhead inside outer IP packet = 50 B
Outer path MTU                  = 1500 B
Theoretical inner IP MTU        = 1500 - 50 = 1450 B
Basic inner IPv4 TCP MSS        = 1450 - 20 - 20 = 1410 B
Basic inner IPv6 TCP MSS        = 1450 - 40 - 20 = 1390 B
~~~

This calculation applies **strictly to the stated VXLAN model**, not as fixed overhead for every overlay. If the path uses VLAN tagging, outer IPv6, IPsec, GRE, Geneve options, authentication tags, PPPoE, or stacked tunnels, recalculate overhead **at each layer**. With 802.1Q VLANs, tags raise L2 overhead, yet **you do not automatically subtract 4 from IP MTU 1500** if devices/links support sufficiently large tagged frames.

**Do not blindly add every header into MSS**: some overhead sits in outer IP, some in inner Ethernet/IP/TCP, and some solely in L2 framing. Identify **which interface MTU is configured on** (physical, tunnel, bridge, pod veth, overlay) before calculating.

## 5. PMTUD: failures when packets hit a lower-MTU link

### 5.1. IPv4 and the Don't Fragment (DF) bit

In IPv4, routers can fragment a packet if it exceeds the next hop's MTU **and fragmentation is not prohibited**. If **DF=1** and the packet exceeds the forwarding MTU, the router cannot fragment it; typically it will **drop** it and return ICMPv4 **Destination Unreachable, Fragmentation Needed (Type 3, Code 4)** to the source, with next-hop MTU if supported.

~~~mermaid
sequenceDiagram
    participant C as Client sending DF IPv4 packet
    participant R as Router / tunnel bottleneck MTU 1450
    participant S as Server
    C->>R: 1500-byte IPv4 packet, DF=1
    Note over R: 1500 > 1450; cannot forward intact
    R-->>C: ICMPv4 Type 3 Code 4 (Fragmentation Needed)
    Note over C: PMTUD updates PMTU, sender shrinks size
    C->>R: IPv4 packet <=1450, DF=1
    R->>S: Forwarded cleanly (if route/policy permit)
~~~

The ICMP message must **return to the exact source** and be processed by the OS/stack. If a firewall blocks it, the sender may **keep transmitting oversized packets**, retransmit, and time out. This is a classic **PMTU black hole**. However, some TCP implementations have loss-based probing (PLPMTUD) that can recover without receiving ICMP; **do not assume every OS/app shares the same mechanism or effectiveness**.

IPv4 fragmentation can exist, yet **should not be treated as a default fix**:

- Fragments require reassembly at the destination; losing one fragment loses the whole datagram.
- Non-initial fragments lack TCP/UDP ports in a simple way, complicating some ACLs/NATs/middleboxes.
- Devices may filter/drop fragments or limit reassembly; fragmented paths are unreliable.
- Modern TCP normally avoids in-path fragmentation via PMTUD and segment sizing.

### 5.2. IPv6 and ICMPv6 Packet Too Big

IPv6 routers **do not perform fragmentation**. If a packet exceeds outgoing hop MTU, the router must drop it and report **ICMPv6 Packet Too Big (Type 2, Code 0)** to the source per standards and policy. The source can adjust PMTU and emit smaller packets; IPv6 fragmentation if required is performed **at the source**, not by intermediate routers.

Thus an ACL to "block all ICMPv6 for safety" can break PMTUD and essential IPv6 mechanisms. Design ICMPv6 filtering by exact type/code, valid sources, and security policy instead of allow-all or deny-all.

### 5.3. PLPMTUD and options when ICMP does not return

**Packetization Layer PMTUD (PLPMTUD)** refers to probing packet sizes at a layer with proper acknowledgment feedback—e.g., TCP using ACKs/loss to infer send limits; **Datagram PLPMTUD (DPLPMTUD)** is a variant for datagram protocols suited to some QUIC/UDP implementations.

In practice:

- TCP may retransmit segments and adjust sizes if the implementation supports MTU probing; this does not mean it heals every black hole.
- UDP apps need application-layer response/ack tracking to discover safe sizes themselves; **UDP offers no built-in ACKs**.
- QUIC may use path/datagram-size probing depending on implementation; read protocol logs rather than inferring from TCP MSS.

**Diagnostic note:** the presence of probing mechanisms does not replace checking **whether ICMP PTB is blocked**, where specific packets are dropped, and actual tunnel MTU.

## 6. MSS in SYN/SYN-ACK: inspect both directions

TCP MSS is a property **advertised by the receiver**, which can be modified in transit by policy. Consider the scenario:

| Capture point | Client → Server SYN | Server → Client SYN/ACK | How to read |
| --- | --- | --- | --- |
| Client NIC | `MSS 1460` | `MSS 1460` | Client and server advertise receive capacity from their configs |
| Before VPN gateway | `MSS 1460` | `MSS 1460` | Clamping policy likely not yet applied |
| After VPN gateway (toward server) | **`MSS 1400`** | — | Gateway may have rewritten the MSS option in SYN |
| After VPN gateway (toward client) | — | **`MSS 1400`** if return clamp active | Must inspect separately; never assume |

These numbers are **illustrative examples**, not a recommendation to clamp every path to 1400. If MSS is modified in one direction, it affects **the maximum TCP payload the opposite side sends to the endpoint advertising that MSS**. Reading MSS only from client SYN **will not reveal** the client→server data limit advertised by the server.

~~~text
Client SYN, MSS=1460:
    Client says: "Do not send me TCP data segments >1460 B."

Server SYN/ACK, MSS=1360:
    Server says: "Do not send me TCP data segments >1360 B."

When client sends data:
    Client must respect server's MSS 1360,
    plus client→server PMTU and headers/options.

When server sends data:
    Server must respect client's MSS 1460,
    plus server→client PMTU and headers/options.
~~~

**Do not equate `MSS 1460` with "path has PMTU 1500".** A server can advertise MSS 1460 due to a local 1500 MTU interface while a mid-path tunnel only carries 1450 inner packets. Actual TCP data segments can also be smaller than MSS due to send buffers, congestion window, TLS record chunking, application writes, or PMTU safeguards.

### When is MSS clamping useful, and when is it not?

In environments with tunnel overhead and restricted PMTUD, a gateway can be configured to **lower MSS in SYN/SYN-ACK** to stop TCP senders from crafting oversized segments, provided:

1. Paths, encapsulation overhead, and **directional PMTU** have been measured.
2. Clamp values are computed for the **exact outer/inner path**, IPv4/IPv6, and relevant options/overhead.
3. The gateway actually sees SYN packets and applies policy to the **right flow and direction**.
4. Better options were checked: fixing tunnel/underlay MTU and permitting necessary **ICMP Frag Needed/PTB**.
5. Protocols **not using TCP MSS** like UDP, QUIC, ESP, and ICMP were accounted for. MSS clamping **does not fix** all protocols.

Do not push `MSS=1200` network-wide just because one flow failed. Setting MSS too low raises packet/overhead counts, hurts throughput, and masks an underlying broken tunnel/PMTU design.

## 7. Ordering the investigation: identify real packets and their path

Before measuring sizes, record the **exact source, exact destination, and exact route**. Example:

- App client at `10.30.1.20:52346` calls `https://api.internal.example.test/`.
- DNS picks VIP `10.60.20.15:443`.
- Traffic traverses a VPN gateway and overlay, yet the admin's laptop uses a different VPN/VRF.
- A reverse proxy may terminate TLS/TCP and open another connection to the backend.

### Path and observation-point diagram

~~~mermaid
flowchart LR
    C["A Client app/pod<br/>10.30.1.20"] --> P["B LAN / firewall<br/>inner IP packet"]
    P --> T["C Tunnel ingress<br/>encapsulation"]
    T --> U["D Underlay / WAN<br/>outer IP MTU"]
    U --> E["E Tunnel egress<br/>decapsulation"]
    E --> S["F Server / LB<br/>10.60.20.15:443"]
    S -. "Return path may differ" .-> C
~~~

Questions to answer **before** changing MTU:

1. Does the **real flow** use IPv4 or IPv6? Is the source in a container/network namespace or host? Does a proxy split endpoints?
2. What are the **interface MTUs** at A/C/D/E/F and which tunnels exist?
3. Does **advertised MSS** in SYN and SYN/ACK change across observation points?
4. What is the **IP total length** of failing packets at each point? Are they inner or outer packets?
5. Do **DF/ICMP PTB** appear? Does feedback reach the true source?
6. Do **forward and return paths** share the same routers/tunnels? Are there ECMP/path changes or per-path MTU policies?
7. Which layer shows the **symptom**? TCP failing to finish, TCP established yet TLS hanging, HTTP slow, or UDP/QUIC dropped?

**A ping from a laptop to the VIP does not replace probing from the real pod.** If source IP, VRF, DNS/IP family, tunnel, or proxy differs, PMTU and policies may differ too.

## 8. Reading MTU, routes, and TCP state on Linux — without changing config

The following commands suit Linux systems with `iproute2`, `iputils`, and appropriate read privileges. Prefer **read-only**:

~~~bash
# View MTU of all present interfaces
ip -br link

# Detailed tunnel/VLAN/bridge info if kernel exposes it
ip -d link show

# Identify source IP, output device, and next hop for destination IP
ip -4 route get 10.60.20.15
ip -6 route get 2001:db8::15

# Read TCP socket info, potentially including pmtu/mss/rtt/retrans if kernel supports
ss -tinp

# Link status and counters to spot NIC drops/errors
ip -s link show dev eth0
~~~

**Distinguish output fields:**

| Tool | What it provides | Limitation |
| --- | --- | --- |
| `ip link` | **Configured** MTU on interface | Does not measure end-to-end PMTU |
| `ip -d link` | Tunnel/overlay type and local MTU when present | May lack underlay/external gear overhead |
| `ip route get` | Kernel-selected route for **one dest/context** | Not guaranteed to show all MTU bottlenecks; shows no return path |
| `ss -ti` | TCP socket stats: may have `mss`, `pmtu`, retrans, RTT | Depends on socket/OS; does not prove hops traversed |
| `ip -s link` | NIC error/drop counters | Does not pinpoint which IP packet type was blocked |

On multi-homed hosts or VPNs, you sometimes must specify source address/VRF in `ip route get` to match the app; routes can depend on firewall marks, policy rules, and network namespaces. Execute in the **real namespace** or via authorized admin tools rather than measuring the default namespace for a container.

### Example hypothetical interface output

~~~text
eth0             UP             mtu 1500
wg0              UNKNOWN        mtu 1420
vxlan100         UNKNOWN        mtu 1450

ip route get 10.60.20.15
10.60.20.15 dev wg0 src 10.30.1.20
~~~

This is **abbreviated illustrative output**. Do not take WireGuard's MTU 1420 as guaranteed end-to-end PMTU for all packets: internal routing, fragmentation policies, ICMP PTB, and underlay paths still matter. Yet it is a **clue that you must measure `wg0` and the tunneled route**, not merely look at `eth0 mtu 1500`.

## 9. Probing sizes with DF ping on Linux

### 9.1. IPv4 tests with Don't Fragment

On Linux iputils supporting `-M do`:

~~~bash
# Test 1472 B ICMP payload: IPv4 20 + ICMP 8 + data 1472 = IP 1500
ping -4 -c 3 -W 2 -M do -s 1472 10.60.20.15

# If 1500 fails, test 1492 and 1450 the same way
ping -4 -c 3 -W 2 -M do -s 1464 10.60.20.15
ping -4 -c 3 -W 2 -M do -s 1422 10.60.20.15

# Small size to verify ICMP reachability
ping -4 -c 3 -W 2 -M do -s 1200 10.60.20.15
~~~

`-s` is Echo data byte count; `-M do` disables local sender fragmentation (and sets DF for IPv4), `-c` caps probe count, and `-W` sets reply wait time per the iputils build. On other implementations, `-M` may be unsupported or mean something else; check `ping -h` on the host.

**Messages to keep distinct:**

| Result | What is observed | What must not be concluded |
| --- | --- | --- |
| `local error: message too long, mtu=...` or `sendmsg: Message too long` | Sender/kernel knows local/cached route limit blocks that size | Does not prove a remote router dropped the packet this time |
| ICMP `Frag needed and DF set`/`mtu=...` | A router/device returned ICMP about a path limit | Still unknown whether both directions are fine |
| Echo Reply returns | Packet of that size reached responder **and** reply came back in test | Does not guarantee TCP/443 takes the same path or reverse large packets work |
| Request timeout | No Echo Reply in wait window | Does not by itself prove low MTU: ICMP ACL/rate-limit, loss, host policy also cause timeouts |
| Small PASS, large FAIL repeatedly | Consistent with size/PMTU hypothesis | Hop not yet located and ICMP size policy not yet ruled out |

**Do not take the largest passing ping size as exact absolute PMTU.** ICMP can be rate-limited or routed differently from TCP, some load balancers answer Echo at the VIP instead of the backend, and each direction can face different limits. Cross-check with **real TCP packets and ICMP PTB** on the exact flow.

### 9.2. IPv6 ping

~~~bash
# 1452 B IPv6 Echo data + ICMPv6 8 + IPv6 40 = IP 1500, no ext headers
ping -6 -c 3 -W 2 -s 1452 2001:db8::15

# Smaller IPv6 to separate reachability and size
ping -6 -c 3 -W 2 -s 1232 2001:db8::15
~~~

`2001:db8::/32` is an IPv6 range **for documentation**. Replace with an authorized test target. In IPv6, **routers do not fragment**; yet the source itself may fragment depending on OS and policy. `ping -6 -s` **is not strictly equivalent** to a TCP path PMTU test. Combine ICMPv6 Packet Too Big captures, route PMTU, real app traffic, and OS `ping` documentation.

### 9.3. Path probing with tracepath

~~~bash
# tracepath can collect PMTU info from ICMP errors along a UDP probe path
tracepath -n 10.60.20.15

# If IPv6 is needed and build supports it:
tracepath -6 -n 2001:db8::15
~~~

`tracepath` normally uses UDP probes and ICMP error feedback to print `pmtu ...` or hops. Not every system has it, and a hop not returning ICMP **does not mean** data packets are blocked. Measurements can differ from TCP flows due to ECMP/protocol hashing, NAT, policies, and route shifts.

## 10. Testing on Windows without changing interface MTU

Windows offers IPv4 DF testing that differs from Linux. Run from the **exact Windows client/source**:

~~~powershell
# View interface MTUs reported by Windows
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, ConnectionState

# Check routes and TCP connect; TLS/HTTP are separate tests
route print
Test-NetConnection -ComputerName 10.60.20.15 -Port 443 -InformationLevel Detailed

# IPv4: -f sets Don't Fragment; -l is Echo data size
ping -4 -f -n 3 -l 1472 10.60.20.15
ping -4 -f -n 3 -l 1464 10.60.20.15
ping -4 -f -n 3 -l 1422 10.60.20.15
~~~

`Packet needs to be fragmented but DF set` or an equivalent message signals a size check is needed, though it can reflect local PMTU cache or router ICMP. `Request timed out` does not indicate MTU without further evidence.

**Do not use `ping -6 -f` to simulate IPv4 DF:** IPv6 has no IPv4-style DF bit. Windows `ping -6 -l` helps observe size behavior yet cannot conclude end-to-end PMTU if the source handles fragmentation itself; combine device captures and ICMPv6 PTB.

If packet captures are needed on Windows, use Wireshark or system tools like `pktmon` **per approved processes and permissions**. Syntax, mechanics, and PCAP capabilities vary across Windows builds, so do not assume one `pktmon` command runs identically everywhere. Avoid disabling NIC offload or running `netsh interface ... mtu` for a "quick check" before taking a baseline.

## 11. Packet capture: IP lengths, TCP SYN MSS, and ICMP PTB

To pinpoint limits, capture at two points minimum: **before the suspected tunnel/MTU hop** and **after the tunnel**; if feasible, also capture on client/server. Record the same 4-tuple and timestamps:

~~~bash
# Read SYN and SYN/ACK to see MSS (tcpdump -vvv prints TCP options)
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 \
  'tcp and host 10.60.20.15 and port 443 and (tcp[tcpflags] & tcp-syn != 0)'

# View TCP data/ACK/retransmissions on port 443
sudo tcpdump -i eth0 -nn -tttt -vvv -c 200 \
  'tcp and host 10.60.20.15 and port 443'

# Capture ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big
# Filter all ICMP to keep analysis context; keep capture short and bounded
sudo tcpdump -i eth0 -nn -tttt -vvv -c 100 'icmp or icmp6'
~~~

Replace `eth0`, addresses, ports, and filters with real authorized sources/paths. For sensitive data, avoid `-A`/`-X` or `-s 0` unless payloads are required; limit packet counts/retention and pcap access. To inspect the packet referenced by ICMP PTB, original headers/tuples can normally be read from the ICMP quoted packet when the device sent enough data.

### 11.1. A SYN/SYN-ACK trace sample

~~~text
# Client-side capture, illustrative values
10:20:00.001 IP 10.30.1.20.52346 > 10.60.20.15.443:
  Flags [S], options [mss 1460,sackOK,TS val 111 ecr 0,nop,wscale 7]

10:20:00.022 IP 10.60.20.15.443 > 10.30.1.20.52346:
  Flags [S.], options [mss 1460,sackOK,TS val 222 ecr 111,nop,wscale 7]
~~~

MSS 1460 in both packets shows both endpoints (or middleboxes prior to the capture point) **advertised a 1460 max TCP receive data size**. It **does not prove** the tunnel passes 1500-byte IP packets, nor that every TCP data packet carries 1460 bytes. If tunnel MTU is smaller and PMTUD is broken, the sender may fail on **post-handshake data packets** even though the two small SYNs passed.

### 11.2. An ICMP Fragmentation Needed sample

~~~text
# Illustrative data, not verbatim output of a fixed tcpdump version
10:20:02.011 IPv4 client -> server: total length 1500, DF=1
10:20:02.013 IPv4 router -> client: ICMP Destination Unreachable,
  Fragmentation Needed, next-hop MTU=1450,
  quoted packet: client:52346 -> server:443
~~~

This is strong evidence that **a point on the path detected a DF packet exceeding MTU 1450**. You still must verify the ICMP notice **reached the sender** and the sender shrunk sizes; seeing ICMP at the router without seeing it at the client can indicate **ICMP blocked on the return path**.

### 11.3. Black hole footprint

~~~text
Client TCP established: SYN → SYN/ACK → ACK complete
Client sends TLS/HTTP data in 1500-byte IP packet, DF=1
  ↳ Tunnel ingress point sees packet
  ↳ Tunnel egress does not see corresponding packet
  ↳ Router before bottleneck emits ICMP Frag Needed / PTB
  ↳ Client-side firewall fails to forward ICMP back to sender
Client repeats TCP retransmissions / application waits and times out
~~~

**Hypothesis to verify:** MTU bottleneck and blocked ICMP path. Do not conclude solely from TCP retransmissions: packet loss, congestion, missing server ACKs, windows/queues, route shifts, or server resets can also generate retransmissions.

## 12. Critical trap: "oversized" packets in tcpdump due to offload

On Linux and modern NICs:

- **TSO (TCP Segmentation Offload)**: stack/NIC collaborate to split large TCP data into segments on transmission.
- **GSO (Generic Segmentation Offload)**: the kernel holds large "super-packets" prior to segmentation.
- **GRO (Generic Receive Offload)**: coalesces received packets to save CPU before software/capture points observe them.
- **Checksum offload** can make local captures report incomplete or "bad checksums" even though packets on the wire are valid.

Therefore, `tcpdump` on a sender showing **IP length 9000 or greater than MTU 1500** **does not prove Ethernet is sending jumbo frames**, nor that routers are fragmenting every packet. Those can be **pre-segmentation** packets. To confirm on-wire sizes:

1. Record capture location: socket/host/veth/bridge/tunnel/physical NIC/TAP.
2. Compare packets at a **post-segmentation point** or authorized independent network device capture.
3. Inspect NIC offload features and counters without changing them arbitrarily.
4. Compare packet IP lengths at forwarding hops alongside ICMP PTB/fragmentation events.

~~~bash
# Read-only offload features if ethtool is available
ethtool -k eth0

# Interface/MTU state and counters
ip -d link show dev eth0
ip -s link show dev eth0
~~~

**Do not run `ethtool -K` to disable TSO/GSO/GRO on production** just to "view accurate captures" without approval: changing offload alters CPU/throughput and impacts services.

### On-wire IPv4 fragmentation is not TCP segmentation

| Phenomenon | Performed by | Signs and points to remember |
| --- | --- | --- |
| TCP segmentation | Sender TCP stack/NIC | Produces multiple **TCP segments** with distinct sequence numbers from a byte stream |
| GSO/TSO | Sender kernel/NIC | Pre-segmentation captures may show unrealistically large wire packets |
| IPv4 fragmentation | Source or router when allowed | One IP datagram split into fragments with IP identification/fragment offset; reassembled at destination |
| IPv6 fragmentation | IPv6 **source** when mechanism used | IPv6 routers do not fragment; Fragment extension header present |
| GRO | Receive stack | Multiple packets coalesced before app/capture sees them at certain points |

A 16 KiB TLS record can travel as multiple TCP segments across multiple 1500-MTU IP packets; that is **normal segmentation, not IPv4 fragmentation**.

## 13. Testing with the real application: TCP connect is not enough

Once MTU/MSS and probes are known:

~~~bash
# HTTPS test from exact source, DO NOT skip certificate verification
curl -v --connect-timeout 5 --max-time 20 \
  https://api.internal.example.test/health

# Collect DNS/TCP/TLS/TTFB/total milestones; cumulative from test start
curl -sS -o /dev/null \
  -w 'remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.internal.example.test/health

# When needing to test a specific VIP/target while preserving hostname/SNI/Host
curl -v --resolve api.internal.example.test:443:10.60.20.15 \
  https://api.internal.example.test/health
~~~

Tests to distinguish:

| Test pattern | Outcome | Interpretation |
| --- | --- | --- |
| TCP/443 connect OK, small request OK | TCP path and small exchanges work | Does not prove all packet sizes or return path work |
| TCP connect OK, TLS handshake hangs | Failure may appear when sending cert/large TLS flight | Could also be cert/policy, proxy, CPU, packet loss; need capture |
| HTTPS returns `certificate verify failed` | TLS identity/trust issue | Do not change MTU to fix SAN/CA errors |
| Large upload request body hangs | Inspect client→server packets, ACKs, PTB, retransmissions | Cannot know root cause from HTTP body size alone |
| Large download response hangs | Inspect server→client and reverse ICMP | Do not infer upload PMTU by measuring downloads |
| HTTP 504 after TLS OK | Proxy/upstream/backend or network data phase | Correlate request ID, backend timing, and packet traces |
| QUIC/HTTP3 fails yet HTTPS/TCP OK | UDP/QUIC path/PMTU differs from TCP | TCP MSS clamping does not directly fix UDP datagrams |

**Do not pull a 10 MB production response body just to "stress MTU"** without authorization. A tiny health check does not reflect large data paths; use org-approved, rate-limited test payloads or mine logs/pcaps from existing incidents.

## 14. Experiment comparing send vs. receive directions

A reliable PMTU test must check both directions **separately**. Below is an example matrix applicable with **authorized lab client and server**:

| Branch | Source → Dest | IP family and route | Packet/app | Evidence to record |
| --- | --- | --- | --- | --- |
| A | Client → Server | IPv4 over VPN | Small/large DF ping; TCP upload | ICMP Frag Needed, SYN MSS, outbound data packets |
| B | Server → Client | IPv4 return path | Server ICMP Echo if allowed; TCP download | Reply path, PTB to server, return data packets |
| C | Client → Server | IPv6 over VPN | Sized Echo; TCP upload | ICMPv6 PTB, headers/ext, IPv6 route |
| D | Server → Client | IPv6 return path | TCP download or QUIC in separate test | Reverse PTB, packet sizes, client ingress |
| E | Client → VIP → Backend | TLS terminator/LB | Both client→VIP and LB→backend | Two distinct 4-tuples, per-leg MSS/PMTU |

**Especially for downloads:** an `MSS=1460` in client SYN constrains TCP data the **server can send to the client**, yet that direction still depends on `PMTU(server→client)`. Pinging solely from client to server has not directly tested large-packet delivery in the **server→client** direction.

### Example when paths are asymmetric

~~~text
Client → Server: tunnel A, PMTU ~1450
Server → Client: WAN B via different gear, PMTU ~1492

Client SYN MSS=1460, server SYN/ACK MSS=1460

Result:
  Oversized client upload segments may hit tunnel A.
  Server downloads face different limits on WAN B.
  One-way MSS clamping may fix uploads without changing downloads.
~~~

**You cannot use this diagram to claim a universal required MSS clamp**: inspect advertised MSS values, headers/options, paths, and policies in both directions. If traffic terminates at a proxy, evaluate each TCP connection independently.

## 15. Correlating MTU/MSS with TLS, HTTP/2, and QUIC

### TLS and HTTP/2

TLS handshakes can carry large certificate chains, multiple certs, or mTLS client certs; HTTP/2 can multiplex streams and aggregate data. These events increase **data volume** without **requiring an IP packet as big as the entire TLS record/HTTP frame**.

A common case:

1. Small SYN/SYN-ACK cross the tunnel.
2. Small TLS ClientHello and ServerHello pass.
3. Large server certificate flight is segmented by TCP into packets reaching assumed MSS/PMTU.
4. Large DF packets drop at the tunnel and PTB is blocked → TLS handshake or HTTP response hangs.

Yet certificate validation failing on **SAN/CA/expiry** still belongs at TLS, never "MTU issue". Distinguishing evidence is **presence/absence of large wire packets, PTB, ACKs/retransmissions, TLS timeouts**, and exact client error messages.

### QUIC and UDP datagrams

QUIC runs over UDP and uses no TCP MSS. It has datagram-size conditions and probing/PMTUD per implementation; certain QUIC Initial packets must travel in UDP datagrams of at least 1200 bytes (barring protocol exceptions), yet **1200-byte UDP payload is not a generic MTU target for every path**. UDP does not split streams TCP-style; apps and QUIC must design proper packetization.

When TCP/HTTPS works yet HTTP/3/QUIC hangs:

- Check UDP/443 and NAT/firewall state separately; does ICMP PTB return to the exact UDP sender?
- Capture **UDP/IP packet lengths**, without searching for TCP MSS on QUIC flows.
- Separate packet loss, UDP rate limits, path migration/NAT rebinding, and QUIC idle timeouts from MTU.
- Do not claim "QUIC is fixed" merely because TCP MSS was clamped.

## 16. Competing causes to rule out

| Symptom | Consistent with MTU/PMTUD? | Must distinguish from |
| --- | --- | --- |
| Small ping OK, large DF ping fails | Yes | ICMP filtered/rate-limited, DF policy, different ECMP route |
| SYN/SYN-ACK OK, large data retransmits | Yes | Congestion, loss, receiver window, server overload |
| After VPN rollout, only tunneled path hangs | Yes, due to encapsulation overhead | Route/ACL/VPN MTU policy, client version, encryption CPU |
| Only large download fails, upload OK | Yes, due to return PMTU | Different LB/backend, server congestion, proxy buffering |
| TCP connection OK, TLS hostname mismatch | Not PMTU evidence | SAN, SNI, chain, trust store |
| UDP/QUIC fails after 30s silence | Uncertain | NAT/conntrack idle timeout, app QUIC idle, firewall |
| Host tcpdump shows IP length 9000 despite link MTU 1500 | Insufficient | GSO/TSO/GRO and pre-segmentation capture |
| Error drops after lowering MTU to 1400 | Possibly related | Altered traffic patterns/ECMP, lower load, other variables; verify via A/B |
| ICMP Frag Needed at router, client sees none | **Strong evidence** of blocked return PMTUD | ICMP rate limit, wrong capture/interface, upstream policy |
| ICMP PTB reaches client yet large packets keep retransmitting | Sender may not apply PMTU | Invalid quoted tuple, OS/policy/PMTU cache, security validation |

**Scientific practice:** hold other variables steady (route, IP/port, request, load, TLS session), vary one factor at a time in lab, and collect packets/counters. If you change MTU while restarting proxies, switching routes, and renewing certs, HTTP recovery **leaves the cause unknown**.

## 17. Five evidence-based diagnostic scenarios

### Scenario A — Tunnel carries only 1450-byte inner packets

**Symptom:** After moving an app onto a VXLAN overlay, small pings are OK; large-payload uploads over the new path time out.

**Observation:** Outer IPv4 underlay MTU 1500, modeled VXLAN overhead 50 bytes; tunnel interface still configured with inner MTU 1500. Large client packets appear at tunnel ingress, outer IP packets fail to forward intact, ICMP Frag Needed appears at one point without reaching the exact sender.

**Tentative conclusion:** Tunnel MTU/PMTUD mismatches the 1500 underlay; 1500 inner IP requires 1550 outer assuming no extra overhead. **Next step:** confirm real overhead, forward/reverse ICMP, tunnel config, and routes; evaluate inner MTU 1450 or design-compliant fixes, testing bidirectional TCP MSS and UDP separately.

### Scenario B — Advertised MSS 1460 yet downloads hang

**Symptom:** HTTP GET returns headers while large bodies hang; uploads from the same client work.

**Observation:** Client SYN advertises MSS 1460. Server→client large-data packets repeat on server egress and vanish past VPN egress; ICMP Frag Needed sent by the tunnel router toward the server is dropped by an upstream firewall. Client still receives small packets.

**Primary hypothesis:** **Server→client** PMTUD is obstructed and the server keeps sending packets unfit for return PMTU. **Test:** capture ICMP on both sides of the firewall, adjust policy to permit essential ICMP errors per least privilege, confirm sender shrinks size and downloads complete. Do not use client→server pings to refute.

### Scenario C — Tcpdump shows 64 KiB packets: is MTU 1500 wrong?

**Symptom:** Engineer sees large TCP packets in a local sender capture and concludes every frame is oversized.

**Observation:** Interface MTU 1500, `ethtool -k` has TSO/GSO enabled; an independent capture past the NIC sees normal sub-MTU TCP/IP packets with no ICMP PTB or fragmentation.

**Conclusion:** "Super-packets" in local capture match **pre-segmentation offload**, not proof of wrong MTU. **Next step:** inspect wire packets where permitted, without changing MTU or disabling production offload based on a local capture.

### Scenario D — IPv6 TCP connect OK, large HTTPS fails

**Symptom:** Only the IPv6 branch over VPN has large-transfer timeouts; IPv4 taking another route works.

**Observation:** Router emits ICMPv6 Packet Too Big Type 2 when outer packets exceed hop MTU. A return-path firewall drops that ICMPv6; TCP retransmissions repeat at the source.

**Tentative conclusion:** Strong evidence for **blocked IPv6 PMTUD**, not a bad TLS certificate. **Next step:** check ICMPv6 type/code policies and quoted packets, confirm source receives PTB and shrinks size, keeping IPv6 operating with valid minimum MTU.

### Scenario E — Changing MTU to 1400 fixes one endpoint, slows another

**Symptom:** Team applied MSS clamp 1360 to all TCP traffic; VPN API recovered yet large LAN backups slowed down.

**Observation:** VPN flows have ~1400 inner path MTU, while direct LAN supports 1500; clamping hit the LAN too. Tunnel PMTUD remains unfixed for UDP/QUIC.

**Conclusion:** Global clamp is too broad; helping one flow does not justify applying it network-wide. **Next step:** scope cleanly to the path/tunnel, recalculate directional overhead and values, fix ICMP PMTUD, and compare before/after throughput and packet rates under approved change/rollback.

## 18. Calculation lab and simulated trace analysis

### Part A — Size calculations

Assume three paths:

| Path | Assumed conditions | Question |
| --- | --- | --- |
| A | IPv4 Ethernet IP MTU 1500, no options | Basic theoretical TCP MSS? ICMP Echo data for 1500 DF? |
| B | PPPoE effective IP MTU 1492, no options | Basic IPv4 TCP MSS? ICMP Echo data? |
| C | VXLAN outer IPv4 IP MTU 1500, 50 B overhead per Section 4.4 | Inner IPv4 MTU? IPv4 TCP MSS? IPv6 TCP MSS? |

**Answers:**

- A: `1500−20−20=1460` bytes TCP data; IPv4 Echo data `1500−20−8=1472`.
- B: `1492−20−20=1452` bytes TCP data; IPv4 Echo data `1492−20−8=1464`.
- C: inner IP MTU `1500−50=1450`; inner IPv4 TCP data `1450−20−20=1410`; inner IPv6 TCP data `1450−40−20=1390`.

These are **minimal calculations without options/extension headers**; real transmissions must account for all overheads and directional paths.

### Part B — Reading a three-point log

Hypothetical dataset, synchronized timestamps (UTC), same TCP connection per NAT mapping:

~~~text
14:00:00.000  CLIENT: SYN MSS 1460 to VIP:443
14:00:00.020  SERVER: SYN/ACK MSS 1460 to client
14:00:00.021  CLIENT: ACK sent, TCP established
14:00:00.100  CLIENT: TLS data packet IPv4 total_length=1500, DF=1
14:00:00.102  TUNNEL-INGRESS: packet length 1500 arrives
14:00:00.103  TUNNEL-ROUTER: next hop effective MTU=1450
14:00:00.104  TUNNEL-ROUTER: ICMP Frag Needed, advertised MTU 1450
14:00:00.106  FIREWALL: DROP inbound ICMP error to CLIENT
14:00:01.120  CLIENT: TCP retransmits large data packet
14:00:03.120  CLIENT: curl TLS handshake timeout
~~~

**Question 1.** Does MSS in both SYNs prove an end-to-end PMTU of 1500?

*Answer:* No. Advertised MSS is the endpoint's receive limit or was altered by a middlebox; a 1450 bottleneck can sit between both ends.

**Question 2.** Why did the TCP handshake succeed while TLS failed?

*Answer:* SYN/SYN-ACK/ACK are small packets; the 1500 DF TLS data packet exceeded MTU 1450 at the tunnel, and the sender missed Frag Needed so it kept sending oversized packets. Check per-hop packets and TLS logs to rule out other hypotheses.

**Question 3.** What should be fixed before trying MSS clamping?

*Answer:* Inspect why ICMP Frag Needed failed to reach the sender, verify routes/ACLs/type-codes, then consider **permitting required ICMP errors** and setting tunnel/underlay MTU properly per design. Clamping can supplement TCP on specific paths, not replace fixing PMTUD for UDP.

**Question 4.** If a local tcpdump data packet displays length 9000 bytes, can you affirm the router received a 9000-byte IP packet?

*Answer:* No. Rule out GSO/TSO/GRO and inspect a capture past segmentation/forwarding gear.

**Question 5.** If a client→server DF ping `-s 1422` succeeds, does that prove server→client 1450 TCP packets always pass?

*Answer:* No. Echo and TCP can follow different policies/ECMP, server→client has its own PMTU, and ICMP Echo replies may differ in size/route. Measure the exact direction with app packets/captures.

**Question 6.** When a large download response fails, which SYN's MSS must be checked?

*Answer:* The MSS **advertised by the client in SYN** tells the server the TCP data limit to send back to the client; meanwhile the server must also respect server→client PMTU and data-packet overhead.

**Question 7.** Why is the absence of ICMP PTB in a client capture **insufficient** to prove the router didn't emit it?

*Answer:* The notice may be blocked before the client, rate-limited, missing data, or missed by wrong interface/namespace/filter/time window. Capture at router, firewall, and client to correlate.

**Question 8.** One HTTPS endpoint returns hostname mismatch, while another has TCP retransmissions on large packets. Should both be called "MTU bugs"?

*Answer:* No. Hostname mismatch belongs to TLS identity/SAN/SNI; large-packet retransmissions **may** be PMTU, requiring packet-length/ICMP/path evidence.

**Question 9.** If tunnel MTU is 1420 and server advertises MSS 1460, should you immediately lower the **Ethernet interface MTU of all clients** to 1420?

*Answer:** No. Check which routes use the tunnel, actual overhead, tunnel interface MTU, and PMTUD capability. Setting a global value slows non-tunneled flows and leaves UDP/QUIC unaddressed.

**Question 10.** Does MSS clamping directly affect UDP/QUIC packet size?

*Answer:* No. MSS is a TCP option in SYN; UDP/QUIC have their own packetization/PMTU policies.

## 19. Pre- and post-change verification workflow

~~~mermaid
flowchart TD
    A["Service fails on large packets/data"] --> B["Pin app/source, DNS IP, route, IPv4/IPv6, proxy"]
    B --> C["Read interface MTUs and tunnel overhead/path"]
    C --> D["Capture SYN/SYN-ACK; record MSS per direction"]
    D --> E["Measure DF packets, IP lengths, and ICMP Frag Needed/PTB"]
    E --> F{"Size bottleneck and obstructed ICMP?"}
    F -->|"Yes"| G["Pinpoint hop, permit valid ICMP / fix tunnel MTU via change"]
    F -->|"Unclear"| H["Check ACL, loss, ECMP, server queue, offload/capture"]
    G --> I["If needed: scope MSS clamp to flow/direction, not blanket"]
    H --> J["Test further on both ends and app layer"]
    I --> K["A/B test TCP/TLS/HTTP, UDP/QUIC, load, and return path"]
    J --> K
    K --> L["Record evidence, rollback, monitor recurrence"]
~~~

### Operational checklist

1. **Identify flow:** source host/pod/namespace, real IP/port, IPv4/IPv6, SNI and proxy/LB, timestamp, and request ID.
2. **Record baseline:** connection success, TLS errors, HTTP/QUIC timeouts, RTT/retrans/loss, throughput, request/response sizes, and load.
3. **Read MTU at right layer:** physical, VLAN/PPPoE, VPN/tunnel, overlay, node/pod; compute overhead along real path.
4. **Read bidirectional MSS:** SYN at client/server, SYN/ACK on both sides of gateway; is any MSS clamp already active?
5. **Compare packet lengths:** IPv4 total length / IPv6 packet size, DF/fragmentation, ICMP type/code, and path MTU cache.
6. **Pinpoint bottleneck:** tunnel/router/firewall ingress/egress; does ICMP Frag Needed/PTB originate and reach the exact source?
7. **Avoid offload traps:** capture pre/post segmentation, inspect TSO/GSO/GRO, NAT, and encapsulation at capture point.
8. **Rule out other causes:** ACLs, asymmetric routes, ECMP, TCP receive window, packet loss, CPU/backend, TLS cert/HTTP.
9. **Propose scoped change:** restore proper PMTUD, adjust tunnel/underlay MTU or MSS clamp where fit; approval and rollback.
10. **Re-test:** from the **exact source** and flow, test small/large packets both ways, TCP upload/download, TLS/HTTP, UDP/QUIC if applicable; monitor packet loss and performance.

### Incident report and conclusion template

~~~text
Incident ID / UTC timestamp / clock source and uncertainty:
Application, service/hostname, source host/pod, namespace, src IP:port:
Selected DNS A/AAAA target, dst IP:port, SNI, proxy/LB:
IPv4/IPv6, VRF/VPN/tunnel, forward and return routes:
Interface MTUs, tunnel encapsulation, and computed overhead:
Expected PMTU from topology, actual PMTUD metrics, per-hop conditions:
Client SYN MSS (pre/post middlebox):
Server SYN/ACK MSS (pre/post middlebox):
Actual TCP packet IP total length (note capture point / offload):
ICMP Frag Needed / ICMPv6 Packet Too Big: type/code/MTU/quoted tuple:
Did ICMP appear at router? firewall? did source receive and apply it?:
IPv4 DF ping payload size and results/limitations:
IPv6 probe/tracepath and measurement limitations:
TCP retrans/RTO, socket mss/pmtu, NIC counters, app TLS/HTTP logs:
Small vs. large packets, upload vs. download, IPv4 vs. IPv6 outcomes:
Competing hypotheses and supporting/refuting evidence:
Proposed change, scope, risk, approver, rollback:
Before/after comparison under equal conditions, TCP/TLS/HTTP + UDP/QUIC:
Conclusion, confidence level, monitoring items, and verifier:
~~~

### Grounded short report

> **Symptom:** VPN client calls HTTPS TCP/443 cleanly for small responses, yet multiple large downloads time out. DNS, SYN/SYN-ACK/ACK, and TLS certificate verification were checked separately; part of the data responses hit TCP retransmissions.
>
> **Evidence:** The overlay tunnel along server→client has an inner PMTU of ~1450; the server emits DF IPv4 packets with total length 1500. A router near the tunnel logs ICMP Fragmentation Needed advertising MTU 1450; a firewall on the ICMP return path to the server has a matching drop rule. Server captures show no ICMP; large packets keep retransmitting. Small packets on the same flow succeed.
>
> **Tentative conclusion:** Data strongly matches **PMTUD obstructed in the server→client direction**, not a DNS or TCP handshake fault. Confirm timestamps/tuples at each point and verify underlay/overlay routes before finalizing root cause.
>
> **Controlled option:** Evaluate permitting valid ICMP Frag Needed under least-privilege policy and adjusting tunnel MTU per design if truly needed; narrowly scoped MSS clamping is an option for TCP only. Post-change, re-measure download/upload, SYN MSS, ICMP, UDP/QUIC, TLS/HTTP, and throughput impact.

## 20. Key takeaways

**MTU is the IP packet size limit at one link; PMTU is the limit along a one-way path; MSS is the TCP data size advertised by the receiver in SYN.** The three are related yet **not identical**. DF `ping` tests IPv4 packet size for one probe type; it cannot replace MSS in TCP SYN, real in-path packet lengths, or ICMP Fragmentation Needed/IPv6 Packet Too Big analysis. TCP handshaking succeeding while large transfers hang **may** be a PMTU black hole, not immediate final proof.

Remember the sequence: **identify source/route → measure interface/tunnel MTU and overhead → read bidirectional MSS → observe IP packet length/DF/ICMP PTB at boundaries → rule out offload, ACLs, routing, and other TCP/app faults → only then apply scoped PMTUD/MTU/MSS adjustments and re-verify TCP, TLS, HTTP, and UDP/QUIC**. This isolates causes by measurement instead of lowering MTUs network-wide on gut feeling.
