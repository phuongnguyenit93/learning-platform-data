# Comparing Captures at Client, Proxy, and Server

## 1. Why Observe the Same Flow at Multiple Points?

A user reports that a web page hangs for 30 seconds and then returns **504 Gateway Timeout**. The reverse proxy's access log indicates the upstream failed to respond in time, yet leaves critical questions unanswered: did the client actually connect to the proxy, did the proxy open a connection to the server, did the server receive the request and send a response, or were response packets lost on the return path?

**Packet capture (PCAP)** serves as evidence of the packets a collector **observed** on an interface during a time window. Placing capture points at the **client**, **proxy**, and **server** yields three distinct perspectives. Comparing them narrows down where the fault occurred: the client–proxy leg, internal proxy processing, the proxy–server leg, or inside the application.

Within the **Packet Capture and Traffic Analysis** chapter of **SECURITY_NETWORK_SECURITY**, this multi-point approach also verifies the effects of network segmentation, firewalls/ACLs, WAFs, NAT, VPNs, load balancers, IDS/IPS, DNS, and cloud networking. PCAP complements flow logs, access logs, metrics, and distributed tracing; it does not automatically deliver root-cause conclusions on its own.

**Lesson objectives:**

- Accurately distinguish what the client, proxy, and server can observe.
- Understand why two TCP/TLS connections on opposite sides of a reverse proxy are not a single connection.
- Design simultaneous captures with appropriate filters and interfaces.
- Correlate packets across NAT, TLS termination, retries, caches, WAFs, and network layers.
- Apply results to investigate timeouts, resets, disconnects, latency, and network policy mismatches.
- Recognize observation limits, offloading false positives, capture loss, and clock skew.

## 2. Reference Model: One Request, Two Connection Legs

Consider a hypothetical system:

~~~text
   Client                  Reverse proxy / WAF               Application server
   198.51.100.22           Public: 203.0.113.10:443           10.30.1.7:8080
                           Private: 10.20.1.5

   [Capture C]                  [Capture P-in]                  [Capture S]
        |                              |                             |
        +--- TCP/TLS, HTTPS :443 ----->|                             |
                                       |   [Capture P-out]           |
                                       +---- TCP/HTTP :8080 -------->|
                                       |<--- TCP/HTTP response ------+
        |<--- HTTPS response ----------+
~~~

The **198.51.100.0/24** and **203.0.113.0/24** ranges are documentation addresses; `10.x` illustrates an internal network. Replace addresses, ports, and interfaces with real details in practice.

In this model, the reverse proxy **terminates client-side TLS**, reads the HTTP request, applies WAF/routing rules, and opens a **new HTTP connection** to the server. As a result:

- The **client ↔ proxy** leg has its own TCP sequence numbers, ACKs, windows, retransmissions, and TLS session.
- The **proxy ↔ server** leg has **different** TCP sequence numbers and ACKs; if upstream uses HTTPS, it also has a separate TLS session.
- Client-side TCP packets **are not forwarded untouched** end-to-end to the server; the proxy receives, processes, and generates fresh packets.
- The proxy may respond from cache, a WAF rule, a redirect config, or when no healthy upstream exists; in those cases **no packets necessarily reach the server**.

A **forward proxy**, **L4 load balancer**, **transparent proxy**, or **direct server return (DSR)** setup can behave differently. Before comparing PCAPs, confirm whether the device is a **true TCP endpoint** (L7 reverse proxy) or merely forwards/translates packets. Never infer handling behavior solely from the label "proxy."

## 3. Comparison Table of the Three Capture Points

