# Reading Time Exceeded, Destination Unreachable, and MTU-Related Messages

In **NETWORK_TROUBLESHOOTING**, not every unusual `ping` or `traceroute` result proves the network path is broken. An asterisk `*` may simply mean a router chose not to answer a probe; conversely, an ICMP message carrying **Type/Code** and a quoted original packet can reveal that a router lacks a forwarding route, a filter rejected the packet, or the packet size exceeded the next hop's MTU. This lesson in the **ICMP and Path** chapter teaches you how to interpret these signals as evidence for scoping, rather than treating them as a blanket verdict on the entire connection.

Core topics include **Time Exceeded**, **Destination Unreachable**, and error messages related to **Maximum Transmission Unit (MTU)** in ICMPv4/ICMPv6. We will connect their meaning to TTL/Hop Limit, traceroute, Path MTU Discovery (PMTUD), TCP/TLS/HTTP, firewall logs, and packet captures. The goal is to pinpoint where the fault occurs, in which direction, and under what conditions, instead of changing routing, firewall, or MTU settings by guesswork.

> **On illustrative addresses:** `api.demo.example` is a hypothetical hostname; `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` belong to TEST-NET ranges reserved for documentation; `2001:db8::/32` is reserved for IPv6 examples. Do not run probes across the public Internet toward illustrative addresses. Test only targets and devices you are authorized to inspect, and avoid generating high-rate probe traffic.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **ICMP Echo Reply**, **Time Exceeded**, **Destination Unreachable**, **Fragmentation Needed** (IPv4), and **Packet Too Big** (IPv6).
2. Read **Type/Code** pairs and the quoted original packet inside ICMP messages to determine which flow, protocol, and hop responded.
3. Explain why traceroute uses incrementing TTL/Hop Limit, why multiple hops may display `*`, and why a hop replying with ICMP is not necessarily blocking application traffic.
4. Correlate link/tunnel MTU, the IPv4 **Don't Fragment (DF)** flag, MTU-reporting ICMP messages, and PMTUD; recognize signs of a *PMTU black hole*.
5. Know when to switch probe types from ICMP to UDP/TCP to **test a hypothesis**, while noting that these paths may experience different policies and route selections.
6. Use Linux/Windows tools and Wireshark/tcpdump to gather evidence, then combine it with routing, DNS, TCP, TLS, HTTP, and device logs.
7. Write conclusions scoped to the evidence: what was observed, what remains unknown, and the next measurement.

## 2. What Does ICMP Do in Network Diagnostics?

**Internet Control Message Protocol (ICMP)** carries control signals and error reports for IP. ICMPv4 is encapsulated in IPv4 (protocol number 1); ICMPv6 is encapsulated in IPv6 (next header 58). It is **not** a transport layer replacing TCP/UDP, and many applications still work even when certain Echo probes are blocked.

Message groups to remember:

| Group | Purpose | Common Scenarios |
| --- | --- | --- |
| **Echo Request / Echo Reply** | ICMP-based reachability and RTT probing | `ping` |
| **Time Exceeded** | Packet's TTL/Hop Limit expired along the path, or fragment reassembly timed out per type/code | `traceroute` hop discovery; routing loops |
| **Destination Unreachable** | Packet could not be delivered for a specific reason indicated by the code | Missing route, blocked by policy, closed UDP port |
| **Fragmentation Needed** (ICMPv4) | Router cannot forward a large packet across the next hop when IPv4 DF forbids fragmentation | IPv4 PMTUD, tunnel MTU |
| **Packet Too Big** (ICMPv6) | IPv6 packet exceeds next-hop MTU; router notifies sender to reduce packet size | IPv6 PMTUD and tunneled paths |
| **Parameter Problem** | An issue with a processed IP header/field | Invalid IP packet/header; inspect specific Type/Code |

**Key point:** A successful `ping` only proves Echo received a reply on one path/target at that moment. A failed `ping` may stem from filtered Echo Requests, filtered Echo Replies, timeouts, an unresponsive destination, missing routes, or a busy host. Never use a single ping to declare TCP/443 or HTTPS broken.

### 2.1. An ICMP Error Usually Carries Traces of the Triggering Packet

An ICMP error conveys the fault condition and **quotes the beginning of the original IP packet** so the source host can correlate the error with a running flow or application. In ICMPv4, traditional error messages include the original IP header plus at least 8 bytes of original payload; extended formats may include more. ICMPv6 generally quotes as much of the offending packet as fits within message size limits.

When analyzing a captured packet, record:

- **Source IP of the ICMP message**: the interface/router/host that emitted the reply along the return path; the visible address is not always the interface that received the offending packet.
- **Type and Code**: determine exact semantics, especially because one Type has multiple Codes.
- **MTU field** (if present): the reported next-hop MTU (IPv4 Type 3/Code 4 or IPv6 Type 2).
- **Quoted inner IP header**: source/destination, protocol, remaining TTL/Hop Limit in the original packet, and fragment identifiers when relevant.
- **Quoted UDP/TCP ports or ICMP Echo identifier/sequence** if enough bytes were quoted: links the error to a specific probe.
- **Timestamp, interface, capture location**, and whether NAT or tunnels are involved.

If the quoted portion is missing or NAT rewrote the tuple, do not link an ICMP error to an application request merely because they occurred in the same second.

## 3. ICMPv4 Reference Table: Type and Code

These code pairs are especially helpful when reading logs and Wireshark:

| ICMPv4 Type | Code | Name / Interpretation | Inspection Direction |
| ---: | ---: | --- | --- |
| **0** | 0 | Echo Reply | `ping` response from the observed target/path |
| **8** | 0 | Echo Request | Probe from source |
| **11** | **0** | Time Exceeded: TTL exceeded in transit | Router received a probe whose TTL expired; could be traceroute hop or loop |
| **11** | **1** | Time Exceeded: fragment reassembly time exceeded | A device failed to reassemble all fragments in time; distinct from TTL expiry |
| **3** | **0** | Destination Unreachable: network unreachable | No route to network from the error sender's perspective; check route/policy |
| **3** | **1** | Destination Unreachable: host unreachable | Cannot deliver to host/next hop; may involve neighbor discovery or route |
| **3** | **2** | Destination Unreachable: protocol unreachable | Target does not support the protocol per received message |
| **3** | **3** | Destination Unreachable: port unreachable | Common when a UDP probe hits a host without a listener on that port |
| **3** | **4** | Destination Unreachable: fragmentation needed and DF set | IPv4 packet exceeds next-hop MTU, DF prevents router fragmentation |
| **3** | **9/10/13** | Network/host administratively prohibited, communication administratively prohibited | Check firewall/ACL, rules, and ICMP sender |

