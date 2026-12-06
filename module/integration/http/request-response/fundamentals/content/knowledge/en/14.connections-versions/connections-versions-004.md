# Sequential Requests, Pipelining, and Limits in HTTP/1.1

A web page may need to load HTML, CSS, JavaScript, images, and call several APIs. When a browser sends `GET /v1/products/42` and then `GET /v1/products/43`, there are at least three distinct questions:

- **Must a new TCP connection be opened for each request?** Not necessarily. HTTP/1.1 supports **persistent connections**, allowing connection reuse.
- **Can the second request be sent before receiving the first response?** There is a mechanism called **HTTP/1.1 pipelining**, though it has important limitations.
- **Can the second response finish before the first response on the same HTTP/1.1 connection?** **No** in standard pipelining: corresponding responses must be sent **in the exact order of requests**. This distinguishes it from multiplexing in HTTP/2 and HTTP/3.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module. We will distinguish **sequential reuse**, **pipelining**, **multiple parallel HTTP/1.1 connections**, and **multiplexing**, and relate them to URLs, methods, status codes, headers, bodies, caching, redirects, timeouts, proxies, and retries. The focus is not "pipeline as much as possible", but **understanding accurately what HTTP/1.1 allows, what libraries actually do, and response-ordering constraints**.

## 1. Four Multi-Request Models: Do Not Mix Up the Names

| Model | Connections | How Requests Are Sent | How Responses Are Received | Key Takeaway |
| --- | --- | --- | --- | --- |
| **One connection per request** | New TCP connection for each request | Usually sequential or multiple concurrent connections | Per connection | Pays TCP/TLS setup cost repeatedly |
| **HTTP/1.1 sequential reuse** | Reuses one connection | Wait for **complete** response 1, then send request 2 | Response 1 then response 2 | **Persistent connection** does not mean concurrent |
| **HTTP/1.1 pipelining** | One connection | Send request 2 before final response 1 arrives | **Strictly in request order** | Can cut request-send wait, yet still suffers HOL |
| **HTTP/2/3 multiplexing** | One connection with multiple streams | Requests on independent HTTP-layer streams | Can interleave/finish out of order | Not an HTTP/1.1 feature |

A fifth common approach in browsers is **multiple parallel HTTP/1.1 connections** to the same origin/entry point. That is not pipelining: each connection has its own response flow, and responses from **different connections** can finish in any order.

### 1.1. One Logical Request Differs from One Socket

Suppose a client calls three endpoints:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products/43 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products/44 HTTP/1.1
Host: api.example.test

```

These are **three HTTP requests**, regardless of whether they travel over one, two, or three TCP connections. Each request has its own method, target, request headers, and optional body; each corresponds to its own final response or transport error.

**Do not infer connection count from the number of URLs called.** That depends on HTTP version, client stack, connection pool, proxies, TLS, timeouts, and connection health.

## 2. HTTP/1.1 Maintains Connections by Default

Before studying pipelining, you need to understand the **persistent connection** foundation.

In traditional HTTP/1.0 exchanges, servers usually close connections after each response; some implementations add keep-alive extensions. With HTTP/1.1, a connection can continue serving multiple request–response exchanges when messages are properly delimited and neither side requests closure.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: TCP/TLS connection A is established
    C->>S: GET /v1/products/42
    S-->>C: 200 OK + complete body of 42
    Note over C,S: Connection A remains open, idle
    C->>S: GET /v1/products/43
    S-->>C: 200 OK + complete body of 43
    Note over C,S: Connection A may be reused further or closed
```

Here the client **does not send** the second request before receiving the complete first response. This is **sequential reuse**.

### 2.1. No Need for Connection: keep-alive on Every Request

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Even though the request omits `Connection: keep-alive`, the connection can stay open under HTTP/1.1 defaults.

`Connection: close` signals ending reuse on the **current hop**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Connection: close

{"ok":true}
```

The response with the 11-byte ASCII body above can be **complete and successful**, yet the connection will not be used for the next request. Closing the socket after the response does not turn `200 OK` into an error.

### 2.2. Reusing a Socket Does Not Mean Caching

If a browser holds a fresh copy of `GET /v1/products/42` in its HTTP cache, the next read **may send no new request over the network**. Conversely, sending `GET /v1/products/43` on an old TCP connection is still **a new request**; the server may have to run business logic and read Redis or a database.

| Phenomenon | New HTTP request over network? | Can use existing connection? |
| --- | --- | --- |
| Browser cache HIT | May not | No connection needed for that HIT |
| New GET over keep-alive | Yes | Yes |
| CDN cache MISS | Request goes to origin | Can use upstream pool |
| Conditional GET with `If-None-Match` | Yes | Can use old or new connection |
| Opening URL after redirect | New request | Depends on redirect target and connection policy |

## 3. What Is Pipelining: Sending Next Before Receiving Previous

**HTTP/1.1 pipelining** allows a client to send multiple HTTP requests back-to-back on the same persistent connection **without waiting for the previous request's final response**.

Example of a client sending two `GET` requests over the same TCP connection:

```text
Client -> server bytes on one HTTP/1.1 connection:

GET /slow HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
GET /fast HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n

The client sent both requests before receiving /slow's response.
```

`\r\n` here denotes **CRLF** separating the start line and header fields in HTTP/1.1. Each request has its own header section, separated from the next request by an empty line. This illustrates a byte stream, not two separate TCP objects.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: One TCP connection
    C->>S: GET /slow HTTP/1.1
    C->>S: GET /fast HTTP/1.1
    Note over S: Both requests arrived before first final response
    S-->>C: Final response for /slow
    S-->>C: Final response for /fast
```

Compare with sequential reuse:

- **Sequential reuse:** send request 2 **after** final response 1 completes.
- **Pipelining:** send request 2 **before** receiving final response 1.
- **Both:** can use **one HTTP/1.1 connection**.
- **Only pipelining:** multiple requests are simultaneously awaiting responses on the same connection.

