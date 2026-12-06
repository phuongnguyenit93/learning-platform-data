# 502, 503, and 504 responses originating at different hops

You call `GET https://api.example/orders/42` and receive `502 Bad Gateway`. The on-call engineer checks the backend and sees the API just processed another request successfully. A minute later, the client sees `503 Service Unavailable` while backend CPU is mostly idle. At day's end, a `POST /payments` receives `504 Gateway Timeout`, yet the customer's account was debited. These three symptoms **do not necessarily contradict each other**: along a multi-tier HTTP path, a CDN, reverse proxy, API gateway, service mesh, and origin can **generate responses themselves**, forward responses from another layer, or lose the ability to return a status after already transmitting partial data.

The goal of this lesson is to distinguish **HTTP semantics of 502/503/504** from **where each error originates and how specific proxy products map failures**. Looking solely at the status code is insufficient to conclude the origin crashed, TLS failed, a pool ran dry, or a request never executed. You must correlate **request IDs, response producer, failure phase, connection traces, timeouts, and retry policies** to learn what truly happened.

This is a standalone lesson in the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module spans URL, method, status code, headers, body, protocol version, and connection, while training message inspection, caching, redirects, content negotiation, and transport errors for semantically accurate client–server communication. Here, we focus on **cross-hop failures**, especially when the client sees only the final code.

After this lesson, you will be able to:

1. Explain the HTTP semantics of `502`, `503`, and `504` accurately and distinguish them from `400`, `401`, `403`, `408`, `429`, and `431`.
2. Draw the chain **client → CDN/WAF → gateway → service mesh → origin** and show where each tier can generate errors locally or forward upstream errors.
3. Separate DNS/connect/TLS/ALPN failures, HTTP parsing/framing issues, connection pools, unhealthy endpoints, queue saturation, response-header timeouts, and response-body stalls.
4. Distinguish **origin returning 503** from **gateway generating 503**, and **gateway timing out on origin** from **CDN timing out on gateway**.
5. Read H1/H2/H3, `Host`/`:authority`, `Via`, `Forwarded`, correlation IDs, and logs without assuming self-declared metadata is trustworthy proof.
6. Handle HTTP retries, timeouts, response streaming, and side-effectful requests without accidentally creating duplicate transactions.
7. Design time budgets, health probes, admission control, and logs/metrics to isolate failures by **hop and phase**.
8. Analyze scenarios via a Java 11 example **simulated in memory with no networking** and worked exercises.

## 1. First question: who actually produced the response?

In an illustrative journey:

~~~mermaid
flowchart LR
    C["Client"] -->|"H3/HTTPS"| E["CDN + WAF"]
    E -->|"H2/TLS"| G["API gateway"]
    G -->|"H2 or H1"| M["Service mesh"]
    M --> O["Origin service"]
    O --> M
    M --> G
    G --> E
    E --> C
~~~

One request can have **several architecturally valid outcomes**:

- The CDN cannot reach the gateway, so **the CDN creates the final response** and the origin never sees the request.
- The gateway finds no healthy upstream, so **the gateway creates 503**; the backend never receives this request.
- The origin deliberately returns `503` for maintenance; the gateway **forwards that 503** to the client even though the gateway itself is not overloaded.
- The gateway forwards the request to the origin and times out waiting, so **the gateway creates 504**; the origin may still be processing.
- The origin returns invalid HTTP headers, the gateway cannot use that response, so **the gateway may create 502** depending on situation/proxy.
- The CDN holds a valid cached entry or is allowed to serve a stale copy during an origin error, so the client can see `200` while the origin is actually failing.

### 1.1. Distinguishing three roles on each hop

| Term | Meaning during investigation |
|---|---|
| **Response producer** | The component that actually generated the status, headers, and content of the response under inspection |
| **Response forwarder** | A component that received a response and relayed it toward the client, possibly transforming certain fields per policy |
| **Upstream dependency** | A server or proxy contacted by an intermediary to fulfill a request |

A component can **act as a server for the downstream hop and as a client for the upstream hop**. For example, a gateway accepts requests from the CDN as an HTTP server; when calling the origin, it is an HTTP client. Thus "gateway timeout" means something only once you know **which** gateway waited on **whom** and for **what**.

### 1.2. Response producer matrix

| Response client receives | Who may have produced it? | Did origin definitely see the request? |
|---|---|---|
| `502 Bad Gateway` | CDN, gateway, service proxy, or another gateway component | **No** |
| `503 Service Unavailable` | CDN, gateway, service proxy, or the origin itself | **No** |
| `504 Gateway Timeout` | CDN, gateway, service proxy, or a timeout layer acting as gateway | **No** |
| `200 OK` | Origin or authorized cache/intermediary | **No** if cache hit |

Each row lists **possibilities**, not an absolute taxonomy. An origin-generated `503` can be forwarded by the CDN to the client; a gateway-generated `502` might carry the CDN's `Server` header after the response is repackaged. Never rely solely on a software name in a header as proof of origin.

### 1.3. One final status can mask multiple attempts

~~~text
Client makes 1 request
  └─ CDN sends to Gateway attempt 1
       └─ Gateway tries Origin A → connect error
       └─ Gateway tries Origin B → timeout
  └─ CDN retries Gateway attempt 2 per policy
       └─ Gateway has no ready backend → 503
  └─ Client sees only final status = 503
~~~

You cannot conclude "the whole flow had just one 503 failure" from the final status. Conversely, a client may receive a successful response even though an earlier attempt failed. **Attempt logs and correlation IDs** reconstruct what actually happened.

## 2. The three codes 502, 503, 504: HTTP semantics before product specifics

All three statuses belong to the **5xx Server Error** family yet express distinct conditions.

| Status | Standard name | Core meaning per HTTP Semantics |
|---|---|---|
| `502` | **Bad Gateway** | Server acting as gateway/proxy received an **invalid response** from an upstream/inbound server while attempting to fulfill the request |
| `503` | **Service Unavailable** | Server is currently unable to handle the request due to **temporary overload or scheduled maintenance** per status semantics |
| `504` | **Gateway Timeout** | Server acting as gateway/proxy **did not receive a timely response** from an upstream server needed to complete the request |

These summarize HTTP semantics per **RFC 9110**. In implementations, a proxy may map DNS failures, TCP connection refused, TLS handshake failures, stream resets, upstream connection closes, or no healthy upstreams to `502`, `503`, or other errors/closes **depending on product and policy**. Do not turn common conventions into claims that the RFC mandates every product emit identical status codes.

### 2.1. `502 Bad Gateway`

A response:

~~~http
HTTP/1.1 502 Bad Gateway
Content-Length: 0

~~~

can appear when the gateway cannot use the upstream response per policy/protocol—for example, the upstream sent a malformed HTTP status line, invalid field syntax/framing, or hit a specific protocol translation error. Products also commonly emit `502` for certain upstream connection/TLS errors. **Inspect the concrete reason in gateway logs**; the status alone never identifies the exact exception.

### 2.2. `503 Service Unavailable`

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Length: 0

~~~

`503` can stem from origin maintenance or overload, a gateway having no healthy endpoints or a full queue, or another unavailability condition mapped to `503` by proxy policy. `Retry-After: 30` is a **hint to wait 30 seconds**, guaranteeing neither that the service will recover nor that retrying the request is safe.

### 2.3. `504 Gateway Timeout`

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Length: 0

~~~

`504` means a gateway/proxy did not receive a **timely response** from a required upstream. That can be the proxy waiting too long on upstream headers, or another upstream deadline per implementation. A **client-local timeout**, however, is not `504`: if the client aborts before the server replies, there may be no HTTP response at all.

### 2.4. 5xx does not necessarily mean the backend returned 5xx

~~~text
Client GET → CDN → Gateway → Origin

Origin returns 200  → Gateway forwards → CDN returns 200
Origin returns 503  → Gateway forwards → CDN returns 503
Origin does not reply in time → Gateway generates 504 → CDN forwards 504
Gateway cannot connect to Origin → Gateway generates 502/503 per policy
CDN cannot connect to Gateway → CDN generates error itself, Origin gets no request
~~~

Ask **"where did the status originate?"** before asking **"why did the backend return 5xx?"**.

## 3. Same status, different causes and locations

### 3.1. 502 from CDN, gateway, or service mesh

Examples:

~~~text
Scenario A
Client → CDN ─X─ Gateway
CDN cannot use upstream response/connection → CDN creates 502 per policy.

Scenario B
Client → CDN → Gateway ─X─ Origin
Gateway cannot use upstream response → Gateway creates 502.

Scenario C
Client → CDN → Gateway → Sidecar ─X─ Origin
Sidecar detects upstream protocol error → Sidecar creates error;
gateway/CDN forwards or converts into what client sees.
~~~

In A, the origin never knew the request existed. In B/C, the origin may have received **part** of the request or already processed it, depending on when failure struck.

### 3.2. Origin 503 differs from gateway 503

~~~mermaid
flowchart TD
    C["Client"] --> G["Gateway"]
    G --> Q{"Healthy upstream / slot available?"}
    Q -->|"No"| X["Gateway self-generates 503"]
    Q -->|"Yes"| O["Origin"]
    O --> S{"Is origin ready?"}
    S -->|"No"| Y["Origin self-returns 503"]
    S -->|"Yes"| Z["Origin returns result"]
    X --> C
    Y --> G
    Z --> G
~~~

Both paths let the client see `503`, yet the fixes differ:

- **Gateway-generated 503:** inspect routes, service discovery, health checks, circuit breakers, upstream pools, queues, and admission control.
- **Origin-generated 503:** inspect maintenance state, load, DB/thread pools, origin readiness, and protective load-shedding policies.

### 3.3. Gateway 504 differs from CDN 504

~~~text
Client → CDN (wait-for-gateway timeout = 6s)
            → Gateway (wait-for-origin timeout = 10s)
                      → Origin