These represent **protocol semantics**—not a guarantee that every router, OS, or firewall emits a specific error in every scenario. Many devices **silently drop**, rate-limit ICMP responses, or log them differently. `Host unreachable` alone also does not reveal whether a switch, ARP, host firewall, or an upstream router caused the condition.

### 3.1. IPv4 Time Exceeded Type 11/Code 0

When an IPv4 router forwards a packet, it decrements TTL. If TTL expires before forwarding further, the router drops the packet and typically sends **ICMPv4 Time Exceeded, Type 11/Code 0** back to the source (unless blocked by policy/rate limits). This is the foundation of traceroute.

Hypothetical example:

```text
IP source of ICMP: 192.0.2.1
ICMP type=11, code=0: Time to live exceeded in transit
Quoted packet: 10.24.8.42:45001 -> 198.51.100.20:33435 UDP
```

What is known: the router with ICMP source address `192.0.2.1` signaled TTL expiry for that quoted packet. **What is not known** from this message is that the router drops all TCP/443 traffic or that the next hop is broken.

### 3.2. IPv4 Destination Unreachable Type 3/Code 3

A **UDP**-mode traceroute tool typically sends probes to high UDP destination ports where no application is listening. When a packet reaches the destination host and no listener exists on that port, the host may return **Port Unreachable, Type 3/Code 3**. In this context, it is a **signal that the destination was reached**, not a fault by itself.

Conversely, if you are testing a **real UDP service** on its designated port, Port Unreachable suggests no listener is active or an entity actively refused it. Correlate the ICMP source IP, quoted packet, and logs/ACLs before concluding.

### 3.3. IPv4 Fragmentation Needed Type 3/Code 4

If a router is about to forward an IPv4 packet larger than the egress MTU and the packet carries **DF=1**, it cannot fragment it as it would when DF is unset, so it drops the packet and may return **Type 3/Code 4**. The message may carry **Next-Hop MTU** so the sender can shrink its packets.

Practical limitation: some older devices may omit a useful MTU value, or ICMP may be blocked. When seeing Type 3/Code 4, check the MTU, quoted packet, source/error interface, and timestamp; do not declare "the path is fixed" merely because you lowered an MSS setting temporarily.

## 4. ICMPv6 Reference Table: Differences You Must Remember

ICMPv6 uses a **different Type/Code numbering scheme from ICMPv4**. For instance, Type 3 in ICMPv6 is **Time Exceeded**, not Destination Unreachable as in ICMPv4.

| ICMPv6 Type | Code | Name / Interpretation | Clue |
| ---: | ---: | --- | --- |
| **128** | 0 | Echo Request | `ping -6` |
| **129** | 0 | Echo Reply | Target answers Echo |
| **3** | **0** | Time Exceeded: Hop Limit exceeded in transit | Hop Limit expired along the path |
| **3** | **1** | Time Exceeded: fragment reassembly time exceeded | IPv6 fragments failed to reassemble in time |
| **1** | **0** | Destination Unreachable: no route to destination | Missing route or related routing reason |
| **1** | **1** | Communication administratively prohibited | Rejected by policy at the message sender |
| **1** | **2** | Beyond scope of source address | Source address scope is unsuitable |
| **1** | **3** | Address unreachable | Unable to deliver packet to destination address |
| **1** | **4** | Port unreachable | UDP destination not listening on port, or equivalent case |
| **2** | **0** | Packet Too Big | Packet exceeds egress MTU; contains reported MTU value |
| **4** | varies | Parameter Problem | Problem with the indicated header/field |

**IPv6 routers do not fragment packets in transit.** When a packet is too large, the router sends **Packet Too Big** (if permitted), while the source host is responsible for adjusting packet size and may use an IPv6 Fragment header when needed. IPv6 also relies on ICMPv6 for **Neighbor Discovery** and path functions; blocking all ICMPv6 can severely break IPv6, not merely ping.

### 4.1. Same Word "Unreachable," Completely Different Type

- IPv4 `Destination Unreachable: Type 3`.
- IPv6 `Destination Unreachable: Type 1`.
- IPv4 `Time Exceeded: Type 11`.
- IPv6 `Time Exceeded: Type 3`.
- IPv4 MTU notification: `Type 3/Code 4`.
- IPv6 MTU notification: `Type 2/Code 0`.

When writing Wireshark filters, verify **IPv4 vs. IPv6 first**, or you can easily misread a Type or filter the wrong packets.

## 5. TTL/Hop Limit and the Traceroute Mechanism

`traceroute` does not use a single data protocol. The common mechanism sends probes with **TTL (IPv4)** or **Hop Limit (IPv6)** starting at 1 and incrementing:

1. TTL/Hop Limit = 1: the first router that must forward the probe decrements TTL/Hop Limit and may return Time Exceeded.
2. TTL/Hop Limit = 2: if it passes the first router, the second router may return Time Exceeded.
3. Continues incrementing until the tool observes a signal that it **reached the destination** or hits its max hop/timeout limit.
4. Each line may show multiple probes, each reporting the round-trip **RTT of the ICMP/destination reply**, not "the router's isolated processing delay."

```mermaid
sequenceDiagram
    participant C as Client
    participant R1 as Router R1
    participant R2 as Router R2
    participant S as Server
    C->>R1: Probe TTL=1
    R1-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=2
    R1->>R2: Forward (TTL decremented)
    R2-->>C: ICMP Time Exceeded
    C->>R1: Probe TTL=3
    R1->>R2: Forward
    R2->>S: Deliver
    S-->>C: Echo Reply / Port Unreachable / TCP reply depending on probe type
```

**Common traceroute variants by platform:**

| Tool / Mode | Outbound Probe | Possible Signal Recognizing Destination |
| --- | --- | --- |
| Common default Linux `traceroute` | UDP to high port range (build-dependent) | ICMPv4 Port Unreachable or matching termination signal |
| Linux `traceroute -I` | ICMP Echo | ICMP Echo Reply |
| Linux `traceroute -T -p 443` | TCP probe to port 443 | TCP SYN-ACK/RST or appropriate reply per tool |
| Windows `tracert` | ICMP Echo with incrementing TTL/Hop Limit | Echo Reply |
| Linux `tracepath` | Typically uses UDP and socket error handling to probe path/PMTU | Kernel-reported ICMP/errors, OS-dependent |

Each probe type may match **different firewall rules, ECMP hashes, NAT mappings, and QoS policies**. TCP traceroute to port 443 is closer to an HTTPS flow than default UDP traceroute, yet still not equivalent to a full TLS/HTTP session. If a proxy is used, real HTTP application tests may traverse a different path than direct IP probes.

