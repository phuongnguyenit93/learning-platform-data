# HTTP/1.1 and HTTP/2 Use TCP, While HTTP/3 Uses QUIC Over UDP

HTTP is an application protocol used to exchange requests and responses on the Web. HTTP/1.1 and HTTP/2 typically run over TCP; HTTP/3 runs over QUIC, a transport protocol implemented on top of UDP. This shift changes how data is multiplexed into streams, recovered upon packet loss, encrypted, and handled under latency.

It is vital to distinguish that **HTTP defines request/response semantics**, while TCP or QUIC provides data transport. Running HTTP/3 over UDP does not mean each HTTP request is a best-effort UDP datagram. QUIC builds connections, reliable streams, ACKs, retransmission, flow control, and congestion control on top of UDP.

## 1. High-Level View of All Three Versions

| Version | Common Transport Protocol | How Data Is Organized | Typical Encryption |
| --- | --- | --- | --- |
| HTTP/1.1 | TCP | Text-based messages; typically one request/response at a time per connection, with persistent connections | TLS when using HTTPS |
| HTTP/2 | TCP | Binary framing, multiple HTTP streams multiplexed on one TCP connection | TLS with ALPN `h2` in common browser deployments; can also run cleartext in some environments |
| HTTP/3 | QUIC over UDP | Multiple HTTP streams over one QUIC connection; each stream has independent ordering and recovery | TLS 1.3 integrated into QUIC; ALPN `h3` |

```mermaid
flowchart TB
    A[HTTP/1.1] --> B[TCP connection]
    C[HTTP/2] --> D[TCP connection]
    E[HTTP/3] --> F[QUIC connection]
    F --> G[UDP datagrams]
    B --> H[IP network]
    D --> H
    G --> H
```

HTTP/1.1 and HTTP/2 use TCP for a reliable, ordered byte stream. HTTP/3 uses QUIC for multiple independent streams along with integrated security and packet-loss recovery at the transport layer. All three still share core HTTP concepts such as methods, status codes, headers, and bodies.

## 2. HTTP/1.1 Over TCP

HTTP/1.1 typically sends requests and responses as structured text. Headers and bodies travel over a TCP connection. Persistent connections (`keep-alive`) allow reusing the same TCP connection for sequential requests instead of establishing a new connection for each request.

A typical HTTP/1.1 exchange:

```text
Client                         Server
  |---- GET /index.html --------->|
  |<--- 200 OK + HTML -------------|
  |---- GET /style.css ----------->|
  |<--- 200 OK + CSS --------------|
```

HTTP/1.1 supports pipelining, allowing clients to send multiple requests without waiting for earlier responses. However, responses must still arrive in request order on the same connection. One slow response at the front stalls later responses behind it, so pipelining saw limited browser adoption. In practice, browsers commonly open multiple parallel TCP connections to load assets concurrently.

HTTP/1.1 lacks HTTP/2-style independent multi-stream multiplexing on one connection. Opening multiple TCP connections increases concurrency at the cost of extra handshakes, TLS sessions, sockets, and server resources.

## 3. HTTP/2 Multiplexing Over TCP

HTTP/2 replaces text formatting with binary framing. One connection carries multiple HTTP streams; frames from different streams are interleaved over a single TCP connection. This lets many requests and responses proceed concurrently without opening a separate TCP connection for each request.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    par Stream 1
        C->>S: HEADERS stream 1
        S-->>C: DATA stream 1
    and Stream 3
        C->>S: HEADERS stream 3
        S-->>C: DATA stream 3
    and Stream 5
        C->>S: HEADERS stream 5
        S-->>C: DATA stream 5
    end
```

Multiplexing prevents a slow HTTP response from blocking other responses at the HTTP layer. However, frames from all streams still ride inside a single TCP byte stream. If one TCP segment is lost, TCP must recover the missing byte gap before delivering subsequent bytes in order to the HTTP/2 parser. Consequently, data for many HTTP streams can stall together on a single TCP packet loss. This is **transport-level head-of-line (HOL) blocking**.

HTTP/2 still benefits from TCP retransmission, sequencing, flow control, and congestion control. Yet multiplexing cannot eliminate HOL blocking at the TCP layer.

HTTP/2 also uses HPACK for header compression and enforces flow control at both connection and stream levels. Flow-control windows let receivers throttle incoming `DATA`, though all frames still funnel through a single TCP stream.

## 4. HTTP/3 Over QUIC and UDP

HTTP/3 keeps HTTP semantics while replacing TCP with QUIC. QUIC runs over UDP and implements the needed transport functions itself:

- Connection establishment and Connection ID management.
- Reliable, ordered byte streams scoped to individual streams.
- ACK ranges and lost-data recovery.
- Per-connection and per-stream flow control.
- Congestion control and pacing.
- Encryption, authentication, and TLS 1.3 integration.

A QUIC connection can hold many streams. HTTP/3 generally uses bidirectional streams for request/response exchanges, while unidirectional streams handle control streams, QPACK, and other protocol functions.

```mermaid
flowchart TB
    A[HTTP/3] --> B[QUIC connection]
    B --> C[HTTP request stream 0]
    B --> D[HTTP request stream 4]
    B --> E[HTTP request stream 8]
    B --> F[Control / QPACK streams]
    B --> G[QUIC packets]
    G --> H[UDP]
    H --> I[IP network]