~~~

If the origin needs 8 seconds, **the CDN can time out at 6 seconds first**, even while the gateway is still patiently waiting 10 seconds for the origin. The client receives a CDN-generated error; the gateway may keep processing or cancel upstream per cancellation policy. **Never conclude the gateway–origin timeout is 6 seconds** solely from the client's elapsed failure time.

### 3.4. Responses can be modified at downstream layers

A gateway might normalize upstream 5xx responses into a JSON error envelope, add a correlation ID, or scrub internal details; a CDN might serve a branded error page. Then:

~~~text
Origin status = 503
Gateway downstream status = 503 or policy-altered status
CDN public status = 503 or policy-altered status
Client final status = what was actually received
~~~

For traceable systems, record **`upstream_status`, `gateway_response_status`, `downstream_status`, and `source`** separately. Never use response body text or the `Server` header as sole proof of source.

### 3.5. Failures can occur before the request reaches the origin

Phases like DNS lookup, TCP connect, TLS handshake, upstream pool selection, or queue waiting can all fail **before the origin reads an HTTP message**. Conversely, timeouts waiting on response bodies can happen **after the origin completed business side effects**. Log timestamps for **`upstream_request_bytes_sent`** and **`response_bytes_received`**, not just status codes.

## 4. Failures commonly mapped to 502 by proxies

### 4.1. Upstream returns a malformed HTTP response

An HTTP/1.1 gateway expects a valid status-line, such as:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2

{}
~~~

If the upstream sends text that is not a valid HTTP response, e.g.:

~~~text
THIS IS NOT AN HTTP RESPONSE
~~~

the gateway cannot parse it and emits `502`. Never pass malformed raw text to clients as a validated response.

### 4.2. Invalid framing or incomplete messages

HTTP/1.1 governs message body boundaries via `Content-Length`, transfer codings, status/method rules, and connection close where appropriate. If an upstream:

- Declares conflicting or invalid `Content-Length`.
- Emits syntactically broken H1 chunked coding.
- Closes the connection before sending the full declared body length.
- Sends fields or statuses rejected by the gateway's HTTP parser.

the gateway may report an **upstream protocol error**, reset the stream, or emit `502` if it **has not committed a response** to the client yet.

### 4.3. DNS/connect/TLS failures: common with 502, yet not a universal law

~~~text
Gateway
  ├─ DNS lookup service.internal: failed
  ├─ TCP connect: connection refused
  ├─ TLS handshake: certificate name mismatch
  ├─ ALPN / HTTP version: incompatible
  └─ Upstream connection reset before valid response
~~~

Many proxies map one or more of these to `502` or another gateway status. **RFC 9110 defines no table forcing "exception X → exact status Y" across all implementations.** Always inspect the real error reason and phase rather than stopping at `502`.

### 4.4. Translating H1 to H2/H3 example

A gateway receiving H1 and forwarding H2 must convert start-line, `Host`, `:authority`, body framing, and connection-specific fields properly. If it copies:

~~~http
Connection: keep-alive
Transfer-Encoding: chunked
~~~

into an H2 field block as regular fields, the message violates H2. Protocol translation errors can surface from middleware/gateways as `502` or stream errors. **The fix is correcting protocol translation**, not raising timeouts.

### 4.5. When an upstream returns a valid `503`

An upstream response:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Length: 0

~~~

is **a valid HTTP response**. A gateway can forward `503` per policy rather than turning every 5xx into `502`. Likewise, an origin returning `404` does not mean the gateway failed to reach the origin.

### 4.6. What 502 does not prove

- Does not prove **origin application code** ran.
- Does not prove **the origin is overloaded**; it could be TLS, config, or protocol.
- Does not prove **all gateways are broken**; it could be one upstream connection.
- Does not prove the request is **safe to retry**; the origin may have read the request before sending a malformed reply.
- Does not prove **public endpoint TLS** is broken; TLS may have failed on the **gateway→origin** hop.

## 5. Scenarios producing 503 from origin, gateway, and edge

### 5.1. Origin proactively in maintenance

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 02 Dec 2026 10:00:00 GMT
Content-Length: 0

~~~

`Retry-After` can be an **HTTP-date** like above or a count of seconds. It advises when to retry; callers must still verify sessions/authorization, deadlines, and idempotency. The date here is purely a syntax example, not a real maintenance schedule.

### 5.2. Gateway sees no healthy endpoints

A gateway has a valid route, yet:

~~~text
orders-service:
  instance A: readiness false
  instance B: TLS handshake failing
  instance C: draining
~~~

The gateway may reject because no usable upstream exists (commonly `503` in several products). **Not every endpoint is dead**; failing readiness, stale discovery, or wrong route mappings can equally leave a pool unusable.

### 5.3. Saturated queue or connection pool

~~~text
Inbound 500 req/s → Gateway queue → Backend capacity 100 req/s
                           ↑
                 queue full / wait expired
~~~

When incoming traffic exceeds sustainable capacity, the gateway can perform **load shedding** and return `503` or another policy status. Making queues unbounded only postpones failure, raises latency, and burns RAM.

### 5.4. Circuit breakers and per-service budgets

A gateway may stop sending requests to an upstream once error rates cross a threshold or concurrent calls hit a cap. A `503` while the circuit is open **does not mean** the origin received the current request. Log:

~~~text
response_source=gateway
decision=circuit_open
upstream_attempts=0
downstream_status=503
~~~

These field names are **illustrative**, not a mandatory format of any specific proxy.

### 5.5. `503` does not prove CPU saturation

Origin CPU can be idle while `503` occurs due to:

- Exhausted DB connection pool.
- Full worker/thread/stream concurrency limits.
- Queue wait time exceeding policy.
- Zero healthy endpoints due to readiness probes or discovery.
- An unavailable internal dependency.
- Host/route mismatch leaving no upstream.

Measure **active requests, queues, pools, readiness, memory, and downstream/upstream metrics**, not CPU alone.

## 6. 504 and the vital question: which phase did the gateway wait in?

An HTTP exchange is not a single monolithic wait. A gateway may go through:

~~~text
Receive request from client
   ↓
Select route / pool
   ↓
Wait for slot in queue
   ↓
DNS → TCP/QUIC connect → TLS handshake
   ↓
Send request headers and body
   ↓
Wait for upstream response headers
   ↓
Read upstream response body / trailers
   ↓
Send response back to client
~~~

Each phase can have its own timeout/deadline, and **whether it maps to 504 depends on HTTP state and implementation**. For instance, waiting too long on upstream response headers can produce `504` before any response goes to the client. Once `200` and partial body have been sent downstream, a subsequent body-idle stall generally requires resetting/closing the stream rather than switching status to `504`.

### 6.1. Connect timeout

The gateway cannot open the upstream connection in time:

~~~text
gateway.connect(upstream) → timeout
~~~

This is a **hop establishment** timeout. Depending on product policy and phase, proxies surface `502`, `503`, `504`, or another error; do not assume `504` is mandatory for every TCP connect timeout. Far more reliable in logs are `phase=connect` and `upstream_request_sent=false`, when accurately instrumented.

### 6.2. TLS handshake timeout or certificate failure

~~~text
Gateway → TLS handshake → Origin
             |
             +-- timeout / certificate validation error
~~~

This can happen **before any upstream HTTP request is sent**. A certificate error is not simply "backend running slowly." Inspect peer identity, certificate SANs, trust store, SNI, ALPN, and TLS logs. Never disable TLS hostname verification just to make `502` go away.

### 6.3. Upstream response-header timeout

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: GET /reports
    G->>O: Request headers
    Note over O: Computes for 15 seconds
    Note over G: Header wait timeout 5 seconds
    G-->>C: 504 Gateway Timeout
    O-->>G: 200 OK arrives too late
~~~

This is the classic intuitive scenario for `504`: the gateway lacked an upstream response soon enough to finish within its deadline. Yet the origin can keep running after the gateway returned the error unless cancellation propagates and the origin actually aborts.

### 6.4. Response body idle timeout

Origin returns headers:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Transfer-Encoding: chunked

~~~

The gateway forwarded `200` to the client and started relaying events. Then the origin goes silent longer than the idle timeout. The gateway cannot validly "change" the status of the **same response** to `504` after `200`. It can close/reset the stream or emit an application/protocol-level error. The client sees an interrupted stream while server logs show `upstream_body_timeout`.

### 6.5. Absolute deadlines differ from idle timeouts

| Timer type | How it expires | Example |
|---|---|---|
| **Response-header timeout** | Headers not received soon enough | Origin computes long before emitting headers |
| **Response body idle timeout** | No counted activity within window | SSE lacks heartbeats or proxy buffers heartbeats |
| **Absolute request deadline** | Total elapsed time expires even while data flows | gRPC stream still active yet 60s deadline expires |
| **Connect timeout** | Transport hop not established in time | TCP/QUIC fails to connect promptly |
| **Queue wait timeout** | No upstream slot acquired before limit | Pool/concurrency saturated |

An SSE stream emitting events every 5 seconds avoids a 20-second idle timeout **if events actually forward**, yet is still cut by a 60-second absolute deadline. Raising only the response-header timeout will not fix a failure once streaming has already started.

### 6.6. 504 does not prove the backend never executed

For `POST /payments`, a backend can commit a transaction and then fail writing the response or reply past the gateway's deadline:

~~~text
t=0s   Gateway forwards POST
t=1s   Origin commits payment
t=3s   Gateway waits for response
t=5s   Gateway emits 504 to client
t=7s   Origin response arrives late / no receiver left
~~~

Callers must never blindly re-run the POST. Verify outcome using a transaction ID/idempotency key and API status contract.

## 7. 502, 503, and 504 by position along the path

To separate causes, build a **two-dimensional** view: *where the failure was detected* and *which phase*. The same logical fault at different hops produces different logs.