| Criterion | Client | Proxy | Server |
| --- | --- | --- | --- |
| Primary question | Which packets did the client send/receive? | Did the request reach the proxy, get processed, and forward upstream? | Did the server receive the connection/request and send a response? |
| Observed addresses | Destination is usually proxy VIP/IP | Outer leg sees client; inner leg sees upstream and proxy/NAT IP | Source is usually proxy or load balancer IP, depending on NAT/transparent mode |
| TLS | Sees TLS records on the wire; plaintext exists in client app layer, not standard NIC PCAP | With TLS termination: HTTP visible post-decryption in app logs, or on unencrypted upstream leg | Sees HTTP if proxy sends plaintext; ciphertext only if upstream uses TLS |
| TCP sequence/ACK | Client–proxy TCP session | Two distinct TCP states if L7 proxy terminates | Proxy–server TCP session |
| DNS | May see client DNS queries if right interface and unencrypted DNS | May see proxy DNS queries resolving upstream | May see server's own DNS, not client's by default |
| WAF block case | Sees block response or timeout on client | Sees rule, action; may open no upstream leg | Often sees zero packets for that request |
| Limitations | Does not prove packets reached proxy | Sees only captured interface/leg; doesn't automatically see internal container traffic | Does not prove client received response |
| Corroborating sources | Client logs, OS, DNS cache | Access/WAF logs, routes, upstream timings, NAT/session tables | Application logs, connection pools, traces, host/network counters |

**Key point:** "seen" means only that a packet appeared at that **exact observation point**. A PCAP entry does not confirm every other hop received it. Conversely, **not seeing** a packet at one point can stem from filters, wrong interfaces, capture loss, or asymmetric paths.

## 4. Client-Side Capture: Perspective of the Request Originator

### 4.1. What Client Captures Can Confirm

On the client's outbound network interface, a PCAP can show:

1. Whether the client sent a **TCP SYN** to the target IP/port.
2. Whether **SYN-ACK**, **RST**, **ICMP errors**, or silence occurred within the capture window.
3. Whether the connection performed a TLS handshake or QUIC handshake.
4. Once established, whether the client sent encrypted payload records, awaited ACKs, retransmitted, or received FIN/RST.
5. When the client observed the first response and when packets arrived at the interface.

If a user enters a hostname and fails to connect, capturing only **TCP/443** cannot analyze the DNS step: check DNS caches, resolvers, DoH/DoT, or capture relevant flows. Client PCAPs also cannot directly pinpoint which server-side processing step caused delays.

### 4.2. Two Interpretation Examples

~~~text
Client PCAP:
12:00:00.000  198.51.100.22 -> 203.0.113.10 TCP SYN 443
12:00:01.001  198.51.100.22 -> 203.0.113.10 TCP SYN 443 (retry)
12:00:03.003  198.51.100.22 -> 203.0.113.10 TCP SYN 443 (retry)
~~~

Proper interpretation: **client emitted SYN; no SYN-ACK observed in capture**. Insufficient evidence to prove a firewall drop; check the proxy side or intermediate hops.

~~~text
Client PCAP:
12:10:00.000  SYN
12:10:00.025  SYN-ACK
12:10:00.026  ACK
12:10:00.050  TLS handshake ...
12:10:00.080  TLS Application Data (request)
12:10:30.090  TLS Application Data (response)
~~~

In the second example, the client sees roughly 30 seconds between application records, yet an interface PCAP alone cannot tell whether this delay came from **a Java backend**, **proxy buffering**, **WAF inspection**, **upstream timeout**, or something else. Inspect proxy and server simultaneously.

**Host capture limits:** NIC offloading (TSO/GSO/GRO/LRO, checksum offload) can make host-captured packets differ from wire packets. Cross-check counters, offload settings, and independent SPAN/TAP captures when needed.

## 5. Proxy Capture: Separating Ingress and Egress

This is often the most informative vantage because a reverse proxy observes both the **incoming connection** and the **outbound upstream connection**.

### 5.1. Incoming Leg (Downstream / Ingress)

Capturing on the public-facing interface or interface facing an upstream load balancer answers:

- Did client SYNs reach the proxy, and did the proxy reply SYN-ACK/RST?
- Did the TLS handshake succeed?
- Did the client send data and receive a response?
- Did a connection close prematurely, reset, or retransmit heavily?

If a CDN/WAF sits in front of the reverse proxy, the "client" seen by the proxy may be the **CDN edge**; review the full diagram before claiming browser traffic hit the proxy directly.

### 5.2. Outgoing Leg (Upstream / Egress)

Capturing on the backend-facing interface answers:

- To which upstream IP/port did the proxy connect?
- Did the server reply to the proxy's SYN?
- Was a new TLS handshake opened to the server, or did upstream run plaintext HTTP?
- When did the proxy send data, and when did the server send the first byte or reset?
- Were multiple connections opened to different backends due to retries, failover, or load balancing?