### 3.1. Pipelining Is Not Concurrent Response Transmission

In HTTP/1.1, on a single connection, responses corresponding to pipelined requests **must be sent in the exact order requests were received**. The server cannot arbitrarily send the second request's final response before the first just because business processing finished faster.

This is a **message ordering** constraint, not a rule that the server can only process one request at a time.

### 3.2. Server Can Process Early Yet Must Still Return in Order

A server can, under applicable protocol and implementation conditions, process safe requests concurrently. For instance, `GET /fast` may finish computing before `GET /slow`. However:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server HTTP runtime
    participant A as Handler /slow
    participant B as Handler /fast

    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    S->>A: Handle /slow
    S->>B: Handle /fast
    B-->>S: /fast ready first
    A-->>S: /slow ready later
    S-->>C: Response /slow
    S-->>C: Response /fast
```

This diagram assumes the runtime can schedule both handlers in parallel. Some servers choose to process sequentially rather than in parallel. **Do not assume pipelining forces servers to run in parallel**: it lets clients send early, while the runtime may process and buffer in its own way.

## 4. Request–Response Ordering and Pairing

In HTTP/1.1 pipelining, the client relies on **order** to pair final responses with pending requests on the connection.

| Request Receipt Order | Request | Final Response Required at Position |
| --- | --- | --- |
| 1 | `GET /slow` | 1 |
| 2 | `GET /fast` | 2 |
| 3 | `HEAD /metadata` | 3 |
| 4 | `GET /other` | 4 |

Suppose request 1 returns `404` and request 2 returns `200`: **different status codes do not permit reordering**. Likewise, response 1 having a large body while response 2 has no body also **does not permit** sending final response 2 ahead.

### 4.1. A Response Can Include Informational 1xx and Final Response

`100 Continue` or `103 Early Hints` are **informational responses** at the HTTP level, not the final response for a request. When reading a pipeline, distinguish them from final responses.

Conceptual example:

```text
Request A (e.g. with Expect: 100-continue) -- receives 100 Continue if applicable
Request A -- receives final response 201 Created
Request B -- receives final response 200 OK
```

Do not count `100 Continue` as "the final response of request A" and mistakenly pair `201 Created` with request B. Pipeline rules and parsers must account for intermediate responses semantically.

### 4.2. Do Not Use a Connection to Identify Users or Resources

A gateway's upstream HTTP/1.1 connection to an origin can carry requests belonging to many different accounts. Therefore:

- Identity must be authenticated **per request** via trusted credentials/context.
- URL/path and method reside in **each message**, not bound permanently to a connection.
- Do not use response sequence numbers or remote IP/port as business identifiers.

## 5. Head-of-Line Blocking in HTTP/1.1 Pipelining

**Head-of-line blocking (HOL)** is the central problem of pipelining: a request or response at the head of the queue **stalls subsequent responses** even when later processing may already be ready.

### 5.1. A Simple Timing Example

Assume **for illustration only**:

- `GET /slow` takes 800 ms for the server to prepare its final response.
- `GET /fast` takes only 20 ms to prepare.
- The client pipelines `/slow` ahead of `/fast` on **the same HTTP/1.1 connection**.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as HTTP Server
    participant A as Handler /slow
    participant B as Handler /fast
    C->>S: GET /slow
    C->>S: GET /fast (pipeline)
    S->>A: Process /slow (~800 ms)
    S->>B: Process /fast (~20 ms)
    B-->>S: /fast ready early
    Note over S: Must wait for /slow final response to be sent first
    A-->>S: /slow ready
    S-->>C: Final response /slow
    S-->>C: Final response /fast
```

This is a hypothetical timeline, **not a benchmark**, omitting many transmission delays and server execution details. The point to notice is that `/fast`'s final response **cannot overtake** `/slow`'s final response on the same connection, even though `/fast` finished processing early.

If the goal is reducing completion time for fast requests, pipelining **does not fundamentally solve** HOL.

### 5.2. Why Can't HTTP/1.1 Freely "Mix" Responses?

HTTP/1.1 messages have a start line, headers, body, and framing rules. There is no independent **stream identifier** like in HTTP/2/HTTP/3 to tell the client that a body chunk in the middle of a TCP stream belongs to response 2 while response 1 has not finished.

Consequently, the server **must not interleave** the bodies of two final responses on the same HTTP/1.1 connection. If a large response is transmitting, later responses must also wait until the preceding response completes on the wire per rules.

### 5.3. Three Different Kinds of Waiting

| Where Waiting Occurs | Cause | Does Pipelining Help? |
| --- | --- | --- |
| **Client waits before sending request 2** | Sequential reuse requires response 1 to finish before sending next | **May** eliminate wait time before sending request 2 |
| **Response 2 waits for response 1** | HTTP/1.1 requires responses in order | **No**; this is pipeline HOL |
| **Server waits for database/downstream** | Business logic, I/O, or slow queue | Pipelining **cannot fix** queries, locks, connection pools, or dependencies |

**Conclusion:** pipelining can reduce request transmission wait over the network, but offers no magic for processing or response ordering.

## 6. Comparison with Multiple Parallel HTTP/1.1 Connections

One way to increase concurrency in HTTP/1.1 is opening **multiple connections** to an endpoint. Two requests on **two different TCP connections** are not forced to return responses in a global order.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as Server

    Note over C,S: Connection A
    C->>S: A: GET /slow
    Note over C,S: Separate Connection B opened
    C->>S: B: GET /fast
    S-->>C: B: 200 /fast completes first
    S-->>C: A: 200 /slow completes later
