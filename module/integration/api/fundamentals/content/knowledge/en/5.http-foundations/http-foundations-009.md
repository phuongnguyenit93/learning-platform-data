# HTTP/1.1, HTTP/2, and HTTP/3 at the Transport Conceptual Level

When an application calls an API, developers typically see `GET /orders/123`, `200 OK`, and a JSON body. However, how bytes travel across the network directly affects latency, packet-loss recovery, and how many concurrent requests can be handled. HTTP/1.1, HTTP/2, and HTTP/3 all serve HTTP communication, yet organize transport differently.

This lesson belongs to the chapter **HTTP Foundations and Message Structure** of module `INTEGRATION_API_FUNDAMENTALS`. In the context of designing APIs as communication contracts between systems, the goal here is to understand **differences in connections, message framing, multiplexing, and network error handling**, and thereby weigh security, reliability, performance, and compatibility when deploying APIs. The lesson focuses on the **conceptual transport level**; it does not require implementing TCP, QUIC, or HTTP frame decoders yourself.

After this lesson, you will be able to:

- Explain the path of an HTTP request across HTTP/1.1, HTTP/2, or HTTP/3.
- Distinguish **HTTP semantics** from **message encoding and transport**.
- Explain multiplexing, head-of-line blocking, TCP, and QUIC at the application level.
- Understand why HTTP/2 or HTTP/3 **does not automatically** make an API faster in every environment.
- Ask the right questions when configuring HTTPS, gateways, proxies, load balancers, and measuring performance.

## 1. What Stays Unchanged: The HTTP Contract for Applications

Whether the underlying connection runs HTTP/1.1, HTTP/2, or HTTP/3, the application layer still relies on the same core concepts:

| Contract Component | Examples | Meaning |
|---|---|---|
| **Method** | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` | How the client wants to read, create, or mutate |
| **Target / resource** | `/v1/orders/ord_2048` | Published resource or capability of the API |
| **Headers** | `Accept`, `Content-Type`, `Authorization`, `ETag` | Metadata and communication conditions |
| **Status code** | `200`, `201`, `400`, `404`, `409`, `503` | HTTP processing outcome the client must interpret |
| **Message content** | JSON, XML, PDF, Protobuf | Application data exchanged |
| **Operation semantics** | `GET` safe, `PUT` idempotent when properly implemented | HTTP behavior relied upon by clients, caches, and proxies |

Conceptual communication example:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_2048","status":"confirmed"}
```

This is a readable representation using **HTTP/1.1 syntax**. When the same call travels over HTTP/2 or HTTP/3, meanings such as "read order", "accept JSON", and "return 200" stay identical; **the wire representation is no longer text lines like the example**.

**Do not confuse HTTP version with API version:** `/v1/orders` is the contract version chosen by the provider; `HTTP/2` is the transport protocol version. Upgrading from HTTP/1.1 to HTTP/2 does not mean changing URIs from `/v1` to `/v2`.

## 2. Connection Overview of the Three Versions

```mermaid
flowchart TB
  subgraph H1["HTTP/1.1"]
    A1["Text-based HTTP messages"] --> A2["TCP: ordered byte stream"]
    A2 --> A3["IP"]
  end
  subgraph H2["HTTP/2"]
    B1["Binary frames + streams + HPACK"] --> B2["TCP: ordered byte stream"]
    B2 --> B3["IP"]
  end
  subgraph H3["HTTP/3"]
    C1["HTTP/3 frames + streams + QPACK"] --> C2["QUIC + TLS 1.3"]
    C2 --> C3["UDP"]
    C3 --> C4["IP"]
  end
```

