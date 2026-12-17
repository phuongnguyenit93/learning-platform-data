# Following TCP Streams and Correlating Requests with Responses

A user reports: "The API occasionally hangs, yet Wireshark still shows the server ACKing." Opening a pcap file, an engineer finds hundreds of packets between the client and TCP/443, multiple connections to the same IP address, several retransmissions, and multiple applications sharing the network path. By looking only at **ACKs**, counting packets, or picking a random **HTTP 200** line, it is very easy to misidentify which request was processed, which response belongs to which request, or why the client had to wait.

This lesson belongs to the **Wireshark Analysis** chapter in the **NETWORK_TROUBLESHOOTING** module: practicing a diagnostic workflow driven by symptoms and scope, combining DNS, IP, routing, TCP, TLS, HTTP, packet captures, and logs to isolate root causes **with evidence rather than configuration guesswork**. The content focuses on one core skill: **selecting the right TCP connection, following the bidirectional byte stream, and correlating requests with responses at the right protocol layer**.

> **Practice scope:** Addresses `192.0.2.10`, `198.51.100.20`, and `203.0.113.10` belong to documentation-reserved TEST-NET ranges, not live Internet endpoints to probe. Payloads, sequence numbers, and timestamps below are all hypothetical, not real traces. Only capture packets, inspect logs, or use TLS key logs in authorized environments. Pcaps may contain IPs, tokens, cookies, PII, and business data; store, anonymize, and share per policy.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **packet**, **TCP segment**, **TCP byte stream**, **TCP connection**, and **HTTP request/response**, understanding there is no 1:1 mapping among them.
2. Properly use the **5-tuple**, timestamps, SYN/FIN/RST, and **Statistics → Conversations** to select the target connection rather than confusing sockets sharing a server/port.
3. Use **Follow → TCP Stream** and `tcp.stream` to isolate a connection, inspect both directions, review TCP reassembly, and identify application data.
4. Read **Sequence Number, Acknowledgment Number, TCP payload length, and flags**, and calculate acknowledged bytes to track packets in outbound and inbound directions.
5. Correlate **HTTP/1.1 requests ↔ responses** within one TCP connection when payloads are observable; distinguish large bodies, chunked encoding, keep-alive, and pipelining.
6. Avoid applying sequential response-matching to **HTTP/2 multiplexing**; use **HTTP/2 stream ID** and request ID/gRPC status when protocol decoding is authorized.
7. Explain why TLS encryption blocks HTTP inspection, why a TCP ACK is not a business acknowledgment, and why QUIC/HTTP/3 is not a TCP stream.
8. Interpret retransmissions, out-of-order segments, duplicate ACKs, SACK, receive window, zero window, and FIN/RST, distinguishing network symptoms from capture limits.
9. Correlate multiple captures across NAT, proxies, or load balancers using tuples, SEQ/ACK, timestamps, request IDs, and per-hop logs.
10. Build a request–response timeline with clear evidence boundaries, separating client send delay, network RTT, server think time, proxy wait, and payload transfer duration.

## 2. Layered Model: A "Stream" Is Not a "Request"

| Concept | Unit and Identifier | What It **Does Not Prove on Its Own** |
| --- | --- | --- |
| Ethernet/IP packet | One packet captured on an interface/time | Does not indicate which application transaction it belongs to |
| TCP segment | TCP header + 0 or more data bytes | One segment does not equal one HTTP request |
| TCP connection | Two IP:port endpoints + TCP protocol with lifecycle/state | One connection can carry many requests or streams |
| TCP byte stream | Ordered sequence of bytes per direction | Has no inherent application message boundaries |
| TLS session/record | Byte stream protected by TLS (possibly many TLS records) | Cannot read HTTP solely from TCP stream without decryption |
| HTTP/1.1 request/response | Message with start line, headers, framing/body | One message may span multiple TCP segments |
| HTTP/2 stream | `stream ID` inside one HTTP/2 connection | A TCP segment may contain frames from multiple streams |
| gRPC RPC | Method + messages + status/trailers over HTTP/2 | HTTP status 200 does not guarantee RPC success |
| Request ID/trace span | Logical identifier across proxy hops | Not a TCP stream ID; may be rewritten or sampled |

### 2.1. Example of One TCP Connection Carrying Three Requests

```mermaid
flowchart LR
    A["TCP connection<br/>C:51520 ↔ S:8080"] --> B["TCP byte stream"]
    B --> R1["HTTP request #1 → response #1"]
    B --> R2["HTTP request #2 → response #2"]
    B --> R3["HTTP request #3 → response #3"]
```

With HTTP/1.1 keep-alive, three requests can sequentially reuse **the same socket**. With HTTP/2, multiple concurrent streams share the socket, and frames do not have to appear in strict sequential request/response order on the wire. The same host/port can also have **multiple separate TCP connections**, each with its own client source port and TCP sequence space.

### 2.2. Distinguishing Three Types of "ACK"

- **TCP ACK:** confirms receipt of **TCP bytes** up to a position in the stream; does not prove the server parsed HTTP, queried a database, sent a response, or committed durable storage.
- **HTTP status:** an HTTP component emitted response headers/status, which could come from a cache, WAF, proxy, or application; it does not guarantee the final backend processed it.
- **Application/business acknowledgment:** the business logic confirms state per its own contract, such as a DB transaction commit; this cannot be inferred from a TCP ACK or HTTP 200 if the API contract differs.

**Core message:** "The server ACKed the request bytes" and "the server returned the corresponding HTTP response" are **two distinct events** that may be separated by seconds or never occur before timeout.

## 3. The 5-Tuple Defines the Exchange and Directions

Suppose client `C = 192.0.2.10:51520` calls server `S = 198.51.100.20:8080` using HTTP/1.1 over TCP:

```text
Original direction (client -> server):
  (192.0.2.10, 51520, 198.51.100.20, 8080, TCP)

Reply direction (server -> client):
  (198.51.100.20, 8080, 192.0.2.10, 51520, TCP)
```

| Field | Client → Server | Server → Client |
| --- | --- | --- |
| IPv4 source | `192.0.2.10` | `198.51.100.20` |
| TCP source port | `51520` | `8080` |
| IPv4 destination | `198.51.100.20` | `192.0.2.10` |
| TCP destination port | `8080` | `51520` |
| TCP protocol | 6 | 6 |
| Sequence space | Client→Server | Server→Client, **independent** |

TCP is **full-duplex**: each direction maintains its own sequence numbers. Client ACKs confirm server→client bytes; server ACKs confirm client→server bytes. Addresses/ports swap between the two directions, yet a response does not necessarily leave immediately after a request segment is seen.

### 3.1. Same Service IP/Port Can Have Multiple Connections

```text
192.0.2.10:51520 -> 198.51.100.20:8080  TCP connection A
192.0.2.10:51532 -> 198.51.100.20:8080  TCP connection B
192.0.2.10:51601 -> 198.51.100.20:8080  TCP connection C
```

Filtering `ip.addr == 198.51.100.20 && tcp.port == 8080` displays **all three**, so you cannot use it to map a response on connection B to a request on connection A. You need the client port, `tcp.stream`, and timestamp/socket lifecycle.

### 3.2. Stream Index Is Not a Global Identifier

Wireshark assigns each TCP connection an index such as `tcp.stream == 7` **within the specific open capture/decoding context**. This index is absent from the wire packet and can change when opening a different capture file, merging files, changing decode preferences, or capturing at another hop. **Never assume stream index 7 in a client pcap matches stream 7 in a server pcap.** Compare 5-tuples, TCP SYNs, SEQ/ACK, timestamps, and NAT translations; across a terminating TCP proxy, correlate via request IDs/logs.

## 4. Verify Capture Completeness Before Analyzing

A useful pcap requires knowing **where, when, and whether both directions were captured**. Collect minimal metadata:

```text
Capture point / interface / namespace / SPAN:
Capture window start/end and timezone:
IPv4/IPv6, encapsulation (VLAN/VPN/tunnel):
Source and destination IP:port, protocol:
Filter used at capture time:
Packet/snaplen capture limits, dropped count:
NIC offload (TSO/GSO/GRO/LRO/checksum):
Clock synchronization and offset:
Proxy/NAT/LB layers on this path:
TLS encryption/decryption permission and scope:
```

If a capture starts **mid-connection**, Wireshark may miss the SYN/TCP window scaling setup, TLS handshake, or HTTP headers. In that case, `tcp.analysis.lost_segment` or missing requests in Follow TCP Stream **may result from an incomplete vantage**, rather than actual network packet loss.

If only client→server traffic appears with no ACKs or responses, **you cannot assert** the server failed to respond. The capture filter might have captured only outbound packets, SPAN might lack ingress, routing might be asymmetric, or NAT/proxy might use a different interface.

### 4.1. Capturing Packets on Linux with Minimal Scope

```bash
# On an authorized interface and endpoint; example IPs must be replaced
sudo tcpdump -i eth0 -nn -s 0 -w http-tcp.pcap \
  'host 198.51.100.20 and tcp port 8080'

# For HTTPS over TCP/443, captures only encrypted records on the wire
sudo tcpdump -i eth0 -nn -s 0 -w https-tcp.pcap \
  'host 198.51.100.20 and tcp port 443'

# Inspect TCP flags via CLI without writing a pcap
sudo tcpdump -i eth0 -nn -vv \
  'host 198.51.100.20 and tcp port 8080'
```

Replace `eth0` with the actual interface; on hosts with multiple paths/namespaces, `-i any` is another option, though it changes the link-layer header format and may show duplicate/merged traffic. `-s 0` preserves payloads, which can expose sensitive data if plaintext; use only when needed and authorized. Never disable TLS or switch production traffic to plaintext HTTP just to ease packet capture.

### 4.2. Capture Filter vs. Display Filter

| Type | When Applied? | Illustrative Syntax | Effect |
| --- | --- | --- | --- |
| **BPF capture filter** | Before/during capture, in tcpdump or Wireshark Capture Options | `host 198.51.100.20 and tcp port 8080` | Non-matching packets **are never written** and cannot be recovered later |
| **Wireshark display filter** | After capture exists or during live viewing | `ip.addr == 198.51.100.20 && tcp.port == 8080` | Only hides/shows packets; capture data is untouched |
| **Conversation filter** | Selects a flow from packet/conversations | `tcp.stream == 7` | Isolates one connection within the open file |
| **HTTP protocol filter** | After dissector/reassembly and if payload is decodable | `http.request || http.response` | Displays only packets containing recognized HTTP fields |

Do not pass display expressions like `tcp.stream == 7` to tcpdump as BPF; tcpdump does not understand Wireshark's internal dissector fields. And if a capture was restricted to `tcp dst port 8080`, it can **drop the entire server→client direction** because replies have **source port 8080**. Capture both directions with `tcp port 8080` when correlating requests and responses.

