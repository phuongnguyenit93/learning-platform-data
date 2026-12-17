# File Transfer, Data Queries, and Business Transactions

Choosing TCP or UDP depends on what guarantees the application needs. File transfers typically need every byte delivered in exact order; data queries need requests paired accurately with responses; business transactions also need to know whether an operation was processed and committed. TCP provides a reliable, ordered byte stream within a connection. UDP sends independent datagrams with lower transport overhead, without built-in acknowledgment, ordering, or retransmission.

There is no rule that TCP is always slow or UDP is always fast. TCP usually fits when an application requires a reliable byte stream and wants built-in retransmission, flow control, and congestion control. UDP fits when datagram boundaries, loss tolerance, or specific latency constraints matter more—or when an upper-layer protocol such as QUIC implements the required guarantees itself.

This lesson applies those distinctions to three workload categories: file transfer, data queries, and business transactions. The focus is selecting a protocol based on completeness, ordering, latency, retry safety, and the confirmation level the application requires.

## 1. Start From Application Requirements

Before choosing a transport protocol, answer these questions:

- Must all data arrive completely?
- Must data segments be delivered strictly in order?
- Is a late, stale message still useful?
- Can the application tolerate losing some updates or samples?
- Does the application need to know whether the peer received, processed, or committed the data?
- Can you build sequence numbers, ACKs, retries, and deduplication at the application layer?
- Must both ends pace transmission according to receiver capacity and network conditions?
- Does message size fit MTU/PMTU or require segmentation?

These questions matter far more than comparing header sizes. A basic UDP header is 8 bytes and a basic TCP header is 20 bytes, yet header difference does not determine total latency. Handshakes, RTT, retransmissions, application framing, buffering, congestion control, and implementation details drive end-to-end performance.

## 2. What Guarantees Do TCP and UDP Provide?

| Property | TCP | UDP |
|---|---|---|
| Model | Connection-oriented, byte stream | Connectionless, datagram |
| Message boundaries | Does not preserve send boundaries; app must add framing | Each datagram preserves its own boundary |
| Ordering | Delivers bytes to the app in order | Datagrams may be lost, duplicated, or arrive out of order |
| Transport reliability | ACKs and retransmissions within connection | No built-in ACK/retransmission |
| Flow control | Receive window protects receiver | App or upper protocol handles it |
| Congestion control | TCP stack regulates send rate | Base UDP has no built-in algorithm; app/upper protocol must handle properly |
| Startup cost | Usually requires TCP handshake before app data exchange | Can send datagram immediately, though app may need its own setup |
| Typical fits | File transfer, database protocols, APIs, transactions needing reliable streams | DNS queries, DHCP, NTP, telemetry, real-time voice/video |
| Security | Commonly paired with TLS | Can use DTLS or upper-layer security; QUIC integrates TLS 1.3 |

TCP guarantees data is delivered to the application in order within a connection if the connection completes cleanly. That does not mean TCP guarantees a file was durably flushed to disk or a transaction was committed. Those outcomes belong to the application and storage layers.

UDP does not prevent an application from building reliability. A protocol over UDP can add sequence numbers, ACKs, retransmissions, flow control, congestion control, and encryption. QUIC is a clear example: it runs over UDP yet provides reliable streams and control mechanisms at the QUIC layer.

## 3. Choosing a Protocol for File Transfer

File transfers usually require every byte to arrive completely and in order. Missing even a small segment can make a file unopenable or corrupt its contents. Consequently, TCP is the common choice for file transfers.

### Why Does TCP Fit?

TCP provides helpful properties for file transfers:

- **Ordered byte stream:** the application reads data in the order sent.
- **ACK and retransmission:** TCP resends unacknowledged segments while the connection can still recover.
- **Flow control:** the receiver advertises capacity so the sender does not overflow buffers.
- **Congestion control:** the sender paces how much data is injected into the network.
- **Transport checksum:** the TCP checksum catches certain segment and pseudo-header errors, though it is not cryptographic authentication.

Familiar file transfer protocols commonly run over TCP, such as HTTPS download/upload, SFTP, and many data synchronization protocols. Applications may use one long-lived TCP connection or open new ones depending on the protocol.

### TCP Does Not Automatically Guarantee a Complete File on Disk

If a connection drops mid-transfer, TCP may surface an error to the application. The application must determine how many bytes were received, what offset to resume from, and how to verify the final contents.

A safe file transfer workflow typically includes:

1. Exchanging filename/ID, expected size, and metadata.
2. Transferring data with framing or a known-length stream.
3. Writing incoming data to a temporary file or staging area.
4. Tracking written offsets and handling connection drop errors.
5. Verifying final size and full-file checksum/hash.
6. Renaming or publishing the file only after verification succeeds.

TCP protects the byte stream during the connection. An application-layer full-file hash or signature verifies final integrity, while a resume mechanism continues from the last byte after opening a new connection.

### Is UDP Suitable for File Transfer?

UDP can be used for file transfer if the application or upper-layer protocol builds all needed mechanisms:

- Block or datagram numbering.
- ACKs or selective acknowledgments.
- Loss and duplicate detection.
- Bounded retransmissions.
- Rate control, congestion control, and pacing.
- Post-receipt file integrity verification.
- Resuming or retransmitting individual blocks after reconnection.

If you have to build all of these yourself, you are inventing a reliable transfer protocol over UDP. Choose that path only with clear technical justification—such as needing a specialized transfer model, integrating with an existing protocol, or enforcing deadline-based retransmission control.

QUIC is another option when you want UDP as the underlying transport while keeping reliable streams. Applications using QUIC avoid rewriting ACKs, retransmissions, flow control, and congestion control from scratch.

| File Transfer Need | Usually Suitable Choice | Reason |
|---|---|---|
| Standard uploads/downloads | TCP or HTTPS over TCP | Reliable byte stream, broad ecosystem and tooling |
| File transfer over HTTP/3 | QUIC over UDP | Reliable streams in QUIC, multiplexing, and built-in security |
| File transfer in specialized networks using UDP | UDP with custom reliable protocol | Only when block, ACK, retry, and congestion control mechanisms are properly designed |
| Sending small, non-critical files where loss is acceptable | UDP may be acceptable | Only when business logic tolerates loss and needs no full confirmation |

## 4. Choosing a Protocol for Data Queries

Data queries typically follow a request/response pattern: the client sends query criteria, and the server processes and returns results. TCP fits many database and API protocols because responses can be large, must be complete, and often contain multiple ordered fields.

### Queries Over TCP

One TCP connection can carry multiple requests and responses over its lifetime. Applications can reuse connection pools to avoid a new handshake for every query.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as TCP
    participant S as Data service
    C->>T: Send framed request
    T->>S: Deliver bytes in order
    S->>T: Send response
    T-->>C: Deliver bytes reliably
    Note over C,S: App matches response to request ID
~~~

TCP does not preserve request boundaries. One write from the client may split across multiple segments, and multiple writes may coalesce. Therefore, the application protocol must define framing, such as:

- A header carrying message length.
- An explicit delimiter, provided payloads cannot contain it unescaped.
- Fixed-size frames.
- A structured format with a length prefix.

The client must also match responses to the right requests. With concurrent requests on one connection, the protocol must specify request IDs or strict response ordering.

### Queries Over UDP

Some short queries suit UDP, especially when a request fits in one datagram and responses are usually small. DNS is a familiar example: a client sends a query datagram and the server returns a response datagram. DNS uses a transaction ID to match replies to queries, alongside application-layer timeouts and retries.

If a DNS response is truncated because it exceeds UDP space, the `TC` flag can instruct the client to retry over TCP. DNS also supports TCP; do not assume DNS runs solely on UDP.

UDP suits queries when:

- Request and response are small and usually finish in one exchange.
- The application has appropriate timeouts, transaction IDs, and retry policies.
- Losing a query can be handled by resending.
- Datagram size is controlled to avoid IP fragmentation.
- The protocol includes appropriate anti-spoofing and anti-abuse protections.

For large responses or queries transferring substantial data, TCP or QUIC usually fits better. UDP does not split responses into reliable datagrams, reorder them, or automatically retransmit lost pieces.

### Read Queries vs. Write Queries Have Different Risks

A read query can usually be resent on timeout, though results may shift between reads due to concurrent updates. If a consistent snapshot is needed, the application must use proper transactions/isolation.

Write queries can cause side effects. If a client times out after sending, the server may already have executed the operation. Resending it as a brand-new operation can create duplicate records or trigger side effects twice. This is an application semantics problem and is not solved merely by picking TCP.

## 5. Choosing a Protocol for Business Transactions

Business transactions include creating orders, booking reservations, debiting accounts, updating records, or issuing control commands. For this workload, the central question is usually: **does the client know what state the operation reached?**

A TCP ACK only confirms that bytes in the stream were acknowledged by the remote TCP stack. It does not prove the application read the request, validated conditions, wrote to the database, or committed the transaction.

