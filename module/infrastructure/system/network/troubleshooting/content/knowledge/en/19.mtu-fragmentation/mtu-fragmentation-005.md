# Diagnosing Broken PMTUD When Essential ICMP Messages Are Blocked

A group of users accessing an internal website can still resolve DNS, TCP/443 completes its handshake, and they even receive a short status page. However, when logging in, downloading a file, or receiving a larger TLS/HTTP response, the application **stalls waiting and then times out**. On the office network it works; over VPN it fails. Some guess "the firewall is blocking HTTPS," while others propose increasing timeouts or lowering MTU on all machines. Before changing configuration, check a less visible mechanism: **Path MTU Discovery (PMTUD) is disrupted because ICMP messages reporting oversized packets do not reach the sender**.

This lesson belongs to the **MTU and Fragmentation** chapter, module **NETWORK_TROUBLESHOOTING**. The focus is defining symptoms and blast radius; measuring layer by layer DNS → IP/routing → TCP/UDP → TLS → HTTP; and collecting packet captures, firewall logs, and path details to isolate the cause rather than changing configs by guesswork.

> **Scope and safety:** The IPs `192.0.2.10`, `198.51.100.20`, `203.0.113.25`, name `app.lab.test`, and logs in this lesson are **simulated**. Packet-size tests can generate ICMP errors or network load; run only on authorized sources/destinations with low packet counts in a controlled window. Do not alter MTU, MSS, sysctl, firewalls, or production routing before confirming the cause and getting approval.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why **interface MTU**, **path MTU**, **PMTUD**, **IPv4 DF bit**, **fragmentation**, and **ICMP oversized-packet messages** are distinct concepts.
2. Distinguish **IPv4 ICMP Destination Unreachable Type 3 Code 4 — Fragmentation Needed** from **IPv6 ICMPv6 Type 2 — Packet Too Big**, and identify which side needs to receive them.
3. Recognize **PMTU black hole** symptoms: small packets/handshakes succeed, large payloads are lost or retransmitted, and the sender does not know to shrink size.
4. Calculate probe sizes and MSS limits in simple IPv4/IPv6 examples, accounting for IP/TCP/ICMP/UDP overhead and tunnel overhead.
5. Run appropriate observations on Linux/Windows using IPv4 DF `ping`, `tracepath` when available, `curl`, `ss`, `ip route get`, packet captures, and firewall logs.
6. Distinguish **truly blocked ICMP** from ungenerated ICMP, tuple mismatches, broken return paths, PMTU caches, fragmentation loss, TLS/backend timeouts, or different ECMP flows.
7. Design bidirectional control tests, report confidence levels, and verify after an approved change.

## 2. MTU, Path MTU, and MSS are not the same

### 2.1. Link MTU vs. end-to-end PMTU

**MTU (Maximum Transmission Unit)** of an L3 interface is the maximum length of an IP packet transmittable on that link per interface config/definition. On standard Ethernet, IP MTU is **1500 bytes**; this **is not** the length of the entire Ethernet frame because the frame also includes link-layer headers/trailers.

A path spans multiple hops:

```text
Client ── LAN (MTU 1500) ── R1 ── Tunnel (MTU 1400) ── R2 ── LAN (MTU 1500) ── Server
                                      ^
                         Smallest hop along the path
```

**Path MTU (PMTU)** is the largest IP packet size that can traverse **the path under consideration** without needing fragmentation on hops that do not support larger packets. In the simple diagram, PMTU in one direction can be 1400 bytes even though both client and server report interface MTU 1500.

PMTU can **differ between forward and return directions**, source/destination, VRF, VPN/tunnel, 5-tuple used by ECMP, IPv4/IPv6, and failover timing. Do not infer reverse-direction PMTU from a forward-direction ping.

### 2.2. TCP MSS and application data

**TCP MSS (Maximum Segment Size)** limits the amount of **TCP payload** inside one TCP segment; it is not IP packet MTU. In examples **without IP/TCP options or extension headers**:

| Condition | IP header | Basic TCP header | Max TCP payload by arithmetic |
|---|---:|---:|---:|
| IPv4 MTU 1500 | 20 B | 20 B | 1460 B |
| IPv4 PMTU 1400 | 20 B | 20 B | 1360 B |
| IPv6 MTU 1500 | 40 B | 20 B | 1440 B |
| IPv6 PMTU 1400 | 40 B | 20 B | 1340 B |

Ideal formula:

```text
MSS ≤ IP PMTU − IP header length − TCP header length

IPv4, PMTU 1400, basic headers:
    1400 − 20 − 20 = 1360 bytes TCP payload

IPv6, PMTU 1400, basic headers:
    1400 − 40 − 20 = 1340 bytes TCP payload
```

**Important limitation:** TCP options (such as timestamps), IPv4 options, IPv6 extension headers, IPsec, and encapsulation layers can make actual headers larger. TCP stacks normally adjust segment size for the options they send. MSS advertised in SYN/SYN-ACK is a **receive-side** property; do not double-count headers or treat one direction's MSS as proof the reverse path is clear.

A 50 KB HTTP response **does not mean** a 50 KB IP packet on the wire. TCP splits data into multiple segments; TSO/GSO on a host can make captures show a large buffer even though the NIC splits it into MTU-sized packets on the wire. Separate **application message**, **TCP segment**, and **on-wire IP packet**.

### 2.3. PMTUD does not mean "auto-fragment every packet"

