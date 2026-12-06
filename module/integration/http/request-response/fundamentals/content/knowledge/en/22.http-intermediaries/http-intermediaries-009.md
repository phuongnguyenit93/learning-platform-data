# Size limits, timeouts, and connection counts across multiple layers

A client calls `POST https://api.example/uploads` to upload a file. The backend application is configured to accept up to 100 MiB, yet a 30 MiB request still receives `413 Content Too Large`. Another request of only a few hundred bytes receives `431 Request Header Fields Too Large`; under high load, clients see `503 Service Unavailable` even though backend CPU sits idle; and a streaming API sending steady data gets closed after exactly one minute. **Limits across an HTTP journey are not just the final application's limits.** CDN, load balancer, reverse proxy, WAF, API gateway, service mesh, HTTP client, and origin each enforce their own limits, many of which cannot be deduced from a single status code.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module aims to understand the complete request–response journey across URL, method, status code, headers, body, protocol version, and connection, and to practice reading messages and analyzing caching, redirects, content negotiation, and transport errors for semantically sound client–server communication. In this lesson, we focus on **resource and time budgets enforced independently at each hop**, how those limits interact, and how to pinpoint where a request was actually blocked.

After this lesson, you will be able to:

1. Distinguish limits on **request-target/URI, header section, request content, response content, connections, streams, concurrency, queues, and request rates**.
2. Explain why `413`, `414`, `431`, `408`, `429`, `502`, `503`, and `504` are not interchangeable.
3. Draw the timeline DNS → connect → TLS → request headers/body → upstream response headers/body → completion, and assign timeouts to the right phases.
4. Distinguish **idle timeout**, **per-operation timeout**, **absolute deadline**, **keep-alive idle timeout**, and **connection lifetime**.
5. Understand how H1 persistent connections differ from H2/H3 multiplexed streams, flow control, and stream concurrency, knowing "one connection" does not equal "one request."
6. Explain how request/response buffering, compression, SSE/gRPC/WebSocket streaming, and retries impact per-hop resources.
7. Design per-route budgets, fail-closed controls when needed, and defenses against slow clients, header abuse, and decompression bombs without breaking streaming.
8. Simulate enforcing size, concurrency, and timeout rules in Java 11 **without opening sockets or sending network requests**.

## 1. Every intermediary can be a rejection point

A hypothetical journey:

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS / H3"| E["CDN + WAF"]
    E -->|"HTTPS / H2"| G["API gateway"]
    G -->|"HTTP/1.1 or H2"| M["Service mesh"]
    M --> O["Origin application"]
    O --> M
    M --> G
    G --> E
    E --> C
~~~

Each arrow is **one hop** with potentially different HTTP version, connection, TLS, and resource policies. For example:

| Checkpoint | Limits that may exist | Observable impact |
|---|---|---|
| Browser/HTTP client | Max response bytes, upload source, pool/timeouts | Client rejects or cancels request itself |
| CDN/WAF | Max URL/header/body, inspection window, quota, idle timeout | Request may never reach gateway |
| Gateway | Route quota, queue, body buffer, upstream connection pool | Gateway may emit `413`/`429`/`503` |
| Service mesh | Streams, peer connections, circuit breaker, per-try timeout | May reset stream or return proxy error |
| Origin | HTTP parser, body size, worker concurrency, deadline | Application may emit `400`/`413`/`503` |
| Response path | Header/body limits, buffering, compression, client read speed | Origin succeeds yet client gets error or partial response |

**There is no universal "HTTP limit" applying to all systems.** RFCs define syntax, semantics, and certain obligations; specific thresholds (bytes, seconds, connections) are product/implementation/configuration choices. Do not treat illustrative numbers in this lesson as defaults for Nginx, Envoy, HAProxy, Java, or any CDN.

### 1.1. Inbound and outbound limits are independent

The edge may accept client bodies up to 50 MiB, forwarded by the gateway only after WAF scanning. The gateway may call a backend supporting only 10 MiB. Conversely, the origin may produce a 200 MiB response while the client library caps downloads at 20 MiB. **A single exchange carries distinct limits in both directions**, and the response path does not share the request path's policy.

### 1.2. First question to ask: who emitted the error?

~~~text
Client --- A ---> CDN --- B ---> Gateway --- C ---> Origin
       request     request        request

Origin --- D ---> Gateway --- E ---> CDN --- F ---> Client
        response      response      response
~~~

When the client receives `413`, it could have been created by the CDN, gateway, or origin. A `504` could come from the CDN waiting on the gateway or the gateway waiting on the origin. A status code **does not carry the address of the proxy that emitted it**: you need correlated logs, connection info, and response-source metrics per hop.

### 1.3. "Smallest wins" is only a rough first approximation

If a body passes untouched across three hops and each applies an equivalent byte cap, the effective cap normally cannot exceed the **smallest threshold**. Yet with request rewriting, compression/decompression, streaming, buffering, or limits counting different quantities, **you cannot just take `min()` of three arbitrary numbers**. You must know **which bytes** each layer counts, **when**, and **before or after transformations**.

## 2. Classifying limits before tuning configuration

| Category | Common units | Core question |
|---|---|---|
| Request-target/URL | Bytes/characters per parser | Is the path/query accepted and routable? |
| Header section | Bytes, field-line count, per-value size | Does the HTTP parser accept the metadata? |
| Request body | Encoded bytes, decoded bytes, or both | Does the upload/payload exceed limits? |
| Response headers/body | Bytes or representation size | Can proxy/client hold/transfer the whole response? |
| Request/response buffers | RAM bytes, disk bytes | How much temporary data must be held? |
| Concurrent connections | TCP/QUIC connection count | Enough sockets/FDs/ports/pool capacity? |
| Concurrent requests/streams | In-flight tasks or H2/H3 streams | How much work can run simultaneously? |
| Queue depth | Waiting tasks/bytes | Backpressure or reject when overloaded? |
| Request rate/quota | Requests/sec/min, tokens/tenant | Did the caller exceed permitted usage? |
| Timeout/deadline | Milliseconds/seconds | Which phase waited too long? |
| Retry budget | Retry attempts and time allotted | Does it amplify load or repeat side effects? |

### 2.1. Size limits are not time-window quotas

A 4 KiB request body passes a 2 MiB max-body limit, yet a caller sending 1,000 requests/s may still receive `429 Too Many Requests`. Conversely, a client sending **one** 3 GiB upload may get `413` despite plenty of rate-limit headroom. **Byte limits** and **request rates** address different risks.

### 2.2. Concurrent streams do not equal concurrent TCP connections

In HTTP/1.1, connection reuse serves multiple requests **over time**; H1 lacks H2/H3-style multiplexed streams. In HTTP/2/3, **one connection** can carry many concurrent streams. A `max_connections=100` limit does not mean `max_inflight_requests=100` when backend/gateway multiplex.

### 2.3. Units must be stated explicitly

**1 KiB = 1,024 bytes; 1 MiB = 1,048,576 bytes**; KB/MB are sometimes decimal in product docs. Never compare `10 MB` on the frontend with `10 MiB` on the backend without verifying units. For HTTP fields, wire-encoded compressed bytes also differ from header-section size after decompression or Unicode handling.

## 3. Request-target and URI limits: error 414

An HTTP request can pack data into path/query:

~~~http
GET /search?q=java&filter=recent HTTP/1.1
Host: api.example
Accept: application/json

~~~

If the request-target is longer than the server is willing to interpret, `414 URI Too Long` applies per HTTP semantics.

### 3.1. Do not confuse 414 with 413

~~~http
GET /search?ids=1,2,3,... HTTP/1.1
Host: api.example

~~~

The issue is **request-target/URI**, not body. `413 Content Too Large` applies to **request content**, whereas `431 Request Header Fields Too Large` applies to **request header fields**. Parsers have specific thresholds and responses, yet diagnosis must pinpoint **which component** exceeded limits.

### 3.2. Why do URLs grow too long?

- Search filters cramming thousands of IDs into query parameters.
- Apps embedding JSON or long tokens in URLs.
- Redirect URLs nesting return URLs/encoded state repeatedly.
- Queries appended repeatedly across retries/redirects.
- Encoding inflating byte length; Unicode characters are not always single UTF-8 bytes.

**Never move sensitive data into the query just to dodge a body limit**: URLs appear in browser history, access logs, telemetry, and Referer headers per browser policy. For large payloads, design a proper API request body with its own limits instead of abusing URIs.

### 3.3. Host and authority must still be valid

HTTP/1.1 requires valid `Host`; H2/H3 use `:authority` with `:scheme` and `:path`. If a forward proxy receives an absolute-form request-target, the absolute URI's authority governs the target per H1 rules. Never "fix 414" by truncating paths/queries or skipping host validation: that can switch resources or break authentication/tenant routing.

### 3.4. Proxy rewrites can change URI length

~~~text
Public:
  https://api.example/v1/items?filter=...

Upstream:
  http://catalog.internal:8080/internal/catalog/items?filter=...
~~~

A gateway adding prefixes or internal query parameters can make the request-target **longer** on the upstream hop. Thus passing frontend limits while hitting `414` at the backend is an entirely plausible hypothesis. Never assume the backend sees the exact URL the client sent.

