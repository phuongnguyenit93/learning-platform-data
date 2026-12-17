# Distinguishing Interface MTU, Path MTU, and TCP MSS

## Learning Objectives

After this lesson, you can:

- Clearly explain the differences between **network interface MTU**, **Path MTU (PMTU)**, and **TCP Maximum Segment Size (MSS)**, and identify which layer and direction each applies to.
- Calculate IPv4/IPv6 packet sizes and TCP payloads in basic cases; know when `1500 - 20 - 20 = 1460` applies and what its limitations are.
- Describe the **Path MTU Discovery (PMTUD)** mechanism, the role of IPv4 `Fragmentation Needed` and IPv6 `Packet Too Big`, and the **PMTU black hole** phenomenon when feedback messages are blocked.
- Read the TCP SYN/SYN-ACK MSS option, distinguish **advertised MSS** from **actual TCP segment size**; understand that MSS clamping does not change the MTU of all traffic.
- Use Linux/Windows commands, packet captures, DF checks, and application tests to isolate size-related packet drops over Ethernet, VPN, PPPoE, overlays, or cloud paths.
- Avoid jumping to conclusions from ping, traceroute, captures taken before NIC offload, or a single HTTP timeout; document evidence and only make approved configuration changes.

This lesson belongs to the **MTU and Fragmentation** chapter of the **NETWORK_TROUBLESHOOTING** module. The overall goal is to diagnose from symptoms and blast radius through DNS, IP, routing, TCP, TLS, and HTTP using measurement tools, packets, and logs. For MTU/PMTU/MSS, a very common failure is **TCP handshaking succeeding while the application hangs when exchanging large data**. You must determine packet sizes at each path segment rather than assuming every timeout is a firewall issue or lowering MTU system-wide.

> **Example scope:** Names like `api.example.test`, `server.example.test`, addresses in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, timestamps, and logs are illustrative data, not public servers. Only run measurements toward resources you are authorized to test, from the exact failing source network.

## 1. Three quantities: all about size, yet not equivalent

### 1.1. Quick comparison table

| Quantity | Layer/context | Primary meaning | Common confusion |
| --- | --- | --- | --- |
| **Interface MTU** | Network interface at the IP layer, typically expressing the IP packet size limit transmitted on the interface | Maximum IP datagram/packet size that the logical interface is configured to handle on that link | A source NIC MTU of 1500 **does not guarantee** every hop along the path accepts 1500-byte packets. |
| **Path MTU (PMTU)** | IP path from a source to a destination, at a specific time and routing context | Maximum IP packet size that can traverse the entire path **without fragmentation along the way** | PMTU can be lower than source MTU; forward and return directions may differ. |
| **TCP MSS** | TCP, advertised in SYN via the TCP MSS option | Limit on the number of bytes of **TCP data payload** one end is willing to receive in each TCP segment | MSS **excludes** IP/TCP headers, is not MTU, and the two directions can have different MSS values. |

Calculations in this lesson primarily consider **IP-layer MTU**. For instance, Ethernet commonly allows a 1500-byte IP packet; this value **excludes** the Ethernet header, FCS, and other Layer 2 framing details. VLAN tags, physical links, and switch frame-size requirements can matter, but you must not arbitrarily add 14 or 18 bytes into a TCP MSS calculation. A tunnel, PPPoE, or overlay interface may configure an IP MTU different from the physical NIC.

### 1.2. Visualizing along a path

```text
Client                                        Server
  |
  | NIC eth0: MTU 1500
  v
Router A: IP MTU 1500
  |
  v
VPN/tunnel: usable inner IP MTU 1440  <-- illustrative "bottleneck"
  |
  v
Router B: IP MTU 1500
  |
  v
Server NIC: MTU 1500

Path MTU in Client -> Server direction: may be 1440 bytes
Client/Server TCP MSS: advertised during handshake, computed per each side's conditions
```

If all real hops can forward at most 1440-byte IP packets without fragmentation, then PMTU in that direction is **1440** even though both endpoint NICs show `mtu 1500`. If the return path goes through a different tunnel, **Server → Client PMTU may differ**. The number 1440 here only illustrates an assumed tunnel overhead; actual overhead depends on IP version, VPN mode, GRE/IPsec/VXLAN/UDP encapsulation, VLANs, and options.

### 1.3. The right question for each metric

- **Interface MTU:** "What limit is configured on interface `tun0`, `eth0`, `ens5`, or `veth...`? If a packet is too large, how does the sending point handle it?"
- **PMTU:** "From this source IP/VRF/namespace to this destination IP, what is the maximum IP packet that can arrive without IP fragmentation?"
- **TCP MSS:** "In this TCP data direction, what MSS did the receiver advertise in SYN/SYN-ACK? How much payload does the sender actually transmit, and what other PMTU/path limits apply?"

You cannot deduce the entire PMTU accurately from `ip link show` alone, nor can you deduce exact interface MTU configuration by looking at a single MSS value.

## 2. Size calculations: IP packet, TCP segment, and headers

### 2.1. IPv4 Ethernet MTU 1500 example

With IPv4 **and no IP options**, the IPv4 header has a minimum size of **20 bytes**. A basic TCP header without options is **20 bytes**.

```text
IPv4 packet / L3 MTU  = 1500 bytes
IPv4 header           =   20 bytes
TCP header            =   20 bytes
----------------------------------
TCP data payload      = 1460 bytes
```

Formula for the **basic case**:

```text
TCP payload limit on this packet
  = IP MTU - actual IP header length - actual TCP header length

1500 - 20 - 20 = 1460 bytes (IPv4, no IP/TCP options)
```

This is the origin of the **MSS 1460** figure commonly seen on TCP/IPv4 connections over a 1500-byte interface. However, the MSS option in SYN represents the **TCP data** limit the receiver accepts; the SYN packet also carries options such as MSS, SACK permitted, Window Scale, and Timestamps. Options inside subsequent data-carrying TCP segments can also make the TCP header longer than 20 bytes.

For example, if an actual data segment has a 32-byte TCP header due to options, then for the total IP packet not to exceed MTU 1500, the actual maximum payload in that packet (assuming a 20-byte IPv4 header) is **1448 bytes**:

```text
1500 - 20 (IPv4) - 32 (actual TCP header) = 1448
```

Therefore, **SYN advertising MSS 1460 does not mean every data packet carries exactly 1460 bytes**. The sender must satisfy the peer's MSS, PMTU, actual headers, and congestion/flow control mechanisms.

### 2.2. IPv6 MTU 1500

IPv6 has a basic header of **40 bytes** (when there are no extension headers) and a basic TCP header of 20 bytes:

```text
IPv6 packet / L3 MTU  = 1500 bytes
IPv6 base header      =   40 bytes
TCP header            =   20 bytes
----------------------------------
TCP data payload      = 1440 bytes
```