Transport-level comparison table:

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Common transport foundation | **TCP** | **TCP** | **QUIC over UDP** |
| HTTP protocol encoding | Text start-line + headers, body | **Binary frames**; split into streams | **HTTP/3 frames over QUIC streams** |
| Multiple requests on one connection | Persistent connections; pipelining has limitations, rarely used | **Multiplexes multiple concurrent streams** | **Multiple transport-independent QUIC streams** |
| Header compression | No equivalent built-in header compression | **HPACK** | **QPACK** |
| Packet loss on one connection | TCP may block later data in the same stream | TCP packet loss can stall **every stream** on that connection | Packet loss in one stream generally does not block fully received data of other streams |
| Security on the internet | Typically TLS via HTTPS | Typically TLS via HTTPS; `h2c` exists in permitted environments | TLS 1.3 integrated into QUIC |
| Adoption/reach | Very broad | Broad | Depends on client, intermediate network, and server support |

Key point: **HTTP/2 and HTTP/3 do not replace API business rules**; they change how the same requests and responses are transported across the network. API design, payload formats, authentication, caching, and error handling must still be evaluated independently.

## 3. HTTP/1.1: Human-Readable Messages Over a TCP Stream

HTTP/1.1 formats messages with a **start-line**, multiple **header fields**, a blank line, and an optional body. Header names and values have their own semantics; `Host` is mandatory for standard HTTP/1.1 requests.

Example create-order request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 41

{"items":[{"sku":"SKU-51","quantity":2}]}
```

Here, `Content-Length: 41` matches the **41 UTF-8 bytes of the ASCII-only JSON body** in the example. For real bodies, this value must equal the exact byte length of the body (not simply character count if Unicode is present). When the length is not known upfront, HTTP/1.1 also supports **chunked transfer coding**.

HTTP/1.1 uses **TCP**: TCP provides a reliable, ordered byte stream. All bytes sent on a connection are delivered in stream order; when a segment is lost, TCP must recover it before delivering subsequent bytes in order.

### Persistent Connections and Concurrency Limits

HTTP/1.1 **supports keeping connections open for reuse** (persistent connections) by default, unless closed explicitly or under specific conditions. This avoids opening a new TCP/TLS connection for every request.

However, on **one HTTP/1.1 connection**, concurrent request handling is limited. HTTP/1.1 includes **pipelining**, allowing multiple requests to be sent before receiving their responses, yet responses must arrive in strict order and pipelining encountered major real-world deployment issues, so it is rarely used. To achieve concurrency, clients commonly open **multiple TCP connections** when appropriate.

Conceptual example using one connection sequentially:

```text
Client:  GET /products/1  ------------>
Server:                    <------------  200 response A
Client:  GET /products/2  ------------>
Server:                    <------------  200 response B
```

Do not interpret this diagram to mean every HTTP/1.1 client must strictly wait between two requests: pipelining and multiple connections still exist. The diagram simply highlights that HTTP/1.1 **lacks independent multi-stream multiplexing over a single connection** like HTTP/2.

### When HTTP/1.1 Remains Appropriate

- Intermediaries or partners only support HTTP/1.1.
- APIs with low traffic and low concurrency where connections are already reused.
- Legacy infrastructure and operations tooling are stable, and upgrade benefits are unclear.
- Needed as a compatibility fallback when clients cannot use HTTP/2 or HTTP/3.

HTTP/1.1 does not mean "outdated and insecure API": **HTTPS over HTTP/1.1** can still protect data with modern TLS when properly configured.

## 4. HTTP/2: Binary Frames and Multiplexing Over TCP

HTTP/2 preserves HTTP semantics while changing the encoding. Instead of sending HTTP/1.1 text lines, endpoints exchange **binary frames**. Frames are assigned to **streams**, allowing multiple concurrent requests/responses over **a single TCP connection**.

Key concepts:

- **Connection:** the shared underlying TCP connection.
- **Stream:** an independent logical flow for one HTTP exchange (request/response) within a connection.
- **Frame:** an HTTP/2 protocol unit, such as HEADERS, DATA, or SETTINGS; frames from multiple streams can be interleaved.
- **HPACK:** header compression reducing repeated transmission of identical header data across requests.
- **Flow control:** regulates how much DATA a peer can receive at stream/connection levels so senders do not overwhelm receivers.
- **Concurrency limits:** peers negotiate or enforce maximum active streams; multiplexing does not mean unlimited requests.

Example of three requests on one connection:

```text
Shared TCP connection
  Stream 1: HEADERS(GET /products/1) ---- DATA(response 1) ---- ...
  Stream 3: HEADERS(GET /products/2) -- DATA(response 2) --------
  Stream 5: HEADERS(GET /products/3) ------ DATA(response 3) --
