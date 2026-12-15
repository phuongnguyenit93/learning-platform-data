# Reading Packets Layer by Layer to Find Root Causes

When an application reports "cannot connect," the root cause may sit at the physical link, VLAN, IP route, DNS, firewall, TCP handshake, TLS negotiation, or the application itself. Seeing `connection timed out` and immediately concluding "the server is down" easily leads operators to troubleshoot the wrong layer.

**Reading packets layer by layer** is a method of inspecting network traffic to answer: which steps did the data complete, who replied, at which layer did failure appear, and what evidence is still missing? The OSI model offers an analytical framework, though real packet work must map onto TCP/IP protocols and actual deployment architectures.

In the **SECURITY_NETWORK_SECURITY** module, this skill supports both troubleshooting and security: verifying network segmentation and firewalls/VPNs, analyzing traffic, triaging IDS/IPS alerts, spotting exposed services, checking DNS protections, and investigating cloud connectivity.

After this lesson, you will be able to:

- Distinguish **direct observations** in packets from **hypotheses** about root causes.
- Read Ethernet, ARP/NDP, IP, ICMP, TCP, UDP, DNS, TLS, and HTTP to isolate faults.
- Recognize link loss, routing errors, DNS failures, TCP refusals/timeouts, TLS errors, and application errors.
- Use `tcpdump` and Wireshark filters to correlate cross-layer data, including across NAT, proxies, VPNs, or QUIC.
- Write incident reports grounded in concrete evidence and verification steps.

## 1. Viewing Packets Through Encapsulation

An application sending data over IP relies on transport headers (TCP/UDP), IP headers, and link-technology headers (Ethernet, Wi-Fi, etc.). The receiver strips each layer to deliver payload to the application.

```text
Example: HTTPS over TCP and Ethernet

Ethernet frame
└── IP packet (IPv4/IPv6)
    └── TCP segment
        └── TLS record
            └── HTTP data (encrypted on the wire)
```

This illustrates conceptual structure: one TCP segment may hold part or multiple parts of TLS records, and one HTTP request may span multiple packets. **One packet does not equal one request.** Tools like Wireshark often must reassemble TCP streams and decrypt protocols (when authorized and possible) to recognize high-level messages.

### 1.1. Quick Reference Across OSI Layers

| Layer | Signals to Read | Data / Tools | Limitations |
|---|---|---|---|
| **1. Physical** | Link up/down, cable/radio, speed, physical errors | NIC/switch/AP counters, device logs | Standard pcaps do not prove cable quality; NICs may drop bad frames before capture. |
| **2. Data Link** | MAC, VLAN, ARP, next hop, switching | Ethernet header, 802.1Q, ARP, NDP | Host captures may hide VLAN tags due to offload; MACs change on each routed hop. |
| **3. Network** | Source/dest IP, route, TTL/Hop Limit, ICMP, MTU | IPv4/IPv6, ICMP/ICMPv6, traceroute | A single capture point usually cannot pinpoint which hop dropped a packet. |
| **4. Transport** | Ports, TCP handshake, retransmissions, RST, flow control; UDP datagrams | TCP/UDP headers, sequence/ACK/window | TCP success does not prove TLS or application success. |
| **5–6. Session/Presentation** | Session setup, data representation, protection | TLS handshake, alerts, certificates/logs | TLS 1.3 encrypts most handshake messages after ServerHello; does not map neatly to one OSI layer. |
| **7. Application** | Domain names, request/response, status, business logic | DNS, HTTP, application logs | Encrypted payloads are normally unreadable in passive pcaps. |

In TCP/IP deployments, protocols are typically grouped as **link → internet → transport → application**; OSI is a conceptual model, not a rigid box forcing every protocol into one layer. When investigating, inspect the **actual headers present** and confirm which protocols are used.

### 1.2. Four Questions Before Analyzing

1. **Who is talking to whom?** Record client, DNS resolver, default gateway, VPN, proxy/load balancer, and server; note IPv4 vs. IPv6.
2. **Where was the capture taken?** Client, server, firewall, mirror port, pre- or post-NAT? One vantage point never shows the entire network.
3. **When?** Record time window and time zone; synchronize clocks when comparing captures at both ends.
4. **What does the expected healthy flow look like?** E.g., DNS → TCP `443` → TLS → HTTP, or DNS → QUIC/UDP `443` → HTTP/3.