At the same 1500 MTU, **basic TCP MSS on IPv6 is typically 1440**, 20 bytes lower than IPv4 because the base IPv6 header is longer. IPv6 extension headers and TCP options reduce the actual packet payload limit further; the numbers above are **baseline calculated values**, not fixed limits for every packet.

### 2.3. Common calculation table

Assuming no IPv4 options, IPv6 extension headers, or TCP options in data packets:

| L3 MTU used for calculation | Basic max IPv4 TCP payload | Basic max IPv6 TCP payload | Illustrative context |
| ---: | ---: | ---: | --- |
| 1500 | 1460 | 1440 | Common Ethernet IP MTU. |
| 1492 | 1452 | 1432 | Common PPPoE IP MTU; verify actual configuration. |
| 1440 | 1400 | 1380 | Assumed inner IP packet limit inside a tunnel. |
| 1400 | 1360 | 1340 | A smaller configured overlay or tunnel path. |
| 1280 | 1240 | 1220 | 1280-byte IP packet MTU case; minimum required MTU for IPv6. |

**Do not automatically infer backward that MSS 1400 means tunnel overhead is definitely 60 bytes**: MSS may be clamped by policy, the sender may advertise less than physical conditions allow, or TCP/IP headers/options and routes may differ. The table is only a baseline formula used to **form hypotheses and verify them**.

### 2.4. IP fragmentation vs. TCP segmentation

- **TCP segmentation:** TCP splits a byte stream into segments whose payload size fits MSS, PMTU, and sending limits. Each segment has a TCP header; this is normal TCP operation.
- **IP fragmentation:** An **IP datagram** is split into multiple IP fragments to fit link limits (in IPv4 when permitted, or in IPv6 at the source via the IPv6 Fragment Header). Fragments belonging to the same datagram must be reassembled before the receiver processes the original content.
- **NIC segmentation offload (TSO/GSO):** The OS can pass a large logical buffer/packet down to the NIC, and the NIC splits it for transmission. A capture on the host before offload may show an `IP length` larger than the MTU even though **on the wire** packets were properly split.

Thus, seeing "64 KiB TCP data" in `tcpdump` on a host with TSO/GSO **does not immediately prove IP fragmentation or misconfigured jumbo frames**. You must check the capture point, offload settings, packets on the wire/at the peer, and actual fragmentation flags.

## 3. How is TCP MSS advertised and which direction does it apply to?

### 3.1. MSS appears in SYN and SYN-ACK

An illustrative handshake:

```text
Client                                        Server
   |------- SYN, MSS=1460 ------------------->|
   |<------ SYN-ACK, MSS=1400 ----------------|
   |------- ACK ----------------------------->|

Client advertises MSS=1460:
  "I (client) want to receive at most 1460 bytes of TCP data per segment."

Server advertises MSS=1400:
  "I (server) want to receive at most 1400 bytes of TCP data per segment."
```

MSS is **information advertised by the receiver to the opposite sender**, not "both sides agreeing on a single MSS" like a symmetric parameter. Therefore:

- When **Client → Server** sends data, the client must respect **the MSS advertised by the server** as well as the client's own PMTU/sending-path capability.
- When **Server → Client** sends data, the server must respect **the MSS advertised by the client** as well as the server's own PMTU/sending-path capability.
- MSS is also affected by other TCP mechanisms such as congestion window, receiver window, TSO/GSO, TCP options, and packetization; **an MSS value does not force the sender to emit segments with a payload equal to it**.

In the example, the server advertising 1400 could be due to a smaller interface MTU, socket configuration, or **MSS clamping** on an intermediate device. Do not infer from MSS alone that it is a measured PMTU.

### 3.2. How the sender actually picks payload across multiple limits

Approximate mental model:

```text
TCP payload size of an outgoing IP packet
  <= min(
       MSS advertised by the receiver,
       current PMTU - actual IPv4/IPv6 header - actual TCP header,
       sending limit consistent with TCP state at that moment
     )
```

More precisely, the sender must **simultaneously** satisfy all limits, not necessarily following a single linear inequality between MSS and PMTU if headers/options change. The `advmss` value in a route/socket is a system parameter that can influence **MSS advertisement**; it is not a direct PMTU measurement.

### 3.3. MSS clamping on routers/VPN gateways

**MSS clamping** is a mechanism where an intermediate device modifies the **TCP MSS option in passing SYN/SYN-ACK** packets so endpoints advertise a limit appropriate for a tunnel/encapsulation path. Example:

```text
Client SYN MSS=1460
        |
        v
VPN gateway knows usable inner packet path is ~1440
        |
        +----> forwards SYN with MSS clamped to max 1400 (basic IPv4)
        |
        v
Server receives SYN MSS=1400
        |
        +----> when sending TCP data to client, does not send TCP payload
               exceeding the MSS the server observed in SYN
```

**Which direction is affected matters greatly.** If the gateway modifies the client's MSS in SYN, it primarily changes the TCP data size the **server sends back to the client**. To control the Client → Server direction as well, check the MSS value in SYN-ACK received by the client and how the gateway handles both directions. Devices may compute clamping automatically from route PMTU or use a fixed value; you must know the actual policy and NAT/tunnel behavior.

MSS clamping **does not change interface MTU**, does not "raise" PMTU, and does not automatically solve UDP/QUIC, DNS over UDP, ICMP, or any other IP packets. It can mitigate risk for TCP when PMTUD is impaired, but **is not a substitute** for handling ICMP Packet Too Big/Fragmentation Needed and inconsistent path MTUs.

## 4. Path MTU: why does it differ from the source machine's MTU?

### 4.1. Defined by route and direction

In practice, **Path MTU** is the unfragmented IP packet size limit across the **hops of a specific path**. On a stable path, it is bounded by the link with the lowest usable MTU. However, "lowest" must be understood in the proper scope:

- Source IP, IPv4/IPv6 destination, interface, VRF, policy routing, network namespace, and selected VPN.
- Tunnel overlays or encapsulation that add overhead.
- ECMP/load balancing may pick paths per flow and shift when hashes/routes change.
- **Client → Server** and **Server → Client** paths may differ in MTU, firewalls, and routes.
- Routes/MTU change during VPN failover, ISP switches, backend changes, or reconfiguration.

**The client's interface MTU does not describe the entire path.** A machine with `eth0 mtu 1500` may send through `tun0 mtu 1400`; an application running in a pod has a veth MTU different from the node NIC; an L2 jumbo MTU of 9000 only helps when the **entire required path** supports it. Cloud virtual NIC jumbo support does not prove a VPN/Internet path supports jumbo frames.

### 4.2. Bottleneck model across a tunnel

Suppose the outer IP path has a **1500-byte** limit. A tunnel adds **60 bytes of total encapsulation overhead** to an inner IP packet. The estimate is:

```text
Usable outer PMTU = 1500 bytes
Encapsulation     =   60 bytes (assumed, must be measured)
-----------------------------------------------
Inner IP PMTU     = 1440 bytes

Basic IPv4 MSS    = 1440 - 20 - 20 = 1400 bytes
Basic IPv6 MSS    = 1440 - 40 - 20 = 1380 bytes
```