Frames can be interleaved in time on the same TCP connection.
```

Treat this as a conceptual model, **not a mandatory frame/ID ordering diagram**. Unlike HTTP/1.1, the server can interleave frames of response 2 between frames of response 1 while the client still knows which frame belongs to which exchange.

### Does HTTP/2 Still Have Text Start-Lines?

No. In HTTP/2, method, scheme, authority, path, and status are represented by **pseudo-header fields** such as `:method`, `:scheme`, `:authority`, `:path`, and `:status`. Example of how a debugging tool might display them:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/orders/ord_2048
accept     application/json
```

These lines are **human-readable output from a decoder**, not raw text on the wire. Likewise, status `200` resides in the `:status` pseudo-header of the response, with no text start-line `HTTP/2 200 OK` on the wire.

### What Does HTTP/2 Solve?

When a page or client needs many resources from the same origin, multiplexing avoids dedicating a separate connection to each request. Header compression typically lowers the overhead of repeated headers such as cookies or content negotiation fields. Splitting into frames and streams enables more flexible concurrent communication.

Still:

- The shared TCP connection remains bounded by bandwidth, congestion window, memory, and server resources.
- TCP **delivers a single ordered byte stream**; one lost packet can stall progress across **multiple HTTP/2 streams** sharing that connection.
- Stream prioritization has varying mechanisms and implementation differences; **do not assume** servers, proxies, and clients enforce all priorities as expected.
- HTTP/2 once defined **server push**, yet modern client support is limited; do not design new APIs assuming server push.

## 5. Head-of-Line Blocking: Which Layer Does the Problem Live At?

**Head-of-line (HOL) blocking** occurs when data or work at the front of a queue delays data behind it. Distinguish two layers so you do not misunderstand the strengths of HTTP/2 and HTTP/3.

### 5.1. Response Ordering Constraints in HTTP/1.1

When using pipelining on one HTTP/1.1 connection, responses are sent **in request order**. If the first response takes a long time to finish, later responses can be blocked even if already computed. This is an example of ordering blocking at the HTTP/1.1 level.

### 5.2. TCP HOL When HTTP/2 Multiplexes

HTTP/2 can interleave frames of multiple streams, eliminating the requirement that response 1 finish completely before response 2 begins. Yet **underneath lies a single TCP byte stream**. If a TCP segment is lost, TCP cannot deliver subsequent bytes to the HTTP/2 layer until the missing segment is recovered, even when those bytes belong to other streams.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as One TCP connection
    participant S as HTTP/2 Server
    C->>S: Stream A: GET /large-report
    C->>S: Stream B: GET /small-status
    S-->>T: Interleaved DATA A + DATA B
    Note over T: A TCP segment carrying earlier bytes is lost
    T--xC: Bytes of multiple streams must wait for recovery
    Note over C,S: TCP retransmits missing segment
    T-->>C: Resume delivering data in order
