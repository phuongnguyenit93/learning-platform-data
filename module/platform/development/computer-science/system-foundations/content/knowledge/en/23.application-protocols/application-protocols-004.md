# HTTP/1.1, HTTP/2, HTTP/3, and How Connections and Streams Are Organized

A web page may load HTML, CSS, JavaScript, images, and API data from the same server. If every resource required establishing a separate connection, handshake overhead, network latency, and server resource consumption would increase. Modern HTTP versions improve how connections are reused and how multiple requests are organized over the same transport path.

**HTTP/1.1**, **HTTP/2**, and **HTTP/3** preserve the application-layer request/response model, but differ in framing, multiplexing, and transport layers. HTTP/1.1 typically transmits textual messages over TCP; HTTP/2 splits messages into frames and multiplexes multiple streams over a single TCP connection; HTTP/3 uses HTTP frames over QUIC streams, a transport protocol running on UDP.

This lesson belongs to the **Application Protocols** chapter in the computer science system foundations track. Learners will distinguish connections from streams, explain persistent connections, pipelining, multiplexing, and head-of-line blocking, understand flow control alongside header compression, and identify how TLS, TCP, and QUIC participate in connection setup.

## 1. Connections and streams are two different concepts

A **connection** is a transport relationship between two endpoints. It provides a data exchange path and properties such as identification, state, security, congestion control, or retransmission depending on the protocol.

A **stream** is a logical sequence of data organized inside a connection. A protocol may support one or multiple streams on the same connection. Each stream can carry a request/response or an independent data exchange according to protocol rules.

Do not equate an HTTP stream with a TCP connection:

- HTTP/1.1 does not define multiplexing multiple independent streams on one connection. It exchanges messages sequentially over the connection.
- HTTP/2 defines logical streams at the HTTP/2 layer. Multiple streams are multiplexed using frames over a single TCP connection.
- HTTP/3 uses streams provided by QUIC. Multiple streams can progress independently over a single QUIC connection.

~~~mermaid
flowchart TB
    subgraph H1["HTTP/1.1"]
        C1["One TCP connection"]
        M1["Sequential request/response messages"]
        C1 --> M1
    end
    subgraph H2["HTTP/2"]
        C2["One TCP connection"]
        S21["Stream 1"]
        S23["Stream 3"]
        S25["Stream 5"]
        C2 --> S21
        C2 --> S23
        C2 --> S25
    end
    subgraph H3["HTTP/3"]
        C3["One QUIC connection"]
        S31["QUIC stream A"]
        S32["QUIC stream B"]
        S33["QUIC stream C"]
        C3 --> S31
        C3 --> S32
        C3 --> S33
    end
~~~

The diagram illustrates logical organization. An HTTP/2 stream is not a separate TCP socket; an HTTP/3 stream is not a separate UDP socket either. Streams share the connection and its underlying transport resources.

## 2. HTTP/1.1: textual messages and persistent connections

HTTP/1.1 is standardized in RFC 9112. A message has a request line or status line, header fields, a blank line, and content if present. Example:

~~~http
GET /images/logo.png HTTP/1.1
Host: www.example.com
Accept: image/avif,image/webp,image/*

~~~

Response part:

~~~http
HTTP/1.1 200 OK
Content-Type: image/png
Content-Length: 2048

...2048 bytes of data...
~~~

HTTP/1.1 supports **persistent connections**. After a response finishes, the client can send the next request over the same TCP connection instead of closing the connection and handshaking again. This is the default behavior in HTTP/1.1 unless a connection-close directive is present.

The Connection header can control certain hop-by-hop properties of the connection:

~~~http
Connection: close
~~~

This directive requests closing the connection after the current message completes. `Connection: keep-alive` is often seen in HTTP/1.0 or legacy systems; HTTP/1.1 uses persistent connections by default and usually does not need to send it.

### How does an HTTP/1.1 connection process requests?

In common usage, a client sends one request, waits for the response to complete, and then sends the next request on the same connection. Once a response finishes, the connection can continue to be reused.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request A
    S-->>C: Response A
    C->>S: Request B
    S-->>C: Response B
    C->>S: Request C
    S-->>C: Response C
~~~

Reusing connections reduces TCP and TLS setup overhead for subsequent requests. However, a slow request can make subsequent requests wait if the client uses only one connection and awaits responses sequentially.

## 3. HTTP/1.1 pipelining and head-of-line blocking

**HTTP pipelining** allows a client to send multiple requests on the same connection without waiting for previous responses to finish. The server must still send responses in the exact order of the requests on that connection.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request A
    C->>S: Request B
    C->>S: Request C
    S-->>C: Response A (slow)
    S-->>C: Response B
    S-->>C: Response C
~~~

If processing Request A is slow, Responses B and C cannot overtake Response A on the same connection. This is **head-of-line blocking (HOL blocking)** at the HTTP/1.1 layer: the message at the head forces messages behind it to wait.

Pipelining is rarely deployed widely in browsers and web infrastructure because handling, retries, and proxy compatibility are complex. A practical workaround historically used was opening multiple parallel TCP connections to the same host. Each connection handles one or a sequence of separate requests, though this consumes extra sockets, memory, handshakes, and server resources.

Persistent connections and pipelining are two distinct features:

- Persistent connections allow reusing a connection after the previous message finishes.
- Pipelining allows sending the next request before receiving the response to the previous request.

A client can use persistent connections without using pipelining.

## 4. Framing and determining message boundaries in HTTP/1.1

HTTP/1.1 transmits data over a TCP byte stream. TCP does not preserve application message boundaries, so HTTP needs rules to determine which part belongs to headers, which belongs to the body, and when a message ends.

Common mechanisms:

- **Content-Length:** explicitly states the byte count of the message content.
- **Transfer-Encoding: chunked:** divides content into chunks with declared sizes, ending with a zero-length chunk and optional trailers.
- **No body by semantics:** certain responses such as 204 or 304 carry no message content; responses to HEAD also carry no body even if metadata describes the corresponding GET body.
- **Connection close:** in some responses, closing the connection can mark the end of content when no other suitable length mechanism applies.

Chunked example:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
Hello
6
 World
0

~~~

Each chunk starts with its length in hexadecimal, followed by CRLF and the data. Chunk `0` marks the end of the chunked content.

An HTTP/1.1 message with malformed framing or conflicting `Content-Length` and `Transfer-Encoding` can cause proxies and servers to interpret boundaries differently. This discrepancy is a cause of request smuggling. Senders must not send both fields in a conflicting manner; servers and proxies should normalize, reject, or close the connection when receiving suspicious messages per safety rules.

## 5. HTTP/2: binary framing and multiplexing

HTTP/2 is standardized in RFC 9113. It preserves HTTP request/response semantics while changing how messages are transmitted: instead of textual request lines and headers as in HTTP/1.1, HTTP/2 splits data into **binary frames**.

Frames are tagged with a stream ID. Multiple streams can share one TCP connection; frames from different streams are interleaved on the same connection. The server and client reassemble frames by stream ID to reconstruct each logical message.

~~~mermaid
flowchart TB
    TCP["One TCP connection"]
    F1["HEADERS stream 1"]
    F2["HEADERS stream 3"]
    F3["DATA stream 1"]
    F4["DATA stream 5"]
    F5["DATA stream 3"]
    F6["DATA stream 1 END_STREAM"]
    TCP --> F1 --> F2 --> F3 --> F4 --> F5 --> F6
~~~

For example, a client can send requests for HTML on stream 1, CSS on stream 3, and an image on stream 5. Frames from these streams can be transmitted interleaved without waiting for the entire HTML response to finish before sending the CSS response.

### Stream ID

In HTTP/2, each stream has a non-zero 31-bit ID. Under standard rules:

- Client-initiated streams use odd IDs.
- Server-initiated streams use even IDs.
- Stream 0 is reserved for connection-control frames and does not carry a normal request/response.

A stream has its own state and lifecycle. A stream can end independently via the `END_STREAM` flag on an appropriate frame or be canceled via `RST_STREAM`. Ending one stream does not imply closing the entire TCP connection.

## 6. Common HTTP/2 frames

| Frame | Role |
|---|---|
| DATA | Carries message content |
| HEADERS | Carries header fields or starts a header block |
| CONTINUATION | Continues an incomplete header block |
| SETTINGS | Exchanges connection parameters |
| WINDOW_UPDATE | Updates flow control limits |
| RST_STREAM | Cancels a stream |
| PING | Checks liveness and measures connection-level round-trip |
| GOAWAY | Signals no new streams will be accepted and assists graceful connection shutdown |
| PRIORITY | Legacy stream prioritization mechanism; no longer the primary prioritization mechanism in RFC 9113 |

HTTP/2 uses `HEADERS` and `DATA` frames to carry requests/responses. A header block can be split across multiple frames; `CONTINUATION` continues the unfinished header portion. `SETTINGS` frames are exchanged when initializing a connection and can update parameters per protocol rules.

## 7. Multiplexing does not eliminate all head-of-line blocking in HTTP/2

HTTP/2 multiplexes multiple streams over one TCP connection. If one response has a large payload, frames from other streams can still be interleaved, avoiding HOL blocking caused by HTTP/1.1 response ordering.

However, TCP provides an ordered byte stream. If a TCP segment is lost, TCP must retransmit the missing bytes before delivering subsequent data in order to the application. HTTP/2 frames belonging to multiple streams sharing that connection can all be delayed together, even if frames for other streams have already arrived at the receiver.

This is **transport-level head-of-line blocking**:

~~~mermaid
flowchart TD
    A["TCP connection carrying frames of streams 1, 3, 5"]
    A --> LOSS["One TCP segment is lost"]
    LOSS --> RETX["TCP waits to retransmit segment"]
    RETX --> WAIT["Data after the loss point is not yet delivered to HTTP/2"]
    WAIT --> ALL["Multiple HTTP/2 streams are affected together"]
~~~

Thus, HTTP/2 improves multiplexing at the HTTP layer while still inheriting TCP's ordering and retransmission mechanics. This was a major motivation for HTTP/3.

## 8. Flow control in HTTP/2

Flow control ensures a sender does not transmit data faster than the receiver can accept or process it. HTTP/2 provides flow control at two scopes:

- **Per-stream flow control:** limits the amount of `DATA` that can be sent on each individual stream.
- **Connection-level flow control:** limits the total amount of `DATA` in flight across the entire connection.

The receiver advertises window increments using `WINDOW_UPDATE`. As the application reads and frees data, it can enlarge the window so the sender can continue. Flow control prevents one stream or connection from overflowing the receiver's buffers.

Flow control differs from **congestion control**:

- Flow control protects the receiver's capacity to accept data.
- Congestion control adjusts sending rates to avoid overloading the network.

HTTP/2 flow control applies to `DATA` frames, not all frame types. This mechanism does not replace TCP congestion control.

## 9. Header compression: HPACK in HTTP/2

Requests/responses often repeat many headers such as `:method`, `:scheme`, `:authority`, `:path`, `user-agent`, and `cookie`. Resending full text strings on every request wastes bandwidth.

HTTP/2 uses **HPACK** to compress header blocks. HPACK combines:

- A static table containing common fields.
- A dynamic table updated during the exchange.
- Index encoding or literal values to represent headers.

Header compression reduces redundant data, especially when many requests share metadata. The dynamic table maintains per-connection state and must remain synchronized between both peers.

HTTP/2 does not compress `DATA` bodies with HPACK. `Content-Encoding` such as `gzip` or `br` is a separate HTTP-layer content encoding mechanism.

## 10. HTTP/3: HTTP over QUIC

HTTP/3 is standardized in RFC 9114. It uses **QUIC**, a transport protocol running over UDP, to provide reliable, encrypted connections, streams, and congestion control.

QUIC is not simply sending HTTP directly over UDP. It manages on its own:

- Connection establishment and security handshake based on TLS 1.3.
- Reliable data delivery within each stream.
- Packet loss detection and retransmission of needed data.
- Congestion control.
- Connection-level and stream-level flow control.
- Connection identification via connection IDs, supporting certain network address change scenarios.

HTTP/3 uses HTTP frames inside QUIC streams. Normal requests and responses use bidirectional streams; control streams and header compression use several unidirectional streams.

~~~mermaid
flowchart TB
    HTTP["HTTP/3: HEADERS, DATA, SETTINGS"]
    Q["QUIC streams and connection"]
    TLS["TLS 1.3 integrated in QUIC handshake"]
    UDP["UDP datagrams"]
    IP["IP network"]
    HTTP --> Q
    TLS --> Q
    Q --> UDP --> IP
~~~

QUIC commonly uses UDP port 443 for HTTP/3 on the Internet, though the specific port can be configured. Using UDP makes implementing QUIC in user space easier across many operating systems and avoids modifying kernel TCP stacks to add new features.

## 11. HTTP/3 streams and reducing HOL blocking

QUIC provides independent streams. Data within each stream is delivered reliably and in order, but losing a packet containing data for one stream does not inherently block delivering complete received data for another stream.

~~~mermaid
flowchart TD
    Q["One QUIC connection"]
    S1["Stream A: data lost"]
    S2["Stream B: data fully received"]
    S3["Stream C: data fully received"]
    Q --> S1
    Q --> S2
    Q --> S3
    S1 --> WAIT["Waits for retransmission of Stream A data"]
    S2 --> OK1["Stream B can proceed"]
    S3 --> OK2["Stream C can proceed"]
~~~

This is a key difference from multiple HTTP/2 streams sharing a single TCP byte stream. HTTP/3 reduces transport-layer HOL blocking between streams.

This does not mean packet loss has no performance impact. Packet loss still consumes bandwidth, shrinks the congestion window, or affects overall connection throughput. Data following a loss point within the same QUIC stream must still wait to preserve stream order. Streams also share the network path and the connection's congestion control.

## 12. QUIC connection IDs and network path changes

A traditional TCP connection is primarily identified by the 4-tuple of source/destination IP addresses and source/destination ports. When a device switches from Wi-Fi to cellular, its IP address or port can change, so the old TCP connection no longer matches the tuple.

QUIC uses a **Connection ID (CID)** to identify a connection more independently of the current network address. This allows QUIC to support connection migration in protocol-permitted scenarios:

1. The client is connected over Wi-Fi.
2. The device switches to a cellular network and obtains a new IP/port.
3. QUIC uses the connection ID to recognize the existing connection and performs path validation.
4. If path validation succeeds, the connection can continue over the new path.

Migration is not guaranteed in every environment. NATs, firewalls, network policies, servers, and clients can all affect it. QUIC also includes protections against attackers spoofing source addresses and hijacking resources.

## 13. Header compression: QPACK in HTTP/3

HTTP/3 uses **QPACK** instead of HPACK. Both leverage static tables, dynamic tables, and indexed representations to shrink header sizes. However, QPACK is designed for QUIC's environment of multiple independent streams.

HPACK in HTTP/2 can create sequential dependencies between dynamic table updates and header block decoding. In a multiplexed TCP environment, this synchronization can interact with HOL blocking. QPACK separates dynamic table updates onto unidirectional control streams while letting header blocks express dependency requirements so the decoder does not stall indefinitely.

QPACK defines the following concepts:

- **Encoder stream:** carries dynamic table update instructions from the encoder.
- **Decoder stream:** carries acknowledgments or requests from the decoder.
- **Header block:** contains the header representation of a request/response.
- **Required Insert Count:** indicates the table update state required to decode the header block.

This design helps prevent header compression dependencies from undermining QUIC stream independence. Still, if a header block references an entry not yet delivered to the decoder, decoding that header block may have to wait.

## 14. Connection setup: TCP/TLS vs. QUIC

### HTTP/1.1 and HTTP/2 over TCP

With HTTPS using HTTP/1.1 or HTTP/2, the client typically:

1. Resolves the domain name via DNS.
2. Establishes a TCP connection via the three-way handshake.
3. Performs a TLS handshake to authenticate and establish keys.
4. Negotiates the application protocol via ALPN, such as `http/1.1` or `h2`.
5. Exchanges HTTP requests/responses.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    C->>S: TLS ClientHello (ALPN)
    S-->>C: TLS handshake response
    C->>S: HTTP request
    S-->>C: HTTP response
~~~

Both TCP and TLS incur setup costs. Persistent connections and connection reuse help amortize this cost over many requests.

### HTTP/3 over QUIC

QUIC integrates TLS 1.3 into connection establishment. Instead of a separate TCP handshake followed by TLS, QUIC performs a handshake over UDP establishing both transport and security state:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: QUIC Initial + TLS ClientHello (ALPN h3)
    S-->>C: QUIC Initial/Handshake + TLS response
    C->>S: QUIC Handshake / request data
    S-->>C: QUIC response data
~~~

QUIC can reduce the number of round trips required before sending data compared to sequential TCP and TLS handshakes. Actual savings depend on RTT, TLS session caching, network conditions, and protocol versions.

QUIC supports 0-RTT data when the client has prior session information and the server permits it. 0-RTT data can be replayed under certain attack models; therefore, servers should accept only operations suitable for replay risk. 0-RTT should not be used for state-changing operations lacking safe replay protection.

## 15. ALPN and how client/server choose an HTTP version

**ALPN (Application-Layer Protocol Negotiation)** is a TLS extension allowing the client and server to negotiate the application-layer protocol during the handshake. Examples:

- `http/1.1` for HTTP/1.1 over TLS.
- `h2` for HTTP/2 over TLS.
- `h3` for HTTP/3 over QUIC/TLS.

With HTTP/2 over TLS, ALPN typically selects `h2`. With HTTP/3, ALPN `h3` is negotiated inside the QUIC handshake. Browsers can discover server support for HTTP/3 through mechanisms such as `Alt-Svc` or DNS HTTPS/SVCB records, depending on implementation.

Not every client and server supports all versions. If HTTP/3 is unavailable, clients can fall back to HTTP/2 or HTTP/1.1 depending on policy and server capabilities.

## 16. Comprehensive comparison of HTTP/1.1, HTTP/2, and HTTP/3

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Commonly used transport | TCP | TCP | QUIC over UDP |
| Representation | Text messages | Binary frames | HTTP frames over QUIC streams |
| Multiplexing multiple requests on one connection | No HTTP-layer stream multiplexing; usually sequential, pipelining rarely used | Yes | Yes |
| Header compression | No standard header compression in HTTP/1.1 core | HPACK | QPACK |
| HOL due to message order | Present with pipelining and response ordering | Reduced HOL at HTTP layer | Reduced HOL between streams |
| HOL due to transport layer | TCP byte-stream ordering | TCP loss can stall all streams on the connection | Data loss on one stream does not force others to wait for the same data |
| Flow control | Mainly via TCP and application | HTTP/2 stream + connection, plus TCP | QUIC stream + connection |
| Common security | HTTPS uses TLS | HTTPS uses TLS | TLS 1.3 integrated in QUIC |
| Connection migration on network change | TCP usually must re-establish if tuple changes | Still depends on TCP connection | QUIC CID can support migration |

These characteristics describe standard protocols and common implementations. Real-world performance depends on RTT, packet loss, payload sizes, servers, proxies/CDNs, client devices, and network configuration.

## 17. When are HTTP/2 or HTTP/3 beneficial?

### HTTP/2 is often beneficial when:

- A web page loads many small resources from the same origin.
- The client wants to multiplex multiple requests without opening multiple TCP connections.
- Headers repeat heavily and HPACK reduces overhead.
- Existing infrastructure handles TCP/TLS well and broad compatibility is required.

### HTTP/3 is often beneficial when:

- Users frequently move between Wi-Fi and cellular networks.
- Networks experience frequent packet loss or varying quality.
- Multiple independent streams need to progress without TCP HOL blocking.
- QUIC handshakes and 0-RTT can cut setup latency under appropriate conditions.

### HTTP/1.1 can still be suitable when:

- Legacy systems or intermediaries only support HTTP/1.1.
- Communication is simple, has few requests, or runs in internal environments not needing multiplexing.
- Deployment infrastructure does not yet support HTTP/2/3 or needs compatibility with older clients.

Do not assume HTTP/3 is always faster than HTTP/2. On stable, low-loss networks with well-tuned servers, the difference can be small; in some environments, QUIC CPU overhead or UDP network policies may affect outcomes.

## 18. Observing HTTP versions with tools

### Using curl

Check curl version and compiled protocol support:

~~~bash
curl --version
~~~

Request HTTP/1.1:

~~~bash
curl --http1.1 -I https://example.com/
~~~

Request HTTP/2:

~~~bash
curl --http2 -I https://example.com/
~~~

Request HTTP/3 if curl is built with HTTP/3 support and the network permits it:

~~~bash
curl --http3 -I https://example.com/
~~~

The `--http2` or `--http3` flags work only if the curl build supports the respective protocol. Connections may fail or fall back to another protocol depending on flags and configuration; read verbose output to see the actual protocol used.

### Viewing handshake and protocol details

~~~bash
curl -v --http2 https://example.com/
~~~

Verbose output can show ALPN, TLS, and the negotiated HTTP version. Do not share logs containing cookies, tokens, or Authorization headers.

### Using a browser

In Developer Tools:

1. Open the Network tab.
2. Reload the page.
3. Enable the Protocol column if supported by the browser.
4. Observe values such as `h1`, `h2`, or `h3`.
5. Compare connection counts, wait times, load times, and dependent requests.

Some browsers display protocols as `h2` or `h3`. Results depend on the server and network path; not every resource on a page necessarily uses the same HTTP version.

## 19. Analysis questions

1. Why do HTTP/1.1 persistent connections reduce overhead without equating to multiplexing?
2. Where does HTTP/1.1 pipelining hit HOL blocking, and why must responses remain ordered?
3. By what mechanism does HTTP/2 multiplex multiple streams over one TCP connection?
4. Why can a single lost TCP segment affect multiple HTTP/2 streams?
5. How does QUIC reduce HOL blocking between streams? What is still impacted by packet loss?
6. How does flow control differ from congestion control?
7. Both HPACK and QPACK compress headers; why does HTTP/3 need QPACK?
8. How do Connection IDs help QUIC handle network changes?
9. Why does HTTP/3 still need TLS 1.3 security even though QUIC runs over UDP?
10. When a web page has many small resources, what factors allow HTTP/2 or HTTP/3 to improve performance?

## 20. Common misconceptions

1. **Thinking connection and stream are the same:** one connection can carry multiple streams in HTTP/2 and HTTP/3.
2. **Thinking HTTP/1.1 keep-alive is multiplexing:** persistent connections merely reuse a connection across sequential messages; they do not create independent streams.
3. **Thinking pipelining is the default in all browsers:** pipelining is rarely used widely due to response ordering and compatibility issues.
4. **Thinking HTTP/2 has no HOL blocking:** HTTP/2 reduces HOL at the HTTP layer, but TCP still suffers HOL from packet loss.
5. **Thinking HTTP/3 is never affected by packet loss:** the stream experiencing loss still waits for retransmission; congestion control also affects the whole connection.
6. **Thinking HTTP/2 opens a TCP connection per stream:** HTTP/2 streams multiplex over one TCP connection.
7. **Thinking HTTP/3 is just HTTP/2 over UDP:** QUIC provides transport, streams, security, and congestion control with a design distinct from TCP.
8. **Equating flow control with congestion control:** one protects the receiver, while the other regulates load injected into the network.
9. **Thinking HPACK/QPACK compress bodies:** they compress headers; bodies have separate `Content-Encoding` mechanisms.
10. **Thinking HTTP/3 is always fastest:** effectiveness depends on the network, device, server, and workload.

## 21. Key takeaways

HTTP/1.1 uses textual messages over TCP and persistent connections to reuse connections. Pipelining allows sending multiple requests ahead, but ordered responses can lead to HOL blocking. HTTP/2 uses binary framing and multiplexes multiple streams over one TCP connection; HPACK compresses headers and flow control operates at both stream and connection levels. However, TCP packet loss can still block data for all streams behind the loss point.

HTTP/3 uses QUIC over UDP. QUIC provides independent streams, flow control, congestion control, integrated TLS 1.3, and connection IDs supporting migration under suitable conditions. QPACK is designed to compress headers in a multiplexed-stream environment. **When comparing HTTP versions, clearly separate request/response semantics, stream organization, framing, and transport mechanisms; that forms the basis for accurately explaining performance and connection behavior.**
