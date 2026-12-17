# Identifying Scenarios Where Small Packets Succeed but Large Data Transfers Hang

A client can ping its gateway, establish a TCP connection to an HTTPS server, and load a short status page. However, when downloading a report, uploading a file, or running an RPC with a long response, the application stalls waiting and then times out. Operators easily blame "insufficient bandwidth" or "server overload" and increase timeouts. One mechanism that must be checked is whether the **Path MTU is lower than the IP packet size the sender is trying to transmit**, while the message that helps the sender adjust its size does not reach where it needs to be received.

This lesson belongs to the **MTU and Fragmentation** chapter in the **NETWORK_TROUBLESHOOTING** module. The goal is to recognize the failure pattern where small packets succeed but large data transfers hang, and to distinguish MTU, Path MTU, TCP MSS, IPv4 fragmentation, IPv4/IPv6 PMTUD, tunnel overhead, and application-layer errors. The investigation approach moves from symptoms and blast radius to DNS, IP, routing, TCP, TLS, and HTTP/gRPC, correlating tools, packet captures, and logs before changing configuration.

The IP addresses in **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, and **2001:db8::/32**, the hostname **api.example.test**, and the command outputs and timestamps below are all **illustrative**. Only run tests on authorized systems and networks.

## 1. Recognizing symptoms, without treating them as conclusions

| Observation | Why might it relate to MTU/PMTUD? | Other possibilities to rule out |
| --- | --- | --- |
| Small IPv4 ping succeeds, large DF probe fails | A segment on the path has a smaller PMTU or PMTUD feedback is lost | ICMP Echo filtered/rate-limited, route change, missing capture |
| TCP handshake succeeds but data transfer stalls | Small SYN packets pass, large data segments are dropped | Server not reading, zero window, congestion, ACL |
| Large download hangs; small GET is normal | The server → client path may encounter a low PMTU | CDN/cache, proxy buffering, slow backend |
| Large upload fails, download succeeds | The client → server direction may face a different limit | HTTP 413, auth, WAF, app body limit |
| Fails over VPN, works over direct path | Tunnel increases overhead, reducing usable inner MTU | Split routing, NAT, tunnel policy, CPU encryption |
| IPv6 hangs, IPv4 succeeds | ICMPv6 Packet Too Big does not reach the client | AAAA/route, IPv6 listener, firewall policy |
| TLS handshake hangs with an endpoint that has a long chain | The server may have to send more data across TCP segments | SNI/SAN/CA, TLS version/cipher, mTLS |
| Error appears after a VXLAN/IPsec change | Overhead or underlay path changed | Routing, gateway ACL, tunnel state |

**Important:** A 10 MB HTTP body **does not form a single 10 MB IP packet**. TCP splits a byte stream into segments, typically within the MTU; a TLS record does not equal a single IP packet either. "Large file hangs" is an investigation signal, not immediate proof of a PMTU black hole.

## 2. MTU, Path MTU, and tunnel MTU are three different limits

**MTU (Maximum Transmission Unit)** on a network interface is the size limit of the network-layer data unit that can be transmitted over that interface. With standard Ethernet, an **IP MTU of 1500 bytes** refers to the packet size at the IP layer, excluding the full Ethernet header, FCS, or VLAN tags on the wire.

**Path MTU (PMTU)** is the IP packet limit that can traverse the segments from source to destination in **one direction** at the time of measurement, usually determined by the narrowest segment.

**Tunnel MTU** describes the limit for the IP packet inside the tunnel. When adding an outer IP, UDP/ESP/GRE, or encryption information, the outer packet must fit the underlay path MTU.

~~~mermaid
flowchart LR
    A["Client A<br/>Ethernet IP MTU 1500"] --> T1["Tunnel gateway A"]
    T1 -->|"Outer IP + overhead<br/>Underlay PMTU 1500"| T2["Tunnel gateway B"]
    T2 --> B["Server B"]
    T1 -. "Inner MTU may be smaller than 1500" .-> T2
~~~

Illustrative example: underlay PMTU is **1500 bytes**, tunnel overhead is **80 bytes**. Without special packet-splitting mechanisms, the maximum inner IP budget is approximately **1420 bytes**. **80 bytes is only an example number**: IPsec, WireGuard, GRE, VXLAN, NAT-T, and IPv4/IPv6 outer headers have different overheads, and may include padding and multiple layers of encapsulation.

| Concept | Description | What must not be inferred |
| --- | --- | --- |
| Interface MTU | Maximum packet on a single interface | Downstream hops have the same MTU |
| Path MTU | Packet limit across a path in one direction | The return direction has the same MTU |
| Inner tunnel MTU | Maximum packet inside the tunnel | The outer packet has no overhead |
| TCP MSS | Maximum TCP data payload advertised during handshake | MSS is the Path MTU |
| TCP segment | A byte range of a TCP stream | A segment in a host PCAP is always a single frame on the wire |
| HTTP body | Application data | A large body necessarily creates IP packets exceeding MTU |