```

This **does not violate** pipelining rules because each connection has its own request–response sequence. However, opening many connections carries costs:

- New TCP handshakes and TLS handshakes unless appropriate state can be reused.
- More sockets, file descriptors, RAM, and buffers on client/proxy/server.
- Greater resource contention, congestion, and environment connection limits.
- Possibility that connections are distributed to different backends across a load balancer.

Thus "more TCP connections is always faster" is false without measuring throughput, latency, and server load. HTTP/2/3 solve concurrency via **multiplexed streams** while still facing other transport and application limits.

## 7. Pipelining Is Not HTTP/2 Multiplexing

| Feature | HTTP/1.1 sequential reuse | HTTP/1.1 pipelining | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- | --- |
| Multiple requests share connection | Yes | Yes | Yes | Yes |
| Send new request while previous response incomplete | Usually no | Yes | Yes | Yes |
| Final responses forced to follow request order on same connection | Already sequential by sending pattern | **Yes** | **No** | **No** |
| Independent frame/stream ID | No | No | Yes, binary HTTP streams | Yes, QUIC request streams |
| Interleaving response DATA of streams | No | No | Yes | Yes |
| HTTP-level HOL from mandatory FIFO responses | Present if waiting sequentially | **Yes** | Avoids FIFO constraint at HTTP streams | Avoids FIFO constraint at HTTP streams |
| Transport | TCP | TCP | TCP | QUIC over UDP |
| Header compression | Not built in | Not built in | HPACK | QPACK |

### 7.1. HTTP/2 Still Has TCP-Level HOL

HTTP/2 allows stream B's response to finish before stream A, yet because streams share **one ordered TCP byte stream**, TCP packet loss can make data of **multiple HTTP/2 streams** wait for the lost segment.

HTTP/3 uses QUIC streams over UDP, avoiding one form of inter-stream HOL caused by TCP's sequential byte delivery requirement. Even so, congestion control, flow control, slow backends, or heavy business requests can still affect everything.

**Distinguish:** HTTP/1.1 pipeline HOL is an **HTTP-protocol response ordering** issue; HTTP/2 TCP HOL is a **transport-layer ordered byte recovery** issue.

### 7.2. Version Is Selected Per Hop

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 + QUIC"| E["CDN Edge"]
    E -->|"HTTP/2 + TLS/TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 + TCP"| O["Origin"]
```

A proxy can receive multiplexed HTTP/2 from a client and forward onto one or more HTTP/1.1 upstream connections. It must map requests and responses between front-hop streams and back-hop HTTP/1.1 exchanges; it **cannot** let arbitrary upstream completion order corrupt HTTP/2 stream mapping.

Version shown in the browser **does not prove** the origin handles HTTP/3. Each hop has its own connection pool, framing, TLS, and timeouts.

## 8. Why Is HTTP/1.1 Pipelining Rare in Real-World Clients?

In protocol terms, pipelining is a real capability. In everyday web practice, it is far less common than **sequential reuse**, **multiple HTTP/1.1 connections**, and later **HTTP/2/3**.

Key reasons:

1. **Head-of-line blocking:** a slow/large response at the front stalls fast responses behind it.
2. **Hard to handle unexpected connection close:** if a pipeline has multiple pending requests when the socket closes, you must determine which responses finished, which requests the server may have processed, and which can be retried.
3. **Inconsistent intermediary implementations:** servers, gateways, or proxies may buffer, cap pipeline depth, close early, or exhibit undesirable compatibility quirks.
4. **Methods with side effects:** pipelining write operations makes outcome determination far harder on connection errors; clients must respect idempotency.
5. **Auth, redirects, and protocol extensions:** a later request may need information only learned from an earlier response; sending early can send dependent requests in the wrong state.
6. **Memory/buffering overhead:** servers that process in parallel yet must preserve response order may have to buffer later responses.
7. **HTTP/2/3 replaced it with multiplexing:** directly eliminating the HTTP-layer FIFO constraint.

**Do not assume** Java `HttpClient`, modern browsers, or `curl` are pipelining just because you see "connection reused". You must verify **sending a request before receiving the previous response**, not merely sharing a socket.

## 9. Messages Must Be Delimited Accurately

HTTP/1.1 sends bytes on one continuous TCP connection. When pipelining multiple requests, the boundary between request 1 and request 2 **must be unambiguous**; similarly, the client must find response 1's end before interpreting response 2.

### 9.1. Header-Only Requests

```text
GET /a HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
GET /b HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
```

Each `\r\n\r\n` after the headers marks the end of that request's header section in this HTTP/1.1 illustration.

With `GET` carrying no request body in the example, bytes of the next request can immediately follow the end of the first request's headers; **no need to wait for a response** when a client appropriately pipelines.

### 9.2. Requests with Bodies Must Be Delimited Before the Next Request

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 29