Without this context, a `RST` packet, a DNS `NXDOMAIN`, or a gap in a pcap file can be misread.

## 2. Layer-by-Layer Fault Isolation Workflow

Start from a **reproducible symptom**, spot the first step that diverges from expectation, and gather further evidence at the relevant layer and location.

```mermaid
flowchart TD
    A[Identify client, target, time, capture point] --> B{Link and next hop working?}
    B -- No --> B1[Check interface, VLAN, ARP/NDP, routes]
    B -- Yes --> C{Does app need name resolution?}
    C -- Yes --> D{DNS returns valid answer?}
    D -- No --> D1[Check resolver, DNS policy, response code]
    D -- Yes --> E[Inspect TCP or UDP flow]
    C -- No --> E
    E --> F{Does transport progress?}
    F -- No --> F1[Check listener, ACL, firewall, NAT, return path]
    F -- Yes --> G{TLS or session security completes?}
    G -- No --> G1[Check SNI, certificate, trust, mTLS, version]
    G -- Yes --> H{Application responds properly?}
    H -- No --> H1[Check HTTP/app logs, proxy, upstream]
    H -- Yes --> I[Correlate response timing and symptom]
```

This is an investigative flow, not a mandatory fixed protocol order. DNS can run over HTTPS/TLS; QUIC skips TCP handshakes; proxies split client–proxy and proxy–server connections. Adapt to the real architecture.

A high-quality finding typically has four parts:

> **Observation:** Client sent SYN three times; no SYN-ACK or RST appeared in the client capture.
>
> **Supported inference:** Client did not observe a TCP handshake response.
>
> **Hypothesis:** Packets may be filtered, misrouted forward/return, or target is unresponsive.
>
> **Verification:** Capture concurrently on the server side and check routes and firewall/flow logs.

Never jump straight from "no SYN-ACK seen" to "the firewall definitely blocked it."

## 3. Layers 1–2: Ethernet, VLAN, ARP, and NDP

### 3.1. When No Packets Appear

A dead physical link can leave **zero frames** in a capture. Conversely, an empty capture can also result from capturing on the wrong interface, an overly narrow capture filter, or an overloaded SPAN port dropping packets. First check NIC status, switch ports, Wi-Fi AP logs, CRC/error counters, drop counts, and link state.

A standard Ethernet frame carries Destination MAC, Source MAC, and EtherType:

```text
Destination MAC      Source MAC             EtherType
00:11:22:33:44:55    aa:bb:cc:dd:ee:ff      0x0800 (IPv4)
                                             0x86DD (IPv6)
                                             0x0806 (ARP)
```

In 802.1Q networks, VLAN tags carry the VLAN ID. Wrong VLANs or port modes prevent ARP from reaching the intended broadcast domain. However, **seeing no VLAN tag in a host pcap does not prove the network lacks VLANs**: the NIC or driver may strip tags before the capture point.

### 3.2. ARP in IPv4

Suppose `192.0.2.10/24` needs to reach `192.0.2.20` on the same subnet:

```text
ARP Request: Who has 192.0.2.20? Tell 192.0.2.10
ARP Reply:   192.0.2.20 is at aa:bb:cc:dd:ee:ff
```

Repeated requests without replies point to MAC resolution, target host state, VLAN/switching, Layer 2 policy, or a capture missing return traffic. **You cannot conclude a broken cable solely from an unanswered ARP request.**

For a destination IP **in another subnet**, a host normally ARPs for the **default gateway/next-hop MAC**, not the distant server's MAC. Seeing ARP for the gateway when opening an external website is completely normal.

### 3.3. IPv6 Neighbor Discovery

IPv6 does not use ARP. NDP relies on ICMPv6—including Neighbor Solicitation (NS) and Neighbor Advertisement (NA)—to resolve neighbors/next hops. If NS repeats without NA, inspect VLANs, IPv6 addresses, neighbor cache, and L2/L3 firewalls/ACLs. Blindly dropping ICMPv6 breaks NDP and Path MTU Discovery.