## 3. Calculating IPv4, IPv6, TCP, and ICMP sizes

In the basic case **without IPv4 options, IPv6 extension headers, or TCP options**:

\[
\text{Approximate IPv4 TCP MSS} = \text{IP MTU} - 20_{\text{IPv4}} - 20_{\text{TCP}}
\]

\[
\text{Approximate IPv6 TCP MSS} = \text{IP MTU} - 40_{\text{IPv6}} - 20_{\text{TCP}}
\]

| IP-layer MTU | Approximate IPv4 TCP MSS | Approximate IPv6 TCP MSS | ICMPv4 Echo data to build an IP packet near MTU |
| ---: | ---: | ---: | ---: |
| 1500 | 1460 | 1440 | 1472 |
| 1420 | 1380 | 1360 | 1392 |
| 1400 | 1360 | 1340 | 1372 |
| 1280 | 1240 | 1220 | 1252 |

For example, an IPv4 ICMP Echo with **1472 bytes** of data has **20 bytes IPv4 header + 8 bytes ICMP Echo header + 1472 bytes data = 1500 bytes**. Similarly, an ICMPv6 Echo with 1452 bytes of data has 40 bytes IPv6 header + 8 bytes ICMPv6 header + 1452 bytes data = 1500 bytes when there are no extension headers.

**TCP options, IP options, IPv6 extension headers, and encapsulation change the actual budget.** The MSS advertised by the receiver in SYN does not prove the sender knows about a lower MTU in the middle of the network. Calculations are hypothesis-design tools, not replacements for packet captures.

## 4. IPv4: DF bit, fragmentation, and ICMP Fragmentation Needed

IPv4 can fragment packets when traversing a smaller link:

- **DF = 0:** routers may split the IPv4 packet into fragments if the system and policy allow; the destination must reassemble all fragments. Fragmentation typically has overhead and can increase failure probability if a single fragment is lost.
- **DF = 1:** routers must not fragment the packet. If the packet is larger than the egress MTU, the router discards the packet and typically sends **ICMPv4 Destination Unreachable, Type 3 Code 4: Fragmentation Needed and DF Set** back to the sender.
- ICMP Type 3 Code 4 may carry a **Next-Hop MTU** for the sender to adjust subsequent packets.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Router egress MTU 1400
    participant B as Server B
    A->>R: IPv4 packet 1500 B, DF=1
    Note over R: Cannot forward over MTU 1400
    R--xB: Packet dropped
    R-->>A: ICMP Type 3 Code 4, MTU 1400
    A->>R: Packet reduced to fit
    R->>B: Forwarded if downstream allows
~~~

The diagram shows the **ideal PMTUD path**. If ICMP is filtered, not generated, or lost on the return path, the sender may keep transmitting oversized packets without knowing it needs to reduce size. This is a form of **Path MTU Discovery black hole**.

**Do not default to disabling DF or letting routers fragment every packet.** IPv4 fragmentation can complicate NAT, firewalls, and security inspection, and increases cost when fragments are lost. Find the path limit and essential ICMP signals first.

## 5. IPv6: routers do not fragment when forwarding

IPv6 **has no DF bit** in the base header and IPv6 routers **do not fragment** packets in transit. If a packet is too large for the next hop, the router drops it and may send **ICMPv6 Packet Too Big, Type 2**, along with MTU information for the source to adjust.

In IPv6, link MTU must support at least **1280 bytes** under the standard model; tunnels/paths with smaller underlying limits must handle this appropriately at lower layers. An IPv6 source may proactively fragment in certain cases, but must not rely on routers to do so.

Blocking **all ICMPv6** can break not only PMTUD but also Neighbor Discovery and other essential functions. When evaluating firewall rules, distinguish essential types/codes instead of adding an overly broad allow-any or arbitrary deny-any.

## 6. PMTUD, PLPMTUD, and black hole symptoms

**Classical PMTUD** uses ICMP Fragmentation Needed (IPv4) or Packet Too Big (IPv6) messages to adjust packet size. It depends on the ICMP return path and how the sender processes the notification.

**Packetization Layer PMTUD (PLPMTUD)** allows some protocols/transports to probe packet sizes and infer limits via successful/failed data delivery. RFC 8899 describes an approach for datagram transports. Not every TCP/UDP/QUIC stack or application enables or supports the same mechanism; do not assume PLPMTUD automatically heals every black hole.