{"productId":42,"quantity":1}
```

The illustrative ASCII JSON body has **29 bytes**. The HTTP parser must read all body bytes before accepting the start bytes of the next request on the same connection. However, **this is not advice to pipeline POSTs**: requests with side effects require dedicated retry/idempotency policies and generally should not be pipelined carelessly.

If a client or proxy sends the wrong `Content-Length`, bytes of the next request may be mistaken as part of the prior body or vice versa. Framing errors are far more dangerous when one connection carries multiple messages.

### 9.3. Responses with Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

`Content-Length: 11` tells the client the response body is **11 ASCII bytes**. In a pipeline, after those 11 bytes, subsequent bytes (if any) can begin the **next final response**; the client does not need TCP EOF to know response 1 ended.

`Content-Length` is a **byte count**, not Java `String` character count. With UTF-8 Vietnamese text, byte count can differ from character count.

### 9.4. Chunked Responses

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

This is a readable layout; on the wire HTTP/1.1 uses CRLF per rules. Chunk size `5` holds `Hello`, chunk `6` holds ` World`, and chunk `0` with valid trailers/message end signals the response body is complete. Only then does the parser start interpreting the next response.

`Transfer-Encoding: chunked` is HTTP/1.1 **message framing**, distinct from `Content-Encoding: gzip`/`br`, which is representation content coding. Do not forward `Transfer-Encoding: chunked` into HTTP/2/3 as an ordinary header: those versions have their own frame/stream termination.

### 9.5. Responses Without Bodies or Changing Protocols

- **`1xx`** responses are informational, not final responses; `100 Continue` must not be mispaired as the final response of a later request.
- Responses to **`HEAD`** have no body, even though metadata may describe the corresponding GET representation.
- **`204 No Content`** and **`304 Not Modified`** have no response body.
- **`2xx` to `CONNECT`** in tunnel scenarios does not proceed like an ordinary HTTP response body.
- **`101 Switching Protocols`** on a successful upgrade transitions the connection to a new protocol.

Therefore, a pipeline parser cannot just "slice bodies by `Content-Length` for every status"; it must understand **method and status semantics**.

### 9.6. Close-Delimited Responses Prevent Continuing the Pipeline

Some HTTP/1.x responses can use **closing the connection to delimit the end of the body**. If the body length is unknown and end is signaled only when the server closes the socket, that connection **cannot continue carrying final responses for subsequent requests**.

In a pipeline with multiple outstanding requests, ending a close-delimited response with EOF can leave unanswered requests stranded; the client must handle the indeterminate state rather than arbitrarily stitching bytes.

### 9.7. Request Smuggling and Desynchronization

If a proxy and origin parse `Content-Length`, `Transfer-Encoding`, or message boundaries differently, attackers can exploit this to create **request desynchronization/smuggling**. This lesson does not practice exploitation, but draws design requirements:

- Use standards-compliant, up-to-date HTTP parsers/runtimes.
- Do not send conflicting framing headers or blindly copy hop-by-hop metadata.
- Configure proxies/gateways to reject or normalize invalid messages.
- Test large request bodies, truncation, client disconnects, and connection reuse in your environment.

**Pipelining makes message boundaries even more critical**, because multiple requests exist consecutively on the same byte stream.

## 10. Limitations When Pipelining Multiple Requests

### 10.1. Only Consider Requests That Can Execute Independently

A semantically safer example:

```text
GET /v1/products/42
GET /v1/products/43
GET /v1/categories
```

These are typically independent read operations. Still, HTTP `GET` is defined as safe/idempotent **by semantics**, while real applications must implement it properly without hiding improper side effects behind GET.

Example you **should not blindly pipeline**:

```text
POST /v1/orders   -> create order #123
POST /v1/payments -> pay for order #123
GET  /v1/orders/123 -> check result
```

These operations **have business dependencies**. `POST /v1/payments` may need an order ID or confirmed status from the first response; sending before seeing results risks sending wrong state or losing track of what to retry.

### 10.2. Authorization and Authentication Challenges

A server or proxy may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Or a forward proxy may return `407 Proxy Authentication Required`. If subsequent pipelined requests were sent **before the client learned authentication is needed**, they may be rejected, waste resources, or require reprocessing.

Some historical authentication schemes even carried connection-bound state, complicating pipelining over proxies and moving requests across connections. Do not assume pipelined requests safely share credentials/sessions automatically; authentication and authorization must be evaluated per request.

### 10.3. Expect: 100-continue

For requests with large bodies, a client can use `Expect: 100-continue` to await a signal before sending the body (or proceed per applicable timeout/policy). This is a multi-step HTTP/1.1 exchange and should not be naively combined with pipelining.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    C->>S: POST /upload, headers + Expect: 100-continue
    S-->>C: 100 Continue (if accepted to proceed)
    C->>S: Upload body
    S-->>C: Final response
```

`100 Continue` is an **informational response**, not a final response. If the server returns an early final error instead of `100`, the client must not blindly keep pushing body bytes and dependent requests under old assumptions.

### 10.4. Outstanding Request Limits and Buffering

"Enabling pipelining" does not mean you can send **unlimited** requests on one socket. Clients must bound outstanding requests, buffered body sizes, deadlines, and memory. Servers/proxies may:

- Process sequentially even when requests arrive early.
- Buffer later responses to preserve FIFO.
- Limit queue/pipeline depth.
- Close the connection or return errors per policy.
- Enforce rate limiting and abuse protection.

**Do not equate implementation limits with general HTTP/1.1 semantics.** A server not optimized for pipelining can actually degrade performance instead of improving it.

## 11. HTTP Proxies, Gateways, and Load Balancers Make Flows Harder to See

In multi-intermediary systems:

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/1.1 connection A"| E["CDN / Edge"]
    E -->|"HTTP/1.1 or HTTP/2"| G["Gateway"]
    G -->|"HTTP/1.1 connection pool C"| O["Origin"]
```

**Pipelining only has meaning on a specific HTTP/1.1 hop.** A client may pipeline to the edge while the edge dispatches each request over separate upstream connections. Conversely, a client may use HTTP/2 to the gateway while the gateway dispatches across multiple HTTP/1.1 connections to the origin.

### 11.1. Each Hop Has Its Own Ordering

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant G as Gateway
    participant O as Origin

    Note over C,G: Connection A, pipelined requests
    C->>G: GET /slow (A: request 1)
    C->>G: GET /fast (A: request 2)
    Note over G,O: Gateway may use different upstream connections
    G->>O: GET /slow
    G->>O: GET /fast
    O-->>G: /fast result ready
    O-->>G: /slow result ready
    Note over G: On connection A, final responses must stay in order
    G-->>C: Final response /slow
    G-->>C: Final response /fast
```

Arrows between gateway and origin in the diagram represent **logical communications**, not proof they share one upstream TCP connection. The gateway may need to buffer `/fast` to satisfy ordering on connection A. Switching to HTTP/2 on the client hop lets stream ID mapping return responses out of order.

### 11.2. Hop-by-Hop Fields and Connection Close

`Connection` and connection-specific fields have **per-hop** scope. If a client sends:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: close

