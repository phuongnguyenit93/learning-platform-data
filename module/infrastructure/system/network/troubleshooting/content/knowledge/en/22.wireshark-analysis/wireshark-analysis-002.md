# Using Display Filters to Isolate the Conversation Under Analysis

## 1. Real-World Problem: Thousands of Packets, Only One Conversation Needed

A client `192.0.2.10` accesses `https://api.example.com`. The user notices a request occasionally takes 12 seconds and then returns `502 Bad Gateway`. An engineer captures packets on the client machine and collects 40,000 frames: DNS, TCP to multiple APIs, pre-existing HTTP/2 connections, UDP/QUIC 443, system sync traffic, and a few ICMP errors. Opening Wireshark and scanning all packets chronologically makes it very easy to mistake retransmissions from an unrelated service for the cause of the failing API.

The right approach is to narrow down from the **business target and capture point** to a **network conversation**, inspect packets belonging to that conversation in both directions, and then **expand outward to related conversations** as needed. A *display filter* lets you switch between views without discarding data from the original file.

This lesson belongs to the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module. Learners apply a diagnostic workflow following symptom → source/destination/path → DNS/IP/routing → TCP/UDP → TLS → HTTP/gRPC, combining packet captures with logs to gather evidence **without changing firewalls, timeouts, or configurations based on guesswork**.

After this lesson, you will be able to:

1. Distinguish **endpoint, conversation, flow, TCP connection, HTTP/2 stream, and gRPC RPC**, avoiding filtering at the wrong layer.
2. From a pcap/pcapng file, locate source IP, destination IP, ports, protocol, and **conversation ID** using `Statistics → Conversations`, `Endpoints`, and packet details.
3. Write bidirectional display filters using `ip.src`/`ip.dst`, `tcp.srcport`/`tcp.dstport`, or `udp.*`; compare them with `tcp.stream == N` and `udp.stream == N`.
4. Use **Follow TCP/UDP Stream**, locate TCP SYN/RST/retransmissions, compare timestamps, correlate DNS and TLS handshakes, and recognize the limits of encrypted protocols.
5. Avoid equating **one TCP connection** with **one HTTP request or one gRPC stream** when HTTP/2 multiplexing is in use; recognize that QUIC can change paths/tuples.
6. Use `tshark -Y` to filter offline, export required fields, verify displayed packet counts, and document filters so others can reproduce the analysis.
7. Report conclusions with capture scope, confidence level, counter-evidence, and observation limits (NAT, tunnels, capture packet drops, clock skew, offload).

> **Key rule:** A network conversation only has meaning **within the context of observation point, protocol, time, and identification method**. Filtering `tcp.stream == 7` in a client capture does not mean `tcp.stream == 7` in a proxy capture is the same connection.