| Evidence | What can be stated | Next measurement |
| --- | --- | --- |
| Router generates ICMP Type 3 Code 4, client receives it | PMTUD signal reaches the source | Verify whether the source reduces packet size and ACKs proceed |
| Router generates Type 3 Code 4, client does not see it | ICMP may be blocked/lost on the return path | Compare captures and return-path ACL/ICMP policer |
| IPv6 router generates Type 2, client does not see it | Suspected PTB blocked | Check IPv6 path, firewall, and IPv6 packet sizes |
| No ICMP seen, TCP retransmissions increase | Could be a black hole, or congestion/ACL | Compare packet sizes and MTU/drop counters |
| Small packets pass, large packets consistently fail | Consistent with a size-dependent hypothesis | Rule out ICMP policy and HTTP body limits |

**A black hole does not mean every packet on the path is lost.** Usually only certain large packets are dropped, while small ACKs, SYNs, or keep-alives still flow, making the connection appear open while making no data transfer progress.

## 7. Why do tunnels expose MTU mismatches?

~~~text
Inner packet: [Inner IP][TCP/UDP][Payload]

Outer packet: [Outer IP][UDP/ESP/GRE/VXLAN...][Inner IP][TCP/UDP][Payload]
              \_________ overhead ________/

The outer packet must fit the underlay Path MTU.
~~~

If the underlay PMTU is 1500 and the actual overhead is 80, an inner packet of 1500 produces an outer packet of roughly 1580, exceeding the budget. A tunnel interface may set a lower inner MTU, the device may generate ICMP PTB/frag-needed, or use appropriate segmentation mechanisms. If configuration is out of sync, only large packets fail.

Variants:

1. **IPsec/NAT-T:** overhead varies by mode, padding, algorithm, and outer IP.
2. **VXLAN/GRE:** encapsulation headers and overlay layers reduce usable payload; may require appropriate underlay jumbo configuration.
3. **WireGuard and other tunnels:** differ in UDP/outer headers; calculate against the actual path.
4. **Nested tunnels:** stack multiple layers of overhead.
5. **Asymmetric routing:** forward and return directions use different tunnels or MTUs.
6. **TCP MSS clamping:** can reduce TCP segments but does not automatically fix UDP datagrams.

**Do not use a single "standard VPN MTU" number for every architecture.** Inspect configuration, outer paths, tunnel overhead, and actual packets on the active platform.

## 8. Inspecting routes, interfaces, and tunnels on Linux

The following commands are **read-only** and must be run on an authorized host/namespace:

~~~bash
date -Is
ip -br address
ip -d link show
ip -4 route get 203.0.113.80
ip -4 route show
ip -6 route show
ip -s link show
~~~

If there are specific interfaces:

~~~bash
ip -d link show dev eth0
ip -d link show dev tun0
~~~

`eth0`/`tun0` are illustrative names. Check interface MTU, tunnel type, source address, next hop, VRF/VPN, and related policy routing rules. **`ip route get`** reflects a single lookup; an application may bind a different source IP/mark, go through a proxy, or switch namespaces, so results must be matched to the exact flow.

If the tool is available:

~~~bash
tracepath -n 203.0.113.80
~~~

`tracepath` can estimate PMTU under some conditions; results depend on probe type, ICMP policy, path, and version. Do not treat a single "pmtu" line as proof that every TCP/QUIC flow uses the same PMTU.

## 9. Testing IPv4 by size with DF ping on Linux

With Linux iputils, short tests:

~~~bash
ping -4 -n -M do -c 3 -W 2 -s 1472 203.0.113.80
ping -4 -n -M do -c 3 -W 2 -s 1372 203.0.113.80
ping -4 -n -M do -c 3 -W 2 -s 1272 203.0.113.80
~~~

Assuming a 20-byte IPv4 header, these three data sizes yield total IP sizes of **1500**, **1400**, and **1300 bytes**. **`-M do`** requests no fragmentation per Linux iputils PMTUD behavior; flags may differ on other operating systems.

| Result | Accurate interpretation | What not to conclude |
| --- | --- | --- |
| 1500 fails, 1400 responds | ICMP probe is size-dependent in this sample | PMTU in all directions/flows is exactly 1400 |
| "message too long" appears immediately at the sender | Local kernel/route may already know the limit | The packet definitely reached a router and was dropped |
| ICMP Frag Needed has next-hop MTU | A router reported it cannot forward an oversized DF packet | All downstream hops/directions have the same MTU |
| All sizes time out | ICMP Echo may be blocked or path is broken | Defaulting to PMTU black hole |
| All sizes succeed | ICMP probe packets completed round-trip in the test window | TCP/TLS/QUIC definitely have no MTU issue |

**Do not increase probe counts to flood the network.** ICMP Echo may be filtered/rate-limited by size, address, or traffic volume. Record sample count, source IP, timestamp, and path; use DF probes only as one piece of evidence.