## 4. Header section limits: `431` and parser bounds

HTTP fields carry `Host`, `Authorization`, `Cookie`, `Accept`, `Content-Type`, and forwarded/tracing metadata. A proxy may cap:

- Total header section bytes (or decoded field block).
- Size of an individual field name/value.
- Number of field lines.
- Size of the request line or request target (H1).
- Parameter depth/count for complex syntax.

### 4.1. Example oversized cookie and tracing headers

~~~http
GET /account HTTP/1.1
Host: api.example
Cookie: sid=REDACTED; preferences=...; sessionData=...
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

~~~

In a real request, `...` must be valid data. When cookies grow too large or multiple tiers append `Forwarded`/`Via`/baggage, an intermediary may return:

~~~http
HTTP/1.1 431 Request Header Fields Too Large
Content-Length: 0

~~~

`431` concerns header fields, not upload body size. A server might also reject malformed requests with `400` or behave differently when caps trigger. **Do not deduce which parser rejected from one status alone**; check logs at the rejecting hop.

### 4.2. HTTP field names are case-insensitive

~~~http
X-Trace-ID: a
x-trace-id: b
~~~

In H1, field names are case-insensitive. If an app enforces a single-value policy for a field, never let attackers evade limits using mixed casing where different layers pick first vs last. H2/H3 transmit field names in lowercase.

### 4.3. Header compression differs from content compression

HTTP/2 uses **HPACK** and HTTP/3 uses **QPACK** to encode field sections compactly. A **small header block on the wire** does not mean the decoded header section is small. Receivers must protect parser resources and cap sizes after decoding; never bound only compressed wire bytes while ignoring decoded fields.

HTTP/2 defines `SETTINGS_MAX_HEADER_LIST_SIZE` to advertise the header list limit an endpoint is willing to accept per protocol rules. HTTP/3 defines `SETTINGS_MAX_FIELD_SECTION_SIZE` for field section size. **Protocol settings alone do not form a complete application/WAF policy**, and rejection behavior varies by version and implementation.

### 4.4. Limits depend on hop and direction

A service can emit an oversized `Set-Cookie` in a response, or a gateway can add security/correlation fields. Client/proxy **response header section** limits can also be exceeded even when request headers are tiny. When clients fail reading responses, check **outbound header bytes** rather than assuming upload body issues.

### 4.5. Do not "fix" by raising header limits endlessly

Oversized headers often signal poor cookie/session design, unbounded tracing baggage, forged Forwarded chains, or parser RAM/CPU exhaustion attacks. Fixes include shrinking client data, smaller tokens, bounded hops, max bytes/fields, log sanitization, and proxy trust policies.

## 5. Request content limits: `413`, framing, and encoding

HTTP/1.1 request:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Type: application/octet-stream
Content-Length: 10485760

~~~

`Content-Length: 10485760` represents 10 MiB when real content bytes match. Yet it **does not guarantee the full content has arrived**, and policies can reject before or while reading the body.

### 5.1. `413 Content Too Large`

An intermediary can return `413` when request content exceeds what it is willing or able to process:

~~~http
HTTP/1.1 413 Content Too Large
Content-Length: 0

~~~

If the server knows from valid metadata that the request is definitely too big, it can reject early; if total size is unknown, it must **count bytes while receiving**. The response may include `Retry-After` when appropriate for temporary constraints, yet `Retry-After` **does not turn an oversized upload into something guaranteed to succeed on retry**.

### 5.2. Chunked H1 does not bypass body limits

~~~http
POST /uploads HTTP/1.1
Host: api.example
Transfer-Encoding: chunked

5
hello
0

~~~

This is an illustrative transcript; H1 wire format requires valid CRLFs. Chunked is solely an H1 **transfer coding/framing**, not unlimited body permission. Proxies must sum actual content bytes and enforce quotas rather than relying on the presence of `Content-Length`.

### 5.3. Content-Encoding and decompression bombs

~~~http
POST /import HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 4096

~~~

In a hypothetical case, 4 KiB of gzip content can decompress to hundreds of MiB for highly compressible data. A WAF measuring **compressed bytes** sees a tiny request, while the backend consumes huge memory post-decompression. Policies should cover:

1. Compressed/encoded request size.
2. Decoded size and expansion ratio where appropriate.
3. JSON/XML nesting depth and parser complexity.
4. CPU, memory, disk quotas, and decompression time.
5. Handling unsupported/invalid content codings.

**Do not equate HTTP header compression (HPACK/QPACK) with `Content-Encoding: gzip`.** They are distinct mechanisms requiring separate layer limits.

### 5.4. Full request buffering vs streaming

An edge may buffer the full body in RAM/disk before forwarding for WAF scanning; another gateway may forward chunk by chunk. If edge max body is 20 MiB and origin max body is 100 MiB, clients still hit blocks at the edge. Yet if the edge decompresses to inspect, byte counts enforced at each layer may not match post-transform origin byte counts. **Document the unit and measurement point at every hop.**

### 5.5. `Expect: 100-continue` is useful, not a guarantee

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Length: 104857600
Expect: 100-continue

~~~

A recipient can reject based on headers or emit interim `100 Continue` as appropriate. `100` **does not guarantee** final acceptance of the upload; the request body may still be invalid or exceed limits. Clients may also start sending bodies after a wait timer per implementation. Proxies must still enforce timeouts/size limits rather than trusting clients to always wait for 100.

## 6. Response limits: headers, body, downloads, and streaming

Body limits do not exist only on the **request side**. An origin can produce a response larger than what the gateway, client library, or parser can load into memory. Clients may receive partial bodies, hit stream resets, or fail locally even though the origin succeeded.

### 6.1. Do not use 413 as a catch-all name for oversized responses

`413 Content Too Large` applies semantically to **request content**. If a client app caps **response** reading at 5 MiB and aborts at byte 5,242,881, that is a **client-side decision**, not an origin `413`. If a gateway cannot handle an oversized upstream response, it hits a gateway failure fitting the situation (sometimes surfaced as `502`), or closes/resets the stream. Inspect **error producer and phase**.

### 6.2. Full response buffering and memory risk

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy
    participant O as Origin
    C->>P: GET /download
    P->>O: GET /download
    O-->>P: Headers + body chunk A
    O-->>P: Chunk B
    O-->>P: Chunk N (end)
    Note over P: Hold response in RAM/disk
    P-->>C: Send buffered response
~~~

If a proxy must buffer everything for body transforms or DLP checks, it needs buffer/disk caps and overflow policies. For a 2 GiB download, switching from streaming to full buffering spikes TTFB, disk I/O, and resource hold time. Conversely, streaming delivers early bytes yet must handle **backpressure from slow-reading clients**.

### 6.3. `Content-Length` and body streaming

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1048576

~~~

A 1 MiB length does not prove the sender loaded the whole body into RAM; it can stream 1,048,576 bytes incrementally. If the body truncates or mismatches framing, recipients must handle the incomplete/invalid message per protocol. **Never equate receiving `200` with a completed download** while body bytes remain.

### 6.4. Range requests, `206`, and resumed downloads

Clients can request a slice of a representation:

~~~http
GET /files/report.bin HTTP/1.1
Host: files.example
Range: bytes=0-1023

~~~

A valid `206 Partial Content` response supplies the requested range alongside matching `Content-Range`, enabling partial downloads/resumes per HTTP contract. It **does not raise max response sizes or remove concurrency limits**. When representations are compressed/transformed, byte ranges and validators must stay semantically consistent; never slice 1,024 compressed bytes and attach uncompressed representation metadata.

### 6.5. Emitted headers and status cannot be rewritten retroactively

If a gateway already sent `HTTP/1.1 200 OK` and part of the body to the client and the upstream then drops, the gateway generally **cannot switch the status to `502` on that same response**. It can close/reset the stream or signal an application-layer error if supported by the contract. That is the fundamental difference between **buffering before commit** and **streaming bytes already sent**.

## 7. A timeline made of many distinct timeouts

Timeouts are mostly **implementation policies**, not values hardcoded in RFC 9110.

~~~text
Client → Edge:
    [DNS] [TCP/QUIC connect] [TLS] [send headers] [send request body]

Edge → Gateway:
                             [queue] [connect] [TLS] [send request]

Gateway → Origin:
                                        [connect] [request] [wait headers]

Origin → Gateway → Edge → Client:
                                                    [response chunks ... end]
~~~

A bare "timeout=30s" tells you nothing about where it applies. Name and scope every timer clearly:

| Timeout / deadline | Phase covered | If exceeded |
|---|---|---|
| DNS resolution | Resolving upstream address | Client/gateway error per implementation |
| TCP connect / QUIC handshake | Establishing transport hop | Connection failure or gateway error |
| TLS handshake | Negotiating TLS session / peer identity | May fail before HTTP |
| Request header read | Waiting for full start-line/headers inbound | Possibly `408`/connection close per policy |
| Request body read/idle | Reading upload body bytes | Slow client cut off or rejected |
| Queue wait | Waiting for worker/connection/stream slot | May reject before upstream |
| Upstream response-header wait | Waiting for status/headers after send | Can lead to `504` at gateway |
| Response body idle | Waiting for next chunk | SSE/gRPC may reset |
| Entire request deadline | End-to-end duration for one execution | Fails even while bytes keep flowing |
| Connection keep-alive idle | Waiting for next request on idle connection | Connection closed to free resources |
| Graceful drain/shutdown | Letting in-flight work/streams finish | Reset/close after grace limit |