Because proxies reuse one upstream connection across **sequential HTTP/1.1 requests**, HTTP/2 multiplexing, or gRPC, never treat a 5-tuple as a unique request identifier. Combine **correlation IDs**, **trace IDs**, proxy request IDs, upstream addresses, timestamps, and application log fields.

### 5.3. Behaviors Causing Both Legs to Differ

| Proxy Activity | Client-Side PCAP | Server-Side PCAP |
| --- | --- | --- |
| **TLS termination** | TLS ciphertext | Possibly plaintext HTTP or a fresh TLS session |
| **L7 routing/load balancing** | Connects to VIP | Connects to one of multiple backends |
| **WAF deny** | May see HTTP 403 over TLS or closed connection | Usually no corresponding upstream request |
| **Cache hit** | Receives response | No mandatory request to origin |
| **Retry/failover** | Client may make one logical request | May show multiple upstream attempts |
| **Buffering** | Client sends fast, waits for reply | Proxy may transmit/receive on different timing |
| **Request/response rewrite** | Client-side encrypted payload | HTTP headers/body may be modified |
| **Idle timeout** | Client sees FIN/RST or timeout | Upstream may stay open or close at a different time |

Proxies may run inside containers or service meshes. There, **container network namespaces**, **`veth` pairs**, **overlay tunnels**, and sidecars determine where packets appear. Capturing on a node's physical NIC does not guarantee seeing inner traffic or loopback traffic between processes.

## 6. Server-Side Capture: Confirming What the Backend Actually Received

A PCAP on the server interface receiving proxy requests verifies **TCP/UDP transport** on the upstream leg:

- Did SYN reach the server, or stop before the firewall?
- Did the server reply SYN-ACK, RST, or stay silent?
- Did proxy packets carry application data or TLS Application Data?
- Did the server ACK the data, emit a response, or close the connection?
- Were there retransmissions, zero windows, resets, or ICMP network errors?

If upstream runs plaintext HTTP, PCAPs can expose HTTP lines when sufficient bytes are captured, requiring strict data limits and access controls. If upstream uses TLS, server PCAPs normally cannot read HTTP headers/bodies. If the app sits behind a **local sidecar** or **loopback reverse proxy**, capturing on host `eth0` sees only transformed traffic; map the data path before picking an interface.

**TCP ACK does not mean the application succeeded.** ACK confirms only that the TCP stack accepted bytes per protocol state, not that business logic completed. When the server received the request yet took a long time to answer, inspect application logs, thread-pool metrics, database traces, and profiling.

**The source IP seen by the server** is typically the proxy's private IP or SNAT address. Transparent proxies/DSR preserve client IPs, and **PROXY protocol** can carry original addresses in application/transport metadata when supported by both ends. **`X-Forwarded-For`** is HTTP data, not proof that packets arriving at the server carried that source IP; trusted proxies must normalize it to prevent spoofing.

## 7. Factors Making the Three PCAPs Differ

### 7.1. NAT, Addresses, and Ports

A client sends to VIP **`203.0.113.10:443`**, while the proxy connects to backend **`10.30.1.7:8080`** from IP **`10.20.1.5`**, giving completely different 5-tuples:

~~~text
Client -> Proxy:
198.51.100.22:51514 -> 203.0.113.10:443   TCP

Proxy -> Server:
10.20.1.5:43218 -> 10.30.1.7:8080          TCP
~~~

This is normal L7 reverse proxy behavior, not traffic "misrouted." If intermediate NAT exists, pair NAT/conntrack/session logs to map addresses and ports. With HTTP/2 multiplexing or upstream connection reuse, many requests share one connection; **never stitch packets one-to-one by sequence number across two TCP legs**.

### 7.2. TLS Termination and Payload Visibility

| Leg | Usually Visible in Standard PCAP |
| --- | --- |
| Client ↔ proxy with HTTPS/TLS | IP, TCP, packet timing, TLS record metadata; no plaintext HTTP by default |
| Proxy ↔ server with HTTP | IP, TCP, and HTTP contents if snaplen/vantage permit |
| Proxy ↔ server with HTTPS/mTLS | IP, TCP, and TLS metadata; no plaintext HTTP by default |
| HTTP/3 between client and proxy | UDP/QUIC packet metadata; HTTP/3 data is encrypted and cannot be read like HTTP/1.1 |