## 6. Reading Traceroute Output: What Does Each Hop Tell Us?

**Hypothetical** example:

```text
traceroute to 198.51.100.20, 30 hops max
 1  10.24.8.1        1.2 ms   1.1 ms   1.3 ms
 2  192.0.2.1        4.7 ms   5.2 ms   5.0 ms
 3  *                *        *
 4  203.0.113.9     22.9 ms  23.7 ms  23.0 ms
 5  198.51.100.20   29.0 ms  29.4 ms  29.2 ms
```

**Valid conclusions:**

- TTL/Hop Limit probes received matching replies from the listed routers.
- Hop 3 did not reply within the timeout for those three probes; the reason is **not yet determined**.
- Hop 4 and the destination signal at hop 5 are still visible, so hop 3 **cannot be treated as having blocked all probes** in this hypothetical run.

**Invalid conclusions:**

- "Hop 3 drops 100% of application packets": ICMP Time Exceeded generated by the router control plane is often filtered or rate-limited separately from the forwarding plane.
- "Hop 4 adds exactly 18 ms of processing": RTT at hop 4 and hop 2 are two independent round-trip measurements that may take different return paths.
- "The path is definitely static": ECMP/per-packet load balancing, NAT, policies, and route changes can send different probes across different routers.
- "Target replies to ICMP so TCP/443 is healthy": you must test actual TCP/TLS/HTTP.

### 6.1. When `* * *` Appears at the End of the Path

If traceroute stalls on repeated `*` lines and never shows the destination, packets may be blocked along the path, **or** the ICMP return path is blocked, the target host does not generate replies, a tunnel hides hops, the TTL limit is too low, routing is asymmetric, or MPLS/ICMP rate-limiting is in effect. A test to the **real service** and evidence from both sides of the suspected boundary are needed.

### 6.2. When a Hop Reports "Unreachable"

Annotations such as `!H` (host unreachable), `!N` (network unreachable), or `!X` (administratively prohibited) in some `traceroute` builds provide useful clues. **Display syntax is inconsistent across implementations**: check the manual/help for your specific build and, when needed, verify the **ICMP Type/Code** in a pcap.

A router emitting `Network Unreachable` for one specific probe does not mean every host or protocol at the destination is unreachable; source, policy, routing table, VRF, or timing may differ.

## 7. Time Exceeded: Sign of TTL Expiry, Loop, or Reassembly Timeout?

### 7.1. Normal TTL/Hop Limit Expiry from Traceroute

In traceroute, TTL/Hop Limit is **intentionally set low** so routers at corresponding hops emit Time Exceeded. This is expected behavior. Do not open a ticket saying "Router R1 is dropping packets" simply because it returned Time Exceeded for a TTL=1 probe.

### 7.2. TTL/Hop Limit Expiry on Real Application Traffic

If a TCP/UDP application sends packets with a normal initial TTL, yet a downstream router repeatedly sends **Time Exceeded** for the application flow itself, check for:

- **Routing loop:** two or more routers forward packets back and forth until TTL/Hop Limit drops to 0.
- **Excessively long path** or an abnormally low initial TTL/Hop Limit configuration.
- **Policy-based routing, route recursion, or overlay/tunnel** loops causing multiple passes.
- **Route flap/ECMP** causing path shifts or intermittent loops.

Looping route example:

```mermaid
flowchart LR
    C[Client C] --> R1[Router R1]
    R1 --> R2[Router R2]
    R2 --> R3[Router R3]
    R3 -. misrouted back to R2 .-> R2
    R3 --> S[Intended Target]
```

Seeing repeated router addresses in traceroute is a **hint of a routing loop**. However, repeated IPs can also result from MPLS/tunnel display behavior, probes taking different paths, or shared interface addresses; inspect routes/FIB on the hops, remaining TTL, routing logs, and pcaps before confirming a loop.

### 7.3. Reassembly Timeout Differs from Transit TTL Expiry

`ICMPv4 Type 11/Code 1` and `ICMPv6 Type 3/Code 1` indicate **fragment reassembly time exceeded**. They relate to the receiver/reassembler failing to collect all fragments before the timer expires. They are **not** evidence that a router decremented TTL to zero.

To find the cause, inspect fragment ID/offsets, asymmetric paths, dropped fragments, firewalls handling fragments, MTU/encapsulation, and receiver logs. Do not raise TTL to "fix" a reassembly error.

## 8. Destination Unreachable: Identifying the Specific Kind of "Unreachable"

Hearing "unreachable" tempts investigators to immediately blame routing, yet **Type/Code and sender** can point to very different causes:

### Case A: Network/Host/Address Unreachable

- The router may lack a route to the target prefix or next hop.
- Neighbor/ARP/ND resolution for the next hop may have failed.
- Policy/VRF, blackhole/reject routes, a down interface, or a partitioned subnet may be involved.
- An intermediate router may hold a different route than the source host or changed routes between tests.

**Verification steps:** collect `ip route get`, route/rule tables, neighbor tables, and logs on the ICMP-generating device; compare source, destination, ingress interface, VRF, and timestamps. If IPv6 reports `address unreachable`, inspect ND and the relevant directional route; do not assume it behaves identically to IPv4 `host unreachable` across every platform.

### Case B: Communication Administratively Prohibited

A firewall/router may deny traffic via an ACL and emit ICMP **administratively prohibited**. This signals a policy at the ICMP sender, not that the policy is wrong; the network may intentionally block that flow by design.

**Verification steps:** match rule ID/zone/source/destination/protocol/time in firewall logs. Propose a policy change only after verifying the access request is legitimate and approved by the policy owner.

### Case C: Port Unreachable

For UDP, if no listener exists on the target port, the host can typically send ICMP port unreachable. In **UDP traceroute**, this signals **destination reached**; when testing DNS/QUIC/UDP applications, it can indicate the service is not listening or rejected the packet. For TCP, a closed port usually replies with **TCP RST** instead of ICMP port unreachable. Check the protocol of the **quoted packet** rather than lumping every "port closed" case into one ICMP type.

### Case D: Silent Drop

If a firewall blocks traffic without sending ICMP, the client only sees a timeout. **Absence of ICMP** does not prove absence of a firewall, nor does it prove a missing route. Conversely, an ICMP error does not automatically prove the application always fails, as other flows may take different paths or policies.

## 9. MTU, IP Packets, and What "Too Big" Means

