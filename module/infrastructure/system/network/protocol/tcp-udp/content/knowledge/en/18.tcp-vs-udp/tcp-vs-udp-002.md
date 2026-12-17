# Comparing Handshake, Header, and Connection State Overhead

Both TCP and UDP carry application data over IP, but their operational overhead differs. TCP must establish and maintain connection state to provide an ordered byte stream, ACKs, retransmission, flow control, and congestion control. UDP sends independent datagrams with a smaller header and no mandatory transport handshake; the application decides whether confirmation, retransmission, or session management is needed.

As a result, TCP typically incurs additional setup, header, and per-connection state overhead. UDP has lower minimum transport overhead, especially for small messages or short exchanges. However, this does not mean UDP is always faster or cheaper across the entire application. If the application must implement ACKs, retries, sequence numbers, security, and congestion control itself, the self-implemented overhead can outweigh the initial savings.

This lesson compares three categories of overhead: **handshake and startup latency**, **headers and on-wire overhead**, and **state and resources at both endpoints**. We then examine approximate calculations, the impact of connection reuse, practical scenarios, and a protocol selection workflow.

## 1. Handshake Overhead and Time Before Sending Data

### TCP Requires Connection Setup

Before regular data transfer, TCP establishes a connection via the three-way handshake:

~~~text
Client                                      Server
  |                                           |
  |---------------- SYN -------------------->|
  |                                           |
  |<------------- SYN + ACK -----------------|
  |                                           |
  |---------------- ACK -------------------->|
  |                                           |
  |========== TCP Connection Ready ==========|
~~~

This process synchronizes initial sequence numbers and confirms that both sides can exchange TCP segments. Under normal network conditions, connection establishment takes roughly one RTT (round-trip time) before the client can send regular application data.

For example, if the RTT between client and server is 40 ms, the TCP handshake alone can add approximately 40 ms before application data starts flowing. This is an idealized estimate; actual duration depends on server processing, packet loss, SYN retransmissions, queuing, and path characteristics.

Once a connection is open, subsequent sends can reuse the same connection. The application does not pay the handshake cost per message if a connection pool or keep-alive mechanism keeps the connection active.

### UDP Can Send the First Datagram Immediately

UDP has no transport-layer handshake. Once the application knows the destination IP address and port, it can send the first datagram immediately:

~~~text
Client                                      Server
  |                                           |
  |------------ UDP datagram ---------------->|
  |                                           |
  |<----------- UDP response -----------------|
  |                                           |
~~~

There are no SYN, SYN-ACK, or ACK messages to open a connection before sending. If the server needs to reply, the application sends another datagram. If confirmation is required that a message was received or processed, the application must define its own application-layer ACK.

A UDP socket can also call `connect()`, but that only sets a default peer and configures local socket behavior. It performs no remote handshake, does not prove the destination port is open, and provides no TCP-like reliability.

### Startup Latency Comparison

| Step | TCP | Raw UDP |
|---|---|---|
| Create local socket | Yes | Yes |
| Establish peer state at transport layer | Three-way handshake | Not required |
| Time before first application segment/datagram | Typically ~1 RTT for handshake, excluding other steps | Can send immediately once destination address is known |
| Confirm peer readiness at transport layer | Yes, within TCP handshake | No |
| Confirm application processed the message | Not guaranteed by handshake alone; requires app response if needed | Requires app response if needed |

UDP eliminates transport handshake cost, but does not eliminate IP routing, queuing, DNS, application processing, or response wait delays. If a UDP application sends a request and waits for a response, the exchange round-trip time still applies.

## 2. TLS and Application Protocols Can Add Overhead

Comparing TCP and UDP requires distinguishing transport handshakes from security handshakes. A traditional HTTPS application runs TLS over TCP:

~~~text
DNS lookup (if needed)
    |
TCP three-way handshake
    |
TLS handshake
    |
HTTP request / response
~~~

With TLS 1.3, a full handshake typically adds another RTT after the TCP connection is established, depending on implementation and configuration. Consequently, a new HTTPS-over-TCP connection may take more than one RTT before application data is securely exchanged. Session resumption and other optimizations can reduce this cost.