```

That applies to the **client → proxy** connection, not necessarily requiring **proxy → origin** to close as well. The proxy can keep its upstream pool serving other requests, depending on configuration.

If the proxy converts HTTP/1.1 to HTTP/2/3, it must not copy `Connection: keep-alive`, `Connection: close`, or `Transfer-Encoding: chunked` as ordinary headers into the newer version.

### 11.3. L4 vs L7 Load Balancing

An L4 load balancer may pin a TCP connection to one backend by flow, unaware of inner URLs/methods. If a client sends multiple pipelined requests on that connection, they may hit the **same backend**. An L7 proxy can inspect each request and pick upstreams per request, yet must **preserve accurate response mapping** on the client-facing hop.

**Do not use connection ID or peer IP as a user session**: a pooled upstream connection can serve multiple users. Cookies or bearer tokens are validated per request context and trust boundaries.

## 12. Connection Closing While Multiple Requests Are Unanswered

This situation is trickier than sequential reuse.

Suppose a client sent three GETs:

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    C->>S: GET /a
    C->>S: GET /b
    C->>S: GET /c
    S-->>C: Complete final response /a
    Note over C,S: Connection resets before final responses /b, /c
    Note over C: /a succeeded; /b and /c lack final responses
```

Assessment:

- `/a` has a **complete response**; no retry needed even though the connection later closed.
- `/b` and `/c` may not have been processed, may still be running, or may have caused side effects before their responses were lost.
- If all are `GET`s with proper semantics, the client may consider bounded retries with backoff and policy.
- If there is an order-creation or payment `POST`, **do not replay automatically** before verifying state/idempotency.

### 12.1. HTTP Connection Close Is Not an HTTP Status

`Connection: close` in a response indicates **stop reusing** the connection. It is not a `4xx`/`5xx` status, nor does it make a complete `200 OK` response fail.

```http
HTTP/1.1 200 OK
Content-Length: 11
Connection: close
Content-Type: application/json

{"ok":true}
```

After reading all 11 bytes, the client has the final response. The server closing TCP afterward is normal behavior.

However, if the server declared 1,000 bytes but sent only 500 bytes before resetting, the client **did not receive a complete response body**, even though it saw `200`.

### 12.2. Race with Idle Keep-Alive

A pooled connection may be closed by the server for idle timeout around the same time the client attempts to reuse it. The client may get EOF/RST. This is a transport event, **not automatically carrying an HTTP status**.

Determine whether the failure occurred **before or after request bytes were transmitted**. Libraries may retry certain requests per policy; the application must still consider side effects and idempotency.

### 12.3. Partial Responses and Streams

With a large streaming response, the HTTP server may already have sent `200` headers before detecting a downstream error. Once the status has been transmitted, you cannot simply "rewrite" that response into `500` as though nothing went on the wire. The client must detect truncated bodies via framing, checksums, or application-level protocols where needed.

In a pipeline, an error mid-body on the first response can render **all subsequent final responses** on the connection unparsable or undeliverable. That is another reason deep pipelines complicate failure handling.

## 13. Retries and Idempotency: Do Not Rely Only on HTTP Ordering

### 13.1. Reads Are Safer Than Writes

| Method | HTTP Semantics | When Response Is Lost in a Pipeline |
| --- | --- | --- |
| `GET` | Safe, idempotent | May retry in controlled fashion on transient errors, if implementation obeys semantics |
| `HEAD` | Safe, idempotent | Usually similar to GET in retry policy |
| `PUT` | Idempotent in intended effect | Must verify resource/version preconditions and actual side effects |
| `DELETE` | Idempotent in intended effect | Retries may yield different statuses (e.g., `404` on second try) |
| `POST` | Not idempotent by default | Requires idempotency key or reconciliation mechanism |
| `PATCH` | Not idempotent by default | Depends on patch style and API contract |

Even for GETs, unbounded mass retries can **amplify load when the backend is already overloaded**, causing more timeouts. Enforce a retry budget, exponential backoff with jitter, and an overall deadline.

### 13.2. Lost Response After Commit

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders (pending request)
    G->>O: Forward POST
    O->>D: Create order, COMMIT #123
    D-->>O: Write succeeded
    Note over C,G: Connection reset before client receives response
    O-->>G: 201 Created + Location
    Note over C: Business outcome uncertain
```

The client not receiving `201` **does not prove the order was not created**. Resending the same POST when the server does not support idempotency can create two orders.

An appropriate API contract can use:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-abc123

{"productId":42,"quantity":1}
```

`Idempotency-Key` does not automatically take effect simply because the client sends the header. **The server must implement** key validation, payload binding, state storage, and returning the repeated result per contract.

### 13.3. Multi-Layer Retries

If the client, gateway, and downstream service each retry multiple times, one failure can cause **retry amplification**. Define which layer performs retries, which errors qualify, how to distinguish an HTTP response from a transport error, how trace/correlation IDs are logged, and how side effects are verified.

**Pipelining does not provide exactly-once processing.** In fact, with multiple outstanding requests, determining which request needs retrying becomes harder.

## 14. Caching, Redirects, and Content Negotiation in a Pipeline

These HTTP features retain normal semantics even when requests are sent early on the same connection.

### 14.1. Caching Can Eliminate Requests Before Pipelining

If the browser HTTP cache has a fresh representation, the next `GET` can be served from the browser **without sending a network request**. A CDN shared cache can likewise return data without calling the origin. Therefore:

- **Pipelining** is a strategy for sending **actual HTTP requests** over an HTTP/1.1 connection.
- **HTTP caching** can prevent a request from needing to be forwarded to the next hop.
- **Application caching** (RAM/Redis) at the origin only helps after the origin receives the request, unless an outer cache exists.

They are not the same feature.

### 14.2. Conditional GET and 304 Not Modified

Initially the origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"
Vary: Accept-Language
Content-Length: 9

{"id":42}
```

Later a cache may send:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v7"

```

If the representation has not changed, the origin can return `304 Not Modified` **with no body**. In a pipeline, the client/parser must know `304` is a final response **carrying no body** so it pairs the next response to the right request instead of waiting for JSON.

### 14.3. Redirects Create New Requests

```http
HTTP/1.1 308 Permanent Redirect
Location: /v2/products/42
Content-Length: 0

```

The client can follow `Location` with a **new request**. However, if the client already pipelined other requests before seeing `308`, they may still be outstanding on the old connection. Hence automatic redirects and pipelining require a client stack capable of managing **ordering, state, and credentials**.