| Signal | Plausible Hypothesis | Next Step |
|---|---|---|
| Interface link down | Physical fault, Wi-Fi association, driver | Check NIC, switch/AP logs, cabling/radio. |
| Repeated ARP requests, no reply | Target/VLAN/next hop or capture issue | Check IP/mask, ARP/MAC tables, VLANs, both ends. |
| ARP reply shows unexpected MAC | Device MAC change, gateway redundancy, ARP spoofing, or misconfig | Audit valid MAC tables and config events; do not assume attack immediately. |
| Repeated IPv6 NS, no NA | Neighbor unresolved | Inspect ICMPv6/NDP, neighbor cache, Layer 2 link. |

## 4. Layer 3: IP, Routing, ICMP, and MTU

IPv4 headers carry source/dest IP, TTL, Protocol, and fragmentation fields; IPv6 carries source/dest IP, Hop Limit, Next Header, and optional extension headers. Key checks:

- **Source/Destination IP:** Do they match expected hosts, DNS answers, and IP versions? Is NAT/SNAT/DNAT involved?
- **Protocol/Next Header:** IPv4 `6` indicates TCP, `17` UDP, `1` ICMP; for IPv6, follow any extension headers.
- **TTL/Hop Limit:** Decrements across routers; reaching zero can trigger ICMP Time Exceeded. A single observed TTL does not reveal exact remaining or traversed hops because starting values vary.
- **ICMP/ICMPv6:** Destination Unreachable, Time Exceeded, and diagnostic error signals.
- **MTU and fragmentation:** Oversized packets may be dropped when unable to traverse path MTUs.

**Asymmetric routing** sends requests and responses over different paths. Observing only outbound traffic at one appliance does not prove the peer failed to reply; stateful firewalls may also drop return traffic if they never saw the forward flow.

### 4.1. Path MTU Black Hole Phenomenon

Suppose a TCP handshake succeeds and small requests work, yet large exchanges hang. One hypothesis is packets exceeding a tunnel/VPN or link MTU. With IPv4 DF set, routers may send ICMP "Fragmentation needed"; IPv6 routers may send ICMPv6 "Packet Too Big." If those notices are filtered, the sender cannot adapt packet sizes to the path.

Correlate packet sizes, ICMP/ICMPv6, interface/tunnel MTUs, TCP MSS, and app behavior across payload sizes. **Seeing TCP retransmissions alone does not prove an MTU fault.**

## 5. Layer 4: Reading TCP in Sequence

### 5.1. Identifying Flows by 5-Tuple

A TCP flow is typically identified by:

```text
(protocol, source IP, source port, destination IP, destination port)
(TCP, 192.0.2.10, 53124, 198.51.100.20, 443)
```

In the reverse direction, source and destination swap roles. Across NAT, tuples can change; correlate timestamps, NAT/conntrack tables, TCP sequence numbers, and metadata rather than assuming unchanged IPs/ports across hops.

### 5.2. TCP Three-Way Handshake

```text
T0  client:53124 → server:443   SYN       seq=x
T1  server:443  → client:53124  SYN,ACK   seq=y ack=x+1
T2  client:53124 → server:443   ACK       ack=y+1
T3  client:53124 → server:443   TLS / application data
```

Wireshark often displays **relative sequence numbers**, starting at `0` in the UI rather than absolute wire values. Three completed TCP steps prove transport setup from the capture's vantage point—**not that TLS or the application works**.

| Pattern in Pcap | Reasonable Interpretation | What to Check |
|---|---|---|
| Multiple SYNs, no SYN-ACK/RST | No TCP response seen at capture point | Wrong IP/route, filtering, unresponsive host, return path; compare both ends. |
| SYN → RST or RST,ACK | Connection refused/reset | Is listener up? Bound IP? Host firewall reject? Middlebox injecting RST? |
| Server sends SYN-ACK, client misses it | Likely lost on return path | Return route, NAT, stateful firewall, VPN. |
| Handshake completes, then stalls | Fault may be higher protocol or data stall | TLS, framing, server processing, window/timeouts. |
| TCP Retransmission / Duplicate ACK | Signs of retransmission/abnormal arrival | RTT, seq/ack, reordering, packet or capture loss. |
| TCP Zero Window | Receiver advertises zero window | Full buffer or slow-reading application. |
| FIN/ACK | One peer closes TCP cleanly | Check why the application closed. |
| RST | Connection aborted | Identify sender and preceding packet; could be a middlebox. |