## 5. Preparing a Repeatable, Low-Noise Measurement

In an authorized lab or test endpoint:

1. Use **one client, one URL, one TCP endpoint**, avoiding load tests and concurrent requests initially.
2. Record the DNS answer, actual peer IP (which may be a CDN/proxy), local source IP/port, and timestamp.
3. Start packet capture before issuing the request so the **TCP three-way handshake** is recorded.
4. Execute one or two small **read-only** GETs, noting response headers/status, total duration, and request ID if provided.
5. Stop capture after response/FIN/RST; verify dropped packets and synchronize timestamps with logs.
6. Open the pcap, isolate the right TCP connection, Follow TCP Stream, and build a timeline.
7. If using encrypted HTTPS/TLS, accept payload opacity and use authorized client/edge/backend request logs to correlate messages.

### 5.1. curl Command to Capture Peer and Timing

```bash
# Hostname is illustrative only; replace with an authorized test service
curl -sS -D - -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} code=%{http_code} ver=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

`curl`'s `time_*` values are **cumulative milestones from transfer start**, so do not add them together. With connection reuse, proxies, redirects, or HTTP/2 multiplexing, record the peer/connection used for that specific invocation. `http_code=000` typically means no HTTP status was received yet, not HTTP 500; inspect the exit code and stderr. `-I` sends HEAD, which may differ from GET in routing, caching, or policy.

If users report intermittent errors, capture a window containing **both successful and failing runs** under matching conditions for comparison. Never conclude everything is always healthy from a single clean pcap.

## 6. Wireshark GUI Workflow from Pcap to TCP Stream

### 6.1. Step-by-Step Procedure

1. **File → Open** the authorized pcap/pcapng. Check metadata for capture time, interface, and packet count.
2. Open **Statistics → Conversations → TCP** to locate endpoints and byte/packet counts; sort by port, address, duration, or bytes.
3. Select a packet of a suspect connection in **Packet List**. Verify source/destination IP:port, TCP flags, timestamp, and protocol.
4. In **Packet Details**, expand **Transmission Control Protocol**, locate **Stream index**, and check SEQ/ACK/TCP Len fields.
5. Right-click the packet → **Follow → TCP Stream** (or **Analyze → Follow → TCP Stream** depending on version).
6. Wireshark opens the **Follow TCP Stream** dialog and typically filters the main view to `tcp.stream == N`. The Follow dialog shows **bidirectional** data, usually color-coded by direction.
7. In Follow, choose a format like **ASCII/UTF-8/Raw/Hex Dump** appropriate to the data, and toggle **Both directions / client→server / server→client** as needed.
8. Return to Packet List under filter `tcp.stream == N`, note **SYN, request fragments, ACK, response fragments, FIN/RST**, and cross-check the HTTP dissector.
9. Record frame numbers, timestamps, SEQ/ACK, and HTTP request/response fields before drawing conclusions.

**Menu names and colors vary across Wireshark versions.** The Follow window is a presentation of the reassembled byte stream, **not an application-generated log**; if segments are missing from the stream, reassembly may be incomplete or contain gaps.

### 6.2. Four Core Interface Views

| Wireshark View | Contents | When to Use |
| --- | --- | --- |
| **Packet List** | Each frame, Time, Source, Destination, Protocol, Length, Info | Locate SYN, flags, ordering, and anomalous packets |
| **Packet Details** | Protocol tree, TCP seq/ack/len/options, HTTP fields, generated fields | Verify specific protocol events |
| **Packet Bytes** | Actual bytes saved in the captured packet | Inspect headers/bodies/fragments when authorized and readable |
| **Follow TCP Stream** | Ordered byte stream, typically separated by direction | Read reassembled application messages when plaintext |

Do not confuse **Follow TCP Stream showing reassembled data** with chronological packet delivery. For a long HTTP request/response, Follow stitches payloads into a continuous block even if they arrived across many TCP segments with retransmissions. To find delays or loss, return to **Packet List + SEQ/ACK/timestamps**.

### 6.3. Quickly Finding a Connection via Context Menu

Some Wireshark builds offer **Conversation Filter → TCP** on packet right-click, creating an endpoint/port filter expression for the conversation. Still, `tcp.stream` is usually the clearest way to isolate one dissector-indexed connection. If the capture shows **port reuse** after connection teardown, verify SYN/FIN/RST and timestamps to avoid merging a new conversation with an old one; Wireshark's stream splitting can be affected if handshakes are missing.

## 7. Essential Display Filters to Know

```text
# All TCP connections to service port 8080
tcp.port == 8080

# Specific TCP connection within the currently open file
tcp.stream == 7

# Single direction of the same stream (example IP)
tcp.stream == 7 && ip.src == 192.0.2.10
tcp.stream == 7 && ip.src == 198.51.100.20

# Three-way handshake
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.ack == 1

# TCP payload or close/reset
tcp.len > 0
tcp.flags.fin == 1
tcp.flags.reset == 1

# HTTP/1.x if dissector recognizes plaintext or decrypted payload
http.request
http.response
http.request.method == "GET"
http.response.code == 200

# TCP retransmission, duplicate ACK, and out-of-order heuristics
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
```

The lines above **are individual filters**—do not paste the entire block at once. In most sessions, `tcp.flags.ack == 1` matches nearly all established data packets and is too broad. Combine with `tcp.stream`, direction, `tcp.len`, and time ranges.

### 7.1. Proper Filter Logic When Combining Criteria

```text
# Packets in stream 7 with recognized HTTP request/response
tcp.stream == 7 && (http.request || http.response)

# Server data packets in stream 7
tcp.stream == 7 && ip.src == 198.51.100.20 && tcp.len > 0

# SYN, FIN, RST in stream 7 only
tcp.stream == 7 && (tcp.flags.syn == 1 || tcp.flags.fin == 1 || tcp.flags.reset == 1)

# Retransmission or out-of-order in stream 7
tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.out_of_order)
```

If TLS traffic remains encrypted, `http.request` and `http.response` **will match zero packets** even though the application is truly speaking HTTPS. When a protocol runs on a non-standard port and isn't auto-dissected, check **Analyze → Decode As** **strictly for inspection**—it cannot turn encrypted bytes into plaintext HTTP.

## 8. Reading the TCP Handshake and Lifecycle Boundaries

A typical TCP connection:

```mermaid
sequenceDiagram
    participant C as Client C:51520
    participant S as Server S:8080
    C->>S: SYN seq=x (SYN consumes one sequence number)
    S-->>C: SYN-ACK seq=y, ack=x+1
    C->>S: ACK seq=x+1, ack=y+1
    C->>S: HTTP request bytes
    S-->>C: TCP ACK for received bytes
    Note over S: Application parses request / computes response
    S-->>C: HTTP response bytes
    C->>S: TCP ACK for received response bytes
```

TCP SYN and FIN each consume **one sequence number**; ACK-only packets consume zero sequence numbers. RST does not consume sequence space like a data byte. When Wireshark enables **relative sequence numbers**, SYN usually shows Seq=0, SYN-ACK shows ACK=1, and the first data byte shows Seq=1, which is a relative display offset rather than an actual ISN of 0 on the wire.

### 8.1. Columns Worth Adding to Build a Timeline

Right-click a field in Packet Details and choose **Apply as Column** for relevant fields, depending on version:

| Field | Reason |
| --- | --- |
| `frame.number` | Reference packets accurately in reports |
| `frame.time_epoch` or Time relative | Correlate timestamps and calculate wait intervals |
| `ip.src` / `ip.dst` | Confirm direction, especially across NAT |
| `tcp.srcport` / `tcp.dstport` | Distinguish parallel client sockets |
| `tcp.stream` | Isolate one connection |
| `tcp.seq` / `tcp.ack` | Track byte offsets in both directions |
| `tcp.len` | Separate ACK-only from data segments |
| TCP flags | SYN, ACK, PSH, FIN, RST |
| `http.request.method` / `http.response.code` | Correlate HTTP messages when decrypted |

Displayed fields can be generated by Wireshark and may be absent if the capture lacks protocol context. Explicitly state whether **relative or absolute SEQ** is reported, and never mix arithmetic across the two.

### 8.2. PSH Is Not an End-of-Message Delimiter

TCP **PSH** signals pushing buffered data upward to the receiving application, **not an HTTP end-of-message delimiter**. One HTTP request may span multiple PSH/data segments, multiple requests may share one segment, and TLS records do not align with TCP message boundaries either. Do not pair requests and responses by assuming "PSH means end of request."

## 9. Calculating Sequence, Acknowledgment, and TCP Payload Length

Suppose we use **illustrative absolute sequence numbers** on an established connection:

```text
Client -> Server:
  SEQ=1001, TCP Len=80    [HTTP request header fragment 1]
  SEQ=1081, TCP Len=40    [HTTP request header fragment 2]

Server -> Client:
  ACK=1121, TCP Len=0    [pure TCP ACK]
```

Because `1001 + 80 + 40 = 1121`, ACK=1121 means the server has **contiguously received client bytes 1001 through 1120** at the TCP layer. It does **not** mean the HTTP parser finished processing, the method is valid, or the server emitted an HTTP response.

### 9.1. Per-Direction Formulas

For a data segment without SYN/FIN:

\[
\text{Next expected SEQ} = \text{SEG.SEQ} + \text{TCP payload length}
\]

If SYN or FIN is set:

\[
\text{Sequence space consumed} = \text{TCP payload length} + I_{\mathrm{SYN}} + I_{\mathrm{FIN}}
\]

where \(I_{\mathrm{SYN}}\) or \(I_{\mathrm{FIN}}\) equals 1 when the respective flag is present. **One side's ACK number** points to the **next byte it expects from the peer**, not a packet count. Because ACKs are cumulative, a single ACK can confirm multiple segments.

### 9.2. Example with a Missing Segment

```text
Client -> Server:
  SEQ=1001 Len=100  (bytes 1001..1100) arrived
  SEQ=1101 Len=100  (bytes 1101..1200) lost
  SEQ=1201 Len=100  (bytes 1201..1300) arrived out of order

Server -> Client:
  ACK=1101 (still waiting for byte 1101)
  ACK=1101 + SACK block for 1201..1301 (if negotiated)

Client retransmits:
  SEQ=1101 Len=100

Server -> Client:
  ACK=1301 (all contiguous bytes now received)