### An Indeterminate Outcome Scenario

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Business service
    participant DB as Database
    C->>S: Create order request (R42)
    S-->>C: TCP ACK
    S->>DB: Insert order
    DB-->>S: Commit succeeded
    S--xC: Committed response lost
    Note over C: Timeout; unknown whether order was created
~~~

The client sent the request and may have received a TCP ACK. The server committed the order, yet the response was lost. A timed-out client cannot conclude the request failed. Resending with a new ID could create a second order.

### Request ID and Idempotency

For operations with side effects, assign one ID per logical operation and keep the same ID across retries. The server stores results keyed by that ID to recognize repeat requests.

Example request:

~~~json
{
  "request_id": "order-R42",
  "operation": "create_order",
  "payload": {
    "product_id": "P17",
    "quantity": 2
  }
}
~~~

Example response:

~~~json
{
  "request_id": "order-R42",
  "status": "committed",
  "order_id": "O9001"
}
~~~

If the client resends the same `request_id`, the server can return `O9001` instead of creating a new order. To prevent inconsistencies between writing business data and recording the idempotency key, both updates must be persisted atomically—typically within the same transaction if sharing a database.

Application statuses should have clear semantics:

| Status | Meaning to Define |
|---|---|
| `received` | The application received the request |
| `accepted` | The request passed intake validation or was queued |
| `processing` | Work is actively executing |
| `committed` | Business changes have been durably committed per service guarantees |
| `completed` | Work reached its defined completion criteria |
| `rejected` / `failed` | Cannot execute; return an appropriate error code |

An `accepted` response does not necessarily mean the transaction finished. For asynchronous processing, the client needs a job ID or request ID to query final status.

### TCP or UDP for Transactions?

TCP is usually the simpler and more common choice for business transactions because it offers a reliable, ordered byte stream, flow control, and congestion control. Still, UDP can be used if the upper application protocol thoroughly defines confirmation, retries, deduplication, security, and load control.

For critical transactions, design the application-layer protocol and state machine first; transport is only one piece of the architecture. No transport protocol automatically guarantees a database transaction commits exactly once.

## 6. Latency: Is UDP Always Faster Than TCP?

UDP needs no TCP handshake before sending its first datagram. That can reduce initial round trips for a single small request. However, realistic comparisons must also factor in:

- Must the UDP application set up sessions or exchange tokens itself?
- Must it send application-layer ACKs or retries?
- Can packets get lost and require resending?
- Can a TCP connection be reused?
- Must TCP retransmit a lost segment before delivering subsequent bytes?
- Does the application require security, authentication, or encryption?
- Are appropriate congestion control and pacing in place?

TCP delivers an ordered byte stream. If one segment is lost, later bytes may arrive yet the application cannot read past the gap until missing bytes are recovered. This is head-of-line blocking within a TCP byte stream.

UDP has no transport ordering, so an independent datagram can be processed even if an earlier one was lost. This helps real-time data where fresh samples matter more than old ones. Yet if an app needs ordering or retries, it must implement those itself.

QUIC uses UDP underneath while providing multiple independent streams. Data loss on one stream does not necessarily stall delivery of ready data on another stream. QUIC still employs congestion control and retransmission; it does not eliminate packet loss on the wire.

**Practical takeaway:** UDP can cut transport startup cost, yet does not inherently guarantee lower latency. TCP over an open, reused connection can perform very well. Measure end-to-end request completion time at the application layer rather than just comparing header sizes.

## 7. Data Size and MTU Influence the Choice

TCP segments the byte stream to fit MSS/PMTU and retransmits missing pieces. UDP preserves datagram boundaries; a large datagram can exceed PMTU and either trigger IP fragmentation or be dropped if fragmentation is disallowed.

With UDP, losing one fragment can make the entire datagram impossible to reassemble. Thus, UDP protocols normally cap datagram size, use PMTU discovery, or fragment messages at the application layer.

| Data Pattern | Considerations |
|---|---|
| Large files | TCP/QUIC streams are usually convenient; resume can use app offsets |
| Large query results | TCP or QUIC streams for continuous transfer |
| Small queries, small responses | UDP may fit if transaction IDs, timeouts, and retries are present |
| Small, periodic telemetry | UDP fits if sample loss is tolerable and datagram size is bounded |
| Critical control commands | Needs app ACKs, request IDs, controlled retries, and deduplication on either TCP or UDP |
| Real-time audio/video | UDP/RTP or QUIC/WebRTC depending on architecture; prioritize deadlines and bitrate adaptation |