## 10. Windows: viewing MTU and testing IPv4 DF

PowerShell or Command Prompt:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, ConnectionState
Get-NetRoute -AddressFamily IPv4
Get-NetAdapterStatistics
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
ping -4 -f -l 1472 -n 3 203.0.113.80
ping -4 -f -l 1372 -n 3 203.0.113.80
~~~

On Windows, **`-f`** requests DF for IPv4 and **`-l`** specifies the number of ICMP Echo data bytes, differing from Linux **`-M do`** and **`-s`**. Do not use Windows `ping -f` as an IPv6 test. A successful TCP connect from `Test-NetConnection` does not verify that large HTTP data can traverse the full path.

When appropriate, you can also read:

~~~powershell
netsh interface ipv4 show subinterfaces
netsh interface ipv6 show subinterfaces
~~~

Do not use **`set subinterface mtu`** during a read-only baseline investigation. If the application uses a VPN/proxy, identify the MTU and route of the **interface actually carrying the flow**, not just the primary Wi-Fi/Ethernet adapter.

## 11. IPv6: detecting Packet Too Big

In an IPv6 lab:

~~~bash
ip -6 route get 2001:db8::80
ping -6 -n -c 3 -W 2 -s 1452 2001:db8::80
ping -6 -n -c 3 -W 2 -s 1232 2001:db8::80
~~~

Without extension headers, these two ICMPv6 payloads correspond to IPv6 packets of approximately **1500** and **1280 bytes**. With IPv6, you must observe **ICMPv6 Packet Too Big Type 2** and the return path; a missing Echo Reply alone is insufficient to pinpoint the cause.

Compare both IPv4 and IPv6: AAAA may point to a different server/edge than A, routes can be asymmetric, and ICMPv6 firewall rules differ from IPv4. Do not use a successful IPv4 ping as proof that IPv6 PMTUD works.

## 12. TCP SYN MSS, sequence/ACK, and retransmissions

TCP SYN and SYN-ACK typically advertise the **MSS option**:

~~~text
Client A                                Server B
  SYN MSS=1460 -------------------------->
  <---------------------- SYN-ACK MSS=1460
  ACK ---------------------------------->
  [TCP data in byte ranges, size may vary]
~~~

MSS=1460 only describes the TCP data limit that the SYN sender can **receive**; it does not guarantee the other sender knows the path has a tunnel MTU of 1400. The actual limit also depends on PMTU, TCP/IP options, socket settings, and sender mechanics.

Linux:

~~~bash
ss -tin '( dst 203.0.113.80 and dport = :443 )'
ss -s
nstat -az
~~~

Depending on kernel/iproute2, `ss` can display `mss`, `pmtu`, `rtt`, `rto`, `retrans`, and `cwnd`. Not every field is always available; `nstat` provides aggregate host counters, so compare deltas during the failure window.

Some Wireshark display filters:

~~~text
tcp.options.mss_val
tcp.seq
tcp.nxtseq
tcp.len
tcp.ack
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

**Do not infer from "Previous segment not captured" that the network dropped a packet.** The capture may have started mid-session or experienced capture drops. Compare byte ranges and ACK/SACK on both ends.

### Distinguishing a PMTU black hole from TCP flow control

| Sign | Hypothesis |
| --- | --- |
| Large packets repeat retransmissions; small ACKs still pass | Suspected PMTU, though congestion/ACL is also possible |
| Receiver window is 0 | Receiver/application is throttling the stream |
| RTT rises alongside queue drops under load | Congestion or QoS/policing worth investigating |
| Server has fully ACKed the request body; response is still slow | App/backend or response path, do not assume request MTU |
| Clear TLS alert or certificate error | TLS policy/trust, do not default to MTU |

**TSO/GSO and GRO/LRO** can cause host packet captures to show segments larger than the MTU: the NIC splits packets after the capture point or the driver coalesces them on receive. Do not assume a 32 KB packet in a host PCAP was transmitted as a single 32 KB IP frame on the wire.

## 13. Packet capture: you must see ICMP from intermediate routers too

On a Linux client with capture permissions:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 0 -c 400 \
  'icmp or icmp6 or (tcp and host 203.0.113.80 and port 443)'
~~~

If controlled PCAP storage is needed:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -c 400 \
  -w pmtu-client.pcap \
  'icmp or icmp6 or (tcp and host 203.0.113.80 and port 443)'
~~~

**Do not filter ICMP solely by the server's IP**: ICMPv4 Fragmentation Needed and ICMPv6 Packet Too Big can be generated by an **intermediate router** with a different source IP. Check type/code, quoted original header, return path, and timestamps to correlate with the flow.