Raw UDP does not provide encryption or authentication. If an application needs security, it must use a suitable security protocol. **QUIC** is a prime example: QUIC runs over UDP yet includes a TLS 1.3-based security handshake, connection management, ACKs, retransmission, and congestion control at the QUIC layer. Thus, “using UDP” does not mean “no handshake” when considering the full stack.

### TCP Fast Open and Early Data

Some systems can use TCP Fast Open to send part of the data alongside SYN under specific conditions, relying on cookies and support at both endpoints. This is a specialized optimization, not default behavior you can assume across all clients, servers, or middleboxes. Early data must also account for replay risks and operation semantics.

Similarly, TLS 1.3 0-RTT can allow sending early data on certain resumed connections. 0-RTT data carries replay risks, so it is only suitable for operations designed to be safe if replayed.

When measuring latency, specify whether you are measuring the TCP handshake, TLS handshake, or time to application response. Lumping everything into “connection time” makes it difficult to identify which protocol or phase introduces the delay.

## 3. Header Size: TCP vs. UDP

A header is the control metadata prepended to each segment or datagram. For IPv4, the basic IP header is typically 20 bytes; for IPv6, the base header is 40 bytes. This IP header is shared by both TCP and UDP, excluding IPv6 extension headers or IPv4 IP options.

| Component | Minimum / Typical Size |
|---|---:|
| IPv4 header without options | 20 bytes |
| IPv6 base header | 40 bytes |
| UDP header | 8 bytes |
| Minimum TCP header | 20 bytes |
| TCP options | Can extend the TCP header; maximum TCP header is 60 bytes |

With IPv4 without options:

- IPv4 + UDP has at least 28 bytes of IP and UDP headers.
- IPv4 + TCP has at least 40 bytes of IP and TCP headers.

With an IPv6 base header:

- IPv6 + UDP has at least 48 bytes.
- IPv6 + TCP has at least 60 bytes.

These figures exclude link-layer headers such as Ethernet, VLAN, tunnels, encryption, IPv6 extension headers, TCP options, or other control data. TCP commonly uses options such as MSS, window scaling, SACK permitted, and timestamps to support performance or reliability; these options make real-world TCP headers larger than the minimum.

### Header Overhead Ratio Examples

Suppose an application sends a 20-byte payload over IPv4, ignoring link-layer headers and TCP options:

| Protocol | IP + Transport Header | Payload | Total IP Size | Header Share of Packet |
|---|---:|---:|---:|---:|
| UDP/IPv4 | 28 bytes | 20 bytes | 48 bytes | approx. 58.3% |
| Minimum TCP/IPv4 | 40 bytes | 20 bytes | 60 bytes | approx. 66.7% |

With a 1,000-byte payload, the same minimum headers produce a much lower overhead ratio:

| Protocol | IP + Transport Header | Payload | Total IP Size | Header Share of Packet |
|---|---:|---:|---:|---:|
| UDP/IPv4 | 28 bytes | 1,000 bytes | 1,028 bytes | approx. 2.7% |
| Minimum TCP/IPv4 | 40 bytes | 1,000 bytes | 1,040 bytes | approx. 3.8% |

This shows that header differences are relatively more significant for many small messages. For large data streams, header cost is amortized across many payload bytes. However, TCP also sends ACKs, window updates, retransmissions, and control segments; total actual overhead depends on the exchange pattern.

## 4. TCP Can Generate Additional Control Traffic

Beyond headers on data-bearing segments, TCP exchanges segments carrying no application payload or very little data:

- SYN, SYN-ACK, and ACK during connection setup.
- ACKs to confirm received data.
- FIN and ACK during graceful connection teardown.
- RST when a connection is reset.
- Window updates to announce receive window changes.
- Retransmissions when segments or ACKs are lost.
- Control segments associated with congestion control and state maintenance.

ACKs can be delayed or coalesced per TCP rules, so not every data segment necessarily triggers an immediate separate ACK. SACK and TCP options can also reduce the volume of data that must be retransmitted upon packet loss.