### 7.1. Idle timeout is not an absolute deadline

- **30-second idle timeout:** resets whenever the implementation's defined activity occurs. A stream emitting valid data every 10 seconds can stay open for many minutes.
- **30-second absolute deadline:** starts from a fixed point and expires after 30 seconds **even if bytes are actively flowing**.
- **3-second connect timeout:** protects only connection setup, not giving the API 3 seconds to compute a response.

Heartbeats can keep a connection alive past an **idle timeout**, yet cannot overcome an absolute deadline or total session lifetime.

### 7.2. Per-hop budgets do not simply sum linearly

Paths overlap and streams run bidirectionally; edge tracks total request deadline, gateway tracks response-header timeout, and backend tracks DB deadline. Setting all three to 30 seconds independently can exhaust the caller's budget **before** the backend even starts work, or gateway retries can push total time past expectations.

A sound model passes a caller-defined **end-to-end deadline** per contract, budgeting remaining time across connect, queue, per-try timeouts, and response processing. For long streams, design dedicated deadlines/idle policies instead of reusing unary request deadlines.

### 7.3. Distinguish byte-reset timers from request-level timers

Some body-read timeouts work as **gaps between incoming bytes**; a client trickling one byte slowly at steady intervals can pin a connection indefinitely. Slow-client defenses should combine **minimum data rates, absolute header/body deadlines, total size caps, and concurrency caps**, depending on product capabilities.

### 7.4. Clocks and tracing

When comparing timestamps across servers, verify clock synchronization and where timers started. Internally, implementations should measure **elapsed durations** using monotonic clocks rather than wall clocks vulnerable to adjustments. Tracing spans help break down phase timings, yet raw trace IDs are not user-identity proof.

## 8. Ingress timeouts: slow headers, slow uploads, and 408

### 8.1. Slow headers / Slowloris

A client opens many connections and drips headers very slowly:

~~~text
connection A: "GET / HTTP/1.1\r\nHost: api."
  ... long wait ...
connection B: "GET / HTTP/1.1\r\nHost: api."
  ... long wait ...
~~~

This illustrates an attack/risk scenario, **not valid complete requests**. If a server holds connection state indefinitely for unfinished headers, resources exhaust. Defenses:

1. Header read deadlines / minimum read rates.
2. Max header bytes / field counts.
3. Caps on incomplete connections.
4. Pre-authentication resource quotas.
5. Network/load-balancer controls and observability.

### 8.2. `408 Request Timeout`

`408 Request Timeout` is used when the server did not receive a complete request message within the time it was prepared to wait per HTTP semantics. Illustrative response:

~~~http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

~~~

A server may also simply close the connection without delivering an HTTP response, depending on state and implementation. **Never label every client-observed timeout `408`**; pre-HTTP TLS handshake failures or network idle drops may carry no status at all.

### 8.3. Slow uploads need both body idle limits and overall caps

A client uploads a 100 MiB file very slowly, sending bytes every few seconds. With only an idle timeout, connections linger endlessly. With too short an absolute timeout, legitimate slow-network users get dropped. Design should weigh:

- Per-route max body bytes.
- Minimum body rate where reasonable.
- Request body timeout/deadline scaled to expected size.
- Edge concurrency quotas and buffer budgets.
- Resumable upload sessions for very large payloads.
- Cancellation and cleanup on disconnect.

### 8.4. Request buffering shifts where load sits

A **full-request-buffering** edge holds slow clients at the edge, sparing the origin from holding upstream connections. Yet the edge needs disk/RAM and may return `413` or reject on quotas. **Shifting pressure from backend to edge does not eliminate the need for resource limits.**

### 8.5. An idle keep-alive connection differs from an incomplete request

When an H1 keep-alive connection sits idle with no active request, the server may close it after an idle window. That is a **connection keep-alive idle timeout**, not a `408` mid-body timeout, even if logs use similar names. Distinguish connection states before tuning a single timeout knob.

## 9. Upstream timeouts: connect, response headers, and gateway errors

A gateway may accept a valid client request yet fail to reach the origin, or the origin fails to reply soon enough.

### 9.1. Gateway timeout does not mean the application never ran

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /payments
    G->>O: Valid request
    O->>O: May commit transaction
    Note over G: Upstream wait deadline expires
    G-->>C: 504 Gateway Timeout
    O-->>G: Late response / discarded
~~~

`504 Gateway Timeout` means the gateway/proxy did not receive a timely response needed to complete the request per HTTP semantics. **It does not prove the origin never received the request or never wrote to the database.**

### 9.2. Distinguishing `502`, `503`, and `504`

| Status | General meaning | Example situation |
|---|---|---|
| `502 Bad Gateway` | Gateway/proxy received an invalid response from an inbound server while acting as gateway/proxy | Invalid upstream protocol/framing; some gateways also map specific connect errors here |
| `503 Service Unavailable` | Server currently unable to handle request due to temporary overload/maintenance/unavailability | No remaining slots/healthy backends |
| `504 Gateway Timeout` | Gateway/proxy did not receive a timely upstream response | Origin took too long to return headers |

In practice, **how connect/TLS/timeout errors map to concrete statuses depends on the product and phase**. Never treat `502` as always "response body too large," or `504` as always "backend CPU slow."

### 9.3. Connect timeout vs response timeout

~~~text
Gateway → DNS → TCP connect → TLS handshake → send request → wait headers → read body
              ^             ^                   ^               ^
       connect timer   TLS timer           response-header  response-idle
~~~

If DNS fails to reply, raising the backend handler timeout helps nothing; if the upstream TLS certificate is invalid, never disable hostname verification to silence `502`. If the origin already sent headers yet streams body slowly, inspect **response body idle timeout** rather than only raising header-wait timeouts.

### 9.4. Queue wait can eat the whole budget

A request enters the gateway at `t=0`, waits 8 seconds for a pool slot, and then dials the backend; the caller's deadline is 10 seconds. Even if the backend finishes in 3 seconds, it misses the deadline. Include **queue wait** in end-to-end budgets, measure queue depth, and reject early instead of holding doomed requests.

### 9.5. Fail-fast, circuit breakers, and partial outages

When multiple upstream instances fail, opening unbounded connections or retries only compounds load. Gateways can use:

- Concurrent upstream request caps.
- Bounded queues and fail-fast when capacity runs out.
- Circuit breakers driven by health/error policies.
- Per-try timeouts inside total deadlines.
- Selective retries for safe methods and idempotent operations.

**A circuit breaker is not an HTTP status code**; it is a policy mechanism that can cause a gateway to generate a response without contacting the origin.

## 10. Streaming and timeouts: SSE, gRPC, WebSocket, long polling

### 10.1. SSE can drop despite heartbeats

An SSE response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

~~~

is shown in illustrative H1 format; the body emits events and comment heartbeats over time. A gateway with a **30-second idle timeout** can keep the stream open if heartbeats genuinely pass through on time. Yet a **60-second absolute deadline** still cuts the stream at 60 seconds even with events arriving every second.

**`Cache-Control: no-cache` does not disable response buffering.** If a proxy holds heartbeats in a buffer, upstream/downstream idle timers can still expire.

### 10.2. gRPC streaming and deadlines

Standard gRPC runs over HTTP/2 with unary/server/client/bidirectional streaming. It needs:

- H2 stream concurrency and flow control.
- Trailing metadata like `grpc-status`.
- Application deadlines propagated per RPC contract (e.g., `grpc-timeout` metadata where used).
- Bidirectional streaming read/write without whole-request/response buffering when bidi is required.
- Cancellation and stream reset handling.

HTTP status `200` alone does not prove RPC success; gRPC outcome also lives in gRPC status. If a gateway enforces a **whole-response** timeout on a stream expected to run for hours, that is a policy mismatch rather than a backend bug.

### 10.3. WebSockets keep connections open long-term

HTTP/1.1 WebSocket uses `101 Switching Protocols` to upgrade, then exchanges WebSocket frames. H2/H3 use extended CONNECT when supported. Gateways must separate:

- Handshake timeout.
- Post-handshake session idle timeout.
- Absolute connection lifetime / graceful drain.
- Max concurrent upgraded connections.
- Max frame/message bytes and backpressure.

Do not apply a short JSON API's "5-second HTTP response body timeout" to a WebSocket chat connection expected to stay open for minutes.

### 10.4. Long polling differs from open-ended streams

Long polling waits for one event or timeout and finishes the response, after which clients reconnect. SSE/gRPC streaming can emit many messages over **one response/stream**. Each pattern has distinct deadlines, read timeouts, and reconnection rules; never infer from "HTTP GET" that all endpoints share the same duration limits.

### 10.5. Client disconnect does not mean rollback

When a client closes an H2 stream or WebSocket connection, the gateway can propagate cancellation and the origin can halt remaining work. Yet a committed POST will not automatically roll back just because the caller timed out. Design **transactions/idempotency and job state** independently of connection lifetime.

## 11. HTTP/1.1: persistent connections, pools, and keep-alive