When the server receives SYN and sends SYN-ACK yet the client never sees it, the fault **may lie on the return path**. A client seeing RST sees a TCP-layer rejection, though either the destination host or an intermediate device can send RST—never blame every RST on the application.

### 5.3. UDP Has No TCP Handshake

Traditional DNS, NTP, and QUIC use UDP. UDP preserves datagram boundaries, has no SYN/SYN-ACK, and does not guarantee retransmission, ordering, or delivery. Analyzing UDP requires checking IPs/ports, timing, direction, datagram length, and upper-layer protocol codes. A UDP socket can call `connect` to set a default peer, which creates no TCP-like handshake on the wire.

Silent UDP sends may stem from firewalls, missing services, apps ignoring malformed requests, or captures missing return traffic. ICMP Port Unreachable suggests no listener or an active reject policy; receiving no ICMP **does not prove a UDP port is open**.

HTTP/3 runs on **QUIC/UDP**, usually port `443`. Filtering only `tcp.port == 443` misses HTTP/3. Also inspect `udp.port == 443` and QUIC fields when recognized by Wireshark.

## 6. Application Layer: DNS, TLS, HTTP

### 6.1. DNS: Distinguishing Bad Names from Bad Network Paths

For unencrypted DNS, inspect:

- **QNAME and QTYPE:** Is the app querying the expected name; `A` or `AAAA`?
- **Transaction ID, endpoints, timing:** Match queries to corresponding replies.
- **RCODE:** `NOERROR`, `NXDOMAIN`, `SERVFAIL`, etc.
- **Answer:** Which addresses returned, and what is the record `TTL`?
- **Resolver:** Is the client querying an internal DNS server or an external one?

`NXDOMAIN` reports a nonexistent name per DNS; `SERVFAIL` indicates resolution failure; `NOERROR` with an empty answer **is not NXDOMAIN**. Check search domains, caches, split-horizon DNS, and A vs. AAAA differences. A dual-stack app preferring IPv6 can fail independently even while IPv4 works.

DNS may use UDP/TCP `53`, **DNS-over-TLS**, or **DNS-over-HTTPS**. With encrypted DNS, query names do not appear in passive captures; inspect authorized resolver or endpoint logs instead.

### 6.2. TLS: TCP Succeeds Yet the Secure Channel Still Fails

After the TCP handshake, the client typically sends a TLS ClientHello with version, cipher suites, and extensions; SNI usually routes virtual hosts. The server negotiates and responds; mismatches abort the session.

| Symptom | Investigation Focus |
|---|---|
| TLS alert or early close | TLS versions, cipher suites, server policy, gateway, error logs. |
| Untrusted certificate | CA, chain, hostname, validity dates, system clock. |
| Wrong virtual host | Client hostname, SNI, reverse proxy / LB config. |
| Mutual TLS failure | Client certificate, server trust CA, mTLS policy, expiration. |
| TCP and TLS healthy, app hangs | HTTP framing, upstream, app logs, timeouts. |

**Visibility limits:** TLS 1.3 encrypts most handshake messages after ServerHello, including certificates; SNI may be protected by ECH. Passive captures often cannot verify certificate details, auth errors, or HTTP status codes. Supplement with client errors, endpoint/proxy logs, and authorized decrypted captures.

### 6.3. HTTP Status Codes as Application Signals