With `307`/`308`, clients following redirects must preserve method/body; `303` typically transitions to GET except HEAD; `301`/`302` have historical compatibility behaviors for some POSTs. Do not send bearer tokens to untrusted redirect hosts.

### 14.4. Content Negotiation and Vary

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi

```

Another request to the same URL might have `Accept: application/json`. Each request has its own headers, even when pipelined on the same socket. The origin can return PDF or JSON per contract; the response needs `Content-Type` and, where appropriate, `Vary: Accept, Accept-Language` so shared caches pick the right variant.

**Never merge pipelined requests into one shared set of headers.** Cookie, Authorization, Accept, and Content-Type can differ across requests on the same connection.

## 15. Java 17 Example: Sequential Reuse and Concurrent Requests

Java's `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2 depending on capabilities/configuration. To study HTTP/1.1, we can configure `Version.HTTP_1_1` and **reuse a single client object**.

**Important:** Java `HttpClient.sendAsync()` **is not an API enabling HTTP/1.1 pipelining**. When sending multiple concurrent requests over HTTP/1.1, the library may use **multiple TCP connections**, rather than pipelining on one connection.

### 15.1. Sequential Reuse with send()

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SequentialHttp11Demo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    static void get(String path) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<String> response =
            CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println(path + " -> " + response.statusCode()
            + " (" + response.version() + ")");
    }

    public static void main(String[] args) throws Exception {
        get("/slow");  // Wait for final response (and read entire body).
        get("/fast");  // Only then start the second request.
    }
}
```

This is **sequential** in application code. The connection may be reused since the same `HttpClient` manages the pool, though **there is no guarantee** the server has not closed the connection. `response.version()` tells you the version on the Java client hop, **not a connection ID**.

### 15.2. Concurrent Requests with sendAsync()

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class ConcurrentHttp11Demo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest slow = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080/slow"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpRequest fast = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080/fast"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        CompletableFuture<HttpResponse<String>> a =
            client.sendAsync(slow, HttpResponse.BodyHandlers.ofString());
        CompletableFuture<HttpResponse<String>> b =
            client.sendAsync(fast, HttpResponse.BodyHandlers.ofString());

        CompletableFuture.allOf(a, b).join();

        System.out.println("slow -> " + a.join().statusCode());
        System.out.println("fast -> " + b.join().statusCode());
    }
}
```

This code initiates two asynchronous calls close together, yet **does not prove they were pipelined on one socket**. To observe actual sockets, you need HTTP client debug logs, server logs, or packet captures in an authorized environment. Do not infer from two concurrent `CompletableFuture` instances that HTTP/1.1 has multiplexing.

### 15.3. Why Not Use HttpClient to Manually Set Connection: keep-alive?

The JDK HTTP client manages connection-specific fields, and some headers like `Connection` are restricted in the request builder. Applications should generally let the HTTP stack manage reuse rather than intervening at the socket level per business endpoint.

**Do not use Java `sendAsync()` as an example claiming pipelining.** It illustrates application and library concurrency; the wire mechanism may be multiple connections.

## 16. Actual Pipeline Example with Raw Java Socket (Lab Only)

To **clearly see the boundary between pipelining and sendAsync**, the example below sends **two HTTP/1.1 GETs on the same TCP connection before reading any response**. This is strictly a lab exercise against a **local server you control**, not a production HTTP client: it does not properly handle framing, TLS, redirects, cookies, chunked/body parsing, or proxies.

### 16.1. Illustrative Code Snippet

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class RawHttp11PipelineLab {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 8080)) {
            socket.setSoTimeout(5000);

            // Two independent requests, one TCP connection.
            String requests =
                "GET /slow HTTP/1.1\r\n" +
                "Host: 127.0.0.1:8080\r\n" +
                "\r\n" +
                "GET /fast HTTP/1.1\r\n" +
                "Host: 127.0.0.1:8080\r\n" +
                "Connection: close\r\n" +
                "\r\n";

            OutputStream out = socket.getOutputStream();
            out.write(requests.getBytes(StandardCharsets.US_ASCII));
            out.flush(); // Sent both requests before starting to read.

            // Just to view raw responses: last request asks to close connection.
            InputStream in = socket.getInputStream();
            in.transferTo(System.out); // Read until EOF.
        }
    }
}
```

Key takeaways:

1. `requests` contains **two structurally valid HTTP/1.1 requests**.
2. The code **writes both before reading**, making this an illustration of **pipelining** at the byte-stream level.
3. The second request sends `Connection: close` so the server closes the connection after the final response in a normal scenario, allowing the lab to read the raw stream until EOF.
4. If the server supports handling these requests, final responses must be emitted **strictly in the order** `/slow` then `/fast`.
5. If a server/proxy does not handle pipelining well, it may close early, return only one response, or time out. That is why a **local endpoint** is used rather than sending raw socket bytes to external systems.
6. `in.transferTo(System.out)` only prints raw bytes; it is **not an HTTP parser**. Never use it as a basis for handling JSON bodies, multi-response statuses, or content lengths in production.
7. The example uses **non-TLS HTTP on loopback** to study framing. Do not switch to HTTPS using a plain `Socket` without a proper TLS stack.
8. The local server must provide `/slow` and `/fast` endpoints. Without a server, a connect error is a **lab setup error**, not proof the protocol is wrong.

### 16.2. Do Not Run Experiments Against Unauthorized Services

Raw pipeline labs must be run against test servers you own or are authorized to test. Do not use raw pipelining as a bulk "parser fuzzer" against production gateways. Focus on learning **response ordering and connection lifecycle**, not probing other systems' security setups.

## 17. Practice with curl: Confirm Reuse, Do Not Equate with Pipelining

`curl` is convenient for checking HTTP/1.1 statuses, headers, and **reusing connections**. However, **two URLs in one curl command do not automatically prove pipelining**. Under normal usage, curl may process sequentially, or use concurrency/multi-interface per configuration, rather than necessarily pipelining on a single TCP connection.

Suppose you have a local endpoint `http://127.0.0.1:8080`:

```bash
# Two URLs in one process; observe reuse behavior.
curl --verbose --http1.1 \
  http://127.0.0.1:8080/slow \
  http://127.0.0.1:8080/fast

# Request closing the connection after the corresponding response.
curl --verbose --http1.1 \
  --header 'Connection: close' \
  http://127.0.0.1:8080/slow \
  http://127.0.0.1:8080/fast
```

Reading output:

- You may see messages like `Re-using existing connection` or a connection number depending on build/version.
- If the server closes per `Connection: close`, the next request may open a new connection.
- **Reuse is not pipelining:** you must observe **when request 2 is sent relative to receiving final response 1**.
- `curl --no-keepalive` relates to TCP keepalive probes, **not** the standard mechanism to make HTTP/1.1 close after each response.

### 17.1. Observing Status and Framing

```bash
# Show status, headers, body.
curl --include --http1.1 http://127.0.0.1:8080/slow

# HEAD has no response body.
curl --head --http1.1 http://127.0.0.1:8080/fast

# Separate HTTP status from transport details.
curl --verbose --http1.1 \
  --connect-timeout 3 --max-time 5 \
  http://127.0.0.1:8080/slow
```

`--max-time` is a curl client-side time limit, not an HTTP status code. On timeout, the client may **fail to receive a response** even though the server processed the request.

### 17.2. Headers and Tools Only See the Client Hop

With a CDN/reverse proxy, curl typically observes **client → edge**. It does not know for sure whether gateway → origin uses pipelining, connection pooling, or HTTP/2. Internal logs/traces are needed to verify.

`--verbose` can print credentials or cookies if sent. Do not include tokens, session IDs, passwords, or personal data in shared logs.

## 18. Diagnosing Pipelines via Logs and Tracing

If a request is slow or has an unexpected status, determine the **hop**, **order**, and **where the response originated**.

| Observation | Possible Explanation | What to Verify |
| --- | --- | --- |
| One connection, two consecutive GETs | Sequential reuse or pipelining | When second GET was sent relative to first final response |
| Two requests sent before response 1 | Sign of HTTP/1.1 pipelining | Same connection? Valid message framing? |
| `/fast` finishes processing earlier yet returns after `/slow` | HOL due to response FIFO | Server processing vs write-completion timestamps |
| `/fast` returns before `/slow` at client | Could be **two connections** or HTTP/2/3 streams | Version, connection ID, stream ID |
| Origin log missing second GET | Cache HIT, gateway block, or request not forwarded | Edge cache HIT/MISS, gateway route/access logs |
| `502 Bad Gateway` | Gateway hit upstream error | Upstream connect/read/parser logs |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | Upstream timing, deadlines, origin/DB spans |
| TCP reset with multiple outstanding requests | Connection dropped before all responses finished | Which requests completed, which methods can retry |
| `401` or `407` in a pipeline | Authentication challenge | Auth flow, per-request credentials, proxy |
| Corrupted JSON or client hangs forever | Wrong Content-Length/chunked/no-body handling | Framing and HTTP parser state |

### 18.1. Attach Request IDs, But Do Not Treat Request IDs as Sessions

In production systems, normalized `traceparent` or request IDs can link gateway, origin, and downstream logs. A connection ID usually has meaning **on a single hop**, while a request ID follows each request. Do not use a shared connection ID to lump all traffic into one user session.

If sketching a concrete pipeline, note:

```text
TCP connection C17 (client -> gateway, HTTP/1.1):
  t=0 ms    GET /slow       sent
  t=1 ms    GET /fast       sent
  t=800 ms  /slow 200      final response complete
  t=810 ms  /fast 200      final response complete

=> Evidence of pipelining if request 2 was sent before final response 1.
=> Cannot conclude /fast was processed starting at t=1 ms without server traces.
```

These timestamps are **hypothetical numbers for learning**, not a benchmark or real measurement.

### 18.2. When Status Does Not Equal the Faulting Layer

`200` may be a CDN cache HIT; the origin received no request on this turn. `404` may mean the router lacks a route or the business service cannot find the resource. `504` is usually generated by a gateway when upstream times out, yet the root cause may be a slow database.

**Do not blame every error on "pipelining"** simply because requests shared a connection. Inspect caching, auth, routing, body framing, application latency, and transport before concluding.

## 19. Common Misconceptions

- **"HTTP/1.1 keep-alive is pipelining."** No. Sequential reuse waits for the previous response; pipelining sends a new request before receiving the old response.
- **"Pipelining means responses return in order of processing completion."** False. HTTP/1.1 must send final responses **in request order** on the connection.
- **"One HTTP/1.1 connection holds multiple streams like HTTP/2."** False. HTTP/1.1 has no independent stream IDs to multiplex responses.
- **"A pipelined server must execute handlers in parallel."** No. A server may execute sequentially, or execute safely in parallel and still send responses FIFO.
- **"Pipelining always speeds up every API."** No. HOL, buffering, compatibility issues, and backend latency can reduce gains or cause slowdowns.
- **"Two Java `CompletableFuture` `sendAsync` calls prove HTTP/1.1 pipelining."** No. The library may use multiple TCP connections.
- **"Two requests on one TCP connection can receive out-of-order responses because bodies have `Content-Length`."** No. Framing gives boundaries, not relief from FIFO ordering.
- **"HTTP/2 has no HOL at any layer."** False. TCP packet loss can still make HTTP/2 streams wait.
- **"HTTP/3 fixes a slow database."** No. QUIC does not alter business-logic execution time.
- **"`Content-Length` is Java `String` character count."** False. It concerns byte count per framing.
- **"Chunked is gzip."** False. Chunked is HTTP/1.1 transfer coding; gzip is content coding.
- **"`304` will carry a JSON body if `ETag` matches."** False. `304 Not Modified` has no body; the cache uses its stored copy.
- **"A client timeout in a pipeline proves the request did not run."** No. The server may process and commit before the response is lost.
- **"A `POST` with an `Idempotency-Key` header is automatically safe."** No. The server must actually implement the idempotency contract.
- **"`Connection: close` at the browser forces the origin to close its connection too."** No. It is a hop-by-hop field.
- **"Missing request at origin proves the gateway dropped the pipeline."** No. Could be cache HIT, auth/rate limit, or routing.
- **"Pipelining lets requests from multiple users be combined without per-request auth checks."** False. Identity/permissions must be evaluated per request.
- **"Response 2 having status 200 tells the client response 1 is done."** No. Framing/ordering must be respected and full messages parsed first.
- **"Opening 10 TCP connections is always better than 1."** No. It increases connection/resource overhead and can cause contention.
- **"Browser reporting `h3` means the origin runs HTTP/3."** No. HTTP version can change per hop.