~~~text
Client A     Tunnel gateway A     Tunnel gateway B     Server B
  [C1] ------------ [C2] -------------- [C3] ------------ [C4]

C1: packet client attempts to send and ICMP/ACK received
C2: inner packet before encapsulation and outer packet after encapsulation
C3: outer packet received and inner packet after decapsulation
C4: data/ACK on server side
~~~

Limitations to note: **capture packet drops**, SPAN overload, wrong filters, NAT mappings, tunnel/outer IP differing from inner, clock skew, asymmetric routing, hardware offload, and TSO/GRO. When a packet appears at C2 but not C3, you need **MTU/oversize drop counters or ICMP logs** to distinguish an MTU black hole from routing, ACL, or capture miss.

## 14. Comparing HTTP/TLS/gRPC, not just ping

Choose an **approved small test endpoint and large test endpoint**, with the same source, IP, route, SNI, and protocol:

~~~bash
curl -v --http1.1 \
  --connect-timeout 5 --max-time 20 \
  'https://api.example.test/health'

curl -v --http1.1 \
  --connect-timeout 5 --max-time 30 \
  -o /dev/null \
  'https://api.example.test/approved-large-download'
~~~

`approved-large-download` is a **placeholder**: only run against an authorized test endpoint, and do not generate heavy load on production arbitrarily.

Capture timing milestones when needed:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} received=%{size_download}\n' \
  'https://api.example.test/approved-large-download'
~~~

Separate the **direction of large packets**:

| Operation | Data direction to investigate |
| --- | --- |
| Upload/request body | Client → server |
| Download/response body | Server → client |
| TLS server certificate flight | Primarily server → client |
| TLS client certificate/mTLS | Can be client → server |
| Large gRPC response | Server → client |
| HTTP/3/QUIC | UDP per direction; TCP MSS does not apply |

**TLS 1.3 Certificate messages are encrypted**, so a passive PCAP will not necessarily show the certificate. PMTU diagnosis can rely on TCP seq/ACK, packet lengths, and ICMP; check certificate/SNI errors using an authorized TLS client and endpoint logs.

HTTP 413 Request Entity Too Large, HTTP 429/503, or gRPC failure statuses **after the server has received the request** are application-layer signals to distinguish from silent packet loss. HTTP body limits or proxy buffering can cause only large requests to fail even when the path MTU is completely fine.

## 15. Pinning the exact IP while keeping the TLS hostname

~~~bash
dig api.example.test A +short
dig api.example.test AAAA +short
ip -4 route get 203.0.113.80
~~~

If you need to test against a known frontend:

~~~bash
curl -v --resolve api.example.test:443:203.0.113.80 \
  'https://api.example.test/health'
~~~

**`--resolve`** lets `curl` use a specific IP while keeping the hostname in the URL to send SNI, verify the certificate, and set `Host`/`:authority` on direct connections. If going through an HTTP proxy, the proxy may resolve DNS itself and pick a different IP; record proxy settings, logs, and the test path. Do not use a literal IP URL and then draw conclusions about hostname TLS/MTU errors when the test changed the context.

## 16. Scenario A — IPv4 Frag Needed is filtered

**Assumption:** R has an egress MTU of 1400 toward the client; server B sends 1500 B IPv4 packets with DF=1 in the B→A direction; large downloads hang.

~~~text
B -> R: IPv4 packet 1500 B, DF=1
R: egress MTU 1400, drop packet
R -> B: ICMP Type 3 Code 4 (MTU 1400)
Firewall return path: DROP ICMP Frag Needed
B: continues sending/retransmitting large packets
A: does not receive those byte ranges, ACK does not advance
~~~

**Evidence:** capture at R shows oversized packets and ICMP response; firewall logs a matching drop by tuple/time; B does not receive ICMP and does not adjust packetization; A is missing data. This is strong evidence of a **PMTUD black hole in the B→A direction**.

**Do not jump to the root cause immediately:** was ICMP blocked intentionally by policy, by a recent rollout, or by a route change? Check ACLs/change history. If approved, allow the specific required ICMP and fix the actual MTU/encapsulation, then re-measure the transfer.

## 17. Scenario B — VPN with new overhead

**Assumption:** underlay MTU 1500; a new tunnel has an assumed total overhead of 80; inner budget is 1420, yet the tunnel interface still advertises 1500. Small DF pings pass, packets near 1500 fail; uploads fail.

~~~text
Underlay Path MTU:             1500 B
Assumed tunnel overhead:         80 B
Inner IP budget:               1420 B
Configured tunnel MTU:         1500 B
Approx. inner IPv4 TCP MSS:    1380 B
~~~