| Status | Common Meaning | Investigation Hints |
|---|---|---|
| `301`/`302` | Redirect | `Location`, hostname, redirect loops. |
| `401` | Missing or invalid credentials | Token, challenge, identity provider. |
| `403` | Denied by policy | Authorization, WAF, API policy. |
| `404` | Resource not found | URL, routing, virtual host. |
| `429` | Rate limited | Rate limits, quotas. |
| `502` | Proxy/gateway had trouble reaching upstream | Proxy logs, backend health, proxy–backend link. |
| `503` | Service temporarily unavailable | Capacity, backend health, maintenance. |
| `504` | Gateway timed out waiting on upstream | Timeouts, backend performance/network. |

A `502/504` only confirms **the HTTP-responding component** answered the client; it does not prove the final backend ever received the request. Over HTTPS, HTTP/2, or HTTP/3, status codes are encrypted and invisible in pcaps without decryption.

## 7. Capturing and Filtering Traffic with tcpdump and Wireshark

Capture only on hosts/networks you are **authorized to test**. Pcaps can hold internal IPs, tokens, cookies, and personal data; limit duration, scope, and file permissions.

### 7.1. Linux tcpdump Examples

Replace `eth0` with the real interface; `198.51.100.20` is a documentation IPv4 address:

```bash
# List available capture interfaces
sudo tcpdump -D

# Watch TCP and UDP 443 for one host without name/port resolution
sudo tcpdump -i eth0 -nn \
  'host 198.51.100.20 and (tcp port 443 or udp port 443)'

# Write pcap for Wireshark inspection
sudo tcpdump -i eth0 -nn -s 0 -w network-issue.pcap \
  'host 198.51.100.20 and (tcp port 443 or udp port 443)'

# Traditional DNS
sudo tcpdump -i eth0 -nn -s 0 'port 53'

# Layer 2 ARP
sudo tcpdump -i eth0 -nn -e arp
```

`-nn` disables name/port lookups; `-s 0` captures full packet length provided by the interface; `-w` writes to file. These are libpcap/BPF **capture filters**, discarding non-matching packets during capture. Overly narrow filters easily drop ARP, DNS, ICMP, IPv6, QUIC, or upstream flows; when root cause is unclear, capture a controlled wider scope and filter afterward.

### 7.2. Wireshark Display Filters

Open a pcap in Wireshark and apply **display filters** to inspect captured packets. Display filters cannot recover packets excluded by capture filters.

| Goal | Display Filter |
|---|---|
| IPv4 address in either direction | `ip.addr == 198.51.100.20` |
| Specific IPv6 address | `ipv6.addr == 2001:db8::20` |
| TCP port 443 | `tcp.port == 443` |
| UDP port 443 / QUIC | `udp.port == 443` |
| DNS recognized by dissector | `dns` |
| SYN without ACK | `tcp.flags.syn == 1 && tcp.flags.ack == 0` |
| TCP reset | `tcp.flags.reset == 1` |
| Wireshark-flagged TCP retransmission | `tcp.analysis.retransmission` |
| Dissected TLS ClientHello | `tls.handshake.type == 1` |
| ICMPv4 | `icmp` |
| ICMPv6 | `icmpv6` |
| Cleartext HTTP, if any | `http` |

Field names and dissection depend on Wireshark/dissector versions. Seeing no `http` in an HTTPS capture is normal when payloads are encrypted.

Packet reading workflow:

1. Select frames by timestamp, IP, and related flow.
2. In **Packet Details**, drill down **Frame → Ethernet → IP → TCP/UDP → Application protocol**.
3. Check source/dest, lengths, flags, ports, seq/ack, and visible DNS/TLS/HTTP fields.
4. Use **Follow TCP Stream** or equivalent stream view for context. Content may still be ciphertext.
5. Check **Conversations**, **Endpoints**, **Expert Information**, and I/O graphs. Tool warnings are starting leads, not standalone proof of root cause.

### 7.3. Choosing the Right Capture Point

```text
Client ── Switch/Wi-Fi ── Firewall/VPN ── NAT ── Load balancer ── App server
   A                             B                        C           D
```

- **A (client):** verifies what the client sends and receives; ideal for DNS, SYN, ClientHello.
- **B (firewall/VPN):** compares pre/post-policy, NAT/tunneling, forward and return paths.
- **C (load balancer):** separates client-side connections from upstream connections; proxies rewrite addresses and terminate TLS.
- **D (server):** proves packets reached the host/network namespace and shows whether the server replied.