## 8. Security Is Not Decided by TCP or UDP Alone

Neither TCP nor UDP encrypts application data by itself. Picking TCP does not make data safe; picking UDP does not mean sending plaintext.

Common protection options:

- TLS commonly secures application protocols running over TCP.
- DTLS provides a datagram security model for UDP applications.
- QUIC integrates TLS 1.3 directly into its protocol over UDP.
- Applications must still implement peer authentication, key management, anti-replay, and metadata protection as required.

TCP/UDP checksums only catch certain transmission errors; they are not cryptographic authentication or tamper protection. For business transactions, transport security must accompany authorization checks, request validation, and storage protection.

## 9. Quick Decision Table

| Question | If Answer Is “Yes” | Direction |
|---|---|---|
| Must a complete byte stream arrive in order? | Data cannot be missing or reordered | TCP or QUIC stream |
| Are independent datagrams needed and can old data be dropped? | Each sample has its own deadline | UDP may fit |
| Very small request/response in a single round trip? | App can handle timeouts and retries | UDP may fit |
| Can responses be large or require streaming? | Needs continuous delivery and loss recovery | TCP or QUIC |
| Does the operation have side effects? | Need to know outcome and prevent duplicate execution | Design request IDs/idempotency at app layer; TCP is usually simpler |
| Need low latency alongside reliability? | Need to balance packet loss, ordering, and multiple streams | Evaluate QUIC or specialized protocols |
| Lack resources to build ACKs, retries, congestion control? | Cannot safely implement those mechanisms yourself | Prefer TCP or QUIC over raw UDP |

A selection workflow:

~~~mermaid
flowchart TD
    A[Start from app requirements] --> B{Need complete data in order?}
    B -->|Yes| C{Need a reliable stream?}
    C -->|Yes| D[TCP or QUIC stream]
    B -->|No| E{Independent datagrams, tolerable loss/delay?}
    E -->|Yes| F[Evaluate UDP]
    E -->|No| D
    F --> G{App has proper feedback and congestion control?}
    G -->|Yes| H[UDP per application protocol]
    G -->|No| I[Choose QUIC or add proven reliable protocol]
    D --> J[Design framing, security, and error handling]
    H --> K[Design sequence numbers, timeouts, and rate limits]
    I --> J
~~~

## 10. Design Examples for Three Scenarios

### Scenario A: Downloading a Configuration File

A client downloads a 20 MB config file from a server. The file must be complete and exact. TCP or HTTPS over TCP is a sensible choice. The app uses `Content-Length` or framing to determine size, writes to a temporary file, verifies a hash, and then replaces the target file. On disconnect, the app can resume from an offset if the server supports range/resume.

Raw UDP is unnecessarily complex here because you would have to build block numbering, ACKs, retries, reassembly, congestion control, and file verification yourself.

### Scenario B: Querying Device Status

A client polls a device's current status with a small request. If the response is small and queries can be retried, UDP may work. The protocol needs transaction IDs, timeouts, response validation, and retry caps. If responses are large or carry multi-record results, TCP or QUIC streams are more convenient.

### Scenario C: Creating an Order

A client sends a request to create an order. TCP typically fits because request/response data must be reliable and standard HTTP/API protocols already bring framing, TLS, and tooling. Even so, if the server commits while the reply is lost, the client still needs a request ID/idempotency key to retry safely. TCP ACKs do not replace an application-level `committed` confirmation.

## 11. Testing and Measuring Performance Properly

Never pick a protocol based solely on a `ping` check or a raw throughput benchmark. Measure full application behavior:

- **Latency:** time from when the client sends a request until it receives the application result.
- **Tail latency:** p95/p99 to expose slow cases caused by loss, queuing, or retries.
- **Goodput:** useful application data completed per unit of time.
- **Loss rate:** fraction of datagrams or app messages missing.
- **Retransmissions:** retry counts in TCP or the application protocol.
- **CPU/memory:** cost of framing, encryption, buffer copies, and retry state.
- **Fairness:** impact on other flows sharing the link.
- **Recovery:** time to resume after timeouts, reconnects, or packet loss.

Tests must use identical payloads, paths, load levels, and security requirements. For UDP, implement proper feedback and congestion control before benchmarking heavy loads on shared networks. A fixed-rate UDP blast might show high throughput by shifting packet loss and latency onto competing flows; that is not a fair comparison with TCP.

## 12. Diagnosing With Wireshark and System Tools