### 7.1. CDN waiting on gateway

~~~text
Client --HTTPS--> CDN ──upstream──> Gateway ──> Origin
                    ^
                    CDN owns deadline waiting on gateway
~~~

If the CDN times out waiting for the gateway before receiving a valid HTTP response, the client sees an error generated by the **CDN**. Gateway/origin logs may show the request completing slightly later. Capture the **edge request ID** and correlate upstream attempt IDs rather than hunting only for a final 504 in gateway logs.

### 7.2. Gateway waiting on origin

~~~text
Client → CDN → Gateway ──upstream──> Origin
                 ^
                 Gateway owns deadline waiting on origin
~~~

The gateway can generate `504` before the origin replies; the CDN merely forwards `504`. Debugging solely from CDN status and calling it a "CDN timeout" fixes the wrong tier.

### 7.3. Service mesh sidecar waiting on workload

~~~text
Gateway → Sidecar A → Service B
               ^
          Sidecar timeout / circuit breaker
~~~

A sidecar/proxy can reset an H2 stream, emit a local reply, or raise an error to the gateway. The gateway may map that outcome to a final 5xx. You need **sidecar access logs**, local-reply flags/phases, and stream reset reasons alongside gateway logs.

### 7.4. Origin proactively returning 503

~~~text
Client → CDN → Gateway → Origin
                             |
                       503 maintenance
                       Retry-After: 30
~~~

If the response is valid and forwarded intact, the client sees `503` even though the gateway **did not decide maintenance**. Good logs record `response_source=origin` and `upstream_status=503`; never rely solely on a `Server` header name to confirm.

### 7.5. Source–reason cross matrix

| Error-returning component | Example 502 | Example 503 | Example 504 |
|---|---|---|---|
| **CDN/WAF edge** | Gateway returned malformed response; edge–gateway protocol error | Edge out of capacity or policy unavailable | Edge timed out waiting on gateway |
| **API gateway** | Origin response malformed/translation error | No healthy upstream, queue/circuit open | Timed out waiting on origin response |
| **Service proxy** | Workload response protocol invalid | Cluster/service unavailable | Workload call deadline expired |
| **Origin application** | **Not a typical code unless it is acting as a gateway** | App explicitly signals overload/maintenance | **Not a typical code unless app is acting as a gateway** |
| **Origin acting as API aggregator** | Downstream dependency returned invalid data/protocol | Aggregator itself unavailable | Aggregator timed out waiting on dependency |

**Note:** An origin can itself act as an HTTP gateway to another dependency, in which case `502`/`504` can fit semantically. The table reflects roles in the current request, not permanent labels by service name.

## 8. Distinguishing real HTTP errors from pre-HTTP or post-commit failures

### 8.1. TLS handshake failure before any status

If a client rejects the public CDN certificate:

~~~text
Client ── TLS certificate validation failed ──> Edge
        HTTP request never processed successfully
~~~

The client reports a **TLS error** with no `502`, `503`, or `504`. If the gateway fails TLS toward the origin **after receiving the client's HTTP request**, the gateway can return an HTTP 5xx to the client. Both involve TLS, yet occur at different layers with different status visibility.

### 8.2. Client times out locally

HTTP client sets a 2-second total timeout; gateway deadline is 10 seconds; origin replies in 3 seconds.

~~~text
t=0  Client sends
t=2  Client times out and may abort connection/stream
t=3  Origin response ready
~~~

The client may see only a local `TimeoutException` or connection reset, **with no HTTP `504` status**. The backend may log `200` success even though the client walked away. Compare client timeouts against server/gateway deadlines and cancellation logs.

### 8.3. Response already committed

Sequence:

~~~text
Origin → Gateway: HTTP/1.1 200 OK + initial body
Gateway → Client: already forwarded status 200 and initial part
Origin connection resets mid-body
~~~

The gateway cannot emit **a second HTTP response** on the same exchange with status `502` to replace `200`. Depending on protocol, it closes the connection, resets the H2/H3 stream, or signals an app-layer error. Clients must detect incomplete bodies/end-of-stream mismatches rather than assuming "saw 200" guarantees complete critical payloads.

### 8.4. Invalid HTTP/1.1 framing

~~~http
HTTP/1.1 200 OK
Content-Length: 100

hello
~~~

If the server closes the connection after the 5 bytes `hello` when framing requires 100 bytes, the message is incomplete. If the gateway **has not forwarded status yet**, it can emit a gateway error per policy. If already forwarded, it must handle the incomplete response appropriately without padding 95 fake bytes or altering status.

### 8.5. HTTP/2 stream resets differ from HTTP status codes

HTTP/2 sends `:status` in response headers and uses dedicated stream resets/protocol errors. An `RST_STREAM` is not itself a `502` response. A gateway may map an upstream reset to a downstream HTTP error **before committing a response**, or an H2 client may simply receive a stream error. HTTP/3/QUIC has equivalent stream resets/connection closes; never force every transport error into a 5xx label.

### 8.6. Redirect and authentication errors do not belong in this group

If the client receives `301`/`302`/`307`/`308`, inspect `Location` and follow policy. For `401`/`407`, inspect origin/proxy auth challenges; for `403`, inspect authorization/WAF rules. Never try fixing those by raising upstream response timeouts. Likewise, `429` for quotas/rates is distinct from `503`, even if overload policies interact.

## 9. How HTTP/1.1, HTTP/2, and HTTP/3 complicate the path

### 9.1. Each hop can have a different HTTP version

~~~text
Browser --H3/QUIC--> CDN --H2/TLS--> Gateway --H1/TCP--> Origin
~~~

The CDN can construct an HTTP/3 response from an upstream H2 failure; the gateway can construct an H2 5xx from an upstream H1 failure. **Status codes share common semantics**, whereas wire framing, streams, connection errors, and timeouts differ.

### 9.2. HTTP/1.1 request/response boundaries

H1 relies on start-lines, header fields, content framing, and TCP connection management. Conflicting `Content-Length`/`Transfer-Encoding`, malformed chunked coding, and premature closes trigger upstream protocol errors. Gateways must parse accurately and prevent H1 request smuggling/desynchronization when translating to H2.

~~~http
POST /import HTTP/1.1
Host: api.example
Content-Length: 100
Transfer-Encoding: chunked

~~~

Senders must never emit an H1 request carrying both indicators above. Gateways must never arbitrarily pick one interpretation different from the backend; handle per HTTP rules and security policy.

### 9.3. HTTP/2 pseudo-headers and 421

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /orders/42
~~~

A server may return `421 Misdirected Request` when connection/origin routing is unsuitable. This **is not 502/503/504**, even though users see a similar API failure symptom. When host/`:authority` is wrong, growing pools or timeouts fixes nothing.

H2 connections carry multiplexed streams and flow control. One stream reset does not necessarily close the whole connection; one connection failure can kill many streams at once. When many requests fail simultaneously, inspect shared connections and GOAWAY/drain behavior.

### 9.4. HTTP/3 over QUIC

H3 runs over QUIC streams with dedicated handshake, transport, stream errors, and idle timeouts. A QUIC connection close before HTTP response headers leaves the client with no status. When a CDN terminates H3 and calls H2 upstream, an H2 failure can translate into an H3 5xx if a response can still be emitted. **Never infer QUIC error codes from `502`/`504`**, nor conflate H3 timeouts with H2 stream timeouts.

### 9.5. TLS/ALPN on each leg

`proto=https` inside `Forwarded` reports the proxy-declared public scheme, **not** whether upstream hops use H2/H3 or mTLS. To know:

- Which TLS handshake failed,
- Whose certificate failed validation,
- Whether ALPN picked `h2`, `http/1.1`, or something else,
- Which stream/connection reset,

inspect transport telemetry for **that exact hop**, not just `Forwarded` or `Via`.

## 10. Request buffering, response buffering, and when 5xx is emitted

### 10.1. Proxy reads full request body before forwarding

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /uploads + body part 1
    C->>G: Body part 2...end
    Note over G: Full request buffering / WAF
    G->>O: Request body after inspection
    O-->>G: Response
    G-->>C: Response
~~~

If the gateway has no healthy upstream, it can return `503` **after the client finished uploading**, even though the origin received zero bytes. A client's "100% uploaded" bar can at most confirm client→gateway transfer per instrumentation, never origin processing.

### 10.2. Streaming requests to origin

When a gateway forwards chunks early, the origin starts reading and acting before the client finishes sending. If upstream fails mid-body, the gateway may return an error or close the connection per policy, yet the backend already received partial content. **Retrying a POST whose body was partially sent is not automatically safe.**

### 10.3. Response buffering before commit

If a gateway buffers the full upstream response before replying to the client, it can catch a malformed/incomplete upstream body **before committing final status** and emit an appropriate 5xx. The trade-off is higher TTFB, memory/disk usage, and wait time.

### 10.4. Streaming responses after commit

Once a gateway sends headers/body to the client, an upstream body reset prevents it from **issuing a new final status on that same response**. That is why clients see "incomplete response" or "stream terminated" instead of `502`, even when gateway logs show `upstream_reset`.

### 10.5. SSE and gRPC: timeouts differ from unary APIs

SSE `text/event-stream` emits events/heartbeats long-term; gRPC streaming on H2 uses DATA frames and trailers holding `grpc-status`. A timeout waiting for the **entire response** suited for unary JSON breaks long-lived streams. Track separately:

- Time to response headers.
- Time to first body event/message.
- Inter-event/body idle timeout.
- Absolute deadline/cancellation.
- H2/H3 stream flow control and max concurrent streams.

With gRPC especially, clients can observe HTTP status `200` while `grpc-status` signals RPC failure; never treat HTTP 200 as RPC success before reading trailers.

### 10.6. WebSocket is not an infinite HTTP body