**Verification:** measure overhead for the actual technology, capture inner/outer, tunnel MTU/oversize drops, and ICMP PTB. Do not use 80 B as a universal threshold for all IPsec/WireGuard/VXLAN deployments. An accurate point fix could be setting the appropriate tunnel MTU, PMTUD, or TCP MSS clamping where approved; also verify UDP since clamping does not affect UDP.

## 18. Scenario C — IPv6 Packet Too Big is blocked

**Assumption:** IPv4 works, IPv6 TCP handshake succeeds, but large transfers stall. An IPv6 router sees packets exceeding egress MTU and emits **ICMPv6 Packet Too Big Type 2**, but an IPv6 firewall discards the message.

**Verification basis:** captures at router and host, Type 2, PTB MTU field, TCP byte ranges/retransmissions, and the corresponding IPv6 route; verify whether server/edge A and AAAA serve the same application. Do not delete AAAA records just to work around the issue without understanding the mechanism; adjust ICMPv6 policy for the exact required types and paths per approval.

## 19. Scenario D — MSS clamping only works in one direction

**Assumption:** the VPN gateway clamps MSS in the client→server SYN but does not process SYN-ACK, or the reply stream takes a different path. Uploads succeed, downloads hang.

MSS in SYN/SYN-ACK refers to the **data size the advertising side can receive**. Observing only one reduced MSS does not prove the peer in the other direction received an appropriate limit. Capture both SYN and SYN-ACK, inspect MSS before/after the gateway, actual data packet sizes, and ICMP PTB in **both directions**.

MSS clamping only affects **TCP**; it does not automatically protect QUIC/UDP, DNS, or applications sending large datagrams. When failures occur in one direction, do not assume a firmware bug; it may be policy matching, asymmetric routing, or a missing rule on a second gateway.

## 20. Scenario E — Slow TLS handshake is not always MTU

A new backend uses a long certificate chain, causing HTTPS handshakes to hang after ClientHello. There are two hypothesis groups:

1. **PMTU:** the server→client data flight is split by TCP into packets too large for the path, with corresponding retransmissions and ICMP PTB/MTU drops.
2. **TLS/policy:** wrong SNI, untrusted chain, failed mTLS, TLS alert, or incompatible version/cipher.

Check curl/OpenSSL TLS errors, server TLS logs, TCP sequence/ACK, and packet sizes before/after the tunnel. **Do not lower MTU when there is already a clear hostname mismatch or TLS alert without packet loss evidence.**

## 21. Scenario F — Slow application, not PMTU

**Assumption:** reasonable DF probes succeed; TCP on the server fully ACKs the request body, but the HTTP response waits 20 seconds due to a backend database query. TTFB increases, and logs by request ID confirm query duration.

**Conclusion:** current evidence favors application/backend latency. The large body causes a longer processing workload; there is no basis to say large packets exceeded MTU. Do not reduce MSS to fix a slow query.

## 22. Scenario G — Different Path MTU between two directions

**Assumption:** A→B traverses a WAN link with MTU 1500, while B→A returns through a tunnel with inner MTU 1400. Uploads succeed, downloads fail; A→B traceroute looks normal.

**Checks:** bidirectional routes, tunnel ingress/egress counters, packets/ICMP in the B→A direction, and ACK progression at A. A one-way traceroute cannot verify the return path. If ECMP/policy routing shifts paths by 5-tuple, record the flow, timestamp, and routing state.

## 23. Similar causes to rule out

| Mechanism | Distinguishing evidence |
| --- | --- |
| Slow backend/app read | Data already TCP-ACKed, application logs/worker pool |
| Zero window | Receiver window 0, zero-window probes |
| Congestion/QoS/policer | RTT/queue drops under load, packet loss across many sizes |
| Size-based ACL/IPS | Explicit rule/policy drop logs, not necessarily MTU |
| HTTP 413/WAF/body limit | HTTP response/status and proxy logs |
| DNS/CDN selects different IP | Different resolved IP, route/edge between two tests |
| TLS trust/SNI | TLS alert, SAN/CA errors |
| NAT/conntrack | Session timeout, translation failure, asymmetric state |
| Packet capture loss | Capture drops, offload/TSO/GRO |

Do not infer an MTU black hole from a single failed ping: a **stronger pattern** is packets exceeding PMTU at a device and failing to advance, corresponding ICMP PTB/frag-needed not reaching the sender, and TCP/application retransmissions or missing byte ranges at the same time.

## 24. Decision workflow