Captures on `any`, inside containers, or on SPAN/mirror ports can expose different link-layer info than direct Ethernet NIC captures. Always note **interface, network namespace, and pre/post-NAT position**.

## 8. Analyzing a Successful HTTPS Session

Suppose client `192.0.2.10` visits `https://app.example.test/health`; the resolver returns A record `198.51.100.20`. All addresses and domains below are illustrative.

| Step | Observation | Layer | Supported Conclusion |
|---|---|---|---|
| 1 | DNS query `A app.example.test` | Application over UDP/TCP or matching DNS transport | Client queried the domain name. |
| 2 | DNS response `NOERROR, A 198.51.100.20` | Application | Resolver returned an IP; does not yet prove it matches intended architecture. |
| 3 | `192.0.2.10:53124 → 198.51.100.20:443 SYN` | IP/TCP | Client initiated TCP connection. |
| 4 | `198.51.100.20:443 → 192.0.2.10:53124 SYN,ACK` | IP/TCP | Handshake reply came from an endpoint or middlebox using that IP. |
| 5 | Client sends `ACK` | TCP | Three-way handshake completed per capture. |
| 6 | ClientHello, ServerHello, subsequent TLS records | TLS | Peers negotiated security; confirm handshake completion and app exchange. |
| 7 | HTTP request and `200 OK` from logs or decrypted session | HTTP | The corresponding request succeeded. |

From encrypted TLS packets at step 6, **never write "HTTP 200"** without logs or decrypted evidence.

If a reverse proxy returns `200`, note that could be **served by the proxy** rather than proof a specific backend received the request. HTTP keep-alive and HTTP/2 multiplexing also carry multiple requests over one TCP connection; you cannot always map one connection to one request.

## 9. Real-World Diagnostic Cases

### Case 1: Immediate `Connection refused` on TCP Open

**Context:** Client `10.0.1.9` tries internal service `10.0.2.15:8443`.

```text
10:00:00.000  10.0.1.9:54010  → 10.0.2.15:8443  SYN
10:00:00.002  10.0.2.15:8443 → 10.0.1.9:54010   RST,ACK
```

**Observation:** Immediate reset right after SYN. **Inference:** TCP rejected/reset before reaching TLS/HTTP. **Not certain** the service is down: a host firewall may actively reject or a middlebox may send RST.

Verify on server: is a process `LISTEN`ing on port `8443`, which IP is it bound to (`127.0.0.1` vs. network IP), does the firewall reject, and does a server-side capture see SYN? If no listener exists, fix config/start service within authorized scope; if an intentional policy blocks it, keep the policy and validate business need before changing rules.

### Case 2: SYN Sent, Connection Times Out

**Context:** After modifying segmentation/cloud security group rules, the app cannot reach database `10.20.30.40:5432`.

```text
11:01:00.000  client:55002 → db:5432  SYN
11:01:01.030  client:55002 → db:5432  SYN retransmission
11:01:03.080  client:55002 → db:5432  SYN retransmission
# No SYN-ACK or RST seen in client capture
```

**Observation:** Client attempted TCP repeatedly with no response at the measurement point. **Hypothesis:** Packet filtering, bad forward/return route, silent target, or incomplete capture.

Check methodically: (1) DNS and client route/VPN; (2) does the server see SYN at the same timestamp? (3) if not, inspect firewall flow logs, security groups, network ACLs, NAT; (4) if server sees SYN and replies SYN-ACK, inspect return path/stateful filtering; (5) if server receives SYN silently, inspect host firewall and TCP stack. **Never open port `5432` publicly just to test**: preserve segmentation and restrict allowed sources.

### Case 3: Client Establishes TLS, Receives HTTP `502`

**Context:** HTTPS reverse proxy returns `502`; expected backend is `10.0.3.15:8080`.