Raw UDP has only an 8-byte header per datagram and does not automatically send ACKs. However, if a UDP application needs confirmation, retries, or state synchronization, it will generate separate control datagrams. In that case, those additional application messages must be counted toward total overhead.

### A Short Request-Response Exchange

~~~text
TCP, new connection:
  SYN
  SYN-ACK
  ACK
  DATA request
  ACK / DATA response (depending on timing and ACK rules)
  FIN / ACK on close if ending the connection

UDP:
  DATA request
  DATA response (if the application requires a reply)
~~~

The diagram illustrates conceptual steps only; TCP can piggyback ACKs with data, delay ACKs, or keep the connection open for reuse. If a TCP connection is already open and reused, the SYN/SYN-ACK/ACK cost does not repeat per request. Thus, comparing a fresh TCP connection per request against a single UDP datagram exaggerates TCP overhead for applications with connection reuse.

## 5. Connection State and Resources at Both Endpoints

### TCP Maintains Per-Connection State

TCP is connection-oriented. Each connection holds dedicated state at both endpoints. Depending on the OS and implementation, this state can include:

- Local and remote endpoints: IP addresses, ports, and protocol.
- TCP state such as `SYN-SENT`, `ESTABLISHED`, `FIN-WAIT`, `CLOSE-WAIT`, or `TIME-WAIT`.
- Sequence number and acknowledgment number.
- Send buffer and receive buffer.
- Advertised receive window and flow control state.
- RTT estimates, retransmission timer, and retransmission state.
- Congestion window, slow-start threshold, and congestion control parameters.
- Negotiated or active TCP options information.

A server can serve many concurrent TCP connections on the same listening port. Each connection is identified by the pair of endpoints and has its own state. As concurrent connections grow, memory for socket buffers, state structures, timers, and scheduling overhead may also increase.

Not every operating system allocates a fixed amount of memory per connection. Buffers may be dynamically allocated, shared, or tuned under load. Therefore, you should not multiply an assumed memory figure by connection count for capacity planning; measure on the target OS and actual workload.

### UDP Has Minimal Transport-Layer State

UDP does not establish reliable per-peer connection state. A bound UDP socket can receive datagrams from many source addresses and send to many peers via `sendto`. The UDP layer does not maintain a sequence space, ACK state, retransmission timers, or congestion window per session like TCP.

Nevertheless, UDP does not mean the entire system is stateless:

- A UDP socket still maintains local state, send/receive buffers, bound address, and permissions.
- A connected UDP socket stores a default peer locally.
- NATs and firewalls can create mappings or state per UDP flow and expire them after inactivity.
- The application may maintain sessions, sequence numbers, timeouts, retransmissions, authentication, and business state.
- Protocols over UDP such as QUIC maintain rich connection state at their own protocol layer.

Hence, UDP's advantage is that the UDP layer does not mandate managing stateful reliable connections like TCP. If the application needs equivalent features, that state can be moved up to the application layer.

### State and Resource Comparison

| Item | TCP | Raw UDP |
|---|---|---|
| Per-peer connection state at transport layer | Yes, per connection | Not required |
| Sequence/ACK state | Yes | No |
| Transport-layer retransmission timer | Yes | No |
| Transport-layer congestion state | Yes | No |
| Send/receive socket buffers | Yes | Yes |
| Server receiving from many peers on one socket | Usually via multiple accepted connections/sockets | Can receive from many peers via the same bound socket |
| Application session state | Optional | Optional if application needs it |
| State created by NAT/firewalls | Possible | Possible |

## 6. Connection Teardown Overhead and Resource Retention

TCP has an orderly connection teardown sequence, typically using FIN and ACK in both directions. After closing, an endpoint may hold the `TIME-WAIT` state for a period per TCP rules to handle delayed segments and protect endpoint reuse. `TIME-WAIT` typically appears on the side that initiates the active close, though details depend on how the close happens and the OS.

If an application creates a new TCP connection for every short request, it generates many handshakes and teardowns while increasing sockets in closing states. This increases CPU load, memory usage, and pressure on ephemeral ports or network state tables.