In HTTP/1.1, a TCP connection can normally be **reused** across sequential requests and responses—a persistent connection. Yet **reuse does not mean H2/H3-style independent stream multiplexing**.

### 11.1. HTTP/1.1 connection reuse

~~~text
Client --TCP/TLS connection A--> Origin
    GET /a → response A completes
    GET /b → response B completes
    GET /c → response C completes
~~~

A server/gateway may close the connection when idle, after a max request count per policy, or while draining. `Connection: close` applies to the **current HTTP/1.1 hop**; proxies must not copy connection-specific fields blindly across hops.

### 11.2. HTTP/1.1 pipelining is an edge case to know

H1 defines **pipelining**, allowing multiple requests to be sent before prior responses return, requiring responses back **in strict request order**. However, it lacks independent multiplexed response streams and is rarely used in modern clients compared to H2/H3. Therefore, **never state absolutely "H1 can only ever have one request outstanding,"** yet do not treat pipelining as a default concurrency model for HTTP clients.

### 11.3. Client connection pools and gateway upstream pools

A system may have two distinct pools:

~~~text
Client → Gateway:
    many keep-alive connections from clients

Gateway → Backend:
    a separate TCP/TLS pool managed by the gateway
~~~

`max_connections_to_backend=20` (illustrative number) bounds only that gateway→backend pool. It does not cap total connected clients at the gateway. When all upstream connections are busy, new requests wait for slots, queue, or fail per policy.

### 11.4. Keep-alive idle timeouts and races on reused connections

A server may close an idle keep-alive connection. A client may try reusing that connection at the exact instant the server closes it, hitting a connection error/EOF. HTTP clients usually manage pools and retry appropriately, yet **retryability depends on method/idempotency and how much of the request was already sent**.

Do not set keep-alive idle timeouts to infinity to dodge races; instead use:

- Client-side pool eviction / idle checks.
- Bounded reuse and connection lifetimes.
- Semantically safe retries.
- Graceful draining on deploy/scale-down.
- Logs distinguishing reused-connection closes from backend response timeouts.

### 11.5. Connection counts carry their own resource cost

Every TCP/TLS connection consumes sockets/file descriptors, buffers, TLS state, and handshake CPU. Extremes like **opening a new connection per request** trigger excessive handshakes and socket churn. Conversely, holding too many idle connections wastes memory. Balance pool size against real concurrency and upstream capacity rather than picking huge numbers just to "reduce timeouts."

## 12. HTTP/2 and HTTP/3: connections, streams, and flow control

### 12.1. Multiple streams on one connection

~~~text
HTTP/2 connection X
   ├── stream 1: GET /a
   ├── stream 3: GET /b
   ├── stream 5: POST /orders
   └── stream 7: GET /events (streaming)
~~~

One H2 connection can carry many concurrent streams. `SETTINGS_MAX_CONCURRENT_STREAMS` sets how many concurrent streams an endpoint lets its peer open **on that connection** per H2 rules. However:

- An H2 connection supporting many streams does not give the server infinite worker threads/CPU.
- Applications can enforce max in-flight tasks lower than the protocol cap.
- Streams share flow-control windows; one slow consumer can stall/throttle DATA.
- Long-lived streams (SSE/gRPC) occupy stream slots for extended durations.

### 12.2. Other H2 limits

| Mechanism | Purpose |
|---|---|
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Caps stream concurrency on a connection |
| `SETTINGS_MAX_FRAME_SIZE` | Caps size of a single H2 frame per protocol setting |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | Signals header list limit receiver is willing to accept |
| Stream/connection flow-control windows | Paces DATA so senders cannot overrun receivers |
| `GOAWAY` | Signals connection will accept no more new streams per rules |
| Stream reset | Terminates one stream without necessarily closing the whole connection |

**Frame size is not a request body limit.** A 200 MiB response can travel across many valid H2 DATA frames while the total response still exceeds client limits. Likewise, header-list limits do not replace business or WAF quotas.

### 12.3. HTTP/3 and QUIC

H3 runs over QUIC with multiple bidirectional/unidirectional streams per H3 structure. **QUIC MAX_STREAMS** and flow-control mechanisms bound streams/data at transport; H3 also has `SETTINGS_MAX_FIELD_SECTION_SIZE` for field sections. These differ at the wire/protocol level from H2 settings, though solving parallel resource-management problems.

Never treat H2's `SETTINGS_MAX_CONCURRENT_STREAMS` as if it were an identically named H3 setting or simply copy values onto QUIC. For H3, examine **QUIC stream limits, H3 control settings, app concurrency, and gateway policies** separately.

### 12.4. Illustrative math, not a throughput guarantee

Suppose a gateway allows 4 upstream connections, each H2 connection configured for at most 50 concurrent streams. The **raw protocol ceiling** reaches 200 streams, yet real throughput may be much lower because:

- The application allows only 40 active requests.
- Worker threads, CPU, or DB connections are smaller.
- Flow-control windows or network bandwidth throttle streams.
- SSE requests occupy streams for long periods.
- The gateway enforces a lower total upstream active-request cap.

**Never compute throughput by multiplying two limits and calling it requests/sec.** Concurrency (in-flight) and rate (requests/s) are two different quantities.

### 12.5. Connection-level failures vs stream-level failures

One H2 stream resetting does not necessarily close sibling streams on the connection. One transport connection dropping affects many streams simultaneously. With QUIC/H3 as well, distinguish **stream resets** from **connection closes**. When many requests fail together, check shared connection failures rather than assuming independent business errors.

### 12.6. Connection coalescing and authority

HTTP/2 can reuse one connection across multiple origins when TLS/certificate/server-authority conditions permit. `:authority` must still be validated **per request**; `421 Misdirected Request` can apply when the server lacks authority to serve the target origin on that connection. Having open stream slots **does not mean** a request hit the right virtual host.

## 13. Concurrency limits, queues, and backpressure across hops

### 13.1. When arrival rate exceeds processing capacity

~~~mermaid
flowchart LR
    A["Ingress requests"] --> Q["Bounded queue"]
    Q --> P["Worker / upstream pool"]
    P --> B["Backend"]
    Q -. "Queue full" .-> R["Reject / shed load"]
~~~

Queues must not grow unbounded; bound task counts, content bytes, and wait times. If all requests enter an unbounded queue, wait times climb until client deadlines expire **before requests are even processed**, even if backend CPU is not saturated.

### 13.2. Little's Law as a mental model

Under appropriate steady-state conditions, **average work in the system ≈ average arrival rate × average time spent in the system**:

\[
L = \lambda W
\]

Illustrative example: at 100 requests/s with 0.2 seconds average latency, average in-flight work is roughly 20. If average latency rises to 2 seconds at the same rate, average in-flight rises to roughly 200. This is a **statistical relationship under steady-state assumptions**, not a formula guaranteeing `max_connections` or `max_workers` for every workload.

### 13.3. Queues only relocate overload

If a backend sustainably handles 100 requests/s while the edge receives 500 requests/s continuously, a queue merely delays when failures surface. Over time, backlogs fill until caps or deadlines fail requests. A sound design uses:

- Bounded concurrency.
- Admission control before allocating expensive resources.
- Queues with maximum wait times.
- Load shedding when capacity is exceeded.
- Backpressure toward producers/clients where protocols support it.
- Rate limits per principal/tenant/route.

### 13.4. Slow clients and slow upstreams create different bottlenecks

| Slow source | Typical symptom | Where to inspect |
|---|---|---|
| Client uploading body very slowly | Edge holds inbound request/connection long | Body idle/rate timeout, buffer quota |
| Backend reading request body slowly | Upstream send faces backpressure | H2/H3 flow control, request buffers |
| Backend CPU/DB slow | Gateway waits on headers | Response-header timeout, queues, DB metrics |
| Client downloading slowly | Edge holds response buffer/connection | Downstream write queue, response buffers |
| Long-lived SSE streams | Concurrent stream slots held | Stream concurrency, quotas, idle policy |

Simply raising max connections can leave even more requests waiting longer instead of relieving load.

### 13.5. Buffer memory multiplied by concurrency

Suppose each request holds up to 1 MiB in RAM and 5,000 concurrent requests reach that cap. Body buffers alone take roughly 5,000 MiB (~4.88 GiB), **before counting TLS, H2 streams, Java heap/object overhead, DB pools, and kernel buffers**. With full response buffering enabled, also count the return direction.

Even small per-request caps must pair with a total **memory/concurrency budget**, disk-spill policies, and timeout/disconnect cleanup.

## 14. Overload, rate limits, quotas, and statuses to distinguish

### 14.1. `429 Too Many Requests`

A gateway may enforce a quota of 100 requests/minute per API key. When exceeded, the response may be:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Length: 0

~~~

`Retry-After: 30` suggests waiting 30 seconds in delta-seconds syntax. It **does not guarantee** subsequent requests will succeed, skip rate-limit checks, or grant resource permissions.

Rate limiting can also key on account/tenant/route/observed peer IP. Never use an `X-Forwarded-For` unverified by a trusted edge as the key, since attackers can spoof values to dodge quotas.

### 14.2. `503 Service Unavailable`

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Length: 0

~~~