**PMTUD** helps the sender discover path limits and adjust packet size. In IPv4, packets with **DF=1 (Don't Fragment)** cannot be fragmented by routers; if the next-hop MTU is insufficient, the router **drops the packet** and should emit ICMP reporting fragmentation needed. A sender receiving a valid notice can lower the PMTU it uses for that destination/flow.

With IPv4 **DF=0**, routers on some paths may **fragment** packets, yet that is not proof PMTUD works well: fragments can be filtered/dropped, NAT may handle fragments differently, and reassembly can time out. "Disable DF network-wide" is not recommended as a general fix.

With **IPv6, intermediate routers do not fragment packets**. If a packet exceeds the outgoing hop's MTU, the router drops it and sends **ICMPv6 Packet Too Big** to the source. If IPv6 fragmentation is needed, generating fragments belongs to the **sender**, not intermediate routers. ICMPv6 PTB is therefore essential for many IPv6 flows.

## 3. Which ICMP messages must pass for PMTUD to work?

### 3.1. IPv4: Destination Unreachable, Type 3 Code 4

```text
IPv4 sender 203.0.113.25       Router R1                Receiver 198.51.100.20
             |                     |                               |
             | 1500 DF=1 IP pkt    |                               |
             |-------------------->| next-hop MTU only 1400        |
             |                     X Cannot forward large packet   |
             |<--- ICMPv4 Type 3 Code 4: Frag Needed; MTU≈1400    |
             |                                                     |
             | Retry with smaller IP packet (if sender handles PTB)|
             |---------------------------------------------------->|
```

This IPv4 message is **ICMP Destination Unreachable Type 3, Code 4**, commonly called `Fragmentation Needed and DF set`. In implementations supporting RFC 1191, it may carry **Next-Hop MTU**. Some older devices/traces omit a clear MTU value; do not assume every ICMP error always fills an exact value.

**The ICMP source is typically the router unable to forward the packet**, not necessarily the destination application server. If a firewall only allows ICMP from the destination server IP and blocks all ICMP from in-path routers, the sender may miss crucial PMTUD signals.

### 3.2. IPv6: Packet Too Big, Type 2 Code 0

```text
IPv6 sender                  Router (next-hop MTU 1280)        IPv6 receiver
    |                                   |                          |
    | 1500 IPv6 packet                  |                          |
    |---------------------------------->|                          |
    |                                   X router does not fragment |
    |<------- ICMPv6 Type 2 Code 0, MTU=1280 --------------------- |
    |                                                              |
    | Resend with packet size fitting path/PMTU                    |
    |------------------------------------------------------------->|
```

**ICMPv6 Packet Too Big (Type 2, Code 0)** is a separate type, not IPv4 Type 3 Code 4. IPv6 has a **minimum link MTU of 1280 bytes** under the standard model; complex tunnel/encapsulation networks must be designed to meet IPv6 requirements. **Do not apply IPv4 DF tests to IPv6** since IPv6 lacks an IPv4-style DF bit.

### 3.3. ICMP Echo and ICMP errors are two different things

| ICMP type | What is it for? | Essential PMTUD signal? |
|---|---|---|
| ICMPv4 Echo Request/Reply (ping) | Test reachability/RTT via ICMP | Not the bottleneck-reporting message itself |
| ICMPv4 Type 3 Code 4 | Reports IPv4 DF packet cannot cross next-hop MTU | **Yes**, for traditional IPv4 PMTUD |
| ICMPv6 Echo Request/Reply | Test IPv6 reachability | Does not replace Packet Too Big |
| ICMPv6 Type 2 Code 0 | Reports IPv6 packet exceeds outgoing MTU | **Yes**, for traditional IPv6 PMTUD |
| ICMPv4 Type 3 Code 3 | Port Unreachable, typically UDP-related | Not equivalent to a PMTU error |
| ICMPv6 Destination Unreachable Type 1 | Network/host/port/policy unreachable depending on code | Not Packet Too Big |
| ICMP Time Exceeded | TTL/hop limit expired | Used in traceroute, not PTB feedback |

A network can **block ping yet allow ICMP Fragmentation Needed/PTB**, in which case PMTUD can still work. Conversely, **small ping succeeding** does not prove required PTBs are permitted. Do not demand opening all ICMP unconditionally; **permit required ICMP error messages under stateful policy, checking embedded packets and preventing spoofing**.

### 3.4. Who receives ICMP and why does the return path matter?

If the client sends large packets, ICMP PTB must return to the **client**. If the server sends large responses, ICMP PTB must return to the **server**. Hence logs looking only at the **client-side** firewall can miss cases where large server egress hits a bottleneck and ICMP is blocked **on the return path to the server**.

ICMP error messages normally include the start of the offending packet, helping the recipient match it to a connection/flow. Across NAT/conntrack or paths with proxies/tunnels, the embedded header may be the pre- or post-translation tuple; ICMP responses must be handled properly to reach the **sender of the dropped packet**. Filtering ICMP in captures solely by fixed server/client IPs can miss the **router emitting ICMP**.


## 4. How does a PMTU black hole happen?

### 4.1. Typical sequence of events

```text
Sender                 R1, link MTU 1400            Receiver
   |                           |                       |
   | Small TCP SYN ------------+---------------------->|
   |<--------------------------+--------- Small SYN-ACK|
   | TCP ACK ------------------+---------------------->|
   |                           |                       |
   | TCP data IP size 1500, DF |                       |
   |-------------------------->X large packet dropped  |
   |                           |                       |
   |         ICMP Frag Needed <+                       |
   |         blocked by firewall on sender return path |
   |                           |                       |
   | Retransmit 1500 packet -->X                       |
   | ... application times out                         |
```

The path carries small packets yet cannot carry packets exceeding PMTU. The router must send a size error; if this message **does not reach the sender**, the sender may keep trying oversized packets and create a **PMTU black hole**.

The name "black hole" describes **the phenomenon where oversized packets are lost without useful feedback reaching the sender**, not self-evident proof that a firewall filtered ICMP. PMTUD can also fail if the router **fails to emit PTB**, emits a malformed PTB, NAT/routing prevents feedback from returning to the true source, the sender ignores PTB, or a tunnel mishandles sizing. Do not label it "ICMP blocked" before checking where the message is lost.

### 4.2. Why do handshakes or small pages still work?

TCP SYN/SYN-ACK/ACK are very small. Short HTTP request headers, small DNS answers, or short health-check responses can also stay under the path limit. Only upon reaching **long TLS certificate chains, large HTTP payloads, file downloads, uploads, large JSON APIs**, or streams sending full-MSS segments do packets hit the bottleneck.

However, **application data length does not directly predict IP packet size**. TLS records undergo TCP segmentation; a small request can still be coalesced with other data; a large response can be split into small segments fitting PMTU. Observe **on-wire IP Total Length/TCP payload and retransmissions** rather than concluding from a file "> 1 MB".

### 4.3. Path broken in one direction, not both

| Direction | What is observed | Next test |
|---|---|---|
| Client → server has packets over MTU | Server misses certain requests/uploads | Capture client egress, tunnel ingress/egress, ICMP to client |
| Server → client has large responses over MTU | Client receives handshake/TLS, content download hangs | Capture server egress, router needing to send PTB to server |
| Both directions have issues | Both uploads and downloads fail as payload grows | Separate bidirectional flows, NAT/ICMP/PMTU cache |
| Only one VPN/IPv6/ECMP hash fails | Different path has different bottleneck | Pin IP, source network, connection tuple, and timestamp |

A ping **initiated by the client** mostly measures limits along **client→server** and the reliability of return ICMP Echo Replies. It is **insufficient** to prove server→client PMTU when the reverse direction is failing. On asymmetric paths, run reverse-direction tests or capture from the side actually sending oversized packets.

### 4.4. Other mechanisms that may avoid black holes without continuous ICMP

Some TCP stacks include black-hole detection/MSS reduction after repeated retransmissions. Applications may use **PLPMTUD** (Packetization Layer Path MTU Discovery) to proactively probe sizes via transport-layer feedback—such as RFC 4821/RFC 8899 variants—without relying entirely on ICMP on every leg. QUIC can apply **DPLPMTUD** and transport-level packet probing.

Consequently, two OSes/tools can behave differently on the same path: one shrinks sizes and recovers while the other times out. That **does not turn blocking essential ICMP into a good policy**; protocols, startup phases, endpoints, and recovery limits vary greatly.

## 5. How to distinguish broken PMTUD from other errors

| Observation | Compatible with PMTU black hole? | What to rule out |
|---|---|---|
| DNS OK, TCP connect OK, large file download hangs | Yes | HTTP backend, storage, rate-limit, TCP receive window |
| TLS handshake stalls after a large flight | Yes | Cert chain/TLS alert, ALPN, TLS version/cipher |
| TCP SYN timeout | Not a typical oversized-packet sign | Firewall/route/listener; is SYN actually large? |
| App immediately returns HTTP 403/503 | Insufficient to call PMTU | Auth/WAF/upstream/backend |
| 56-byte ping OK, large DF ping fails | Suggests size/MTU limit | ICMP Echo policy/rate-limit, non-equivalent path |
| Traceroute shows `* * *` at a hop | Non-specific | ICMP rate-limit or ECMP probes taking another path |
| Only VPN fails, direct OK | Possible tunnel overhead | Split DNS/proxy, source ACL, VPN auth, routing |
| TCP retransmits full-MSS packets, no ACK seen | Possible oversize drop | Congestion/loss, receiver drops, packet capture offload |
| ICMP PTB actually reaches sender, PMTU does not drop | Not just "ICMP blocked" | Malformed PTB, tuple mismatch, sender policy/cache |
| Router reports emitting PTB yet sender does not get it | Strong evidence on ICMP return path | Wrong flow in log, wrong capture/filter, spoof protection |
| Small and large requests fail identically | Less specific | DNS/routing/TLS/auth/different endpoint |

**Rule:** you need sufficient evidence of **packet size**, **where forwarding fails**, **existence/absence of relevant ICMP PTB**, and **sender behavior**. If all you have is "HTTP timeout", leave the cause as *undetermined*.

## 6. Designing control tests by size, source, and direction

### 6.1. Minimum control matrix

Suppose an HTTPS server `198.51.100.20:443`, an office client C1, and a VPN client C2:

| Source / load | Small GET health | Large GET content | Large POST payload |
|---|---|---|---|
| C1 — LAN, same FQDN/IP | HTTP 200 | HTTP 200 | HTTP 200 |
| C2 — VPN, same FQDN/IP | HTTP 200 | Timeout mid-response | Upload hangs |

This is **simulated data**, not to be taken as live metrics. The matrix favors the hypothesis of **differences by VPN path and packet size**, yet multiple variables exist: proxy/VPN route, HTTPS LB backend, session stickiness, auth, data-serving app, and HTTP method. Use the **same destination/SNI, authorized account, endpoints with appropriate test payloads, and close timestamps**, plus captures to see which packets drop.

### 6.2. Pin the exact endpoint and sending direction

- If DNS returns multiple A/AAAA records, record the **actual IP**; use `curl --resolve` when permitted to keep FQDN/SNI while pinning the exact IP.
- If the client uses a forward proxy, upstream server, or CDN, real packets may cross **multiple TCP/TLS legs**. Record which leg is being measured; do not mistake client→proxy packets for client→origin packets.
- Use the same TLS version/ALPN, or note if HTTP/3/QUIC differs from HTTP/2/TCP.
- Do not compare GET of a cached file against POST to a different backend and blame every difference on MTU.
- Collect **packet sizes, DF/IPv6, retransmissions, ICMP, and TCP/QUIC states** on both sides to complement app-level timings.

## 7. Calculating ICMP probe sizes for a simple path

### 7.1. IPv4 ping: ICMP payload differs from IP packet size

For **IPv4 without IP options**, the basic ICMP Echo header is 8 bytes and the basic IPv4 header is 20 bytes:

```text
IPv4 Total Length = ICMP data bytes + 8 ICMP header + 20 IPv4 header

Need 1500-byte packet: ping payload = 1500 - 28 = 1472
Need 1400-byte packet: ping payload = 1400 - 28 = 1372
```

Linux example, **with permission to send ICMP to the lab endpoint**:

```bash
# 1472 B ICMP data creates 1500 B IPv4 packet (basic headers), DF
ping -4 -n -c 3 -M do -s 1472 198.51.100.20

# Test ~1400 B packet
ping -4 -n -c 3 -M do -s 1372 198.51.100.20

# Upper edge (if design MTU/path permits): 1401 B packet
ping -4 -n -c 3 -M do -s 1373 198.51.100.20
```

`-M do` tells Linux to enforce IPv4 PMTU/DF control and obey the PMTU cache; some tests may **fail right at the host** before sending a packet because the route/PMTU is already known. "Message too long" at the host **does not** by itself prove a router just sent ICMP. Capture client egress and ICMP receive, and inspect cache/routes to distinguish.

If ICMP Echo is blocked by a host/firewall, ping may time out even when TCP works; the test **does not** define "the absolute largest UDP/TCP size". Treat it as a supporting probe, not a substitute for application traffic.

### 7.2. IPv6 ping: no IPv4 DF bit

With a 40 B IPv6 base header and 8 B ICMPv6 Echo header, **no extension headers**:

```text
1280 B IPv6 packet: ICMPv6 payload ~ 1280 - 40 - 8 = 1232 B
1500 B IPv6 packet: ICMPv6 payload ~ 1500 - 40 - 8 = 1452 B
```

Linux example (`ping` implementations and ICMPv6 permissions may vary):

```bash
ping -6 -n -c 3 -s 1232 2001:db8:100::20
ping -6 -n -c 3 -s 1452 2001:db8:100::20
```

`2001:db8::/32` is a documentation IPv6 range. **Do not use `-M do` as proof IPv6 has DF like IPv4.** ICMPv6 Packet Too Big is the message reporting an IPv6 router's limit. Extension headers, encapsulation, and stack fragment-header placement can affect real size; check captures/traces.

### 7.3. Empirical probe results are not "exact PMTU" without evidence

If a size-1372 probe succeeds while 1373 times out, **it is insufficient** to state PMTU is exactly 1400. The target host may apply size-based ICMP Echo policies, rate limits, ECMP paths per probe, or filter fragments/ICMP errors. Concluding 1400 requires confirming actual IP packet length, which bottleneck router emitted PTB with what MTU, forward/return paths, and application behavior on the same path.

Limit probe counts on production: large or continuous ICMP Echoes can be rate-limited, disturb monitoring, and trigger security alerts. Do not flood, scan multiple hosts/ports, or alter routing just to "find the exact MTU".


## 8. Linux: observing interface MTU, routes, and PMTU cache

### 8.1. Check local state first

```bash
# Interfaces and configured MTU; this is local link MTU, not PMTU
ip -br link
ip -d link show
ip -4 route
ip -6 route

# Route and expected source IP toward lab endpoint
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

# Interface status and counters if needed
ip -s link show
```

`mtu 1500` on `eth0` only states what **that interface** accepts per config; it does not prove tunnels/gateways share the same PMTU. `ip route get` may show cached exceptions or MTU hints on some systems/kernels, yet it is not a reliable end-to-end PMTU measurement tool. If the app runs inside a **container, network namespace, VRF, or VPN**, inspect that exact process context; default host routes may differ.

### 8.2. tracepath — a probe-specific PMTU hint tool

```bash
# When installed; behavior depends on ICMP replies and network permissions
tracepath -n 198.51.100.20

# IPv6 if lab path is configured
tracepath -n 2001:db8:100::20
```

`tracepath` normally uses UDP probes and ICMP errors to estimate path and pmtu info. A `pmtu 1400` line can be a useful hint, yet you must establish **which transport the probe used, which route, at what time, and where PTB was received**. Do not assume application TCP/443 uses the same hashed path/MTU as tracepath UDP probes, especially under ECMP, NAT, or policy routing.

If `tracepath` is missing or unauthorized, **do not install packages or modify production** just for the tool; sized/DF `ping`, routes, captures, and device telemetry can suffice to form hypotheses.

### 8.3. Real TCP sockets and retransmission signs

```bash
# Observe TCP socket state and kernel-exposed TCP metrics
ss -tin

# General networking stats, if nstat is present
nstat -az

# Depending on kernel, check TCP MTU probing mode READ-ONLY
sysctl net.ipv4.tcp_mtu_probing
```

`ss -ti` can show fields such as `pmtu`, `mss`, `advmss`, retrans, RTT, and congestion state. Specific fields depend on kernel/version and **are not an independent path measurement**. Inspect the **exact socket to the exact IP/port** within the failure window rather than attributing another connection's stats to the incident.

`net.ipv4.tcp_mtu_probing` relates to TCP probing in some Linux kernels (typically disabled/black-hole responsive/always modes). **Read only** to understand why Linux may self-recover differently from another OS; do not change production sysctls or enable probing broadly without a measurement/rollback plan.

`nstat` counters are cumulative host-wide totals and naming varies; to correlate with a failing flow, measure **before/after deltas** combined with captures. High fragmentation/drop counters may come from other workloads and do not alone prove ICMP PTB is blocked.

## 9. Windows: IPv4 DF tests and tool limitations

### 9.1. View local MTU and routes

```powershell
# IPs/interfaces, IPv4/IPv6 MTU, and relevant routes
Get-NetIPConfiguration
Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, NlMtu, InterfaceMetric
Get-NetRoute

# Inspect subinterface IPv4 MTU if needed
netsh interface ipv4 show subinterfaces
```

`NlMtu` is the L3 interface value, **not Path MTU** beyond a VPN/tunnel. Ensure you check the interface used by the application, not just the Ethernet card when a VPN is active.

### 9.2. IPv4 ping with DF and specific payload

On Windows, `-f` requests **Don't Fragment** for IPv4; `-l` is the **ICMP Echo data** size:

```powershell
# ~1500 B IPv4 packet if no IP options
ping -4 -f -l 1472 -n 3 198.51.100.20

# ~1400 B IPv4 packet in basic header model
ping -4 -f -l 1372 -n 3 198.51.100.20

# Test exact 1 B difference in lab, do not flood
ping -4 -f -l 1373 -n 3 198.51.100.20
```

A message like `Packet needs to be fragmented but DF set` may come from the OS based on local MTU or from a router returning ICMP; **do not classify the signal's origin from wording alone**. If there is no echo reply, ICMP Echo might be blocked rather than TCP PMTUD being broken.

Do not use `ping -f` for IPv6 under the assumption IPv6 has a DF bit like IPv4. When testing IPv6, pick appropriate IPv6 tools, recording extension headers/sizes and ICMPv6 PTB instead of mechanically applying 1472.

### 9.3. Test-NetConnection checks only basic TCP connect

```powershell
# Confirms TCP connect only, does not test large payloads/PMTUD
Test-NetConnection -ComputerName 198.51.100.20 -Port 443 -InformationLevel Detailed

# Pin hostname/IP when curl.exe build supports --resolve
curl.exe -v --connect-timeout 5 --max-time 20 --resolve app.lab.test:443:198.51.100.20 https://app.lab.test/health
```

`TcpTestSucceeded=True` can coexist with a black hole where the server handshakes cleanly yet **large data segments fail to reach the client**. If browser and curl differ, check proxies, IPv4/IPv6, TLS/HTTP versions, connection reuse, and cert chains; do not treat every post-connect timeout as an MTU bug.

Windows captures can use Wireshark/Npcap, Packet Monitor (`pktmon`), or approved enterprise tools. Some actions require admin privileges or produce files with sensitive data. Capture by interface, timestamp, source/destination, and failing flow; avoid disabling firewalls or altering MTU to "try your luck".

## 10. Reading packet captures: which packets drop and where does PTB go?

### 10.1. Choosing filters that do not drop router ICMP

Example on a Linux client or server (substitute interface for environment):

```bash
# Endpoint TCP/443 and all ICMP/ICMPv6 at the capture point
# Do not filter ICMP by 'host server' because ICMP may come from intermediate routers.
sudo tcpdump -ni eth0 -tttt -vvv -c 200 \
  '(tcp and host 198.51.100.20 and port 443) or icmp or icmp6'

# Only IPv4 Fragmentation Needed and ICMPv6;
# if authorized to capture for clear size-error comparison
sudo tcpdump -ni eth0 -tttt -vvv -c 120 \
  '(icmp and icmp[0] == 3 and icmp[1] == 4) or icmp6'
```

Note that these filters assume capturing at a point seeing IPv4/IPv6 **unmodified by encapsulation**. On a VPN gateway, to see outer ICMP capture on the underlay interface; to see inner IP packets inside the tunnel capture on the overlay. Avoid filtering solely by TCP source/dest port when IP fragmentation strips transport headers from trailing fragments.

### 10.2. Suggested Wireshark display filters

```text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
ip.flags.df == 1
ip.len > 1400
tcp.analysis.retransmission
tcp.analysis.lost_segment
```

These filters only **find candidates**; they do not by themselves prove causality. `ip.len` is the **IPv4 packet** size, not `frame.len`; IPv6 packet size requires reading IPv6 header + payload and extension headers. TCP analysis classifies retransmissions based on packets visible at the capture point; when a capture drops packets, `lost_segment` labels do not prove packets were lost on the network.

### 10.3. Must match ICMP PTB with the offending packet

A log may show:

```text
10:00:01.100 server -> client: IPv4 length 1500, DF=1, TCP:443 -> :53124
10:00:01.102 router -> server: ICMP Type 3 Code 4, next-hop MTU 1400
                    quoted packet: server:443 -> client:53124
```

The **quoted original packet** inside ICMP is used to match IP/protocol/ports or info sufficient to identify the flow. If ICMP arrives late or quotes too few bytes, matching can be hard; do not take a PTB from another connection as evidence for the incident. NAT can alter quoted headers; session translation logs are needed for correlation.

An ICMP PTB can be spoofed on the Internet; OSes/firewalls may validate error content against state and discard **mismatched PTBs**. If the sender sees raw PTB in a capture yet does not update PMTU, check security policies, source validation, quoted headers, and TCP/QUIC stack handling—**do not simply say "ICMP is not blocked so everything is OK"**.

### 10.4. Host offloading can skew observed sizes

TSO/GSO (on sender) or GRO/LRO (on receiver) can make host captures show buffers/segments exceeding physical MTU. That **does not mean** a 64 KB IP packet traveled across a 1500-MTU Ethernet cable. When needing to prove **on-wire packets**, prefer capturing at a suitable external point (SPAN/TAP), gateway/tunnel dataplane, or observing IP Total Length post-segmentation; clearly mark capture location and offload settings.

Do not disable offload on production systems just to "make the PCAP look nicer"; doing so can affect CPU/load/throughput and change symptoms. If testing offload in a lab, plan and document the change conditions.

## 11. Proving ICMP PTB is blocked, not just inferring from timeouts

Suppose router R1 is a 1400-MTU bottleneck, and server S sends 1500 DF packets to client C. Design **bidirectional** evidence:

| Observation point | Expected evidence | Inference |
|---|---|---|
| **Server egress** | IPv4 length 1500 DF=1 packet actually leaves server | Packet large enough to hit bottleneck exists |
| **R1 ingress** | Receives that exact packet | Confirms packet reached the hop under test |
| **R1 forwarding** | Does not forward due to next-hop MTU 1400; counter/trace shows size reason | Distinct from firewall ACL drop/congestion |
| **R1 ICMP egress** | Emits ICMP Type 3 Code 4, matching quoted packet, MTU 1400 | Router generates PMTUD signal |
| **Firewall ICMP ingress** | Receives ICMP from R1 and matches drop/deny rule | **Direct proof ICMP is blocked** |
| **Server ICMP ingress** | Does not receive this message in synchronized window | Consistent with PTB lost on return path |
| **Server TCP** | Retransmits same-size packet or fails to lower PMTU | Sender behavior explains timeout |

If R1 **does not emit ICMP**, the fault cannot simply be called "firewall blocked the sent ICMP"; investigate R1/tunnel/ICMP generation/rate limiting itself. If the firewall shows **allow** yet the server never receives it, check routing/NAT/zones past the firewall. If the server **receives PTB** yet still sends large packets, inspect sender stack, quote validity, PMTU cache/PLPMTUD, offload, and other flows.

A firewall may process ICMP errors under **related/established** rules using the quoted packet; if an error traversing NAT cannot be mapped back to the exact flow, it may be marked invalid. Thus do not merely check "allow ICMP type3/code4"; verify rules/policies **for the actual flow and direction**, with logs/counters. Do not disable all ICMP source checks or open all ICMP unconditionally as a quick fix.

## 12. MTU in tunnels, overlays, and VPNs

### 12.1. Why does a 1500 interface carry smaller inner packets through a tunnel?

Tunnel encapsulation inserts **outer IP/UDP/GRE/IPsec/VXLAN/WireGuard headers and encryption/authentication overhead**, shrinking the space left for the inner IP packet when underlay MTU is fixed.

```text
Underlay IP MTU = 1500 (example)
Total encapsulation overhead = 60 bytes (example only)
=> Usable inner packet MTU roughly 1440 bytes

Client sends 1500 DF inner packet
    |
VPN/Tunnel gateway needs to add 60 bytes of outer headers
    |
Outer packet exceeds 1500 -> needs appropriate MTU/PMTUD handling
```

Do not use `60 bytes` as a constant for every tunnel. Overhead varies by IPv4/IPv6 underlay, ESP mode, UDP encapsulation, VLAN, VXLAN, GRE, WireGuard, options/tags, and vendor design. A tunnel may support outer fragmentation/reassembly or emit required ICMP back to the inner source; verify behavior by capturing **both inner and outer**.

### 12.2. Asymmetric paths/encapsulation between directions

```text
C1 -> R1 -- VPN tunnel A (effective MTU 1400) --> R2 -> S
C1 <- R1 <-- another path / failover ------------ R2 <- S
```

Configured tunnel MTUs on both ends may differ; ECMP/hardware offload switches paths and PMTU shifts on failover. Underlay ICMP sometimes quotes the **outer packet**; the gateway must handle it and relay needed info to the inner packet sender per tunnel mechanics. When seeing ICMP on the underlay that the inner client misses, check **whether the gateway relays/translates the signal** rather than blaming the client-edge firewall immediately.

### 12.3. IPv6 and minimum MTU requirements

IPv6 generally assumes links have at least a **1280-byte** MTU. If an underlay/tunnel constraint prevents inner IPv6 from carrying minimum-sized packets, the tunnel implementation must handle fragmentation/encapsulation properly at the **endpoints** per standard and design. Intermediate IPv6 routers **do not** fragment IPv6 packets; ICMPv6 PTB must be handled safely so the sender adjusts size.

Do not arbitrarily reduce IPv6 MTU below 1280 as a routine workaround; first determine encapsulation overhead, PMTUD, routes, and the tunnel's ability to provide a compliant IPv6 path.


## 13. MSS clamping: a conditional workaround, not "fixing PMTUD"

### 13.1. Why can editing MSS in SYN make TCP run?

An in-path device can modify the **TCP MSS option** in SYN/SYN-ACK per known PMTU/tunnel so TCP peers pick segment payloads small enough to fit the path. In the IPv4 PMTU 1400 and basic-header example, 1360 MSS is the **ideal calculated value**; real options and policies must also be accounted for by stacks/devices.

```text
Client ---- TCP SYN, advertised MSS 1460 ----> VPN gateway
VPN gateway (MSS clamped per policy) --------> Server sees MSS ≤1360

Server sends smaller TCP data segments per received MSS
  => IPv4 packets typically do not exceed tunnel limit 1400
```

If server→client regularly sends oversized TCP segments and ICMP Frag Needed messages are blocked, MSS clamping can **stop TCP timeouts**. However, that does not make ICMP PTB "work again"—it only **avoids generating too many packets above PMTU for TCP flows with MSS negotiation**.

### 13.2. Limitations to document clearly

- MSS is a **TCP SYN/SYN-ACK** option; it does not apply to UDP/QUIC, ICMP, or non-TCP IP traffic, and does not fix all packet-size issues.
- The device must observe the handshake and apply policy in the right direction/tunnel. Existing TCP connections usually do not retroactively update advertised MSS from a new rule.
- MTU changes on route shifts, VPN roaming/failover, ECMP, or tunnel overhead changes; a fixed MSS may be **too high or too low** for some paths.
- Too low an MSS increases segment count/overhead and hurts throughput; do not set tiny MSS globally on guesswork.
- Multi-layer tunnels, IPsec, or offloaded traffic are not fully governed by MSS clamping at a single gateway.

**Priority order:** identify the bottleneck and ICMP feedback, and fix policies for **valid ICMP PTB/Fragmentation Needed** per design. Only pick **scoped** MSS clamping or MTU adjustments when architecture/devices require it, after measuring and preparing rollback.

### 13.3. Why can lowering MTU on a client mask the root cause?

If a client lowers interface MTU from 1500 to 1400, the client may stop sending large packets on the **client→server path**, recovering the app in that test. Yet the server can still send large packets to the client when the server lacks PMTU feedback. Meanwhile, non-tunneled apps or other flows will use a smaller MTU, increasing overhead.

Thus "changing client MTU fixed it" is a **control result supporting a size hypothesis**, not enough to blame root cause on **blocked ICMP**. Verify server→client and how routers/firewalls actually handle PTB.

## 14. PMTUD across protocols: TCP, TLS, DNS, QUIC, and UDP

### 14.1. TCP retries and black-hole probing

TCP retransmits when no ACK arrives. If a packet is dropped due to small MTU and PTB feedback is lost, the sender may resend the same segment size multiple times. Some stacks lower size after timeouts or probe PMTU without relying solely on ICMP; OS version and config differences produce symptoms ranging from **long hangs** to **slowness followed by recovery**.

```text
Server: 1460 B TCP data in 1500 B DF=1 IPv4 packet
Router: next-hop MTU 1400 -> discard + ICMP Needed
ICMP:   blocked before reaching server
Server: retransmits same large packet or applies black-hole detection
Client: waits for data; after timeout, app may error out
```

Do not treat a lone `tcp.analysis.retransmission` label as proof of MTU. Congestion, queue overflow, wireless loss, delayed ACKs, or capture drops can also cause TCP retransmissions.

### 14.2. TLS certificate chains and HTTPS "only small pages load"

A TLS handshake has multiple flights. Certificate chains and related messages can be larger than the initial handshake; in TLS 1.3, Certificates are usually **encrypted** after ServerHello so passive captures cannot necessarily read the cert. When a flight is lost by TCP due to packets exceeding PMTU, users may see `SSL handshake timeout` even though the certificate is completely valid.

Distinguish clearly:

| TLS observation | Investigation path |
|---|---|
| No TCP SYN-ACK | Pre-TLS; route/firewall/listener |
| TCP good, silent handshake with large TCP data/retransmissions | PMTU, packet loss, tunnel, TCP receive path |
| Clear TLS alert or verification error | Cert/chain, SNI/ALPN, TLS policy, and clock |
| TLS succeeds, immediate HTTP 503/504 | Proxy/backend/upstream; do not default to MTU |
| TLS succeeds, large response slow/hangs while small OK | PMTU/transport is a hypothesis; compare packet sizes |

Do not use `curl --insecure` or disable TLS verification as an "MTU fix". If a TLS cert is genuinely invalid, skipping validation only hides a security flaw.

### 14.3. Large UDP DNS and EDNS(0)

Small DNS queries and answers can cross UDP/53 fine; large DNSSEC/record answers may need larger UDP payloads, IPv4 fragmentation, or fail across firewalls/tunnels. DNS clients may time out even while short names resolve.

If the server returns a DNS response with **TC=1 (truncated)**, the resolver may retry over TCP/53. This is DNS's size-handling mechanism, **not proof that ICMP PTB is blocked**. With EDNS(0), the advertised UDP receive buffer size affects response size; **1232 bytes** is often used to reduce fragmentation risk on minimum-MTU IPv6 paths without extension headers, yet it is not a universal fix for every network.

Check whether DNS responses reach the client, UDP/IP fragments, required ICMP, TCP fallback, and resolver logs; do not alter EDNS buffer sizes org-wide before isolating the failing path.

### 14.4. QUIC/HTTP3 and the minimum Initial limit

QUIC runs over UDP. In **QUIC v1**, datagrams carrying **client Initial** must have **at least 1200 bytes of UDP payload**; with basic IPv4/IPv6 headers, total packets are roughly **1228/1248 bytes**, excluding extensions/encapsulation. This passes normal path MTUs yet can hit trouble when tunnels or firewalls mishandle large UDP.

**There is no TCP MSS clamping for QUIC.** QUIC uses its own transport mechanics, packet loss detection, connection IDs, and potentially DPLPMTUD depending on implementation. Working HTTP/2/TCP **does not prove HTTP/3/UDP works**, and vice versa; CDNs/LBs/policies may also serve the two paths differently.

```bash
# Check if curl build supports HTTP/3
curl -V

# Only when tool supports it and lab endpoint offers HTTP/3
curl --http3-only -v --connect-timeout 5 --max-time 20 \
  https://app.lab.test/health

# Control test with HTTP/2 over TCP/TLS
curl --http2 -v --connect-timeout 5 --max-time 20 \
  https://app.lab.test/health
```

`--http3-only` prevents silent fallback to TCP; if the `curl` build lacks HTTP/3 support, that is a **tool limitation**, not a UDP timeout. When the QUIC handshake exchanges bidirectional packets yet HTTP/3 returns an application error, do not equate it with a PMTU black hole.

## 15. Firewalls: allowing essential ICMP while maintaining security policy

### 15.1. Not an "allow all ICMP" rule

ICMP PTB/Fragmentation Needed is **error feedback** for a flow. A secure firewall should permit **valid ICMP errors** across the right zones/directions per policy, validate quoted headers against stateful flows, apply reasonable rate limits, and prevent spoofing.

| Common policy | Operational risk | How to check |
|---|---|---|
| Deny all inbound ICMP | Blocks PTB/Frag Needed needed by sender | Log ICMP Type/Code, source router, quoted tuple |
| Allow only ICMP Echo | Ping works yet PMTUD remains blocked | Look for type3/code4 or ICMPv6 type2 |
| Allow ICMP only from exact server IP | PTB emitted by router with different IP gets dropped | List valid router sources and verify packets |
| NAT fails to handle related ICMP errors | Feedback not mapped back to post-NAT flow | Conntrack/session translation, quoted packet |
| Overly aggressive ICMP rate limit | Required PTBs fail to arrive under load | Counters, matched drop/time window |
| Allow without content inspection | Risk of spoofed ICMP affecting sessions/PMTU | Stateful validation/anti-spoofing policy |

Do not rely solely on a log reading `icmp denied`: you need **type, code, sender, direction, IPs, and the quoted original header**. An error may originate from an internal MTU link yet pass a firewall on the **sender's return path**, separate from the data path under review.

### 15.2. IPv6 PTB is special

ICMPv6 serves foundational roles beyond PMTUD (Neighbor Discovery, Router Advertisement, etc.). A "block all ICMPv6" policy can break both reachability and PMTUD; yet "open ICMPv6 completely" does not equal security. Per organizational policy, permit valid **ICMPv6 Type 2 Packet Too Big**, alongside essential ICMPv6 types, with source/flow validation and rate control.

If an IPv6 firewall sits on a VPN gateway, inspect both **inner IPv6 PTB** and **outer ICMP/ICMPv6** related to the tunnel, since feedback may need relaying from the underlay back to an inner sender.

### 15.3. Proving where PTB is blocked

A well-evidenced case usually shows: R1 receives oversized DF packet → R1 emits matching PTB → firewall F receives and logs **drop** for that matching PTB → sender **receives nothing** → sender continues emitting oversized packets. Then concluding "F blocks ICMP required for PMTUD" is far better grounded than "large ping timed out".

If F logs allow yet the sender gets nothing, trace past firewall egress, return routing, NAT translation, and host OS. If the sender receives ICMP yet fails to shrink packet size, check quoted header/source validation, cache, and sender implementation; do not blame the firewall.

## 16. Statefulness across NAT, HA firewalls, and ECMP

### 16.1. ICMP must map back to the exact flow

A NAT gateway can rewrite source IP/port of TCP/UDP packets. ICMP PTB emitted downstream carries **quoted packet headers using the post-NAT tuple**; the NAT device must look up the mapping to deliver feedback to the true private-network endpoint. If conntrack zone/state is wrong, NAT lacks the session or policy marks ICMP invalid, so the original sender may never see PTB.

A conntrack entry existing does not prove ICMP feedback is forwarded; inspect **ICMP ingress/egress with matching quoted tuple** at NAT. Do not flush the conntrack table to test a hypothesis since it breaks active sessions.

### 16.2. Asymmetric ECMP paths or failover

An application may connect cleanly from client A yet fail from client B because ECMP hashing picks a tunnel with a different MTU. Even from the same source/dest, changing source port sends the flow down another branch. UDP/ICMP traceroute may **not** follow the same next-hop as TCP/443.

In an HA firewall cluster, data packets might traverse node F1 while return PTB arrives at F2 lacking matching state. The fault then is **ICMP state/routing** rather than "all ICMP was disabled". Collect HA state sync, session IDs, and flow paths before changing policy.

### 16.3. PMTU cache and measurement timing

A sender may retain a PMTU estimate for a period; after a route/failover change, a later attempt may use a different size. An HTTP request succeeding after a few retries does not prove ICMP was opened, because TCP/PLPMTUD may re-probe automatically. When collecting data, record **exact new-connection timing, whether PMTU was already cached, packet sizes, and path**. Do not flush all routing/PMTU caches on production to force reproduction.


## 17. Case study A — VPN lowers PMTU, firewall blocks ICMP Frag Needed

**Simulated context:** branch employees call an API over VPN. Same FQDN/IP `app.lab.test → 198.51.100.20`, TCP/443 and HTTP health checks succeed, yet uploading documents or large JSON POSTs hangs. Directly outside VPN it works.

### 17.1. Evidenced timeline

```text
10:10:00.000 Client C 203.0.113.25:53124 -> Server S 198.51.100.20:443
             TCP SYN/SYN-ACK/ACK complete over tunnel
10:10:00.040 Client sends IPv4 TCP data length 1500 DF=1
10:10:00.043 Router R1: tunnel egress link has effective MTU 1400
             discards data packet, emits ICMPv4 Type 3 Code 4 MTU=1400
10:10:00.044 Firewall F receives ICMP from R1 to C, logs DROP ICMP T3/C4
10:10:00.050 Client C receives no PTB; TCP keeps retransmitting large segment
10:10:15.000 Application timeout
```

Here the **client→server** upload payload is the failing direction. Measurements include client egress capture, tunnel R1 ingress, R1 PTB egress, firewall ingress/drop, and client ICMP ingress; PTB's quoted header matches the failing TCP flow. That **proves specifically** where feedback was blocked, rather than guessing from "VPN has overhead".

### 17.2. Control tests and action

- Same client, same IP/SNI over direct path: large request completes.
- Same VPN, small packets pass; packets exceeding MTU drop at R1.
- Testing another new connection shows the same pattern, not just stale TCP connection cache.
- Network team confirms F's policy **permits forwarding valid ICMP errors** to senders per policy and updates it via an approved change while keeping anti-spoof validation.

**Post-check:** client receives valid PTB, shrinks packet size or transport adapts, large uploads complete; HTTP/2/TCP, QUIC if applicable, and control networks show no degradation. Do not lower MTU across all laptops or open all ICMP from the Internet.

## 18. Case study B — Client-side ping passes yet large server TLS response hangs

**Simulated context:** client `203.0.113.25` accesses web `198.51.100.20`. TCP handshake and short client→server request succeed. Server begins sending a large TLS handshake flight/certificate chain or HTTP response with substantial data; client misses certain segments.

### 18.1. Looking only at the client misleads

```text
Client -> Server: SYN, ACK, small ClientHello all arrive
Server -> Client: long TCP data segments
A gateway on Server -> Client has MTU 1400
Router cannot forward 1500 DF=1 IPv4 packet
Router sends ICMP Fragmentation Needed back to SERVER (data sender)
Server-side firewall blocks ICMP feedback
Server keeps retransmitting, client waits for TLS/HTTP
```

Running `ping -M do -s 1472` from the client to the server may **succeed** along the client→server direction and ICMP Echo path. That does not rule out a small PMTU in the **server→client** direction. Even with reverse pings, if the server/CDN uses a separate flow path, application traffic packet captures are still needed.

### 18.2. What must be proven?

1. Which step client logs stall at: pre-TCP, during TLS handshake, or during HTTP.
2. What IP packet size, DF flag, and retransmissions leave server egress.
3. Which router on **server→client** fails to forward packets.
4. Did the router emit PTB back to the **server**? Where did a firewall log drops?
5. Did the server receive PTB and did TCP PMTU/MSS change?

**TLS 1.3 note:** Certificates can be encrypted on the wire; un-decrypted captures cannot conclude the cert "was never sent". Inspect TLS endpoint logs and TCP packet sizes. If a genuine `certificate expired` TLS alert occurs, that is a verification issue, not PMTUD.

## 19. Case study C — IPv6 Packet Too Big mistaken for unnecessary ICMP

**Simulated context:** dual-stack system where IPv4 HTTPS works normally, and IPv6 TCP to `2001:db8:100::20` works for small packets yet hangs on large data transfers.

### 19.1. Simulated evidence

```text
IPv6 sender -> router R6: packet size 1500
R6 outgoing path MTU 1280
R6 -> sender: ICMPv6 Packet Too Big, Type=2 Code=0 MTU=1280
IPv6 firewall: rule "block ICMPv6 error", action DROP
Sender: sees no PTB, resends oversized packets
```

In IPv6, routers **do not fragment** packets. This is neither IPv4 ICMP Type 3 Code 4 nor an IPv4 `ping -f`. The system can still complete Neighbor Discovery, TCP handshakes, and small ICMPv6 Echoes normally while **Packet Too Big** is denied on its way back to the sender.

### 19.2. Policy-compliant action

Administrators confirm ICMPv6 **Type 2** from the router toward the sender is blocked and quoted packets are valid. Adjust the rule for the **exact direction/zone/type, with anti-spoofing and appropriate rate limits**. Verify the sender lowers packet size and IPv6/HTTPS succeeds, while confirming ND/RA and other IPv6 groups remain unaffected.

Do not move all clients to IPv4 as a "long-term fix" when IPv6 is a supported part of the system. If the IPv6 path genuinely cannot carry minimum 1280-byte packets, examine tunnel/link design rather than lowering MTU further.

## 20. Case study D — ICMP reaches sender yet sender ignores it due to flow mismatch

**Simulated context:** a NAT firewall translates the client's source IP/port; an upstream router returns ICMP Fragmentation Needed to the NATed public IP. Captures outside NAT show PTB, yet the client inside does not receive it; firewall logs report invalid related ICMP.

### 20.1. Why "ICMP is on the wire" is not enough

```text
Client inside:   10.20.0.30:53124 -> 198.51.100.20:443
NAT outbound:    203.0.113.25:62010 -> 198.51.100.20:443
Router PTB:      ICMP to 203.0.113.25
Quoted header:   203.0.113.25:62010 -> 198.51.100.20:443
NAT state:       deleted, wrong zone, or cannot map quoted tuple
Result:          ICMP never reaches client 10.20.0.30
```

Data traffic may traverse stateful device A while return PTB crosses B; B lacks session mapping. This case is not simply **a rule blocking all ICMP**, but **the ability to translate/match ICMP errors against conntrack/session state**.

### 20.2. Point-by-point diagnosis

- Capture PTB at NAT ingress, confirming Type/Code, dest IP, and quoted tuple match the dropped flow.
- Collect NAT session/conntrack entry at the same timestamp, original/translated tuple, and zone.
- Check policy handling of **related ICMP errors** and whether it is flagged INVALID.
- Check NAT egress toward the client; if the packet reached the client yet the OS ignored it, inspect quoted packet/source validity and stack logs.
- With HA/asymmetric routing, compare the node holding state vs. the node receiving PTB.

**Do not fix by disabling all ICMP checks.** Policy should validate and permit stateful PTBs with proper anti-spoofing, while ensuring routing/sessions deliver feedback to the sender.

## 21. Case study E — HTTP error present, not PMTUD

**Simulated context:** a VPN client complains "cannot upload files." An engineer suspects PMTU because the file is larger than other requests. Yet captures and logs show:

```text
TCP SYN/SYN-ACK/ACK: OK
TLS handshake:    OK, certificate trusted
Client POST:      server/proxy receives full request
HTTP response:    413 Content Too Large from reverse proxy
Large packet DF discard: none seen in measurement window
```

`HTTP 413` is a **meaningful HTTP-layer response**, usually indicating a request size limit by policy/server. The client received a reply; there is no evidence of blocked ICMP PTB. Investigate proxy upload limits, app request size, logging, and policy instead of altering MTU/ICMP.

A similar situation is a server returning `403` from WAF, `503` from backend, or a clear TLS verification error. These issues can coexist with another PMTU issue on a path, yet **must not be treated as MTU evidence solely because the request contains many bytes**.

## 22. Case study F — MSS clamping fixes TCP yet QUIC still fails

**Simulated context:** a VPN network has a low PMTU. Operations configured TCP MSS clamping per design; HTTP/2 over TCP/443 works fine even though ICMP feedback to some sources is still misaligned with policy. Browsers trying HTTP/3 over UDP/443 still time out.

### 22.1. Cross-protocol matrix

| Test on same FQDN/IP when supported | Simulated result | What not to infer |
|---|---|---|
| TCP/443 SYN, MSS clamped | TCP completes | All PMTUD has recovered |
| HTTP/2/TCP, large GET response | HTTP 200 | UDP/443 is definitely fine too |
| QUIC/HTTP3, UDP/443 Initial | Initial dropped by policy/MTU or no reply | TCP MSS clamping can handle QUIC faults |
| ICMP PTB for UDP flow | Denied in logs in a zone | Must open all ICMP on every interface |

**MSS clamping does not apply to UDP.** QUIC uses its own packet/PMTU logic; UDP payload size, QUIC Initial, token/Retry, anti-amplification, and NAT sessions can all play a role. You need a real HTTP/3-only client, captures of Initial/responses, underlay MTU, and ICMP errors **for the exact UDP flow**.

### 22.2. Full verification after change

If operations updates ICMP policy per standard and retains MSS clamping, measure **both TCP/HTTP2 and UDP/HTTP3** on the affected network rather than checking TCP alone. Do not assume QUIC failure is always PMTU: the endpoint may not support HTTP/3, UDP/443 may be intentionally blocked, or version mismatch / anti-DDoS policies may apply. Clearly distinguish transport faults from intended policy.

## 23. Case study G — Tunnel creates packets exceeding underlay, yet router emits no PTB

**Simulated context:** tunnel R1→R2 encapsulates 1450 inner IP, adding ~60 bytes of encapsulation so outer packets exceed the 1500 underlay MTU. The link experiences heavy packet loss, yet captures inside the tunnel show no ICMP PTB reaching the client.

### Evidenced verification steps

1. Identify **inner/outer interface MTU** and actual measured overhead for the tunnel mode.
2. Capture at R1 before encapsulation and at R1 underlay egress: are outer packets generated, and what is their on-wire size?
3. Does the underlay router receive oversized outer packets, set DF or apply an IPv6 rule, and emit proper PTB?
4. If R1 receives PTB for the **outer flow**, how did R1 process/shrink outer packet size or notify the **inner flow** sender?
5. If no PTB was generated, check **tunnel endpoint PMTUD handling, encapsulation/fragmentation config, offload, and counters**, without claiming a firewall blocked a non-existent ICMP message.

The right fix may be configuring tunnel MTU/PMTUD/fragmentation or adjusting endpoints per design, **not** merely opening inbound ICMP at the client. Minimum IPv6 paths and QUIC Initial packet viability must be tested after changes.

**Key lesson:** know **at which layer packets exceed MTU** and **who needs to receive feedback**. Absence of ICMP at the client does not mean all ICMP was filtered; sometimes the tunnel gateway is where feedback arrives or is mishandled.


## 24. Evidence-based diagnostic workflow: from timeout to conclusion

### 24.1. Ten steps to narrow the cause

1. **Define the symptom:** source/client, FQDN and real IP, URL, app, VPN/IPv4/IPv6, timestamp, and whether failure occurs at TCP/TLS/HTTP or data transfer.
2. **Pick controls:** same dest/SNI, same time across LAN and VPN; same app with small/large requests; split upload and download into two directions.
3. **Check baseline path:** DNS, A/AAAA records, routing, TCP connect, and certificate validation; avoid blaming MTU for unreachable DNS or TCP SYN.
4. **Identify suspect packets:** IPv4 Total Length/DF or IPv6 packet size, source/dest/ports/sequence, direction; do not equate file size with IP size.
5. **Find the bottleneck:** interface/tunnel MTU, underlay overhead, route/VRF/ECMP, first hop where oversized packets fail to forward.
6. **Check ICMP generation:** does the router create the right Type/Code/MTU and quote the offending packet, or drop for another reason?
7. **Trace the return path:** which firewall/NAT/tunnel does ICMP PTB cross, are there drop logs or invalid state, did it reach the sender?
8. **Check the sender:** did it receive the notice and update PMTU/segment size? Does TCP retransmit the same size or proactively probe smaller? Could capture offload mislead?
9. **Evaluate the solution:** fix valid ICMP error policy, tunnel MTU, routing/state; MSS clamp/PLPMTUD when aligned with design; check security and app impact.
10. **Post-check:** retest working and failing flows, packet sizes and PTB flow, real TCP/TLS/HTTP, IPv4/v6, TCP/UDP as required; record before/after results.

### 24.2. Decision flowchart

```mermaid
flowchart TD
    A["HTTPS/VPN/UDP error or timeout"] --> B["Record FQDN/actual IP, source, protocol, path, and time"]
    B --> C{"Did DNS and TCP/QUIC handshake complete properly?"}
    C -->|"No"| D["Isolate DNS, route, firewall, listener, TLS/QUIC"]
    C -->|"Yes"| E["Compare small/large requests and direction; capture packet sizes"]
    E --> F{"Do any packets exceed link/PMTU on path?"}
    F -->|"Unproven"| G["Check tunnel/route/ECMP, application logs, and captures"]
    F -->|"Yes"| H{"Did router emit PTB for exact flow?"}
    H -->|"No"| I["Check router/tunnel generation, rate-limit, or other drops"]
    H -->|"Yes"| J{"Did PTB reach sender?"}
    J -->|"No"| K["Compare captures/firewall/NAT/related ICMP, return path"]
    J -->|"Yes"| L{"Did sender shrink packet size and retry?"}
    L -->|"No"| M["Check quoted tuple, PMTU cache, stack, offload"]
    L -->|"Yes"| N["Re-check TCP/UDP/TLS/HTTP and any other bottleneck"]
    D --> O["Report hypotheses/evidence; do not fix blindly"]
    G --> O
    I --> O
    K --> O
    M --> O
    N --> O
    O --> P["Approved change and re-run entire control matrix"]
```

**Do not treat the flowchart as an automated root-cause machine:** a path can simultaneously drop PTB and have a wrong TLS cert or backend HTTP 503. Once the first fault is fixed, re-run the business flow to uncover any remaining issues.

## 25. Self-check exercises with answers

**Exercise 1.** An Ethernet interface reports MTU 1500. Can you conclude a 1500-byte IPv4 packet traverses the entire VPN path?

*Answer:* No. Interface MTU is not PMTU; tunnels/overlays add overhead making the bottleneck smaller. You need route/encapsulation details, packet captures, and PTB notices if packets exceed limits.

**Exercise 2.** With a 20 B IPv4 header, 8 B ICMP Echo header, and no IP options, roughly how many bytes is the IP packet created by `ping -s 1472`?

*Answer:* `1472 + 8 + 20 = 1500` bytes. On Linux use `ping -4 -M do -s 1472` to test IPv4 DF when authorized; distinguish local errors from router ICMP in the output.

**Exercise 3.** If actual IPv4 PMTU is 1400, basic TCP header is 20 B, and IPv4 header is 20 B, what is the maximum calculated MSS payload?

*Answer:* `1400 − 20 − 20 = 1360` bytes in a **no-options** model. Real TCP/IP options and tunnel handling may alter the effective number.

**Exercise 4.** Which ICMP reply reports that an IPv4 DF packet cannot cross the next-hop MTU?

*Answer:* **ICMPv4 Destination Unreachable Type 3 Code 4** — Fragmentation Needed. The router may include next-hop MTU.

**Exercise 5.** Which ICMP type is the size signal for IPv6 PMTUD?

*Answer:* **ICMPv6 Packet Too Big Type 2 Code 0**. IPv6 routers do not fragment packets in transit.

**Exercise 6.** A 56 B ICMP Echo ping succeeds, yet large HTTPS responses time out. Does this prove the firewall blocks PTB?

*Answer:* Not yet. Small pings do not test PMTUD feedback; you must prove oversized DF packets hit a bottleneck, the router emitted PTB, PTB was lost on the return path to the sender, and the sender did not shrink sizes.

**Exercise 7.** Router R1 logs emitting PTB with the exact quoted TCP flow, firewall F logs denying that PTB, the server sees no PTB and retransmits 1500 DF packets over a 1400-MTU link. What level of conclusion is warranted?

*Answer:* Strong evidence that **F blocked PMTUD feedback for the measured flow**, explaining why large packets are retransmitted. Confirm intended policy and take approved action, without concluding all ICMP across every network is blocked.

**Exercise 8.** The server sends large packets to the client, yet client→server DF ping 1472 succeeds. Is a PMTU black hole in the server→client direction ruled out?

*Answer:* Not yet. PMTU can differ by direction and path hashing. Capture and test from the **server/data sender**, checking ICMP returning to the server.

**Exercise 9.** Wireshark on the server shows "64 KB TCP segment" while NIC MTU is 1500. Is that enough to prove a router dropped a 64 KB IP packet?

*Answer:* No. **TSO/GSO/GRO/LRO** can make host captures show large buffers before/after offload. Check on-wire packet sizes at an appropriate observation point.

**Exercise 10.** HTTP/2 over TCP works after MSS clamping, yet QUIC/HTTP3 over UDP/443 still times out. Does that mean MSS clamping failed?

*Answer:* No. MSS clamping only applies to TCP SYN/SYN-ACK and does not affect QUIC/UDP. Inspect real QUIC client/endpoint, UDP path, ICMP PTB, MTU, and policies independently.

**Exercise 11.** Client sends 1500-byte DF packets, sender receives ICMP Type3/Code4 yet keeps the same size. Can the fault simply be called "ICMP blocked"?

*Answer:* Not simply. Verify whether PTB has a **matching quoted packet**, trusted source, how NAT translated the notice, cache/OS, and whether the stack processed it.

**Exercise 12.** Large UDP DNS packets are lost while small DNS responses are fine. Why can't you immediately conclude a PMTU black hole?

*Answer:* Could be fragmentation/reassembly loss, EDNS buffers, DNS TCP fallback, payload/size-based policy, or congestion. Collect packet fragments, ICMP, DNS flags, and resolver logs before concluding.

**Exercise 13.** In IPv6, a router sends Packet Too Big stating MTU 1280, yet the firewall only allows Echo. What is the principled fix?

*Answer:* Review and permit **valid ICMPv6 Type 2 PTB** across the exact direction/zone per policy, with state/quoted-flow validation and rate limiting; do not "open all ICMPv6 to all sources".

**Exercise 14.** UDP traceroute reports `pmtu 1400`, yet TCP/443 from the same client takes a different ECMP hash. Can you immediately apply 1400 to every TCP flow?

*Answer:* No. UDP probes may use a different 5-tuple and pick another next-hop. Confirm the actual TCP flow path, packet sizes, and PMTU along that route.

**Exercise 15.** When a tunnel gateway receives PTB for an **outer packet** yet the internal client receives nothing, where should you investigate?

*Answer:* At the tunnel gateway and its mechanism for handling/relaying PMTU feedback to the **inner sender**, plus encapsulation overhead, inner/outer captures, and ICMP policies. Do not assume a client-adjacent firewall blocked a PTB that only reached the tunnel endpoint.


## 26. Incident report template for PMTUD missing ICMP

Below is a **simulated report**, illustrating how to write a conclusion from multiple evidence sources instead of immediately writing "MTU error" when an app times out.

| Field | Example entry |
|---|---|
| Incident, timestamp/timezone | INC-PMTUD-005, 2026-12-08T10:10:00+07:00 |
| Symptom | Over VPN TCP/443 connects; large data POST times out |
| Scope | One VPN client group; direct LAN control works |
| Tested source | Client `203.0.113.25:53124`, Corp VPN profile |
| Destination | `app.lab.test → 198.51.100.20:443/TCP`, SNI matches |
| Limiting hop | Router R1 post-encapsulation, effective PMTU 1400 |
| Local interface MTU | 1500, **not** tunnel PMTU |
| Dropped packet | IPv4 Total Length 1500, DF=1, TCP exact flow |
| Router log/capture | R1 ingress sees packet, does not forward, emits ICMPv4 T3/C4 MTU 1400 |
| Quoted header in ICMP | Matches measured TCP IP/protocol/ports/flow |
| Firewall log | F ingress receives PTB, action=deny, specific rule |
| Client capture | No PTB within measurement window |
| Sender behavior | Retransmits large packet; no size reduction before timeout |
| Control test | Same app over LAN OK; small request over VPN OK |
| Proven conclusion | PTB from R1 is blocked by F on return path to sender for this flow |
| Unknowns | IPv6, QUIC/UDP, and other VPN profiles not yet measured |
| Proposed action | Owner reviews policy for flow-validated related ICMP errors; change ID/rollback |
| Post-fix verification | Sender receives PTB, packet size fits, POST succeeds, control paths OK |
| Risks to monitor | ICMP spoofing/rate limits, NAT state impact, tunnel MTU, app latency |

### 26.1. A short verifiable conclusion

> During the measurement window, the VPN client sent 1500-byte IPv4 DF=1 TCP packets across a link where R1 confirmed next-hop MTU 1400. R1 emitted ICMP Type 3 Code 4 containing a quoted header matching the flow; firewall F logged dropping that exact message, while the sender received no feedback and kept retransmitting large packets. LAN and small-request controls showed no errors. Given multi-point evidence, **PMTUD feedback blocked at F** explains the timeout for the tested flow. Policy needs direction-accurate fixing with validity checks and retesting of both data and ICMP paths.

If **F logs or PTB captures are missing**, write: "Suspected PMTU black hole; not yet determined whether ICMP was ungenerated, blocked, or unhandled by sender." This is not a low-quality report; it records an **honest confidence level** and missing measurements.

### 26.2. Recovery verification criteria

Once the change is approved, verify at least:

- The **previously failing flow** with same source/dest/FQDN/SNI, close timestamps, equivalent payload, and recorded packet sizes.
- Oversized packets are handled properly: sender receives valid PTB and lowers size, **or** path is redesigned so packets do not exceed limits.
- TCP handshake, TLS verification, HTTP response, and actual business flow succeed **without `curl -k`**.
- Previously healthy paths remain healthy: LAN/direct, other VPNs, IPv4/IPv6, and UDP/QUIC if supported.
- Firewall continues blocking spoofed/unrelated ICMP without overly broad permissions.
- If MSS/MTU was adjusted, measure impact on throughput, segment count, CPU/tunnel overhead, and non-TCP apps.
- Monitor across idle periods, VPN reconnects, tunnel failovers, and peak hours if failures recur over time.

Do not close an incident based solely on a single passing `ping -M do` after the fix: ICMP Echo may follow another path and does not guarantee real TCP/TLS/HTTP flows have recovered.

## 27. End-of-lesson checklist

- [ ] Separated **interface MTU**, **directional PMTU**, **TCP MSS**, and application payload size.
- [ ] Identified source/dest IP, FQDN, route/VRF/VPN, protocol, 5-tuple, timestamp, and proxy.
- [ ] Distinguished DNS, TCP handshake, TLS verify, and HTTP/application errors from packet-size loss.
- [ ] Know IPv4 **DF=1** triggers ICMPv4 **Type 3 Code 4** when a router cannot forward an oversized packet.
- [ ] Know IPv6 routers **do not fragment**, and the required message is **ICMPv6 Type 2 Packet Too Big**.
- [ ] Do not confuse ICMP Echo Reply with PMTUD feedback; small ping success **is insufficient**.
- [ ] Ran **small/large request**, VPN/direct, upload/download, and relevant IPv4/IPv6 controls.
- [ ] Calculated ping sizes with IP header + ICMP header, without confusing `-s`/`-l` with MTU.
- [ ] Recorded on-wire IP packet size, DF/IPv6, and capture location, considering TSO/GSO/GRO/LRO effects.
- [ ] Identified MTU bottleneck/tunnel overhead or reason packet size could not be forwarded.
- [ ] If suspecting blocked ICMP, checked **whether ICMP was generated**, Type/Code/MTU, quoted packet, and sender.
- [ ] Compared router ICMP egress against firewall ingress/egress and **data-sender** ICMP ingress.
- [ ] Checked return path, NAT/conntrack state, firewall related errors, ECMP/HA, and anti-spoofing policy.
- [ ] Verified whether sender updates PMTU/retransmissions/PLPMTUD; avoided inferring from a single counter.
- [ ] Know **MSS clamping mainly helps TCP**, not a solution for UDP/QUIC or all ICMP.
- [ ] Did not change production MTU, MSS, firewalls, sysctls, or flush PMTU/conntrack state on guesswork.
- [ ] Maintained an incident record separating observations, hypotheses, proven conclusions, and gaps.
- [ ] After approved change, verified **both directions** and **real application layer**, plus working controls.

### Key takeaways

**PMTUD works when the sender knows what packet size can traverse the real path**, relying on proper ICMP error messages or transport-layer size probing. A path can "open TCP/443," ping fine, and still fail to forward large packets. If a router drops oversized DF/IPv6 packets yet the **Fragmentation Needed / Packet Too Big** message fails to reach the exact sender, the application can fall into a **PMTU black hole**.

Reliable diagnosis traces **oversized packet → router bottleneck → ICMP generated → firewall/NAT/return path → sender receives and adjusts packet size**, then re-verifies real TLS/HTTP or QUIC flows. A timeout does not by itself prove a firewall blocked ICMP; correlate multi-hop packet captures/logs, state conclusions at an accurate confidence level, and intervene only per approved policy.