## 20. Self-Check Exercises

**Scenario A.** A client sends `GET /a`, waits for `200` with complete body, and only then sends `GET /b` on the same TCP connection. Is this sequential reuse or pipelining?

**Scenario B.** A client sends `GET /slow` and `GET /fast` on the same HTTP/1.1 connection before receiving the first response. The server finishes processing `/fast` first. Can the server send `/fast`'s final response before `/slow`'s?

**Scenario C.** Two HTTP/1.1 requests are sent concurrently on **two TCP connections**. The second request's response completes first. Does this violate HTTP/1.1 pipelining FIFO?

**Scenario D.** A Java app creates two `CompletableFuture` instances via `HttpClient.sendAsync()` with `Version.HTTP_1_1`. Can we conclude the client used pipelining?

**Scenario E.** An HTTP/1.1 response has `Content-Length: 11` and body `{"ok":true}`. How does the parser know subsequent bytes can belong to the second response?

**Scenario F.** A response for `HEAD /metadata` has `Content-Length: 400`. Must the pipeline parser read 400 body bytes before accepting the next final response?

**Scenario G.** In a pipeline, the origin returns `304 Not Modified` for a `GET` request with `If-None-Match`. Is there a JSON body immediately after the `304` headers?

**Scenario H.** A gateway receives two pipelined GETs on one client connection and sends them over two separate origin connections. The origin returns the second GET's result faster. What must the gateway do when returning both final responses on the client HTTP/1.1 connection?

**Scenario I.** A client pipelines three GETs; it receives the complete first response, then TCP resets before the remaining two responses arrive. Can those two requests be retried? What conditions should be weighed?

**Scenario J.** A `POST /v1/orders` operation committed, but the response was lost due to a connection reset. Why can't pipelining or auto-retry guarantee no duplicate order is created?

**Scenario K.** A CDN has a cache HIT for `GET /v1/products/42` and does not call the origin. Can this event be used to claim the origin uses HTTP/1.1 pipelining?

**Scenario L.** A browser uses HTTP/2 to the gateway, and the gateway uses HTTP/1.1 to the origin. The browser receives response B before A. Is this a contradiction with HTTP/1.1?

**Scenario M.** A client encounters `401 Unauthorized` on the first request in a pipeline. Why might subsequent requests encounter auth issues even though the client thought it sent multiple independent GETs?

**Scenario N.** A client runs curl with two URLs in one process and sees "Re-using existing connection". What has been proven, and what has **not** yet been proven?

**Scenario O.** A server sends the first response with a close-delimited body and closes TCP. Can it continue sending the second pipelined final response on the same connection?

### Suggested Answers

1. **A:** Sequential reuse: request 2 is sent after response 1 completes.
2. **B:** No. HTTP/1.1 pipelining requires final responses strictly in the order requests were received on the connection.
3. **C:** No. FIFO binds responses on **the same pipelined connection**, not global order across two connections.
4. **D:** No. `sendAsync()` creates application-level concurrency; the HTTP/1.1 stack may use multiple sockets. Traces/connection IDs and send timings are needed.
5. **E:** `Content-Length` specifies the number of body bytes; after reading 11 bytes, the final response is complete per framing.
6. **F:** No. `HEAD` carries no response body; metadata can describe the corresponding GET representation size.
7. **G:** No. `304` has no response body. The cache uses its stored representation, if a suitable one exists.
8. **H:** The gateway must preserve final response order on the client's HTTP/1.1 connection, potentially buffering the later request's response.
9. **I:** Retrying GETs can be considered given safe/idempotent semantics, with a retry budget, deadline, and checking which responses already arrived; do not retry infinitely.
10. **J:** The server may already have executed side effects; retries require a server-supported idempotency key or state reconciliation.
11. **K:** No. A CDN cache HIT can prevent requests from reaching the origin; it provides no evidence of upstream pipelining.
12. **L:** No. Browser-side HTTP/2 streams can complete out of order; the gateway can use multiple HTTP/1.1 upstream connections or manage proper mapping.
13. **M:** Subsequent requests may have been sent before the client received the auth challenge, lacking proper credentials/context and needing policy-compliant reprocessing; do not pipeline requests dependent on unestablished auth.
14. **N:** Proves the tool likely reused a connection across multiple requests per that hop's logs; **does not prove pipelining**, because the second request may have been sent only after the first response finished.
15. **O:** No. Closing TCP to delimit the first response means that connection cannot carry subsequent responses.

---

**Remember:** **HTTP/1.1 sequential reuse** allows sending multiple requests one after another on a persistent connection; **HTTP/1.1 pipelining** allows sending the next request **before** receiving the previous final response, yet final responses on that connection **must be sent in request order**. Thus pipelining is not multiplexing and still suffers **head-of-line blocking**; it also makes timeouts, connection closure, framing, auth, and retries harder to manage. When analyzing multiple requests, determine **which connection, which send order, where body boundaries lie, which responses completed, and what side effects may have occurred**. HTTP/2/3 support more independent streams, but **do not replace method semantics, security, caching, redirects, or API idempotency**.