In this lesson, `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are documentation-reserved IP ranges. `api.example.com` is an illustrative hostname. Only run commands against captures or vantage points authorized by your organization; do not collect payloads or user identifiers outside job scope.

## 2. At Which Layer Is the "Conversation"?

The term *conversation* in Wireshark can refer to an exchange between **two endpoints at a specific layer**. A TCP connection uses four IP/port values during a time span plus the TCP protocol to form a **5-tuple**; HTTP/2 can carry many streams inside that single TCP connection. Across NAT/proxy networks, one business request may traverse **multiple TCP conversations**.

~~~text
Application: GET https://api.example.com/orders/7
    |
    +-- DNS query and DNS response (usually a separate UDP flow)
    |
    +-- TCP conversation C1: client → proxy :443
    |      TLS → HTTP/2 connection
    |         +-- HTTP/2 stream 1: GET /orders/7
    |         +-- HTTP/2 stream 3: GET /metrics
    |
    +-- TCP conversation C2: proxy → backend :8443
           Internal TLS → HTTP/1.1 or HTTP/2

One business request can involve multiple conversations.
One conversation can contain multiple business requests.
~~~

### 2.1. Identifiers That Must Not Be Conflated

| Concept | Typical Identifier | Scope | Common Trap |
| --- | --- | --- | --- |
| IP endpoint | `192.0.2.10` | One address in a capture | One host can have multiple IPs; NAT changes IPs |
| TCP/UDP endpoint | `192.0.2.10:53124` | IP + port at one vantage | Ephemeral source port changes per session |
| IP conversation | Two IPs at a point in time | L3, may span multiple protocols/ports | Too broad when a host opens many connections |
| TCP conversation | Two IP:ports + TCP, by sequence/session | One TCP connection recognized by Wireshark | A 5-tuple can be reused over time |
| UDP conversation | Two IP:ports + UDP | A datagram exchange stream from the dissector's view | No handshake to cleanly delimit sessions like TCP |
| `tcp.stream` | Index `N` assigned per file by Wireshark | One recognized TCP stream/conversation | Not a field transmitted on the wire |
| `udp.stream` | Index `N` if supported by dissector/Wireshark version | UDP conversation in the file | Not equivalent to a single DNS transaction or QUIC connection |
| HTTP/2 stream | HTTP/2 stream ID **within one connection** | One HTTP/2 stream | Many different stream IDs share the same TCP connection |
| gRPC RPC | Method, metadata, stream/deadline, request ID | One RPC call | Not identical to the entire TCP connection |
| QUIC connection | Connection IDs and protocol state | Can span beyond one 5-tuple upon migration | Changing UDP source/destination tuple does not necessarily create a new QUIC connection |
| Application trace ID | Correlation/trace/request ID generated by systems | Can span proxies/backends | Not an IP/TCP field; may be reset or unpropagated |

**The primary scope of this lesson** is using display filters to isolate a TCP/UDP conversation in Wireshark, and identifying when to move up to HTTP/2/gRPC or across multiple network segments.

### 2.2. 5-Tuple: The Essential Intermediate Step

Suppose a TCP session is observed:

~~~text
IP source:      192.0.2.10
TCP source:     53124
IP destination: 198.51.100.20
TCP dest:       443
Protocol:       TCP (6)

TCP reply:
198.51.100.20:443 → 192.0.2.10:53124
~~~

These are the **two directions of the same TCP connection**. When building a filter, you need both request and reply directions. Filtering only `ip.src == 192.0.2.10` hides the SYN-ACK packet and all server→client data. If your goal is to check "did the server respond?", one-way filtering is a severe analytical error.

## 3. A Display Filter Is Not a Capture Filter

A **capture filter** uses pcap/BPF syntax and restricts which packets are kept during recording. A **display filter** uses Wireshark syntax and merely selects which already-captured packets to show/analyze.

~~~text
Capture filter (before saving file):
    host 192.0.2.10 and tcp port 443

Display filter (after file exists):
    ip.addr == 192.0.2.10 && tcp.port == 443
~~~

Do not put `tcp.stream == 4` into the capture filter box: `tcp.stream` is a Wireshark analysis field, **not** BPF capture syntax, and does not exist as an index inside TCP packets on the wire.

If packets were dropped by a capture filter, lost to SPAN/collector drops, or truncated by snaplen, a display filter **cannot recover the missing data**. Clearing or changing a display filter only restores visibility to packets **present in the original capture**.

Note when using `tcpdump -r file 'tcp port 443'`: it applies **pcap-filter syntax when reading offline files**, rather than adopting Wireshark's display-filter language. TShark uses `-Y` for Wireshark display filters; the two filter languages are distinct.

## 4. Running Scenario: Four Flows Mixed in One Trace

Assume only an authorized synthetic trace is available:

| Label | Conversation | Role | Symptom |
| --- | --- | --- | --- |
| D1 | `192.0.2.10:59001 ↔ 203.0.113.53:53/UDP` | API DNS | Query/response before HTTPS |
| C1 | `192.0.2.10:53124 ↔ 198.51.100.20:443/TCP` | Client↔front-end HTTPS | One slow request |
| C2 | `192.0.2.10:53125 ↔ 198.51.100.20:443/TCP` | Parallel HTTPS connection | Other requests normal |
| Q1 | `192.0.2.10:53130 ↔ 198.51.100.20:443/UDP` | QUIC/HTTP3 attempt | Falls back to HTTP/2 |
| B1 | `198.51.100.50:40001 ↔ 203.0.113.20:8443/TCP` | Proxy↔backend (if captured at backend) | Upstream connect/reset |

In a client-side capture, you may see **D1, C1, C2, Q1**, but not B1 because B1 is a separate connection between the proxy and backend. Wireshark may assign different stream indices in **each file**, e.g., C1 as `tcp.stream == 3` and C2 as `tcp.stream == 4`. **This is illustrative; never guess stream numbers from IP/ports before opening the actual file.**

### Diagnostic Questions to Ask Before Filtering

- Which **request, timestamp, and hostname** failed for the user? What IP did DNS just resolve?
- Which **IP/port/protocol** did the client connect to—is HTTP/3 QUIC or a forward proxy involved?
- Are there **multiple TCP connections to the same IP and destination port**?
- Which conversation contains the SYN, SYN-ACK, TLS ClientHello, and HTTP request/response (if decodable)?
- In which conversation did packet loss/retransmissions and TCP RST occur?
- If the proxy reported `502`, is a **second capture point** for proxy→backend needed?

A syntactically valid filter that does not answer the operational question is still an **insufficiently useful** filter.

## 5. Step 1: Identify the Capture Point and Open the Right File

Before applying filters, record:

1. **Capture point:** client, DNS resolver, VPN interface, firewall, proxy, backend, Kubernetes pod/veth, or underlay node.
2. **Time and timezone:** when capture ran, when the user saw the error, and clock skew between devices.
3. **Traffic actually visible:** IPv4/IPv6, inner/outer VPN, pre- or post-NAT, TCP or UDP, Ethernet or Linux cooked capture.
4. **File quality:** captured packet count, interface count, snaplen, capture drop counters, capture duration, and whether packets are truncated.
5. **Security scope:** whether the file contains user data, tokens, URLs, or internal addresses, and how broadly it may be shared.

In Wireshark, open the pcap/pcapng according to organizational procedure. First, **clear the Display Filter** to view the whole capture. The Display Filter bar is typically above the packet list; do not confuse it with the Capture Filter box in Capture Options.

### 5.1. Three Numbers to Record Immediately

| Info | Purpose |
| --- | --- |
| Total captured frames | Know the size of the original dataset |
| Displayed frame count | Know how much the current filter hides |
| Dropped/truncated packet count if telemetry exists | Avoid mistaking missing file records for unsent network traffic |

Depending on version, the status bar may display `Packets`/`Displayed`/`Marked` or equivalent terms. If displayed=0, check the filter, field name, capture point, and protocol—**do not immediately conclude there is no traffic**.

### 5.2. IPs in Packet Details May Differ from the Hostname

DNS A/AAAA, CDNs, VPNs, NAT, load balancers, and forward proxies make the hostname, client destination IP, and backend IP differ. If you know hostname `api.example.com` while the capture contains peer `198.51.100.20`, verify via DNS/client telemetry before applying `ip.addr`. Do not accidentally pick the DNS server IP as the API server.

## 6. Step 2: Use Statistics → Conversations and Endpoints

In Wireshark, open **Statistics → Conversations** to view conversations at the relevant layer/protocol (e.g., TCP, UDP, IPv4/IPv6, Ethernet). The table provides addresses/ports on both ends, packet/byte counts, start times, and durations; columns and UI vary by version and protocol type.

### 6.1. Workflow for Selecting from the Conversations Table

1. Choose the **TCP** tab if targeting TCP/TLS/HTTP/2, or **UDP** if suspecting DNS/QUIC.
2. Locate the **address and port pair** matching the identified source/destination; check both directions.
3. Use start time, packet/byte counts, and duration to distinguish **two different connections to the same server:443**.
4. Using the row's context menu, choose **Apply as Filter** or **Prepare as Filter** depending on your version; verify the generated filter is **bidirectional** and uses the right protocol/port.
5. If the UI supports **Limit to display filter**, use it only when you understand the current subset; re-verify after clearing the filter so you do not inadvertently drop another conversation.
6. Read the filter expression shown in the Display Filter bar before proceeding; do not merely note "clicked conversation."

**Note:** The Conversations list is built from **captured packets**; if the capture missed the initial SYN or only saw one direction, it can still list an exchange from remaining packets without proving the handshake succeeded or both directions exist in the file.

### 6.2. How Endpoints Differ from Conversations

**Statistics → Endpoints** shows **which IP/MAC/transport endpoints** appear and total traffic per endpoint. Host `192.0.2.10` might talk to many services; total bytes per endpoint will not tell you which TCP connection failed. Use Endpoints to **find candidates**, then switch to Conversations or packet details to select the exact endpoint and port pair.

| Tool | Answers Well | Insufficient to Prove |
| --- | --- | --- |
| Endpoints | Which hosts/IPs/ports appear, and how much traffic? | Where a specific request failed |
| Conversations | Which endpoint pairs exchanged data and when? | That the corresponding TLS/app request succeeded |
| Follow TCP/UDP Stream | Reassembled content/exchange for one stream | Related packets outside the stream, e.g., DNS/ICMP |
| Display Filter | Which packets satisfy the chosen criteria? | Whether dropped capture packets ever existed |
| I/O Graphs / Flow Graph | Traffic variation and exchange direction over time | Final root cause without correlation/logs |

### 6.3. Do Not Automatically Pick the Largest Conversation

The conversation with the most bytes might be a **successful** file download, whereas the failing connection may consist of just three repeated SYNs followed by a timeout. The conversation with the most packets might be telemetry/background noise. Prioritize **matching client, remote IP/port, timestamp, and failing operation** rather than sorting solely by bytes.

## 7. Step 3: Write Bidirectional 5-Tuple Display Filters

### 7.1. Quick Filter for Two Endpoints

~~~text
ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20
~~~

This expression helps isolate **IPv4 packets containing both addresses** in the dissected headers. It still includes **multiple TCP/UDP connections** between the same two IPs, and with encapsulation/ICMP-quoted packets there may be multiple IP layers in a single frame. Do not treat it as proof of a single TCP connection.

Add the TCP port:

~~~text
(ip.addr == 192.0.2.10) &&
(ip.addr == 198.51.100.20) &&
(tcp.port == 443)
~~~

This still includes both C1 (port 53124) and C2 (port 53125). To isolate **one connection**, include the source port.

### 7.2. Explicit Bidirectional Expression

~~~text
(
  ip.src == 192.0.2.10 &&
  tcp.srcport == 53124 &&
  ip.dst == 198.51.100.20 &&
  tcp.dstport == 443
) ||
(
  ip.src == 198.51.100.20 &&
  tcp.srcport == 443 &&
  ip.dst == 192.0.2.10 &&
  tcp.dstport == 53124
)
~~~

This expression **selects both client→server and server→client** directions for that TCP 4-tuple in the file. If the file contains packets with nested IP layers or ICMP quotes, interpretation must still verify dissector/packet details. If the same 4-tuple is reused later, the expression may match **multiple sequential connections**; in that case `tcp.stream == N` and a time window are more appropriate.

**Warning:** Writing only `tcp.srcport == 53124` excludes replies with `tcp.dstport == 53124`. Writing only `tcp.dstport == 443` generally keeps only client→server traffic. Missing the return direction leads to wrong conclusions about handshakes, timeouts, and retransmissions.

### 7.3. Filtering a UDP Conversation

Example QUIC candidate Q1:

~~~text
(
  ip.src == 192.0.2.10 &&
  udp.srcport == 53130 &&
  ip.dst == 198.51.100.20 &&
  udp.dstport == 443
) ||
(
  ip.src == 198.51.100.20 &&
  udp.srcport == 443 &&
  ip.dst == 192.0.2.10 &&
  udp.dstport == 53130
)
~~~

UDP lacks a TCP SYN/ACK/FIN handshake; one UDP 4-tuple can be reused for multiple transactions. For DNS, the same UDP source port and resolver IP may carry multiple query IDs; for QUIC, the 5-tuple may change upon connection migration. Tuple filtering is therefore a **starting point**, not necessarily a complete application-session identifier.

### 7.4. IPv6

~~~text
(ipv6.addr == 2001:db8::10) &&
(ipv6.addr == 2001:db8::20) &&
(tcp.port == 443)
~~~

`ip.addr` is an **IPv4** field and does not automatically match `ipv6.addr`. If the client is dual-stack, analyze each A/AAAA path by its actual address. With NAT64 or dual-stack proxies, the two legs can use different IP families; do not force an IPv6 filter onto an IPv4 backend capture.

## 8. Step 4: Use `tcp.stream == N` to Isolate the Right Connection

Wireshark assigns a **TCP stream index** to recognized connections in the **current capture**. After identifying a packet belonging to C1:

1. Select the packet in Packet List (ideally near the failing timestamp/request).
2. Expand **Packet Details → Transmission Control Protocol**.
3. Look for **Stream index** if displayed by your Wireshark version, or use **Analyze → Follow → TCP Stream** (menu path may vary).
4. Wireshark populates a display filter such as `tcp.stream == N`; verify the actual index in your file.
5. Cross-check **source/destination IP/port and timestamps** against the target request before concluding.

Hypothetical example where C1 is assigned index 3:

~~~text
tcp.stream == 3
~~~

And if C2 is index 4:

~~~text
tcp.stream == 4
~~~

This is far cleaner than a long 5-tuple expression when analyzing **a single identified TCP connection**. However, remember:

- The index **is not on the wire**; it is assigned solely by the dissector for the current file/session.
- Exporting a subset, merging traces, re-capturing, or opening another file **can change the stream index**.
- One TCP connection can carry **many HTTP/2 streams**, HTTP/1.1 keep-alive requests, or gRPC RPCs.
- A TCP stream contains only **packets of that TCP connection**; DNS, ICMP errors, and other proxy/backend connections are not automatically included.
- If the capture missed the start, Wireshark can still assign a stream to observed traffic, without proving the TCP three-way handshake was captured.

### 8.1. Verifying the Stream Filter Is Correct

Do not stop just because `tcp.stream == 3` displays 500 packets. Check a few packets at the start, middle, and end:

~~~text
Stream index: 3 (hypothetical)
Endpoint A: 192.0.2.10:53124
Endpoint B: 198.51.100.20:443
Start time: 10:15:01.125 +07:00 (hypothetical)
End/last seen: 10:15:15.947 +07:00
Protocol: TCP; payload likely TLS
User request time: 10:15:03 ± clock uncertainty
~~~

If the user's failing timestamp falls outside this window, you may have selected the wrong stream even if the IP/ports match. Incident correlation must use **endpoint + time window + trace/application evidence**.

### 8.2. Filtering Errors Within the Right TCP Stream

~~~text
tcp.stream == 3 && tcp.flags.syn == 1
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.analysis.duplicate_ack
tcp.stream == 3 && tcp.len > 0
~~~

These expressions sequentially ask about handshake, reset, retransmissions, ACKs, and data. When filtering only error packets, **time gaps between displayed packets skip intermediate packets**. To understand the cause, return to the full `tcp.stream == 3` view and inspect frames adjacent to the failure time.

### 8.3. Distinguishing TCP RST from Normal Closure

~~~text
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.flags.fin == 1
~~~

An RST may come from the client, server, proxy, firewall, or OS stack; verify source IP/MAC at the **observation point**, sequence/ack, and logs on both ends rather than blaming an entity from a single RST bit. FIN is a TCP-level close signal and **does not prove the business HTTP/gRPC request completed**.

## 9. Follow TCP Stream: Bidirectional Reconstruction Beyond Filtering

**Follow TCP Stream** displays the byte sequence of a TCP connection across both directions in Wireshark-supported formats. It automatically sets the stream filter and lets you read plaintext requests/responses or visible handshake/protocol fragments.

Workflow:

1. Ensure the selected packet belongs to the **right TCP connection**.
2. Choose **Follow → TCP Stream** (via Analyze menu or context menu).
3. Inspect the endpoints and stream ID; check both directions and timings.
4. If the content is TLS ciphertext, do not infer "no HTTP" from unreadable text.
5. Return to the Packet List with `tcp.stream == N` and inspect TCP flags/timings.
6. Record the **filter string** and frame numbers rather than simply screenshotting sensitive payload content.

### 9.1. Questions Follow Stream Cannot Answer on Its Own

| Question | Why Follow TCP Stream Is Insufficient | Supplementary Source |
| --- | --- | --- |
| What IP did the hostname resolve to? | DNS is a separate conversation | DNS packets, resolver logs |
| Which hop dropped ICMP PTB? | ICMP is not in the TCP stream | Appropriate capture at tunnel/router |
| What was the HTTPS HTTP status? | Encrypted by TLS | Logs at TLS termination or authorized telemetry |
| Which HTTP/2 request failed? | One TCP stream carries many HTTP/2 streams | HTTP/2 dissector/tracing if decodable |
| Why did upstream return 502? | Client↔proxy differs from proxy↔backend | Proxy access/error logs, upstream capture |
| Did TCP RST come from firewall or server? | Single IP/packet is often inconclusive | Dual-sided captures, firewall counters/logs |

Never export plaintext application data to public channels just because Follow Stream renders it. Internal exchanges can expose Authorization headers, session cookies, PII, and user data.

## 10. UDP Streams: Convenient, Not a Guaranteed Session

For DNS or QUIC candidates, Wireshark/TShark can assign a **UDP stream index** where supported. For example:

~~~text
udp.stream == 2
~~~

**Meaning:** selects UDP datagrams belonging to one conversation as recognized by Wireshark in the file. Without a TCP-like handshake, a UDP stream does not strictly equal an application "connection."

### 10.1. DNS: Correlate Transaction ID, Query Name, and Time

Suppose UDP conversation D1 holds three DNS requests to the same resolver. When filtering:

~~~text
udp.stream == 2
~~~

you may see **multiple request/response pairs**, not only one for `api.example.com`.

Refine the filter:

~~~text
dns
dns.qry.name == "api.example.com"
dns.flags.rcode == 3
~~~

`dns.id` is the transaction ID in a DNS message; it helps pair requests/replies **when combined with 5-tuple, timestamp, query type, and resolver**. A 16-bit ID can be reused or collide across conversations, so `dns.id == N` is **not** globally unique across a capture.

If the application uses DNS-over-HTTPS, DNS-over-TLS, a local cache, or a proxy, seeing no plaintext `dns` packets in the pcap **does not prove no name resolution occurred**. Before filtering DNS, determine the actual resolver and protocol from host/app/network context.

### 10.2. QUIC/HTTP3: The UDP 5-Tuple Can Change

QUIC uses UDP, yet connections are identified by **connection IDs** and protocol state rather than solely source/destination IP:port. When network migration or NAT rebinding occurs, the 5-tuple can change while the QUIC connection continues by design. A filter on `udp.stream == N` or the old tuple can miss subsequent packets.

~~~text
Before NAT rebinding:
  Client 192.0.2.10:53130 → 198.51.100.20:443/UDP

After path/source port change:
  Client 192.0.2.10:54002 → 198.51.100.20:443/UDP

May be the same QUIC connection at the protocol layer,
even though it no longer shares the same 5-tuple.
~~~

In Wireshark, use `quic` when recognized by the dissector, inspect supported **connection ID fields**, and cross-check endpoint qlogs/telemetry if available. QUIC encryption, header protection, connection ID rotation/zero-length CIDs, and short headers can limit pcap-only correlation. Never claim there is only one QUIC connection simply because two UDP flows share the same server address.

## 11. HTTP/1.1, HTTP/2, and gRPC: Right Connection Does Not Guarantee Right Request

### 11.1. HTTP/1.1 Persistent Connections (Keep-Alive)

One TCP connection can serve multiple requests **sequentially** via HTTP/1.1 keep-alive:

~~~text
tcp.stream == 3
   GET /health    → HTTP 200
   GET /orders/7  → HTTP 502
   GET /metrics   → HTTP 200
~~~

In **decoded plaintext** HTTP, you can use:

~~~text
tcp.stream == 3 && http.request
tcp.stream == 3 && http.request.uri contains "/orders"
tcp.stream == 3 && http.response.code >= 500
~~~

With encrypted HTTPS/TLS, `http.response.code` **typically will not appear** in the pcap without authorized decryption; use proxy/application access logs and request IDs instead. A `tcp.stream` carrying TLS application data does not by itself tell you which request produced HTTP 502.

### 11.2. HTTP/2 Multiplexing

HTTP/2 allows **multiple concurrent streams** over the same TCP connection:

~~~text
TCP connection tcp.stream == 3
    |
    +-- HTTP/2 stream ID 1: GET /orders/7
    +-- HTTP/2 stream ID 3: GET /profile
    +-- HTTP/2 stream ID 5: gRPC /package.Service/Method
~~~

If Wireshark has decoded HTTP/2 (plaintext h2c or authorized decryption metadata), add a display filter for the **HTTP/2 stream ID**:

~~~text
tcp.stream == 3 && http2.streamid == 1
~~~

Points to keep in mind:

- `http2.streamid` is only meaningful **within an HTTP/2 connection**; do not use `http2.streamid == 1` alone to find a single request across an entire file.
- One TCP stream can hold many HTTP/2 stream IDs; filtering `tcp.stream == 3` is too broad for one specific RPC.
- An HTTP/2 stream can consist of HEADERS, DATA, trailers, and control frames; inspect the whole sequence, not only the first HEADERS.
- If TLS is encrypted and cannot be decoded, `http2.streamid` fields will not appear. Do not assume HTTP/2 isn't being used.
- Connection-level TCP flow control and TCP retransmissions **affect multiple streams**, so examine the entire connection when diagnosing latency.

### 11.3. gRPC and Trailers

Native gRPC normally runs over HTTP/2. An RPC may return HTTP response status 200 while **`grpc-status` in the trailers reports an error**, or the connection may reset before trailers arrive. When validly decodable, correlate the HTTP/2 stream ID, path `/package.Service/Method`, metadata, DATA/END_STREAM/trailers, and `grpc-status`.

If content is encrypted, gather **request ID, RPC method, deadline, and final gRPC status** from client/gateway/backend telemetry instead of assuming packet dumps must show every state. Never extract session secrets or private keys outside authorization to decrypt traffic.

### 11.4. HTTP/3

HTTP/3 streams live inside a **QUIC connection**, not a TCP stream. `tcp.stream` cannot distinguish HTTP/3 requests. Rely on QUIC/HTTP3 dissector support per Wireshark version, connection IDs, and endpoint telemetry. Some information is encrypted and absent from the file even if every UDP datagram was captured.

## 12. Correlating from DNS to TCP/TLS Without Mixing Conversations

When a user reports "hostname access failed," a TCP stream may represent only the **stage after DNS already finished**.

~~~text
T0: Client queries A/AAAA api.example.com (DNS D1)
T1: Resolver returns 198.51.100.20
T2: Client opens TCP 192.0.2.10:53124 ↔ 198.51.100.20:443 (C1)
T3: Client sends TLS ClientHello/SNI
T4: Client/Server exchange TLS application data
T5: API client receives HTTP 502 (from telemetry)
~~~

### 12.1. Sequential Display Filters

~~~text
dns
dns.qry.name == "api.example.com"
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.stream == 3
tcp.stream == 3 && tls.handshake.type == 1
~~~

`tls.handshake.type == 1` typically selects **recognized ClientHello** packets; TLS 1.3 encrypts much of the subsequent handshake. SNI (when present and decoded by Wireshark) helps verify the hostname:

~~~text
tls.handshake.extensions_server_name == "api.example.com"
~~~

**Do not equate DNS name with SNI or HTTP Host.** Clients may use cached IPs, proxies, IP literals, domain fronting (per architecture), or omit SNI in certain setups. HTTP authority may differ from SNI/host behind a proxy, and in encrypted HTTPS is generally unreadable from a pcap.

### 12.2. Multiple Explanations for Missing DNS in a Capture

- DNS occurred **before capture started** and was cached.
- The query went over a **local stub/loopback** invisible to the captured interface.
- The application used **DoH/DoT** or a forward proxy; DNS resolution happened elsewhere.
- A capture filter excluded UDP/TCP 53.
- The name was statically mapped or resolved in-process by design.
- The capture suffered packet drops or its time window missed the lookup.

A valid conclusion is **"DNS was not observed within this capture's scope,"** not "the client did not perform name resolution."

## 13. Timeline Analysis of a TCP Connection

Within a selected TCP stream, check in order:

1. Were the client SYN and server SYN-ACK actually captured?
2. Did the ACK complete the handshake? Are there SYN retransmissions, RSTs, or ICMP unreachable messages?
3. When did TLS ClientHello/ServerHello appear, and was there a visible TLS alert?
4. Is data/ACK flowing bidirectionally, or is one side merely retransmitting?
5. Do TCP window size, zero-window, out-of-order delivery, or packet capture loss affect observations?
6. Did FIN/RST occur before or after the user/app reported the error?

### 13.1. Display Filters by TCP Flags and Expert Analysis

~~~text
tcp.stream == 3 && tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.stream == 3 && tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.stream == 3 && tcp.flags.reset == 1
tcp.stream == 3 && tcp.flags.fin == 1
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.analysis.fast_retransmission
tcp.stream == 3 && tcp.analysis.duplicate_ack
tcp.stream == 3 && tcp.analysis.zero_window
~~~

Wireshark Expert/TCP Analysis flags are **heuristics derived from present packets**, not retransmission flags carried in TCP headers. Packets dropped by SPAN/collector, one-way captures, out-of-order delivery, or hardware offload can skew these indicators.

### 13.2. Simulated Timeline Example

| Time (s) | Direction | Observation | Provisional Interpretation |
| ---: | --- | --- | --- |
| 0.000 | C→S | SYN seq=x | Client initiates TCP connection |
| 0.018 | S→C | SYN-ACK seq=y ack=x+1 | Server/edge responds at capture point |
| 0.019 | C→S | ACK | Three-way handshake appears complete |
| 0.024 | C→S | TLS ClientHello | Client initiates TLS |
| 0.044 | S→C | TLS handshake data | Server responds; does not yet prove TLS completed |
| 0.080 | C→S | Encrypted application data | Post-handshake data observed per dissector |
| 5.500 | S→C | RST or no further reply | Need to identify RST/timeout origin |

This is **illustrative data**, not a real trace. A five-second gap does not by itself prove packet loss: the server could be processing, the app waiting on a DB, the proxy holding the request, or the capture incomplete. Correlate timestamps with proxy/backend logs and request IDs.

### 13.3. Do Not Read Displayed-Packet Timestamps as All Traffic

Fields like `frame.time_relative` are generally calculated from the **capture file start**, not automatically from the start of the conversation. When displaying only retransmission packets, "delta between displayed packets" omits all non-matching packets in between. To analyze RTT and wait gaps inside the proper conversation, view the **full `tcp.stream == N`**, select anchor frames, and use Wireshark time references/graphs appropriate to your version.

## 14. Filtering ICMP and Events *Outside* the Conversation

One of the biggest traps is assuming every packet explaining a TCP failure must belong to the TCP stream:

~~~text
Client ── Large TCP segment, DF ──► small-MTU router
Client ◄── ICMPv4 fragmentation needed ── router
~~~

An ICMP packet **is not inside `tcp.stream == N`**. Its source IP is the router's, its destination IP is the client or tunnel gateway, and it carries a *quoted original packet* so the receiver can match it to the affected flow.

Temporarily **clear the stream filter** and run:

~~~text
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
icmp || icmpv6
~~~

For TCP timeouts, also check for ICMP Destination Unreachable or Packet Too Big according to the protocol in use. Display filters can inspect quoted IP/ICMP fields if supported by the dissector, but not every ICMP error shares the **same outer IP src/dst as the TCP flow**. Cross-check the quoted packet, router IP, and timeline.

**If the original capture filter only allowed TCP 443**, ICMP packets were never saved and cannot be recovered with a display filter. Plan an appropriately scoped follow-up capture at a point that observes ICMP.

## 15. NAT and Reverse Proxy: One Request, Multiple Independent Conversations

### 15.1. Before and After NAT

~~~text
Point A: client side
  192.0.2.10:53124  → 198.51.100.20:443

LB/NAT translates address/port

Point B: backend side
  198.51.100.50:40001 → 203.0.113.20:8443
~~~

The filter `tcp.stream == 3` at Point A has no direct relation to `tcp.stream == 3` at Point B. TCP sequences/ports may differ if a proxy terminates the connection; even with pure NAT, IP/port mappings differ and per-file stream indices are unsynchronized.

To correlate, use:

- Transaction timestamps within clock-synchronized windows.
- NAT/LB mappings (pre/post source/dest IP:port) if available.
- Proxy upstream address, route/backend ID, and request ID.
- TLS SNI/HTTP Host/path at termination points where authorized.
- Packet/application logs on both ends and matching request/response timings.

**Do not treat `X-Forwarded-For` as the packet source IP.** It is HTTP metadata asserting the original client address according to the proxy; backend packet captures still observe the proxy/SNAT IP at the IP layer.

### 15.2. Reverse Proxies Create a New TCP Connection

When a reverse proxy terminates TLS on the frontend and opens an HTTP/TLS connection to the backend, C1 and B1 are **two separate TCP conversations**. HTTP `502` may be generated by the proxy when **B1 receives connection refused**; the client capture only sees an encrypted HTTP response from the proxy, without B1's SYN/RST. Confirm via proxy logs and/or an upstream capture at the proper hop.

**A shared request ID** across edge/backend helps, yet proxy retries can generate multiple upstream attempts/streams; one client request may map to **multiple backend conversations**. Never assume a one-to-one mapping.

## 16. Kubernetes, Service Mesh, and VPN: Finding the Right IP Layer

In a Kubernetes cluster with an overlay network, two layers may exist:

~~~text
Inner pod-to-pod flow:
  Pod A 10.x.x.x:port → Pod B 10.y.y.y:port
       |
       v
Outer node-to-node flow:
  Node A IP → Node B IP, VXLAN/Geneve/IPsec/WireGuard
~~~

Capturing on pod `eth0` shows the **inner TCP/UDP conversation** and its stream indices. Capturing on the node physical interface may show only **outer UDP packets between node IPs**; `ip.addr == POD_IP` will not match if only outer headers are dissected there or inner packets are encrypted.

### 16.1. Observation Point Matrix

| Capture Point | Likely Visible | Filter to Start With |
| --- | --- | --- |
| Pod/container network namespace | App/pod IP, inner TCP/UDP | Service IP/port actually connected to by the app |
| Host bridge/veth | Pod traffic pre/post NAT depending on hook | Pod IP and port verified at that hook |
| Node physical NIC | Outer overlay/VPN or host traffic | Node/VTEP peer IP, actual UDP tunnel port |
| Service mesh sidecar | Inbound/outbound proxy connections, mTLS | Sidecar upstream/downstream IP/port per logs |
| Ingress/API gateway | Client→ingress and gateway→backend may be two connections | Two separate 5-tuples/stream indices |
| VPN `wg0` | Inner IPs after/before encapsulation | Inner source/dest |
| VPN underlay `eth0` | Outer UDP peer IP/port | Actual peer address and port, ICMP if needed |

Do not assume interface name `eth0` is always a physical NIC; pod `eth0` and node `eth0` reside in different network namespaces. If a capture lacks expected IPs, check **encapsulation layer and capture point** before concluding traffic vanished.

### 16.2. Read-Only Steps to Gather Context

~~~bash
# On Linux in the authorized host/namespace
ip -br addr
ip -4 route
ip -6 route
ss -tn

# Kubernetes: read-only check of pod/service/endpoint locations
kubectl get pods -n demo -o wide
kubectl get svc -n demo
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api
~~~

These commands **do not generate Wireshark conversation IDs on their own**. They establish the real IP/port/namespace needed to write display filters and select capture points. If permissions are lacking or tools are absent in minimal containers, rely on authorized telemetry rather than elevating to `privileged`.

## 17. TShark: Command-Line Conversation Analysis

TShark accepts Wireshark display filters via `-Y`. It reads pcap/pcapng files offline for reproducible, team-shareable analysis steps.

### 17.1. Exporting Packets of a TCP Stream

~~~bash
# Read an authorized pcap; N=3 is only an example within a specific file.
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3' \
  -T fields \
  -e frame.number \
  -e frame.time_relative \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.flags -e tcp.seq -e tcp.ack -e tcp.len
~~~

The output helps verify frame numbers and directions. `frame.time_relative` depends on the **file** start, not necessarily the **stream** start. Exporting fields from an encrypted pcap does not reveal HTTP statuses.

### 17.2. Filtering SYN/RST/Retransmissions of the Target Connection

~~~bash
tshark -r /secure/approved/incident.pcapng \
  -Y 'tcp.stream == 3 && (tcp.flags.syn == 1 || tcp.flags.reset == 1 || tcp.analysis.retransmission)' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e ip.dst -e tcp.flags -e tcp.seq -e tcp.ack
~~~

These serve as **anchor frames** to inspect further in Wireshark. True packet loss cannot be inferred solely from the filtered frame output; inspect adjacent packets, return-direction traffic, and capture drops.

### 17.3. Filtering UDP Conversations, DNS, and QUIC Candidates

~~~bash
# When TShark version supports udp.stream
tshark -r /secure/approved/incident.pcapng \
  -Y 'udp.stream == 2' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e udp.srcport -e ip.dst -e udp.dstport

# Filter a specific DNS query name if plaintext DNS is decoded
tshark -r /secure/approved/incident.pcapng \
  -Y 'dns.qry.name == "api.example.com"' \
  -T fields -e frame.number -e dns.id \
  -e ip.src -e ip.dst -e dns.qry.name

# QUIC candidate: select UDP 443 without requiring successful QUIC dissection
tshark -r /secure/approved/incident.pcapng \
  -Y 'udp.port == 443' \
  -T fields -e frame.number -e frame.time_relative \
  -e ip.src -e udp.srcport -e ip.dst -e udp.dstport
~~~

If the file contains IPv6, add `-e ipv6.src -e ipv6.dst`. With DNS-over-HTTPS, `dns.qry.name` will not exist in encrypted pcaps. If the QUIC dissector recognizes the protocol, you can try `-Y 'quic'`, but **do not treat zero `quic` matches as proof of no UDP/QUIC traffic**.

### 17.4. TShark Conversation Statistics

Some TShark versions provide statistics like `-z conv,tcp` or `-z conv,udp` to list conversations by layer:

~~~bash
# Offline file reading; check supported options in your install via tshark -z help
tshark -r /secure/approved/incident.pcapng -q -z conv,tcp
tshark -r /secure/approved/incident.pcapng -q -z conv,udp
~~~

Numbers from `-z conv,tcp` reflect conversation objects inferred from packets in the file; they do not prove the TCP handshake finished, the application succeeded, or the capture was complete. When exporting/attaching reports, redact private IPs or sensitive endpoints per policy.

### 17.5. Checking Field Names When Reported Unknown

Display field names can change across Wireshark/TShark versions. When TShark rejects `-Y` or `-e`, consult `tshark -G fields` or field lookup/autocomplete in the installed version. Never swap in a "similar-sounding" field without verifying it represents the **exact intended meaning**.

## 18. Solved Diagnostic Scenarios

### Scenario A — Two TCP Connections to the Same API, Only One Reset

**Hypothetical context:** Client opens C1 (source port 53124) and C2 (source port 53125) to the same `198.51.100.20:443`. C1 gets an RST; C2 consistently succeeds.

**Initial filter:**

~~~text
ip.addr == 192.0.2.10 && ip.addr == 198.51.100.20 && tcp.port == 443
~~~

**Problem:** The filter mixes C1 and C2. Seeing multiple SYNs makes it easy to mislabel a new SYN as a retransmission on the old connection.

**Approach:** Open `Statistics → Conversations → TCP`, pick the matching client port/time window, and switch to individual `tcp.stream == N` filters for C1 and C2. Filter `tcp.flags.reset == 1` within each stream and correlate with the app error timestamp.

**Conclusion:** Evidence ties the reset to **one specific TCP connection**; the originator of the reset cannot be determined without inspecting direction and logs/captures on the peer side.

### Scenario B — No SYN-ACK Visible Because Filter Is One-Way

**Context:** An engineer enters `ip.src == 192.0.2.10 && tcp.dstport == 443` and sees only SYNs.

**Mistake:** The display filter **hides** the SYN-ACK, since replies have `ip.src=server` and `tcp.srcport=443`.

**Fix:** Clear the filter or use `tcp.stream == N` / a bidirectional expression. Inspect the full handshake and interface/return path.

**Conclusion:** There is no evidence the server failed to reply; the apparent absence of SYN-ACK may be caused entirely by the filter.

### Scenario C — Right TCP Stream Found, Wrong HTTP/2 RPC Selected

**Context:** Inside `tcp.stream == 3`, three HTTP/2 streams run; one unary gRPC fails while the other two succeed.

**Evidence:** Authorized TLS termination/telemetry allows HTTP/2 decoding; `http2.streamid == 5` has error headers/trailers, while stream IDs 1 and 3 complete normally.

**Approach:** Filter `tcp.stream == 3 && http2.streamid == 5` to examine the specific RPC, then reopen `tcp.stream == 3` to check connection-wide loss/flow control. Correlate gRPC status and request ID.

**Conclusion:** One TCP connection can carry both successful and failing RPCs. Do not lump all RPCs under one status simply because they share a TCP stream.

### Scenario D — Client↔Proxy Healthy, Proxy↔Backend Fails

**Context:** HTTPS client receives 502. Client Wireshark shows normal TCP handshake/TLS; backend IP is absent.

**Evidence:** Proxy logs show upstream connect refused to `203.0.113.20:8443`; upstream capture shows SYN/RST. Client pcap only contains the connection to the VIP.

**Approach:** Do not hunt for backend IPs inside the client TCP stream when a proxy terminates connections; use two captures/streams C1 and B1, paired via proxy request ID/timestamp.

**Conclusion:** The fault is isolated to the **proxy→backend leg**, rather than "client cannot reach server" just because the backend IP is absent from the client pcap.

### Scenario E — High `tcp.analysis.retransmission` Due to Incomplete Capture

**Context:** A SPAN collector reports a spike in TCP retransmissions in `tcp.stream == 7`. However, client/server metrics do not show equivalent retransmission levels.

**Evidence:** SPAN capture drops are high, packet order is incomplete, and the return direction is sampled. On the client host, an authorized capture shows a far more consistent TCP sequence.

**Approach:** Audit capture quality and TCP sequence/ACK progression rather than filtering and counting expert flags. Compare captures from two vantage points.

**Conclusion:** Wireshark-inferred TCP retransmissions **can be skewed by incomplete capture datasets**; distinguish measurement loss from genuine packet loss.

### Scenario F — DNS Query/Response Lives Outside the TCP Conversation

**Context:** `tcp.stream == 3` starts immediately with a SYN to an old IP; the user reports a hostname error. The engineer sees no DNS when filtering stream 3.

**Evidence:** The file contains an earlier DNS query in UDP conversation D1; the resolver returned a different IP; client DNS cache/proxy state needs verification.

**Approach:** Clear the stream filter, filter `dns`/`dns.qry.name == "api.example.com"`, correlate query/response/time and client DNS cache context, then return to the TCP stream to see the IP the app actually connected to.

**Conclusion:** "No DNS in the TCP stream" is **expected by design**, not proof DNS never ran. Investigate DNS and TCP separately.

### Scenario G — UDP Source Port Changes While QUIC Connection Continues

**Context:** A QUIC client behind NAT uses source port 53130, then switches to 54002 after NAT rebinding; `udp.stream == 2` only captures the initial phase.

**Evidence:** Endpoint qlog confirms matching connection IDs/connection migration; Wireshark recognizes QUIC packets before and after within decryption limits.

**Approach:** Inspect all UDP traffic to the server, check connection IDs/endpoint telemetry and NAT points, and do not cling to a single 5-tuple or `udp.stream`.

**Conclusion:** A tuple-based UDP conversation **is not guaranteed to match a logical QUIC connection** across its entire lifetime.

### Scenario H — Node Underlay Capture Does Not Show Pod IP

**Context:** Pod A calls Pod B over VXLAN. Wireshark on the node NIC sees only UDP between two node IPs, and `ip.addr == POD_IP` returns nothing.

**Evidence:** The CNI uses an overlay; inner IPs are encapsulated inside VXLAN/Geneve or encrypted; capturing on the pod's veth reveals the inner connection.

**Approach:** Distinguish inner/outer capture points; filter node/VTEP UDP at the underlay and app/pod IPs at the pod interface; compare timestamps/bytes within authorized scope.

**Conclusion:** Not seeing Pod IPs in an outer capture does not prove pod traffic isn't running; read at the proper encapsulation layer and dissector level.

### Scenario I — One HTTP 502 Retried Across Two Backends

**Context:** Client sends one request; proxy tries B1 and gets an upstream reset, then retries B2 and returns 200 to the client. Client pcap has only one TCP stream and one final response.

**Evidence:** Proxy upstream logs show attempt B1 reset and B2 HTTP 200; backend captures show two independent TCP conversations.

**Approach:** Separate client↔proxy C1 from proxy↔backend B1/B2, correlating via request ID/attempt index/timestamp. Never use client `tcp.stream` to conclude "only one upstream attempt occurred."

**Conclusion:** Final client success can **mask earlier failed attempts**; inspect retries and business side effects, especially for non-idempotent requests.

### Scenario J — Conflating Two Traces Because Both Use `tcp.stream == 3`

**Context:** Captures from a laptop and an ingress both show `tcp.stream == 3`. Two team members link them as the same connection.

**Evidence:** Laptop stream 3 is `192.0.2.10:53124 ↔ 198.51.100.20:443`; ingress stream 3 is `198.51.100.50:40001 ↔ 203.0.113.20:8443`.

**Approach:** When handing off findings, record **file ID, capture point, 5-tuple, start/end time, and stream index**. Correlate via NAT/proxy request IDs rather than matching stream numbers.

**Conclusion:** The stream index is **local to the analyzed packet set**, not a system-wide trace ID.

## 19. Pitfalls to Avoid

1. **Filtering only `ip.addr == CLIENT` and calling it one TCP connection:** The client can open many ports/servers.
2. **Filtering only `tcp.port == 443` and treating all packets as one request:** Multiple connections and applications share port 443.
3. **Filtering one-way `ip.src == CLIENT` and claiming SYN-ACK is missing:** Replies travel in the reverse direction.
4. **Copying `tcp.stream == N` across files:** Stream IDs are not globally unique.
5. **Assuming `tcp.stream == N` equals one HTTP/2 request:** One TCP connection multiplexes many streams.
6. **Assuming `udp.stream == N` equals one DNS transaction:** A UDP flow can carry many query IDs and time windows.
7. **Assuming a QUIC connection must keep a fixed 5-tuple:** NAT rebinding/migration changes tuples.
8. **Forgetting to clear the display filter to search for DNS/ICMP:** These belong to separate conversations/protocols.
9. **Confusing capture filters with display filters:** Packets dropped during capture cannot be recovered from the pcap.
10. **Reading HTTP status from an encrypted HTTPS pcap as if plaintext:** Use authorized logs or approved decryption.
11. **Treating Wireshark TCP Expert flags as absolute truth:** Capture drops, offload, and reordering skew heuristics.
12. **Picking only the largest-byte conversation:** The failing request may contain only SYNs or a handful of packets.
13. **Omitting capture point and NAT notes:** Client, proxy, and backend have different tuples and stream indices.
14. **Ignoring packet truncation/snaplen:** Wireshark may fail to decode fields because bytes were never saved.
15. **Interpreting time gaps in a filtered view without checking neighbors:** Hidden frames sit between displayed rows.
16. **Neglecting timezone and clock drift:** Leads to misordering events between two hosts.
17. **Expecting Pod IPs inside an encrypted underlay capture:** Only node IPs/VPN peers may be visible.
18. **Exporting "displayed packets only" and treating it as a full capture:** The subset file loses surrounding evidence.
19. **Assuming zero reported capture drops means 100% completeness:** Mirror SPAN can drop frames before reaching the collector.
20. **Proposing firewall/timeout changes on a single RST or retransmission:** You must first verify packet origin, routing, and corroborating logs.

## 20. Nine-Step Workflow from Pcap File to Conclusion

~~~text
App symptom: slow / timeout / 502 / QUIC fallback
                  |
                  v
          Lock down URL, timestamp, client
                  |
                  v
          Verify capture scope & quality
                  |
                  v
          Find real IP/port, NAT/VPN/proxy
                  |
                  v
          Statistics → Endpoints/Conversations
                  |
                  v
          Select right bidirectional 5-tuple
                  |
                  v
          Confirm tcp.stream / udp.stream
                  |
                  v
          Analyze SYN/ACK/RST/timing/TLS
                  |
                  v
          If h2/gRPC: isolate request stream
          If QUIC: check CID/migration
                  |
                  v
          Clear stream filter for DNS/ICMP/
          upstream/backend conversations
                  |
                  v
          Correlate logs/traces/second capture
                  |
                  v
          Conclusion + confidence + next step
~~~

### Detailed Execution Steps

**Step 1 — Define the symptom.** Record the exact app operation, hostname/path, protocol/port, user cohort, timestamp with timezone, and verbatim error. Never assume every HTTP 502 or TCP reset on the same server IP belongs to the same request.

**Step 2 — Inspect the capture.** Confirm host/interface, inner/outer tunnel, pre/post NAT, IPv4/IPv6, snaplen, captured/displayed counts, capture drops, and time range. If a direction is missing, document the limitation immediately.

**Step 3 — Find candidates.** Clear the display filter, open `Statistics → Endpoints`/`Conversations`, and review peers by protocol and time. Cross-check real DNS/LB/CDN/client IPs.

**Step 4 — Select both directions.** Build a bidirectional 5-tuple display filter covering both request and reply, not just source IP; separate different source ports to the same server. If picked from Conversations, inspect the generated filter string.

**Step 5 — Confirm stream index.** Pick a packet belonging to the request, check `tcp.stream`/`udp.stream` or Follow Stream. Record the index **alongside filename and capture point**. Check first/last packets and timestamps.

**Step 6 — Analyze transport/TLS.** Inspect TCP SYN/SYN-ACK/ACK, retransmissions, RST/FIN, sequence/timing, TLS handshake, and bidirectional traffic; for UDP/QUIC, check datagram/path/connection metrics.

**Step 7 — Narrow the application layer.** For plaintext HTTP/1.1, filter request URI/status; for decoded HTTP/2, add stream ID; for gRPC, inspect method/trailers/status. For encrypted HTTPS, pivot to authorized telemetry/logs.

**Step 8 — Reopen broader context.** Clear the stream filter to look for DNS, ICMP PTB, ARP/NDP if relevant, upstream connections, and NAT paths. If the file lacks coverage, plan a follow-up capture capable of falsifying hypotheses.

**Step 9 — Report.** Include the verbatim filter expression, packet/frame numbers, timestamps, directions, TCP/UDP stream index within that specific file, evidence-backed hypotheses, and unproven gaps; do not alter configuration arbitrarily before pinpointing the fault.

## 21. Wireshark Analysis Handoff Template

~~~text
Incident and impact scope: ...
URL/operation, source client, app/browser/SDK: ...
Date/time/timezone, reproduction window, clock alignment: ...
Capture filename/ID/hash (if policy requires): ...
Capture point, interface, link type, namespace: ...
Pre/post NAT, inner/outer VPN/overlay, forward proxy?: ...
Captured/displayed packets, snaplen, capture drops: ...
Real IP/port/protocol and related DNS A/AAAA: ...
Statistics → Conversations/Endpoints candidate list: ...
Verbatim initial DISPLAY FILTER (bidirectional): ...
Chosen 5-tuple and TCP/UDP stream index within file: ...
First/last frame numbers, start/end timestamps: ...
Key frames: SYN, SYN-ACK, ACK, RST, FIN, retransmit: ...
TLS/HTTP/gRPC/QUIC status (or reason not decoded): ...
HTTP/2 stream ID or app request ID if available: ...
Were out-of-stream DNS/ICMP packets checked?: ...
How were NAT/proxy upstream conversations correlated?: ...
Independent logs/counters/second capture cross-check: ...
Positive evidence and unproven items: ...
Competing hypotheses, safe follow-up tests: ...
Owner, action/rollback if changes needed: ...
~~~

**Security:** Pcap/pcapng files and Follow Stream outputs may contain user data, internal IPs, DNS names, HTTP headers, tokens, cookies, and sensitive payloads. A display filter **does not remove data from the original file**. Do not post full pcaps into broad-access chats/tickets just because the display was filtered. Restrict scope, access permissions, and retention; redact identifiers in reports and use only authorized decryption telemetry.

## 22. Self-Check Questions

**Q1.** Does `ip.addr == 192.0.2.10 && tcp.port == 443` uniquely identify a single TCP connection?

**Answer:** No. It can match multiple remote IPs and multiple client source ports. You need a bidirectional 5-tuple, time window, or file-specific `tcp.stream`.

**Q2.** Why does `ip.src == 192.0.2.10 && tcp.dstport == 443` miss the SYN-ACK?

**Answer:** It filters only client→server; SYN-ACK has the server IP as source and TCP source port 443. A bidirectional filter is required.

**Q3.** Is `tcp.stream == 3` transmitted inside the TCP header?

**Answer:** No. Wireshark assigns it locally while parsing the file. Never use it as a capture filter or global system ID.

**Q4.** Both client and proxy files contain `tcp.stream == 3`. Do they necessarily represent the same TCP connection?

**Answer:** No. Each file is indexed independently. Compare 5-tuples, timestamps, NAT/proxy mappings, and logs/trace IDs.

**Q5.** How does `Statistics → Endpoints` differ from `Statistics → Conversations`?

**Answer:** Endpoints lists participating addresses/endpoints and traffic per endpoint; Conversations groups exchanges between endpoint pairs by protocol so you can pick a specific exchange.

**Q6.** When `tcp.stream == 3` carries both gRPC streams A and B, how do you isolate failing stream A?

**Answer:** If HTTP/2 is decoded, filter further by `http2.streamid` within that TCP connection plus metadata/request ID. If TLS is encrypted, use authorized logs/tracing.

**Q7.** Can HTTP/2 stream ID 1 appear on two different TCP connections?

**Answer:** Yes. Stream ID is only meaningful inside one HTTP/2 connection. Pair the TCP conversation with the HTTP/2 stream ID.

**Q8.** Does `udp.stream == 2` always correspond to one DNS request?

**Answer:** No. A UDP flow can carry many DNS transactions. Check DNS ID, query name, resolver, time, and response.

**Q9.** Why might QUIC no longer remain within a single fixed UDP 5-tuple?

**Answer:** QUIC supports mechanisms like NAT rebinding and connection migration, changing source IP/port or path; inspect connection IDs and endpoint telemetry per protocol behavior.

**Q10.** Filtering `tcp.stream == 3` shows no DNS. Can we conclude DNS did not happen?

**Answer:** No. DNS belongs to a different conversation/protocol, or may have run before capture, via local resolver/DoH, or been dropped by a capture filter.

**Q11.** In HTTPS, `http.response.code == 502` matches nothing even though the client reports 502. Why?

**Answer:** HTTP status codes are inside TLS encryption and cannot be decoded by Wireshark. Check logs at TLS termination or authorized telemetry.

**Q12.** Does a TCP RST inside a stream prove the server application intentionally tore down the connection?

**Answer:** No. RST can originate from a proxy, firewall, or client/server stack. Inspect packet source/direction and logs/captures at both ends.

**Q13.** Is `tcp.analysis.retransmission` an on-wire TCP flag?

**Answer:** No. It is a Wireshark heuristic based on sequence/ACK/timing and captured packets, and can be skewed if packets are missing from the capture.

**Q14.** Why shouldn't you use `tcp.stream == N` to find ICMP Fragmentation Needed?

**Answer:** ICMP is a separate protocol/packet outside the TCP stream. Clear the stream filter and inspect ICMP at the appropriate capture point; the ICMP packets must have been captured.

**Q15.** Client capture shows only the VIP and no backend IP. Does this prove the backend never received the request?

**Answer:** No. A reverse proxy/LB may open a separate upstream connection. Check proxy/backend logs or capture on the upstream leg.

**Q16.** A filter on pod IP matches nothing on the node NIC, yet pod traffic works. What is the likely reason?

**Answer:** Overlay/VPN encapsulation, network namespace separation, pre/post NAT, or encryption; capture at the proper inner/outer point and filter node/VTEP IPs/ports.

**Q17.** Is `frame.time_relative` measured from the start of the currently displayed stream or from the start of the capture?

**Answer:** Typically from the start of the capture file. Verify the time reference and do not misinterpret intervals across displayed-only frames.

**Q18.** When a display filter returns 0 packets, what possibilities should be checked before concluding there is no traffic?

**Answer:** Wrong filter/field, different actual IP/port, wrong capture point, undecoded encrypted traffic, excluded by capture filter, packet loss/truncation, or capture window missed the event.

**Q19.** Should you share an entire pcap file simply because you filtered the display down to one conversation?

**Answer:** Not by default. A display filter does not strip other data from the underlying file. Share according to access/retention policy and export a safe subset if approved.

**Q20.** `tcp.stream == 3` has 400 packets and `tcp.stream == 4` has 15 packets. Which should you inspect?

**Answer:** Whichever matches the **failing request/endpoint/port/time window**, not the one with more packets. A failing connection may contain only a few SYNs or RSTs.

**Q21.** A client request is retried by a proxy across two backends. Can a single client `tcp.stream` reveal both attempts?

**Answer:** No. Upstream attempts may be separate TCP conversations. Inspect proxy logs and backend correlation.

**Q22.** Seeing SYN and SYN-ACK in the same Wireshark stream proves TLS/HTTP succeeded, right?

**Answer:** No. It only supports the TCP setup phase at the capture point; TLS handshake, certificate/auth, HTTP/gRPC status, and backend logic remain to be verified.

## 23. Comprehensive Practical Exercise

In an **isolated lab or on an authorized, sanitized capture**, prepare a dataset containing: a client DNS query, two parallel TCP connections to an HTTPS frontend, one UDP/QUIC 443 attempt, one ICMP PTB, and (if available) a proxy→backend leg. Simulated packet/timestamp tables may be used if no real pcap is available.

**Task 1 — Find the right conversation:** Clear the display filter, open `Statistics → Endpoints`/`Conversations`, and locate at least two TCP conversations sharing destination port 443 but using different source ports. Write a **bidirectional 5-tuple filter** for each conversation, note its stream index in the file, and correlate against the failing request's time window.

**Task 2 — Diagnose handshake and data transfer:** Filter `tcp.stream == N`, then isolate SYN/SYN-ACK, RST, and retransmissions. Return to the full stream to explain sequence/timing and distinguish primary facts from heuristics.

**Task 3 — Expand outside the stream:** Clear the stream filter and search for DNS query/response and ICMP PTB if present; explain why neither appears inside the TCP stream and when capture coverage is insufficient to conclude.

**Task 4 — Separate the application layer:** If HTTP/2/gRPC can be lawfully decoded, isolate an HTTP/2 stream ID inside the TCP connection; otherwise, document the TLS limitation and request ID/logs at the termination point.

**Task 5 — Compare network legs:** If proxy/backend exists, link the two TCP conversations via mappings and logs; if QUIC is present, explain why a single UDP 5-tuple may not represent the entire logical connection.

**Deliverable:** A table listing **capture point, file ID, 5-tuple, verbatim display filter, tcp/udp stream index, frame numbers, timestamps, evidence-backed findings, and observation limits**. For each suspicion, include one competing hypothesis and one measurement that could falsify it. Passing work clearly distinguishes **captured packets**, **displayed packets**, **selected conversation**, **relevant application request/stream**, and **unobserved data** before recommending any network or service changes.
