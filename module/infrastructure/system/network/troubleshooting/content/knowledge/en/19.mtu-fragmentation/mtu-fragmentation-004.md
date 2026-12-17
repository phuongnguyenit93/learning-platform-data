# Reading ICMP Fragmentation Needed and Packet Too Big Messages

## 1. Scenario: small packets pass, large packets time out

Users accessing an internal application over VPN can open the login page, small `ping` packets get replies, and TCP/443 completes its handshake. However, when downloading a file or receiving a large API response, the connection waits for a long time and then times out. A capture shows the lines:

~~~text
ICMP Destination Unreachable: Fragmentation Needed (DF set)
Next-Hop MTU: 1400
~~~

On an IPv6 flow, another technician sees:

~~~text
ICMPv6 Packet Too Big
MTU: 1280
~~~

Both are signals related to **IP packet size**. However, you cannot yet say "the VPN is broken" or "we must lower MTU network-wide": you must determine **which packet triggered the error, which router sent it, what the MTU is, whether ICMP reaches the exact source, and whether the source adjusts its transmission size**. You also need to rule out firewall errors, congestion packet loss, TCP/TLS, and proxy/application issues.

This lesson belongs to the **MTU and Fragmentation** chapter in the **NETWORK_TROUBLESHOOTING** module, practicing the measurement and packet/log analysis workflow to isolate DNS, IP, routing, TCP, TLS, and HTTP issues rather than changing configuration by guesswork.

### Learning outcomes

After this lesson, you can:

1. Distinguish **interface MTU**, **path MTU (PMTU)**, **IP fragmentation**, and **TCP MSS**.
2. Read IPv4 **ICMP Destination Unreachable Type 3/Code 4** and the **Next-Hop MTU** field.
3. Read IPv6 **ICMPv6 Packet Too Big Type 2/Code 0** and the **MTU** field.
4. Match the **quoted original packet** inside the message to the exact flow, even across NAT/tunnels.
5. Use `ping`, `tracepath`, `tcpdump`, Wireshark, Windows commands, and device logs to verify size thresholds.
6. Distinguish a **PMTU black hole** from ACL errors, retransmissions, TLS certificates, HTTP 413, DNS, or backend issues.
7. Design control tests and propose controlled MTU, MSS clamping, or ICMP policy adjustments.