TLS 1.3 encrypts most handshake details after the initial flight; ECH can hide real SNIs. Never assume PCAPs always expose domain names, paths, or error codes. To diagnose HTTP contents, prefer **sanitized access logs** or authorized tracing; use TLS key logs and decryption tools only in authorized environments with secret-protection controls.

### 7.3. Protocols and Proxy Transformations

Clients may speak **HTTP/2 over TLS** while the proxy calls upstream over **HTTP/1.1**, or clients use **HTTP/3/QUIC** while the backend leg uses TCP. Differing protocols/ports are normal once architecture is verified.

Proxies can add, strip, or rewrite headers, compress responses, switch HTTP versions, route, buffer, and retry. These alter packet sizes and timing; never compare two PCAPs expecting identical payload or packet lengths.

### 7.4. Network Segmentation, VPNs, and Cloud

Traffic can traverse VLANs, VXLAN overlays, IPsec tunnels, policy routing, private links, service meshes, and cloud load balancers. Capturing **pre-tunnel** reveals inner packets; capturing on an **outer interface** reveals only encapsulated/encrypted traffic. Managed load balancers may forbid direct capture on the appliance; capture at endpoints or via provider-supported traffic mirroring alongside service logs.

## 8. Choosing Capture Points by Symptom

| Primary Symptom | Priority Capture Points | Verification Question |
| --- | --- | --- |
| Client fails to connect, zero proxy logs | Client and ingress proxy; intermediate hop if needed | Does SYN reach proxy and does SYN-ACK return? |
| Proxy receives request, upstream times out | Egress proxy and server; plus ingress proxy | Does proxy send SYN/data? Does server ACK/respond? |
| Intermittent 502/connection reset | Both proxy legs, server | Which endpoint emitted RST/FIN; are there retries/failovers? |
| Suspected WAF HTTP 403 | Ingress proxy + WAF/security logs | Did proxy block before forwarding or did server return 403? |
| Client waits long, backend logs fast | Ingress and egress proxy, client | Is there buffering, network latency, or slow response delivery? |
| Server logs success, client fails | Server, egress/ingress proxy, client | Did response leave server, reach proxy, reach client? |
| User-side DNS failure | Client and appropriate resolver | Are DNS queries/replies present, or hidden by DoH/DoT? |
| Suspected firewall/NAT/VPN packet loss | Both sides of the boundary | Did the same attempt cross the boundary and are NAT/tunnels intact? |
| IDS/IPS anomalous alert | IDS observation point, relevant endpoints | Does sensor see both directions; do alerts match traffic? |

Capture at **at least two points** when suspecting an issue between them; add a third point to separate proxy faults from server faults. When logs already prove root cause cleanly, skip PCAP rather than generating unnecessary files.

## 9. Designing a Three-Point Capture Session

### 9.1. Before Capturing: Define Question and Topology

Example hypothesis: "HTTPS requests to the proxy return 504 because the server **does not** send a response on the upstream connection." Record:

1. Client public/private IP behind NAT; proxy VIP, private IP, and actual backend IP/port.
2. Layers ahead of the proxy (CDN, WAF, VPN, LB) and where TLS/NAT terminate.
3. Reproduction time, timezone, NTP/PTP sync, and **correlation ID/trace ID** if available.
4. Client, proxy ingress/egress, and server interfaces; container namespaces if needed.
5. Sufficient-evidence criteria, disk limits, snaplen, duration, access controls, sensitive data, and retention.

With multiple backends, **never filter on a single server IP** before knowing which upstream is picked. Capture the backend subnet/list or check proxy access logs first to narrow down.

### 9.2. Client `tcpdump` Example

~~~bash
# Run on client; replace eth0 with actual interface.
sudo tcpdump -i eth0 -nn -s 192 -c 10000 \
  -w client-https.pcap \
  'host 203.0.113.10 and tcp port 443'
~~~

This capture filter retains TCP/443 between client and proxy VIP. If the app uses HTTP/3/QUIC, include UDP/443—for example, **`host 203.0.113.10 and (tcp port 443 or udp port 443)`**. To examine ICMP or DNS, expand filters intentionally; the filter above **does not** capture them.

### 9.3. Proxy `tcpdump` Examples