**MTU (Maximum Transmission Unit)** is the maximum network-layer packet size a link/interface can carry per its technology definition, usually measured in bytes of the **IP packet**, not "maximum HTTP body." Standard Ethernet uses an IP MTU of 1500 bytes, while VLAN/tunnel/IPsec/VPN, PPPoE, overlays, and operational policies can yield a smaller path MTU.

**Path MTU (PMTU)** for one direction of a path is the transportable limit along that route, depending on its hops and encapsulation. PMTU is **not necessarily equal in both directions** or between two source–destination pairs. When routes change, PMTU can change too.

Assuming IPv4 with no IP options, an 8-byte ICMP Echo header, a 20-byte IP header, and a 1500-byte path MTU:

\[
\text{Max unfragmented ICMP Echo payload} = 1500 - 20 - 8 = 1472\ \text{bytes}.
\]

When running Linux `ping -s 1472`, `-s` specifies **Echo payload** bytes, not MTU. On Windows, `ping -l 1472` is likewise the Echo data length; DF must be considered when testing an unfragmented path. **Do not treat 1472 as a universal threshold**: IPv6 has a 40-byte IP header, tunnels add overhead, IPv4 may carry options, and paths may be smaller than 1500.

### 9.1. IPv4: DF and Fragmentation

IPv4 allows routers to fragment packets when **DF is not set**, though fragmentation degrades performance and is fragile if a single fragment drops. With DF=1, routers must not fragment; when a packet exceeds the egress hop's MTU, the router may return **Fragmentation Needed, Type 3/Code 4** to the source.

Example of a 1500-byte IP packet entering a tunnel with a 1400-byte effective MTU:

```text
Client -> Router/tunnel gateway: IPv4 packet 1500 B, DF=1
Gateway -> outbound path: inner IPv4 MTU is only 1400 B
Gateway: cannot forward whole packet, forbidden from fragmenting
Gateway -> Client: ICMPv4 Type 3/Code 4, Next-Hop MTU=1400 (if populated)
Client: reduces IP packet size / PMTU used
```

The ICMP error may **fail to reach the source** due to ACLs/rate limits, NAT, or the return path. Small flows still work while large flows repeatedly time out: this is the classic signature of a **PMTU black hole**, though pcaps and other causes still need checking.

### 9.2. IPv6: Packet Too Big Is a Mandatory Path Mechanism

IPv6 routers **do not fragment** oversized packets while forwarding. When packet length exceeds the outbound link's MTU, they send **ICMPv6 Type 2/Code 0 – Packet Too Big** specifying the applicable MTU (where allowed). The source host uses this information to shrink subsequent packets.

**IPv6 requires links to support at least a 1280-byte MTU**, aside from special underlying adaptation/encapsulation mechanisms. Do not assume "every IPv6 tunnel can carry full 1500-byte packets" just because the outer Ethernet interface reports MTU 1500. Account for IPv6, IPsec/UDP/tunnel overhead, and actual inner/outer MTUs.

ICMPv6 Packet Too Big plays a major practical role in PMTUD. Blocking all ICMPv6, especially Type 2, can cause **TCP handshakes to succeed while large TLS/HTTP payloads hang**. Security firewalls should filter intentionally by policy rather than using "deny all ICMPv6" as a safe default.

## 10. Path MTU Discovery: Conditions Required to Work

Classic PMTUD works as follows: the source host sends packets at an expected size; if a hop cannot forward them, it emits a message reporting the limit; the source updates its PMTU and sends smaller packets.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as VPN / Smaller-MTU Router
    participant S as Server
    C->>R: Large IP packet (IPv4 DF=1 or IPv6)
    Note over R: Egress MTU insufficient
    R-->>C: ICMPv4 Frag Needed or ICMPv6 Packet Too Big
    C->>R: Smaller IP packet
    R->>S: Forwards successfully if route/policy valid
    S-->>C: Reply along return path
```

In practice, variants such as **Packetization Layer PMTUD (PLPMTUD)** use transport/application-layer signals to probe packet sizes without relying solely on ICMP. For instance, some TCP stacks probe MTU when suspecting a black hole. Do not treat the absence of visible ICMP as proof that an application is **not** adjusting its packet sizes.

### 10.1. TCP MSS Is Not Equal to MTU

**TCP Maximum Segment Size (MSS)** is the maximum **TCP payload** size advertised during the TCP handshake. With standard IPv4 (no options) and a 20-byte TCP header:

\[
\text{Theoretical MSS at MTU 1500} = 1500 - 20 - 20 = 1460\ \text{bytes}.
\]

With standard IPv6 (no extension headers) and a 20-byte TCP header:

\[
\text{Theoretical MSS at MTU 1500} = 1500 - 40 - 20 = 1440\ \text{bytes}.
\]

Inside tunnels, usable MSS may be lower due to IPsec/UDP/encapsulation overhead. **MSS clamping** on a gateway can help TCP flows fit PMTU by design, but it does not automatically address UDP/QUIC traffic and does not replace proper MTU, PMTUD, or routing configuration. Do not hardcode 1460/1440 across systems without measuring the path and real TCP sessions.

### 10.2. Symptoms Pointing to MTU Instead of DNS or Routing

| Observation | Reasonable Hypothesis | Additional Measurements |
| --- | --- | --- |
| DNS resolves normally, TCP SYN/SYN-ACK succeeds, small requests return `200` but large responses hang | PMTU black hole, loss on large packets, mid-path policy | Pcap of packet sizes/DF, ICMP Frag Needed/PTB, MSS, path MTU |
| IPv4 shows ICMP Type 3/Code 4 with lower MTU | A hop reports inability to forward large DF packets | Quoted tuple, egress MTU, tunnel overhead, and ICMP sender |
| IPv6 shows Type 2/Code 0 | A hop reports Packet Too Big | Quoted IPv6 packet, reported MTU, ICMPv6 firewall rules |
| Small-payload ping works, large-payload with DF fails | Possible size threshold on the path | Distinguish local vs. remote error messages; correlate with TCP |
| Only VPN tunnel fails, internal LAN works | Tunnel overhead/PMTU or VPN-specific policy | Compare inner/outer MTUs, SA, two-sided pcaps |
| Only large QUIC/UDP payloads fail, TCP works | UDP PMTU or per-protocol policy/rate limit | UDP/QUIC packet capture, MTU ICMP messages, logs |
| TCP retransmissions spike with large payloads | Packet or ACK drops under current conditions | Two-sided pcap; do not assign cause from retransmissions alone |

## 11. Practice on Linux: traceroute, tracepath, and DF Ping

Run the following measurements only against authorized lab endpoints/devices. Some packages (such as `traceroute`, `tracepath`, `tcpdump`) may not be preinstalled; flags may vary by OS and build.

### 11.1. Check Local Route and Source Before Probing

```bash
# View local interfaces and routes; this command sends no probes
ip -br addr
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20
```

`ip route get` reveals the expected interface/source IP from the **local** kernel's perspective; it does not prove packets reach the target or check external router ACLs. If the client uses a VPN, proxy, VRF, or multiple routing tables, inspect the route in the real source context.

### 11.2. Compare Three Traceroute Modes

```bash
# UDP traceroute (common Linux default)
traceroute -n -m 20 -w 2 198.51.100.20