~~~mermaid
flowchart TD
    A["Small packets pass, large transfer hangs"] --> B["Identify DNS/IP/route, exact app and data direction"]
    B --> C["Check interface/tunnel MTU, outer overhead, MSS"]
    C --> D["Test appropriate sizes, inspect ICMP PTB/Frag Needed"]
    D --> E{"Signs of packets exceeding Path MTU?"}
    E -->|Yes| F["Capture both sides of tunnel/router and return ICMP"]
    E -->|Unclear| G["Check TCP window/retrans, congestion, TLS/HTTP logs"]
    F --> H{"Proven MTU drop and broken PMTUD?"}
    H -->|Yes| I["Fix MTU/ICMP/MSS at exact point per approval"]
    H -->|No| G
    G --> J["Pick additional measurements; do not change config randomly"]
    I --> K["Verify TCP/UDP, TLS/HTTP in both directions"]
~~~

Operational checklist:

1. Record **symptoms**: who is affected, endpoint/port, payload size, upload/download, timestamp, and frequency.
2. Record the **actual path**: source IP, DNS A/AAAA, VPN/proxy, gateway, bidirectional routes, and tunnel/encapsulation.
3. Read **MTU** of interfaces, inner/outer tunnels, PMTU cache if present, and overhead per actual design.
4. Run bounded **IPv4 DF ping** and **IPv6 PTB** tests appropriate to each protocol, without treating ICMP Echo as the whole test.
5. Inspect **MSS in SYN/SYN-ACK**, TCP seq/ACK/retransmissions, and receive window on the same connection.
6. Collect **captures at source, before/after the bottleneck, and destination**, recording NAT/tunnel mappings, capture drops, and clock offsets.
7. Read **ICMP Type 3 Code 4 / ICMPv6 Type 2**, MTU/oversize drops, ACL/ICMP policer, and routing counters.
8. Separate **TLS handshake** and **HTTP/gRPC status** from packet loss; inspect logs/trace IDs.
9. Propose only the **minimum approved change**, with a rollback plan and before/after metrics.
10. Validate with the **large operation that previously failed**, matching source/destination/path, across required directions and protocols.

## 25. Mitigations and limitations

| Mitigation | When appropriate | Notes/risks |
| --- | --- | --- |
| Allow ICMPv4 Type 3 Code 4 per policy | IPv4 PMTUD notifications are lost | Exact type/direction/trust boundary, do not open all ICMP |
| Allow ICMPv6 Packet Too Big Type 2 | IPv6 PMTUD is blocked | Keep essential ICMPv6, avoid deny-all |
| Set tunnel MTU per overhead and underlay | Outer packet exceeds underlay | Must calculate per actual device and encapsulation |
| TCP MSS clamp at right hop/direction | TCP over tunnel has oversized segments | Does not fix UDP/QUIC, insufficient if PMTUD remains broken |
| Use PLPMTUD when stack supports it | Need transport-layer packet size probing | Not guaranteed enabled or self-healing |
| Fix route/tunnel topology | Asymmetric PMTU or wrong path | Requires network-wide impact assessment and rollback |

**Do not** lower MTU on all hosts to an arbitrary low value, disable DF globally, allow IP fragmentation indiscriminately, disable firewall/TLS verification, or flush PMTU caches before recording evidence. For procedural emergency mitigations, still record a snapshot, change ID, approver, and verification results.

## 26. MTU black hole investigation report template

~~~text
Incident ID; ISO 8601 timestamp + timezone:
Symptoms and small/large operation sizes tested:
Client/source IP/interface/OS, VLAN, VPN/proxy:
Hostname, A/AAAA, actual connected IP:port and protocol:
Upload or download; TCP/UDP/QUIC; IPv4/IPv6:
Bidirectional route/next hop, tunnel endpoints, overlay/underlay:
Interface MTU, tunnel inner MTU, underlay Path MTU:
Verified encapsulation overhead and source:
TCP MSS SYN/SYN-ACK, data packet sizes, seq/ACK/SACK:
IPv4 DF probe sizes/results; IPv6 PTB observations:
ICMP Type 3 Code 4 / ICMPv6 Type 2 and quoted packet:
Captures at source, before/after tunnel/router, destination:
Packet capture drops, offload, clock skew, NAT/tunnel mappings:
MTU/oversize drop counters, ICMP ACL/policer and firewall logs:
TLS handshake, HTTP/gRPC status, request/trace ID:
Competing hypotheses and ruling-out tests:
Direct cause verified by evidence:
Root cause or related change (if any):
Approved mitigation/rollback:
Post-fix verification: direction/protocol/packet size/operation:
SLO, owner, and recurrence prevention:
~~~

**How to write a cautious conclusion:**

> "IPv4 DF ping for 1500 B packets received no reply, while 1400 B packets received replies; large HTTPS downloads time out. PMTU or size-based policy is suspected, but the drop location is unconfirmed. Need to compare packet sizes, ICMP Fragmentation Needed, routes, and captures across the tunnel segment."

**When multi-point evidence is available:**