H1 WebSocket upgrades via `101 Switching Protocols` and exchanges frames; H2/H3 uses extended CONNECT when supported. Proxies must manage tunnel/connection lifecycles and idle timeouts rather than waiting for a "complete response body." On drop, clients see WebSocket close/transport errors, **not a new final HTTP 504**.

## 11. CDN caching can mask or alter how clients observe 5xx

A CDN does not have to contact the origin on **every** request. With a valid cached entry, it replies directly and the origin logs nothing for that request.

~~~mermaid
flowchart TD
    C["Client GET /docs"] --> E["CDN edge"]
    E --> H{"Usable cache entry?"}
    H -->|"Fresh hit"| R["Serve cached 200"]
    H -->|"Miss / needs validation"| G["Call Gateway"]
    G --> O["Origin"]
    O --> E
    E --> R
    R --> C
~~~

### 11.1. Cache hits vs real system state

The origin may currently return `503` to fresh requests while some clients still get `200` because the CDN holds a fresh cacheable representation. Never conclude "the origin recovered" just because one client got 200. Check:

- CDN cache hit/miss status.
- Target URI and cache key including exact authority.
- `Cache-Control` and freshness.
- `Age`, `Vary`, and representation conditions.
- Authorization/private response constraints.

### 11.2. Serving stale responses during upstream errors

Under conditions permitted by HTTP caching directives and policy, a cache may serve a **stale response** if calling the upstream fails. The `stale-if-error` extension (RFC 5861) can allow serving stale responses within a bounded error window. Example:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60, stale-if-error=300
Content-Type: text/plain
Content-Length: 5

hello
~~~

Suppose a response was validly cached; 80 seconds later, when gateway/origin fail, the cache **may** return the stale copy within the allowed window depending on cache implementation and conditions. That does not mean the current call got `200` from the origin. Do not assume every CDN implements `stale-if-error` or caches around every 5xx.

### 11.3. `Cache-Status` and `Age` help, yet are not absolute proof

A cache can emit `Cache-Status` per RFC 9211 when supported. `Age` gives an estimated age of a cached response per RFC 9111. They guide caching hypotheses, yet still need cross-checking against **trusted edge logs and policies**. Vendor-specific diagnostic field names also carry no standard HTTP semantics without checking product docs.

### 11.4. Caching 5xx is not automatically proper negative caching

A `502`/`503`/`504` response is not cacheable by default like a `200` with explicit freshness. Different statuses have different heuristic cacheability rules; shared caches must follow RFC 9111, explicit directives, auth constraints, and stale rules. Never cache a `503` containing private data and serve it to another tenant just to shed load.

### 11.5. `Cache-Control: no-cache` does not tell proxies not to buffer responses

`no-cache` in HTTP Caching governs revalidating stored entries before reuse, **not a universal switch disabling response buffering**. A gateway buffering bodies for content transforms can still emit `502` on corrupted upstream replies. If SSE events clump, inspect response buffering/flushing rather than tweaking cache headers.

## 12. Retries, failover, and why 504 after POST is dangerous

### 12.1. One client request can become multiple upstream attempts

~~~text
Client makes 1 request
  └─ CDN attempt 1 → Gateway
       ├─ Origin A: connect refused
       └─ Origin B: response header timeout
  └─ CDN attempt 2 → Gateway
       └─ Origin C: 503 overload
  └─ Client final response = 503
~~~

One **final status** hides all upstream attempts. Logs should record separately:

~~~text
client_request_id
edge_attempt_id
gateway_attempt_id
origin_instance
attempt_start / attempt_end
attempt_error_phase
attempt_status
downstream_final_status
~~~

Never infer three attempts solely from three `Via` entries: `Via` lists forwarding intermediaries, **not a retry counter or list of tried instances**.

### 12.2. Lower-risk retry scenarios

Read-only `GET` requests are idempotent per HTTP semantics, making transient retries reasonable when:

- Sufficient total deadline remains.
- Rate-limit/retry budgets are respected.
- Caching/authorization remain valid.
- Retries will not deepen overload.
- There is no non-replayable request body.

"Idempotent" here describes the **intended effect of the method** per RFC, not a guarantee of zero logging, metrics, or secondary effects.

### 12.3. POST may have committed even if the gateway returned 504

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Payment service
    C->>G: POST /payments + Idempotency-Key
    G->>O: POST /payments
    O->>O: Commit transaction
    Note over G: Upstream wait expires
    G-->>C: 504
    O-->>G: 201 (arrives late)
    C->>G: Query result by transaction ID
~~~

The client cannot tell the true outcome from `504` alone. For payments:

1. Use an idempotency key per API contract with backend deduplication storage.
2. Provide a transaction ID/status endpoint to query results.
3. Never replay unconditionally just because the response vanished.
4. Cap retries/backoff and handle unknown-outcome states explicitly.

### 12.4. Buffering the body does not authorize replay

If a gateway buffered the whole request body in RAM/disk, it has the **technical capability** to resend payload bytes. Yet if upstream A read the request and timed out, trying upstream B for a side-effectful POST can cause a **duplicate charge/order**. Retry policies must depend on **method semantics/idempotency**, not whether body bytes still sit in a buffer.

### 12.5. Retry-After does not mandate retrying

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Content-Length: 0

~~~

This advises a wait duration; clients must still check whether retrying is safe, credentials remain valid, deadlines permit, and rate limits allow. A `504` need not carry `Retry-After` and never means "retrying immediately is safe."

### 12.6. Retry storms amplify 503

Suppose client retries 3 times, CDN retries 2 times, and gateway retries 2 times in nested fashion for one request. **If every layer executes its maximum attempts**, total attempts hitting the origin can far outnumber the single user request, depending on how attempts vs retries are counted. Never multiply counts blindly without knowing whether figures include the initial attempt. Coordinate **retry ownership**, max attempts, exponential backoff, jitter, circuit breakers, and deadlines.

### 12.7. Failover depends on whether the response already committed

Before sending response bytes to the client, a gateway can try another upstream per policy for retryable requests. Once it sends `200` and partial body, it cannot arbitrarily switch origins mid-stream without breaking integrity/semantics. Streamed downloads, range requests, or resumable protocols require explicit contracts before continuing data from another source.

## 13. Cross-tier time budgets and sources of 504

### 13.1. Example with three different deadlines

~~~text
Client total deadline:        8 s
CDN wait-for-gateway timeout: 6 s
Gateway wait-for-origin:     10 s
Origin handler budget:        9 s
~~~

If the origin takes 8 seconds to emit headers, a CDN waiting at most 6 seconds on the gateway expires first **even while the gateway keeps waiting on the origin**. The client receives a CDN error or local timeout at or before 8 seconds, and cannot deduce from the final status that the origin spent 10 seconds.

### 13.2. Budgeting remaining deadline

A cleaner architecture tracks:

~~~text
caller end-to-end deadline
  - ingress validation/queue budget
  - upstream connect + TLS budget
  - per-try response budget
  - backoff/retry budget
  - downstream write budget
~~~

Total deadlines do not always decompose mechanically because phases **overlap**, bodies stream, and cancellations occur. Still, if every hop sets arbitrary timeouts exceeding the caller's deadline, users leave while backends keep burning resources.

### 13.3. A timeline separating queue wait from execution

~~~text
t=0.0   Edge receives request
t=0.4   Gateway receives request
t=0.5   Request enters gateway queue
t=4.5   Upstream slot acquired, leaves queue
t=4.8   Connect/TLS finishes
t=5.0   Origin begins processing
t=6.0   Origin produces response
t=6.2   Client receives response
~~~

If the client's deadline is 5 seconds, the request fails on the client **even though the origin processed it in 1 second**. Raising the origin handler timeout will not eliminate a 4-second queue wait. Measure time-in-queue, connection pools, and admission control.

### 13.4. Waiting for headers differs from time-to-first-body

An origin can emit `200` headers early and pause long before the first body byte. Then:

~~~text
header wait = fast
first body/event = slow
body complete = very slow
~~~

For SSE/gRPC streaming, measure **time to first event/message** and **inter-event delay**, not just `time_starttransfer` if the tool stops at the first header byte. A body-idle timeout can cut the stream despite a fast header wait.

### 13.5. Clocks across hops

When comparing timestamps across CDN, gateway, and origin, know how tightly clocks are synchronized. For in-process **elapsed** durations, use monotonic clocks/timers rather than wall clocks vulnerable to NTP jumps. Distributed tracing needs parent/span correlation and must account for sampling or dropped spans.

### 13.6. Bounded queues and load shedding

A gateway with 100 upstream slots receiving a steady 500 requests/s for a 100 requests/s workload quickly builds backlog. Oversized queues trigger `504` as requests age out in the queue, and retry storms worsen it. Cap queue depth/wait, reject early when out of capacity, and separate `429` (caller quota) from `503` (service availability/overload) per policy.

## 14. Tracing and logs: proving which hop produced 5xx

### 14.1. Useful telemetry fields

A helpful gateway log:

~~~text
timestamp=2026-11-29T10:00:00Z
request_id=req-example-42
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
hop=gateway-prod
route=orders-v1
downstream_http_version=2
upstream_http_version=1.1
upstream_cluster=orders-service
upstream_attempts=1
upstream_status=none
downstream_status=504
response_source=local_gateway
error_phase=upstream_response_headers_timeout
queue_wait_ms=12
connect_ms=20
upstream_wait_ms=3000
~~~

This is an **illustrative log**, not real system output. `upstream_status=none` means "the gateway received no upstream HTTP status"; each product names fields differently. What matters is **separating upstream status from the status the gateway returned downstream**.

### 14.2. Example forwarded origin 503 vs local gateway 503

~~~text
hop=gateway-prod
upstream_status=503
upstream_response_valid=true
downstream_status=503
response_source=origin
error_phase=none
~~~

Compare against:

~~~text
hop=gateway-prod
upstream_status=none
downstream_status=503
response_source=local_gateway
error_phase=no_healthy_upstream
upstream_attempts=0
~~~

**Both requests have downstream 503**, yet took completely different paths. A dashboard grouping solely by final status hides the single most important distinction.

### 14.3. `Via` helps, yet does not authenticate source

~~~http
Via: 2 cdn-edge, 1.1 gateway-a
~~~

`Via` records forwarding intermediaries and **received protocols** per RFC 9110, not who created an error response or the upstream error phase. Request and response Via can differ in order along the two paths. Attackers can also inject Via; **never authenticate a proxy just because a Via name looks familiar**.

### 14.4. `Forwarded` and X-Forwarded-* differ from request IDs

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
X-Request-ID: req-example-42
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

- `Forwarded` describes claimed prior-hop request attributes (source node, scheme, host).
- `X-Request-ID` is usually a custom correlation field with no universal standard semantics.
- `traceparent` is W3C Trace Context for linking spans.

**All three can be client-forged if ingress fails to sanitize them.** Gateways can sanitize/replace correlation IDs per policy; never treat a trace ID or forwarded IP as an auth token or proof the request traversed the CDN.

### 14.5. `Server`, response body, and vendor headers are not standalone proof

A response carrying:

~~~http
HTTP/1.1 502 Bad Gateway
Server: edge-proxy
Content-Type: text/html

~~~

does not prove the error was **produced** at the edge: a CDN can rewrite `Server` or swap error pages when forwarding responses. A reverse proxy can also mask/strip `Via`, inject request IDs, or normalize responses. For vendor-specific diagnostic headers, verify their documented semantics and trustworthiness rather than generalizing across products.

### 14.6. Useful byte counters

~~~text
request_bytes_received_downstream
request_bytes_sent_upstream
response_headers_received_upstream
response_body_bytes_received_upstream
response_bytes_sent_downstream
upstream_attempts
response_started_downstream
~~~

If `response_started_downstream=true` and the upstream body resets mid-stream, no fresh final `502` will reach the client. If `upstream_attempts=0`, investigate local route/circuit/queue/service-discovery failures rather than hunting for controller exceptions at the origin.

### 14.7. Never log secrets while debugging 5xx

When enabling debug logs, never record raw `Authorization`, `Cookie`, `Proxy-Authorization`, password-reset tokens, PII-bearing bodies, or API keys. Log **sanitized IDs, status sources, error phases, byte counts, and durations**. Validate length and character sets on client-supplied correlation IDs to prevent log injection and excessive cardinality.

## 15. Diagnosing 5xx with the fewest assumptions

### 15.1. Decision tree

~~~mermaid
flowchart TD
    A["Client sees failure"] --> B{"Real HTTP status present?"}
    B -->|"No"| T["DNS / TCP / QUIC / TLS / local timeout"]
    B -->|"Yes: 502/503/504"| C["Find response producer and request ID"]
    C --> D{"Valid upstream HTTP response received?"}
    D -->|"Yes, upstream 503"| E["Origin/dependency proactively unavailable"]
    D -->|"No upstream response"| F["Read error phase and attempt count"]
    D -->|"Yes, yet malformed"| G["Protocol/framing/translation issue"]
    F --> H{"Error phase?"}
    H -->|"No healthy / pool / circuit"| I["Capacity, route, readiness"]
    H -->|"Connect / TLS"| J["Network, TLS identity, ALPN"]
    H -->|"Waiting upstream"| K["Queues, processing, deadlines"]
    H -->|"Streaming body"| L["Reset/idle/cancel, committed status"]
~~~

### 15.2. Step 1: establish what the client actually received

Record:

- Secret-redacted URL, method, and timestamp.
- Client connection's HTTP version and final status if any.
- Helpful response headers such as `Retry-After`, `Age`, and `Cache-Status` if present.
- Local TCP/TLS/QUIC/stream reset error if **no status exists**.
- Client total timeout and whether automatic redirects/retries ran.

Never treat an HTTP client library's "gateway timeout" exception string as proof the server returned HTTP `504` unless an actual HTTP response arrived.

### 15.3. Step 2: find the hop emitting the status

Correlate request IDs/traces across CDN, gateway, sidecar, and origin. Look for fields like:

~~~text
response_source
upstream_status
downstream_status
local_reply_reason
upstream_attempt_count
route
cluster
cache_hit
~~~

If a field is absent, record **unknown** instead of inventing an origin status. If the CDN served a cache hit, the origin receiving no request is normal.

### 15.4. Step 3: pinpoint the exact failure phase

If the gateway produced the response:

| Logged phase | Investigation focus |
|---|---|
| DNS/service discovery | Upstream name, TTL, stale endpoints, resolver |
| Queue/admission | Active requests, pending queue, circuit breaker |
| TCP/QUIC connect | Network route, firewall, listener, refused/timed out |
| TLS/ALPN | Trust store, certificate/SAN, SNI, protocol negotiation |
| Request send/body | Upload buffering, content length, client cancellation |
| Response headers | Handler queues, DB waits, upstream response deadlines |
| Response body | Streaming, idle timeout, length mismatch, reset |
| Response translation | H1/H2/H3 framing, pseudo-headers, invalid fields |

### 15.5. Step 4: assess retry safety and business state

If the method has side effects, inspect transaction/idempotency status before replaying. `504` does not answer "was the database updated?". A `502` after sending an upstream request body can equally stem from a broken response **after the handler already ran**.

### 15.6. Step 5: fix the right layer and re-verify

Examples:

- `502` from upstream cert: fix trust/SNI/hostname, do not raise app timeouts.
- `503` no healthy endpoints: fix readiness/route/service discovery/health, not just CPU.
- `503` overloaded: enforce bounded concurrency/queues, capacity, and load shedding.
- `504` response-header wait: inspect origin handler/DB queues and per-hop deadlines.
- Stream reset after `200`: inspect flow control, body idle, chunk flushing, and client cancellations.

Verify fixes across the **real public path** including CDN/gateway, not just hitting `localhost` origin.

## 16. Java 11: simulating where 502/503/504 originate in memory

This example simulates **one gateway's decision at a single point in time**; it **opens no HTTP connections, starts no server, runs no retries, measures no real timeouts, and touches no network**. Signals like `INVALID_UPSTREAM_HTTP` or `RESPONSE_HEADER_TIMEOUT` represent **hypothetical observed proxy outcomes**.

In particular, a product mapping TLS errors or upstream connection resets to `502` is a **product policy** in the demo, not a universal rule binding every HTTP gateway.

~~~java
public final class Gateway5xxAttributionDemo {
    enum Signal {
        VALID_UPSTREAM_RESPONSE,
        INVALID_UPSTREAM_RESPONSE,
        NO_HEALTHY_UPSTREAM,
        RESPONSE_HEADER_TIMEOUT,
        UPSTREAM_TLS_FAILURE,
        RESPONSE_BODY_RESET,
        CLIENT_LOCAL_TIMEOUT
    }

    static final class Outcome {
        final String producer;
        final Integer finalHttpStatus; // null = no new status emitted
        final String action;
        final String reason;

        Outcome(String producer, Integer finalStatus,
                String action, String reason) {
            this.producer = producer;
            this.finalHttpStatus = finalStatus;
            this.action = action;
            this.reason = reason;
        }

        @Override
        public String toString() {
            String status = finalHttpStatus == null
                ? "NO_NEW_HTTP_STATUS"
                : finalHttpStatus.toString();
            return producer + " => " + status
                + " [" + action + "] " + reason;
        }
    }

    static Outcome decide(
        String hop,
        Signal signal,
        Integer upstreamStatus,
        boolean downstreamResponseCommitted
    ) {
        // Once an HTTP response has begun, final status cannot be replaced.
        if (downstreamResponseCommitted) {
            return new Outcome(
                hop, null, "RESET_OR_CLOSE_STREAM",
                "Downstream final status already committed");
        }

        switch (signal) {
            case VALID_UPSTREAM_RESPONSE:
                // Simplified for final responses in this lesson; ignores 1xx.
                if (upstreamStatus == null ||
                    upstreamStatus < 200 || upstreamStatus > 599) {
                    throw new IllegalArgumentException(
                        "Need a valid final upstream HTTP status");
                }
                return new Outcome(
                    "upstream", upstreamStatus, "FORWARD",
                    "Upstream returned a valid HTTP response");

            case INVALID_UPSTREAM_RESPONSE:
                return new Outcome(
                    hop, 502, "LOCAL_REPLY",
                    "Proxy cannot use malformed upstream response");

            case NO_HEALTHY_UPSTREAM:
                return new Outcome(
                    hop, 503, "LOCAL_REPLY",
                    "No upstream is available by demo policy");

            case RESPONSE_HEADER_TIMEOUT:
                return new Outcome(
                    hop, 504, "LOCAL_REPLY",
                    "Upstream did not provide response headers in time");

            case UPSTREAM_TLS_FAILURE:
                return new Outcome(
                    hop, 502, "LOCAL_REPLY",
                    "Demo-specific mapping for upstream TLS error");

            case RESPONSE_BODY_RESET:
                return new Outcome(
                    hop, 502, "LOCAL_REPLY",
                    "Demo-specific mapping before response was committed");

            case CLIENT_LOCAL_TIMEOUT:
                return new Outcome(
                    "client", null, "CLIENT_ABORT",
                    "Client timer expired before HTTP response");

            default:
                throw new IllegalStateException("Unhandled signal");
        }
    }