```

This diagram is simplified to illustrate the transport layer, not a literal packet capture. Note that blocking can happen **even after the server has already sent part of the data for other streams**.

### 5.3. HTTP/3 Reduces Cross-Stream HOL via QUIC

QUIC provides multiple streams with **per-stream** data ordering. When a packet belonging to stream A is lost, stream A must wait for the missing part; **fully received data on stream B can still be delivered** without necessarily waiting on A. This eliminates a major source of HOL blocking during multiplexing.

Yet HTTP/3 **does not eliminate all waiting**. If an application requires A's result before processing B, business dependencies remain. Streams also still share bandwidth, congestion control, and connection resource limits; header compression and the application layer can introduce their own stalls.

## 6. HTTP/3: HTTP Over QUIC Instead of TCP

HTTP/3 uses **QUIC**, a transport protocol running **over UDP** with **TLS 1.3** security built in. UDP here is only the underlying datagram carrier; **QUIC itself provides reliability, per-stream ordering, congestion control, and multiple streams**, so "HTTP/3 uses UDP" **does not mean the application tolerates raw UDP packet loss**.

In HTTP/3:

- **HTTP/3 streams and frames** represent HTTP exchanges.
- **QUIC streams** keep stream ordering independent at the transport layer.
- **QPACK** compresses headers, designed for QUIC's multi-stream and potentially out-of-order delivery behavior.
- **TLS 1.3** is integrated into the QUIC handshake, not an external TLS layer attached separately like HTTPS over TCP.
- **Connection IDs** can help keep logical connections alive across network path changes, depending on migration support and deployment policies.

### Why Run Over UDP?

If built on TCP, upper protocol layers remain bound by TCP's shared ordered byte stream. QUIC uses UDP as a substrate to manage packets, streams, and loss recovery in a way tailored to modern multiplexing needs.

**Do not infer** that HTTP/3 bypasses firewalls or optimizes every network path: UDP may be restricted; proxies, load balancers, and observability tools vary in HTTP/3 support. Clients need fallback capability to HTTP/2 or HTTP/1.1 when environments do not allow QUIC.

### Handshakes, Recovery, and 0-RTT

QUIC combines transport setup and TLS 1.3, potentially reducing handshake round trips compared to layered setup over TCP under certain conditions. QUIC supports **0-RTT early data** when resuming eligible connections, though **not every request or connection can use 0-RTT**.

0-RTT data carries replay risk; servers must enforce appropriate policies, especially for state-mutating operations like placing orders, payments, or fund transfers. Without proper replay protection, such operations should not be processed as early data. HTTP systems can respond with `425 Too Early` when requiring the client to retry under safe conditions.

### Network Switching Capability

QUIC connections can use **connection IDs** to support migration, such as when a mobile device switches from Wi‑Fi to cellular. However, keeping a connection alive depends on client, server, network paths, and configuration; never promise that HTTP/3 guarantees users will never lose connections.

## 7. Example: Three Versions, Same API, Different Delivery

Suppose an application needs to read the status of three orders:

```http
GET /v1/orders/ord_1001
GET /v1/orders/ord_1002
GET /v1/orders/ord_1003
```

These are three **independent business interactions**. Their transport could be:

| Version | Illustrative Transport | Potential Consequence |
|---|---|---|
| HTTP/1.1 | Multiple TCP connections or sequential calls on a persistent connection | Multiple connections can raise handshake/resource overhead; response order is constrained if pipelining |
| HTTP/2 | Three streams on a single TCP connection; interleaved frames | Reduces need for multiple connections, yet can suffer TCP HOL on packet loss |
| HTTP/3 | Three QUIC streams on one QUIC connection | When one stream loses a packet, other streams can continue independently |

Regardless of protocol, if the orders service is slow due to a database query, that slowness **will not vanish** simply by switching to HTTP/3. Optimizing SQL, caching, indexing, pagination, eliminating N+1 queries, and reducing downstream fan-out can matter far more than upgrading HTTP versions.

### Payload Remains Identical

Suppose all three versions return this body:

```json
{
  "id": "ord_1001",
  "status": "shipped",
  "updatedAt": "2026-11-20T08:30:00Z"
}
```

This remains JSON conforming to the schema contract. **"HTTP/2 uses binary framing" does not turn JSON bodies into Protobuf.** Changing the application payload format is a separate decision involving `Content-Type`, clients, schemas, and compatibility.

## 8. Initialization and HTTP Version Negotiation

In modern HTTPS deployments, clients and servers typically negotiate the supported protocol; applications calling APIs generally **do not pick the HTTP version via the URI**.

### HTTP/1.1 and HTTP/2 Over TLS

During the TLS handshake, **ALPN** (Application-Layer Protocol Negotiation) lets both sides agree on a protocol such as `http/1.1` or `h2`. If both support HTTP/2 and configuration permits, they can select `h2`; otherwise, HTTP/1.1 can serve as a compatible choice.

HTTP/2 also has a cleartext mode `h2c` for permitted environments, yet **HTTP/2 over TLS** is far more common on the public web and external APIs.

### HTTP/3 and How Clients Discover It

HTTP/3 uses QUIC over UDP (typically UDP port 443 for HTTPS services). A server can **advertise HTTP/3 support via `Alt-Svc`** in a response over an existing HTTP connection; some environments also use DNS HTTPS records to discover service capabilities and configs. Clients will attempt HTTP/3 if supported and allowed by policy/network, while using another version when QUIC is unavailable.

```mermaid
flowchart TD
  A["Client calls https://api.example.test"] --> B{"Do client and server<br/>negotiate HTTP/2?"}
  B -->|Yes| C["HTTPS via HTTP/2 (TCP + TLS)"]
  B -->|No| D["HTTPS via HTTP/1.1 (TCP + TLS)"]
  C --> E["Discover/record HTTP/3 capability<br/>via Alt-Svc or other mechanism"]
  D --> E
  E --> F{"Do client, network, and server<br/>all support QUIC?"}
  F -->|Yes| G["Can establish HTTP/3<br/>via QUIC/UDP + TLS 1.3"]
  F -->|No| H["Use supported HTTP/2<br/>or HTTP/1.1"]