> "In session B→A over tunnel T, router R dropped 1500-byte DF=1 packets due to egress MTU 1400 and generated ICMP Type 3 Code 4. The firewall on path R→B dropped that message; B did not update its packet size and repeatedly retransmitted byte ranges unreceived by A. The direct mechanism is a PMTUD black hole. Root cause of the ACL/MTU mismatch requires checking change history."

## 27. Guided practice exercises

### Exercise 1 — 1500-byte IPv4 ping

With a 20-byte IPv4 header and 8-byte ICMP header, how many data bytes should you choose for a 1500-byte IPv4 ping packet?

**Hint:** 1500 − 20 − 8 = **1472 bytes**. On Linux use `-s 1472` and `-M do` to test DF per iputils; note ICMP policy limitations.

### Exercise 2 — IPv4 MSS at PMTU 1400

Estimate IPv4 TCP MSS when Path MTU is 1400 with no IP/TCP options.

**Hint:** 1400 − 20 − 20 = **1360 bytes**.

### Exercise 3 — IPv6 exceeding MTU

An IPv6 router receives a packet exceeding its egress MTU. Does it fragment like an IPv4 router?

**Hint:** no. An IPv6 router drops it and may emit **ICMPv6 Packet Too Big Type 2**; the source adjusts packetization.

### Exercise 4 — Size-based probing

IPv4 DF packet 1300 succeeds, 1500 fails. Is that enough to infer PMTU is exactly 1300?

**Hint:** no. Those are two probe results subject to ICMP policy. Measure further within safe limits, inspect ICMP Frag Needed, route, tunnel, and actual TCP flows.

### Exercise 5 — Tunnel overhead

Underlay PMTU 1500, assumed overhead 80. What is the inner budget and does it apply to every VPN?

**Hint:** **1420 bytes**, and no: actual overhead varies by encapsulation, outer IPv4/IPv6, encryption, and padding.

### Exercise 6 — Host PCAP showing 32 KB segments

In a sender capture there is a 32 KB TCP segment even though the network does not support jumbo frames. Is this proof that a 32 KB packet hit the wire?

**Hint:** no. TSO/GSO may split the packet after the capture point; check NIC offload, actual frames, and byte ranges/ACKs.

### Exercise 7 — HTTP body vs. IP packet

An 8 MB POST hangs, while a 100-byte GET works. Does this alone prove a PMTU error?

**Hint:** no. TCP splits the stream into multiple packets; check actual IP sizes, retransmissions, HTTP body limits, and backend logs.

### Exercise 8 — TLS hostname mismatch

TCP connects, but TLS reports a hostname mismatch. Should you lower MTU right away?

**Hint:** no. Investigate SNI/SAN and certificate verification first; only examine PMTU if there is packet-size/ICMP/retransmission evidence.

### Exercise 9 — MSS clamping and QUIC

After MSS clamping, HTTPS/TCP stops hanging, but HTTP/3 QUIC/UDP still fails. Why?

**Hint:** MSS is for TCP; UDP/QUIC has its own packetization/PLPMTUD and MTU handling. Inspect UDP packet sizes, tunnel, and ICMP PTB.

### Exercise 10 — Return path differs from forward path

Uploads work, downloads fail; traceroute A→B is normal. Is PMTU ruled out?

**Hint:** not yet. B→A may traverse a low-MTU tunnel; measure routes, captures, TCP, and PTB in that direction.

### Exercise 11 — ICMP blocked

R reports DF 1500 packets exceed MTU 1400 and generates Type 3 Code 4; a return-path firewall drops it. Explain the mechanism.

**Hint:** large packets fail to pass, the PMTU adjustment signal never reaches the sender, and the sender may keep retransmitting; fix the ICMP policy/MTU properly per design.

### Exercise 12 — Do not reduce MTU indiscriminately

An operator wants to lower every interface MTU to 1200 after an upload hangs. What evidence is needed first?

**Hint:** determine DNS IP, route/direction, tunnel overhead, ICMP PTB/frag-needed, actual TCP packet sizes, bidirectional packet captures, policies, and backend logs; apply the minimal approved fix with a rollback plan.

## Key takeaways

**"Small packets succeed while large data transfers hang"** is a signal to check **Path MTU**, not a final diagnosis. Separate **HTTP body size** from **IP packet size**, **MTU** from **TCP MSS**, **IPv4 DF/ICMP Type 3 Code 4** from **IPv6 Packet Too Big Type 2**, and inner MTU from outer tunnel overhead. Measure the exact source, destination, protocol, size, and direction; correlate routes, packet captures, ICMP, TCP sequence/ACK/retransmissions, firewall counters, and TLS/HTTP/gRPC logs. Only change MTU, MSS, or ICMP policies after gathering evidence, obtaining approval, preparing a rollback, and verifying with real application tests.