```

Base UDP does not guarantee delivery, ordering, or retransmission. QUIC builds those guarantees on top of UDP. Thus, an HTTP/3 request over a QUIC stream is still retransmitted and delivered in order within that stream, even though underlying UDP datagrams carrying QUIC packets can drop or arrive out of order.

QUIC recovers missing data/frames rather than necessarily resending the exact original UDP packet. A fresh QUIC packet can bundle retransmitted stream frames alongside new frames.

## 5. Why Does HTTP/3 Reduce Transport-Level Head-of-Line Blocking?

In HTTP/2 over TCP, every byte on the connection must be delivered strictly in TCP order. If a segment carrying bytes for stream 1 drops, TCP cannot pass later bytes up to the HTTP/2 parser even if those bytes contain intact frames for stream 3 or stream 5 that already arrived.

QUIC tracks independent sequence spaces per stream. If data on stream A is lost, QUIC holds stream A for recovery while continuing to deliver complete data on stream B to the application. This removes the connection-wide byte-stream HOL blocking imposed by TCP.

| Packet Loss Scenario | HTTP/2 over TCP | HTTP/3 over QUIC |
| --- | --- | --- |
| A segment/packet carrying stream A data drops | TCP byte stream has a gap; later bytes on the connection are held back | Stream A waits for missing data; complete data on stream B can still be delivered |
| One stream receives data slowly | Can stall other streams if TCP withholds subsequent bytes | Usually isolated to the affected stream, subject to frames and shared resources |
| Congestion on the network path | Affects the TCP connection | QUIC congestion control is still shared across all streams in the connection |

QUIC does not remove every kind of stall. Streams still share the congestion window, network path, connection-level flow control, and endpoint resources. If the connection encounters congestion or exhausts connection-level flow control, multiple streams slow down together. An individual HTTP/3 stream also waits if earlier bytes in that same stream are lost.

## 6. QUIC Still Provides Reliability Despite Running Over UDP

A common misconception is: “HTTP/3 runs on UDP, so it is unreliable.” In reality, UDP is only the minimal datagram layer QUIC uses to send packets. QUIC handles:

1. Numbering packets and receiving ACK ranges.
2. Detecting packet loss via ACKs and timers.
3. Retransmitting needed stream/frame data in new packets.
4. Enforcing byte order inside each reliable stream.
5. Managing flow and congestion control to protect receivers and networks.

QUIC can also carry unreliable datagrams via the QUIC DATAGRAM extension if negotiated and used by an application. However, standard HTTP/3 requests and responses use reliable QUIC streams, not best-effort QUIC DATAGRAMs.

## 7. Connection Setup and TLS

HTTP/1.1 and HTTP/2 over HTTPS normally establish a TCP connection and then run a TLS handshake. HTTP/2 is commonly negotiated via ALPN with protocol identifier `h2`; HTTP/1.1 uses `http/1.1`.

QUIC integrates TLS 1.3 directly into connection setup. The QUIC handshake exchanges transport parameters and the TLS handshake together, reducing round trips compared to separate TCP and TLS setups. HTTP/3 is identified via ALPN `h3`.

| Phase | HTTPS HTTP/1.1 or HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Transport setup | TCP handshake | QUIC handshake over UDP |
| TLS | TLS handshake runs over TCP after TCP connects | TLS 1.3 integrated inside the QUIC handshake |
| ALPN | `http/1.1` or `h2` | `h3` |
| Application data | HTTP messages/frames over a TCP byte stream | HTTP/3 frames over QUIC streams |

QUIC can support 0-RTT when resuming a prior connection using cached session state. 0-RTT lets the client send early data sooner, though early data carries replay risk. Servers and applications must restrict 0-RTT to operations safe under replay; never send non-idempotent mutations simply to shave latency.

## 8. HTTP/3 Discovery and Fallback

Clients and servers must agree on the HTTP version. HTTP/3 is typically advertised via DNS `HTTPS`/`SVCB` records or the HTTP `Alt-Svc` header, depending on deployment. Once aware that an endpoint supports HTTP/3, the client can attempt QUIC over UDP, usually on port 443.

If UDP is blocked by firewalls or middleboxes, the QUIC connection may fail to establish. The client can continue using HTTP/2 or HTTP/1.1 over TCP if the endpoint serves them and the client supports fallback. Discovery details, timeouts, and fallback behavior depend on the browser, client, server, and network environment.

Consequently, a site supporting HTTP/3 typically maintains TCP support as well. When troubleshooting failures, inspect both UDP/QUIC and TCP rather than looking only at application-level HTTP status codes.

## 9. Header Compression: HPACK and QPACK

HTTP/2 uses HPACK for header compression. HTTP/3 uses QPACK, designed to work across independent QUIC streams. QPACK avoids relying on a single global byte order like HPACK over TCP, yet blocking can still occur if a stream references a dynamic table entry that has not yet arrived on the encoder stream or been acknowledged by the decoder.

This means HTTP/3 mitigates transport-level HOL blocking without guaranteeing absolute stream independence under all circumstances. Header compression and resource limits can still introduce cross-stream dependencies.

## 10. When Does HTTP/3 Have an Advantage?

HTTP/3 can be especially beneficial when:

- Users connect over cellular networks or paths experiencing packet loss and reordering.
- A single connection runs many concurrent requests and needs to avoid TCP-level HOL blocking.
- Clients frequently switch networks, such as moving from Wi-Fi to cellular; QUIC Connection IDs and path validation support connection migration under appropriate conditions.
- Cutting connection-setup latency materially improves user experience.

HTTP/2 still performs very well on stable networks with well-tuned TCP stacks and efficient servers. HTTP/3 also carries UDP/QUIC, encryption, packet-processing, and firewall/load-balancer operational costs. No single version is universally faster across every network or workload.

## 11. Summary Comparison Table

| Property | HTTP/1.1 + TCP | HTTP/2 + TCP | HTTP/3 + QUIC/UDP |
| --- | --- | --- | --- |
| Multiplex multiple requests on one connection | Not via HTTP/2-style streams; typically sequential or multiple connections | Yes | Yes |
| Transport-level HOL on packet loss | Yes, within TCP connection | Yes, affects shared byte stream | No shared byte-stream stall across QUIC streams |
| Lost-data recovery | TCP retransmission | TCP retransmission | QUIC loss detection and frame/data retransmission |
| Data ordering | Ordered TCP byte stream | Ordered TCP byte stream; HTTP streams multiplexed inside | Ordered within each QUIC stream |
| Congestion control | TCP | TCP | QUIC |
| Typical encryption | TLS | TLS | TLS 1.3 integrated into QUIC |
| Header compression | No HPACK/QPACK | HPACK | QPACK |
| Requires UDP permitted | No | No | Yes |
| Connection migration | Depends on re-establishing TCP connection | Depends on TCP connection | Supported by QUIC via Connection IDs/path validation |

## 12. Diagnosing HTTP/1.1, HTTP/2, and HTTP/3

When users report slow page loads or hanging requests, verify the actual HTTP version before guessing:

1. In browser developer tools, inspect the request's Protocol column if enabled; values may show `http/1.1`, `h2`, or `h3`.
2. Check server access logs and load balancer logs to see which version was negotiated.
3. For HTTP/1.1 and HTTP/2, capture TCP traffic to inspect handshakes, retransmissions, RTT, duplicate ACKs, and TCP windows.
4. For HTTP/3, capture UDP (typically port 443) and inspect with a QUIC-capable Wireshark build; payloads are encrypted, so an authorized TLS key log is needed for decryption.
5. Check whether firewalls/NATs pass UDP and whether fallback to TCP occurred.
6. Correlate request timings across browser, proxy, server, and backend to separate transport delays from application processing time.

Useful Wireshark filters:

```text
# TCP HTTPS typically used by HTTP/1.1 and HTTP/2
tcp.port == 443