```

SACK block boundaries here use half-open byte-range notation: `1201..1301` indicates data starting at 1201 and **ending before 1301**; do not confuse it with byte length. **You cannot prove wire packet loss merely because Wireshark shows a retransmission**: it could stem from ACK loss, packet reordering, or an incomplete capture.

## 10. TCP Reassembly: One HTTP Message Can Span Multiple Segments

TCP carries a **byte stream**; HTTP message boundaries are defined by the application protocol. In HTTP/1.1:

```text
GET /v1/items/42 HTTP/1.1\r\n
Host: api.demo.example\r\n
X-Request-ID: lab-42\r\n
\r\n
```

These bytes might be split as:

| TCP Segment | TCP Seq (Example) | TCP Len | Visible Content |
| --- | ---: | ---: | --- |
| 1 | 1001 | 23 | Start of request line and partial headers |
| 2 | 1024 | 28 | Next portion of headers |
| 3 | 1052 | 32 | Remaining headers + CRLFCRLF |

**These numbers merely illustrate segmentation**, not exact byte counts of the snippet above. Depending on MSS, Nagle, TLS records, `write()` calls, and OS offloading, segment splits vary widely. Wireshark's HTTP dissector often renders the complete message only on the final reassembled segment, marking earlier packets as TCP segments of a reassembled PDU.

### 10.1. Three Observation Levels

1. **Packet List:** inspect individual TCP segments, flags, payload lengths, retransmissions, ACKs, and timestamps.
2. **Follow TCP Stream:** read the reassembled byte stream per direction, useful for locating HTTP start lines/headers when plaintext.
3. **HTTP protocol details:** inspect dissector-extracted `http.request`, `http.response`, URI, status, Content-Length/Transfer-Encoding, and generated message links.

Never assume a packet lacking an "HTTP" protocol label contains no HTTP bytes. It might simply hold an early **fragment** of the message, or remain undecoded because of a non-standard port, custom protocol, or TLS encryption.

### 10.2. TCP Reassembly Depends on Preferences

Under **Edit → Preferences → Protocols → TCP**, there is an option controlling whether subdissectors may reassemble TCP streams (exact label varies by version). Some dissectors like HTTP also have their own reassembly preference. Toggling these options changes how Wireshark labels frames/segments; **that changes Wireshark's analysis view, not the packets on the wire**.

Reassembly leaves gaps if segments were lost or snaplen truncated payloads. Never use Follow TCP Stream to claim data reached the application if the pcap was taken on a SPAN prior to the server host firewall; corroborate with receive-side logs/evidence.

## 11. Correlating HTTP/1.1 Requests with Responses When Readable

**Scope:** Plaintext HTTP/1.0/HTTP/1.1 or validly decrypted HTTP/1.x recognized by the protocol dissector. You cannot deduce URLs or statuses of undecrypted HTTPS.

### 11.1. Minimal Request–Response Pair

```text
Client -> Server:
GET /v1/items/42 HTTP/1.1
Host: api.demo.example
X-Request-ID: lab-42

Server -> Client:
HTTP/1.1 200 OK
Content-Length: 15
Content-Type: text/plain

Item #42: ready
```

Here, the **HTTP status line and headers** reside in the server→client byte stream, while the request line resides in the client→server stream. When they appear on a non-pipelined HTTP/1.1 connection, you can pair the current request with the final response via ordering and framing. However, if the capture began mid-stream or a proxy generated a local reply, additional logs/timestamps/context are needed to attribute the true request.

### 11.2. Evidence-Backed Correlation Procedure

1. Filter the right `tcp.stream == N` and find the **HTTP request start line** or `http.request` in the client→server direction.
2. Record the method, redacted URI, Host, request ID, frame number, and timestamp when request headers/body **completed** per HTTP framing.
3. Locate the **HTTP response** on the same TCP connection, recording status, framing, final response, and when the response started/completed.
4. When multiple requests exist, track **message boundaries**: header terminator `CRLFCRLF`, `Content-Length`, or `Transfer-Encoding: chunked`/body framing rules.
5. If Wireshark displays generated link fields like **response in frame / request in frame**, use them to cross-check flow and message ordering; do not treat them as absolute truth when the capture drops segments.
6. Correlate client/access logs via request ID, timestamps, and HTTP status; across multiple proxies, attribute origin vs. upstream explicitly.
7. Build a **per-request timeline**, noting whether TLS encryption, HTTP/2 multiplexing, or retries obscure wire-level correlation.

### 11.3. Useful Wireshark HTTP/1.x Generated Fields

```text
# Usable once the HTTP dissector has recognized the protocol
http.request
http.response
http.request.method
http.request.uri
http.response.code
http.request_in
http.response_in
http.time
```

Typical meanings: an **HTTP response** may show "Request in frame" (`http.request_in`), and a request may show "Response in frame" (`http.response_in`). `http.time` estimates request-to-response elapsed time as computed by the dissector. **These are generated analysis fields, not transmitted on the network**; availability and semantics depend on version, reassembly, and capture completeness. Verify in Packet Details before citing them as SLA measurements.

### 11.4. HTTP 100 Continue Differs from Final Response

A request may receive an **interim 100 Continue** before a final **200/400/500**. Other 1xx responses like 103 Early Hints may also appear. Do not treat HTTP 100 as request completion; pair the request with the **final response** and record interim messages separately. With `Expect: 100-continue`, the client waits for the signal before sending the body, altering the usual timeline.

### 11.5. Body Framing and Persistent Connections

HTTP/1.1 message boundaries depend on `Content-Length`, chunked transfer encoding, no-body cases (e.g., HEAD responses, 204, 304), or connection close per protocol rules. Under keep-alive, **do not treat FIN as the end of each HTTP response**, because the socket remains open for subsequent requests.

## 12. HTTP/1.1 Keep-Alive, Pipelining, and Response Ordering

A persistent HTTP/1.1 connection can carry request A, response A, then request B, response B **without opening a new TCP handshake**.

```mermaid
sequenceDiagram
    participant C as Client HTTP/1.1
    participant S as Server
    C->>S: GET /items/42 (req-A)
    S-->>C: HTTP/1.1 200 response A
    C->>S: GET /items/43 (req-B), same TCP connection
    S-->>C: HTTP/1.1 404 response B
```

In this example, the **stream index stays constant**, yet there are **two HTTP transactions** and two status codes. Finding one 404 packet and blaming the entire TCP connection is a scope error.

### 12.1. HTTP/1.1 Pipelining: Multiple Requests Before One Response

HTTP/1.1 supports **pipelining**: a client can send multiple requests sequentially without waiting for the preceding response. On a compliant pipelined connection, the server must return **final responses in request order** (unlike arbitrary multiplexing in HTTP/2). Pipelining is rare in modern clients, yet you must still distinguish it from HTTP/2.

```text
C -> S: GET /a HTTP/1.1
C -> S: GET /b HTTP/1.1
S -> C: HTTP/1.1 200   (response for /a)
S -> C: HTTP/1.1 404   (response for /b)
```

Do not pair by "the response closest in time to a request packet" when both requests were sent upfront. Instead, rely on **HTTP message framing, protocol ordering, generated links, and request IDs/logs**. Watch for 1xx interim responses so you match the true final status.

### 12.2. One TCP Segment Can Hold Two HTTP Messages

If an application writes a buffer containing the tail of response A and the start of response B, TCP may coalesce them into one segment. Conversely, one HTTP header can span three segments. Therefore, the `frame.number` of an HTTP message may point only to where the dissector finalized reassembly, not necessarily the first packet carrying bytes of that message.

### 12.3. Checking Three Types of Evidence When a Response Is Missing

When Follow TCP Stream shows request A without response A:

1. **TCP evidence:** did the server ACK the request bytes? Did the client retransmit? Were reply packets captured?
2. **HTTP evidence:** were full headers/body sent per framing? Did the server send 100 Continue, a final response, or close the connection before responding?
3. **Server/proxy evidence:** which component received the request? Was there a timeout/retry, cache hit, auth middleware block, upstream reset, or backend app log?

**Absence of an HTTP response in the pcap does not prove the server never processed the request**: the response might have used an uncaptured path, a proxy might have answered on another leg, TLS might be encrypted, or the capture ended early. Explicitly document what was unobserved.

## 13. HTTP/2: Correlate by Stream ID, Not Solely TCP Order

HTTP/2 uses **one TCP connection** to multiplex many streams. HEADERS/DATA frames from two streams can **interleave** on the wire; response B can finish before response A without violating rules like HTTP/1.1 pipelining.

```mermaid
sequenceDiagram
    participant C as Client HTTP/2
    participant S as Server HTTP/2
    C->>S: HEADERS stream=1 GET /slow
    C->>S: HEADERS stream=3 GET /fast
    S-->>C: HEADERS stream=3 :status=200
    S-->>C: DATA stream=3 END_STREAM
    S-->>C: HEADERS stream=1 :status=200
    S-->>C: DATA stream=1 END_STREAM
```

The HTTP/2 stream IDs here are **1 and 3**; client-initiated streams in HTTP/2 typically use odd IDs. A stream ID is an identifier **within one HTTP/2 connection**, not TCP `tcp.stream`, not a port, and not a distributed trace ID.

### 13.1. When HTTP/2 Payloads Can Be Dissected

Isolate one TCP connection and group frames with:

```text
# One HTTP/2 TCP connection when recognized by the dissector
tcp.stream == 7 && http2

# A specific HTTP/2 stream ID inside the chosen TCP connection
tcp.stream == 7 && http2.streamid == 3

# Find all HTTP/2 frames if protocol is recognized
http2
```

In **Packet Details**, inspect HTTP/2 frame type, stream identifier, HEADERS, DATA, **END_STREAM**, **RST_STREAM**, and HTTP/2 pseudo-headers/status where available. HTTP/2 also sends **WINDOW_UPDATE**, **SETTINGS**, **PING**, and **GOAWAY** for connection/stream control; do not mistake them for HTTP responses.

### 13.2. Do Not Use a SEQ Range to Identify a Single HTTP/2 Request

HTTP/2 frames from multiple streams are serialized into one TCP byte stream. A single TCP ACK can confirm **bytes containing HEADERS for stream 1, DATA for stream 3, and SETTINGS** simultaneously. Hence:

- TCP ACKs apply to the **connection's byte stream**; there is no "separate TCP ACK for HTTP/2 stream 3."
- Correlating requests and responses requires the **HTTP/2 stream ID** and headers/trailers, not SEQ numbers or response arrival order.
- One TCP packet can carry multiple HTTP/2 frames, and one frame can split across segments.
- An HTTP/2 stream ID in a different connection belongs to a **different namespace**; always pair it with the TCP connection identity.

If HTTPS HTTP/2 remains encrypted, Wireshark sees only TLS records / TCP byte streams **unless authorized decryption is configured**. Do not guess which encrypted frame belongs to request A or B based on port 443.

### 13.3. gRPC Over HTTP/2: HTTP 200 Is Not Enough

A gRPC RPC usually maps to one HTTP/2 stream with a path like `/catalog.Items/Get`, message frames, and **trailers containing `grpc-status`**. An RPC can return HTTP `:status: 200` yet fail with `grpc-status: 7` (**PERMISSION_DENIED**) or `grpc-status: 14` (**UNAVAILABLE**), or reset before trailers arrive. When HTTP/2 is readable, record **HTTP/2 stream ID, gRPC method, framed request/response messages, grpc-status/trailers, deadline, and request/trace ID**. Never call "gRPC succeeded" just from HTTP 200. Across a gRPC→HTTP/1.1 API gateway, correlate requests via gateway logs/traces rather than `tcp.stream` index.

## 14. Encrypted TLS: What Does Follow TCP Stream Show?

For typical `https://api.demo.example`:

```text
TCP SYN / SYN-ACK / ACK
TLS ClientHello / ServerHello ...
TLS Application Data (encrypted)
TLS Application Data (encrypted)
TCP FIN/RST when connection closes
```

In Wireshark, Follow TCP Stream displays binary/hex or unreadable TLS ciphertext. **Not seeing `GET /path` or `HTTP/1.1 200` does not mean the client failed to send a request.** HTTP is protected inside TLS; the TCP byte stream contains no readable HTTP plaintext without decryption material.

### 14.1. What Can Be Concluded from a TLS-Encrypted Pcap?

| Observable (Depending on TLS/Packet/Capture) | Cannot Safely Infer |
| --- | --- |
| TCP SYN/ACK, IP/port, packet sizes, RTT/ACK/retransmissions | HTTP method/URI, status, and body |
| Still-visible parts of TLS handshake messages | Inner HTTP request contents |
| TLS record sizes, direction, timing | That one TLS record equals one request/response |
| SNI in ClientHello when not hidden by ECH | Exact URL path or actual backend serving it |
| ALPN negotiation if observable at client/logs | Individual HTTP/2 streams without decryption |
| TCP FIN/RST and capture vantage | Business reason for closing the connection |

In TLS 1.3, portions of the handshake are encrypted; with ECH, internal service names cannot be read from the visible ClientHello as in non-ECH setups. Byte counts and directions suggest traffic patterns, yet **do not prove a specific HTTP response**.

### 14.2. Decrypt Only When Authorized

In an **authorized lab environment**, some applications can export a **TLS key log** (e.g., via `SSLKEYLOGFILE` where supported by the TLS library/browser) so Wireshark can decrypt corresponding sessions. This enables inspecting TLS/HTTP payloads. However:

- Ownership of key logs and pcaps must be clear; **session secrets are extremely sensitive**.
- Never enable key export on customer/production hosts without approval; never ask users to paste secrets into tickets/chats.
- Key logs only decrypt supported sessions whose full handshake/traffic was captured; they do not guarantee decrypting every connection or proxy leg.
- TLS 1.3 forward secrecy means **the server certificate's private key alone is normally insufficient** to decrypt session traffic.
- A proxy terminating TLS and initiating new upstream TLS creates a **different session**; decrypting the client leg does not decrypt upstream.

When decryption is not permitted, use **client HTTP logs, reverse proxy access logs, server application traces, and request IDs**, explicitly stating that request↔response correlation comes from **application/log evidence**, not direct wire payload inspection.

## 15. HTTP/3/QUIC Is Not a TCP Stream

HTTP/3 runs on **QUIC/UDP**, not TCP; therefore `tcp.stream`, Follow TCP Stream, and TCP retransmission filters **do not apply** to an HTTP/3 session running over QUIC. When a browser loads a page via QUIC/UDP/443:

- Verify the actual protocol used at client/edge rather than assuming from the `https` URL.
- Filter UDP/QUIC and inspect **QUIC connection IDs/packet metadata** where available; do not apply TCP SEQ/ACK since QUIC has no TCP header.
- QUIC frames and HTTP/3 streams are mostly encrypted; request↔response visibility requires **HTTP/3 endpoint logging/qlog or authorized decryption**.
- If the client falls back to HTTP/2 over TCP, that is a **separate connection**; never link a UDP exchange into a `tcp.stream` just because of a shared hostname.

### 15.1. Comparing Three Identifier Types

| Layer | Identifier | Scope |
| --- | --- | --- |
| TCP | `tcp.stream` (Wireshark index) | One capture / dissected conversation |
| HTTP/2 | `http2.streamid` | One HTTP/2 connection |
| QUIC | Connection ID and stream identifiers | QUIC connection / endpoint state; CID may rotate on migration |
| Application | Request ID / trace ID | Logical request across connections/hops, per propagation policy |

Never search for HTTP/3 requests via `tcp.stream == N`; during triage, record whether the client actually spoke **HTTP/1.1**, **HTTP/2**, or **HTTP/3** to pick the right tool.

## 16. NAT, Load Balancer, and Proxy: One Request Can Traverse Multiple Connections

Across a **pure L3/L4 NAT**, source/destination IP:port change while the logical TCP connection continues; in many cases, **TCP sequence/ACK numbers and matching payload lengths** on both sides can correlate the same packets.

```text
Before SNAT (LAN):
  192.0.2.10:51520 -> 198.51.100.20:8080
After SNAT (WAN):
  203.0.113.10:42017 -> 198.51.100.20:8080
Return WAN:
  198.51.100.20:8080 -> 203.0.113.10:42017
Return LAN after reverse NAT:
  198.51.100.20:8080 -> 192.0.2.10:51520
```

Looking at both pcaps, **client TCP port 51520 does not appear on WAN** in this PAT example; use NAT translation logs and SEQ/ACK/timestamp matching rather than literal 5-tuple matching.

### 16.1. A TCP Proxy Differs from NAT

```mermaid
flowchart LR
    C["Client C:51520"] == "TCP connection A / TLS A" ==> P["Reverse proxy / LB"]
    P == "TCP connection B / TLS B or HTTP" ==> S["Backend S:8080"]
```

A proxy can terminate TCP/TLS and open a fresh upstream TCP connection. Then:

- Client-side and upstream-side `tcp.stream` indices belong to **different conversations**.
- TCP SEQ/ACK numbers across the two connections **do not match**.
- Source IP/port on connection B is usually the proxy, not the client.
- The proxy may **reuse one upstream TCP connection** across many downstream requests or retry one downstream request across **multiple backends**.
- HTTP request ID/trace ID, host/path, timestamps, and **proxy per-request upstream logs** are far stronger correlation keys than packet length alone.

Never conclude the server failed to receive a request just because the backend pcap does not show the client's source IP: the proxy opened a new connection sourced from itself.

### 16.2. One Request Can Trigger Multiple Upstream Attempts

Suppose a client calls `GET /v1/items/42` via a gateway. The gateway tries backend A, hits an upstream reset, retries backend B, and B returns HTTP 200. The client sees only **one TCP connection to the gateway and one HTTP 200**, while behind the gateway there were **two upstream attempts**.

To correlate:

1. Client request ID/trace ID and timestamp.
2. Gateway downstream connection/request log.
3. Gateway upstream attempt list, host:port, and reset/retry reason.
4. Backend A and B access/trace logs (perhaps only one backend actually parsed the request).
5. Complete client response.

Do not assume every GET/POST retry is harmless: a POST might have caused a side effect before the gateway lost the response; check idempotency and application semantics when assessing failures.

## 17. TCP RTT vs. Request Latency: Do Not Subtract the Wrong Timestamps

TCP ACK/timestamps help evaluate **network delay**, yet **HTTP response time does not equal TCP RTT**. A request can be ACKed quickly and then stall on a slow server DB query; or an app may reply fast while TCP response segments retransmit and take long to reach the client.

### 17.1. Illustrative Timeline

```text
Time from client capture (ms)
0    TCP connection established already
10   Last byte of HTTP request leaves client
35   Server TCP ACK of complete request arrives at client
180  First byte of HTTP response arrives
240  Last byte of HTTP response arrives
245  Client ACKs response byte range
```

Here, the client sees **170 ms from last request byte sent to first response byte arrival** (`180-10`). Do not label all 170 ms as "server processing time": it spans **outbound network transit, proxy/queues, server processing, and return network transit**. The TCP ACK at 35 ms shows those request bytes were TCP-acknowledged (if matching), **not when the application handler started or finished**.

### 17.2. Milestones Typically Recorded

| Milestone | Observation | Limitation |
| --- | --- | --- |
| TCP SYN sent → SYN-ACK received | Estimates connection handshake RTT and reachability | Affected by SYN retries, SYN cookies, middleboxes |
| TLS handshake start → ready | Client/TLS logs or capture if visible | Affected by proxies, resumption/0-RTT |
| Request first/last byte sent | Client pcap or app log | TCP segments do not delimit HTTP messages if encrypted |
| Server ACK of request bytes | TCP ACK at client | Confirms byte receipt only, not handler execution |
| First HTTP response byte | Plaintext HTTP packet or client/decrypted log | Could be interim 100/103 rather than final response |
| Final response headers/body complete | HTTP framing/client/app logs | Chunked encoding, connection reuse, and streaming need care |
| FIN/RST/connection close | TCP packet/log | Not synonymous with final HTTP response |

### 17.3. Client TTFB Differs from Server Response Time

Server access logs often measure duration from application request arrival to response completion; `curl`'s **time_starttransfer** runs from transfer start to first response byte (including applicable DNS/connect/TLS/network phases). Subtract the two only when clocks are synchronized and definitions match. To measure "server think time," prefer server-side app spans/traces rather than inferring solely from client TCP ACKs and response arrival.

## 18. Retransmissions, Duplicate ACKs, Out-of-Order: Which Evidence Is Reliable?

Wireshark **TCP Analysis** applies heuristics based on packets inside the capture:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.ack_rtt
```

**Not every field always appears**, depending on the capture, TCP analysis preferences, and Wireshark version. A segment flagged as retransmission by Wireshark could mean:

- The original segment **was genuinely lost** and resent by the sender.
- The original segment reached the server, but the **ACK was lost** on the return path.
- Packets arrived **out of order**, causing timing-based analyzer classification.
- The capture/SPAN **missed the original packet** or recorded duplicate packets across interfaces.
- Hardware offload/GRO/GSO altered host vs. wire packetization.

### 18.1. Reading a Loss Sequence with SACK

```mermaid
sequenceDiagram
    participant C as Client sender
    participant S as Server receiver
    C->>S: SEQ 1001 Len 100
    S-->>C: ACK 1101
    C-xS: SEQ 1101 Len 100 (lost)
    C->>S: SEQ 1201 Len 100
    S-->>C: ACK 1101 + SACK [1201,1301)
    C->>S: Retransmit SEQ 1101 Len 100
    S-->>C: ACK 1301