~~~bash
# Client -> proxy leg. Example actual interface: ens160.
sudo tcpdump -i ens160 -nn -s 192 -c 10000 \
  -w proxy-ingress.pcap \
  'host 198.51.100.22 and tcp port 443'

# Proxy -> backend leg. Example actual interface: ens192.
sudo tcpdump -i ens192 -nn -s 192 -c 10000 \
  -w proxy-egress.pcap \
  'host 10.30.1.7 and tcp port 8080'
~~~

If the ingress proxy sits behind a CDN, source addresses will be CDN IPs rather than client `198.51.100.22`. If proxy and server connect over overlays or sidecars, adjust interfaces and filters to the **actual addresses at each capture point**. On a single-interface proxy, both flows traverse the same NIC; distinguish by IP/port and sometimes network namespace.

### 9.4. Server `tcpdump` Example

~~~bash
# Capture only the flow from proxy private IP to HTTP backend.
sudo tcpdump -i eth0 -nn -s 192 -c 10000 \
  -w server-upstream.pcap \
  'host 10.20.1.5 and tcp port 8080'
~~~

Start these commands **nearly simultaneously** across hosts or align around an agreed reproduction time. Filenames are illustrative; pick storage with proper permissions and capacity. TCP ports in filters reflect each specific leg, **not** always 443 everywhere. Using **`-s 192`** curbs recorded data, yet may truncate needed fields with encapsulation, extension headers, or long handshakes. When full packets are genuinely needed and authorized, switch to **`-s 0`**.

Key flags: **`-i`** selects interface, **`-nn`** disables name/port resolution in display, **`-s`** caps bytes per packet, **`-c`** stops after a packet count, and **`-w`** writes a PCAP file. For intermittent faults, use a size-bounded ring buffer instead of unbounded capture:

~~~bash
sudo tcpdump -i eth0 -nn -s 192 \
  -C 25 -W 4 -w server-ring.pcap \
  'tcp port 8080 and host 10.20.1.5'
~~~

In `tcpdump`, **`-C 25`** rotates roughly every 25 million bytes; **`-W 4`** keeps at most four rotating files in this mode. Stop promptly so the incident window is not overwritten. Record packets captured/received/dropped at exit, as missing packets can stem from the capture tool itself.

## 10. Correlating PCAPs When Identical Packets Do Not Exist

Across an L7 reverse proxy, connecting three points does **not** mean matching identical TCP sequence numbers; correlate **events** and **logical requests** via multiple signals:

1. **Time:** capture the same window; standardize on UTC and check clock skew across client, proxy, and server.
2. **Per-leg addresses/ports:** use 5-tuples to isolate connections inside **each** PCAP, plus NAT/conntrack mappings where translated.
3. **TCP milestones:** SYN, SYN-ACK, ACK, client data, upstream data, FIN/RST; verify ordering and RTT within each leg.
4. **Application/proxy log milestones:** request receipt timestamp, route, upstream host, connect/first-byte/response timings, status, and retry count.
5. **Correlation IDs and trace IDs:** link logs and spans across client–proxy–server; do not expect to read IDs inside encrypted TLS PCAPs.
6. **Attempt counts:** proxies may retry upstream multiple times per request; inspect each upstream attempt separately.

Illustrative timeline table:

| Relative UTC | Observation Source | Evidence | Interpretation |
| --- | --- | --- | --- |
| +0 ms | Client PCAP | SYN to `203.0.113.10:443` | Client initiates connection |
| +10 ms | Proxy ingress PCAP | SYN from client | Packet reaches proxy interface |
| +13 ms | Proxy ingress PCAP | SYN-ACK | Proxy completes TCP handshake |
| +70 ms | Proxy access log | Request received, correlation ID = C001 | Proxy receives logical request |
| +75 ms | Proxy egress PCAP | SYN to `10.30.1.7:8080` | Proxy starts upstream connection |
| +78 ms | Server PCAP | SYN from `10.20.1.5` | Server sees incoming connection |
| +90 ms | Server PCAP | ACK for request data | TCP received bytes; processing unconfirmed |
| +25,100 ms | Server PCAP | First HTTP response bytes | Server begins replying after wait |
| +25,115 ms | Proxy egress PCAP | Receives response bytes | Proxy receives upstream reply |
| +25,130 ms | Client PCAP | Receives TLS Application Data | Client sees data from proxy |