# ICMP Echo traceroute
traceroute -I -n -m 20 -w 2 198.51.100.20

# TCP traceroute to HTTPS port when supported by tool/build
traceroute -T -p 443 -n -m 20 -w 2 198.51.100.20
```

`-n` skips reverse-DNS lookups so name resolution latency does not mix with probe results. `-m 20` caps hop count; `-w 2` sets the wait timeout per implementation. Keep probe count and rate moderate; many devices rate-limit the ICMP control plane. `-T`/`-I` may require privileges or be absent in some `traceroute` builds; check local help.

If UDP traceroute stops while TCP probes to an allowed port reveal further hops or the target, that is evidence **different probe types are handled differently**, not proof that all UDP is blocked or the network is down. Check policies and test real HTTPS.

### 11.3. Tracepath for Observing PMTU Clues

```bash
# When tracepath is available, it may display pmtu and changes
tracepath -n 198.51.100.20
```

`tracepath` typically uses OS socket error mechanisms to infer path/PMTU. Displayed values are **not guaranteed to reflect the entire path's MTU** if ICMP errors are filtered, tunnels take separate paths, routes are asymmetric, or probes do not reach the destination. Record raw output and compare with actual packets.

### 11.4. Controlled IPv4 DF Testing

```bash
# Illustrative tests on an authorized lab network only
# -s: ICMP Echo payload size, not total IP packet size
ping -4 -c 3 -M do -s 1200 198.51.100.20
ping -4 -c 3 -M do -s 1400 198.51.100.20
ping -4 -c 3 -M do -s 1472 198.51.100.20
```

On Linux, `-M do` requests no IP fragmentation for IPv4 probes per `ping`/kernel behavior. If the local interface/route already knows a smaller MTU than the probe, the OS **may fail immediately on the source host** before sending any packet; that is not proof a remote router sent ICMP. If an intermediate router receives an oversized DF packet, ICMP Type 3/Code 4 may come back; if ICMP is blocked, only timeouts appear.

**Do not use "1472 works, 1473 fails" to guess exact MTU without checking** IP options, tunnels, IPv6, local errors, ICMP policy, and the return path. Probes of different types or sizes may face different handling or ECMP paths.

### 11.5. Testing IPv6 Separately

```bash
ping -6 -c 3 2001:db8:100::20
traceroute -6 -n -m 20 -w 2 2001:db8:100::20

# Example payload, not a universal threshold; flags vary by ping build
ping -6 -c 3 -s 1200 2001:db8:100::20
```

Do not extrapolate IPv4 results to IPv6: routes, prefixes, ICMPv6 security policies, ND, and PMTUD are separate. When no IPv6 route exists or a service does not support IPv6, failed IPv6 probes should be interpreted per design rather than automatically flagged as an outage.

## 12. Windows: tracert, Ping with DF, and pathping

In Windows PowerShell or Command Prompt, the following commands are illustrative toward authorized targets:

```powershell
# Inspect IPv4 path using ICMP Echo and incrementing TTL
tracert -d -4 198.51.100.20

# Inspect IPv6 path separately if active IPv6 is configured
tracert -d -6 2001:db8:100::20

# IPv4 ICMP payload 1200/1400/1472 B with DF set
ping -4 -f -l 1200 198.51.100.20
ping -4 -f -l 1400 198.51.100.20
ping -4 -f -l 1472 198.51.100.20

# Path overview and per-hop ICMP response statistics;
# consider tool duration and probe volume in real environments
pathping -n 198.51.100.20
```

`tracert -d` disables reverse DNS lookups, and `-4/-6` selects the IP family. Windows `tracert` defaults to ICMP Echo and may differ from Linux UDP traceroute. `ping -f` (DF) is an **IPv4** option without an equivalent for IPv6; `-l` sets the **Echo payload** size, not MTU.

`pathping` sends many ICMP probes over time to build statistics; it can add unnecessary load or produce skewed results when routers rate-limit replies destined for themselves. Loss at an intermediate hop while **subsequent hops reply cleanly** does not prove that hop drops forwarded traffic.

To cross-check TCP/443 service:

```powershell
Test-NetConnection 198.51.100.20 -Port 443
curl.exe -v --connect-timeout 3 --max-time 10 https://api.demo.example/health
```

`Test-NetConnection` checks TCP connectivity to IP/port; it does not verify TLS/HTTP. `curl.exe` uses the URL's hostname, which may resolve to a **different IP** than `198.51.100.20`. To compare directly, record the DNS/peer IP or use a controlled IP-selection option like `curl --resolve` for the matching hostname and port.

## 13. Packet Capture: Identifying Exact Type/Code and Offending Packets

When `traceroute` text output is insufficient, capture ICMP at the **source host** and, if authorized, **both sides of the suspected router/tunnel**. Proper captures also show the real source IP and the original packet quoted inside ICMP.

### 13.1. Capturing on Linux with tcpdump

```bash
# Replace eth0 with the actual interface; -s 0 keeps full packets to read quoted headers
sudo tcpdump -i eth0 -nn -vv -s 0 -w icmp-diagnostics.pcap \
  '(icmp or icmp6)'
```

This is a **BPF capture filter**. If you need to match ICMP errors against TCP/443 probes during a short reproduction window:

```bash
sudo tcpdump -i eth0 -nn -s 0 -w path-and-service.pcap \
  '(icmp or icmp6 or (host 198.51.100.20 and tcp port 443))'
```

In environments with NAT, proxies, or multiple target IPs, the filter above may **miss** post-translation packets; verify addresses at each vantage point. When capturing on tunnels, distinguish **inner packets** from **outer encapsulation**. Sometimes NIC capture points see packets before/after offloading and do not mirror exact on-wire state.

Quoted ICMP packets may contain internal IPs and session identifiers; pcaps and verbose logs can be sensitive. Capture only on authorized systems, limit duration, store securely, and redact identifiers/secrets when sharing.

### 13.2. Wireshark Display Filters

```text
# ICMPv4
icmp
icmp.type == 11 && icmp.code == 0
icmp.type == 11 && icmp.code == 1
icmp.type == 3
icmp.type == 3 && icmp.code == 3
icmp.type == 3 && icmp.code == 4