```

The diagram illustrates **one common discovery path**, not mandatory steps for every client. HTTP/3 can also be discovered through other mechanisms, and fallback / "happy eyeballs" behavior depends on each client's strategy.

### One System Can Use Different Versions Across Hops

```text
Mobile browser -- HTTP/3 --> CDN / reverse proxy
CDN             -- HTTP/2 --> API gateway
API gateway     -- HTTP/1.1 --> internal service
```

When a proxy **terminates an HTTP connection and opens a new one**, the protocol version can differ on each hop. Saying "the system uses HTTP/3" is only true for the hop inspected. Track the full path **client → CDN → gateway → upstream** when aiming to reduce latency or debug failures.

## 9. When Can HTTP/2 or HTTP/3 Deliver Real Benefits?

Benefits of newer versions depend on the workload.

### Many Small Requests Sharing Connections

Applications loading many resources or calling many small APIs from the same origin can benefit from HTTP/2 multiplexing and header compression, avoiding the overhead of opening multiple TCP connections as in some HTTP/1.1 strategies.

### High-RTT or Lossy Networks

On lossy links, HTTP/3 can reduce cross-stream HOL effects, and QUIC offers certain connection setup/recovery advantages. Yet outcomes depend on **packet loss rate, RTT, payload size, stream count, congestion control, clients, and infrastructure**. You cannot claim HTTP/3 is guaranteed faster on every network.

### A Single Large Request Body

If an application only downloads one large file, the "many independent streams" advantage is less pronounced than in high-concurrency workloads. Speed then hinges on bandwidth, congestion control, disk I/O, CPU, application logic, and caching. HTTP/2 or HTTP/3 does not make a 1 GB file smaller.

### Backend-Bound Slow APIs

If a request spends 800 ms in the database and only tens of milliseconds on the network, switching from HTTP/1.1 to HTTP/3 yields far less improvement than fixing queries, caching, or reducing service calls. Always separate **network time** from **server processing time** before deciding.

### Header Compression and CPU

HPACK/QPACK can reduce header bytes, especially across repetitive requests. Conversely, managing streams, compression/decompression, and encryption also consumes CPU and memory. Measure **resource costs on server, proxy, and client**, not just bytes transmitted.

## 10. Compatibility Across REST, gRPC, and Real-Time Mechanisms

Newer HTTP protocol versions are transport foundations, **not API styles replacing other paradigms**.

| Technology / API Style | Relationship to HTTP Versions |
|---|---|
| **REST-oriented HTTP API** | Typically uses method, URI, status, and header semantics over HTTP/1.1, HTTP/2, or HTTP/3; resource contracts do not need to change solely for protocol version |
| **GraphQL over HTTP** | GraphQL requests/responses can be transported over suitable HTTP versions; the GraphQL schema is a separate layer |
| **Traditional gRPC** | Typically relies on HTTP/2 features and Protobuf; using other environments requires checking concrete client, server, and proxy support |
| **Server-Sent Events (SSE)** | Response stream using `text/event-stream`; can run over HTTP if the infrastructure chain properly supports streaming |
| **WebSocket** | Common with HTTP/1.1 Upgrade; newer versions have their own setup mechanisms, subject to real-world support |
| **Webhook** | An HTTP call from a provider system to a consumer endpoint; HTTP version does not dictate retries, signatures, or delivery guarantees |
| **Binary files / JSON** | Can serve as bodies across HTTP versions; data formats must be published via separate media types and schemas |

Do not argue "REST = HTTP/1.1", "gRPC = HTTP/3", or "using HTTP/2 automatically gives application streaming." Every paradigm needs an **application contract** defining data processing, state, errors, and compatibility.

## 11. Security and Correctness When Changing Versions

Upgrading the transport protocol does not replace API protections.

**TLS and authentication:** HTTP/1.1 and HTTP/2 need proper HTTPS configuration; HTTP/3 integrates TLS 1.3 via QUIC. All versions still require token validation, resource-level authorization, CORS where applicable, rate limiting, and protection of sensitive data.

**Parser and proxy consistency:** HTTP/1.1 uses body-length delimiters and headers such as `Content-Length`/`Transfer-Encoding`. Inconsistent handling between gateway and backend can cause **request smuggling** or request boundary errors. When proxies downgrade HTTP/2 or HTTP/3 to HTTP/1.1, they must normalize and validate headers and lengths consistently.

**Resource limits:** HTTP/2 supports many concurrent streams; without bounds, attackers or buggy clients can exhaust CPU, memory, or trigger stream-creation/cancellation DoS. HTTP/3 likewise needs limits on connections, streams, memory, rates, and abuse. Multiplexing is a capability, not an invitation for unbounded work.

**QUIC and early data:** amplification defenses and path validation belong to protocol/implementation mechanics; servers and UDP management must be configured properly. Never accept 0-RTT indiscriminately for operations with side effects due to replay risks.

**Headers and private data:** HPACK/QPACK shrinks headers on the wire—**it is not encryption**. Confidentiality depends on TLS, access controls, safe logging, and system policies. Never log raw tokens in logs or traces regardless of HTTP version.

**Error contracts:** network timeouts, dropped connections, or stream resets do not mean business logic did not execute. For side-effecting requests like order creation, idempotency keys or outcome lookup mechanisms are still required. Changing HTTP version does not solve "committed yet response lost".

## 12. Common Misconceptions About HTTP Versions

| Statement | Accurate Assessment |
|---|---|
| "HTTP/2 encodes JSON into binary so schemas must change." | False. **Protocol frames** are binary; JSON bodies stay JSON. |
| "HTTP/3 uses UDP so data is unreliable." | False. QUIC builds reliable, per-stream ordered delivery on top of UDP. |
| "HTTP/2 uses multiple streams so it has no HOL blocking." | Incomplete. It eliminates HTTP/1.1 response ordering blocking, yet still suffers **TCP HOL** on packet loss. |
| "HTTP/3 eliminates all HOL blocking." | False. It reduces HOL **across QUIC streams**; waiting within a single stream or at the app layer remains. |
| "Upgrading to HTTP/3 makes DB queries faster." | False. Changing transport does not cure backend bottlenecks. |
| "If the server supports HTTP/3, every client will use it." | False. Clients, UDP paths, CDNs/proxies, and policies must support it; fallbacks are required. |
| "An endpoint using HTTP/2 means it is API v2." | False. HTTP protocol version and API contract version are separate decisions. |
| "HTTP/3 is secure so authorization checks aren't needed." | False. TLS protects transport; business authorization must still be enforced. |
| "Any timeout means a POST definitely failed." | False. Processing state is unknown from the client's view; idempotency/lookup is needed. |

## 13. How to Benchmark and Select a Version for Integration Systems

An evaluation can follow this sequence:

1. **Define the goal:** lower API p95 from X to Y, increase requests/sec, or reduce mobile network errors?
2. **Map the real path:** client → CDN → load balancer → gateway → service; which protocol does each hop use?
3. **Select representative workloads:** many small parallel GETs, one large-body POST, file downloads, reused connections, lossy or high-RTT networks.
4. **Keep comparison conditions consistent:** identical payloads, auth, load levels, cache policies, TLS, compression settings, and server budgets.
5. **Measure on both client and server:** p50/p95/p99 latency, throughput, errors/resets, TLS/QUIC handshakes, connection counts, CPU, memory, and bandwidth usage.
6. **Test failure conditions:** blocked UDP, packet loss, Wi‑Fi/cellular handoffs, proxies lacking long-stream support, gateway fallback.
7. **Evaluate operations:** packet/trace debugging tools, protocol version logging, certificate/proxy configuration, and engineering cost.

Interpret results carefully. If HTTP/3 improves mobile p95 yet raises edge CPU, weigh user experience goals against operational cost. If HTTP/2 meets SLOs and HTTP/3 infrastructure is immature, there is no need to switch solely for a higher version number.

### Example Result Collection Table

| Metric Group | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| p95 latency for 20 parallel GETs | Measure | Measure | Measure |
| p95 latency under packet loss | Measure | Measure | Measure |
| Initial connection setup time | Measure | Measure | Measure |
| Concurrent connections and streams | Record | Record | Record |
| Gateway CPU/memory | Record | Record | Record |
| Error or fallback rate | Record | Record | Record |

Never fill in fabricated numbers as a "benchmark". To draw conclusions, measure under your own system's actual workload and environment.

## 14. Application Scenarios

### Scenario A: Product API with Many Small GETs

A catalog page calls 30 small APIs/assets from the same origin. HTTP/2 can bring multiplexing and header compression benefits. Verify whether the system already uses connection reuse and appropriate caching; with HTTP/1.1, parallel connections may increase overhead. HTTP/3 is worth testing further when clients frequently use mobile networks with noticeable loss/RTT.

### Scenario B: Downloading a 2 GB Report File

Differences between HTTP versions may matter less than `Range` support, streaming, resumability, bandwidth stability, timeout controls, and file-read performance. All three versions still require proper `Content-Type`, authorization checks, and retry/resume management.

### Scenario C: Mobile Switching from Wi‑Fi to 4G

QUIC's connection ID / migration mechanisms can improve connection continuity under certain conditions. Still, the API must support safe retries, loading states, and idempotency; users can stay offline long or migration can fail.

### Scenario D: CDN Accepts HTTP/3, Backend Only Supports HTTP/1.1

This is not necessarily an error. The CDN can speak HTTP/3 to clients and HTTP/1.1 upstream. When diagnosing slowness, measure each hop; do not confuse edge h3 benefits with a guarantee that every hop is multiplexed.

### Scenario E: Internal gRPC Through a Gateway

gRPC typically requires end-to-end HTTP/2 capability or an appropriately translating gateway. Never assume an HTTP/1.1-only proxy can forward all gRPC streaming without specialized configuration or translation.

## 15. Self-Check Exercises

Choose an answer and explain using both the transport layer and the application contract.

**Question 1.** For the same JSON-returning request, what must change when a client moves from HTTP/1.1 to HTTP/2?
A. The API must change its URI to `/v2`.
B. The body must switch to Protobuf.
C. The wire protocol representation changes, while GET/status/header semantics and the JSON schema can stay the same.

**Question 2.** In HTTP/2, when one TCP segment is lost, what can happen?
A. Only the stream containing that packet is affected; all other streams definitely keep progressing.
B. Data belonging to multiple streams may be delayed because TCP must recover the missing bytes.
C. The server always aborts all business transactions.

**Question 3.** Which scenario does HTTP/3 improve most clearly in terms of transport design?
A. Reducing HOL blocking across multiple streams when one stream suffers packet loss.
B. Automatically fixing slow SQL queries.
C. Skipping authentication and authorization.

**Question 4.** A server supports HTTP/3, yet clients consistently use HTTP/2. What should be checked?
A. Only the JSON version.
B. Client support, discovery, UDP/QUIC along the network path, and proxy configuration.
C. Changing all endpoints from GET to POST.

**Question 5.** A client's order-creation POST over HTTP/3 hits a connection drop and timeout. Should it immediately retry?
A. Yes, QUIC guarantees the server never received it.
B. Cannot infer the server did not process it; retry safely using idempotency or outcome lookup.
C. No, because HTTP/3 forbids retries.

### Answers

1. **C.** API semantics are independent of wire framing; upgrading HTTP does not require upgrading the contract version.
2. **B.** HTTP/2 multiplexes over a single TCP byte stream; a lost TCP segment can stall byte delivery across multiple streams.
3. **A.** QUIC orders data per stream, reducing cross-stream blocking, though it does not remove business bottlenecks.
4. **B.** HTTP/3 requires QUIC/UDP, client, and infrastructure support; fallback can be expected behavior.
5. **B.** Uncertain outcomes after timeouts exist across all versions; design retries according to business side effects.

## 16. Checklist When Designing and Deploying APIs

- [ ] Separate **HTTP protocol version** from **API contract version**.
- [ ] Know whether each hop (client/CDN/gateway/backend) runs HTTP/1.1, HTTP/2, or HTTP/3.
- [ ] Understand that HTTP/2 provides **binary frames and multiplexed streams over TCP**, along with TCP's HOL constraint.
- [ ] Understand that HTTP/3 uses **QUIC over UDP with TLS 1.3**, reducing HOL across QUIC streams.
- [ ] APIs still define clear methods, URIs, statuses, headers, `Content-Type`, schemas, and error formats.
- [ ] Verified negotiation, proxy support, and fallback when UDP/QUIC is unavailable.
- [ ] Configured TLS, auth, rate limits, parsers, and safe stream/connection bounds.
- [ ] Measured end-to-end latency, packet loss, resource usage, and backend bottlenecks with representative workloads.
- [ ] Retries/idempotency handle lost connections or responses accurately.
- [ ] Do not rely on server push, migration, or 0-RTT as universal guarantees across all clients/networks.

The key takeaway is that **HTTP/1.1, HTTP/2, and HTTP/3 share a common HTTP semantic foundation while differing in how messages are transported**: HTTP/1.1 sends text messages over TCP, HTTP/2 multiplexes streams and frames over TCP, and HTTP/3 uses QUIC streams over UDP to improve certain packet-loss and connection scenarios. Choose versions based on **clients, network paths, proxies, operational readiness, and real measurements**, while keeping the API contract clear and compatible for integrators.