This is a **hypothetical timeline** illustrating the method. If clocks drift apart, intervals calculated across machines will be skewed; compare milestones on the same host, clock offsets, and proxy log timestamps. Proxy request logs after TCP setup also do not prove the client app received the reply without client-side evidence.

### 10.1. Post-Capture Filtering and Reading

~~~bash
# Read packets and timestamps from client file:
tcpdump -nn -tttt -r client-https.pcap

# Extract TCP flags, timestamps, and addresses for correlation:
tshark -r proxy-egress.pcap \
  -Y 'tcp.flags.syn == 1 || tcp.flags.reset == 1' \
  -T fields \
  -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags
~~~

Common Wireshark/tshark display filters:

| Purpose | Display Filter |
| --- | --- |
| Initial SYN (no ACK) | **`tcp.flags.syn == 1 && tcp.flags.ack == 0`** |
| TCP reset | **`tcp.flags.reset == 1`** |
| Wireshark-inferred retransmission | **`tcp.analysis.retransmission`** |
| Single TCP conversation in a file | **`tcp.stream == 2`** |
| DNS | **`dns`** |
| TLS handshake | **`tls.handshake`** |
| QUIC | **`quic`** |
| IPv4 or IPv6 ICMP | **`icmp || icmpv6`** |

**`tcp.stream`** is Wireshark's index inside the **open file**, not consistent across three PCAPs. Also separate **libpcap/BPF capture filters** (applied at write time) from **Wireshark display filters** (applied when viewing). For example, **`tcp.flags.reset == 1`** is a display filter, not valid `tcpdump` capture syntax.

### 10.2. How Correlation IDs Help

Suppose a reverse proxy logs:

~~~json
{"correlation_id":"C001","client":"198.51.100.22","status":504,"upstream":"10.30.1.7:8080","upstream_connect_ms":4,"upstream_response_ms":30000}
~~~

This links the app request to the upstream IP/port and time window, isolating the matching flow in `proxy-egress`/`server` PCAPs. With OpenTelemetry, **`trace_id`** connects spans. Still, **correlation IDs do not pass through every proxy by default**; they must be generated and propagated by policy. Outside encrypted TLS, reading correlation IDs from HTTP headers requires authorized decryption; logs are usually preferable.

## 11. Four Practical Investigation Scenarios

### Scenario 1: Client Times Out, Proxy Never Sees SYN

**Symptom:** client fails to open HTTPS connection to proxy.

| Capture | Observation | Meaning |
| --- | --- | --- |
| Client | Multiple outgoing SYNs; no SYN-ACK | Client attempted connection |
| Proxy ingress | No matching SYN in test window | No evidence SYN reached proxy interface |
| Server | No related upstream traffic | Consistent with proxy never receiving request |

**Next steps:** verify ingress capture used the right interface/IP, filter, and had zero packet drops; inspect firewalls, routing, VPNs, CDNs, or NAT **ahead of the proxy**. For intermediate devices, capture on both sides of the suspected boundary to pinpoint where packets vanish. Never claim a firewall drop solely from one missing SYN file.

### Scenario 2: Proxy Receives Request, WAF Blocks Before Upstream

**Symptom:** client receives **403 Forbidden**.

| Capture or Log | Observation |
| --- | --- |
| Client PCAP | TLS Application Data response from proxy |
| Proxy ingress PCAP | Client connects and sends encrypted data |
| Proxy WAF/access log | Rule denied request and logged HTTP 403 |
| Proxy egress PCAP | Zero upstream attempts for this request |
| Server PCAP | Zero packets associated with request |

**Interpretation:** WAF logs combined with absent upstream attempts support the conclusion that the proxy blocked before forwarding. Client PCAP alone **cannot read HTTP 403** under TLS encryption. Check rule/action and correlation ID before changing policy.

### Scenario 3: Proxy Sends Upstream Request, Server Replies Slowly

**Symptom:** client waits 30 seconds and receives 504.

| Capture or Log | Observation |
| --- | --- |
| Client PCAP | Handshake completes, request sent; long wait before reply |
| Proxy ingress PCAP | Client data arrives; connection stays open while waiting |
| Proxy egress PCAP | SYN/ACK and data to backend; no response bytes before timeout |
| Server PCAP | TCP ACKs incoming data; emits no response bytes during wait |
| Application log | Request entered controller; DB query or downstream call hung |