# ICMPv6
icmpv6
icmpv6.type == 3 && icmpv6.code == 0
icmpv6.type == 1
icmpv6.type == 2 && icmpv6.code == 0

# When comparing against TCP probes
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
```

The `#` lines above are **comments so readers can pick a single filter**, not a block to paste all at once into the display filter bar. Wireshark display filters differ from tcpdump capture filters. Field names may vary by dissector version and packet encapsulation; verify actual fields shown in Wireshark.

Open an ICMP error packet and inspect:

1. **Outer IP source/destination**: which device emitted the message toward the probe source?
2. **ICMP Type/Code**: TTL expired, specific unreachable, or MTU?
3. **Reported MTU** (if present) and does it align with actual link/tunnel settings?
4. **Original/quoted IPv4 or IPv6 packet**: who is the final destination, what protocol (TCP/UDP/ICMP), port, or Echo ID?
5. **Timestamp**: does the error match a previously recorded probe?
6. **Measurement point**: did the error reach the client; did the router/target emit the message?

If the quoted packet contains only the header and a short snippet of payload, full TCP options, TLS, or application requests may not be readable. Infer only from fields actually present.

## 14. Correlating Router/Firewall Logs with ICMP

An ICMP packet seen at the client usually reflects only **the perspective of the device that generated the reply**. To find the root cause, combine other sources:

| Location | Information to Look For | Diagnostic Value |
| --- | --- | --- |
| Client | Timestamp, probe type/size, TTL/Hop Limit, source/dest IP, ICMP Type/Code, curl error | Confirms exact symptoms and associated packet |
| ICMP-sending router | FIB/route lookup, egress interface, MTU, ICMP generation counters, route/policy logs | Explains why the router emitted an error for this probe |
| Firewall/ACL | Rule ID, allow/deny, protocol, post-NAT source/destination, ICMP type/code policy | Distinguishes intentional rejection from missing routes |
| VPN/tunnel gateway | Inner/outer MTU, overhead, DF handling, ICMP PTB generation/forwarding, tunnel logs | Inspects oversized packets and encapsulation |
| Next router | Did probe arrive; route and MTU of the next hop | Scopes the boundary when the first router sees no packets |
| Server/application | Did SYN/UDP request arrive, TLS handshake, HTTP status, and request ID | Determines whether the network fault affected the service |

**Do not look at only one end.** If the router emits ICMP Type 3/Code 4 yet the client never sees it, check the return path or ICMP-filtering firewalls. If the client receives ICMP sourced from a firewall without matching logs, verify the right rule/timezone/VRF and whether NAT, tunneling, or load balancing is active.

### 14.1. Distinguishing Locally Generated Messages

A large-packet test can fail **right on the source host** when the kernel knows the local route MTU is insufficient—for example, `Message too long` or `Packet needs to be fragmented but DF set` depending on the OS. Not every message printed on screen represents an **ICMP packet from a remote router**.

To tell them apart, inspect a capture on the source interface: did a probe leave the host? Was there a real inbound ICMP error? If no packet left the host, check the client's interface/route MTU before asking remote router admins to change configurations.

## 15. Scenario A: Traceroute Shows Three Asterisks at One Hop

**Hypothetical data:** Linux UDP traceroute to the application target shows:

```text
1  10.24.8.1        1.0 ms
2  192.0.2.1        4.5 ms
3  * * *
4  203.0.113.9     18.0 ms
5  198.51.100.20   28.0 ms
```

Meanwhile, `curl` to the real enterprise HTTPS endpoint (not the example IP) returns HTTP 200.

**Valid inference:** the router at TTL=3 did not answer those specific traceroute probes, yet there is evidence traceroute reached later hops and the test HTTPS flow succeeded. That router may rate-limit Time Exceeded, hide hops, or ECMP may route probes differently; **there is no evidence of forwarding loss at hop 3**.

**Next steps if intermittent application symptoms persist:** record timestamps, probe type, source IP, real `curl` IP, compare a TCP traceroute to the service port, and correlate end-to-end packet loss/RTT during the incident window. Avoid asking admins to replace a router solely because of `*`.

## 16. Scenario B: ICMP Destination Unreachable During Application Disconnect

**Hypothetical data:** client at `10.24.8.42` sends UDP to `198.51.100.20:55001` and receives:

```text
ICMPv4 Type=3 Code=3 (Port Unreachable)
Source of ICMP=198.51.100.20
Quoted packet=10.24.8.42:52000 -> 198.51.100.20:55001 UDP
```

**Interpretation:** ICMP indicates the responding host/device rejected that UDP port; in UDP traceroute, this can simply be the **destination-reached signal**. If the application genuinely expects UDP/55001 to be listening, check listeners, host firewall, container port mapping, the UDP service, and the target endpoint. Do not infer from this that TCP/443 is down.

**Variant:** if `Type=3 Code=13` (communication administratively prohibited) arrives from a perimeter firewall, prioritize policies/logs at the ICMP sender rather than hunting for application bugs before checking whether the access request is permitted.

**IPv6 variant:** the same "UDP port unreachable" concept is represented by **ICMPv6 Type 1/Code 4**, not IPv4's Type 3/Code 3.

## 17. Scenario C: Type 11/Code 0 Caused by a Routing Loop

**Hypothetical data:** a TCP application repeatedly times out; traceroute shows routers `192.0.2.1` and `203.0.113.1` repeating multiple times; a capture records **ICMPv4 Type 11/Code 0** referencing TCP SYNs that started with a normal initial TTL.

**Hypothesis:** routing loop between two routers following a static route or route propagation change. Supporting evidence: systematic repeating hops, TTL decrementing across passes, and FIB entries on R1/R2 pointing next hops at each other for the same prefix.

**Insufficient to conclude if:** only one traceroute shows repeated hops without router route/FIB or pcaps; MPLS, ECMP, and replies from shared interface addresses can produce confusing output.

**Verification steps:** run route lookups in the exact VRF/source context on both routers, check route change logs, policy routing, tunnel states, and traceroute with the same probe type from a control host. Only authorized admins should modify static routes/BGP policies, followed by real TCP/TLS/HTTP verification.

## 18. Scenario D: VPN Lets Small HTTPS Requests Pass While Large Payloads Hang

**Hypothetical data:**