    public static void main(String[] args) {
        // Origin returns valid 503; gateway did not create this status.
        System.out.println(decide(
            "gateway", Signal.VALID_UPSTREAM_RESPONSE, 503, false));
        // upstream => 503 [FORWARD] ...

        // Gateway has no healthy upstream and generates 503 LOCALLY.
        System.out.println(decide(
            "gateway", Signal.NO_HEALTHY_UPSTREAM, null, false));
        // gateway => 503 [LOCAL_REPLY] ...

        // Gateway waited past deadline on origin.
        System.out.println(decide(
            "gateway", Signal.RESPONSE_HEADER_TIMEOUT, null, false));
        // gateway => 504 [LOCAL_REPLY] ...

        // CDN waited past deadline on gateway: same 504, different producer.
        System.out.println(decide(
            "cdn", Signal.RESPONSE_HEADER_TIMEOUT, null, false));
        // cdn => 504 [LOCAL_REPLY] ...

        // Origin returned malformed HTTP.
        System.out.println(decide(
            "gateway", Signal.INVALID_UPSTREAM_RESPONSE, null, false));
        // gateway => 502 [LOCAL_REPLY] ...

        // Upstream TLS error -> 502 only by demo policy.
        System.out.println(decide(
            "gateway", Signal.UPSTREAM_TLS_FAILURE, null, false));
        // gateway => 502 [LOCAL_REPLY] ...

        // Gateway already sent 200 + initial body to client.
        System.out.println(decide(
            "gateway", Signal.RESPONSE_BODY_RESET, null, true));
        // gateway => NO_NEW_HTTP_STATUS [RESET_OR_CLOSE_STREAM] ...

        // Client local timeout before receiving HTTP response.
        System.out.println(decide(
            "client", Signal.CLIENT_LOCAL_TIMEOUT, null, false));
        // client => NO_NEW_HTTP_STATUS [CLIENT_ABORT] ...
    }
}
~~~

### 16.1. Two 503s with the same number yet different producers

Compare the two calls:

~~~text
Signal=VALID_UPSTREAM_RESPONSE, status=503
  → Producer = upstream
  → Gateway action = FORWARD

Signal=NO_HEALTHY_UPSTREAM
  → Producer = gateway
  → Gateway action = LOCAL_REPLY
~~~

That is the first split to look for in production logs. If the origin emitted `503`, check origin readiness/maintenance/dependencies; if the gateway local-replied `503`, check routes, discovery, pools, circuit breakers, and queues.

### 16.2. Two 504s at different layers

In the demo, the same `RESPONSE_HEADER_TIMEOUT` applies to `hop="gateway"` or `hop="cdn"`. The status number matches while **each proxy waited on a different peer**. Saying "raise the backend timeout" accomplishes nothing until you know which proxy expired first.

### 16.3. A 502 mapping is policy, not a universal exception law

`INVALID_UPSTREAM_RESPONSE` directly reflects RFC 502 semantics. By contrast, `UPSTREAM_TLS_FAILURE` is merely **mapped** to `502` in the demo to illustrate how a proxy may handle it. Real proxies can emit different statuses or resets; read their version, config, and logs.

### 16.4. Response commit is a point of no return

Once the gateway emits final `200`, the demo returns `NO_NEW_HTTP_STATUS` on a body reset. It cannot "send another final `504`" on the **same HTTP response**. H1 closes the connection; H2/H3 resets the stream. Application protocols may carry their own error signals, yet cannot replace the committed HTTP status.

### 16.5. What the example does not simulate

- Real DNS/TCP/TLS/QUIC, ALPN, or peer certificates.
- Specific connection-pool errors/health-check policies of Nginx, Envoy, HAProxy, or CDNs.
- HTTP/1.1 framing, `Content-Length`, `Transfer-Encoding`, or H2/H3 pseudo-headers/trailers.
- Caching, stale-if-error, request/response buffering, or retries.
- Cancellation propagation, transaction commits/idempotency, partial writes, or concurrency.
- Calling endpoints via Java `HttpClient`; the program solely practices **reasoning over simulated observed states**.
- Real logging infrastructure or integration tests across actual ingress paths.

In production, gateways should record **error phase, upstream status if any, local-reply reason, response committed state, and attempt identity**. That provides the basis for attributing errors—not a switch statement guessing from the final status code.

## 17. Trust boundaries and operational issues that obscure 5xx

### 17.1. Do not use `Forwarded` or `Via` as proof a hop was traversed

Internet clients can send:

~~~http
GET /admin HTTP/1.1
Host: api.example
Via: 1.1 trusted-gateway
Forwarded: for=127.0.0.1;host=admin.example;proto=https

~~~

A syntactically valid field carries no signature. If a backend trusts `Via` to bypass security policies or `Forwarded: for=127.0.0.1` to grant admin privileges, that is a **trust-boundary vulnerability**. Authenticate socket/mTLS peers; trusted edges must strip/normalize forwarded assertions per contract, and authentication/authorization must stay independent.

### 17.2. Host/route mismatch can look like an upstream failure

A gateway routes by public `Host`/`:authority`, rewrites to `orders.internal`, and picks a backend pool. Conflicting host metadata or wrong SNI certificates can cause:

- Missing route.
- Wrong upstream service selected.
- TLS certificate name mismatch.
- H2 `421 Misdirected Request`.
- A gateway 5xx per policy when no valid upstream exists.

Do not "fix" every `502` by raising keep-alive timeouts. Inspect **validated** `Host`/`:authority`, upstream addresses/SNI, and route selection at **each hop**.

### 17.3. Failing health checks do not always mean the service process died

A readiness endpoint may fail because a dependency is unready, traffic uses a different host/path, or the probe speaks HTTP/1.1 while the service mandates TLS/H2. A gateway with zero healthy endpoints can local-reply `503` **even while direct curl calls to the service return 200**. The two paths differ in TLS, routes, auth, and readiness semantics.

### 17.4. Stale DNS and service discovery

A gateway might dial an old origin IP after a deployment rotates instances, while clients dial a public hostname through a CDN. If DNS/service discovery or connection draining lags, some requests fail with `502` or `503` while others succeed. Inspect the **exact selected upstream IP/instance and resolution time** in authoritative logs.

### 17.5. Client timeouts and gateway timeouts have separate budgets

Client sets `requestTimeout=2s`; gateway waits 10s on origin; origin takes 4s:

~~~text
Client times out first at t=2s
Gateway/Origin may still be processing
Client does not necessarily receive HTTP 504
~~~

If a client API raises a "timeout" exception and operators bucket it as `504` on dashboards, those dashboards display **a status code never transmitted over HTTP**. Keep **transport/local errors** separate from **observed HTTP statuses**.

### 17.6. 503 overload and 429 quota are not identical

A client exceeding its API-key quota receives `429`. When the service lacks capacity, `503` fits. Still, gateway policies vary in defining load shedding vs quotas. Never use spoofable XFF or tenant headers to key quota buckets; use authenticated principals/API keys/trusted ingress.

### 17.7. Data leakage in error pages

Proxy-generated error pages must never expose internal hostnames, ports, certificate details, stack traces, full URLs containing tokens, or credential values. Emit a **safe public correlation ID**, standard status, and stable message, keeping technical details in restricted-access logs. Error bodies may be HTML/JSON per content negotiation/API contract, never masked behind `200 OK`.

### 17.8. Do not ignore request limits when debugging 5xx

A request body exceeding CDN caps returns `413` before the gateway ever dials the origin. Oversized headers return `431`; oversized request targets return `414`. Raising upstream timeouts fixes none of those. Confirm whether the request **even passed parsing and admission control**.

## 18. 5xx testing matrix by hop, phase, and client behavior

Do not test only "backend returns 503" and expect the gateway to forward cleanly. Run controlled negative/chaos tests verifying response producer, cancellation, and retry behavior.

| Scenario | What to observe | Do not jump to conclusions |
|---|---|---|
| Origin returns valid `503` | Upstream status 503, response source origin | Gateway is also overloaded |
| Gateway has no healthy upstream | Local-reply reason, attempts=0 | Origin executed the request |
| CDN cannot reach gateway | CDN error phase, gateway has no request log | Backend controller crashed |
| Origin returns malformed H1 status-line | Gateway protocol error / 502 if uncommitted | Origin returned a valid HTTP 502 |
| Upstream TLS certificate mismatch | TLS validation failure on exact hop | Public client–CDN certificate is bad |
| Origin response-header wait expires | Gateway local 504 per policy | Origin never processed request |
| CDN timeout shorter than gateway | CDN response source or client local timeout | Gateway expired at the same time |
| Response body reset after `200` | Incomplete/reset stream, no new 5xx | Client definitely received full response |
| H2 RST_STREAM before headers | Transport/protocol error or local mapping | RST_STREAM itself is HTTP 502 |
| H3 QUIC connection close | Transport error, possibly no status | Client received 504 |
| Gateway queue full | Local reply/fail-fast, queue metrics | Origin CPU is definitely 100% |
| Sidecar circuit open | Attempts=0 or local sidecar reply | Origin is down for this request |
| CDN cache hit while origin returns 503 | Valid client 200 per cache policy | Origin just returned 200 |
| Stale-if-error permitted | Cache serves stale with proper metadata | Cache may always ignore all 5xx |
| Retry GET on transient 502 | Attempt count, deadline, no storm | Every request had one attempt |
| POST commits before gateway 504 | Transaction status/idempotency | Auto-replay is safe |
| `Retry-After: 30` | Client considers delay per policy | Request guaranteed to succeed after 30s |
| Redirect to another host | New request, different TLS/route/pool | Same origin and budget |
| `401`/`407` auth challenge | Challenge from origin/proxy | Upstream timeout needs raising |
| `429` per-API-key quota | Verified quota key and retry policy | Gateway lacks healthy backends |
| Oversized upload body | Edge/gateway 413 per policy | Raising origin max size suffices |
| Client local timeout | No actual HTTP final status | Server returned 504 |
| Gateway committed 200 then origin fails | Stream reset/close | Gateway can switch 200 to 502 |
| Cache wrong authority/tenant | Target URI, cache key, auth, Vary | Status 200 is always safe |