`503` indicates the service is temporarily unavailable due to overload or maintenance. A gateway may also return `503` when no healthy backend exists per policy; however, no rule mandates every app choose exactly `503` for all pool saturation cases.

### 14.3. `429` differs from `503` from a policy view

| Situation | Status commonly considered |
|---|---|
| Caller exceeded quota/rate limit | `429` |
| Service temporarily overloaded/unavailable to many callers | `503` |
| Upload payload exceeded max body | `413` |
| Header section too large | `431` |
| Target URI too long | `414` |
| Gateway timed out waiting on upstream | `504` |
| Gateway received invalid upstream response | `502` |
| Server timed out waiting to receive complete request | `408` |

**Statuses are semantic signals**, not complete resource diagnoses. Identify the emitter, retry policy, and logs.

### 14.4. Token buckets and tenant fairness

An IP-only quota can trigger `429` for an entire office sharing a corporate NAT. A quota keyed on client-sent `X-User-ID` can be spoofed. For authenticated APIs, keying on verified principal/API key/tenant is usually steadier, paired with abuse protection on observed external peer IPs when needed.

A **token bucket** allows controlled bursts plus steady refill rates, yet still needs hard concurrency/byte caps so a few heavyweight requests cannot monopolize memory or worker slots.

### 14.5. Admission control and load shedding

A gateway should decide **before** reading/buffering a huge body if it already knows capacity is gone, when policy permits. Still, check how many bytes were sent and connection responsibilities; fail-fast does not mean the client immediately stopped uploading. `429`/`503` responses and connection draining must follow protocol and implementation rules.

## 15. Retries, redirects, and time budgets across layers

### 15.1. One user call can multiply into many upstream attempts

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN
    participant G as Gateway
    participant O as Origin
    C->>E: GET /catalog
    E->>G: Attempt A
    G->>O: Attempt A1
    Note over O: Slow / unresponsive
    G->>O: Attempt A2 if policy permits
    Note over E: Edge may also retry gateway
    E->>G: Attempt B
    G-->>E: Response or error
    E-->>C: Final response
~~~

If client, CDN, and gateway each retry independently on timeout, upstream attempts reaching the origin can far outnumber user requests. **Retry storms** worsen overload, especially when failures stem from exhausted backend concurrency or DB pools.

### 15.2. Having body bytes to replay does not permit replaying

A proxy buffering the full request body **technically** holds the bytes to resend. Yet for:

~~~http
POST /payments HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 17

{"amountCents":1}
~~~

the backend may have created the transaction before the response vanished or the gateway timed out. `POST` is not inherently idempotent. Require **idempotency keys**, transaction deduplication, and explicit retry contracts before automatic replays.

The example JSON has **17 ASCII bytes**, so `Content-Length` is accurate only when wire bytes match that exact string untransformed. Never use Unicode character length as byte length when payloads carry multi-byte UTF-8.

### 15.3. Per-try timeouts sit inside the total deadline

Illustrative caller with an 8-second budget:

~~~text
Caller total deadline: 8.0 seconds
  t=0.0  request sent to edge
  t=0.5  gateway finishes reading headers
  t=1.5  queue wait ends
  t=2.0  upstream connect/TLS completes
  t=5.0  attempt 1 times out
  t=5.5  backoff ends
  t=7.8  attempt 2 returns response
  t=8.0  caller deadline expires
~~~

With an 8-second total deadline, you cannot give each attempt 8 seconds plus backoff and still promise responses on time. Per-try timeouts must be capped by **remaining budget**, skipping retries when too little time remains.

### 15.4. Idempotent methods and retry conditions

Methods such as `GET`, `HEAD`, `PUT`, and `DELETE` are defined as idempotent by HTTP semantics, though non-compliant implementations or secondary side effects like logging can still exist. Conversely, `POST` is not idempotent by default, though an API can **intentionally design idempotency**.

Never assume "server returned `503` so retry any POST," "gateway returned `504` so backend did nothing," or "client disconnected so retry is safe." Before retrying, verify:

1. Method semantics and API contract.
2. Whether the request body is accurately replayable.
3. Whether the request reached upstream/application logic.
4. Whether an idempotency key or deduplication exists.
5. Retry budget, backoff/jitter, and remaining total deadline.
6. `Retry-After` when provided and permitted by policy.

### 15.5. Redirects create new requests with their own limits

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

A client following a redirect starts a **new request** possibly to another origin, requiring checks on credentials, body replayability, timeouts, DNS/TLS, and per-hop limits. With `307`/`308`, semantics require preserving the method on follow; never silently convert an upload into GET. Cap **redirect count** to avoid loops and validate targets to prevent SSRF when servers/clients fetch URLs.

### 15.6. Caching can shorten the path

~~~text
Client → CDN cache (hit) → Client

Client → CDN cache (miss) → Gateway → Origin → CDN → Client
~~~

A valid cache hit consumes no upstream connections or origin workers. Thus origin metrics need not match client request rates. Cache correctness must still obey target URI, `Cache-Control`, `Vary`, `Authorization`, and private response policies; **cache hits are no excuse to weaken auth or tenant isolation**.

## 16. Limits as a protection mechanism: safety and correctness

### 16.1. Slowloris, slow read, and resource exhaustion

Attackers may:

- Drip request headers extremely slowly to pin parser/connection state.
- Stream unknown-length bodies very slowly.
- Open many connections and stop reading responses, stalling send buffers/streams.
- Send huge header sections or complex values to spike parser CPU.
- Send tiny compressed payloads that expand hugely.
- Hold open many long-lived SSE/WebSocket/gRPC streams.

Effective defense combines **coordinated limits**: header/body byte caps, rate/min-progress/timeouts, concurrent connections/streams, queue bounds, memory/disk budgets, decompression limits, and public-ingress policies.

### 16.2. Request smuggling and inconsistent framing parsing

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

H1 senders must not emit messages containing both `Transfer-Encoding` and `Content-Length`. If CDN and origin determine boundaries differently, attackers can exploit **request smuggling/desynchronization**. Raising header/body caps or turning on buffering does not replace RFC-compliant parsers and strict rejection/normalization rules.

### 16.3. Apply header limits after field semantics

HTTP/1.1 field names are case-insensitive; H2/H3 transmit lowercase names. Anti-duplication/conflict policies for `Host` or `Content-Length` must not be bypassed via case variations. With HPACK/QPACK, count resources **after decoding**, not solely compressed header-block wire bytes.

### 16.4. Trust boundaries and quota keys

An untrusted request may declare:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Tenant-ID: premium

~~~

Never use such headers to skip rate limits, raise max body limits, or grant premium quotas. Edges must strip/normalize proxy metadata, backends must verify the gateway peer, and tenants/quotas must bind to **verified principals or API keys**.

### 16.5. Buffer spills and sensitive data

When a gateway spills bodies temporarily to disk, data can include PII/credentials. Enforce:

- Restricted directory permissions, quotas, and cleanup.
- Encryption at rest where required by policy.
- No raw payloads in logs or traces.
- Retention limits and orphan-file cleanup after crashes.
- Never drop `Cache-Control: no-store` merely because response buffering is transient; equally, never confuse cache storage directives with proxy RAM/disk processing buffers.

### 16.6. Failure policies when limits trigger

Exceeding a limit needs **controlled handling**:

| Limit exceeded | Defined behavior |
|---|---|
| Header syntax/size | Reject early, no ambiguous parsing |
| Request target | Reject rather than truncating queries silently |
| Body bytes | Reject, drain/close per connection rules |
| Decoded payload | Halt decompression/parsing per policy |
| Queue/concurrency | Shed load or return clear error, no unbounded queuing |
| Timeout | Cancel/cleanup and signal when possible |
| Client disconnect | Release resources; handle committed business state separately |
| Partial upstream response | Reset/close instead of rewriting committed status |

Early rejection saves bandwidth, yet must never corrupt HTTP message boundaries or leave connections reusable in an indeterminate state.

### 16.7. Do not set "one huge timeout" to mask congestion

Raising an upstream timeout from 30 seconds to 30 minutes may hide `504` briefly, yet drives up in-flight requests and memory if the backend stays slow. Measure **queue wait, service time, retries, throughput, and saturation**, and fix the root cause. For long-lived streams, apply dedicated policies instead of reusing unary JSON API timeouts.

## 17. Observability: finding exactly which limit triggered

### 17.1. Four kinds of evidence to collect

1. **Message evidence:** target URI, method, status, request/response byte counts, validated Content-Length/encoding/framing.
2. **Connection evidence:** peer, TLS/ALPN, H1/H2/H3, connection reuse, stream ID and close/reset reason when present.
3. **Resource evidence:** active connections/streams, queue depth/wait, workers, memory/disk buffers, CPU/DB pools.
4. **Timing evidence:** DNS/connect/TLS, ingress header/body read, upstream wait, first response header/body, idle gaps, total elapsed, and retry attempts.

You do not need to log full bodies or secrets to collect these metrics. Redact `Authorization`, `Cookie`, and personal data per policy.

### 17.2. Example log distinguishing hops