The overhead here is **a calculation assumption**, not a fixed constant for IPsec/WireGuard/GRE/VXLAN. Headers/tags, outer IP type, padding, security features, options, and modes all affect size. When a VPN path fragments at the outer layer, calculating effective inner PMTU must rely on the tunnel implementation and real measurements rather than subtracting a rule-of-thumb constant.

**Common mistake:** configuring `eth0 mtu 1500`, seeing TCP/443 handshake succeed, and concluding the path has no MTU issues. Small SYN packets can pass through a 1440 tunnel normally; packets containing large data can hit the bottleneck.

## 5. PMTUD: how does the path signal that a packet is too large?

### 5.1. IPv4 Path MTU Discovery

In traditional IPv4 PMTUD, the sender sets the **DF (Don't Fragment)** flag on IP datagrams when router fragmentation must be avoided. If a router at a hop cannot forward a packet because it exceeds the outgoing interface MTU, the router can drop the packet and send back to the source:

- **ICMPv4 Destination Unreachable**
- **Type 3, Code 4: Fragmentation Needed (and DF set)**
- Possibly including **Next-Hop MTU** in supported formats.

```text
Client IPv4                            Tunnel router              Server
   |----- IPv4 length=1500, DF=1 --------->|
   |                                      |  inner path MTU=1440
   |<---- ICMP Type 3 Code 4, MTU=1440 ---|
   |
   +--> Sender updates PMTU estimate, reduces size of subsequent packets
   |
   |----- IPv4 length <=1440, DF=1 ---------------------->|
```

Receiving the right ICMP message **is not enough** if the source refuses or fails to process it due to policy/validation. Do not resend oversized packets by "just clearing DF" as a default fix: IPv4 fragmentation increases the risk of lost fragments as well as security, reassembly, and performance issues, especially with VPNs or firewalls.

**Not every ICMP Destination Unreachable is an MTU error.** Read the exact Type/Code and quoted original packet fields to match the flow, rather than stopping at the word "unreachable".

### 5.2. IPv6 PMTUD and Packet Too Big

**IPv6 routers do not fragment packets in transit.** When an IPv6 packet is too large to forward, the router returns:

- **ICMPv6 Packet Too Big, Type 2**
- MTU information for the relevant next hop, helping the source adjust.

```text
Client IPv6                           Low-MTU router
   |------ IPv6 packet too large --------->|
   |<----- ICMPv6 Packet Too Big ----------|
   |----- smaller IPv6 packet -------------------> Server
```

An IPv6 source can use a Fragment Header when needed, but **intermediate routers do not perform IPv6 fragmentation**. IPv6 links must support a minimum MTU of **1280 bytes** per protocol rules; any physical path not supporting that size must handle it appropriately at the layer below. Do not set `MTU 576` on an IPv6 interface just to try to dodge errors.

**Blocking all ICMPv6 typically breaks foundational features**, including PMTUD. Allow valid ICMPv6 Packet Too Big per security policy with appropriate logging; this does not mean opening all ICMP from arbitrary untrusted sources.

### 5.3. PMTU black hole

A "PMTU black hole" typically refers to a scenario where packets exceeding PMTU are dropped **yet the size-reduction notification does not arrive or is not processed**. Result:

```text
SYN, SYN-ACK, ACK: small  ------------------------------> passes
Small HTTP request / small TLS ClientHello -------------> may pass
Large data (large TCP segment/IP packet) ----X----------> dropped
ICMP Fragmentation Needed / Packet Too Big --X----------> source does not receive
TCP retransmits the same oversized packet ---X----------> still dropped
Application waits -> timeout, stall, sometimes reset from another layer
```

Places that can block notifications: host firewall, cloud security policy, router ACL, VPN/NAT, ICMP rate-limiting, or the source rejecting mismatched ICMP. ICMP may also be absent because a device does not emit it, a tunnel handles it differently, or telemetry is missing. **Not seeing ICMP in a capture does not prove a firewall blocked ICMP.**

Mechanisms such as **Packetization Layer PMTUD (PLPMTUD)** can attempt to adjust size using transport/application-layer feedback instead of relying solely on traditional ICMP. A TCP stack or modern UDP protocol (e.g., QUIC) may use its own size-discovery mechanism depending on implementation; do not assume every OS or application has identical probing behavior.

### 5.4. PMTU changes and caching

Operating systems can cache PMTU information per route/destination/flow for a period of time. Consequently:

- After a VPN incident or route failover, new results may differ from earlier ones.
- An older process/socket may hold different path info than a new connection.
- Restarting an app may change symptoms yet **does not prove the app is the cause**.
- Probe timestamps, routes, ICMP policies, source/destination addresses, and IP family must be saved alongside results.
- Do not flush all route/PMTU caches while gathering evidence unless conducting a controlled change test.

## 6. Common symptoms when MTU limits are violated

| Symptom | Why suspect PMTU/MSS? | Other causes to rule out |
| --- | --- | --- |
| TCP SYN/SYN-ACK succeeds, HTTPS loads small pages, but large file downloads hang. | Small packets pass, large data packets may be dropped. | Slow server processing, TCP flow/congestion, disk, proxy buffer, app, HTTP timeout. |
| SSH login works, but copying large data over SSH/SFTP stalls. | Session setup and interactive traffic are smaller than bulk transfers. | Storage, window/flow control, CPU, encryption load, firewall idle timeout. |
| Fails only for VPN clients; same API over LAN works. | Encapsulation lowers inner PMTU; path/ICMP policies differ. | Split-view DNS, VPN ACL/NAT; MTU is one of several hypotheses. |
| IPv4 is stable, IPv6 sometimes hangs on large responses. | IPv6 PMTU and ICMPv6 PTB handling differ from IPv4. | IPv6 routing, security policy, AAAA DNS, listener, NAT64/proxy. |
| QUIC/UDP/443 performs poorly while TCP HTTPS remains fine. | Large UDP datagrams and path MTU/PMTUD differ; **TCP MSS clamping does not apply to QUIC**. | UDP firewall, QUIC listener, version, NAT state, load balancing, protocol fallback. |
| UDP DNS A queries succeed, large DNSSEC records hit timeout/TC. | UDP/EDNS size, fragmentation/PMTU/TCP fallback. | DNSSEC chain, resolver policy, authoritative/upstream, TCP/53 ACL. |
| One backend IP works, another fails under the same hostname. | Different path/overlay/MTU/node configuration. | Backend process, TLS certificate, route, firewall, load balancer. |
| Host capture shows 64 KiB packets while NIC MTU is 1500. | Could be GSO/TSO/GRO/LRO/offload. | No proof yet that 64 KiB packets actually went on the wire. |

A **stronger indicator** is quantitative correlation between **packet size**, failure phase, ICMP PTB/Frag Needed, TCP retransmissions, tunnel traversal, and success/failure across authorized test sizes. Do not declare PMTU the cause simply because "large payloads are slow".

## 7. Verification workflow on Linux

### 7.1. Step 1 — Identify the path and interface in the right context

On the failing client, identify the actual destination IP, timestamp, and interface:

```bash
date --iso-8601=seconds
ip -br addr
ip -d link show
ip -4 route get 203.0.113.20
ip rule show
```

If the connection is IPv6, use `ip -6 route get <actual_destination_IPv6>`. If the application runs inside a container, network namespace, VRF, or VPN, execute commands in that exact context (e.g., inside an authorized pod/container) or clearly note that host results are reference-only.

Read `ip -d link show` output to learn the **MTU of relevant interfaces** (physical NIC, VLAN, `tun`/`wg`/`vxlan`, `veth`, bridge). `ip route get` shows the **expected** routing/source decision; it does not measure full PMTU and does not by itself prove which tunnel packets take in the real datapath.

Check network counters before testing:

```bash
ip -s link show dev eth0
```

NIC RX/TX drops/errors counters aid link troubleshooting, though they usually **do not categorize PMTU causes**. Likewise, the MTU printed by `ip link` does not mean the next router supports that exact value.

### 7.2. Step 2 — Use `tracepath` as a probe

Many Linux systems include `tracepath`:

```bash
tracepath -n 203.0.113.20
```

`tracepath` can report `pmtu` estimates across segments based on its mechanism. However, the tool may use UDP and depends on ICMP/ICMPv6 responses, routing, and filters. Limitations:

- **No output does not mean no PMTU limit exists.**
- The PMTU observed applies to `tracepath` probes and is not guaranteed to share the same ECMP route as the application's TCP/443 traffic.
- VPNs, proxies, NAT, ICMP filtering, or routers not returning Time Exceeded produce incomplete output.
- When a server only replies to a specific protocol, UDP probe results do not replace testing application requests.

Record the command, source, timestamp, full output, and non-responding hops. Do not generate frequent dense probe bursts without authorization.

### 7.3. Step 3 — Use IPv4 DF ping to test sizes

On Linux, `ping` has the PMTU discovery option `-M do` (verify version/OS). With IPv4 and assuming a 20-byte IP header and 8-byte ICMP Echo header:

```text
IPv4 total length = 20 (IPv4) + 8 (ICMP Echo) + ping -s payload
                   = 28 + payload bytes
```

Example testing up to a 1500-byte IPv4 packet from an authorized source:

```bash
ping -4 -M do -c 2 -W 2 -s 1472 203.0.113.20
```

Because `1472 + 28 = 1500`. To test a 1440-byte IP packet limit:

```bash
ping -4 -M do -c 2 -W 2 -s 1412 203.0.113.20
```

Because `1412 + 28 = 1440`. Run **stepped small-packet-count tests up/down**, recording the largest size with a **valid Echo Reply** and any `Frag needed and DF set` or `local error: message too long` messages when present.

**Important limitations:**

- `ping` succeeding at payload 1412 proves an **ICMP Echo round trip** at that size during that test; it does not prove TCP/443 or every hop/flow has a PMTU of exactly 1440.
- `ping` failing may be due to ICMP Echo/reply policy, rate limits, return path, routing, or a host that does not reply to ping. **Do not automatically attribute failure to MTU.**
- `Message too long` from the local stack may reflect a PMTU/MTU already known at the sender rather than an ICMP message returned by a router during that test.
- The failing target may only break in the **Server → Client direction** when the server sends large data, while client-originated pings do not simulate the same path and payload type.
- If the network restricts ICMP Echo, use authorized application traffic and per-hop logs/PCAPs instead of repeatedly ramping up ping.

**Do not assume** every system allows sending 1500-byte DF pings over a small-MTU path; the test may error out immediately, which is useful information, but keep probe counts and rates bounded.

### 7.4. Step 4 — IPv6 probes

In IPv6, the minimum base header is 40 bytes and the ICMPv6 Echo header is 8 bytes:

```text
Basic IPv6 packet size = 40 + 8 + ICMPv6 Echo payload
Example: 40 + 8 + 1452 = 1500 bytes
```

A test if supported by the system:

```bash
ping -6 -c 2 -W 2 -s 1452 <authorized_destination_IPv6>
```

Specify the actual IPv6 address in practice and avoid treating placeholders as literal shell commands. On some Linux `ping` builds, other PMTU discovery flags exist for IPv6; check `ping --help` or the manual on the host being used. **Do not assume IPv6 routers fragment oversized packets like IPv4.** When encountering ICMPv6 `Packet Too Big`, verify the reported MTU and actual source.

To test a path with a 1280 threshold, the ICMPv6 Echo payload for a 1280-byte IP packet without extension headers is **1232 bytes** (`1280 - 40 - 8`). However, IPv6 ping failure can also be caused by ICMP policy rather than PMTU.

### 7.5. Step 5 — Correlate TCP sockets and MSS

After confirming a TCP connection exists:

```bash
ss -tin
```

Depending on kernel, socket state, and `ss` version, output may show fields like `mss`, `pmtu`, `advmss`, `rcvmss`, `rtt`, `retrans`, and `cwnd`. **Do not assume every field is always present** and **do not treat `advmss` as a measured PMTU value**. Filter/match the exact socket by source/destination:port, especially if the host has many concurrent connections.

To observe advertised MSS in the handshake, capture **SYN and SYN-ACK** of a new connection. A capture started after the handshake generally lacks the TCP MSS option. Note that the MSS option can be modified by an intermediate firewall/router; to see who modified it, compare values on **both sides of the suspected device** rather than reading only a client PCAP.

## 8. Checking on Windows

### 8.1. Reading MTU and interfaces

Read-only PowerShell:

```powershell
Get-Date -Format o
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtuBytes, ConnectionState

Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
```

`NlMtuBytes` describes the MTU configured for the IP interface context; it is not a complete PMTU measurement. A machine with VPN adapters, Hyper-V vSwitches, or multiple interfaces requires identifying the **actual route and source interface** used by the application.

An equivalent legacy command can be helpful:

```cmd
netsh interface ipv4 show subinterfaces
```

Match the read interface name and MTU against routes/sources. Do not run `netsh interface ... set subinterface ... mtu=...` as a first diagnostic step because it **changes configuration** and affects many applications.

### 8.2. IPv4 ping with DF on Windows

Windows `ping` provides IPv4 options:

```cmd
ping -4 -f -l 1472 -n 2 203.0.113.20
ping -4 -f -l 1412 -n 2 203.0.113.20
```

Here `-f` sets DF for IPv4, `-l` is the number of payload bytes, and `-n` is the echo count. Assuming IPv4 header 20 + ICMP 8, those sizes correspond to 1500-byte and 1440-byte IP packets respectively.

Output like **"Packet needs to be fragmented but DF set"** is a clue about an MTU/PMTU limit along the measured path; however, Windows ping may report timeouts if ICMP is blocked. Do not treat ping figures as final proof of TCP MSS or server data-sending behavior.

### 8.3. Capturing SYN/MSS and ICMP on Windows

Depending on permissions and organizational policy, use an approved capture method (Windows Packet Monitor, Network Monitor/Wireshark equivalent, ETW, or network team tools). Targets to inspect:

- TCP SYN and SYN-ACK with the MSS option, source/destination IPs, and ports.
- If IPv4 DF is used, IP length and ICMP Destination Unreachable/Fragmentation Needed.
- If IPv6, ICMPv6 Packet Too Big.
- Retransmissions of large packets and differences before/after a VPN or LB.

A successful `Test-NetConnection -Port 443` result **only shows TCP connect**, and does not confirm the path has sufficient MTU for large TLS/HTTP responses. If TCP connect succeeds yet `curl.exe`/browsers hang downloading data, continue isolating the exact stage and packet sizes.

## 9. Packet capture: evidence to look for

### 9.1. Selective packet capture

Linux, for example IP `203.0.113.20` and TCP/443:

```bash
date --iso-8601=seconds
sudo tcpdump -i eth0 -nn -tttt -vv -s 0 -c 100 \
  'host 203.0.113.20 and (tcp port 443 or icmp)'
```

`-s 0` can capture full payloads (including sensitive unencrypted data); use only when authorized, limit time/packet count, filter, and redact before sharing. For IPv6, include appropriate capture/filters for **ICMPv6**, not only IPv4 `icmp`.

To see messages related to both ICMPv4 and ICMPv6 where the platform/filter supports it:

```bash
sudo tcpdump -i eth0 -nn -tttt -vv -c 100 \
  'icmp or icmp6 or (host 203.0.113.20 and tcp port 443)'
```

Verify the **exact interface and network namespace used by the application**. Capturing on the wrong interface or filtering only by origin IP when traffic actually passes through an HTTP proxy can lead to a false "no packets" conclusion.

### 9.2. Valuable fields

| Layer | Field | Purpose |
| --- | --- | --- |
| Ethernet/overlay | Interface, VLAN/tunnel, encapsulation | Know whether the packet is on the **inner** or **outer** path. |
| IPv4 | `Total Length`, `DF`, `MF`, fragment offset | Identify packet size and IPv4 fragmentation. |
| IPv6 | Payload Length, Next Header/extension headers | Measure size and determine whether a Fragment Header is present. |
| ICMPv4 | Type 3 Code 4, reported next-hop MTU | Detect IPv4 PMTUD feedback. |
| ICMPv6 | Type 2 Packet Too Big, MTU | Detect IPv6 PMTUD feedback. |
| TCP SYN | MSS option | Value advertised by the receiver in each direction. |
| TCP data | Payload size, retransmissions, ACK/SACK, window | See whether large packets repeat without acknowledgment. |
| NAT/Firewall | Pre/post-NAT 5-tuple, drop/state logs | Prove whether packets stop at an **exact point**. |
| Application | DNS/TCP/TLS/HTTP/gRPC phase, request ID, timeout | Tie packet symptoms to the real user error. |

### 9.3. How to read successful PMTUD evidence

Illustrative hypothetical text PCAP:

```text
10:15:00.001 Client -> Server IPv4 total length 1500, DF
10:15:00.004 Router -> Client ICMP destination unreachable:
                         fragmentation needed, next-hop MTU 1440
10:15:00.010 Client -> Server IPv4 total length 1440, DF
10:15:00.040 Server -> Client ACK / transmission continues
```

The finding here is that the source received useful MTU feedback and **reduced its sending size** for the relevant flow or path. Match the ICMP quoted content to the original packet, valid source, route/timestamp, and check subsequent packets. Do not see a single ICMP MTU=1440 and assign it to every application on the machine.

### 9.4. How to read a PMTU black hole

```text
10:15:00.001 TCP handshake succeeds
10:15:00.100 TCP packet (IP length near 1500, DF) leaves client
10:15:01.100 Same data packet is retransmitted
10:15:03.100 Retransmitted again, no ACK for that data
             No ICMP Frag Needed observed at client capture point
10:15:05.000 Application reports timeout
```

This is a **suspicious indicator**, not yet proof of cause. It could be an overloaded server, random packet loss, stateful/policy firewall drop, receiver window, or another issue. To confirm MTU, compare **failing vs. succeeding sizes**, capture on the limiting hop side, inspect logs/drop reasons, ICMP feedback, and measure against a control path.

### 9.5. IPv4 fragmentation existing does not mean "fixed"

In IPv4 when DF=0, a router may fragment an IP datagram if needed and allowed by policy. The receiver reassembles the entire IP datagram before processing TCP/UDP. Missing fragments can cause the entire datagram to be lost; firewalls, NATs, and load balancers do not necessarily handle fragmented traffic like unfragmented packets. You may see fragment offset > 0 with **no TCP/UDP header in the fragment**; filtering by `tcp port` / `udp port` can miss fragments.

With IPv6, routers do not fragment; only the source can create an IPv6 Fragment Header. Relying on fragmentation as a permanent workaround for all tunnels is usually suboptimal; prioritize proper PMTU/packetization and valid ICMP policies.

### 9.6. Offload causes captures to misrepresent sizes

Common mechanisms:

- **TSO** (TCP Segmentation Offload) and **GSO** allow the kernel/NIC to defer splitting packets.
- **GRO/LRO** can coalesce packets on the receive path before the application/capture sees them.
- **Checksum offload** can make host captures show "incorrect" checksums even though packets on the wire are valid.
- Tunnel offload or virtual switches may present **inner packets** differently from outer packets.

When host `tcpdump` shows `IP length > interface MTU`, check offload settings and capture after segmentation or on the receive side—**do not toggle production offload haphazardly**. If offload must be changed for a control test, require approval, a baseline, and a rollback plan.

## 10. Step-by-step isolation workflow

### Step 1 — State the symptom in application terms

Example:

> "From VPN A, `GET /health` returns 200, while `GET /reports/export` with a large response consistently hangs after TLS handshake; the same endpoint works over LAN. Need to verify whether there is a packet-size threshold on the tunnel and missing PMTUD feedback."

Identify the **exact client, destination, and failing data direction**. For HTTPS, large HTTP responses flow **Server → Client**; running only Client → Server probes may not simulate the failing direction.

### Step 2 — Identify the real IP, route, and all involved interfaces/tunnels

Collect the FQDN, IP chosen by DNS/app, IPv4/IPv6, source IP, VPN/namespace, route/FIB, interface MTUs, and overlay diagram. If NAT is present, obtain pre/post mappings; if there is an HTTP proxy or load balancer, separate into **distinct TCP connections**, each with its own source, PMTU, and MSS.

### Step 3 — Choose small, valid, controlled tests

- Use the real application or an authorized **read-only** request.
- Compare small and large responses on the **same endpoint/route/auth**; do not draw conclusions from two different services.
- Use DF `ping`/tracepath as supporting low-count probes, not replacements for real TCP/UDP measurements.
- Compare VPN and LAN with source and route explicitly documented; two different paths can have different policies, not just different MTUs.

### Step 4 — Compare SYN MSS in both directions

Open a new TCP connection while capturing SYN/SYN-ACK at the client and gateway/tunnel if authorized. Record the **MSS advertised by the client**, **MSS advertised by the server**, whether intermediate MSS clamping occurred, and the **actual size** of data packets. An MSS option of 1460 in SYN does not prove PMTU 1500 in that direction.

### Step 5 — Collect sizes and PTB/Fragmentation Needed feedback

At the large-packet sender and suspected tunnel/router point, capture packets/logs simultaneously:

- Do large packets leave the sender, arrive before the tunnel, exit after the tunnel, and reach the receiver?
- At which point are packets dropped for exceeding MTU, and is ICMP with the right Type/Code generated?
- Does ICMP return to the source and get accepted by the source?
- Does the sender reduce packet size or re-probe?
- Do TCP retransmissions repeat the same oversized packets?

Seeing "no response" on only one side is not enough to prove where drops happen. Check both the forward path **and the ICMP/ACK return path**.

### Step 6 — Distinguish PMTU from other failures

If a packet-size threshold is unclear, examine:

- TCP retransmissions from general congestion/packet loss.
- Socket receive window, congestion window, and slow application reads.
- TLS SNI/certificates, HTTP proxy buffering, backend file IO, timeouts.
- Firewall rules by protocol/port/state, rate limiting, WAF.
- QUIC/UDP listener and policy if HTTP/3 fallback exists.
- DNS/IPv6 path selection or backend IP changing between attempts.

### Step 7 — Test one controlled change once approved

Only after gathering evidence:

- Fix route/tunnel MTU or ICMP PMTUD signaling if policy permits and owners approve.
- Consider MSS clamping **only for TCP flows traversing the tunnel** in the required directions; do not treat clamping as a fix for all UDP traffic.
- Test on a subset of sources/routes or canary; save baseline and define rollback.
- Re-measure the exact failing request, data sizes, retransmissions, PMTU feedback, p95/p99, and other protocols.

**Do not** arbitrarily set low MTU across all NICs/VMs or block all ICMP for security reasons without impact analysis. A config that "makes HTTPS work" while breaking IPv6, QUIC, DNS UDP, or other apps is not a successful fix.

## 11. Scenario A — VPN causes HTTPS to hang only when downloading large content

### 11.1. Initial data

Assume:

- Client `10.20.8.17` connects via VPN A; physical NIC `eth0 MTU 1500`.
- VPN outer path limit is ~1500, assumed encapsulation overhead is 60 bytes, so effective inner PMTU could be around **1440**.
- Accessing `https://api.example.test/health` succeeds, yet downloading a large response from `/reports/export` hangs.
- From the office off-VPN, the same IP/backend and read request work normally.
- A one-sided capture shows large packets retransmitting and no PTB in the captured window.

**Hypothesis:** Inner PMTU is smaller than the payload/packets the sender is trying to transmit, ICMP feedback may not reach the source, or TCP is not adjusting. **Not yet concluded** because Server → Client direction, outer/inner tunnel packets, and application state must be separated.

### 11.2. Controlled size measurement

On a Linux client, illustrative IPv4 DF tests:

```bash
ping -4 -M do -c 2 -W 2 -s 1472 203.0.113.20
ping -4 -M do -c 2 -W 2 -s 1412 203.0.113.20
```

If 1500-byte packets fail with Fragmentation Needed/MTU 1440 while 1440-byte packets receive replies, that **supports** a 1440 threshold for ICMP probes on that path. However, if both simply time out due to Echo filtering, **PMTU remains unverified**. Do not blame a single ping pair alone.

At the same time on the **server/gateway**, capture the **large response** sending direction to see whether data packets are dropped in the tunnel segment or return route. On authorized tunnel endpoints, record inner/outer lengths, counters, and ICMP PTB. Compare TCP MSS in SYN/SYN-ACK seen by server and client to determine whether clamping is active.

### 11.3. How to conclude and remediate

If confirmed that:

1. The outer path cannot carry inner packets larger than 1440 after encapsulation.
2. The sender still transmits datagrams exceeding that limit.
3. Required PTB/Frag Needed is blocked or does not reach the source.
4. Reducing TCP packet size **in a controlled test** allows the large request to complete.

Then there is a basis to propose adjusting tunnel MTU/PMTUD policy or appropriate MSS clamping with the owner. **Do not treat MSS 1400 as a "standard" for all VPNs**: actual numbers must be based on tunnel overhead, IP version, headers, and real flows. After fixing, verify both download/upload, IPv4/IPv6, and TCP/UDP within service scope while preserving normal certificate verification and security policies.

## 12. Scenario B — IPv6 Packet Too Big is blocked

**Assumed context:** An IPv6 client reaches an endpoint via TCP SYN/SYN-ACK. Small requests finish, large responses hang. At a router with a low link MTU, logs show **ICMPv6 Packet Too Big** being generated, yet the sending host does not see this message at the appropriate capture point.

**Analysis:**

- IPv6 routers **do not fragment** oversized datagrams. The sender needs valid MTU info or an appropriate packetization mechanism.
- Overly broad ICMPv6 filtering can cause a black hole. Check rules for **Packet Too Big Type 2**, source/return routes, and firewall/NAT/overlay behavior.
- If the client only sees small TCP packets, observe **server → client**, as that may be the direction emitting large data.
- Use controlled tests and PMTU logs; do not lower IPv6 MTU below the minimum by guesswork.

**A conclusion is only valid after** correlating oversized packet drops at the router, ICMPv6 feedback, and whether the sender reduces packet size. Without that evidence, keep app/TLS/route/ACL hypotheses open.

## 13. Scenario C — TCP MSS clamp helps TCP but QUIC still fails

**Assumed context:** A VPN gateway deploys approved MSS clamping, and large TCP HTTPS downloads work. However, applications using HTTP/3/QUIC over UDP/443 still time out on large datagrams.

**Analysis:**

- The MSS option exists only in **TCP SYN/SYN-ACK**; QUIC runs over **UDP** and has no TCP MSS.
- QUIC uses protocol- and stack-specific packetization/PMTU discovery mechanisms.
- Check whether HTTP/3 is actually negotiated, the UDP/443 path/firewall/NAT, datagram sizes, and QUIC handshake/logs.
- Check tunnel MTU and appropriate ICMP PTB for UDP; do not tweak TCP MSS repeatedly and assume QUIC is addressed.
- Comparing HTTP/2 over TCP/443 with HTTP/3 over UDP/443 is a **two-protocol path comparison**, not automatic proof of a single MTU bug.

**Lesson:** MSS clamping can mask PMTU symptoms on TCP without fixing the network bottleneck for every protocol.

## 14. Scenario D — Jumbo MTU 9000 on one NIC, path is only 1500

**Assumed context:** A source VM sets `MTU 9000` in a LAN/cloud environment supporting jumbo frames on part of the path. Data sent to another subnet/VM traverses a virtual appliance with L3 MTU 1500; large TCP transfers fail or degrade, while same-subnet traffic is fast.

**Analysis:**

- `MTU 9000` on the source NIC **does not give the whole path a PMTU of 9000**.
- Verify the route through the appliance, each hop's interface MTU, encapsulation, and PMTUD feedback.
- When needed, inspect TCP MSS/PMTU estimates, socket metrics, and retransmissions; check whether the sender segments properly to the path limit.
- Do not blindly push `9000` to all devices or drop MTU cluster-wide before identifying the exact segment involved.

**Lesson:** jumbo frames only help if the **relevant path** supports them end-to-end. PMTUD must continue working when traffic leaves a jumbo zone.

## 15. Evidence-based quick decision table

| Observed evidence | Investigation priority | Avoid concluding |
| --- | --- | --- |
| Interface `eth0 MTU 1500`, tunnel `tun0 MTU 1400`. | Whether route/namespace traverses the tunnel; inner/outer MTU. | "PMTU is definitely 1400 for all traffic." |
| TCP SYN MSS 1460, large data times out on VPN. | MSS clamp, PMTUD, actual data packets, data sending direction. | "MSS 1460 is always wrong." |
| Router drops IPv4 DF length 1500 and returns ICMP Type 3 Code 4 MTU 1440. | Whether sender receives it and lowers packet size. | "Router is blocking the app by ACL." |
| IPv6 router emits ICMPv6 Type 2, sender does not see it. | ICMPv6 return path/firewall, PMTUD state. | "Must enable IPv6 fragmentation on router." |
| DF ping 1440 succeeds, 1500 times out with no ICMP. | Size threshold worth investigating; multi-point captures/logs. | "Path MTU is definitely 1440." |
| SYN/ACK succeeds, only large file download hangs. | Server → Client direction, TLS/HTTP data packet lengths, VPN. | "DNS or TCP port 443 is broken." |
| TCP MSS clamp 1400 fixes HTTPS, QUIC still fails. | UDP PMTU/QUIC path/MTU, packet size, ICMP. | "Clamping fixes every protocol." |
| Host PCAP logs TCP packet > MTU. | TSO/GSO/GRO, capture point, and wire packets. | "Host actually emitted an IP packet exceeding MTU." |
| Server sees response go out but client times out. | Return route, MTU/data size threshold, NAT/ACL, and client capture. | "Server never replied." |
| TCP connect works, SSL/TLS verify fails right as cert arrives. | Chain/SNI/trust store and TLS logs; may not be PMTU. | "All TLS errors come from large packets." |
| Only one backend IP fails under the same hostname. | Path, MTU, firewall/route, and app on that exact backend. | "The entire domain has the wrong MTU." |

## 16. MTU/PMTU/MSS incident report template

The YAML template below is **hypothetical data** to help separate observations from hypotheses. In real incidents, substitute logs/captures from authorized systems.

```yaml
incident_id: NET-MTU-20261208-001
title: "VPN A large HTTPS download hangs; suspected Path MTU black hole"
status: "investigating"
scope:
  affected_clients: "VPN A"
  unaffected_comparison: "Office LAN, need to verify same endpoint/IP"
  symptom: "HTTP /health OK; /reports/export hangs on large response"
time_window:
  start: "2026-12-08T10:15:00+07:00"
  end: "2026-12-08T10:22:00+07:00"
  clocks_synchronized: "unverified across all capture points"
flow:
  client_ip: "10.20.8.17"
  fqdn: "api.example.test"
  destination_ip: "203.0.113.20"
  port: 443
  protocol: "TCP"
  ip_family: "IPv4"
  data_direction_of_failure: "suspected Server -> Client; measuring"
interfaces:
  client_physical_mtu: 1500
  vpn_inner_mtu: "not yet verified on actual interface"
  tunnel_outer_path_mtu: "estimated 1500; unverified"
  assumed_encapsulation_overhead: "60 bytes for hypothesis building only"
estimated_path_mtu:
  client_to_server: "unverified"
  server_to_client: "unverified"
tcp_mss:
  client_syn_advertised: "not yet captured from SYN"
  server_synack_advertised: "not yet captured from SYN-ACK"
  clamp_at_vpn: "unverified"
tests:
  - method: "IPv4 ICMP Echo DF, payload 1472 (IP 1500)"
    result: "no real data yet"
  - method: "IPv4 ICMP Echo DF, payload 1412 (IP 1440)"
    result: "no real data yet"
  - method: "HTTPS read-only download"
    result: "large request hangs in hypothetical case"
captures:
  client: "need to capture TCP retransmissions, MSS, and ICMP"
  vpn_gateway_inner: "not yet captured"
  vpn_gateway_outer: "not yet captured"
  server: "not yet captured in large-data direction"
icmp_pmtud:
  ipv4_fragmentation_needed: "unverified whether generated and reaching sender"
  ipv6_packet_too_big: "not applicable to this IPv4 flow"
observed:
  - "Initial TCP/TLS connection succeeds in hypothetical case"
  - "Application shows signs of response-size dependence"
hypotheses:
  - "VPN encapsulation makes PMTU lower than sender expects"
  - "ICMP PMTUD feedback may be dropped along the path"
not_proven:
  - "PMTU of 1440 not yet proven"
  - "Dropping device or direction not yet identified"
  - "Backend/proxy response timeout not yet ruled out"
next_actions:
  - "Compare SYN/SYN-ACK MSS and packet lengths in both directions"
  - "Collect ICMP PTB/Frag Needed, inner/outer tunnel, and NAT/route"
  - "Compare small/large app requests on same endpoint and window"
changes_made: "No changes to MTU, MSS clamp, or firewall"
owner: "Network/VPN team with backend and SRE"
```

Attach real artifacts including **ISO 8601 timestamps with offset**, source/destination and ports, capture point/interface, verbatim error log excerpts, SYN MSS data, PMTU/ICMP reports, and application request results. Restrict raw PCAPs containing sensitive data; do not store tokens, cookies, or user payloads in unauthorized reports.

## 17. Exercises and guided answers

### Exercise A — Distinguishing interface MTU, PMTU, and MSS

**Prompt:** Both client and server have interface MTU 1500. An intermediate path has a tunnel with usable MTU 1440. The client's TCP SYN advertises MSS 1460. Explain whether the three values conflict and which limits need checking.

**Guided answer:** No automatic conflict. Both endpoint interfaces at 1500 can still traverse a path with PMTU 1440. The client advertising MSS 1460 describes the TCP data size **the client receives**, which may exceed the tunnel packet limit if proper PMTU/packetization or clamping is absent. Check data direction, server-advertised MSS, actual IP packet sizes, and PMTUD feedback.

### Exercise B — Basic MSS calculation

**Prompt:** With L3 MTU 1500, no IP extensions/options, and basic 20-byte TCP header, calculate max TCP payload for IPv4 and IPv6.

**Answer:** IPv4: `1500 - 20 - 20 = 1460` bytes. IPv6: `1500 - 40 - 20 = 1440` bytes. This is the baseline calculation; TCP options or IPv6 extension headers can make an actual packet's payload smaller.

### Exercise C — Linux DF ping

**Prompt:** What IPv4 packet size does `ping -4 -M do -s 1472` create without IP options? To test 1440 bytes total, what should `-s` be?

**Answer:** `1472 + 8 + 20 = 1500` bytes. To test 1440 total, use `-s 1412`. You cannot conclude the path definitely has PMTU 1440 solely because one ping size succeeds and another does not answer; distinguish Echo filtering, feedback, and probe paths.

### Exercise D — Bidirectional advertised MSS

**Prompt:** Client SYN advertises MSS 1460, server SYN-ACK advertises MSS 1400. Who must respect the 1400 limit when sending TCP data in which direction?

**Answer:** **Client → Server** must respect the **1400 MSS advertised by the server**, along with other PMTU/header/flow limits. **Server → Client** has a client-advertised limit of **1460**, though the sender must still obey actual PMTU and other limits. MSS is not a "shared 1400 agreement for both directions".

### Exercise E — IPv6 router encounters oversized packet

**Prompt:** An IPv6 router has an outgoing link that cannot carry the current packet size. Should the router fragment it like IPv4?

**Answer:** No. IPv6 routers **do not perform fragmentation in transit**; they must send an appropriate ICMPv6 **Packet Too Big (Type 2)** so the source reduces size or uses source packetization. Check the ICMPv6 return path and PMTUD handling; do not block all ICMPv6.

### Exercise F — Small HTTPS succeeds, large transfer hangs

**Prompt:** On the same HTTPS endpoint, TLS handshake and health check succeed, but a large download over VPN hangs. Can you conclude for certain it is a PMTU black hole?

**Answer:** Not yet. This is a strong lead worth investigating. Collect size threshold, route/tunnel MTU, SYN/SYN-ACK MSS, TCP retransmissions, ICMP Frag Needed/PTB, two-sided captures, and backend/proxy logs. Only if large packets are dropped and feedback does not reach the source is there a basis to confirm a black hole; also rule out app/timeout and congestion.

### Exercise G — PCAP shows packets larger than MTU

**Prompt:** `tcpdump` on a Linux host displays an outgoing TCP packet with `IP length=32000` while NIC MTU is 1500. Did the NIC definitely transmit a frame exceeding MTU?

**Answer:** No. TSO/GSO can produce large packet representations before segmentation, while the NIC transmits multiple valid frames. Check offload/capture point and capture at the peer or post-segmentation, without changing MTU or disabling production offload on guesswork.

### Exercise H — MSS clamping fixes TCP, UDP still times out

**Prompt:** After the gateway clamps TCP MSS, HTTPS over TCP/443 works, but QUIC/UDP/443 still fails on large datagrams. Why?

**Answer:** UDP/QUIC does not use the TCP MSS option. Check PMTU and UDP/QUIC packetization, tunnel MTU, ICMP PTB, UDP firewall/NAT, QUIC handshake, and server support. Do not keep tweaking TCP MSS to fix UDP.

### Exercise I — Jumbo MTU internally

**Prompt:** A VM with MTU 9000 communicates well with a VM in the same subnet, but to another subnet across a 1500-MTU firewall large data fails. Should you configure MTU 9000 on all other VMs?

**Answer:** No. PMTU depends on the path and the smallest-MTU hop; examine route/firewall interfaces, PMTUD feedback, actual TCP payload, and end-to-end jumbo support. Fix the relevant path with owner/approval rather than blindly expanding configuration.

### Exercise J — No ICMP PTB seen in client capture

**Prompt:** A client capture shows TCP retransmissions of large packets but no ICMP Packet Too Big/Fragmentation Needed. The on-call engineer declares "the cloud firewall definitely blocked ICMP".

**Answer:** Insufficient. ICMP might not have been generated by the router, could be filtered at another hop, missed by capture filters/interface, rate-limited, or hit a different source/route. Capture and check logs at the router/tunnel, NAT/return path, and match actual large packets with feedback. Do not open broad rules solely because a message is missing from one PCAP.

## MTU/PMTU/MSS investigation checklist

1. Do you know **which application fails, at which DNS/TCP/TLS/HTTP step, and which data direction** is affected?
2. Have you identified the actual remote IP, IPv4/IPv6, source interface/namespace/VRF, VPN/proxy, and timestamp?
3. Have you separated **interface MTU**, **directional PMTU**, **advertised TCP MSS**, and **actual payload**?
4. Have you checked the MTU of relevant logical interfaces, especially **tunnel/veth/overlay**, not just the physical NIC?
5. When calculating MSS, have you accounted for IPv4/IPv6 IP headers, extensions/options, and actual TCP headers?
6. Have you captured SYN/SYN-ACK to read bidirectional MSS and see if MSS clamping is active?
7. Have you measured the packet-size threshold with **authorized, low-count, read-only** tests and noted ICMP probe limits?
8. For IPv4, have you checked DF and ICMP **Type 3 Code 4 Fragmentation Needed** if present?
9. For IPv6, have you checked **ICMPv6 Type 2 Packet Too Big** without expecting router fragmentation?
10. When seeing retransmissions, have you distinguished PMTU black holes from congestion, policy drops, and app/proxy timeouts?
11. Do you have captures/logs from **both sides of the suspected hop**, comparing inner/outer tunnel, NAT, and ICMP/ACK return paths?
12. Did you account for NIC **TSO/GSO/GRO/checksum offload** when reading unusual packet lengths?
13. For QUIC/UDP or DNS UDP, did you remember **TCP MSS clamping does not apply** and use protocol-valid probes?
14. Before changing MTU/MSS/firewall, do you have owner sign-off, change approval, baseline, scope, rollback, and verification metrics?
15. After the change, did you retest the **exact failing client/request**, small/large loads, relevant IPv4/IPv6 and TCP/UDP flows, and side effects?

## Key Takeaways

**Interface MTU is an interface limit; Path MTU is the limit of a specific IP path; TCP MSS is the TCP data limit advertised by each endpoint during the handshake.** For example, a 1500 interface MTU may advertise a baseline MSS of 1460 for IPv4 or 1440 for IPv6, yet traversing a VPN may leave a usable PMTU of 1440. PMTUD requires IPv4 Fragmentation Needed or IPv6 Packet Too Big to return to the true source; if feedback is lost, small packets can pass while large packets are dropped, creating a **PMTU black hole**. When diagnosing, measure the exact source, route, sizes, bidirectional MSS, and capture points; only modify MTU, MSS clamping, or ICMP policy after gathering evidence and preparing verification/rollback plans.