- Client sends TCP/443 over VPN; SYN, SYN-ACK, and ACK traverse both directions.
- A small request receives HTTP 200.
- When downloading a large response, TCP retransmissions climb; occasionally the VPN router sends ICMPv4 **Type 3/Code 4** with Next-Hop MTU = **1400 bytes**.
- Physical interfaces on both sides report Ethernet MTU 1500.

**Grounded interpretation:** VPN/tunnel overhead can shrink the **inner PMTU below 1500**. ICMP reporting MTU 1400 for a dropped DF packet is direct evidence of a size boundary at the emitting device. The TCP handshake succeeded because SYN packets are small, which does not rule out an MTU fault.

**Questions to answer:**

1. Which device emitted the ICMP, and does it quote the exact hanging TCP flow?
2. Did the client receive the MTU-reporting ICMP, or is a firewall blocking the return path?
3. What MSS was negotiated in SYN/SYN-ACK, and is tunnel MSS clamping enabled?
4. Are inner/tunnel/outer MTUs, encapsulation, and routes consistent?
5. If server→client carries the large payload, does the fault occur on the **return path** or forward path? PMTU can differ by direction.

**Correct action:** the network team reviews tunnel/MTU/MSS settings and policies permitting required ICMP errors, then applies approved changes. Afterward, re-test **both small requests and large responses**, recording pcaps, packet sizes, retransmissions, TLS/HTTP, and throughput.

### IPv6 Variant

If the path uses IPv6, the corresponding message is **ICMPv6 Packet Too Big, Type 2/Code 0**. IPv6 routers do not fragment forwarded packets; do not propose "clearing DF" as in IPv4. Permit ICMPv6 PTB per policy and verify PMTUD/tunnel overhead.

## 19. Scenario E: Time Exceeded Without a Service Outage

**Hypothetical data:** during a traceroute run, a pcap captures dozens of ICMPv4 Type 11/Code 0 messages from various routers. An operator claims "the network is experiencing mass TTL expiry."

**Explanation:** traceroute **intentionally crafts low-TTL probes** to elicit Time Exceeded. A high message count may simply match the number of probes sent, not normal application sessions looping. Match quoted packet source/destination, protocol/UDP port or ICMP ID, and timestamps against the traceroute run; separate them from real application TCP/UDP traffic.

Only when messages quote normal application packets alongside actual service errors is there reason to investigate loops or abnormal TTLs; even then, verify route/FIB.

## 20. Scenario F: Source Host Reports "Message Too Long" Immediately on Send

**Hypothetical data:** on Linux, a tunnel interface has MTU 1380. A tester runs `ping -4 -M do -s 1472` to a lab server. The command errors immediately on the source host, and pcap shows no Echo Request leaving the interface.

**Interpretation:** the requested packet size exceeds the local MTU for the current route/tunnel; the kernel may reject it prior to transmission. This is a **local size selection error** under current MTU settings, not evidence of a remote router sending ICMP Type 3/Code 4.

**Next steps:** check `ip route get`, interface/tunnel MTU, and probe parameters, then test an appropriate size in the lab; if real requests still fail below the local limit, check for a lower PMTU at a remote hop in both directions. Do not change gateway MTU based solely on a local error message.

## 21. Decision Matrix: When You See ICMP, What Do You Check Next?

| Observed Signal | Minimum Conclusion | Next Measurement / Command |
| --- | --- | --- |
| ICMPv4 `11/0` for low-TTL traceroute probe | Hop responded to TTL expiry as designed | Increment TTL; compare subsequent hops and target TCP/HTTP |
| ICMPv4 `11/0` quoting app TCP SYN with normal TTL | App packet ran out of TTL in transit; suspect loop or overly long path | Route/FIB per hop, TTL, pcap, routing logs |
| ICMPv4 `11/1` or ICMPv6 `3/1` | Fragment reassembly timed out | Fragment ID/offset, loss, tunnel, firewall, and receiver reassembly |
| ICMPv4 `3/0` or `3/1` | Emitting device reports network/host unreachable | Route/ARP/next hop, exact VRF, router logs |
| ICMPv4 `3/13` or ICMPv6 `1/1` | Emitting device reports policy prohibition | Firewall/ACL, source–dest/protocol, and access authorization |
| ICMPv4 `3/3` in UDP traceroute | Possible signal that probe reached destination | Verify source, quoted UDP port, and tool termination behavior |
| ICMPv4 `3/4` with reported MTU | IPv4 DF packet blocked by egress MTU | Quoted packet, interface/tunnel MTU, PMTUD, firewall |
| ICMPv6 `2/0` | IPv6 packet exceeded outbound hop MTU | Quoted IPv6 packet, MTU, ICMPv6 policy, and transport |
| `*` at middle hop while later hops reply | No reply for that probe; forwarding loss unproven | Try another probe type, check rate limit, end-to-end path/RTT |
| TCP handshake finishes but large TLS payload hangs | Suspect MTU/loss/middlebox or TLS/app | TCP/ICMP pcap, MSS/PMTU, TLS/server logs |
| No ICMP seen at client | No evidence ICMP reached capture point | Check capture filter, return path, firewall, router logs, other probes |

## 22. Guided Hands-On Practice

All exercises are strictly for **isolated labs** or authorized networks. Do not run high-rate traceroutes, scan out-of-scope ports/paths, or alter production firewall/routing/MTU settings to induce faults.

### Exercise 1 — Do Asterisks Equal Packet Loss?

Given output:

```text
1  10.24.8.1       1 ms
2  * * *
3  192.0.2.1       8 ms
4  198.51.100.20  19 ms
```

**Task:** state one firm conclusion, three reasons hop 2 might not reply, and a test to verify the service.

**Suggested answer:** hop 2 did not answer the probes within the timeout, which **does not** prove it drops all packets. Possibilities include ICMP rate-limiting/filtering, hidden hop/tunneling, and ECMP/different return path. Test TCP to the service port/HTTPS concurrently and check end-to-end logs/packet loss if symptoms exist.

### Exercise 2 — Distinguishing IPv4 and IPv6 Types/Codes

**Task:** name the messages for `ICMPv4 11/0`, `ICMPv4 3/4`, `ICMPv4 3/3`, `ICMPv6 3/0`, `ICMPv6 2/0`, and `ICMPv6 1/4`. Why can you not interpret based solely on Type=3?

**Answer:** respectively Time Exceeded (TTL in transit), Fragmentation Needed/DF, Port Unreachable, Time Exceeded (Hop Limit in transit), Packet Too Big, Port Unreachable. Type 3 is Destination Unreachable in **ICMPv4** but Time Exceeded in **ICMPv6**, so the IP version must be identified.