~~~text
request_id=req-demo-42
hop=gateway
public_target=https://api.example/uploads
method=POST
downstream_http=2
upstream_http=1.1
request_header_bytes=1536
request_body_bytes_received=10485760
request_body_bytes_forwarded=10485760
queue_wait_ms=250
upstream_connect_ms=32
upstream_response_header_wait_ms=3000
response_status=504
error_phase=upstream_response_timeout
~~~

This log is **purely illustrative**, not real system output. If `request_body_bytes_forwarded` equals bytes received, the gateway forwarded the body upstream according to its log, yet **that does not prove the app committed or received complete data** if the connection failed later. Cross-check origin logs/traces.

### 17.3. Pinpointing via status codes

| Client sees | Priority questions |
|---|---|
| `414` | Was public request-target or rewritten upstream URI too long? |
| `431` | Which fields/byte counts exceeded limits; H1/H2/H3 decoded headers? |
| `413` | Which proxy measured the body; compressed or decoded bytes? |
| `408` | Incomplete inbound header/body, or pre-HTTP connection timeout? |
| `429` | Was rate-limit key user/API key/tenant or spoofed IP? |
| `503` | Who rejected: edge, gateway, or origin; queue/pool/health? |
| `502` | Connect/TLS/protocol response/framing on which hop? |
| `504` | Which gateway waited on upstream in which phase; could request have committed? |
| No HTTP status | TLS/transport reset or client local timeout before response? |

### 17.4. Using timestamps to spot upload buffering

~~~text
t=0.0  Client starts upload
t=1.0  CDN finishes receiving 10 MiB
t=1.1  Gateway has not seen request yet
t=1.5  CDN finishes body scan and forwards
t=1.6  Gateway begins receiving request
t=2.0  Origin starts processing
~~~

Here, the origin seeing nothing at `t=1.1` does not prove packet loss; the CDN may be buffering/scanning the full body. Never infer response timeouts from the client's upload progress bar.

### 17.5. Monitoring pool saturation and connections

Track indicators such as:

~~~text
active_downstream_connections
active_upstream_connections
idle_pool_connections
active_h2_streams
active_h3_streams
inflight_requests
pending_queue_requests
queue_wait_duration
request_body_bytes
decoded_body_bytes
upstream_connect_errors
timeout_by_phase
retry_attempts
response_stream_resets
~~~

These names are **instrumentation suggestions**, not default metrics of every proxy. If `pending_queue_requests` climbs while `active_upstream_connections` sits below its limit, the bottleneck may be workers/app/DB rather than needing more TCP connections.

### 17.6. Reference testing commands only

~~~bash
# Observe response headers and phase timings of a public endpoint.
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example/health

# Set curl-side connect and total timeouts (illustrative values).
curl --connect-timeout 3 --max-time 10 https://api.example/health

# Observe response stream without curl stdout buffering.
curl -N https://api.example/events

# Check HTTP/2 when curl build supports it.
curl --http2 -v https://api.example/health
~~~

These commands **are not executed here** and measure only client→public endpoint. `--max-time`/`--connect-timeout` govern the **curl client**, not changing gateway or origin timeouts. `curl -N` does not stop reverse proxies from buffering responses.

## 18. Java 11+: simulating layered limits without sending real HTTP

This example shows how **a request accepted by an earlier layer can still be rejected by a later layer**. The program starts no HTTP server, reads no body off the network, runs no TCP/TLS, creates no HTTP/2/3 streams, and never calls `HttpClient.send`. Byte counts, active request counts, and wait durations are **simulated measured values**, not caller-supplied headers.

~~~java
public final class LayeredHttpLimitsDemo {
    private static final long MiB = 1024L * 1024L;

    static final class Policy {
        final String hop;
        final long maxTargetBytes;
        final long maxHeaderBytes;
        final long maxRequestBodyBytes;
        final int maxInFlight;

        Policy(String hop, long target, long headers,
               long body, int concurrent) {
            this.hop = hop;
            this.maxTargetBytes = target;
            this.maxHeaderBytes = headers;
            this.maxRequestBodyBytes = body;
            this.maxInFlight = concurrent;
        }
    }

    static final class ObservedRequest {
        final long targetBytes;
        final long headerBytes;
        final long actualBodyBytes;

        ObservedRequest(long target, long headers, long body) {
            this.targetBytes = target;
            this.headerBytes = headers;
            this.actualBodyBytes = body;
        }
    }

    static final class Decision {
        final String hop;
        final int illustrativeHttpStatus; // 0 means admit, not 200
        final String reason;

        Decision(String hop, int status, String reason) {
            this.hop = hop;
            this.illustrativeHttpStatus = status;
            this.reason = reason;
        }

        @Override
        public String toString() {
            return hop + " => "
                + (illustrativeHttpStatus == 0
                    ? "ADMIT"
                    : illustrativeHttpStatus)
                + " (" + reason + ")";
        }
    }

    // Here actualBodyBytes is assumed to be MEASURED bytes.
    // Production must enforce incrementally while reading streams, not only at end.
    static Decision check(Policy p, ObservedRequest r, int inFlight) {
        if (r.targetBytes < 0 || r.headerBytes < 0
            || r.actualBodyBytes < 0 || inFlight < 0) {
            return new Decision(p.hop, 400, "invalid demo measurements");
        }
        if (r.targetBytes > p.maxTargetBytes) {
            return new Decision(p.hop, 414, "request target too long");
        }
        if (r.headerBytes > p.maxHeaderBytes) {
            return new Decision(p.hop, 431, "request fields too large");
        }
        if (r.actualBodyBytes > p.maxRequestBodyBytes) {
            return new Decision(p.hop, 413, "request content too large");
        }
        if (inFlight >= p.maxInFlight) {
            return new Decision(p.hop, 503, "demo concurrency saturated");
        }
        return new Decision(p.hop, 0, "within demo admission policy");
    }

    // Bounded streaming quota: avoid integer overflow when reading next chunk.
    static boolean fitsNextChunk(long received, long next, long max) {
        return received >= 0 && next >= 0
            && received <= max && next <= max - received;
    }

    // Simulates only the gateway HAVING WAITED upstream past remaining budget.
    // Not every client timeout produces HTTP 504.
    static Decision upstreamWait(long remainingMs, long actualWaitMs) {
        if (remainingMs < 0 || actualWaitMs < 0) {
            return new Decision("gateway", 400, "bad demo timer input");
        }
        if (actualWaitMs > remainingMs) {
            return new Decision("gateway", 504, "upstream wait expired");
        }
        return new Decision("gateway", 0, "upstream replied in time");
    }

    public static void main(String[] args) {
        Policy edge = new Policy(
            "edge", 2048, 16384, 8 * MiB, 100);
        Policy gateway = new Policy(
            "gateway", 4096, 8192, 32 * MiB, 20);
        Policy origin = new Policy(
            "origin", 4096, 32768, 64 * MiB, 40);

        // Case 1: 10 MiB is under origin's 64 MiB
        // yet exceeds edge's 8 MiB => blocked before gateway.
        ObservedRequest upload = new ObservedRequest(
            400, 1000, 10 * MiB);
        System.out.println(check(edge, upload, 10));
        // edge => 413 (request content too large)

        // Case 2: 12 KiB headers pass edge's 16 KiB,
        // yet exceed gateway's 8 KiB.
        ObservedRequest largeHeaders = new ObservedRequest(
            400, 12 * 1024, 1024);
        System.out.println(check(edge, largeHeaders, 10));
        // edge => ADMIT
        System.out.println(check(gateway, largeHeaders, 10));
        // gateway => 431 (request fields too large)

        // Case 3: small message, yet gateway already has 20 in-flight.
        ObservedRequest small = new ObservedRequest(400, 1000, 512);
        System.out.println(check(gateway, small, 20));
        // gateway => 503 (demo concurrency saturated)
        System.out.println(check(origin, small, 5));
        // origin => ADMIT; yet request was blocked by gateway

        // Case 4: check threshold before accepting next chunk.
        System.out.println(fitsNextChunk(7 * MiB, 2 * MiB, 8 * MiB));
        // false, since 9 MiB > 8 MiB

        // Case 5: 3s remaining budget, waited 5s on upstream.
        System.out.println(upstreamWait(3000, 5000));
        // gateway => 504 (upstream wait expired)
    }
}
~~~

### 18.1. Key points of the example

1. Edge body cap 8 MiB vs origin 64 MiB: **a 10 MiB upload is blocked at the edge**. Raising the origin's body limit will not fix it.
2. 12 KiB headers fit the assumed 16 KiB edge cap yet exceed the 8 KiB gateway cap: rejected at the **second hop**.
3. Gateway at 20 in-flight slots can reject a tiny request even when the origin has plenty of capacity.
4. `fitsNextChunk` models **counting bytes while streaming**, not just inspecting `Content-Length` before upload.
5. `upstreamWait` models only **the gateway waiting past its upstream deadline**; it does not claim a client-side timeout is also 504.

### 18.2. What is needed to deploy a real system?

- Measure target/header/body bytes via a **standards-compliant HTTP parser** under proper rules rather than trusting request-header claims.
- Configure H1 request-line/headers, H2/H3 field sections, framing, and decoded data limits separately.
- Make concurrency admission control **atomic**, never passing unsynchronized `inFlight` counts.
- Enforce resource caps per chunk/byte on streaming requests; count compressed/decoded bytes when decompressing.
- Enforce per-phase timeouts with monotonic elapsed clocks; propagate deadlines/cancellation cleanly.
- Manage socket pools, H2/H3 streams, QUIC flow control, queue backpressure, retries, and graceful draining.
- Authenticate callers and trusted proxy metadata before keying rate-limit/tenant quotas.
- Record metrics, logs, and traces identifying exact hops, phases, and cleanup.