```

At the receiver, **cumulative ACK stalls at 1101** because bytes 1101–1200 are missing, even though bytes 1201–1300 arrived. SACK (when negotiated and used) informs the sender which out-of-order block arrived. Once the missing segment lands, cumulative ACK jumps to 1301. This is an illustrative model; **not every TCP stack emits identical ACK counts or recovery timings**.

### 18.2. Locating Which Segment of the Path Dropped Packets

A pcap **only at the client** reveals retransmissions, not where the drop happened. To localize:

1. Check whether client outbound sent the original segment.
2. Check whether server inbound received the exact SEQ/Len (if authorized to capture).
3. Check whether server outbound emitted an ACK for that range.
4. Check whether the ACK made it back to the client.
5. Inspect NAT/firewall/transit captures where packets disappear between hops.
6. Check capture drop counts, filters, interfaces, clocks, and offload.

If the server received the original segment and ACKed it while the client never received the ACK, **do not call it forward-path data loss**. If the server pcap lacks the segment that left the client, only blame the segment between them once capture coverage is verified.

### 18.3. RTO and Fast Retransmit

TCP can retransmit after a **Retransmission Timeout (RTO)** when acknowledgment fails to arrive, or recover early via duplicate ACK/SACK/RACK depending on the TCP stack. RTO backs off exponentially when ACKs remain absent. Thus, "retransmission after 200 ms" does not mean "server took 200 ms to process"—it may be TCP timer recovery. A short request losing its **final segment** often waits longer than a bulk transfer with trailing data segments able to trigger dupACKs.

## 19. Distinguishing Data Loss, ACK Loss, and Spurious Retransmission

| Dual-Point Evidence | Likely Scenario | Cannot Yet Conclude |
| --- | --- | --- |
| Client sends SEQ X, server never sees it; client retransmits, server sees second copy | Data segment lost between the two capture points | Specific firewall or congestion point without transit logs |
| Client sends SEQ X, server sees and ACKs it; ACK never reaches client; client retransmits | Return-path ACK loss | That the server never received request bytes |
| Server sees original segment and retransmit, emits DSACK | Possible spurious retransmission | Exact cause without timing/path details |
| Server sees SEQ 1201 before 1101, sends SACK block for 1201 | Out-of-order delivery or data gap | Physical packet loss in every case |
| Client capture shows two identical packets, server capture shows one | Possible duplicate capture/offload or genuine retransmit | Check source, timestamps, SEQ/flags |

**DSACK** (Duplicate SACK), when supported, helps reveal duplicate data arriving at the receiver; it still requires interpretation alongside SEQ/ACK, timing, and capture completeness. SACK reports **byte ranges**, not the physical reason a packet vanished.

### 19.1. Wireshark Time Delta and RTT Fields

Generated fields such as `tcp.analysis.ack_rtt` estimate elapsed time from a data segment to its observed ACK; it does not necessarily equal pure network RTT because of **delayed ACKs**, ACK aggregation, retransmissions, and capture vantage. With a single-sided pcap and clocks unsynchronized with server logs, refer to this as a **capture-derived estimate**, not an exact component-to-component RTT.

## 20. Receive Window, Zero Window, and Slow-Reading Applications

A TCP receiver advertises a **receive window** telling the sender how much receive buffer space remains. If the receiving application processes/reads slowly, its receive buffer fills and the receiver advertises **ZeroWindow**, forcing the sender to wait for a window update or send zero-window probes per TCP stack rules. This **is not packet loss** just because the transfer pauses.

```text
# Wireshark analysis filters when capture has full context
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.zero_window_probe_ack
tcp.analysis.window_full
tcp.window_size_value
```

**Distinguish clearly:** advertised receive window, sender TCP congestion window (**cwnd**), server application read rate, and TCP retransmissions are distinct concepts. **Window scaling** is negotiated in the SYN handshake; if capture starts mid-connection, Wireshark may not know the true scale factor. Do not equate raw window fields to fixed throughput capacity without context.

### 20.1. Example: Server Slow to Read Request Body

Client sends a large POST body; server ACKs initially, then advertises window=0 because its worker is not draining the socket fast enough. Client waits for window update; request latency climbs despite negligible packet loss. This points to **receiver-side flow control** and application backpressure, not a firewall blocking replies. Verify server receive buffers, application logs, I/O, and socket state.

## 21. FIN, RST, Half-Close, and Truncated Responses

A TCP connection can close cleanly via FIN/ACK or abort via RST. However, a FIN **is not automatically an error**:

| Observation | Possible Meaning | What to Verify |
| --- | --- | --- |
| Server sends complete response then FIN | Intentional connection close | HTTP body framing, server keep-alive policy |
| Client sends FIN after request while awaiting response | Valid TCP half-close in some apps/protocols | App protocol contract and sequence numbers |
| Server sends RST before response | Server/proxy/kernel reset, app crash, or policy | RST source, timing, server logs |
| Client sends RST while receiving response | Client timeout/cancel or middlebox | Client logs, deadline, dual-sided pcaps |
| FIN arrives with body bytes still missing | Response may be truncated | Content-Length/chunked framing, seq/ACK |
| No FIN/RST, just silence/timeout | Idle timeout, loss, firewall state drop, or app hang | Last data/ACK, conntrack, heartbeat |

### 21.1. A Truncated HTTP/1.1 Response

Suppose headers state `Content-Length: 10000` yet the client receives only 6500 body bytes before RST or FIN. Seeing `HTTP/1.1 200 OK` **does not mean the transfer succeeded**: check body completion, application checksums if any, curl exit/error, and client parser behavior. In HTTP/2, an individual stream can terminate in error via `RST_STREAM` while the TCP connection stays alive for other streams.

### 21.2. Do Not Infer RST Origin Solely from Source IP

A firewall/proxy can generate a TCP RST (with matching header fields) whose source IP mimics an endpoint at a given hop. Verify whether the RST actually left the server NIC, inspect sequence validity, TTL/hop limit, NAT path, and logs. A legitimate RST sent for a closed socket differs from a policy RST injected by a middlebox.

## 22. TCP Stream Graphs and Statistics

Beyond Follow TCP Stream, Wireshark provides **Statistics → TCP Stream Graphs** (names/locations vary by version) for key views:

| Graph/Statistics | When to Use | Pitfall |
| --- | --- | --- |
| **Time-Sequence (Stevens)** | Inspect SEQ over time, data stalls/retransmissions | Slope depends on stream direction and relative/absolute SEQ |
| **Time-Sequence (tcptrace)** | Visualize ACKs, outstanding bytes, and recovery patterns where supported | Does not directly equal HTTP request duration |
| **Round Trip Time** | Distribution of RTT estimates from ACKs | Skewed by delayed ACKs, capture vantage, retransmits |
| **Throughput** | Track TCP stream transfer rate over time | Does not separate app wait, flow control, or loss from a single graph |
| **Window Scaling/Receive Window** | Inspect advertised window and zero-window behavior | Mid-stream capture may lack scale option |
| **Statistics → Conversations → TCP** | Pick connections by endpoints/bytes/duration | Cannot split individual HTTP messages |
| **Statistics → I/O Graphs** | Compare traffic volume in the incident window | Aggregating multiple flows hides single-stream faults |
| **Statistics → Flow Graph** | Visualize packet/conversation ordering | Not equivalent to an app distributed trace |

Select the right `tcp.stream == N` and right direction before interpreting any graph. A clean retransmission-free graph does not guarantee every HTTP request succeeded: return to **message framing/logs** and separate connection-level from request-level behavior.

### 22.1. Using Graphs to Answer Specific Questions

**Question:** "Did p99 latency spike due to network loss or slow server processing?" A throughput graph alone is insufficient. Cross-check:

1. Timestamps of request last byte and response first byte in the **HTTP/application timeline**.
2. TCP sequence progress, ACK gaps/retransmissions, and receive window on the relevant hop.
3. Server access/trace duration for the **matching request ID**.
4. Captures at client and server/proxy (if available) to separate loss, queuing, and app processing.

A TCP stream can look completely healthy in RTT/ACK while still taking seconds because of a DB/backend stall. Conversely, a fast server can appear slow to the client if response packets/ACKs are dropped on the return path.

## 23. Avoiding Incomplete Capture, Offload, and Timestamp Traps

Wireshark operates strictly on **bytes recorded**, not everything on the wire. These phenomena distort correlation:

| Phenomenon | Distortion | Mitigation |
| --- | --- | --- |
| Mid-stream capture | Missing SYN, unknown window scaling, missing TLS/HTTP headers | Start capture before connection; record start time |
| Capture filter `dst port 8080` only | Sees requests without replies | Capture both directions using `tcp port 8080` |
| Snaplen too small | Truncated headers/payloads, breaks reassembly | Compare captured length vs. original length |
| SPAN/mirror drops | Phantom gaps, misclassified `lost_segment`/retransmissions | Check drop counters, capture at endpoints |
| TSO/GSO/GRO/LRO | Segment sizes differ from wire packets | Compare NIC vs. remote captures, inspect offload |
| Checksum offload | "Checksum incorrect" on outbound | Verify wire checksums before blaming corruption |
| Multi-interface capture | Duplicate packet records | Inspect capture interface ID, tunnel/veth |
| NAT/PAT | IPs/ports change between points | Correlate via original/reply mapping and SEQ/ACK |
| TCP/L7 proxy | Independent SEQ spaces | Use Request ID, logs, upstream host |
| Clock skew | Response appears earlier than request | Measure sync/offset and compare within same pcap |
| Packet reordering | SEQ graph steps backward | Inspect SACK/ACK and dual-sided pcaps |
| Encrypted HTTPS | No HTTP method/status in pcap | Use logs/traces or authorized lab decryption |

### 23.1. TCP `lost_segment` Does Not Prove Network Loss

A `tcp.analysis.lost_segment` annotation can trigger simply because the **capture missed a segment**. That is not proof the packet was dropped on the wire. If a SPAN port was oversubscribed, the original packet may have reached the server while missing from the file. Verify capture drop counters, peer ACK progression, timestamps, and a second capture point before declaring root cause.

### 23.2. Timestamps Across Machines Are Not Automatically Synchronized

If the client records 10:00:00.200 and the server records 10:00:00.150, that reflects **clock skew**, not a response generated before the request. Rely on local relative intervals within a single capture; across hosts, document NTP/PTP offsets, timezones, connection/request IDs, and timestamp definitions. Never subtract unsynchronized timestamps to state exact hop latency.

## 24. Which TCP Peer or Backend Emitted the Response?

Client-side Wireshark may show HTTP 200/403/404/502 coming from the **TCP peer**, yet that peer could be a CDN, WAF, ingress, or reverse proxy. Stratify your assertions:

| Assertion | Required Evidence |
| --- | --- |
| Client received HTTP 200 on this connection | Decoded HTTP response with complete framing/body |
| Client received it from TCP peer X | IP/port, TCP stream, and packets in client capture |
| Edge forwarded to origin | Edge cache MISS, upstream attempt/request ID |
| Ingress selected backend B | Route + upstream cluster/host + attempt logs |
| Backend B executed handler | Backend application access/trace log for matching request ID |
| Business operation succeeded | API contract / durable application outcome, not just ACK/HTTP 200 |

A 404 might come from an **ingress no-route rule**, an app missing resource, or a cache. Client pcaps see only the **client-facing component's response**, not always where the status originated. When TLS is encrypted, client logs/traces are needed to establish status.

### 24.1. Request ID and `traceparent`

Headers like `X-Request-ID`, `X-Correlation-ID`, and `traceparent` help correlate across proxies, though client-supplied IDs can be forged/duplicated, proxies may overwrite them, and trace sampling can drop spans. Cross-check timestamps, redacted method/path, upstream host, route, source context, and attempt counts. Never expose raw Authorization, Cookie, bearer tokens, or session secrets from pcaps.

### 24.2. Proxies Can Reuse or Retry

One upstream TCP connection from a gateway can carry requests from **many downstream clients**; one downstream request can be retried across two upstream servers. Consequently, port, sequence number, and `tcp.stream` alone cannot correlate across a TCP proxy. Use per-connection HTTP stream IDs, request/trace IDs, and per-request/per-attempt logs.

## 25. Filters and TShark Commands for Verifiable Timelines

The following examples **read pcaps offline only** without generating traffic or modifying systems. Run only on authorized capture files; available fields depend on Wireshark/TShark version and dissectors.

### 25.1. TCP Conversations and Byte Timelines

```bash
# TCP conversation statistics in the pcap
tshark -r capture.pcapng -q -z conv,tcp