### Exercise 3 — UDP Traceroute "Port Unreachable"

A UDP traceroute receives ICMPv4 `Type 3/Code 3` from the target; `curl` to HTTPS still gets HTTP 200.

**Task:** is there a network outage?

**Answer:** no evidence of a fault. UDP traceroute may deliberately target a port with no listener to elicit Port Unreachable at the destination, whereas HTTPS uses TCP/443. Only if a real UDP service is expected on that port should the application port be investigated.

### Exercise 4 — Calculating Sizes at MTU 1500

Assume a 20-byte IPv4 header, 8-byte ICMP Echo header, and no options or tunnels.

**Task:** at MTU=1500, what is the largest Echo payload without fragmentation? With a 20-byte IPv4 TCP header, what is the theoretical MSS?

**Answer:** `1500 - 20 - 8 = 1472` bytes Echo payload; `1500 - 20 - 20 = 1460` bytes TCP MSS. These figures **do not apply unchanged** when tunnels, IPv6, or options are present.

### Exercise 5 — PMTU Black Hole

An HTTPS client connects over TCP, loads small responses fine, and hangs on large responses. The tunnel router logs having sent ICMPv4 `Type 3/Code 4` with MTU=1400, yet the client sees no ICMP.

**Task:** list two inspection locations and one post-fix verification action.

**Answer:** compare captures at the ICMP-emitting router and the client host to verify whether the error traversed the return path; check firewall/ACL rules for ICMP errors and tunnel MTU/MSS config. After an authorized change, re-test both large and small requests, checking pcaps, TLS/HTTP, and that abnormal retransmissions are gone.

### Exercise 6 — TTL Loop or Normal Traceroute?

A pcap contains many ICMPv4 `11/0` packets. In the quoted section, all are high-destination-port UDP probes generated by traceroute with sequentially low TTLs.

**Task:** can you conclude a routing loop?

**Answer:** no. This is normal traceroute behavior. Investigating a real loop requires Time Exceeded matching normal flows/non-artificially-low TTLs, systematic repeating hops, and route/FIB evidence across routers.

### Exercise 7 — No Large Packets Leave the Host

A source host has tunnel MTU 1380, runs `ping -M do -s 1472`, and immediately gets `Message too long` on the client with no outbound Echo in pcap.

**Task:** is the fault definitely a mid-path firewall?

**Answer:** no. This can be a local route/interface MTU rejection; inspect total packet size, tunnel MTU, and kernel output before claiming a firewall blocks ICMP.

### Exercise 8 — Reading the Actual Message Instead of Alert Names

In Wireshark, an error appears from `192.0.2.1`, Type 3/Code 13, quoted packet `10.24.8.42 → 198.51.100.20 TCP/443`.

**Task:** identify the IP version, the code's meaning, and evidence needed to confirm a blocking policy.

**Answer:** assuming **ICMPv4**, Type 3/Code 13 is communication administratively prohibited. Locate the ACL/firewall rule/log on the emitting device, pre/post-NAT tuple, interface, and timestamp. Modify rules only if the flow is authorized by design.

### Quick Self-Check Questions

1. **A router does not reply to TTL-exceeded, yet subsequent hops reply: is that router definitely dropping data?** No; it may filter or rate-limit the ICMP control plane.
2. **What Type is ICMPv6 Packet Too Big?** Type 2/Code 0.
3. **What does ICMPv4 Type 3/Code 4 indicate?** Fragmentation Needed when DF prevents fragmenting a packet exceeding egress MTU.
4. **Does a successful `ping` to the gateway validate the application's TLS?** No; you must test the actual TCP/TLS/HTTP service.
5. **Is Port Unreachable from the target during UDP traceroute a network fault requiring remediation?** No; it can be the traceroute termination signal.
6. **On an IPv6 path with a tunnel, should all ICMPv6 be blocked to stay "safe"?** No; essential messages must be permitted per policy, especially PTB and Neighbor Discovery.
7. **Does an ICMP error definitely belong to the HTTPS flow you are inspecting?** Only when source/destination, quoted packet, port/protocol, timestamp, and NAT mapping support the match.
8. **Does seeing `time exceeded` mean the application's default TTL is too low?** No; traceroute intentionally sets low TTLs, or the message could be a reassembly timeout with Code 1.

## 23. Report Template and Completion Criteria

A diagnostic report can follow this structure:

```text
Incident ID:
Failure timestamp (ISO 8601 and timezone):
Source and interface/VRF/VPN:
Target real IP, hostname, DNS A/AAAA, protocol/port:
Application and observed error (TCP/TLS/HTTP or UDP):
Probe used (ICMP/UDP/TCP), payload size, TTL/Hop Limit, DF:
Command and tool version:
ICMP outer source/destination:
ICMP version, Type, Code:
Reported Next-Hop MTU or Packet Too Big MTU (if any):
Quoted original source/destination/protocol/port/ID:
Capture location, timestamp, filter/NAT/tunnel caveats:
Comparison across vantage points or probe types:
Related route/FIB, firewall/ACL, and logs:
Forward/return path and last observed boundary:
Supported hypotheses and falsifying evidence:
Unverified items:
Authorized change, executor, and rollback:
Re-test results from failing client with actual application:
```

**A complete investigation** should achieve the following:

- Clearly distinguish **ICMPv4 vs. ICMPv6** and read **Type/Code** rather than interpreting generic message names.
- Link errors to **real packets** via the quoted section, timestamps, and capture point; note explicitly if NAT or missing logs prevent confirmation.
- For Time Exceeded, distinguish **intentional low-TTL/Hop Limit probes** from reassembly timeouts and routing loops.
- For Destination Unreachable, inspect routes, neighbors, policies, and ports/protocols **according to the exact code** instead of opening firewalls indiscriminately.
- For MTU issues, determine **IP packet size, DF (IPv4), reported MTU, forward/return paths, and affected applications**, accounting for tunnel overhead and PMTUD.
- Verify from the client itself using the actual service after remediation: DNS, TCP, TLS, HTTP, or appropriate UDP—not just re-running ping.

A sound conclusion reads: **"The VPN gateway emitted ICMPv4 Type 3/Code 4 for a DF-set TCP/443 packet from the client, reporting Next-Hop MTU 1400; the client did not receive this message in the current pcap. Check return-path ICMP filtering and tunnel MTU/MSS before changing configuration."** That conclusion is narrow yet testable. This embodies the spirit of **NETWORK_TROUBLESHOOTING**: using ICMP as contextual evidence alongside path tracing, packet captures, logs, and application checks to identify true root causes instead of turning every asterisk or timeout into a fresh guess.