UDP has no FIN handshake. Closing a UDP socket is a local operation; no mandatory close message is sent to the peer. However, NAT mappings and firewall state may persist until timeout. The application must also expire its own sessions to avoid retaining data and resources longer than necessary.

### Connection Reuse Changes the Comparison

An HTTP client using connection pooling or keep-alive can send many requests over the same TCP connection. Handshake overhead is shared across many requests:

~~~text
TCP connection opened once
    |
    +-- Request 1 / Response 1
    +-- Request 2 / Response 2
    +-- Request 3 / Response 3
    +-- ...
    |
TCP connection closed when no longer needed
~~~

In this scenario, per-request handshake cost drops as the number of requests sharing the connection rises. If a connection is long-lived and carries substantial data, startup cost differences compared to raw UDP become minor relative to total transfer and processing time.

Conversely, for millions of tiny one-off messages sent to many distinct peers, UDP can avoid opening and maintaining individual TCP connections. Still, if the application needs reliability, security, congestion control, or sessions, factor in the cost of those mechanisms before deciding.

## 7. Latency, Throughput, and CPU Cost

Performance cannot be predicted from header size or handshake count alone. Consider the workload:

**Small, one-off messages.** UDP can be advantageous because it sends immediately, has a small transport header, and needs no connection setup. A new TCP connection must pay the handshake and potentially teardown if closed immediately.

**Long data streams.** TCP leverages congestion control, window scaling, ACKs, retransmission, and OS/NIC optimizations. Handshake cost is amortized over large volumes of data. Raw UDP has less transport overhead, but the application must pace sends and handle packet loss.

**Many requests to the same peer.** TCP connection reuse amortizes the handshake. UDP still requires no connection handshake, though an application protocol may require session setup, authentication, or separate state exchange.

**Networks with packet loss or variable RTT.** TCP automatically adjusts retransmissions and congestion control. UDP does not recover on its own; without application-level loss handling, data may be incomplete. If an application implements overly aggressive retries, CPU and bandwidth usage can exceed TCP.

**Very large peer counts.** TCP must maintain state per connection; a UDP socket can serve many peers, yet the application must still bound sessions, buffers, and rates. A UDP server without transport connection state does not mean zero per-datagram cost.

CPU cost also depends on packet size, packets per second, syscalls, data copies, encryption, checksum offload, batching, and implementation details. UDP can reduce certain transport-layer work, but a custom application protocol can increase parsing, ACK, timer, and state management CPU costs.

## 8. Quantitative Comparison Example

Suppose an application sends 100 small requests to the same server. RTT is 30 ms, each request requires one response, and each request carries a 100-byte payload. We examine only startup latency and minimum headers, excluding server processing, TLS, Ethernet, detailed TCP ACKs, or packet loss.

### Case A: TCP Opens a New Connection per Request

Each request requires a TCP handshake before sending application data. Closing the connection after the response adds teardown traffic. Startup cost is roughly 100 times one handshake RTT.

### Case B: TCP Reuses a Single Connection

Only one TCP handshake is needed for all 100 requests. Subsequent requests use the open connection, while still subject to flow control, congestion control, ACKs, and related segment overhead.

### Case C: UDP Request-Response

The application sends 100 request datagrams and receives 100 response datagrams. There is no UDP handshake; if confirmation is needed, the response itself acts as the application confirmation per protocol design. If loss or duplicate protection is needed, ACK/retry state and timeouts must be added.

| Model | TCP Handshakes | Minimum Transport Header |
|---|---:|---:|
| New TCP connection per request | 100 | TCP 20 bytes, excluding options |
| Reused TCP connection | 1 | TCP 20 bytes, excluding options |
| Raw UDP | 0 | UDP 8 bytes |

Total time cannot be derived simply by multiplying `100 × RTT`: multiple requests can run concurrently, TCP can send data before teardown, the server can process concurrently, and reused connections can pipeline or multiplex at the application layer. The table simply illustrates how connection reuse reduces handshake count.