# TCP segments of an identified stream
tshark -r capture.pcapng \
  -Y 'tcp.stream == 7' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len
```

For IPv6, add `ipv6.src`/`ipv6.dst` because `ip.src`/`ip.dst` are IPv4 fields. Stream 7 is only an example within one file. Relative capture time is not server UTC wall clock.

### 25.2. Dissector-Recognized HTTP/1.x Requests and Responses

```bash
tshark -r capture.pcapng \
  -Y 'tcp.stream == 7 && (http.request || http.response)' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e tcp.stream -e http.request.method -e http.request.uri \
  -e http.response.code -e http.request_in -e http.response_in
```

**Empty output** may mean a different TCP stream number, encrypted TLS payloads, unrecognized HTTP protocol, incomplete capture, or HTTP/2/3 usage. Never conclude "the server sent no HTTP" simply because filtering `http.response` yields nothing.

### 25.3. Suspect Loss/Reordering Packets

```bash
tshark -r capture.pcapng \
  -Y 'tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.out_of_order || tcp.analysis.duplicate_ack)' \
  -T fields \
  -e frame.number -e frame.time_relative \
  -e ip.src -e tcp.seq -e tcp.ack -e tcp.len
```

Dissector annotations are **heuristics**, not standalone proof of firewall/ISP drops; corroborate with ACKs and dual-ended captures.

### 25.4. Display Filters Mapped to Questions

| Question | Wireshark Display Filter |
| --- | --- |
| Single connection? | `tcp.stream == 7` |
| Has TCP payload? | `tcp.stream == 7 && tcp.len > 0` |
| HTTP/1.x request? | `tcp.stream == 7 && http.request` |
| HTTP/1.x response? | `tcp.stream == 7 && http.response` |
| Decoded HTTP 500? | `tcp.stream == 7 && http.response.code == 500` |
| Retransmission? | `tcp.stream == 7 && tcp.analysis.retransmission` |
| Duplicate ACK? | `tcp.stream == 7 && tcp.analysis.duplicate_ack` |
| Zero window? | `tcp.stream == 7 && tcp.analysis.zero_window` |
| TCP reset? | `tcp.stream == 7 && tcp.flags.reset == 1` |
| Server data? | `tcp.stream == 7 && ip.src == 198.51.100.20 && tcp.len > 0` |
| HTTP/2 stream 3? | `tcp.stream == 7 && http2.streamid == 3` |
| IPv6 TCP? | `ipv6.addr == 2001:db8::10 && tcp.port == 443` |

Isolate the TCP connection first, then layer HTTP/TCP-analysis criteria; never run `http.request` on encrypted HTTPS traffic and conclude no requests occurred.

## 26. Scenario A — GET Split Across Multiple TCP Segments

**Hypothetical pcap data:** A TCP connection C:51520 ↔ S:8080 is already established. Wireshark shows:

| Frame | Time Since Capture Start (ms) | Direction | SEQ | TCP Len | ACK | Interpretation |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| 12 | 100 | C→S | 1001 | 70 | 5001 | First part of HTTP GET/headers |
| 13 | 102 | C→S | 1071 | 30 | 5001 | Remainder, ending headers |
| 14 | 124 | S→C | 5001 | 0 | 1101 | TCP ACK for all 100 request bytes |
| 25 | 280 | S→C | 5001 | 84 | 1101 | HTTP/1.1 200 response bytes |
| 26 | 300 | C→S | 1101 | 0 | 5085 | TCP ACK for all 84 response bytes |

**Finding:** `SEQ=1001 Len=70` followed by `SEQ=1071 Len=30` forms a contiguous 100-byte sequence ending before 1101; server ACK=1101 confirms receipt of those bytes at TCP level. **Frame 14 is not an HTTP response.** The actual HTTP response begins in **frame 25**; the client's subsequent TCP ACK points to `5001+84=5085`.

**Caveat:** Timestamps are illustrative client-capture times; the 178 ms gap between the last request segment (102 ms) and first response data (280 ms) **is not purely server think time** because it includes network/proxy delays. Server app logs with matching request ID are required to isolate handler duration.

**Lesson:** Do not look for HTTP responses in ACK-only packets; inspect `tcp.len`, reassembled application bytes, and response framing.

## 27. Scenario B — One TCP Stream Carrying Two HTTP/1.1 Transactions

**Hypothetical data:** Plaintext Follow TCP Stream shows in order:

```text
C -> S: GET /v1/items/42 HTTP/1.1
S -> C: HTTP/1.1 200 OK
C -> S: GET /v1/items/99 HTTP/1.1
S -> C: HTTP/1.1 404 Not Found
```

Both reside inside **`tcp.stream == 5`**, with no new SYN between them. Wireshark generated fields or response framing link the first request to 200 and the second to 404.

**Conclusion:** This is HTTP/1.1 keep-alive containing two requests, not a total connection failure. The TCP stream ID is only a **per-file connection ID**, not a request ID.

**Pipelining variant:** If both GET A and GET B were transmitted before response A arrived, match responses strictly using **HTTP/1.1 final-response ordering rules** and protocol framing rather than packet proximity. If `HTTP/1.1 100 Continue` appears, do not match 100 as the final response.

## 28. Scenario C — HTTPS Shows ACKs Without Visible GET

**Hypothetical data:** Client opens TCP/443 and TLS handshake succeeds. Follow TCP Stream displays unreadable TLS bytes. Client→server TLS Application Data is continuously ACKed by the server, and after 1.2 seconds server→client TLS Application Data arrives. An engineer sees no `http.request` or `http.response` and concludes "the server is not sending HTTP."

**Explanation:** The pcap is encrypted; **missing HTTP fields are completely normal**. ACKs confirm TLS ciphertext bytes, not HTTP methods/statuses or app processing. The server→client block is likely an encrypted HTTP response, though size and direction alone cannot distinguish individual responses when multiple requests/streams share the connection.

**Verification step:** Pull authorized client HTTP results/statuses, request IDs, and server/proxy logs. If an authorized lab supports TLS key logging, decrypt the matching session to verify, without enabling secret export arbitrarily in production.

## 29. Scenario D — HTTP/2 Streams Return Responses Out of Order

**Hypothetical data:** Decoded HTTP/2 over one TCP connection:

```text
t=10ms  HEADERS stream=1  GET /slow
t=12ms  HEADERS stream=3  GET /fast
t=40ms  HEADERS stream=3  :status=200
t=43ms  DATA    stream=3  END_STREAM
t=240ms HEADERS stream=1  :status=200
t=330ms DATA    stream=1  END_STREAM
```

**Conclusion:** The `/fast` response belongs to **HTTP/2 stream 3**, and `/slow` belongs to **stream 1**. Stream 3 finishing before stream 1 **does not** mean the server mixed up requests; that is normal multiplexing. Filter `tcp.stream == N && http2.streamid == 3` to inspect `/fast`.

**gRPC variant:** A stream returning HTTP `:status=200` with trailers `grpc-status: 14` is **UNAVAILABLE**, not a success. Inspect trailers and trace/server logs rather than equating TCP ACKs or HTTP 200 with application success.

## 30. Scenario E — NAT Causes Different `tcp.stream` Indices and Source Ports

**Hypothetical data:** Client LAN and gateway WAN pcaps captured concurrently:

```text
LAN C -> S: 192.0.2.10:51520 -> 198.51.100.20:8080
WAN C -> S: 203.0.113.10:42017 -> 198.51.100.20:8080
LAN SEQ 1001 Len 120; WAN SEQ 1001 Len 120
WAN reply: 198.51.100.20:8080 -> 203.0.113.10:42017
LAN reply: 198.51.100.20:8080 -> 192.0.2.10:51520
```

Wireshark assigns stream index 2 in the LAN file and index 9 in the WAN file; they **do not have to match**. Source IP and port also changed under PAT.

**Assessment:** Both likely represent the same TCP connection traversing NAT; correlate translated original/reply tuples, timestamps, SEQ/ACK, and TCP payload lengths. Never expect matching stream indices across files.

**Counter-example:** If the gateway is a **TCP proxy** opening a new upstream connection, SEQ/ACK and connection identities differ; correlate via proxy logs and request IDs instead of forcing TCP SEQ matching.

## 31. Scenario F — Lost Data Segment, Duplicate ACK, and SACK

**Hypothetical data:**

```text
C sends: SEQ=1001 Len=100      S receives -> ACK=1101
C sends: SEQ=1101 Len=100      not seen at S
C sends: SEQ=1201 Len=100      S receives, out of order
S sends: ACK=1101 + SACK block [1201,1301)
C retransmits: SEQ=1101 Len=100
S sends: ACK=1301
```

**Scoped conclusion:** Observations align with loss or delay of the segment carrying bytes 1101–1200; SACK indicates the server received bytes 1201–1300 while missing the preceding gap. If the client capture shows the original segment leaving the NIC and the server capture lacks it under verified coverage, the drop can be localized between the two points.

**Invalid conclusions:** "Router A dropped it" from a single-sided capture, or "HTTP response was lost" when the gap is in request data. Check retransmission timing, server ACKs, NAT/firewall counters, and additional vantage points before assigning blame.

## 32. Scenario G — Request Data Arrived, Return ACK Was Lost

**Hypothetical data:** Client sends `SEQ=1001 Len=150`. Server capture records receipt and emits ACK=1151. Client pcap misses that ACK, so on retransmission timeout the client resends `SEQ=1001 Len=150`. Server receives duplicate bytes, ACKs again, and may emit a response.

**Assessment:** The original data segment **reached the server**; there is evidence of **missing ACK on the server→client leg** (assuming reliable captures), or the client capture dropped the ACK packet. Never claim "the server never received the request" merely because the client retransmitted.

**Business distinction:** The app may have processed the request before the ACK reached the client; if the client/gateway retries at the HTTP layer, non-idempotent operations risk duplicate side effects. Clearly distinguish transport retransmission **from** application retry.

## 33. Scenario H — Zero Window Stalls Request Body Upload

**Hypothetical data:** Client uploads a large HTTP POST body over a TCP connection. Server ACKs initial data, then advertises window=0; Wireshark flags `tcp.analysis.zero_window`, and the client sends zero-window probes. No significant data segment loss appears, yet the upload drags on.

**Assessment:** Receiver flow control/backpressure is the prominent signal. One likely cause is the server process not draining the socket quickly enough, rather than a firewall blocking replies.

**Verification checks:** Capture from SYN to verify window scaling; inspect advertised receive window, client bytes in flight, server socket receive buffer, and application read rate/CPU/I/O. Do not confuse receive window with client congestion window, and do not blindly increase TCP buffers before identifying the app bottleneck.

## 34. Scenario I — Fast Server ACK, Late Response Start

**Hypothetical data from a client pcap on a plaintext HTTP/1.1 connection:**

```text
t=10ms   Last byte of request leaves client
t=30ms   TCP ACK acknowledging last request byte arrives
t=420ms  First HTTP final response byte arrives
t=445ms  Last response body byte arrives
```

**Assessment:** Server TCP ACKed request bytes promptly, yet the client waited a long time for the HTTP response. Causes include application processing, DB queries, proxy queuing, upstream retries, or return-path delay. You cannot label the **390 ms** gap between ACK and first response as "DB latency" without server spans.

**Verification checks:** Request ID in server/proxy access logs, upstream connect/response timings, retries, clock offsets, and captures at server ingress/egress; compare successful and failing runs on the same route/endpoint.

## 35. Scenario J — HTTP 200 Received, Body Truncated by RST

**Hypothetical data:** Response headers read `HTTP/1.1 200 OK`, `Content-Length: 10000`. Client receives 6500 body bytes when the server/proxy sends RST. Client reports an incomplete transfer, even though Wireshark still matches `http.response.code == 200`.

**Conclusion:** Receiving **HTTP status 200** does not prove the full body arrived. Track TCP byte counts and HTTP framing; a connection reset mid-response causes an application-level failure. In HTTP/2, an individual stream can emit `RST_STREAM` while the TCP connection stays open.

**Verification checks:** Client error message, application response length, RST origin and timestamp, backend/proxy logs, and retransmissions/FIN/RST; do not assume the server app emitted all 10000 bytes purely from response headers.

## 36. Scenario K — Gateway Returns 502; Backend May Never Have Received the Request

**Hypothetical data:** Client establishes TCP/TLS to a reverse proxy; client access logs show HTTP 502 for request ID `req-42`. Client pcap shows server→client TLS Application Data and TCP ACKs, unreadable without decryption. Proxy logs show `upstream_connect_error` targeting `10.50.3.12:8443` with no upstream HTTP status. Backend access logs lack the request ID.

**Assessment:** Evidence indicates the gateway **generated the 502 itself** on upstream connect/TLS failure, with no proof the backend app returned 502. Client packet captures prove transport only to the proxy and cannot directly verify whether an upstream request reached the backend.

**Verification checks:** Downstream request ID, proxy route, selected upstream host, connect/TLS error reason, upstream pcap, backend listener/logs, and NAT/firewall state. Distinguish "absent from app access logs" from "no packets arrived on server NIC," as middleware may reject prior to access logging or logs may be sampled.

### 36.1. Scenario L — HTTP/2 Stream Reset Inside a Living TCP Connection

**Hypothetical data:** Client sends HTTP/2 HEADERS for streams 3 and 5 on the same TCP connection; server returns HEADERS/DATA for stream 3 successfully, then sends `RST_STREAM` for stream 5. The TCP connection continues transferring new data on stream 7.

**Conclusion:** Only HTTP/2 stream 5 was reset; the TCP connection itself is healthy. Filtering `tcp.stream == N` shows all three streams, so inspect `http2.streamid`, error codes, and trailers. If HTTP/2 is TLS-encrypted, rely on endpoint logs and request IDs to pinpoint the affected stream.

**Verification checks:** Server/gateway HTTP/2 logs, stream ID, request ID, deadlines/cancellations, and gRPC trailers if applicable; never equate `RST_STREAM` with TCP `RST`.

## 37. Hands-On Lab: From Pcap to Request–Response Table

### 37.1. Prompt and Scope

In an isolated lab or authorized environment, there is client `192.0.2.10`, HTTP/1.1 service `198.51.100.20:8080`, and an optional HTTPS proxy. Example data illustrates the workflow; for live execution, substitute valid lab endpoints and exclude real user data.

**Task:** Given an HTTP/1.1 pcap containing at least two sequential GETs and one error response, construct a table identifying:

- Each connection's TCP 5-tuple and **per-file** stream index.
- TCP SYN, SYN-ACK, ACK, handshake duration, and request direction.
- HTTP requests with redacted method/URI/Host, frame number, and timestamp.
- HTTP final responses with code/body length/frame number, and timestamp.
- Which TCP ACKs confirmed which request bytes; any retransmitted/out-of-order ranges.
- Origin of the HTTP response if proxy/cache/WAF is present, with matching logs.
- Capture limitations: missing segments, missing FIN, encrypted data, proxy state, or clock skew.

### 37.2. Step 1 — Open and Select the Right Conversation

1. **File → Open** the pcapng.
2. Record capture metadata, open **Statistics → Conversations → TCP**, and pick the flow matching client/server/port/time.
3. Inspect the first SYN (if present) and verify the TCP 5-tuple; with multiple client ports, do not lump connections together just because they share the server port.
4. Note the connection's **`tcp.stream` index** and apply `tcp.stream == N`.
5. Confirm both directions have packets; if replies are missing, inspect the capture filter and vantage point.

### 37.3. Step 2 — Follow the Byte Stream

1. Right-click a data packet → **Follow → TCP Stream**.
2. Read **both directions**; if plaintext HTTP, locate start lines `GET ... HTTP/1.1` and `HTTP/1.1 ...`.
3. If HTTP headers span segments, inspect HTTP reassembly in Packet Details and check SEQ/Len; never treat segment counts as request counts.
4. For each response, check Content-Length/chunked encoding, 1xx interim responses, close semantics, and body completion.
5. Record Wireshark's request–response links if present, and verify via HTTP/1.1 order/URI/timestamps.

### 37.4. Step 3 — Build the SEQ/ACK Timeline

Use frame/relative-time, direction, TCP Seq/Ack/Len, and message fields. Template:

| Frame | t (ms) | Direction | TCP Seq/Len | TCP ACK | Application | Finding |
| --- | ---: | --- | --- | --- | --- | --- |
| 4 | 0 | C→S | SYN | — | — | Connection open |
| 5 | 16 | S→C | SYN-ACK | SYN+1 | — | TCP response |
| 6 | 18 | C→S | ACK | SYN+1 | — | Handshake complete |
| 7 | 20 | C→S | 1001/100 | 5001 | GET /a | Request bytes |
| 8 | 39 | S→C | 5001/0 | 1101 | — | TCP ACK, not HTTP response |
| 9 | 110 | S→C | 5001/160 | 1101 | HTTP 200 | Response A bytes |
| 10 | 130 | C→S | 1101/0 | 5161 | — | ACK response A |
| 11 | 140 | C→S | 1101/100 | 5161 | GET /b | Request B on same connection |
| 12 | 250 | S→C | 5161/130 | 1201 | HTTP 404 | Response B bytes |

**Limitations:** This table is an illustrative model, not extracted from a live capture; TCP SEQ values are chosen for consistency. If Wireshark uses **relative SEQ**, values will differ from the absolute numbers above. Because of reassembly, an HTTP message's bytes may start in frames earlier than the one labeled HTTP by Wireshark.

### 37.5. Step 4 — Handling HTTP/2, TLS, or Proxies

- **Encrypted HTTPS:** absence of HTTP details in the pcap is expected; pivot to client/gateway logs or authorized lab decryption.
- **HTTP/2:** within a single TCP connection, filter further by `http2.streamid` rather than pairing by wire arrival order.
- **gRPC:** inspect `grpc-status` in trailers, not just HTTP `:status`.
- **NAT:** use original/reply mappings and SEQ/ACK across capture points.
- **TCP proxy:** treat downstream and upstream as separate connections, correlating via request ID/trace/upstream logs rather than expecting identical TCP sequences.
- **HTTP/3:** use UDP/QUIC/qlog, not Follow TCP Stream.

### 37.6. Step 5 — Compare Failing vs. Successful Requests

A control comparison should match Host, path, method, source site/VPN, address family, and HTTP version as closely as possible. Record **request finish time, first response time, response completion, retransmission/duplicate ACK counts, receive window, upstream duration, and error details**. Do not treat a single pcap difference as root-cause proof if proxy/backend/region/version also differ.

## 38. Solved Exercises

### Exercise 1 — Finding an HTTP Response in an ACK Sequence

Client sends TCP Len=120; server replies with an ACK-only packet (`tcp.len=0`) advancing ACK by 120. Has an HTTP response appeared?

**Answer:** There is no evidence of an HTTP response yet. The ACK confirms only TCP request bytes; you need server→client data with HTTP framing or application logs.

### Exercise 2 — Translating ACK to Bytes

Client sends SEQ=2001, Len=80 then SEQ=2081, Len=40. Server replies ACK=2121.

**Answer:** The server contiguously received bytes `2001..2120` (120 bytes total), assuming packets belong to the same connection with no unexamined earlier data. ACK=2121 indicates the next expected byte; it does not confirm HTTP processing.

### Exercise 3 — Two Sockets to the Same Server

Client opens `:51520→S:8080` and `:51532→S:8080`. Can `tcp.port == 8080` reliably pair responses to requests?

**Answer:** No; that filter matches both connections. Isolate the exact 5-tuple/time/stream index before pairing messages per connection.

### Exercise 4 — TCP Stream Index Across Two Pcaps

LAN pcap shows stream 3; WAN pcap shows stream 8. Can both files record the same connection traversing NAT?

**Answer:** Yes. Stream index is local to each capture; correlate NAT tuples, SEQ/ACK, timestamps, and packet fingerprints. If a proxy terminates TCP, use request logs.

### Exercise 5 — One GET Split Across Three Segments

Client sends three segments carrying pieces of one HTTP GET; Wireshark shows the HTTP label only on the final segment after reassembly.

**Answer:** It is likely one complete request, not three separate requests. Verify with Follow TCP Stream and HTTP framing; check TCP segment reassembly preferences and captured lengths.

### Exercise 6 — HTTP/1.1 Keep-Alive with Two Statuses

One TCP connection carries GET /a→200 and GET /b→404. What is the connection's status?

**Answer:** There is no single HTTP status for a TCP connection. It carries two HTTP transactions: response A=200, B=404. Record request ID/method/URI/frame for each pair.

### Exercise 7 — Pipelining

Client sends GET /a then GET /b before the first response; server returns 200 then 404. How do you pair them?

**Answer:** Under compliant HTTP/1.1 pipelining, final responses arrive in request order; verify message framing, 1xx interim responses, and generated links. Never pair solely by nearest packet timestamp.

### Exercise 8 — HTTP 100 Continue

Client sends headers with `Expect: 100-continue`, receives 100, sends body, and finally receives 201.

**Answer:** 100 is an interim response; **201 is the final status**. Record timestamps for headers, 100, body, and 201; do not treat 100 as request completion.

### Exercise 9 — HTTP/2 Response B Arrives Before A

HTTP/2 stream 1 is GET /slow and stream 3 is GET /fast; stream 3's response arrives first.

**Answer:** Normal under multiplexing. Correlate using `http2.streamid` within that specific TCP connection, not by frame order across the whole TCP connection.

### Exercise 10 — HTTPS Without HTTP Fields

Wireshark shows TLS Application Data and TCP ACKs, yet `http.request` matches nothing.

**Answer:** You cannot conclude no request occurred; TLS encrypts the content. Use logs/traces or authorized lab decryption. Never export production session secrets.

### Exercise 11 — Data Loss vs. ACK Loss

Client retransmits SEQ=1001. Server pcap shows the original arrived and ACK was sent; client pcap lacks the ACK.

**Answer:** Suspect return-path ACK loss or client capture missing the ACK, not failure of the original data segment to reach the server. Check capture coverage/routing/state before attributing fault.

### Exercise 12 — SACK and Cumulative ACK

Server sends ACK=1101 despite receiving bytes 1201–1300 and reporting SACK [1201,1301). Why isn't ACK=1301?

**Answer:** Bytes 1101–1200 are still missing, so the cumulative ACK pauses at 1101. SACK reports only out-of-order regions; once the gap fills, ACK advances.

### Exercise 13 — Zero Window

Server advertises window=0 while receiving a POST body; client sends zero-window probes.

**Answer:** Suspect receiver flow control/backpressure. Inspect server read rate/buffers and TCP window scaling; do not automatically call it packet loss or an inbound firewall block.

### Exercise 14 — HTTP 200 Yet Transfer Failed

Response says `Content-Length: 10000`, client gets 6500 bytes then RST.

**Answer:** Status 200 arrived, yet the body is incomplete; the transaction likely failed. Check framing, server/proxy logs, and RST origin. Do not equate `http.response.code == 200` with success.

### Exercise 15 — HTTP/2 RST_STREAM vs. TCP RST

HTTP/2 stream 5 receives `RST_STREAM` while stream 7 continues working.

**Answer:** The error/closure applies to **HTTP/2 stream 5**, not necessarily the TCP connection. TCP `RST` resets the entire connection, unlike HTTP/2 `RST_STREAM`.

### Exercise 16 — gRPC 200 with `grpc-status` 14

HTTP/2 response has `:status: 200` and trailers `grpc-status: 14`.

**Answer:** RPC is **UNAVAILABLE**, not successful. Correlate HTTP/2 stream, gRPC method, trailers, and backend logs; never treat HTTP 200 or TCP ACK as RPC success.

### Exercise 17 — Low RTT, Slow API

TCP ACK confirms the full request after ~25 ms, and the first HTTP response byte arrives at 400 ms.

**Answer:** You cannot attribute all 375 ms to server/DB alone. Inspect request IDs, server/proxy timings, dual-ended TCP captures, return path, and queuing; RTT/ACK differs from application processing.

### Exercise 18 — No Server Responses Visible in Pcap

Capture filter was `tcp dst port 8080`; Follow TCP Stream shows client requests with zero server responses.

**Answer:** The filter **excluded replies** (which carry source port 8080 and ephemeral client destination port). Capture both directions using `tcp port 8080` in an authorized window before concluding the server did not reply.

### Exercise 19 — Request Traversing a TCP Proxy

Client pcap shows SEQ=1001 for GET; backend pcap shows SEQ=7001 for upstream GET. Both share the same request ID.

**Answer:** The TCP proxy terminated the connection and created a new upstream TCP connection with its own sequence space. Correlate via request ID/trace/proxy upstream logs rather than looking for identical SEQs.

### Exercise 20 — QUIC Absent from `tcp.stream`

Browser reports HTTP/3, client pcap shows UDP/443, and Wireshark's TCP conversation table shows no matching socket.

**Answer:** HTTP/3 runs on QUIC/UDP. Use UDP/QUIC filters, endpoint qlogs, and authorized HTTP/3 logs/decryption; do not use TCP stream filters.

## 39. Investigation Report Template and Conclusion Examples

```text
Incident ID / timestamp ISO 8601 + timezone:
Symptom / endpoint / user scope / frequency:
Client site, source IP:port, DNS answer, remote peer IP:port:
IPv4/IPv6, VPN, NAT, proxy/LB, TLS/HTTP protocol:
Pcap source interface/namespace, window start/end, capture filter:
Dropped packets / snaplen / offload / clock synchronization:
TCP original/reply 5-tuples and tcp.stream index IN THIS FILE:
TCP SYN/SYN-ACK/ACK, first/last packets, FIN/RST:
Relative or absolute SEQ mode, TCP Len, ACK progression:
Requests: frame/time/method/URI (redacted)/request ID:
Responses: frame/time/status, final vs interim, body completion:
HTTP/1.x keep-alive/pipelining or HTTP/2 stream IDs:
TLS encrypted/decrypted status and permission:
gRPC grpc-status/trailers if applicable:
TCP retransmissions, dupACK/SACK, out-of-order, lost capture:
Receive window/zero window, RTT sample interpretation:
Request last-byte send to first-response-byte arrival:
Server/proxy app durations and upstream attempts if available:
Backend selected and request ID correlation:
Points where packets were directly observed and absent:
Alternative hypotheses and evidence gaps:
Policy owner / approved remediation / rollback:
Post-change comparison from same client/endpoint/protocol:
```

**Example conclusion grounded in a client pcap and server access log:**

> "On TCP connection `192.0.2.10:51520 ↔ 198.51.100.20:8080`, Wireshark `tcp.stream=7` records `GET /v1/items/42` reassembled from two TCP segments totaling 100 request payload bytes. Server TCP ACK=1101 confirms receipt of all request bytes, though this ACK does not prove HTTP processing. Frame 25 subsequently carries an HTTP/1.1 200 response for that request with a complete body per framing. Server access logs for the matching request ID record status 200. There is not yet evidence proving whether other similar requests were delayed or which backend behind any gateway generated the content."

**Example unsupported conclusion:**

> "The server ACKed immediately so server processing is fast; Wireshark shows no GET in HTTPS so HTTP isn't running; the network definitely has no errors."

That statement is flawed because TCP ACK differs from application response, HTTPS is encrypted, and a single capture does not prove the entire network is error-free.

## 40. Completion Checklist and Takeaways

An analysis **following TCP streams and correlating requests with responses** is complete when it covers:

1. **Right connection:** record client/server IP:port, protocol, capture point, and `tcp.stream` index **within the open file**; never confuse sockets sharing a server.
2. **Both directions:** verify the capture holds SYN/ACK/data/reply/FIN/RST, or document which direction was omitted by filter/vantage.
3. **Right layer:** TCP ACKs confirm bytes, not HTTP responses or business outcomes.
4. **Right byte sequence:** verify SEQ/ACK, TCP Len, reassembly, packet loss/reorder/ACK loss, and relative vs. absolute SEQ.
5. **Right request boundaries:** HTTP/1.x framing, Content-Length/chunked/interim responses, keep-alive/pipelining; never assume one packet = one request.
6. **Right multiplexing:** correlate HTTP/2 by `http2.streamid` inside the right connection; inspect `grpc-status` for gRPC; do not use TCP streams for QUIC/HTTP/3.
7. **Right encryption boundaries:** state whether TLS is validly decrypted; never guess HTTP methods/statuses from encrypted Application Data.
8. **Right topology:** NAT changes tuples while often preserving TCP sequences; terminating proxies open new streams requiring request IDs/traces/upstream logs.
9. **Right candidate causes:** distinguish retransmissions, ACK loss, zero window, server think time, proxy retries, FIN/RST, and capture artifacts.
10. **Right timeline and confidence:** log frames/timestamps, request first/last bytes, ACKs, response first/last bytes, clock offsets, capture gaps, and matching logs.
11. **Right security:** capture only authorized content, redact credentials/tokens/PII, and never dump production TLS secrets just to ease debugging.
12. **Verification test:** after an owner-approved change, re-measure with the same client/endpoint/protocol and check TCP/TLS/HTTP/gRPC outcomes—not just an ACK or HTTP header.

**Remember:** **a TCP connection consists of two byte streams that may carry many application transactions; a TCP ACK confirms byte receipt, not HTTP processing.** Wireshark enables request–response correlation once you pick the right connection, respect reassembly and protocol framing, apply HTTP/1.1 vs. HTTP/2 stream semantics properly, and explicitly state what TLS encryption and capture gaps hide. That is the discipline of **NETWORK_TROUBLESHOOTING**: combining packets, SEQ/ACK, logs, and traces to pinpoint symptoms to exact boundaries rather than tuning settings by guesswork.