| Measurement Point | Evidence | Direction of Conclusion |
|---|---|---|
| Client → proxy | TCP/TLS succeeds; client/proxy logs confirm HTTP `502` | Client reached the proxy cleanly. |
| Proxy → backend | Proxy logs report error connecting to `10.0.3.15:8080` | Inspect the proxy–backend segment. |
| Backend | No listener on `8080` or policy denial | Explains why proxy could not reach upstream. |

Client-side pcaps alone are **usually insufficient** to prove whether the backend crashed or a firewall blocked it; gather proxy logs and upstream evidence. A `502` is an HTTP-layer response, **not** a client–proxy TCP handshake error.

### Case 4: After Enabling VPN, Small Packets Work, Large Requests Hang

**Context:** TCP handshake finishes and small requests succeed, yet large responses time out. TCP retransmissions appear on large packets; one capture shows ICMP "Fragmentation needed" or ICMPv6 "Packet Too Big."

**Hypothesis:** Tunnel MTU is lower than expected, encapsulation overhead exists, or PMTU discovery is missing needed notices. Correlate pre/post-VPN packet sizes, MTU/MSS, ICMP, tunnel logs, and controlled payload size tests on authorized hosts. **Avoid blindly disabling ICMP or lowering MTU arbitrarily** before identifying the real limit.

### Case 5: Website Works Intermittently Due to IPv6

**Context:** DNS returns both A and AAAA records. Client picks IPv6 and times out; forcing IPv4 succeeds.

Check the domain and both DNS records, IPv6 routes, Neighbor Discovery, ICMPv6, IPv6 firewalls, IPv6 listeners, and client address selection. Do not declare "DNS is broken" just because A works while connections fail on AAAA. This illustrates how **Layer 7 (DNS) can steer clients onto an entirely different Layer 3 path**.

## 10. Pcap Reading Traps That Cause Misdiagnosis

### 10.1. "Not Seen" Differs from "Did Not Happen"

Missing packets in a pcap can stem from wrong capture interfaces, strict capture filters, overloaded mirror ports, IPv6/QUIC paths, asymmetric return routes, or capture buffer drops. Always state **"not observed at point A during window B"** and verify at another point.

### 10.2. Bad Checksums Due to Offload

NIC offloads such as checksum offload, TSO, GSO, GRO, or LRO make host captures look different from wire frames. Captured before the NIC computes checksums, Wireshark may flag "bad checksum" despite healthy traffic; displayed segment sizes may also exceed wire MTU. Confirm real checksum errors using off-host captures, NIC counters, and offload settings.

### 10.3. Retransmissions Are Symptoms, Not Root Causes

TCP retransmissions can result from packet loss, reordering, jittering RTT, congestion, or capture artifacts. Inspect seq/ack, SACK, windows, timestamps, and captures from both ends before blaming packet loss on a switch.

### 10.4. NAT, Proxies, and Tunnels Shift Perspective

NAT rewrites addresses and often ports. Reverse proxies split traffic into two independent connections. VPNs wrap inner packets inside outer packets. Cloud load balancers/service meshes may terminate TLS and start a fresh TLS session. Match timestamps, request IDs, NAT/conntrack logs, and hops rather than expecting an unchanged 5-tuple end to end.

### 10.5. Encryption Hides Application-Layer Data

TLS, QUIC, and DNS-over-HTTPS protect payloads. Timing, IPs/ports, and partial handshake metadata remain visible; do not expect URLs, HTTP statuses, tokens, DNS contents, or encrypted certificates in passive pcaps. Use client errors, access logs, or endpoint tools, and decrypt only when authorized.

## 11. Pairing Packets with Layered Network Defenses

- **Firewalls and segmentation:** Compare flows before and after rules; distinguish silent drops, rejects, and unlistening services. Permit only necessary flows by source, destination, protocol, and port.
- **IDS/IPS:** Inspect TCP flags, resets, request sequences, and traffic anomalies; correlate alerts with pcaps, asset context, and logs to reduce false positives. Passive IDS differs from blocking IPS.
- **VPN:** Capture inside and outside tunnels when feasible; check routes, MTU, NAT, and tunnel firewall policies.
- **DNS security:** Review returned records, resolver policies, and anomalous domain queries; for encrypted DNS, add authorized endpoint/resolver logs.
- **Wi-Fi:** TCP capture anomalies may trace back to RF interference, association, or roaming; pair with AP logs or 802.11 captures where appropriate.
- **Cloud/containers:** Security groups, ACLs, route tables, network policies, ingress/egress, service meshes, node/pod namespaces, and SNAT all reshape packet paths.