### Header Overhead Estimate for 100 Requests

If each request uses one datagram/segment carrying a 100-byte payload, ignoring responses and control segments:

- Minimum UDP/IPv4: `100 × (20-byte IP + 8-byte UDP) = 2,800 bytes` of headers.
- Minimum TCP/IPv4: `100 × (20-byte IP + 20-byte TCP) = 4,000 bytes` of headers.

This covers only the header overhead of 100 data-carrying packets assuming one request per packet. It omits SYN, ACK, FIN, retransmissions, TCP options, responses, IP fragmentation, Ethernet, and tunnels. Do not use this figure to predict total bandwidth of a real application without measuring actual packetization and traffic patterns.

## 9. When Can UDP Overhead Rise Again?

An application starting with raw UDP may gradually add:

- Sequence numbers to detect loss or out-of-order arrival.
- ACK/NACK to confirm data receipt.
- Retransmissions and timeouts to recover lost datagrams.
- Congestion control to regulate sending rate.
- Flow control or receive window limits to prevent buffer overflow.
- Session IDs, application handshakes, and peer authentication.
- Encryption, integrity protection, and key management.
- Duplicate suppression and idempotency to handle retransmissions safely.

These features introduce extra control packets, timers, state, buffers, and CPU work. If a custom UDP protocol ends up resembling a reliable transport, evaluate whether using a proven protocol like TCP or QUIC is simpler and safer.

QUIC is particularly notable because it runs over UDP yet provides streams, reliability, congestion control, built-in encryption, and multiplexing. Therefore, when comparing “TCP vs. UDP,” clarify whether you mean raw UDP or a higher-layer protocol running over UDP.

## 10. Cost-Based Protocol Selection Workflow

Evaluate based on application requirements:

1. **Session length:** a single message, many short requests, or a long stream?
2. **Concurrent peers:** how many connections or sessions must the server hold?
3. **Startup RTT sensitivity:** can the application tolerate roughly one RTT for a TCP handshake?
4. **Connection reuse capability:** can you use connection pooling, keep-alive, or multiplexing?
5. **Packet size and frequency:** do frequent small payloads make header and packet-per-second overhead significant?
6. **Reliability and ordering:** does the application need every byte/message in order, or can it drop some datagrams?
7. **Congestion control:** who is responsible for throttling send rates when the network is congested?
8. **Security:** do you need TLS over TCP, DTLS for datagrams, or QUIC with built-in TLS?
9. **Resources:** measure socket state, buffers, CPU, timers, memory, and port usage under realistic workloads.
10. **Operability:** how well do firewalls, NATs, load balancers, and monitoring tools in your environment support the protocol?

### Situational Suggestions

| Scenario | Often Reasonable Choice | Reason |
|---|---|---|
| APIs, file transfer, databases requiring complete, ordered data | TCP | Reliability and stream semantics are built in; connections can be reused. |
| Telemetry or small queries tolerating loss and needing immediate send | UDP | No transport handshake; application can drop stale datagrams. |
| Real-time media requiring jitter and loss control | UDP with a suitable media protocol | Application controls playout deadlines and loss handling; congestion control is still needed. |
| Modern web needing multiplexing and lower connection setup cost | Consider QUIC / HTTP/3 | QUIC runs over UDP while providing reliability, TLS, and congestion control. |
| Internal protocol needing simplicity with many requests to the same server | TCP with connection pool | Handshake is shared across many requests, avoiding custom reliability complexity. |

These are starting suggestions, not absolute rules. Measure on the target network and verify application semantics before deciding.

## 11. Measuring and Diagnosing Real-World Overhead

### Measuring the TCP Handshake

In Wireshark, filter for initial SYNs:

~~~text
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Correlate SYN with SYN-ACK to estimate handshake response time. Then locate the ACK completing the handshake and the timestamp when the first application data segment appears. If using TLS, inspect TLS ClientHello/ServerHello and subsequent steps separately to distinguish TCP cost from TLS cost.

### Comparing Headers and Packet Rates