# QUIC/HTTP/3 typically uses UDP 443
udp.port == 443

# Only TCP retransmissions identified by Wireshark
tcp.analysis.retransmission
```

These filters narrow down traffic; they cannot identify HTTP versions on their own when payloads are encrypted. Combine them with ALPN, the browser Protocol column, server logs, and the QUIC dissector.

On Linux, capture both TCP and UDP port 443:

```bash
sudo tcpdump -nn -i any '(tcp port 443) or (udp port 443)' -w web-transport.pcap
```

## 13. Key Takeaways

- HTTP/1.1 and HTTP/2 typically run over TCP; HTTP/3 runs over QUIC on top of UDP.
- HTTP/2 multiplexes streams yet still suffers transport-level HOL blocking from TCP's ordered byte stream.
- QUIC provides reliable streams, ACKs, retransmissions, flow control, and congestion control over UDP.
- HTTP/3 recovers lost data per stream, reducing how often packet loss on one stream stalls other streams.
- QUIC streams still share connection-level congestion control and resources; HTTP/3 does not eliminate all waiting.
- HTTP/3 integrates TLS 1.3 into QUIC with ALPN `h3`; HTTP/2 typically uses ALPN `h2`.
- QUIC 0-RTT carries replay risk; restrict it to operations permitted by application safety policy.
- Blocked UDP can cause clients to fall back to HTTP/2 or HTTP/1.1 over TCP.
- When diagnosing, check HTTP version, transport, ALPN, packet loss, firewalls, and server processing time.