### For TCP

Indicators to inspect:

- SYN/SYN-ACK/ACK to identify handshakes and setup time.
- Sequence numbers and ACKs to track acknowledged bytes.
- Retransmissions and duplicate ACKs to locate segment loss.
- Receive window to check whether flow control throttled the sender.
- RTT and response timing to detect queuing delay or slow servers.
- FIN/RST to see how connections terminated.

Display filters:

~~~text
tcp.flags.syn == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.window_size
tcp.flags.reset == 1
tcp.flags.fin == 1
~~~

### For UDP

Indicators to inspect:

- Source and destination addresses/ports.
- UDP Length and datagram sizes.
- Application-protocol transaction IDs or sequence numbers.
- ICMP Port Unreachable, Fragmentation Needed, or Packet Too Big messages.
- Gaps in application sequence numbers if present.
- Packet loss and latency derived from application responses.

Display filters:

~~~text
udp
udp.length > 8
icmp.type == 3
icmpv6.type == 2
~~~

Wireshark observes packets only at the capture point. To pinpoint whether packets dropped at the sender, network, or receiver, capture at multiple points and correlate application logs carrying request IDs. For raw UDP without sequence numbers, a single-sided capture is often insufficient to identify exactly which datagram was lost.

### Linux

~~~bash
# View TCP and UDP sockets
ss -tan
ss -uan

# UDP statistics
netstat -su

# View interface counters
ip -s link show dev eth0

# Capture TCP and UDP for analysis
sudo tcpdump -ni eth0 -s 0 -w transport-check.pcap 'tcp or udp'
~~~

### Windows

~~~powershell
# TCP connections
Get-NetTCPConnection

# UDP endpoints
Get-NetUDPEndpoint

# Protocol statistics
netstat -s -p tcp
netstat -s -p udp
~~~

When correlating, align packet timestamps with request ID logs, application read times, processing state, and commit outcomes. Packet captures reveal transport behavior; application logs and business records show how far a request actually progressed.

## 13. Common Mistakes When Choosing TCP/UDP

| Mistake | Correct Understanding |
|---|---|
| UDP is always faster than TCP | UDP omits some transport machinery; packet loss, app retries, and custom handshakes can raise total latency. |
| TCP guarantees the transaction committed | TCP ACKs confirm TCP-layer bytes only; the application must return explicit business status. |
| UDP cannot transfer files reliably | You can build a reliable protocol over UDP, though you must implement many mechanisms or use QUIC. |
| TCP preserves boundaries of each `send()` | TCP is a byte stream; the application must frame requests and responses. |
| UDP suits every small request | Account for retries, spoofing, amplification, datagram size, and congestion control requirements. |
| Increasing retries always increases reliability | Excessive retries can amplify congestion or trigger duplicate side effects. |
| Picking the transport is all that matters | Application framing, timeouts, idempotency, security, flow control, and congestion control remain crucial. |
| Seeing UDP in a capture means no congestion control exists | Upper-layer protocols like QUIC can implement their own flow and congestion control. |

## 14. Self-Check

1. **A large file transfer needs every byte in order.** TCP or a QUIC stream usually fits; the app still needs to verify the file and support resume if needed.
2. **A small DNS query with a small response.** UDP usually fits because request/response are independent, though the client still needs transaction IDs, timeouts, and retries.
3. **A DNS response is truncated.** The client can retry over TCP; DNS does not rely exclusively on UDP.
4. **An order-creation API receives a TCP ACK, yet the client times out before the reply.** Business outcome is unknown; query status or retry using the same idempotency key.
5. **A latest-state datagram arrives past its deadline.** The application can drop old datagrams instead of retransmitting if business logic permits.
6. **An application needs reliable streams yet wants to run over UDP.** Evaluate QUIC rather than building ACKs, retransmissions, flow control, and congestion control from scratch.
7. **A UDP benchmark beats TCP while spiking loss and p99 latency.** That result is not better if it violates quality and fairness targets.
8. **A TCP connection is already reused.** You avoid repeating handshakes per request on the same connection; UDP's startup edge may become negligible.

When picking TCP or UDP, start from data semantics and business state. File transfers and large query results generally need reliable streams; short queries or real-time data can use UDP if the app enforces proper timeouts, feedback, and load policies. For side-effecting transactions, request IDs, idempotency, and commit confirmations matter far more than checking TCP ACKs. TCP, UDP, and upper-layer protocols like QUIC are different tools; the right choice satisfies correctness, latency, and operational requirements.