An IDS/IPS alert **does not equal** a successful breach; conversely, zero alerts does not prove the network is safe. Evaluate packets alongside policies, asset identities, app state, and threat context.

### 11.1. Responsible Evidence Handling

- Record operator, system, interface, capture location, time window, and authorized scope.
- Bound captures by duration and target; avoid collecting unnecessary sensitive data.
- Protect pcap/log files with strict access control and retention policies; they may contain tokens, cookies, and customer data.
- Redact sensitive values when sharing samples; for security incident response, preserve original evidence per chain-of-custody procedures.

## 12. Packet Investigation Report Template

| Item | Example |
|---|---|
| Symptom | Client cannot reach `https://service.example.test`; times out after 5 seconds. |
| Time window | 14:00–14:02 on investigation date, UTC+7; clocks synchronized. |
| Endpoints | Client `10.0.1.20`, server `10.0.2.30`, TCP `443`. |
| Capture points | Client `eth0`, server `eth0`, firewall flow logs. |
| Layers 2/3 | ARP to gateway succeeds; route to target exists. |
| Layer 4 | Client sent 3 SYNs with no SYN-ACK/RST at client; server saw no SYN in the same window. |
| Supported conclusion | Packets not confirmed reaching server; need to isolate drop hop. |
| Next action | Check firewalls/ACLs/VPN and capture at intermediate hops. |
| Post-fix validation | Log change, verify TCP handshake, TLS, and app response; confirm policy remains intact. |

Write "packets blocked at firewall X" only with direct evidence from firewall logs or bracketing captures; otherwise write **"suspected drop or packet loss between measurement points."**

## 13. Self-Check Exercises

**Scenario A.** DNS returns `NOERROR` and an A record. A TCP SYN to that IP immediately receives RST. Is the fault definitely in DNS?

**Suggested answer:** Not yet. Verify the returned IP matches the intended target, though RST indicates rejection/reset at TCP or a middlebox. Check listeners, bind addresses, host firewalls, and server-side captures.

**Scenario B.** An HTTPS pcap shows all 3 TCP handshake steps, TLS records, and FIN. Can you conclude the app returned HTTP `500`?

**Suggested answer:** No. HTTP data is encrypted and no status code appears in the evidence. Check endpoint/proxy logs or authorized decrypted sessions.

**Scenario C.** After enabling HTTP/3, filtering `tcp.port == 443` shows no requests even though the website loads. Why?

**Suggested answer:** HTTP/3 travels over QUIC/UDP. Also check `udp.port == 443`, QUIC dissection, and capture placement.

**Scenario D.** IPv6 Neighbor Solicitation repeats without Neighbor Advertisement. Should you search for ARP Replies or replace the TLS certificate?

**Suggested answer:** Neither. Inspect NDP/ICMPv6, VLANs, neighbors, and the IPv6 network path before considering TLS.

## 14. Key Checklist

1. Establish **client, server, protocol, timestamps, and capture point** before interpreting packets.
2. Start from observed symptoms and narrow down: link/ARP/NDP → IP/route/ICMP → TCP/UDP → DNS/TLS/HTTP per actual stack.
3. Require at least two sources when concluding about a network hop: two-sided captures, flow logs, app logs, NIC counters, or device configs.
4. Separate **symptoms** from **root causes**: RST doesn't prove app fault; timeout doesn't prove firewall block; retransmission doesn't prove bad cable.
5. Account for NAT, proxies, offloads, asymmetry, IPv6, and encryption before comparing captures.
6. Propose changes only from testable hypotheses; re-verify **network path, TLS/auth, and application outcome** afterward.

Reading packets layer by layer turns vague outages into a **verifiable chain of evidence**. It is foundational for intrusion investigation, validating firewall/VPN controls, troubleshooting DNS, and building secure network architectures.