Wireshark can display TCP header length, UDP length, IP total length, and payload length. Check:

- TCP header size and active options.
- Counts of ACK-only, SYN, FIN, and retransmission segments.
- UDP datagram sizes and header-to-payload ratios.
- Packet rate, payload rate, and datagrams lost or duplicated at the application layer.

Example display filters:

~~~text
tcp
tcp.analysis.retransmission
udp
udp.port == 9000
~~~

### Inspecting Socket State

On Linux:

~~~bash
ss -tan
ss -uan
~~~

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection
Get-NetUDPEndpoint
~~~

These commands show TCP socket counts by state and bound UDP endpoints. To assess resource consumption, combine them with memory metrics, concurrent connection counts, buffers, CPU, packet rates, and connection lifetimes. Counting sockets alone is insufficient to determine real cost.

### Designing Fair Benchmarks

When benchmarking TCP and UDP:

- Use the same payload, endpoints, network path, and application load.
- Separate cold connection measurements from warm/reused connections.
- Document whether TLS, QUIC, application ACKs, retries, and congestion control are enabled.
- Measure latency percentiles, throughput, packet loss, CPU, memory, and concurrent socket counts.
- Test both clean networks and paths with high RTT, jitter, packet loss, and competing traffic.
- Do not measure only the `send` syscall time; measure until the destination application receives or completes processing per the test definition.

## 12. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| UDP has no handshake, so no UDP application ever handshakes. | Raw UDP has no transport handshake; an application protocol or QUIC can still establish sessions and security. |
| TCP handshake cost is paid on every single request. | With connection reuse, multiple requests share a single handshake. |
| UDP has a smaller header, so total traffic is always smaller. | Application-added ACKs, retries, security, and congestion control can increase total overhead. |
| TCP is stateful, so it always consumes excessive memory. | State has overhead but is optimized and often dynamically allocated; measure on real workloads. |
| UDP is completely stateless. | Sockets, NATs, firewalls, and applications can still maintain state. |
| TCP is always slower than UDP. | Handshakes add startup latency; with connection reuse, long streams, or lossy networks, results depend on workload and implementation. |
| QUIC is raw UDP, so it lacks reliability. | QUIC runs over UDP but provides its own streams, ACKs, retransmissions, congestion control, and TLS. |

## 13. Key Takeaways

- TCP typically requires ~1 RTT for its three-way handshake before sending regular application data; raw UDP can send its first datagram immediately.
- TLS and application protocols can add handshakes; QUIC runs over UDP yet still performs a security handshake and maintains connection state.
- The UDP header is 8 bytes; the TCP header is at least 20 bytes and can be longer with options.
- The IP header is a shared cost for both TCP and UDP: 20 bytes for basic IPv4, 40 bytes for an IPv6 base header.
- TCP generates additional ACKs, retransmissions, and control segments; raw UDP does not, though applications may add their own.
- TCP maintains per-connection state including sequence numbers, ACKs, buffers, timers, and congestion state. Raw UDP has no per-peer reliable connection state at the transport layer.
- UDP sockets, NATs, firewalls, and applications can still maintain state; “connectionless” does not mean the whole system is stateless.
- Connection pooling and keep-alive reduce per-request TCP handshake cost.
- Do not conclude UDP is always faster or cheaper. Account for reliability, security, congestion control, packet rate, resources, and operational overhead.

### Self-Check

1. Why does the TCP handshake typically add around one RTT before the first application data?
2. If one TCP connection serves 100 requests, how is handshake cost amortized compared to opening 100 separate connections?
3. With IPv4 without options, by how many bytes do minimum IP + UDP and IP + TCP headers differ?
4. Why is the header overhead ratio typically more significant for a 20-byte payload than for a 1,000-byte payload?
5. Name at least four types of TCP state maintained per connection and explain their purpose.
6. Raw UDP has no connection state at the transport layer, yet how can NATs and applications still keep state?
7. Why can QUIC not be called “handshake-less UDP” even though it runs over UDP?
8. When benchmarking TCP against UDP, which cases should be separated so results are not skewed by connection reuse or security?