> **Safety:** `api.example.test` and the ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` in this lesson are illustrative data only. Only test authorized systems; limit probe counts and capture volume. Do not lower MTU, disable TLS verification, alter firewalls, or push heavy load onto production just to "see if the error goes away".

## 2. MTU, PMTU, TCP MSS, and payload size

**Interface MTU (Maximum Transmission Unit)** is typically the maximum IP-layer (L3) packet size transmitted over that interface. On standard Ethernet, an **IP MTU of 1,500 bytes** excludes link-layer Ethernet headers/FCS.

**PMTU (Path MTU)** is the maximum size that fits **the entire path in one direction**. A client MTU of 1,500 and server MTU of 1,500 do not guarantee a PMTU of 1,500, because a VPN/tunnel or intermediate link may have a 1,400 limit.

**TCP MSS (Maximum Segment Size)** is the amount of **TCP data** in a segment, excluding IP/TCP headers. With a basic 20-byte IPv4 header and 20-byte TCP header, the reference MSS is `PMTU - 40`. With a basic 40-byte IPv6 header and 20-byte TCP header, the reference MSS is `PMTU - 60`.

| Assumed IP MTU | Max IPv4 ping payload (20+8 B overhead) | Max IPv6 ping payload (40+8 B overhead) | Basic IPv4 TCP MSS | Basic IPv6 TCP MSS |
| --- | ---: | ---: | ---: | ---: |
| 1,500 B | 1,472 B | 1,452 B | 1,460 B | 1,440 B |
| 1,400 B | 1,372 B | 1,352 B | 1,360 B | 1,340 B |
| 1,280 B | 1,252 B | 1,232 B | 1,240 B | 1,220 B |

These values hold only in a **model without IPv4 options, IPv6 extension headers, or extra IP/TCP options affecting how packets are framed**. TCP options, encapsulation, VPN overhead, and implementations can make actual packet sizes differ from the model. Use a pcap to inspect packets on the wire when necessary.

### 2.1. Ping payload is not IP MTU

With an IPv4 ICMP Echo Request without IP options:

\[
L_{\mathrm{IPv4\ IP}}=20_{\mathrm{IPv4}}+8_{\mathrm{ICMP}}+L_{\mathrm{payload}}
\]

With an IPv6 ICMPv6 Echo Request without extension headers:

\[
L_{\mathrm{IPv6\ IP}}=40_{\mathrm{IPv6}}+8_{\mathrm{ICMPv6}}+L_{\mathrm{payload}}
\]

Thus `ping -s 1472` (Linux) or `ping -l 1472` (Windows) builds an **IPv4 packet roughly 1,500 bytes long**, not a 1,472-byte packet. Command flags and syntax differ across operating systems; do not copy syntax blindly from one OS to another.

### 2.2. Tunnel MTU is lower than outer MTU

Model example:

~~~text
Outer path IPv4 MTU:                1500 bytes
Tunnel headers, crypto, padding:      80 bytes (example, not fixed)
Suitable inner IP MTU:              1420 bytes
Client physical NIC MTU:            1500 bytes
Server physical NIC MTU:            1500 bytes
~~~

**80 bytes of overhead is only an example**. GRE, VXLAN, GENEVE, IPsec ESP, NAT-T, WireGuard, PPPoE, IPv4/IPv6 outer headers, and padding have varying overheads depending on configuration. Without knowing whether you are measuring inner or outer packets, it is easy to lower MTU on the wrong interface.

~~~mermaid
flowchart LR
    A["Client<br/>interface MTU 1500"] --> B["LAN router<br/>MTU 1500"]
    B --> C["VPN tunnel<br/>inner PMTU 1400"]
    C --> D["Internet<br/>MTU 1500"]
    D --> E["Server<br/>interface MTU 1500"]
    C -. "ICMP reports oversized packet" .-> A
~~~

PMTU notices appear because **a real hop** cannot carry the packet; it does not necessarily mean the endpoint NIC MTUs are misconfigured.

## 3. IPv4 ICMP: Destination Unreachable Type 3, Code 4

In IPv4, routers can fragment a datagram if it is too large and **DF (Don't Fragment)** is not set, depending on device/policy. When **DF=1**, a packet exceeding the next hop's MTU cannot be fragmented by the router. A router can discard the packet and generate:

- **ICMP Type 3:** Destination Unreachable.
- **ICMP Code 4:** Fragmentation Needed, DF set.
- **Next-Hop MTU:** the MTU of the next hop reported by the router, if provided.

Read **both Type and Code**. IPv4 ICMP Type 3/Code 3 is *Port Unreachable*; only Type 3/Code 4 relates directly to "Fragmentation Needed". The generic name "Destination Unreachable" does not mean DNS or the server is down.

### 3.1. Structure of an IPv4 error

~~~text
Outer IPv4 packet:
  source IP      = 10.0.0.254    (router sending ICMP)
  destination IP = 10.20.1.10    (source of failing packet)
  IP protocol    = 1 (ICMP)

ICMPv4 body:
  Type           = 3
  Code           = 4
  Checksum       = ...
  Next-Hop MTU   = 1400          (if reported)
  Quoted packet  = IPv4 header + start of triggering packet's payload
~~~

The Next-Hop MTU field in the standard PMTUD format is a **16-bit value**. Some legacy routers/implementations may **leave this field as 0**, meaning no useful MTU value was included in the notice, **not that the link has a 0-byte MTU**. The sender may need another size-estimation/probing mechanism.

### 3.2. The quoted packet identifies which flow is affected

An ICMP error typically includes the **original IPv4 header and at least the first 8 bytes of original payload** in the traditional format; devices may quote more. With normal TCP/UDP, this is usually enough to contain source/destination ports, though complete decoding is not guaranteed if IP options, fragmentation, encapsulation, or truncated quotes are present.

~~~text
ICMP Type 3 Code 4, Next-Hop MTU 1400
Quoted IPv4 original:
  src=10.20.1.10, dst=203.0.113.30
  protocol=TCP (6), src_port=51024, dst_port=443
  DF=1, original IP total length=1500 (if decoder still has data)
~~~

**Accurate interpretation:** an IPv4 packet belonging to TCP flow `10.20.1.10:51024 → 203.0.113.30:443` was too large for the hop reported by the router. **Do not conclude** that all TCP connections to the same server are broken, or that the server already received the application request.

### 3.3. When IPv4 DF is not set

An IPv4 packet with `DF=0` can be split by a router into fragments sharing the same IP Identification, with appropriate Fragment Offset and **More Fragments (MF)** values. However, fragmentation carries risks: losing just one fragment prevents reassembling the entire datagram; firewalls/NATs may handle fragments differently, reducing observability.

Do not choose "turn off DF so routers fragment everything" as a default fix. Discovering and handling **PMTU properly** is generally preferable. A connection **receiving no ICMP Type 3/Code 4** does not mean DF is definitely 0: ICMP may be dropped or never emitted.

## 4. IPv6 ICMP: Packet Too Big Type 2, Code 0

In IPv6, **intermediate routers do not fragment packets in transit** the way IPv4 does. When an IPv6 packet is larger than the next link's MTU, the router sends:

- **ICMPv6 Type 2:** Packet Too Big.
- **ICMPv6 Code 0:** standard code for Packet Too Big.
- **MTU:** 32-bit field describing the limit advertised by the router.
- **Quoted packet:** part of the IPv6 packet that triggered the error for the source to match.

~~~text
Outer IPv6 packet:
  source      = 2001:db8:100::1
  destination = 2001:db8:1::10
  next header = ICMPv6 (58)

ICMPv6:
  Type       = 2 (Packet Too Big)
  Code       = 0
  MTU        = 1280
  Quoted IPv6 packet:
      src=2001:db8:1::10
      dst=2001:db8:2::20
      upper-layer=TCP/UDP if decodable
~~~

**IPv6 has no DF flag in its base header**, so do not interpret Packet Too Big as "IPv6 DF set" or ask to "enable DF for IPv6".

### 4.1. The 1,280-byte IPv6 threshold

The IPv6 architecture requires links to support a minimum IPv6 MTU of **1,280 bytes**, or provide an appropriate link-layer mechanism when the underlying physical limit is smaller. If a sender receives a PTB with an MTU **under 1,280**, it does not simply set its IP PMTU below 1,280; there are mechanisms handling the minimum threshold and fragmentation at the **source** when required per IPv6 rules.

In IPv6, **fragmentation is the source's responsibility**, not transit routers'. Do not propose "let IPv6 routers fragment large packets" when a router sends Type 2/Code 0.

### 4.2. ICMPv6 is an essential component

ICMPv6 is not just for ping. Packet Too Big, Neighbor Discovery, and Router Discovery play critical roles. A **deny all ICMPv6** policy can make IPv6 flaky or fail entirely. Even so, permitting ICMPv6 must still restrict types/codes, zones, and inspect flow-related packets per security policy.

### 4.3. Example of an IPv6 packet exceeding 1,280 bytes

~~~text
16:40:00.100 Source 2001:db8:1::10 sends 1500 B IP packet
16:40:00.112 Router 2001:db8:100::1 cannot forward across MTU 1280
16:40:00.114 ICMPv6 Type 2 Code 0 MTU=1280 sent to source
16:40:00.130 Source receives ICMPv6 and can adjust packetization
~~~

You cannot tell from these four lines alone that TCP/HTTP recovered; observe **subsequent packets, retries, HTTP responses, and actual error rates**.

## 5. Comparison table of the two ICMP messages to read

| Feature | IPv4 | IPv6 |
| --- | --- | --- |
| Name | ICMP Destination Unreachable / Fragmentation Needed | ICMPv6 Packet Too Big |
| Type | **3** | **2** |
| Code | **4** | **0** |
| MTU field | Next-Hop MTU, normally 16-bit, can be 0 on old gear | 32-bit MTU |
| Typical reason | Packet exceeds next-hop MTU and **IPv4 DF=1** | Router cannot forward because packet exceeds next-hop MTU |
| Can router fragment? | Possible if DF=0 | **No** |
| DF flag? | Present in IPv4 | Absent in IPv6 base header |
| Quoted original | IPv4 header and part of payload | IPv6 header and part of triggering packet |
| IPv6 minimum limit | Not applicable | **1,280 B** |

**Both** are typically signals helping the sender adjust packet size. Their appearance **is not automatically a misconfiguration**: in a healthy PMTUD system, ICMP can be generated, received, processed, and the connection keeps working.

## 6. How does Path MTU Discovery work?

### 6.1. Ideal PMTUD sequence

~~~mermaid
sequenceDiagram
    participant C as Sender
    participant R as Router/tunnel PMTU=1400
    participant S as Server
    C->>R: 1500 B IP packet (IPv4 DF=1 or IPv6)
    Note over R: Next hop cannot carry 1500 B
    R-->>C: ICMP Frag Needed / PTB, MTU=1400
    Note over C: Validates ICMP, updates PMTU accordingly
    C->>R: Packet <=1400 B
    R->>S: Forward packet
    S-->>C: Response
~~~

To verify PMTUD works, **three links in the chain** are needed:

1. The relevant router/device **emits the ICMP error**.
2. The sender **actually receives** the error through firewalls/NAT/return path.
3. The sender or transport stack **accepts and applies** the info to transmit subsequent packets at an appropriate size.

Seeing ICMP at the router **does not prove** the client received it. Seeing ICMP at the client **does not prove** the OS updated PMTU/packetization.

### 6.2. PMTU black hole

A **PMTU black hole** occurs when large packets cannot cross the path, yet the sender **does not receive or cannot use the signal to reduce packet size**, causing data to be dropped/repeated/timed out.

Causes to check:

- Router does not emit or rate-limits required ICMP messages.
- ACL blocks ICMP errors on the return path to the sender.
- NAT/firewall fails to correlate the quoted 5-tuple with the flow.
- Tunnel inner/outer PMTU fails to propagate proper info to endpoints.
- ICMP does not match the flow or looks spoofed, so the sender ignores it for safety.
- Path shifts, ECMP routes change, or packets take a different path than the test.

**Not every large packet drop is a PMTU black hole.** It could be size-based traffic policing, queue congestion, UDP filtering, server upload limits, or a slow application. You need evidence of sizes and ICMP notices matching the flow.

### 6.3. PLPMTUD and DPLPMTUD

Some TCP/UDP stacks can use **Packetization Layer PMTU Discovery** or **Datagram PLPMTUD**: probing packet sizes via transport-layer feedback without relying solely on ICMP. QUIC/HTTP/3 have their own packet sizing, loss detection, and path validation mechanisms.

Therefore **seeing no ICMP** does not prove a protocol cannot discover PMTU; nor does it guarantee a real implementation can self-heal. Inspect TCP metrics/QUIC qlogs, packet sizes, and timings when the sender adapts.

### 6.4. PMTU is a property of a path in one direction

The path from client to server can differ from server to client. Tunnels, NAT, ECMP, IPv4/IPv6, or CDN POPs can give them **different PMTUs and policies**.

A small ping succeeding from client to server **does not rule out** a **server → client download** being blocked by a return path with a smaller PMTU. Measure the exact data-transfer direction and combine captures on both sides.

## 7. Reading the outer header and quoted original packet

An ICMP error has at least **three layers of information**:

~~~mermaid
flowchart TD
    A["ICMP error"] --> B["Outer IP header<br/>Who emitted ICMP? Which IP is it sent to?"]
    A --> C["ICMP Type/Code/MTU<br/>What threshold did the packet exceed?"]
    A --> D["Quoted original IP packet<br/>Which TCP/UDP flow triggered it?"]
    D --> E["Source/dest, protocol, ports,<br/>IPv4 DF, timestamp, NAT mapping"]
~~~

### 7.1. Do not mistake outer source for quoted source

~~~text
Outer ICMP:
  src=10.0.0.254
  dst=10.20.1.10

Quoted packet:
  src=10.20.1.10
  dst=203.0.113.30
  protocol=TCP
  src_port=51025
  dst_port=443
~~~

The address `10.0.0.254` is the **node sending the notice**, not the original client. The quoted header identifies the affected flow. If a user has multiple concurrent TCP connections, match by **source/destination IP:port, protocol, and timestamp**, not just the outer ICMP source.

### 7.2. Scenarios with NAT

~~~text
Pre-NAT:
  TCP 10.20.1.10:51025 -> 203.0.113.40:443

Post-NAT:
  TCP 198.51.100.20:41001 -> 203.0.113.40:443

External ICMP error:
  Outer destination = 198.51.100.20
  Quoted source may be 198.51.100.20:41001
~~~

NAT must process the related ICMP error and forward it appropriately so the internal client gets the PMTU info. If NAT cannot match the quoted tuple or an ACL blocks the error, the sender may keep sending oversized packets.

**How to measure:** capture pre-NAT, post-NAT, and translation logs within the same window. Do not automatically assume the address/port in an external quote is the pre-NAT original tuple.

### 7.3. Cases where the quote lacks enough data

- IPv4 options or IPv6 extension headers push the transport header deeper.
- Quoted payload only has a few bytes; capture snaplen is too small.
- IP fragmentation leaves a fragment without the TCP/UDP header.
- NAT/encapsulation makes quoted source/destination differ from the flow seen at the client.
- Spoofed ICMP error or one not matching an active flow.

If the flow cannot be identified, document **"unmatched quoted packet"** rather than picking a random connection to the same server to alter.

## 8. Packet-size tests on Linux

### 8.1. IPv4 ping with Don't Fragment

On Linux, `ping` from iputils supports `-M`:

~~~bash
# IPv4, DF, only 3 attempts; basic IP packet 1500 B long
ping -4 -M do -s 1472 -c 3 api.example.test

# Basic 1400 B IP packet (20 IPv4 + 8 ICMP + 1372 payload)
ping -4 -M do -s 1372 -c 3 api.example.test

# Upper edge (if lab MTU/path permits): 1401 B packet
ping -4 -M do -s 1373 -c 3 api.example.test
~~~

`-s N` is the **Echo payload**, and `-M do` requests DF and no host fragmentation for IPv4 testing per the tool. Do not apply this syntax to every ping/OS build.

Distinguish two error types:

- **Router emits ICMP Type 3/Code 4:** the packet actually reached the network node emitting the notice, if confirmed by capture.
- **`local error: message too long, mtu=...`:** the kernel may detect exceeding route/interface MTU **before sending the packet**, without any external router necessarily generating ICMP.

If ping times out **without receiving ICMP**, you cannot pinpoint MTU yet; Echo may be blocked, rate-limited, or taking a different path.

### 8.2. Calculating threshold via conditional tests

Assume **same client, same destination IPv4, same route, and same timestamp**:

~~~text
ping -4 -M do -s 1372 => 3/3 reply
ping -4 -M do -s 1373 => ICMP Frag Needed, Next-Hop MTU 1400
~~~

For a basic IPv4/ICMP packet:

\[
1372+20+8=1400\ \text{bytes}
\]

This is evidence **consistent with PMTU=1,400 for that Echo path**, especially when the MTU field reads 1,400. If run 1 queried IP A while run 2 queried IP B due to DNS/CDN, do not compute a threshold as if they shared a path.

### 8.3. IPv6 has no DF

~~~bash
# Basic 1500 B IPv6 Echo packet
ping -6 -s 1452 -c 3 api.example.test

# Basic 1280 B IPv6 Echo packet
ping -6 -s 1232 -c 3 api.example.test
~~~

`-s` still specifies payload only. **Do not say "enable IPv6 DF with -M do"** since the IPv6 base header has no DF. Implementations differ in packet-size/fragmentation check behavior; use Wireshark/capture to inspect ICMPv6 Type 2 Code 0 when needed.

### 8.4. Limitations of ping

ICMP Echo is not necessarily prioritized or routed like TCP/443 or UDP/443 data-plane traffic. ECMP can select paths by protocol/port. Echo Replies must also traverse the reverse path. **A successful small ping or failed large ping cannot replace a packet capture of the application flow.**

## 9. Linux commands to observe PMTU, routes, and ICMP

### 9.1. Interfaces and routes

~~~bash
# Read-only
ip -br link show
ip -d link show
ip route get 203.0.113.30
ip -6 route get 2001:db8:2::20

# TCP sockets and RTT/MSS/retransmission info if kernel/iproute2 support it
ss -ntoi state established
~~~

**Interface MTU does not equal PMTU.** `ip route get` can return route/source/interface and certain cached metrics depending on the kernel; seeing no PMTU value in output **does not prove there is no PMTU cache**. `ss` must be matched to the **exact socket** (IP/port/PID if available), avoiding confusion with other connections to the same service.

### 9.2. tracepath

~~~bash
# Tracepath uses probes and receives ICMP errors to estimate PMTU if supported
tracepath -n 203.0.113.30
tracepath -n 2001:db8:2::20
~~~

Hypothetical example:

~~~text
 1?: [LOCALHOST]             pmtu 1500
 1:  10.0.0.1                0.9ms
 2:  10.8.0.1                2.7ms
 2:  10.8.0.1                pmtu 1400
 3:  203.0.113.30           18.0ms reached
~~~

`tracepath` usually uses UDP probes and may follow a different path than TCP/443 apps; ECMP, router policies, and TTL/Hop Limit can alter displayed hops. **Asterisks/no reply at an intermediate hop do not mean data packets are blocked there.** On distros lacking `tracepath`, do not install tools on production outside change control.

### 9.3. tcpdump: viewing ICMP and TCP together

~~~bash
# Replace eth0 with the exact interface, limit packet count; requires capture privileges
sudo tcpdump -ni eth0 -tttt -vv -s 256 -c 250 \
  'icmp or icmp6 or (host 203.0.113.30 and tcp port 443)'
~~~

**Do not filter ICMP solely by server IP**: ICMP errors carry the source IP of an **intermediate router**, not the server's IP, so filtering `host 203.0.113.30` alone misses the notice.

If authorized and full quoted data is needed, use a larger snaplen in lab or bounded captures; `-s 256` is not guaranteed to capture all quoted IPv6/extension headers. Do not capture unnecessary user data.

Focused IPv4 BPF filter:

~~~bash
sudo tcpdump -ni eth0 -tttt -vv -c 80 \
  'icmp and icmp[0] = 3 and icmp[1] = 4'
~~~

For IPv6, a broad `icmp6` filter is safer than assuming fixed offsets inside packets with IPv6 extension headers:

~~~bash
sudo tcpdump -ni eth0 -tttt -vv -c 80 'icmp6'
~~~

### 9.4. Wireshark display filters

Display filters to locate the right messages:

~~~text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

When opening the packet, read **outer source/destination**, Type/Code, MTU field, **quoted original IP header and ports**, IPv4 DF/IP total length or IPv6 headers if present, and timestamp. Then check subsequent data packets to see whether the sender **reduced packet size**.

**Important trap:** **TSO, GSO, GRO, and LRO** can make packets captured **inside a host** look larger than the real wire MTU. Do not infer a router received a "16 KB TCP packet" simply because a host pcap shows one. Compare against SPAN/near-wire captures and NIC counters where authorized without toggling offload immediately.

## 10. Windows: reading DF, payload, and connection status

### 10.1. IPv4 ping with DF flag

~~~powershell
# Windows: -f sets DF for IPv4, -l payload byte count, -n attempt count
ping -4 -f -l 1472 -n 3 api.example.test
ping -4 -f -l 1372 -n 3 api.example.test

# Regular traceroute does not confirm PMTU by itself
tracert -4 api.example.test
~~~

A message like "Packet needs to be fragmented but DF set" supports the hypothesis that MTU is smaller than the tested size, yet you must determine whether the error is **local** or from a router and whether it matches the application flow.

### 10.2. IPv6 ping

~~~powershell
ping -6 -l 1452 -n 3 api.example.test
ping -6 -l 1232 -n 3 api.example.test
tracert -6 api.example.test
~~~

With IPv6 **do not use `-f` like IPv4 DF**. Windows versions display errors differently, so authorized Wireshark/ETW/packet captures help read **ICMPv6 Type 2/Code 0 and MTU** accurately.

### 10.3. TCP connect cannot check full-path PMTU

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

Command success only confirms a new TCP connection to the selected endpoint; **it does not confirm the path can carry large packets**. If large HTTPS responses hang, gather timing/body size and logs/captures in the **exact server → client direction**.

## 11. Distinguishing PMTU from TCP, TLS, and HTTP errors

### 11.1. Why does SYN work while TLS or body stalls?

TCP SYN/SYN-ACK are typically quite small packets. A TCP connection can **finish establishing** even if the path cannot forward IP packets near 1,500 bytes. Errors appear only when the sender begins transmitting large data segments, such as a TLS certificate chain or response body.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as VPN router / PMTU 1400
    participant S as HTTPS server
    C->>S: Small TCP SYN
    S-->>C: Small SYN ACK
    C->>S: ACK
    S-->>R: 1500 B TLS/HTTP packet with DF
    Note over R: Packet larger than 1400 B
    R-->>S: ICMP Type3 Code4, Next-Hop MTU=1400
    Note over S: If unreceived/unhandled will retransmit oversized
~~~

However, **a hanging TLS handshake does not automatically mean PMTU**. Correlate TLS handshake/certificate, SNI, ALPN, CPU, proxy, and path rather than just response size.

### 11.2. MSS and MTU: calculate within exact scope

Suppose a path's **IPv4 PMTU of 1,400** is verified and there are no options in the model:

\[
MSS_{\mathrm{IPv4}} \approx 1400-20-20=1360\ B
\]

For IPv6:

\[
MSS_{\mathrm{IPv6}} \approx 1400-40-20=1340\ B
\]

**MSS is TCP data**, distinct from IP packet size and ICMP MTU. TCP options, IPv4 options, IPv6 extension headers, and segmentation affect real values. SYN MSS is an advertised receive capability, not proof that all outbound packets already follow a new PMTU.

### 11.3. MSS clamping: helpful but no panacea

A router/proxy can adjust the **TCP MSS option on SYN/SYN-ACK** to constrain TCP data segments across low-PMTU VPNs/tunnels. When strong PMTU evidence exists and the ICMP path is hard to fix, MSS clamping can be a suitable design choice.

However:

- Only affects **TCP**; does not directly fix QUIC/UDP, DNS/UDP, or ICMP Echo.
- Typically affects **new connection establishment**; does not automatically fix existing connections.
- Too low an MSS increases overhead and may reduce throughput.
- Does not fix HTTP 413, TLS cert mismatch, proxy 502, or backend bugs.
- Does not replace checking ICMP PMTUD and the root cause if a firewall is blocking improperly.

**Do not propose reducing MSS to a guessed value on every interface.** Identify the exact tunnel, outer/inner MTU, flow direction, traffic type, and before/after measurements.

### 11.4. A large HTTP response is not one large IP packet

A 50 MiB HTTP response is split by TCP/QUIC into many packets. Do not compare a 50 MiB file size directly against a 1,500 MTU. PMTU concerns **each transmitted IP packet/datagram**. If an HTTP upload returns **413 Payload Too Large**, that is normally an HTTP proxy/app policy, not an ICMP fragmentation error.

### 11.5. When to prioritize other network paths?

| Symptom | Is PMTU likely? | Distinguishing checks |
| --- | --- | --- |
| Small ping OK, large DF fails and receives flow-matching ICMP Type3/Code4 | Strong evidence | MTU field, quote, sender reaction |
| IPv6 Type2/Code0 with MTU 1280 and large response hangs | Significant evidence | IPv6 path, PTB delivery, packet size |
| TCP SYN times out even on small packets | Lower priority | Routing, ACL, SYN/SYN-ACK, server listener |
| TCP established yet HTTP 413 | Not a direct explanation | HTTP body limits, proxy |
| TLS certificate invalid | Not primarily an MTU issue | SNI/certificate/CA chain |
| TCP retransmissions across all sizes with high queue drops | May be loss/congestion | Queue counters, RTT, pcap |
| Only HTTP/3 over UDP fails while HTTP/2 OK | Possible but insufficient | UDP ACL, QUIC logs, PMTU/datagram size |
| One CDN edge fails, another edge works | Possible path/edge issue | Pin IP, TLS/HTTP logs, and packet capture |

## 12. UDP/QUIC and tunnels: do not use TCP MSS to fix everything

### 12.1. UDP lacks TCP segmentation

UDP packets are built as datagrams by the app/transport; UDP has no TCP MSS. With IPv4, routers may fragment if conditions allow; with IPv6, routers do not fragment. A UDP application must choose appropriate datagram sizes, possibly via PTB/PLPMTUD or design limits.

If a VPN carries IP packets inside UDP, distinguish **outer UDP datagrams** from **inner TCP/UDP packets**. Underlay ICMP PTB may be delivered to the **tunnel endpoint**, not directly to the client application. The tunnel must handle PMTU/fragmentation/metadata properly per architecture.

### 12.2. QUIC Initial and the 1,200-byte threshold

QUIC v1 uses UDP. During the handshake, client Initial datagrams must have **at least 1,200 bytes of UDP payload** per protocol rules. This **does not mean PMTU=1,200**:

- Basic IPv4 header 20 B + UDP header 8 B + QUIC UDP payload 1,200 B = roughly **1,228 B IP packet**.
- Basic IPv6 header 40 B + UDP header 8 B + payload 1,200 B = roughly **1,248 B IP packet**.

With extensions/encapsulation, total size differs. For QUIC, inspect **handshake logs, packet sizes, loss/PTO, DPLPMTUD/qlog**, and ICMP PTB if present. `curl --http3-only` failing while HTTP/2 works **is not enough to prove MTU**; UDP ACLs/NAT, QUIC version/TLS/ALPN, and edge routing also apply.

### 12.3. Inner/outer VPN example

~~~text
Inner IPv4 client packet:           1500 B
Assumed tunnel overhead:              80 B
Outer packet needing transmission:  1580 B
Outer path MTU:                     1500 B
Inner effective ceiling:            1420 B (simple model)
~~~

If encapsulation is not handled properly, the outer packet cannot pass. An outer PTB may be sent to the gateway; the gateway may need to update tunnel PMTU or emit useful info to the inner sender. Do not assume the client received the same underlay ICMP.

### 12.4. Different IPv4/IPv6 and forward/return paths

A hostname may have both A and AAAA; IPv4 and IPv6 can take different paths. VPNs also have split tunneling or asymmetric MTUs between directions. When comparing HTTP/2 vs. HTTP/3, or IPv4 vs. IPv6 pings, record **actual IP, protocol, source, route, timestamp, and endpoint** so you do not mix up results from different paths.

## 13. Why is missing ICMP insufficient for a conclusion?

### 13.1. Routers may rate-limit or firewalls may drop

ICMP is control-plane traffic on many devices; rate limits may prevent every oversized packet from getting a reply. Return-path firewalls/NATs may block ICMP errors, or tunnel devices may fail to relay errors properly to inner senders.

**Three conclusions to avoid:**

- "No ICMP at client, definitely not MTU."
- "Router sent ICMP, so client definitely knows PMTU."
- "Client received PTB, so TCP/HTTP data definitely recovers."

Each point needs **independent measurement**: router capture, sender capture, transport behavior, and HTTP result.

### 13.2. ICMPv4 and ICMPv6 have similar-sounding Types with different meanings

| Message | Meaning |
| --- | --- |
| ICMPv4 Type 3 Code 4 | Fragmentation Needed / DF |
| ICMPv4 Type 3 Code 3 | Port Unreachable |
| ICMPv4 Type 11 | Time Exceeded |
| ICMPv6 Type 2 Code 0 | Packet Too Big |
| ICMPv6 Type 1 | Destination Unreachable |
| ICMPv6 Type 3 | Time Exceeded |
| ICMP Echo Reply | Reply to Echo probe |

**Do not call ICMPv6 Type 3 "Packet Too Big".** Nor call Time Exceeded at a traceroute hop a PMTU message.

### 13.3. Spoofed ICMP messages and invalid MTU values

ICMP errors can be forged. Endpoints/firewalls must verify **whether the quoted flow exists, whether values are valid per protocol, and whether the source is relevant**. A lone PTB reporting a tiny MTU should not trigger system-wide configuration changes. Yet blocking **all PTBs** to prevent spoofing causes black holes; a balanced policy is needed.

## 14. Evidence-based diagnostic workflow

~~~mermaid
flowchart TD
    A["Lock source/dest, protocol, failing direction, timestamp"] --> B["Check DNS, IP family, route, tunnel/MTU"]
    B --> C["Compare small and large requests under same conditions"]
    C --> D{"Does error correlate with packet size?"}
    D -->|Unclear| E["Measure TCP/TLS/HTTP, queue loss, ACL, and server logs"]
    D -->|Yes| F["Capture triggering packet and ICMP at boundary"]
    F --> G{"Exact IPv4 Type3/Code4 or IPv6 Type2/Code0?"}
    G -->|No| H["Check ICMP type, filters, capture point, and other hypotheses"]
    G -->|Yes| I["Read MTU and quoted original flow"]
    I --> J{"Did sender get ICMP and reduce packet size?"}
    J -->|No| K["Check return path, NAT, firewall, PMTU cache, transport"]
    J -->|Yes| L["Check request/throughput after adjustment"]
    E --> M["Pick distinguishing tests and approved measures"]
    H --> M
    K --> M
    L --> M
~~~

### Step 1 — Describe the failure at the right layer

Record URL/flow, source IP:port, destination IP:port, protocol, IPv4/IPv6, VPN, route, client/server, timestamp with timezone, request ID, and whether symptoms affect **upload or download**, **small or large packets**.

A good description:

> "Over VPN A, small GET returns 200 but large download times out. TCP handshake OK; server emits 1,500 B IPv4 DF=1 packets, tunnel router reports ICMP Type3/Code4 MTU 1,400. Not yet verified whether server received PTB and reduced packet size."

### Step 2 — Check real addresses and paths

Collect DNS A/AAAA used by the client, actual `remote_ip` or socket peer, VPN/tunnel path, inner/outer interface MTU, and proxy/LB termination. With ECMP routing, ICMP Echo packets may not follow the application's TCP/UDP 5-tuple path.

### Step 3 — Gather size evidence

Record IP total length/IPv6 payload length, IPv4 DF flag, any fragments, and **wire** packet size vs. interface/underlay MTU. If a host pcap shows abnormally large segments, evaluate **TSO/GSO/GRO** before concluding oversized packets hit the wire.

### Step 4 — Match ICMP to the right flow

Read outer source, Type/Code, MTU, quoted original source/destination/protocol/ports, and timestamp. Across NAT or tunnels, correlate two-ended logs/captures; do not use outer ICMP source to look up an application socket.

### Step 5 — Trace return path and sender reaction

Did ICMP reach the source? Did the source change packet sizes, TCP data segments, or QUIC probes? If not, check firewall drops, NAT quote translation, PMTU cache, endpoint policies, transport errors, and route changes.

### Step 6 — Rule out competing hypotheses

Place MTU alongside **congestion loss, ACL, TLS certificate, HTTP 413/502/504, server body pacing, client receive window, and proxy buffering**. A single failing large ping does not eliminate these causes.

### Step 7 — Make only controlled changes

| Evidence gathered | Possible measure to consider | Limitation |
| --- | --- | --- |
| Router emits flow-matching ICMP, ACL blocks return | Allow flow-related ICMP errors by type/code/policy | Do not open unconditionally |
| Tunnel inner MTU configured above verified outer capability | Adjust MTU to match tunnel/encapsulation | Avoid system-wide reductions |
| TCP frequently black-holed on a tunnel and PMTUD blocked | Fix PMTUD; consider TCP MSS clamp when needed | Does not fix UDP/QUIC |
| PTB arrives and sender adapts; request succeeds | Monitor performance and SLA | No change needed just because PTB exists |
| HTTP 413 or proxy error, no MTU evidence | Fix policy/app per permissions | MTU does not change upload limits |
| QUIC fails without knowing packet sizes | Check UDP/QUIC logs, NAT, TLS/ALPN, and PMTU | Do not infer MTU from HTTP/2 fallback |

Every change requires **authorization, narrow scope, rollback, and before/after measurements at the same load**.

## 15. Eight practical diagnostic cases

### Case A — IPv4 PMTUD working properly

**Hypothetical data:** server sends 1,500 B DF=1 packets; tunnel router returns Type3/Code4 MTU=1,400; server receives ICMP, then sends packets <= 1,400 B; download completes.

**Inference:** ICMP notices **do not prove a broken network**; they can prove PMTUD is adapting. If initial startup is slower than SLA, measure convergence time/path variation rather than blocking ICMP.

### Case B — Firewall drops ICMP on return path creating a black hole

**Data:** router emits Type3/Code4 for the right TCP flow, ingress firewall logs a drop of the ICMP error, server never receives it and keeps retransmitting 1,500 B packets; tunnel hop only carries 1,400.

**Inference:** strong evidence that **PMTU feedback does not reach the sender**. Check policy, quoted 5-tuple, and NAT path; propose allowing the required ICMP type/flow where appropriate. Do not alter DNS or certificates since the TCP handshake succeeded.

### Case C — IPv6 Type2/Code0 blocked while IPv4 works

**Data:** IPv6 client reaches server over a tunnel, router emits Packet Too Big MTU=1,280; security policy blocks ICMPv6 Type 2. Same hostname over IPv4 uses a different path and finishes the download.

**Inference:** IPv6 PMTUD black hole is the primary hypothesis, though quoted flow and real path must be proven. Do not use `-f` to test IPv6 DF; do not lower IPv6 MTU below 1,280 by guesswork.

### Case D — Local Message too long error

**Data:** Linux `ping -M do -s 1472` reports `local error: message too long, mtu=1400`; tunnel interface MTU=1,400, host does not emit the packet onto the interface.

**Inference:** this is a kernel/route MTU check **before sending**, not proof that an Internet router emitted Type3/Code4. Test an appropriate size and capture the real flow before blaming external routers.

### Case E — HTTP 413 mistaken for fragmentation

**Data:** 30 MiB upload returns HTTP 413 immediately from reverse proxy; TCP/TLS OK; access log records request body limit, no related packet drops/PTB.

**Inference:** the issue is an **HTTP upload limit**, not IP MTU. The fix belongs to upload rules/proxy config or chunked upload design, not MSS clamping.

### Case F — HTTP/3 over VPN times out, HTTP/2 over TCP works

**Data:** `curl` h3-only times out over VPN while h2 returns 200. Captures show large QUIC UDP packets dropped by size in the tunnel; QUIC logs record probes/loss; no UDP/443 ACL block or QUIC version/ALPN error.

**Inference:** PMTU/datagram sizing is a strong hypothesis after gathering added evidence, **not solely from TCP fallback**. TCP MSS clamping will not fix QUIC since QUIC uses UDP.

### Case G — Host capture shows 16 KB TCP segment

**Data:** NIC MTU is 1,500, host `tcpdump` shows large super-packets, yet a switch mirror shows MTU-compliant frames, TSO/GSO offload is enabled, no ICMP PTB exists, and the application runs normally.

**Inference:** this is an **offload artifact at the capture point**, not proof that wire MTU was violated. Do not disable offload or lower MTU host-wide just to make pcaps look pretty.

### Case H — Two pings hit two different CDN IPs

**Data:** `ping -M do -s 1372` succeeds to IP A; `-s 1373` fails, but the hostname resolved to IP B. No clear ICMP MTU message.

**Inference:** cannot conclude PMTU=1,400 because the comparison **changed destination IP/path**. Pin destination IP/source/time, record route, test sizes, and find ICMP matching the quoted flow.

## 16. Practice exercises with guided solutions

### Exercise 1 — Identify the exact PMTU notice

Given the logs:

~~~text
A. ICMPv4 Type 3 Code 4; Next-Hop MTU 1400
B. ICMPv4 Type 3 Code 3
C. ICMPv6 Type 2 Code 0; MTU 1280
D. ICMPv6 Type 3 Code 0
~~~

**Question:** which lines directly state that the packet exceeded MTU?

**Answer:** **A and C**. B is IPv4 Port Unreachable; D is IPv6 Time Exceeded. Do not lump together messages containing "unreachable" or "time".

### Exercise 2 — Calculate ping payload for MTU 1,420

Assume no IPv4 options/IPv6 extension headers, 8-byte ICMP header. Calculate the largest Echo payload so the IP packet does not exceed **1,420 B**.

\[
IPv4:\ 1420-20-8=\boxed{1392\ B}
\]

\[
IPv6:\ 1420-40-8=\boxed{1372\ B}
\]

**Note:** the value passed to `ping -s` or `ping -l` is payload, not the whole IP packet. Verify OS, protocol, and capture point.

### Exercise 3 — Calculate reference MSS

Path PMTU=1,380 B, basic IP/TCP headers, no options in the model. Calculate TCP MSS.

**Answer:** IPv4 `1380-20-20=1340 B`; IPv6 `1380-40-20=1320 B`. Do not treat these values as immediate MSS clamp commands; still verify tunnel overhead, SYN MSS, and actual data packets.

### Exercise 4 — Match ICMP to the right flow

~~~text
Flow A: 10.20.1.10:51024 -> 203.0.113.30:443 TCP
Flow B: 10.20.1.10:51025 -> 203.0.113.40:443 TCP

Outer ICMP source: 10.0.0.254
Type3 Code4, MTU=1360
Quoted: 10.20.1.10:51025 -> 203.0.113.40:443 TCP
~~~

**Answer:** the notice matches **Flow B**, not A; outer source is the node sending ICMP. Do not set network-wide MTU to 1,360 from one direction/path notice.

### Exercise 5 — Router emits but client does not receive

~~~text
Router: emitted ICMPv4 Type3/Code4 MTU=1400
Firewall inbound: packet received
Firewall outbound: packet denied
Client sender: continues IPv4 DF packets length 1500, retransmissions
~~~

**Question:** strong hypothesis and how to verify?

**Hint:** blocked ICMP PMTU feedback is a strong hypothesis. Check quoted tuple, NAT mapping, and policy, matching exact flow/timestamp; propose allowing relevant errors by type/code and monitor after authorized change.

### Exercise 6 — ICMPv6 MTU differs from TCP MSS

Wireshark shows `ICMPv6 Type2 Code0, MTU=1280` for an IPv6 TCP flow. Should MSS be set to 1,280?

**Answer:** **no**, 1,280 is the **IP MTU**, not TCP data MSS. With a 40 B IPv6 header and basic 20 B TCP header, reference MSS is `1280-40-20=1220 B`. Options/extensions, transport implementation, and direction also need verification.

### Exercise 7 — Which hypothesis to pick?

~~~text
Case 1: large upload returns HTTP 413, proxy logs body limit
Case 2: download hangs, ICMPv4 Type3/Code4 quotes exact TCP flow, MTU=1380
Case 3: TCP retransmissions across all packet sizes, high queue drops
~~~

**Guided answer:** Case 2 prioritizes PMTUD due to a **flow-matching** size notice. Case 1 prioritizes HTTP/proxy policy, Case 3 prioritizes congestion/queue loss. Still check sender reaction in Case 2 before declaring root cause.

### Exercise 8 — Plan safely for a production VPN

Ticket: "VPN users time out downloading large files; admin proposes lowering all MTUs to 1,200."

**Task:** write at least eight steps before editing anything.

**Hint:**

1. Record client/source, VPN, actual hostname/IP, IPv4/IPv6, request ID, and timestamp.
2. Identify upload vs. download, TCP/HTTP2 vs. QUIC/HTTP3, proxy/CDN/edge.
3. Compare small and large requests on **same source/dest/route** with authorized light load.
4. Read inner/outer MTU, real tunnel overhead, and next-hop/route.
5. Run controlled IPv4 DF ping or IPv6 Echo sizes if policy allows.
6. Capture triggering packets and ICMP at router/tunnel, reading Type/Code/MTU/quoted flow.
7. Verify ICMP reaches sender and sender changes packet sizes/transport stats.
8. Measure both directions and pre/post-NAT; compare LAN/VPN/IPv4/IPv6 with variables held steady.
9. Rule out proxy HTTP 413/502, TLS errors, server pacing, loss/ACL.
10. Only modify ICMP policy/tunnel MTU/TCP MSS with approval, before/after measurements, and rollback; never set IPv6 MTU 1,200 arbitrarily.

## 17. Interpretation errors to avoid

| False statement | More accurate statement |
| --- | --- |
| "Any ICMPv4 Type 3 is MTU." | Only **Type3/Code4** directly relates to Fragmentation Needed |
| "ICMPv6 Type3 is Packet Too Big." | PTB is **Type2/Code0** |
| "MTU=1400 means TCP MSS=1400." | MSS is TCP payload; subtract IP/TCP headers and account for options |
| "Ping -s 1400 is a 1400 B IP packet." | The argument is **Echo payload**; add headers |
| "IPv6 has DF like IPv4." | IPv6 routers do not fragment; base header has no DF |
| "No ICMP at client means router didn't send it." | Firewall/NAT/return path/rate-limit may drop it |
| "Router emitted ICMP means sender fixed PMTU." | Must observe sender receiving and changing packetization |
| "Small ping OK proves large download OK." | Different packet sizes/directions/flows/policies |
| "HTTP 413 is IP fragmentation." | 413 is an HTTP application/proxy body limit |
| "Good TCP handshake proves full-path MTU is fine." | SYN is smaller than data packets |
| "MSS clamp fixes all UDP/QUIC." | MSS clamp only affects TCP SYN negotiation |
| "IPv6 MTU can be lowered arbitrarily to 576." | IPv6 has a 1,280 minimum threshold by architecture |
| "Host pcap shows 16 KB so wire exceeded MTU." | Could be TSO/GSO/GRO; need wire-side capture |
| "Blocking all ICMP doesn't affect HTTPS." | PMTUD needs proper error messages |
| "Any PTB is trustworthy." | Must verify quoted flow, validity, and policy |
| "NIC MTU 1500 means PMTU is also 1500." | Tunnel/overlay/route hops can be lower |
| "Each large HTTP response is one large IP packet." | TCP/QUIC packetizes into multiple packets |
| "No ICMP means definitely not PMTU." | Could be a black hole or non-ICMP PLPMTUD |
| "Every direction shares the same PMTU." | Forward/return, ECMP, and IPv4/IPv6 take different paths |

## 18. MTU and PMTUD investigation ticket template

~~~text
Incident ID, impact severity, timestamp and timezone:
App/URL/method, status/timeout, response size:
Client/server/source IP:port, destination IP:port, protocol:
DNS A/AAAA, actual IP, IPv4/IPv6, VPN/proxy/CDN/edge:
Failing direction: upload client->server or download server->client:
Interface/inner/outer MTU and tunnel type, encapsulation overhead:
Route, source interface, ECMP/VRF/NAT mapping:
IP packet size, IPv4 DF or IPv6 headers (exact capture point):
ICMP Type/Code and Next-Hop MTU / IPv6 MTU:
Outer ICMP source/destination, timestamp:
Quoted original IP/ports/protocol, does it match flow?:
ICMP emitted at router, passed firewall, reached sender, or dropped?:
Did sender change packet size/PMTU/MSS/QUIC probes after receiving?:
TCP SYN MSS, retransmissions, TLS timing, and HTTP response:
UDP/QUIC datagram size, loss/PTO, qlog, or server logs:
Small/large payload, IPv4/IPv6, LAN/VPN, same-IP control tests:
Host offload and capture boundary (wire-side vs. inside stack):
Primary hypothesis, verifying data:
Competing hypotheses and gaps without evidence:
Next test, authorization, risk:
Approved change, scope, rollback, and re-measurement:
End-to-end user request result after change:
~~~

A note reading "low MTU" is not actionable for the next on-call shift. Specify **which hop's MTU, which direction, who sent the notice, what the original flow is, and whether the client received it and reduced packet size**.

## 19. Summary

- For **IPv4**, **ICMP Destination Unreachable Type 3/Code 4 – Fragmentation Needed** appears when a DF packet cannot be forwarded because the next hop has a lower MTU. **Next-Hop MTU** is usually inside ICMP and may be 0 on older devices.
- For **IPv6**, routers do not fragment transit packets; they send **ICMPv6 Packet Too Big Type 2/Code 0** with an **MTU** field. IPv6 has a **1,280 B** minimum threshold and no DF in the base header.
- **Outer IP header** identifies who emitted ICMP; **quoted original packet** identifies which flow triggered it. Across NAT/tunnels, verify translations and capture points.
- **PMTUD black hole** requires proving large packets are dropped and the sender does not receive/use proper feedback; successful small pings or missing ICMP alone are insufficient to conclude.
- **Ping payload, IP MTU, and TCP MSS are three distinct numbers.** Add/subtract headers accurately, noting IPv4/IPv6, options, and encapsulation.
- **MSS clamping only concerns TCP**, and does not directly fix QUIC/UDP. TLS errors, HTTP 413, proxy/backend issues, or congestion can present similar symptoms.
- Maintain security policy: permit essential ICMP errors **by type/code/flow**, check for spoofing, and avoid over-capturing.
- Only propose adjustments **after** obtaining packet sizes, ICMP Type/Code/MTU, quoted flow, sender-side evidence, and before/after end-to-end measurements with rollback.

**Final principle:** when encountering "Fragmentation Needed" or "Packet Too Big", answer with evidence **who emitted the notice, which IP packet was too large, what MTU was advertised, whether the notice reached the source, and whether the source changed transmission size**. If any link in the chain is unknown, prioritize **measuring more** over **changing MTU/MSS/firewall**.