### 18.3. Limitations of the demo

- No networking, no connections opened, and no `100 Continue`, `Chunked`, or SSE/gRPC handling.
- Not a compiled/formal test suite; this is a reading model you can run standalone in Java 11.
- The check ordering in `check` is an **illustrative policy**. Real proxies may reject syntax, overload, or body in a different order, yielding different statuses.
- `ADMIT` is not HTTP `200 OK`: it means only **not blocked by this demo admission policy**, not that business logic completed.
- The 8/16/32/64 MiB and 20/40/100 concurrency values are hypothetical numbers for teaching analysis, not defaults of any proxy.

## 19. Worked scenario exercises

### Exercise A — Body limit not at the backend

Edge allows up to 8 MiB request body, gateway 32 MiB, origin 64 MiB. Client sends 10 MiB uncompressed.

**Question:** If every tier enforces its modeled limit, how far does the request travel?

**Solution:** The edge can reject with `413 Content Too Large` before forwarding. Raising the origin limit from 64 to 128 MiB **changes nothing** at the edge. Identify the tier owning the limit and align the upload contract.

### Exercise B — Large headers yet small body

A request has only a 100-byte body, yet large `Cookie` and multi-element `Forwarded` headers push the header section past the gateway limit.

**Question:** Is `413` the best-fitting status because "the request is too large"?

**Solution:** Do not conflate them. `431 Request Header Fields Too Large` applies to oversized header sections; `413` applies to request content. Check header bytes, field counts, cookies, and metadata appending.

### Exercise C — URI too long

~~~http
GET /search?ids=1,2,3,... HTTP/1.1
Host: api.example

~~~

**Question:** When the request-target exceeds bounds, which status matches semantically?

**Solution:** `414 URI Too Long`. Never truncate the query to "rescue" the request, as that alters resources or filter semantics; design an appropriate request representation instead.

### Exercise D — Bytes vs Unicode characters

A query string has 100 Unicode characters; the server counts limits in encoded URI bytes.

**Solution:** Never assume it is 100 bytes. UTF-8 and percent-encoding expand byte lengths; measure against the **request-target definition enforced by the parser/proxy**, not just `String.length()`.

### Exercise E — Does header compression bypass 431?

HTTP/2 sends an HPACK-compressed header block of only 1 KiB, yet the decoded field list exceeds the receiver's limit.

**Solution:** Small compressed size does not make it valid. Receivers must enforce header-list rules and decode resource limits; `SETTINGS_MAX_HEADER_LIST_SIZE` advertises H2 limits without replacing parser/security policies.

### Exercise F — H2 frame size vs body max

Origin supports H2 DATA frames up to its configured setting; client sends a 20 MiB body across many frames.

**Question:** Does each frame being valid guarantee the whole body passes quota?

**Solution:** No. **Frame size** limits apply per frame; max request content governs **total content**. Streams and flow control are separate limits too.

### Exercise G — Missing Content-Length

A client sends a streaming request without knowing total body bytes beforehand.

**Question:** Can a proxy enforce upload limits simply by checking the `Content-Length` field?

**Solution:** No. It must count received bytes and enforce max body while streaming, including H1 chunked and H2/H3 data streams.

### Exercise H — Small compressed request, huge decoded payload

A 4 KiB gzip body decompresses to 200 MiB; the backend permits at most 20 MiB of decoded JSON.

**Solution:** Capping only encoded bytes fails against decompression bombs. Enforce decoded-size, CPU, and nesting-depth caps at the decompression point per policy; `Content-Encoding: gzip` is distinct from HPACK/QPACK.

### Exercise I — `Expect: 100-continue`

Client receives `HTTP/1.1 100 Continue` and uploads a file, then gets `413`.

**Solution:** `100` is an interim response, not a guarantee of final acceptance. Once the body arrives, the server can still detect size overflow or fail validation.

### Exercise J — Waiting too long for headers

A client opens many connections and sends a few header bytes per minute.

**Question:** Does capping body size alone stop resources from being tied up?

**Solution:** No. Enforce header read deadlines / minimum read rates, max incomplete connections, and header limits. `408` applies when a complete request fails to arrive on time, though not every disconnect returns an HTTP status.

### Exercise K — Idle timeout or absolute deadline?

SSE sends comment heartbeats every 5 seconds; gateway has a 20-second idle timeout and a 60-second absolute deadline.

**Question:** Will the stream run forever if heartbeats are forwarded?

**Solution:** No. Heartbeats prevent idle timeouts when counted as activity, yet the 60-second absolute deadline still fires. Use a dedicated streaming policy for longer sessions.

### Exercise L — 504 after POST

Gateway forwarded `POST /payments`, timed out waiting on the response, and returned `504`.

**Question:** Can you assert the backend never recorded the transaction and retry immediately?

**Solution:** No. The backend may have committed while the response was late/lost. Use idempotency keys, transaction state checks, and retry contracts.

### Exercise M — Connect timeout differs from handler timeout

Gateway stalls during TLS handshake with the backend due to an invalid certificate.

**Question:** Will raising the origin SQL query timeout fix it?

**Solution:** No. The failure sits in upstream TLS/peer identity before the HTTP handler; inspect certificate SANs/trust/hostname verification, TLS handshake logs, and the failing hop. Never disable TLS verification to dodge errors.

### Exercise N — Queue wait too long

Caller deadline is 5 seconds; request spends 4.5 seconds in the gateway queue, and origin takes 1 second.

**Solution:** Even though the origin finished in 1 second, the 5.5-second total blew the caller's budget. Add admission control, queue wait caps, reduce congestion, or adjust deadline contracts rather than just raising origin timeouts.

### Exercise O — HTTP/1.1 keep-alive

One H1 TCP connection is reused for three consecutive GETs.

**Question:** Does `max_connections=1` always mean only one request can ever execute over the connection's lifetime?

**Solution:** No. Persistent connections serve multiple requests sequentially over time; H1 pipelining also exists with ordered responses, though H1 lacks H2-style multiplexed streams. Distinguish pool size, active requests, and connection lifetime.

### Exercise P — HTTP/2 multiplexing

One H2 connection has 20 concurrent streams, yet the app allows only 5 backend processing slots.

**Solution:** The other 15 streams queue, experience backpressure, or get rejected per policy. **Protocol stream concurrency does not guarantee application worker capacity.**

### Exercise Q — HTTP/3 does not reuse H2 settings verbatim

An engineer tries copying H2's `SETTINGS_MAX_CONCURRENT_STREAMS` into H3 assuming all streams are capped identically.

**Solution:** Settings do not map one-to-one. H3 uses QUIC MAX_STREAMS/flow control and H3 settings for field sections; manage transport and application limits separately.

### Exercise R — Many concurrent requests per client

Gateway caps total connections at 100, while each H2 connection can carry many request streams.

**Question:** Can you assume the gateway has at most 100 in-flight requests?

**Solution:** No. Connection count differs from stream count and active application requests. Enforce dedicated concurrency quotas and monitor pools, queues, and flow control.

### Exercise S — Rate limit and 429

An API key allows 100 requests/minute. Caller sends 200 tiny requests within one minute with no size or timeout issues.

**Solution:** `429 Too Many Requests` applies. Body/header limits do not cover rate quotas; key quotas by authenticated API key/principal rather than trusting spoofable `X-Forwarded-For`.

### Exercise T — Overloaded service and 503

Gateway runs low on memory with no healthy backends, yet the caller is well under personal rate quota.

**Solution:** `503 Service Unavailable` fits service unavailability/overload; `429` is unnecessary since the caller did not exceed rate limits. Inspect health, pools, and admission control.

### Exercise U — Too many bytes without 413

Client library caps max **response** body at 5 MiB; origin successfully sends a 10 MiB download.

**Question:** Should this be treated as an origin `413` error?

**Solution:** No. `413` describes request content; the client aborted itself when the response exceeded its cap. Inspect byte counts, stream resets, and the error source.

### Exercise V — Connection close mid-stream

Origin is streaming gRPC data; gateway receives client cancellation and closes the stream.

**Question:** Does client cancellation prove backend work rolled back?

**Solution:** No. Cancellation propagation can halt ongoing processing without undoing committed side effects. Use application transaction/idempotency policies.

### Exercise W — Gateway and origin disagree on the same request

Edge logs 10 MiB body received; gateway logs 8 MiB received before upstream reset; client sees `502`.

**Solution:** You cannot assume the origin received all 10 MiB. Client→edge and gateway→origin are different hops. Compare bytes **received/sent per hop**, reset reasons, and where `502` originated.

### Exercise X — Comprehensive synthesis

Hypothetical architecture:

~~~text
Client → CDN (max body 20 MiB, header 12 KiB)
       → Gateway (max body 40 MiB, header 8 KiB,
                  max active requests 50, upstream wait 3 s)
       → Origin (max body 100 MiB, handler 2 s)