### 18.1. Testing every position via the real ingress path

In dedicated test environments, inject controlled failures at exact layers: shut down an upstream listener, fail readiness, cap queues, delay response headers, or reset a stream. **Never break production to test**, and never fire heavy attack payloads across the public Internet. Record **response source, upstream/downstream statuses, elapsed times, and attempt counts**.

### 18.2. Success criteria go beyond status codes

For side-effectful requests, verify **zero duplicate transactions** during gateway timeouts/retries. For response streaming, verify clients observe incomplete/resets rather than false completion; for caches, verify zero private data leaks when serving stale content. For mTLS, verify TLS validation failures never degrade into unencrypted connections just to silence `502`.

### 18.3. Testing across multiple HTTP versions

Client H3 → edge H2 upstream → gateway H1 origin behaves differently from direct client H1 to origin. Verify framing, H2 pseudo-headers/trailers, stream resets, QUIC closes, TLS/ALPN, and per-hop authority; never use `Via` alone to prove actual protocols on every connection.

## 19. Worked scenario exercises

### Exercise A — Core semantics of the three statuses

**Question:** Match 502, 503, and 504 respectively to: *server not ready*, *gateway received no timely response*, *gateway received invalid upstream response*.

**Solution:**

- `502 Bad Gateway` → gateway/proxy received an invalid upstream response while fulfilling the request.
- `503 Service Unavailable` → server is currently unable to handle requests due to overload/maintenance per semantics.
- `504 Gateway Timeout` → gateway/proxy did not receive a timely required upstream response.

Those are **standard semantics**. Check your proxy product's docs/logs to see how DNS/TLS/connect exceptions map to specific status codes.

### Exercise B — Origin proactively returns 503

Origin returns:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 20
Content-Length: 0

~~~

Gateway receives the valid response and forwards status 503 to the CDN.

**Question:** Who created status 503 here?

**Solution:** **Origin** produced the status; gateway acted as **forwarder**. Inspect origin maintenance/overload/dependencies; do not immediately blame the gateway pool since the gateway received a valid upstream response.

### Exercise C — Gateway has no healthy backends

A request reaches the gateway, yet discovery reports all backends for that route are unhealthy. Gateway returns 503 before sending any request upstream.

**Solution:** **Gateway-generated** `503`; the origin never received this request. Check readiness, health probes, service discovery, routing, and pool/circuit state. Do not hunt for controller exceptions on a request ID that never hit the origin.

### Exercise D — CDN generates 502

Client calls CDN; CDN connects to gateway yet receives a malformed upstream response. CDN returns 502; origin logs show no new request.

**Solution:** The CDN is the 502 response producer. Inspect **CDN→gateway protocol and framing**, response headers/status, connection resets, and gateway logs. Do not assume the origin emitted 502.

### Exercise E — Gateway generates 502 due to invalid origin response

H1 origin sends a malformed HTTP/1.1 status-line. Gateway has not emitted a response to the client yet.

**Solution:** Gateway can generate `502 Bad Gateway` matching "invalid upstream response" semantics. Fix upstream HTTP messages/protocol conversion rather than raising request body limits.

### Exercise F — TCP connect refused

Gateway dials origin; TCP connection is refused. Client sees 502.

**Question:** Can you claim "the RFC requires every gateway to return 502 for ECONNREFUSED"?

**Solution:** No. TCP connect failed before any upstream HTTP response, and **mapping to 502/503/504 or other errors** depends on proxy/product policy. Inspect `phase=connect`, destination, port, and listener status.

### Exercise G — Upstream TLS broken

Gateway receives a valid client HTTPS request, yet upstream TLS hits a hostname mismatch and the gateway returns 502.

**Solution:** The failure lies in **gateway→origin TLS verification**. Public client→gateway TLS may be completely fine. Inspect SNI, certificate SANs, trust store, and upstream endpoint without disabling verification to hide 502.

### Exercise H — 503 while CPU sits idle

Origin CPU is at 15%, yet gateway returns 503 for many requests.

**Solution:** Low CPU does not rule out no healthy upstreams, exhausted DB pools, full queues, open circuits, max active requests, failing readiness, or misrouting. Identify the 503 producer and the **exhausted resource** rather than just adding CPU.

### Exercise I — Gateway 504 waiting on origin

Gateway forwarded GET to origin with a 3-second response-header timeout. Origin starts sending headers after 5 seconds; gateway has not committed and returns 504.

**Solution:** Classic gateway-generated `504` due to **upstream response-header timeout**. Origin may still be executing. Inspect handlers/DB/queues and deadline budgets rather than assuming the origin never received the request.

### Exercise J — CDN times out before gateway

CDN waits at most 6 seconds on gateway; gateway waits at most 10 seconds on origin. Origin replies after 8 seconds.

**Solution:** CDN can expire and reply with an error per policy before the gateway receives the origin response. A final 504 at the client **can be CDN-generated**, not necessarily gateway-generated. Compare edge/gateway timestamps and cancellation.

### Exercise K — Client-local timeout

An HTTP client sets a 2-second total timeout and throws an exception; origin finishes in 3 seconds. No HTTP 504 travels on the wire.

**Solution:** This is a **client-local timeout**, not to be counted in metrics as an observed HTTP 504. Separate client exceptions, transport resets, and actual HTTP statuses.

### Exercise L — Committed 200 response followed by upstream reset

Gateway sent final `200 OK` and 100 KiB of body to client. Origin abruptly closes the stream before finishing.

**Solution:** Gateway cannot "replace `200` with final `502`" on the same response. It resets/closes the stream; clients must detect incomplete bodies via framing/protocol. Check `response_started_downstream` and reset phase.

### Exercise M — Forwarded 503 or local reply?

Two logs:

~~~text
Case 1:
upstream_status=503 downstream_status=503
response_source=origin

Case 2:
upstream_status=none downstream_status=503
response_source=gateway error_phase=no_healthy_upstream
~~~

**Solution:** Case 1 received an upstream HTTP 503 response; Case 2 had the gateway self-emit 503 with no upstream response. Same status code, different root causes to investigate. Never group triage strictly by the number 503.

### Exercise N — gRPC stream timeout

Gateway forwarded H2 `:status=200` and several gRPC messages to the client; origin pauses emitting beyond the idle timeout.

**Solution:** HTTP status already committed, so it cannot switch to 504. Gateway resets the stream; client inspects gRPC status/trailers and stream errors. Configure deadlines/idle timeouts suited for streaming rather than blindly copying unary API values.

### Exercise O — HTTP/2 RST_STREAM

Gateway receives an H2 `RST_STREAM` from upstream **before** response headers arrive.

**Question:** Is `RST_STREAM` itself a `502` response?

**Solution:** No. It is an HTTP/2 stream/protocol signal. The gateway may map it to a downstream 5xx per policy if uncommitted, or propagate a reset/error. Read the specific reason and product behavior.

### Exercise P — HTTP/3 with no status

Client uses H3 to CDN; the QUIC connection closes before the CDN emits response headers.

**Solution:** Client may see only a QUIC/transport error, **with no HTTP 502/503/504**. Distinguish transport failures from final statuses actually transmitted over HTTP.

### Exercise Q — `Via` does not prove producer

Response carries:

~~~http
Via: 2 cdn-a, 1.1 gateway-b
Server: edge-proxy
~~~

**Question:** Can you confirm the CDN generated 503 solely from these two fields?

**Solution:** No. `Via` records claimed forwarding/received protocols, and `Server` can be altered by proxies. Inspect trusted logs: local-reply reasons, upstream/downstream statuses, response sources, and request IDs.

### Exercise R — `Forwarded` is not authentication

Client sends:

~~~http
Forwarded: for=127.0.0.1;proto=https;host=admin.example
~~~

**Question:** May WAF be bypassed because the client claims localhost/HTTPS?

**Solution:** No. Client-declared metadata proves neither socket peer, TLS state, nor identity. Trusted ingress must strip/normalize; authorization stays independent. Such spoofing can lead to policy bypasses and host/route bugs.

### Exercise S — Cache hit during origin outage

Origin is currently returning 503, yet CDN still returns 200 to some clients from a fresh cache entry.

**Solution:** Valid per HTTP caching if the response is cacheable and fresh. Origin receives no request on cache hits. Check `Age`/`Cache-Status` if present, `Cache-Control`, `Vary`, target URI, and auth constraints.

### Exercise T — Stale-if-error

A cacheable response has `max-age=60, stale-if-error=300`; at 80 seconds, upstream fails.

**Solution:** A cache supporting the extension and meeting its conditions **may** serve stale during the error window, though not every implementation does so. Clients can see 200 while origin is unavailable. Never mis-store/serve private user data.

### Exercise U — Retry-After after 503

Server returns `503` with `Retry-After: 30` for a partially forwarded `POST /payments`.

**Question:** Must the caller automatically retry right after 30 seconds?

**Solution:** No. `Retry-After` is a wait hint, not permission to replay a side-effectful POST. Require idempotency keys, transaction lookups, and retry budgets/contracts.

### Exercise V — 504 after committed payment

Gateway forwarded POST, origin committed the payment and replied late; gateway returned 504.

**Solution:** Business outcome **cannot be known from 504**. Caller must query transaction state via idempotency key or transaction ID. Never issue a second payment just because no 2xx came back.

### Exercise W — Caching and body buffering

Gateway reads the full upstream response before replying and discovers the body is shorter than `Content-Length`. It has not sent final status to the client yet.

**Solution:** Gateway can **emit a local error**, where `502` fits an invalid/incomplete upstream response. That is **current response buffering**, not HTTP caching for future requests.

### Exercise X — Three-tier synthesis

Hypothetical architecture:

~~~text
Client → CDN (wait gateway 6 s)
       → Gateway (wait origin 9 s)
       → Origin (readiness may be false)