**Interpretation:** both upstream PCAPs confirm **network transport delivered packets to the server TCP stack**; the wait likely resides inside application processing or dependencies, verified via logs/traces. TCP ACK does not mean the controller finished. When the proxy times out, it may send 504 to the client while the server keeps processing; check what happened afterward and how cancellation works.

### Scenario 4: Server Sends Response, Client Still Times Out

Server PCAP records response bytes transmitted; proxy egress PCAP sees incoming bytes, yet client gets no reply. Check **proxy ingress** to see whether response bytes left toward the client; if yes, inspect the proxy–client boundary, return path, MTU, NAT, resets, and capture drops. If the proxy received the upstream reply yet never forwarded it downstream, check buffering, WAF/response filtering, downstream connection state, timeout configs, and proxy logs. Never blame the server just because the client experienced a timeout.

## 12. Common Mistakes When Comparing Three Points

| Mistake | Why It Is Wrong | How to Verify |
| --- | --- | --- |
| Searching for matching TCP sequences on client and server | L7 reverse proxies open new TCP sessions | Correlate by time, access logs, upstream IP, correlation/trace IDs |
| Assuming server sees client IP | Proxies can SNAT/terminate connections | Inspect per-leg 5-tuples and NAT/conntrack logs |
| No upstream packet = packet loss | Cache hits, WAF blocks, routing bugs, no attempt, or wrong filter all explain it | Read proxy access/WAF/upstream logs and confirm capture point |
| TCP ACK = app processed request | ACK is TCP stack receipt, not business logic completion | Check app logs, spans, event timelines |
| Response emitted at server = client got it | Packets must still traverse proxy and return path | Compare proxy-egress, proxy-ingress, and client |
| Treating timestamps from three hosts as one clock | Clock skew or delayed timestamping occurs | Sync NTP/PTP, estimate skew, anchor per-host deltas |
| Wireshark flags retransmission = definite wire loss | Missing packets, offloads, or asymmetric paths trip heuristics | Inspect seq/ACK, capture drops, offloads, second vantage |
| No readable payload = no request | TLS/QUIC encrypts and proxies may buffer | Use metadata, handshakes, logs, and traces |
| Using same TCP/443 filter on all three hosts | Upstream may be HTTP/8080, gRPC/mTLS, UDP/QUIC | Diagram protocol/port per leg |
| Capturing host NIC sees all Pod traffic | Container veth, CNI, overlays, loopback, meshes alter paths | Pick namespace/interface matching datapath |
| Filtering a single fixed backend IP | Load balancers retry, fail over, or pick among endpoints | Check upstream logs or capture all allowed backends |
| Relying solely on SYN/SYN-ACK | HTTP/2 keepalive reuses connections without new handshakes | Inspect connection reuse, HTTP streams, and proxy logs |

**Host capture risks:** checksum offload produces false "bad checksum" warnings; GSO/TSO/GRO/LRO alter packet sizes and segmentation relative to wire frames. **SPAN risks:** one-way mirroring or overload causes dropped packets. **Cloud risks:** traffic mirroring carries service/source constraints and encapsulation changes. Conclusions must explicitly record which factors were checked.

## 13. Collecting, Managing, and Protecting PCAPs

PCAPs can contain credentials, cookies, tokens, plaintext HTTP payloads, internal IPs, and sensitive metadata. At proxy termination or unencrypted backends, application data exposure risk rises sharply. A sound plan requires:

1. **Scope and authorization:** capture only on permitted systems/interfaces; define target and authorized viewers.
2. **Data minimization:** use narrow capture filters, bounded packet counts/time/size, and snaplen matched to the question. Collecting payloads requires explicit authorization.
3. **Evidence reliability:** log hostname, interface, network namespace, IP, filter, snaplen, tool version, UTC time, clock offset, and packet drop stats.
4. **Storage:** strict permissions, appropriate encryption, secure transit; retention and destruction per policy.
5. **Integrity:** store SHA-256 checksums of each file with the investigation record, e.g.:

~~~bash
sha256sum client-https.pcap proxy-ingress.pcap proxy-egress.pcap server-upstream.pcap
~~~

Hashes detect modifications after capture, **not** whether the capture used the right interface or dropped zero packets. Before sharing with vendors, review contents, mask or strip sensitive data per policy, and clearly separate sanitized copies from originals.

For legal evidence or deep security investigations, follow organizational evidence custody/transfer procedures; capture and content decryption must remain strictly within granted authority.

## 14. Practice Exercise: Analyzing Latency Between Proxy and Server

**Context:** operations observes rising HTTP 504 errors on an API endpoint. Server application logs show no obvious error. You must separate network loss, proxy timeouts, and slow application processing.

### Step 1. Establish Facts Before Capturing

Document source/destination IPs and intermediate layers per actual topology; confirm client–proxy is TLS/443 and proxy–server is HTTP/8080. Sync clocks and inspect proxy access logs for request ID, upstream address, and upstream timings. Formulate hypothesis: "After the proxy sends the request, the server receives all bytes yet fails to respond before timeout."

### Step 2. Simultaneous Collection

Capture client, proxy ingress, proxy egress, and server using leg-specific filters as in Section 9. Start prior to reproduction, note failure timestamp and correlation ID, and stop once sufficient data is recorded. Check dropped-packet stats; high drops render the capture unreliable for firm conclusions.

### Step 3. Complete the Observation Table

| Check | Result to Record |
| --- | --- |
| Did client SYN reach proxy ingress? | Yes/No/Insufficient data |
| Did proxy send upstream SYN? | Yes/No/Insufficient data |
| Did server receive SYN and request data? | Yes/No/Insufficient data |
| Any TCP retransmissions or RST on either leg? | Leg, timestamp, seq/ack, capture loss |
| Did server emit response bytes before timeout? | Yes/No/Insufficient data |
| What response did proxy send to client? | Timestamp/bytes and HTTP status from log |
| Do correlation ID, route, and upstream attempt match? | ID, backend, attempt, and related logs |

### Step 4. Bounded Conclusions

- **Request at server, healthy TCP, no response:** investigate server app logs, dependencies, and deadlines.
- **Proxy sends SYN, server never receives it, reliable captures:** inspect firewall/NAT/routing on proxy–server leg.
- **Server sends response, proxy misses it:** check return path, firewall state, routing, TCP retransmissions.
- **Proxy receives response, client misses it:** check downstream leg, proxy buffering, and client network.
- **No upstream request, proxy logs WAF deny/cache hit:** address WAF policy or cache rather than blaming backend.

Phrase conclusions as **evidenced, bounded statements**, e.g.: "During 14:03:00–14:03:45 UTC, the server PCAP confirmed request bytes from the proxy were ACKed, yet zero response bytes appeared before the proxy logged upstream timeout; zero capture drops occurred at both points. Inspect application processing to determine the cause of delay." This is far more accurate than declaring "the network is definitely error-free."

## 15. Operational Application Checklist

- [ ] Distinguished L7 reverse proxies, L4 load balancers, CDN/WAFs, and NAT/TLS termination points.
- [ ] Diagrammed **client → proxy ingress → proxy egress → server** with IP, port, and interface at every point.
- [ ] Defined a packet-level question that logs/metrics/flows cannot fully answer.
- [ ] Captured at the right time, both directions if needed, and right protocols (TCP, UDP/QUIC, DNS, ICMP).
- [ ] Enforced bounds on scope, snaplen, size, access permissions, and retention.
- [ ] Checked packet drops, offloads, SPAN/mirrors, clock skew, and container/network namespaces.
- [ ] Correlated per-leg 5-tuples with access logs, NAT/session logs, correlation IDs, upstream attempts, and traces.
- [ ] Separated observed evidence from hypotheses; avoided inferring from incomplete files.
- [ ] Recorded timestamps, filters, locations, verification results, and conclusion limitations.

**Core takeaway:** client captures show what the client sent and received; proxy captures bridge both sides yet normally span **two distinct network sessions**; server captures show what the backend actually received and emitted at the packet level. Comparing all three points alongside timestamps, proxy logs, NAT mappings, and correlation IDs lets engineers isolate the failing segment and verify firewall, WAF, VPN, or architectural effects without mistaking packet signals for application execution results.