~~~

Four independent requests:

1. Body 30 MiB, header 1 KiB.
2. Body 1 KiB, header 10 KiB.
3. Body 1 KiB, header 1 KiB, gateway already has 50 in-flight requests.
4. Body 1 KiB, header 1 KiB, gateway has a slot yet waits 5 seconds on origin.

**Solution:**

1. CDN can block with `413` because 30 MiB > 20 MiB despite origin allowing 100 MiB.
2. CDN accepts 10 KiB headers; gateway can block with `431` due to its 8 KiB cap.
3. Gateway can reject on concurrency/overload (e.g., `503` per policy) despite tiny request size.
4. If the gateway genuinely waits longer than its 3-second limit without a valid response, `504` can apply. "Handler 2 seconds" cannot rule out connect/queue/network delays, and exact status depends on phase and implementation.

**Lesson:** You cannot predict responses from body size or origin timeout alone. Check **which limit, measuring which quantity, at which hop, and the state of concurrent requests/streams**.

## 20. Design/operations checklists and normative sources

### 20.1. Per-endpoint orientation matrix

| Endpoint type | Sizes | Timeouts/deadlines | Connections/streams |
|---|---|---|---|
| `GET /health` | Small target/headers, short body | Short deadline, fail-fast | Do not tie up workers; keep health probes lightweight |
| `GET /catalog` | Cacheable/compressible response | Bounded total latency | H2/H3 concurrency; cache hits reduce upstream load |
| `POST /orders` JSON | Body/decoded JSON caps, parser depth | Clear unary deadline | In-flight cap, business idempotency |
| `POST /uploads` large | Body cap, disk quota, encoded/decoded policy | Body read rate and total upload policy | Bounded streaming/buffering, concurrency quota |
| `GET /download` large | Response size/Range, streamed bytes | Body idle timeout; avoid overly short unary deadlines | Downstream backpressure and buffer caps |
| `GET /events` SSE | Event size, header caps | Idle timeout/heartbeat, dedicated stream lifetime | Long-lived stream slot quota |
| gRPC unary | Message size and trailers | RPC deadline | H2 concurrency/flow control |
| gRPC bidirectional | Per-message/stream limits | Streaming deadline/cancellation | Bidirectional streams and flow control |
| WebSocket chat | Frame/message size | Handshake, idle, dedicated lifetime | Max active upgraded connections |
| `POST /payments` | Small validated body | Deadline + transaction idempotency | No auto-replay on unknown outcomes |

Concrete values and mechanisms must come from **API contracts, traffic profiles, and actual running software**, never copied blindly from one default table across all endpoints.

### 20.2. Checklist at public edge / CDN

1. Validate public host/URI, TLS policy, and appropriate request-target/header section limits.
2. Set per-route max request body, specifying **encoded vs decoded bytes** and chunked/stream handling.
3. Enforce header read timeouts, body idle/min-rate policies, and max incomplete connections.
4. Never give RAM/disk unboundedly to request buffering or WAF inspection; cap temp files and clean up.
5. Rate-limit on verified keys or observed peers confirmed by trusted ingress; ignore client-declared XFF.
6. Check response-header limits, caching/`Vary`, streaming flushes, and downstream slow-client pressure.
7. Set connection/stream limits, overload shedding, draining, and per-hop telemetry.
8. Do not let CDN cache hits blind traffic visibility: retain appropriate cache metrics/traces.

### 20.3. Checklist at gateway / service mesh

1. Separate **max downstream connections**, **upstream connection pool**, **active requests**, and **H2/H3 stream concurrency**.
2. Use bounded queues, rejecting expired requests before they occupy upstream slots; measure queue wait.
3. Separate connect, TLS, response-header, body idle, and total deadlines.
4. Propagate cancellation/deadlines carefully; never auto-retry arbitrary POSTs or streaming RPCs.
5. For H1↔H2/H3 conversion, validate Host/:authority, framing, Content-Length, trailers, and connection-specific fields.
6. Protect body transforms/decompression against expansion bombs and CPU/disk spikes.
7. Support SSE/gRPC/WebSocket under their **proper protocols** and dedicated timeouts.
8. Authenticate upstream peers/certificates; never disable hostname verification to avoid gateway errors.
9. Monitor upstream bytes, status sources, queues, resets, retries, and per-hop connection counts.

### 20.4. Checklist at origin

1. Enforce max request body, decoded payload, parser nesting, and authentication before expensive work.
2. Size worker/DB pool/concurrency caps properly instead of only raising HTTP connections.
3. Return clear errors where possible; never assume clients or gateways delivered the full body.
4. For response streaming, flush and apply backpressure properly without unbounded buffering.
5. For side-effectful `POST`, handle idempotency and outcomes when callers time out.
6. Log sanitized trace/request IDs, status/phase, and metrics without logging credentials or secret payloads.
7. Test the origin across the **real multi-hop path**, not just direct `localhost` calls.

### 20.5. Checklist for HTTP clients

1. Set connect timeout, total deadline, and cancellation support per application needs.
2. Use streaming body publishers where needed; avoid loading huge files into RAM if the client library supports streaming.
3. Read response streams incrementally; `bodyAsString`/`readAllBytes` wait for EOF and consume memory.
4. Check status before parsing bodies, while still verifying framing and RPC trailers where needed.
5. Retry only within policy/idempotency bounds; respect `Retry-After` appropriately and avoid retry storms.
6. Bound redirects, verifying destination host/scheme/port and credentials on each new request.
7. Handle partial responses, cancellation, timeouts, and stream resets without duplicating business actions.

### 20.6. Concise debugging flow

~~~mermaid
flowchart TD
    A["Client sees error or latency"] --> B{"Is there an HTTP status?"}
    B -->|"No"| T["Inspect DNS/TCP/TLS/QUIC/client timeout"]
    B -->|"Yes"| C["Identify hop that actually emitted response"]
    C --> D{"Which limit category was exceeded?"}
    D -->|"414/431/413"| S["Measure URI/header/body bytes at hop"]
    D -->|"429/503"| Q["Measure quotas, queues, active requests, pools"]
    D -->|"408/504"| W["Measure phase timeouts and remaining deadline"]
    D -->|"502/reset"| P["Inspect TLS, framing, upstream error/connection"]
    S --> V["Compare contracts and policies per layer"]
    Q --> V
    W --> V
    P --> V
~~~

When requests are buffered or translated, measure bytes **received and sent** per hop; when H2/H3 multiplex, measure both **connections and streams**; when timeouts occur, record the exact **waiting phase** rather than a generic "timeout" line.

### 20.7. Ten things to remember long-term

1. **Every hop enforces independent limits**: a larger backend cap cannot override a smaller CDN cap.
2. **414 / 431 / 413** correspond to request-target, header fields, and request content.
3. **408 / 504** differ in location and waiting role; not every timeout yields an HTTP status.
4. **429 / 503** generally reflect caller quotas vs service availability.
5. **502** calls for checking upstream/protocol at the gateway, not jumping straight to backend CPU.
6. **Connection ≠ stream ≠ active request ≠ requests/sec**.
7. **Idle timeout ≠ absolute deadline**; streaming needs dedicated policies.
8. **Small compressed headers/bodies** do not rule out huge decoded sizes or parser overload.
9. **Timeout after POST does not prove uncommitted**; retries require idempotency.
10. **Measure per hop and phase** to know which limit actually needs adjustment.

**Conclusion:** An HTTP request–response journey is a chain of decisions on **message sizes, permitted wait durations, and active work/connections**. These apply across multiple intermediaries, in both request and response directions, and across HTTP versions. A resilient system does not just crank up limits; it maintains **clear per-endpoint budgets, bounded resources, semantically safe cancellation/retries, and telemetry able to pinpoint which hop failed**.

### 20.8. Normative sources and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request content, semantics of `408`/`413`/`414`/`502`/`503`/`504`, intermediaries, `Expect: 100-continue`, idempotency, and `Retry-After`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): request lines, header section framing, `Content-Length`, `Transfer-Encoding: chunked`, persistent connections, and message parsing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `SETTINGS_MAX_CONCURRENT_STREAMS`, `SETTINGS_MAX_FRAME_SIZE`, `SETTINGS_MAX_HEADER_LIST_SIZE`, flow control, stream resets, and `GOAWAY`.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): H3 request/response streams, field sections, and `SETTINGS_MAX_FIELD_SECTION_SIZE`.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): connection/stream flow control, MAX_STREAMS, resets, transport errors, and idle timeouts.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshakes and peer authentication protecting each hop.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` and `431 Request Header Fields Too Large`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): `Cache-Control`, `Vary`, freshness, authenticated responses, and shared cache restrictions.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): trusted `Forwarded` metadata for tracking client-side peers across proxies.
- [RFC 8441 — WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html) and [RFC 9220 — WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): extended CONNECT for WebSocket over H2/H3.
- [RFC 6455 — WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket handshakes, frames, and connection lifecycle.
- [WHATWG HTML — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): event-stream format, SSE, and long-lived connections.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary/bidirectional streaming, cancellation, and deadlines.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): gRPC framing, trailers, and status in HTTP/2.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client, timeouts, HTTP version selection, and asynchronous calls.