~~~

Consider **four independent requests**:

1. Gateway has no healthy backend, returns local `503` immediately.
2. Gateway receives a malformed HTTP/1.1 response from origin before committing status.
3. Origin needs 8 seconds; gateway is still waiting under its 9-second cap, yet CDN expires at 6 seconds.
4. Origin explicitly returns a valid HTTP `503` in 1 second; gateway forwards the status intact.

**Solution:**

1. **Producer is gateway**, typically returning `503` for no available upstream; origin receives no request.
2. **Producer can be gateway**, with `502` fitting an invalid upstream response depending on policy.
3. **CDN can emit a timeout response** before gateway; client may see 504 if CDN maps it so, while gateway/origin keep running. Do not assume gateway waited the full 9 seconds.
4. **Producer is origin**, gateway is forwarder; client sees 503 yet that does not prove gateway overload.

**Exercise takeaway:** To handle 5xx properly, always determine **which hop failed, which phase, whether an upstream response existed, whether the final response already committed, and whether the request could have caused side effects**.

## 20. Application checklists and references

### 20.1. Checklist for HTTP clients

1. **Distinguish real HTTP statuses from local errors.** TLS failures, socket resets, and deadline exceptions are not automatically `502`/`504`.
2. Log secret-redacted public URL, method, status, elapsed time, helpful response headers, and correlation ID.
3. Configure **connect timeout** and **total deadline** separately, with controlled cancellation.
4. For response streaming, process body/trailers/resets until stream completion; never treat receiving `200` as full data arrival.
5. Retry only per **method semantics, idempotency contract, remaining deadline, and retry budget**.
6. For payments/orders, use idempotency/transaction status lookups when `502`/`504` leaves outcome unknown.
7. Respect `Retry-After` when present and appropriate, without treating it as a mandate to replay POSTs.
8. Cap redirect count and re-check host/scheme/port/credentials on every **new request**.
9. Never rely solely on response `Server` or `Via` to pinpoint where an error originated.

### 20.2. Checklist for CDN and public edge

1. Log **`response_source`**: local edge, cache, forwarded gateway response, or error policy.
2. Record **upstream attempt IDs**, upstream status (if any), and connect/TLS/response-header/body error phases.
3. Enforce URI/header/body caps, connection/stream quotas, and WAF policies before allocating costly resources.
4. Configure retry/failover so you **do not multiply attempts unintentionally** alongside gateway and client retries.
5. Align edge→gateway deadlines with end-to-end budgets; avoid overly short edge timeouts cutting valid streams.
6. Distinguish cache hit/miss, stale-if-error, and origin errors; obey freshness, `Vary`, auth, and privacy.
7. Do not strip all error traceability from error pages; surface a **safe public request ID** while keeping internal details in logs.
8. Strip/normalize untrusted `Forwarded`/`X-Forwarded-*` and trust proxy metadata only from authenticated peers.
9. Test H1/H2/H3, TLS termination, QUIC, HTTP field parsing, framing, and stream resets through the public path.

### 20.3. Checklist for API gateway and service mesh

1. Separate **upstream status** from **downstream final status**, alongside **response producer** and **local reply reason**.
2. Classify DNS, connect, TLS, ALPN, queue, no healthy upstream, response-header timeout, body reset, and malformed response.
3. Monitor current connections, H2/H3 streams, active requests, pending queues, DB/upstream pool saturation, and health checks.
4. Apply per-hop/per-try deadlines within total budgets; support cancellation and graceful draining.
5. Bound retries with backoff/jitter and never auto-replay side-effectful requests lacking idempotency protection.
6. Once a response commits, never attempt to "overwrite 200 with 502/504" on the same exchange; handle stream errors per protocol.
7. Never map every valid upstream `503` into `502` without explicit policy and telemetry.
8. Keep `Host`/`:authority`, SNI, mTLS identity, routing, and protocol translation aligned; never disable TLS verification to curb 502s.
9. Cap request/response buffering, decompression, header sizes, and quotas; prevent parser desynchronization.
10. Measure phase timings, log attempts, and keep secrets out of correlation identifiers.

### 20.4. Checklist for origin/backend

1. Return explicit `503` for overload/maintenance per contract, with `Retry-After` when reliable wait info exists.
2. Keep readiness/health separate from user request success; failing readiness probes cause gateway local `503`s.
3. For HTTP/1.1, emit valid status lines, field syntax, and message framing.
4. For H2/H3, enforce pseudo-headers, content-length consistency, DATA/trailers/end-of-stream, and emit no H1 connection-specific fields.
5. Bound worker/DB connection pools and handle overload via backpressure/admission control instead of unbounded queues.
6. Log sanitized request/transaction IDs and separate timestamps for request received, transaction commit, and response emitted.
7. Handle intentional cancellation without assuming a timed-out client rolled back committed transactions.
8. Support idempotency/deduplication on side-effectful operations so clients can recover safely from unknown outcomes.
9. Give SSE/gRPC/WebSocket dedicated timeouts and streaming semantics instead of default JSON unary deadlines.

### 20.5. Quick on-call decision table

| Reliable signal | First line of action | Avoid wrong fix |
|---|---|---|
| Gateway `upstream_status=503`, valid response received | Origin maintenance/load/dependencies | Raising gateway timeout |
| Gateway `upstream_attempts=0`, local 503 | Pool/health/route/circuit/admission | Hunting for HTTP 503 in origin logs |
| Edge local 502 from malformed gateway response | Edge–gateway HTTP parsing/framing | Debugging origin controller that saw nothing |
| Gateway upstream TLS certificate invalid | SAN/SNI/trust/peer identity | Disabling TLS verification |
| Gateway timed out waiting on response headers | Queue, origin handler, deadlines | Raising body upload limit |
| CDN expired before gateway | Align budgets and cancellation | Blaming origin directly |
| Client `TimeoutException`, no status | Client local deadline and transport | Counting as HTTP 504 |
| H2 stream reset after `200` | Body/flow control/trailers, incomplete response | Trying to replace committed status |
| `503` only during deploys | Readiness, draining, discovery, pools | Unbounded retry storms |
| Client 200 while origin returns 503 | Cache hit/freshness/stale-if-error | Claiming origin recovered |
| `504` after POST payment | Transaction lookup/idempotency | Uncontrolled POST replay |

### 20.6. Reading logs from outside in

~~~text
1. Client:
   Did a real HTTP 502/503/504 status arrive?
             ↓
2. CDN:
   Cache hit? Local reply or forwarded status?
             ↓
3. Gateway:
   Upstream attempt count? Valid upstream status?
   Local reply reason? Which error phase?
             ↓
4. Service mesh:
   Upstream identity, route, cluster health, resets?
             ↓
5. Origin:
   Did request arrive? Full body received?
   Transaction committed? Response sent?
             ↓
6. Conclusion:
   Failing hop, phase, status source,
   retry safety, and evidence-backed root cause
~~~

If a step lacks logs, record **missing visibility** and seek alternative signals instead of inventing a nonexistent upstream status. Across multiple attempts, keep timelines **per attempt** rather than merging all events into one execution.

### 20.7. Ten rules to remember

1. **502:** invalid upstream response per gateway semantics; products may map certain connect/TLS errors to 502.
2. **503:** server temporarily unavailable/overloaded; can come from origin or intermediary.
3. **504:** gateway missed timely upstream response; does not prove origin never executed.
4. **Same status, different producer:** CDN, gateway, sidecar, and origin can all create or forward responses.
5. **HTTP status ≠ transport exception:** TLS/QUIC/resets/client timeouts can occur with no HTTP response.
6. **Committed responses cannot swap statuses arbitrarily**; handle stream failures per protocol.
7. **One final status can hide multiple attempts**, and retries amplify load.
8. **POST timeouts require idempotency/transaction lookup**, never blind replay.
9. **Caches can let clients see 200 during origin outages**, yet must obey cache/auth semantics.
10. **Trace hop + phase + upstream/downstream status + attempts**, not just an aggregate 5xx dashboard.

**Conclusion:** `502`, `503`, and `504` are not three interchangeable labels for "backend error." They carry distinct HTTP semantics, and in multi-intermediary systems you must also identify **where the response originated**, **where the error was detected**, **which connection/HTTP phase failed**, **whether the response had started**, and **whether the request could have caused side effects**. Accurate diagnosis starts with per-hop evidence, guiding fixes to routing/TLS, health/capacity, deadlines/streaming, or retries/idempotency.

### 20.8. Normative sources and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): HTTP response status definitions, intermediaries, message forwarding, methods, idempotency, `Retry-After`, and gateway errors.
- [RFC 9110 — 502 Bad Gateway](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.3): invalid response from an upstream/inbound server when a gateway/proxy attempts to fulfill a request.
- [RFC 9110 — 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4): server currently unable to handle requests due to overload or maintenance; may use `Retry-After`.
- [RFC 9110 — 504 Gateway Timeout](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.5): gateway/proxy did not receive a timely required upstream response.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): response framing, `Content-Length`, `Transfer-Encoding`, keep-alive, and request smuggling risks.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): `:status`, streams, resets, GOAWAY, flow control, and protocol error semantics.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC streams, field sections, and reset/error handling.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): transport connection/stream closes, flow control, and idle timeouts.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache freshness, `Age`, `Vary`, shared/private caching, and stale response constraints.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861.html): `stale-if-error` and `stale-while-revalidate`.
- [RFC 9211 — Cache-Status HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9211.html): structured cache behavior metadata when supported.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` and `431 Request Header Fields Too Large`, distinguished from 503 and limits.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded` metadata across proxies, source scheme/host, and trust/privacy.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshakes, peer identity, and per-connection protection limits.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`/`tracestate` for distributed tracing, **not an authentication mechanism**.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client, version negotiation, timeouts, and status handling, distinct from the network-free simulation example.
